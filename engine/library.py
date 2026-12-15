"""Local catalog, integrity checks and music provenance for a specific timeline."""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata

from cut import delivery_platform, music_tracks, read_object

ROOT = Path(__file__).resolve().parent / "assets"
LIBRARY = ROOT / "library"
AUDIO = ("music", "sfx", "ambience")
NOTES = {
    "background": "Chưa rà xong tiếng loa, nhạc hoặc thoại lọt vào mic trong cảnh thử.",
    "camera": "Khớp tệp camera đã rà. Nghe lại nhạc lọt vào hiện trường, chưa xác nhận quyền thương mại.",
    "original": "Âm thanh do engine tạo.",
    "cc0": "Nguồn công bố CC0. Giữ hồ sơ và kiểm tra cảnh báo khi đăng.",
    "stock": "Mixkit Free License. Dùng trong video, giữ nguồn và kiểm tra điều khoản.",
    "platform": "Bản TikTok Studio để tra cứu. Chọn lại trong CML theo vùng và loại bài khi đăng.",
    "unknown": "Thiếu hồ sơ cho đúng nội dung tệp. Kiểm tra quyền hoặc thay nguồn.",
    "changed": "Tệp trong kho đã đổi so với mã SHA-256 đã lưu.",
    "missing": "Không tìm thấy tệp.",
    "declared": "Có hồ sơ do người dựng khai báo. Đối chiếu chứng từ trước khi đăng.",
}
BLOCKED = {"platform", "unknown", "changed", "missing", "background"}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def catalog_data(folder):
    full = folder / "catalog.json"
    return read_object(full if full.exists() else folder / "starter.json")


def cml_data():
    latest = max(LIBRARY.glob("cml-vn-*.json"), default=LIBRARY / "cml-sample.json")
    return read_object(latest)


@lru_cache(maxsize=1)
def catalog():
    data = catalog_data(LIBRARY)
    records = {}
    for row in data["entries"]:
        key = row["id"]
        if key in records or not (ROOT / row["file"]).resolve().is_relative_to(ROOT):
            raise ValueError(f"Trùng ID hoặc sai đường dẫn tài nguyên {key}.")
        group = data["groups"][row["group"]]
        records[key] = {**row, "origin": {**group, "author": row.get("author", group["author"])},
                        "path": ROOT / row["file"]}
    return records


def search(query, kind=None):
    def fold(s):
        text = unicodedata.normalize("NFD", s.casefold().replace("đ", "d"))
        return "".join(c for c in text if not unicodedata.combining(c))

    words = fold(query).split()
    for key, row in catalog().items():
        if (kind and row["kind"] != kind) or state(row) == "platform":
            continue
        fields = [key, row["title"], row["origin"]["author"], row.get("use", ""), *row["tags"]]
        text = fold(" ".join(fields))
        if all(w in text for w in words):
            yield row


def state(row):
    if row["group"] == "tiktok":
        return "platform"
    if row["group"] == "studio":
        return "original"
    if row["origin"]["license"] == "CC0 1.0":
        return "cc0"
    if row["group"].startswith("mixkit-"):
        return "stock"
    return "unknown"


def asset(key, kinds):
    row = catalog().get(key) if isinstance(key, str) else None
    if row is None or row["kind"] not in kinds:
        raise ValueError(f"Không có tài nguyên {key!r} thuộc {', '.join(kinds)}.")
    if state(row) in BLOCKED:
        raise ValueError(NOTES[state(row)])
    if checksum(row["path"]) != row["sha256"]:
        raise ValueError(f"Nội dung tài nguyên {key} đã thay đổi. Kiểm tra nguồn.")
    return row


def bind_assets(project, folder):
    """Turn explicit library references into ordinary relocatable files."""
    for track, kinds in [("music", ("music",)), ("sfx", ("sfx", "ambience")), ("graphics", ("graphic",))]:
        values = music_tracks(project) if track == "music" else project.get(track, [])
        for cue in values:
            if not isinstance(cue, dict) or "asset" not in cue:
                continue
            if "file" in cue or "id" in cue:
                raise ValueError(f"Chọn một trong asset, file hoặc id ở {track}.")
            row = asset(cue["asset"], kinds)
            del cue["asset"]
            cue["file"] = os.path.relpath(row["path"], folder)
            if track == "graphics" and row["group"] in ("icon", "particle"):
                cue.setdefault("width", .16)


