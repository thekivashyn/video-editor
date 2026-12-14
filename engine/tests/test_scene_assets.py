"""Editorial selection, commercial source controls and a real multi-bed render."""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import edit
import library
from cut import compile_cut, music_windows, read_object
from scene_assets import plan_assets
from screening import audio_samples, best_match
from studio_assets import get_asset


class AutoPlanTests(unittest.TestCase):
    def test_studio_textures_resolve_with_the_cc0_catalog(self):
        for key in ("signal-grid", "bench-ticks", "kraft-fibre", "brushed-alloy", "ui-click-001"):
            with self.subTest(key=key):
                self.assertTrue(get_asset(key)["path"].is_file())

    def plan(self, *, notes=None, controls=True, role="broll", layout=None, **fields):
        notes = notes or ["Hai tay mở hộp", "Bật đèn RGB"]
        shots = [{"id": f"s{i}", "source":"cam.mp4", "in":i*8, "out":i*8+8, "role":role}
                 for i in range(len(notes))]
        edit = dict(shots=shots, captions=[], **fields)
        if layout:
            edit["captions"] = [{"shot":"s0","start":0,"end":3}]
        beats = [{"id":s["id"]} for s in shots]
        takes = [{"reviewed": True, "description": n} for n in notes]
        brief = {"auto_assets":controls,"episode":"sample","affiliate":True}
        report = plan_assets(edit, brief, beats, takes, layout or [], "product","9:16",
                             (.065,.13,.76,.64),30,None,metrics=[{"motion":12} for _ in shots])
        return edit,report

    def test_choose_reviewed_action_and_preserve_caption_area(self):
        edit,report = self.plan(layout=[{"bounds":[.05,.1,.3,.26]}])
        self.assertEqual(edit["shots"][0]["effects"][0]["asset"], "ui-open-001")
        self.assertEqual(edit["graphics"][0]["asset"],"particle-star-01")
        self.assertGreater(edit["graphics"][0]["x"],.6)
        self.assertEqual([s["style"] for s in report["scenes"]], ["upbeat","synthwave"])
        self.assertEqual(report["cml"]["market"], "VN")
        self.assertEqual(len(report["beds"]),1)
        self.assertIn(report["beds"][0]["license"], ("CC0 1.0","workspace-original"))
        self.assertEqual(report["beds"], self.plan()[1]["beds"])

    def test_opt_out_clean_cml_and_authored_bed(self):
        edit,report = self.plan(controls={"music":"cml","sfx":False,"graphics":False})
        self.assertEqual(report["beds"], [])
        self.assertNotIn("music", edit)
        self.assertNotIn("graphics", edit)
        self.assertFalse(any("effects" in s for s in edit["shots"]))
        self.assertEqual(len(report["cml"]["suggestions"]),3)
        self.assertTrue(all(c["seconds"]>=16 for c in report["cml"]["suggestions"]))
        edit,report = self.plan(music={"asset":"desk-grid","db":-29})
        self.assertEqual(edit["music"],{"asset":"desk-grid","db":-29})
        edit,_ = self.plan(role="dialogue")
        self.assertFalse(any("effects" in s for s in edit["shots"]))
        self.assertNotIn("graphics", edit)
        # A silent screencast can have a click, but we need protected regions to place an icon.
        edit,_ = self.plan(role="screen",notes=["Chạm nút đổi chế độ"])
        self.assertTrue(edit["shots"][0]["effects"][0]["allow_silent_product"])
        self.assertNotIn("graphics",edit)
        edit,_ = self.plan(notes=["Chưa kết nối thành công"])
        self.assertNotIn("graphics", edit)
        self.assertNotIn("effects", edit["shots"][0])

    def test_musical_changes_are_validated_and_audited(self):
        project,_ = self.plan(controls={"music":"scene"})
        self.assertEqual([end for _,_,end in music_windows(project,16)],[8,16])
        library.bind_assets(project,Path.cwd())
        self.assertEqual(len(library.audit(project,Path.cwd())["tracks"]),2)
        project["music_changes"][0]["at"]=0
        with self.assertRaises(ValueError):
            list(music_windows(project,16))
        project["music_changes"]=[{"asset":"tt-countless", "at":8}]
        with self.assertRaises(ValueError):
            library.bind_assets(project,Path.cwd())
        with self.assertRaises(ValueError):
            self.plan(controls={"style":"not-a-genre"})

    def test_direct_two_music_sections_protect_camera_in_between(self):
        with tempfile.TemporaryDirectory() as scratch, redirect_stdout(io.StringIO()):
            root = Path(scratch).resolve()
            source = root/"source.mp4"
            tool = edit.get_tool("ffmpeg")
            subprocess.run([tool, "-v","error","-f","lavfi","-i","testsrc2=s=256x144:r=30:d=6",
                            "-f","lavfi","-i","sine=frequency=713:duration=6","-c:v","libx264",
                            "-threads","1","-c:a","aac",source],check=True)
            intake = {"channel":"studio","platform":"local","episode":"auto","shoot":"2026-12-13",
                      "brief":"Thử sản phẩm","sources":[{"file":"source.mp4","path":"source.mp4",
                                                       "duration":6,"has_audio":True}]}
            (root/"intake.json").write_text(json.dumps(intake))
            notes = ["Tay bấm chuột", "Gõ thử tiếng thật", "Bật đèn RGB"]
            roles = ["broll","proof","broll"]
            beats = [{"id":f"b{i}","audio_role":role,"candidates":[{"source":source.name,"in":i*2,"out":i*2+2,
                      "evidence":notes[i],"reviewed":True}]} for i,role in enumerate(roles)]
            brief = {"profile":"montage","intake":"intake.json","beats":beats,"auto_assets":{"music":"scene"}}
            (root/"brief.json").write_text(json.dumps(brief))
            t = root/"edit"/"timeline-v01.json"
            with patch.object(edit,"ROOT",root/"engine"):
                edit.direct_episode(root/"brief.json", t)
            timeline = read_object(t)
            self.assertEqual(timeline["music"]["mute_ranges"],[[2,4]])
            self.assertEqual(timeline["music_changes"][0]["at"],4)
            self.assertEqual(len(timeline["sfx"]),1)
            self.assertEqual(len(timeline["graphics"]),1)
            self.assertEqual(library.audit(timeline,t.parent)["needs_review"],0)
            clean = t.with_name("timeline-v02.json")
            library.inspect_timeline(t,clean=clean,strict=True)
            self.assertNotIn("music_changes",read_object(clean))
            self.assertNotIn("music",read_object(clean))
            self.assertEqual(compile_cut(root/"intake.json",t.with_name("cut-v01.json"),t), timeline)
            out = root/"auto.mp4"
            edit.render(t,out,preview=True)
            # Check actual AAC, not just the declared mute ranges.
            for cue, start, end in music_windows(timeline,6):
                ref = audio_samples((t.parent/cue["file"]).resolve(),cue["in"]+.6,.8,tool)
                audio = audio_samples(out,start+.6,.8,tool)
                self.assertGreater(best_match(audio,ref,150,2500,100),.45)
            dry = audio_samples(source,2.25,1.5,tool)
            actual = audio_samples(out,2.25,1.5,tool)
            self.assertGreater(best_match(actual,dry,150,5100,100),.97)
