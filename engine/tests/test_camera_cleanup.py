"""Coverage for real FFmpeg paths and synthetic camera/audio motion."""
from array import array
import json
import math
from pathlib import Path
import random
import subprocess
import unittest

from camera_tools import native
from edit import get_tool
import stabilize
import wind


class CameraTests(unittest.TestCase):
    def test_flat_pan_edge_and_unreliable_tracking(self):
        row = (2, .3, 0, 20, 25, .3)
        rows = [row]*29
        def state(rows, focus=None):
            return stabilize.plan(rows, 216, 384, 30, 30, focus)[1]["state"]
        self.assertEqual(state(rows), "steady")
        self.assertEqual(state([(9, 0, 0, 24, 25, .2)]*29), "fast_pan")
        self.assertEqual(state([(0, 0, 0, 0, 0, 0)]*29), "unreliable_motion")
        for i in (5,10,15,20,25):
            rows[i] = (-3, -.5, -.01, 18, 25, .2)
        self.assertEqual(state(rows, [0, .4, .2, .3]), "edge_subject")
        self.assertEqual(state(rows), "stabilized")

    def test_real_translation_correction(self):
        w,h = 216,384
        rng = random.Random(101)
        base = rng.randbytes(w*h)
        shifts = [0,2,0,-2]*7
        raw = b"".join(base[-i:]+base[:-i] for i in shifts)
        def probe(data):
            out = subprocess.check_output([native("motion_estimate"),str(w),str(h)],input=data)
            return [tuple(map(float, line.split())) for line in out.splitlines()]
        rows = probe(raw)
        self.assertAlmostEqual(rows[0][0], 2, delta=.3)
        fix, stats = stabilize.plan(rows, w, h, len(shifts), 30)
        self.assertEqual(stats["state"],"stabilized")
        self.assertLessEqual(fix["crop"],.066)
        clip = {"in": 1, "stabilization":dict(fix, source="walk.mov", fps=30, source_in=1, aspect="9:16")}
        stabilize.validate(clip, Path('walk.mov'), '9:16', 30, len(shifts))
        for bad in (dict(clip, **{"in": 2}), dict(clip, stabilization=dict(fix, path=[]))):
            with self.assertRaises(ValueError):
                stabilize.validate(bad, Path('walk.mov'), '9:16', 30, len(shifts))
        transformed = subprocess.check_output([get_tool("ffmpeg"),"-v","error","-f","rawvideo",
            "-pix_fmt","gray","-s",f"{w}x{h}","-r","30","-i","-","-vf",stabilize.transform(clip,w,h),
            "-f","rawvideo","-"],input=raw)
        self.assertEqual(len(transformed),len(raw))
        self.assertLess(sum(abs(r[0]) for r in probe(transformed)),.45*sum(abs(r[0]) for r in rows))

    def test_bypass_protected_material(self):
        edit = {"shots":[dict(source="a",wind_filter=True)],"field_audio":[dict(source="b", wind_filter=False)]}
        report = {"shots":[dict(role="proof",peak_dbfs=-5)],"field_audio":[dict(role="speech",peak_dbfs=-6)]}
        wind.prepare({"wind_filter":"auto"},edit,report,{},"vlog","ffmpeg")
        self.assertEqual(report["shots"][0]["wind"]["state"],"protected")
        self.assertNotIn("wind_filter", edit["field_audio"][0])
        rows = [{}]
        stabilize.prepare({"stabilize":"auto"},[dict(role="screen",id="a")],rows,{},"vlog",[],"9:16",30,"ffmpeg")
        self.assertEqual(rows[0]["stabilization"]["state"],"protected")
        with self.assertRaises(ValueError):
            wind.prepare({"wind_filter":"bad"}, {}, {}, {}, "vlog", "ffmpeg")


class WindTests(unittest.TestCase):
    def process(self, samples):
        result = subprocess.run([native("wind_filter")], input=samples.tobytes(), capture_output=True, check=True)
        output = array('f', result.stdout)
        stats = json.loads(result.stderr)
        self.assertEqual(len(samples),len(output))
        self.assertEqual(stats["samples"]*2,len(output))
        return output,stats

    def test_quiet_voice_no_delay_and_no_channel_swap(self):
        for n in (123,1024,48319):
            data = array("f")
            for i in range(n):
                data.extend([.06*math.sin(math.tau*i*160/48000),.05*math.cos(math.tau*i*950/48000)])
            out,stats = self.process(data)
            self.assertEqual(stats["strong_seconds"],0)
            self.assertLess(max(abs(a-b) for a,b in zip(data,out)),1e-5)

    def test_gust_recovery_and_voice_harmonics(self):
        data = array("f")
        for i in range(96000):
            t = math.tau*i/48000
            noise = sum(.044*math.sin(f*t) for f in (28,49,83,98,131,204)) if i < 48000 else 0
            clean = .042*math.sin(1300*t)+.03*math.cos(157*t)
            data.extend([clean+noise, clean-noise])
        out,stats = self.process(data)
        self.assertGreater(stats["strong_seconds"],.4)
        def energy(x):
            return sum((x[i]-x[i+1])**2 for i in range(14400,88000,2))
        self.assertLess(energy(out),energy(data)*.12)
        def proj(x):
            return sum(x[2*i]*math.sin(i*math.tau*1300/48000) for i in range(9000,39000))
        self.assertAlmostEqual(proj(out)/proj(data),1.,delta=.005)
        self.assertLess(max(abs(a-b) for a,b in zip(data[-9600:],out[-9600:])),.0002)
