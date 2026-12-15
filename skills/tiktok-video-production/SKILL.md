---
name: tiktok-video-production
description: Lên brief TikTok, quay và dựng footage thật cho tri-lowtech, U40 và Vợ Chồng Con Hậu. Dùng khi chọn chủ đề từ Search, chuẩn bị quay, dựng video dọc, duyệt gói đăng hoặc dùng analytics để cải tiến tập kế tiếp.
---

# Sản xuất video TikTok

Khi chốt hình, nhạc, tiếng hiện trường và lời đọc, chạy [hậu kỳ theo kênh](../../engine/HAU-KY.md). Dùng `direct --finish --preview --desk` kèm đường dẫn HTML cho tập mới hoặc `finish` trên timeline đã chốt. Rà mục cần nghe, xem cùng khung trước và sau, đọc lại báo cáo MP4 đủ độ phân giải khi bàn giao. Giữ các lưu ý về nguồn âm thanh trong ghi chú đăng.

Với yêu cầu voice-over AI nam tiếng Việt chưa chỉ định giọng hoặc giao quyền chọn, gửi [bàn nghe 30 giọng](../../tiktok/tri-lowtech/edits/voice-lab/index.html) để anh chọn mã trước khi tạo tiếng. Khi đã có mã, áp dụng [quy trình voice-over](../../engine/VOICEOVER.md).

Đọc skill của kênh và [quy tắc xuất](../../tiktok/AGENTS.md). Nếu anh chưa quay, giao shot list ngắn theo hành động cần thấy. Nếu đã có footage, rà cả cảnh mở, cảnh chứng minh và cảnh kết trước khi quyết định có cần quay thêm. Xem [góc máy, ánh sáng và cân màu](references/camera-and-color.md) khi chuẩn bị quay hoặc xử lý vấn đề về hình. Khi lên chủ đề, chuẩn bị đăng hoặc đọc số liệu, dùng [quy trình rút từ Creator Academy](references/creator-academy.md).

## Chọn cảnh và nhịp dựng

