from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

HARDUP = Path(__file__).resolve().parents[1] / "RL" / "AI Hard-up"
sys.path.insert(0, str(HARDUP))
from rlkit.params import ParamCodec  # noqa: E402
from train_hardupv4 import NormalizedCodec, team_start_codec  # noqa: E402

TEMPLATE = HARDUP / "params_Hardupv4.json"
GEN100 = HARDUP / "presets" / "hardup-v4-gen100.json"
LEGACY = HARDUP / "presets" / "hardup-v4-gen100-legacy103.json"


class HardupV4WeightsTest(unittest.TestCase):
    def test_gen100_extension_preserves_original_values(self):
        old = ParamCodec(LEGACY)
        new = ParamCodec(GEN100)
        template = ParamCodec(TEMPLATE)
        self.assertEqual(hashlib.sha256(LEGACY.read_bytes()).hexdigest(),
                         "681809869f1830b575c5903b589c2593d807bd850c32cde66b0e6c6ede872691")
        self.assertEqual((old.dim, new.dim, template.dim), (103, 123, 123))
        self.assertEqual(new.active, template.active)
        self.assertEqual(new.active[:26], old.active)
        restored = deepcopy(new.doc)
        del restored["units"]["weightLogitBound"]
        for unit in new.active[26:]:
            self.assertEqual(restored["units"]["weights"].pop(unit)["value"], 1.0)
        self.assertEqual(restored, old.doc)
        for codec in (old, new, template):
            self.assertEqual(codec.decode(codec.encode()), codec.doc)
        self.assertEqual(old.groups[0].theta, 3.0)
        self.assertEqual(new.groups[0].theta, 3.5)
        self.assertEqual(team_start_codec(GEN100, None).dim, 123)

    def test_archived_team_vector_uses_the_original_weight_budget(self):
        for params in (LEGACY, TEMPLATE):
            with self.subTest(params=params.name), TemporaryDirectory() as directory:
                seed = json.loads(params.read_bytes())
                for weight in seed["units"]["weights"].values():
                    weight["value"] = 1.0
                original = NormalizedCodec(params, document=seed)
                vector = original.encode()
                vector[-original.groups[0].dim:] = np.random.default_rng(1331).uniform(
                    0.05, 0.95, original.groups[0].dim)
                doc = original.decode(vector)
                model = Path(directory) / "model.json"
                model.write_text(json.dumps(doc), encoding="utf-8")
                archived = Path(directory) / "vector.json"
                archived.write_text(json.dumps(vector.tolist()), encoding="utf-8")
                resumed = team_start_codec(model, archived)
                self.assertEqual(resumed.groups[0].total, original.groups[0].total)
                self.assertEqual(resumed.decode(resumed.encode()), doc)


if __name__ == "__main__":
    unittest.main()
