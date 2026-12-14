"""Compile an intake and shot-based edit into a renderable timeline."""

import json
import math
import os
import re
from copy import deepcopy
from pathlib import Path


PLATFORMS = ("tiktok", "youtube", "local")
# Even dimensions at every scale, including 4:5 where half of 1350 would be odd.
CANVASES = {
    "9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080),
    "4:5": (1080, 1350), "4:3": (1440, 1080), "12:5": (1920, 800),
}
ASPECTS = tuple(CANVASES)


def canvas_size(aspect, divisor=1):
    if aspect not in ASPECTS:
        raise ValueError("Chọn aspect trong " + ", ".join(ASPECTS) + ".")
    width, height = CANVASES[aspect]
    factor = math.gcd(width, height)
    unit = max(2, 2 * ((factor + divisor) // (divisor * 2)))
    return width // factor * unit, height // factor * unit


def aspect_ratio(aspect):
    width, height = canvas_size(aspect)
    return width / height


def channel_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise ValueError("Tên kênh chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")
    return value


def delivery_platform(project):
    platform = project.get("platform", "tiktok")
    if platform not in PLATFORMS:
        raise ValueError("platform nhận tiktok, youtube hoặc local.")
    return platform


def delivery_aspect(project):
    default = "9:16" if delivery_platform(project) == "tiktok" else "16:9"
    aspect = project.get("aspect", default)
    canvas_size(aspect)
    if default == "9:16" and aspect != default:
        raise ValueError("Timeline TikTok dùng khung dọc 9:16.")
    return aspect


SHOT_ROLES = {
    "demo": "Giữ rõ tay, cơ chế và khoảnh khắc chạm. Thử nghe tiếng gốc trước khi thêm Foley.",
    "dialogue": "Giữ mặt người nói và lời rõ. Nghe lại khi có nhạc hoặc hiệu ứng dưới câu nói.",
    "screen": "Rà vùng thao tác và kết quả trên màn hình ở cỡ điện thoại, nhất là sát mép crop.",
    "ambience": "Giữ bối cảnh và tiếng hiện trường để người xem nhận ra không gian.",
    "broll": "Dùng khung cận hoặc rộng theo chi tiết cần bổ sung. Chỉ thêm hiệu ứng ở nhịp có dụng ý.",
}


def read_object(path):
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(document, dict):
        raise ValueError(f"{path.name} cần là một đối tượng JSON.")
    return document


def seconds(value, label, ceiling):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= ceiling:
        raise ValueError(f"{label} cần nằm trong khoảng 0–{ceiling:.6f} giây.")
    return value


def rebase(path, source_folder, timeline_folder):
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Đường dẫn tệp trong bản dựng cần có nội dung.")
    return os.path.relpath((source_folder / path).resolve(), timeline_folder)


def music_tracks(project):
    first = project.get("music")
    changes = project.get("music_changes", [])
    if not isinstance(changes, list) or (changes and not first):
        raise ValueError("music_changes cần danh sách và một bài mở đầu trong music.")
    tracks = ([first] if first else []) + changes
    if any(not isinstance(track, dict) for track in tracks):
        raise ValueError("Mỗi bài nhạc cần là đối tượng JSON.")
    return tracks


def music_windows(project, total):
    """Each change replaces the previous bed at an absolute edit time."""
    tracks = music_tracks(project)
    starts = [seconds(row.get("at", 0), "Mốc vào nhạc", total) for row in tracks]
    for entry, start, end in zip(tracks, starts, starts[1:] + [total]):
        if end - start < .001:
            raise ValueError("Mốc chuyển bài phải tăng dần và nằm trước cuối timeline.")
        yield entry, start, end


def relocate_cut_media(edit, old_folder, new_folder):
    """Keep cut media references pointing to the same files after moving the cut."""
    for shot in edit["shots"]:
        if "grade_lut" in shot:
            shot["grade_lut"] = rebase(shot["grade_lut"], old_folder, new_folder)
    for track in ("captions", "graphics", "voiceover", "sfx"):
        entries = edit.get(track, [])
        if track == "captions" and isinstance(entries, str):
            edit[track] = rebase(entries, old_folder, new_folder)
            continue
        for entry in entries:
            for key in (("file", "texture") if track == "captions" else ("file",)):
                if key in entry:
                    entry[key] = rebase(entry[key], old_folder, new_folder)
    for bed in music_tracks(edit):
        bed["file"] = rebase(bed["file"], old_folder, new_folder)


def series_requirements(folder, series):
    affiliate = series.get("affiliate", False)
    if type(affiliate) is not bool:
        raise ValueError("affiliate nhận true hoặc false.")
    minimum = series.get("min_duration", 30 if affiliate else None)
    if minimum is not None or affiliate:
        minimum = seconds(minimum, "Thời lượng tối thiểu của series", math.inf)
        if minimum < 30 and affiliate:
            raise ValueError("Mỗi video affiliate cần ít nhất 30 giây.")
        if minimum <= 0:
            raise ValueError("min_duration cần lớn hơn 0 giây.")

    research = series.get("research")
    if research is None and affiliate:
        raise ValueError("Series affiliate cần trường research trỏ đến hồ sơ sản phẩm.")
    if research is not None:
        if not isinstance(research, str) or not research.strip():
            raise ValueError("research cần trỏ đến một tệp Markdown trong thư mục sản phẩm.")
        research = (folder / research).resolve()
        if not research.is_relative_to(folder.resolve()) or research.suffix.lower() != ".md":
            raise ValueError("Lưu hồ sơ research dạng Markdown trong thư mục sản phẩm.")
        if not research.is_file() or not research.read_text(encoding="utf-8-sig").strip():
            raise ValueError(f"Thiếu nội dung hồ sơ nghiên cứu {research.name}.")

    return {"min_duration": minimum, "research": research}


def validate_minimum_duration(min_duration, frame_count, *, fps=30, label="Video"):
    if min_duration is None:
        return None
    required = seconds(min_duration, "Thời lượng tối thiểu", math.inf)
    if required <= 0:
        raise ValueError("min_duration cần lớn hơn 0 giây.")
    duration = frame_count / fps
    if duration < required:
        raise ValueError(f"{label} dài {duration:.3f} giây, cần ít nhất {required:g} giây.")
    return required


def validate_maximum_duration(max_duration, frame_count, *, fps=30, label="Video"):
    if max_duration is None:
        return
    limit = seconds(max_duration, "max_duration", math.inf)
    if not limit or frame_count / fps > limit:
        raise ValueError(f"{label} dài {frame_count / fps:.3f} giây, vượt mức tối đa {limit:g} giây.")


def compile_cut(intake_path, edit_path, timeline_path, *, fps=30, min_duration=None, research=None):
    return compile_edit(intake_path, read_object(edit_path), edit_path, timeline_path,
                        fps=fps, min_duration=min_duration, research=research)


def compile_edit(intake_path, edit, edit_path, timeline_path, *, fps=30, min_duration=None, research=None):
    from library import bind_assets

    intake = read_object(intake_path)
    edit = deepcopy(edit)
    bind_assets(edit, edit_path.parent)
    timeline_folder = timeline_path.resolve().parent
    for field in ("channel", "clips", "export_shoot", "platform"):
        if field in edit:
            raise ValueError(f"Bản dựng lấy {field} từ hồ sơ nguồn và danh sách shots.")
    shots = edit.pop("shots", None)
    if not isinstance(shots, list) or not shots:
        raise ValueError("Bản dựng cần ít nhất một cảnh trong shots.")

    sources = {}
    for source in intake["sources"]:
        name = source["file"]
        if name in sources:
            raise ValueError(f"Hồ sơ nguồn có tệp trùng tên {name!r}.")
        sources[name] = source

    clips, positions = [], {}
    timeline_frame = 0
    for shot in shots:
        if not isinstance(shot, dict):
            raise ValueError("Mỗi mục trong shots cần là một đối tượng JSON.")
        shot_id = shot.pop("id", None)
        if not isinstance(shot_id, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", shot_id):
            raise ValueError("ID cảnh chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")
        if shot_id in positions:
            raise ValueError(f"ID cảnh bị trùng {shot_id!r}.")
        role = shot.pop("role", None)
        if role == "dialogue" or shot.get("audio_role") in ("proof", "speech"):
            if shot.get("mute_source") or shot.get("source_mute_ranges"):
                raise ValueError(f"Không tắt tiếng cần giữ ở {shot_id}.")
            if edit.get("field_audio"):
                shot["protect_audio"] = True
        if role is not None and (not isinstance(role, str) or role not in SHOT_ROLES):
            raise ValueError(f"Vai trò cảnh {shot_id!r} cần là một trong: {', '.join(SHOT_ROLES)}.")
        name = shot.pop("source", None)
        if not isinstance(name, str) or name not in sources:
            raise ValueError(f"Cảnh {shot_id!r} dùng nguồn chưa có trong hồ sơ {name!r}.")
        source = sources[name]
        duration = seconds(source["duration"], f"Thời lượng tệp {name}", math.inf)
        start = seconds(shot.get("in"), f"Mốc in của cảnh {shot_id}", duration)
        end = seconds(shot.get("out"), f"Mốc out của cảnh {shot_id}", duration)
        frames = round((end - start) * fps)
        if frames < 1:
            raise ValueError(f"Cảnh {shot_id!r} cần dài ít nhất một khung hình.")
        positions[shot_id] = (timeline_frame / fps, frames / fps)
        timeline_frame += frames
        shot["file"] = rebase(source["path"], intake_path.parent, timeline_folder)
        if "grade_lut" in shot:
            shot["grade_lut"] = rebase(shot["grade_lut"], edit_path.parent, timeline_folder)
        clips.append(shot)

    requirements = [
        validate_minimum_duration(value, timeline_frame, fps=fps, label=str(edit_path))
        for value in (min_duration, edit.get("min_duration")) if value is not None
    ]
    if requirements:
        edit["min_duration"] = max(requirements)
    validate_maximum_duration(edit.get("max_duration"), timeline_frame, fps=fps, label=str(edit_path))
    if research is not None:
        edit["research"] = os.path.relpath(Path(research).resolve(), timeline_folder)

    for track in ("captions", "graphics", "sfx", "voiceover"):
        cues = edit.get(track, [])
        if track == "captions" and isinstance(cues, str):
            edit[track] = rebase(cues, edit_path.parent, timeline_folder)
            continue
        if not isinstance(cues, list) or any(not isinstance(cue, dict) for cue in cues):
            raise ValueError(f"{track} cần là một danh sách đối tượng JSON.")
        for cue in cues:
            if "file" in cue:
                cue["file"] = rebase(cue["file"], edit_path.parent, timeline_folder)
            if track == "captions" and "texture" in cue:
                cue["texture"] = rebase(cue["texture"], edit_path.parent, timeline_folder)
            if "shot" not in cue:
                if "lead" in cue:
                    raise ValueError("lead cần gắn với ID cảnh trong cut.")
                continue
            shot_id = cue.pop("shot")
            if not isinstance(shot_id, str) or shot_id not in positions:
                raise ValueError(f"{track} dẫn đến cảnh chưa có {shot_id!r}.")
            origin, duration = positions[shot_id]
            if track in ("sfx", "voiceover"):
                at = seconds(cue.get("at", 0), f"Mốc {track} trong cảnh {shot_id}", duration)
                if at >= duration:
                    raise ValueError(f"Mốc {track} cần nằm trước cuối cảnh {shot_id!r}.")
                anchor = origin + at
                lead = seconds(cue.pop("lead", 0), f"Mốc tiếng sớm hơn trong cảnh {shot_id}", anchor)
                cue["at"] = anchor - lead
            else:
                if "lead" in cue:
                    raise ValueError("lead dùng cho cue âm thanh.")
                start = seconds(cue.get("start"), f"Mốc đầu {track} trong cảnh {shot_id}", duration)
                end = seconds(cue.get("end"), f"Mốc cuối {track} trong cảnh {shot_id}", duration)
                if end <= start:
                    raise ValueError(f"{track} cần có thời lượng lớn hơn 0 trong cảnh {shot_id!r}.")
                cue.update(start=origin + start, end=origin + end)

    for music, _, _ in music_windows(edit, timeline_frame / fps):
        music["file"] = rebase(music.get("file"), edit_path.parent, timeline_folder)

    edit.update(channel=channel_name(intake["channel"]), clips=clips, export_shoot=intake["shoot"])
    if "field_audio" in edit:
        from field_audio import compile_track
        compile_track(edit, positions, timeline_frame/fps, sources, intake_path.parent, timeline_folder, fps)
    if "platform" in intake:
        edit["platform"] = intake["platform"]
    delivery_aspect(edit)
    edit.setdefault("export_episode", intake["episode"])
    return edit
