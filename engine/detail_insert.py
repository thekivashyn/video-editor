"""Cut closer within the same camera take while keeping its action and audio continuous."""

import math


def number(value, name, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} cần nằm trong khoảng {low:g}–{high:g}.")
    return value


def framing(config):
    zoom = number(config["zoom"], "detail_insert.zoom", 1.15, 1.55)
    focus = config["focus"]
    if not isinstance(focus, list) or len(focus) != 2:
        raise ValueError("detail_insert.focus cần [x, y] trong khung dọc sau crop.")
    return zoom, [number(v, "detail_insert.focus", 0, 1) for v in focus]


def panel_box(config):
    panel = config.get("panel")
    if not isinstance(panel, list) or len(panel) != 4:
        raise ValueError("detail_insert.panel cần [x, y, rộng, cao] theo khung sau crop.")
    x, y, w, h = [number(v, "detail_insert.panel", 0, 1) for v in panel]
    if min(w, h) < .10 or x+w > 1 or y+h > 1:
        raise ValueError("Ô phóng chi tiết cần đủ lớn và nằm trọn trong hình.")
    return x, y, w, h


def plan_insert(config, shot, captions, fps):
    if not isinstance(config, dict) or not {"source", "at", "duration", "zoom", "focus"} <= config.keys():
        raise ValueError("detail_insert cần source, at, duration, zoom và focus.")
    zoom, focus = framing(config)
    at = number(config["at"], "detail_insert.at", 0, math.inf)
    duration = number(config["duration"], "detail_insert.duration", .4, 4)
    info = {"source": config["source"], "source_at": at, "focus": focus, "zoom": zoom}
    start = math.floor((at - shot["in"]) * fps + .5)
    stop = start + round(duration * fps)
    if config["source"] != shot["source"] or start < 0 or stop > round((shot["out"] - shot["in"]) * fps):
        return None, {**info, "status": "outside_take"}
    for cue in captions:
        if cue["shot"] == shot["id"] and cue["start"] < stop/fps and start/fps < cue["end"]:
            return None, {**info, "status": "overlaps_caption", "text": cue["text"]}
    insert = {"start_frame": start, "end_frame": stop, "zoom": zoom, "focus": focus}
    if "panel" in config:
        x, y, w, h = panel_box(config)
        if x <= focus[0] < x+w and y <= focus[1] < y+h:
            return None, {**info, "status": "panel_covers_target"}
        insert["panel"] = list(config["panel"])
    return insert, {**info, **insert, "status": "used"}


def crop_filter(insert, width, height, output=None):
    zoom, (x, y) = framing(insert)
    out_w, out_h = output or (width, height)
    w = 2 * round(out_w / (zoom * 2))
    h = 2 * round(out_h / (zoom * 2))
    left = max(0, min(width - w, round((x * width - w / 2) / 2) * 2))
    top = max(0, min(height - h, round((y * height - h / 2) / 2) * 2))
    return f"crop={w}:{h}:{left}:{top},scale={out_w}:{out_h}:flags=lanczos,setsar=1"


def insert_filter(insert, width, height, frames, tag):
    start, stop = insert["start_frame"], insert["end_frame"]
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= frames:
        raise ValueError("Hai mốc frame của detail_insert phải nằm trong cảnh.")
    # trim preserves PTS. Framesync passes the main picture before the detail starts
    # and after its EOF. The original audio follows one uninterrupted source timeline.
    x = y = 0
    detail = crop_filter(insert, width, height)
    if "panel" in insert:
        left, top, w, h = panel_box(insert)
        x, y = 2*round(left*width/2), 2*round(top*height/2)
        detail = crop_filter(insert, width, height, (2*round(w*width/2), 2*round(h*height/2)))
        rim = max(1, round(width*.002))
        detail += (f",drawbox=t={rim*2}:color=0x332f2c,"
                   f"drawbox=x={rim}:y={rim}:w=iw-{rim*2}:h=ih-{rim*2}:t={rim}:color=0xffedcb")
    return (f",split[base{tag}][close{tag}];[close{tag}]trim=start_frame={start}:end_frame={stop},"
            f"{detail}[detail{tag}];"
            f"[base{tag}][detail{tag}]overlay=x={x}:y={y}:eof_action=pass:repeatlast=0")
