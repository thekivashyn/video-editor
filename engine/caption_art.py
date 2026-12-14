"""Place shot-relative caption cues in clear, readable areas of the delivery canvas."""

from copy import deepcopy
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unicodedata


# Leave room for common TikTok controls. A project can supply a tighter area.
SAFE_AREA = (0.065, 0.13, 0.76, 0.64)
LOOKS = {
    "hook": ("editorial", "rise", 0.27),
    "proof": ("paper", "fade", 0.37),
    "action": ("marker", "rise", 0.31),
    "close": ("editorial", "fade", 0.66),
    "dialogue": ("editorial", "fade", 0.74),
}
CHANNEL_LOOKS = {
    "u40saphuu": {
        "hook": ("editorial", "fade", 0.26),
        "proof": ("editorial", "still", 0.67),
        "action": ("workbench", "slide", 0.64),
    },
    "vochongconhau": {
        "hook": ("editorial", "fade", 0.32),
        "proof": ("editorial", "fade", 0.55),
        "action": ("paper", "fade", 0.58),
        "dialogue": ("editorial", "still", 0.74),
    },
}
STYLE_SIZE = {
    "editorial": (65, 89, 18, 20), "marker": (65, 89, 18, 20),
    "paper": (65, 89, 54, 32), "workbench": (60, 86, 50, 30),
    "pill": (57, 57, 36, 36), "pop": (76, 76, 46, 46),
}
CUE_OPTIONAL = ("style", "motion", "motion_duration", "hero", "highlight", "label", "subline", "texture", "pointer",
                "backplate", "finish")


def coordinate(value, label, high=1):
    if type(value) not in (float, int) or not 0 <= value <= high:
        raise ValueError(f"{label} phải trong khoảng 0–{high:.3f}.")
    return value


def rectangle(value):
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError("Vùng giữ rõ cần [x, y, rộng, cao] trên khung sau crop.")
    x, y, w, h = (coordinate(entry, "Tọa độ vùng giữ rõ") for entry in value)
    if not w or not h or x + w > 1.000001 or y + h > 1.000001:
        raise ValueError("Vùng giữ rõ phải nằm trong khung hình và có diện tích.")
    return x, y, x + w, y + h


def text_units(text):
    units = 0
    for char in unicodedata.normalize("NFD", text):
        if unicodedata.combining(char):
            continue
        if char.isspace() or char in "iIl1.,:;!|'":
            units += 0.31
        elif unicodedata.east_asian_width(char) in {"W", "F"}:
            units += 1.0
        elif char in "mMWw" or char.isupper():
            units += 0.69
        else:
            units += 0.55
    return units


QUANTITY_WITH_UNIT = re.compile(
    r"(?<!\w)\d+(?:[.,]\d+)*\s+(?:mm|cm|km|m|mg|kg|g|ml|l|ms|fps|hz|khz|mhz|ghz|"
    r"mb|gb|tb|mah|wh|w|db|giây|phút|giờ|đồng|°c|%)(?!\w)", re.IGNORECASE
)


