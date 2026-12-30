"""Build-only inventory and OSV advisory check. Never installed as runtime code."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HEX = re.compile(r"[0-9a-f]{64}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*")


def inventory(report):
    if report.get("version") != "1" or not report.get("install"):
        raise ValueError("Missing or unsupported pip installation report.")
    packages = {}
    for entry in report["install"]:
        metadata = entry["metadata"]
        name, version = metadata["name"], metadata["version"]
        if not NAME.fullmatch(name) or not VERSION.fullmatch(version):
            raise ValueError("Unexpected dependency name or version.")
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in packages:
            raise ValueError(f"Duplicate dependency {key}")
        download = entry["download_info"]
        url = urlsplit(download["url"])
        if url.scheme != "https" or url.hostname not in ("pypi.org","files.pythonhosted.org"):
            raise ValueError(f"Unexpected dependency source for {key}")
        source = url.hostname
        digest = download.get("archive_info", {}).get("hashes", {}).get("sha256","").lower()
        if not HEX.fullmatch(digest):
            raise ValueError(f"Missing SHA-256 for {key}")
        packages[key] = {"name":key,"version":version,"sha256":digest,"source":source,
                         "license_expression":metadata.get("license_expression"),
                         "license_metadata":str(metadata.get("license") or "")[:240],
                         "license_classifiers":[c for c in metadata.get("classifier",[])
                                                if c.startswith("License ::")]}
    return [packages[key] for key in sorted(packages)]


def query_osv(packages, post):
    # Native library CVEs are not covered by this PyPI-only scan.
    queries = [{"package":{"ecosystem":"PyPI","name":p["name"]},
                "version":p["version"].split("+",1)[0]} for p in packages]
    pending = list(enumerate(queries))
    findings = [set() for _ in queries]
    for _ in range(10):
        if not pending:
            return [sorted(ids) for ids in findings]
        result = post({"queries":[q for _,q in pending]}).get("results")
        if not isinstance(result,list) or len(result)!=len(pending):
            raise ValueError("Invalid OSV batch response.")
        next_pending = []
        for (index,query),item in zip(pending,result):
            findings[index].update(v["id"] for v in item.get("vulns",[]))
            if item.get("next_page_token"):
                next_pending.append((index,{**query,"page_token":item["next_page_token"]}))
        pending = next_pending
    if pending:
        raise ValueError("OSV pagination exceeded the audit limit.")
    return [sorted(ids) for ids in findings]


def post_osv(body):
    req=Request("https://api.osv.dev/v1/querybatch",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type":"application/json","User-Agent":"PointDrop-build-audit/1"},
                method="POST")
    with urlopen(req, timeout=30) as reply:
        return json.load(reply)


# Reviewed only for this exact upstream wheel, advisory and runtime mitigation.
# Never generalize the exception to other versions, hashes, or advisories.
REVIEWED_PILLOW = (
    "pillow", "13.0.0",
    "ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b",
    "GHSA-rr9w-vmjp-9cg9",
)
MITIGATION = {
    "advisory": REVIEWED_PILLOW[-1],
    "source": "https://github.com/advisories/GHSA-rr9w-vmjp-9cg9",
    "reason": "The advisory concerns ImageMath integer arithmetic, which Point Drop does not use. No fixed upstream release was available at review.",
    "required": "Exclude PIL.ImageMath and PIL._imagingmath from the frozen application, reject matching files in the distribution, and verify both modules are unimportable in the installed application.",
    "verified": False,
}


def classify(packages):
    reviewed = []
    unmitigated = []
    for p in packages:
        for ident in p.get("advisories", []):
            record = (p["name"], p["version"], p["sha256"], ident)
            if record == REVIEWED_PILLOW:
                reviewed.append(dict(MITIGATION, package=p["name"], version=p["version"], sha256=p["sha256"]))
            else:
                unmitigated.append({"name": p["name"], "version": p["version"], "advisory": ident})
    return reviewed, unmitigated


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("report",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--strict",action="store_true",help="Require a successful scan with no unreviewed advisories; reviewed exclusions must pass frozen verification")
    args=parser.parse_args()
    packages=inventory(json.loads(args.report.read_text(encoding="utf-8-sig")))
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"requirements-resolved-hashes.txt").write_text(
        "# Platform-specific wheel inventory from this build.\n"+
        "".join(f'{p["name"]}=={p["version"]} --hash=sha256:{p["sha256"]}\n' for p in packages),
        encoding="utf-8")
    summary={"checked_utc":datetime.now(timezone.utc).isoformat(),"provider":"OSV PyPI",
             "packages":packages,"scope":"Python distributions only; no native binary, malware, or legal/license clearance",
             "status":"unavailable","known_advisories":None,"unmitigated_advisories":None,"mitigations":[]}
    try:
        results=query_osv(packages,post_osv)
        for package,ids in zip(packages,results):
            package["advisories"]=ids
        count=sum(len(ids) for ids in results)
        reviewed, unmitigated=classify(packages)
        status="advisories_found" if unmitigated else "mitigation_required" if reviewed else "no_known_advisories"
        summary.update(status=status,known_advisories=count,unmitigated_advisories=len(unmitigated),
                       mitigations=reviewed,unreviewed=unmitigated)
    except Exception as exc:
        # A failed online scan is NOT a clean scan. Development builds may still
        # run locally for testing, but the strict release check blocks publication.
        summary["error"]=str(exc)[:400]
    (args.output/"security-report.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(f"OSV audit: {summary['status']}; {len(packages)} Python packages; advisories={summary['known_advisories']}")
    for p in packages:
        print(f"DEPENDENCY {p['name']}=={p['version']} sha256={p['sha256']} advisories={','.join(p.get('advisories',[])) or 'none reported'}")

    return 2 if args.strict and summary["status"] not in ("no_known_advisories","mitigation_required") else 0


if __name__=="__main__":
    raise SystemExit(main())
