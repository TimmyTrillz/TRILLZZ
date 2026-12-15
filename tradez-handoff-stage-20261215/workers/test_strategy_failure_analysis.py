import json,tempfile,unittest
from pathlib import Path
import strategy_failure_analysis as analysis

class FailureAnalysisTests(unittest.TestCase):
 def test_uses_only_verified_development_ledger(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);spec={'candidate_id':'C1','adapter':'example','direction':'reversal','entry_hour_utc':8,'commission_pips_round_trip':1.0}
   source=root/'queue/research-specs/C1.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(spec))
   digest=analysis.sha(source);dest=root/'evidence/research-candidates/C1'/digest;dest.mkdir(parents=True)
   ledger=dest/'is-ledger.json';ledger.write_text(json.dumps([{'net_pips':2},{'net_pips':-3}]))
   report={'spec_sha256':digest,'results':{'is':{'ledger_sha256':analysis.sha(ledger),'trades':2,'net_pips':-1},'oos':{'net_pips':999999}}}
   (dest/'report.json').write_text(json.dumps(report));(dest/'independent-replay.json').write_text(json.dumps({'spec_sha256':digest,'decision':'REPLAY_MATCH'}))
   result=analysis.analyze([spec],root);self.assertEqual(result['groups'][0]['net_pips'],-1);self.assertEqual(result['groups'][0]['net_plus_assumed_commission_pips'],1)
   ledger.write_text(json.dumps([{'net_pips':200},{'net_pips':-3}]))
   result=analysis.analyze([spec],root);self.assertEqual(result['groups'],[]);self.assertEqual(result['skipped'],1)
if __name__=='__main__':unittest.main()
