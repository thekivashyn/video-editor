"""Editorial defaults for direct. The delivery platform still owns its constraints."""

from cut import ASPECTS, SHOT_ROLES, canvas_size, delivery_platform
from intent import observations

# Default role drives source gain and music automation. Explicit shot choices win.
PROFILES = {
    "freeform": ("broll", "Dựng tự do, kể cả một cảnh hoặc nguồn không tiếng."),
    "interview": ("dialogue", "Phỏng vấn, podcast. Kiểm tra tín hiệu lời gốc, hạ nhạc dưới lời."),
    "vlog": ("ambience", "Nhật ký, du lịch. Giữ không gian, ưu tiên lời ở cảnh dialogue."),
    "documentary": ("ambience", "Phim tài liệu. Giữ bối cảnh, đọc lâu, bảo vệ phần phỏng vấn."),
    "tutorial": ("screen", "Hướng dẫn, screencast. Giữ toàn bộ giao diện và vùng thao tác."),
    "product": ("demo", "Đánh giá sản phẩm. Cần câu hỏi, hook, bằng chứng và kết luận."),
    "action": ("broll", "Thể thao, chuyển động. Ưu tiên hành động rõ trong các đoạn đã duyệt."),
    "montage": ("broll", "Montage, recap. Ưu tiên nhịp hình và nhạc, hạ tiếng nền."),
    "performance": ("ambience", "Sân khấu, biểu diễn. Giữ nguyên tiếng thật, tắt nhạc lót ở cảnh diễn."),
}


def catalog():
    return {"profiles": {name: {"role": role, "description": text} for name, (role, text) in PROFILES.items()},
            "aspects": {key: {"delivery": canvas_size(key), "preview": canvas_size(key, 2)} for key in ASPECTS}}


CHANNEL_PROFILES = {"tri-lowtech": "product", "u40saphuu": "tutorial", "vochongconhau": "vlog"}


def resolve_profile(brief, intake):
    platform = delivery_platform(intake)
    fallback = "product" if platform == "tiktok" else "freeform"
    if platform != "local":
        fallback = CHANNEL_PROFILES.get(intake.get("channel"), fallback)
    beats = brief.get("beats")
    if (brief.get("affiliate") or "product_test" in brief
            or platform == "tiktok" and isinstance(beats, list) and beats and isinstance(beats[0], dict)
            and beats[0].get("stage") == "hook" and any(
                isinstance(b, dict) and b.get("stage") == "proof" for b in beats)):
        fallback = "product"
    profile = brief.get("profile", fallback)
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError("Chọn profile trong " + ", ".join(PROFILES) + ".")
    if brief.get("affiliate") and profile != "product":
        raise ValueError("Brief affiliate cần profile product và hồ sơ research.")
    return profile


def from_storyboard(intake, notes_path, order=None):
    """One reviewed interval per shot, ordered as annotated, never by filename."""
    moments = dict(observations(intake, notes_path))
    if order is None:
        order = list(moments)
    if (not isinstance(order, list) or not order
            or any(type(i) is not int or i not in moments for i in order)
            or len(set(order)) != len(order)):
        raise ValueError("order cần số thứ tự ghi chú đã duyệt, từ 1, mỗi ghi chú chỉ dùng một lần.")
    result = []
    for index in order:
        note = moments[index]
        take = {key: note[key] for key in ("source", "in", "out", "description", "tags", "focus_box") if key in note}
        take.update(note_index=index, evidence=note["evidence"] or note["description"], reviewed=True)
        beat = {"id": f"note-{index}", "purpose": note["description"], "candidates": [take]}
        role = note.get("role") or next((tag for tag in note["tags"] if tag in SHOT_ROLES), None)
        if role:
            beat["role"] = role
        result.append(beat)
    return result


def prepare_beats(brief, intake, folder, profile):
    beats = brief.get("beats")
    if "beats" not in brief and profile != "product" and isinstance(brief.get("notes"), str):
        beats = from_storyboard(intake, (folder / brief["notes"]).resolve(), brief.get("order"))
    elif "order" in brief:
        raise ValueError("order dùng để dựng từ notes khi không có beats.")
    if not isinstance(beats, list) or not beats or not all(isinstance(b, dict) for b in beats):
        raise ValueError("Cần ít nhất một cảnh trong beats hoặc ghi chú đã duyệt trong notes.")
    if profile == "product":
        if (len(beats) < 3 or beats[0].get("stage") != "hook" or beats[-1].get("stage") != "close"
                or not any(b.get("stage") == "proof" for b in beats)):
            raise ValueError("Brief cần mở bằng hook, có cảnh chứng minh và có đoạn kết.")
        return beats
    default_role = PROFILES[profile][0]
    for n, beat in enumerate(beats, 1):
        beat.setdefault("id", f"scene-{n:03d}")
        role = beat.setdefault("role", "dialogue" if "lines" in beat else default_role)
        if not isinstance(role, str) or role not in SHOT_ROLES:
            raise ValueError(f"Cảnh {beat['id']} cần role trong " + ", ".join(SHOT_ROLES) + ".")
        beat.setdefault("stage", role)
        beat.setdefault("purpose", SHOT_ROLES[role])
        if profile == "performance" and role == "ambience":
            beat.setdefault("audio_role", "proof")
        elif role == "dialogue":
            beat.setdefault("audio_role", "speech")
    return beats


def ranking_role(beat, profile):
    if profile == "product" or not profile:
        return beat["stage"]
    role = beat["role"]
    if role == "broll" and profile in {"action", "montage"}:
        return "action" if profile == "action" else "demo"
    if role == "ambience" and profile == "vlog":
        return "demo"
    return role
