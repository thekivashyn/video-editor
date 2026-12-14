"""Find action boundaries in camera originals and index footage observations."""

import hashlib
import json
import math
import os
import subprocess
import tempfile
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

from cut import read_object, seconds
from intent import observations
from scout import AUDIO_RATE, FRAME_SIDE, audio_samples, motion_samples, scout_candidates


SCAN_FPS = 4
CHUNK_SECONDS = 60


def _decode(ffmpeg, source, start, duration, options, *, timestamps=False):
    command = [str(ffmpeg), "-nostdin", "-hide_banner", "-nostats", "-v", "info" if timestamps else "error",
               "-xerror", "-threads", "2", "-ss", f"{start:.6f}", "-t", f"{duration:.6f}",
               "-i", str(source), *options, "-"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise ValueError(f"Không đọc được {source.name} ở {start:g}s. "
                         + result.stderr.decode(errors="replace")[-1200:])
    return result.stdout, result.stderr


def _measure(source, duration, has_audio, ffmpeg, cache):
    # Metrics depend on the raw file; corrected scene notes can reuse their measurements.
    file_stat = source.stat()
    cache_key = [2, str(source), file_stat.st_size, file_stat.st_mtime_ns, duration, has_audio,
                 SCAN_FPS, FRAME_SIDE, AUDIO_RATE]
    if cache is not None:
        cache.mkdir(exist_ok=True, parents=True)
        key = hashlib.sha256(repr(cache_key).encode()).hexdigest()[:20]
        output = cache / f"{source.stem}-{key}.json"
        if output.is_file():
            return read_object(output)

    motion, audio, frames_seen = [], [], 0
    start = 0.0
    while start < duration:
        span = min(CHUNK_SECONDS, duration - start)
        # Include the preceding picture so movement across a chunk boundary is retained.
        seek = max(0.0, start - 1 / SCAN_FPS)
        video_filter = (f"setpts=PTS-STARTPTS,fps={SCAN_FPS}:start_time=0:eof_action=pass,"
                        f"scale={FRAME_SIDE}:{FRAME_SIDE}:flags=area,format=gray,showinfo=checksum=0")
        pictures, log = _decode(ffmpeg, source, seek, start + span - seek,
                                ["-map", "0:v:0", "-filter_threads", "1", "-vf", video_filter,
                                 "-fps_mode", "passthrough", "-f", "rawvideo"], timestamps=True)
        count = len(pictures) // FRAME_SIDE**2
        frames_seen += max(0, count - int(start > 0))
        for at, value in motion_samples(pictures, log):
            if seek + at >= start - 0.5 / SCAN_FPS:
                motion.append((round(seek + at, 3), round(value, 3)))
        if has_audio:
            pcm, _ = _decode(ffmpeg, source, start, span, ["-map", "0:a:0", "-ac", "1", "-af",
                             f"highpass=f=120,aresample={AUDIO_RATE}:async=1:first_pts=0",
                             "-c:a", "pcm_s16le", "-f", "s16le"])
            audio.extend((round(start + at, 4), round(value, 2)) for at, value in audio_samples(pcm))
        start += span
    if not frames_seen:
        raise ValueError(f"Không tìm thấy khung hình trong {source}.")
    result = {"motion": motion, "audio": audio, "frames": frames_seen}
    if cache is not None:
        with tempfile.TemporaryDirectory(prefix=".rushes-", dir=cache) as scratch:
            staged = Path(scratch) / output.name
            staged.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
            os.replace(staged, output)
    return result


def _slice(samples, start, end):
    left = bisect_left(samples, start, key=lambda row: row[0])
    right = bisect_right(samples, end, key=lambda row: row[0])
    return samples[left:right]


def _boundaries(candidate, duration, motion, audio):
    """Follow activity out to quieter neighbors and keep a short lead and settle."""
    at = candidate["at"]
    if candidate["signals"] == ["coverage"]:
        return max(0, at - 2), min(duration, at + 2)
    before, after = max(0, at - 4), min(duration, at + 4)
    surrounding = _slice(motion, max(0, at - 7), at + 7)
    sound = _slice(audio, max(0, at - 7), at + 7)
    move_floor = max(2.5, median([v for _, v in surrounding] or [0]) * 1.4)
    sound_floor = max(-48, median([v for _, v in sound] or [-90]) + 5)
    active = {round(t * SCAN_FPS) for t, v in surrounding if before <= t <= after and v >= move_floor}
    if "audio" in candidate["signals"]:
        active.update(round(t * SCAN_FPS) for t, v in sound if before <= t <= after and v >= sound_floor)
    center = round(at * SCAN_FPS)
    edges = []
    for direction in (-1, 1):
        edge = center
        for index in range(center, center + direction * (4 * SCAN_FPS + 1), direction):
            if index in active:
                edge = index
            elif abs(edge - index) > 2:
                break
        edges.append(edge / SCAN_FPS)
    start = max(0.0, min(at - 0.75, edges[0] - 0.5))
    end = min(duration, max(at + 1.25, edges[1] + 0.75))
    return start, end


def _metrics(start, end, motion, audio):
    sounds = _slice(audio, start, end)
    movements = _slice(motion, start, end)
    loudest = max(sounds, key=lambda item: item[1], default=None)
    strongest = max(movements, key=lambda item: item[1], default=None)
    return {"motion_peak": strongest[1] if strongest else None, "motion_at": strongest[0] if strongest else None,
            "audio_peak_dbfs": loudest[1] if loudest else None, "audio_at": loudest[0] if loudest else None,
            "audio_median_dbfs": round(median(v for _, v in sounds), 2) if sounds else None,
            "has_audio": bool(sounds)}


def _measured_description(signals, metrics):
    if "motion" in signals:
        description = "Biến động hình cục bộ trên footage."
    elif "audio" in signals:
        description = "Mức tiếng thu trong clip tăng so với nền gần đó."
    else:
        description = "Đoạn đại diện để xem bố cục tại mốc nguồn."
    evidence = []
    if metrics["motion_peak"] is not None:
        evidence.append(f"Hình thay đổi mạnh nhất quanh {metrics['motion_at']:.2f}s trong đoạn.")
    if metrics["audio_peak_dbfs"] is not None:
        evidence.append(f"Mức RMS cao nhất {metrics['audio_peak_dbfs']:.1f} dBFS ở {metrics['audio_at']:.2f}s.")
    return description, " ".join(evidence)


def _analyze(source, intake_dir, reviewed, ffmpeg, budget, cache):
    name = source["file"]
    duration = seconds(source["duration"], f"Thời lượng nguồn {name}", math.inf)
    if not duration:
        raise ValueError(f"Nguồn {name} có thời lượng bằng 0.")
    data = _measure((intake_dir / source["path"]).resolve(), duration, source["has_audio"], ffmpeg, cache)
    motion, audio = data["motion"], data["audio"]
    actions = []
    slots = min(budget, max(1, int(duration / 5)))
    for index, candidate in enumerate(scout_candidates(duration, slots, motion, audio), 1):
        start, end = _boundaries(candidate, duration, motion, audio)
        metrics = _metrics(start, end, motion, audio)
        description, evidence = _measured_description(candidate["signals"], metrics)
        actions.append({"id": f"{name}-scan-{index:02}", "source": name, "in": round(start, 6),
                        "out": round(end, 6), "at": candidate["at"], "signals": candidate["signals"],
                        "description": description, "evidence": evidence, "tags": [], "reviewed": False,
                        "metrics": metrics, "provenance": {"kind": "raw_scan", "fps": SCAN_FPS}})
    for index, moment in reviewed:
        start, end = moment["in"], moment["out"]
        description, tags, evidence = moment["description"], moment["tags"], moment["evidence"]
        provenance = {"kind": "scene_note", "note_index": index}
        if "proposal_id" in moment:
            proposal = next((a for a in actions if not a["reviewed"] and a["id"] == moment["proposal_id"]), None)
            if not proposal or max(start, proposal["in"]) >= min(end, proposal["out"]):
                raise ValueError(f"Ghi chú {index} phải cùng nguồn và giao thời gian với proposal_id đã dò.")
            provenance["proposal_id"] = proposal["id"]
        metrics = _metrics(start, end, motion, audio)
        focus = {}
        if moment.get("focus_box") is not None:
            from footage import focus_area
            focus["focus_box"] = list(focus_area(moment))
        actions.append({"id": f"{name}-note-{index:02}", "source": name, "in": start, "out": end,
                        "at": round((start + end) / 2, 4), "signals": ["observed"], "tags": list(tags),
                        "reviewed": True, "description": description, "evidence": evidence or description,
                        "metrics": metrics, "provenance": provenance, **focus})
    return ({"source": name, "duration": duration, "frames_analyzed": data["frames"],
             "audio_windows": len(audio), "reviewed_moments": len(reviewed)}, actions)


def scan_rushes(intake_path, notes_path=None, ffmpeg="ffmpeg", *, budget=8, cache_dir=None):
    """Index raw actions and timecoded observations. IDs are stable for an unchanged intake and notes."""
    intake_path = Path(intake_path).resolve()
    index = read_object(intake_path)
    sources = index.get("sources")
    if not isinstance(sources, list) or not sources or any(not isinstance(s, dict) or
            not isinstance(s.get("path"), str) or not isinstance(s.get("file"), str) or
            type(s.get("has_audio")) is not bool for s in sources):
        raise ValueError("Intake cần danh sách nguồn kèm file, path, duration và has_audio.")
    if type(budget) is not int or not 1 <= budget <= 32:
        raise ValueError("budget cần từ 1 đến 32 đoạn mỗi nguồn.")
    groups = {s["file"]: [] for s in sources}
    if len(groups) != len(sources):
        raise ValueError("Tên nguồn bị trùng trong intake.")
    if notes_path is not None:
        for number, note in observations(index, Path(notes_path)):
            groups[note["source"]].append((number, note))
    cache = Path(cache_dir) if cache_dir is not None else None

    def analyze(source):
        return _analyze(source, intake_path.parent, groups[source["file"]], ffmpeg, budget, cache)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(analyze, sources))
    return {"scan_fps": SCAN_FPS, "sources": [item for item, _ in results],
            "actions": [action for _, group in results for action in group]}


