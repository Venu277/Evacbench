import json, tempfile, unittest, random
from pathlib import Path

from evacbench.config import CellConfig, factorial_grid
from evacbench.layout import generate_layout
from evacbench.pipeline import build_one, generate
from evacbench.render import render
from evacbench.score import is_correct, parse_answer
from evacbench.solve import Plan
from evacbench.validate import check_image


class Tests(unittest.TestCase):
    def test_grid_size(self):
        self.assertEqual(len(factorial_grid()), 32)

    def test_layout_is_connected_with_unique_labels(self):
        for loops in ("tree", "looped"):
            for seed in range(30):
                lay = generate_layout(random.Random(seed), 5, loops, "high")
                plan = Plan.from_layout(lay)
                labels = [l for row in lay.labels for l in row]
                self.assertEqual(len(set(labels)), 25)
                s = labels[0]
                self.assertTrue(all(plan.distance(s, r) >= 0 for r in labels))
                if loops == "tree":
                    self.assertEqual(len(lay.doors), 24)  # spanning tree: n-1 edges

    def test_solver_known_answers(self):
        plan = Plan({"A": {"B"}, "B": {"A", "C"}, "C": {"B"}}, __import__("collections").Counter({"C": 1}))
        self.assertEqual(plan.hops_to_outside("A"), 3)
        self.assertEqual(plan.n_doorways("C"), 2)
        self.assertFalse(plan.can_reach_avoiding("A", "C", "B"))
        self.assertEqual(plan.n_exits(), 1)

    def test_every_style_passes_pixel_validation(self):
        for cfg in factorial_grid():
            _, _, _, problems = build_one(cfg, seed=7, image_id="img_x")
            self.assertEqual(problems, [], cfg.key)

    def test_pixel_check_rejects_a_wrong_image(self):
        lay = generate_layout(random.Random(1), 4, "looped", "none")
        other = lay.copy(); other.doors.discard(sorted(lay.doors)[0])
        self.assertTrue(check_image(render(other), lay))

    def test_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            g = factorial_grid(sizes=[3], styles=["noisy"])
            ma = generate(Path(a), 1, seed=5, grid=g, log=lambda *_: None)
            mb = generate(Path(b), 1, seed=5, grid=g, log=lambda *_: None)
            self.assertEqual(ma["sha256"], mb["sha256"])

    def test_answer_parsing(self):
        self.assertEqual(parse_answer('Sure! {"answer": 3}'), 3)
        self.assertEqual(parse_answer('{"answer": "Yes"}'), "yes")
        self.assertEqual(parse_answer("answer: no"), "no")
        self.assertIsNone(parse_answer("I cannot tell"))
        self.assertTrue(is_correct({"answer": 2}, 2))
        self.assertFalse(is_correct({"answer": 2}, None))



class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        generate(cls.d, 1, seed=3, grid=factorial_grid(sizes=[3, 4], styles=["clean"]), log=lambda *_: None)

    def test_oracle_scores_100_and_random_does_not(self):
        from evacbench.evaluate import run
        for kind, lo, hi in (("oracle", 1.0, 1.0), ("random", 0.0, 0.7)):
            p = run(self.d, f"mock:{kind}", "image", workers=1, log=lambda *_: None)
            rows = [json.loads(l) for l in p.read_text().splitlines()]
            acc = sum(r["correct"] for r in rows) / len(rows)
            self.assertTrue(lo <= acc <= hi, (kind, acc))

    def test_resume_does_not_rerun_cached_tasks(self):
        from evacbench.evaluate import run
        p = run(self.d, "mock:oracle", "image", workers=1, log=lambda *_: None)
        n = len(p.read_text().splitlines())
        run(self.d, "mock:oracle", "image", workers=1, log=lambda *_: None)
        self.assertEqual(n, len(p.read_text().splitlines()))

    def test_blank_control_sends_white_image_and_shuffled_sends_other_plan(self):
        import io
        from PIL import Image
        from evacbench.evaluate import _png_for, load_tasks
        tasks = load_tasks(self.d)
        t = tasks[0]
        blank = Image.open(io.BytesIO(_png_for(t, self.d, "blank", tasks))).convert("L")
        self.assertEqual(blank.getextrema(), (255, 255))
        self.assertNotEqual(_png_for(t, self.d, "shuffled", tasks), _png_for(t, self.d, "image", tasks))

    def test_wilson_interval_and_report(self):
        from evacbench.analyze import report, wilson
        lo, hi = wilson(50, 100)
        self.assertTrue(0.40 < lo < 0.41 and 0.59 < hi < 0.60)
        from evacbench.evaluate import run
        run(self.d, "mock:degrading", "image", workers=1, log=lambda *_: None)
        self.assertTrue(report(self.d).read_text().startswith("# EvacBench"))


if __name__ == "__main__":
    unittest.main()
