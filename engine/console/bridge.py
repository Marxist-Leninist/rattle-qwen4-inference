#!/usr/bin/env python3
"""Serve a loopback GUI for a configured native Rattle forward executable."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import select
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
REFERENCE_PROFILE = "ggml-cpu-59b7165-avx2-fma-diagnostic"
PORTABLE_PROFILE = "ggml-cpu-59b7165-avx2-fma-portable-math"
VERIFIED_BINARY = "1c49dcf09b0fb6128ad6de604869289d19eccfe87ed2b563ab75a0e55af8248b"
# Ignore timings and counters for admission (they are only native diagnostic metadata).
TOKEN_LINE = re.compile(rb"next (\d{1,6}) (\d{1,6})(?:\s+.*)?$")
VOCAB_BOUND = 248320

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def setup(self):
        self.request.settimeout(5)
        super().setup()
    def valid_host(self):
        return self.headers.get("Host") == self.server.host
    def headers_for(self, status, mime, length=None):
        self.send_response(status)
        for key, value in {
            "Content-Type": mime, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer"
        }.items():
            self.send_header(key, value)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()
    def reply(self, code, data):
        body=json.dumps(data,separators=(",",":")).encode()
        self.headers_for(code,"application/json",len(body))
        self.wfile.write(body)
    def event(self, kind, **kwargs):
        event=json.dumps(dict(type=kind,**kwargs),separators=(",",":")).encode()+b"\n"
        self.wfile.write(event)
        self.wfile.flush()
    def do_GET(self):
        if not self.valid_host():
            return self.reply(403,{"ready":False})
        if self.path == "/api/status":
            return self.reply(200,{"ready":True,"binary_matches_verified":self.server.verified})
        if self.path in ("/","/index.html"):
            body=(ROOT / "index.html").read_bytes()
            self.headers_for(200,"text/html; charset=utf-8",len(body))
            self.wfile.write(body)
            return
        self.reply(404,{"error":"Not found."})
    def do_POST(self):
        if self.path != "/api/generate" or not self.valid_host() or self.headers.get("Origin") != "http://"+self.server.host:
            return self.reply(403,{"error":"Local origin required."})
        if self.headers.get_content_type()!="application/json":
            return self.reply(415,{"error":"JSON required."})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=256:
                raise ValueError()
            req=json.loads(self.rfile.read(size))
            if type(req)!=dict or set(req)!={"tokens","limit"}:
                raise ValueError()
            tokens=req["tokens"]; limit=req["limit"]
            if type(tokens)!=list or not 1<=len(tokens)<=8 or any(type(t)!=int or not 0<=t<VOCAB_BOUND for t in tokens):
                raise ValueError()
            if type(limit)!=int or not 1<=limit<=4:
                raise ValueError()
        except (ValueError, OSError, UnicodeError):
            return self.reply(400,{"error":"Use 1–8 input IDs and request 1–4 output IDs."})
        if not self.server.running.acquire(blocking=False):
            return self.reply(409,{"error":"Inference already running."})
        try:
            self.headers_for(200,"application/x-ndjson")
            self.generate(tokens,limit)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        finally:
            self.server.running.release()
    def generate(self,tokens,limit):
        a=self.server.config
        env={**os.environ,"Q4_ARITHMETIC_PROFILE":self.server.profile,"Q4_THREADS":str(a.threads)}
        command=[str(a.engine),str(a.shard1),str(a.shard2),"-",str(limit),*map(str,tokens)]
        child=None
        try:
            # No shell, no prompt logging, no trace dumping, no credentials or external API.
            child=subprocess.Popen(command,cwd=a.engine.parent,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
            started=time.monotonic()
            continue_at=started+2
            deadline=started+a.timeout
            buf=b""
            n=0
            self.event("started")
            while True:
                now=time.monotonic()
                if now>=deadline:
                    self.event("error", reason="time_limit")
                    return
                if now>=continue_at:
                    self.event("waiting")
                    continue_at=now+2
                socket_ready,_,_=select.select([self.connection,child.stdout],[],[],min(continue_at-now,deadline-now))
                if self.connection in socket_ready:
                    # The frontend sends one request and uses no pipelining. Any
                    # additional bytes or FIN mean this run should disengage.
                    return
                if child.stdout not in socket_ready:
                    continue
                new=os.read(child.stdout.fileno(),8192)
                if not new:
                    if child.wait(timeout=2)==0 and n==limit:
                        self.event("done")
                    else:
                        self.event("error",reason="native_engine")
                    return
                buf+=new
                while b"\n" in buf:
                    line,buf=buf.split(b"\n",1)
                    if not line.startswith(b"next "):
                        continue
                    m=TOKEN_LINE.fullmatch(line)
                    if not m:
                        self.event("error",reason="native_protocol")
                        return
                    pos,tok=map(int,m.groups())
                    if not(len(tokens)-1+n==pos and tok<VOCAB_BOUND and n<limit):
                        self.event("error",reason="native_sequence")
                        return
                    n+=1
                    self.event("token",position=pos,token=tok)
                if len(buf)>16384:
                    self.event("error",reason="native_protocol")
                    return
        except OSError:
            self.event("error",reason="native_start")
        except subprocess.TimeoutExpired:
            self.event("error",reason="native_protocol")
        finally:
            if child is not None and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()

def configuration():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",type=pathlib.Path,required=True)
    p.add_argument("--shard1",type=pathlib.Path,required=True)
    p.add_argument("--shard2",type=pathlib.Path,required=True)
    p.add_argument("--port",type=int,default=0)
    p.add_argument("--threads",type=int,choices=range(1,9),default=4)
    p.add_argument("--timeout",type=int,default=1200)
    a=p.parse_args()
    if sys.platform!="linux" or not 10<=a.timeout<=3600 or not 0<=a.port<=65535:
        p.error("Requires Linux, a 10–3600 second native deadline, and a valid port.")
    for name in ("engine","shard1","shard2"):
        f=getattr(a,name).resolve()
        if not f.is_file():
            p.error("Missing local file for "+name)
        setattr(a,name,f)
    if not os.access(a.engine,os.X_OK) or a.shard1==a.shard2:
        p.error("Use an executable and two different GGUF shards.")
    for f in (a.shard1,a.shard2):
        with f.open("rb") as src:
            if src.read(4)!=b"GGUF":
                p.error("Expected a GGUF header in both shard files.")
    return a

def main():
    a=configuration()
    with a.engine.open("rb") as f:
        verified=hashlib.file_digest(f,"sha256").hexdigest()==VERIFIED_BINARY
    with ThreadingHTTPServer(("127.0.0.1",a.port),Handler) as s:
        s.config=a
        s.verified=verified
        s.profile=REFERENCE_PROFILE if verified else PORTABLE_PROFILE
        s.running=threading.Lock()
        s.host="127.0.0.1:"+str(s.server_port)
        print("http://"+s.host,flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
