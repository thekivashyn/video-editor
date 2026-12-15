"""Channel routing, conservative grading and a round trip through decoded AAC."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import edit
from finishing import (finish_file, lens_plan, mix_key, picture, reset_finish, safe_gain,
                       tone_decision, tone_filter, validate_mix)
from profiles import resolve_profile
from review_desk import write_room


class FinishingTests(unittest.TestCase):
    def test_profile_and_legacy_product(self):
        for channel, default in (("tri-lowtech", "product"), ("u40saphuu", "tutorial"),
                                 ("vochongconhau", "vlog")):
            self.assertEqual(resolve_profile({}, {"channel": channel}), default)
            self.assertEqual(resolve_profile({"profile": "action"}, {"channel": channel}), "action")
            self.assertEqual(resolve_profile({}, {"channel": channel, "platform": "local"}), "freeform")
            self.assertEqual(resolve_profile({"affiliate": True}, {"channel": channel}), "product")
        old = {"beats": [{"stage": "hook"}, {"stage": "proof"}]}
        self.assertEqual(resolve_profile(old, {"channel": "vochongconhau"}), "product")
        self.assertEqual(resolve_profile({}, {"channel": "vochongconhau", "platform": "youtube"}), "vlog")

    def test_gain_with_peak_constraint(self):
        for loud, peak, gain, reason in ((None, None, 0, "silent"), (None, -23, 0, "quiet"),
                                         (-27, -4, 2, "peak"), (-26, -14, 6, "limit"),
                                         (-16, -2, -2, "target")):
            self.assertEqual(safe_gain(dict(lufs=loud, true_peak=peak), -18), (gain, reason))

    def test_conservative_curve(self):
        normal = dict(low=10, mid=60, high=180, swing=8)
        self.assertEqual(tone_decision(normal), (7, "lift"))
        self.assertEqual(tone_decision(normal, 90), (10, "match"))
        for patch in (dict(swing=45), dict(mid=18), dict(low=48, high=81)):
            self.assertEqual(tone_decision(dict(normal, **patch)), (0, "protect"))
        for amount in (11, -14, 2.0, True):
            with self.assertRaises(ValueError):
                tone_filter(amount)

    def test_stale_pass(self):
        project = {"clips": [dict(file="sample.mov", tone_shift=3)]}
        project["finishing"] = {"mix_key": mix_key(project)}
        project["captions"] = []
        validate_mix(project)
        project["clips"][0]["source_db"] = -3
        with self.assertRaisesRegex(ValueError, "finish"):
            validate_mix(project)
        reset_finish(project)
        self.assertEqual(project["clips"], [dict(file="sample.mov", source_db=-3)])
        self.assertNotIn("finishing", project)

    def test_screen_boxes_in_padding_only(self):
        clip, stream = {"fit": "contain"}, {"width": 1920, "height": 1080}
        box = [.9, .93, .1, .07]
        lens = lens_plan(clip, box, stream, "9:16", True)
        x,y,w,h = lens["crop"]
        self.assertAlmostEqual(x+w, 1)
        self.assertAlmostEqual(y+h, 1)
        self.assertIsNone(lens_plan(clip, box, stream, "16:9", True))
        self.assertIsNone(lens_plan(clip, box, stream, "9:16", False))
        self.assertIsNone(lens_plan(dict(clip, grade_lut="a.cube"), box, stream, "9:16", True))
        with self.assertRaises(ValueError):
            lens_plan(clip, [.95,.1,.2,.2], stream, "9:16", True)

    def test_review_of_real_encoded_preview(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            work = Path(temp).resolve()
            ffmpeg = edit.get_tool("ffmpeg")
            subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2",
                            "-f", "lavfi", "-i", "sine=frequency=320:sample_rate=48000:duration=2",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", work/"a.mp4"], check=True)
            project = dict(channel="u40saphuu", platform="local", aspect="9:16", clips=[
                {"file": "a.mp4", "fit": "contain", "screen_focus": [.5,.32,.08,.06], "in": 0, "out": 2}])
            original = work/"timeline-v01.json"
            original.write_text(json.dumps(project))
            target, preview = work/"timeline-v02.json", work/"proof.mp4"
            with self.assertRaises(ValueError):
                finish_file(original, target, edit, True, video=work/"a.mp4")
            self.assertFalse(target.exists())
            finish_file(original, target, edit, True, work/"review.html", preview)
            self.assertEqual(json.loads(original.read_text()), project)
            result = json.loads((work/"screen-v02.json").read_text())
            self.assertEqual(result["decoded_frames"], 60)
            self.assertIn("finishing", (work/"review.html").read_text())
            report = result["finishing"]
            self.assertEqual(report["shots"][0]["state"], "lens")
            self.assertLessEqual(report["decoded"]["true_peak"], -1)
            self.assertAlmostEqual(report["preview_aac"]["lufs"], report["decoded"]["lufs"], delta=.5)
            changed = json.loads(target.read_text())
            changed["clips"][0]["screen_focus"][0] = .1
            with self.assertRaisesRegex(ValueError, "Khung hình"):
                validate_mix(changed)
            manifest, room = work/"selection.json", work/"room.html"
            row = dict(desk="review.html", before="a.mp4", title="Test </script>")
            manifest.write_text(json.dumps(dict(episodes=[row])))
            with self.assertRaisesRegex(ValueError, "kích thước"):
                write_room(manifest, room, edit.get_tool("ffprobe"))
            self.assertFalse(room.exists())
            row["before"] = preview.name
            manifest.write_text(json.dumps(dict(episodes=[row])))
            write_room(manifest, room, edit.get_tool("ffprobe"))
            self.assertNotIn("Test </script>", room.read_text())
            self.assertNotIn(str(work), room.read_text())
            self.assertIn("proof.mp4", room.read_text())
            project["captions"] = [dict(start=0, end=1, y=.27)]
            self.assertEqual(picture(project, {}, work, ffmpeg, "tutorial")[0]["state"], "screen_protected")
            project["clips"][0]["finish_lock"] = True
            self.assertEqual(picture(project, {}, work, ffmpeg, "tutorial")[0]["state"], "locked")
            output = work/"timeline-v03.json"
            finish_file(target, output, edit)
            self.assertEqual(json.loads(target.read_text()), json.loads(output.read_text()))

    def test_direct_silent_with_privacy(self):
        from unittest.mock import patch
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            work = Path(temp).resolve()
            subprocess.run([edit.get_tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=s=640x360:r=30:d=2", "-c:v", "libx264", work/"a.mp4"], check=True)
            intake = dict(platform="local", channel="u40saphuu", shoot="2026-12-14", episode="sample",
                          brief="Demo", sources=[dict(file="a.mp4", path="a.mp4", duration=2, has_audio=False)])
            (work/"intake.json").write_text(json.dumps(intake))
            brief = dict(intake="intake.json", aspect="9:16", profile="tutorial", auto_assets=False, beats=[
                {"id":"button", "candidates":[{"source":"a.mp4", "in":0, "out":2, "evidence":"Nút chọn"}],
                 "screen_blur": [{"x":.05, "y":.1, "w":.1, "h":.1}],
                 "screen_focus":[.5,.32,.08,.06]}])
            path, timeline = work/"brief.json", work/"timeline-v01.json"
            path.write_text(json.dumps(brief))
            with patch.object(edit, "ROOT", work/"engine"):
                edit.direct_episode(path, timeline, preview=True, finish=True)
            result = json.loads((work/"screen-preview-v01.json").read_text())
            self.assertEqual(result["finishing"]["reason"], "silent")
            self.assertEqual(result["finishing"]["shots"][0]["state"], "lens")
            project = json.loads(timeline.read_text())
            filters, _ = edit.clip_filters(project["clips"][0], 0, 2, {"width":640, "height":360},
                                            False, edit.DEFAULT_MIX, 540, 960)
            self.assertLess(filters.index("gblur"), filters.index("[inset0]"))
