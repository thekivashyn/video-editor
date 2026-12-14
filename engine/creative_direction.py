"""Plan short picture joins and local editorial assets from the chosen takes, before the mix."""

from collections import defaultdict
from copy import deepcopy
import math
import os
import re
import unicodedata

from sound_design import ROLE_DEFAULTS
from studio_assets import select_asset


# The question identifies the programme. A single unboxing insert in a buying review
# is a useful scene clue, but does not turn the whole episode into an unboxing.
FORMAT_TERMS = {
    "comparison": ("so sánh", "khác nhau", "đối chiếu", "đặt cạnh nhau", "bản nào", "versus"),
    "sound_test": ("test âm", "test tiếng", "thử tiếng", "tiếng gõ", "âm thanh", "nghe thử", "nghe ra sao",
                   "nghe thế nào", "nghe như thế nào", "gõ nghe", "ồn không", "độ ồn"),
    "assembly": ("lắp ráp", "ráp bàn", "lắp bàn", "lắp đặt", "lắp chân", "bắt vít", "siết ốc", "ráp xong"),
    "unboxing": ("mở hộp", "khui hộp", "bóc hộp", "unbox", "unboxing", "trong hộp", "đóng gói"),
    "tutorial": ("hướng dẫn", "thiết lập", "cài đặt", "kết nối", "ghép đôi", "thao tác trên màn hình"),
}
TEXTURE_TAGS = {"comparison": "comparison", "assembly": "assembly", "unboxing": "unboxing",
                "tutorial": "tutorial", "review": "review"}
SFX_TAGS = {"comparison": "chapter", "assembly": "soft", "unboxing": "unbox", "tutorial": "tech"}
MUSIC_TAGS = {"assembly": ["assembly", "workbench"], "tutorial": ["tutorial", "interface"],
              "comparison": ["explain"], "unboxing": ["reveal"], "review": ["review"]}


def music_for_format(fmt, channel, variant, finish=None):
    tags = MUSIC_TAGS.get(fmt)
    if not tags:
        return None
    if finish == "field_note":
        return select_asset("music", ["felt", "material-score"], channel=channel, variant=variant)
    return select_asset("music", tags, channel=channel, variant=variant,
                        exclude=("felt-workbench",) if not finish else ())


def normal(text):
    # Keep short function words. In particular, “trong hộp” must not match “phù hợp”.
    text = unicodedata.normalize("NFKD", text.casefold()).replace("đ", "d")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"[^\W_]+", text)) + " "


def matches(text, phrases):
    haystack = normal(text)
    return [p for p in phrases if normal(p) in haystack]


def selected_take(beat, shot):
    chosen = beat.get("selected_take")
    if chosen is not None:
        return chosen
    # Old briefs can have many candidates on the same file. Match the selected window.
    matches = [take for take in beat.get("candidates", [])
               if take["source"] == shot["source"] and take["in"] <= shot["in"] + 1e-8
               and take["out"] >= shot["out"] - 1e-8]
    return matches[0] if len(matches) == 1 else {}


def evidence_text(take):
    if take.get("reviewed") is not True:
        return ""
    return " ".join([*take.get("tags", []), take.get("description", ""), take.get("evidence", "")])


def infer_format(question, evidence):
    question_hits = {name: matches(question, terms) for name, terms in FORMAT_TERMS.items()}
    scene_hits = {name: [hits for text in evidence if (hits := matches(text, terms))]
                  for name, terms in FORMAT_TERMS.items()}
    # Treat the user's question as primary. Measured hits from distinct scenes break ties.
    ranked = sorted(FORMAT_TERMS, key=lambda name: (len(question_hits[name]), len(scene_hits[name])), reverse=True)
    best = ranked[0]
    if question_hits[best]:
        return best, {"origin": "question", "terms": question_hits[best]}
    if (len(scene_hits[best]) >= max(2, math.ceil(len(evidence)/2))
            and len(scene_hits[best]) > len(scene_hits[ranked[1]])):
        terms = sorted(set(term for group in scene_hits[best] for term in group))
        return best, {"origin": "reviewed_footage", "scenes": len(scene_hits[best]), "terms": terms}
    return "review", {"origin": "general_review"}


