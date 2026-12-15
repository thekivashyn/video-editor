# Engine dựng video

**[So trước và sau trên ba kênh](../local/post-production/edits/2026-12-14/compare-v01.html)** · [Hậu kỳ theo kênh và kiểm tra MP4](HAU-KY.md)

Dùng `direct --finish` cho brief mới, `studio --mode full --finish` cho series đã chốt hook hoặc `finish` cho timeline có sẵn. Giữ bản trước để so cùng thời điểm.

**[Nghe 30 giọng nam](../tiktok/tri-lowtech/edits/voice-lab/index.html)** · [Danh mục và nguồn](GIONG-NAM-VI.md) · [Viết lời, thử giọng và ghép theo cảnh](VOICEOVER.md)

Engine chạy trên Mac, cắt footage theo timecode và xuất MP4 H.264/AAC 30 fps. Timeline JSON giữ lại điểm cắt để sửa phiên bản tiếp theo. Footage gốc nằm trong `raw/`.

**[Dựng nhiều thể loại và tỷ lệ](WORKFLOW.md)** · [Xem cùng một cảnh dọc, ngang và vuông](../local/vochongconhau/edits/o-tran-da-khung/desk-v01.html)

Chạy `sh engine/edit.sh profiles` để chọn cấu hình nội dung và khung xuất. [Hướng dẫn dựng theo câu SRT](WORKFLOW.md#cắt-theo-câu-thoại) dùng cho phỏng vấn và podcast. Các ví dụ TikTok bên dưới dùng khung 9:16. Với YouTube, xem [quy trình Vợ Chồng Có Nhau](../youtube/vochongconhau/AGENTS.md).

## Tri Lowtech

[Giữ trọn phép thử, so tiếng thật và rà đúng mã](TRI-LOWTECH.md) · [Bàn duyệt EK398S với hai đoạn nghe lặp](../tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc/desk-v02.html)

Đặt `product_test` trong brief hoặc từng góc của story card để `direct` và `studio` chọn cảnh có đủ bằng chứng. Ghi mã gần giống hoặc thông số đang chờ kiểm tra trong `hold_terms` trước khi chọn lời.

Với đợt mới, [chọn cách mở và cảnh trả lời](TRI-LOWTECH.md#dựng-để-người-xem-thấy-kết-quả) bằng `previous_timelines` và `product_test.payoff`. Chạy `sh engine/edit.sh story-review <series.json> [<timeline-vNN.json> ...] --report <ra-cach-ke-v01.md>` để tìm những giây đầu đã dùng, phương án mở B và đoạn trùng dài nhất. Có thể đưa nhiều manifest theo thứ tự muốn so và chọn báo cáo JSON. Lệnh chỉ đọc các bản dựng đã lưu.

## Chống rung và lọc gió

Với vlog cầm tay, thêm `"stabilize": "auto"` và `"wind_filter": "auto"` vào brief rồi chạy `direct`. Engine đo chuyển động từng cảnh và phân tích từng đoạn thoại trên máy. Mở [hướng dẫn và tùy chọn từng cảnh](WORKFLOW.md#chống-rung-và-lọc-gió) hoặc [so hai bản Ô Trấn](../tiktok/vochongconhau/edits/o-tran-ngay-dau/compare-v06.html).

## Chọn nhạc, SFX và đồ họa

Với `direct`, [chọn đoạn ít rung, cắt theo phách và nối tiếng camera qua nhiều cảnh](WORKFLOW.md#cắt-theo-phách-và-nối-tiếng-camera). [Mở bản thử Ô Trấn](../local/vochongconhau/edits/o-tran-nhip/desk-v01.html) để bấm vào từng cảnh, phách và đoạn tiếng.

[Mở kho nghe thử và chép JSON](assets/library/index.html) · [Hướng dẫn kiểm tra quyền, nguồn tải và mẫu After Effects](assets/library/README.md) · [Báo cáo TikTok cũ](assets/library/audit-tiktok-2026-12-13.md)

Dùng `sh engine/edit.sh library --kind sfx "mở hộp"` hoặc chọn trong trang offline. Dùng `{"asset":"chill-lofi-loop","db":-26}` ở trường `music`, `{"asset":"ui-click-001","at":0.24}` trong danh sách `sfx`. Khi thêm PNG vào `graphics`, đặt `start`, `end` và điều chỉnh `width`, `x`, `y`, `opacity`, `motion` theo khung xuất.

Chạy `sh engine/edit.sh rights <timeline> --strict` trước khi đăng. Nghe lại cả tiếng hiện trường, lời đọc và nhạc đã trộn vào SFX. Dùng `--clean-to` với tên timeline phiên bản mới để bỏ riêng lớp nhạc nền. Xem `audio_sources` trong gói đăng, đối chiếu phiên bản đã xuất và xác nhận quyền cho đúng mục đích, kênh, thị trường và ngày đăng.

## Chạy bản mẫu

Chạy `sh engine/edit.sh test` để kiểm thử bộ chọn cảnh, thời lượng, phối tiếng, chuyển cảnh và luồng góp ý. Lệnh dùng cùng FFmpeg với bản dựng và tạo clip kiểm thử trong thư mục tạm.

```sh
sh engine/edit.sh doctor
sh engine/edit.sh render engine/demo.json tiktok/tri-lowtech/exports/8-12-2026/engine-demo/tri-lowtech-engine-demo-v02-preview.mp4 --preview
sh engine/edit.sh inspect tiktok/tri-lowtech/exports/8-12-2026/engine-demo/tri-lowtech-engine-demo-v02-preview.mp4
```

Chạy từ thư mục gốc workspace. Cần Python 3, FFmpeg 9 có `libx264`, `ffprobe` và Swift để vẽ phụ đề. Có thể đặt `VIDEO_ENGINE_FFMPEG` và `VIDEO_ENGINE_FFPROBE` nếu dùng bản riêng. Trên máy này, shell launcher cho phép engine H.264 chạy khi FFmpeg Homebrew còn trỏ vào thư viện encoder x265 cũ đã mất. Phần tương thích chỉ tồn tại trong tiến trình chạy và thư mục tạm. Sau khi FFmpeg Homebrew được sửa, launcher dùng FFmpeg bình thường.

## Làm một tập mới

### Tra cứu TikTok trước khi chốt brief

Đọc `tiktok/<kênh>/account.json` để chọn đúng kết nối. Mỗi tên `mcp_server` dành riêng cho một kênh. Khi bắt đầu phiên hoặc đổi kênh, dùng chính kết nối đó để đọc username của tài khoản đang cấp quyền và đối chiếu với `username` trong file. Nếu sai, thiếu tên hoặc chưa có file, dừng phần dùng tài khoản. Tiếp tục dựng bằng tài sản cục bộ. Khi thao tác bằng TikTok Studio, đối chiếu riêng tài khoản đang mở trong trình duyệt.

Tri-lowtech dùng kết nối hiện có `tiktok-social`. Khi thêm kênh khác, đăng ký tên riêng bằng `codex mcp add tiktok-<kênh> --url https://business-api.tiktok.com/open_mcp/tt-ads-mcp-organic-social --oauth-client-registration dcr`, chọn đúng tài khoản khi TikTok hỏi quyền rồi ghi username và tên kết nối vào file của kênh ấy. Codex quản lý thông tin đăng nhập ngoài workspace.

Dùng Discovery để tra xu hướng theo thị trường và chủ đề của tập. Ví dụ với tri-lowtech, tra nhạc trong Commercial Music Library cho thị trường Việt Nam, rồi nghe thử dưới cảnh gõ phím thật. Ghi tên, ID hoặc liên kết của bài đã chọn vào brief để người dựng tìm lại trong TikTok Studio. Nếu kết quả không hợp cảnh, dùng tiếng gõ gốc hoặc nhạc trong kho của engine.

Khi dùng Creator Search Insights, lưu một truy vấn sát chủ đề và cảnh sẽ trả lời trong brief. Sau khi đăng, nếu tài khoản đã cấp quyền đọc, lấy số liệu và câu hỏi trong bình luận để chuẩn bị tập kế tiếp. [Quy trình Creator Academy](../skills/tiktok-video-production/references/creator-academy.md)

### Từ raw tới bản dựng xem trước

```sh
sh engine/edit.sh intake tri-lowtech 8-12-2026 lap-ban --brief 'Ráp bàn gỗ mini, mở bằng cú lật, không voice-over'
```

`intake` tạo một bảng hình mẫu cho mỗi clip và `intake.json` trong `edits/<tập>/intake/`. Đọc ô từ trái sang phải rồi xuống hàng. Mốc của từng ô nằm trong `samples` của đúng nguồn. Dùng bảng để tìm vùng cần soi kỹ và chọn mốc cắt từ clip gốc. Nếu chỉ đổi brief, các bảng của clip giữ nguyên được dùng lại.

### Tìm thao tác trong clip raw dài

```sh
sh engine/edit.sh scout tiktok/tri-lowtech/edits/lap-ban/intake/intake.json --source IMG_3092.MOV
sh engine/edit.sh scout tiktok/tri-lowtech/edits/lap-ban/intake/intake.json --source IMG_3092.MOV --range 06:10 06:18
```

`scout` lưu bảng JPG và timecode JSON trong `intake/scout/`. Lượt rộng lấy keyframe và đo biến động tiếng gốc. Nó so từng tín hiệu với nền gần đó, giảm ảnh hưởng của thay đổi sáng đồng loạt và ưu tiên khi chuyển động trùng tiếng chạm. Các cửa sổ được chia theo thời gian để bao phủ clip. `--budget` chỉnh số cửa sổ tối đa mỗi clip dài từ 4 đến 32. Kết quả được dùng lại theo file nguồn và phạm vi dò. [PySceneDetect AdaptiveDetector](https://www.scenedetect.com/docs/latest/api/detectors.html#scenedetect.detectors.AdaptiveDetector) · [FFmpeg showinfo](https://ffmpeg.org/ffmpeg-filters.html#showinfo)

Đọc các ô theo thứ tự trong `candidates`. `at` là mốc tín hiệu, `in` và `out` là khoảng nguồn để xem lại. `signals` cho biết hình động, tiếng nổi hoặc mẫu giữ độ phủ. Dùng `--range` để lấy mẫu hình 4 fps ở đoạn cần soi, với timecode tính theo clip gốc. Agent xem cửa sổ rồi chọn cảnh theo brief, nhất là thao tác chậm, thoại hoặc cảnh tĩnh quan trọng. [TVSum, nghiên cứu về tầm quan trọng của ngữ cảnh khi tóm tắt video](https://www.cv-foundation.org/openaccess/content_cvpr_2015/html/Song_TVSum_Summarizing_Web_2015_CVPR_paper.html)

### Tìm lại cảnh theo ý dựng

```sh
sh engine/edit.sh find tiktok/tri-lowtech/edits/lap-ban/intake/intake.json tiktok/tri-lowtech/edits/lap-ban/scene-notes.json 'đặt cốc lên kệ'
```

Sau khi xem các cửa sổ, ghi cảnh quan trọng vào `scene-notes.json` với `source`, `in`, `out`, `description`, `tags` và `evidence` tùy chọn. `find` tra ghi chú bằng cụm hành động hoặc tên vật, xếp ưu tiên cụm khớp theo thứ tự và trả mốc trong clip gốc. Agent kiểm lại đoạn được gợi ý trước khi lấy làm hook hoặc cảnh chứng minh. [Ghi chú của tập lắp kệ](../tiktok/tri-lowtech/edits/lap-ban/scene-notes.json)

### Dựng từ brief với năm phần phối hợp

```sh
sh engine/edit.sh direct <brief.json> <timeline-vNN.json> --preview
sh engine/edit.sh render <timeline-vNN.json>
```

#### Chọn cả chuỗi cảnh từ ghi chú

Với một tập TikTok, agent có thể viết [brief ngắn cho EK398S](demo-notes.json) sau khi xem nguồn. [Mở bàn duyệt mẫu](../tiktok/tri-lowtech/edits/demo-notes-ek398s/desk-v03.html) để so kết quả với [ghi chú của buổi quay](../tiktok/tri-lowtech/edits/ban-phim-ek398s/studio-observations.json). Lệnh sau tạo phiên bản tiếp theo, dùng lại clip gốc và giữ nguyên bản mẫu.

```sh
episode=tiktok/tri-lowtech/edits/demo-notes-ek398s
sh engine/edit.sh direct engine/demo-notes.json "$episode/timeline-v04.json" --preview --desk "$episode/desk-v04.html"
```

Đặt `notes` ở cấp brief, tính từ thư mục brief. Ghi chú nhận cả `{"moments": [...]}` và mảng JSON cũ. Chỉ ghi hành động đã thấy, kèm nguồn và khoảng giây trong raw. Đặt `reviewed: false` cho mục nháp. Ghi chú cũ thiếu trường này được coi là đã rà. Các đề xuất máy dò trong `rushes.json` vẫn cần người xem xác nhận trước khi thành ghi chú.

Mỗi beat có thể dùng `queries` để tìm trong mô tả và tags, hoặc `candidates` để chỉ định khoảng nguồn thủ công. Có thể dùng cả hai kiểu ở các beat khác nhau. Cảnh gõ phím trong bản mẫu dùng hai truy vấn để tìm góc quay có tiếng thật.

```json
{"id":"go-thu","stage":"proof","purpose":"Nghe tiếng gõ thật ở bàn.",
 "queries":["tiếng gõ thật","gõ góc cao"],"audio_role":"proof"}
```

- Chỉ cần khớp một cụm. Engine báo cùng lúc các beat thiếu ghi chú. Nếu một clip mất liên kết, engine thử các ứng viên còn lại và liệt kê nguồn thiếu trong `offline_sources`. Đối chiếu `note_index` (từ 1), `matched_query`, khoảng raw và hình thật. Từ khóa khớp vẫn có thể sai nghĩa. Với beat dùng `queries`, có thể chọn crop, mask và LUT ở beat, ghi đè thiết lập chung trong `source_defaults`. `role: "screen"` mặc định giữ nguyên khung nếu chưa chọn fit hoặc zoom.
- `min_duration` là ngưỡng cứng. `target_duration` là thời lượng mong muốn theo giây. Engine thử nhiều chuỗi cảnh cùng lúc, ưu tiên ít lặp raw, sau đó gần mục tiêu rồi đến điểm phù hợp. Nếu vẫn trùng khi dùng `queries`, engine nêu cảnh cần bổ sung. Chỉ đặt `allow_reuse: true` ở lần lặp có dụng ý. Giữ đoạn đã chọn trong khoảng nguồn quan sát được.
- Đọc `sequence` trong `direction-vNN.json` để biết số frame, phần raw lặp và việc cắt bớt phương án khi tìm kiếm. Engine giữ tối đa 128 phương án qua mỗi beat, nên có thể bỏ sót tổ hợp tốt hơn khi nhiều ứng viên. `ranked_candidates[0]` luôn là take đã chọn. `selection.local_rank` cho biết thứ tự nếu chỉ xét riêng cảnh tại lúc đó.
- Với tiếng thử, engine đo ứng viên trước khi chốt. Với nhãn bắt buộc có `evidence_time`, loại đoạn sai tên clip hoặc hụt mốc. Xem và nghe lại trên preview để xác nhận âm thanh đúng hành động.

#### Duyệt và nhận góp ý trên MP4

Mở HTML trong trình duyệt tại máy dựng. File giữ hình thu nhỏ và dẫn đường tương đối đến MP4. Giữ hai file ở vị trí đã tạo. Có thể tạo bàn duyệt cho bản preview hoặc Full HD toàn tập của TikTok và YouTube.

```sh
episode=tiktok/tri-lowtech/edits/demo-notes-ek398s
mp4=tiktok/tri-lowtech/exports/2026-12-08-ban-phim/demo-notes-ek398s/tri-lowtech-demo-notes-ek398s-v03-preview.mp4
sh engine/edit.sh screen "$episode/timeline-v03.json" "$mp4" --desk "$episode/desk-v03.html"
```

1. Xem hết video, thử tắt tiếng đoạn mở. Chọn **Cần xem** để tới mốc hệ thống đánh dấu. Dùng **Lặp cảnh**, nút ±1f hoặc phím ← → để rà mối cắt. Dòng dưới video hiển thị mốc tương ứng trong file nguồn.
2. Chọn **Góp ý tại** để ghi nhận xét. Riêng nhãn đơn có thể đề xuất nền giấy với vị trí mới. Ghi chú tự do được chuyển cho người dựng. Bấm **Tải góp ý** trước khi đóng trang, đặt JSON cạnh timeline.
3. Agent nhập góp ý với đúng MP4 và timeline đã xem. Hai mã SHA-256 phải khớp. Phản hồi trên preview gắn với preview, dù bản Full HD cùng số phiên bản. Đọc `human_review` với mã `editor_comment` để biết cảnh và giây raw. Chỉ thêm `--repair-to` khi cần áp dụng các mục có `repair` sang file khác. Sau sửa, render lại và rà bản mới.

```sh
sh engine/edit.sh screen "$episode/timeline-v03.json" "$mp4" \
  --notes "$episode/visual-review-v03.json" --report "$episode/editorial-screening-v03.json"
```

Với `studio`, thêm `--desk <trang.html>` ở chế độ `full` hoặc `review` để duyệt MP4 chính trước các phép sửa. Muốn xem bản sau sửa, chạy `screen` trên cặp timeline và MP4 đã sửa, kèm `--direction` của bản gốc.

#### Các trường của brief sản phẩm

Brief nêu `question`, `takeaway`, `intake`, `episode` và các `beats` theo thứ tự kể chuyện. Với video affiliate, thêm `affiliate`, `research` và `claims` dẫn tới cảnh chứng minh hoặc nguồn hãng HTTPS. Xem [brief EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/direct-cum-so.json) để dùng lại cấu trúc từ một dự án đã dựng.

- **Sense.** Sắp câu chuyện theo hook, cảnh chứng minh và đoạn kết. Mỗi beat có mục đích, đoạn nguồn ứng viên và thời lượng để xem đủ chi tiết. Engine ưu tiên cảnh mở hiểu được khi tắt tiếng và tính số khung còn thiếu cho cả tập trước mỗi lần chọn. Với ứng viên dài và ngắn, engine giữ những lựa chọn còn đủ thời lượng tối thiểu.
- **Footage.** Điền timecode, `description`, `evidence` và `focus_box` cho đoạn đã xem. Engine đo cả khung mở đầu của đoạn ứng viên, độ nét, chuyển động và phần chủ thể còn trong crop. `focus_box` tính trên khung nguồn đã xoay đúng chiều.
- **Sound.** Chọn `audio_role` theo cảnh. `proof` giữ tiếng camera và tắt bed nhạc trong đoạn thử. Engine đo tín hiệu stereo 48 kHz theo cửa sổ 20 ms để chỉnh gain, hạ nhạc theo vai trò cảnh và làm mềm đuôi.
- **Effect.** Mỗi cue ghi `purpose`, `at` và tùy chọn `focus`. Engine canh phần tiếng mạnh nhất của SFX trong kho vào mốc hình, giới hạn mật độ, giữ tiếng gốc ở cảnh thử và có thể chọn tiếng kho từ tài sản đã lưu, ví dụ `asset: "select"` cho nhãn chi tiết.
- **Caption Art.** `caption_intents` ghi câu chữ và dụng ý. Caption được đo bằng Swift để xếp vào vùng an toàn và tránh `avoid`. Dùng `pointer` khi câu chữ cần chỉ vào một vị trí cụ thể. Engine chuyển vùng chủ thể sang tọa độ khung xuất để né chữ khi cảnh chưa có `avoid`. Với nhãn chuyển động, engine kiểm tra đường đi giữa các mốc bám. Tọa độ giữ rõ và pointer tính sau crop.

Với series dùng chung raw, thêm `previous_timelines` vào brief, ví dụ `["series/01-mo-hop/timeline-v03.json"]`. Engine đối chiếu đường dẫn nguồn và timecode rồi ghi tỷ lệ trùng trong `direction-vNN.json`. Đặt `allow_reuse: true` ở beat cần dùng lại nguyên cảnh.

Đặt `timeline-vNN.json` trong thư mục của từng tập. Engine lưu `cut-vNN.json` và `direction-vNN.json` cạnh timeline, còn các tập cùng sản phẩm có thể đọc chung intake và hồ sơ nghiên cứu. Đọc báo cáo để xem lý do chọn cảnh, cảnh báo tốc độ đọc, vùng chữ, mức tiếng và các cue được áp dụng. Duyệt bản xuất với footage thật, nhất là điểm bám của pointer và âm thanh chuyển cảnh. Có thể chạy `direct` chỉ để lập kế hoạch, hoặc dùng `--render` để xuất Full HD trong cùng lượt. Tăng phiên bản khi đổi brief.

### Dựng cả tập từ câu hỏi và so hai đoạn mở

```sh
sh engine/edit.sh studio tiktok/tri-lowtech/edits/ban-phim-ek398s/intake/intake.json 'Bàn phím này chiếm bao nhiêu chỗ trên bàn?'
```

Agent dùng `studio` sau intake. Ở buổi quay mới, lệnh lập chỉ mục hình và tiếng, rồi xuất bảng đầu–giữa–cuối trong `studio-intake/<version>/`. Xem các bảng, soi lại clip gốc khi cần và ghi mô tả có timecode vào notes. Có thể dẫn `proposal_id` để liên kết nhận xét với cửa sổ máy tìm được. Quét lại dùng số đo đã lưu trong `intake/rushes-cache/`.

Lưu `studio-deck.json` cạnh thư mục intake. Mỗi góc kể có câu hỏi, dấu hiệu phải thấy, hai ý mở, các cảnh thân bài, lời nhãn và điều cần quay bù. Các truy vấn tìm trong ghi chú đã duyệt. Cảnh thiếu bằng chứng được nêu ở `missing`. Phương án đủ footage dùng hai đoạn mở độc lập, cùng phần thân và giữ tối thiểu 30 giây cho cả hai phiên bản. Đọc `shared_proof` để xem đoạn chứng minh nào trùng với tập khác. [Story card EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/studio-deck.json) · [Mẫu ghi chú raw](../tiktok/tri-lowtech/edits/ban-phim-ek398s/studio-observations.json)

- Chọn `--mode plan` để xem phương án cho cả sản phẩm. Đặt `min_duration` và `target_duration` ở deck hoặc từng góc. Mỗi bản A/B phải đạt ngưỡng cao nhất giữa 30 giây, deck và góc đó. Khi thiếu thời lượng, `missing` ghi số frame và giây còn thiếu của từng bản.
- Chọn `--mode hooks` để xuất hai MP4 6 giây và báo cáo so sánh. Lệnh ưu tiên độ rõ ở hai giây đầu, tiếng nguồn khi thử âm và chữ khớp câu hỏi. Với `audio: "proof"`, xem `audio_windows` để đối chiếu tín hiệu trong đoạn mở đã mã hóa với chính khoảng raw đã cắt. Dùng `--hook b` khi duyệt B. Tăng `--version v02` khi thay ý dựng của bản đã chốt.
- Chế độ mặc định xuất một tập Full HD, giải mã MP4 và so với nguồn tại từng cảnh. Đọc `screening-vNN.json` để xem lỗi, mốc nguồn và những chỗ cần xem bằng mắt hoặc nghe bằng tai. Lỗi có cách sửa sẽ tạo timeline và MP4 riêng rồi chạy kiểm tra lại.
- Để góp ý màu nền của caption trên bản xem, lưu `visual-review-vNN.json` cạnh timeline với mã xác minh của cả timeline và MP4, đúng câu chữ và timecode. Chạy `studio` với `--mode review` để sửa và đối chiếu ngay trên bản xuất hiện có, bỏ qua lượt dò raw và ráp A/B. Với timeline riêng, dùng `screen <timeline> <mp4> --notes <nhận-xét> --report <báo-cáo> --repair-to <timeline-mới>`. Khi rà bản sửa riêng, truyền `--direction <direction-gốc>` để giữ các mốc thử âm.

Để xem một nhóm đề xuất từ raw, chạy `sh engine/edit.sh rushes-board <intake.json> <thư-mục-mới> --source IMG_3103.MOV`. Kho Studio Originals có sampler, tag chọn nhạc và các mẫu đồ họa có thể đặt theo tọa độ khung xuất. [Nghe và xem asset](assets/studio/README.md)

### Chọn điểm cắt theo thao tác trong raw

Với các bản `studio` mới của tri-lowtech, engine chọn cách dựng theo câu hỏi của tập và ghi chú đã duyệt về take thực sự được chọn. Có thể đặt `"creative_direction": {"format": "comparison", "variant": "so-hai-mau"}` ở story card để chốt cách dựng. Đặt ở deck để làm mặc định cho cả sản phẩm. Với lệnh `direct`, thêm cùng trường vào brief hoặc dùng `true` để tự chọn. Giá trị `false` giữ các lựa chọn thủ công.

| Dạng tập | Lựa chọn ở điểm cắt |
| --- | --- |
| `review` | Hòa ngắn từ câu hỏi sang toàn cảnh hoặc từ phép thử sang kết quả. |
| `assembly`, `tutorial` | Gạt sang bước mới. Giữ liền hình khi tay đang thao tác hoặc có chữ ở mép cắt. |
| `unboxing` | Hòa từ bao bì sang lần đầu thấy sản phẩm. Nhãn giấy có thể dùng texture sợi kraft. |
| `comparison` | Gạt sang đối tượng thứ hai khi brief hoặc take ghi rõ hai phương án. |
| `sound_test` | Giữ cắt thẳng, dành đoạn thử cho tiếng camera. |

Mỗi chuyển cảnh giữ khung cuối của cảnh trước trong lúc cảnh sau tiếp tục chạy. Để chọn tay, ghi `"incoming_transition": {"kind":"wipe_left","frames":5}` ở cảnh tới. Hỗ trợ `wipe_left`, `wipe_right`, `dissolve`, `paper_edge` và `split_slide`, từ 2 đến 30 frame ở 30 fps. `screen` đối chiếu khung đầu, giữa và cuối của chuyển cảnh với hai nguồn.

Bản studio tri-lowtech mới dùng `creative_direction.finish: "auto"`. Lắp ráp và mở hộp dùng nhãn giấy `field_note`, mép xơ mở hình trong 10 frame và tiếng miết giấy tại một điểm nối phù hợp. Với hướng dẫn hoặc so sánh, `signal_tab` dùng nhãn than–cyan cùng ba dải mở so le trong 8 frame. Với bài thử tiếng, engine giữ `clean`. Để chọn tay, đặt `{"creative_direction":{"format":"unboxing","finish":"signal_tab"}}` trong brief hoặc dùng `finish` trên một caption kiểu `paper`. [Xem nhãn giấy và chuyển cảnh trên footage lắp kệ](../tiktok/tri-lowtech/exports/8-12-2026/ke-go-mini/01-rap-ke-nhanh/tri-lowtech-ke-go-mini-01-rap-ke-nhanh-v03.mp4)

Để cho người xem nhìn rõ chi tiết đồng thời với toàn cảnh, thêm `"panel":[0.065,0.14,0.62,0.222]` vào `detail_insert`. Bốn số lần lượt là trái, trên, rộng, cao trên khung xuất sau crop. `focus` đặt tâm chi tiết trên cùng khung hình. Đặt ô trên phần hình trống và rà đầu, giữa, cuối đoạn khi tay đang di chuyển.

Bản mới của `direct` và `studio` tự chọn nhạc, SFX và PNG qua [auto_assets](assets/library/README.md#ai-chọn-theo-cảnh). Với affiliate, cân nhắc `"auto_assets":{"music":"cml"}` để giữ bản sạch nhạc lót và tra đề xuất CML trong `direction-vNN.json`. `"music":"auto"` cho phép engine chọn trong kho Studio và CC0. Dùng `music_style` cho từng beat khi cần đổi không khí. Bài chỉ định bằng file hoặc ID được ưu tiên. `music_tags` trên story card vẫn ưu tiên nhạc Studio khớp tag.

Trong `effects` của beat, dùng `{"purpose":"detail","visual":"brackets","box":[0.24,0.71,0.21,0.14],"at":0.45,"audio":false}` để đánh dấu một vật đứng yên. Tọa độ là tỷ lệ trái, trên, rộng, cao trên hình sau crop. Dùng `span` để chỉ hai mép. Với vật di chuyển, dùng pointer tracking. Texture được chọn sau khi đo nhãn `paper`; `variant` chọn ổn định giữa những asset cùng mức phù hợp. Mở `direction-vNN.json` để đọc lý do ở từng mối nối, texture đã chọn và các cue thực sự có trong bản phối. [Bảng texture của studio](assets/studio/texture-sheet.jpg)

Đánh dấu thao tác trên đúng clip đã duyệt. Ví dụ dưới đây chọn 2,9 giây quanh lúc tay rời phím, với thao tác nằm ở khoảng 24% chiều dài cảnh. Studio thử các khoảng theo frame 30 fps, giữ những mốc bằng chứng của caption trong đoạn đã chọn và dùng thời lượng sau cắt để kiểm cả hai hook đủ 30 giây.

```json
"frame_edit": {"source": "IMG_3103.MOV", "at": 18.37, "duration": 2.9, "phase": 0.24}
```

- Dùng `detail_insert` khi cần cho thấy một chi tiết ở cỡ lớn rồi trở về toàn cảnh. Ghi `source`, `at` và `duration` theo giây, `zoom` từ 1.15 tới 1.55 và `focus: [x, y]` trên khung **sau crop**. Cảnh cận giữ liên tục chuyển động và tiếng gốc. Engine bỏ cú cắt cận nếu khoảng này chồng caption hoặc vượt take. Báo cáo direction ghi lý do.
- Dùng `sound_accent: {"source": "IMG_3099.MOV", "at": 14.57}` cho một điểm chạm đã thấy và nghe. Khi tìm được tiếng camera gần mốc đó, engine hạ nhạc quanh điểm chạm rồi trả lại mức nền. Đọc `sound.accents` để biết hit nào thực sự được dùng.
- Với mask chuyển động riêng cho một beat, đặt `screen_blur` ở beat, tính keyframe từ đầu **cảnh sau cắt**. Khi duyệt MP4, xem frame ngay trước và sau mỗi lần đổi cỡ hình. Báo cáo screening đánh dấu các mốc này, frame thao tác và các thay đổi hình chỉ kéo dài một frame để rà tại chỗ.
- Với câu cần có để người xem hiểu kết quả, đặt `"required": true` trong `caption`. Nếu các phương án copy đều thiếu căn cứ hoặc vượt thời gian đọc, engine báo lý do trước khi render. Viết một phương án ngắn hơn hoặc nới thời gian đọc trong cảnh.

### Duyệt kịch bản và caption bài đăng

Đặt `"caption_readability": true` trong deck để engine lấy tối đa năm khung hình trong thời gian hiện mỗi cue, sau crop và chỉnh màu SDR. Engine thử dời chữ sáng sang vùng dễ đọc hơn, đồng thời tránh che thêm chủ thể hoặc đường chỉ. Ghi `focus_box` trong ghi chú raw dưới dạng `[x, y, rộng, cao]` theo tỷ lệ 0–1 trên hình nguồn đã xoay đúng chiều. Chữ `editorial` có thể tự thêm nền tối khi chuyển vị trí vẫn khó đọc. Đặt `backplate` thành `true` để yêu cầu nền hoặc `false` để giữ nền trong. Kiểm lại MP4 trên màn hình điện thoại, nhất là cảnh có tay di chuyển.

Với nhãn cần xuất hiện đúng thao tác, thêm `"evidence_time": {"source":"IMG_3099.MOV","at":15.42}` vào `caption` của beat. Mốc `at` tính từ đầu clip gốc. Có thể ghi thêm `before` và `after` theo giây để điều chỉnh khoảng giữ chữ quanh thao tác. Engine dành thời gian đọc, bỏ chuyển động nếu sát mép cắt và ghi lý do vào `evidence_timing` nếu phải bỏ nhãn. Khi xuất Full HD, studio dùng lại bản cắt của hook đã chọn.

Chạy `studio` với `--mode copy --version v03` để đọc cả hai cách mở, chữ trên hình theo giây và caption bài đăng trong `series/<tập>/copy-v03.md` trước khi xuất MP4. `studio --mode full` dùng cùng cách chọn câu. Bản nháp bài đăng nằm trong hồ sơ tập để biên tập viên duyệt. [Hướng dẫn viết theo kênh](../skills/tiktok-video-production/references/copy-desk.md)

Trong story card, cho mỗi beat một danh sách `copy`. Viết các phương án như câu sẽ xuất hiện trên hình. Có thể ghi dụng ý bằng `form`, chẳng hạn `question`, `instruction`, `dialogue` hoặc `tip`, để engine ưu tiên theo kênh và vị trí trong câu chuyện. Dùng `channels` khi câu chỉ hợp một kênh, `evidence` cho dấu hiệu phải có trong đoạn raw đã chọn, và `claim` để dẫn tới nhận định trong chính beat. Ví dụ sau dùng nguồn hãng cho kích thước.

```json
"copy": [
  {"text": "Thân phím rộng 41,1 cm", "subline": "Theo E-DRA", "claim": "ngang", "evidence": ["bề ngang"]},
  {"text": ""}
]
```

Trong brief cho `direct`, đặt cùng danh sách vào `caption_intents[].copy` và đánh dấu `reviewed: true` trên take đã xem. Engine so thời gian đọc, câu lặp, các dấu hiệu yêu cầu và số liệu. Ghi `caption.keep_phrases` ở beat trong story card khi cần giữ cụm như “rê chuột” trên một dòng. Các phương án bị loại và lý do nằm trong `direction-vNN.json` ở `copy_review`. Việc xác minh nghĩa của câu và trải nghiệm ngôi thứ nhất thuộc bước duyệt biên tập.

Thêm `post_copy` vào góc kể để viết lời mô tả riêng. Engine chỉ đối chiếu với các take đã duyệt thực sự xuất hiện trong bản mở đang xét. Ghi nguồn ngay trong thân bài nếu dùng thông số hãng. Với brief cũ chỉ có `text`, câu tác giả viết tiếp tục đi thẳng vào timeline.

### Ghép bản dựng từ các cảnh đã chọn

Ghi lựa chọn vào `cut-vNN.json` theo [bản đã chạy cho tập lắp bàn](../tiktok/tri-lowtech/edits/lap-ban/cut-v10.json). Mỗi `shots` có ID riêng, tên file trong intake và `in`/`out` tính bằng giây trong clip gốc. Caption, đồ họa, voice-over và SFX có thể thêm `shot` và dùng mốc tương đối trong cảnh. Đổi thứ tự `shots` sẽ dời các cue gắn với cảnh. Các cue dùng mốc toàn tập và nhạc nền vẫn lấy mốc theo timeline.

```sh
sh engine/edit.sh assemble <intake.json> <cut-vNN.json> <timeline-vNN.json> --preview
```

`assemble` chuyển bản chọn cảnh thành timeline cho engine hiện tại rồi xuất bản xem qua kiểm tra MP4. Để sửa, sao chép `cut-vNN.json` sang số phiên bản mới, đổi phần cần chỉnh và ghép lại. Khi chốt, chạy `render` trên timeline tương ứng để lấy bản Full HD.

### Một sản phẩm, nhiều video từ cùng raw

```sh
sh engine/edit.sh series tiktok/tri-lowtech/edits/lap-ban/series.json --preview
```

`series.json` ghi `product`, một `intake` chung và danh sách `episodes`. Mỗi mục có `slug` riêng và đường dẫn tới `cut-vNN.json`. Engine ghép các timeline và xếp MP4 theo `exports/<buổi-quay>/<sản-phẩm>/<video>/`. Khi duyệt một video xong, chạy `render` trên timeline riêng của video đó để xuất Full HD. Muốn sửa video nào thì tăng phiên bản cut của video đó trong manifest. [Ví dụ năm hướng cùng sản phẩm](../tiktok/tri-lowtech/edits/lap-ban/series.json)

Đặt `"min_duration": 30` cho series mới. Với series affiliate, thêm `"affiliate": true` và `"research": "product-research.md"`. Engine kiểm tra hồ sơ và từ chối timeline ngắn hơn 30 giây. Dùng `min_duration` lớn hơn nếu cần thêm thời gian chứng minh. Với tập lẻ, khai báo `min_duration` trong cut hoặc timeline. `--range` vẫn xuất được đoạn duyệt ngắn từ một timeline đủ thời lượng. [Series affiliate EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/series.json)

### Chuẩn bị cả đợt đăng TikTok Studio

Sau khi duyệt MP4, lưu `publish.json` cạnh `series.json`. Ghi `account`, `first_post` theo giờ Việt Nam (`+07:00`), `interval_minutes`, mã `product.id`, `product.label` và `posts` theo slug với `caption` tương ứng. Với đợt gồm toàn bài mới, có thể bỏ `interval_minutes` để engine rải đều từ giờ đầu tới gần 23:30 theo bước 5 phút. Kiểm tra giờ trống trong Studio và đặt khoảng cách cụ thể nếu cần. Các bài mới nằm trong khung 08:00–23:30, cách nhau ít nhất 30 phút. Với năm bài trong ngày trống, bắt đầu lúc 08:00 và đặt `interval_minutes` là `230` sẽ kết thúc lúc 23:20. Với clip đã có trong Studio, ghi `status` là `draft` hoặc `scheduled` cùng `studio_url` đã xác minh. [Quy tắc lịch đăng](../tiktok/AGENTS.md#lịch-đăng-tiktok-studio) · [Hồ sơ đăng EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/publish.json)

```sh
sh engine/edit.sh publish-pack <series.json> <publish.json> <thư-mục-gói-đăng-mới>
```

Lệnh chọn đúng bản Full HD theo phiên bản trong manifest, soát metadata, gom clip cần tải theo thứ tự vào `videos/` và ghi caption, listing, giờ đăng trong `queue.json`. Nếu engine tự rải lịch, chép `interval_minutes` từ `queue.json` về `publish.json` trước khi đổi trạng thái bài đầu tiên để lần tạo gói tiếp theo giữ nguyên giờ. Kiểm tra Posts và Drafts trước khi tải. Có thể chọn chung các tệp khi Studio có biểu mẫu riêng cho từng clip. Mở các bản nháp sớm để TikTok kiểm tra song song khi điền thông tin. Khi hoàn tất, đối chiếu giờ Studio hiển thị cho từng bài và ghi link trở lại `publish.json`.

`studio_checks` xuất hiện ở bài cần tải hoặc còn nháp. `commercial_disclosure` mặc định là `paid_partnership` cho series affiliate. Với bài quảng bá khác, thêm `"commercial_disclosure": "own_brand"` hoặc `"paid_partnership"` vào đúng mục trong `posts`. Nếu gói có listing và chưa rõ loại khai báo, `select_matching_type` nhắc người đăng chọn loại phù hợp trong Studio. `music_rights: "commercial"` nhắc soát Commercial Music Library hoặc giấy phép dùng thương mại của track trong bản xuất. Đặt `"ai_label_required": true` trên bài cần gắn nhãn AI. Giá trị `null` trong gói nghĩa là chưa ghi kết luận về nhãn AI. Đối chiếu các cài đặt này trong Studio cùng mô tả, bìa và phụ đề. [Khai báo thương mại](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/promoting-a-brand-product-or-service) · [Quyền nhạc](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/commercial-use-of-music-on-tiktok) · [Nhãn AI](https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content)

### Đọc số liệu sau đăng

Lưu một snapshot `post-insights-vNN.json` cạnh timeline của **đúng bản đã đăng**. Chép số liệu từ TikTok Studio hoặc Creator Search Insights. Ví dụ minh họa cho một clip 30 giây.

```json
{
  "video_url": "https://www.tiktok.com/@tri.lowtech/video/123456789",
  "posted_at": "2026-12-07T18:30:00+07:00",
  "observed_at": "2026-12-09T18:30:00+07:00",
  "metrics": {
    "views": 1200,
    "average_watch_seconds": 13.2,
    "completion_pct": 19.5,
    "search_view_pct": 8.3,
    "shares": 12
  },
  "retention": [{"at": 2, "pct": 74}, {"at": 9, "pct": 51}]
}
```

```sh
sh engine/edit.sh post-insights "$timeline" "$snapshot" --report "$report"
```

`metrics` nhận số đếm `views`, `likes`, `comments`, `shares`, `saves`, `search_views`, `search_impressions`, cùng `average_watch_seconds` và các tỷ lệ 0–100 `completion_pct`, `for_you_view_pct`, `search_view_pct`, `search_ctr_pct`. Bỏ qua hoặc để `null` cho số liệu chưa có. Dùng cùng phạm vi từ lúc đăng đến lúc đọc số liệu. Nếu Search Analytics chỉ có cửa sổ khác, ghi phạm vi và kết quả Search trong ghi chú phân tích. `retention` nhận các mốc giây tăng dần từ đồ thị. Bỏ trường này nếu bài chưa có biểu đồ.

Báo cáo cho biết tuổi bài theo giờ, tỷ lệ thời gian xem trung bình so với độ dài clip, thứ tự cảnh, mốc trên MP4 và mốc trong raw. `average_watch_pct` có thể trên 100 khi có xem lại. `transition_from_scene` xuất hiện khi mốc còn nằm trên một chuyển cảnh có hình từ cảnh trước. Bỏ `--report` để xem JSON trên terminal. Xem lại vài giây quanh mốc trên bản đăng, rồi so với bài cùng nhóm và ở tuổi bài tương đương trước khi chốt thay đổi cho lần dựng sau. [Cách đọc retention](https://www.tiktok.com/creator-academy/en/article/analytics-tool-video-performance) · [Cách đọc Search Analytics](https://www.tiktok.com/creator-academy/en/article/Why-Search-Analytics-Matter)

### Rà lựa chọn dựng theo từng cảnh

```sh
sh engine/edit.sh review <intake.json> <cut-vNN.json> --export <bản-xuất.mp4>
```

`review` ghép mốc dựng với clip gốc, ước tính phần khung còn thấy sau crop, đọc transfer và LUT, đo tiếng gốc trong đúng đoạn cắt, và đếm cue tiếng cùng lớp hình. Chạy trước khi dựng với hai đối số đầu. Thêm `--export` từ đúng bản cut để lấy mẫu sáng đầu, giữa và cuối từng cảnh. Cột màu nêu mốc có diện tích gần trắng lớn nhất. Báo cáo dùng các số này để chỉ chỗ cần xem hoặc nghe lại. Có thể thêm `role` trong shot, dùng `demo`, `dialogue`, `screen`, `ambience` hoặc `broll` để hiện câu hỏi phù hợp với nhiệm vụ của cảnh.

### Dựng trực tiếp từ timeline

Sao chép [timeline mẫu](demo.json) vào thư mục dự án, sửa đường dẫn và chọn preset. Các đường dẫn bên trong JSON tính từ vị trí của chính tệp JSON. Các mốc dùng đơn vị giây.

Đặt timeline theo `timeline-vNN.json`. Khi bỏ đường dẫn MP4, engine tự dùng thư mục nguồn trong `raw` và tên folder timeline để xuất `exports/<thu-muc-buoi-quay>/<ten-tap>/<kenh>-<ten-tap>-vNN.mp4`. Nếu có `export_product`, engine thêm một tầng sản phẩm giữa ngày quay và tên tập, đồng thời thêm tên đó vào filename. Với `--preview`, tên file có thêm `-preview`. Nếu tập dùng nhiều buổi quay, khai báo `export_shoot` bằng đúng tên một thư mục raw của tập. `export_episode` cho phép đổi tên tập dùng ở bản xuất. Xem [quy tắc xuất của workspace](../tiktok/AGENTS.md).

```sh
sh engine/edit.sh plan tiktok/tri-lowtech/edits/lap-ban/timeline-v09.json
```

`plan` dùng chung bước kiểm timeline với `render`. Nó kiểm tra tệp nguồn, mốc cắt, mốc âm thanh, caption và đồ họa. Kết quả có đường dẫn xuất và bảng đối chiếu giây trên timeline với giây trong clip raw để các nhánh cùng tham chiếu. Lệnh không tạo MP4 hay asset. Khi làm bản mới, chạy `render <timeline> --preview` để duyệt nhịp, sau đó chạy `render <timeline>` để bàn giao Full HD.

Engine kiểm tra file trong thư mục tạm trước khi đưa MP4 vào `exports/`. Kiểm tra chạy hết file và đối chiếu kích thước, fps, tag Rec.709 SDR, thời lượng hình và tiếng, loudness và true peak. Mốc hình tối và tiếng gần im được báo để em xem lại theo ý đồ dựng. Chạy `sh engine/edit.sh qc <file.mp4>` cho bản Full HD có sẵn, thêm `--preview` nếu bản đó là 540 × 960.

### Duyệt một đoạn theo timecode

```sh
sh engine/edit.sh render tiktok/tri-lowtech/edits/lap-ban/timeline-v09.json --range 00:10.5 00:15.5
```

`--range` nhận giây hoặc `MM:SS`, làm tròn theo khung hình 30 fps và tự xuất theo kích thước bản xem của tỷ lệ đã chọn. Engine chỉ xử lý hình của các cảnh giao với đoạn chọn. Nó giữ mốc caption, đồ họa, nhạc và tiếng động theo timeline gốc, rồi cắt cả hình lẫn tiếng khi xuất. Khi để engine tự đặt tên, bản xem có hậu tố như `-preview-10.500s-15.500s.mp4` và vẫn nằm trong thư mục của buổi quay. Dùng cùng cờ với `plan` để kiểm tra mốc và tên trước khi render.

| Trường | Cách dùng |
| --- | --- |
| `channel` | Ba kênh `tri-lowtech`, `u40saphuu`, `vochongconhau` có preset riêng. Tên kênh mới dùng cấu hình âm thanh và chữ mặc định. |
| `clips` | Xếp theo thứ tự dựng. Mỗi clip có `file`, `in`, `out`. Có thể thêm `source_db`, `zoom`, `fade_in` hoặc `fade_out`. Dùng `anchor_x`, `anchor_y` từ 0 đến 1 để giữ chủ thể trong khung zoom, `fit: "contain"` để giữ trọn màn hình hoặc `fit: "blur"` để lấp khoảng trống bằng nền mờ. |
| `clips[].screen_blur` | Danh sách vùng làm mờ trước khi crop. Dùng bốn `points` bám mép vật thể, `sigma` để chỉnh độ mờ và `keyframes` khi vùng di chuyển. |
| `clips[].grade_lut` | Tệp `.cube` tùy chọn dùng sau khi chuyển footage sang SDR Rec.709, trước khi ghép chữ. `chroma_denoise` từ 0 đến 3 làm dịu nhiễu màu ở vùng tối. |
| `voiceover` | Danh sách tệp đọc, ví dụ `[{"file":"vo.wav","at":0.4,"db":2}]`. Dùng thêm `in` và `out` để lấy từng câu từ cùng một file. |
| `music` | Ví dụ `{"file":"bed.wav","db":-26,"fade_out":0.6}`. Nhạc tự lặp cho đủ đoạn và hạ xuống khi có voice-over. `fade_out` đặt thời lượng tắt dần ở cuối, theo giây. `gain_points` nhận các mốc `at` tính từ lúc nhạc bắt đầu và `db` bù thêm vào mức nền. |
| `sfx` | Đặt hiệu ứng theo mốc, ví dụ `[{"id":"tap","at":1.6}]`. Dùng `file` thay cho `id` để lấy WAV, MP3 hoặc tiếng từ clip camera. |
| `captions` | Dùng danh sách `start`, `end`, `text` hoặc đường dẫn tới tệp SRT UTF-8. Các mốc tính trên video sau khi cắt. Một cue có thể chọn `style`, `motion`, vị trí và điểm nhấn riêng. |
| `caption_style` | Kiểu mặc định cho cả tập. Chọn `pill`, `pop`, `workbench`, `editorial`, `marker` hoặc `paper`. |
| `graphics` | Ghép PNG trong suốt toàn khung xuất theo `file`, `start`, `end`. Dùng cho tiêu đề và nhãn chỉ vào chi tiết trên hình. |
| `master_db` | Chỉnh mức toàn bộ bản mix trước limiter, mặc định 0 dB. |

Với HDR, engine chuyển trực tiếp HLG/PQ sang SDR Rec.709 bằng `scale` với `intent=perceptual`, giữ 10 bit qua bước cân màu trước khi ghép chữ. Bảng hình mẫu dùng cùng phép chuyển. Khi vùng giấy trắng, màn hình hoặc phản chiếu trông bệt, kiểm tra cùng mốc trên hai bản xuất bằng `sh engine/edit.sh highlights <file.mp4> 00:05.33 00:19.17`. Lệnh báo P99 và tỷ lệ vùng sáng ở 90/98 IRE. Đọc các số cùng hình mẫu vì chữ trắng và đèn trong cảnh cũng làm tỷ lệ tăng.

### Làm mờ riêng một màn hình hoặc vật thể

Mỗi vùng dùng bốn góc `[x, y]` theo thứ tự trên trái, trên phải, dưới phải, dưới trái. Tọa độ 0–1 tính trên khung nguồn đã xoay đúng chiều. `sigma` tính theo pixel nguồn và mặc định là 14 với vùng bốn góc. `feather` tính theo cạnh ngắn của khung và mặc định là 0,012. `keyframes[].at` tính từ đầu cảnh và engine nội suy giữa các mốc.

```json
{"points":[[0.30,0.39],[0.70,0.39],[0.67,0.49],[0.32,0.50]],"sigma":10,"feather":0.008,
 "keyframes":[{"at":1.2,"points":[[0.32,0.36],[0.74,0.36],[0.70,0.47],[0.34,0.48]]}]}
```

Rà ở cỡ xuất tại đầu, giữa và cuối cảnh, gồm các khung giữa hai mốc. Ưu tiên xác định mép vùng trước, rồi tăng độ mờ đến khi chữ bên trong hết đọc được. Vùng cũ dạng `x`, `y`, `w`, `h` vẫn dùng được. Thêm `feather` để làm mềm mép vùng chữ nhật.

Nghe và xem lại đoạn mở, phụ đề, tiếng thoại và SFX trên bản xem dọc rồi xuất lại bỏ cờ `--preview`. Mỗi lần xuất dùng tên phiên bản khác để giữ lại các bản đã duyệt.

### Caption theo từng cảnh

```json
{"shot":"round-tray","start":0.15,"end":1.6,"text":"Siết chân đỡ.","style":"marker","highlight":"chân đỡ","motion":"rise","y":0.26}
```

Trong file `cut`, `shot` gắn caption với cảnh và các mốc tính từ đầu cảnh. `y` đặt mép dưới của chữ theo chiều cao, `x` tùy chọn đặt mép trái theo chiều rộng. Xem lại trên khung dọc khi sửa crop.

- **Kiểu chữ.** `editorial` cho tiêu đề thoáng, dùng `hero: true` khi cần chữ lớn và `subline` cho một dòng phụ nhỏ hơn. `marker` làm nổi cụm `highlight`. `paper` cho nền chất liệu, có thể đưa PNG hoặc JPEG vào `texture`. `pill`, `pop` và `workbench` vẫn dùng được trong cùng một tập.
- **Chuyển động.** `still`, `rise`, `slide`, `spring` và `fade` dùng độc lập với kiểu chữ. `motion_duration` đặt thời lượng bằng giây, từ 0,04 đến 0,7. Với `fade`, mỗi đầu dùng tối đa nửa thời lượng cue.
- **Thử hook.** Đổi cảnh mở và caption theo một giả thuyết rõ, giữ cùng phần thân rồi xuất `--range 0 4` để duyệt nhanh. [Kỹ thuật hook TikTok](../skills/tiktok-video-production/references/hooks-and-trends.md)

### Gắn nhãn vào chi tiết trong khung

```json
{
  "shot":"round-tray","start":0.4,"end":1.5,"x":0.075,"y":0.28,
  "text":"Khay tròn","style":"paper","motion":"fade",
  "pointer":{
    "tip":"dot","color":"#FFF0CB","reveal":0.18,"via":{"x":0.48,"y":0.34},
    "points":[{"at":0,"x":0.866,"y":0.49},{"at":0.8,"x":0.88,"y":0.489}]
  }
}
```

`pointer` nối mép nhãn tới một chi tiết. Các điểm dùng tọa độ từ 0 đến 1 trên khung xuất **sau khi crop**, gốc ở trên trái. `at` trong `points` tính từ đầu cue. Một điểm giữ nguyên đích. Nhiều điểm cho line bám theo chuyển động giữa các mốc. Có thể chọn `dot` hoặc `arrow`, đổi `color`, chỉnh thời gian hiện bằng `reveal`, hoặc cho line đi qua `via` để né tay hay chữ. Kiểu chữ, `motion` và `texture` của nhãn vẫn chọn riêng. Khi đổi crop, rà lại điểm bám ở đầu, giữa và cuối cue.

Trong brief cho `direct`, dùng `"pointer": {"tip": "dot", "track": {"seed": [0.4833, 0.2354], "fps": 24}}` để đo chuyển động từ footage. Chấm `seed` vào một chi tiết có vân hoặc cạnh dễ nhận trên **khung đã crop đúng lúc nhãn bắt đầu**. Đặt cue trên riêng ứng viên nếu góc quay thay đổi giữa các take. Mặc định engine lấy 12 mẫu/giây. Với thao tác di chuyển nhanh có thể tăng lên 24 hoặc 30. Khi mất dấu, chữ vẫn hiện và đường chỉ tạm ẩn. Rà mốc tay che và lúc đường chỉ hiện lại trong bản xuất. Mở `pointer_tracking` trong `direction-vNN.json` để xem từng mẫu, các khoảng hiện nét và tỷ lệ thời lượng bám được. [Brief mẫu EK398S v08](../tiktok/tri-lowtech/edits/ban-phim-ek398s/direct-v08.json)


## Voice-over, tiếng gốc và hiệu ứng

### Nối cảnh bằng tiếng gốc

```json
{"shot":"manual","lead":0.23,"file":"../../raw/8-12-2026/IMG_3091.MOV","in":26.60,"out":26.827,"fade_in":0.03,"fade_out":0.027,"highpass":120,"db":-2}
```

Trong file `cut`, `lead` cho cue âm thanh vào sớm so với đầu cảnh hoặc mốc `at` của cảnh. Cue đi theo ID khi đổi thứ tự. `fade_in` và `fade_out` làm mềm mép của đoạn tiếng đã cắt. `highpass` và `lowpass` tính theo Hz cho cue tiếng hoặc lời. `source_fade_in` và `source_fade_out` chỉnh riêng tiếng camera ở mép cảnh. Canh đỉnh tiếng theo hành động và rà phần tiếp giáp để tránh tiếng chạm lặp.

### Nguồn và công cụ âm thanh

- **Voice-over.** Thu giọng thật, nhập WAV hoặc MP3, hoặc chạy `sh engine/edit.sh voice script.txt vo-test.wav` để tạo giọng Việt offline. Piper 1.9.0 và model nằm trong `engine/tools/`. Bản cài dùng ONNX Runtime có sẵn trong Python hệ thống của Mac này. Có thể cấp một Python khác qua `VIDEO_ENGINE_PIPER_PYTHON`. Nếu xuất giọng Piper trong nội dung đăng công khai, ghi nguồn VAIS1000 và CC BY 4.0. [Piper trên PyPI](https://pypi.org/project/piper-tts/1.9.0/) · [Model VAIS1000](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium) · [Giấy phép model](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md)
- **Đọc bằng giọng mẫu tiếng Việt.** Chạy `sh engine/edit.sh voice script.txt vo-ca-nhan.wav --reference mau.m4a --ref-start 1.12`. VieNeu Nano đọc trực tiếp từ kịch bản với khoảng 8 giây giọng mẫu. Model và SDK nằm trong `engine/tools/vieneu-nano/`. Mặc định dùng Python 3.12 của uv trên Mac này, có thể đặt `VIDEO_ENGINE_VIENEU_PYTHON` nếu dùng đường dẫn khác. [VieNeu‑TTS v3 Nano](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano)
- **Hiệu ứng tạo sẵn.** Dùng `tap` ở thao tác, `chime` khi hiện kết quả, `whoosh` ở chuyển cảnh cần nhấn. Nghe từng tiếng bằng `sh engine/edit.sh sfx whoosh whoosh.wav`. Ba tiếng này được tổng hợp tại chỗ bằng code.
- **Nhạc nền sẵn trong workspace.** [Workbench Lo-Fi](assets/workbench-lofi.wav) là bản không lời tự tạo cho nhịp thao tác, dùng được trong timeline bằng trường `music`.
- **Thư viện dùng chung.** Nhạc funk, điện tử và acoustic, cùng tiếng thao tác, chuyển cảnh và ambience, có đường dẫn và nguồn trong [thư viện âm thanh](assets/audio/README.md).
- **Âm thanh tải thêm.** Tra SFX tại Mixkit hoặc lọc CC0 trên Freesound. Lưu lại trang asset và giấy phép cùng file đã chọn. Với nhạc cho video affiliate, tra Commercial Music Library của TikTok cho nội dung đăng trên TikTok. [Giấy phép SFX của Mixkit](https://mixkit.co/license/modal/sfxFree/) · [Giấy phép trên Freesound](https://freesound.org/help/faq/) · [TikTok Commercial Music Library](https://ads.tiktok.com/resources/help/article/commercial-music-library)

## Công cụ và skills

- **FFmpeg và ffprobe** là bộ render và đọc metadata của engine. CapCut có sẵn trên máy để chỉnh tay khi cần dùng timeline trực quan. [FFmpeg Filters](https://www.ffmpeg.org/ffmpeg-filters.html)
- **Whisper.cpp** là công cụ nhận lời nói chạy local nếu mình muốn làm nháp phụ đề tự động. Chọn model đa ngôn ngữ để nhận tiếng Việt, sau đó soát từ chuyên ngành và nhập SRT lại vào engine. [Whisper.cpp](https://github.com/ggml-org/whisper.cpp)
- **Remotion Best Practices** và **Remotion Captions** là hai skill chính thức nên dùng khi cần graphic động hoặc caption tô sáng theo từ. Skills.sh ghi nhận khoảng 1 triệu và 532 nghìn lượt cài tương ứng tại thời điểm tra cứu. Cài trong project Remotion khi cần bằng `pnpm dlx skills add remotion-dev/skills --skill remotion-best-practices --skill remotion-captions`. [Remotion Best Practices](https://www.skills.sh/remotion-dev/skills/remotion-best-practices) · [Remotion Captions](https://www.skills.sh/remotion-dev/skills/remotion-captions)

Khi dựng trong workspace này, dùng skill sản xuất chung cùng skill của kênh. [Sản xuất TikTok](../skills/tiktok-video-production/SKILL.md) · [tri-lowtech](../skills/tri-lowtech-editing/SKILL.md) · [U40](../skills/u40saphuu-editing/SKILL.md) · [Vợ Chồng Con Hậu](../skills/vochongconhau-editing/SKILL.md)
