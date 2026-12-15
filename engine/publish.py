"""Assemble a local TikTok Studio upload batch from approved exports."""

import errno
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def assign_schedule(entries, start, settings):
    vietnam_start = start.astimezone(timezone(timedelta(hours=7)))
    opening = vietnam_start.replace(hour=8, minute=0)
    closing = vietnam_start.replace(hour=23, minute=30)
    count = len(entries)
    interval = settings.get("interval_minutes", 30)
    if type(interval) is not int or interval < 1:
        raise ValueError("interval_minutes cần là số phút nguyên dương.")
    if "interval_minutes" not in settings and count > 1 and all(entry["status"] == "to_upload" for entry in entries):
        available_minutes = (closing - vietnam_start) // timedelta(minutes=1)
        interval = available_minutes // (5 * (count - 1)) * 5
    if count > 1 and interval < 30 and any(entry["status"] != "scheduled" for entry in entries):
        raise ValueError("Chừa ít nhất 30 phút giữa hai bài. Chọn giờ bắt đầu sớm hơn hoặc giảm số bài trong đợt.")

    for index, entry in enumerate(entries):
        offset = timedelta(minutes=index * interval)
        local_time = vietnam_start + offset
        if entry["status"] != "scheduled":
            if not opening <= local_time <= closing:
                raise ValueError(f"Giờ của {entry['episode']} cần nằm trong 08:00–23:30 cùng ngày theo giờ Việt Nam.")
            if local_time.minute % 5:
                raise ValueError(f"Chọn phút theo bước 5 phút của TikTok Studio cho {entry['episode']}.")
        entry["scheduled_for"] = (start + offset).isoformat(timespec="minutes")
    return interval


def make_queue(prepared, settings, *, affiliate):
    if any(project.get("platform", "tiktok") != "tiktok" for _, project, _ in prepared):
        raise ValueError("publish-pack chỉ nhận series TikTok.")
    account = settings.get("account")
    if not isinstance(account, str) or not re.fullmatch(r"@[a-zA-Z0-9_.]+", account):
        raise ValueError("account cần tên TikTok có @.")
    channels = {project["channel"] for _, project, _ in prepared}
    if len(channels) != 1:
        raise ValueError("Mỗi gói đăng cần video của đúng một kênh.")
    channel = channels.pop()
    profile = Path(__file__).resolve().parents[1] / "tiktok" / channel / "account.json"
    if profile.exists():
        expected = json.loads(profile.read_text(encoding="utf-8"))["username"]
        if account.casefold() != expected.casefold():
            raise ValueError(f"Gói đăng của {channel} cần dùng {expected}, hiện là {account}.")
    start = datetime.fromisoformat(settings["first_post"])
    if start.utcoffset() is None or start.second or start.microsecond:
        raise ValueError("first_post cần ngày, giờ tới phút và múi giờ, ví dụ +07:00.")
    posts = settings["posts"]
    slugs = {project["export_episode"] for _, project, _ in prepared}
    if not isinstance(posts, dict) or posts.keys() != slugs:
        raise ValueError("posts cần đúng một mục cho từng slug trong series.")
    product = settings.get("product")
    if affiliate and product is None:
        raise ValueError("Cần mã sản phẩm đã xác minh cho gói đăng affiliate.")
    if product is not None:
        if not isinstance(product, dict) or not re.fullmatch(r"[0-9]+", str(product.get("id", ""))):
            raise ValueError("product.id cần mã sản phẩm TikTok Shop.")
        if not isinstance(product.get("label"), str) or not 1 <= len(product["label"].strip()) <= 30:
            raise ValueError("Nhãn sản phẩm cần từ 1 đến 30 ký tự.")
        product = {"id": str(product["id"]), "label": product["label"].strip()}

    entries = []
    for index, (_, project, path) in enumerate(prepared):
        slug = project["export_episode"]
        post = posts[slug]
        if not isinstance(post, dict):
            raise ValueError(f"Cần thông tin đăng cho {slug}.")
        caption = post.get("caption")
        if not isinstance(caption, str) or not caption.strip() or len(caption.encode("utf-16-le")) > 8000:
            raise ValueError(f"Caption trống hoặc quá 4.000 ký tự cho {slug}.")
        record = {
            "episode": slug,
            "caption": caption,
            "source_file": str(path),
        }
        status = post.get("status", "to_upload")
        if status == "to_upload":
            record["upload_file"] = f"{index + 1:02d}-{path.name}"
        elif status in {"draft", "scheduled"}:
            url = post.get("studio_url")
            if not isinstance(url, str):
                raise ValueError(f"Cần địa chỉ TikTok để xác minh {slug}.")
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.hostname not in {"tiktok.com", "www.tiktok.com"}:
                raise ValueError(f"Địa chỉ TikTok của {slug} không hợp lệ.")
            if status == "draft":
                draft_id = parse_qs(parsed.query).get("draft_id", [""])[0]
                if parsed.path != "/tiktokstudio/upload" or not re.fullmatch(r"\d+", draft_id):
                    raise ValueError(f"Cần đúng địa chỉ bản nháp trong Studio cho {slug}.")
            elif not re.fullmatch(fr"/{re.escape(account)}/video/\d+", parsed.path):
                raise ValueError(f"Link video của {slug} phải thuộc {account}.")
            record["studio_url"] = url
        else:
            raise ValueError(f"Trạng thái Studio không hợp lệ cho {slug}.")
        record["status"] = status
        if status != "scheduled":
            if "hold_terms" in project:
                from copy_desk import check_authored, string_list
                holds = string_list(project, "hold_terms")
                check_authored(caption, holds, f"Caption đăng {slug}")
                if product:
                    check_authored(product["label"], holds, f"Nhãn giỏ của {slug}")
            disclosure = post.get("commercial_disclosure")
            if disclosure is not None and disclosure not in ("own_brand", "paid_partnership"):
                raise ValueError(f"commercial_disclosure của {slug} cần là own_brand hoặc paid_partnership.")
            if disclosure is None and affiliate:
                disclosure = "paid_partnership"
            if disclosure is None and product is not None:
                disclosure = "select_matching_type"
            ai_label = post.get("ai_label_required")
            if "ai_label_required" in post and type(ai_label) is not bool:
                raise ValueError(f"ai_label_required của {slug} cần là true hoặc false.")
            record["studio_checks"] = {
                "commercial_disclosure": disclosure,
                "music_rights": "commercial" if disclosure else "standard",
                "ai_label_required": ai_label,
            }
        entries.append(record)

    interval = assign_schedule(entries, start, settings)
    return {"account": account, "product": product, "interval_minutes": interval, "posts": entries}