def balance_lines(text, highlight, limit, *, keep_phrases=None):
    """Suggest one balanced wrap while keeping an emphasized phrase intact."""
    if "\n" in text or text_units(text) <= limit:
        return text
    words = text.split()
    protected_breaks = set()
    if keep_phrases is not None:
        normalized = unicodedata.normalize("NFC", " ".join(words)).casefold()
        spans = [m.span() for m in QUANTITY_WITH_UNIT.finditer(normalized)]
        for phrase in keep_phrases:
            phrase = unicodedata.normalize("NFC", " ".join(phrase.split())).casefold()
            spans.extend(m.span() for m in re.finditer(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", normalized))
        for index, space in enumerate(re.finditer(" ", normalized), 1):
            if any(begin <= space.start() < end for begin, end in spans):
                protected_breaks.add(index)
    options = []
    for split in range(1, len(words)):
        if split in protected_breaks:
            continue
        left, right = " ".join(words[:split]), " ".join(words[split:])
        if highlight and highlight.casefold() not in (left + "\n" + right).casefold():
            continue
        a, b = text_units(left), text_units(right)
        if max(a, b) <= limit:
            options.append((abs(a - b), left, right))
    if options:
        _, left, right = min(options)
        return left + "\n" + right
    return text


def reading_seconds(cue):
    value = " ".join(cue[key] for key in ("text", "subline", "label") if cue.get(key))
    characters = len(unicodedata.normalize("NFC", "".join(value.split())))
    words = len(value.split())
    return max(0.85, characters / 15, words / 3.4)


def caption_look(intent, channel):
    purpose = intent.get("purpose", "action")
    if not isinstance(purpose, str) or purpose not in LOOKS:
        raise ValueError("Caption cần purpose là hook, proof, action, close hoặc dialogue.")
    style, motion, y = CHANNEL_LOOKS.get(channel, {}).get(purpose, LOOKS[purpose])
    if intent.get("subline") and "style" not in intent:
        style = "editorial"
    return intent.get("style", style), intent.get("motion", motion), y


def validate_finish(cue):
    if "finish" in cue and (cue.get("style") != "paper" or cue["finish"] not in ("field_note", "signal_tab")):
        raise ValueError("finish dùng cho paper và nhận field_note hoặc signal_tab.")


def prepare_cue(intent, duration, fps, channel):
    text, purpose = intent.get("text"), intent.get("purpose", "action")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Caption cần câu chữ.")
    style, motion, y = caption_look(intent, channel)
    cue = {"shot": intent["shot"], "text": text.strip(), "style": style, "motion": motion}
    cue.update({key: deepcopy(intent[key]) for key in CUE_OPTIONAL if key in intent})
    cue.setdefault("hero", purpose == "hook" and text_units(cue["text"]) <= 12)
    if cue["style"] not in STYLE_SIZE or cue["motion"] not in {"still", "rise", "slide", "spring", "fade"}:
        raise ValueError("Style hoặc motion của caption chưa được hỗ trợ.")
    if type(cue["hero"]) is not bool:
        raise ValueError("hero nhận true hoặc false.")
    if "backplate" in cue and (type(cue["backplate"]) is not bool or (cue["backplate"] and cue["style"] != "editorial")):
        raise ValueError("backplate nhận true hoặc false. Nền bổ sung dùng cho chữ editorial.")
    for field in ("label", "subline"):
        if field not in cue:
            continue
        value = cue[field]
        if not isinstance(value, str) or not value.strip() or "\n" in value:
            raise ValueError(f"{field} cần một dòng chữ.")
        cue[field] = value.strip()
    if "subline" in cue and cue["style"] != "editorial":
        raise ValueError("subline dùng với style editorial.")
    if "texture" in cue and cue["style"] != "paper":
        raise ValueError("Texture caption dùng với style paper.")
    validate_finish(cue)
    highlight = cue.get("highlight")
    if "highlight" in cue and (
        not isinstance(highlight, str) or not highlight.strip() or highlight.casefold() not in cue["text"].casefold()
    ):
        raise ValueError("highlight cần là cụm từ có trong caption.")
    point_size = STYLE_SIZE[cue["style"]][int(cue["hero"])]
    phrases = intent.get("keep_phrases")
    if "keep_phrases" in intent and (not isinstance(phrases, list) or any(
            not isinstance(p, str) or not p.strip() or len(p.splitlines()) != 1 for p in phrases)):
        raise ValueError("keep_phrases cần danh sách cụm từ có nội dung, mỗi cụm nằm trên một dòng.")
    cue["text"] = balance_lines(cue["text"], cue.get("highlight"), 720 / point_size, keep_phrases=phrases)

    start = coordinate(intent.get("start", min(0.12, max(0, duration - 1 / fps))), "Caption start", duration)
    read = reading_seconds(cue)
    motion_time = coordinate(cue.get("motion_duration", 0.16 if cue["style"] == "pop" else 0.20),
                             "Thời gian motion caption", 0.7)
    if motion_time < 0.04:
        raise ValueError("Thời gian motion caption cần ít nhất 0.04 giây.")
    lead = motion_time if cue["motion"] != "still" else 0
    if cue["motion"] == "fade":
        lead *= 2
    end = coordinate(intent.get("end", min(duration, start + read + lead + 0.24)), "Caption end", duration)
    if end - start < 1 / fps - 1e-8:
        raise ValueError(f"Caption của {cue['shot']} cần hiện ít nhất một khung hình.")
    cue.update(start=round(start, 6), end=round(end, 6))
    # Avoid rounding a clamped end past the exact frame boundary in compile_cut.
    cue["end"] = min(cue["end"], duration)
    notes = []
    if "field_line" in intent:
        cue["field_line"] = intent["field_line"]
    if intent.get("line_seconds", end-start) + 0.02 < read + lead:
        notes.append("Chữ hiện nhanh, nên rút câu hoặc giữ hình lâu hơn.")
    if cue["text"].count("\n") > 1:
        notes.append("Tiêu đề quá hai dòng, nên rút câu cho dễ nhìn.")
    return cue, read, notes, y


def estimate_size(cue):
    regular, hero, pad_x, pad_y = STYLE_SIZE[cue["style"]]
    size = hero if cue.get("hero") else regular
    lines = 0
    line_width = 0
    for line in cue["text"].split("\n"):
        width = text_units(line) * size
        lines += max(1, math.ceil(width / 785))
        line_width = max(line_width, min(790, width))
    if cue.get("subline"):
        line_width = max(line_width, min(790, text_units(cue["subline"]) * size * 0.62))
    if cue["style"] in {"pill", "pop"}:
        line_width = 820
    height = size * 1.27 * lines + pad_y + 8
    height += 0.85 * size if cue.get("subline") else 0
    if cue.get("label"):
        line_width = max(line_width, len(cue["label"]) * 21)
        height += 45
    return (line_width + pad_x + 8) / 1080, height / 1920


def measure_captions(cues, channel, *, folder=None, swift="swift"):
    """Measure renderer output in one Swift pass for precise solid-caption bounds."""
    folder = Path(folder or ".").resolve()
    renderer = Path(__file__).with_name("caption.swift").resolve()
    with tempfile.TemporaryDirectory(prefix=".caption-measure-") as temporary:
        scratch = Path(temporary)
        payload = [{**cue, "texture": str(folder / cue["texture"])} if cue.get("texture") else cue for cue in cues]
        source = scratch / "cues.json"
        source.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [str(swift), "-module-cache-path", str(scratch / "swift-cache"), str(renderer),
             str(source), str(scratch), channel, "1080", "editorial"],
            capture_output=True, text=True,
        )
        if result.returncode:
            raise ValueError(f"Không đo được caption: {result.stderr.strip()}")
        sizes = []
        for index in range(len(cues)):
            with (scratch / f"caption-{index}.png").open("rb") as asset:
                header = asset.read(24)
            if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
                raise ValueError(f"Thiếu kích thước ảnh caption {index + 1}.")
            width, height = struct.unpack(">II", header[16:24])
            sizes.append((width / 1080, height / 1920))
    return sizes


def avoid_boxes(items, cue, duration):
    boxes = []
    for item in items:
        if isinstance(item, dict):
            start = coordinate(item.get("start", 0), "Mốc đầu vùng giữ rõ", duration)
            end = coordinate(item.get("end", duration), "Mốc cuối vùng giữ rõ", duration)
            box = rectangle(item.get("rect"))
            if start >= end:
                raise ValueError("Vùng giữ rõ theo thời gian cần start trước end.")
            if start < cue["end"] and end > cue["start"]:
                boxes.append(box)
        else:
            boxes.append(rectangle(item))
    return boxes


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def inside(point, box):
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]


