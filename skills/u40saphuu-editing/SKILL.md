---
name: u40saphuu-editing
description: Dựng video chia sẻ high-tech cho kênh u40saphuu. Dùng để biên tập phần giải thích công nghệ, demo màn hình, voice-over, phụ đề hoặc bản nháp TikTok cho kênh này.
---

# Dựng video high-tech cho u40saphuu

Dùng [hậu kỳ màn hình](../../engine/HAU-KY.md) với `fit: "contain"`. Đặt `screen_focus` theo vùng nút đã xem trên nguồn, che dữ liệu bằng `screen_blur` trước khi phóng. Kiểm tra ô cận lẫn giao diện gốc. Khi không đủ chỗ, giữ toàn màn hình và dời chữ hoặc chia lại bước thao tác.

Trong `direct`, có thể dùng [chọn đoạn ít rung](../../engine/WORKFLOW.md#cắt-theo-phách-và-nối-tiếng-camera) cho cảnh nối đã xem như góc máy hoặc cận thiết bị. Giữ nguyên thao tác trên màn hình, vùng che và thời gian đọc kết quả. Duyệt từng bước trên điện thoại, nhất là lúc phụ đề từ `field_audio` đi qua điểm đổi hình.

Đọc [hồ sơ kênh](../../tiktok/u40saphuu/CHANNEL.md). Xác định khái niệm hoặc thao tác anh muốn người xem hiểu sau video. Chọn cách dựng theo mục tiêu của tập.

Áp dụng [skill sản xuất chung](../tiktok-video-production/SKILL.md). Ưu tiên quay màn hình trực tiếp để đọc được chữ và con trỏ. Dùng góc ngang mắt để anh mở câu hỏi, rồi cận tay hoặc thiết bị nếu có thao tác vật lý. Giữ lại một cảnh đầu ra đủ lâu để đối chiếu.

- **Giải thích khái niệm.** Mở bằng một hiện tượng hoặc câu hỏi thực tế. Cho thấy ví dụ cụ thể rồi mới gọi tên khái niệm. Kết bằng một câu tóm ý hoặc giới hạn mà người xem cần nhớ.
- **Demo công cụ hoặc quy trình.** Cho xem đầu ra trước, rồi lần lượt chỉ ra các bước làm được việc. Khi một bước cần phiên bản, thiết bị hoặc điều kiện riêng, ghi rõ ngay trên cảnh đó. Giữ kết quả đủ lâu để người xem tự đối chiếu.

Nếu tập trả lời truy vấn Search, dùng cách người xem gọi vấn đề, như “cách tắt thông báo theo ứng dụng”, rồi ghi đúng tên nút ở cảnh demo. Khi thấy retention tụt ở một bước, kiểm tra có đủ thời gian để đọc nút và nhìn thấy dấu hiệu thành công. [Quy trình Creator Academy](../tiktok-video-production/references/creator-academy.md)

Viết voice-over theo điều đang xảy ra trên hình. Giải nghĩa thuật ngữ ngay lần đầu dùng. Khi quay màn hình, cắt hoặc phóng đúng vùng đang thao tác, đặt phụ đề tránh tên nút và kết quả, tăng nhịp ở đoạn chờ và chậm lại ở thao tác quan trọng. Soát tên tính năng và chi tiết có thể thay đổi theo phiên bản bằng tài liệu chính thức nếu chúng ảnh hưởng đến cách làm.

Xuất MP4 theo [ngày nguồn và tên tập](../../tiktok/AGENTS.md). Đánh dấu bước hoặc thuật ngữ cần anh xác nhận trong phần bàn giao.

Khi render bằng [engine dựng](../../engine/README.md), chọn preset `u40saphuu`. Dùng `fit: "contain"` cho cảnh màn hình có nút hoặc kết quả sát mép. Đặt tiếng `tap` ở bước thật sự cần chỉ dẫn.
