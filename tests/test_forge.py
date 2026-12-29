import io
import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer
from forge.core import Store, new_profile, job, dataset, import_dataset, prompt_context, model_info
from forge.server import create_server
from forge.worker import handler

class ForgeTests(unittest.TestCase):
    def test_store_and_job(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)/"data.sqlite")
            p=new_profile("Retail AI","Inventory")
            p.update(checkpoint="owner/model",revision="a"*40,examples=[
                {"prompt":"Stock","answer":"Five","split":"train"},
                {"prompt":"Report","answer":"Summary","split":"train"},
                {"prompt":"Supplier","answer":"Check","split":"eval"}])
            p=s.save(p)
            self.assertEqual(s.get(p["id"])["name"],"Retail AI")
            self.assertEqual(len(job(p)["evaluation"]),1)
            self.assertEqual(len(import_dataset(dataset(p,"train"),"train")),2)
            p["examples"].append({"prompt":"stock","answer":"Six","split":"eval"})
            with self.assertRaises(ValueError): s.save(p)
            s.delete(p["id"])
            self.assertEqual(s.list(),[])
    def test_context(self):
        p=new_profile("AI")
        p["knowledge"]=[{"title":"Inventory","text":"Stock quantity"}, {"title":"Weather","text":"Rain"}]
        self.assertEqual(prompt_context(p,"Stock report")["sources"],["Inventory"])
    def test_file_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"test.gguf").write_bytes(b"GGUF")
            self.assertTrue(model_info(root,"test.gguf")["gguf_header"])
            with self.assertRaises(ValueError): model_info(root,"../test.gguf")
            (root/"link.gguf").symlink_to(root/"test.gguf")
            with self.assertRaises(ValueError): model_info(root,"link.gguf")
    def test_http_and_worker(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            server=create_server(root/"data",root/"models",0)
            queue=root/"jobs";queue.mkdir()
            token="b"*40
            worker=ThreadingHTTPServer(("127.0.0.1",0),handler(queue,token))
            threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (server,worker)]
            for t in threads:t.start()
            base=f"http://127.0.0.1:{server.server_port}"
            worker_url=f"http://127.0.0.1:{worker.server_port}"
            def get(path): return urllib.request.urlopen(base+path)
            csrf=json.load(get("/api/session"))["csrf"]
            def post(path,body,auth=True):
                headers={"Content-Type":"application/json"}
                if auth: headers["X-Forge-CSRF"]=csrf
                return urllib.request.urlopen(urllib.request.Request(base+"/api/"+path,json.dumps(body).encode(),headers))
            try:
                self.assertIn(b"Aster Forge",get("/").read())
                with self.assertRaises(urllib.error.HTTPError) as e:post("new",{"name":"test"},False)
                self.assertEqual(e.exception.code,403)
                req=urllib.request.Request(base+"/api/profiles",headers={"Origin":"https://evil.example"})
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
                self.assertEqual(e.exception.code,403)
                p=json.load(post("new",{"name":"Aster test"}))
                p.update(checkpoint="owner/model",revision="b"*40,examples=[
                    {"prompt":"a","answer":"one","split":"train"},
                    {"prompt":"b","answer":"two","split":"train"},
                    {"prompt":"c","answer":"three","split":"eval"}])
                p=json.load(post("save",p))
                with self.assertRaises(urllib.error.HTTPError):post("worker/submit",{"id":p["id"],"url":worker_url,"token":token})
                self.assertEqual(list(queue.iterdir()),[])
                req={"id":p["id"],"url":worker_url,"token":token,"approved":True}
                receipt=json.load(post("worker/submit",req))
                self.assertEqual(json.load(post("worker/status",{**req,"job_id":receipt["id"]}))["status"],"queued")
                self.assertFalse((queue/receipt["id"]/"output").exists())
                pkg=zipfile.ZipFile(io.BytesIO(post("package",{"id":p["id"]}).read()))
                self.assertEqual(json.loads(pkg.read("manifest.json"))["profile"]["name"],p["name"])
                self.assertIn("train.jsonl",pkg.namelist())
                (root/"models"/"sample.gguf").write_bytes(b"GGUF-test")
                self.assertEqual(post("model/export",{"name":"sample.gguf"}).read(),b"GGUF-test")
                self.assertEqual(len(json.load(get("/api/profiles"))),1)
            finally:
                for s in (server,worker):s.shutdown();s.server_close()
                for t in threads:t.join()
if __name__=="__main__":unittest.main()
