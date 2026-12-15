"""Screen a rendered 30 fps episode against the source-bound timeline."""

from array import array
from bisect import bisect_right
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
from transitions import reference_transition, validate_transition

from caption_art import reading_seconds
from cut import canvas_size, delivery_aspect, music_tracks, music_windows
from sound_design import merge_intervals


FPS = 30
AUDIO_RATE = 4000
PROXY_BYTES = 36 * 64


def run(command):
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Không giải mã được media.")
    return result.stdout


def probe(path, tool):
    return json.loads(run([tool, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]))


def video_duration(info):
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    return float(video.get("duration") or info["format"]["duration"])


def picture_samples(path, ffmpeg, frame_count, keep):
    # One byte per proxy pixel and one sample per delivery frame. Only retain adjacent frames.
    cmd = [ffmpeg, "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-an", "-vf",
           "scale=36:64:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    previous = older = None
    changes, dark, retained, isolated = [], [], {}, []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            while frame := proc.stdout.read(PROXY_BYTES):
                if len(frame) != PROXY_BYTES or len(changes) >= frame_count:
                    raise ValueError("Số khung MP4 không khớp timeline cần duyệt.")
                if len(changes) in keep:
                    retained[len(changes)] = frame
                dark.append(sum(frame.count(i) for i in range(13)) >= PROXY_BYTES * 0.96)
                delta = sum(abs(a-b) for a, b in zip(frame, previous)) / PROXY_BYTES if previous else 0
                if older and min(delta, changes[-1]) >= 12:
                    returned = sum(abs(a-b) for a, b in zip(frame, older)) / PROXY_BYTES
                    if returned < min(delta, changes[-1]) * .20:
                        isolated.append(len(changes)-1)
                changes.append(delta)
                older, previous = previous, frame
        finally:
            proc.stdout.close()
        if proc.wait():
            raise ValueError("FFmpeg không đọc được hết hình của bản xuất.")
    if len(changes) != frame_count:
        raise ValueError("Số khung MP4 không khớp timeline cần duyệt.")
    return changes, dark, retained, isolated


def audio_samples(path, start, length, ffmpeg, *, loop=False, filters=()):
    inputs = ["-stream_loop", "-1", "-i", str(path), "-ss", str(start)] if loop else ["-ss", str(start), "-i", str(path)]
    af = ["-af", ",".join(filters)] if filters else []
    data = run([ffmpeg, "-v", "error", "-xerror", *inputs, "-t", str(length), "-map", "0:a:0", *af, "-ac", "1",
                "-ar", str(AUDIO_RATE), "-f", "s16le", "-"])
    samples = array("h")
    samples.frombytes(data)
    return samples


def field_reference(path, cue, duration, ffmpeg):
    from tempfile import TemporaryDirectory
    filters = ["aresample=48000"]
    for name in ("highpass", "lowpass"):
        if name in cue:
            filters.append(f"{name}=f={float(cue[name])}")
    if not cue.get("wind_filter"):
        return audio_samples(path, cue["in"], duration, ffmpeg, filters=filters)
    from wind import clean
    with TemporaryDirectory(prefix="screen-wind-") as temp:
        wav, _ = clean(path, cue["in"], duration, ffmpeg, temp)
        return audio_samples(wav, 0, duration, ffmpeg, filters=filters)


def correlation(left, right):
    # Keep a fallback for Python versions before 3.12.
    dot = getattr(math, "sumprod", None)
    count = len(left)
    sx, sy = sum(left), sum(right)
    if dot:
        xx, yy, xy = dot(left, left), dot(right, right), dot(left, right)
    else:
        xx, yy = sum(x*x for x in left), sum(y*y for y in right)
        xy = sum(x*y for x, y in zip(left, right))
    norm = (count*xx - sx*sx) * (count*yy - sy*sy)
    return (count*xy - sx*sy) / math.sqrt(norm) if norm > 0 else 0


def source_picture(ffmpeg, file, at, clip, local_frame=None, *, aspect="9:16"):
    from edit import frame_geometry

    width, height = canvas_size(aspect, 4)
    filters = list(frame_geometry(clip, width, height))
    if "screen_lens" in clip:
        from finishing import lens_filter
        filters = [lens_filter(clip["screen_lens"], width, height, *filters, "ref")]
    if "tone_shift" in clip:
        from finishing import tone_filter
        filters.append(tone_filter(clip["tone_shift"]))
    if clip.get("stabilization") and local_frame is not None:
        from stabilize import transform
        filters.append(transform(clip, width, height, local_frame))
    insert = clip.get("detail_insert")
    if insert and local_frame is not None and insert["start_frame"] <= local_frame < insert["end_frame"]:
        from detail_insert import crop_filter, insert_filter
        if "panel" in insert:
            # This source probe requests one frame. Reproduce the composite with a single-frame inset.
            single = dict(insert, start_frame=0, end_frame=1)
            filters.append("setpts=PTS-STARTPTS" + insert_filter(single, width, height, 1, "probe"))
        else:
            filters.append(crop_filter(insert, width, height))
    filters.extend(["scale=36:64:flags=area", "format=gray"])
    return run([ffmpeg, "-v", "error", "-xerror", "-ss", str(at), "-i", str(file), "-vf", ",".join(filters),
                "-map", "0:v:0", "-frames:v", "1", "-an", "-f", "rawvideo", "-"])


def compare_picture(expected, delivered, box=None):
    if len(expected) != PROXY_BYTES:
        return None
    if box:
        x, y, width, height = box
        left, right = max(0, math.ceil(x*36)), min(36, int((x+width)*36))
        top, bottom = max(0, math.ceil(y*64)), min(64, int((y+height)*64))
        rows = [slice(row*36+left, row*36+right) for row in range(top, bottom)]
        expected = b"".join(expected[row] for row in rows)
        delivered = b"".join(delivered[row] for row in rows)
    if len(expected) < 24 or statistics.pstdev(expected) < 8:
        return None
    return round(correlation(expected, delivered), 3)


def best_match(rendered, ref, center, width, tolerance):
    window = ref[center:center + width:2]
    return round(max(correlation(window, rendered[center+lag:center+lag+width:2])
                     for lag in range(-tolerance, tolerance + 1)), 3)


def audio_evidence(master, raw, music):
    # Compare three distinct loud raw windows to their samples in the decoded MP4.
    count = min(len(master), len(raw), len(music) if music is not None else len(raw))
    width, tolerance = int(0.16 * AUDIO_RATE), int(0.04 * AUDIO_RATE)
    first, stop = tolerance, count - tolerance - width
    if stop - first < width * 3:
        return []
    hits = []
    for part in range(3):
        start = first + (stop - first) * part // 3
        end = first + (stop - first) * (part + 1) // 3
        index = max(range(start, end, width // 2),
                    key=lambda t: sum(x*x for x in raw[t:t+width:4]))
        power = sum(x*x for x in raw[index:index+width]) / width
        if power < (32768 * 10**(-55/20)) ** 2:
            continue
        hits.append({"offset": round(index / AUDIO_RATE, 3),
                     "source_match": best_match(master, raw, index, width, tolerance),
                     "music_match": best_match(master, music, index, width, tolerance) if music is not None else None})
    return hits


def mix_envelope(samples):
    # A mono low-rate listening proxy is sufficient for locating quiet runs.
    width = AUDIO_RATE // 50
    blocks = (samples[i:i+width] for i in range(0, len(samples), width))
    return [round(10*math.log10(max(1e-12, sum(x*x for x in block) / (len(block)*32768**2))), 2)
            for block in blocks]


def editable_caption_index(review, captions):
    matches = [i for i, cue in enumerate(captions) if all(cue.get(k) == review[k] for k in ("start", "end", "text"))]
    if len(matches) == 1 and not any(k in captions[matches[0]] for k in ("pointer", "subline")):
        return matches[0]
    return None


def reviewed_caption(review, captions):
    fields = {"code", "at", "text", "start", "end", "observation", "style", "y"}
    if (not isinstance(review, dict) or set(review) != fields or review["code"] != "caption_background"
            or review["style"] != "paper" or not isinstance(review["observation"], str)
            or not review["observation"].strip() or not isinstance(review["text"], str)):
        raise ValueError("Ghi chú duyệt cần đúng loại caption_background, lý do và kiểu paper.")
    if (any(type(review[k]) not in (int, float) or not math.isfinite(review[k]) for k in ("y", "at", "start", "end"))
            or not 0.20 <= review["y"] <= 0.74 or not review["start"] <= review["at"] < review["end"]):
        raise ValueError("Mốc duyệt phải nằm trong cue và y cần nằm trong vùng 0.20–0.74.")
    index = editable_caption_index(review, captions)
    if index is None:
        raise ValueError("Nhãn sửa cần trùng đúng một cue độc lập theo chữ và thời gian.")
    return index


def load_direction(timeline_path, direction_path=None):
    if direction_path is None:
        sibling = timeline_path.with_name(re.sub(r"^timeline-", "direction-", timeline_path.name))
        direction_path = sibling if sibling != timeline_path and sibling.is_file() else None
    return json.loads(Path(direction_path).read_text()) if direction_path else {}


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_review(notes, timeline_hash, export_hash, duration, captions):
    if (not isinstance(notes, dict) or notes.get("timeline_sha256") != timeline_hash
            or notes.get("export_sha256") != export_hash or not isinstance(notes.get("findings"), list)
            or not isinstance(notes.get("comments", []), list)):
        raise ValueError("Ghi chú duyệt phải thuộc đúng timeline và MP4 đã xem.")
    seen = set()
    for review in notes["findings"]:
        if not isinstance(captions, list):
            raise ValueError("Chỉ tự sửa nhãn từ danh sách cue JSON.")
        i = reviewed_caption(review, captions)
        if i in seen:
            raise ValueError("Có hai ghi chú đổi cùng một nhãn.")
        seen.add(i)
    for item in notes.get("comments", []):
        if (not isinstance(item, dict) or set(item) != {"at", "observation"}
                or type(item["at"]) not in (int, float) or not 0 <= item["at"] < duration
                or not isinstance(item["observation"], str) or not item["observation"].strip()):
            raise ValueError("Mỗi góp ý cần at nằm trong tập và observation có nội dung.")
    return notes


def screen_export(timeline_path, export_path, *, ffmpeg="ffmpeg", ffprobe="ffprobe", direction_path=None,
                  review_notes=None):
    timeline_path, export_path = Path(timeline_path).resolve(), Path(export_path).resolve()
    document = timeline_path.read_bytes()
    timeline = json.loads(document)
    direction = load_direction(timeline_path, direction_path)
    annotations = direction.get("shots", [])
    clips = timeline["clips"]
    if annotations and len(annotations) != len(clips):
        raise ValueError("Direction và timeline thuộc hai bản dựng khác nhau.")
    claims = {c["id"]: c["text"] for c in direction.get("claims", [])}
    spans, starts, focus = [], [], []
    marked = {}
    cursor = 0
    for i, clip in enumerate(clips):
        file = (timeline_path.parent / clip["file"]).resolve()
        start = clip.get("in", 0)
        end = clip.get("out")
        if end is None:
            end = video_duration(probe(file, ffprobe))
        frames = round((end - start) * FPS)
        if frames < 1:
            raise ValueError("Timeline có đoạn cắt thiếu khung hình.")
        annotation = annotations[i] if annotations else {}
        ranked = annotation.get("ranked_candidates", [])
        take = ranked[0]["take"] if ranked else {}
        candidate = take.get("candidate", {})
        names = {file.name}
        if timeline.get("platform") == "youtube":
            names.update(f"{platform}-{file.name}" for platform in ("youtube", "tiktok") if platform in file.parts)
        if candidate and (Path(candidate["source"]).name not in names or abs(candidate["in"]-start) > 1e-5
                          or abs(candidate["out"]-end) > 1e-5):
            raise ValueError("Đoạn nguồn trong direction khác timeline cần duyệt.")
        spans.append({"shot": annotation.get("scene", str(i + 1)), "start": cursor / FPS,
                      "end": (cursor + frames) / FPS, "file": clip["file"], "source_in": start,
                      "source_out": end, "observation": candidate.get("evidence"), "claims":
                          [claims.get(key, key) for key in annotation.get("claims", [])]})
        starts.append(cursor)
        focus.append(take.get("output_focus_box"))
        def mark(local, label):
            if 0 <= local < frames:
                marked.setdefault(cursor + local, []).append(label)
        if "frame_selection" in candidate:
            mark(candidate["frame_selection"]["action_frame"], "camera_action")
        for check in direction.get("product_test", {}).get("checks", []):
            if check["index"] == i:
                first = math.ceil((check["start"]-cursor/FPS)*FPS-1e-6)
                last = math.ceil((check["end"]-cursor/FPS)*FPS-1e-6)-1
                for index in {first, (first+last)//2, last}:
                    mark(index, "product_test")
        if transition := clip.get("incoming_transition"):
            validate_transition(transition, i, FPS)
            length = transition["frames"]
            if length > frames:
                raise ValueError("Cảnh tới quá ngắn cho số frame chuyển cảnh.")
            marked.setdefault(cursor - 1, []).append("before_transition")
            for local, label in ((0, "transition_in"), (length//2, "transition_mid"),
                                 (length-1, "transition_complete")):
                mark(local, label)
        if "detail_insert" in clip:
            insert = clip["detail_insert"]
            for local, label in ((insert["start_frame"]-1, "before_detail"), (insert["start_frame"], "first_detail"),
                                 (insert["end_frame"]-1, "last_detail"), (insert["end_frame"], "after_detail")):
                mark(local, label)
        cursor += frames

    info = probe(export_path, ffprobe)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
    if (not spans or not video or Fraction(video.get("avg_frame_rate") or "0") != FPS
            or abs(video_duration(info) - cursor/FPS) > 0.5/FPS):
        raise ValueError("Chọn MP4 toàn tập 30 fps có cùng thời lượng với timeline.")
    aspect = delivery_aspect(timeline)
    if direction.get("delivery", {}).get("aspect", aspect) != aspect:
        raise ValueError("Tỷ lệ của direction khác với timeline cần duyệt.")
    if (Fraction(video["width"], video["height"]) != Fraction(*canvas_size(aspect))
            or video.get("sample_aspect_ratio", "1:1") not in {"1:1", "N/A"}
            or any(s.get("rotation", 0) for s in video.get("side_data_list", []))):
        raise ValueError(f"Tỷ lệ hoặc hướng khung MP4 khác với timeline {aspect} cần duyệt.")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    captions = timeline.get("captions", [])
    if isinstance(captions, str):
        from edit import srt_cues
        captions = srt_cues((timeline_path.parent / captions).resolve())
    comparison = {(a+b)//2 for a, b in zip(starts, starts[1:] + [cursor])}
    comparison.update(marked)
    for cue in captions:
        midpoint = min(cursor - 1, max(0, round((cue["start"]+cue["end"])*FPS/2)))
        comparison.add(midpoint)
    changes, dark, thumbnails, isolated = picture_samples(export_path, ffmpeg, cursor, comparison)
    findings, human, cuts, proof = [], [], [], []

    def scene(at):
        return spans[max(0, bisect_right(starts, math.floor(at*FPS + 1e-6))-1)]

    def note(group, kind, start, end, detail, **extra):
        shot = scene(start)
        group.append({"code": kind, "start": round(start, 3), "end": round(end, 3), "shot": shot["shot"],
                      "source_file": shot["file"], "source_at": round(shot["source_in"] + start-shot["start"], 3),
                      "action": detail, **extra})

    boundaries = set(starts)
    for origin, clip in zip(starts, clips):
        if insert := clip.get("detail_insert"):
            boundaries.update(origin + insert[key] for key in ("start_frame", "end_frame"))
    for frame in isolated:
        if frame not in boundaries and frame + 1 not in boundaries:
            note(human, "isolated_frame", frame/FPS, (frame+1)/FPS,
                 "Hình đổi mạnh trong một frame rồi trở về. Kiểm tra có flash hoặc frame lạc trong cảnh.", frame=frame)

    if review_notes:
        notes = read_review(json.loads(Path(review_notes).read_text()), hashlib.sha256(document).hexdigest(),
                            file_hash(export_path), cursor/FPS, timeline.get("captions"))
        for item in notes.get("comments", []):
            at = item["at"]
            note(human, "editor_comment", at, min(cursor/FPS, at + 1/FPS),
                 item["observation"], origin="visual_review", inspected_at=at)
        for review in notes["findings"]:
            note(findings, "caption_background", review["start"], review["end"], review["observation"],
                 origin="visual_review", inspected_at=review["at"],
                 repair={"kind": "restyle_reviewed_caption", "review": review})
    for index, delivered in thumbnails.items():
        i = bisect_right(starts, index) - 1
        shot = spans[i]
        source_at = shot["source_in"] + (index - starts[i]) / FPS
        local = index - starts[i]
        raw = source_picture(ffmpeg, (timeline_path.parent / shot["file"]).resolve(), source_at, clips[i], local,
                             aspect=aspect)
        transition = clips[i].get("incoming_transition")
        transition_check = {}
        if transition and local < transition["frames"] and len(raw) == PROXY_BYTES:
            outgoing = thumbnails[starts[i]-1]
            progress = (local + 1) / transition["frames"]
            reference = reference_transition(outgoing, raw, 36, transition["kind"], progress)
            hard_match = compare_picture(raw, delivered)
            expected_match = compare_picture(reference, delivered)
            transition_check = {"transition": transition["kind"], "incoming_fraction": round(progress, 3),
                                "hard_cut_luma_match": hard_match}
            if (progress <= .55 and hard_match is not None and expected_match is not None
                    and hard_match > expected_match + .12):
                note(human, "check_transition", index/FPS, (index+1)/FPS,
                     "Khung MP4 giống một cú cắt thẳng hơn chuyển cảnh đã chọn. Rà hai góc ở mốc này.")
            raw = reference
        match = compare_picture(raw, delivered)
        insert = clips[i].get("detail_insert")
        close = insert and insert["start_frame"] <= local < insert["end_frame"]
        subject = compare_picture(raw, delivered, focus[i]) if focus[i] and not close else None
        shot.setdefault("picture_samples", []).append({"at": round(index/FPS, 3), "source_at": round(source_at, 3),
                                                       "frame_luma_match": match, "subject_luma_match": subject, **transition_check,
                                                       **({"frame": index, "check": marked[index]} if index in marked else {})})
        if (match is not None and match < 0.45) or (subject is not None and subject < 0.40):
            note(human, "compare_source_frame", index/FPS, (index+1)/FPS,
                 "So khung MP4 với mốc raw: kiểm tra đúng take, crop và lớp phủ trên vùng chứng minh.",
                 frame_luma_match=match, subject_luma_match=subject)
    begin = None
    for index, value in enumerate([*dark, False]):
        if value and begin is None:
            begin = index
        elif not value and begin is not None:
            if index - begin >= 3:
                note(findings, "dark_frames", begin/FPS, index/FPS,
                     "Xem cụm khung gần đen trên MP4. Nếu không phải fade chủ ý, dịch mép cắt hoặc thay đoạn raw.")
            begin = None
    for item in direction.get("transcript", {}).get("omitted", []):
        shot = next(s for s in spans if s["shot"] == item["shot"])
        note(human, "partial_subtitle", shot["start"], shot["end"],
             f"Rà câu SRT {item['line']} bị bỏ ở mép cắt của {item['source']}.", text=item["text"])
    continuity = {
        "vochongconhau": "Nghe hai phía điểm cắt. Rà câu thoại bị cụt, hướng di chuyển và phản ứng của hai người.",
        "u40saphuu": "So vị trí con trỏ và trạng thái màn hình trước và sau điểm cắt. Rà bước bị bỏ qua.",
        "tri-lowtech": "Xem tay và vị trí sản phẩm ở hai phía điểm cắt. Nếu động tác nhảy, dịch cut tới cùng pha.",
    }.get(timeline.get("channel"), "So khớp chuyển động, hướng nhìn và tiếng hiện trường ở hai bên điểm cắt.")
    continuity = {
        "interview": "Nghe trọn câu trước và sau điểm cắt. Rà khẩu hình và nhịp nghỉ của người nói.",
        "tutorial": "So trạng thái màn hình và vị trí thao tác, tránh bỏ mất bước.",
        "performance": "Nghe nhịp và đuôi âm hai phía điểm cắt. Kiểm tra đồng bộ với động tác trên hình.",
        "action": "Đối chiếu hướng di chuyển và pha hành động qua điểm cắt.",
    }.get(direction.get("delivery", {}).get("profile"), continuity)
    for i, knot in enumerate(starts[1:], 1):
        a, b = spans[i-1], spans[i]
        local = changes[max(starts[i-1]+1, knot-4):knot] + changes[knot+1:min(cursor, knot+5, round(b["end"]*FPS))]
        score = changes[knot]
        base = statistics.median(local) if local else 0
        cuts.append({"at": round(knot/FPS, 3), "from": a["shot"], "to": b["shot"],
                     "picture_difference": round(score, 2), "adjacent_motion": round(base, 2)})
        if a["file"] == b["file"] and abs(b["source_in"] - a["source_out"]) > 0.4 and score > max(11, 3*base):
            note(human, "continuity", knot/FPS, min(b["end"], knot/FPS + 0.3),
                 continuity, previous_source_out=a["source_out"])
    for i, cue in enumerate(captions):
        start, end = cue["start"], cue["end"]
        shot = scene(start)
        motion = cue.get("motion", "still")
        read = reading_seconds(cue) + (cue.get("motion_duration", .20) * (2 if motion == "fade" else 1)
                                       if motion != "still" else 0)
        if read > end - start + 0.20:
            future = [c["start"] for j, c in enumerate(captions) if i != j and c["end"] > end]
            limit = min([shot["end"], *future])
            extend = math.ceil((start + read)*FPS) / FPS
            repair = {}
            visual_matches = [m["frame_luma_match"] for m in shot["picture_samples"] if m["frame_luma_match"] is not None]
            if (visual_matches and min(visual_matches) >= 0.45 and isinstance(timeline.get("captions"), list)
                    and "pointer" not in cue and extend <= limit
                    and len([s for s in spans if start < s["end"] and end > s["start"]]) == 1):
                repair = {"repair": {"kind": "extend_caption", "index": i, "end": extend}}
            note(findings, "caption_read_time", start, end,
                 "Giữ nhãn đủ thời gian đọc trong cảnh, hoặc rút câu.", text=cue["text"],
                 reading_seconds=round(read, 2), **repair)
        if shot["claims"] or cue.get("pointer"):
            note(human, "picture_proof", start, end,
                 "Kiểm tra chủ thể có hiện cùng lúc với chữ và đầu nét có chỉ đúng chi tiết khi tay di chuyển.",
                 text=cue["text"], claims=shot["claims"], observed_in_raw=shot["observation"])
    beds = list(music_windows(timeline, cursor/FPS))
    mix = []
    levels = []
    if not has_audio:
        note(findings, "missing_audio", 0, cursor/FPS, "Kiểm tra map luồng và xuất lại MP4 có âm thanh.")
    else:
        mix = audio_samples(export_path, 0, cursor/FPS, ffmpeg)
        levels = mix_envelope(mix)
        quiet_start = None
        for i, db in enumerate([*levels, 0]):
            if db < -72 and quiet_start is None:
                quiet_start = i
            elif db >= -72 and quiet_start is not None:
                if i - quiet_start >= 25:
                    note(human, "quiet_mix", quiet_start/50, min(i/50, cursor/FPS),
                         "Nghe đầu và cuối đoạn gần im trên MP4 để xác nhận khoảng nghỉ là chủ ý.")
                quiet_start = None
        if len(levels) > 10 and min(levels[-3:]) > -23 and levels[-1] > statistics.median(levels[-10:])-5:
            note(human, "hard_audio_end", max(0, cursor/FPS-0.25), cursor/FPS,
                 "Nghe lại đuôi MP4. Mức tiếng còn cao sát khung cuối; kiểm tra câu nhạc và tiếng phòng có kết thúc tự nhiên.")
    # These cues can lead the picture and outlive several cuts. Check the
    # final AAC against the recording on its own clock, once per cue.
    field_checks = []
    for cue in timeline.get("field_audio", []):
        if not has_audio:
            break
        a, duration = cue["at"], cue["out"] - cue["in"]
        b = a + duration
        raw = field_reference((timeline_path.parent / cue["file"]).resolve(), cue, duration, ffmpeg)
        decoded = mix[round(a*AUDIO_RATE):round(b*AUDIO_RATE)]
        windows = audio_evidence(decoded, raw, None)
        scores = [w["source_match"] for w in windows]
        score = round(statistics.median(scores), 3) if len(scores) >= 2 else None
        field_checks.append(dict(shot=cue["shot"], source=cue["source"], role=cue["role"],
                                 start=a, end=b, windows=windows, median_match=score))
        # A quiet ambience under music can be intentional. Speech merits
        # listening even if it was too short for reliable automatic matching.
        if cue["role"] == "speech" and (score is None or score < .5):
            note(human, "listen_to_field_audio", a, b,
                 f"Nghe lại lời từ {cue['source']} và bản xuất. Kiểm tra điểm vào, tiếng nền và cuối câu.",
                 median_match=score)
    for start, end in direction.get("sound", {}).get("proof", []):
        if not has_audio:
            break
        # Adjacent protected shots can be a merged interval. Match against each original source separately.
        for shot in spans:
            a, b = max(start, shot["start"]), min(end, shot["end"])
            if b-a < 0.7:
                continue
            file = (timeline_path.parent / shot["file"]).resolve()
            if not any(s["codec_type"] == "audio" for s in probe(file, ffprobe)["streams"]):
                note(findings, "missing_proof_source_audio", a, b,
                     "Nguồn làm bằng chứng thiếu luồng âm thanh. Chọn đoạn có tiếng thật hoặc đổi nhận định.")
                continue
            raw = audio_samples(file, shot["source_in"] + a-shot["start"], b-a, ffmpeg)
            decoded = mix[round(a*AUDIO_RATE):round(b*AUDIO_RATE)]
            reference = None
            bed_index = next((i for i, (_, begin, stop) in enumerate(beds)
                              if begin <= a + 1e-6 and b <= stop + 1e-6), None)
            if bed_index is not None:
                music = beds[bed_index][0]
                offset = a - music.get("at", 0) + music.get("in", 0)
                if "out" not in music or offset + b-a <= music["out"]:
                    reference = audio_samples((timeline_path.parent / music["file"]).resolve(),
                                              offset, b-a, ffmpeg, loop=True)
            windows = audio_evidence(decoded, raw, reference)
            proof.append({"shot": shot["shot"], "start": a, "end": b, "windows": windows})
            masked = [w for w in windows if w["music_match"] is not None and w["music_match"] >= 0.72
                      and w["music_match"] > max(0.4, w["source_match"] + 0.22)]
            if len(masked) >= 2:
                note(findings, "music_over_proof", a, b,
                     "Nhạc nền khớp bản mix mạnh hơn tiếng gốc tại nhiều mốc thử. Tắt nhạc trong đoạn chứng minh.",
                     repair={"kind": "mute_music", "bed": bed_index,
                             "start": max(0, a-music.get("at", 0)), "end": b-music.get("at", 0)})
            elif len(windows) < 2 or statistics.median(w["source_match"] for w in windows) < 0.55:
                note(human, "listen_to_source", a, b,
                     "Nghe A/B đoạn raw với MP4; tiếng trong bản mix chưa khớp nguồn đủ rõ để xác nhận tự động.")
    tests = {}
    master = timeline.get("finishing")
    if master:
        from finishing import levels as measure_master, validate_mix
        validate_mix(timeline)
        actual = measure_master(export_path, ffmpeg) if has_audio else {}
        tests["finishing"] = dict(master, decoded=actual)
        expected = master["preview_aac"]["lufs"]
        if actual.get("true_peak") is not None and actual["true_peak"] > -1.0:
            note(findings, "true_peak", 0, cursor/FPS, "Đỉnh âm sau AAC vượt -1 dBTP. Rà lại mức âm.")
        if expected is not None and (actual.get("lufs") is None or abs(expected-actual["lufs"]) > .5):
            note(findings, "mix_level", 0, cursor/FPS, "Độ lớn bản xuất lệch so với bản phối thử. Rà lại tiếng.")
    if plan := direction.get("product_test"):
        if master:
            plan = {**plan, "checks": [
                dict(c, expected_db=c["expected_db"] + master["gain_db"]) if c.get("sound") else c
                for c in plan["checks"]]}
        from product_test import screen_test
        tests["product_test"] = screen_test(plan, clips, spans, mix, timeline_path.parent,
                                            ffmpeg, note, findings, human)
    return {**tests, "timeline": str(timeline_path), "timeline_sha256": hashlib.sha256(document).hexdigest(),
            "export": str(export_path), "aspect": aspect, "duration": cursor/FPS, "decoded_frames": cursor, "shots": spans,
            "cuts": cuts, "audio_proof": proof, "field_checks": field_checks,
            "mix_audio": {"mono_sample_rate": AUDIO_RATE,
                "decoded_seconds": round(len(mix)/AUDIO_RATE, 3), "block_ms": 20,
                "last_100ms_dbfs": levels[-5:]}, "findings": findings, "human_review": human}


def repair_screening(timeline_path, report, output_path):
    """Apply only scoped findings to a sibling timeline. Original media and schedule stay untouched."""
    timeline_path, output_path = Path(timeline_path).resolve(), Path(output_path).resolve()
    data = timeline_path.read_bytes()
    if (str(timeline_path) != report["timeline"] or hashlib.sha256(data).hexdigest() != report["timeline_sha256"]
            or output_path.parent != timeline_path.parent or output_path.suffix != ".json" or "raw" in output_path.parts):
        raise ValueError("Cần đúng timeline đã rà và một đường dẫn JSON mới cùng thư mục.")
    timeline = json.loads(data)
    actions = []
    for finding in report["findings"]:
        action = finding.get("repair")
        if not action:
            continue
        if action["kind"] == "extend_caption":
            timeline["captions"][action["index"]]["end"] = action["end"]
        elif action["kind"] == "restyle_reviewed_caption":
            review = action["review"]
            i = reviewed_caption(review, json.loads(data)["captions"])
            cue = timeline["captions"][i]
            cue.pop("backplate", None)
            cue.update(style=review["style"], y=review["y"])
        elif action["kind"] == "mute_music":
            music = music_tracks(timeline)[action.get("bed", 0)]
            existing = music.get("mute_ranges", [])
            merged = merge_intervals(sorted([*existing, [action["start"], action["end"]]]))
            if merged == existing:
                continue
            music["mute_ranges"] = merged
        else:
            raise ValueError("Cách sửa chưa có trong bộ duyệt.")
        actions.append(action)
    if actions:
        from edit import get_tool, store_versioned_json
        if "finishing" in timeline:
            from finishing import prepare, reset_finish
            profile = timeline["finishing"]["profile"]
            reset_finish(timeline)
            direction = load_direction(timeline_path) or {"delivery": {"profile": profile}}
            prepare(timeline, output_path, direction, get_tool("ffmpeg"))
        store_versioned_json(output_path, timeline, "Timeline đã sửa")
    return actions
