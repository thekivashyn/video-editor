#!/usr/bin/env python3
"""Put official downloads and direct audio files in the shared library."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen


LIBRARY = Path(__file__).resolve().parent / "assets" / "audio"
AUDIO_EXTENSIONS = {".aac", ".aif", ".aiff", ".flac", ".m4a", ".mp3", ".mp4", ".ogg", ".wav"}


def audio_name(name):
    if not name or name != Path(name).name or "\\" in name:
        raise ValueError(f"Dùng tên tệp, không kèm đường dẫn: {name!r}")
    if Path(name).suffix.lower() not in AUDIO_EXTENSIONS:
        raise ValueError(f"Tên tệp cần có đuôi âm thanh hỗ trợ: {name!r}")
    return name


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.digest()


def verify_audio(path, name):
    if not path.stat().st_size:
        raise ValueError(f"Tệp rỗng: {name}")
    if shutil.which("afinfo"):
        command = ["afinfo", str(path)]
    elif shutil.which("ffprobe"):
        command = ["ffprobe", "-v", "error", "-select_streams", "a:0",
                   "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)]
    else:
        raise ValueError("Cần afinfo hoặc ffprobe để kiểm tra tệp âm thanh.")

    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not result.stdout.strip():
        raise ValueError(f"Không đọc được luồng âm thanh trong {name}.")


def store(stream, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".audio-",
                                     suffix=target.suffix) as temp:
        shutil.copyfileobj(stream, temp, length=1024 * 1024)
        temp.flush()
        staged = Path(temp.name)
        verify_audio(staged, target.name)
        try:
            os.link(staged, target)
        except FileExistsError:
            if target.is_symlink() or not target.is_file() or digest(staged) != digest(target):
                raise ValueError(f"Đã có tệp khác cùng tên: {target}") from None
            print(f"Đã có bản giống hệt trong thư viện: {target}")
        else:
            print(f"Đã nhập: {target}")


def fetch_audio(args, folder):
    url = urlsplit(args.url)
    if url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError("Dùng link HTTPS tải trực tiếp, không kèm thông tin đăng nhập.")
    name = audio_name(args.name or unquote(Path(url.path).name))
    with urlopen(args.url, timeout=30) as response:
        if response.headers.get_content_type() in {"text/html", "application/json"}:
            raise ValueError("Link trả về trang web hoặc API. Hãy dùng link tệp hoặc lệnh import.")
        store(response, folder / name)


def browser_file_ready(path):
    return path.is_file() and not path.is_symlink() and path.stat().st_size > 0


def import_audio(args, folder):
    incoming = args.from_dir.expanduser().resolve(strict=True)
    names = dict.fromkeys(audio_name(name) for name in args.names)
    sources = {incoming / name: folder / name for name in names}
    deadline = time.monotonic() + args.wait
    if args.wait:
        print(f"Đang chờ tệp tải từ trình duyệt trong {incoming}", flush=True)
    while missing := [path.name for path in sources if not browser_file_ready(path)]:
        if time.monotonic() >= deadline:
            raise ValueError(f"Chưa có tệp tải hoàn tất: {', '.join(missing)}")
        time.sleep(0.4)

    for source, target in sources.items():
        if source == target:
            raise ValueError(f"Tệp đã ở đúng thư mục: {source}")
        with source.open("rb") as stream:
            original = os.fstat(stream.fileno())
            store(stream, target)
        if args.move:
            current = source.stat()
            if not os.path.samestat(original, current) or original.st_mtime_ns != current.st_mtime_ns:
                raise ValueError(f"Bản tải đã thay đổi trong lúc nhập: {source}")
            try:
                source.unlink()
            except PermissionError:
                print(f"Bản trong thư viện đã lưu. Cần quyền để dọn {source}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="Tải từ link trực tiếp vào workspace")
    fetch.add_argument("url")
    fetch.add_argument("--name", help="Đặt tên khi URL tải không có đuôi tệp")
    fetch.add_argument("--source", required=True, help="Tên nguồn, ví dụ mixkit")
    importer = sub.add_parser("import", help="Nhập đúng tên tệp do trình duyệt tải")
    importer.add_argument("names", nargs="+")
    importer.add_argument("--from-dir", type=Path, default=Path.home() / "Downloads")
    importer.add_argument("--source", default="tiktok-studio")
    importer.add_argument("--wait", type=int, default=0, metavar="SECONDS")
    importer.add_argument("--move", action="store_true", help="Dọn bản tải sau khi kiểm tra bản lưu")
    for command in (fetch, importer):
        command.add_argument("--category", choices=("music", "sfx", "ambience"), default="music")
    args = parser.parse_args()

    try:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.source):
            raise ValueError("Tên nguồn chỉ gồm chữ thường, số và dấu gạch nối.")
        folder = LIBRARY / args.category / args.source
        if args.command == "fetch":
            fetch_audio(args, folder)
        else:
            if args.wait < 0:
                raise ValueError("Thời gian chờ phải từ 0 giây trở lên.")
            import_audio(args, folder)
        print("Đã kiểm tra định dạng. Lưu chứng từ sử dụng và chạy rights trước khi đăng.", file=sys.stderr)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
