"""Exercise the full local workflow with generated video only, including silent input."""

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import edit
from caption_art import plan_captions
from cut import ASPECTS, canvas_size, channel_name, compile_edit, delivery_aspect, read_object
from director import build_direction, plan_sequence
from footage import auto_frame, display_aspect, grade_metrics, output_focus_box, visible_area
from profiles import from_storyboard, resolve_profile
from screening import screen_export
from transcript import bind_lines, conform, load_transcripts, serialize, srt_cues


class CanvasTests(unittest.TestCase):
    def test_ratios_are_even_at_every_scale(self):
        for aspect in ASPECTS:
            for divisor in [1, 2, 4, 6]:
                w, h = canvas_size(aspect, divisor)
                self.assertEqual((w % 2, h % 2), (0, 0))
                self.assertEqual(Fraction(w, h), Fraction(aspect.replace(":", "/")))
        self.assertEqual(canvas_size("4:5", 2), (544, 680))
        self.assertEqual(delivery_aspect({"platform": "youtube"}), "16:9")
        self.assertEqual(delivery_aspect({}), "9:16")
        with self.assertRaises(ValueError):
            delivery_aspect({"platform": "tiktok", "aspect": "1:1"})
        with self.assertRaises(ValueError):
            resolve_profile({"affiliate": True, "profile": "vlog"}, {"platform": "local"})
        for value in ("../bad", ".", "a/../b", "/tmp"):
            with self.assertRaises(ValueError):
                channel_name(value)

    def test_rotation_sar_focus_and_unmarked_source(self):
        video = {"width": 1440, "height": 1080, "sample_aspect_ratio": "4:3"}
        self.assertAlmostEqual(display_aspect(video), 16/9)
        focus = [.83, .34, .12, .24]
        shot, reason = auto_frame({}, video, 9/16, focus)
        self.assertEqual(reason, "focus_box")
        self.assertGreater(shot["anchor_x"], .9)
        region = visible_area(shot, video)
        self.assertLessEqual(region[0], focus[0])
        self.assertGreaterEqual(region[0]+region[2], sum(focus[::2]))
        self.assertEqual(auto_frame({}, video, 1, None)[0]["fit"], "contain")
        self.assertEqual(auto_frame({}, video, 1, [.1, 0, .8, .7])[0]["fit"], "contain")
        with self.assertRaises(ValueError):
            auto_frame({"zoom": 2}, video, 1, [.1, 0, .8, .7])
        video["side_data_list"] = [{"rotation": -90}]
        self.assertAlmostEqual(display_aspect(video), 9/16)
        self.assertEqual(visible_area({}, video), (0, 0, 1, 1))
        self.assertEqual(output_focus_box("blur", video, None, [0,0,1,1], 1), [.21875,0,.5625,1])

    def test_landscape_caption_area_and_screencast(self):
        def bounds(canvas):
            _, report = plan_captions([{"id": "a", "in": 0, "out": 3}],
                                      [{"shot": "a", "text": "Xin chào", "motion": "still"}],
                                      measure=lambda cues, channel: [(.4, .09)], canvas=canvas)
            a,b,c,d = report[0]["bounds"]
            return c-a, d-b
        w, h = bounds((1920,1080))
        self.assertAlmostEqual(w, .225)
        self.assertAlmostEqual(h, .16)
        sample = {"detail": 2, "dark_fraction": .01, "bright_fraction": .95, "motion": 0,
                  "strongest_change": 0, "darkest_sample": .01, "brightest_sample": .96}
        self.assertTrue(grade_metrics(sample, "screen", None)[1])
        self.assertFalse(grade_metrics(sample, "broll", None)[1])

    def test_two_sided_discrete_bound_survives_pruning(self):
        def take(n, score):
            return {"frames": n, "score": score, "usable_for_beat": True,
                    "candidate": {"source": str(n), "in": 0, "out": n/30}}
        beats = [{"id": name, "stage": "context"} for name in ("one","two")]
        measured = [[take(7,100), take(10,15)], [take(6,80), take(12,80)]]
        picks, report = plan_sequence(beats, measured, {}, 16, None, width=1, maximum=16)
        self.assertEqual(picks[0]["source"], "10")
        self.assertEqual(report["frames"], 16)
        with self.assertRaisesRegex(ValueError, "tổ hợp"):
            plan_sequence(beats, measured, {}, 17, None, maximum=18)


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.intake = {"channel": "new-project", "platform": "local", "episode": "sample",
                       "brief": "Câu chuyện", "shoot": "2026-01-01",
                       "sources": [{"file": "a.mp4", "path": "a.mp4", "duration": 3, "has_audio": True}]}
        self.index = self.save("intake.json", self.intake)

    def save(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return path

    def subtitles(self):
        (self.root/"talk.srt").write_text(
            "\ufeff1\n00:00:00,100 --> 00:00:00,850\nHôm nay\n\n"
            "2\n00:00:00,900 --> 00:00:01,800\nTrời đẹp quá\n\n"
            "3\n00:00:02,000 --> 00:00:02,900\nMình đi nhé\n", encoding="utf-8")
        return {"transcripts": {"a.mp4": "talk.srt"}}


class TextEditTests(Files):
    def test_handles_never_take_another_line(self):
        config = self.subtitles()
        tracks = load_transcripts(config, self.intake, self.root)
        beat = {"id": "one", "lines": {"source": "a.mp4", "first": 2, "lead": .3, "tail": .5}}
        bind_lines(beat, tracks, {"a.mp4": 3})
        take = beat["candidates"][0]
        self.assertEqual((take["in"], take["out"]), (.85, 2))
        shots = [dict(take, id="one"), {"id":"two", "source":"a.mp4", "in":0, "out":1.12}]
        report, intents = conform(shots, tracks, 30)
        self.assertEqual([c["line"] for c in report["cues"]], [2,1])
        self.assertAlmostEqual(report["cues"][1]["start"], (round(1.15*30)+3)/30)
        self.assertEqual(len(intents), 2)
        self.assertEqual(report["omitted"][0]["reason"], "cut_through_line")
        self.assertIn("Trời đẹp quá", serialize(report["cues"]))
        (self.root/"talk.srt").write_text("1\n00:00:02,000 --> 00:00:01,000\nBad\n")
        with self.assertRaises(ValueError):
            load_transcripts(config, self.intake, self.root)

    def test_storyboard_respects_review_and_order(self):
        sample = {"source":"a.mp4","in":0,"out":1,"description":"Đi bộ"}
        path = self.save("notes.json", [sample, dict(sample, reviewed=False), dict(sample, tags=["dialogue"])])
        beats = from_storyboard(self.intake, path, [3,1])
        self.assertEqual([b["id"] for b in beats], ["note-3","note-1"])
        self.assertEqual(beats[0]["role"], "dialogue")
        for order in [[2], [1,1], []]:
            with self.assertRaises(ValueError):
                from_storyboard(self.intake, path, order)

    def test_maximum_is_enforced_on_recompiled_cuts(self):
        shot = {"id":"example","source":"a.mp4","in":0,"out":2}
        with self.assertRaisesRegex(ValueError, "vượt"):
            compile_edit(self.index, {"shots":[shot], "max_duration":1.99}, self.index, self.index)


class DeliveryTests(Files):
    def source(self, audio=True):
        inputs = ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=3"]
        if audio:
            inputs.extend(["-f", "lavfi", "-i", "sine=frequency=440:duration=3"])
        subprocess.run([edit.get_tool("ffmpeg"), "-v", "error", *inputs, "-c:v", "libx264", "-threads", "1",
                        "-c:a", "aac", str(self.root/"a.mp4")], check=True)
        if not audio:
            self.intake["sources"][0]["has_audio"] = False
            self.save("intake.json", self.intake)

    def build(self, **kwargs):
        brief = self.save("brief.json", {"intake":"intake.json", **kwargs})
        return build_direction(brief, self.root/"cut-v01.json", ffmpeg=edit.get_tool("ffmpeg"),
                               fps=30, probe=edit.probe)

    def test_long_interview_preserves_whole_take(self):
        subprocess.run([edit.get_tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=128x72:r=8:d=65", "-f", "lavfi", "-i", "sine=duration=65",
                        "-c:v", "libx264", "-g", "16", "-threads", "1", "-c:a", "aac", str(self.root/"a.mp4")],
                       check=True)
        self.intake["sources"][0]["duration"] = 65
        self.save("intake.json", self.intake)
        take = {"source": "a.mp4", "in": 1, "out": 64, "evidence": "Câu trả lời"}
        cut, _, _, trace = self.build(profile="interview", max_duration=63,
                                      beats=[{"min_hold": 62, "candidates": [take]}])
        self.assertEqual(trace["duration"], 63)
        self.assertEqual(cut["shots"][0]["out"], 64)
        selected = trace["shots"][0]["ranked_candidates"][0]["take"]
        self.assertEqual(selected["metrics"]["samples"], 8)
        self.assertGreater(trace["sound"]["shots"][0]["peak_dbfs"], -58)

    def test_short_youtube_interview_by_lines(self):
        self.source()
        self.save("intake.json", dict(self.intake, platform="youtube"))
        brief = {"profile":"interview", **self.subtitles(), "subtitles":"both",
                 "beats":[{"lines":{"source":"a.mp4","first":2, "last":3}}]}
        cut, _, _, trace = self.build(**brief)
        self.assertEqual(cut["aspect"], "16:9")
        self.assertNotIn("min_duration", cut)
        self.assertEqual(len(cut["captions"]),2)
        self.assertEqual(trace["sound"]["shots"][0]["role"],"speech")
        self.assertEqual(trace["transcript"]["omitted"], [])
        with redirect_stdout(io.StringIO()):
            edit.direct_episode(self.root/"brief.json", self.root/"timeline-v01.json")
            edit.render(self.root/"timeline-v01.json", self.root/"talk.mp4", preview=True)
        self.assertEqual(len(srt_cues(self.root/"subtitles-v01.srt")),2)
        with self.assertRaisesRegex(ValueError,"max_duration"):
            self.build(**brief, min_duration=2, max_duration=1)
        self.save("intake.json", dict(self.intake, platform="tiktok"))
        with self.assertRaisesRegex(ValueError,"30"):
            self.build(**brief)
        with self.assertRaisesRegex(ValueError,"research"):
            self.build(profile="product", question="Thử?", takeaway="Đã thử", affiliate=True)

    def test_silent_screen_and_speech_requirements(self):
        self.source(False)
        beat = {"candidates":[{"source":"a.mp4","in":0,"out":1,"evidence":"Giao diện"}]}
        cut, _, _, _ = self.build(profile="tutorial", aspect="4:5", beats=[beat])
        self.assertEqual(cut["shots"][0]["fit"], "contain")
        with self.assertRaisesRegex(ValueError,"thu lời"):
            self.build(profile="interview", beats=[beat])
        with self.assertRaisesRegex(ValueError,"tiếng camera"):
            self.build(profile="performance", beats=[beat])
        with self.assertRaisesRegex(ValueError,"ngoài"):
            self.build(profile="action", beats=[dict(beat, max_hold=.5)])
        with self.assertRaisesRegex(ValueError,"hook"):
            self.build(profile="product", question="Hỏi", takeaway="Đáp", beats=[beat])

    def test_all_previews_compare_and_qc_silent_landscape(self):
        self.source(False)
        self.save("notes.json",[{"source":"a.mp4","in":0,"out":.6,"description":"Chuyển động"}])
        brief = self.save("brief.json",{"intake":"intake.json","notes":"notes.json","profile":"action"})
        timeline = self.root/"timeline-v01.json"
        page = self.root/"desk.html"
        # Keep all artifacts scoped to the test workspace.
        with patch.object(edit, "ROOT", self.root/"engine"), redirect_stdout(io.StringIO()):
            edit.direct_episode(brief, timeline, aspects=ASPECTS, preview=True, desk=page)
            self.assertTrue(page.is_file())
            for aspect in ASPECTS:
                key = aspect.replace(":", "x")
                path = self.root/key/timeline.name
                project = read_object(path)
                self.assertEqual(project["aspect"], aspect)
                output = edit.dated_export_path(path, project, project["channel"], True)
                edit.check_export(output, preview=True, aspect=aspect, expected_frames=18, metadata_only=True)
                self.assertIn(f"desk-{key}.html", page.read_text())
                self.assertTrue((self.root/f"desk-{key}.html").is_file())
            with self.assertRaisesRegex(ValueError,"Tỷ lệ"):
                screen_export(self.root/"4x3"/timeline.name, output, ffmpeg=edit.get_tool("ffmpeg"),
                              ffprobe=edit.get_tool("ffprobe"))
            with self.assertRaisesRegex(ValueError,"tồn tại"):
                edit.direct_episode(brief,timeline,aspects=ASPECTS,preview=True,desk=page)

    def test_batch_keeps_first_take_and_rejects_invalid_aspect_before_writing(self):
        self.source()
        choices=[{"source":"a.mp4","in":0,"out":1,"evidence":"Cận","focus_box":[.65,.2,.25,.3]},
                 {"source":"a.mp4","in":1,"out":2,"evidence":"Xa"}]
        brief = self.save("brief.json",{"intake":"intake.json","beats":[{"candidates":choices}]})
        with redirect_stdout(io.StringIO()):
            edit.direct_episode(brief,self.root/"timeline-v01.json", aspects=["16:9","9:16"])
        second = read_object(self.root/"9x16"/"direction-v01.json")
        self.assertEqual(len(second["shots"][0]["ranked_candidates"]),1)
        with self.assertRaises(ValueError):
            edit.direct_episode(brief,self.root/"timeline-v02.json",aspects=["16:9","bad"])
        self.assertFalse((self.root/"16x9"/"timeline-v02.json").exists())
