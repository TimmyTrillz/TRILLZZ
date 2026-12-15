import copy,unittest
from candidate_priority_review import development_proof_hash
class PriorityProofTests(unittest.TestCase):
 def test_proof_fingerprint_ignores_timestamps_and_evaluation_details(self):
  a={'timestamp':'one','decision':'REPLAY_MATCH','spec_sha256':'a','replay_engine_sha256':'b','results':{'is':{'decision':'MATCH','trades':15},'oos':{'trades':123}}}
  b=copy.deepcopy(a);b['timestamp']='two';b['results']['oos']['trades']=999
  self.assertEqual(development_proof_hash(a),development_proof_hash(b));b['results']['is']['trades']=16;self.assertNotEqual(development_proof_hash(a),development_proof_hash(b))
if __name__=='__main__':unittest.main()
