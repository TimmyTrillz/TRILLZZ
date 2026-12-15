import json,subprocess,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import autopilot
class HeartbeatTests(unittest.TestCase):
 def test_timeout_recorded_and_existing_work_still_reaches_pipeline(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);config=root/'config.json';runtime=root/'runtime';pending=root/'pending';pending.mkdir()
   config.write_text(json.dumps({'enabled':True,'max_consecutive_failures':2,'allowed_workers':[],'max_model_calls_per_day':None}))
   commands=[]
   def run(cmd,**kwargs):
    commands.append(cmd)
    if str(cmd[1]).endswith('orchestrator.py'):raise subprocess.TimeoutExpired(cmd,30)
    return SimpleNamespace(returncode=0,stdout='',stderr='')
   with patch.object(autopilot,'CONFIG',config),patch.object(autopilot,'RUNTIME',runtime),patch.object(autopilot,'PENDING',pending),patch.object(autopilot.subprocess,'run',side_effect=run):self.assertEqual(autopilot.run_once(),0)
   result=json.loads((runtime/'heartbeat.json').read_text());self.assertEqual(result['status'],'idle');self.assertIn('timed out',result['orchestrator_warning']);self.assertTrue(any(str(c[1]).endswith('testing_pipeline.py') for c in commands))
 def test_heartbeat_write_updates_timestamp(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'heartbeat.json';value={'timestamp':'old'};autopilot.write(path,value);self.assertNotEqual(json.loads(path.read_text())['timestamp'],'old')
if __name__=='__main__':unittest.main()
