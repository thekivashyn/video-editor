"""Editorial decisions, proof timing, and cross-episode accounting."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from copy_desk import choose_copy
from director import plan_sequence
from post_insights import retention_experiment
from product_test import ProductTest
from story_review import input_timelines, markdown, review_series
from studio import compare_hooks, series_plan


def take(name, end=3, start=0, tag=None):
    return dict(id=name, source=name, reviewed=True, description=tag or name, tags=[tag or name],
                metrics={"has_audio": True}, **{"in": start, "out": end})


def candidate(name, duration, score):
    return dict(candidate=take(name, duration), frames=duration*30, score=score, usable_for_beat=True)


def card(name, question):
    return {"id": name, "question": question, "keywords": [question],
            "hooks": [{"queries": ["gấp"]}, {"queries": ["kẹp"]}],
            "beats": [{"queries": ["khớp"], "stage": "detail"}]}


class Decisions(unittest.TestCase):
    def test_early_setup_cannot_stand_in_for_completion(self):
        config = {"checks": [{"label": "nút", "source": "x", "in": 0, "out": 1},
                             {"label": "bung", "source": "y", "in": .2, "out": 1.2}],
                  "answer_by": 1, "payoff": "bung", "payoff_by": 4}
        proof = ProductTest(config)
        result = proof.assess([take("x"), take("y")])
        self.assertEqual(result["first"], 0)
        self.assertAlmostEqual(result["payoff_end"], 4.2)
        self.assertIn("bung", result["issues"][0])
        options = [[candidate("x", 3, 98), candidate("x", 2, 61)], [candidate("y", 28, 90)]]
        picks, _ = plan_sequence([{"id": "a", "stage": "hook"}, {"id": "b", "stage": "proof"}],
                                 options, {}, 900, None, test=proof)
        self.assertEqual(picks[0]["out"], 2)
        self.assertFalse(proof.assess(picks)["issues"])
        for bad in ({"payoff": "nào"}, {"payoff": None}, {"payoff_by": True}, {"payoff_by": -1}):
            with self.assertRaises(ValueError):
                ProductTest(config | bad)

    def test_new_direct_prefers_unused_start_even_when_same_total_reuse(self):
        options = [[candidate("x", 6, 91), candidate("y", 6, 90)]]
        history = {"x": [(0, 3)], "y": [(3, 6)]}
        beats = [{"id": "a", "stage": "hook"}]
        for flags, expected in (({}, "x"), ({"story_edit": True}, "y")):
            picks, _ = plan_sequence(beats, options, flags, 1, None, history)
            self.assertEqual(picks[0]["source"], expected)
        beats[0]["allow_reuse"] = True
        picks, _ = plan_sequence(beats, options, {"story_edit": True}, 1, None, history)
        self.assertEqual(picks[0]["source"], "x")

    def test_stable_deck_reserves_both_openings_and_body(self):
        deck = {"angles": [card("one", "đèn"), card("two", "chuột")]}
        actions = [take(f"{tag}{n}", duration, tag=tag)
                   for tag, duration in (("gấp", 3), ("kẹp", 3), ("khớp", 27)) for n in (1, 2)]
        for question in ("đèn", "chuột"):
            plan = series_plan(deck, {"actions": actions}, question, story_edit=True)
            self.assertEqual(plan["angles"][0]["question"], question)
            for row in plan["angles"]:
                suffix = "1" if row["id"] == "one" else "2"
                self.assertEqual(row["hooks"], ["gấp"+suffix, "kẹp"+suffix])
                self.assertEqual(row["body"][0]["action"], "khớp"+suffix)
        plan = series_plan(deck, {"actions": actions}, "đèn", history=[take("gấp1")], story_edit=True)
        self.assertEqual(plan["angles"][0]["hooks"][0], "gấp2")

    def test_hook_copy_prefers_a_fresh_specific_observation(self):
        options = [{"text": "Xem đến cuối", "form": "question"},
                   {"text": "Nút ở đâu?", "form": "question"},
                   {"text": "Chân gậy bung ra", "form": "result"}]
        chosen, review = choose_copy(options, action=take("nút", tag="Nút làm chân gậy bung ra"),
                                     claims=[], claim_ids=[], channel="tri-lowtech", seconds_available=4,
                                     question="Nút ở đâu?", previous=[], stage="hook", earlier_hooks=["Nút ở đâu!"])
        self.assertEqual(chosen, {"text": "Chân gậy bung ra"})
        self.assertTrue(review["alternatives"][0]["hook_notes"])
        self.assertTrue(review["alternatives"][1]["hook_notes"])

    def test_opening_prefers_camera_over_converted_still(self):
        actions = [take("a", tag="gấp"), take("b", tag="gấp"), take("kẹp"), take("khớp", 27)]
        plan = series_plan({"angles": [card("one", "đèn")]}, {"actions": actions}, "đèn",
                           story_edit=True, stills={"a"})
        self.assertEqual(plan["angles"][0]["hooks"], ["b", "kẹp"])

    def test_hook_comparison_checks_reuse_before_keyword_count(self):
        plan = {"hooks": ["x", "y"], "opening_reuse_seconds": {"a": 2.1, "b": 0}}
        with patch("studio.subprocess.run") as decode:
            decode.return_value.returncode = 0
            decode.return_value.stdout = bytes([127]) * (54*96*16)
            result = compare_hooks([Path("a"), Path("b")],
                                   {"hooks": [{"text": "Chuột"}, {}], "keywords": ["chuột"]},
                                   plan, {name: take(name) for name in "xy"}, "ffmpeg", sources={})
        self.assertEqual(result["preferred"], "b")

    def test_measured_interval_not_an_inferred_exit_point(self):
        proof = {"first": 2, "payoff_end": 5}
        for a, b, phase in ((0, 2, "before_test"), (2, 4, "during_test"), (5, 8, "after_payoff"),
                            (1, 7, "unresolved")):
            points = [{"at": a, "scene": 1, "pct": 70}, {"at": b, "scene": 2, "pct": 0}]
            trial = retention_experiment(points, proof)
            self.assertEqual((trial["phase"], trial["drop_points"]), (phase, 70))
            self.assertIsNone(retention_experiment(points[:1], proof))


class StoryReport(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def save(self, name, obj):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj))
        return path

    def project(self, slug, clips):
        return {"channel": "tri-lowtech", "export_product": "test", "export_episode": slug,
                "clips": [{"file": file, "in": a, "out": b} for file, a, b in clips]}

    def test_paths_replays_and_partial_opening(self):
        x = self.save("a/timeline-v01.json", self.project("a", [("../raw/one.mov", 0, 3)]*2))
        y = self.save("b/timeline-v01.json", self.project("b", [("../other/one.mov", 0, 1),
                                                               ("../raw/one.mov", 1, 6), ("../raw/one.mov", 1, 3)]))
        report = review_series(input_timelines([x, y]))
        a, b = report["episodes"]
        self.assertEqual(a["unique_seconds"], 3)
        self.assertEqual(b["new_seconds"], 4)
        self.assertEqual(b["reused_open_seconds"], 2)
        self.assertEqual(b["closest"]["seconds"], 2)
        self.assertEqual(b["closest"]["at"], 1)
        self.assertIn("one.mov", markdown(report))
        with self.assertRaises(ValueError):
            list(input_timelines([x, x]))

    def test_follows_manifest_version_and_ignores_stale_direction(self):
        project = self.project("a", [("a.mov", 1, 5)])
        active = self.save("a/timeline-v02.json", project)
        self.save("a/timeline-v03.json", self.project("a", [("b.mov", 2, 9)]))
        manifest = self.save("series.json", {"product": "test", "episodes": [{"slug": "a", "cut": "a/cut-v02.json"}]})
        self.save("a/direction-v02.json", {"product_test": {"first": .1, "checks": [{}]},
                  "shots": [{"ranked_candidates": [{"take": {"candidate": take("a.mov", 4, 1)}}]}]})
        row = review_series(input_timelines([manifest]))["episodes"][0]
        self.assertEqual(row["timeline"], str(active.resolve()))
        self.assertIsNone(row["first"])
        self.assertEqual(row["duration"], 4)

    def test_only_suggest_an_intact_unused_test_and_keep_audio(self):
        x = self.save("a/timeline-v01.json", self.project("a", [("../input.mov", 0, 3.5)]))
        y = self.save("b/timeline-v01.json", self.project("b", [("../input.mov", 0, 8)]))
        checks = [{"index": 0, "label": "chạm", "source": "input.mov", "start": 3, "end": 4, "in": 3, "out": 4},
                  {"index": 0, "label": "gõ", "source": "input.mov", "start": 5, "end": 7, "in": 5, "out": 7,
                   "sound": True}]
        self.save("b/direction-v01.json", {"product_test": {"checks": checks, "first": 3, "payoff": "gõ", "payoff_end": 7},
                  "shots": [{"ranked_candidates": [{"take": {"candidate": take("input.mov", 8)}}]}]})
        report = review_series(input_timelines([x, y]))
        self.assertEqual(report["episodes"][1]["alternate"]["label"], "gõ")
        self.assertIn("Giữ tiếng thu thật", markdown(report))
        self.assertIn("Kết quả |", markdown(report))

    def test_still_in_mov_is_neither_new_motion_nor_a_suggested_opening(self):
        self.save("intake/combined.json", {"sources": [{"path": "freeze.mov", "still_source": "a.mov"}]})
        manifest = self.save("series.json", {"product": "test", "intake": "intake/combined.json",
                            "episodes": [{"slug": "a", "cut": "a/cut-v01.json"}]})
        self.save("a/timeline-v01.json", self.project("a", [("../intake/freeze.mov", 0, 6)]))
        check = {"label": "ảnh", "source": "freeze.mov", "start": 3, "end": 5, "in": 3, "out": 5, "index": 0}
        self.save("a/direction-v01.json", {"product_test": {"checks": [check], "first": 3},
                  "shots": [{"ranked_candidates": [{"take": {"candidate": take("freeze.mov", 6)}}]}]})
        row = review_series(input_timelines([manifest]))["episodes"][0]
        self.assertEqual((row["still_seconds"], row["new_seconds"]), (6, 0))
        self.assertIsNone(row["alternate"])
