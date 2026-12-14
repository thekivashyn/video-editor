"""Make a portable, offline review page beside the timeline, without duplicating the MP4."""

import base64
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import quote

from cut import delivery_aspect, read_object
from screening import FPS, editable_caption_index, file_hash, load_direction, run


def thumbnails(path, shots, ffmpeg):
    # Sample the encoded frames in one pass. The page also works offline for still review.
    midpoints = [(round(s["start"] * FPS) + round(s["end"] * FPS)) // 2 for s in shots]
    select = "+".join(f"eq(n,{n})" for n in midpoints)
    with tempfile.TemporaryDirectory(prefix="review-") as work:
        run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-an",
             "-vf", f"select='{select}',scale=192:192:force_original_aspect_ratio=decrease:force_divisible_by=2",
             "-fps_mode", "passthrough", "-q:v", "3", str(Path(work) / "%06d.jpg")])
        images = sorted(Path(work).glob("*.jpg"))
        if len(images) != len(shots):
            raise ValueError("Thiếu khung giữa cảnh trong MP4 đã duyệt.")
        return [base64.b64encode(image.read_bytes()).decode("ascii") for image in images]


def caption_rows(timeline, project):
    cues = project.get("captions", [])
    editable = isinstance(cues, list)
    if not editable:
        from edit import srt_cues
        cues = srt_cues((timeline.parent / cues).resolve())
    rows = []
    for cue in cues:
        row = {key: cue[key] for key in ("text", "start", "end", "label", "subline") if key in cue}
        if editable and editable_caption_index(cue, cues) is not None:
            row["can_restyle"] = True
        rows.append(row)
    return rows


def write_desk(output, report, ffmpeg, *, direction_path=None):
    from edit import store_versioned_text

    output = Path(output).resolve()
    if output.suffix.lower() != ".html" or "raw" in output.parts:
        raise ValueError("Lưu bàn duyệt vào tệp .html ngoài raw.")
    timeline, video = Path(report["timeline"]), Path(report["export"])
    if file_hash(timeline) != report["timeline_sha256"]:
        raise ValueError("Timeline vừa đổi. Chạy lại screen.")
    project = read_object(timeline)
    direction = load_direction(timeline, direction_path)
    annotations = direction.get("shots", [])
    levels = {s["shot"]: s["role"] for s in direction.get("sound", {}).get("shots", [])}
    assets = {s["shot"]: s for s in direction.get("auto_assets", {}).get("scenes", [])}
    images = thumbnails(video, report["shots"], ffmpeg)
    shots = []
    for i, (shot, image) in enumerate(zip(report["shots"], images)):
        meta = annotations[i] if annotations else {}
        chosen = assets.get(shot["shot"], {})
        candidates = meta.get("ranked_candidates", [])
        selected = candidates[0]["take"]["candidate"] if candidates else {}
        trim = selected.get("trim_decision")
        audio = [Path(c["file"]).stem if "file" in c else c.get("id") for c in project.get("sfx", [])
                 if shot["start"] <= c.get("at", 0) < shot["end"]]
        shots.append({
            "id": shot["shot"], "start": shot["start"], "end": shot["end"],
            "file": Path(shot["file"]).name, "sourceIn": shot["source_in"], "sourceOut": shot["source_out"],
            "image": image, "observation": shot["observation"], "claims": shot["claims"],
            "purpose": meta.get("purpose"), "stage": meta.get("stage"), "role": levels.get(shot["shot"]),
            "fit": project["clips"][i].get("fit", "crop"),
            "music": chosen.get("music"), "graphic": chosen.get("graphic", {}).get("asset"),
            "sfx": audio, "assetNote": chosen.get("skip"),
            **({"trim":trim} if trim else {}),
        })
    data = {
        "title": direction.get("question") or project.get("export_episode", timeline.parent.name),
        "channel": project["channel"], "version": timeline.stem, "shoot": project.get("export_shoot"),
        "aspect": delivery_aspect(project), "profile": direction.get("delivery", {}).get("profile"),
        "video": quote(os.path.relpath(video, output.parent)), "filename": video.name, "fps": FPS,
        "duration": report["duration"], "shots": shots, "cues": caption_rows(timeline, project),
        "findings": report["findings"], "check": report["human_review"],
        "timeline_sha256": report["timeline_sha256"], "export_sha256": file_hash(video),
        "rhythm": direction.get("rhythm"),
        "recordings":[{k:row[k] for k in ("role","source","in","out","at")}
                      for row in project.get("field_audio", [])],
    }
    template = Path(__file__).with_name("review_desk.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    store_versioned_text(output, template.replace("__REVIEW_JSON__", payload), "Bàn duyệt")
    return output


def write_comparison(output, editions):
    """Build one synchronized viewer for sibling review desks. Reference media in place."""
    from edit import store_versioned_text

    output = Path(output).resolve()
    if output.suffix.lower() != ".html" or "raw" in output.parts:
        raise ValueError("Lưu trang so sánh vào tệp .html ngoài raw.")
    entries = []
    for timeline, video, desk in editions:
        project = read_object(timeline)
        shots = [((timeline.parent / c["file"]).resolve(), c["in"], c["out"]) for c in project["clips"]]
        if not entries:
            reference = shots
            direction = load_direction(timeline)
            title = direction.get("question") or project["export_episode"]
            cursor, chapters = 0, []
            for i, (_, start, end) in enumerate(shots):
                chapters.append({"frame": cursor, "title": direction["shots"][i]["purpose"]})
                cursor += round((end - start) * FPS)
        elif shots != reference:
            raise ValueError("Chỉ so sánh bản dựng dùng cùng nguồn và điểm cắt.")
        entries.append({"aspect": delivery_aspect(project), "video": quote(os.path.relpath(video, output.parent)),
                        "desk": quote(os.path.relpath(desk, output.parent))})
    if len(entries) < 2:
        raise ValueError("Chọn ít nhất hai bản để so sánh.")
    data = {"title": title, "editions": entries, "chapters": chapters, "frames": cursor, "fps": FPS}
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = Path(__file__).with_name("compare.html").read_text(encoding="utf-8")
    store_versioned_text(output, template.replace("__COMPARISON__", payload), "Trang so sánh")
    return output
