"""Select authored Vietnamese copy for a verified shot and explain the choice."""

import math
import re
import unicodedata
from decimal import Decimal

from caption_art import reading_seconds
from intent import words


# Keep count units distinct. Equivalent measurements compare in the base unit.
UNIT_GROUPS = {
    "mm": {"mm": 1, "cm": 10, "m": 1000, "km": 1000000},
    "ms": {"ms": 1, "giây": 1000, "giờ": 3600000, "phút": 60000},
    "g": {"g": 1, "kg": 1000},
    "hz": {"hz": 1, "khz": 1000, "mhz": 1000000, "ghz": 1000000000},
    "mah": {"mah": 1, "ah": 1000},
    "đ": {"đ": 1, "đồng": 1, "vnd": 1},
}
UNITS = {name: (base, scale) for base, units in UNIT_GROUPS.items() for name, scale in units.items()}
for unit in ("%", "phím", "ngày", "lần", "cổng", "inch", "độ", "db", "fps", "w", "bước", "chế độ", "tiếng",
             "gb", "tb", "bit", "nit", "nits", "triệu", "nghìn", "ngàn"):
    UNITS[unit] = (unit, 1)
UNIT_PATTERN = "|".join(re.escape(unit) for unit in sorted(UNITS, key=len, reverse=True))
QUANTITY = re.compile(rf"(?<![\w.,])([+-]?\d+(?:[.,]\d+)*)(?:\s*({UNIT_PATTERN})(?!\w)|([^\W\d_]+)|(?!\w))")
TIMECODE = re.compile(r"(?:quanh|gần|tại|ở|giây thứ|mốc)\s+\d+(?:[.,]\d+)?(?:\s+và\s+\d+(?:[.,]\d+)?)?\s*(?:giây|s)\b")
DIMENSIONS = {"ngang": "width", "rộng": "width", "cao": "height", "dày": "thickness", "dài": "length"}
HYPE = ("siêu phẩm", "đỉnh của chóp", "đỉnh nhất", "tốt nhất", "rẻ nhất", "không đối thủ",
        "số 1 thị trường", "ai cũng cần", "chắc chắn vừa", "chốt đơn ngay", "phải mua ngay",
        "đảm bảo hài lòng", "must have", "độ trễ bằng không", "không độ trễ", "êm nhất", "vừa mọi bàn")
TECH_TERMS = ("bluetooth", "hot-swap", "hotswap", "wi-fi", "gasket", "chống ghosting", "chống nước",
              "chống ồn", "kháng nước", "không dây", "sạc nhanh", "độ trễ", "pin dùng được")