def verify_all(ffmpeg):
    """Decode all asset streams, including dependencies. AEP itself requires Adobe."""
    rows = list(catalog().values())
    files = [(row["file"], row["sha256"], row["kind"] in AUDIO) for row in rows]
    files.extend((dep["file"], dep["sha256"], dep["file"].endswith(".wav"))
                 for row in rows for dep in row.get("dependencies", []))

    def check(pair):
        name, expected, audio = pair
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT) or not path.is_file() or checksum(path) != expected:
            return f"Thiếu hoặc sai mã tệp {name}"
        if path.suffix == ".aep":
            with path.open("rb") as f:
                header = f.read(12)
            if header[:4] != b"RIFX" or header[8:] != b"Egg!":
                return f"Sai định dạng project {name}"
            return
        streams = ["-map", "0:a", "-map", "0:v?"] if audio else ["-map", "0:v", "-map", "0:a?"]
        proc = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-xerror", "-threads", "1",
                               "-i", str(path), *streams, "-f", "null", "-"],
                              stderr=subprocess.PIPE, text=True)
        if proc.returncode:
            return f"Không giải mã được {name} · {proc.stderr.strip()}"

    with ThreadPoolExecutor(max_workers=3) as pool:
        errors = list(filter(None, pool.map(check, files)))
    if errors:
        raise ValueError("\n".join(errors))
    print(f"{len(rows)} mục · {len(files)} tệp khớp SHA-256 · media giải mã được · AEP kiểm tra header")


def declaration(path, digest, platform):
    """User-supplied evidence must describe this exact file and destination."""
    sidecar = path.with_name(path.name + ".rights.json")
    if not sidecar.is_file():
        return None
    doc = read_object(sidecar)
    if (doc.get("sha256") != digest or doc.get("commercial") is not True
            or not isinstance(doc.get("platforms"), list) or platform not in doc["platforms"]
            or not all(isinstance(doc.get(k), str) and doc[k].strip() for k in ("source", "license", "evidence"))):
        return None
    evidence = (path.parent / doc["evidence"]).resolve()
    if evidence in (path, sidecar) or not evidence.is_file() or not evidence.stat().st_size:
        return None
    return {k: doc[k] for k in ("source", "license", "evidence")}


def audit(project, folder):
    """Match by bytes even after a rename. No inference from filename or a title on a chart."""
    by_digest = {r["sha256"]: r for r in catalog().values() if r["kind"] in AUDIO}
    known = {r["path"].resolve(): r["sha256"] for r in catalog().values() if r["kind"] in AUDIO}
    platform = delivery_platform(project)
    cache = {}
    rows = []
    for track in ("music", "sfx", "voiceover", "field_audio"):
        entries = music_tracks(project) if track == "music" else project.get(track, [])
        if not entries:
            continue
        for n, item in enumerate(entries, 1):
            entry = {"track": track, "index": n}
            if not isinstance(item, dict):
                raise ValueError(f"Mục {track} số {n} cần là đối tượng JSON.")
            if track == "sfx" and item.get("id") in ("tap", "chime", "whoosh") and "file" not in item:
                rows.append({**entry, "id": item["id"], "status": "original", "check": NOTES["original"]})
                continue
            if not isinstance(item.get("file"), str) or not item["file"].strip():
                raise ValueError(f"Mục {track} số {n} thiếu tệp âm thanh hoặc dùng sai ID.")
            path = (folder / item["file"]).resolve()
            status = "missing"
            entry["file"] = item["file"]
            if path.is_file():
                if path not in cache:
                    cache[path] = checksum(path)
                digest = entry["sha256"] = cache[path]
                found = by_digest.get(digest)
                if track == "field_audio":
                    entry.update({k:item.get(k) for k in ("source", "in", "out", "at", "role", "shot")})
                if track == "voiceover" and item.get("ai_preset"):
                    entry.update(preset=item["ai_preset"], model=item.get("ai_model"))
                if (path in known and known[path] != digest or
                        track == "voiceover" and item.get("ai_preset") and item.get("source_sha256") != digest or
                        track == "field_audio" and item.get("source_sha256") not in (None, digest)):
                    status = "changed"
                elif found:
                    status = state(found)
                    origin = found["origin"]
                    entry.update(id=found["id"], author=origin["author"], license=origin["license"],
                                 source=origin["page"], terms=origin.get("license_url"))
                elif (track == "field_audio" and item.get("source_sha256")==digest
                      and item.get("reviewed") is True and path.suffix.lower() in (".mov",".mp4",".m4v",".mkv",".webm")
                      and (path.name == item.get("source") or item.get("source") in
                           ("youtube-"+path.name,"tiktok-"+path.name))):
                    status = "camera"
                elif doc := declaration(path, digest, platform):
                    status = "declared"
                    entry.update(doc)
                else:
                    status = "unknown"
            rows.append({**entry, "status": status, "check": NOTES[status]})
    # A product test is camera audio on a video clip, not an added field track.
    # A listening note applies to one precise cut of the reviewed recording.
    for index, clip in enumerate(project.get("clips", []), 1):
        for check in clip.get("test_audio", []):
            path = (folder / clip["file"]).resolve()
            status, detail = "missing", ""
            if path.is_file():
                if path not in cache:
                    cache[path] = checksum(path)
                if (check["sha256"] != cache[path] or check["source"] != path.name
                        or any(check[k] != clip[k] for k in ("in", "out"))):
                    status = "changed"
                elif check.get("background") == "clear":
                    status = "camera"
                else:
                    status = "background"
                    detail = check.get("background") or ""
            rows.append({**check, "track": "test_audio", "index": index, "file": clip["file"],
                         "status": status, "check": f"{check['label']} · {check['in']:g}–{check['out']:g}s · "
                         + (detail or NOTES[status])})
    blocked = [row for row in rows if row["status"] in BLOCKED and
               (row["track"] != "voiceover" or row["status"] != "unknown")]
    return {"platform": platform, "tracks": rows, "needs_review": len(blocked),
            "manual": "Nghe cả tiếng camera, tiếng thu tại chỗ và lời đọc. Kiểm tra cả nhạc lọt từ loa, quán, TV hoặc màn hình. Không có đối chiếu fingerprint với TikTok."}


