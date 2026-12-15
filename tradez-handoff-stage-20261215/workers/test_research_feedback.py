import hashlib,json,tempfile,unittest
from pathlib import Path
from structured_research import research_feedback

class ResearchFeedbackTests(unittest.TestCase):
 def test_only_matched_development_results_are_included(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);spec={'candidate_id':'A','adapter':'wick_rejection_v1','direction':'continuation'}
   source=root/'queue/research-specs/A.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(spec))
   digest=hashlib.sha256(source.read_bytes()).hexdigest();dest=root/'evidence/research-candidates/A'/digest;dest.mkdir(parents=True)
   (dest/'report.json').write_text(json.dumps({'spec_sha256':digest,'results':{'is':{'trades':3,'net_pips':-5},'oos':{'trades':99,'net_pips':999999}}}))
   replay=dest/'independent-replay.json';replay.write_text(json.dumps({'spec_sha256':digest,'decision':'REPLAY_MATCH'}))
   result=research_feedback([spec],root)
   self.assertEqual(result[0]['net_pips'],-5);self.assertEqual(result[0]['trades'],3)
   self.assertNotIn('999999',json.dumps(result))
   replay.write_text(json.dumps({'spec_sha256':digest,'decision':'REPLAY_MISMATCH'}))
   self.assertEqual(research_feedback([spec],root),[])

if __name__=='__main__': unittest.main()
