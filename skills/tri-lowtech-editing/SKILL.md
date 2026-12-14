---
name: tri-lowtech-editing
description: Hậu kỳ TikTok Affiliate cho kênh tri-lowtech từ footage review sản phẩm công nghệ. Dùng để chọn cảnh, dựng bản nháp, viết và canh voice-over tiếng Việt, làm phụ đề hoặc sửa video review cho kênh này.
---

# Dựng review sản phẩm cho tri-lowtech

Đọc [hồ sơ kênh](../../tiktok/tri-lowtech/CHANNEL.md) và rà footage của đợt quay đang làm. Giữ tên tệp và timecode nguồn cho các cảnh được chọn. Lấy thông tin sản phẩm từ footage, thông tin anh cung cấp hoặc tài liệu của đúng mẫu đang review.

Áp dụng [skill sản xuất chung](../tiktok-video-production/SKILL.md). Khi lên shot list, ưu tiên cảnh dùng thật ở góc 3/4, top-down nếu có thao tác ráp và một cảnh cận thấy cơ chế hoặc bề mặt. Khi dựng, chừa hình cho bàn tay và chỉ thêm nhãn để người xem nhận ra bộ phận cụ thể.

## Nghiên cứu sản phẩm trước khi viết

- Xác nhận mẫu và biến thể từ chữ trên hộp, tem hoặc thân sản phẩm. Lưu timecode. Đối chiếu trang hãng hoặc tài liệu đúng mã, rồi xem listing của đúng sản phẩm trong giỏ hàng.
- Lưu `product-research.md` cạnh `series.json`. Ghi ngày kiểm tra, nguồn trực tiếp và cách dùng từng chi tiết trên hình. Ghi rõ điểm nào footage chứng minh, điểm nào hãng công bố và điểm nào còn cần xác minh. Khi thông số mâu thuẫn, giữ cả nguồn và chờ xác nhận trước khi đưa thông số đó lên video. [Mẫu hồ sơ EK398S](../../tiktok/tri-lowtech/edits/ban-phim-ek398s/product-research.md)
- Rà giỏ hàng và thời điểm kiểm tra nếu nêu giá hoặc bảo hành. Khi đăng clip quảng bá, bật khai báo nội dung thương mại và kiểm tra quyền dùng nhạc. [Khai báo nội dung trên TikTok](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/promoting-a-brand-product-or-service) · [Quyền dùng nhạc thương mại](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/commercial-use-of-music-on-tiktok)
- Với tập nhắm Search, ghép đúng model với một câu hỏi mua hàng có cảnh trả lời, như “EK398S có chừa chỗ rê chuột không?”. Duyệt mốc có hình chứng minh và xem đúng đoạn đó khi đọc retention. Với bài affiliate, soát loại khai báo và quyền nhạc theo `studio_checks` trong gói đăng. [Quy trình Creator Academy](../tiktok-video-production/references/creator-academy.md)

## Chọn câu chuyện và ráp hình

