---
name: vochongconhau-editing
description: Dựng vlog du lịch cho kênh vochongconhau. Dùng để chọn cảnh chuyến đi, biên tập hội thoại hai vợ chồng, làm voice-over nối cảnh, phụ đề hoặc lồng affiliate vào các đoạn thực sự dùng sản phẩm.
---

# Dựng vlog du lịch cho vochongconhau

Chạy [hậu kỳ](../../engine/HAU-KY.md) sau khi chốt thoại. So cùng mốc ở mặt người, vùng tối ven nước và biển hiệu sáng. Dùng `finish_lock: true` ở cảnh cần giữ chênh sáng có chủ ý. Nghe hai phía từng mốc `continuity`, nhất là câu nói vắt qua điểm cắt. Với bản ngang, phân tích lại trên khung YouTube.

Với brief vlog cầm tay mới, đặt `"stabilize": "auto"` và `"wind_filter": "auto"`. Kiểm tra mặt và người đi sát mép khi qua cầu hoặc lên xuống bậc. So tiếng gốc và bản xuất ngay lúc gió tạt và khi vừa dứt gió. Giữ tiếng cười, giọng trầm và nhịp thở. Nếu lời mỏng, xem lại `highpass` của câu rồi nghe lại. [Quy trình chống rung và lọc gió](../../engine/WORKFLOW.md#chống-rung-và-lọc-gió)

Khi dùng `direct`, nghe và chọn câu đối đáp hoặc tiếng hiện trường trước. Cho lời vào sớm qua `field_audio.lead` hoặc để tiếng cười, tiếng bước chân kéo qua cảnh kế khi đúng bối cảnh. Với cảnh rộng và cảnh nối đã xem, cân nhắc `smart_trim.duration` hoặc một chuỗi `smart_trim.beats`. Giữ khoảnh khắc tàu qua cầu, hai người quay lại hoặc chạm tay bằng `keep`. Kiểm tra hướng đi, mặt người, nhịp thở và nhạc lọt vào mic. [Xem cách dựng Ô Trấn](../../engine/WORKFLOW.md#cắt-theo-phách-và-nối-tiếng-camera)

Đọc [hồ sơ kênh](../../tiktok/vochongconhau/CHANNEL.md). Tìm một mạch cho video, chẳng hạn một điểm đến, một tình huống bất ngờ hoặc một khoảnh khắc hai người nhớ nhất. Dùng các clip còn lại để định vị nơi chốn và nối hành trình.

Áp dụng [skill sản xuất chung](../tiktok-video-production/SKILL.md). Khi quay một điểm dừng, lấy một cảnh rộng định vị, một cảnh hai người trải nghiệm và một cận có âm thanh thật. Cảnh nối như bước chân, tay mở cửa hoặc nhìn ra cửa sổ giúp chuyển địa điểm mà vẫn giữ hướng di chuyển.

1. Mở bằng khoảnh khắc có chuyện xảy ra rồi cho người xem biết hai người đang ở đâu hoặc sắp làm gì. Xen cảnh rộng để thấy không gian, cảnh cận cho chi tiết và cảnh người để giữ câu chuyện.
2. Ưu tiên hội thoại, tiếng hiện trường và phản ứng thật. Cắt bớt phần di chuyển lặp lại, giữ một nhịp nghỉ ở cảnh đáng ngắm hoặc sau câu nói hay. Thêm voice-over khi cần nối địa điểm, thời gian hoặc lý do đổi kế hoạch.
3. Nếu có món đồ thực sự giúp chuyến đi và đã có cảnh dùng, giới thiệu ở đúng lúc nó xuất hiện. Giữ phần mô tả gọn, nói rõ món đồ giúp được việc gì trong tình huống đó. Tập vẫn có thể kết bằng kỷ niệm, câu đối đáp hoặc hình ảnh của chuyến đi.

Soát tên địa điểm và thông tin thực tế trước khi đưa vào chữ hoặc lời đọc. Kiểm tra nhạc nền, thoại hai người và phụ đề trên khung dọc. Xuất MP4 theo [ngày nguồn và tên tập](../../tiktok/AGENTS.md), đánh dấu mốc tích hợp affiliate nếu có.

Với tập người xem có thể tìm theo địa điểm, ghi địa danh đã xác minh vào mô tả hoặc bìa và giữ cảnh định vị đủ rõ. Khi điểm tụt retention rơi vào đoạn di chuyển, xem đoạn đó có đưa người xem tới một điểm mới hay chỉ lặp lại cảnh đường. Giữ phần hội thoại và phản ứng tạo câu chuyện. [Quy trình Creator Academy](../tiktok-video-production/references/creator-academy.md)

Khi render bằng [engine dựng](../../engine/README.md), chọn preset `vochongconhau`. Giữ mức tiếng hiện trường nơi có đối thoại hoặc không khí chuyến đi. Canh voice-over vào những khoảng cần nối chuyện.

Khi cần nhiều tỷ lệ cho cùng một chuyến đi, theo [quy trình dựng nhiều khung](../../engine/WORKFLOW.md). Dùng `profile` là `vlog`, chọn khung chính trước và gắn `role` là `dialogue` cho cảnh cần nghe rõ. Ghi `focus_box` theo vùng cần giữ trên nguồn. So từng khung ở đầu, giữa, cuối cảnh và rà lời bị cắt trong `transcript.omitted` nếu có SRT. Dùng `product` và hồ sơ nghiên cứu cho tập affiliate.
