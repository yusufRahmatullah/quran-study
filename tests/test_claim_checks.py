import json
import os
import subprocess
import sys
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from quran.data import QuranStore
from quran.study_store import StudyStore


class ClaimChecksTest(unittest.TestCase):
    def test_stored_checks_match_a_fresh_count(self) -> None:
        code = 'import json, check_claims as c; [f() for f in (c.qalb, c.ulul_albab, c.sea, c.people, c.love, c.words_apart, c.surahs, c.fathers, c.oaths)]; print(json.dumps(c.CHECKS))'
        fresh = json.loads(subprocess.run([sys.executable, '-c', code], cwd=os.path.join(_ROOT, 'scripts'), capture_output=True, text=True, check=True).stdout)
        stored = {c['id']: c['check'] for p in StudyStore(QuranStore()).all_papers() for c in p['claims'] if c['check']}
        self.assertEqual(stored, fresh)


if __name__ == '__main__':
    unittest.main()
