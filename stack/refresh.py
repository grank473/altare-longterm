#!/usr/bin/env python3
import json,pathlib,re,urllib.request,datetime,sys
BASE=pathlib.Path(__file__).parent
SEC=json.loads((BASE/"secrets.json").read_text())
COUNTRIES=[("JP",4),("KR",4),("US",2),("TW",1),("TH",1),("VN",1),("RU",2),("DE",1),("GB",1)]
def fetch(cc):
    try:
        req=urllib.request.Request(f"https://gate.mfvpn46.de5.net/merged/{cc.lower()}.ovpn",headers={"User-Agent":"altare-longterm"})
        t=urllib.request.urlopen(req,timeout=30).read().decode(errors="ignore")
    except Exception as e:
        print(cc,"fetch err",e); return [],None
    nodes=[]
    for m in re.finditer(r"^# (\d+\.\d+\.\d+\.\d+) clean=(\d+) speed=(\d+)Mbps sessions=(\d+) (.+)$",t,re.M):
        nodes.append({"ip":m.group(1),"clean":int(m.group(2)),"speed":int(m.group(3)),"sessions":int(m.group(4)),"isp":m.group(5).strip()})
    remotes=[(m.group(1),int(m.group(2))) for m in re.finditer(r"^remote (\S+) (\d+)",t,re.M)]
    for n,r in zip(nodes,remotes): n["remote"]=r
    nodes=[n for n in nodes if "remote" in n]
    blocks={}
    for tag in ("ca","cert","key"):
        m=re.search(rf"<{tag}>\n(.*?)</{tag}>",t,re.S)
        if m: blocks[tag]=m.group(1)
    return nodes,(blocks or None)
def short_isp(s):
    s=re.sub(r"\b(Inc\.?|Corp\.?|Corporation|Co\.?,? ?Ltd\.?|LLC|Company|Communications|Telecom|Broadband|Internet|Network|Networks)\b","",s,flags=re.I)
    s=re.sub(r"[^A-Za-z0-9 ]"," ",s); s=" ".join(s.split())
    return (s.split()[0] if s else "home")[:14]
entries=[]; pool={}; blocks=None
for cc,cap in COUNTRIES:
    nodes,b=fetch(cc)
    pool[cc]=len(nodes)
    if b and not blocks: blocks=b
    # NTT/OPTAGE first, Chubu last (gate order already does this; keep stable)
    for i,n in enumerate(nodes[:cap]):
        rotated=nodes[i:]+nodes[:i]
        entries.append({"cc":cc,"name":f"{cc}-{short_isp(n['isp'])}-{i+1}","isp":n["isp"],"clean":n["clean"],
                        "speed":n["speed"],"sessions":n["sessions"],"expect_ip":n["ip"],
                        "remotes":[list(r["remote"]) for r in rotated[:3]]})
if not entries: print("NO ENTRIES, keep old config"); sys.exit(1)
if blocks:
    (BASE/"ca.crt").write_text(blocks["ca"]); (BASE/"client.crt").write_text(blocks["cert"]); (BASE/"client.key").write_text(blocks["key"])
# assign ports/paths
for i,e in enumerate(entries):
    e["idx"]=i; e["socks_port"]=7900+i; e["inbound_port"]=10101+i; e["ws_path"]=SEC["ws_paths"][i]
sg={"cc":"SG","name":"SG-direct","isp":"Servers.com Singapore","clean":None,"speed":None,"sessions":None,
    "expect_ip":None,"remotes":[],"idx":len(entries),"socks_port":None,"inbound_port":10101+len(entries),
    "ws_path":SEC["ws_paths"][len(entries)]}
all_entries=entries+[sg]
def endpoint(e):
    return {"type":"openvpn-client","tag":f"ovpn-{e['idx']}","mode":"tls","network":"tcp",
      "servers":[{"server":h,"server_port":p,"network":"tcp"} for h,p in e["remotes"]],
      "username":"vpn","password":"vpn","auth_retry":"nointeract",
      "data_ciphers":["AES-128-CBC"],"auth":"SHA1",
      "tls":{"certificate_path":str(BASE/"ca.crt"),"client_certificate_path":str(BASE/"client.crt"),
             "client_key_path":str(BASE/"client.key"),"version_min":"1.0"},
      "redirect_gateway":True}
sing={"log":{"level":"warn","timestamp":True},
 "dns":{"servers":[{"type":"tcp","tag":f"dns-{e['idx']}","server":"8.8.8.8","detour":f"ovpn-{e['idx']}"} for e in entries],
        "rules":[{"inbound":f"socks-{e['idx']}","server":f"dns-{e['idx']}"} for e in entries],
        "final":f"dns-{entries[0]['idx']}","strategy":"ipv4_only"},
 "endpoints":[endpoint(e) for e in entries],
 "inbounds":[{"type":"socks","tag":f"socks-{e['idx']}","listen":"127.0.0.1","listen_port":e["socks_port"]} for e in entries],
 "outbounds":[{"type":"direct","tag":"direct"}],
 "route":{"rules":[{"inbound":f"socks-{e['idx']}","outbound":f"ovpn-{e['idx']}"} for e in entries],
          "final":"direct","auto_detect_interface":True,"default_domain_resolver":f"dns-{entries[0]['idx']}"}}
(BASE/"sing-box.json").write_text(json.dumps(sing,indent=1))
meta={"generated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"pool":pool,
      "pool_total":sum(pool.values()),"entries":all_entries}
(BASE/"entries.json").write_text(json.dumps(meta,indent=1,ensure_ascii=False))
print("entries",len(all_entries),"pool",pool)
for e in all_entries: print(e["name"],e["expect_ip"],e["clean"],e["isp"])
