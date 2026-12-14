"""Gather shot-level evidence for editorial decisions before rendering."""

from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

from cut import SHOT_ROLES, compile_cut, delivery_aspect, read_object


CHANNEL_FOCUS = {
    "tri-lowtech": "Ưu tiên tay, cơ chế và kết quả thật. Rà tiếng chạm trước khi thêm Foley.",
    "u40saphuu": "Ưu tiên lời giải thích và UI đủ đọc. Rà nút, chữ và kết quả khi crop màn hình.",
    "vochongconhau": "Ưu tiên phản ứng, thoại và tiếng hiện trường. Giữ bối cảnh ở cảnh đến nơi.",
}
TRANSFERS = {"arib-std-b67": "HLG", "smpte2084": "PQ", "bt709": "Rec.709"}


def framing(clip, video, output_aspect=9 / 16):
    width, height = video["width"], video["height"]
    sar = video.get("sample_aspect_ratio") or "1:1"
    pixel_aspect = Fraction(sar.replace(":", "/")) if sar not in ("N/A", "0:1", "0:0") else 1
    aspect = width * pixel_aspect / height
    rotation = next((side["rotation"] for side in video.get("side_data_list", []) if "rotation" in side), 0)
    if abs(rotation) % 180 == 90:
        width, height = height, width
        aspect = 1 / aspect
    fit = clip.get("fit", "crop")
    zoom = clip.get("zoom", 1)
    if fit not in ("crop", "contain", "blur") or type(zoom) not in (float, int) or not 1 <= zoom <= 2:
        raise ValueError("Khung cảnh cần dùng crop, contain hoặc blur và zoom trong khoảng 1–2.")
    if fit in ("contain", "blur") and zoom != 1:
        raise ValueError("Cảnh contain và blur cần zoom bằng 1.")
    visible = 1 if fit in ("contain", "blur") else min(aspect / output_aspect, output_aspect / aspect) / zoom ** 2
    return f"{width}×{height}, {fit} ≈{visible:.0%}", visible


def render_report(intake_path, cut_path, *, fps, probe, audio_levels, frame_levels=None, export_duration=None):
    intake, cut = read_object(intake_path), read_object(cut_path)
    timeline = compile_cut(intake_path, cut_path, cut_path, fps=fps)
    output_aspect = Fraction(delivery_aspect(timeline).replace(":", "/"))
    lengths = [round((clip["out"] - clip["in"]) * fps) for clip in timeline["clips"]]
    if export_duration is not None and abs(export_duration - sum(lengths) / fps) > 0.5 / fps:
        raise ValueError("Thời lượng file xuất khác bản cut. Chọn bản xuất từ đúng timeline để so vùng sáng.")

    paths = [(cut_path.parent / clip["file"]).resolve() for clip in timeline["clips"]]
    media = {path: probe(path)["streams"] for path in dict.fromkeys(paths)}
    positions = []
    cursor = 0
    for length in lengths:
        positions.append((cursor, cursor + length))
        cursor += length

    def shot_row(entry):
        shot, clip, path, (first, last) = entry
        streams = media[path]
        video = next((stream for stream in streams if stream["codec_type"] == "video"), None)
        if video is None:
            raise ValueError(f"Tệp không có video {path.name}")
        picture, visible = framing(clip, video, output_aspect)
        role = shot.get("role")
        notes = [SHOT_ROLES[role]] if role else []
        if visible < 0.72:
            notes.append("Rà mép khung tại đầu, giữa và cuối cảnh.")
        transfer = video.get("color_transfer")
        color = TRANSFERS.get(transfer, "chưa gắn transfer" if transfer in (None, "unknown") else transfer)
        if "grade_lut" in clip:
            color += f" + {Path(clip['grade_lut']).name}"
        if frame_levels is not None:
            frames = sorted({first, (first + last) // 2, last - 1})
            samples = [(frame / fps, *frame_levels(frame / fps)) for frame in frames]
            at, p99, bright, ceiling = max(samples, key=lambda sample: (sample[3], sample[2]))
            color += f" · {at:.2f}s: P99 {p99:.0f} IRE, ≥90 IRE {bright:.1%}, ≥98 IRE {ceiling:.1%}"
            suspect = [f"{t:.2f}s" for t, _, high, peak in samples if high >= 0.05 or peak >= 0.01]
            if suspect:
                notes.append("Rà vùng sáng và chữ ở " + ", ".join(suspect) + ".")

        levels = ()
        if any(stream["codec_type"] == "audio" for stream in streams):
            levels = audio_levels(path, clip["in"], clip["out"] - clip["in"])
        audio = "nguồn không có tiếng đo được"
        if len(levels) == 2:
            mean, peak = levels
            audio = f"{mean:.1f} / {peak:.1f} dBFS"
            if peak < -50:
                notes.append("Nguồn gần im. Nghe lại xem cảnh cần nền tiếng gì.")
            elif peak >= -3 or peak - mean >= 22:
                notes.append("Có đỉnh tiếng nổi. Nghe trước khi chồng thêm hiệu ứng.")

        start, stop = first / fps, last / fps
        sfx = sum(start <= cue.get("at", 0) < stop for cue in timeline.get("sfx", []))
        graphics = sum(cue["end"] > start and cue["start"] < stop for cue in timeline.get("graphics", []))
        cues = f"{sfx} cue tiếng, {graphics} lớp hình"
        captions = timeline.get("captions", [])
        if isinstance(captions, list):
            count = sum(cue["end"] > start and cue["start"] < stop for cue in captions)
            cues += f", {count} caption"
        if clip.get("visual_effect"):
            cues += ", 1 hiệu ứng hình"
        source = f"{path.name} · {clip['in']:.2f}–{clip['out']:.2f}s"
        return (f"`{shot['id']}`", f"{start:.2f}–{stop:.2f}", source, picture, color, audio, cues, " ".join(notes) or "—")

    entries = zip(cut["shots"], timeline["clips"], paths, positions)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(shot_row, entries))

    from cut import music_tracks
    bed = " → ".join(Path(t["file"]).name for t in music_tracks(timeline)) or "để trống"
    channel = timeline["channel"]
    lines = [
        f"# Rà cảnh · {timeline['export_episode']}",
        "",
        f"{channel} · {len(rows)} cảnh · {cursor / fps:.2f} giây · Nhạc nền {bed}",
        "",
        CHANNEL_FOCUS.get(channel, "Đối chiếu bố cục, nhịp cắt, tiếng hiện trường và lời thoại với brief."),
        "",
        "Tỷ lệ khung là ước tính phần hình nguồn còn thấy. Tiếng gốc ghi mức trung bình và đỉnh mẫu trước mix. Cue tiếng đếm theo điểm bắt đầu, gồm cả ambience. Ở đầu, giữa và cuối từng cảnh, so diện tích ≥98 IRE rồi ≥90 IRE. Cột màu hiển thị khung có diện tích lớn nhất.",
        "",
        "| Cảnh | Timeline (s) | Clip gốc | Khung nguồn | Màu | Tiếng gốc | Cue đã đặt | Rà lại |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    if intake.get("brief"):
        lines[4:4] = [f"Brief buổi quay: {' '.join(intake['brief'].split())}", ""]
    for row in rows:
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)