def warnings(report):
    for row in report["tracks"]:
        if row["status"] in BLOCKED and (row["track"] != "voiceover" or row["status"] != "unknown"):
            yield f"{row['track']} · {Path(row['file']).name} · {row['check']}"


def inspect_timeline(path, *, dest=None, clean=None, strict=False):
    from edit import store_timeline, store_versioned_json

    path = path.resolve()
    project = read_object(path)
    bind_assets(project, path.parent)
    report = audit(project, path.parent)
    report["timeline"] = path.name
    report["timeline_sha256"] = checksum(path)
    for row in report["tracks"]:
        print(f"{row['track']} · {row.get('id') or Path(row['file']).name} · {row['status']} · {row['check']}")
    print(report["manual"])
    if dest:
        dest = dest.resolve()
        if "raw" in dest.parts or dest.suffix.lower() != ".json":
            raise ValueError("Ghi báo cáo JSON ngoài raw.")
        store_versioned_json(dest, report, "Báo cáo nguồn âm thanh")
    if clean:
        clean = clean.resolve()
        if clean == path or clean.parent != path.parent or not re.fullmatch(r"timeline-v[0-9]{2,}\.json", clean.name):
            raise ValueError("Chọn timeline-vNN.json mới bên cạnh bản gốc.")
        if not project.pop("music", None):
            raise ValueError("Timeline đã không có nhạc lót.")
        project.pop("music_changes", None)
        from finishing import reset_finish
        reset_finish(project)
        project["export_episode"] = (project.get("export_episode") or path.parent.name) + "-no-music"
        store_timeline(clean, project)
        print(f"Đã bỏ lớp music, giữ tiếng camera, lời đọc và SFX. Nghe lại các lớp có thể chứa nhạc · {clean}")
    if strict and report["needs_review"]:
        raise ValueError("Còn nguồn âm thanh cần xác minh trong timeline được kiểm tra.")


def write_browser():
    """Embed a compact snapshot so file:// previews work without a server."""
    from urllib.parse import quote

    rows = []
    for key, item in catalog().items():
        if state(item) == "platform":
            continue
        source = item["origin"]
        rows.append(dict(id=key, kind=item["kind"], title=item["title"], author=source["author"],
                         src=quote(os.path.relpath(item["path"], LIBRARY)), tags=item["tags"],
                         use=item.get("use"), duration=item.get("duration"), status=state(item),
                         page=source["page"], terms=source.get("license_url"), size=item.get("size"),
                         genre=item.get("genre"), bpm=item.get("analysis", {}).get("bpm"),
                         offset=item.get("analysis", {}).get("cue_in"), archive=source.get("archive")))
    cml = cml_data()
    payload = json.dumps({"local": rows, "cml": cml}, ensure_ascii=False, separators=(",", ":"))
    template = Path(__file__).with_name("library.html").read_text(encoding="utf-8")
    page = template.replace("__DATA__", payload.replace("<", r"\u003c"))
    (LIBRARY / "index.html").write_text(page, encoding="utf-8")
