"""Rank observed footage windows by the words and phrases in an edit brief."""

import json
import math
import re
import unicodedata

from cut import read_object, seconds


STOP_WORDS = frozenset(
    "anh bạn các cần cảnh cho clip có của đã đang để đoạn được em hãy khi là lại lúc một "
    "mình này những ở qua rồi sẽ thì tìm tôi trong từ vào và về video với "
    "cac canh cua dang doan duoc nhung roi tim trong vao video voi".split()
)


def words(value):
    text = unicodedata.normalize("NFC", value.casefold())
    terms = []
    for term in re.findall(r"[^\W_]+", text):
        if term in STOP_WORDS:
            continue
        normalized = unicodedata.normalize("NFKD", term).replace("đ", "d")
        terms.append("".join(char for char in normalized if not unicodedata.combining(char)))
    return tuple(terms)


def pairs(terms):
    return set(zip(terms, terms[1:]))


def rank(query, description, tags):
    if not query:
        return None
    sought = set(query)
    prose = words(description)
    tag_words = [words(tag) for tag in tags]
    prose_hits = sought.intersection(prose)
    tag_hits = sought.intersection(term for tag in tag_words for term in tag)
    coverage = len(prose_hits | tag_hits)
    if coverage < (len(sought) if len(sought) <= 3 else math.ceil(len(sought) * 0.7)):
        return None

    query_pairs = pairs(query)
    prose_pairs = len(query_pairs & pairs(prose))
    tag_pairs = len(query_pairs & set().union(*(pairs(tag) for tag in tag_words)))
    phrase = len(query) > 2 and any(
        terms[offset:offset + len(query)] == query
        for terms in (prose, *tag_words) for offset in range(len(terms) - len(query) + 1)
    )
    relevance = 3 * len(prose_hits) + 4 * len(tag_hits) + 4 * prose_pairs + 6 * tag_pairs + 8 * phrase
    return coverage, relevance


def observations(intake, notes_path):
    """Read both existing note formats. Keep original indices for proposal links."""
    notes = json.loads(notes_path.read_text(encoding="utf-8-sig"))
    sources = intake.get("sources")
    if not isinstance(sources, list):
        raise ValueError("Hồ sơ nguồn cần có danh sách sources.")
    durations = {}
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("file"), str) or not source["file"].strip():
            raise ValueError("Mỗi mục nguồn cần có tên tệp file.")
        name = source["file"]
        if name in durations:
            raise ValueError(f"Hồ sơ nguồn có tệp trùng tên {name!r}.")
        durations[name] = seconds(source.get("duration"), f"Thời lượng nguồn {name}", math.inf)

    moments = notes.get("moments") if isinstance(notes, dict) else notes
    if not isinstance(moments, list):
        raise ValueError("Ghi chú cảnh cần có danh sách moments.")
    for index, moment in enumerate(moments, 1):
        if not isinstance(moment, dict):
            raise ValueError(f"Ghi chú cảnh {index} cần là một đối tượng JSON.")
        if type(moment.get("reviewed", True)) is not bool:
            raise ValueError(f"reviewed của ghi chú {index} cần true hoặc false.")
        if not moment.get("reviewed", True):
            continue
        name = moment.get("source")
        if not isinstance(name, str) or name not in durations:
            raise ValueError(f"Ghi chú cảnh {index} dùng nguồn chưa có trong hồ sơ {name!r}.")
        start = seconds(moment.get("in"), f"Mốc in của ghi chú {index} ({name})", durations[name])
        end = seconds(moment.get("out"), f"Mốc out của ghi chú {index} ({name})", durations[name])
        if end <= start:
            raise ValueError(f"Mốc out cần sau mốc in ở ghi chú {index} ({name}).")
        description = moment.get("description")
        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"Ghi chú cảnh {index} cần có mô tả description.")
        tags = moment.get("tags", [])
        if not isinstance(tags, list) or any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            raise ValueError(f"tags của ghi chú {index} cần là danh sách từ khóa.")
        evidence = moment.get("evidence", "")
        if not isinstance(evidence, str):
            raise ValueError(f"evidence của ghi chú {index} cần là chuỗi văn bản.")

        yield index, {**moment, "tags": tags, "description": description.strip(), "evidence": evidence.strip()}


def resolve_notes(beats, intake, notes_path):
    """Bind a compact brief to observed source intervals before decoding any video."""
    notes = list(observations(intake, notes_path))
    missing = []
    resolved = []
    for beat in beats:
        if "queries" not in beat:
            resolved.append(beat)
            continue
        queries = beat["queries"]
        if ("candidates" in beat or "query" in beat or not isinstance(queries, list) or not queries
                or any(not isinstance(q, str) or not words(q) for q in queries)):
            raise ValueError(f"{beat['id']} cần danh sách queries có từ khóa, dùng riêng với candidates và query.")
        choices = []
        for index, note in notes:
            matches = [(score, q) for q in queries
                       if (score := rank(words(q), note["description"], note["tags"]))]
            if not matches:
                continue
            score, matched = max(matches, key=lambda item: item[0])
            take = {k: note[k] for k in ("source", "in", "out", "description", "tags", "focus_box") if k in note}
            take.update(reviewed=True, evidence=note["evidence"] or note["description"],
                        note_index=index, matched_query=matched,
                        relevance=score[0] / len(set(words(matched))))
            choices.append((score, take))
        if not choices:
            missing.append(f"{beat['id']} · {' / '.join(queries)}")
        choices.sort(key=lambda pair: pair[0], reverse=True)
        resolved.append({**beat, "candidates": [take for _, take in choices]})
    if missing:
        raise ValueError("Thiếu ghi chú đã duyệt. Rà lại raw cho các cảnh sau\n" + "\n".join(missing))
    return resolved


def render_matches(intake_path, notes_path, query, limit):
    terms = words(query)
    if not terms:
        raise ValueError("Cần từ khóa về thao tác hoặc chi tiết muốn tìm.")
    if type(limit) is not int or limit < 1:
        raise ValueError("Số cảnh trả về cần là số nguyên dương.")
    matches = []
    for _, moment in observations(read_object(intake_path), notes_path):
        score = rank(terms, moment["description"], moment["tags"])
        if score:
            matches.append((*score, moment["source"], moment["in"], moment["out"],
                            moment["description"], moment["evidence"]))

    if not matches:
        return f"Chưa có ghi chú cảnh khớp với {query.strip()!r}."

    matches.sort(key=lambda item: (-item[0], -item[1], item[2].casefold(), *item[3:6]))
    lines = [f"Cảnh khớp trong ghi chú nguồn cho {query.strip()!r}"]
    for index, (_, _, name, start, end, description, evidence) in enumerate(matches[:limit], 1):
        lines.append(f"{index}. {name} · {start:.3f}–{end:.3f}s · {description}")
        if evidence:
            lines.append(f"   Dấu hiệu trong hình · {evidence}")
    return "\n".join(lines)
