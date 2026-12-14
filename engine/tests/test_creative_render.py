"""Run with PYTHONPATH=engine python3 -m unittest discover -s engine/tests."""

import subprocess
import unittest

from edit import get_tool
from detail_insert import insert_filter
from guide_effect import guide_filter
from transitions import KINDS, blend_join, reference_transition


class CreativeRenderTests(unittest.TestCase):
    def frames(self, filters, count):
        data = subprocess.check_output([
            get_tool("ffmpeg"), "-v", "error", "-filter_complex_threads", "1",
            "-filter_complex", filters, "-map", "[result]", "-frames:v", str(count),
            "-threads:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "-",
        ])
        stride = 72 * 128
        self.assertEqual(len(data), count * stride)
        return [data[i:i+stride] for i in range(0, len(data), stride)]

    def test_transition_ends_on_the_live_frame(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                sources = ("color=white:s=72x128:r=30,format=gray[live];"
                           "color=black:s=72x128:r=30,format=gray[tail];")
                rendered = self.frames(sources + blend_join({"kind": kind, "frames": 6},
                                                          "[live]", "[tail]", "[result]"), 8)
                for i, delivered in enumerate(rendered):
                    expected = reference_transition(bytes(len(delivered)), rendered[-1], 72, kind, min(1, (i+1)/6))
                    self.assertLessEqual(max(abs(a-b) for a, b in zip(delivered, expected)), 1)

    def test_annotations_leave_other_frames_and_the_product_center_clear(self):
        for kind in ("brackets", "span"):
            with self.subTest(kind=kind):
                graph = "color=black:s=72x128:r=30,format=yuv420p"
                graph += guide_filter(kind, [.25, .25, .5, .5], .1, .2) + ",format=gray[result]"
                frames = self.frames(graph, 12)
                self.assertEqual(frames[0], frames[-1])
                self.assertNotEqual(frames[5], frames[0])
                self.assertEqual(frames[5][64*72+36], frames[0][64*72+36])

    def test_detail_panel_preserves_action_and_outside_frames(self):
        src = "testsrc2=size=72x128:rate=30,format=yuv420p"
        spec = {"start_frame": 2, "end_frame": 7, "zoom": 1.5, "focus": [.70, .72],
                "panel": [.1, .1, .6, .25]}
        base = self.frames(src + ",format=gray[result]", 10)
        result = self.frames(src + insert_filter(spec, 72, 128, 10, "panel") + ",format=gray[result]", 10)
        for i in range(10):
            if 2 <= i < 7:
                self.assertNotEqual(result[i], base[i])
                self.assertEqual(result[i][48*72:], base[i][48*72:])
            else:
                self.assertEqual(result[i], base[i])
