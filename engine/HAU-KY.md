# Hậu kỳ theo kênh

[Mở phòng hậu kỳ của ba kênh](../local/post-production/edits/2026-12-14/compare-v01.html) · [Chọn cảnh và khung xuất](WORKFLOW.md) · [Chọn giọng đọc](VOICEOVER.md)

## Chạy từ gốc workspace

Chốt điểm cắt, lời đọc và các lớp tiếng trước khi đo cả tập. Khi dựng từ brief, thêm `--finish`. Mỗi tỷ lệ được đo lại độc lập. Với series sản phẩm, so hai hook trước, chỉ cân bản đã chọn.

```sh
sh engine/edit.sh direct "$tap/brief-v01.json" "$tap/timeline-v01.json" \
  --finish --preview --desk "$tap/desk-v01.html"

sh engine/edit.sh studio "$intake" "$cau_hoi" --mode full --finish \
  --version v02 --desk "$tap/desk-v02.html"
```

Đặt `tap` là đường dẫn thư mục dựng của tập. Với timeline đã có, chọn số phiên bản mới trong cùng thư mục. Lệnh sau giữ lại thời lượng và thứ tự cảnh.

```sh
sh engine/edit.sh finish "$tap/timeline-v02.json" "$tap/timeline-v03.json" \
  --preview --desk "$tap/desk-v03.html"
```

Với nguồn cũ chưa chia thư mục ngày quay, thêm `--video` và đường dẫn MP4 mới dưới `exports`. Nếu chỉ đổi nhạc hoặc ghép lời vào một bản thiếu báo cáo dựng, dùng `--direction "$tap/direction-v01.json"` của bản có cùng cảnh và timecode. Engine từ chối ghép báo cáo khi đoạn nguồn không khớp. Khi sửa âm hoặc đổi vị trí chữ, chạy lại `finish` sang số mới. Engine bỏ các chỉnh sửa tự sinh của lần trước rồi đo lại. Tệp media nguồn cần giữ nguyên trong suốt quá trình.

## Chọn cách xử lý

| Dạng nội dung | Xử lý | Điểm cần nhìn hoặc nghe |
|---|---|---|
| Du lịch, kể chuyện | Lấy mẫu sáng sau chuyển HDR và LUT. So các cảnh liền kề cùng nguồn hoặc cùng LUT, có dải sáng gần nhau. Chỉnh vùng trung gian tối đa 10 mức trong cả cảnh. | Mặt người, chi tiết tối, vùng đèn, điểm nối có câu nói. |
| Review sản phẩm, biểu diễn | Giữ màu gốc. Tăng giảm âm lượng cùng một mức cho toàn tập sau bộ giới hạn đỉnh. | So hai đoạn thử ở cùng mức loa, rà nền lọt vào mic. |
| Quay màn hình | Cắt ô cận từ nguồn đã áp mặt nạ, đặt trên khoảng trống phía trên. Giữ giao diện đầy đủ bên dưới. | Đọc chữ nhỏ và kiểm tra vùng riêng tư ở cả hai nơi. |

Với cảnh có ánh sáng chủ ý hoặc muốn giữ bố cục, thêm `"finish_lock": true` cho cảnh. Khóa này áp dụng cho phần hình. Cảnh quá ngắn, đang chuyển hiệu ứng, sáng thay đổi mạnh hoặc đã có ô cận được giữ nguyên khi cân sáng.

Trong brief hướng dẫn, dùng vùng nút đã xác nhận. Tọa độ là `[x, y, rộng, cao]` theo tỷ lệ trên hình nguồn đã xoay, tính từ góc trái trên.

```json
{
  "role": "screen",
  "fit": "contain",
  "screen_focus": [0.60, 0.47, 0.18, 0.05]
}
```

Nếu không có `screen_focus`, engine chỉ lấy `focus_box` từ ứng viên `reviewed: true` ở cảnh `screen`. Khi có đồ họa, chữ phía trên, HDR hoặc khoảng trống không đủ, engine bỏ ô cận. Với bản thử chủ đích im tiếng, đặt `"auto_assets": false` trong brief và không ghép nhạc, SFX hay tiếng nguồn.

