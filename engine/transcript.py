"""Cut reviewed SRT dialogue by line number and conform it to the final edit."""

import math
import re
from bisect import bisect_right

from cut import seconds


def srt_time(value):
    match = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)(?:[.,](\d{1,6}))?", value)
    if not match:
        raise ValueError(f"Mốc SRT không hợp lệ {value!r}.")
    hours, minutes, secs, fraction = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + int(secs) + float("0." + (fraction or "0"))


def srt_cues(path):
    cues = []
    for block in re.split(r"\n[ \t]*\n+", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        try:
            start, end = lines[0].split("-->", 1)
            a, b = srt_time(start.strip()), srt_time(end.split()[0])
            text = "\n".join(lines[1:]).strip()
            if not text or b <= a:
                raise ValueError
        except (ValueError, IndexError):
            raise ValueError(f"Rà lại thời gian và nội dung câu {len(cues)+1} trong {path.name}.") from None
        cues.append({"start": a, "end": b, "text": text})
    return cues


def load_transcripts(brief, intake, folder):
    paths = brief.get("transcripts", {})
    if not isinstance(paths, dict) or ("transcripts" in brief and not paths):
        raise ValueError("transcripts cần ánh xạ tên clip trong intake tới tệp SRT.")
    if "subtitles" in brief and (not paths or brief["subtitles"] not in ("sidecar", "both")):
        raise ValueError("subtitles dùng với transcripts, chọn sidecar hoặc both.")
    durations = {s["file"]: s["duration"] for s in intake["sources"]}
    tracks = {}
    for name, path in paths.items():
        if name not in durations or not isinstance(path, str) or not path.lower().endswith(".srt"):
            raise ValueError(f"Rà tên nguồn hoặc đường dẫn SRT của {name}.")
        cues = srt_cues((folder / path).resolve())
        cursor = 0
        for n, cue in enumerate(cues, 1):
            if cue["start"] < cursor or cue["end"] > durations[name] + .001:
                raise ValueError(f"Câu {n} của {name} chồng thời gian, sai thứ tự hoặc vượt clip.")
            cursor = cue["end"]
        tracks[name] = (cues, [c["end"] for c in cues])
    return tracks


def bind_lines(beat, tracks, durations):
    """Use whole utterances. Handles cannot cross the adjacent utterance."""
    lines = beat["lines"]
    if (not isinstance(lines, dict) or set(lines) - {"source", "first", "last", "lead", "tail"}
            or any(key in beat for key in ("candidates", "queries", "query", "frame_edit"))):
        raise ValueError("Dùng lines riêng với source, first, last và khoảng đệm lead, tail.")
    source = lines.get("source")
    if not isinstance(source, str) or source not in tracks:
        raise ValueError(f"Cảnh {beat['id']} thiếu transcripts cho nguồn lời thoại.")
    cues, _ = tracks[source]
    first = lines.get("first")
    last = lines.get("last", first)
    if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(cues):
        raise ValueError(f"Chọn câu first đến last từ 1 đến {len(cues)} của {source}.")
    a = cues[first-2]["end"] if first > 1 else 0
    b = cues[last]["start"] if last < len(cues) else durations[source]
    start = max(a, cues[first-1]["start"] - seconds(lines.get("lead", .12), "lead", math.inf))
    stop = min(b, cues[last-1]["end"] + seconds(lines.get("tail", .18), "tail", math.inf))
    beat["candidates"] = [{"source": source, "in": start, "out": stop, "reviewed": True,
                           "evidence": " ".join(c["text"] for c in cues[first-1:last]),
                           "source_lines": [first, last]}]


def conform(shots, tracks, fps):
    cursor = 0
    kept, omitted, intents = [], [], []
    for shot in shots:
        source = shot["source"]
        start, end = shot["in"], shot["out"]
        frames = round((end - start) * fps)
        if source in tracks and not shot.get("mute_source"):
            cues, ends = tracks[source]
            for index in range(bisect_right(ends, start + 1e-7), len(cues)):
                cue = cues[index]
                if cue["start"] >= end - 1e-7:
                    break
                context = {"source": source, "line": index+1, "shot": shot["id"], "text": cue["text"]}
                if cue["start"] < start - 1e-7 or cue["end"] > end + .001:
                    omitted.append({**context, "reason": "cut_through_line"})
                    continue
                a = max(0, round((cue["start"] - start) * fps))
                b = min(frames, round((cue["end"] - start) * fps))
                if b <= a:
                    omitted.append({**context, "reason": "shorter_than_frame"})
                    continue
                kept.append({**context, "start": (cursor+a)/fps, "end": (cursor+b)/fps})
                intents.append({"shot": shot["id"], "text": cue["text"], "purpose": "dialogue",
                                "motion": "still", "style": "editorial", "backplate": True,
                                "start": a/fps, "end": b/fps, "keep_phrases": []})
        cursor += frames
    return {"cues": kept, "omitted": omitted}, intents


def serialize(cues):
    def stamp(at):
        whole, ms = divmod(round(at * 1000), 1000)
        minutes, secs = divmod(whole, 60)
        hours, mins = divmod(minutes, 60)
        return f"{hours:02d}:{mins:02d}:{secs:02d},{ms:03d}"

    return "".join(f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n"
                   for i, c in enumerate(cues, 1))
