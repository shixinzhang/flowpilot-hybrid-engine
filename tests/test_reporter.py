import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.run_benchmarks import run_all_benchmarks


class TestBenchmarkAndReporter(unittest.TestCase):
    def test_builtin_benchmarks_generate_json_and_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            summary, json_path, html_path = run_all_benchmarks(output_dir=Path(tmpdir))
            self.assertEqual(summary["total_cases"], 3)
            self.assertEqual(summary["total_steps"], 11)
            self.assertEqual(summary["blocked_steps"], 2)
            self.assertEqual(summary["vision_fallbacks"], 3)
            self.assertGreater(summary["dom_hit_rate"], 0.5)
            self.assertGreater(summary["token_saving_rate"], 0.5)

            self.assertTrue(json_path.exists())
            self.assertTrue(html_path.exists())
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(data["cases"]), 3)
            html_text = html_path.read_text(encoding="utf-8")
            self.assertIn("FlowPilot Hybrid Engine", html_text)
            self.assertIn("BM-01", html_text)
            self.assertIn("BM-02", html_text)
            self.assertIn("BM-03", html_text)


if __name__ == "__main__":
    unittest.main()
