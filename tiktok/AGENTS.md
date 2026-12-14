# Quy tắc sản xuất video TikTok

Đọc [skill sản xuất chung](../skills/tiktok-video-production/SKILL.md) và skill của đúng kênh trước khi chọn cảnh, lên shot list hoặc dựng.

- [tri-lowtech](../skills/tri-lowtech-editing/SKILL.md) dành cho review, demo sản phẩm và affiliate.
- [U40](../skills/u40saphuu-editing/SKILL.md) dành cho chia sẻ high-tech và quay màn hình.
- [Vợ Chồng Con Hậu](../skills/vochongconhau-editing/SKILL.md) dành cho vlog du lịch và trải nghiệm.

## Chuẩn cho video mới

- Mỗi video TikTok bàn giao dài tối thiểu 30 giây. Dựng dài hơn khi cần thời gian chứng minh hoặc kể trọn câu chuyện. Đặt `"min_duration": 30` hoặc ngưỡng cao hơn trong cut hoặc manifest của series mới.
- Mỗi review sản phẩm bắt đầu bằng hồ sơ đúng model và biến thể. Ghi nguồn hãng hoặc tài liệu trực tiếp, mốc footage cho từng điểm đưa vào video và các thông số còn cần kiểm tra trên đúng listing. Series affiliate dùng `"affiliate": true` cùng trường `research` trỏ tới hồ sơ Markdown.
- Khi tập nhắm Search, ghi một truy vấn tiếng Việt, nguồn tra và cảnh trả lời trong brief. Dùng [quy trình Creator Academy](../skills/tiktok-video-production/references/creator-academy.md) để duyệt đoạn mở, bìa, phụ đề và chọn thay đổi từ số liệu sau đăng.

## Lịch đăng TikTok Studio

- Xếp các video đã duyệt của một đợt trong cùng một ngày, từ **08:00 đến 23:30 giờ Việt Nam (GMT+7)**. Rải đều theo số bài trong ngày, chừa ít nhất 30 phút giữa hai bài trên cùng kênh.
- Xem lịch của cả kênh rồi chọn đủ suất trống cho đợt trước khi đặt bài đầu. Giữ thứ tự video theo manifest. Ví dụ ngày trống có năm bài có thể đăng lúc 08:00, 11:50, 15:40, 19:30 và 23:20.
- Với bài có gắn sản phẩm, đối chiếu ngày, giờ, múi giờ và listing ngay trước khi bấm Schedule. TikTok Studio trên web có thể khóa nút sửa sau khi đặt lịch.
- Với gói `publish-pack`, rà `studio_checks` theo từng bài mới hoặc bản nháp. Đối chiếu loại khai báo, quyền nhạc và nhãn AI khi áp dụng, rồi xem trước mô tả, phụ đề và bìa trong Studio. [Cách đọc gói đăng](../engine/README.md#chuẩn-bị-cả-đợt-đăng-tiktok-studio)
- Khi đổi lịch một bài đã hẹn, đối chiếu bài theo link và giờ trong Studio. Ghi giờ mới vào `publish.json` sau khi Studio xác nhận.

## Thư mục và tên xuất

- Lưu footage ở `<kenh>/raw/<thu-muc-buoi-quay>/`. Giữ nguyên tên camera gốc và tên các thư mục ngày đã có. Buổi quay mới ưu tiên `YYYY-MM-DD` để dễ sắp xếp.
- Lưu timeline, cue âm thanh, đồ họa và LUT theo tập ở `<kenh>/edits/<ten-tap>/`. Dùng tên tập ngắn, chữ thường không dấu, phân cách bằng gạch ngang. Đặt timeline theo phiên bản, ví dụ `timeline-v07.json`.
- Với sản phẩm có nhiều video, lưu ở `<kenh>/exports/<thu-muc-buoi-quay>/<san-pham>/<ten-video>/<kenh>-<san-pham>-<ten-video>-vNN.mp4`. Dùng tên sản phẩm chung và một thư mục cho mỗi góc khai thác. Có thể thêm `01-`, `02-` vào tên video để xếp đúng thứ tự. Đặt phiên bản riêng trong từng thư mục.
- Với tập đơn, lưu ở `<kenh>/exports/<thu-muc-buoi-quay>/<ten-tap>/<kenh>-<ten-tap>-vNN.mp4`. Chép đúng tên folder từ `raw` trong cả hai kiểu. Bản xem nhẹ thêm `-preview` trước `.mp4`.
- Với tập quay nhiều ngày, chọn một thư mục nguồn chính đã dùng trong timeline và khai báo `export_shoot` theo đúng tên folder đó. Footage còn lại vẫn được tham chiếu từ ngày quay thật.
- Dùng `sh engine/edit.sh render <timeline>` từ gốc workspace để engine tự đặt đường dẫn. Tăng số phiên bản khi xuất lại. Trường `export_episode` dùng khi tên tập xuất khác với tên thư mục trong `edits`.
- Với một bộ sản phẩm, lưu `series.json` bên cạnh intake của sản phẩm. Dùng một intake và ghi chú nguồn chung. Mỗi video có một `cut-vNN.json` riêng. Chạy `sh engine/edit.sh series <series.json> --preview` để dựng các bản xem vào đúng thư mục.

Ví dụ tập lắp bàn quay ở `tri-lowtech/raw/8-12-2026/` xuất ra [tri-lowtech-lap-ban-go-v17.mp4](tri-lowtech/exports/8-12-2026/lap-ban-go/tri-lowtech-lap-ban-go-v17.mp4).
