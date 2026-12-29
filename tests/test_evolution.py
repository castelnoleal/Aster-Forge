import io
import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import zipfile
from pathlib import Path
from hashlib import sha256
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from forge.core import Store,new_profile,job
from forge.evolution import settings,digest
from forge.server import create_server
from forge.worker import handler,build_artifact,write_json
from forge.merge import inspect_candidate

class EvolutionTests(unittest.TestCase):
    def test_encrypted_vault_restart_and_wrong_password(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"private.sqlite"
            s=Store(path,"long-test-passphrase")
            p=s.save(new_profile("retail-secret-name","secret customer process"))
            v=s.create_revision(p["id"],"private version","secret review")
            self.assertNotIn(b"retail-secret-name",path.read_bytes())
            self.assertNotIn(b"secret review",path.read_bytes())
            self.assertEqual(Store(path,"long-test-passphrase").get(p["id"])["name"],p["name"])
            self.assertEqual(Store(path,"long-test-passphrase").revisions(p["id"])["versions"][0]["id"],v["id"])
            with self.assertRaises(ValueError):Store(path)
            with self.assertRaises(ValueError):Store(path,"wrong-passphrase-123")
    def test_refuse_plaintext_migration(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"old.db";s=Store(path);s.save(new_profile("Existing"))
            with self.assertRaises(ValueError):Store(path,"long-passphrase")
            self.assertEqual(Store(path).list()[0]["name"],"Existing")
    def test_snapshot_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)/"db")
            p=s.save(new_profile("A","Original"))
            p.update(checkpoint="owner/model",revision="a"*40)
            p=s.save(p)
            report={"checkpoint":p["checkpoint"],"revision":p["revision"],"before":{"eval_loss":1.2},"after":{"eval_loss":0.9}}
            v=s.create_revision(p["id"],"v1","Manual review",report)
            self.assertEqual(v["evaluation"]["baseline_loss"],1.2)
            with self.assertRaises(ValueError):s.create_revision(p["id"],"bad","",{"checkpoint":"other/model"})
            p=s.save({**p,"purpose":"Updated"})
            with self.assertRaises(ValueError):s.restore_revision(p["id"],v["id"])
            restored=s.restore_revision(p["id"],v["id"],True)
            self.assertEqual(restored["purpose"],"Original")
            versions=s.revisions(p["id"])
            self.assertEqual(versions["active"],v["id"])
            self.assertEqual(len(versions["versions"]),2)
            p2=s.save(new_profile("B"))
            with self.assertRaises(ValueError):s.restore_revision(p2["id"],v["id"],True)
    def test_training_settings(self):
        self.assertEqual(settings({"rank":8})["rank"],8)
        for bad in ({"max_steps":0},{"rank":True},{"learning_rate":float("nan")},{"max_length":9000}):
            with self.assertRaises(ValueError):settings(bad)
        p=new_profile("A");p.update(checkpoint="owner/model",revision="a"*40,examples=[
            {"prompt":"a","answer":"1","split":"train"},{"prompt":"b","answer":"2","split":"train"},{"prompt":"c","answer":"3","split":"eval"}])
        self.assertNotEqual(digest(job(p)),digest(job(p,{"rank":8})))
    def test_artifact_report_and_monitor(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rid="c"*32;folder=root/rid;adapter=folder/"output/adapter";adapter.mkdir(parents=True)
            (adapter/"adapter_model.safetensors").write_bytes(b"fixture-not-real-weights")
            (folder/"output/evaluation.json").write_text('{"before":{"eval_loss":2},"after":{"eval_loss":1}}')
            (folder/"job.json").write_text('{"private":"secret training data"}')
            write_json(folder/"status.json",{"id":rid,"status":"running"})
            write_json(folder/"progress.json",{"step":3,"total_steps":10})
            build_artifact(folder)
            worker=ThreadingHTTPServer(("127.0.0.1",0),handler(root,"x"*40))
            thread=threading.Thread(target=worker.serve_forever,daemon=True);thread.start()
            base=f"http://127.0.0.1:{worker.server_port}"
            def get(path,auth=True):
                headers={"Authorization":"Bearer "+("x"*40)} if auth else {}
                return urllib.request.urlopen(urllib.request.Request(base+path,headers=headers))
            try:
                self.assertEqual(json.load(get("/jobs/"+rid))["progress"]["step"],3)
                with self.assertRaises(urllib.error.HTTPError):get("/jobs/"+rid+"/artifact")
                write_json(folder/"status.json",{"id":rid,"status":"candidate_ready"})
                with self.assertRaises(urllib.error.HTTPError):get("/jobs/"+rid+"/artifact",False)
                self.assertEqual(json.load(get("/jobs/"+rid+"/report"))["after"]["eval_loss"],1)
                with zipfile.ZipFile(io.BytesIO(get("/jobs/"+rid+"/artifact").read())) as z:
                    manifest=json.loads(z.read("manifest.json"))
                    self.assertNotIn("job.json",z.namelist())
                    self.assertEqual(manifest["files"]["adapter/adapter_model.safetensors"],sha256(b"fixture-not-real-weights").hexdigest())
            finally:worker.shutdown();worker.server_close();thread.join()
    def test_merge_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);adapter=root/"adapter";adapter.mkdir()
            (root/"evaluation.json").write_text(json.dumps({"checkpoint":"owner/model","revision":"a"*40,"before":{"eval_loss":2},"after":{"eval_loss":1}}))
            (adapter/"adapter_config.json").write_text(json.dumps({"base_model_name_or_path":"owner/model","peft_type":"LORA"}))
            (adapter/"adapter_model.safetensors").write_bytes(b"test metadata only")
            self.assertEqual(inspect_candidate(root)[0],"owner/model")
            (adapter/"adapter_model.bin").write_bytes(b"unsafe")
            with self.assertRaises(ValueError):inspect_candidate(root)
    def test_api_benchmark_and_revision(self):
        class MockInference(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body=json.dumps({"choices":[{"message":{"content":"Expected" if req["model"]=="candidate" else "Wrong"}}]}).encode()
                self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);forge=create_server(root/"data",root/"models",0);mock=ThreadingHTTPServer(("127.0.0.1",0),MockInference)
            threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (forge,mock)]
            for t in threads:t.start()
            base=f"http://127.0.0.1:{forge.server_port}";url=f"http://127.0.0.1:{mock.server_port}"
            csrf=json.load(urllib.request.urlopen(base+"/api/session"))["csrf"]
            def post(route,data):
                return json.load(urllib.request.urlopen(urllib.request.Request(base+"/api/"+route,json.dumps(data).encode(),{"X-Forge-CSRF":csrf,"Content-Type":"application/json"})))
            try:
                p=post("new",{"name":"Test"})
                p=post("save",{**p,"examples":[{"prompt":"Question","answer":"Expected","split":"eval"}]})
                payload={"id":p["id"],"baseline":{"url":url,"model":"baseline"},"candidate":{"url":url,"model":"candidate"},"limit":1}
                with self.assertRaises(urllib.error.HTTPError):post("benchmark",payload)
                result=post("benchmark",{**payload,"approved":True})
                self.assertFalse(result["rows"][0]["baseline"]["exact_match"])
                self.assertTrue(result["rows"][0]["candidate"]["exact_match"])
                v=post("revisions/create",{"id":p["id"],"label":"v1","note":"reviewed"})
                self.assertEqual(post("revisions",{"id":p["id"]})["versions"][0]["id"],v["id"])
            finally:
                for s in (forge,mock):s.shutdown();s.server_close()
                for t in threads:t.join()
if __name__=="__main__":unittest.main()
