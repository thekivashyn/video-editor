"""Frame grids, quality-guided trims, recorded audio, subtitles and the decoded mix."""
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from cut import compile_cut, read_object
import edit
import field_audio
from frame_edit import WindowUnavailable
import library
import rhythm
from screening import audio_samples, screen_export
import smart_trim
from transcript import srt_cues


class TimingTests(unittest.TestCase):
    def test_no_cumulative_error_and_cold_open(self):
        counts = [3, 4, 3, 2]*30
        frames = rhythm.grid(counts, 82, 30)
        for i in range(len(frames)):
            self.assertLessEqual(abs(sum(frames[:i+1])-sum(counts[:i+1])*1800/82), .5)
        for bad in (True, 0, -2, 1.2, "4"):
            with self.assertRaises(ValueError):
                rhythm.grid([bad], 82, 30)

    def test_real_pulses_and_weak_signal_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            for name, signal in [('clicks',"aevalsrc=if(lt(mod(t+0.4\\,0.5)\\,0.03)\\,0.6\\,0):s=8000:d=8"),
                                 ('flat',"anullsrc=r=8000:cl=mono:d=8")]:
                p = Path(root)/(name+'.wav')
                ff = edit.get_tool("ffmpeg")
                subprocess.run([ff,"-v","error","-f","lavfi","-i",signal,p],check=True)
                cue, method, _ = rhythm.phase(ff,p,library.checksum(p),120,1)
                if name=="clicks":
                    self.assertEqual(method,"onsets")
                    self.assertAlmostEqual(cue,1.10,delta=.023)
                else:
                    self.assertEqual((cue,method),(1,"catalog"))

    def test_grid_only_and_opt_out(self):
        beats = [{"id":"a","smart_trim":{"beats":4}},{"id":"b","smart_trim":{"beats":3}}]
        def plan(b, opts):
            return rhythm.prepare(opts,b,"montage","episode",fps=30,ffmpeg="ffmpeg",minimum=1,maximum=None)
        for mode in ["off","cml"]:
            opts = {"auto_assets":{"music":mode},"rhythm":{"bpm":80}}
            result = plan(beats, opts)
            self.assertEqual(result["frames"],{"a":90,"b":68})
            self.assertNotIn("music",opts)
            with self.assertRaises(ValueError):
                plan(beats,{"auto_assets":{"music":mode}})
            with self.assertRaises(ValueError):
                plan([beats[0],{"id":"skip"},beats[1]],opts)
        with self.assertRaises(ValueError):
            plan(beats,{"auto_assets":{"music":"scene"}})

    def test_trim_avoids_dark_shaky_and_soft_patches(self):
        samples = [(0,.96,5,0)]*15 + [(2,0,24,6)]*15 + [(12,0,1,0)]*30
        first, why = smart_trim.best_span(samples,24,0,36,30)
        self.assertGreaterEqual(first,30)
        self.assertLess(why["cost"],why["first_cost"])
        self.assertEqual(why["windows"],37)

    def test_music_shortlist_obeys_mandatory_frames_and_hold(self):
        take = {"source": "a", "in": 1, "out": 5, "reviewed": True}
        scene = {"id": "light", "role": "broll", "smart_trim": {"beats": 3, "keep": [2, 3.3]},
                 "min_hold": .85, "max_hold": 2.5, "candidates": [take]}
        self.assertFalse(rhythm.fits(scene, 30, 30))
        self.assertTrue(rhythm.fits(scene, 45, 30))
        self.assertFalse(rhythm.fits(scene, 90, 30))
        with self.assertRaises(ValueError):
            rhythm.fits({**scene, "candidates": [None]}, 45, 30)
        with patch("rhythm.library.asset", return_value={"duration": 4, "analysis": {"bpm": 120}}):
            with self.assertRaisesRegex(ValueError, "không đủ dài"):
                rhythm.prepare({"music": {"asset": "short", "in": 3}}, [scene], "vlog", "ep",
                               fps=30, ffmpeg="ffmpeg", minimum=1, maximum=None)

    def test_keep_and_evidence_survive_while_speech_and_masks_stay_locked(self):
        p = Path(__file__)
        candidate = {"source":p.name,"in":0,"out":4,"reviewed":True}
        beat = {"id":"go","role":"ambience","smart_trim":{"duration":1.2,"keep":[.55,.88]},
                "caption_intents":[{"evidence_time":{"source":p.name,"at":1.49}}]}
        def select(**extra):
            with patch("smart_trim.scan",return_value=[(10,0,1,0)]*120):
                return smart_trim.choose(candidate,{**beat,**extra},p,4,ffmpeg="ffmpeg",fps=30)
        take = select()
        self.assertLessEqual(take["in"],.55)
        self.assertGreater(take["out"],1.49)
        self.assertAlmostEqual(take["out"]-take["in"],1.2)
        for key in ["speech","proof"]:
            with self.assertRaises(ValueError):
                select(audio_role=key)
        for key in ["dialogue","demo","screen"]:
            with self.assertRaises(ValueError):
                select(role=key)
        candidate["screen_blur"] = [{"points":[]}]
        with self.assertRaises(ValueError):
            select()
        candidate.pop("screen_blur")
        with self.assertRaises(WindowUnavailable):
            select(smart_trim={"duration":.6,"keep":[.55,.88]})
        candidate["reviewed"] = False
        with self.assertRaises(WindowUnavailable):
            select()

    def test_bad_bridges_do_not_escape_timeline(self):
        row = dict(source="a",shot="s",reviewed=True,role="speech",**{"in":0,"out":1})
        for patch_ in ({"reviewed":False},{"source":"x"},{"in":1},{"lead":.1},{"out":2.05},
                       {"shot":"unknown"},{"role":"music"},{"at":2}):
            with self.assertRaises(ValueError):
                list(field_audio.spans([{**row,**patch_}],{"s":(0,2)},2,{"a":{"duration":3}}))
        with self.assertRaises(ValueError):
            list(field_audio.spans([row,row],{"s":(0,2)},2,{"a":{"duration":3}}))


class ProductionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.path = self.root / "episode" / "timeline-v01.json"
        self.ff = edit.get_tool("ffmpeg")
        self.silent = redirect_stdout(StringIO())
        self.silent.__enter__()
        self.addCleanup(self.silent.__exit__,None,None,None)
        sources = []
        for key,freq in (("pic",420),("voice",905)):
            file = key+".mp4"
            subprocess.run([self.ff,"-nostdin","-v","error","-f","lavfi","-i","testsrc2=s=144x256:r=30:d=5",
                            "-f","lavfi","-i",f"sine=frequency={freq}:duration=5","-c:v","libx264","-threads","1",
                            "-c:a","aac",self.root/file],check=True)
            sources.append(dict(file=file,path=file,duration=5,has_audio=True))
        self.intake = self.save("intake.json",dict(sources=sources,episode="walk",platform="local",
                    channel="studio",shoot="2026-12-13",brief="Nghe chuyện đi bộ"))
        self.beats = [dict(id="s"+str(i),role="broll",candidates=[{"source":"pic.mp4","in":i,
                      "out":i+1,"evidence":"Bước chân trên phố","reviewed":True}]) for i in range(4)]
        self.field = dict(source="voice.mp4",shot="s1",lead=.30,role="speech",reviewed=True,
                          **{"in":1.1,"out":2.86,"captions":[{"in":1.16,"out":2.74,"text":"Đi cùng nhau."}]})

    def save(self,name,data):
        path = self.root/name
        path.write_text(json.dumps(data))
        return path

    def direct(self, **extras):
        brief = dict(profile="vlog",aspect="9:16",beats=self.beats,auto_assets=False,
                     intake="intake.json",field_audio=[self.field])
        edit.direct_episode(self.save("brief.json",{**brief,**extras}),self.path)
        return read_object(self.path)

    def test_no_voice_or_sfx_over_proof(self):
        for role in ("speech","proof"):
            self.beats[2]["audio_role"] = role
            with self.assertRaisesRegex(ValueError,"field_audio"):
                self.direct()
            self.assertFalse(self.path.exists())
        self.beats[2]["mute_source"] = True
        with self.assertRaises(ValueError):
            self.direct(field_audio=[])

    def test_cleanup_on_dialogue_and_split_camera_audio(self):
        # Simultaneous voiced harmonic and broad sub-bass. One recording
        # supplies visible dialogue and later bridges a different picture.
        source = self.root/"wind.mp4"
        signal = "+".join(f"0.055*sin(2*PI*{f}*t)" for f in (28,49,83,98,131,204,905))
        subprocess.run([self.ff,"-v","error","-i",self.root/"pic.mp4","-f","lavfi",
                        "-i",f"aevalsrc={signal}:s=48000:d=5","-map","0:v","-map","1:a",
                        "-c:v","copy","-c:a","aac",source], check=True)
        intake = read_object(self.intake)
        intake["sources"].append(dict(file=source.name,path=source.name,duration=5,has_audio=True))
        self.save("intake.json",intake)
        self.beats[0]["audio_role"] = "speech"
        self.beats[0]["candidates"][0]["source"] = source.name
        self.field.update(source=source.name, lead=0)
        project = self.direct(wind_filter="auto",stabilize="auto")
        self.assertTrue(project["clips"][0]["wind_filter"])
        self.assertTrue(project["field_audio"][0]["wind_filter"])
        self.assertNotIn("wind_filter",project["clips"][2])
        output = self.root/"test-mix.mp4"
        edit.render(self.path, output, preview=True)
        report = screen_export(self.path,output,ffmpeg=self.ff,ffprobe=edit.get_tool("ffprobe"))
        self.assertGreater(report["field_checks"][0]["median_match"],.8)

    def test_screen_warns_if_export_has_wrong_recording(self):
        self.direct()
        # Swap the mix for the 420 Hz picture track, keeping the entire picture intact.
        good, bad = self.root/"mix.mp4", self.root/"wrong.mp4"
        edit.render(self.path, good, preview=True)
        subprocess.run([self.ff, "-v", "error", "-i", good, "-i", self.root/"pic.mp4",
                        "-map", "0:v", "-map", "1:a", "-c", "copy", "-shortest", bad], check=True)
        for path, wrong in ((good, False), (bad, True)):
            report = screen_export(self.path, path, ffmpeg=self.ff, ffprobe=edit.get_tool("ffprobe"))
            warnings = [w for w in report["human_review"] if w["code"] == "listen_to_field_audio"]
            self.assertEqual(len(report["field_checks"]), 1)
            self.assertEqual(bool(warnings), wrong)
            if wrong:
                self.assertEqual((warnings[0]["start"], warnings[0]["end"]), (.7, 2.46))

    def test_j_l_cuts_rebase_mix_and_preserve_one_sentence(self):
        self.beats[1]["effects"] = [{"purpose":"detail","at":.2}]
        self.beats[3]["mute_source"] = True
        timeline = self.direct()
        self.assertFalse(timeline.get("sfx"))
        self.assertEqual(len(timeline["captions"]),1)
        self.assertEqual(len(srt_cues(self.path.with_name("subtitles-v01.srt"))),1)
        self.assertAlmostEqual(timeline["field_audio"][0]["at"],.7)
        self.assertEqual(compile_cut(self.intake,self.path.with_name("cut-v01.json"),self.path),timeline)
        info = read_object(self.path.with_name("direction-v01.json"))
        self.assertEqual(info["sound"]["field_audio"][0]["covered"],["s0","s1","s2"])
        self.assertFalse(any(row["warnings"] for row in info["captions"]))
        self.assertEqual(library.audit(timeline,self.path.parent)["tracks"][0]["status"],"camera")
        mp4 = self.root/"mix.mp4"
        edit.render(self.path,mp4,preview=True)
        def power(at,freq):
            samples = audio_samples(mp4,at,.16,self.ff)
            return abs(sum(x*math.sin(2*math.pi*freq*i/4000) for i,x in enumerate(samples))) + abs(
                       sum(x*math.cos(2*math.pi*freq*i/4000) for i,x in enumerate(samples)))
        for at in (.79,1.42,2.13):
            self.assertGreater(power(at,905),max(100,25*power(at,420)))
        self.assertGreater(power(.2,420),max(100,20*power(.2,905)))
        self.assertLess(max(map(abs,audio_samples(mp4,3.2,.45,self.ff))),4)
        (self.root/"voice.mp4").write_bytes(b"changed")
        self.assertEqual(library.audit(timeline,self.path.parent)["needs_review"],1)

    def test_auto_music_drives_real_edits(self):
        for i, beat in enumerate(self.beats[1:]):
            beat.update(smart_trim={"beats":1},mute_source=True)
        timeline = self.direct(field_audio=[],auto_assets={"style":"lofi","variant":"river"})
        report = read_object(self.path.with_name("direction-v01.json"))
        clock = report["rhythm"]
        self.assertEqual(clock["at"],1)
        self.assertEqual(timeline["music"]["at"],1)
        self.assertEqual(report["auto_assets"]["beds"][0]["id"],clock["asset"])
        self.assertTrue(all("trim_decision" in s["ranked_candidates"][0]["take"]["candidate"]
                            for s in report["shots"][1:]))
        self.assertAlmostEqual(report["duration"],1+round(3*1800/clock["bpm"])/30)
        self.assertEqual(library.audit(timeline,self.path.parent)["needs_review"],0)
