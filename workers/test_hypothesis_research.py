import json,tempfile,unittest
from pathlib import Path
import hypothesis_research as h
class HypothesisResearchTests(unittest.TestCase):
 def test_queue_and_block_unformalized_proposal(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);first=h.run(root);self.assertEqual(first['pending'],1)
   task=root/'queue/pending/HYP-FX-0001.json';completed=root/'queue/completed'/task.name;completed.write_bytes(task.read_bytes());task.unlink()
   capture=root/'evidence/controller/HYP-FX-0001-dispatch.json';capture.parent.mkdir(parents=True)
   proposal={k:'Specific rule text here' for k in h.FIELDS}
   capture.write_text(json.dumps({'decision':'MODEL_RESPONSE_CAPTURED','response':{'content':[{'type':'text','text':json.dumps(proposal)}]}}))
   status=h.run(root);record=json.loads((root/'evidence/hypotheses/HYP-FX-0001.json').read_text())
   self.assertEqual(status['pending'],0);self.assertEqual(record['decision'],'NO_GO');self.assertEqual(record['state'],'BLOCKED_RULE_FORMALIZATION_AND_ADAPTER')
   self.assertEqual(list((root/'queue/research-specs').glob('*.json')),[])
 def test_reject_unknown_or_empty_fields(self):
  with self.assertRaises(ValueError):h.validate({'name':'bad'})
if __name__=='__main__':unittest.main()