- Với cảnh cầm tay hoặc thoại ngoài trời, bật [chống rung và lọc gió tự động](../../engine/WORKFLOW.md#chống-rung-và-lọc-gió) trong brief khi phù hợp. Rà mép chủ thể, hướng lia và chất giọng sau khi lọc. Giữ nguyên cảnh thử chống rung, thử mic hoặc tiếng sản phẩm bằng cách tắt xử lý ở cảnh và đoạn tiếng liên quan.

- Với `direct`, mỗi khi có cảnh minh họa dài hơn mức cần dùng, xem và nghe hết vùng ứng viên rồi cân nhắc [chọn đoạn ít rung, bám phách và nối tiếng](../../engine/WORKFLOW.md#cắt-theo-phách-và-nối-tiếng-camera). Ghi `reviewed` và `evidence` theo từng nguồn, khóa khoảnh khắc quan trọng bằng `keep`. Chọn `smart_trim.duration` khi nhịp kể dẫn hình, `smart_trim.beats` cho chuỗi minh họa có nhạc đều. Giữ mốc nguồn cho lời, thao tác, thử âm, màn hình và hiệu ứng bám hành động.
- Khi tiếng đi qua điểm cắt, dùng `field_audio` từ đoạn đã nghe, đặt phụ đề theo giây raw. Rà thanh phách, thanh tiếng và `field_checks` trên bản xuất. Với nhạc ghép trong TikTok, đặt `auto_assets.music` là `cml`, nhập `rhythm.bpm` khi cắt theo phách và nghe riêng mic để phát hiện nhạc nền lọt vào.

- Chốt một điều người xem cần hiểu sau tập. Vào bằng hình thấy ngay món đồ, kết quả hoặc khoảnh khắc đặt ra câu hỏi. Giữ một cảnh đủ lâu để người xem thấy đúng cơ chế, chi tiết hoặc phản ứng quan trọng. Dùng cảnh khác để bổ sung thông tin, che một đoạn bỏ hoặc khớp theo động tác.
- Khi tập nhắm Search, ghi một truy vấn tiếng Việt và chỉ rõ cảnh trả lời. Khi cần tham khảo format, tra trend đúng thị trường và lấy cách mở mà raw hỗ trợ. Với tập cần thử hook, dựng hai đoạn mở dẫn đến cùng phần thân và so cả khi bật lẫn tắt tiếng. Xem [hook và trend TikTok](references/hooks-and-trends.md) để chọn cấu trúc và ghi nguồn.
- Đánh dấu tên file và `in`/`out` ngay khi chọn cảnh. Khi góc rộng thiếu chủ thể, ưu tiên góc cận thật hoặc crop vừa đủ từ nguồn nét. Rà điểm cắt ở hai đầu để tay, hướng chuyển động và vị trí đồ vật nối được với nhau.
- Để cắt theo hành động, ghi mốc giây raw cho khoảnh khắc tay rời, chạm hoặc thả vật. Dùng `frame_edit.phase` để dành số frame dẫn vào hoặc giữ lại sau thao tác. Chỉ cắt cận khi trả lời được “người xem cần nhìn đâu lúc này?”. Xem cả khung liền trước, khung đầu cận và khung trở ra, rồi nghe tiếng chạm tại cùng mốc. [Cắt theo thao tác trong raw](../../engine/README.md#chọn-điểm-cắt-theo-thao-tác-trong-raw)
- Dùng chữ ngắn cho thông tin không đọc ra được từ hình. Chừa giao diện TikTok, tay thao tác, nút bấm và chủ thể. Rà đường dẫn của nhãn ở giữa và hai đầu cue, nhất là khi vật di chuyển. Cảnh đẹp hoặc thao tác tự giải thích có thể để hình nói.
- Khi làm ảnh bìa, chọn một khung gốc đủ nét cho thấy chủ thể hoặc kết quả. Dùng chữ ngắn chỉ đúng nội dung bài và kiểm tra thumbnail trong lưới hồ sơ hoặc preview của Studio. [Bài ảnh bìa của Creator Academy](https://www.tiktok.com/creator-academy/en/article/video-covers-thumbnails)

## Dựng song song với subagent

- Tập mới bắt đầu từ `intake <kênh> <buổi-quay> <tập> --brief <một-câu>`. Lấy bảng hình mẫu và các mốc nguồn làm tài liệu chung. Soi kỹ trong clip gốc ở vùng có hành động quan trọng trước khi chọn điểm cắt. Xem [cách đi từ raw đến bản dựng](../../engine/README.md#từ-raw-tới-bản-dựng-xem-trước).
- Với raw dài hoặc nhiều thao tác sát nhau, dùng `scout <intake.json> --source <clip>` để tìm cửa sổ theo chuyển động và tiếng, rồi thêm `--range START END` khi cần soi dày một đoạn. Gửi cửa sổ và lý do chọn cho nhánh hình và tiếng. Luôn so với brief và xem lại động tác trong clip để chọn điểm cắt. [Cách dùng scout](../../engine/README.md#tìm-thao-tác-trong-clip-raw-dài)
- Ghi hành động đã thấy và mốc clip vào `scene-notes.json`. Khi brief nêu một mục đích như dùng thật hoặc thao tác trên màn hình, rút thành cụm cụ thể để tìm bằng `find <intake> <notes> <cụm>`, rồi chọn đoạn có hình chứng minh. [Tìm lại cảnh theo ý dựng](../../engine/README.md#tìm-lại-cảnh-theo-ý-dựng)
- Với bản dựng mới hoặc sửa lớn, giao song song các phần độc lập. Gửi cùng brief, skill kênh và thư mục raw. Nhánh hình trả tên clip, timecode, crop và đề xuất màu. Nhánh âm thanh trả track, quyền dùng và danh sách điểm cần tiếng động. Nhánh chữ có thể chuẩn bị hook, caption và graphic khi tập cần chữ.
- Agent chính giữ brief hoặc `cut-vNN.json` và timeline. Mỗi cảnh có ID ổn định để các nhánh gửi chữ và tiếng động theo cảnh. Với bản dựng mới có nhiều đoạn ứng viên, dùng `direct <brief.json> <timeline-vNN.json>` để xếp hạng footage, giữ câu chuyện theo bằng chứng, bố trí chữ và phối tiếng. Ghi vùng phải giữ rõ và vai trò âm thanh theo cảnh. Đọc `direction-vNN.json` để kiểm tra lựa chọn trước khi xuất. [Cách lập brief và gọi engine](../../engine/README.md#dựng-từ-brief-với-năm-phần-phối-hợp)
- Với cut chọn tay hoặc sửa một phiên bản đã dựng, dùng `assemble` để ghép cue và `plan` để lấy bảng mốc. Cảnh được dời mang theo cue đã gắn. Rà lại cue trên toàn tập nếu thay nhịp.
- Rà hình và tiếng song song trên cùng bản preview. Góp ý theo phiên bản, timecode, lỗi và cách sửa. Khi chỉ sửa màu, âm thanh hoặc chữ ở một đoạn, lấy bản gần nhất làm gốc và dùng `render <timeline> --range START END` để duyệt đoạn đó. Khi đổi điểm cắt, rà lại tiếng động và chữ từ chỗ thay đổi. Xuất Full HD khi bản dựng đã đạt.

## Dựng một tập từ ghi chú đã xem

1. Chốt câu hỏi, điều người xem nhận được và cảnh chứng minh trước khi chọn mở đầu. Ghi mỗi đoạn một lần trong `scene-notes.json`. Dùng `source`, `in`, `out`, `description`, `tags` và dấu hiệu cụ thể trong `evidence`. Đánh dấu `reviewed: false` nếu mới dò bằng máy. Rà trên clip thật trước khi đổi thành `true`. Ghi chú cũ thiếu cờ vẫn được dùng.
2. Dùng [brief mẫu](../../engine/demo-notes.json) cho tập lẻ có nhiều ứng viên. Đặt `notes`, `min_duration` và `target_duration` theo brief. Mỗi beat có ID ổn định, mục đích và `queries` gọi đúng hành động. Dùng `candidates` khi cần khóa take. Khi thiếu cảnh, dò lại raw trước khi đề xuất quay bù. Giữ vùng làm mờ đúng với clip, crop và mốc đã chọn.
3. Với tri-lowtech, giữ `audio_role: "proof"` cho phép thử âm thanh. Với U40, dùng `role: "screen"` và so nút ở cả hai mép. Với vlog, ưu tiên `role: "dialogue"` và `role: "ambience"`. Kiểm tra lời thực tế trước khi chốt phụ đề.
4. Chạy `sh engine/edit.sh direct <brief> <timeline-vNN.json> --preview --desk <desk-vNN.html>`. Đọc `sequence`, take đầu ở `ranked_candidates` và `selection.local_rank`. Đối chiếu mốc raw của cảnh mở, bằng chứng và kết. Chỉ bật `allow_reuse` khi việc nhắc lại giúp người xem hiểu một chi tiết cụ thể.
5. Dùng [bàn duyệt](../../engine/README.md#duyệt-và-nhận-góp-ý-trên-mp4) để rà toàn tập và ghi nhận xét. Khi nhận JSON góp ý, chạy `screen` kèm `--notes` và `--report` trên đúng file đã xem. Đọc `editor_comment` theo mốc raw. Chuyển thay đổi cần giữ sang brief hoặc cut ở phiên bản tiếp theo. Kiểm lại đoạn sửa và toàn tập trước khi giao.

## Duyệt bài cho cả series

Ghi từng tập mang lại điều gì mới khi xem liền với tập trước. Với series TikTok, chạy `sh engine/edit.sh story-review <series.json>` trên bản đã lưu để kiểm tra 3 giây đầu, câu mở và các đoạn dùng chung. Với Tri Lowtech, [đánh dấu kết quả của phép thử](../../engine/TRI-LOWTECH.md#dựng-để-người-xem-thấy-kết-quả) và so các phương án mở theo đúng ngữ cảnh. Chỉ dùng các mốc của báo cáo để chọn đoạn cần xem lại. [TikTok Shop Việt Nam về nội dung lặp lại](https://seller-vn.tiktok.com/university/essay?knowledge_id=804038757336849&lang=vi-VN)

Trước khi chốt chữ trên hình và mô tả bài đăng, so câu mở, bằng chứng và câu kết với giọng của kênh. [Cách viết lời theo cảnh](references/copy-desk.md)

Khi nhận một buổi raw và câu hỏi mua hàng, dùng `studio <intake.json> "<câu hỏi>"` qua `sh engine/edit.sh`. Agent soi bảng đề xuất, xác minh chi tiết trong raw và ghi nguồn cho từng lời trên hình. So hai hook trên điện thoại cả khi có và tắt tiếng. Với series, xem những góc còn thiếu cảnh và đề xuất đúng thao tác cần quay bù. Nhánh duyệt độc lập xem MP4 cuối, ghi đúng câu chữ và timecode nếu caption chìm trên nền. Kiểm lại bản xuất sau sửa trước khi bàn giao. [Workflow studio](../../engine/README.md#dựng-cả-tập-từ-câu-hỏi-và-so-hai-đoạn-mở)

## Chọn cách xử lý theo cảnh

- Dùng `sh engine/edit.sh review <intake> <cut>` để chia sẻ cùng mốc và số đo. Ghi `role` cho cảnh khi cần chỉ rõ nhiệm vụ trong bản chọn. Nhánh hình xem đầu, giữa và cuối để quyết định crop, contain hay đổi góc. Nhánh màu ghép sáng và cân trắng giữa các cảnh trước khi cân nhắc LUT. Nếu có bản xem, thêm `--export <mp4>` để lấy mẫu vùng sáng rồi đối chiếu chi tiết thật trong khung.
- Nhánh tiếng nghe quanh hành động đã thấy. Ưu tiên nút bấm hoặc tiếng gỗ ở tri-lowtech, lời giải thích ở U40, phản ứng và không gian ở vlog. Hạ nhạc tại chỗ tiếng thật cần nổi lên. Đề xuất Foley hoặc hiệu ứng khi chỉ ra được mốc và lý do, chẳng hạn lọc bỏ tiếng nền lấn lời, thêm một dấu chỉ chỗ cần nhìn, hoặc nhấn đúng điểm chuyển không gian.
- Khi hai cảnh nối qua cùng một thao tác, thử cho tiếng cảnh tới vào sớm bằng `lead`. So cả mép vào, điểm chạm và đuôi tiếng để đặt fade hoặc hạ tiếng camera ở chỗ trùng. Với nhãn, viết tên thành phần thấy được hoặc công dụng được chứng minh. Dùng `subline` khi cần một dòng phụ. [Cách nối cảnh bằng tiếng](../../engine/README.md#nối-cảnh-bằng-tiếng-gốc)
- Chốt lựa chọn bằng ID cảnh, timecode và bằng chứng nhìn hoặc nghe được. Vùng crop, mức tiếng và IRE giúp khoanh chỗ cần duyệt. Agent xác nhận chủ thể, ý tứ và nhịp bằng chính footage hoặc bản xem.

## Ảnh và hiệu ứng với ImageGen

- Dùng skill `imagegen` khi cần minh họa ý khó quay, làm ảnh bìa hoặc tạo texture và sprite có hình dạng riêng. Với tri-lowtech, lấy khung quay thật làm gốc cho bìa và phần demo sản phẩm. Với U40, dùng hình minh họa cho khái niệm và giữ giao diện thật cho các bước hướng dẫn. Với vlog, dùng texture, sticker hoặc hình chuyển chương hợp điểm đến.
- Chốt công dụng, vị trí và ID cảnh trước khi tạo. Yêu cầu nền trong suốt cho sprite phủ lên footage. Giữ chữ thành lớp riêng để gõ đúng dấu tiếng Việt và tiện sửa. Lưu asset được chọn theo tập, đặt tên có phiên bản, ví dụ `graphics-v11/wood-dust-v01.png`.
- Với lớp tĩnh, đặt PNG trên canvas dọc trong suốt rồi gắn theo `shot` trong `graphics` của `cut-vNN.json`. Dùng Remotion hoặc FFmpeg để làm chuyển động có kiểm soát. Duyệt ở cỡ điện thoại để rà viền trong suốt, chuyển động và độ che lên chủ thể.
- Chọn `style` và `motion` theo từng cue. `editorial` hợp hook hoặc câu kết, `marker` nhấn một cụm cần đọc, `paper` dùng cho ghi chú có chất liệu. Chọn chuyển động phù hợp với điểm vào của chữ và chừa khung cho thao tác. Rà dấu tiếng Việt, vị trí các cue và vùng giao diện TikTok trên bản xem. [Cài caption trong engine](../../engine/README.md#caption-theo-từng-cảnh)
- Với cảnh chứng minh một chi tiết, đánh dấu vùng cần nhìn trong raw bằng `focus_box` và đặt nhãn theo `evidence_time` của thao tác. Bật `caption_readability` cho cảnh có nền thay đổi. Xem lại đúng mốc trên MP4 ở cỡ điện thoại để kiểm tra cả chữ lẫn chi tiết bên dưới. [Thiết lập và ví dụ](../../engine/README.md#duyệt-kịch-bản-và-caption-bài-đăng)
- Dùng `pointer` khi nhãn gọi tên một chi tiết cụ thể. Chốt crop rồi đặt các điểm bám trên khung xuất. Rà đầu nét ở đầu, giữa và cuối cue. Với tay hoặc giao diện đang chuyển động, thêm điểm bám và dùng `via` nếu cần đường né. Khi chi tiết di chuyển, lấy điểm đầu trên khung đã crop lúc nhãn bắt đầu và dùng `pointer.track` trong brief. Rà lại đường chỉ trên bản render lúc vật di chuyển nhanh hoặc xuất hiện trở lại sau tay che. Nếu nhiều phím hay chi tiết trông giống nhau, chọn một cạnh có dấu hiệu riêng. Với tiêu đề và phụ đề thoại, ưu tiên bố cục chữ đơn giản. [Gắn nhãn vào chi tiết](../../engine/README.md#gắn-nhãn-vào-chi-tiết-trong-khung)

## Hình, tiếng và bàn giao

- Với bản mới, để `auto_assets` chọn từ các cảnh đã duyệt. Ghi hành động thật, `focus_box`, mốc `frame_edit` hoặc `evidence_time` nếu có. Gán `music_style` ở beat khi ý đồ rõ hơn gợi ý từ ghi chú. Rà `auto_assets.beds`, `auto_assets.scenes` và `sound.effects` trong direction. Với affiliate đối chiếu `auto_assets.cml` và phạm vi quyền khi đăng. Chọn `{"auto_assets":{"music":"cml"}}` nếu thêm nhạc TikTok trong ứng dụng. [Các chế độ tự chọn](../../engine/assets/library/README.md#ai-chọn-theo-cảnh)

- Soát cân trắng và độ sáng trước khi tạo look. Ghép màu giữa những cảnh đứng cạnh nhau trong timeline. Kiểm tra lại ở cỡ điện thoại với chữ và ảnh gốc đặt cạnh bản chỉnh.
- Chọn nhạc theo năng lượng của tập trong [kho nghe thử và chép JSON](../../engine/assets/library/index.html). Đặt tiếng thao tác đúng thời điểm chạm và hạ nhạc ở đó nếu cần. Với vlog, dành chỗ cho thoại và không khí thật. Nếu tập bỏ voice-over, để chữ, hình và tiếng hiện trường dẫn mạch.
- Dùng [engine FFmpeg](../../engine/README.md) cho dựng từ camera và render. Khi cần motion graphics hoặc caption động theo từ trong một composition Remotion, dùng **Remotion Best Practices** và **Remotion Captions**. [Bộ skill Remotion chính thức](https://skills.sh/remotion-dev/skills)
- Engine kiểm tra thông số và giải mã trọn file trước khi đưa vào `exports/`. Dùng `sh engine/edit.sh qc <file.mp4>` khi cần kiểm lại MP4 có sẵn. Xem toàn bản duyệt với tiếng, rồi xem lại đoạn mở lúc tắt tiếng. Rà chủ thể, màu, chữ, phụ đề thoại, sync và vùng chồng giao diện. Bàn giao link phiên bản đúng ngày quay, tên tập và mốc cần duyệt.
- Rà nguồn audio trên timeline đã chốt bằng `sh engine/edit.sh rights <timeline> --strict`. Đối chiếu cả các bản trộn sẵn trong SFX và tiếng vọng từ TV hoặc loa. Với affiliate, ưu tiên CML đúng vùng và loại bài khi đăng hoặc giữ chứng từ cho nhạc đã có quyền thương mại. Sáu bản tải TikTok Studio cũ chỉ để tra cứu. Dùng `--clean-to` để tạo phiên bản bỏ riêng lớp nhạc nền khi cần. [Quy trình và giới hạn kiểm tra](../../engine/assets/library/README.md)
- Khi gói bài đăng, rà `studio_checks` và các cài đặt tương ứng trên Studio. Khi có dữ liệu sau đăng, dùng `post-insights` với timeline đã lên sóng để tìm cảnh tương ứng với mốc retention. Chọn một điều cần thử cho tập sau. [Gói đăng](../../engine/README.md#chuẩn-bị-cả-đợt-đăng-tiktok-studio) · [Đọc số liệu sau đăng](../../engine/README.md#đọc-số-liệu-sau-đăng)

Nguồn tham khảo cho dựng ngắn và vùng an toàn. [TikTok Shop – Edit & Post](https://seller-uk.tiktok.com/university/essay?knowledge_id=976463663089430) · [TikTok Creative Codes](https://ads.tiktok.com/business/en/creative-codes)
