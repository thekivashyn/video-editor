"""Sample the framed image behind a caption and estimate how hard light text is to read."""

from functools import lru_cache
import math
from pathlib import Path
import subprocess


WIDTH, HEIGHT = 90, 160
BACKED_STYLES = {"paper", "pill", "workbench"}


def _edges(frame):
    """Mark local luminance edges at phone-preview resolution."""
    output = bytearray(len(frame))
    for offset in range(len(frame)):
        value = frame[offset]
        across = abs(value - frame[offset - 1]) if offset % WIDTH else 0
        above = abs(value - frame[offset - WIDTH]) if offset >= WIDTH else 0
        output[offset] = int(max(across, above) >= 24)
    return bytes(output)


def _linear(value):
    gamma = value / 255
    return gamma / 12.92 if gamma <= .04045 else ((gamma + .055) / 1.055) ** 2.4


LINEAR = tuple(_linear(value) for value in range(256))


class CaptionBackground:
    def __init__(self, times, frames):
        if not times or len(times) != len(frames) or any(len(frame) != WIDTH * HEIGHT for frame in frames):
            raise ValueError("Khung nền caption thiếu hoặc sai kích thước.")
        self.samples = [(at, frame, _edges(frame)) for at, frame in zip(times, frames, strict=True)]

    def evaluate(self, box, style):
        """Estimate risk inside a normalized left,top,right,bottom box on the final crop.

        Contrast is a gray-image proxy for cream text against the bright 15% of its
        background. Text contours and any partial marker backing are not simulated.
        """
        x0, y0, x1, y1 = box
        if not all(math.isfinite(v) for v in box) or not (x1 > x0 and y1 > y0):
            raise ValueError("Vùng nền chữ cần có bề rộng và chiều cao dương.")
        left, right = max(0, math.floor(x0 * WIDTH)), min(WIDTH, math.ceil(x1 * WIDTH))
        top, bottom = max(0, math.floor(y0 * HEIGHT)), min(HEIGHT, math.ceil(y1 * HEIGHT))
        if left >= right or top >= bottom:
            raise ValueError("Vùng chữ nằm ngoài khung đã crop.")
        spans = [slice(y * WIDTH + left, y * WIDTH + right) for y in range(top, bottom)]
        area = (right - left) * (bottom - top)
        scores = []
        for at, frame, edges in self.samples:
            patch = b"".join(frame[span] for span in spans)
            bright_p85 = sorted(patch)[round(.85 * (area - 1))]
            backdrop, ink = LINEAR[bright_p85], LINEAR[245]
            contrast = (max(ink, backdrop) + .05) / (min(ink, backdrop) + .05)
            bright = sum(value > 158 for value in patch) / area
            edge = sum(sum(edges[span]) for span in spans) / area
            deficit = max(0, 4.5 - contrast) / 3.5
            risk = .58 * deficit + .25 * bright + .17 * min(1, edge / .33)
            scores.append((risk, at, bright, edge, contrast))
        worst, at, bright, edge, contrast = max(scores, key=lambda item: item[0])
        # A moving hand or a screen can briefly cross the caption between two calmer samples.
        penalty = .72 * worst + .28 * sum(row[0] for row in scores) / len(scores)
        return {"penalty": 0.0 if style in BACKED_STYLES else round(penalty, 5),
                "contrast_estimate": round(contrast, 2), "bright_fraction": round(bright, 4),
                "edge_fraction": round(edge, 4), "worst_source_time": round(at, 3),
                "sample_count": len(scores)}


def sample_background(ffmpeg, source, start, end, *, filters, fps=30):
    """Decode up to five evenly spaced frame samples in one pass through the FFmpeg crop.

    start/end are absolute source seconds. Supply the same portrait crop/contain
    and tone mapping as the renderer. The caller can use a smaller working raster.
    """
    if (type(fps) is not int or fps < 1 or not all(math.isfinite(t) for t in (start, end))
            or start < 0 or end <= start):
        raise ValueError("Khoảng đo nền caption hoặc fps không hợp lệ.")
    source = Path(source).resolve()
    stat = source.stat()
    chain = (filters,) if isinstance(filters, str) else tuple(filters)
    return _read(str(ffmpeg), source, start, end, chain, fps, stat.st_size, stat.st_mtime_ns)


@lru_cache(maxsize=24)
def _read(ffmpeg, source, start, end, filters, fps, size_stamp, mtime_stamp):
    last_frame = max(0, math.ceil((end - start) * fps - 1e-7) - 1)
    indices = sorted({round(last_frame * fraction / 4) for fraction in range(5)})
    select = "select='" + "+".join(f"eq(n,{index})" for index in indices) + "'"
    graph = ",".join(("setpts=PTS-STARTPTS", f"fps={fps}:start_time=0", select, *filters,
                      f"scale={WIDTH}:{HEIGHT}:flags=area:out_range=pc", "format=gray"))
    command = [ffmpeg, "-nostdin", "-v", "error", "-ss", f"{start:.7f}", "-t", f"{end-start+1/fps:.7f}",
               "-threads", "2", "-i", str(source), "-map", "0:v:0", "-an", "-filter_threads", "1",
               "-vf", graph, "-frames:v", str(len(indices)), "-fps_mode", "passthrough",
               "-pix_fmt", "gray", "-threads:v", "1", "-f", "rawvideo", "-"]
    result = subprocess.run(command, capture_output=True)
    stride = WIDTH * HEIGHT
    if result.returncode or not result.stdout or len(result.stdout) % stride:
        detail = result.stderr.decode(errors="replace").strip()
        raise ValueError(f"Không đo được nền caption trong {source.name} ở {start:.3f}s. {detail}")
    frames = [result.stdout[pos:pos+stride] for pos in range(0, len(result.stdout), stride)]
    times = [start + idx / fps for idx in indices[:len(frames)]]
    return CaptionBackground(times, frames)
