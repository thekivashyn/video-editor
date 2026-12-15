"""Per-shot post-production and whole-program loudness on a locked cut."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory

from cut import aspect_ratio, canvas_size, delivery_aspect, delivery_platform, read_object
from footage import display_aspect
from profiles import CHANNEL_PROFILES


def reset_finish(project):
    """Discard the derived pass before changing a timeline or measuring it again."""
    if project.pop("finishing", None) is not None:
        for clip in project["clips"]:
            clip.pop("tone_shift", None)
            clip.pop("screen_lens", None)


def mix_key(project):
    # Bind the correction to this mix, not the visual annotations.
    subset = {k: project.get(k) for k in ("channel", "master_db", "music", "music_changes",
                                        "voiceover", "field_audio", "sfx")}
    subset["clips"] = [{k: v for k, v in clip.items()
                        if k.startswith("source_") or k in ("file", "in", "out", "wind_filter", "mute_source")}
                       for clip in project["clips"]]
    return hashlib.sha256(json.dumps(subset, sort_keys=True, allow_nan=False).encode()).hexdigest()


def picture_key(project):
    # Moving a caption or changing a crop can invalidate a previously safe inset.
    subset = {k: project.get(k) for k in ("platform", "aspect", "clips", "captions",
                                         "caption_style", "caption_y", "graphics")}
    return hashlib.sha256(json.dumps(subset, sort_keys=True, allow_nan=False).encode()).hexdigest()


def validate_mix(project):
    if project["finishing"].get("mix_key") != mix_key(project):
        raise ValueError("Bản phối đã thay đổi. Chạy lại finish trước khi xuất.")
    key = project["finishing"].get("picture_key")
    if key and key != picture_key(project):
        raise ValueError("Khung hình hoặc chữ đã đổi. Chạy lại finish trước khi xuất.")


def levels(file, ffmpeg):
    from edit import run
    log = run([ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-i", file, "-map", "0:a:0",
               "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_log=True)
    payload = log[log.rfind("{"):log.rfind("}")+1]
    raw = json.loads(payload)
    def value(name):
        x = float(raw[name])
        return x if math.isfinite(x) else None
    return dict(lufs=value("input_i"), true_peak=value("input_tp"), lra=value("input_lra"))


def safe_gain(before, target):
    loud, peak = before["lufs"], before["true_peak"]
    if peak is None:
        return 0, "silent"
    if loud is None or loud < -45:
        return min(0, -2.0 - peak), "quiet"
    desired = min(6, max(-12, target - loud))
    gain = min(desired, -2.0 - peak)
    return round(gain, 2), "peak" if gain < desired else "target" if abs(loud + gain - target) < .1 else "limit"


def master(project, timeline, ffmpeg, scratch):
    from edit import render, run
    pcm = scratch / "mix.wav"
    render(timeline, pcm, mix_project=deepcopy(project))
    before = levels(pcm, ffmpeg)
    target = -19 if delivery_platform(project) == "youtube" else -18
    gain, reason = safe_gain(before, target)
    for index in range(3):
        if gain < -12:
            raise ValueError("Đỉnh âm quá cao. Kiểm tra nguồn và master_db.")
        trial = scratch / f"trial-{index}.m4a"
        run([ffmpeg, "-nostdin", "-v", "error", "-i", pcm, "-af", f"volume={gain}dB",
             "-ar", "48000", "-c:a", "aac", "-b:a", "192k", trial])
        check = levels(trial, ffmpeg)
        if check["lufs"] is None and before["lufs"] is not None:
            raise ValueError("Tín hiệu biến mất khi thử AAC.")
        if check["true_peak"] is None or check["true_peak"] <= -1.5:
            return dict(before=before, gain_db=gain, preview_aac=check, target_lufs=target,
                        reason=reason, mix_key=mix_key(project))
        gain = round(gain - check["true_peak"] - 2, 2)
        reason = "aac_peak"
    raise ValueError("Đỉnh sau AAC còn cao. Rà bản phối.")


def summarize(samples):
    # Reject exposure ramps. Use a fixed curve for the entire shot, never auto-gain per frame.
    frames = []
    for _, pixels, _ in samples:
        ordered = sorted(pixels)
        frames.append([ordered[round((len(ordered)-1)*f)] for f in (.05, .5, .95)])
    middle = [row[1] for row in frames]
    return dict(zip(("low", "mid", "high"), [median(col) for col in zip(*frames)]),
                swing=max(middle)-min(middle))


def tone_decision(stats, reference=None):
    lo, mid, hi = stats["low"], stats["mid"], stats["high"]
    if mid < 25 or mid > 222 or stats["swing"] > 40 or hi-lo < 46:
        return 0, "protect"
    # Relative changes only between adjacent views with a similar luminance distribution.
    shift = 0
    if reference is not None:
        shift = max(-8, min(8, (reference-mid)*.48))
    if 46 <= mid < 92 and hi < 215 and lo > 6:
        shift += min(7, (92-mid)*.25)
    if mid > 160 and hi >= 232:
        shift -= min(7, (mid-160)*.23)
    amount = round(max(-10, min(10, shift)))
    if abs(amount) < 2:
        return 0, "balanced"
    return amount, "match" if reference is not None else "lift" if amount > 0 else "tame"


def tone_filter(amount):
    if type(amount) is not int or abs(amount) > 10:
        raise ValueError("tone_shift cần số nguyên từ -10 đến 10.")
    # Limited Rec.709. Smooth parabola through legal black/white, unmodified U/V.
    return f"format=yuv420p,lutyuv=y='val{amount:+d}*4*clip((val-16)/219,0,1)*clip((235-val)/219,0,1)'"


def measure_shot(clip, path, stream, folder, aspect, ffmpeg):
    from edit import frame_geometry, scaled_colors, lut_filters, media_path
    from caption_contrast import sample_background
    start, end = clip.get("in", 0), clip["out"]
    scale, frame = frame_geometry(clip, *canvas_size(aspect, 6))
    grade = clip.get("grade_lut")
    colors, fmt = scaled_colors(scale, stream, grade)
    chain = [colors, "format="+fmt, frame]
    with TemporaryDirectory(dir="/tmp", prefix="tone-") as work:
        if grade:
            lut = Path(work) / "grade.cube"
            lut.symlink_to(media_path(folder, grade))
            chain.append(lut_filters(lut))
        length = end-start
        # On long takes sample the central region as well as both ends, without decoding minutes.
        windows = [(start+.08*length, end-.08*length)] if length <= 8 else [
            (start+f*length-.18, start+f*length+.18) for f in (.1,.5,.9)]
        return summarize([sample for a,b in windows for sample in
                          sample_background(ffmpeg, path, a, b, filters=chain).samples])


def lens_plan(clip, region, stream, aspect, clear):
    if not isinstance(region, list) or len(region) != 4 or not all(
            type(x) in (float, int) and 0 <= x <= 1 for x in region):
        raise ValueError("screen_focus cần [x, y, rộng, cao] theo tỉ lệ trên nguồn.")
    x,y,w,h = region
    if min(w,h) <= 0 or x+w > 1.000001 or y+h > 1.000001:
        raise ValueError("screen_focus vượt khung.")
    if (not clear or clip.get("fit") != "contain" or any(clip.get(k) for k in
            ("detail_insert", "stabilization", "grade_lut", "visual_effect", "incoming_transition"))):
        return None
    height = aspect_ratio(aspect) / display_aspect(stream)
    # Place a native-resolution inset in the unused upper band, clear of controls.
    space = (1-height)/2 - .15
    if space < .10 or min(.78/w, space/(h*height)) < 1.85:
        return None
    zoom = min(3.6, .78/(w*1.25), space/(height*h*1.6))
    if zoom < 1.55:
        return None
    cw, ch = .78/zoom, min(1, min(.19, space)/(zoom*height))
    if ch < h * 1.1:
        return None
    left = min(max(0, x+w/2-cw/2), 1-cw)
    top = min(max(0, y+h/2-ch/2), 1-ch)
    return {"crop": [left, top, cw, ch], "box": region, "height": height, "zoom": zoom}


def lens_filter(plan, width, height, scale, frame, tag):
    x,y,w,h = plan["crop"]
    a,b,c,d = plan["box"]
    ratio, zoom = plan["height"], plan["zoom"]
    if (not all(type(v) in (int,float) and 0 <= v <= 1 for v in (x,y,w,h,a,b,c,d,ratio))
            or not 1.5 <= zoom <= 3.6 or x+w > 1.000001 or y+h > 1.000001):
        raise ValueError("Rà thông số phóng màn hình.")
    def even(n):
        return max(2, 2 * round(n/2))
    iw, ih = even(width*w*zoom), even(height*h*ratio*zoom)
    pad = height * (1-ratio)/2
    pos = int(pad-ih-height*.022)
    if pos < height*.105 or iw > width*.81:
        raise ValueError("Ô cận không vừa khoảng trống của màn hình.")
    t = max(1, round(width*.003))
    return (f"split[full{tag}][inset{tag}];[full{tag}]{scale},{frame},format=yuv420p,"
            f"drawbox=x={round(width*a)-t}:y={round(pad+height*ratio*b)-t}:"
            f"w={even(width*c)+2*t}:h={even(height*ratio*d)+2*t}:t={t}:color=0xF9C66E[baseUI{tag}];"
            f"[inset{tag}]crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale={iw}:{ih}:flags=lanczos,setsar=1,"
            f"format=yuv420p,drawbox=t={t}:color=0xF9C66E[mag{tag}];"
            f"[baseUI{tag}][mag{tag}]overlay=(W-w)/2:{pos}:shortest=1")


def picture(project, direction, folder, ffmpeg, profile):
    from edit import probe, media_path, video_duration, HDR_TRANSFERS
    aspect = delivery_aspect(project)
    shots = direction.get("shots", [])
    clips = project["clips"]
    if shots and len(shots) != len(clips):
        raise ValueError("Direction không khớp số cảnh.")
    annotations = project.get("captions", [])
    if isinstance(annotations, str):
        from transcript import srt_cues
        annotations = srt_cues(media_path(folder, annotations))
    results, picked, tasks = [], [], []
    frames = 0
    streams = {}
    for i, clip in enumerate(clips):
        path = media_path(folder, clip["file"])
        if path not in streams:
            info = probe(path)
            stream = next(s for s in info["streams"] if s["codec_type"] == "video")
            streams[path] = stream, video_duration(info, stream, path)
        stream, length = streams[path]
        clip.setdefault("out", length)
        start = frames / 30
        frames += round((clip["out"]-clip.get("in", 0))*30)
        stop = frames / 30
        shot = shots[i] if shots else {}
        candidates = shot.get("ranked_candidates", [])
        take = candidates[0]["take"]["candidate"] if candidates else {}
        if take and (take["source"] not in (path.name, "youtube-"+path.name, "tiktok-"+path.name)
                     or abs(take["in"]-clip.get("in",0)) > .001 or abs(take["out"]-clip["out"]) > .001):
            raise ValueError(f"Cảnh {i+1} không khớp direction.")
        row = {"scene": shot.get("scene", str(i+1)), "at": start, "end": stop, "state": "locked"}
        results.append(row)
        if type(clip.get("finish_lock", False)) is not bool:
            raise ValueError("finish_lock cần true hoặc false.")
        if clip.get("finish_lock") or stop-start < .5:
            continue
        if profile == "tutorial" or shot.get("stage") == "screen" or "screen_focus" in clip:
            row["state"] = "screen"
            focus = clip.get("screen_focus")
            if focus is None and take.get("reviewed") is True and shot.get("stage") == "screen":
                focus = take.get("focus_box")
            if focus is not None:
                clear = not any(t.get("start", 0) < stop and t["end"] > start and
                                (t.get("y", project.get("caption_y", .8)) < .55 or t.get("pointer"))
                                for t in annotations)
                clear &= not any(t["start"] < stop and t["end"] > start for t in project.get("graphics", []))
                clear &= stream.get("color_transfer") not in HDR_TRANSFERS
                lens = lens_plan(clip, focus, stream, aspect, clear)
                if lens:
                    row.update(state="lens", zoom=round(lens["zoom"], 2))
                    clip["screen_lens"] = lens
                else:
                    row["state"] = "screen_protected"
            continue
        if (profile in ("performance", "product") or clip.get("test_audio") or clip.get("protect_audio")
                or clip.get("fit", "crop") != "crop" or clip.get("screen_blur")
                or clip.get("fade_in") or clip.get("fade_out") or clip.get("incoming_transition")
                or clip.get("visual_effect") or clip.get("detail_insert")):
            continue
        picked.append(i)
        tasks.append((clip, path, stream, folder, aspect, ffmpeg))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, stats in zip(picked, pool.map(lambda args: measure_shot(*args), tasks), strict=True):
            results[i]["luma"] = stats
    for i in picked:
        stats, clip = results[i]["luma"], clips[i]
        neighbours = []
        for j in (i-1, i+1):
            if j not in picked:
                continue
            other = clips[j]
            if clip.get("grade_lut") != other.get("grade_lut"):
                continue
            if other["file"] != clip["file"] and not clip.get("grade_lut"):
                continue
            ref = results[j]["luma"]
            if (ref["swing"] <= 40 and abs(ref["mid"]-stats["mid"]) <= 36
                    and abs(ref["low"]-stats["low"]) <= 20 and abs(ref["high"]-stats["high"]) <= 32):
                neighbours.append(ref["mid"])
        amount, state = tone_decision(stats, median(neighbours) if neighbours else None)
        results[i].update(state=state, shift=amount)
        if amount:
            clip["tone_shift"] = amount
    return results


def prepare(project, timeline, direction, ffmpeg):
    if "finishing" in project or any("screen_lens" in c or "tone_shift" in c for c in project["clips"]):
        raise ValueError("Đã xử lý hậu kỳ. Chọn timeline đầu vào chưa qua finish.")
    legacy_test = "product_test" in direction or any(s.get("stage") == "proof" for s in direction.get("shots", []))
    fallback = "product" if legacy_test else CHANNEL_PROFILES.get(project["channel"], "freeform")
    profile = direction.get("delivery", {}).get("profile") or fallback
    with TemporaryDirectory(prefix="master-") as tmp:
        data = master(project, timeline, ffmpeg, Path(tmp))
    data.update(profile=profile, shots=picture(project, direction, timeline.parent, ffmpeg, profile))
    # picture() can make implicit source end times explicit.
    data["mix_key"] = mix_key(project)
    data["picture_key"] = picture_key(project)
    project["finishing"] = data
    return data


def finish_file(source, output, api, preview=False, desk=None, video=None, direction_path=None):
    from screening import load_direction, screen_export
    source, output = source.resolve(), output.resolve()
    if (output.parent != source.parent or not re.fullmatch(r"timeline-v\d{2,}\.json", output.name)
            or output.exists() or "raw" in output.parts or ((desk or video) and not preview)):
        raise ValueError("Lưu timeline-vNN.json mới cạnh bản gốc. --desk và --video cần --preview.")
    project, direction = read_object(source), load_direction(source, direction_path)
    reset_finish(project)
    trace = output.with_name(output.name.replace("timeline-", "direction-"))
    screen = output.with_name(output.name.replace("timeline-", "screen-"))
    if trace.exists() or screen.exists():
        raise ValueError("Đã có báo cáo. Chọn phiên bản mới.")
    if desk and (desk.exists() or desk.suffix.lower() != ".html" or "raw" in desk.resolve().parts):
        raise ValueError("Chọn tệp HTML mới ngoài raw.")
    if preview:
        video = (video or api.dated_export_path(output, project, project["channel"], True)).resolve()
        if video.exists() or video.suffix.lower() != ".mp4" or "raw" in video.parts:
            raise ValueError("Chọn MP4 mới ngoài raw.")
    ffmpeg = api.get_tool("ffmpeg")
    data = prepare(project, output, direction, ffmpeg)
    if direction:
        api.store_versioned_json(trace, direction, "Quyết định dựng gốc")
    api.store_timeline(output, project)
    print(output)
    print(dict(Counter(r["state"] for r in data["shots"])))
    print(f'{data["before"]["lufs"]} → {data["preview_aac"]["lufs"]} LUFS · {data["gain_db"]:+.2f} dB')
    if preview:
        video = api.render(output, video, preview=True)
        report = screen_export(output, video, ffmpeg=ffmpeg, ffprobe=api.get_tool("ffprobe"))
        api.store_versioned_json(screen, report, "Duyệt")
        print(f'{len(report["findings"])} lỗi · {len(report["human_review"])} mốc cần duyệt · {screen}')
        if desk:
            from review_desk import write_desk
            print(write_desk(desk, report, ffmpeg))

