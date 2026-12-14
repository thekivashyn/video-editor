"""J/L cuts from reviewed camera recordings. Keep the link to source and picture ID."""

from copy import deepcopy
import os

from cut import seconds
from library import checksum


def spans(entries, positions, total, sources):
    if not isinstance(entries, list):
        raise ValueError("field_audio cần danh sách đoạn tiếng camera.")
    occupied = []
    for cue in entries:
        if not isinstance(cue, dict) or cue.get("reviewed") is not True:
            raise ValueError("Nghe đoạn tiếng gốc rồi xác nhận reviewed=true trong field_audio.")
        shot, name = cue.get("shot"), cue.get("source")
        if not isinstance(shot, str) or shot not in positions or not isinstance(name, str) or name not in sources:
            raise ValueError("field_audio cần shot và source trong intake.")
        if cue.get("role") not in ("speech", "ambience") or "file" in cue or "asset" in cue:
            raise ValueError("field_audio cần role speech hoặc ambience và tên nguồn camera.")
        source = sources[name]
        if not source.get("has_audio", True):
            raise ValueError(f"{name} không có tiếng camera.")
        a = seconds(cue.get("in"), "field_audio.in", source["duration"])
        b = seconds(cue.get("out"), "field_audio.out", source["duration"])
        origin, length = positions[shot]
        at = seconds(cue.get("at", 0), "field_audio.at", length)
        start = origin+at-seconds(cue.get("lead", 0), "field_audio.lead", origin+at)
        stop = start+(b-a)
        if at >= length or b-a < .04 or stop > total+1e-7 or stop <= origin:
            raise ValueError(f"Tiếng của {shot} phải giao cảnh đã chọn và nằm trọn trong bản dựng.")
        if any(start < end-1e-7 and stop > first+1e-7 for first, end in occupied):
            raise ValueError("Hai đoạn field_audio chồng nhau. Rà điểm nối âm thanh.")
        occupied.append((start, stop))
        yield cue, start, stop


def prepare(cut, positions, total, reports, sources, folder, master, ffmpeg, measure):
    from sound_design import bounded, clamp
    decisions, fingerprints = [], {}
    for cue, start, stop in spans(cut["field_audio"], positions, total, sources):
        path = (folder / sources[cue["source"]]["path"]).resolve()
        if not path.is_file():
            raise ValueError(f"Thiếu bản ghi {path.name}.")
        if path not in fingerprints:
            fingerprints[path] = checksum(path)
        cue["source_sha256"] = fingerprints[path]
        levels = measure(path, cue["in"], stop-start, ffmpeg)
        if not levels or levels["peak_dbfs"] < -58 or levels["duration"]+.04 < stop-start:
            raise ValueError(f"Rà tiếng quá nhỏ hoặc bị thiếu trong {path.name}.")
        speech = cue["role"] == "speech"
        target = -19 if speech else -32
        db = min(target-levels["rms_dbfs"], -4-levels["peak_dbfs"])-master
        bounded(cue.setdefault("db", round(clamp(db, -40, 12), 2)), "field_audio.db", -60, 12)
        cue.setdefault("highpass", 85 if speech else 55)
        length = stop-start
        fade = bounded(cue.setdefault("fade_in", min(.04 if speech else .18, length/4)),
                       "field_audio.fade_in", 0, length)
        bounded(cue.setdefault("fade_out", min(.07 if speech else .22, length/4)),
                "field_audio.fade_out", 0, length-fade)
        covered = []
        for r in reports:
            if start >= r["out"]-1e-7 or stop <= r["in"]+1e-7:
                continue
            if r["role"] in ("proof", "speech"):
                raise ValueError(f"field_audio đè tiếng cần giữ của {r['shot']}.")
            covered.append(r["shot"])
        decisions.append(dict(shot=cue["shot"], source=cue["source"], role=cue["role"],
                              start=start, end=stop, covered=covered, source_in=cue["in"],
                              source_out=cue["out"], db=cue["db"], peak_dbfs=levels["peak_dbfs"]))
    return decisions


