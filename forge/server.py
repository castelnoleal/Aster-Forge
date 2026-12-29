"""Local, single-user Forge web service. No cloud deployment or automatic GPU work."""
import argparse
import getpass
import time
import io
import json
import re
import secrets
import shutil
import urllib.request
import urllib.parse
import urllib.error
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .core import Store, new_profile, normalize, job, dataset, import_dataset, prompt_context, model_path, model_info

WEB = Path(__file__).resolve().parent.parent / "web"
MAX_BODY = 8_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Redirect refused")

def service_request(base, route, token="", data=None, local_only=False):
    parsed = urllib.parse.urlsplit(base)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("","/"):
        raise ValueError("Use a root service URL without credentials or a path")
    local = parsed.hostname in ("127.0.0.1","localhost","::1")
    if (local_only and not local) or parsed.scheme not in (("http","https") if local else ("https",)) or not parsed.hostname:
        raise ValueError("Use HTTPS for a remote worker or HTTP(S) for loopback")
    headers = {"Content-Type":"application/json","Accept":"application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(base.rstrip("/") + route, None if data is None else json.dumps(data).encode(), headers)
    return req

def request_json(base, route, token="", data=None, local_only=False):
    req=service_request(base,route,token,data,local_only)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as response:
            raw = response.read(MAX_BODY+1)
            if len(raw) > MAX_BODY: raise ValueError("Service response too large")
            return json.loads(raw)
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Service request failed; check the endpoint, credentials and connectivity") from None

def create_server(data_dir, models, port=8765, passphrase=None):
    data_dir = Path(data_dir).resolve()
    store = Store(data_dir / "forge.sqlite",passphrase)
    models = Path(models).resolve()
    models.mkdir(mode=0o700, parents=True, exist_ok=True)
    csrf = secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def trusted(self):
            host = self.headers.get("Host","")
            expected = {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}
            if host not in expected:
                self.reply(403, {"error":"Local Forge only"}); return False
            origin = self.headers.get("Origin")
            if origin and origin not in {"http://"+h for h in expected}:
                self.reply(403, {"error":"Origin refused"}); return False
            return True
        def reply(self, code, value):
            raw = json.dumps(value, ensure_ascii=False).encode()
            self.send(code,"application/json; charset=utf-8",raw)
        def send(self, code, mime, content, filename=None):
            self.send_response(code)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(content)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'self'; connect-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            if filename: self.send_header("Content-Disposition",f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(content)
        def do_GET(self):
            if not self.trusted(): return
            route = urllib.parse.urlsplit(self.path).path
            try:
                if route in ("/","/app.js","/style.css"):
                    file = WEB / ({"/":"index.html"}.get(route,route[1:]))
                    mime = {".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8"}[file.suffix]
                    return self.send(200,mime,file.read_bytes())
                if route == "/api/session": return self.reply(200,{"csrf":csrf,"encrypted":bool(store.vault)})
                if route == "/api/profiles": return self.reply(200,store.list())
                if route == "/api/models":
                    return self.reply(200,[model_info(models,p.name) for p in sorted(models.iterdir()) if not p.is_symlink() and p.is_file() and p.suffix.lower() in (".gguf",".safetensors",".litertlm",".task")])
                return self.reply(404,{"error":"Not found"})
            except (ValueError, KeyError, OSError): self.reply(400,{"error":"Unable to read requested item"})
        def do_POST(self):
            if not self.trusted(): return
            if not secrets.compare_digest(self.headers.get("X-Forge-CSRF",""),csrf):
                return self.reply(403,{"error":"Session token required"})
            try:
                size = int(self.headers.get("Content-Length","0"))
                if not 0 < size <= MAX_BODY: raise ValueError("Request exceeds size limit")
                d = json.loads(self.rfile.read(size))
                if not isinstance(d,dict): raise ValueError("Invalid request")
                route = self.path
                if route == "/api/save": return self.reply(200,store.save(d))
                if route == "/api/new": return self.reply(200,store.save(new_profile(d.get("name",""),d.get("purpose",""))))
                if route == "/api/import":
                    p = d.get("profile",d)
                    return self.reply(200,store.save(p,imported=True))
                if route == "/api/delete":
                    store.delete(d["id"]); return self.reply(200,{"ok":True})
                if route == "/api/dataset/import": return self.reply(200,import_dataset(d["text"],d["split"]))
                if route == "/api/model/export":
                    path = model_path(models,d["name"])
                    self.send_response(200)
                    self.send_header("Content-Type","application/octet-stream")
                    self.send_header("Content-Length",str(path.stat().st_size))
                    self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+urllib.parse.quote(path.name,safe=""))
                    self.send_header("Cache-Control","no-store"); self.end_headers()
                    with path.open("rb") as f: shutil.copyfileobj(f,self.wfile)
                    return
                if route == "/api/model/discover":
                    repo = d.get("checkpoint", "")
                    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*", repo):
                        raise ValueError("Enter the original Hugging Face owner/model repository")
                    model = request_json("https://huggingface.co", "/api/models/" + repo)
                    return self.reply(200, {"checkpoint": repo, "revision": model.get("sha", ""),
                        "license": (model.get("cardData") or {}).get("license", "unverified"),
                        "source": "https://huggingface.co/" + repo, "gated": model.get("gated", False),
                        "pipeline": model.get("pipeline_tag", "")})
                if route in ("/api/worker/report","/api/worker/artifact"):
                    if not re.fullmatch("[a-f0-9]{32}",d["job_id"]): raise ValueError("Invalid job ID")
                    path="/jobs/"+d["job_id"]+("/report" if route.endswith("report") else "/artifact")
                    if route.endswith("report"): return self.reply(200,request_json(d["url"],path,d["token"]))
                    req=service_request(d["url"],path,d["token"])
                    with urllib.request.build_opener(NoRedirect()).open(req,timeout=60) as response:
                        length=int(response.headers.get("Content-Length","0"))
                        if response.headers.get_content_type()!="application/zip" or not 0<length<=2_100_000_000:
                            raise ValueError("Invalid candidate artifact response")
                        self.send_response(200)
                        self.send_header("Content-Type","application/zip")
                        self.send_header("Content-Length",str(length))
                        self.send_header("Content-Disposition","attachment; filename=forge-candidate.zip")
                        self.send_header("Cache-Control","no-store")
                        self.end_headers()
                        remaining=length
                        while remaining:
                            chunk=response.read(min(65536,remaining))
                            if not chunk: break
                            self.wfile.write(chunk); remaining-=len(chunk)
                        return
                if route == "/api/worker/status":
                    if not re.fullmatch("[a-f0-9]{32}",d["job_id"]): raise ValueError("Invalid job ID")
                    return self.reply(200,request_json(d["url"],"/jobs/"+d["job_id"],d["token"]))
                if route == "/api/worker/health": return self.reply(200,request_json(d["url"],"/health",d["token"]))
                p = store.get(d["id"])
                if route == "/api/dataset/export": return self.send(200,"application/x-ndjson",dataset(p,d["split"]).encode(),"dataset-"+d["split"]+".jsonl")
                if route == "/api/job": return self.reply(200,job(p,d.get("settings")))
                if route == "/api/revisions": return self.reply(200,store.revisions(p["id"]))
                if route == "/api/revisions/create":
                    return self.reply(201,store.create_revision(p["id"],d["label"],d.get("note",""),d.get("report")))
                if route == "/api/revisions/restore":
                    return self.reply(200,store.restore_revision(p["id"],d["version"],d.get("approved")))
                if route == "/api/benchmark":
                    if d.get("approved") is not True: raise ValueError("Confirm evaluation execution")
                    examples=[e for e in p["examples"] if e["split"]=="eval"]
                    limit=d.get("limit",3)
                    if type(limit) is not int or not 1<=limit<=5 or not examples: raise ValueError("Select 1–5 held-out examples")
                    rows=[]
                    for e in examples[:limit]:
                        context=prompt_context(p,e["prompt"])
                        row={"prompt":e["prompt"],"expected":e["answer"]}
                        for kind in ("baseline","candidate"):
                            endpoint=d[kind]
                            started=time.monotonic()
                            result=request_json(endpoint["url"],"/v1/chat/completions",data={"model":endpoint["model"],"messages":[{"role":"system","content":context["context"]},{"role":"user","content":context["question"]}],"stream":False,"max_tokens":800},local_only=True)
                            text=result["choices"][0]["message"]["content"]
                            row[kind]={"text":text,"latency_ms":round((time.monotonic()-started)*1000),"exact_match":text.strip().casefold()==e["answer"].strip().casefold()}
                        rows.append(row)
                    return self.reply(200,{"rows":rows,"note":"Exact match is a narrow mechanical metric; inspect responses manually."})
                if route == "/api/worker/submit":
                    if d.get("approved") is not True: raise ValueError("Explicit data-transfer approval required")
                    return self.reply(201,request_json(d["url"],"/jobs",d["token"],job(p,d.get("settings"))))
                if route == "/api/context": return self.reply(200,prompt_context(p,d["question"]))
                if route == "/api/chat":
                    context = prompt_context(p,d["question"])
                    result = request_json(d["url"],"/v1/chat/completions",data={"model":d["model"],"messages":[{"role":"system","content":context["context"]},{"role":"user","content":context["question"]}],"stream":False,"max_tokens":800},local_only=True)
                    return self.reply(200,{"text":result["choices"][0]["message"]["content"],"sources":context["sources"]})
                if route == "/api/package":
                    manifest = {"schema":1,"type":"aster-private-ai","profile":{**p,"jobs":[],"model_file":""}}
                    out = io.BytesIO()
                    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
                        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
                        z.writestr("train.jsonl",dataset(p,"train")); z.writestr("evaluation.jsonl",dataset(p,"eval"))
                        z.writestr("MODEL-NOTICE.txt","Base model and original license not bundled. Verify rights and include applicable notices before distribution. Data is unencrypted.")
                    return self.send(200,"application/zip",out.getvalue(),"aster-private-ai.zip")
                self.reply(404,{"error":"Not found"})
            except (ValueError, KeyError, TypeError, AttributeError, OSError, IndexError) as e:
                try: self.reply(400,{"error":str(e) if isinstance(e,ValueError) else "Invalid or unavailable item"})
                except (BrokenPipeError,ConnectionResetError): pass
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data",default=".forge-data")
    parser.add_argument("--models",default="models")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--encrypted",action="store_true",help="Prompt for local vault passphrase")
    args = parser.parse_args()
    server = create_server(args.data,args.models,args.port,getpass.getpass("Forge vault passphrase: ") if args.encrypted else None)
    print(f"Aster Forge: http://127.0.0.1:{server.server_port}",flush=True)
    server.serve_forever()
if __name__=="__main__": main()
