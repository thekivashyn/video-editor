"""Find a stable section of already reviewed B-roll, without retiming the source."""

import math
import statistics
import subprocess
from functools import lru_cache

from cut import seconds
from footage import focus_area
from frame_edit import WindowUnavailable, _grid_time

SIDE = 64
HZ = 30
# Estimate global motion independently of a face or hand moving inside the frame.
GRID = tuple(y * SIDE + x for y in range(6, 59, 6) for x in range(6, 59, 6))


def translation(a, b):
    def error(dx, dy):
        offset = dy * SIDE + dx
        return sum(min(abs(a[i] - b[i + offset]), 48) for i in GRID) / len(GRID)

    # Penalize accidental matches in low-detail areas. Resolve ties towards zero.
    candidates = [(error(dx, dy) + .24 * (abs(dx) + abs(dy)), dx, dy)
                  for dx in (-4, -2, 0, 2, 4) for dy in (-4, -2, 0, 2, 4)]
    _, x, y = min(candidates)
    return min((error(dx, dy) + .24 * (abs(dx) + abs(dy)), dx, dy)
               for dx in range(x-1, x+2) for dy in range(y-1, y+2))


@lru_cache(maxsize=24)
def scan(ffmpeg, path, stamp, start, duration, box):
    # The cache contains only statistics, not frames or raw audio.
    result = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-ss", str(start), "-t", str(duration),
         "-threads", "2", "-i", path, "-map", "0:v:0", "-an", "-filter_threads", "1",
         "-vf", f"setpts=PTS-STARTPTS,fps={HZ},scale={SIDE}:{SIDE}:flags=area,format=gray",
         "-c:v", "rawvideo", "-threads:v", "1", "-f", "rawvideo", "-"], capture_output=True)
    stride = SIDE**2
    if result.returncode or len(result.stdout) < stride or len(result.stdout) % stride:
        raise ValueError(f"Không đo được chuyển động trong {path.name}. " +
                         result.stderr.decode(errors="replace")[-350:])
    x, y, w, h = box
    region = [j*SIDE+i for j in range(max(1, int(y*SIDE)), min(SIDE-1, math.ceil((y+h)*SIDE)))
              for i in range(max(1, int(x*SIDE)), min(SIDE-1, math.ceil((x+w)*SIDE)))]
    if not region:
        region = GRID
    prev = drift = None
    data = []
    for offset in range(0, len(result.stdout), stride):
        f = result.stdout[offset:offset + stride]
        detail = sum(abs(4*f[p]-f[p-1]-f[p+1]-f[p-SIDE]-f[p+SIDE]) for p in region)/len(region)
        clipped = sum(f[p] < 9 or f[p] > 248 for p in region)/len(region)
        residual, dx, dy = translation(prev, f) if prev is not None else (0, 0, 0)
        shake = math.hypot(dx-drift[0], dy-drift[1]) if drift else 0.
        if prev is not None:
            drift = dx, dy
        data.append((detail, clipped, residual, shake))
        prev = f
    return tuple(data)


def best_span(samples, frames, lo, hi, fps):
    """Score a window, ignoring motion that happened before its first frame."""
    typical = max(4., statistics.median(m[0] for m in samples))
    penalties = [max(0., 1-detail/typical)*18 + max(0., exposure-.32)*38
                 for detail, exposure, _, _ in samples]
    motion = [max(0., residual-5)*.46 + min(shake, 8)*1.5 for _, _, residual, shake in samples]
    # Test each proxy sample boundary plus the two legal extremes. A short whip
    # or a blurred final sample should cost more than a gentle continuous pan.
    starts = {lo, hi}
    starts.update(round(i*fps/HZ) for i in range(math.ceil(lo*HZ/fps), math.floor(hi*HZ/fps)+1))
    def cost(first):
        a = min(len(samples)-1, round(first*HZ/fps))
        b = min(len(samples), max(a+1, round((first+frames)*HZ/fps)))
        values = penalties[a:b]
        changes = motion[a+1:b] or [0.]
        # Sustained softness is more distracting than a single imperfect frame.
        run = max((sum(values[j:j+5])/5 for j in range(len(values)-4)), default=0.)
        return ((sum(values)+sum(changes))/len(values) + .18*max(changes) + .12*max(values)
                + .84*run + .12*(values[0]+values[-1]+changes[-1]))
    ranked = sorted((cost(i), abs(i-(lo+hi)/2), i) for i in starts if lo <= i <= hi)
    return ranked[0][2], {"windows":len(ranked), "cost":round(ranked[0][0], 3),
                           "first_cost":round(cost(lo), 3), "sample_hz":HZ}


