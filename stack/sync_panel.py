#!/usr/bin/env python3
import json,os,urllib.request,urllib.parse,http.cookiejar,pathlib,re,sys
BASE=pathlib.Path(__file__).parent; SEC=json.loads((BASE/"secrets.json").read_text())
meta=json.loads((BASE/"entries.json").read_text()); entries=meta["entries"]
base=f"http://127.0.0.1:2053/{SEC['panel_path']}"
cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def csrf():
    html=op.open(base+"/",timeout=20).read().decode()
    m=re.search(r'csrf-token" content="([^"]+)"',html); return m.group(1) if m else ""
def req(method,path,data=None):
    h={"X-CSRF-Token":csrf()}
    r=urllib.request.Request(base+path,data=urllib.parse.urlencode(data).encode() if data is not None else None,headers=h,method=method)
    try:
        with op.open(r,timeout=30) as resp: return resp.status,resp.read().decode()
    except Exception as e: return getattr(e,"code",0),(e.read().decode()[:400] if hasattr(e,"read") else str(e))
print("login",req("POST","/login",{"username":SEC["panel_user"],"password":SEC["panel_pass"]})[0])
s,body=req("GET","/panel/api/inbounds/list")
existing={}
try:
    for ib in json.loads(body).get("obj") or []: existing[ib["port"]]=ib
except Exception as e: print("list parse",e,body[:200])
want={e["inbound_port"]:e for e in entries}
for port,ib in existing.items():
    if port not in want:
        print("del",port,req("POST",f"/panel/api/inbounds/del/{ib['id']}",{})[0])
for e in entries:
    settings={"clients":[{"id":SEC["uuid"],"flow":"","email":e["name"].lower()+"@altare","limitIp":0,"totalGB":0,"expiryTime":0,"enable":True,"tgId":"","subId":SEC["sub_path"],"reset":0}],"decryption":"none","fallbacks":[]}
    stream={"network":"ws","security":"none","wsSettings":{"acceptProxyProtocol":False,"path":e["ws_path"],"host":"","headers":{}}}
    data={"up":0,"down":0,"total":0,"remark":e["name"],"enable":"true","expiryTime":0,"listen":"127.0.0.1",
          "port":e["inbound_port"],"protocol":"vless","settings":json.dumps(settings),
          "streamSettings":json.dumps(stream),
          "sniffing":json.dumps({"enabled":True,"destOverride":["http","tls","quic"],"metadataOnly":False,"routeOnly":False})}
    if e["inbound_port"] in existing:
        ib=existing[e["inbound_port"]]
        print("upd",e["name"],req("POST",f"/panel/api/inbounds/update/{ib['id']}",data)[0])
    else:
        print("add",e["name"],req("POST","/panel/api/inbounds/add",data)[0])
# xray template routing
s,body=req("GET","/panel/api/xray/getDefaultJsonConfig"); cfg=json.loads(body)["obj"]
cfg["outbounds"]=[{"tag":f"out-{e['idx']}","protocol":"socks","settings":{"servers":[{"address":"127.0.0.1","port":e["socks_port"]}]}} if e.get("socks_port")
                  else {"tag":f"out-{e['idx']}","protocol":"freedom","settings":{}} for e in entries]
cfg["outbounds"]+=[{"tag":"direct","protocol":"freedom","settings":{}},{"tag":"blocked","protocol":"blackhole","settings":{}}]
routing=cfg.get("routing") or {"domainStrategy":"AsIs","rules":[]}
routing["rules"]=[{"type":"field","inboundTag":["api"],"outboundTag":"api"}]+[
  {"type":"field","inboundTag":[f"in-{e['inbound_port']}-tcp"],"outboundTag":f"out-{e['idx']}"} for e in entries]
cfg["routing"]=routing
import sqlite3
con=sqlite3.connect(os.environ.get("XUI_DB",str(BASE/"x-ui"/"db"/"x-ui.db")))
con.execute("DELETE FROM settings WHERE key='xrayTemplateConfig'")
con.execute("INSERT INTO settings(key,value) VALUES('xrayTemplateConfig',?)",(json.dumps(cfg),)); con.commit()
print("template db written; restart xray",req("POST","/panel/api/server/restartXrayService",{})[0])
