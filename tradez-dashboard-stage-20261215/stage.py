from pathlib import Path
import sys
s = Path(__file__).parent
def patch(name, replacements):
    original = (s/(name+".before")).read_text(encoding="utf-8")
    for old,new in replacements:
        assert original.count(old)==1, (name,old)
        original=original.replace(old,new,1)
    (s/name).write_text(original,encoding="utf-8")
patch("control_room_sync.py", [
 ("import json\n", "import json\nimport os\nimport tempfile\nfrom offline_dashboard import offline_status\n"),
 (" DASH.write_text(json.dumps({'mode':", " payload = {'offline_research':offline_status(ROOT,h),'mode':"),
 ("},indent=2)+'\\n',encoding='utf-8')", "}\n with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=DASH.parent,delete=False) as f:\n  json.dump(payload,f,indent=2)\n  f.write('\\n')\n  tmp=Path(f.name)\n try:\n  os.replace(tmp,DASH)\n finally:\n  tmp.unlink(missing_ok=True)")])
patch("autopilot.py", [
 ("        write(RUNTIME / \"heartbeat.json\", heartbeat)\n    heartbeat['status']", "        write(RUNTIME / \"heartbeat.json\", heartbeat)\n        try:\n            subprocess.run([sys.executable, '-B', str(ROOT / 'workers' / 'control_room_sync.py')],\n                           cwd=ROOT, capture_output=True, text=True, timeout=30, check=True)\n        except (OSError, subprocess.SubprocessError):\n            heartbeat['dashboard_publish'] = 'FAILED'\n            write(RUNTIME / 'heartbeat.json', heartbeat)\n    heartbeat['status']")])
patch("operations.js",[
 (" async function load(){", (s/"snippet.js").read_text(encoding="utf-8")+"\n async function load(){"),
 ("render(s);const b=", "render(s);renderOffline(s);const b="),
 ("Keep processing the ${pending.length} queued research and review tasks.", "${s.offline_research?.global_dispatch_enabled===false?'Paid dispatch is paused. Offline research uses its separate approved queue.':pending.length+' legacy tasks listed; see worker status for execution.'}"),
 ("Unlock backtests only after the multi-pair price package passes its evidence gate.", "Backtests require approved data, a reviewed strategy, and an allocated trial.")])