def publish_pack(prepared, settings, output, check, *, affiliate):
    from library import audit, warnings

    if output.exists() or "raw" in output.parts:
        raise ValueError("Chọn thư mục gói đăng mới nằm ngoài raw.")
    queue = make_queue(prepared, settings, affiliate=affiliate)
    for (timeline, project, path), post in zip(prepared, queue["posts"], strict=True):
        if post["status"] != "scheduled":
            rights = audit(project, timeline.parent)
            post["audio_sources"] = rights
            for warning in warnings(rights):
                print(f"{path.name} · {warning}")
            if any(row["status"] == "background" for row in rights["tracks"]):
                raise ValueError(f"Cần rà tiếng nền lọt mic trên {path.name}. Xem các mốc test_audio trong rights.")
            if any(row["status"] in ("changed", "platform", "missing") or
                   (row["track"] == "music" and row["status"] == "unknown") for row in rights["tracks"]):
                raise ValueError(f"Rà lại âm thanh của {path.name} bằng rights. Thay nguồn hoặc xuất bản bỏ nhạc lót.")
        if not path.is_file():
            raise ValueError(f"Thiếu bản xuất đã duyệt: {path}")
        check(path, project)

    ready = [post for post in queue["posts"] if post["status"] == "to_upload"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tiktok-pack-", dir=output.parent) as scratch:
        staged = Path(scratch) / "pack"
        staged.mkdir()
        if ready:
            videos = staged / "videos"
            videos.mkdir()
            for post in ready:
                source = Path(post["source_file"])
                target = videos / post["upload_file"]
                try:
                    os.link(source, target)
                except OSError as error:
                    if error.errno != errno.EXDEV:
                        raise
                    shutil.copyfile(source, target)
        (staged / "queue.json").write_text(json.dumps(queue, indent=2, ensure_ascii=False) + "\n")
        staged.rename(output)
    print(f"{len(ready)} clip cần tải · {len(queue['posts']) - len(ready)} đã có trong Studio")
    print(output / "queue.json")
