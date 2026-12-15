"""Map a TikTok Studio analytics snapshot to the cut viewers actually saw."""

import math
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from cut import delivery_platform, read_object
from transitions import validate_transition


COUNTS = {"views", "likes", "comments", "shares", "saves", "search_views", "search_impressions"}
PERCENTAGES = {"completion_pct", "for_you_view_pct", "search_view_pct", "search_ctr_pct"}


def observation_time(snapshot, field):
    try:
        value = datetime.fromisoformat(snapshot[field])
    except (KeyError, TypeError, ValueError):
        raise ValueError(f"{field} cần ngày giờ ISO 8601 có múi giờ.") from None
    if value.utcoffset() is None:
        raise ValueError(f"{field} cần múi giờ, ví dụ +07:00.")
    return value


def measured_number(value, field, maximum=math.inf):
    if type(value) not in (int, float) or not 0 <= value <= maximum or not math.isfinite(value):
        raise ValueError(f"{field} cần là số hữu hạn trong khoảng 0–{maximum:g}.")
    return value


def read_metrics(snapshot):
    metrics = snapshot.get("metrics", {})
    allowed = COUNTS | PERCENTAGES | {"average_watch_seconds"}
    if not isinstance(metrics, dict) or metrics.keys() - allowed:
        raise ValueError("metrics cần dùng các trường được liệt kê trong hướng dẫn post-insights.")
    observed = {}
    for field, value in metrics.items():
        if value is None:
            continue
        if field in COUNTS:
            if type(value) is not int or value < 0:
                raise ValueError(f"{field} cần là số nguyên không âm.")
            observed[field] = value
        else:
            observed[field] = measured_number(value, field, 100 if field in PERCENTAGES else math.inf)
    return observed


def scene_spans(project, fps, source_duration):
    if not project.get("clips"):
        raise ValueError("Timeline cần ít nhất một clip.")
    spans = []
    start = 0
    for index, clip in enumerate(project["clips"]):
        source_in = clip.get("in", 0)
        source_out = clip["out"] if "out" in clip else source_duration(clip["file"])
        frames = round((source_out - source_in) * fps)
        if frames < 1:
            raise ValueError(f"Cảnh {index + 1} cần ít nhất một frame.")
        spans.append((start, start + frames, clip))
        start += frames
    return spans


def retention_by_scene(points, spans, fps):
    if not isinstance(points, list):
        raise ValueError("retention cần là danh sách các mốc {at, pct} đọc trên biểu đồ.")
    last_frame = spans[-1][1]
    duration = last_frame / fps
    scene_index = 0
    previous_time = -1
    mapped = []
    for point in points:
        if not isinstance(point, dict) or point.keys() != {"at", "pct"}:
            raise ValueError("Mỗi mốc retention cần đúng hai trường at (giây) và pct (0–100).")
        at = measured_number(point["at"], "retention.at", duration)
        pct = measured_number(point["pct"], "retention.pct", 100)
        if at <= previous_time:
            raise ValueError("Các mốc retention cần tăng dần và không trùng nhau.")
        previous_time = at
        # Treat a timestamp at the exact end of playback as the last displayed frame.
        frame = min(math.floor(at * fps + 1e-9), last_frame - 1)
        while frame >= spans[scene_index][1]:
            scene_index += 1
        start, end, clip = spans[scene_index]
        record = {
            "at": at,
            "pct": pct,
            "scene": scene_index + 1,
            "scene_start": round(start / fps, 6),
            "scene_end": round(end / fps, 6),
            "source_file": clip["file"],
            "source_at": round(clip.get("in", 0) + (frame - start) / fps, 6),
        }
        if "incoming_transition" in clip:
            transition = validate_transition(clip["incoming_transition"], scene_index, fps)
            if frame - start < transition["frames"] - 1:
                record["transition_from_scene"] = scene_index
        mapped.append(record)
    return mapped


