"""Offline asset binding, rights reports and real local media integration."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from cut import compile_cut, read_object
import edit
import library
import publish
from sound_design import requested_asset


class LibraryTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name).resolve()
        output = redirect_stdout(StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def save(self, name, data):
        path = self.folder / name
        path.write_text(json.dumps(data))
        return path

    def test_explicit_assets_and_direction(self):
        self.assertIn("foley-paper-01", [row["id"] for row in library.search("tieng giay", "sfx")])
        self.assertFalse(any(row["group"] == "tiktok" for row in library.search("", "music")))
        project = {"music": {"asset": "funked-up"},
                   "sfx": [{"asset": "forest-ambience"}, {"asset": "ui-click-001"}],
                   "graphics": [{"asset": "icon-checkmark"}]}
        library.bind_assets(project, self.folder)
        self.assertEqual(project["graphics"][0]["width"], .16)
        report = library.audit(project, self.folder)
        self.assertEqual([cue["status"] for cue in report["tracks"]], ["cc0"] * 3)
        self.assertEqual(report["needs_review"], 0)
        for request in [{"asset": "ui-click-001"}, {"asset_tags": ["click", "ui"]}]:
            result = requested_asset(request, "detail", "tri-lowtech")
            self.assertTrue(result[1].is_file())
        for cue in [{"asset": "tt-countless"}, {"asset":"icon-checkmark"}, {"asset":"ae-call-out-vertical-story"},
                    {"asset": "desk-grid", "file": "wrong.mp3"}]:
            with self.subTest(cue=cue), self.assertRaises(ValueError):
                library.bind_assets({"music": cue}, self.folder)

    def test_renamed_studio_download_and_publish_pack(self):
        # Exercise the fingerprint check without distributing platform audio.
        source = self.folder / "platform.mp4"
        source.write_bytes(b"platform-only test fixture")
        original = dict(id="tt-countless", path=source, sha256=library.checksum(source),
                        kind="music", group="tiktok", origin={"author":"test", "license":"platform-only", "page":"test"})
        catalog_patch = patch.dict(library.catalog(), {"tt-countless": original})
        catalog_patch.start()
        self.addCleanup(catalog_patch.stop)
        copy = self.folder / "renamed.mp4"
        shutil.copyfile(original["path"], copy)
        project = {"channel": "library-test", "export_episode": "clip", "music": {"file": copy.name}}
        report = library.audit(project, self.folder)
        self.assertEqual(report["tracks"][0]["status"], "platform")
        timeline = self.save("timeline-v01.json", project)
        settings = {"account": "@test", "first_post": "2026-12-13T10:00:00+07:00",
                    "posts": {"clip": {"caption": "Clip"}}}
        folder = self.folder / "pack"
        for name in [copy.name, "missing.wav", timeline.name]:
            project["music"]["file"] = name
            with self.assertRaisesRegex(ValueError, "rights"):
                publish.publish_pack([(timeline, project, self.folder/"clip.mp4")], settings,
                                     folder, lambda *_: None, affiliate=False)
            self.assertFalse(folder.exists())

    def test_evidence_tied_to_file_and_marketplace(self):
        unknown = self.folder / "example.wav"
        unknown.write_bytes(b"unknown")
        project = {"music": {"file": unknown.name}}
        def status():
            return library.audit(project, self.folder)["tracks"][0]["status"]
        self.save("example.wav.rights.json", {"source": "test", "commercial": True, "license": "test",
                  "platforms": ["tiktok"], "sha256": library.checksum(unknown), "evidence": "proof.txt"})
        self.assertEqual(status(), "unknown")
        (self.folder/"proof.txt").write_text("test evidence")
        self.assertEqual(status(), "declared")
        project["platform"] = "youtube"
        self.assertEqual(status(), "unknown")
        project["platform"] = "tiktok"
        unknown.write_bytes(b"changed")
        self.assertEqual(status(), "unknown")

    def test_clean_version_preserves_layers_and_flags_mixed_audio(self):
        project = {"export_episode": "clip", "music": {"asset": "desk-grid"},
                   "sfx": [{"id":"tap"}, {"file":"mix.wav"}], "voiceover":[{"file":"voice.wav"}]}
        for file in ("mix.wav", "voice.wav"):
            (self.folder / file).write_bytes(b"not in catalog")
        source = self.save("timeline-v01.json", project)
        clean = self.folder / "timeline-v02.json"
        report = self.folder / "rights-v01.json"
        library.inspect_timeline(source, dest=report, clean=clean)
        self.assertEqual(read_object(source), project)
        self.assertEqual(read_object(report)["needs_review"], 1)
        new = read_object(clean)
        self.assertNotIn("music", new)
        self.assertEqual(new["export_episode"], "clip-no-music")
        self.assertEqual(new["sfx"], project["sfx"])
        self.assertEqual(new["voiceover"], project["voiceover"])
        with self.assertRaises(ValueError):
            library.inspect_timeline(clean, strict=True)
        with self.assertRaises(ValueError):
            library.inspect_timeline(source, clean=source)

    def test_render_music_sfx_and_animated_png(self):
        tool = edit.get_tool("ffmpeg")
        subprocess.run([tool, "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:r=30:d=1",
                        "-c:v", "libx264", "-threads", "1", self.folder/"a.mp4"], check=True)
        intake = self.save("intake.json", {"channel": "studio", "episode": "test", "platform":"local",
                           "shoot": "2026-12-13", "sources": [{"file":"a.mp4","path":"a.mp4",
                                                              "duration":1,"has_audio":False}]})
        cut = self.save("cut-v01.json", {"shots":[{"source":"a.mp4","id":"first","in":0,"out":1}],
                        "music":{"asset":"funked-up"}, "sfx":[{"asset":"ui-click-001","at":.2}],
                        "graphics":[{"asset":"icon-checkmark","width":.22,"x":.18,"y":.32,
                                     "motion":"rise","opacity":.9,"start":.04,"end":.95}]})
        timeline = self.folder/"sub"/"timeline-v01.json"
        project = compile_cut(intake, cut, timeline)
        edit.store_timeline(timeline, project)
        library.inspect_timeline(timeline, strict=True)
        output = self.folder/"out.mp4"
        edit.render(timeline, output, preview=True)
        def sample(*args):
            return subprocess.check_output([tool,"-v","error","-i",output,*args,"pipe:1"])
        data = sample("-vn","-f","s16le","-ac","1","-ar","8000")
        self.assertGreater(max(memoryview(data).cast('h')), 200)
        frame = sample("-ss","0.50","-frames:v","1","-f","rawvideo","-pix_fmt","gray")
        self.assertGreater(max(frame), 150)
        blank = sample("-frames:v","1","-f","rawvideo","-pix_fmt","gray")
        self.assertLess(max(blank), 20)
