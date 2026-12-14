# Video Editor

Dựng video trên macOS bằng dòng lệnh. Bạn chọn đoạn cắt trong một tệp JSON, thêm phụ đề tiếng Việt và âm thanh, rồi xuất MP4 H.264/AAC 30 fps. Có thể dựng dọc, ngang hoặc vuông từ cùng một nguồn.

## Cài đặt và kiểm tra

Cần Python 3.11 trở lên, FFmpeg 9 có `libx264` và `ffprobe`, cùng Swift và Clang trong Xcode Command Line Tools. Nếu thiếu công cụ biên dịch, chạy `xcode-select --install`. Nếu dùng Homebrew, cài các công cụ còn thiếu bằng `brew install python ffmpeg`.

Chạy từ thư mục gốc của repo. Bộ kiểm thử tự tạo clip tạm, không cần tài khoản mạng xã hội hay video riêng.

```sh
sh engine/edit.sh doctor
sh engine/edit.sh library --check --refresh
sh engine/edit.sh test
```

Mở `engine/assets/library/index.html` sau khi chạy `--refresh` để nghe thử và tìm tài nguyên theo tên.

## Dựng thử 5 giây

Chọn một clip dài ít nhất 5 giây. Thay đường dẫn trong lệnh `cp` bằng tệp của bạn và giữ đúng đuôi tệp trong cả lệnh lẫn timeline.

```sh
mkdir -p local/demo/raw/2026-12-14 local/demo/edits/hello
cp "/đường/dẫn/clip.mp4" local/demo/raw/2026-12-14/clip.mp4
cat > local/demo/edits/hello/timeline-v01.json <<'JSON'
{
  "platform": "local",
  "channel": "demo",
  "aspect": "16:9",
  "clips": [{"file": "../../raw/2026-12-14/clip.mp4", "in": 0, "out": 5}],
  "captions": [{"start": 0.4, "end": 3.5, "text": "Xin chào!"}],
  "sfx": [{"asset": "ui-click-001", "at": 0.4}]
}
JSON
sh engine/edit.sh render local/demo/edits/hello/timeline-v01.json \
  local/demo/exports/2026-12-14/hello/demo-hello-v01-preview.mp4 --preview
```

Đường dẫn nguồn tính từ thư mục chứa timeline. Với clip dọc, đổi `aspect` thành `9:16`. Để xuất bản đủ độ phân giải, bỏ `--preview` và chọn tên tệp MP4 mới. Mở bản xuất để kiểm tra khung hình, lời, nhạc và phụ đề.

## Phạm vi bản chia sẻ

- [Bộ tài nguyên đi kèm](engine/assets/library/starter.json) gồm 2 bản nhạc, 21 hiệu ứng âm thanh, 1 tiếng nền, 12 đồ họa và 4 chất liệu. Danh mục ghi nguồn, tác giả, giấy phép và mã SHA-256. Danh sách gợi ý TikTok chỉ chứa thông tin tham khảo.
- Engine ưu tiên `catalog.json` trong mỗi kho khi có sẵn. Máy mới dùng `starter.json`. Dùng `sh engine/edit.sh library --kind music` để xem các ID đang có.
- Các ví dụ trong tài liệu chuyên sâu có tên kênh, đường dẫn và liên kết từ dự án gốc. Video, trang duyệt từng tập, tài khoản, mô hình giọng nói và kho tải thêm được giữ riêng. Hãy thay đường dẫn, ID và thông tin kênh bằng dữ liệu của bạn.
- Git bỏ qua các dự án trong `local/`, dữ liệu kênh, bản thu, bản xuất và tệp tải thêm. Kiểm tra `git diff --cached --stat` trước khi chia sẻ thay đổi.

## Dựng nhiều cảnh

Xem [quy trình chọn cảnh, cắt theo SRT và xuất nhiều tỷ lệ](engine/WORKFLOW.md), [hướng dẫn lệnh và bàn duyệt](engine/README.md) và [hướng dẫn sản xuất](skills/tiktok-video-production/SKILL.md). Chạy `sh engine/edit.sh profiles` để xem các cấu hình có sẵn.
