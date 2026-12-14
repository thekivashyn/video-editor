"""Fit a contiguous run of B-roll to one track, including a possible cold open."""
from array import array
from functools import lru_cache
import math
import statistics
import subprocess
import sys

from cut import seconds
from frame_edit import WindowUnavailable
import library
from scene_assets import DEFAULTS, classify, select_music
from smart_trim import window_bounds


def grid(counts, bpm, fps):
    """Round cumulative positions so fractional frames never accumulate drift."""
    if not 35 <= seconds(bpm, "BPM", 260):
        raise ValueError("BPM cần nằm trong khoảng 35–260.")
    cursor = previous = 0
    lengths = []
    for count in counts:
        if type(count) is not int or not 1 <= count <= 256:
            raise ValueError("smart_trim.beats cần số nhịp nguyên từ 1 đến 256.")
        cursor += count
        frame = round(cursor*60*fps/bpm)
        lengths.append(frame-previous)
        previous = frame
    return lengths


@lru_cache(maxsize=16)
def phase(ffmpeg, path, sha256, bpm, cue):
    """Estimate pulse phase near the catalog cue from repeated attacks, not the loudest sample."""
    start = max(0, cue-1)
    raw = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-ss", str(start), "-t", "13",
                          "-i", path, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "8000",
                          "-f", "s16le", "-"], capture_output=True)
    if raw.returncode or not raw.stdout:
        raise ValueError(f"Không phân tích được nhịp của {path.name}.")
    samples = array('h', raw.stdout)
    if sys.byteorder != "little":
        samples.byteswap()
    hop = 40
    levels = [math.log1p(sum(x*x for x in samples[i:i+hop])/hop)
              for i in range(0, len(samples)-hop+1, hop)]
    attacks = [max(0, levels[i]-statistics.mean(levels[i-4:i])) for i in range(4, len(levels))]
    period = 60/bpm
    bins = max(1, round(period*200))
    scores = [0.]*bins
    for i, strength in enumerate(attacks, 4):
        idx = round(((start+i/200-cue)/period)*bins)
        for d in range(-5, 6):
            scores[(idx+d) % bins] += min(strength, 4)*(6-abs(d))
    k = max(range(bins), key=scores.__getitem__)
    ratio = max(scores)/max(1e-6, statistics.mean(scores))
    if ratio < 1.65 or len(levels) < bins*4:
        return cue, "catalog", round(ratio, 2)
    dt = (k if k*2 <= bins else k-bins)*period/bins
    return round(cue+dt+(period if cue+dt < 0 else 0), 4), "onsets", round(ratio, 2)


def reviewed(beat, *, explicit):
    items = beat.get("candidates")
    if not isinstance(items, list) or not all(isinstance(c, dict) for c in items):
        raise ValueError(f"Cảnh {beat['id']} cần danh sách candidates.")
    for take in items:
        if take.get("reviewed", not explicit) is True:
            if not isinstance(take.get("source"), str):
                raise ValueError(f"Cảnh {beat['id']} thiếu tên nguồn.")
            yield take


def fits(beat, frames, fps):
    minimum = seconds(beat.get("min_hold", 0), "min_hold", math.inf)
    maximum = seconds(beat.get("max_hold", 36000), "max_hold", math.inf)
    if not max(.3, minimum) <= frames / fps <= maximum:
        return False
    for take in reviewed(beat, explicit=True):
        try:
            window_bounds(take, beat, math.inf, fps, frames)
        except WindowUnavailable:
            continue
        return True
    return False


