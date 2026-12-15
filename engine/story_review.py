"""Editorial review of the chosen TikTok cuts. No upload or schedule access."""

from pathlib import Path
import math
import re

from copy_desk import hook_notes
from cut import read_object, seconds
from intent import words


def source_path(path, clip):
    return (path.parent / clip["file"]).resolve()


def matching_direction(path, project):
    """A rebuild may reuse its original direction only if all source cuts still match."""
    name = path.name.replace("timeline-", "direction-", 1)
    if name == path.name:
        return None
    choices = [path.with_name(name)]
    if path.parent.parent.name == "rebuild":
        choices.append(path.parents[2] / "series" / path.parent.name / name)
    for candidate in choices:
        if not candidate.is_file():
            continue
        if candidate.parent != path.parent:
            original = candidate.with_name(path.name)
            if not original.is_file():
                continue
            old = read_object(original)
            if [source_path(original, c) for c in old["clips"]] != [source_path(path, c) for c in project["clips"]]:
                continue
        trace = read_object(candidate)
        shots = trace.get("shots", [])
        if len(shots) != len(project["clips"]):
            continue
        for shot, clip in zip(shots, project["clips"]):
            ranked = shot.get("ranked_candidates", [])
            take = ranked[0]["take"]["candidate"] if ranked else {}
            if (take.get("source") != Path(clip["file"]).name or take.get("in") != clip.get("in", 0)
                    or take.get("out") != clip.get("out")):
                break
        else:
            return trace, candidate
    return None


def opening(path, project, direction):
    cues = project.get("captions", [])
    if not cues and project.get("graphics") and direction:
        titles = direction[1].with_name(path.name.replace("timeline-", "titles-", 1))
        if titles.is_file():
            cues = read_object(titles).get("cues", [])
    for cue in sorted(cues, key=lambda c: c.get("start", 0)):
        if cue.get("start", 0) >= 3:
            break
        text = " ".join(cue[k].strip() for k in ("text", "one", "two") if cue.get(k))
        if text:
            return text
    return ""


def past_hooks(folder, paths):
    result = []
    for entry in paths:
        path = (folder / entry).resolve()
        project = read_object(path)
        text = opening(path, project, matching_direction(path, project))
        if text:
            result.append(text)
    return result


def still_sources(path, manifest):
    if not manifest.get("intake"):
        return set()
    intake = (path.parent / manifest["intake"]).resolve()
    if not intake.is_file():
        return set()
    return {(intake.parent / item["path"]).resolve()
            for item in read_object(intake)["sources"] if item.get("still_source")}


def input_timelines(inputs):
    """Read only the cut versions named in the manifest, never the newest glob."""
    seen = set()
    for item in inputs:
        path = item.resolve()
        obj = read_object(path)
        if "episodes" not in obj:
            pairs = [(path, obj)]
            manifest = path.parent.parent.parent / "series.json"
            stills = still_sources(manifest, read_object(manifest)) if (
                path.parent.parent.name in ("series", "rebuild") and manifest.is_file()) else set()
        else:
            stills = still_sources(path, obj)
            pairs = []
            for ep in obj["episodes"]:
                cut = (path.parent / ep["cut"]).resolve()
                if not cut.is_relative_to(path.parent) or not re.fullmatch(r"cut-v[0-9]{2,}\.json", cut.name):
                    raise ValueError(f"Đường dẫn cut ngoài series hoặc thiếu phiên bản ở {cut}.")
                timeline = cut.with_name(cut.name.replace("cut-", "timeline-", 1))
                project = read_object(timeline)
                if project.get("export_episode") != ep["slug"] or project.get("export_product") != obj["product"]:
                    raise ValueError(f"Timeline khác tập hoặc sản phẩm trong manifest ở {timeline}.")
                pairs.append((timeline, project))
        if not pairs:
            raise ValueError(f"Thiếu tập trong {path.name}.")
        for timeline, project in pairs:
            if timeline in seen:
                raise ValueError(f"Timeline lặp trong đầu vào ở {timeline}.")
            seen.add(timeline)
            yield timeline, project, stills


def shot_spans(path, project, fps):
    """Use the engine's integer output clock and resolved media identities."""
    cursor = 0
    if not project.get("clips"):
        raise ValueError(f"Thiếu clips trong {path}.")
    for index, clip in enumerate(project["clips"]):
        start = seconds(clip.get("in", 0), "in", math.inf)
        end = seconds(clip.get("out"), "out", math.inf)
        frames = round((end - start) * fps)
        if frames < 1:
            raise ValueError(f"Cảnh {index + 1} trong {path} thiếu frame.")
        first = round(start * fps)
        yield source_path(path, clip), first, first+frames, cursor
        cursor += frames


