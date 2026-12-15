---
name: tri-lowtech-editing
description: Dựng review công nghệ TikTok Affiliate cho Tri Lowtech. Dùng khi bóc câu hỏi người mua, tra đúng mã, lên shot list, chọn mở A/B, dựng thao tác, so tiếng thật, canh lời và kiểm tra bản xuất.
---

# Dựng review sản phẩm cho tri-lowtech

Dùng [hậu kỳ](../../engine/HAU-KY.md) sau khi chọn hook bằng `studio --mode full --finish`. Khi so hai góc, giữ cùng mức âm lượng phát, nghe lặp từng đoạn chứng minh và xem `product_test.gain_spread_db`. Nếu đỉnh tiếng gõ cản tăng âm toàn tập, ưu tiên tiếng thật. Rà riêng `test_background` trước khi đề nghị đăng.

Đọc [hồ sơ kênh](../../tiktok/tri-lowtech/CHANNEL.md) và rà footage của đợt quay đang làm. Giữ tên tệp và timecode nguồn cho các cảnh được chọn. Lấy thông tin sản phẩm từ footage, thông tin anh cung cấp hoặc tài liệu của đúng mẫu đang review.

Áp dụng [skill sản xuất chung](../tiktok-video-production/SKILL.md). Khi lên shot list, ưu tiên cảnh dùng thật ở góc 3/4, top-down nếu có thao tác ráp và một cảnh cận thấy cơ chế hoặc bề mặt. Khi dựng, chừa hình cho bàn tay và chỉ thêm nhãn để người xem nhận ra bộ phận cụ thể.

## Cách dựng mặc định cho tập mới