def segment_hits(a, b, box):
    near, far = 0, 1
    for axis in range(2):
        delta = b[axis] - a[axis]
        if abs(delta) < 1e-8:
            if not box[axis] <= a[axis] <= box[axis + 2]:
                return False
            continue
        ends = sorted(((box[axis] - a[axis]) / delta, (box[axis + 2] - a[axis]) / delta))
        near, far = max(near, ends[0]), min(far, ends[1])
        if near > far:
            return False
    return True


def leader_sweep_hits(anchor, first, last, box):
    """The moving tip traces a segment and its leader sweeps the enclosed triangle."""
    edges = ((anchor, first), (first, last), (last, anchor))
    if any(segment_hits(a, b, box) for a, b in edges):
        return True
    # If no edge crosses the rectangle, it can still be entirely inside the triangle.
    x, y = box[:2]
    turns = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in edges]
    return min(turns) > 0 or max(turns) < 0


def pointer_ranges(pointer, duration):
    """Validate cue-relative, half-open intervals during which a target was observed."""
    ranges = pointer.get("visible_ranges")
    if not isinstance(ranges, list) or not ranges:
        raise ValueError("Pointer cần ít nhất một khoảng nhìn rõ trong visible_ranges.")
    points = pointer.get("points")
    if not isinstance(points, list) or not points or any(not isinstance(point, dict) for point in points):
        raise ValueError("Pointer theo dõi cần các mốc points.")
    times = [coordinate(point.get("at", 0), "Mốc pointer", duration + 1e-7) for point in points]
    if any(first >= last for first, last in zip(times, times[1:])):
        raise ValueError("Mốc pointer phải tăng dần.")
    checked = []
    point_index = 0
    for interval in ranges:
        if not isinstance(interval, dict):
            raise ValueError("Mỗi khoảng nhìn rõ cần start và end tính từ đầu caption.")
        start = coordinate(interval.get("start"), "Mốc đầu khoảng nhìn rõ", duration)
        # A compiled cue may gain or lose a few floating-point bits at its shot offset.
        end = min(duration, coordinate(interval.get("end"), "Mốc cuối khoảng nhìn rõ", duration + 1e-7))
        if start >= end or (checked and start < checked[-1]["end"]):
            raise ValueError("Các khoảng nhìn rõ cần tăng dần, có thời lượng và không chồng nhau.")
        if point_index == len(times) or not start <= times[point_index] < end:
            raise ValueError("Mỗi khoảng nhìn rõ cần ít nhất một mốc bám và points chỉ nằm trong các khoảng này.")
        while point_index < len(times) and times[point_index] < end:
            point_index += 1
        checked.append({"start": start, "end": end})
    if point_index != len(times):
        raise ValueError("Có mốc bám pointer nằm ngoài các khoảng nhìn rõ.")
    return checked