def prepare(brief, beats, profile, episode, *, fps, ffmpeg, minimum, maximum):
    group = [i for i, b in enumerate(beats) if isinstance(b.get("smart_trim"), dict)
             and "beats" in b["smart_trim"]]
    if not group:
        if "rhythm" in brief:
            raise ValueError("rhythm cần ít nhất một cảnh có smart_trim.beats.")
        return None
    if group != list(range(group[0], group[-1]+1)):
        raise ValueError("Đặt các cảnh smart_trim.beats liền nhau, tách cảnh thoại trước hoặc sau chuỗi.")
    opts = brief.get("rhythm", {})
    if not isinstance(opts, dict) or set(opts)-{"bpm"}:
        raise ValueError("rhythm chỉ nhận bpm, dùng music.in để chọn điểm vào nhạc.")
    counts = [beats[i]["smart_trim"]["beats"] for i in group]
    controls = brief.get("auto_assets", True)
    cfg = controls if isinstance(controls, dict) else {}
    mode = cfg.get("music", "auto")
    if mode == "scene" or brief.get("music_changes") or profile == "performance":
        raise ValueError("Dựng theo phách cần một bài liên tục và không áp dụng cho tiết mục.")
    track = brief.get("music", "auto")
    row = None
    grid_only = track is None or mode in ("off", "cml") or (controls is False and track == "auto")
    bpm = opts.get("bpm")
    grid(counts, bpm if "bpm" in opts else 100, fps)
    if grid_only:
        if isinstance(track, dict) or bpm is None:
            raise ValueError("Khi không ghép nhạc, chỉ đặt rhythm.bpm và bỏ music chỉ định.")
    elif isinstance(track, dict):
        if "asset" not in track or "at" in track or "out" in track:
            raise ValueError("Nhịp cắt dùng music.asset, tự đặt at tại đầu chuỗi và không dùng out.")
        row = library.asset(track["asset"], ("music",))
    elif track == "auto" and controls is not False:
        others = []
        for i, beat in enumerate(beats):
            if i in group:
                continue
            if isinstance(beat.get("smart_trim"), dict) and "duration" in beat["smart_trim"]:
                others.append([round(seconds(beat["smart_trim"]["duration"], "duration", math.inf)*fps)])
            else:
                others.append([round((seconds(c.get("out"), "out", math.inf) -
                                      seconds(c.get("in"), "in", math.inf))*fps)
                               for c in reviewed(beat, explicit=False)])
        if not all(others):
            raise ValueError("Rà ứng viên cho các cảnh nằm ngoài chuỗi nhịp.")
        low = sum(min(v) for v in others)
        high = sum(max(v) for v in others)
        def feasible(r):
            tempo = r["analysis"].get("bpm")
            if type(tempo) not in (int, float) or not 35 <= tempo <= 260 or bpm and tempo != bpm:
                return False
            lengths = grid(counts, tempo, fps)
            if sum(lengths)+high < minimum or maximum is not None and sum(lengths)+low > maximum:
                return False
            # Leave room for phase alignment without looping inside a beat run.
            if r["duration"] - r["analysis"].get("cue_in", 0) < sum(lengths)/fps + 60/tempo:
                return False
            return all(fits(beats[i], length, fps) for i, length in zip(group, lengths))
        first = beats[group[0]]
        style = first.get("music_style") or cfg.get("style") or classify(brief.get("question", ""))[0]
        style = style or DEFAULTS.get(profile, "lofi")
        tags = brief.get("music_tags", [])
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValueError("music_tags cần danh sách từ khóa.")
        seed = str(cfg.get("variant", episode)) + "/" + first["id"]
        row = select_music(style, sum(counts)*60/(bpm or 90), seed, bool(brief.get("field_audio")),
                           set(), set(tags), 8, eligible=feasible)
        track = {"asset":row["id"]}
    else:
        raise ValueError("Chọn music.asset hoặc để engine tự chọn bài theo nhịp.")

    result = {"first":beats[group[0]]["id"], "mode":"grid" if grid_only else "music"}
    if row:
        analysis = row.get("analysis") or {}
        bpm = bpm or analysis.get("bpm")
        if bpm is None:
            raise ValueError("Bài chưa có ước lượng nhịp, cần rhythm.bpm.")
        lengths = grid(counts, bpm, fps)
        if "in" in track:
            cue = seconds(track["in"], "music.in", row["duration"])
            method, strength = "manual", None
        else:
            cue, method, strength = phase(str(ffmpeg), row["path"], row["sha256"], bpm,
                                          analysis.get("cue_in", 0))
        if cue + sum(lengths)/fps > row["duration"] + 1e-7:
            raise ValueError("Bài nhạc không đủ dài cho chuỗi phách. Chọn điểm vào sớm hơn hoặc đổi bài.")
        brief["music"] = {**track, "in":cue}
        result.update(asset=row["id"], title=row["title"], cue_in=cue, phase=method, pulse_ratio=strength,
                      genre=row["genre"], license=row["origin"]["license"], sha256=row["sha256"],
                      source=row["origin"]["page"])
    else:
        lengths = grid(counts, bpm, fps)
    result.update(bpm=bpm, counts=counts, frames=dict(zip([beats[i]["id"] for i in group], lengths)))
    return result


def anchor(edit, plan, fps):
    cursor = 0
    for shot in edit["shots"]:
        if shot["id"] == plan["first"]:
            plan["at"] = cursor/fps
            if plan["mode"] == "music":
                edit["music"]["at"] = plan["at"]
                edit["music"].setdefault("fade_out", min(180/plan["bpm"],sum(plan["frames"].values())/fps/3))
            return
        cursor += round((shot["out"]-shot["in"])*fps)


def record_bed(report, plan):
    if plan["mode"] != "music":
        return
    for scene in report["scenes"]:
        if scene["at"] >= plan["at"] and scene["role"] != "proof":
            scene["music"] = plan["asset"]
    report["beds"] = [{"id":plan["asset"], "style":plan["genre"], "genre":plan["genre"],
                       "at":plan["at"], "end":report["scenes"][-1]["end"], "in":plan["cue_in"],
                       "bpm_estimate":plan["bpm"], "source":plan["source"],
                       "sha256":plan["sha256"], "license":plan["license"]}]
