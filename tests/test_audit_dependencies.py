import importlib.util
import tempfile
import hashlib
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
        packages=audit.inventory({"version":"1","install":[item("HuggingFace_Hub","1.2.3")]})
        self.assertEqual(packages[0]["name"],"huggingface-hub")
        self.assertEqual(packages[0]["sha256"],"a"*64)

    def test_rejects_bad_hash_unknown_source_and_duplicate(self):
        for entries in [[item("pillow","1",digest="")],
                        [item("pillow","1","https://example.com/pkg.whl")],
                        [item("Pillow","1"),item("pillow","1")]]:
            with self.assertRaises(ValueError):
                audit.inventory({"version":"1","install":entries})

    def test_staged_torch_hash_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            (directory/"torch.whl").write_bytes(b"wheel")
            record=item("torch","2.8.0+cpu","file:///tmp/torch.whl",hashlib.sha256(b"wheel").hexdigest())
            self.assertEqual(audit.inventory({"version":"1","install":[record]},directory)[0]["version"],"2.8.0+cpu")
            (directory/"torch.whl").write_bytes(b"modified")
            with self.assertRaises(ValueError):
                audit.inventory({"version":"1","install":[record]},directory)

    def test_osv_pagination_and_cpu_variant(self):
        packages=[{"name":"torch","version":"2.8.0+cpu"},{"name":"pillow","version":"13.0.0"}]
        requests=[]
        def post(body):
            requests.append(body)
            if len(requests)==1:
                return {"results":[{"vulns":[{"id":"GHSA-1"}],"next_page_token":"next"},{}]}
            return {"results":[{"vulns":[{"id":"GHSA-2"}]}]}
        self.assertEqual(audit.query_osv(packages,post),[["GHSA-1","GHSA-2"],[]])
        self.assertEqual(requests[0]["queries"][0]["version"],"2.8.0")
        self.assertEqual(requests[1]["queries"][0]["page_token"],"next")
