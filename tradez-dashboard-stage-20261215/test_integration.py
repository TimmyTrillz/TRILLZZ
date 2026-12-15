from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import importlib.util, json, sys
spec=importlib.util.spec_from_file_location("autopilot_live_source",sys.argv[1])
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with TemporaryDirectory() as t:
    root=Path(t)
    config=root/"autopilot.json"
    config.write_text('{"enabled":false,"max_consecutive_failures":3}',encoding="utf-8")
    called=[]
    def run(argv,**kwargs):
        name=Path(argv[argv.index("-B")+1] if "-B" in argv else argv[1]).name
        called.append(name)
        if name=="control_room_sync.py":
            h=json.loads((root/"heartbeat.json").read_text(encoding="utf-8"))
            assert h["offline_handoff"]["status"]=="EMPTY" and h["enabled"] is False
        assert "--allow-api" not in argv
        from subprocess import CompletedProcess
        return CompletedProcess(argv,0,'{"mode":"HANDOFF_ONLY","status":"EMPTY","actions":[],"model_calls":0}','')
    with patch.object(m,"ROOT",root),patch.object(m,"RUNTIME",root),patch.object(m,"CONFIG",config),patch.object(m.subprocess,"run",run):
        assert m.run_once()==0
    assert called==["offline_handoff.py","control_room_sync.py","orchestrator.py","testing_pipeline.py"],called
    assert json.loads((root/"heartbeat.json").read_text(encoding="utf-8"))["status"]=="circuit_breaker"
print("PASS: installed autopilot entrypoint calls local dashboard with dispatch off; replay/other subprocesses replaced by fixtures")