def pointer_geometry(pointer):
    if not isinstance(pointer, dict) or not isinstance(pointer.get("points"), list) or not pointer["points"]:
        raise ValueError("Pointer caption cần ít nhất một điểm bám trong points.")
    samples = pointer["points"]
    points = [pointer_point(sample) for sample in samples]
    if "visible_ranges" not in pointer:
        return points, list(zip(points, points[1:])) or [(points[0], points[0])]
    # A reacquired detail can be on the other side of a label or a hand.
    # Only visible runs contribute to either collision test.
    segments = []
    first = 0
    for interval in pointer["visible_ranges"]:
        index = first
        while index < len(samples) and samples[index].get("at", 0) < interval["end"]:
            index += 1
        run = points[first:index]
        if len(run) == 1:
            segments.append((run[0], run[0]))
        else:
            segments.extend(zip(run, run[1:]))
        first = index
    return points, segments


def pointer_point(point):
    if not isinstance(point, dict):
        raise ValueError("Điểm pointer cần x và y theo tỷ lệ của khung hình.")
    return tuple(coordinate(point.get(axis), f"Pointer {axis}") for axis in ("x", "y"))


def obstacle_bends(obstacles):
    for a, b, c, d in obstacles:
        middle_x, middle_y = (a + c) / 2, (b + d) / 2
        for margin in (0.025, 0.06, 0.12):
            left, top, right, bottom = a - margin, b - margin, c + margin, d + margin
            for x in (left, middle_x, right):
                yield x, top
                yield x, bottom
            yield left, middle_y
            yield right, middle_y


def place_pointer(pointer, box, obstacles, geometry=None):
    center = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    points, segments = geometry or pointer_geometry(pointer)
    # The pointed-at detail can lie inside the kept-clear object. Separate hand or
    # UI rectangles can be supplied as pointer obstacles when the leader should skirt them.
    routes = [None, *obstacle_bends(obstacles)]
    if "via" in pointer:
        routes = [pointer_point(pointer["via"])]
    choices = []
    for via in routes:
        if via and (inside(via, box) or not inside(via, (0.035, 0.1, 0.94, 0.85))):
            continue
        anchor = via or center
        cost = sum(
            (via is not None and segment_hits(center, via, block))
            or any(leader_sweep_hits(anchor, first, last, block) for first, last in segments)
            for block in obstacles if not all(inside(target, block) for target in points)
        )
        distance = 0
        for target in points:
            path = [center, via, target] if via else [center, target]
            distance += sum(math.hypot((a[0] - b[0]) * 9, (a[1] - b[1]) * 16) for a, b in zip(path, path[1:]))
        if not via and not cost:
            return None, 0
        choices.append((cost, distance, via))
    if not choices:
        return None, 1
    cost, _, via = min(choices, key=lambda option: option[:2])
    return ({"x": round(via[0], 4), "y": round(via[1], 4)} if via else None), cost