def merge(spans):
    """Union intervals on each source so that a replay counts once per pair."""
    result = {}
    for source, start, end, _ in sorted(spans):
        ranges = result.setdefault(source, [])
        if ranges and ranges[-1][1] >= start:
            ranges[-1] = (ranges[-1][0], max(end, ranges[-1][1]))
        else:
            ranges.append((start, end))
    return result


def overlap(spans, prior):
    for src, a, b, at in spans:
        for left, right in prior.get(src, ()):
            start, end = max(left, a), min(right, b)
            if end > start:
                yield src, start, end, at + start - a


def unique_frames(spans):
    return sum(b-a for ranges in merge(spans).values() for a, b in ranges)


def fresh_proof(checks, spans, prior, fps, stills):
    """Suggest an intact, unused test for a second opening. Never recut protected audio."""
    for check in checks:
        if check["start"] < 3 or check["end"] - check["start"] < .8:
            continue
        src, a, b, at = spans[check["index"]]
        left, right = round(check["in"] * fps), round(check["out"] * fps)
        if src in stills or src.name != check["source"] or left < a or right > b:
            continue
        if abs(at + left - a - check["start"] * fps) > 1:
            continue
        if not any(overlap([(src, left, right, at)], prior)):
            return {"label": check["label"], "start": round(check["start"], 2),
                    "end": round(check["end"], 2), "sound": check.get("sound", False)}
    return None


def review_series(items, fps=30):
    results, earlier, history, hooks, questions = [], [], [], [], {}
    channel = None
    for path, project, stills in items:
        channel = channel or project["channel"]
        if project.get("platform", "tiktok") != "tiktok" or project["channel"] != channel:
            raise ValueError("So các tập TikTok của cùng một kênh.")
        slug = project.get("export_episode") or path.parent.name
        spans = list(shot_spans(path, project, fps))
        duration = sum(b-a for _, a, b, _ in spans)
        motion = [span for span in spans if span[0] not in stills]
        motion_frames = sum(b-a for _, a, b, _ in motion)
        raw_frames = unique_frames(motion)
        history_union = merge(history)
        seen = list(overlap(motion, history_union))
        # Opening time is screen time, even when the same shot plays twice.
        reused_open = sum(max(0, min(b-a, 3*fps-at)) for _, a, b, at in seen)
        closest = None
        for name, previous in earlier:
            matches = list(overlap(motion, previous))
            count = unique_frames(matches)
            if not count or (closest and count <= closest["frames"]):
                continue
            src, a, b, at = max(matches, key=lambda x: x[2]-x[1])
            closest = dict(episode=name, frames=count, seconds=round(count/fps, 2),
                           source=src.name, raw_at=round(a/fps, 2), at=round(at/fps, 2), end=round((at+b-a)/fps, 2))
        direction = matching_direction(path, project)
        trace = direction[0] if direction else {}
        test = trace.get("product_test", {})
        question = trace.get("question", "")
        text = opening(path, project, direction)
        notes = hook_notes(text, hooks)
        if words(question) and words(question) in questions:
            notes.append(f"Cùng câu hỏi với {questions[words(question)]}. Chọn một tình huống sử dụng khác.")
        if not direction:
            notes.append("Thiếu direction khớp nguồn và điểm cắt. Rà lại mốc chứng minh trên phim.")
        elif not test.get("checks"):
            notes.append("Chỉ rõ cảnh trả lời câu hỏi trong product_test.")
        elif test["first"] > 3:
            notes.append("Thử đưa thao tác đầu lên sớm hơn, giữ trọn lúc thấy kết quả.")
        alternate = None
        if motion_frames < duration:
            notes.append(f"Có {(duration-motion_frames)/fps:.2f}s hình tĩnh theo intake. Rà từng nhãn, giữ chuyển động thật ở cảnh thử.")
        if reused_open >= fps or spans[0][0] in stills:
            alternate = fresh_proof(test.get("checks", []), spans, history_union, fps, stills)
            if alternate:
                note = (f"Thử mở B từ {alternate['start']:.2f}–{alternate['end']:.2f}s · {alternate['label']}. "
                        "Đổi câu hỏi cho khớp, bỏ lần chiếu trùng ở thân bài.")
                if alternate["sound"]:
                    note += " Giữ tiếng thu thật và đuôi âm."
                notes.append(note)
            else:
                notes.append("Tìm góc chưa dùng trong raw hoặc quay thêm một tình huống riêng cho câu hỏi này.")
        if closest and closest["frames"] >= .3 * raw_frames:
            notes.append("Rà đoạn trùng dài nhất. Giữ bằng chứng cần thiết, thay phần minh họa bằng cảnh dùng thật.")
        if motion_frames - raw_frames >= 2 * fps:
            notes.append("Rà cảnh chiếu lại trong tập. Chỉ giữ nếu giúp soi chi tiết mới.")
        results.append(dict(episode=slug, timeline=str(path), question=question, opening=text,
                            duration=round(duration/fps, 2), first=test.get("first"),
                            payoff=test.get("payoff"), payoff_end=test.get("payoff_end"),
                            unique_seconds=round(raw_frames/fps, 2), still_seconds=round((duration-motion_frames)/fps, 2),
                            new_seconds=round((raw_frames-unique_frames(seen))/fps, 2),
                            reused_open_seconds=round(reused_open/fps, 2), closest=closest,
                            alternate=alternate, notes=notes))
        if words(question):
            questions[words(question)] = slug
        if text:
            hooks.append(text)
        earlier.append((slug, merge(motion)))
        history.extend(motion)
    return {"channel": channel, "fps": fps, "episodes": results}


