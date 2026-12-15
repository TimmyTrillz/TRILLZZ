import hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import structured_research as s
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class TerminalGapTests(unittest.TestCase):
 def test_only_current_matching_data_gap_is_terminal(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);specs=root/'queue/research-specs';specs.mkdir(parents=True);spec={'candidate_id':'A','pair':'AUDUSD','is_year':2020,'oos_year':2021}
   path=specs/'A.json';path.write_text(json.dumps(spec));engine=root/'workers/research_engine.py';engine.parent.mkdir(parents=True);engine.write_text('engine')
   folder=root/'data/evtradelabs/canonical';folder.mkdir(parents=True);inputs={}
   for split,year in [('is',2020),('oos',2021)]:
    f=folder/f'AUDUSD_{year}_M15.csv';f.write_text(str(year));inputs[split]=sha(f)
   proof=root/'evidence/research-terminal/A'/f'{sha(path)}.json';proof.parent.mkdir(parents=True)
   proof.write_text(json.dumps({'decision':'BLOCKED_DATA_GAP','spec_sha256':sha(path),'input_sha256':inputs,'engine_sha256':sha(engine)}))
   with patch.object(s,'ROOT',root),patch.object(s,'SPECS',specs):
    self.assertTrue(s.terminal_data_gap(spec))
    (folder/'AUDUSD_2021_M15.csv').write_text('repaired data')
    self.assertFalse(s.terminal_data_gap(spec))
if __name__=='__main__':unittest.main()