def layout(cue, intent, size, clear, placed, pointer_clear, safe, default_y, *, background=None,
           comparison=None):
    width, height = size
    left, top, right, bottom = safe
    shift = 0.023 if cue["motion"] == "slide" else 0
    drift = {"rise": 0.012, "spring": 0.021}.get(cue["motion"], 0)
    preferred_y = coordinate(intent.get("y", default_y), "Vị trí y")
    preferred_x = coordinate(intent.get("x", left), "Vị trí x")
    min_y, max_y = max(0.2, top + height + drift), min(0.9, bottom - drift)
    min_x, max_x = max(0.03, left + shift), min(0.9, right - width, 0.96 - width)
    overflow = min_x > max_x or min_y > max_y
    min_x, min_y = min(0.9, min_x), min(0.9, min_y)
    max_x, max_y = max(min_x, max_x), max(min_y, max_y)
    xs = [preferred_x, min_x, (min_x + max_x) / 2, max_x]
    ys = [preferred_y, min_y, 0.27, 0.35, 0.44, 0.61, 0.70, max_y]
    for a, b, c, d in clear + placed:
        xs.extend((a - width - 0.006, c + shift + 0.006))
        ys.extend((b - drift - 0.006, d + height + drift + 0.006))
    xs = sorted({min(max_x, max(min_x, x)) for x in xs})
    ys = sorted({min(max_y, max(min_y, y)) for y in ys})
    pointer = cue.get("pointer")
    targets, target_segments = pointer_geometry(pointer) if "pointer" in cue else ([], [])
    picks = []
    for y in ys:
        for x in xs:
            box = (x - shift, y - height - drift, x + width, y + drift)
            hit = sum(segment_hits(a, b, box) for a, b in target_segments)
            concurrent = sum(overlap(box, other) for other in placed) / (width * height)
            subject = sum(overlap(box, other) for other in clear) / (width * height)
            fit = 120 * hit + 20 * concurrent + 10 * subject
            fit += 1.5 * abs(y - preferred_y) + 0.28 * abs(x - preferred_x)
            picks.append((fit, x, y, box, concurrent, subject, hit))
    via, hits = None, 0
    chosen = min(picks)
    if targets:
        best = math.inf
        for trial in sorted(picks):
            if trial[0] >= best:
                break
            trial_via, trial_hits = place_pointer(pointer, trial[3], pointer_clear + placed, (targets, target_segments))
            score = trial[0] + 0.65 * trial_hits + (0.07 if trial_via else 0)
            if score < best:
                best, chosen, via, hits = score, trial, trial_via, trial_hits
    if background is not None:
        baseline, base_hits = chosen, hits

        def reading(position):
            _, x, y, *_ = position
            # Measure the stable PNG extent. The swept motion bounds above still
            # reserve extra room for the entrance while checking collisions.
            bounds = (x, y - height, x + width, y)
            metrics = background(bounds)
            coordinate(metrics.get("penalty"), "Điểm khó đọc của caption")
            return {**metrics, "bounds": [round(value, 4) for value in bounds]}

        before = after = reading(baseline)
        best = baseline[0] + 0.65 * hits + (0.07 if via else 0) + before["penalty"]
        for trial in picks:
            # Moving text onto a product or another caption to find darker
            # pixels would undo the semantic decision made by the layout.
            if (trial == baseline or trial[0] >= best or trial[4] > baseline[4] + 1e-8
                    or trial[5] > baseline[5] + 1e-8 or trial[6] > baseline[6]):
                continue
            sample = reading(trial)
            if before["penalty"] - sample["penalty"] < 0.12:
                continue
            trial_via, trial_hits = place_pointer(pointer, trial[3], pointer_clear + placed,
                                                   (targets, target_segments)) if targets else (None, 0)
            score = trial[0] + 0.65 * trial_hits + (0.07 if trial_via else 0) + sample["penalty"]
            if trial_hits <= base_hits and score < best:
                best, chosen, via, hits, after = score, trial, trial_via, trial_hits, sample
        if comparison is not None:
            comparison.update(moved=chosen != baseline, before=before, after=after)
    _, x, y, box, concurrent, subject, hit = chosen
    return x, y, box, concurrent, subject, hit, overflow, via, hits