def markdown(report):
    def cell(s):
        return str(s).replace("|", "／").replace("\n", " ")
    def moment(value):
        return "—" if value is None else f"{value:.2f}"
    rows = report["episodes"]
    has_payoff = any(row["payoff"] for row in rows)
    lines = [f"# {report['channel']} · Rà cách kể của {len(rows)} tập", "",
             "Đọc theo thứ tự đầu vào. Các mốc tính bằng giây. Dấu — nghĩa là thiếu dữ liệu tương ứng.",
             "Cột **Thử** ghi lúc bắt đầu bằng chứng đầu tiên. " +
             ("**Kết quả** ghi lúc xem trọn cảnh trả lời đã đánh dấu." if has_payoff else
              "Loạt này chưa đánh dấu riêng thời điểm trả lời xong câu hỏi."),
             "**Mở lặp** tính trong 3 giây đầu so với toàn bộ tập trước. **Mới / riêng** tính phần nguồn chưa từng dùng trên tổng nguồn của tập sau khi gộp các đoạn chiếu lại.",
             "", "| Tập | Chữ mở | Thử | " + ("Kết quả | " if has_payoff else "") + "Mở lặp | Mới / riêng | Chung nhiều nhất |",
             "| --- | --- | ---: | " + ("---: | " if has_payoff else "") + "---: | ---: | --- |"]
    for row in rows:
        pair = row["closest"]
        best = f"{cell(pair['episode'])} · {pair['seconds']:.2f}" if pair else "—"
        answer = f"| {moment(row['payoff_end'])} " if has_payoff else ""
        lines.append(f"| {cell(row['episode'])} | {cell(row['opening']) or '—'} | {moment(row['first'])} "
                     f"{answer}| {row['reused_open_seconds']:.2f} "
                     f"| {row['new_seconds']:.2f} / {row['unique_seconds']:.2f} | {best} |")
    lines += ["", "## Các đoạn nên xem lại", ""]
    for row in rows:
        if not row["notes"]:
            continue
        lines += [f"### {row['episode']}", ""]
        if row["question"]:
            lines.append(f"*{cell(row['question'])}*\n")
        if pair := row["closest"]:
            lines.append(f"- Chung với {pair['episode']} · đoạn dài nhất ở {pair['at']:.2f}–{pair['end']:.2f}s "
                         f"trên phim, từ {pair['source']} giây {pair['raw_at']:.2f}.")
        lines += ["- " + note for note in row["notes"]] + [""]
    if not any(row["notes"] for row in rows):
        lines += ["Chưa có cảnh báo tự động. Xem lại mở bài khi tắt tiếng và bật tiếng.", ""]
    lines += ["## Cách đọc", "",
              "So đường dẫn nguồn và mốc frame trên timeline. Tách riêng hình tĩnh khi intake có still_source. Cùng một đoạn vẫn được tính khi đổi chữ, crop hoặc nhạc. "
              "File chép khác đường dẫn và góc máy khác có thể kể lại cùng một ý mà máy bỏ sót. Chữ lấy từ captions hoặc phiếu titles, chưa đọc chữ trong pixel.",
              "", "Gợi ý nội bộ khi mở dùng lại từ 1 giây, một cặp trùng từ 30% nguồn riêng của tập sau, "
              "tự chiếu lại từ 2 giây hoặc bắt đầu thử sau giây 3. TikTok không công bố các mốc này là ngưỡng vi phạm. "
              "Khi dựng lại, giữ nguyên thao tác, tiếng chứng minh và điều kiện thử. Xem trọn MP4 trước khi duyệt.", ""]
    return "\n".join(lines)
