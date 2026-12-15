"""Product evidence on the source clock, both openings and the decoded mix."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from director import plan_sequence
from copy_desk import choose_copy, held_terms
import edit
from library import audit
from product_test import ProductTest
from publish import make_queue, publish_pack
from screening import screen_export
from studio import plan_card


def action(name, duration=3, start=0):
    return {"id": name, "source": name, "in": start, "out": start+duration, "reviewed": True,
            "tags": [name], "description": name, "evidence": name, "metrics": {"has_audio": True}}


def check(name, start=.2):
    return {"source": name, "label": name, "in": start, "out": start+1, "sound": True}


class PlanningTests(unittest.TestCase):
    def test_hold_terms_keep_model_and_units_distinct(self):
        terms = ["EK398", "Red Switch", "4.000 mAh"]
        self.assertEqual(held_terms("E-DRA EK398S", terms), [])
        self.assertEqual(held_terms("EK398, RED-switch · 4000mAh", terms), terms)
        self.assertEqual(held_terms("EK398S, 400 mAh", terms), [])
        for stage in ("hook","post"):
            chosen, trace = choose_copy([{"text":"Thử EK398 Red Switch"}, {"text":"Thử EK398S"}],
                action=action("phím"), claims=[], claim_ids=[], channel="tri-lowtech", seconds_available=5,
                previous=[], question="Thử EK398", stage=stage, hold_terms=terms)
            self.assertEqual(chosen["text"],"Thử EK398S")
            self.assertIn("Red Switch",trace["alternatives"][0]["reasons"][0])

    def test_hold_terms_cover_changed_post_and_shopping_label(self):
        settings = {"account":"@test", "first_post":"2026-12-14T10:00:00+07:00",
                    "posts":{"clip":{"caption":"EK398S"}},"product":{"id":"123","label":"EK398"}}
        project = {"channel":"test","export_episode":"clip","hold_terms":["EK398"]}
        with self.assertRaisesRegex(ValueError, "Nhãn giỏ"):
            make_queue([(None,project,Path("clip.mp4"))],settings,affiliate=True)
        settings["product"]["label"]="EK398S"
        settings["posts"]["clip"]["caption"]="Thử EK398"
        with self.assertRaisesRegex(ValueError, "Caption đăng"):
            make_queue([(None,project,Path("clip.mp4"))],settings,affiliate=True)

    def test_invalid_configuration(self):
        for options in ({"checks":[]}, {"checks":[check("a")], "match_gain":True},
                        {"checks":[check("a"),check("a") | {"label":"new"}]},
                        {"checks":[check("a")], "answer_by":True},
                        {"checks":[check("a") | {"sound":"false"}]},
                        {"checks":[check("a") | {"out":.4}]},
                        {"checks":[check("a") | {"background":False}]}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                ProductTest(options)

    def test_whole_interval_must_be_reviewed_and_visible_after_rounding(self):
        test = ProductTest({"checks":[check("a",.01)]})
        for q in (action("b"), action("a",1.012), action("a",start=.1), action("a") | {"reviewed":False}):
            self.assertTrue(test.assess([q])["issues"])
        self.assertFalse(test.assess([action("a")])["issues"])

    def test_sequence_prefers_earlier_proof_to_better_scored_angle(self):
        def take(name, n, rating):
            return {"candidate":action(name,n), "frames":n*30, "score":rating, "usable_for_beat":True}
        opts = [[take("long",5,92),take("short",2,70)], [take("wrong",12,98),take("proof",12,65)]]
        beats = [{"id":name,"stage":name} for name in ("hook","proof")]
        test = ProductTest({"answer_by":3,"checks":[check("proof")]})
        normal,_ = plan_sequence(beats,opts,{},1,None)
        self.assertEqual([a["source"] for a in normal],["long","wrong"])
        picked,_ = plan_sequence(beats,opts,{},1,None,test=test)
        self.assertEqual([a["source"] for a in picked],["short","proof"])
        with self.assertRaisesRegex(ValueError,"muộn"):
            plan_sequence(beats,opts,{},1,None,test=ProductTest({"answer_by":1,"checks":[check("proof")]}))

    def test_only_one_opening_delivers_the_promised_sound(self):
        actions = [action(x, 10) for x in ("gõ","hộp","nghiêng","chốt")]
        card = {"id":"go", "question":"Gõ nghe sao?", "hooks":[{"queries":[x]} for x in ("gõ","hộp")],
                "beats":[{"stage":"proof","queries":["nghiêng"]},{"stage":"close","queries":["chốt"]}],
                "product_test":{"checks":[check("gõ"),check("nghiêng")],"match_gain":True}}
        plan = plan_card(card, actions, [])
        self.assertFalse(plan["ready"])
        self.assertFalse(plan["product_test"]["a"]["issues"])
        self.assertIn("Mở B",plan["missing"][0])
        card["hooks"][0]["queries"] = ["mở"]
        card["beats"].insert(0,{"stage":"proof","queries":["gõ"]})
        plan = plan_card(card, actions+[action("mở")], [])
        self.assertTrue(plan["ready"])
        self.assertEqual(len(plan["product_test"]["b"]["checks"]),2)
        actions[0]["metrics"]["has_audio"] = False
        self.assertFalse(plan_card(card, actions+[action("mở")], [])["ready"])
        actions[0]["metrics"]["has_audio"] = True
        card["beats"][0]["mute_source"] = True
        self.assertFalse(plan_card(card, actions+[action("mở")], [])["ready"])


class ProductRenderTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.ff = edit.get_tool("ffmpeg")
        self.probe = edit.get_tool("ffprobe")
        self.timeline = self.root/"timeline-v01.json"
        self.quiet = redirect_stdout(StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__,None,None,None)
        self.clips = []
        self.beats = []
        for n, name in enumerate(("open","part","close")):
            file = name+".mp4"
            subprocess.run([self.ff,"-v","error","-f","lavfi","-i","testsrc2=s=144x256:d=2:r=30",
                            "-f","lavfi","-i",f"anoisesrc=color=pink:r=48000:d=2:seed={n+1}:amplitude={.45/(n+1)}",
                            "-c:v","libx264","-threads","1","-c:a","aac",self.root/file],check=True)
            self.clips.append(dict(file=file,path=file,has_audio=True,duration=2))
            self.beats.append(dict(id=name,stage=("hook","proof","close")[n],purpose=name,
                                   candidates=[action(file,1.7)]))
        self.save("intake.json",dict(channel="tri-lowtech",platform="local",shoot="2026-12-08",
                                     episode="demo",sources=self.clips))
        self.brief = dict(profile="product", intake="intake.json", question="Gõ nghe sao?", takeaway="Thử hai góc.",
                          beats=self.beats, auto_assets=False,wind_filter="auto",
                          product_test={"answer_by":1,"match_gain":True,
                                        "checks":[check("open.mp4") | {"background":"clear"},
                                                  check("part.mp4") | {"background":"Có tiếng từ loa."}]})

    def save(self,name,data):
        file = self.root/name
        file.write_text(json.dumps(data))
        return file

    def direct(self):
        edit.direct_episode(self.save("brief.json",self.brief),self.timeline)
        return json.loads(self.timeline.read_text())

    def test_automatic_protection_and_decoded_gain(self):
        t = self.direct()
        a,b,other = t["clips"]
        self.assertEqual(a["source_db"],b["source_db"])
        self.assertNotIn("test_audio",other)
        for clip in (a,b):
            self.assertTrue(clip["protect_audio"])
            self.assertNotIn("wind_filter",clip)
        report = audit(t,self.root)
        self.assertEqual([row["status"] for row in report["tracks"]],["camera","background"])
        self.assertEqual(report["needs_review"],1)
        queue = {"account":"@test", "first_post":"2026-12-14T10:00:00+07:00",
                 "posts":{"demo":{"caption":"Thử tiếng"}}}
        with self.assertRaisesRegex(ValueError,"test_audio"):
            publish_pack([(self.timeline, dict(t,channel="test",platform="tiktok"),self.root/"demo.mp4")],
                         queue,self.root/"pack",lambda *_:None,affiliate=False)
        self.assertFalse((self.root/"pack").exists())
        mp4 = self.root/"demo.mp4"
        edit.render(self.timeline,mp4,preview=True)
        rendered = screen_export(self.timeline,mp4,ffmpeg=self.ff,ffprobe=self.probe)
        self.assertFalse(rendered["findings"])
        self.assertIn("test_background",[x["code"] for x in rendered["human_review"]])
        self.assertLess(rendered["product_test"]["gain_spread_db"],.5)
        self.assertTrue(all(row["source_match"]>.85 for row in rendered["product_test"]["checks"]))
        a["in"] += .01
        self.assertEqual(audit(t,self.root)["tracks"][0]["status"],"changed")
        a["in"] = 0
        (self.root/"open.mp4").write_bytes(b"replaced")
        self.assertEqual(audit(t,self.root)["tracks"][0]["status"],"changed")

    def test_mute_or_bad_edit_fails_before_delivery(self):
        self.beats[0]["candidates"][0]["mute_source"] = True
        with self.assertRaisesRegex(ValueError,"tiếng camera"):
            self.direct()
        self.assertFalse(self.timeline.exists())
        self.beats[0]["candidates"][0]["mute_source"] = False
        self.beats[0]["candidates"][0]["fade_in"] = .5
        with self.assertRaisesRegex(ValueError,"fade"):
            self.direct()
        self.assertFalse(self.timeline.exists())

    def test_authored_label_cannot_bypass_hold(self):
        self.brief["hold_terms"] = ["Red Switch"]
        self.beats[1]["caption_intents"] = [
            {"purpose":"proof", "text":"Gõ thử", "label":"Red Switch", "start":0, "end":1.6}]
        with self.assertRaisesRegex(ValueError, "chờ xác minh"):
            self.direct()
        self.assertFalse(self.timeline.exists())

    def test_noise_after_test_does_not_qualify_silent_section(self):
        subprocess.run([self.ff,"-v","error","-i",self.root/"open.mp4","-af",
                        "volume=0:enable='lt(t,1.35)'","-c:v","copy","-c:a","aac",self.root/"late.mp4"],
                       check=True)
        self.clips[0].update(file="late.mp4",path="late.mp4")
        self.save("intake.json",dict(channel="tri-lowtech",platform="local",shoot="2026-12-08",
                                     episode="demo",sources=self.clips))
        self.brief["product_test"]["checks"][0]["source"] = "late.mp4"
        self.beats[0]["candidates"][0]["source"] = "late.mp4"
        with self.assertRaisesRegex(ValueError, "tiếng camera"):
            self.direct()