def retention_experiment(points, proof):
    """Pick a range to watch, never invent a precise exit time between observations."""
    drops = [(a, b) for a, b in zip(points, points[1:]) if a["pct"] > b["pct"]]
    if not drops:
        return None
    start, end = max(drops, key=lambda pair: pair[0]["pct"] - pair[1]["pct"])
    first, payoff = proof.get("first"), proof.get("payoff_end")
    if first is not None and end["at"] <= first:
        phase = "before_test"
        change = "Thử mở bằng chính thao tác, chuyển phần giới thiệu ra sau."
    elif payoff is not None and start["at"] >= payoff:
        phase = "after_payoff"
        change = "Thử thay cảnh nhắc lại bằng một tình huống dùng thật sau kết quả."
    elif first is not None and payoff is not None and first <= start["at"] and end["at"] <= payoff:
        phase = "during_test"
        change = "Thử bỏ chữ phụ ở đoạn thử để nhìn rõ thao tác, giữ nguyên tiếng và kết quả."
    elif end["at"] <= 3:
        phase = "opening"
        change = "Thử mở khác với cùng phần thân, kiểm tra cả lúc tắt tiếng."
    else:
        phase = "unresolved"
        change = "Đọc thêm mốc retention sát hai đầu thao tác trước khi chọn cách sửa."
    return {"from": start["at"], "to": end["at"], "from_scene": start["scene"], "to_scene": end["scene"],
            "drop_points": round(start["pct"] - end["pct"], 3), "phase": phase, "try": change,
            "note": "Khoảng giảm nhiều điểm phần trăm nhất giữa hai mốc đã nhập. Xem lại toàn khoảng, chưa kết luận nguyên nhân."}


def post_insights(timeline_path, snapshot_path, *, fps, source_duration):
    project = read_object(timeline_path)
    if delivery_platform(project) != "tiktok":
        raise ValueError("post-insights dùng cho timeline TikTok.")
    snapshot = read_object(snapshot_path)
    url = snapshot.get("video_url", "")
    parsed = urlsplit(url) if isinstance(url, str) else None
    match = re.fullmatch(r"/@([a-zA-Z0-9_.]+)/video/[0-9]+", parsed.path) if parsed else None
    if not match or parsed.scheme != "https" or parsed.netloc not in {"www.tiktok.com", "tiktok.com"}:
        raise ValueError("video_url cần link trực tiếp tới bài TikTok đã đăng.")
    channel = project["channel"]
    account = Path(__file__).resolve().parents[1] / "tiktok" / channel / "account.json"
    if account.is_file() and read_object(account)["username"].casefold() != f"@{match[1]}".casefold():
        raise ValueError(f"Link bài đăng không thuộc tài khoản của {channel}.")
    posted = observation_time(snapshot, "posted_at")
    observed = observation_time(snapshot, "observed_at")
    age = (observed - posted).total_seconds()
    if age < 0:
        raise ValueError("observed_at cần từ thời điểm bài được đăng trở đi.")
    spans = scene_spans(project, fps, source_duration)
    duration = spans[-1][1] / fps
    metrics = read_metrics(snapshot)
    if "average_watch_seconds" in metrics:
        metrics["average_watch_pct"] = round(100 * metrics["average_watch_seconds"] / duration, 2)
    retention = retention_by_scene(snapshot.get("retention", []), spans, fps)
    for row in retention:
        for cue in project.get("voiceover", []):
            if cue.get("ai_preset") and "out" in cue:
                offset = row["at"] - cue.get("at", 0)
                if 0 <= offset < cue["out"] - cue.get("in", 0):
                    row["narration"] = {"preset": cue["ai_preset"], "model": cue.get("ai_model"),
                                        "text": cue.get("text"), "offset": round(offset, 3)}
                    break
    result = {
        "video_url": url,
        "channel": channel,
        "timeline": str(timeline_path),
        "snapshot": str(snapshot_path),
        "posted_at": posted.isoformat(),
        "observed_at": observed.isoformat(),
        "age_hours": round(age / 3600, 2),
        "duration_seconds": round(duration, 6),
        "metrics": metrics,
        "retention": retention,
    }
    if channel == "tri-lowtech" and len(retention) >= 2:
        from story_review import matching_direction
        direction = matching_direction(timeline_path, project)
        proof = direction[0].get("product_test", {}) if direction else {}
        if experiment := retention_experiment(retention, proof):
            result["experiment"] = experiment
    return result