def compile_track(edit, positions, total, sources, source_folder, output_folder, fps):
    """Recompute all intersections after a shot move. Never silently cut off the tail."""
    result = []
    for original, start, end in spans(edit["field_audio"], positions, total, sources):
        cue = deepcopy(original)
        path = (source_folder / sources[cue["source"]]["path"]).resolve()
        cue.update(file=os.path.relpath(path, output_folder), at=start)
        cue.pop("lead", None)
        for (key, (origin, duration)), clip in zip(positions.items(), edit["clips"], strict=True):
            a, b = max(start-origin, 0.), min(duration, end-origin)
            if b-a <= 1e-7:
                continue
            if clip.get("protect_audio"):
                raise ValueError(f"Không được che tiếng quan trọng của {key}.")
            # A fractional-millisecond overlap at a cut still needs a valid
            # envelope. Extend it towards the inside of this picture only.
            if b-a < .001:
                a = max(0., b-.001)
                b = min(duration, a+.001)
            clip.setdefault("source_mute_ranges", []).append([a, b])
        result.append(cue)
    from sound_design import merge_intervals
    for clip in edit["clips"]:
        if "source_mute_ranges" in clip:
            clip["source_mute_ranges"] = merge_intervals(sorted(clip["source_mute_ranges"]))
    edit["field_audio"] = result
    # Layout was tested on each picture separately. Reunite the fragments on
    # the audio clock and keep one stable rectangle while the line is spoken.
    captions = edit.get("captions")
    if not isinstance(captions, list):
        return
    words, regular = {}, []
    for caption in captions:
        key = caption.pop("field_line", None)
        if key is None:
            regular.append(caption)
        else:
            words.setdefault(tuple(key), []).append(caption)
    if not words:
        return
    for (i, j), fragments in words.items():
        cue = result[i]
        line = cue["captions"][j]
        caption = max(fragments, key=lambda c:c["end"]-c["start"])
        for src, dst in (("in", "start"), ("out", "end")):
            caption[dst] = round((cue["at"]+line[src]-cue["in"])*fps)/fps
        regular.append(caption)
    edit["captions"] = sorted(regular, key=lambda c:c["start"])


def caption_intents(entries, positions, total, sources, fps):
    """Use the recording's clock, including words heard before or after a picture cut."""
    result, subtitles = [], []
    for number, (cue, start, stop) in enumerate(spans(entries, positions, total, sources)):
        words = cue.get("captions", [])
        if not isinstance(words, list) or (words and cue["role"] != "speech"):
            raise ValueError("Phụ đề field_audio chỉ dùng trên danh sách lời thoại.")
        previous = cue["in"]
        for index, line in enumerate(words, 1):
            if not isinstance(line, dict) or not isinstance(line.get("text"), str) or not line["text"].strip():
                raise ValueError("Mỗi câu field_audio cần text, in, out theo giây camera.")
            a, b = (seconds(line.get(k), "Mốc câu thoại", cue["out"]) for k in ("in", "out"))
            if a < previous or b <= a:
                raise ValueError("Câu ở ngoài đoạn tiếng hoặc chồng câu trước.")
            previous = b
            first, last = [round((start+t-cue["in"])*fps) for t in (a,b)]
            if last <= first:
                raise ValueError("Câu field_audio ngắn hơn một frame.")
            subtitles.append(dict(shot=cue["shot"], source=cue["source"], line=index,
                                  text=line["text"], start=first/fps, end=last/fps))
            for key, (origin, duration) in positions.items():
                begin = max(0, first-round(origin*fps))
                end = min(round(duration*fps), last-round(origin*fps))
                if end > begin:
                    result.append(dict(shot=key, start=begin/fps, end=end/fps, text=line["text"],
                                       field_line=[number,index-1], line_seconds=(last-first)/fps,
                                       purpose="dialogue", style="editorial", motion="still", backplate=True))
    return result, subtitles
