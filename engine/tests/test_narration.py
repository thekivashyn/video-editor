"""Narration planning and integration, no model downloads or user audio required."""
from argparse import Namespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import library
import narration as vo
from voice_catalog import CODES, selection
from post_insights import post_insights


class NarrationTests(unittest.TestCase):
    def test_stable_local_voice_ids(self):
        self.assertEqual(len(set(CODES.values())), 30)
        self.assertEqual(selection(" a01 "), ("nano", "Adam"))
        self.assertEqual(selection("B13"), ("turbo", "Adam"))
        self.assertEqual(selection("C04"), ("korva", "Quang Huy"))
        self.assertEqual(selection("D02"), ("supertonic", "M2"))
        with self.assertRaises(ValueError):
            selection("B15")

    def test_no_ambiguous_code(self):
        args = Namespace(action="narrate", model="nano", code="B03", preset=None)
        with self.assertRaisesRegex(ValueError, "code"):
            vo.execute(args, None, 30)
        args.model = None
        with patch.object(vo, "narrate") as call:
            vo.execute(args, None, 30)
            call.assert_called_once()
            self.assertEqual((args.model, args.preset), ("turbo", "Hải Đăng"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.take = {"source": "cam.mov", "in": 2, "out": 5, "reviewed": True, "evidence": "tay gõ phím"}
        self.project = {"channel": "test", "clips": [{"file": "cam.mov", "in": 2, "out": 5}],
                        "hold_terms": ["Red Switch"]}
        self.mix = {"shot": "a", "in": 0, "out": 3, "role": "broll"}
        self.direction = {"question": "Gõ phím?", "sound": {"shots": [self.mix]}, "shots": [
            {"scene": "a", "stage": "hook", "ranked_candidates": [{"take": {"candidate": self.take}}]}]}
        self.options = [{"text": "Nghe thử tiếng gõ phím.", "evidence": ["gõ phím"]}, {"text": "Nghe nè."}]
        self.script = {"lines": [{"shot": "a", "copy": self.options}], "direction": "direction.json"}
        self.args = Namespace(script=self.folder / "copy.json", timeline=self.folder / "timeline-v02.json",
                              output=self.folder / "timeline-v03.json", model="nano", preset="Demo")

    def plan(self):
        return vo.prepare(self.project, self.direction, self.script, 30)

    def test_protect_source_and_shifted_dialogue(self):
        for role in ("proof", "speech"):
            self.mix["role"] = role
            with self.assertRaisesRegex(ValueError, "tiếng thật"):
                self.plan()
        self.mix["role"] = "broll"
        self.project["clips"][0]["protect_audio"] = True
        with self.assertRaises(ValueError):
            self.plan()
        self.project["clips"][0]["protect_audio"] = False
        self.project["field_audio"] = [{"at": 2.8, "in": 9, "out": 10, "role": "speech"}]
        with self.assertRaises(ValueError):
            self.plan()

    def test_stale_or_unreviewed_evidence(self):
        self.take["reviewed"] = False
        with self.assertRaises(ValueError):
            self.plan()
        self.take.update(reviewed=True, source="other.mov")
        with self.assertRaises(ValueError):
            self.plan()
        self.mix["out"] = 2.95
        with self.assertRaisesRegex(ValueError, "lệch"):
            self.plan()

    def test_unsupported_copy_and_first_person(self):
        self.options.extend({"text": text} for text in ("Êm nhất!", "Red Switch nè.", "Mình dùng rồi.",
                                                       "Rộng 50 cm", "Thử Bluetooth", "Bản EK398S"))
        self.assertEqual(len(self.plan()[0]["rejected"]), 6)

    def test_speech_dictionary_preserves_display(self):
        self.options[0]["text"] = "Nghe thử EK398S."
        self.script["pronounce"] = {"EK": "sai", "EK398S": "e ca ba chín tám ét"}
        first = self.plan()[0]["choices"][0]
        self.assertIn("EK398S", first["text"])
        self.assertIn("ba chín tám", first["spoken"])
        self.script["pronounce"]["EK398S"] = "Red Switch"
        with self.assertRaises(ValueError):
            self.plan()

    def test_duplicate_cues_and_existing_narration(self):
        self.script["lines"] *= 2
        with self.assertRaisesRegex(ValueError, "thứ tự"):
            self.plan()
        self.project["voiceover"] = [{"file": "old.wav"}]
        with self.assertRaisesRegex(ValueError, "đã có"):
            self.plan()

    def generate(self, durations):
        for path, data in [(self.args.script, self.script), (self.args.timeline, self.project),
                           (self.folder / "direction.json", self.direction)]:
            vo.write_json(path, data)

        def stub(folder, jobs, model, run):
            for i, duration in enumerate(durations):
                with wave.open(str(folder / f"{i+1:02}.wav"), "wb") as f:
                    f.setparams((1, 2, 8000, 0, "NONE", ""))
                    f.writeframes(b"\x01\x02" * int(8000 * duration))

        with patch.object(vo, "presets", return_value={"Demo": ""}), patch.object(vo, "synthesize", stub):
            vo.narrate(self.args, None, 30)
            with self.assertRaises(ValueError):
                vo.narrate(self.args, None, 30)
        return vo.read_object(self.args.output)

    def test_use_shorter_take_with_srt_and_digest(self):
        result = self.generate([2.9, 1])
        cue, = result["voiceover"]
        self.assertEqual(cue["text"], "Nghe nè.")
        self.assertIn("00:00:01,120", (self.folder / "timeline-v03-voice/voice.srt").read_text())
        self.assertNotIn("voiceover", vo.read_object(self.args.timeline))
        (self.folder / cue["file"]).write_bytes(b"changed")
        self.assertEqual(library.audit(result, self.folder)["tracks"][0]["status"], "changed")

    def test_no_partial_output_on_overrun(self):
        with self.assertRaisesRegex(ValueError, "Rút ngắn"):
            self.generate([3, 4])
        self.assertFalse(self.args.output.exists())
        self.assertFalse((self.folder / "timeline-v03-voice").exists())

    def test_retention_names_only_active_voice(self):
        self.generate([1, 1])
        data = self.folder / "snapshot.json"
        vo.write_json(data, {"video_url": "https://www.tiktok.com/@test/video/12",
                             "posted_at": "2026-01-01T10:00:00+07:00", "observed_at": "2026-01-01T11:00:00+07:00",
                             "retention": [{"at": .5, "pct": 85}, {"at": 1.13, "pct": 75}]})
        rows = post_insights(self.args.output, data, fps=30, source_duration=None)["retention"]
        self.assertEqual(rows[0]["narration"]["text"], self.options[0]["text"])
        self.assertNotIn("narration", rows[1])
