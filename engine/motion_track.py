"""Follow a marked picture detail and leave gaps when the match becomes unreliable."""

import math
import struct
import subprocess
import tempfile

WIDTH, HEIGHT = 216, 384
RADIUS = 12
# A single unpack samples a 9 × 9 grid across the target's local surroundings.
_ROW = "B2x" * 8 + "B"
_PATCH = struct.Struct((_ROW + f"{3 * WIDTH - 25}x") * 8 + _ROW)
_CORE = (30, 31, 32, 39, 40, 41, 48, 49, 50)


def _dot(left, right):
    return sum(a * b for a, b in zip(left, right))


dot = getattr(math, "sumprod", _dot)


def _patch(frame, x, y):
    return _PATCH.unpack_from(frame, (y - RADIUS) * WIDTH + x - RADIUS)


def _stats(values):
    total = sum(values)
    energy = len(values) * dot(values, values) - total * total
    return total, math.sqrt(energy)


def _match(reference, stats, values):
    total, norm = _stats(values)
    ref_total, ref_norm = stats
    if min(norm, ref_norm) < len(values) * 3:
        return 0.0
    return (len(values) * dot(reference, values) - ref_total * total) / (ref_norm * norm)


def _core_match(reference, candidate):
    first = tuple(reference[i] for i in _CORE)
    second = tuple(candidate[i] for i in _CORE)
    stats = _stats(first)
    if stats[1] < len(first) * 8:
        return max(0.0, 1 - sum(abs(a - b) for a, b in zip(first, second)) / (len(first) * 50))
    return _match(first, stats, second)


def _locate(frame, reference, stats, previous, velocity, misses, fps):
    # The original appearance is kept for the entire cue so that an occluder
    # never becomes the template used to find the detail in later frames.
    elapsed = misses + 1
    cx = round(previous[0] + velocity[0] * min(elapsed, 3))
    cy = round(previous[1] + velocity[1] * min(elapsed, 3))
    radius = min(44, max(8, math.ceil(120 / fps)) + 3 * misses)
    peaks = []
    for y in range(max(RADIUS, cy - radius), min(HEIGHT - RADIUS, cy + radius + 1)):
        for x in range(max(RADIUS, cx - radius), min(WIDTH - RADIUS, cx + radius + 1)):
            values = _patch(frame, x, y)
            score = _match(reference, stats, values)
            if score >= 0.55:
                peaks.append((score, x, y))
    if not peaks:
        return None, 0.0
    best, x, y = max(peaks)
    # Adjacent pixels often describe the same peak. A second matching keycap
    # a few pixels away is a different candidate for the pointer.
    runner_up = max((score for score, px, py in peaks if (px - x)**2 + (py - y)**2 >= 25), default=0)
    core = _core_match(reference, _patch(frame, x, y))
    margin = best - runner_up
    confidence = min(best, max(0.0, core + 0.14), max(0.0, margin / 0.09))
    # A match following a gap must resemble the original more closely before
    # the pointer becomes visible again.
    if confidence < (0.78 if misses else 0.70):
        return None, confidence
    return (x, y), confidence


def _samples(frames, seed, fps):
    result = []
    first_x = round(seed[0] * (WIDTH - 1))
    first_y = round(seed[1] * (HEIGHT - 1))
    previous = first_x, first_y
    velocity, misses = (0, 0), 0
    reference = None
    for index, frame in enumerate(frames):
        match, confidence = None, 0.0
        if index == 0:
            if RADIUS <= first_x < WIDTH - RADIUS and RADIUS <= first_y < HEIGHT - RADIUS:
                reference = _patch(frame, first_x, first_y)
                stats = _stats(reference)
                if stats[1] >= len(reference) * 6:
                    match, confidence = previous, 1.0
                else:
                    reference = None
        elif reference is not None:
            match, confidence = _locate(frame, reference, stats, previous, velocity, misses, fps)
        point = None
        if match is None:
            misses += 1
        else:
            velocity = tuple((new - old) / (misses + 1) for new, old in zip(match, previous))
            previous, misses = match, 0
            point = [round(seed[0] + (match[0] - first_x) / (WIDTH - 1), 6),
                     round(seed[1] + (match[1] - first_y) / (HEIGHT - 1), 6)]
        result.append({"t": round(index / fps, 7), "point": point, "confidence": round(confidence, 4)})
    return result


def track_points(ffmpeg, source, start, end, video_filter, seed, fps):
    """Track a normalized seed on the first framed source image in [start, end)."""
    if type(fps) is not int or not 1 <= fps <= 30:
        raise ValueError("Tần số bám điểm cần là số nguyên từ 1 đến 30 fps.")
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
        raise ValueError("Khoảng thời gian bám điểm cần nằm trong cảnh và có độ dài dương.")
    if not isinstance(seed, (list, tuple)) or len(seed) != 2 or any(
            type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in seed):
        raise ValueError("Điểm bám cần hai tọa độ trong khoảng 0–1 trên khung xuất.")
    # Absorb 1 ms PTS rounding in millisecond-timebase inputs before sampling.
    filters = ["settb=AVTB", "setpts=PTS-STARTPTS-0.001/TB", f"fps={fps}:start_time=0:round=up:eof_action=pass"]
    if video_filter:
        filters.append(video_filter)
    filters.extend((f"scale={WIDTH}:{HEIGHT}:flags=area", "format=gray"))
    count = max(1, math.ceil((end - start) * fps - 1e-8))
    command = [str(ffmpeg), "-nostdin", "-loglevel", "error", "-xerror", "-ss", f"{start:.8f}",
               "-t", f"{end-start:.8f}", "-threads", "2", "-i", str(source), "-map", "0:v:0",
               "-filter_threads", "1", "-vf", ",".join(filters), "-an", "-frames:v", str(count),
               "-fps_mode", "passthrough", "-pix_fmt", "gray", "-threads:v", "1", "-f", "rawvideo", "-"]
    with tempfile.TemporaryFile() as errors, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors) as proc:
        try:
            frames = iter(lambda: proc.stdout.read(WIDTH * HEIGHT), b"")
            result = _samples(frames, seed, fps)
        finally:
            proc.stdout.close()
            proc.wait()
        if proc.returncode or not result:
            errors.seek(0)
            detail = errors.read().decode(errors="replace").strip()
            raise ValueError(f"Không đọc được khung hình để bám điểm trong {source}. {detail}")
    # If the source ends before the authored cue, a renderer must not hold the
    # final visible point for the remainder.
    result.extend({"t": round(i / fps, 7), "point": None, "confidence": 0.0}
                  for i in range(len(result), count))
    return result