def plan_captions(shots, intents, channel="tri-lowtech", *, fps=30, measure=None, safe_area=SAFE_AREA,
                  resolve_pointer=None, prepare_background=None, canvas=(1080, 1920)):
    """Return ordinary cut-ready caption cues and explicit layout/reading findings."""
    if type(fps) is not int or fps <= 0:
        raise ValueError("fps cần là một số nguyên dương.")
    safe = rectangle(safe_area)
    by_id, order = {}, {}
    for index, shot in enumerate(shots):
        name = shot["id"]
        if name in by_id:
            raise ValueError(f"ID cảnh bị trùng khi bố trí caption: {name!r}.")
        duration = round((shot["out"] - shot["in"]) * fps) / fps
        if duration < 1 / fps:
            raise ValueError(f"Cảnh {name!r} quá ngắn để đặt caption.")
        by_id[name], order[name] = (shot, duration), index

    prepared = []
    for intent in intents:
        if intent.get("shot") not in by_id:
            raise ValueError(f"Caption không có cảnh đã chọn: {intent.get('shot')!r}.")
        shot, duration = by_id[intent["shot"]]
        cue, read, notes, default_y = prepare_cue(intent, duration, fps, channel)
        if resolve_pointer and "pointer" in cue:
            resolve_pointer(cue, shot)
        if isinstance(cue.get("pointer"), dict) and "visible_ranges" in cue["pointer"]:
            cue["pointer"]["visible_ranges"] = pointer_ranges(cue["pointer"], cue["end"] - cue["start"])
        prepared.append((intent, cue, shot, duration, read, notes, default_y))
    prepared.sort(key=lambda entry: (order[entry[1]["shot"]], entry[1]["start"]))
    cues = [entry[1] for entry in prepared]
    sizes = measure(cues, channel) if measure and cues else [estimate_size(cue) for cue in cues]
    # Both measurement paths use a 1080 × 1920 reference. Swift renders at the
    # short side of the actual canvas, so transform both axes before collision tests.
    w, h = canvas
    if canvas != (1080, 1920):
        scale = min(w, h) / 1080
        sizes = [(x * 1080 * scale / w, y * 1920 * scale / h) for x, y in sizes]

    occupancy = {name: [] for name in by_id}
    report = []
    for (intent, cue, shot, duration, read, notes, default_y), size in zip(prepared, sizes, strict=True):
        subject = avoid_boxes(shot.get("avoid", []) + intent.get("avoid", []), cue, duration)
        active = [occupied for start, end, occupied in occupancy[cue["shot"]]
                  if start < cue["end"] and end > cue["start"]]
        obstacles = avoid_boxes(shot.get("pointer_avoid", []) + intent.get("pointer_avoid", []), cue, duration)
        background, comparison = None, {}
        if prepare_background and not cue.get("backplate") and cue["style"] in {"editorial", "pop", "marker"}:
            # Swift backs the whole marker when it has no explicit highlight.
            # Its label and any unhighlighted words are drawn over the footage.
            highlight = cue.get("highlight", cue["text"])
            full_marker = highlight.casefold().split() == cue["text"].casefold().split()
            if cue["style"] != "marker" or not full_marker or cue.get("label"):
                background = prepare_background(cue, shot)
        x, y, box, crossed, covered, target, overflow, via, hits = layout(
            cue, intent, size, subject, active, obstacles, safe, default_y, background=background,
            comparison=comparison
        )
        cue.update(x=round(x, 4), y=round(y, 4))
        if overflow:
            notes.append("Khung chữ rộng hoặc cao hơn vùng an toàn, cần rút câu.")
        if covered > 0.001:
            notes.append("Chữ còn che vùng giữ rõ, nên đổi crop hoặc rút câu.")
        if crossed > 0.001:
            notes.append("Hai caption cùng thời điểm còn chạm nhau.")
        if comparison and comparison["after"]["penalty"] >= 0.5:
            # The renderer fills the existing PNG rectangle behind the glyphs.
            # Its extent remains the measured size used for subject and pointer checks.
            if (cue["style"] == "editorial" and cue.get("backplate") is not False
                    and comparison["after"].get("contrast_estimate", math.inf) < 3):
                cue["backplate"] = comparison["backplate"] = True
            else:
                notes.append("Nền ở vị trí đã chọn còn sáng hoặc nhiều chi tiết. Xem lại chữ trên khung điện thoại.")
        if target:
            notes.append("Chữ chạm điểm chỉ, cần dùng nhãn ngắn hơn hoặc đổi vị trí.")
        if cue.get("pointer"):
            if via:
                cue["pointer"]["via"] = via
            elif "via" in cue["pointer"]:
                cue["pointer"].pop("via")
            if hits:
                notes.append("Đường chỉ còn gặp vùng giữ rõ, cần duyệt khung.")
        occupancy[cue["shot"]].append((cue["start"], cue["end"], box))
        report.append({"shot": cue["shot"], "text": cue["text"], "read_seconds": round(read, 2),
                       "visible_seconds": round(intent.get("line_seconds", cue["end"] - cue["start"]), 2),
                       "bounds": [round(value, 4) for value in box], "measured": measure is not None,
                       "warnings": notes})
        if comparison:
            report[-1]["background"] = comparison
    return cues, report
