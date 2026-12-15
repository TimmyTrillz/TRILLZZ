import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import fxcm_auto_gap_probe as probe

class RetryTests(unittest.TestCase):
 def test_html_is_never_accepted_and_retry_is_daily(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   def fake_download(*args,**kwargs):
    (root/'data/gap-probes/fxcm/AUDUSD_2020_52.download.tmp').write_text('<html>sign in</html>')
    return SimpleNamespace(returncode=0,stderr='',stdout='')
   with patch.object(probe,'ROOT',root),patch.object(probe.subprocess,'run',side_effect=fake_download) as download:
    first=probe.run();second=probe.run()
    self.assertEqual(first['decision'],'BLOCKED');self.assertIn('not gzip',first['reason'])
    self.assertEqual(first,second);self.assertEqual(download.call_count,1)
    self.assertFalse((root/'data/gap-probes/fxcm/AUDUSD_2020_52.csv.gz').exists())
if __name__=='__main__':unittest.main()