def proposal(fmt, before, after, evidence):
    stage, previous = after["stage"], before["stage"]
    if fmt == "sound_test":
        return None
    if stage == "close":
        return 4, "dissolve", 8, "Chuyển từ phép thử sang góc nhìn kết quả."
    if fmt == "comparison" and stage in ("detail", "proof"):
        # Only a source note describing alternatives, or an explicit choice in the beat,
        # establishes which side of the comparison we are entering.
        if matches(after.get("purpose", "") + " " + evidence,
                   ("phương án", "mẫu còn lại", "bản còn lại", "đối chiếu", "so sánh", "lựa chọn thứ hai")):
            return 6, "wipe_right", 6, "Tách hai phương án ở điểm chuyển đối tượng đối chiếu."
    if fmt in ("assembly", "tutorial") and stage in ("context", "detail"):
        if previous != stage or matches(after.get("purpose", ""), ("bước tiếp", "bước hai", "bước ba")):
            return 5, "wipe_left", 5, "Đánh dấu lúc chuyển sang bước thao tác kế tiếp."
    if fmt == "unboxing" and previous in ("hook", "context") and stage in ("detail", "proof"):
        return 6, "dissolve", 7, "Nối cảnh bao bì với lần xem sản phẩm hoặc phụ kiện bên trong."
    if previous == "hook" and stage == "context":
        return 3, "dissolve", 6, "Nối câu hỏi mở với cảnh giới thiệu đối tượng."
    if previous == "context" and stage == "detail":
        return 2, "dissolve", 5, "Chuyển từ toàn cảnh sang phần mô tả chi tiết."
    return None


def blocked(shot, beat, take, cues, left, right, fps):
    if shot.get("audio_role", ROLE_DEFAULTS.get(shot.get("role"))) in {"proof", "speech"}:
        return "Giữ nguyên cảnh thử tiếng hoặc lời nói."
    if any(c["start"] < right and c["end"] > left for c in cues):
        return "Khung nối còn chữ hoặc đường chỉ cần đọc."
    insert = shot.get("detail_insert")
    if insert and insert["start_frame"]/fps < right and left < insert["end_frame"]/fps:
        return "Đã có cú cắt cận tại mốc này."
    if any(left-.10 <= e["at"] < right+.10 for e in shot.get("effects", [])):
        return "Để riêng khoảng nhấn hiệu ứng đã biên tập."
    anchors = [shot.get("sound_accent"), take.get("frame_edit", beat.get("frame_edit"))]
    for cue in take.get("caption_intents", beat.get("caption_intents", [])):
        anchors.append(cue.get("evidence_time"))
    if any(mark and mark.get("source", shot["source"]) == shot["source"]
           and left-.12 <= mark["at"]-shot["in"] < right+.12 for mark in anchors):
        return "Giữ mốc thao tác hoặc điểm chạm đã đánh dấu trong raw."
    return None


