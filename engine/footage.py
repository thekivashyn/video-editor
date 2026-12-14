"""Rank timecoded footage evidence using sampled picture and crop geometry."""

import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from statistics import median

from cut import read_object, seconds
from intent import rank, words


SAMPLE_SIDE = 96
FRAME_AREA = (0.0, 0.0, 1.0, 1.0)
PORTRAIT_ASPECT = 9 / 16


def clamp(value):
    return min(1.0, max(0.0, value))


def intersect(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    left, top = max(ax, bx), max(ay, by)
    return left, top, max(0, min(ax + aw, bx + bw) - left), max(0, min(ay + ah, by + bh) - top)


def focus_area(candidate):
    box = candidate.get("focus_box")
    if box is None:
        return None
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        raise ValueError("focus_box cần [x, y, rộng, cao] theo tỷ lệ khung nguồn đã xoay.")
    x, y, width, height = (seconds(value, "Tọa độ focus_box", 1) for value in box)
    if not (x < 1 and y < 1 and 0 < width and 0 < height
            and x + width <= 1.000000001 and y + height <= 1.000000001):
        raise ValueError("focus_box cần có diện tích và nằm trong khung nguồn.")
    return x, y, min(width, 1 - x), min(height, 1 - y)


def display_aspect(video):
    sar = video.get("sample_aspect_ratio") or "1:1"
    pixel_aspect = Fraction(sar.replace(":", "/")) if sar not in ("N/A", "0:1", "0:0") else 1
    aspect = video["width"] * pixel_aspect / video["height"]
    rotation = next((entry["rotation"] for entry in video.get("side_data_list", [])
                     if "rotation" in entry), 0)
    if abs(rotation) % 180 == 90:
        aspect = 1 / aspect
    return float(aspect)


def visible_area(candidate, video, output_aspect=PORTRAIT_ASPECT):
    fit = candidate.get("fit", "crop")
    zoom = seconds(candidate.get("zoom", 1), "zoom", 2)
    ax = seconds(candidate.get("anchor_x", 0.5), "anchor_x", 1)
    ay = seconds(candidate.get("anchor_y", 0.5), "anchor_y", 1)
    if zoom < 1 or fit not in ("crop", "contain", "blur") or (fit in ("contain", "blur") and zoom != 1):
        raise ValueError("Cảnh cần crop, contain hoặc blur, với zoom hợp lệ trong khoảng 1–2.")
    if video is None or fit in ("contain", "blur"):
        return FRAME_AREA
    aspect = display_aspect(video)
    width = min(1.0, output_aspect / aspect) / zoom
    height = min(1.0, aspect / output_aspect) / zoom
    return (1 - width) * ax, (1 - height) * ay, width, height


def output_focus_box(fit, video, crop, region, output_aspect=PORTRAIT_ASPECT):
    x, y, w, h = region
    if w <= 0 or h <= 0:
        return None
    if fit in ("contain", "blur"):
        aspect = display_aspect(video)
        sx, sy = min(1.0, aspect / output_aspect), min(1.0, output_aspect / aspect)
        return [(1 - sx) / 2 + x * sx, (1 - sy) / 2 + y * sy, w * sx, h * sy]
    left, top, width, height = crop
    return [clamp((x - left) / width), clamp((y - top) / height), clamp(w / width), clamp(h / height)]


def auto_frame(candidate, video, output_aspect, focus):
    """Resolve a static framing before scoring. Never guess the position of an unseen face."""
    if video is None:
        raise ValueError("fit auto cần đọc được kích thước video.")
    shot = {**candidate, "fit": "crop"}
    _, _, w, h = visible_area(shot, video, output_aspect)
    authored = any(key in shot for key in ("anchor_x", "anchor_y")) or shot.get("zoom", 1) != 1
    if focus:
        x, y, fw, fh = focus
        if fw > w + 1e-8 or fh > h + 1e-8:
            if authored:
                raise ValueError("Khung đặt tay cắt mất focus_box. Giảm zoom hoặc chọn fit rõ ràng.")
            return {**shot, "fit": "contain"}, "subject_too_wide_or_tall"
        for axis, center, span in (("anchor_x", x + fw / 2, w), ("anchor_y", y + fh / 2, h)):
            if span < 1 - 1e-8:
                shot.setdefault(axis, round(clamp((center - span / 2) / (1 - span)), 7))
        return shot, "focus_box"
    if not authored and w * h < 0.70:
        return {**shot, "fit": "contain"}, "protect_uncertain_crop"
    return shot, "explicit_anchor_or_zoom" if authored else "center"


@lru_cache(maxsize=48)
def sample_frames(ffmpeg, source, start, stop, stamp):
    # Include the source stamp in the cache key so a replaced file is decoded again.
    duration = stop - start
    if duration >= 60:
        # Seek to each sample instead of decoding the entire long take.
        return tuple(sample_frames(ffmpeg, source, at, at + .25, stamp)[0]
                     for at in (start + n * duration / 8 for n in range(8)))
    period = max(1 / 30, duration / 8)
    # Keep the first actual frame in each time bucket. The fps filter can pick a
    # later frame for timestamp zero and hide a black frame at the hook's cut.
    select = f"select='isnan(prev_selected_t)+gt(floor(t/{period:.9f}),floor(prev_selected_t/{period:.9f}))'"
    result = subprocess.run([
        str(ffmpeg), "-nostdin", "-v", "error", "-ss", f"{start:.7f}", "-t", f"{duration:.7f}",
        "-threads", "2", "-i", str(source), "-map", "0:v:0", "-filter_threads", "1", "-vf",
        f"setpts=PTS-STARTPTS,{select},scale={SAMPLE_SIDE}:{SAMPLE_SIDE}:flags=area,format=gray",
        "-frames:v", "8", "-fps_mode", "passthrough", "-an", "-pix_fmt", "gray", "-c:v", "rawvideo", "-threads:v", "1",
        "-f", "rawvideo", "-",
    ], capture_output=True)
    stride = SAMPLE_SIDE * SAMPLE_SIDE
    if result.returncode or not result.stdout or len(result.stdout) % stride:
        details = result.stderr.decode(errors="replace").strip()
        suffix = f" · {details}" if details else ""
        raise ValueError(f"Không đọc được khung mẫu {source.name} {start:.3f}–{stop:.3f}s{suffix}")
    return tuple(result.stdout[offset:offset + stride] for offset in range(0, len(result.stdout), stride))


def pixels_for_region(box):
    x, y, width, height = box
    side = SAMPLE_SIDE
    left, top = min(side - 1, int(x * side)), min(side - 1, int(y * side))
    right = min(side, max(left + 1, math.ceil((x + width) * side)))
    bottom = min(side, max(top + 1, math.ceil((y + height) * side)))
    return [yy * side + xx for yy in range(top, bottom) for xx in range(left, right)]


def measure_frames(frames, box):
    indices = pixels_for_region(box)
    side = SAMPLE_SIDE
    inner = [index for index in indices if index % side not in (0, side - 1) and side <= index < side * (side - 1)]
    darkness, clipped, focus = [], [], []
    for frame in frames:
        darkness.append(sum(frame[index] <= 12 for index in indices) / len(indices))
        clipped.append(sum(frame[index] >= 244 for index in indices) / len(indices))
        if inner:
            focus.append(sum(abs(4 * frame[index] - frame[index - 1] - frame[index + 1]
                                 - frame[index - side] - frame[index + side]) for index in inner) / len(inner))
    changes = []
    for first, second in zip(frames, frames[1:]):
        differences = [second[index] - first[index] for index in indices]
        exposure_offset = median(differences)
        changes.append(sum(abs(change - exposure_offset) for change in differences) / len(differences))
    return {
        "samples": len(frames),
        "detail": round(median(focus), 3) if focus else None,
        "dark_fraction": round(median(darkness), 3),
        "bright_fraction": round(median(clipped), 3),
        "opening_dark_fraction": round(darkness[0], 3),
        "opening_bright_fraction": round(clipped[0], 3),
        "darkest_sample": round(max(darkness), 3),
        "brightest_sample": round(max(clipped), 3),
        "motion": round(median(changes), 3) if changes else None,
        "strongest_change": round(max(changes), 3) if changes else None,
    }


def grade_metrics(metrics, role, focus_visible):
    notes = []
    usable = True
    detail = metrics["detail"]
    darkness, brightness = metrics["dark_fraction"], metrics["bright_fraction"]
    motion, strongest = metrics["motion"], metrics["strongest_change"]
    score = 42.0
    if detail is not None:
        if detail < 5:
            notes.append("Vùng chọn có ít chi tiết cạnh. Rà độ nét hoặc việc chủ thể bị che.")
        score += 15 * clamp(detail / 13)
    if role == "screen" and detail and (darkness > 0.92 or brightness > 0.85):
        notes.append("Nền màn hình gần như đồng màu. Kiểm tra cỡ chữ và vùng thao tác.")
    elif darkness > 0.92 or brightness > 0.85:
        usable = False
        notes.append("Đa số khung mẫu gần đen hoặc gần trắng trong vùng chọn.")
    elif metrics["darkest_sample"] > 0.48 or metrics["brightest_sample"] > 0.26:
        notes.append("Có khung mẫu với mảng rất tối hoặc rất sáng. Rà phần chủ thể.")
    score += 16 * (1 - clamp(darkness * 1.1 + brightness * 1.6))
    if role == "hook" and usable and (metrics["opening_dark_fraction"] > 0.92
                                      or metrics["opening_bright_fraction"] > 0.85):
        notes.append("Khung đầu của hook gần đen hoặc gần trắng. Xem lại điểm vào cảnh.")
        score -= 18

    if motion is not None:
        if strongest >= 26:
            notes.append("Hình thay đổi mạnh giữa hai khung mẫu. Rà cú lia, điểm cắt hoặc vật che.")
        if role == "action":
            score += 12 * clamp(motion / 18)
        elif role in {"hook", "demo"}:
            score += 12 * clamp(motion / 9) * (1 - clamp((motion - 14) / 18))
        else:
            score += 12 * (1 - clamp(motion / 29))
        score -= 5 * clamp((strongest - 25) / 19)

    if focus_visible is not None:
        if focus_visible < 0.9:
            notes.append(f"Crop giữ khoảng {focus_visible:.0%} vùng chủ thể đã đánh dấu.")
        if focus_visible < 0.73:
            usable = False
        score += 15 * focus_visible
    else:
        score += 15
    return round(score, 2), usable, notes


def rank_footage(intake_path, candidates, *, ffmpeg, query=None, role="demo", probe=None,
                 output_aspect=PORTRAIT_ASPECT):
    """Rank candidate windows. Descriptions and focus boxes are supplied editorial evidence."""
    intake_path = Path(intake_path)
    index = read_object(intake_path)
    sources = {source["file"]: source for source in index["sources"]}
    if query is not None and not isinstance(query, str):
        raise ValueError("Từ khóa footage cần là chuỗi văn bản.")
    terms = words(query) if query else ()
    if query and not terms:
        raise ValueError("Cần từ khóa để so vùng footage theo lời mô tả.")
    valid = []
    videos = {}
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Mỗi ứng viên footage cần là một đối tượng JSON.")
        name = candidate.get("source")
        if not isinstance(name, str) or name not in sources:
            raise ValueError(f"Ứng viên dùng nguồn chưa có trong hồ sơ: {name!r}.")
        source_data = sources[name]
        limit = seconds(source_data.get("duration"), f"Thời lượng {name}", math.inf)
        start = seconds(candidate.get("in"), f"Mốc in {name}", limit)
        stop = seconds(candidate.get("out"), f"Mốc out {name}", limit)
        if stop - start < 0.04:
            raise ValueError(f"Khoảng footage của {name} quá ngắn để lấy mẫu.")
        relevance = None
        if terms:
            description, tags = candidate.get("description", ""), candidate.get("tags", [])
            if (not isinstance(description, str) or not isinstance(tags, list)
                    or any(not isinstance(tag, str) for tag in tags)):
                raise ValueError("Ứng viên footage cần description và danh sách tags dạng chuỗi.")
            relevance = rank(terms, description, tags)
            if relevance is None:
                continue
        source = (intake_path.parent / source_data["path"]).resolve(strict=True)
        if name not in videos:
            videos[name] = next((stream for stream in probe(source)["streams"]
                                 if stream["codec_type"] == "video"), None) if probe else None
        valid.append((candidate, source, start, stop, relevance, videos[name]))

    def compare(row):
        candidate, source, start, stop, relevance, video = row
        focus = focus_area(candidate)
        reason = None
        if candidate.get("fit") == "auto":
            candidate, reason = auto_frame(candidate, video, output_aspect, focus)
        crop = visible_area(candidate, video, output_aspect)
        region = intersect(crop, focus) if focus else crop
        visibility = None
        projected = None
        if focus and video is not None:
            visibility = clamp((region[2] / focus[2]) * (region[3] / focus[3]))
            projected = output_focus_box(candidate.get("fit", "crop"), video, crop, region, output_aspect)
        stat = source.stat()
        frames = sample_frames(str(ffmpeg), source, start, stop, (stat.st_size, stat.st_mtime_ns))
        metrics = measure_frames(frames, region if region[2] > 0 and region[3] > 0 else crop)
        score, usable, notes = grade_metrics(metrics, role, visibility)
        return {
            "candidate": candidate,
            "score": score,
            "usable": usable,
            "output_focus_box": projected,
            "relevance": list(relevance) if relevance else None,
            "metrics": dict(metrics, focus_visible=round(visibility, 3) if visibility is not None else None),
            "warnings": notes,
            **({"framing": {"reason": reason, "source_visible": round(crop[2] * crop[3], 4)}}
               if reason else {}),
        }

    if not valid:
        return []
    with ThreadPoolExecutor(max_workers=min(3, len(valid))) as pool:
        results = list(pool.map(compare, valid))
    return sorted(results, key=lambda result: (result["usable"], result["relevance"] or [], result["score"]),
                  reverse=True)