## Rà bản phối và MP4

`finishing.before` là số đo của toàn bộ bản phối trước bước cân cuối. `preview_aac` là kết quả mã hóa thử. `decoded` trong báo cáo là số đo trên MP4 đã xuất. Mốc nội bộ là −18 LUFS cho TikTok và local, −19 LUFS cho YouTube. Đây là mục tiêu phối âm của workspace. Engine ưu tiên đỉnh sau AAC không vượt −1,5 dBTP và tăng tối đa 6 dB. Nếu tiếng quá nhỏ hoặc im, kiểm tra nguồn trước khi tăng. Xem `reason` để biết vì sao chưa đạt mục tiêu.

Đọc cả `findings` và `human_review`. Bản xuất bị gắn cờ khi đỉnh vượt −1 dBTP hoặc độ lớn lệch quá 0,5 LU so với bản AAC thử. Mức đạt không xác nhận quyền đăng. Rà [nguồn nhạc và SFX](assets/library/README.md) cùng phần thu trực tiếp trước khi dùng thương mại.

```sh
sh engine/edit.sh render "$tap/timeline-v03.json" "$mp4"
sh engine/edit.sh screen "$tap/timeline-v03.json" "$mp4" \
  --report "$tap/screen-full-v03.json" --desk "$tap/desk-full-v03.html"
```

Đặt `mp4` là đường dẫn bản đầy đủ mới. Phát trọn bản này trước khi bàn giao.

## So hai phiên bản

Dùng [danh sách mẫu](../local/post-production/edits/2026-12-14/selection.json). Mỗi tập trong `episodes` có `desk` là bàn duyệt sau, `before` là MP4 trước và `points` là danh sách cặp giây và tên mốc. Đường dẫn tính từ tệp JSON. Dùng hai bản cùng thứ tự cảnh, kích thước, số khung và thời lượng. Engine kiểm tra kích thước, số khung, thời lượng và mã SHA-256 của MP4 sau. Trang mở ngoại tuyến, tham chiếu MP4 tại chỗ. Dùng phím **1** và **2** để chuyển bản.

```sh
sh engine/edit.sh review-room "$tap/selection.json" "$tap/compare-v01.html"
```

## Bản thử ngày 14/12/2026

Ba cặp đều là bản xem 540 × 960, 30 fps. Giữ nguyên các bản đầy đủ đã có.

- **Vợ Chồng Có Nhau** · Quay 03/12/2026, thư mục theo ngày khởi hành 02/12. [vochongconhau-o-tran-ngay-dau-v07-preview.mp4](../tiktok/vochongconhau/exports/2026-12-02/o-tran-ngay-dau/vochongconhau-o-tran-ngay-dau-v07-preview.mp4) · [Duyệt 27 cảnh](../tiktok/vochongconhau/edits/o-tran-ngay-dau/desk-v07.html). Cân sáng 16 cảnh. Năm điểm nối cần xem cùng lời và phản ứng.
- **Tri Lowtech** · Quay 08/12/2026. [tri-lowtech-ban-phim-ek398s-08-nghe-hai-goc-v03-preview.mp4](../tiktok/tri-lowtech/exports/2026-12-08-ban-phim/ban-phim-ek398s/08-nghe-hai-goc/tri-lowtech-ban-phim-ek398s-08-nghe-hai-goc-v03-preview.mp4) · [Duyệt tiếng gõ](../tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc/desk-v03.html). Tăng chung 1,05 dB. Rà tiếng phim có thể lọt từ loa ở 2,60–4,56 giây. Chưa duyệt đăng affiliate.
- **U40** · Mẫu tạo 14/12/2026. [u40saphuu-thu-phong-man-hinh-v02-preview.mp4](../local/u40saphuu/exports/2026-12-14/thu-phong-man-hinh/u40saphuu-thu-phong-man-hinh-v02-preview.mp4) · [Duyệt ba thao tác](../local/u40saphuu/edits/thu-phong-man-hinh/desk-v02.html). Dùng ba ảnh chụp bàn chọn giọng. Bản im tiếng để thử bố cục khi chưa có footage kênh.