def plan_creative(config, *, channel, question, shots, beats, captions, folder, fps=30, allow_sfx=True):
    """Use shot-local cue timing and return copies with paths relative to the brief folder."""
    shots, captions = deepcopy(shots), deepcopy(captions)
    if config is False or config is None:
        return shots, captions, {"enabled": False}
    if config is True:
        config = {}
    if not isinstance(config, dict) or set(config) - {"format", "variant", "finish"}:
        raise ValueError("creative_direction nhận true, false hoặc cấu hình format, variant, finish.")
    requested = config.get("format", "auto")
    if not isinstance(requested, str) or requested not in {"auto", "review", *FORMAT_TERMS}:
        raise ValueError("format cần auto, review, unboxing, assembly, tutorial, comparison hoặc sound_test.")
    variant = config.get("variant", question)
    if not isinstance(variant, str) or not variant.strip():
        raise ValueError("variant cần chuỗi có nội dung.")
    if type(fps) is not int or fps < 1:
        raise ValueError("fps cần số nguyên dương.")
    if len(beats) != len(shots) or any(b["id"] != s["id"] for b, s in zip(beats, shots)):
        raise ValueError("Mỗi beat cần khớp ID với cảnh đã chọn.")

    takes = [selected_take(b, s) for b, s in zip(beats, shots)]
    evidence = [evidence_text(t) for t in takes]
    fmt, why = infer_format(question, evidence) if requested == "auto" else (requested, {"origin": "author"})
    finish = config.get("finish", "clean")
    if finish not in ("auto", "clean", "field_note", "signal_tab"):
        raise ValueError("finish cần auto, clean, field_note hoặc signal_tab.")
    if finish == "auto":
        finish = "field_note" if fmt in {"assembly", "unboxing"} else "signal_tab"
    if fmt == "sound_test":
        finish = "clean"
    grouped = defaultdict(list)
    for cue in captions:
        grouped[cue["shot"]].append(cue)
    lengths = [round((s["out"] - s["in"]) * fps) for s in shots]
    budget = min(5, math.ceil(sum(lengths)/(21*fps)))
    decisions, eligible, occupied = [], [], []
    start = 0
    for i in range(1, len(shots)):
        a, b = shots[i-1:i+1]
        start += lengths[i-1]
        row = {"from": a["id"], "to": b["id"], "frame": start, "kind": "cut"}
        decisions.append(row)
        if "incoming_transition" in b:
            row.update(**b["incoming_transition"], reason="Giữ chuyển cảnh đã chọn trong brief.")
            occupied.append(start)
            continue
        proposed = proposal(fmt, beats[i-1], beats[i], evidence[i])
        if not proposed:
            row["reason"] = ("Giữ hình và tiếng thử liên tục." if fmt == "sound_test"
                             else "Hai cảnh đang tiếp tục cùng mạch thao tác.")
            continue
        priority, kind, units, reason = proposed
        if finish != "clean" and beats[i]["stage"] != "close":
            kind, units = ("paper_edge", 10) if finish == "field_note" else ("split_slide", 8)
        frames = max(2, round(units * fps / 30))
        if (a["source"] == b["source"] and abs(a["out"] - b["in"]) <= 1.5/fps):
            row["reason"] = "Hai đoạn cùng nguồn tiếp nhau theo thời gian thực."
            continue
        if min(lengths[i-1], lengths[i]) < 3*frames:
            row["reason"] = "Cảnh quá ngắn để giữ hình rõ sau chuyển động."
            continue
        if a.get("fade_out") or b.get("fade_in"):
            row["reason"] = "Đã có fade ở mép cảnh."
            continue
        previous_end = lengths[i-1] / fps
        guard = (blocked(a, beats[i-1], takes[i-1], grouped[a["id"]], previous_end-1/fps, previous_end, fps)
                 or blocked(b, beats[i], takes[i], grouped[b["id"]], 0, frames/fps, fps))
        if guard:
            row["reason"] = guard
            continue
        eligible.append((priority, i, kind, frames, reason))

    sound_used = not allow_sfx
    for _, i, kind, frames, reason in sorted(eligible, key=lambda r: (-r[0], r[1])):
        row = decisions[i-1]
        if len(occupied) >= budget or any(abs(t-row["frame"]) < 5*fps for t in occupied):
            row["reason"] = "Ưu tiên điểm nối khác trong cùng nhịp dựng."
            continue
        occupied.append(row["frame"])
        shots[i]["incoming_transition"] = {"kind": kind, "frames": frames}
        row.update(kind=kind, frames=frames, reason=reason)
        role = shots[i].get("audio_role", ROLE_DEFAULTS.get(shots[i].get("role")))
        accent = kind.startswith("wipe_") or (fmt == "unboxing" and beats[i]["stage"] in {"detail", "proof"})
        paired = {"paper_edge": "paper-edge-swish", "split_slide": "split-slide-tick"}.get(kind)
        if paired and not sound_used and role in ("broll", "ambience") and not any(
                effect.get("audio", True) for effect in shots[i].get("effects", [])):
            shots[i].setdefault("effects", []).append({"purpose": "transition", "asset": paired,
                                                     "at": (frames//2)/fps, "audio": True})
            row["requested_sfx"] = paired
            sound_used = True
        elif (not paired and not sound_used and fmt in SFX_TAGS and accent and role in ("broll", "ambience")
              and not shots[i].get("effects")):
            fx = select_asset("sfx", [SFX_TAGS[fmt]], channel=channel, purpose="transition", variant=variant)
            if fx:
                shots[i]["effects"] = [{"purpose": "transition", "asset": fx["id"],
                                        "at": round(frames/(2*fps), 4), "audio": True}]
                row["requested_sfx"] = fx["id"]
                sound_used = True

    textures = []
    for cue in captions:
        if finish != "clean" and cue.get("style") == "paper":
            cue.setdefault("finish", finish)
        if fmt not in TEXTURE_TAGS or cue.get("style") != "paper" or cue.get("texture"):
            continue
        tags = [TEXTURE_TAGS[fmt]]
        if fmt == "review":
            for tag, clues in (("measure", ("bề ngang", "rộng", "dài", "chiều cao", "cm", "mm")),
                               ("interface", ("cài đặt", "chế độ", "giao diện")),
                               ("tactile", ("bóc", "bao bì", "mở hộp")),
                               ("finish", ("bề mặt", "lớp phủ", "chất liệu"))):
                if matches(cue["text"], clues):
                    tags.append(tag)
        texture = select_asset("texture", tags, channel=channel, variant=variant)
        if texture:
            cue["texture"] = os.path.relpath(texture["path"], os.path.realpath(folder))
            textures.append({"shot": cue["shot"], "text": cue["text"], "asset": texture["id"]})
    return shots, captions, {"enabled": True, "format": fmt, "format_evidence": why, "budget": budget,
                             "boundaries": decisions, "textures": textures,
                             **({"finish": finish} if "finish" in config else {})}
