#!/usr/bin/env python3
import socket,threading,json,pathlib,os
SEC=json.loads(pathlib.Path(__file__).parent/"secrets.json".read_text())
MAIN_PORT=int(os.environ.get('PORT','8080')); SSH_PORT=2222; STATUS_PORT=18080; PANEL_PORT=2053
def routes():
    r={}
    try:
        meta=json.loads(pathlib.Path(__file__).parent/"entries.json".read_text())
        for e in meta["entries"]: r[e["ws_path"]]=e["inbound_port"]
    except Exception: pass
    return r
def pipe(a,b):
    try:
        while True:
            d=a.recv(65536)
            if not d: break
            b.sendall(d)
    except Exception: pass
    try: b.shutdown(socket.SHUT_WR)
    except Exception: pass
def forward(c,port,first=b""):
    try: up=socket.create_connection(("127.0.0.1",port),timeout=15)
    except Exception: c.close(); return
    if first: up.sendall(first)
    c.settimeout(None); up.settimeout(None)
    threading.Thread(target=pipe,args=(c,up),daemon=True).start(); pipe(up,c)
def handle(c):
    try:
        c.settimeout(20); buf=b""
        while len(buf)<8192 and b"\r\n\r\n" not in buf and not buf.startswith(b"SSH-"):
            chunk=c.recv(4096)
            if not chunk: c.close(); return
            buf+=chunk
            if buf.startswith(b"SSH-"): break
        if buf.startswith(b"SSH-"): forward(c,SSH_PORT,buf); return
        line=buf.split(b"\r\n")[0].decode(errors="ignore"); parts=line.split(" ")
        path=parts[1].split("?")[0] if len(parts)>1 else "/"
        r=routes()
        if path in r: forward(c,r[path],buf)
        elif path.startswith("/"+SEC["panel_path"]): forward(c,PANEL_PORT,buf)
        else: forward(c,STATUS_PORT,buf)
    except Exception:
        try: c.close()
        except Exception: pass
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
s.bind(("0.0.0.0",MAIN_PORT)); s.listen(256); print("mux",MAIN_PORT,flush=True)
while True:
    c,_=s.accept(); threading.Thread(target=handle,args=(c,),daemon=True).start()
