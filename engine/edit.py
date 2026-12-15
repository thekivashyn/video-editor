#!/usr/bin/env python3
"""Plan, render and screen local, TikTok and YouTube edits from JSON."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

from blur import blur_filters
from cut import (ASPECTS, PLATFORMS, canvas_size, channel_name, delivery_aspect, delivery_platform, music_windows,
                 validate_maximum_duration, validate_minimum_duration)
from transitions import blend_join, validate_transition
from transcript import serialize, srt_cues


ROOT = Path(__file__).resolve().parent
PIPER_PACKAGES = ROOT / "tools" / "piper-python"
VIETNAMESE_MODEL = ROOT / "tools" / "voices" / "vi_VN-vais1000-medium.onnx"
FPS = 30
RATE = 48000
PRESETS = {
    "tri-lowtech": {"source": -12, "voice": 0, "music": -24, "sfx": -12},
    "u40saphuu": {"source": -16, "voice": 0, "music": -27, "sfx": -16},
    "vochongconhau": {"source": -3, "voice": 0, "music": -21, "sfx": -14},
}
DEFAULT_MIX = {"source": -3, "voice": 0, "music": -24, "sfx": -15}
EFFECT_LENGTHS = {"tap": 0.075, "chime": 0.28, "whoosh": 0.42}
AUDIO_FORMAT = f"aformat=sample_fmts=fltp:sample_rates={RATE}:channel_layouts=stereo"
VIDEO_SUFFIXES = {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".mts", ".avi"}
HDR_TRANSFERS = {"arib-std-b67", "smpte2084"}
SHEET_COLUMNS = 4
SHEET_VERSION = 2
CAPTION_STYLES = ("pill", "pop", "workbench", "editorial", "marker", "paper")
CAPTION_MOTIONS = ("still", "rise", "slide", "spring", "fade")
CAPTION_DEFAULT_MOTION = {"pop": ("rise", 0.16), "workbench": ("slide", 0.20)}
LEFT_CAPTIONS = {"workbench", "editorial", "marker", "paper"}


def run(command, *, capture=False, capture_log=False, binary=False, env=None, cwd=None):
    result = subprocess.run(
        [str(part) for part in command],
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE,
        text=not binary,
        env=env,
        cwd=cwd,
    )
    if result.returncode:
        details = result.stderr.decode(errors="replace").strip() if binary else result.stderr.strip()
        raise ValueError(f"{Path(command[0]).name} lỗi ({result.returncode}).\n{details}")
    if capture and capture_log:
        return result.stdout, result.stderr
    if capture_log:
        return result.stderr
    return result.stdout if capture else None


def get_tool(name):
    tools = ROOT / "tools"
    variable = f"VIDEO_ENGINE_{name.upper()}"
    local = tools / name
    path = os.environ.get(variable) or (str(local) if local.is_file() else shutil.which(name))
    if not path:
        raise ValueError(f"Thiếu {name}. Cài công cụ hoặc đặt {variable} trỏ tới binary.")
    return path


def render_voice(script, output, mac_voice, reference=None, ref_start=0):
    suffix = output.suffix.lower()
    if suffix not in (".wav", ".aiff"):
        raise ValueError("Dùng .wav cho Piper hoặc .aiff cho giọng macOS.")
    if reference is not None and suffix != ".wav":
        raise ValueError("Giọng mẫu VieNeu xuất ra tệp .wav.")
    with tempfile.TemporaryDirectory(prefix=".voice-", dir=output.resolve().parent) as temp:
        rendered = Path(temp) / f"narration{suffix}"
        if reference is not None:
            runtime = ROOT / "tools" / "vieneu-nano"
            python = Path(os.environ.get(
                "VIDEO_ENGINE_VIENEU_PYTHON",
                Path.home() / ".local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12",
            ))
            if not python.is_file() or not (runtime / "site" / "vieneu").is_dir():
                raise ValueError("Thiếu runtime VieNeu hoặc Python 3.12 cho voice-over theo mẫu.")
            mono = Path(temp) / "reference.wav"
            run([get_tool("ffmpeg"), "-v", "error", "-i", reference.resolve(),
                 "-af", "highpass=f=65", "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", mono])
            system_packages = run(["/usr/bin/python3", "-m", "site", "--user-site"], capture=True).strip()
            env = os.environ.copy()
            env.update(HF_HUB_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1",
                       PYTHONPATH=os.pathsep.join((str(runtime / "site"), system_packages)))
            run([python, ROOT / "vieneu_voice.py", script.resolve(), mono, rendered,
                 "--start", str(ref_start)], env=env)
        elif suffix == ".wav":
            if not (PIPER_PACKAGES / "piper_tts").is_dir() or not VIETNAMESE_MODEL.is_file():
                raise ValueError("Thiếu Piper hoặc model tiếng Việt trong engine/tools.")
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(
                part for part in (str(PIPER_PACKAGES), env.get("PYTHONPATH")) if part
            )
            python = env.get("VIDEO_ENGINE_PIPER_PYTHON", "/usr/bin/python3")
            run([python, "-m", "piper_tts", "--model", VIETNAMESE_MODEL,
                 "--input-file", script.resolve(), "--output-file", rendered], env=env)
        else:
            run([get_tool("say"), "-v", mac_voice, "-f", script.resolve(), "-o", rendered])
        check_audio(rendered)
        os.link(rendered, output)


def probe(path):
    return json.loads(run([
        get_tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", path,
    ], capture=True))


def video_duration(info, stream, source):
    for value in (stream.get("duration"), info["format"].get("duration")):
        if value not in (None, "N/A"):
            duration = float(value)
            if math.isfinite(duration) and duration > 0:
                return duration
    raise ValueError(f"Thời lượng video không hợp lệ {source.name}")


def hdr_to_rec709(scale):
    # Map directly from HLG/PQ into SDR before converting to an intermediate RGB format.
    return f"{scale}:out_transfer=bt709:out_primaries=bt709:out_color_matrix=bt709:out_range=tv:intent=perceptual"


def sheet_for_video(source, stream, moments, sheet):
    ffmpeg = get_tool("ffmpeg")
    scale = "scale=240:240:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1"
    if stream.get("color_transfer") in HDR_TRANSFERS:
        scale = f"{hdr_to_rec709(scale)},format=yuv420p10le,scale=in_range=tv:out_range=pc"
    picture = f"{scale},pad=240:240:(ow-iw)/2:(oh-ih)/2:color=0x14181c,format=yuvj420p"
    with tempfile.TemporaryDirectory(prefix=".sheet-", dir=sheet.parent) as temporary:
        scratch = Path(temporary)
        for index, at in enumerate(moments):
            thumb = scratch / f"frame-{index:02d}.jpg"
            run([ffmpeg, "-nostdin", "-v", "error", "-ss", n(at), "-threads", "2", "-i", source,
                 "-map", "0:v:0", "-filter_threads", "1", "-vf", picture, "-frames:v", "1",
                 "-q:v", "3", "-update", "1", thumb])
            if not thumb.is_file():
                raise ValueError(f"Không lấy được hình mẫu {source.name} tại {at:.3f} giây.")
        rows = math.ceil(len(moments) / SHEET_COLUMNS)
        tiled = scratch / "sheet.jpg"
        run([ffmpeg, "-nostdin", "-v", "error", "-framerate", "1", "-i", scratch / "frame-%02d.jpg",
             "-vf", f"tile={SHEET_COLUMNS}x{rows}:nb_frames={len(moments)}:padding=4:margin=4:color=0x14181c",
             "-frames:v", "1", "-q:v", "3", "-update", "1", tiled])
        os.replace(tiled, sheet)


def intake(channel, shoot, episode, brief, *, platform="tiktok", include_shared=False, source_dir=None):
    channel_name(channel)
    delivery_platform({"platform": platform})
    if not shoot or Path(shoot).name != shoot or shoot in (".", "..", "raw"):
        raise ValueError("Dùng đúng tên một thư mục buổi quay trong raw.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", episode) or not brief.strip():
        raise ValueError("Cần tên tập chữ thường không dấu, ngăn bằng dấu gạch ngang, và brief có nội dung.")
    if include_shared and platform != "youtube":
        raise ValueError("--include-shared dùng cùng --platform youtube.")
    channel_dir = ROOT.parent / platform / channel
    raw_folders = {platform: channel_dir / "raw" / shoot}
    if source_dir is not None:
        if platform != "local":
            raise ValueError("--source-dir dùng với --platform local để tham chiếu thư mục gốc.")
        raw_folders = {"local": source_dir.resolve()}
    if include_shared:
        raw_folders["tiktok"] = ROOT.parent / "tiktok" / channel / "raw" / shoot
    folders = ", ".join(str(raw) for raw in raw_folders.values())
    if not any(raw.is_dir() for raw in raw_folders.values()):
        raise ValueError(f"Không tìm thấy buổi quay {folders}")
    sources = [
        (path, f"{origin}-{path.name}" if platform == "youtube" else path.name)
        for origin, raw in raw_folders.items() if raw.is_dir()
        for path in sorted(raw.iterdir()) if path.is_file() and path.suffix.lower() in VIDEO_SUFFIXES
    ]
    if not sources:
        raise ValueError(f"Không tìm thấy clip camera trong {folders}")
    folder = channel_dir / "edits" / episode / "intake"
    folder.mkdir(parents=True, exist_ok=True)

    def catalog(entry):
        source, name = entry
        info = probe(source)
        stream = next((item for item in info["streams"] if item["codec_type"] == "video"), None)
        if stream is None:
            raise ValueError(f"Tệp không có video {source.name}")
        duration = video_duration(info, stream, source)
        count = min(24, max(4, math.ceil(duration / 4)), max(1, int(duration * 4)))
        moments = [0] if count == 1 else [round(duration * (index + 0.5) / count, 3) for index in range(count)]
        entry_path = os.path.relpath(source, folder)
        stat = source.stat()
        key = (SHEET_VERSION, entry_path, stat.st_mtime_ns, stat.st_size)
        digest = hashlib.sha256(repr(key).encode()).hexdigest()[:12]
        sheet = folder / f"{source.stem}-{digest}.jpg"
        reused = sheet.is_file()
        if not reused:
            sheet_for_video(source, stream, moments, sheet)
        from footage import display_aspect
        return {
            "file": name, "path": entry_path, "duration": duration,
            "display_aspect": round(display_aspect(stream), 6),
            "has_audio": any(item["codec_type"] == "audio" for item in info["streams"]),
            "sheet": sheet.name, "samples": moments,
        }, reused

    with ThreadPoolExecutor(max_workers=3) as pool:
        entries = list(pool.map(catalog, sources))
    index = {
        "channel": channel, "shoot": shoot, "episode": episode, "brief": brief.strip(),
        "sheet_columns": SHEET_COLUMNS, "sources": [item for item, _ in entries],
    }
    if platform != "tiktok":
        index["platform"] = platform
    output = folder / "intake.json"
    with tempfile.TemporaryDirectory(prefix=".intake-", dir=folder) as temporary:
        prepared = Path(temporary) / output.name
        prepared.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(prepared, output)
    print(f"{len(entries)} clip · {sum(len(item['samples']) for item, _ in entries)} hình mẫu · "
          f"{sum(reused for _, reused in entries)} bảng dùng lại")
    print(output)


def scout(intake_path, source_names, budget, interval=None):
    from cut import read_object
    from scout import AUDIO_RATE, FRAME_SIDE, SCOUT_VERSION, audio_samples, motion_samples, scout_candidates

    index = read_object(intake_path)
    sources = {source["file"]: source for source in index["sources"]}
    selected = list(dict.fromkeys(source_names or sources))
    if not selected or any(name not in sources for name in selected):
        raise ValueError("Chọn tên clip đúng theo intake.json.")
    if not 4 <= budget <= 32:
        raise ValueError("Scout nhận 4–32 cửa sổ cho mỗi clip dài.")
    if interval is not None and len(selected) != 1:
        raise ValueError("Chọn một --source khi dò sâu một khoảng timecode nguồn.")
    if interval is not None:
        first, last = (timecode_frames(value) / FPS for value in interval)
        if first >= last:
            raise ValueError("Mốc cuối scout cần sau mốc đầu.")
    folder = intake_path.parent / "scout"
    folder.mkdir(exist_ok=True)
    ffmpeg = get_tool("ffmpeg")

    def analyze(name):
        source = media_path(intake_path.parent, sources[name]["path"])
        stat = source.stat()
        key = (SHEET_VERSION, SCOUT_VERSION, name, stat.st_mtime_ns, stat.st_size, budget)
        if interval is not None:
            key += (first, last)
        fingerprint = hashlib.sha256(repr(key).encode()).hexdigest()[:12]
        output = folder / f"{source.stem}-{fingerprint}.json"
        sheet = output.with_suffix(".jpg")
        if output.is_file() and sheet.is_file():
            return output, len(read_object(output)["candidates"]), True

        info = probe(source)
        video = next((item for item in info["streams"] if item["codec_type"] == "video"), None)
        if video is None:
            raise ValueError(f"Tệp không có video {name}")
        duration = video_duration(info, video, source)
        begin, end = (first, min(last, duration)) if interval is not None else (0, duration)
        if interval is not None and (first >= duration or last > duration + 0.5 / FPS):
            raise ValueError(f"Mốc scout nằm ngoài clip {name}, dài {duration:.3f} giây.")
        span = end - begin
        count = min(budget, max(1, int(span / 2)))
        decode = ["-ss", n(begin)] if interval is not None else ["-skip_frame", "nokey"]
        sampling = f"fps=4:start_time=0,trim=duration={n(span)}," if interval is not None else ""
        limit = ["-t", n(span)] if interval is not None else []
        # Sample four frames per second in a targeted pass; use keyframes in the wide pass.
        frames, timestamps = run([
            ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-threads", "2", *decode, "-i", source,
            "-map", "0:v:0", "-filter_threads", "1", "-vf",
            f"{sampling}scale={FRAME_SIDE}:{FRAME_SIDE}:flags=area,format=gray,showinfo=checksum=0",
            "-fps_mode", "passthrough", "-f", "rawvideo", "-",
        ], capture=True, capture_log=True, binary=True)
        motion = motion_samples(frames, timestamps)
        audio = []
        if any(item["codec_type"] == "audio" for item in info["streams"]):
            seek = ["-ss", n(begin)] if interval is not None else []
            pcm = run([ffmpeg, "-nostdin", "-v", "error", *seek, "-i", source, "-map", "0:a:0", *limit,
                       "-ac", "1", "-af", f"highpass=f=120,aresample={AUDIO_RATE}:async=1:first_pts=0",
                       "-c:a", "pcm_s16le", "-f", "s16le", "-"], capture=True, binary=True)
            audio = audio_samples(pcm)
        candidates = scout_candidates(span, count, motion, audio)
        for candidate in candidates:
            for field in ("at", "in", "out"):
                candidate[field] = round(begin + candidate[field], 3)
            candidate["frame_at"] = min(candidate["at"], max(0, round(duration - 0.12, 3)))
        sheet_for_video(source, video, [candidate["frame_at"] for candidate in candidates], sheet)
        result = {
            "file": name, "path": os.path.relpath(source, folder), "duration": duration,
            "interval": [begin, end],
            "sheet": sheet.name, "sheet_columns": SHEET_COLUMNS,
            "motion_samples": len(motion), "audio_samples": len(audio), "candidates": candidates,
        }
        with tempfile.TemporaryDirectory(prefix=".scout-", dir=folder) as temporary:
            staged = Path(temporary) / output.name
            staged.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(staged, output)
        return output, len(candidates), False

    with ThreadPoolExecutor(max_workers=2) as pool:
        for output, candidates, reused in pool.map(analyze, selected):
            print(f"{candidates} cửa sổ · {'dùng lại' if reused else 'đã quét'} · {output}")


def export_size(preview, aspect="9:16"):
    return canvas_size(aspect, 2 if preview else 1)


def check_export(path, *, preview=False, aspect="9:16", expected_frames=None, metadata_only=False):
    """Check the delivery format, decode the full MP4, and report audio levels."""
    info = probe(path)
    videos = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
    audios = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    if len(videos) != 1 or len(audios) != 1:
        raise ValueError("MP4 cần đúng một luồng hình và một luồng tiếng.")
    video, audio = videos[0], audios[0]
    width, height = export_size(preview, aspect)
    video_spec = {
        "codec_name": "h264", "width": width, "height": height, "pix_fmt": "yuv420p",
        "avg_frame_rate": f"{FPS}/1", "color_range": "tv", "color_space": "bt709",
        "color_transfer": "bt709", "color_primaries": "bt709",
    }
    audio_spec = {"codec_name": "aac", "sample_rate": str(RATE), "channels": 2}
    errors = []
    if path.suffix.lower() != ".mp4" or "mp4" not in info["format"].get("format_name", "").split(","):
        errors.append("Định dạng bàn giao cần là MP4.")
    for name, stream, spec in (("Hình", video, video_spec), ("Tiếng", audio, audio_spec)):
        for key, wanted in spec.items():
            if stream.get(key) != wanted:
                errors.append(f"{name} {key} là {stream.get(key, 'thiếu')}, cần {wanted}.")
    if any(side_data.get("rotation", 0) for side_data in video.get("side_data_list", [])):
        errors.append("MP4 cần xuất đúng hướng khung hình.")
    if expected_frames is not None and video.get("nb_frames") != str(expected_frames):
        errors.append(f"Số khung hình là {video.get('nb_frames', 'thiếu')}, cần {expected_frames} theo timeline.")
    lengths = [float(stream.get("duration", "nan")) for stream in (video, audio)]
    if any(not math.isfinite(length) or length <= 0 for length in lengths):
        errors.append("Luồng hình và tiếng cần thời lượng hợp lệ.")
    elif abs(lengths[0] - lengths[1]) > 0.10:
        errors.append(f"Cuối luồng hình và tiếng lệch {abs(lengths[0] - lengths[1]):.2f} giây.")
    if errors:
        raise ValueError("Bản xuất chưa đạt.\n" + "\n".join(errors))
    if metadata_only:
        return

    log = run([
        get_tool("ffmpeg"), "-nostdin", "-hide_banner", "-nostats", "-xerror", "-i", path,
        "-map", "0:v:0", "-map", "0:a:0", "-vf", "blackdetect=d=0.4:pic_th=0.98",
        "-af", "silencedetect=noise=-60dB:d=0.7,ebur128=peak=true:framelog=verbose",
        "-f", "null", "-",
    ], capture_log=True)
    summary = log.rsplit("Summary:", 1)[-1]
    loudness = re.search(r"\bI:\s+(-?\d+(?:\.\d+)?)\s+LUFS", summary)
    peak = re.search(r"\bPeak:\s+(-?inf|-?\d+(?:\.\d+)?)\s+dBFS", summary)
    if loudness is None or peak is None:
        raise ValueError("Thiếu kết quả đo loudness hoặc true peak từ FFmpeg.")
    print(f"Kiểm tra MP4 đạt · {width} × {height} · {lengths[0]:.2f} giây · Rec.709 SDR · "
          f"{loudness[1]} LUFS · {peak[1]} dBTP")
    if float(peak[1]) > -1:
        print("Lưu ý mức true peak trên -1 dBTP.")
    for start, end in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log):
        print(f"Xem lại đoạn hình tối {float(start):.2f}–{float(end):.2f} giây.")
    for start, end in re.findall(r"silence_start: ([\d.]+).*?silence_end: ([\d.]+)", log, re.S):
        print(f"Nghe lại đoạn tiếng gần như im {float(start):.2f}–{float(end):.2f} giây.")


def check_audio(path):
    info = probe(path)
    stream = next((item for item in info["streams"] if item["codec_type"] == "audio"), None)
    if stream is not None:
        for value in (stream.get("duration"), info["format"].get("duration")):
            if value not in (None, "N/A"):
                duration = float(value)
                if math.isfinite(duration) and duration > 0:
                    return duration
    raise ValueError(f"Tệp không có dữ liệu âm thanh đọc được {path}")


def media_path(folder, value):
    path = (folder / value).resolve()
    if not path.is_file():
        raise ValueError(f"Thiếu tệp nguồn {path}")
    return path


def number(value, label, minimum=0, maximum=36000):
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{label} phải nằm trong khoảng {minimum} đến {maximum}.")
    return float(value)


def n(value):
    return f"{value:.6f}"


def audio_fades(duration, options, prefix=""):
    fade_in = number(options.get(f"{prefix}fade_in", 0), f"{prefix}fade_in", 0, duration)
    fade_out = number(options.get(f"{prefix}fade_out", 0), f"{prefix}fade_out", 0, duration - fade_in)
    filters = ""
    if fade_in:
        filters += f",afade=t=in:d={n(fade_in)}:curve=qsin"
    if fade_out:
        filters += f",afade=t=out:st={n(duration - fade_out)}:d={n(fade_out)}:curve=qsin"
    return filters


def timecode_frames(value):
    parts = value.split(":")
    if len(parts) == 2 and parts[0].isdigit():
        seconds = int(parts[0]) * 60 + number(float(parts[1]), "Giây trong MM:SS", 0, 59.999999)
    else:
        seconds = float(value)
    return round(number(seconds, "Mốc preview") * FPS)


def sdr_video(info):
    video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), None)
    if video is None or video.get("color_range") != "tv" or video.get("color_transfer") != "bt709":
        raise ValueError("Cần bản xuất SDR Rec.709 có dải tín hiệu giới hạn để đo vùng sáng.")
    return video


def highlight_levels(path, at):
    luma = run([get_tool("ffmpeg"), "-nostdin", "-v", "error", "-ss", n(at), "-i", path,
                "-map", "0:v:0", "-vf", "format=yuv420p,extractplanes=y", "-frames:v", "1",
                "-f", "rawvideo", "-"], capture=True, binary=True)
    if not luma:
        raise ValueError(f"Không đọc được khung hình tại {at:.3f} giây.")
    histogram = Counter(luma)
    count = 0
    for level in sorted(histogram):
        count += histogram[level]
        if count >= len(luma) * 0.99:
            break
    near_white = sum(pixels for code, pixels in histogram.items() if code >= 214)
    near_ceiling = sum(pixels for code, pixels in histogram.items() if code >= 231)
    return (level - 16) / 2.19, near_white / len(luma), near_ceiling / len(luma)


def check_highlights(path, timecodes):
    info = probe(path)
    duration = video_duration(info, sdr_video(info), path)
    print("Mốc (giây) | P99 (IRE) | ≥90 IRE | ≥98 IRE")
    for code in timecodes:
        at = timecode_frames(code) / FPS
        if at >= duration:
            raise ValueError(f"Mốc {code} nằm ngoài bản xuất {duration:.3f} giây.")
        p99, near_white, near_ceiling = highlight_levels(path, at)
        print(f"{at:10.3f} | {p99:9.1f} | {near_white:7.2%} | {near_ceiling:7.2%}")


def source_audio_levels(path, start, duration):
    log = run([get_tool("ffmpeg"), "-nostdin", "-hide_banner", "-nostats", "-ss", n(start), "-i", path,
               "-map", "0:a:0", "-t", n(duration), "-af", "volumedetect", "-f", "null", "-"], capture_log=True)
    return tuple(float(match) for match in re.findall(r"\b(?:mean|max)_volume: (-?\d+(?:\.\d+)?) dB", log))


def music_gain(gain, points, duration):
    if not points:
        return f"volume={n(gain)}dB"
    previous_time, previous_db = 0, 0
    expression = n(gain)
    for point in points:
        at = number(point["at"], "Mốc chỉnh nhạc", previous_time + 0.001, duration)
        db = number(point["db"], "Mức chỉnh nhạc", -24, 12)
        expression += f"+({n(db - previous_db)})*clip((t-{n(previous_time)})/{n(at - previous_time)},0,1)"
        previous_time, previous_db = at, db
    return f"volume='pow(10,({expression})/20)':eval=frame"


def effect(name, path):
    length = EFFECT_LENGTHS[name]
    noise = random.Random(38)
    smooth = 0
    samples = array("h")
    for i in range(round(length * RATE)):
        t = i / RATE
        if name == "tap":
            sample = 0.68 * math.sin(2 * math.pi * (1400 * t - 2700 * t * t)) * math.exp(-68 * t)
        elif name == "chime":
            sample = 0.46 * (math.sin(2 * math.pi * 660 * t) + 0.32 * math.sin(2 * math.pi * 990 * t))
            sample *= math.exp(-16 * t)
        else:
            smooth = 0.86 * smooth + 0.14 * noise.uniform(-1, 1)
            sample = smooth * 1.4 * math.sin(math.pi * t / length) ** 2
        envelope = min(1, t / 0.004, (length - t) / 0.02)
        samples.append(round(max(-1, min(1, sample * envelope)) * 32767))
    if sys.byteorder != "little":
        samples.byteswap()
    with path.open("xb") as output:
        with wave.open(output, "wb") as audio:
            audio.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            audio.writeframes(samples.tobytes())


def caption_pointer(config, duration):
    if not isinstance(config, dict) or not isinstance(config.get("points"), list) or not config["points"]:
        raise ValueError("Pointer caption cần ít nhất một điểm bám trong points.")

    def coordinate(point):
        if not isinstance(point, dict):
            raise ValueError("Điểm pointer cần x và y theo tỷ lệ của khung hình.")
        return {axis: number(point.get(axis), f"Pointer {axis}", 0, 1) for axis in ("x", "y")}

    points = []
    for point in config["points"]:
        item = coordinate(point)
        at = number(point.get("at", 0), "Mốc pointer tính từ đầu cue", 0, duration)
        if points and at <= points[-1]["at"]:
            raise ValueError("Mốc pointer phải tăng dần.")
        points.append({**item, "at": at})
    tip = config.get("tip", "dot")
    if tip not in ("dot", "arrow"):
        raise ValueError("Đầu pointer chọn dot hoặc arrow.")
    color = config.get("color", "#FFF0CB")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Màu pointer cần mã #RRGGBB.")
    reveal = number(config.get("reveal", min(0.16, duration)), "Thời gian hiện pointer", 0, duration)
    via = coordinate(config["via"]) if "via" in config else None
    checked = {"points": points, "tip": tip, "color": color, "reveal": reveal, "via": via}
    if "visible_ranges" in config:
        from caption_art import pointer_ranges

        checked["visible_ranges"] = pointer_ranges(config, duration)
    return checked


def caption_cues(project, total, folder, caption_y, caption_style):
    captions = project.get("captions", [])
    if isinstance(captions, str):
        captions = srt_cues(media_path(folder, captions))
    checked = []
    for cue in captions:
        start = number(cue["start"], "Mốc bắt đầu phụ đề", 0, total)
        end = number(cue["end"], "Mốc kết thúc phụ đề", start, total + 0.034)
        text = cue["text"]
        if start == end or not isinstance(text, str) or not text.strip():
            raise ValueError("Phụ đề cần có nội dung và thời lượng lớn hơn 0.")
        y = number(cue.get("y", caption_y), "Vị trí phụ đề", 0.2, 0.9)
        highlight = cue.get("highlight")
        if highlight is not None and (
            not isinstance(highlight, str) or not highlight.strip() or highlight.casefold() not in text.casefold()
        ):
            raise ValueError("highlight phải là cụm từ xuất hiện trong phụ đề.")
        label = cue.get("label")
        if label is not None and (not isinstance(label, str) or not label.strip() or "\n" in label):
            raise ValueError("Label cần có nội dung trên một dòng.")
        hero = cue.get("hero", False)
        if type(hero) is not bool:
            raise ValueError("hero nhận true hoặc false.")
        style = cue.get("style", caption_style)
        if style not in CAPTION_STYLES:
            raise ValueError(f"Style caption cần là một trong {', '.join(CAPTION_STYLES)}.")
        if "finish" in cue:
            from caption_art import validate_finish
            validate_finish({**cue, "style": style})
        backplate = cue.get("backplate", False)
        if type(backplate) is not bool or (backplate and style != "editorial"):
            raise ValueError("backplate nhận true hoặc false; dùng nền tối với style editorial.")
        default_motion, default_duration = CAPTION_DEFAULT_MOTION.get(style, ("still", 0.20))
        motion = cue.get("motion", default_motion)
        if motion not in CAPTION_MOTIONS:
            raise ValueError(f"Motion caption cần là một trong {', '.join(CAPTION_MOTIONS)}.")
        motion_duration = number(cue.get("motion_duration", default_duration), "Thời gian motion caption", 0.04, 0.7)
        x = number(cue["x"], "Vị trí ngang caption", 0.03, 0.9) if "x" in cue else None
        texture = None
        if "texture" in cue:
            if style != "paper":
                raise ValueError("Texture caption dùng với style paper.")
            path = media_path(folder, cue["texture"])
            if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                raise ValueError("Texture caption nhận PNG hoặc JPEG.")
            texture = str(path)
        subline = cue.get("subline")
        if subline is not None and (
            style != "editorial" or not isinstance(subline, str) or not subline.strip() or "\n" in subline
        ):
            raise ValueError("subline cần một dòng chữ và dùng với style editorial.")
        pointer = caption_pointer(cue["pointer"], min(end, total) - start) if "pointer" in cue else None
        if pointer and math.ceil((min(end, total) - 1e-9) * FPS) <= math.ceil((start - 1e-9) * FPS):
            raise ValueError("Cue có pointer phải chứa ít nhất một khung hình.")
        checked.append({
            "start": start, "end": min(end, total), "text": text.strip(), "y": y, "highlight": highlight,
            "label": label.strip() if label else None, "hero": hero, "style": style, "texture": texture,
            "x": x, "motion": motion, "motion_duration": motion_duration, "subline": subline.strip() if subline else None,
            "pointer": pointer, "backplate": backplate, **({"finish": cue["finish"]} if "finish" in cue else {}),
        })
    return checked


def draw_captions(captions, scratch, channel, width, height, caption_style):
    captions_json = scratch / "captions.json"
    captions_json.write_text(json.dumps(captions, ensure_ascii=False), encoding="utf-8")
    cache = scratch / "swift-cache"
    run([get_tool("swift"), "-module-cache-path", cache,
         ROOT / "caption.swift", captions_json, scratch, channel, min(width, height), caption_style])
    if any(cue["pointer"] for cue in captions):
        run([get_tool("swift"), "-module-cache-path", cache,
             ROOT / "callout.swift", captions_json, scratch, width, height, FPS])


def caption_position(cue, width, height):
    x = "(W-w)/2"
    if cue["x"] is not None:
        x = f"min({round(cue['x'] * width)},W-w-{round(0.04 * width)})"
    elif cue["style"] in LEFT_CAPTIONS:
        x = str(round(width * 0.07))
    y = f"{round(height * cue['y'])}-h"
    progress = f"clip((t-{n(cue['start'])})/{n(cue['motion_duration'])},0,1)"
    easing = f"pow(1-{progress},3)"
    if cue["motion"] == "rise":
        y += f"+{round(height * 0.012)}*{easing}"
    elif cue["motion"] == "slide":
        x += f"-{round(width * 0.023)}*{easing}"
    elif cue["motion"] == "spring":
        y += f"+{round(height * 0.021)}*{easing}*cos(11*{progress})"
    return x, y


def frame_geometry(clip, width, height, label="probe"):
    fit = clip.get("fit", "crop")
    if fit not in ("crop", "contain", "blur"):
        raise ValueError("fit nhận crop, contain hoặc blur.")
    zoom = number(clip.get("zoom", 1), "zoom", 1, 2)
    if fit in ("contain", "blur") and zoom != 1:
        raise ValueError("zoom dùng với fit crop.")
    scaled_width = round(width * zoom / 2) * 2
    scaled_height = round(height * zoom / 2) * 2
    ratio = "increase" if fit == "crop" else "decrease"
    scale = f"scale={scaled_width}:{scaled_height}:force_original_aspect_ratio={ratio}:force_divisible_by=2:reset_sar=1"
    if fit == "crop":
        x = number(clip.get("anchor_x", 0.5), "anchor_x", 0, 1)
        y = number(clip.get("anchor_y", 0.5), "anchor_y", 0, 1)
        frame = f"crop={width}:{height}:(iw-ow)*{n(x)}:(ih-oh)*{n(y)}"
    elif fit == "blur":
        # Split after source privacy masks and tone mapping. Blur at proxy size
        # so filling a wide canvas doesn't require an oversized intermediate.
        w, h = max(2, width // 8 * 2), max(2, height // 8 * 2)
        fg, bg = f"[sharp{label}]", f"[soft{label}]"
        frame = (f"split{fg}{bg};{bg}scale={w}:{h}:force_original_aspect_ratio=increase:"
                 f"force_divisible_by=2:reset_sar=1,crop={w}:{h},gblur=sigma={n(min(w,h)*.064)}:steps=2,"
                 f"eq=brightness=-0.13:saturation=0.64,scale={width}:{height},setsar=1[pad{label}];"
                 f"[pad{label}]{fg}overlay=(W-w)/2:(H-h)/2:format=auto:shortest=1")
    else:
        frame = f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
    return scale, frame


def scaled_colors(scale, stream, grade):
    if grade:
        scale += ":flags=lanczos+accurate_rnd"
    hdr = stream.get("color_transfer") in HDR_TRANSFERS
    if hdr:
        colors = hdr_to_rec709(scale)
    else:
        colors = f"{scale}:out_color_matrix=bt709:out_range=tv" if grade else scale
    return colors, "yuv420p10le" if hdr or grade else "yuv420p"


def lut_filters(file):
    return ("scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp16le,"
            f"lut3d=file={file}:interp=tetrahedral,"
            "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd")


def measure_caption_background(cue, shot, source, folder, *, aspect="9:16"):
    from caption_contrast import sample_background
    scale, frame = frame_geometry(shot, *canvas_size(aspect, 6))
    stream = next(s for s in probe(source)["streams"] if s["codec_type"] == "video")
    lut = media_path(folder, shot["grade_lut"]) if "grade_lut" in shot else None
    colors, pix_fmt = scaled_colors(scale, stream, lut)
    filters = [colors, f"format={pix_fmt}", frame]
    # Stage a LUT under a filter-safe name, including when the original path contains punctuation.
    with (tempfile.TemporaryDirectory(dir="/tmp", prefix="caption-grade-") if lut else nullcontext()) as scratch:
        if lut:
            safe_path = Path(scratch) / "grade.cube"
            safe_path.symlink_to(lut)
            filters.append(lut_filters(safe_path))
        begin = shot["in"] + cue["start"]
        end = min(shot["out"], shot["in"] + cue["end"])
        bg = sample_background(get_tool("ffmpeg"), source, begin, end, filters=filters, fps=FPS)
    return lambda box: bg.evaluate(box, cue["style"])


def clip_filters(clip, i, seconds, stream, has_audio, preset, width, height, grade=None, scratch=None, audio_index=None):
    scale, frame = frame_geometry(clip, width, height, label=i)
    colors, pixel_format = scaled_colors(scale, stream, grade)
    hdr = stream.get("color_transfer") in HDR_TRANSFERS
    video = f"[{i}:v:0]" + blur_filters(clip.get("screen_blur", []), i, stream, seconds, bool(hdr or grade), scratch)
    video += f"setpts=PTS-STARTPTS,fps={FPS}:start_time=0,"
    if "screen_lens" in clip:
        from finishing import lens_filter
        if hdr or grade or clip.get("fit") != "contain":
            raise ValueError("Ô phóng màn hình cần nguồn SDR và fit contain.")
        video += lens_filter(clip["screen_lens"], width, height, scale, frame, i)
    else:
        video += f"{colors},format={pixel_format},{frame}"
    denoise = number(clip.get("chroma_denoise", 0), "chroma_denoise", 0, 3)
    if denoise:
        video += f",hqdn3d=0.3:{n(denoise)}:0.55:{n(denoise * 1.5)}"
    if grade:
        video += "," + lut_filters(grade.name)
    if "tone_shift" in clip:
        from finishing import tone_filter
        video += "," + tone_filter(clip["tone_shift"])
    if "stabilization" in clip:
        from stabilize import transform
        video += ",format=yuv420p," + transform(clip, width, height)
    if "visual_effect" in clip:
        from sound_design import visual_effect_filter

        video += visual_effect_filter(clip["visual_effect"], seconds, width / height)
    if "detail_insert" in clip:
        from detail_insert import insert_filter
        video += insert_filter(clip["detail_insert"], width, height, round(seconds * FPS), i)
    video += f",format=yuv420p,setsar=1,tpad=stop_mode=clone:stop_duration=0.10,trim=duration={n(seconds)}"
    fade_in = number(clip.get("fade_in", 0), "fade_in", 0, seconds)
    fade_out = number(clip.get("fade_out", 0), "fade_out", 0, seconds - fade_in)
    if fade_in:
        video += f",fade=t=in:d={n(fade_in)}"
    if fade_out:
        video += f",fade=t=out:st={n(seconds - fade_out)}:d={n(fade_out)}"
    source_gain = number(clip.get("source_db", preset["source"]), "source_db", -60, 16)
    if type(clip.get("mute_source", False)) is not bool:
        raise ValueError("mute_source cần true hoặc false.")
    if clip.get("protect_audio") and (clip.get("mute_source") or clip.get("source_mute_ranges")):
        raise ValueError("Không tắt tiếng ở đoạn được bảo vệ.")
    if clip.get("mute_source"):
        has_audio = False
    input_audio = i if audio_index is None else audio_index
    audio = f"[{input_audio}:a:0]{AUDIO_FORMAT},asetpts=PTS-STARTPTS,volume={n(source_gain)}dB,apad" if has_audio else (
        f"anullsrc=r={RATE}:cl=stereo"
    )
    audio += audio_fades(seconds, clip, "source_")
    if has_audio and clip.get("source_mute_ranges"):
        from sound_design import music_mute_filter
        audio += music_mute_filter(clip["source_mute_ranges"], seconds)
    return video, f"{audio},atrim=duration={n(seconds)}"


def dated_export_path(project_path, project, channel, preview):
    channel_name(channel)
    version = re.fullmatch(r"timeline-(v[0-9]{2,})", project_path.stem)
    if not version:
        raise ValueError("Để tự đặt tên file xuất, dùng timeline-v01.json hoặc truyền đường dẫn MP4.")

    episode = project.get("export_episode", project_path.parent.name)
    if not isinstance(episode, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", episode):
        raise ValueError("Tên tập chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")
    product = project.get("export_product")
    if product is not None and (not isinstance(product, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", product)):
        raise ValueError("Tên sản phẩm xuất chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")

    platform = delivery_platform(project)
    channel_dir = ROOT.parent / platform / channel
    raw_dirs = [(channel_dir / "raw").resolve()]
    if platform == "youtube":
        raw_dirs.append((ROOT.parent / "tiktok" / channel / "raw").resolve())
    shoots = set()
    for clip in project["clips"]:
        source = (project_path.parent / clip["file"]).resolve()
        for raw_dir in raw_dirs:
            if source.is_relative_to(raw_dir):
                parts = source.relative_to(raw_dir).parts
                if len(parts) >= 2:
                    shoots.add(parts[0])

    shoot = project.get("export_shoot")
    if shoot is None and len(shoots) == 1:
        shoot = next(iter(shoots))
    if (not isinstance(shoot, str) or not shoot or Path(shoot).name != shoot or shoot in (".", "..", "raw")
            or (platform != "local" and shoot not in shoots)):
        raise ValueError("Chọn export_shoot từ thư mục raw của tập hoặc truyền đường dẫn MP4.")

    suffix = "-preview" if preview else ""
    directory = channel_dir / "exports" / shoot
    name = f"{channel}-{episode}"
    if product is not None:
        directory /= product
        name = f"{channel}-{product}-{episode}"
    return directory / episode / f"{name}-{version[1]}{suffix}.mp4"


def store_versioned_json(path, data, label):
    store_versioned_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n", label)


def store_versioned_text(path, serialized, label):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".assemble-", dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_text(serialized, encoding="utf-8")
        try:
            os.link(staged, path)
        except FileExistsError:
            if path.read_text(encoding="utf-8") != serialized:
                raise ValueError(f"{label} {path} đã có nội dung khác. Tăng số phiên bản để lưu bản mới.") from None


def store_timeline(timeline, project):
    if not re.fullmatch(r"timeline-v[0-9]{2,}\.json", timeline.name) or "raw" in timeline.parent.parts:
        raise ValueError("Lưu timeline theo tên timeline-v01.json trong thư mục edits của tập.")
    store_versioned_json(timeline, project, "Timeline")


def direct_episode(brief_path, timeline, *, preview=False, full=False, desk=None, aspects=None, finish=False):
    from functools import lru_cache

    from caption_art import measure_captions
    from cut import compile_edit
    from director import build_direction
    from sound_design import measure_audio

    version = re.fullmatch(r"timeline-(v[0-9]{2,})\.json", timeline.name)
    if not version or "raw" in timeline.parent.parts or "raw" in brief_path.parent.parts:
        raise ValueError("Direct cần brief và timeline-v01.json ngoài thư mục raw.")
    if desk and not (preview or full):
        raise ValueError("Dùng direct --desk với --preview hoặc --render để duyệt trên MP4.")
    if desk:
        desk = desk.resolve()
        if desk.suffix.lower() != ".html" or "raw" in desk.parts:
            raise ValueError("Lưu bàn duyệt vào tệp .html ngoài raw.")
    if aspects and len(set(aspects)) != len(aspects):
        raise ValueError("Mỗi tỷ lệ trong --aspects chỉ dùng một lần.")
    compare = desk and aspects and len(aspects) > 1
    if compare and desk.exists():
        raise ValueError("Trang so sánh đã tồn tại. Chọn tên tệp mới.")
    # Per-job only. Layout and background contrast depend on the target canvas,
    # but source levels and the reference glyph sizes are shared across versions.
    @lru_cache(maxsize=6)
    def reference_sizes(payload, channel):
        return measure_captions(json.loads(payload), channel, folder=brief_path.parent, swift=get_tool("swift"))

    def measure(cues, channel):
        return reference_sizes(json.dumps(cues, sort_keys=True), channel)

    levels_once = lru_cache(maxsize=256)(measure_audio)
    probe_once = lru_cache(maxsize=256)(probe)
    plans, locked = [], None
    # Plan every canvas before writing anything. A failed reframe must never
    # silently replace a shot in the other deliveries.
    for aspect in aspects or [None]:
        target, page = timeline, desk
        if aspect:
            key = aspect.replace(":", "x")
            target = timeline.parent / key / timeline.name
            if desk:
                page = desk.with_stem(f"{desk.stem}-{key}")
        cut_path = target.with_name(f"cut-{version[1]}.json")
        report = target.with_name(f"direction-{version[1]}.json")
        cut, intake_path, requirements, trace = build_direction(
            brief_path, cut_path, ffmpeg=get_tool("ffmpeg"), probe=probe_once, fps=FPS, measure_captions=measure,
            frame_geometry=frame_geometry, measure_background=measure_caption_background,
            variant=aspect, locked=locked, audio_measure=levels_once,
        )
        if aspect and locked is None:
            locked = {s["scene"]: s["ranked_candidates"][0]["take"]["candidate"]["candidate_index"]
                      for s in trace["shots"]}
        project = compile_edit(intake_path, cut, cut_path, target, fps=FPS, **requirements)
        if finish:
            from finishing import prepare
            prepare(project, target, trace, get_tool("ffmpeg"))
        if cues := trace.get("transcript", {}).get("cues"):
            srt = target.with_name(f"subtitles-{version[1]}.srt")
            if srt.exists() and srt.read_text(encoding="utf-8") != serialize(cues):
                raise ValueError(f"{srt} đã có nội dung khác. Tăng số phiên bản.")
        if aspects:
            identity = [(clip["file"], clip["in"], clip["out"]) for clip in project["clips"]]
            if plans and identity != reference:
                raise ValueError("Bản đổi tỷ lệ đã thay đổi đoạn nguồn.")
            reference = identity
            for path, data in ((target, project), (cut_path, cut), (report, trace)):
                if path.exists() and path.read_text(encoding="utf-8") != json.dumps(data, indent=2, ensure_ascii=False) + "\n":
                    raise ValueError(f"{path} đã có nội dung khác. Tăng số phiên bản.")
            if preview or full:
                output = dated_export_path(target, project, project["channel"], preview)
                if output.exists() or (page and page.exists()):
                    raise ValueError(f"Bản xuất hoặc bàn duyệt {aspect} đã tồn tại. Tăng số phiên bản.")
        plans.append((target, cut_path, report, cut, project, trace, page))

    editions = []
    for plan in plans:
        output = finish_direction(*plan, preview=preview, full=full)
        if compare:
            editions.append((plan[0], output, plan[-1]))
    if compare:
        from review_desk import write_comparison
        print(write_comparison(desk, editions))


def finish_direction(timeline, cut_path, report, cut, project, trace, desk, *, preview, full):
    store_versioned_json(cut_path, cut, "Cut")
    store_timeline(timeline, project)
    store_versioned_json(report, trace, "Báo cáo dựng")
    print(f"{trace['duration']:.2f} giây · {len(cut['shots'])} cảnh · {len(cut['captions'])} cue chữ")
    if transcript := trace.get("transcript"):
        if transcript["cues"]:
            path = timeline.with_name(timeline.stem.replace("timeline-", "subtitles-") + ".srt")
            store_versioned_text(path, serialize(transcript["cues"]), "Phụ đề")
            print(path)
        for item in transcript["omitted"]:
            print(f"Bỏ câu SRT {item['line']} · {item['source']} · kiểm tra điểm cắt {item['shot']}")
    if "sequence" in trace:
        plan = trace["sequence"]
        print(f"{plan['frames']} frame · trùng raw ngoài chủ ý {plan['unrequested_reuse_seconds']:.3f}s")
        if plan.get("offline_sources"):
            print("Đã bỏ qua nguồn không có trên máy · " + ", ".join(plan["offline_sources"]))
        for shot in trace["shots"]:
            choice = shot["ranked_candidates"][0]
            if choice["selection"]["local_rank"] > 1:
                take = choice["take"]["candidate"]
                print(f"{shot['scene']} · chọn theo toàn tập · {take['source']} {take['in']:.3f}–{take['out']:.3f}s")
    for track in trace.get("pointer_tracking", []):
        print(f"{track['shot']} · đường chỉ hiện {track['visible_fraction']:.0%} thời lượng nhãn")
    if "delivery" in trace:
        delivery = trace["delivery"]
        print(f"{delivery['profile']} · {delivery['aspect']} · {timeline}")
    print(report)
    if preview or full:
        output = render(timeline, preview=preview)
        if desk or "finishing" in project:
            from review_desk import write_desk
            from screening import screen_export
            result = screen_export(timeline, output, ffmpeg=get_tool("ffmpeg"), ffprobe=get_tool("ffprobe"))
            if "finishing" in project:
                kind = "preview" if preview else "full"
                checked = timeline.with_name(timeline.name.replace("timeline-", f"screen-{kind}-"))
                store_versioned_json(checked, result, "Kiểm tra hậu kỳ")
                print(f'{len(result["findings"])} lỗi · {len(result["human_review"])} mốc cần duyệt · {checked}')
            if desk:
                print(write_desk(desk, result, get_tool("ffmpeg")))
        return output


def prepare_series(manifest_path, *, preview=False):
    from cut import compile_cut, read_object, series_requirements

    series = read_object(manifest_path)
    folder = manifest_path.resolve().parent
    intake_path = media_path(folder, series["intake"])
    requirements = series_requirements(folder, series)
    product = series["product"]
    if not isinstance(product, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", product):
        raise ValueError("Đặt product bằng chữ thường không dấu, số và dấu gạch ngang.")
    episodes = series.get("episodes")
    if not isinstance(episodes, list) or not episodes:
        raise ValueError("Series cần có danh sách episodes.")
    prepared = []
    used_slugs, used_timelines = set(), set()
    for episode in episodes:
        if not isinstance(episode, dict):
            raise ValueError("Mỗi mục episodes cần là một đối tượng JSON.")
        slug = episode.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError("Đặt slug của video bằng chữ thường không dấu, số và dấu gạch ngang.")
        cut_path = media_path(folder, episode["cut"])
        version = re.fullmatch(r"cut-(v[0-9]{2,})\.json", cut_path.name)
        if not version or not cut_path.is_relative_to(folder):
            raise ValueError("Mỗi cut của series cần tên cut-v01.json và nằm trong thư mục sản phẩm.")
        timeline = cut_path.with_name(f"timeline-{version[1]}.json")
        if slug in used_slugs or timeline in used_timelines:
            raise ValueError("Mỗi video trong series cần slug và file cut riêng.")
        project = compile_cut(intake_path, cut_path, timeline, fps=FPS, **requirements)
        project.update(export_product=product, export_episode=slug)
        output = dated_export_path(timeline, project, project["channel"], preview)
        prepared.append((timeline, project, output))
        used_slugs.add(slug)
        used_timelines.add(timeline)
    return prepared


def render_series(manifest_path, *, preview=False):
    prepared = prepare_series(manifest_path, preview=preview)
    if prepared and prepared[0][1]["channel"] == "tri-lowtech":
        from cut import read_object
        from story_review import review_series, still_sources
        stills = still_sources(manifest_path, read_object(manifest_path))
        report = review_series(((path, project, stills) for path, project, _ in prepared), FPS)
        for row in report["episodes"]:
            if row["notes"]:
                print(f"Rà {row['episode']} · " + " ".join(row["notes"]))
    for timeline, project, output in prepared:
        store_timeline(timeline, project)
        print(f"{project['export_episode']} → {output}", flush=True)
    if preview:
        def preview_episode(item):
            timeline, project, output = item
            if output.is_file():
                frames = sum(round((clip["out"] - clip["in"]) * FPS) for clip in project["clips"])
                check_export(output, preview=True, aspect=delivery_aspect(project), expected_frames=frames)
                print(f"Dùng lại {output}")
            else:
                render(timeline, preview=True)

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(preview_episode, prepared))


def render(project_path, output=None, *, preview=False, plan_only=False, interval=None, mix_project=None):
    from library import audit, bind_assets, warnings

    project_path = project_path.resolve()
    folder = project_path.parent
    mix_only = mix_project is not None
    project = mix_project if mix_only else json.loads(project_path.read_text(encoding="utf-8-sig"))
    if "finishing" in project:
        from finishing import validate_mix
        validate_mix(project)
    bind_assets(project, folder)
    if not mix_only and delivery_platform(project) == "tiktok":
        for warning in warnings(audit(project, folder)):
            print(f"Rà quyền trước khi đăng · {warning}", file=sys.stderr)
    if "research" in project:
        media_path(folder, project["research"])
    channel = channel_name(project["channel"])
    preset = PRESETS.get(channel, DEFAULT_MIX)
    caption_y = number(project.get("caption_y", 0.8), "caption_y", 0.2, 0.9)
    caption_style = project.get("caption_style", "pill")
    if caption_style not in CAPTION_STYLES:
        raise ValueError(f"caption_style cần là một trong {', '.join(CAPTION_STYLES)}.")
    master_gain = number(project.get("master_db", 0), "master_db", -12, 12)
    clips = project["clips"]
    if not clips:
        raise ValueError("Timeline cần ít nhất một clip.")
    transitions = [validate_transition(clip["incoming_transition"], i, FPS) if "incoming_transition" in clip else None
                   for i, clip in enumerate(clips)]
    if interval is not None:
        first_frame, last_frame = map(timecode_frames, interval)
        if first_frame >= last_frame:
            raise ValueError("Đoạn preview cần dài ít nhất một khung hình theo thứ tự từ đầu đến cuối.")
        preview = True
    aspect = delivery_aspect(project)
    width, height = export_size(preview, aspect)
    if output is None:
        output = dated_export_path(project_path, project, channel, preview)
        if interval is not None:
            output = output.with_stem(f"{output.stem}-{first_frame / FPS:.3f}s-{last_frame / FPS:.3f}s")
    output = output.resolve()
    if output.suffix.lower() != (".wav" if mix_only else ".mp4") or "raw" in output.parent.parts:
        raise ValueError("Chọn đường dẫn MP4 mới nằm ngoài thư mục raw.")
    if not plan_only and output.exists():
        raise ValueError("Bản xuất đã có. Tăng số phiên bản hoặc chọn đường dẫn MP4 mới.")
    if not plan_only:
        output.parent.mkdir(parents=True, exist_ok=True)

    workspace = nullcontext() if plan_only else tempfile.TemporaryDirectory(prefix=".edit-", dir=output.parent)
    with workspace as temporary:
        scratch = Path(temporary) if temporary is not None else Path()
        inputs, filters = [], []
        probed = {}
        checked_audio = {}
        cut_points = []
        total_frames = 0
        next_input = 0
        video_labels, audio_labels = [], []
        picture_origin = 0
        for i, clip in enumerate(clips):
            source = media_path(folder, clip["file"])
            if source not in probed:
                probed[source] = probe(source)
            info = probed[source]
            stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
            if stream is None:
                raise ValueError(f"Tệp không có video {source}")
            duration = video_duration(info, stream, source)
            start = number(clip.get("in", 0), "in", 0, duration)
            stop = number(clip.get("out", duration), "out", start, duration)
            frames = round((stop - start) * FPS)
            if frames < 1:
                raise ValueError(f"Đoạn cắt quá ngắn trong {source.name}.")
            if "stabilization" in clip:
                from stabilize import validate
                validate(clip, source, aspect, FPS, frames)
            transition = transitions[i]
            if transition and transition["frames"] > frames:
                raise ValueError(f"Chuyển cảnh dài hơn đoạn {source.name}.")
            clip_start = total_frames
            total_frames += frames
            # Keep audio from preceding shots so the mix reaches the cut with its original timing and history.
            use_audio = interval is None or clip_start < last_frame
            use_picture = not mix_only and use_audio and (interval is None or total_frames > first_frame)
            blend_in = transition and use_picture and (interval is None or first_frame < clip_start + transition["frames"])
            following = transitions[i+1] if i+1 < len(clips) else None
            keep_tail = not mix_only and following and (interval is None or total_frames < last_frame and
                                       first_frame < total_frames + following["frames"])
            decode_picture = use_picture or keep_tail
            if use_picture and not video_labels:
                picture_origin = clip_start
            if plan_only:
                cut_points.append((clip_start, total_frames, source, start, stop))
            seconds = frames / FPS
            has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
            grade = None
            if "grade_lut" in clip:
                lut = media_path(folder, clip["grade_lut"])
                if lut.suffix.lower() != ".cube":
                    raise ValueError("grade_lut nhận tệp .cube.")
                grade = scratch / f"grade-{i}.cube"
                if decode_picture and not plan_only:
                    shutil.copyfile(lut, grade)
            audio_index = None
            if use_audio and has_audio and not clip.get("mute_source") and not plan_only and clip.get("wind_filter"):
                from wind import clean
                processed, _ = clean(source, start, seconds, get_tool("ffmpeg"), scratch)
                audio_index = next_input
                inputs.extend(["-i", processed])
                next_input += 1
            picture, audio = clip_filters(
                clip, next_input, seconds, stream, has_audio, preset, width, height, grade,
                audio_index=audio_index,
                scratch=scratch if decode_picture and not plan_only else None,
            )
            if decode_picture:
                label = f"[v{i}]"
                filters.append(picture + label)
                if keep_tail:
                    tail = label
                    if use_picture:
                        tail = f"[tail{i}]"
                        filters.append(f"{label}split[live{i}]{tail}")
                        label = f"[live{i}]"
                    filters.append(f"{tail}trim=start_frame={frames-1}:end_frame={frames},setpts=PTS-STARTPTS[hold{i}]")
                if use_picture:
                    if blend_in:
                        filters.append(blend_join(transition, label, f"[hold{i-1}]", f"[join{i}]"))
                        label = f"[join{i}]"
                    video_labels.append(label)
            if use_audio:
                label = f"[a{i}]"
                filters.append(audio + label)
                audio_labels.append(label)
            if decode_picture or (use_audio and has_audio):
                inputs.extend(["-ss", n(start), "-t", n(stop - start + 1 / FPS), "-threads", "2"])
                if not decode_picture:
                    inputs.append("-vn")
                inputs.extend(["-i", source])
                next_input += 1

        validate_minimum_duration(project.get("min_duration"), total_frames, fps=FPS, label=project_path.name)
        validate_maximum_duration(project.get("max_duration"), total_frames, fps=FPS, label=project_path.name)
        total = total_frames / FPS
        delivery_frames = total_frames
        if mix_only:
            filters.append(f"{''.join(audio_labels)}concat=n={len(audio_labels)}:v=0:a=1[source]")
        elif interval is None:
            sequence = "".join(video + audio for video, audio in zip(video_labels, audio_labels))
            filters.append(f"{sequence}concat=n={len(clips)}:v=1:a=1[picture][source]")
        else:
            if last_frame > total_frames:
                raise ValueError(f"Mốc cuối preview vượt quá timeline {total:.3f} giây.")
            delivery_frames = last_frame - first_frame
            filters.extend((
                f"{''.join(video_labels)}concat=n={len(video_labels)}:v=1:a=0,settb=1/{FPS},setpts=N+{picture_origin}[picture]",
                f"{''.join(audio_labels)}concat=n={len(audio_labels)}:v=0:a=1[source]",
            ))

        def track(entry, kind, label, until=total):
            nonlocal next_input
            at = number(entry.get("at", 0), f"Mốc {kind}", 0, total)
            if at >= total:
                raise ValueError(f"Mốc của {kind} phải nằm trong timeline.")
            gain = number(entry.get("db", preset[kind]), f"Âm lượng {kind}", -60, 12)
            if kind == "sfx" and "id" in entry:
                path = scratch / f"{label}.wav"
                name = entry["id"]
                if name not in EFFECT_LENGTHS:
                    raise ValueError(f"Hiệu ứng {name!r} chưa có. Chọn {', '.join(EFFECT_LENGTHS)}.")
                source_duration = EFFECT_LENGTHS[name]
                if not plan_only:
                    effect(name, path)
            else:
                path = media_path(folder, entry["file"])
                if path not in checked_audio:
                    checked_audio[path] = check_audio(path)
                source_duration = checked_audio[path]
            if kind == "music":
                inputs.extend(["-stream_loop", "-1"])
            inputs.extend(["-i", path])
            chain = f"[{next_input}:a:0]{AUDIO_FORMAT}"
            start, stop = 0, source_duration
            if "in" in entry or "out" in entry:
                start = number(entry.get("in", 0), f"in của {kind}")
                trim = f"atrim=start={n(start)}"
                if "out" in entry:
                    stop = number(entry["out"], f"out của {kind}", start + 0.001)
                    trim += f":end={n(stop)}"
                chain += f",{trim}"
            if entry.get("wind_filter") and kind == "voice" and label.startswith("field") and not plan_only:
                from wind import clean
                inputs[-1], _ = clean(path, start, stop-start, get_tool("ffmpeg"), scratch)
                chain = f"[{next_input}:a:0]{AUDIO_FORMAT}"
            chain += ",asetpts=PTS-STARTPTS"
            if kind == "music":
                span = until - at
                chain += f",atrim=duration={n(span)},{music_gain(gain, entry.get('gain_points'), span)}"
                if "mute_ranges" in entry:
                    from sound_design import music_mute_filter

                    chain += music_mute_filter(entry["mute_ranges"], span)
                fade_in = min(0.45, span / 2)
                fade_out = number(entry.get("fade_out", fade_in), "Thời lượng nhạc tắt dần", 0, span)
                chain += f",afade=t=in:d={n(fade_in)}"
                if fade_out:
                    chain += f",afade=t=out:st={n(span-fade_out)}:d={n(fade_out)}"
            else:
                if "highpass" in entry:
                    low = number(entry["highpass"], "Tần số highpass", 20, RATE / 2 - 1)
                    chain += f",highpass=f={n(low)}"
                else:
                    low = 0
                if "lowpass" in entry:
                    high = number(entry["lowpass"], "Tần số lowpass", max(20, low + 1), RATE / 2 - 1)
                    chain += f",lowpass=f={n(high)}"
                if "fade_in" in entry or "fade_out" in entry:
                    duration = min(stop, source_duration) - start
                    if duration <= 0:
                        raise ValueError(f"Đoạn cần fade của {kind} nằm ngoài phần tiếng của {path.name}.")
                    chain += audio_fades(min(duration, total - at), entry)
                chain += f",volume={n(gain)}dB"
            # A trimmed input can carry a timestamp gap after adelay. Fill it with
            # samples so amix aligns this cue by its intended timeline position.
            chain += f",adelay={round(at * RATE)}S:all=1,aresample=async=1:first_pts=0"
            filters.append(f"{chain},apad,atrim=duration={n(total)}[{label}]")
            next_input += 1
            return label

        def mix(labels, output_label):
            if len(labels) == 1:
                filters.append(f"[{labels[0]}]anull[{output_label}]")
                return
            sources = "".join(f"[{label}]" for label in labels)
            filters.append(f"{sources}amix=inputs={len(labels)}:normalize=0:duration=first[{output_label}]")

        final_tracks = ["source"]
        voices = [track(entry, "voice", f"vo{i}") for i, entry in enumerate(project.get("voiceover", []))]
        for i, entry in enumerate(project.get("field_audio", [])):
            if entry.get("role") not in ("ambience", "speech") or entry.get("reviewed") is not True:
                raise ValueError("Rà role và reviewed của field_audio.")
            first = number(entry["in"], "field_audio.in")
            end = number(entry["out"], "field_audio.out", first+.001)
            if end-first+number(entry["at"], "field_audio.at") > total+.00001:
                raise ValueError("Đuôi tiếng camera vượt quá bản dựng.")
            layer = track(entry, "voice", f"field{i}")
            if end > checked_audio[media_path(folder, entry["file"])]+.04:
                raise ValueError("Đuôi tiếng camera vượt quá tệp gốc.")
            (voices if entry["role"] == "speech" else final_tracks).append(layer)
        music = project.get("music")
        if voices:
            mix(voices, "voice")
            if music:
                filters.append("[voice]asplit[vo_mix][vo_sidechain]")
                final_tracks.append("vo_mix")
            else:
                final_tracks.append("voice")
        if music:
            mix([track(bed, "music", f"bed{i}", end)
                 for i, (bed, _, end) in enumerate(music_windows(project, total))], "music")
            if voices:
                filters.append("[music][vo_sidechain]sidechaincompress=threshold=0.04:ratio=6:attack=18:release=220[bed]")
                final_tracks.append("bed")
            else:
                final_tracks.append("music")
        final_tracks.extend(track(entry, "sfx", f"sfx{i}") for i, entry in enumerate(project.get("sfx", [])))
        mix(final_tracks, "premix")
        # Leave room for peaks to rise after AAC encoding and reconstruction.
        sound = f"[premix]volume={n(master_gain)}dB,alimiter=limit=0.72:level=0:latency=1"
        if "finishing" in project:
            gain = number(project["finishing"]["gain_db"], "Gain cuối", -12, 6)
            sound += f",volume={n(gain)}dB"
        if interval is not None:
            sound += (f",atrim=start_sample={first_frame * RATE // FPS}:end_sample={last_frame * RATE // FPS},"
                      "asetpts=PTS-STARTPTS")
        filters.append(f"{sound}[sound]")
        if mix_only:
            graph = scratch / "audio.txt"
            graph.write_text(";\n".join(filters), encoding="utf-8")
            run([get_tool("ffmpeg"), "-nostdin", "-v", "error", "-filter_complex_threads", "2",
                 *inputs, "-/filter_complex", graph, "-map", "[sound]", "-c:a", "pcm_f32le",
                 "-ar", RATE, "-t", n(total), output], cwd=scratch)
            return output

        picture = "picture"
        captions = caption_cues(project, total, folder, caption_y, caption_style)
        if interval is not None:
            captions = [cue for cue in captions if cue["end"] > first_frame / FPS and cue["start"] < last_frame / FPS]
        for cue in captions:
            if cue["pointer"]:
                start_frame = math.ceil((cue["start"] - 1e-9) * FPS)
                end_frame = math.ceil((cue["end"] - 1e-9) * FPS)
                cue["first_frame"] = max(start_frame, first_frame) if interval is not None else start_frame
                cue["last_frame"] = min(end_frame, last_frame) if interval is not None else end_frame
        captions = [cue for cue in captions if not cue["pointer"] or cue["first_frame"] < cue["last_frame"]]
        if captions and not plan_only:
            draw_captions(captions, scratch, channel, width, height, caption_style)
        for i, cue in enumerate(captions):
            art = f"{next_input}:v:0"
            length = cue["end"] - cue["start"]
            if cue["pointer"]:
                inputs.extend(["-framerate", str(FPS), "-i", scratch / f"callout-{i}-%05d.png"])
                filters.append(f"[{art}]settb=1/{FPS},setpts=N+{cue['first_frame']}[captionart{i}]")
                art = f"captionart{i}"
            elif cue["motion"] == "fade" and length >= 3 / FPS:
                fade = min(cue["motion_duration"], length / 2)
                inputs.extend(["-loop", "1", "-framerate", str(FPS), "-t", n(length + 1 / FPS)])
                filters.append(
                    f"[{art}]format=rgba,fade=t=in:d={n(fade)}:alpha=1,"
                    f"fade=t=out:st={n(length - fade)}:d={n(fade)}:alpha=1,"
                    f"settb=AVTB,setpts=PTS+{n(cue['start'])}/TB[captionart{i}]"
                )
                art = f"captionart{i}"
            if not cue["pointer"]:
                inputs.extend(["-i", scratch / f"caption-{i}.png"])
            current = f"captioned{i}"
            times = f"gte(t,{n(cue['start'])})*lt(t,{n(cue['end'])})"
            x, y = ("0", "0") if cue["pointer"] else caption_position(cue, width, height)
            filters.append(
                f"[{picture}][{art}]overlay='{x}':'{y}'"
                f":enable='{times}'[{current}]"
            )
            next_input += 1
            picture = current

        for i, graphic in enumerate(project.get("graphics", [])):
            start = number(graphic["start"], "Mốc bắt đầu đồ họa", 0, total)
            end = number(graphic["end"], "Mốc kết thúc đồ họa", start + 1 / FPS, total + 0.001)
            png = media_path(folder, graphic["file"])
            if interval is not None and (end <= first_frame / FPS or start >= last_frame / FPS):
                continue
            inputs.extend(["-i", png])
            current = f"graphics{i}"
            scale, position = f"{width}:{height}", "0:0"
            if "width" in graphic:
                side = round(number(graphic["width"], "Chiều rộng element", .01, 1) * min(width, height))
                scale = f"{side}:{side}:force_original_aspect_ratio=decrease"
                x = number(graphic.get("x", .5), "Vị trí x của element", 0, 1)
                y = number(graphic.get("y", .5), "Vị trí y của element", 0, 1)
                motion = graphic.get("motion", "still")
                if motion not in ("still", "slide", "rise"):
                    raise ValueError("motion của element nhận still, slide hoặc rise.")
                ease = f"pow(1-clip((t-{n(start)})/{n(min(.22, (end-start)/2))},0,1),3)"
                left, top = f"(W-w)*{n(x)}", f"(H-h)*{n(y)}"
                if motion == "slide":
                    left += f"-w*{ease}"
                if motion == "rise":
                    top += f"+h*{ease}"
                position = f"'{left}':'{top}'"
            opacity = number(graphic.get("opacity", 1), "Độ hiện của element", 0, 1)
            # Kenney particle sprites contain an opaque black matte. Recover
            # straight RGB and alpha before overlay so dark pixels disappear.
            matte = ""
            if png.parent == ROOT / "assets/library/graphic" and png.name.startswith("particle-"):
                peak = "max(r(X,Y),max(g(X,Y),b(X,Y)))"
                colors = ":".join(f"{c}='255*{c}(X,Y)/max(1,{peak})'" for c in "rgb")
                matte = f"format=gbrap,geq={colors}:a='{peak}',"
            alpha = f",colorchannelmixer=aa={n(opacity)}" if opacity != 1 else ""
            filters.extend((
                f"[{next_input}:v:0]scale={scale},{matte}format=rgba{alpha}[graphic{i}]",
                f"[{picture}][graphic{i}]overlay={position}:enable='gte(t,{n(start)})*lt(t,{n(end)})'[{current}]",
            ))
            next_input += 1
            picture = current

        if plan_only:
            status = "đã có bản xuất" if output.is_file() else "đường dẫn dự kiến"
            print(f"{channel} · {len(clips)} cảnh · {total:.2f} giây · {width} × {height} · {status}")
            if interval is not None:
                print(f"Đoạn preview {first_frame / FPS:.3f}–{last_frame / FPS:.3f} giây")
            print(output)
            print("Timeline (giây)  | In–out nguồn (giây) | Tệp nguồn")
            for first, last, source, start, stop in cut_points:
                if source.is_relative_to(ROOT.parent):
                    source = source.relative_to(ROOT.parent)
                print(f"{first / FPS:7.3f}–{last / FPS:<7.3f} | {start:7.3f}–{stop:<7.3f}     | {source}")
            return

        delivery = f"[{picture}]"
        if interval is not None:
            delivery += (f"trim=start_frame={first_frame - picture_origin}:end_frame={last_frame - picture_origin},"
                         "setpts=PTS-STARTPTS,")
        filters.append(f"{delivery}setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[delivery]")
        graph = scratch / "graph.txt"
        graph.write_text(";\n".join(filters), encoding="utf-8")
        target = scratch / "result.mp4"
        ffmpeg = get_tool("ffmpeg")
        executable = Path(shutil.which(ffmpeg) or ffmpeg).absolute()
        run([
            executable, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-filter_complex_threads", "2", *inputs, "-/filter_complex", graph,
            "-map", "[delivery]", "-map", "[sound]", "-map_metadata", "-1", "-map_chapters", "-1",
            "-c:v", "libx264", "-preset", "veryfast" if preview else "fast",
            "-crf", "22" if preview else "18", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", RATE, "-t", n(delivery_frames / FPS),
            "-movflags", "+faststart+write_colr", target,
        ], cwd=scratch)
        check_export(target, preview=preview, aspect=aspect, expected_frames=delivery_frames)
        os.link(target, output)
    print(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    library = commands.add_parser("library", help="Tra tài nguyên theo ID, tag, loại hoặc tác giả")
    library.add_argument("query", nargs="?", default="")
    library.add_argument("--kind", choices=("music", "sfx", "ambience", "graphic", "texture", "template"))
    library.add_argument("--check", action="store_true", help="So SHA-256 và giải mã lại kho")
    library.add_argument("--refresh", action="store_true", help="Tạo lại trang nghe thử từ danh mục")
    rights = commands.add_parser("rights", help="Đối chiếu nguồn của các lớp âm thanh trước khi đăng")
    rights.add_argument("timeline", type=Path)
    rights.add_argument("--strict", action="store_true", help="Báo lỗi khi nhạc hoặc SFX cần xác minh")
    rights.add_argument("--report", type=Path)
    rights.add_argument("--clean-to", type=Path, help="Tạo timeline mới không có lớp music")
    profiles = commands.add_parser("profiles", help="Liệt kê cấu hình dựng, khung xem và khung xuất")
    profiles.add_argument("--json", action="store_true", help="Xuất cấu hình máy đọc được")
    finish = commands.add_parser("finish", help="Cân âm toàn tập và rà sáng, ô cận theo kênh")
    finish.add_argument("source", type=Path)
    finish.add_argument("output", type=Path)
    finish.add_argument("--preview", action="store_true")
    finish.add_argument("--video", type=Path, help="Chọn MP4 cho nguồn cũ chưa chia thư mục ngày quay")
    finish.add_argument("--direction", type=Path, help="Báo cáo dựng gốc khi chỉ thay tiếng hoặc lời đọc")
    finish.add_argument("--desk", type=Path)
    room = commands.add_parser("review-room", help="Gộp bàn duyệt, so hai phiên bản tại cùng thời điểm")
    room.add_argument("manifest", type=Path)
    room.add_argument("output", type=Path)
    commands.add_parser("doctor", help="Kiểm tra FFmpeg, ffprobe và Swift")
    prepare = commands.add_parser("intake", help="Lập danh sách clip và bảng hình mẫu từ một buổi quay")
    prepare.add_argument("channel", help="Tên kênh hoặc dự án, ví dụ phim-ngan")
    prepare.add_argument("shoot", help="Tên thư mục buổi quay trong raw")
    prepare.add_argument("episode", help="Tên thư mục tập trong edits")
    prepare.add_argument("--brief", required=True, help="Một câu mô tả tập cần dựng")
    prepare.add_argument("--platform", choices=PLATFORMS, default="tiktok")
    prepare.add_argument("--source-dir", type=Path, help="Thư mục clip tham chiếu cho dự án local")
    prepare.add_argument("--include-shared", action="store_true",
                         help="Thêm clip TikTok cùng kênh và tên thư mục buổi quay vào intake YouTube")
    scouting = commands.add_parser("scout", help="Tìm các đoạn đáng xem theo chuyển động và biến động tiếng gốc")
    scouting.add_argument("intake", type=Path)
    scouting.add_argument("--source", action="append", help="Tên clip trong intake, có thể truyền nhiều lần")
    scouting.add_argument("--budget", type=int, default=24, help="Số cửa sổ tối đa trên mỗi clip dài")
    scouting.add_argument("--range", nargs=2, metavar=("START", "END"), help="Dò sâu theo timecode của một clip gốc")
    finding = commands.add_parser("find", help="Tìm cảnh bằng mô tả và từ khóa đã ghi từ footage")
    finding.add_argument("intake", type=Path)
    finding.add_argument("notes", type=Path)
    finding.add_argument("query", help="Hành động, chủ thể hoặc kết quả cần tìm")
    finding.add_argument("--limit", type=int, default=5)
    commands.add_parser("test", help="Chạy bộ kiểm thử engine với cùng FFmpeg dùng khi dựng")
    assemble = commands.add_parser("assemble", help="Ghép shot, chữ và tiếng thành một timeline có phiên bản")
    assemble.add_argument("intake", type=Path)
    assemble.add_argument("edit", type=Path)
    assemble.add_argument("timeline", type=Path)
    assemble.add_argument("--preview", action="store_true", help="Dựng bản xem sau khi ghép timeline")
    direct = commands.add_parser("direct", help="Chọn cảnh theo brief, lên mix, bố trí chữ và ghép timeline")
    direct.add_argument("brief", type=Path)
    direct.add_argument("timeline", type=Path)
    direct.add_argument("--finish", action="store_true", help="Cân sáng và đo bản phối trước và sau khi xuất")
    direct.add_argument("--aspects", nargs="+", choices=ASPECTS,
                        help="Giữ cùng cảnh, bố trí lại từng khung theo thứ tự chỉ định")
    direct.add_argument("--desk", type=Path, help="Tạo bàn duyệt HTML sau --preview hoặc --render")
    direct_output = direct.add_mutually_exclusive_group()
    direct_output.add_argument("--preview", action="store_true", help="Xuất bản xem theo aspect")
    direct_output.add_argument("--render", action="store_true", help="Xuất MP4 đủ độ phân giải")
    studio = commands.add_parser("studio", help="Lập series từ raw, so hai hook, dựng tập và đọc lại MP4")
    studio.add_argument("intake", type=Path)
    studio.add_argument("question", help="Câu hỏi của người xem")
    studio.add_argument("--deck", type=Path, help="Story card của sản phẩm, mặc định studio-deck.json cạnh thư mục intake")
    studio.add_argument("--version", default="v01")
    studio.add_argument("--finish", action="store_true", help="Hậu kỳ tập đã chọn hook trong chế độ full")
    studio.add_argument("--mode", choices=("plan", "copy", "hooks", "full", "review"), default="full")
    studio.add_argument("--hook", choices=("auto", "a", "b"), default="auto", help="Bản mở dùng khi dựng toàn tập")
    studio.add_argument("--desk", type=Path, help="Tạo bàn duyệt HTML ở chế độ full hoặc review")
    board = commands.add_parser("rushes-board", help="Xem đầu, đỉnh chuyển động và cuối các đoạn raw được máy đề xuất")
    board.add_argument("intake", type=Path)
    board.add_argument("output", type=Path)
    board.add_argument("--source")
    board.add_argument("--id", action="append", dest="ids")
    screen = commands.add_parser("screen", help="Duyệt lại MP4 đã xuất và sửa cục bộ khi có bằng chứng")
    screen.add_argument("timeline", type=Path)
    screen.add_argument("video", type=Path)
    screen.add_argument("--report", type=Path)
    screen.add_argument("--desk", type=Path, help="Tạo bàn duyệt HTML kèm mốc cảnh và góp ý")
    screen.add_argument("--direction", type=Path, help="Báo cáo direction gốc để đối chiếu cảnh chứng minh sau sửa")
    screen.add_argument("--notes", type=Path, help="Góp ý theo timecode và mã xác minh của timeline đã xem")
    screen.add_argument("--repair-to", type=Path, help="Timeline mới cùng thư mục cho các lỗi có phép sửa")
    series = commands.add_parser("series", help="Ghép nhiều video của một sản phẩm từ cùng bộ raw")
    series.add_argument("manifest", type=Path)
    series.add_argument("--preview", action="store_true", help="Xuất bản xem của từng video sau khi ghép")
    pack = commands.add_parser("publish-pack", help="Gom các MP4 đã duyệt và thông tin đăng TikTok")
    pack.add_argument("series", type=Path)
    pack.add_argument("settings", type=Path, help="Tài khoản, lịch, sản phẩm và caption")
    pack.add_argument("output", type=Path, help="Thư mục gói đăng mới")
    story = commands.add_parser("story-review", help="Rà câu mở, mốc trả lời và cảnh dùng lại giữa các tập TikTok")
    story.add_argument("inputs", nargs="+", type=Path, help="Manifest series hoặc timeline theo thứ tự muốn đối chiếu")
    story.add_argument("--report", type=Path, help="Lưu báo cáo .md hoặc .json")
    insights = commands.add_parser("post-insights", help="Đối chiếu số liệu TikTok với cảnh trong timeline đã đăng")
    insights.add_argument("timeline", type=Path)
    insights.add_argument("snapshot", type=Path, help="Số liệu đọc từ TikTok Studio hoặc Creator Search Insights")
    insights.add_argument("--report", type=Path, help="Lưu báo cáo JSON có phiên bản")
    review = commands.add_parser("review", help="Rà khung, màu, tiếng và cue theo từng cảnh")
    review.add_argument("intake", type=Path)
    review.add_argument("cut", type=Path)
    review.add_argument("--export", type=Path, help="Đo vùng sáng đầu, giữa và cuối mỗi cảnh trên bản xuất")
    inspect = commands.add_parser("inspect", help="Đọc metadata clip hoặc MP4 đã xuất")
    inspect.add_argument("file", type=Path)
    qc = commands.add_parser("qc", help="Phát thử trọn file và kiểm tra thông số bàn giao MP4")
    qc.add_argument("file", type=Path)
    qc.add_argument("--preview", action="store_true", help="Kiểm tra kích thước bản xem")
    qc.add_argument("--aspect", choices=ASPECTS, default="9:16", help="Tỷ lệ khung xuất")
    highlights = commands.add_parser("highlights", help="Đo phần gần trắng trên khung SDR theo timecode")
    highlights.add_argument("file", type=Path)
    highlights.add_argument("timecodes", nargs="+", help="Một hoặc nhiều mốc theo giây hoặc MM:SS")
    for action, help_text in (("render", "Dựng timeline ra MP4"), ("plan", "Soát timeline và in mốc cắt trước khi dựng")):
        output = commands.add_parser(action, help=help_text)
        output.add_argument("timeline", type=Path)
        output.add_argument("output", type=Path, nargs="?", help="Bỏ trống để đặt MP4 theo thư mục raw của tập")
        output.add_argument("--preview", action="store_true", help="Xuất bản xem ở nửa độ phân giải")
        output.add_argument("--range", nargs=2, metavar=("START", "END"), help="Preview một đoạn theo giây hoặc MM:SS")
    sfx = commands.add_parser("sfx", help="Tạo hiệu ứng WAV để nghe riêng")
    sfx.add_argument("name", choices=sorted(EFFECT_LENGTHS))
    sfx.add_argument("output", type=Path)
    voice = commands.add_parser("voice", help="Tạo voice-over offline từ tệp UTF-8")
    voice.add_argument("text", type=Path)
    voice.add_argument("output", type=Path)
    voice.add_argument("--voice", default="Linh", help="Giọng đọc macOS khi xuất AIFF")
    voice.add_argument("--reference", type=Path, help="Mẫu giọng cá nhân cho VieNeu")
    voice.add_argument("--ref-start", type=float, default=0, help="Mốc vào mẫu giọng tính bằng giây")
    from narration import add_commands
    add_commands(commands)
    args = parser.parse_args()
    try:
        if args.action == "finish":
            from finishing import finish_file
            finish_file(args.source, args.output, sys.modules[__name__], args.preview, args.desk,
                        args.video, args.direction)
        elif args.action == "review-room":
            from review_desk import write_room
            print(write_room(args.manifest, args.output, get_tool("ffprobe")))
        elif args.action == "voice-gallery":
            from voice_gallery import build
            build(get_tool("ffmpeg"), run)
        elif args.action in ("voices", "audition", "narrate"):
            from narration import execute
            execute(args, run, FPS)
        elif args.action == "library":
            from library import LIBRARY, search, verify_all
            if args.check:
                verify_all(get_tool("ffmpeg"))
            if args.refresh:
                from library import write_browser
                write_browser()
            if args.query or args.kind:
                for row in search(args.query, args.kind):
                    print(f"{row['id']} · {row['kind']} · {row['origin']['license']} · {row['path']}")
            print(LIBRARY / "index.html")
        elif args.action == "rights":
            from library import inspect_timeline
            inspect_timeline(args.timeline, dest=args.report, clean=args.clean_to, strict=args.strict)
        elif args.action == "profiles":
            from profiles import catalog
            settings = catalog()
            if args.json:
                print(json.dumps(settings, ensure_ascii=False, indent=2))
            else:
                for key, data in settings["profiles"].items():
                    print(f"{key:13} {data['description']}")
                for key, sizes in settings["aspects"].items():
                    print(f"{key:13} {sizes['delivery'][0]}×{sizes['delivery'][1]} · xem {sizes['preview'][0]}×{sizes['preview'][1]}")
        elif args.action == "doctor":
            for name, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("swift", "--version")):
                print(run([get_tool(name), flag], capture=True).splitlines()[0])
        elif args.action == "test":
            import unittest

            suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
            if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
                raise SystemExit(1)
        elif args.action == "intake":
            intake(args.channel, args.shoot, args.episode, args.brief,
                   platform=args.platform, include_shared=args.include_shared, source_dir=args.source_dir)
        elif args.action == "scout":
            scout(args.intake.resolve(), args.source, args.budget, args.range)
        elif args.action == "find":
            from intent import render_matches

            print(render_matches(args.intake.resolve(), args.notes.resolve(), args.query, args.limit))
        elif args.action == "assemble":
            from cut import compile_cut

            timeline = args.timeline.resolve()
            project = compile_cut(args.intake, args.edit, timeline, fps=FPS)
            store_timeline(timeline, project)
            print(timeline)
            if args.preview:
                render(timeline, preview=True)
        elif args.action == "direct":
            direct_episode(args.brief.resolve(), args.timeline.resolve(), preview=args.preview, full=args.render,
                           desk=args.desk, aspects=args.aspects, finish=args.finish)
        elif args.action == "studio":
            from studio import studio as run_studio

            intake_path = args.intake.resolve()
            deck = args.deck.resolve() if args.deck else intake_path.parent.parent / "studio-deck.json"
            run_studio(intake_path, args.question, deck_path=deck, version=args.version, mode=args.mode,
                       hook=args.hook, api=sys.modules[__name__], desk=args.desk, finish=args.finish)
        elif args.action == "rushes-board":
            from rushes import scan_rushes, write_rushes_board

            intake_path = args.intake.resolve()
            ffmpeg = get_tool("ffmpeg")
            indexed = scan_rushes(intake_path, ffmpeg=ffmpeg, cache_dir=intake_path.parent / "rushes-cache")
            print(write_rushes_board(intake_path, indexed, args.output.resolve(), ffmpeg,
                                     source=args.source, ids=args.ids))
        elif args.action == "screen":
            from screening import screen_export, repair_screening

            report = screen_export(args.timeline, args.video, ffmpeg=get_tool("ffmpeg"), ffprobe=get_tool("ffprobe"),
                                   direction_path=args.direction, review_notes=args.notes)
            if args.report:
                store_versioned_json(args.report, report, "Báo cáo duyệt MP4")
            if args.desk:
                from review_desk import write_desk
                print(write_desk(args.desk, report, get_tool("ffmpeg"), direction_path=args.direction))
            if not args.desk and not args.report:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            if args.repair_to:
                changes = repair_screening(args.timeline, report, args.repair_to)
                print(f"{len(changes)} sửa đổi")
        elif args.action == "series":
            render_series(args.manifest.resolve(), preview=args.preview)
        elif args.action == "publish-pack":
            from cut import read_object
            from publish import publish_pack

            def check_ready(path, project):
                frames = sum(round((clip["out"] - clip["in"]) * FPS) for clip in project["clips"])
                check_export(path, expected_frames=frames, metadata_only=True)

            manifest = args.series.resolve()
            publish_pack(prepare_series(manifest), read_object(args.settings), args.output.resolve(),
                         check_ready, affiliate=read_object(manifest).get("affiliate", False))
        elif args.action == "story-review":
            from story_review import input_timelines, review_series, markdown

            report = review_series(input_timelines(args.inputs), FPS)
            if not args.report:
                print(markdown(report))
            else:
                path = args.report.resolve()
                if "raw" in path.parts or path.suffix not in {".md", ".json"}:
                    raise ValueError("Lưu báo cáo .md hoặc .json ngoài thư mục raw.")
                if path.suffix == ".md":
                    store_versioned_text(path, markdown(report), "Rà cách kể")
                else:
                    store_versioned_json(path, report, "Rà cách kể")
                print(path)
        elif args.action == "post-insights":
            from post_insights import post_insights

            timeline = args.timeline.resolve()

            def source_duration(file):
                source = media_path(timeline.parent, file)
                info = probe(source)
                video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), None)
                if video is None:
                    raise ValueError(f"Tệp không có video {source.name}")
                return video_duration(info, video, source)

            report = post_insights(timeline, args.snapshot.resolve(), fps=FPS, source_duration=source_duration)
            if args.report:
                store_versioned_json(args.report, report, "Báo cáo sau đăng")
                print(args.report.resolve())
            else:
                print(json.dumps(report, ensure_ascii=False, indent=2))
        elif args.action == "review":
            from functools import partial
            from review import render_report

            frame_levels = None
            duration = None
            if args.export is not None:
                export = args.export.resolve()
                info = probe(export)
                duration = video_duration(info, sdr_video(info), export)
                frame_levels = partial(highlight_levels, export)
            print(render_report(args.intake.resolve(), args.cut.resolve(), fps=FPS, probe=probe,
                                audio_levels=source_audio_levels, frame_levels=frame_levels, export_duration=duration))
        elif args.action == "inspect":
            print(json.dumps(probe(args.file.resolve()), indent=2, ensure_ascii=False))
        elif args.action == "qc":
            check_export(args.file.resolve(), preview=args.preview, aspect=args.aspect)
        elif args.action == "highlights":
            check_highlights(args.file.resolve(), args.timecodes)
        elif args.action == "sfx":
            if args.output.suffix.lower() != ".wav":
                raise ValueError("Hiệu ứng dùng đuôi .wav.")
            effect(args.name, args.output)
            print(args.output)
        elif args.action == "voice":
            render_voice(args.text, args.output, args.voice, args.reference, args.ref_start)
            print(args.output)
        else:
            render(args.timeline, args.output, preview=args.preview, plan_only=args.action == "plan", interval=args.range)
    except (ValueError, KeyError, IndexError, TypeError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
