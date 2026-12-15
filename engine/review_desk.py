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
        "productTest": report.get("product_test"),
        "finishing": report.get("finishing"),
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


def write_room(manifest, output, ffprobe):
    """Index existing desks. Never copy movies or include absolute paths in the HTML."""
    from urllib.parse import unquote
    from edit import store_versioned_text
    from screening import probe, video_duration

    output, manifest = output.resolve(), manifest.resolve()
    if "raw" in output.parts or output.suffix.lower() != ".html" or output.exists():
        raise ValueError("Chọn HTML mới ngoài raw.")
    items = read_object(manifest).get("episodes")
    if not isinstance(items, list) or not items:
        raise ValueError("Cần ít nhất một tập trong episodes.")

    def link(path):
        return quote(os.path.relpath(path, output.parent))

    episodes = []
    for item in items:
        desk = (manifest.parent / item["desk"]).resolve()
        marker = '<script type="application/json" id="data">'
        payload = desk.read_text(encoding="utf-8").partition(marker)[2].partition("</script>")[0]
        if not payload:
            raise ValueError(f"Bàn duyệt không hợp lệ · {desk.name}")
        data = json.loads(payload)
        movie = (desk.parent / unquote(data["video"])).resolve()
        if file_hash(movie) != data["export_sha256"]:
            raise ValueError(f"MP4 đã thay đổi · {movie.name}")
        before = (manifest.parent / item["before"]).resolve()
        fps = data["fps"]
        size = None
        for path in (movie, before):
            info = probe(path, ffprobe)
            video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
            if not video or abs(video_duration(info)-data["duration"]) > .5/fps:
                raise ValueError(f"Hai bản cần cùng thời lượng · {path.name}")
            current = video["width"], video["height"]
            if (size and size != current) or int(video.get("nb_frames", 0)) != round(data["duration"]*fps):
                raise ValueError("Hai bản cần cùng kích thước và số khung hình.")
            size = current
        points = item.get("points") or [[s["start"], s["id"]] for s in data["shots"][:5]]
        if not all(type(t) in (int, float) and 0 <= t < data["duration"] and isinstance(label, str)
                   for t, label in points):
            raise ValueError("Rà mốc so sánh của tập.")
        shot = next(s for s in data["shots"] if s["end"] > points[0][0])
        master = data.get("finishing") or {}
        episodes.append(dict(title=item.get("title", data["title"]), channel=item.get("channel", data["channel"]),
                             date=item.get("date", data.get("shoot")), note=item.get("note", ""),
                             points=points, before=link(before), after=link(movie), desk=link(desk),
                             width=size[0], height=size[1], image=shot["image"], duration=data["duration"],
                             count=len(data["shots"]), gain=master.get("gain_db"), levels=master.get("decoded"),
                             alerts=len(data["findings"]), checks=len(data["check"])))
    template = Path(__file__).with_name("review_room.html").read_text(encoding="utf-8")
    payload = json.dumps(episodes, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    store_versioned_text(output, template.replace("__EPISODES__", payload), "Phòng hậu kỳ")
    return output