FORMS = {"question", "instruction", "observation", "result", "ambient", "dialogue", "tip", "label"}
PREFERRED_FORMS = {
    "tri-lowtech": {"hook": {"question", "result"}, "proof": {"observation", "result"}, "detail": {"label"},
                    "close": {"tip"}, "post": {"tip", "observation"}},
    "u40saphuu": {"hook": {"question", "result"}, "proof": {"instruction", "result"}, "detail": {"instruction"},
                  "close": {"result", "tip"}, "post": {"instruction", "tip"}},
    "vochongconhau": {"hook": {"observation", "dialogue"}, "context": {"ambient", "dialogue"},
                      "proof": {"observation"}, "close": {"observation", "ambient"}, "post": {"observation", "dialogue"}},
}


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def contains_phrase(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


def quantities(text):
    normalized = normalize(text)
    for match in QUANTITY.finditer(normalized):
        number, unit, attached = match.groups()
        base, factor = UNITS.get(unit, (attached or "", 1))
        # A single separator and three trailing digits could be a decimal or a
        # grouping mark in source material. Require the same spelling and unit.
        if re.fullmatch(r"[+-]?[1-9]\d{0,2}\.\d{3}(?:\.\d{3})+", number):
            value = Decimal(number.replace(".", "")) * factor
        elif number.count(".") + number.count(",") > 1 or re.fullmatch(r"[+-]?[1-9]\d*[.,]\d{3}", number):
            value = (number, unit or attached)
        else:
            value = Decimal(number.replace(",", ".")) * factor
        prefix = normalized[:match.start()].split()[-4:]
        dimension = next((DIMENSIONS[word] for word in reversed(prefix) if word in DIMENSIONS), None) if base == "mm" else None
        yield base, value, dimension


def supported(quantity, references):
    base, value, dimension = quantity
    return any((base, value) == (other_base, other_value)
               and (not dimension or not other_dimension or dimension == other_dimension)
               for other_base, other_value, other_dimension in references)


def manufacturer_credit(line, claim):
    if re.search(r"\b(?:theo (?:thông số |công bố )?(?:của )?hãng|hãng công bố)\b", line):
        return True
    # Match a named source in both the visible credit and the cited record.
    source = normalize(claim["text"])
    markers = re.findall(r"\btheo (?:thông số |công bố )?(?:của )?([\w-]+)|\b([\w-]+) công bố\b", line)
    return any(name not in {"thông", "công", "bên", "sản", "tôi", "mình", "em", "anh", "số"}
               and contains_phrase(source, name) for pair in markers for name in pair if name)


def string_list(option, key):
    value = option.get(key, [])
    if not isinstance(value, list) or any(not isinstance(s, str) or not s.strip() for s in value):
        raise ValueError(f"copy.{key} cần danh sách chuỗi có nội dung.")
    return value


def held_terms(text, terms):
    """Match explicit editorial holds. Keep SKU suffixes and Vietnamese accents distinct."""
    def key(value):
        value = unicodedata.normalize("NFKC", value).casefold()
        value = re.sub(r"(?<=\d)[.,\s](?=\d{3}(?!\d))", "", value)
        value = re.sub(r"(?<=\d)\s+(?=mah\b|ghz\b|hz\b|mm\b|cm\b|db\b)", "", value)
        return " ".join(re.findall(r"[^\W_]+", value))

    line = key(text)
    result = []
    for term in terms:
        needle = key(term)
        if not needle:
            raise ValueError("hold_terms cần cụm chữ hoặc mã sản phẩm.")
        if contains_phrase(line, needle):
            result.append(term)
    return result


def check_authored(text, terms, label):
    if terms and (held := held_terms(text, terms)):
        raise ValueError(f"{label} còn chi tiết chờ xác minh · " + ", ".join(held))


def hook_notes(text, earlier=()):
    """Editorial cues only. The image or sound may carry the entire opening."""
    line = normalize(text)
    notes = []
    if any(contains_phrase(line, phrase) for phrase in (
            "xem đến cuối", "xem hết video", "đừng lướt", "đừng bỏ qua", "cái kết bất ngờ",
            "comment để nhận", "thả tim để", "đố bạn dám", "bạn sẽ không tin")):
        notes.append("Thử mở thẳng bằng thao tác hoặc kết quả thay cho lời giữ người xem.")
    terms = words(line)
    if terms and any(terms == words(old) for old in earlier):
        notes.append("Câu mở đã dùng. Thử một câu hỏi khác có cảnh trả lời riêng.")
    return notes


def choose_copy(options, *, action, claims, claim_ids, channel, seconds_available, previous, question, stage,
                hold_terms=(), spoken=False, earlier_hooks=None):
    """Return a renderable text/subline pair or silence, with per-alternative decisions."""
    if not isinstance(options, list) or not options:
        raise ValueError('copy cần ít nhất một phương án; dùng {"text": ""} để chủ động để trống.')
    if not isinstance(seconds_available, (int, float)) or not math.isfinite(seconds_available) or seconds_available < 0:
        raise ValueError("Thời gian đọc copy cần hữu hạn và không âm.")
    records = {claim["id"]: claim for claim in claims if claim["id"] in claim_ids}
    observed = [normalize(s) for s in [action.get("description", ""), action.get("evidence", ""), *action.get("tags", [])] if s]
    # Durations in camera notes routinely locate an action in the raw. To claim
    # a measured product time, cite a scoped claim that documents the timing.
    shot_quantities = [q for line in observed for q in quantities(TIMECODE.sub("", line)) if q[0] != "ms"]
    history = [set(words(s if isinstance(s, str) else s.get("text", ""))) for s in previous]
    question_terms = set(words(question))
    shot_terms = set(words(" ".join(observed)))
    trace = {"source": {key: action[key] for key in ("id", "source", "in", "out") if key in action},
             "alternatives": [], "selected_index": None, "status": "no_match"}
    best, best_score, silent = None, -math.inf, None
    for i, option in enumerate(options):
        if not isinstance(option, dict) or not isinstance(option.get("text"), str):
            raise ValueError("Mỗi phương án copy cần trường text dạng chuỗi.")
        if "subline" in option and (not isinstance(option["subline"], str) or not option["subline"].strip()):
            raise ValueError("subline cần là một dòng chữ có nội dung.")
        if "claim" in option and (not isinstance(option["claim"], str) or not option["claim"].strip()):
            raise ValueError("copy.claim cần ID nhận định.")
        form = option.get("form")
        if "form" in option and (not isinstance(form, str) or form not in FORMS):
            raise ValueError("copy.form cần một trong: " + ", ".join(sorted(FORMS)))
        channels = string_list(option, "channels")
        anchors = string_list(option, "evidence")
        selected = {k: option[k].strip() for k in ("text", "subline") if k in option}
        line = normalize(" ".join(selected.values()))
        reasons = []
        row = {"index": i, **selected, "reasons": reasons}
        trace["alternatives"].append(row)
        if hold_terms and (held := held_terms(line, hold_terms)):
            reasons.append("Chi tiết chờ xác minh · " + ", ".join(held))
        if channels and channel not in channels:
            reasons.append("Khác kênh.")
        if action.get("reviewed") is not True:
            reasons.append("Cảnh chưa có quan sát đã duyệt.")
        if any(not any(contains_phrase(part, normalize(anchor)) for part in observed) for anchor in anchors):
            reasons.append("Thiếu dấu hiệu đã yêu cầu trong đúng đoạn raw.")
        claim = records.get(option.get("claim"))
        if "claim" in option and not claim:
            reasons.append("Nhận định chưa được dẫn cho cảnh.")
        if stage == "post" and "subline" in selected:
            reasons.append("Bài đăng cần chứa cả nguồn trong chính câu đăng.")
        if form:
            row["form"] = form
        if not selected["text"]:
            if "subline" in selected:
                raise ValueError("Phương án không hiện chữ cần bỏ subline.")
            if not reasons and silent is None:
                silent = i
            continue
        measurements = list(quantities(line))
        facts = list(quantities(claim["text"])) if claim else []
        references = [*observed, *([normalize(claim["text"])] if claim else [])]
        established = [ref for ref in references if not re.search(r"\b(?:chưa thử|chưa xác minh|không hỗ trợ|cần kiểm tra)\b", ref)]
        missing = [term for term in TECH_TERMS if contains_phrase(line, term)
                   and not any(contains_phrase(ref, term) for ref in established)]
        if missing:
            reasons.append("Chưa có bằng chứng cho tính năng: " + ", ".join(missing) + ".")
        if any(not supported(q, shot_quantities + facts) for q in measurements):
            reasons.append("Số liệu hoặc đơn vị chưa khớp ghi chú hay nhận định của cảnh.")
        if claim and claim["type"] == "manufacturer" and not manufacturer_credit(line, claim):
            reasons.append("Thiếu nguồn hãng ngay trên chữ.")
        if any(contains_phrase(line, phrase) for phrase in HYPE):
            reasons.append("Câu quảng cáo chung hoặc khẳng định quá mức.")
        read = reading_seconds(selected)
        row["read_seconds"] = round(read, 2)
        # Speech is timed from the rendered waveform rather than screen reading speed.
        if not spoken and read > seconds_available + 1e-6:
            reasons.append("Quá thời gian đọc trên cảnh.")
        terms = set(words(selected["text"]))
        overlap = [len(terms & old) / max(1, len(terms | old)) for old in history]
        if max(overlap, default=0) >= .90:
            reasons.append("Lặp lại câu đã hiện trong tập.")
        if reasons:
            continue
        topic = question_terms if stage in ("hook", "close", "post") else shot_terms
        topical = len(terms & topic) / max(1, len(topic))
        fit = form in PREFERRED_FORMS.get(channel, {}).get(stage, set())
        score = 2 * bool(channels) + bool(anchors) + bool(claim) + .75 * fit + topical - 2 * max(overlap[-2:], default=0)
        if stage == "hook" and earlier_hooks is not None:
            notes = hook_notes(selected["text"], earlier_hooks)
            # Prefer a cue a viewer can actually check against this reviewed shot.
            grounded = bool(anchors or terms & shot_terms)
            score += .5 * grounded - 2 * len(notes)
            row.update(hook_notes=notes, matches_shot=grounded)
        row["score"] = round(score, 4)
        if score > best_score:
            best, best_score, trace["selected_index"] = selected, score, i
    if best:
        trace["status"] = "selected"
    elif silent is not None:
        trace.update(status="silence", selected_index=silent)
    return best, trace