Trong `direct`, chỉ cân nhắc [cắt theo phách](../../engine/WORKFLOW.md#cắt-theo-phách-và-nối-tiếng-camera) với cảnh minh họa như lia qua góc bàn hoặc vỏ hộp đã xem. Giữ nguyên nhịp bấm, tiếng gõ và cảnh đối chiếu trước sau. Rà lại từng mốc thử khi có nhạc hoặc `field_audio` gần đó.

Ghi chú cảnh đã duyệt theo thao tác và mốc tiếng, đặt `audio_role: "proof"` cho cảnh thử âm. Dùng [auto_assets](../../engine/assets/library/README.md#ai-chọn-theo-cảnh) trong direct hoặc story card. Với bài gắn giỏ, so gợi ý CML VN với nguồn nhạc cục bộ, rà chính xác bản ghi và phạm vi thương mại. Trước khi bàn giao, kiểm tra MP4 để không có tiếng hiệu ứng đè lên tiếng thật.

Chọn chất liệu cho cả tập ngay từ brief. `field_note` hợp cảnh bao bì, vật liệu hoặc lắp ráp, `signal_tab` hợp cài đặt và đối chiếu tính năng. Khi cần thấy đồng thời bàn tay và một chi tiết nhỏ, rà vị trí trong raw rồi đặt ô cận bằng `detail_insert.panel`. Nghe tiếng miết hoặc tiếng trượt trên MP4 tại mốc chuyển hình. [Thông số và bản mẫu](../../engine/README.md#chọn-điểm-cắt-theo-thao-tác-trong-raw)

Khi dựng từ story card, để `studio` đọc câu hỏi và ghi chú đã duyệt, hoặc đặt `creative_direction.format` khi ngụ ý của tập dễ nhầm. Nhánh hình đánh dấu mối nối có thay đổi bước hoặc đối tượng. Nhánh chữ kiểm texture ở cỡ điện thoại, nhánh tiếng đối chiếu cue được chọn trong bản phối. Người duyệt xem đầu, giữa và cuối từng chuyển cảnh trên MP4, đặc biệt khi tay đang chạm sản phẩm. [Chuyển cảnh và hiệu ứng theo loại video](../../engine/README.md#chọn-điểm-cắt-theo-thao-tác-trong-raw)

1. Tìm một câu hỏi mua hàng cụ thể mà footage trả lời được, chẳng hạn món này có giúp thao tác hằng ngày tiện hơn không. Mở bằng kết quả thử, thao tác đáng xem hoặc câu hỏi đó trên hình thật.
2. Ráp theo trình tự vấn đề, thao tác thử, điểm được và điểm vướng khi có căn cứ, rồi chốt món đồ hợp với ai. Dùng cảnh cận đúng lúc nhắc đến chi tiết, giữ đủ thời gian để nhìn rõ kết quả và bỏ các đoạn lặp.
3. Nếu footage thiếu phép thử quyết định kết luận, giới hạn lời review ở phần đã thấy và đánh dấu cảnh cần quay bổ sung. Dùng lời dẫn về giỏ hàng khi brief có gắn sản phẩm.

## Dựng nhiều video cho một sản phẩm

- Dùng chung buổi raw và ghi chú cảnh. Lập từng video quanh một câu hỏi cụ thể của người xem, ví dụ ráp ra sao, để được món nào, chi tiết nào đáng soi, đặt ở đâu hoặc thao tác thật nghe thế nào.
- Mỗi video chốt hook, cảnh trả lời và câu chữ theo câu hỏi đó. Có thể dùng lại cảnh làm bằng chứng khi phù hợp. Đổi cỡ khung, nhịp và âm thanh theo cách xem đã chọn.
- Dựng mỗi video affiliate từ **30 giây**. Cho người xem thấy ngay chủ đề, giữ vài cảnh đủ lâu để thấy chi tiết và chốt bằng hình dùng thật hoặc kết quả. Khi lên shot list một buổi quay, lấy cả góc rộng, cận thao tác, cảnh dùng thật và vài cú chạm thu rõ tiếng để đủ chất liệu dựng nhiều hướng.
- Ghi năm hướng vào `series.json`, tách cut riêng từ đầu. Dùng cùng một mã sản phẩm để bản duyệt và các lần sửa vào đúng nhóm xuất. [Cách chạy series](../../engine/README.md#một-sản-phẩm-nhiều-video-từ-cùng-raw)
- Đặt `"affiliate": true` và `"research": "product-research.md"` trong manifest của series affiliate. Engine mặc định kiểm từng timeline đủ 30 giây. Dùng `min_duration` để yêu cầu thời lượng dài hơn. Với bài affiliate dựng riêng, thêm `"min_duration": 30` trong cut.

## Viết và dựng voice-over

- Viết sau khi chọn được hình. Mỗi đoạn ghi timecode, lời đọc và cảnh minh họa để dễ thu hoặc thay câu. Đọc thử theo nhịp hình, rút gọn câu nếu phải nói gấp.
- Viết như đang kể cho một người bạn, dùng từ cụ thể và giữ cách xưng hô anh chọn. Chỉ kể ở ngôi thứ nhất về trải nghiệm thực tế anh đã xác nhận. Dùng âm thanh gốc ở những đoạn bấm, cắm hoặc thao tác mà tiếng thật giúp người xem hiểu sản phẩm.
- Trộn giọng theo nguồn thu hoặc giọng đọc anh chọn. Soát tên model và thông số trên phụ đề, sau đó nghe lại bằng loa điện thoại hoặc kiểm tra trên bản xem dọc.

Xuất MP4 theo [ngày nguồn và tên tập](../../tiktok/AGENTS.md). Gửi kèm mốc nào anh cần xem lại, nhất là câu kết luận, phát âm tên sản phẩm hoặc lời dẫn giỏ hàng.

Khi render bằng [engine dựng](../../engine/README.md), chọn preset `tri-lowtech`. Với tập có lời dẫn, có thể tạo bản đọc thử offline bằng Piper khi cần. Canh nhạc và SFX theo thao tác thật, hạ `source_db` ở đoạn có lời đè lên tiếng gốc và nâng lại ở cảnh cần nghe tiếng bấm hoặc lắp ráp.
