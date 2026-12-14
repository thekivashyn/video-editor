"""Offline regression tests for reviewed footage, sequence planning, A/B and feedback."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from director import available_notes, clip_overlap, measure_scene, plan_sequence
from edit import get_tool
from intent import rank, render_matches, resolve_notes
from review_desk import write_desk
from screening import file_hash, read_review, repair_screening, screen_export
from studio import card_timing, compare_hooks, make_brief, plan_card


def shot(name, duration, start=0):
    return {"source": name, "in": start, "out": start+duration, "evidence": name}


def take(name, duration, score=80, start=0):
    return {"candidate": shot(name, duration, start), "frames": round(duration*30), "score": score,
            "usable_for_beat": True, "warnings": []}


def beat(stage, **fields):
    return {"id": stage, "stage": stage, **fields}


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def save(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path


class ObservationTests(Workspace):
    def setUp(self):
        super().setUp()
        self.intake = {"sources": [{"file": "a.mov", "duration": 20}]}
        self.notes = [dict(shot("a.mov", 5), description="Nhấc bàn phím", reviewed=False),
                      dict(shot("a.mov", 5, 7), description="Bàn phím trên bàn", tags=["gõ thử"],
                           focus_box=[.2, .4, .3, .2])]

    def test_notes_formats_do_not_promote_rejected_takes(self):
        for data in [self.notes, {"moments": self.notes}]:
            path = self.save("notes.json", data)
            intake = self.save("intake.json", self.intake)
            self.assertIn("7.000", render_matches(intake, path, "go thu", 1))
            self.assertIn("Chưa có", render_matches(intake, path, "nhấc", 1))
            rows = resolve_notes([beat("hook", queries=["bàn phím", "gõ thử"])], self.intake, path)
            self.assertEqual(len(rows[0]["candidates"]), 1)
            choice = rows[0]["candidates"][0]
            self.assertEqual((choice["note_index"], choice["in"], choice["focus_box"]),
                             (2, 7, self.notes[1]["focus_box"]))

    def test_bad_query_and_all_missing_beats(self):
        self.assertIsNone(rank((), "Bàn phím", []))
        path = self.save("notes.json", self.notes)
        with self.assertRaisesRegex(ValueError, "queries"):
            resolve_notes([beat("hook", queries=["cảnh của anh"])], self.intake, path)
        with self.assertRaisesRegex(ValueError, "(?s)hook.*proof"):
            resolve_notes([beat("hook", queries=["nhấc"]), beat("proof", queries=["chuột"])], self.intake, path)

    def test_invalid_notes(self):
        for bad in [{"reviewed": "false"}, {"out": 21}, {"in": 15}, {"source": "missing.mov"}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                resolve_notes([beat("proof", queries=["gõ thử"])], self.intake,
                              self.save("notes.json", [self.notes[1] | bad]))

    def test_offline_sources_leave_usable_alternatives(self):
        sources = {"a": self.root / "a.mov", "b": self.root / "b.mov"}
        sources["b"].touch()
        beats = [beat("hook", queries=["gõ"], candidates=[shot("a", 4), shot("b", 5)])]
        self.assertEqual(available_notes(beats, sources), ["a"])
        self.assertEqual(beats[0]["candidates"], [shot("b", 5)])
        with self.assertRaisesRegex(ValueError, "proof"):
            available_notes([beat("proof", queries=["gõ"], candidates=[shot("a", 3)])], sources)


class SequenceTests(unittest.TestCase):
    def test_hook_leaves_only_available_proof_for_later(self):
        beats = [beat("hook"), beat("proof"), beat("close")]
        takes = [[take("a", 5, 95), take("b", 5, 80)], [take("a", 16)], [take("c", 10)]]
        chosen, report = plan_sequence(beats, takes, {}, 900, None)
        self.assertEqual([row["source"] for row in chosen], ["b", "a", "c"])
        self.assertEqual(report["unrequested_reuse_seconds"], 0)
        beats[1]["allow_reuse"] = True
        self.assertEqual(plan_sequence(beats, takes, {}, 900, None)[0][0]["source"], "a")

    def test_nearest_duration_respects_minimum_and_previous_edits(self):
        beats = [beat("hook"), beat("proof")]
        options = [[take("a", 4, 95), take("b", 5, 85), take("c", 5, 80), take("d", 7, 94)],
                   [take("proof", 25)]]
        chosen, report = plan_sequence(beats, options, {}, 900, 900, previous={"b": [(0, 5)]})
        self.assertEqual((chosen[0]["source"], report["frames"]), ("c", 900))
        self.assertEqual(plan_sequence(beats, options, {}, 930, 930, width=1)[1]["frames"], 960)
        with self.assertRaises(ValueError):
            plan_sequence(beats, options, {}, 961, None)

    def test_union_of_overlapping_spans_and_touching_edges(self):
        self.assertEqual(clip_overlap(shot("a", 5, 1), [shot("a", 3), shot("a", 2, 2), shot("b", 6)]), 3)
        self.assertEqual(clip_overlap(shot("a", 3, 4), [shot("a", 4)]), 0)

    def test_audio_and_caption_must_belong_to_selected_window(self):
        def ranker(path, choices, **kwargs):
            return [{"candidate": c, "warnings": []} for c in choices]

        proof = beat("proof", audio_role="proof", candidates=[
            shot("a", 3), shot("b", 3), shot("b", 3, 3), dict(shot("c", 4), reviewed=False)])
        options = dict(ranker=ranker, probe=None, ffmpeg=None, fps=30,
                       proof_levels=lambda c: {"peak_dbfs": -80 if c["source"] == "a" else -9})
        rows = measure_scene(proof, None, {}, **options)
        self.assertEqual([r["usable_for_beat"] for r in rows], [False, True, True])
        proof["caption_intents"] = [{"required": True, "evidence_time": {"source": "b", "at": 3}}]
        rows = measure_scene(proof, None, {}, **options)
        self.assertEqual([r["usable_for_beat"] for r in rows], [False, False, True])


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.card = {"id": "demo", "question": "Thử?", "takeaway": "Kết quả",
                     "hooks": [{"queries": [key], "purpose": "Mở"} for key in ("mở", "gõ")],
                     "beats": [{"queries": [key], "stage": stage, "purpose": key}
                               for key, stage in [("phím", "proof"), ("kết", "close")]]}
        self.actions = [dict(shot(name, duration), id=name, reviewed=True, tags=[name], description=name)
                        for name, duration in zip(("mở", "gõ", "phím", "kết"), (3, 4, 20, 10))]

    def test_both_hooks_must_meet_series_minimum(self):
        deck = {"min_duration": 34, "_folder": Path("."), "product": "demo"}
        timing = card_timing(deck, self.card)
        blocked = plan_card(self.card, self.actions, [], *timing)
        self.assertFalse(blocked["ready"])
        self.assertEqual(blocked["hook_totals"], {"a": 990, "b": 1020})
        self.assertEqual(len(blocked["missing"]), 1)
        self.assertIn("A thiếu 30 frame", blocked["missing"][0])
        self.actions[0]["out"] = 4
        plan = plan_card(self.card, self.actions, [], *timing)
        brief = make_brief(deck, self.card, plan, 0, Path("intake.json"),
                           {a["id"]: a for a in self.actions}, {}, None)
        self.assertEqual(brief["min_duration"], 34)
        with self.assertRaises(ValueError):
            card_timing(deck, self.card | {"target_duration": 33})

    def test_studio_chooses_shorter_option_for_target(self):
        self.actions.append(self.actions[2] | {"id": "gọn", "out": 17})
        plan = plan_card(self.card, self.actions, [], 30, 30)
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["body"][0]["action"], "gọn")

    def test_same_window_cannot_fill_two_hooks(self):
        self.card["hooks"][1]["queries"] = ["mở"]
        plan = plan_card(self.card, self.actions, [])
        self.assertFalse(plan["ready"])
        self.assertIn("không chồng", plan["missing"][0])


class ReviewTests(Workspace):
    def test_reject_stale_feedback_and_out_of_range_comments(self):
        notes = dict(timeline_sha256="one", export_sha256="two", findings=[],
                     comments=[{"at": 0, "observation": "Rà thử"}])
        self.assertEqual(read_review(notes, "one", "two", 1, None), notes)
        for timeline, video in [("x", "two"), ("one", "x")]:
            with self.assertRaises(ValueError):
                read_review(notes, timeline, video, 1, [])
        for at in [-1, 1, True, float("nan")]:
            notes["comments"][0]["at"] = at
            with self.assertRaises(ValueError):
                read_review(notes, "one", "two", 1, [])

    def test_restyle_does_not_change_original(self):
        cue = {"text": "Gõ thử", "start": 0, "end": 1, "style": "editorial", "backplate": True}
        timeline = self.save("timeline-v01.json", {"captions": [cue]})
        review = dict(text=cue["text"], start=0, end=1, at=.4, y=.25,
                      style="paper", code="caption_background", observation="Nền sáng")
        report = dict(timeline=str(timeline), timeline_sha256=file_hash(timeline),
                      findings=[{"repair": {"kind": "restyle_reviewed_caption", "review": review}}])
        output = self.root / "timeline-v02.json"
        repair_screening(timeline, report, output)
        changed = json.loads(output.read_text())["captions"][0]
        self.assertEqual(changed["style"], "paper")
        self.assertNotIn("backplate", changed)
        self.assertEqual(json.loads(timeline.read_text())["captions"][0], cue)

    def test_decoded_audio_review_and_offline_desk(self):
        ffmpeg = get_tool("ffmpeg")
        muted, source = self.root / "mute.mp4", self.root / "gõ #1.mp4"
        for path, volume in [(muted, 0), (source, 1)]:
            subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=2",
                            "-f", "lavfi", "-i", "sine=f=410:d=2", "-af", f"volume={volume}",
                            "-c:v", "libx264", "-c:a", "aac", str(path)], check=True)
        card = {"hooks": [{"audio": "proof"}]*2, "keywords": []}
        comparison = compare_hooks([muted, source], card, {"hooks": ["x", "x"]},
                                   {"x": shot("x", 2)}, ffmpeg, sources={"x": source})
        self.assertEqual(comparison["preferred"], "b")
        self.assertFalse(comparison["samples"][0]["sound_evidence_ok"])
        timeline = self.save("timeline-v01.json", {"channel": "tri-lowtech", "export_episode": "</script>",
                             "clips": [{"file": source.name, "in": i, "out": i+1} for i in range(2)]})
        notes = self.save("review.json", dict(timeline_sha256=file_hash(timeline), export_sha256=file_hash(source),
                          findings=[], comments=[{"at": 1, "observation": "Đầu cảnh tiếp"}]))
        report = screen_export(timeline, source, ffmpeg=ffmpeg, ffprobe=get_tool("ffprobe"), review_notes=notes)
        self.assertEqual(report["human_review"][0]["shot"], "2")
        desk = write_desk(self.root / "preview.html", report, ffmpeg)
        html = desk.read_text()
        self.assertIn("g%C3%B5%20%231.mp4", html)
        self.assertIn(r"\u003c/script>", html)
        self.assertNotIn(str(self.root), html)
        with self.assertRaises(ValueError):
            write_desk(self.root / "raw" / "desk.html", report, ffmpeg)