def window_bounds(take, beat, duration, fps, frames):
    """Shared by the music shortlist and the frame scorer. No media I/O."""
    config = beat["smart_trim"]
    if not isinstance(config, dict) or set(config)-{"duration", "beats", "keep"} or (
            ("duration" in config) == ("beats" in config)):
        raise ValueError("smart_trim cần duration hoặc beats, có thể kèm keep.")
    if take.get("reviewed") is not True:
        raise WindowUnavailable("smart_trim chỉ chọn trong đoạn đã rà và có reviewed=true.")
    if (beat.get("role") not in ("broll", "ambience") or
            take.get("audio_role", beat.get("audio_role")) not in (None, "broll", "ambience") or
            any(key in beat or key in take for key in
                ("frame_edit", "lines", "sound_accent", "detail_insert", "screen_blur", "effects"))):
        raise ValueError(f"{beat['id']} có thoại, thao tác hoặc lớp gắn thời gian. Giữ nguyên mốc nguồn.")
    if frames is None:
        frames = round(seconds(config.get("duration"), "smart_trim.duration", math.inf)*fps)
    if frames < math.ceil(fps*.3):
        raise ValueError("smart_trim cần ít nhất 0,3 giây để so sánh chuyển động.")
    start = seconds(take.get("in"), "in", duration)
    end = seconds(take.get("out"), "out", duration)
    first, last = math.ceil(_grid_time(start, fps)), math.floor(_grid_time(end, fps))
    low, high = first, last-frames
    keep = take.get("keep", config.get("keep"))
    if keep is not None:
        if not isinstance(keep, list) or len(keep) != 2:
            raise ValueError("keep cần [đầu, cuối] theo giây gốc.")
        a, b = [seconds(n, "keep", duration) for n in keep]
        if b <= a:
            raise ValueError("Khoảng keep phải có độ dài dương.")
        low, high = max(low, math.ceil(_grid_time(b, fps))-frames), min(high, math.floor(_grid_time(a, fps)))
    cues = take.get("caption_intents", beat.get("caption_intents", []))
    if not isinstance(cues, list) or not all(isinstance(c, dict) for c in cues):
        raise ValueError("caption_intents cần danh sách chỉ dẫn chữ.")
    for cue in cues:
        marker = cue.get("evidence_time")
        if marker is None:
            continue
        if not isinstance(marker, dict) or marker.get("source") != take["source"]:
            raise WindowUnavailable("Mốc chữ khác nguồn đã rà.")
        at = math.floor(_grid_time(seconds(marker.get("at"), "evidence_time.at", duration), fps))
        low, high = max(low, at-frames+1), min(high, at)
    if low > high:
        raise WindowUnavailable(f"{take['source']} không đủ {frames} frame sau khi giữ mốc bắt buộc.")
    if last-first > 90*fps:
        raise ValueError("Dùng scout khoanh đoạn đã duyệt tối đa 90 giây trước khi dùng smart_trim.")
    return first, last, low, high, frames


def choose(take, beat, path, duration, *, ffmpeg, fps, frames=None):
    first, last, low, high, frames = window_bounds(take, beat, duration, fps, frames)
    stat = path.stat()
    data = scan(str(ffmpeg), path, (stat.st_size, stat.st_mtime_ns), first/fps, (last-first)/fps,
                focus_area(take) or (0, 0, 1, 1))
    offset, report = best_span(data, frames, low-first, high-first, fps)
    report.update(reviewed_in=take["in"], reviewed_out=take["out"], frames=frames, source_in=(first+offset)/fps,
                  source_out=(first+offset+frames)/fps)
    config = beat["smart_trim"]
    if "beats" in config:
        report["beats"] = config["beats"]
    return {**take, "in":report["source_in"], "out":report["source_out"], "trim_decision":report}
