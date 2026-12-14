#!/bin/bash
cd /root/stack
export XUI_DB_FOLDER=/root/stack/x-ui/db
mkdir -p "$XUI_DB_FOLDER"
if [ -n "$SECRETS_JSON" ]; then printf '%s' "$SECRETS_JSON" > secrets.json; fi
python3 refresh.py >> refresh.log 2>&1; date +%s > .last_refresh
# panel settings first run
if [ ! -f x-ui/db/x-ui.db ]; then
  python3 - << 'PY'
import json,subprocess,pathlib
sec=json.loads(pathlib.Path("secrets.json").read_text())
subprocess.run(["./x-ui","setting","-username",sec["panel_user"],"-password",sec["panel_pass"],
 "-port","2053","-listenIP","127.0.0.1","-webBasePath","/"+sec["panel_path"]+"/"],cwd="x-ui")
PY
fi
GOMAXPROCS=2 nohup ./sing-box run -c sing-box.json >> sing.log 2>&1 &
(cd x-ui && nohup ./x-ui >> ../xui.log 2>&1 &)
nohup python3 status.py >> status.log 2>&1 &
nohup python3 mux.py >> mux.log 2>&1 &
sleep 8
XUI_DB=/root/stack/x-ui/db/x-ui.db python3 sync_panel.py >> refresh.log 2>&1
while true; do
  pgrep -x sing-box >/dev/null || GOMAXPROCS=2 nohup ./sing-box run -c sing-box.json >> sing.log 2>&1 &
  pgrep -x x-ui >/dev/null || (cd x-ui && nohup ./x-ui >> ../xui.log 2>&1 &)
  pgrep -f "python3 status.py" >/dev/null || nohup python3 status.py >> status.log 2>&1 &
  pgrep -f "python3 mux.py" >/dev/null || nohup python3 mux.py >> mux.log 2>&1 &
  NOW=$(date +%s); LAST=$(cat .last_refresh 2>/dev/null || echo 0)
  if [ $((NOW-LAST)) -gt 21600 ]; then
    if python3 refresh.py >> refresh.log 2>&1; then
      date +%s > .last_refresh; pkill -x sing-box; sleep 2
      XUI_DB=/root/stack/x-ui/db/x-ui.db python3 sync_panel.py >> refresh.log 2>&1
    fi
  fi
  sleep 15
done
