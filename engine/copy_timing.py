"""Place a caption around an observed event in the selected camera take."""

import math

from caption_art import caption_look, reading_seconds
from cut import seconds


def time_to_evidence(cue, take, *, channel, fps=30):
    """Return the retimed cue and a decision, or silence with its reason.

    The anchor uses raw seconds. Optional before/after request settled padding
    around that frame; reading time has priority when a cut is close to it.
    """
    if "evidence_time" not in cue:
        return cue, None
    anchor = cue["evidence_time"]
    if not isinstance(anchor, dict) or not isinstance(anchor.get("source"), str) or not anchor["source"].strip():
        raise ValueError("evidence_time cần source và at theo giây của clip gốc.")
    if type(fps) is not int or fps <= 0:
        raise ValueError("FPS phải là số nguyên dương.")
    at = seconds(anchor.get("at"), "evidence_time.at", math.inf)
    before = seconds(anchor.get("before", 0.12), "evidence_time.before", 36000)
    after = seconds(anchor.get("after", 0.30), "evidence_time.after", 36000)
    decision = {"source": anchor["source"], "source_at": at}
    if anchor["source"] != take["source"]:
        return None, {**decision, "status": "source_mismatch"}
    begin, end = take["in"], take["out"]
    if not begin <= at < end:
        return None, {**decision, "status": "outside_take"}

    frames = round((end - begin) * fps)
    read = math.ceil(reading_seconds(cue) * fps - 1e-8)
    if read > frames:
        return None, {**decision, "status": "too_short", "available_frames": frames, "reading_frames": read}
    event = min(frames - 1, math.floor((at - begin) * fps + .5))
    style, motion, _ = caption_look(cue, channel)
    transition = seconds(cue.get("motion_duration", 0.16 if style == "pop" else 0.20),
                         "Thời gian motion caption", 0.7)
    entrance = math.ceil(transition * fps - 1e-8) if motion != "still" else 0
    exit_frames = entrance if motion == "fade" else 0
    timed = dict(cue)
    del timed["evidence_time"]
    if entrance > event or event >= frames - exit_frames or entrance + read + exit_frames > frames:
        timed["motion"] = "still"
        entrance = exit_frames = 0

    preceding = math.ceil(before * fps - 1e-8)
    following = math.ceil(after * fps - 1e-8)
    hold = min(frames - entrance - exit_frames, max(read, preceding + 1 + following))
    settled = max(entrance, min(event - preceding, frames - exit_frames - hold))
    timed.update(start=(settled - entrance) / fps, end=(settled + hold + exit_frames) / fps)
    return timed, {**decision, "status": "aligned", "event_frame": event, "reading_frames": read,
                   "settled_frames": [settled, settled + hold], "motion": timed.get("motion", motion),
                   "source_caption_in": round(begin + timed["start"], 6),
                   "source_caption_out": round(begin + timed["end"], 6)}