# Small digits let a board retain row numbers and source timecodes even on FFmpeg
# builds without libass/drawtext. The JSON carries full file names and IDs.
_DIGITS = {
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "001", "001", "001"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
    ".": ("000", "000", "000", "000", "010"),
}
PANEL_WIDTH, PICTURE_HEIGHT, PANEL_HEIGHT = 192, 288, 312


def _digits(canvas, width, left, top, value, color):
    for char in value:
        for y, line in enumerate(_DIGITS[char]):
            for x, bit in enumerate(line):
                if bit == "1":
                    offset = ((top + y * 2) * width + left + x * 2) * 3
                    canvas[offset:offset + 6] = color * 2
                    offset += width * 3
                    canvas[offset:offset + 6] = color * 2
        left += 8


def write_rushes_board(intake_path, rushes, output_dir, ffmpeg="ffmpeg", *, source=None, ids=None):
    """Write JPEG pages with numbered rows of before/contact/settled frames and board.json."""
    from edit import HDR_TRANSFERS, hdr_to_rec709, probe

    intake_path, output_dir = Path(intake_path).resolve(), Path(output_dir).resolve()
    if output_dir.exists() or "raw" in output_dir.parts:
        raise ValueError("Chọn thư mục bảng duyệt mới nằm ngoài raw.")
    if ids is not None and (not isinstance(ids, (list, tuple)) or not ids or
                            any(not isinstance(name, str) for name in ids) or len(set(ids)) != len(ids)):
        raise ValueError("ids cần một danh sách proposal ID riêng biệt.")
    actions = [a for a in rushes["actions"] if (source is None or a["source"] == source)
               and (a["id"] in ids if ids is not None else not a["reviewed"])]
    if ids is not None and len(actions) != len(ids):
        raise ValueError("Không tìm đủ ID trong tập nguồn được chọn.")
    if not actions:
        raise ValueError("Chưa có đoạn đã dò để làm bảng duyệt.")
    sources = {s["file"]: s for s in read_object(intake_path)["sources"]}
    inputs = {}
    for name in dict.fromkeys(a["source"] for a in actions):
        item = sources.get(name)
        if not item:
            raise ValueError(f"Không có nguồn {name} trong intake.")
        path = (intake_path.parent / item["path"]).resolve()
        stream = next(s for s in probe(path)["streams"] if s["codec_type"] == "video")
        scale = f"scale={PANEL_WIDTH}:{PICTURE_HEIGHT}:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1"
        if stream.get("color_transfer") in HDR_TRANSFERS:
            scale = hdr_to_rec709(scale) + ",format=yuv420p10le,scale=in_range=tv:out_range=pc"
        inputs[name] = (path, scale + f",pad={PANEL_WIDTH}:{PICTURE_HEIGHT}:(ow-iw)/2:(oh-ih)/2,format=rgb24")

    def sample(row):
        action, phase, at = row
        path, picture = inputs[action["source"]]
        frame, _ = _decode(ffmpeg, path, at, 0.5,
                           ["-map", "0:v:0", "-an", "-filter_threads", "1", "-vf", picture,
                            "-frames:v", "1", "-f", "rawvideo"])
        if len(frame) != PANEL_WIDTH * PICTURE_HEIGHT * 3:
            raise ValueError(f"Thiếu khung duyệt {path.name} tại {at:.3f}s.")
        return frame

    board = {"columns": ["start", "peak", "end"], "timebase": "source_seconds",
             "panel_dimensions": [PANEL_WIDTH, PANEL_HEIGHT], "pages": []}
    width = 3 * PANEL_WIDTH
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rushes-board-", dir=output_dir.parent) as scratch:
        staged = Path(scratch) / "board"
        staged.mkdir()
        with ThreadPoolExecutor(max_workers=3) as pool:
            for first in range(0, len(actions), 4):
                rows = actions[first:first + 4]
                frame_requests = []
                for action in rows:
                    begin, end = action["in"], action["out"]
                    if not 0 <= begin < end <= sources[action["source"]]["duration"] + 1e-6:
                        raise ValueError(f"Mốc bảng duyệt ngoài nguồn {action['source']}.")
                    last = max(begin, end - min(0.12, (end - begin) / 3))
                    peak = action["at"]
                    motion_at = action.get("metrics", {}).get("motion_at")
                    if "motion" in action["signals"] and motion_at is not None:
                        # motion_at is between the two compared frames. Use the latter
                        # on the board even when the strongest sound precedes the gesture.
                        peak = motion_at + 0.5 / SCAN_FPS
                    for phase, at in zip(board["columns"], (begin, min(last, max(begin, peak)), last)):
                        frame_requests.append((action, phase, at))
                height = len(rows) * PANEL_HEIGHT
                canvas = bytearray(width * height * 3)
                page = {"image": f"page-{first // 4 + 1:02}.jpg", "size": [width, height], "panels": []}
                for index, ((action, phase, at), rgb) in enumerate(zip(frame_requests, pool.map(sample, frame_requests))):
                    row, column = divmod(index, 3)
                    x, y = column * PANEL_WIDTH, row * PANEL_HEIGHT
                    stride = PANEL_WIDTH * 3
                    for line in range(PICTURE_HEIGHT):
                        dest = ((y + line) * width + x) * 3
                        canvas[dest:dest + stride] = rgb[line * stride:(line + 1) * stride]
                    number = first + row + 1
                    _digits(canvas, width, x + 7, y + PICTURE_HEIGHT + 7, str(number), b"\xf5\xc7\x68")
                    stamp = f"{at:.2f}"
                    _digits(canvas, width, x + PANEL_WIDTH - 7 - 8 * len(stamp), y + PICTURE_HEIGHT + 7,
                            stamp, b"\xee\xee\xe8")
                    page["panels"].append({"number": number, "id": action["id"], "source": action["source"],
                                           "phase": phase, "at": round(at, 6), "in": action["in"], "out": action["out"],
                                           "xywh": [x, y, PANEL_WIDTH, PANEL_HEIGHT]})
                result = subprocess.run([str(ffmpeg), "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                         "-s", f"{width}x{height}", "-i", "-", "-frames:v", "1", "-q:v", "2",
                                         "-update", "1", str(staged / page["image"])],
                                        input=canvas, capture_output=True)
                if result.returncode:
                    raise ValueError("Không ghi được bảng duyệt. " + result.stderr.decode(errors="replace"))
                board["pages"].append(page)
        (staged / "board.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        staged.rename(output_dir)
    return output_dir / "board.json"
