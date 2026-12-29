"""Build-only inventory and OSV advisory check. Never installed as runtime code."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit, unquote
from urllib.request import Request, urlopen

HEX = re.compile(r"[0-9a-f]{64}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*")


def inventory(report, wheel_dir=None):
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
        if url.scheme == "file":
            # Only explicitly downloaded official torch wheels may be local.
            if key not in ("torch", "torchvision"):
                raise ValueError(f"Unexpected local wheel {key}")
            filename = PurePosixPath(unquote(url.path)).name
            if not re.fullmatch(r"[A-Za-z0-9._+-]+\.whl",filename):
                raise ValueError("Invalid wheel filename.")
            source = "official PyTorch wheel index (staged local wheel)"
        elif url.scheme == "https" and url.hostname in ("pypi.org","files.pythonhosted.org"):
            source = url.hostname
        else:
            raise ValueError(f"Unexpected dependency source for {key}")
        digest = download.get("archive_info", {}).get("hashes", {}).get("sha256","").lower()
        if url.scheme == "file" and wheel_dir is not None:
            with (wheel_dir/filename).open("rb") as stream:
                actual = hashlib.file_digest(stream,"sha256").hexdigest()
            if digest and digest != actual:
                raise ValueError(f"Staged wheel digest mismatch for {key}")
            digest = actual
        if not HEX.fullmatch(digest):
            raise ValueError(f"Missing SHA-256 for {key}")
        packages[key] = {"name":key,"version":version,"sha256":digest,"source":source,
                         "license_expression":metadata.get("license_expression"),
                         "license_metadata":str(metadata.get("license") or "")[:240],
                         "license_classifiers":[c for c in metadata.get("classifier",[])
                                                if c.startswith("License ::")]}
    return [packages[key] for key in sorted(packages)]


def query_osv(packages, post):
    # Local-version CUDA/CPU wheel tags are evaluated against the public upstream
    # version as well as being recorded exactly in the lock. Native library CVEs
    # and variant-specific advisories are not covered by this PyPI-only scan.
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


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("report",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--wheel-dir",type=Path)
    parser.add_argument("--strict",action="store_true",help="Require successful scan with no known PyPI advisories")
    args=parser.parse_args()
    packages=inventory(json.loads(args.report.read_text(encoding="utf-8-sig")),args.wheel_dir)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"requirements-resolved-hashes.txt").write_text(
        "# Platform-specific wheel inventory from this build; torch variants require their official index.\n"+
        "".join(f'{p["name"]}=={p["version"]} --hash=sha256:{p["sha256"]}\n' for p in packages),
        encoding="utf-8")
    summary={"checked_utc":datetime.now(timezone.utc).isoformat(),"provider":"OSV PyPI",
             "packages":packages,"scope":"Python distributions only; no native binary, malware, or legal/license clearance",
             "status":"unavailable","known_advisories":None}
    try:
        results=query_osv(packages,post_osv)
        for package,ids in zip(packages,results):
            package["advisories"]=ids
        count=sum(len(ids) for ids in results)
        summary.update(status="advisories_found" if count else "no_known_advisories",known_advisories=count)
    except Exception as exc:
        # A failed online scan is NOT a clean scan. Development builds may still
        # run locally for testing, but the strict release check blocks publication.
        summary["error"]=str(exc)[:400]
    (args.output/"security-report.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(f"OSV audit: {summary['status']}; {len(packages)} Python packages; advisories={summary['known_advisories']}")
    return 2 if args.strict and summary["status"]!="no_known_advisories" else 0


if __name__=="__main__":
    raise SystemExit(main())
