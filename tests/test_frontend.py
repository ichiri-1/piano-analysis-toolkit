import re,json,hashlib
from pathlib import Path
from tools.build import build
def components(s):
    blocks={key:json.loads(data) for key,data in re.findall(r'<script type="application/json" id="([^"]+)">(.*?)</script>',s.split('<script>')[0],re.S)}
    blocks['bank']=json.JSONDecoder().raw_decode(s.split("const bank=",1)[1])[0]
    return {k:hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in blocks.items()}

import unittest


class TemplateTest(unittest.TestCase):
    def test_original_assets(self):
        expected = json.loads((Path(__file__).parent/"frontend/baselines.json").read_text())
        self.assertEqual(components(build()), expected)