Áp dụng [chọn cách mở và mốc trả lời](../../engine/TRI-LOWTECH.md#dựng-để-người-xem-thấy-kết-quả) cho cả tập lẻ và series. Trước khi lập kế hoạch, đọc manifest các đợt cùng nguồn và điền `previous_timelines` bằng bản đã chốt, bỏ qua bản thử và phiên bản cũ của tập đang sửa. Mỗi góc ghi một câu hỏi, một chi tiết mới, một điều kiện dùng thật. Nếu chỉ thay nhạc, chữ hoặc crop thì giữ làm phương án A/B trong cùng tập.

1. Viết một câu người mua sẽ hỏi và một câu trả lời có giới hạn cụ thể. Ví dụ “Dùng cụm số rồi chuyển qua chuột có vướng không?” chỉ kết luận theo cách bố trí đã quay. Khi câu hỏi liên quan tới pin, độ trễ hoặc độ ồn, cần phép đo tương ứng để nêu con số.
2. Xem lại hình và nghe cả hai đầu nguồn. Đánh dấu khoảng từ lúc thấy **động tác đến kết quả** bằng giây camera. Ghi `reviewed: true` sau khi kiểm tra. Dùng [product_test](../../engine/TRI-LOWTECH.md) cho khoảng phải giữ nguyên ở cả hai mở. Với bài thử nhanh, thử đặt `answer_by` ở giây 3. Lùi mốc khi thao tác cần thêm ngữ cảnh.
3. Ghi `product_test.payoff` đúng tên check cho thấy trọn kết quả, kể cả khi thao tác đầu đã ở giây 0. Chỉ thêm `payoff_by` khi có chủ đích về thời điểm trả lời xong. Làm hai đoạn mở có chung phần thử. Một mở bằng kết quả, một mở bằng vướng mắc. Viết hai phương án `copy` bám dấu hiệu trong cảnh. Tắt tiếng để kiểm tra người xem có nhận ra món đồ và câu hỏi. Bật lại để kiểm tra tiếng đầu tiên họ nghe có đúng thứ đang thử. Nếu một mở dùng mất đoạn chứng minh duy nhất, đưa đoạn đó về thân chung.
4. Trong đoạn thử, chừa chỗ cho ngón tay, cổng, đầu cáp và đèn báo. So vùng che trên từng màn hình, kể cả laptop ở mép. Chỉ dùng cận khi hình giúp người xem tự kiểm chứng. Với lời đọc, ngắt trước điểm chạm và vào lại khi tiếng ngân đã dứt.
5. Ghi điều kiện dùng thực tế và một điểm giới hạn nếu có căn cứ. Chốt bằng gợi ý người xem tự thử được, chẳng hạn “Đo khoảng từ mép phím tới chuột trên bàn bạn”. Khi cần dẫn giỏ, ghi đúng mẫu.

### Chọn phép thử theo món đồ

| Câu hỏi | Hình và tiếng cần giữ | Mốc dừng để rà |
| --- | --- | --- |
| Phím, chuột, nút bấm nghe thế nào? | Giữ đoạn gõ liền hoặc từ lúc chạm đến hết tiếng bật. Bật `sound` và dùng `match_gain` khi đối chiếu nhiều đoạn. | Nghe lặp A rồi B cùng mức loa. Ghi rõ khi vị trí mic, lực gõ hoặc mặt bàn khác nhau. |
| Khớp lắp có giữ được không? | Thấy mối ghép trước khi ráp, tay ấn, buông tay và kết quả. | Dừng ngay sau khi tay rời. Nếu chi tiết bị khuất, tìm góc khác. |
| Cắm vào có hoạt động không? | Giữ cả đầu cắm, thao tác và dấu hiệu máy nhận. | Kiểm tra quan hệ giữa cổng được chỉ, máy được thử và kết quả trên màn hình. |
| Đặt lên bàn còn đủ chỗ không? | So cùng mặt bàn, cùng chủ thể, cùng động tác. Chèn số đo khi có nguồn. | Đối chiếu hai mép sản phẩm và hành trình của tay. Tránh diễn giải kích thước bằng hai mức zoom khác nhau. |
| Ánh đèn, bề mặt hoặc chất liệu ra sao? | Một góc rộng định vị, một góc cận thấy chi tiết, một cảnh dùng thật. | Rà phơi sáng, cân trắng và vùng phản chiếu. Tránh dùng LUT làm đổi màu vật mẫu. |

## Nghiên cứu sản phẩm trước khi viết

- Xác nhận mẫu và biến thể từ chữ trên hộp, tem hoặc thân sản phẩm. Lưu timecode. Đối chiếu trang hãng hoặc tài liệu đúng mã, rồi xem listing của đúng sản phẩm trong giỏ hàng.
- Lưu `product-research.md` cạnh `series.json`. Ghi ngày kiểm tra, nguồn trực tiếp và cách dùng từng chi tiết trên hình. Ghi rõ điểm nào footage chứng minh, điểm nào hãng công bố và điểm nào còn cần xác minh. Khi thông số mâu thuẫn, giữ cả nguồn và chờ xác nhận trước khi đưa thông số đó lên video. [Mẫu hồ sơ EK398S](../../tiktok/tri-lowtech/edits/ban-phim-ek398s/product-research.md)
- Chuyển mã dễ nhầm và chi tiết chưa kiểm chứng sang `hold_terms` của deck hoặc brief. Đưa ít nhất một câu quan sát được vào nhóm `copy` để thay thế câu bị loại. Xem lý do trong `copy_review` và `post_copy`. Đọc riêng lời thu, ảnh bìa và chữ nằm sẵn trong hình.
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
- Ghi các hướng có đủ bằng chứng theo brief vào `series.json`, tách cut riêng từ đầu. Dùng cùng một mã sản phẩm để bản duyệt và các lần sửa vào đúng nhóm xuất. [Cách chạy series](../../engine/README.md#một-sản-phẩm-nhiều-video-từ-cùng-raw)
- Đặt `"affiliate": true` và `"research": "product-research.md"` trong manifest của series affiliate. Engine mặc định kiểm từng timeline đủ 30 giây. Dùng `min_duration` để yêu cầu thời lượng dài hơn. Với bài affiliate dựng riêng, thêm `"min_duration": 30` trong cut.

## Viết và dựng voice-over

- Chỉ thêm lời khi anh yêu cầu. Nếu chưa chốt giọng, gửi ngay [bàn nghe 30 giọng nam](../../tiktok/tri-lowtech/edits/voice-lab/index.html) kèm 2–3 mã hợp với cảnh và chờ anh chọn trước khi tạo tiếng. Trong lúc đó có thể soạn lời và rà timeline. Dùng đường dẫn tuyệt đối khi gửi trong chat.
- Khi anh đã chỉ định mã hoặc giao quyền chọn, dùng `narrate --code` với mã đã chọn và ghi rõ giọng khi bàn giao. Ví dụ A01 và B13 đều tên Adam nhưng khác bộ đọc. Không suy ra lựa chọn từ sao, ghi chú hay lần nghe trước. Chỉ cố định giọng khi anh yêu cầu. Đối chiếu [danh mục và quyền sử dụng](../../engine/GIONG-NAM-VI.md) trước khi đăng.
- Đọc [cách viết theo phép thử và nguồn tham khảo](../../engine/VOICEOVER.md). Trước khi viết, rà ghi chú của tập cùng loại và mốc retention có lời nếu đã có dữ liệu. Chọn một thay đổi để thử. Không lấy câu cửa miệng, lời chứng thực hay giọng của kênh khác.
- Viết hai độ dài cho mỗi câu. Dùng `narrate` để rà với direction gốc và giữ trống các cảnh cần nghe. Tách chữ hiển thị khỏi cách phát âm mã bằng `pronounce`. So chữ S cuối mã, số thập phân và đơn vị bằng tai trước khi chốt. Chọn bản đọc vừa cảnh và kiểm cả từ cuối trước khi nhạc vào.

- Viết sau khi chọn được hình. Mỗi đoạn ghi timecode, lời đọc và cảnh minh họa để dễ thu hoặc thay câu. Đọc thử theo nhịp hình, rút gọn câu nếu phải nói gấp.
- Viết như đang kể cho một người bạn, dùng từ cụ thể và giữ cách xưng hô anh chọn. Chỉ kể ở ngôi thứ nhất về trải nghiệm thực tế anh đã xác nhận. Dùng âm thanh gốc ở những đoạn bấm, cắm hoặc thao tác mà tiếng thật giúp người xem hiểu sản phẩm.
- Trộn giọng theo nguồn thu hoặc giọng đọc anh chọn. Soát tên model và thông số trên phụ đề, sau đó nghe lại bằng loa điện thoại hoặc kiểm tra trên bản xem dọc.

## Duyệt trước khi giao

- Chạy `sh engine/edit.sh story-review <series.json> --report <ra-cach-ke-v01.md>` sau khi chốt timeline, kể cả series tạo bằng script riêng. Có thể đặt các timeline đã chọn của đợt trước lên đầu lệnh để đối chiếu. Xem các đoạn trùng, ưu tiên tình huống khác hoặc góc chứng minh chưa dùng khi có gợi ý mở B. Kiểm tra bằng mắt cả các file chuyển mã và đoạn dừng hình. Đừng thay bằng chứng cần thiết chỉ để giảm số giây trùng.
- Khi có số liệu thật, đọc `experiment` trong báo cáo `post-insights`, đối chiếu vị trí giảm với mốc trả lời và thử một thay đổi ở bản mới. Không coi thời gian xem trung bình là mốc rời phim, không tự chỉnh bài hoặc lịch đã chốt.
- Mở [bàn duyệt mẫu EK398S](../../tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc/desk-v02.html). Với tập đang dựng, bấm từng tên trong **Phát lặp phép thử**, chuyển A/B, tắt lặp rồi chạy cả tập. So đầu, giữa và cuối mỗi khoảng với raw. Nếu lệch, sửa ở brief hoặc story card và tăng phiên bản.
- Rà tiếng lọt từ loa, TV và video đang phát trên máy. Đánh dấu `background` sau khi nghe trọn phần tiếng dùng trong cảnh. Khi chưa chắc, ghi điều nghe được để `rights` giữ cảnh báo. Chọn khoảng khác, đổi góc khai thác hoặc ghi lại phép thử nếu cần. Không thay bằng tiếng gõ giả.
- Giao riêng trạng thái bản dựng và trạng thái duyệt đăng. Ghi ngày quay, mã sản phẩm, tên MP4, mốc trả lời câu hỏi và chi tiết còn chờ kiểm tra. Với bản mới, chạy `screen` và `rights --strict` trên đúng phiên bản. Sau khi có số liệu thật, xem người xem rời trước hay sau phép thử để chọn một thay đổi cho tập kế.

Xuất MP4 theo [ngày nguồn và tên tập](../../tiktok/AGENTS.md). Gửi kèm mốc nào anh cần xem lại, nhất là câu kết luận, phát âm tên sản phẩm hoặc lời dẫn giỏ hàng.

Khi render bằng [engine dựng](../../engine/README.md), chọn preset `tri-lowtech`. Với tập có lời dẫn, có thể tạo bản đọc thử offline bằng Piper khi cần. Canh nhạc và SFX theo thao tác thật, hạ `source_db` ở đoạn có lời đè lên tiếng gốc và nâng lại ở cảnh cần nghe tiếng bấm hoặc lắp ráp.
