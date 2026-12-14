"""Cover TikTok post analytics and the local publishing handoff."""

import unittest
from pathlib import Path

from post_insights import read_metrics, retention_by_scene, scene_spans
from publish import make_queue


class TikTokFeedbackTests(unittest.TestCase):
    def test_retention_maps_cut_boundary_and_last_frame(self):
        project = {"clips": [
            {"file": "a.mov", "in": 4, "out": 6},
            {"file": "b.mov", "out": 2, "incoming_transition": {"kind": "dissolve", "frames": 4}},
        ]}
        spans = scene_spans(project, 30, self.fail)
        points = [{"at": at, "pct": pct} for at, pct in [(1.99, 80), (2, 64), (2.1, 60), (4, 0)]]
        first, cut, live, last = retention_by_scene(points, spans, 30)
        self.assertEqual((first["scene"], cut["scene"], live["scene"], last["scene"]), (1, 2, 2, 2))
        self.assertEqual((cut["source_file"], cut["source_at"], cut["transition_from_scene"]), ("b.mov", 0, 1))
        self.assertNotIn("transition_from_scene", live)
        self.assertAlmostEqual(last["source_at"], 59 / 30, places=6)
        self.assertEqual(last["pct"], 0)
        with self.assertRaises(ValueError):
            retention_by_scene(points[::-1], spans, 30)

    def test_unknown_metrics_stay_missing_and_zero_is_preserved(self):
        self.assertEqual(read_metrics({"metrics": {"views": 0, "search_view_pct": None}}), {"views": 0})
        with self.assertRaises(ValueError):
            read_metrics({"metrics": {"completion_pct": 101}})

    def test_queue_sets_checks_for_pending_posts_and_preserves_scheduled_posts(self):
        settings = {
            "account": "@tri.lowtech",
            "first_post": "2026-12-10T08:00+07:00",
            "product": {"id": "123", "label": "Bàn phím"},
            "posts": {
                "one": {"caption": "Gõ thử bàn phím", "ai_label_required": True},
                "two": {"caption": "Mở hộp", "status": "scheduled",
                        "studio_url": "https://www.tiktok.com/@tri.lowtech/video/123"},
            },
        }
        prepared = [(None, {"channel": "tri-lowtech", "export_episode": slug}, Path(f"{slug}.mp4"))
                    for slug in settings["posts"]]
        pending, scheduled = make_queue(prepared, settings, affiliate=True)["posts"]
        self.assertEqual(pending["studio_checks"], {
            "commercial_disclosure": "paid_partnership", "music_rights": "commercial", "ai_label_required": True,
        })
        self.assertNotIn("studio_checks", scheduled)
        settings["posts"]["one"]["ai_label_required"] = "false"
        with self.assertRaises(ValueError):
            make_queue(prepared, settings, affiliate=True)
