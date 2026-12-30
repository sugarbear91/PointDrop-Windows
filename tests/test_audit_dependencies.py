import importlib.util
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location("build_audit",Path(__file__).resolve().parents[1]/"packaging"/"audit_dependencies.py")
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def item(name,version,url="https://files.pythonhosted.org/packages/example.whl",digest="a"*64):
    return {"metadata":{"name":name,"version":version},
            "download_info":{"url":url,"archive_info":{"hashes":{"sha256":digest}}}}


class AuditTests(unittest.TestCase):
    def test_inventory_preserves_hash_and_normalizes_name(self):
        packages=audit.inventory({"version":"1","install":[item("PyInstaller_Hooks_Contrib","1.2.3")]})
        self.assertEqual(packages[0]["name"],"pyinstaller-hooks-contrib")
        self.assertEqual(packages[0]["sha256"],"a"*64)

    def test_rejects_bad_hash_unknown_source_and_duplicate(self):
        for entries in [[item("pillow","1",digest="")],
                        [item("pillow","1","https://example.com/pkg.whl")],
                        [item("Pillow","1"),item("pillow","1")]]:
            with self.assertRaises(ValueError):
                audit.inventory({"version":"1","install":entries})

    def test_rejects_local_wheel(self):
        with self.assertRaises(ValueError):
            audit.inventory({"version":"1","install":[item("pillow","1","file:///tmp/pillow.whl")]})

    def test_osv_pagination(self):
        packages=[{"name":"pyinstaller","version":"6.22.3"},{"name":"pillow","version":"13.0.0"}]
        requests=[]
        def post(body):
            requests.append(body)
            if len(requests)==1:
                return {"results":[{"vulns":[{"id":"GHSA-1"}],"next_page_token":"next"},{}]}
            return {"results":[{"vulns":[{"id":"GHSA-2"}]}]}
        self.assertEqual(audit.query_osv(packages,post),[["GHSA-1","GHSA-2"],[]])
        self.assertEqual(requests[0]["queries"][0]["version"],"6.22.3")
        self.assertEqual(requests[1]["queries"][0]["page_token"],"next")


    def test_scoped_mitigation_only(self):
        name,version,digest,ident=audit.REVIEWED_PILLOW
        approved={"name":name,"version":version,"sha256":digest,"advisories":[ident]}
        reviewed, unmitigated = audit.classify([approved])
        self.assertEqual(len(reviewed),1)
        self.assertFalse(reviewed[0]["verified"])
        self.assertEqual(unmitigated,[])
        for package in ({**approved,"version":"13.0.1"},
                        {**approved,"sha256":"0"*64},
                        {**approved,"name":"different"},
                        {**approved,"advisories":["GHSA-new"]}):
            self.assertEqual(len(audit.classify([package])[1]),1)
        reviewed, unmitigated = audit.classify([{**approved,"advisories":[ident,"GHSA-new"]}])
        self.assertEqual(len(reviewed),1)
        self.assertEqual(len(unmitigated),1)
