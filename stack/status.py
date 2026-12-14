#!/usr/bin/env python3
import json,pathlib,subprocess,threading,time,html
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
BASE=pathlib.Path(__file__).parent; SEC=json.loads((BASE/"secrets.json").read_text())
HOST=SEC["node_host"]
def meta():
    try: return json.loads((BASE/"entries.json").read_text())
    except Exception: return {"entries":[],"pool":{},"pool_total":0,"generated_at":""}
def exits():
    try: return json.loads((BASE/"exits.json").read_text())
    except Exception: return {}
def probe():
    while True:
        out={}
        for e in meta()["entries"]:
            cmd=["curl","-s","-m","15"]
            if e.get("socks_port"): cmd+=["--socks5-hostname",f"127.0.0.1:{e['socks_port']}"]
            cmd+=["http://ip-api.com/json/?fields=query,country,city,isp,proxy,hosting"]
            try:
                r=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
                out[e["name"]]=json.loads(r.stdout) if r.stdout.strip() else {"error":"empty"}
            except Exception as ex: out[e["name"]]={"error":str(ex)[:80]}
        (BASE/"exits.json").write_text(json.dumps(out,indent=1,ensure_ascii=False))
        time.sleep(600)
threading.Thread(target=probe,daemon=True).start()
def clash_yaml():
    m=meta(); lines=["mixed-port: 7890","allow-lan: false","mode: rule","log-level: info","proxies:"]
    for e in m["entries"]:
        lines.append(f'  - {{name: "{e["name"]}", type: vless, server: {HOST}, port: 443, uuid: {SEC["uuid"]}, network: ws, tls: true, udp: true, servername: {HOST}, ws-opts: {{path: "{e["ws_path"]}", headers: {{Host: {HOST}}}}}}}')
    names=[e["name"] for e in m["entries"]]
    bycc={}
    for e in m["entries"]: bycc.setdefault(e["cc"],[]).append(e["name"])
    lines.append("proxy-groups:")
    lines.append(f'  - {{name: AltareLongterm, type: select, proxies: [{", ".join(names)}]}}')
    for cc,ns in bycc.items():
        if len(ns)>1: lines.append(f'  - {{name: {cc}, type: url-test, url: "http://www.gstatic.com/generate_204", interval: 300, proxies: [{", ".join(ns)}]}}')
    lines += ["rules:","  - MATCH,AltareLongterm",""]
    return "\n".join(lines)
def vless_links():
    return "\n".join(f'vless://{SEC["uuid"]}@{HOST}:443?encryption=none&security=tls&sni={HOST}&type=ws&host={HOST}&path={e["ws_path"]}#{e["name"]}' for e in meta()["entries"])+"\n"
def status_html():
    m=meta(); ex=exits()
    rows=""
    for e in m["entries"]:
        x=ex.get(e["name"],{})
        exit_s=f'{x.get("query","-")} {x.get("city","")} {x.get("isp","")}' if x.get("query") else html.escape(str(x.get("error","probing")))
        home="住宅" if x.get("query") and not x.get("proxy") and not x.get("hosting") else ("机房" if x.get("hosting") else "-")
        rows+=f'<tr><td>{html.escape(e["name"])}</td><td>{e.get("clean") or "-"}</td><td>{html.escape(str(e.get("isp") or ""))}</td><td>{html.escape(exit_s)}</td><td>{home}</td></tr>'
    pool=" · ".join(f'{k} {v}' for k,v in m["pool"].items() if v)
    return f'''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Altare 长期家宽节点</title><style>body{{font-family:system-ui;background:#111;color:#eee;margin:16px}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{border-bottom:1px solid #333;padding:6px;text-align:left}}</style>
<h2>家宽节点列表（Aimili 式）</h2><p>gate 池 clean≥90 干净节点共 {m["pool_total"]} 个：{pool}<br>订阅条目 {len(m["entries"])} 个 · 池数据 {m["generated_at"]} · 每 6 小时刷新</p>
<table><tr><th>条目</th><th>clean</th><th>运营商</th><th>当前出口</th><th>属性</th></tr>{rows}</table>'''
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send_body(self,body,ctype="text/plain; charset=utf-8"):
        b=body.encode(); self.send_response(200); self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p=self.path.split("?")[0]
        if p==f'/{SEC["sub_path"]}/clash.yaml': self.send_body(clash_yaml(),"text/yaml; charset=utf-8")
        elif p==f'/{SEC["sub_path"]}/vless.txt': self.send_body(vless_links())
        elif p==f'/{SEC["status_token"]}': self.send_body(status_html(),"text/html; charset=utf-8")
        elif p==f'/{SEC["status_token"]}.json':
            m=meta(); self.send_body(json.dumps({"pool":m["pool"],"pool_total":m["pool_total"],
                "generated_at":m["generated_at"],"entries":m["entries"],"exits":exits()},indent=1,ensure_ascii=False),"application/json")
        elif p=="/health": self.send_body("ok")
        else:
            self.send_response(404); self.send_header("Content-Length","0"); self.end_headers()
ThreadingHTTPServer(("127.0.0.1",18080),H).serve_forever()
