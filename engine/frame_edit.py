"""Place a fixed-length cut around an observed action on the output frame grid."""

import math

from cut import seconds


class WindowUnavailable(ValueError):
    """A valid frame request cannot use this take."""


def _grid_time(at, fps):
    # Round away only float noise from values already computed as frame / fps.
    value = at * fps
    integer = round(value)
    return integer if abs(value - integer) <= 1e-8 else value


def select_window(take, window, *, fps=30, cues=()):
    """Choose the feasible in-frame nearest the requested position of the action.

    Input times are absolute seconds in the reviewed source. Phase 0 puts the
    action on the first frame and phase 1 on the last. Frame ranges in the
    decision are half-open and use the output rate, also for VFR sources.
    """
    if window is None:
        return take, None
    if not isinstance(window, dict) or type(fps) is not int or fps < 1:
        raise ValueError("Cửa sổ cần một đối tượng và FPS nguyên dương.")
    source = take["source"]
    if take.get("reviewed") is False or window.get("source", source) != source:
        raise WindowUnavailable(f"Cửa sổ cần đúng nguồn đã duyệt: {source}.")
    begin = seconds(take["in"], "Mốc đầu đã duyệt", math.inf)
    end = seconds(take["out"], "Mốc cuối đã duyệt", math.inf)
    at = seconds(window.get("at"), "Mốc thao tác trong raw", math.inf)
    duration = seconds(window.get("duration"), "Thời lượng cảnh", math.inf)
    phase = window.get("phase", .5)
    if type(phase) not in (int, float) or not 0 <= phase <= 1:
        raise ValueError("phase của thao tác cần nằm trong khoảng 0–1.")

    first = math.ceil(_grid_time(begin, fps))
    stop = math.floor(_grid_time(end, fps))
    length = math.floor(_grid_time(duration, fps) + .5)
    if length < 1:
        raise ValueError("Cửa sổ cần dài ít nhất một frame.")
    if length > stop - first:
        raise WindowUnavailable(f"{source}: cần {length} frame, đoạn đã duyệt có {max(0, stop-first)} frame trọn vẹn.")

    evidence = []
    for cue in cues:
        if "evidence_time" in cue:
            anchor = cue["evidence_time"]
            if not isinstance(anchor, dict) or not isinstance(anchor.get("source"), str):
                raise ValueError("evidence_time cần source và at theo giây của clip gốc.")
            if anchor["source"] == source:
                evidence.append(seconds(anchor.get("at"), "evidence_time.at", math.inf))

    earliest, latest = first, stop - length
    for point in (at, *evidence):
        if not begin <= point < end:
            raise WindowUnavailable(f"{source}: mốc {point:g}s nằm ngoài đoạn raw đã duyệt.")
        t = _grid_time(point, fps)
        # A boundary equal to the observed instant belongs to the next shot.
        earliest = max(earliest, math.floor(t) - length + 1)
        latest = min(latest, math.floor(t))
    if earliest > latest:
        raise WindowUnavailable(f"{source}: cửa sổ {length} frame không chứa đủ mốc thao tác và bằng chứng.")

    action = math.floor(_grid_time(at, fps) + .5)
    offset = math.floor(phase * (length - 1) + .5)
    start = min(latest, max(earliest, action - offset))
    action = min(start + length - 1, action)
    selected = {**take, "in": start / fps, "out": (start + length) / fps}
    return selected, {"source": source, "fps": fps, "reviewed_in": begin, "reviewed_out": end,
                      "source_in": selected["in"], "source_out": selected["out"],
                      "source_window_frames": [start, start + length], "frames": length,
                      "source_at": at, "source_action_frame": action, "action_frame": action - start,
                      "phase": phase, "evidence_times": evidence}
