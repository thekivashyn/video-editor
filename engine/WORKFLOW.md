# Dựng theo nội dung và khung xuất

[Cân sáng, phóng thao tác, cân âm và so hai phiên bản](HAU-KY.md) · [Phòng hậu kỳ](../local/post-production/edits/2026-12-14/compare-v01.html)

[Mở bàn so sánh Ô Trấn](../local/vochongconhau/edits/o-tran-da-khung/desk-v01.html) · [Xem brief 4 cảnh](../local/vochongconhau/edits/o-tran-da-khung/brief-v01.json) · [Dựng TikTok và series sản phẩm](README.md)

## Chọn âm thanh và đồ họa

Bản mới của `direct` và `studio` tự chọn nhạc, SFX và PNG. Trong `direction-vNN.json`, xem `auto_assets.scenes` và `sound.effects` để rà mốc hiệu ứng. [Đổi nhạc theo cảnh, dùng CML hoặc khóa bài](assets/library/README.md#ai-chọn-theo-cảnh)

Tra [kho chung](assets/library/index.html) theo cảnh. Ưu tiên lời thật ở phỏng vấn và đoạn thử thiết bị. Chọn nhạc theo nhịp và quyền sử dụng trên từng nền tảng. Dùng [quy trình rà nguồn](assets/library/README.md) với timeline đã chốt. Khi đăng chéo, giữ bản có thể thay nhạc mà vẫn còn lời và tiếng hiện trường.

## Chống rung và lọc gió

[Brief Ô Trấn v06](../tiktok/vochongconhau/edits/o-tran-ngay-dau/brief-v06.json) · [Xem và nghe trước/sau](../tiktok/vochongconhau/edits/o-tran-ngay-dau/compare-v06.html)

Với footage ngoài trời, đặt hai trường sau ở cấp cao nhất của brief.

```json
{
  "stabilize": "auto",
  "wind_filter": "auto"
}
```

Chạy lại `sh engine/edit.sh direct "$ep/brief-v01.json" "$ep/timeline-v02.json"` rồi `render` và `screen` như bình thường. Dùng số phiên bản mới. Mỗi trường nhận `"auto"`, `true` (đo rồi mới áp dụng) hoặc `false`. Brief cũ thiếu trường nào thì tính năng đó tắt. Trên Mac cần Command Line Tools để biên dịch bộ xử lý C++17 trong thư mục tạm. Xử lý cục bộ, giữ nguyên camera gốc.

### Hình

- Đặt `"stabilize": false` trên cảnh hoặc ứng viên để giữ chuyển động chủ ý. Sau khi chọn điểm cắt và tỷ lệ, engine đo hình ở tốc độ xuất, bù dịch ngang, dọc và góc xoay trước khi ghép chữ. Độ phóng cố định trong cảnh, cắt tối đa 6,6% tổng mỗi chiều. Ghi `focus_box` chính xác để bảo vệ chủ thể sát mép.
- Xem `shots[].stabilization` trong direction. Các trạng thái `steady`, `fast_pan`, `edge_subject`, `unreliable_motion` và `protected` giữ hình gốc. Cảnh màn hình, vùng che, chi tiết phóng, con trỏ bám vật và cảnh biểu diễn được bỏ qua. Mở hai đầu mỗi cảnh có `state: stabilized`, xem viền, khuôn mặt và chuyển động. Chống rung không khôi phục nét đã mất trong lúc máy di chuyển.
- Chạy lại `direct` nếu đổi nguồn, mốc in/out, zoom, tâm crop hoặc tỷ lệ. Đường bù lưu theo frame ở `clips[].stabilization.path` của timeline.

### Tiếng

- Tự đo lời trực tiếp (`dialogue` hoặc `audio_role: speech`) và từng `field_audio` có `role: speech`, kể cả câu kéo qua điểm cắt. Có thể đặt `"wind_filter": false` riêng cho một câu. Với tiếng hiện trường cần giảm ù, chủ động bật trên mục `ambience` đó. Nhạc, SFX, biểu diễn và tiếng sản phẩm cần kiểm chứng được giữ nguyên.
- Bộ lọc giảm dải trầm tùy sức gió trong từng cửa sổ khoảng 43 ms, dùng chung độ giảm cho hai kênh. Dải trên 600 Hz được giữ nguyên trong bộ lọc gió. `highpass` cố định của câu vẫn chạy sau bước này. Rà lại ngưỡng cũ nếu giọng bị mỏng. Thử 85–110 Hz cho giọng trầm rồi nghe bằng tai nghe.
- Xem `sound.shots[].wind` và `sound.field_audio[].wind` trong direction. `active_seconds` và `strong_seconds` ước lượng thời gian giảm dải trầm. Tiếng xe hoặc âm trầm khác cũng có thể kích hoạt bộ lọc. Với `field_checks`, máy so tiếng trên MP4 với bản ghi đã qua đúng chuỗi lọc. Nghe cả bản gốc và bản xuất ở cùng mức âm, nhất là từ đầu câu, lúc gió mạnh và khi gió dứt.

## Cắt theo phách và nối tiếng camera

[Bàn duyệt Ô Trấn](../local/vochongconhau/edits/o-tran-nhip/desk-v01.html) · [Brief đầy đủ](../local/vochongconhau/edits/o-tran-nhip/brief-v01.json) · [Báo cáo đối chiếu tiếng](../local/vochongconhau/edits/o-tran-nhip/audio-check-v01.json)

Đây là bản thử `local` dài 21,07 giây từ nguồn ngày 02/12/2026. Tiếng cười mở cảnh trước khi nhạc vào ở giây 3,5. Bảy cảnh tiếp theo đi qua 24 phách. Ở giây 8,47, câu “Ủa, anh tưởng em đi trước á” vào sớm hơn hình 0,16 giây và tiếp tục qua lần đổi cảnh sau.

### Chọn hình trước khi ghép nhạc

Trong `direct`, chỉ cho phép tự chọn điểm cắt sau khi đã xem trọn cửa sổ nguồn và ghi điều thấy được vào `evidence`. Đặt khối sau trong `beats` của brief.

```json
{
  "id": "den-long",
  "role": "broll",
  "purpose": "Đi qua dãy đèn lồng.",
  "smart_trim": {"beats": 3, "keep": [6.5, 7.1]},
  "mute_source": true,
  "candidates": [{
    "source": "IMG_2906.MOV", "in": 3.7, "out": 9.6,
    "reviewed": true, "evidence": "Hai người đi dưới hàng đèn."
  }]
}
```

- Chọn `{"duration": 2.2}` để giữ thời lượng theo giây hoặc `{"beats": 3}` để giữ theo phách. Engine so sánh độ nét, phơi sáng và độ ổn định ở 30 mẫu/giây, giữ nguyên tốc độ. Khoanh tối đa 90 giây mỗi ứng viên. Đoạn chọn phải dài ít nhất 0,3 giây. `keep` theo giây gốc, có thể đặt riêng trên từng ứng viên. Rà chủ thể và hướng chuyển động sau khi chọn.
- Chỉ dùng cho `broll` và `ambience`. Giữ mốc thủ công cho khẩu hình, thao tác, thử âm, màn hình, biểu diễn, vùng che và lớp đã căn theo động tác. Dùng `frame_edit` cho cảnh bám hành động. Khi chọn `mute_source`, nghe riêng phần tiếng sẽ mất trước khi duyệt.
- Xếp các cảnh theo phách thành một chuỗi liền. Chừa lời mở đầu bằng cảnh theo giây. Nhạc vào ở đầu chuỗi. Để chọn tự động, đặt `"auto_assets": {"style": "lofi"}`. Để khóa bài và phách đầu, đặt `"music": {"asset": "holizna-first-snow", "in": 23.35}`. Nghe lại đầu, giữa và cuối vì BPM là ước lượng. Có thể chỉnh `"rhythm": {"bpm": 82}`. Dùng một bài có nhịp đều, tránh đổi bài giữa chuỗi.
- Để ghép nhạc trong TikTok, bỏ `music` khỏi brief, đặt `"auto_assets": {"music": "cml"}` cùng `rhythm.bpm`. Bản xuất có mốc phách để căn khi ghép. Với bài affiliate, kiểm tra đúng bản ghi, quyền dùng cho nội dung thương mại và nhạc lọt vào mic tại địa điểm quay.

### Tách lời khỏi điểm cắt hình

Trong `field_audio` ở cấp brief, thêm từng đoạn đã nghe từ nguồn trong intake. Ví dụ sau dùng cảnh `cho-nhau` ở brief mẫu.

```json
{
  "source": "IMG_2907.MOV", "in": 18.39, "out": 21.65,
  "shot": "cho-nhau", "role": "speech", "lead": 0.16, "reviewed": true,
  "captions": [{"in": 18.58, "out": 20.82, "text": "Ủa, anh tưởng\nem đi trước á."}]
}
```

`at` là số giây tính từ đầu cảnh, mặc định bằng 0. `lead` kéo tiếng vào sớm. Điểm kết phụ thuộc độ dài bản ghi. Dùng `ambience` cho tiếng bước chân hoặc nước. Chỉ dùng `captions` với `speech`, theo giây nguồn. Một câu có thể chạy qua nhiều cảnh mà vẫn là một phụ đề SRT.

Trong thời gian này, tiếng camera của hình được thay bằng đoạn đã chọn. Đặt `mute_source: true` khi muốn tắt cả phần tiếng còn lại của cảnh minh họa. Các đoạn thay tiếng phải nằm trong video, không chồng nhau hay đè lời và tiếng thử cần giữ. Mỗi lần đổi thứ tự cảnh, chạy lại `direct` từ brief để tính lại mốc hình, tiếng, nhạc và chữ.

```sh
ep=local/vochongconhau/edits/o-tran-nhip
sh engine/edit.sh direct "$ep/brief-v01.json" "$ep/timeline-v02.json" --preview --desk "$ep/desk-v02.html"
```

Trong `direction-vNN.json`, xem `rhythm`, `trim_decision` của từng ứng viên và `sound.field_audio`. Trên bàn duyệt, bấm hàng phách và hàng tiếng để nghe lại. Lệnh `screen` so dạng sóng nguồn ở các đoạn rõ tiếng với âm thanh giải mã từ MP4, lưu trong `field_checks`. Nếu gặp `listen_to_field_audio`, nghe đối chiếu đầu câu, cuối câu và lúc chuyển hình. Điểm tương quan chỉ giúp xác định tiếng có mặt đúng lúc. Vẫn cần nghe trọn bản xuất để duyệt độ rõ lời, âm lượng và tiếng nền.

## Chọn cách dựng

Đọc yêu cầu về khán giả, điều cần thấy hoặc nghe, nơi phát, tỷ lệ và thời lượng trước khi chọn cảnh. Tách ba thông tin dưới đây.

- `platform` thuộc intake, quyết định thư mục và giới hạn. `tiktok` mặc định 9:16 và `direct` yêu cầu ít nhất 30 giây. `youtube` và `local` mặc định 16:9, có thể dựng từ một cảnh. Dùng `local` cho phim riêng, bản thử nhiều khung hoặc kênh chưa có hồ sơ.
- `profile` thuộc brief, quyết định ưu tiên khi chọn cảnh và phối tiếng. Khi bỏ trống, trên TikTok và YouTube, `tri-lowtech` dùng `product`, `u40saphuu` dùng `tutorial` và `vochongconhau` dùng `vlog`. Kênh khác dùng `product` cho TikTok và `freeform` cho YouTube. Dự án local mặc định `freeform`. Brief TikTok cũ mở bằng hook và có proof vẫn vào nhánh sản phẩm. Affiliate luôn cần `product`, ít nhất 30 giây, hồ sơ `research` và nguồn cho nhận định.
- `aspect` thuộc brief hoặc cut. Dùng `--aspects` khi cần cùng một đoạn dựng ở nhiều tỷ lệ. Đặt khung chính đầu tiên. Kiểm tra yêu cầu của nơi phát trước khi chọn khung phụ.

Chạy `sh engine/edit.sh profiles` hoặc `sh engine/edit.sh profiles --json` để lấy cấu hình trực tiếp từ engine.

| Profile | Cách dùng | Điểm cần rà |
| --- | --- | --- |
| `interview` | Phỏng vấn, podcast. Giữ lời gốc, hạ nhạc dưới câu nói | Nghe đủ đầu và cuối câu, kiểm tra khẩu hình |
| `vlog` | Du lịch, đời sống. Giữ tiếng hiện trường, ưu tiên nhịp chuyển động vừa phải | Gắn `role: "dialogue"` cho câu quan trọng |
| `documentary` | Phóng sự, phim tài liệu. Ưu tiên khung ít biến động và không gian | Dùng `min_hold` cho cảnh cần quan sát lâu |
| `tutorial` | Phần mềm, bài giảng. Giữ trọn màn hình, chấp nhận giao diện sáng có chi tiết | Rà vùng thao tác, cỡ chữ, thông tin cần che |
| `product` | Review, mở hộp, thử tiếng. Cần `question`, `takeaway` và nhịp hook, proof, close | Đối chiếu nhận định và [bằng chứng](README.md#chọn-cả-chuỗi-cảnh-từ-ghi-chú) |
| `action` | Thể thao. Ưu tiên cảnh có chuyển động rõ | Kiểm tra hướng, điểm chạm và lia máy |
| `montage` | Recap. Ưu tiên chuyển động vừa phải và hạ tiếng nền | Đặt nhạc có quyền dùng, so nhịp cắt với nhạc |
| `performance` | Sân khấu. Bảo vệ tiếng thật ở cảnh ambience, tắt nhạc lót trong đoạn này | So tiếng diễn với raw, tránh chồng hiệu ứng |
| `freeform` | Phim ngắn, video im lặng, bản dựng một cảnh | Đặt vai trò riêng cho từng cảnh cần giữ tiếng |

## Lấy nguồn một lần

Chạy từ gốc workspace. Ví dụ này tham chiếu thư mục raw cũ, giữ nguyên vị trí và tên máy quay. Với buổi mới nằm sẵn trong `local/<kênh>/raw/YYYY-MM-DD/`, bỏ `--source-dir`. Tên kênh và tập dùng chữ thường không dấu, số và dấu gạch ngang. Chạy lại intake cùng tập sẽ cập nhật danh sách nguồn của tập đó.

```sh
sh engine/edit.sh intake vochongconhau 2026-12-02 o-tran-da-khung \
  --platform local --source-dir youtube/vochongconhau/raw \
  --brief 'Ngày đầu từ sân bay tới Ô Trấn, giữ tiếng hiện trường và câu chuyện của hai người.'
```

Xem bảng hình trong `intake/`, dùng `scout` tìm mốc, xem lại clip và nghe tiếng thật. Ghi `source` theo đúng `file` trong intake, `in` và `out` tính bằng giây raw, `description` theo quan sát. Đặt `reviewed: false` cho đoạn chưa xác nhận. Gắn `focus_box` theo thứ tự trái, trên, rộng, cao trong khoảng 0–1 trên hình nguồn đã xoay. Chọn vùng chứa chủ thể trong suốt cảnh, kể cả khi chủ thể di chuyển.

## Dựng từ ghi chú đã rà

Nếu có sẵn danh sách cảnh, lưu brief cạnh thư mục `intake/`. Ví dụ này dùng bốn ghi chú cuối từ bộ Ô Trấn.

```json
{
  "intake": "intake/intake.json",
  "profile": "vlog",
  "aspect": "9:16",
  "title": "Ô Trấn khi lên đèn",
  "notes": "../../../../tiktok/vochongconhau/edits/o-tran-ngay-dau/scene-notes-v03.json",
  "order": [10, 11, 12, 13],
  "max_duration": 18
}
```

`order` đếm từ 1 theo vị trí trong tệp gốc. Bỏ `order` để lấy mọi ghi chú đã duyệt theo thứ tự ghi. Vai trò lấy từ `role`, kế đến từ tag như `dialogue`, `ambience`, `screen`, `demo`, `broll`, cuối cùng theo profile. Dùng `beats` thay cho `order` nếu cần tìm theo `queries`, so sánh nhiều take, đặt caption hoặc thêm chuyển cảnh. Với một beat, ghi `role` trực tiếp để đổi mặc định. [Ví dụ hoàn chỉnh](../local/vochongconhau/edits/o-tran-da-khung/brief-v01.json).

`min_duration` và `max_duration` đặt giới hạn cứng cho toàn tập. `target_duration` là mục tiêu mềm. `min_hold` và `max_hold` giới hạn riêng từng beat. Engine cộng số frame sau khi làm tròn từng đoạn. Nếu thiếu tổ hợp khả thi, rà lại mốc hoặc thêm cảnh thay thế. Engine giữ tối đa 128 phương án mỗi bước, ưu tiên tránh lặp raw rồi mới xét mục tiêu và điểm hình. Đọc `sequence.pruned` và `ranked_candidates` để kiểm tra lựa chọn.

## Cắt theo câu thoại

Chuẩn bị SRT UTF-8 đã nghe và soát theo **từng clip gốc**. Ví dụ dưới đây minh họa cách chọn câu 3 đến 5 từ tệp của một cuộc phỏng vấn. Thay tên tệp và số câu theo intake thực tế.

```json
{
  "intake": "intake/intake.json",
  "profile": "interview",
  "title": "Ký ức về chuyến đi",
  "aspect": "16:9",
  "transcripts": {"may-a.mov": "may-a.srt"},
  "subtitles": "both",
  "beats": [
    {"lines": {"source": "may-a.mov", "first": 3, "last": 5, "lead": 0.12, "tail": 0.18}}
  ]
}
```

Đếm theo thứ tự khối SRT từ 1. Bỏ `last` để lấy một câu. Hai khoảng đệm tính theo giây và được thu lại ở ranh giới câu liền kề. Trong một beat, chọn một cách xác định đoạn nguồn giữa `lines`, `queries` và `candidates`. Có thể xen các beat lời và hình bổ trợ.

Khi có `transcripts`, engine dịch mốc các câu nguyên vẹn sang timeline mới và ghi `subtitles-vNN.srt` cạnh timeline nếu còn câu. Mặc định `sidecar` chỉ ghi tệp rời. `both` thêm cả chữ vào hình. Các câu bị cắt ngang hoặc quá ngắn được liệt kê ở `transcript.omitted` và bàn duyệt. Nghe lại trước khi chỉnh mốc. Đo tín hiệu chỉ cho biết có âm thanh. Nội dung lời cần người soát. Engine chưa tự chép lời.

## So sánh nhiều khung

```sh
ep=local/vochongconhau/edits/o-tran-da-khung
sh engine/edit.sh direct "$ep/brief-v01.json" "$ep/timeline-v02.json" \
  --aspects 9:16 16:9 1:1 --preview --desk "$ep/desk-v02.html"
```

Engine chọn take theo khung đầu, khóa đoạn nguồn và lên bố cục lại ở mỗi khung sau. Mỗi bản có thư mục riêng như `16x9/` và hậu tố tập riêng khi xuất. Kế hoạch của mọi khung được kiểm tra trước khi bắt đầu render. Dùng `direct` không kèm `--preview`, `--render` và `--desk` để xem kế hoạch trước. Có thể dùng `render` tiếp cho từng timeline. Tăng phiên bản nếu đổi nội dung.

| Khung | Bản xem | Bản xuất |
| --- | --- | --- |
| 9:16 | 540 × 960 | 1080 × 1920 |
| 16:9 | 960 × 540 | 1920 × 1080 |
| 1:1 | 540 × 540 | 1080 × 1080 |
| 4:5 | 544 × 680 | 1080 × 1350 |
| 4:3 | 720 × 540 | 1440 × 1080 |
| 12:5 | 960 × 400 | 1920 × 800 |

Trong `direct`, `fit: "auto"` bám vùng `focus_box` khi vùng đó vừa khung. Khi thiếu dấu chủ thể và crop bỏ hơn 30% hình, engine giữ toàn cảnh. Vlog, action và montage dùng nền mờ cho trường hợp này. Màn hình mặc định giữ trọn UI. Đặt `crop`, `contain` hoặc `blur` nếu muốn chốt tay, dùng ba giá trị đã chốt này trong cut thủ công. Mặt nạ `screen_blur` che dữ liệu trên nguồn trước khi tạo nền. Nền mờ trang trí không thay cho mặt nạ che dữ liệu.

`safe_area` dùng trái, trên, rộng, cao theo khung xuất. Chữ và vùng tránh chủ thể được tính theo từng tỷ lệ. Kiểm tra riêng đồ họa PNG, tọa độ pointer, khung phóng chi tiết và vùng tránh tự đặt vì chúng tính trên bố cục sau crop. Nếu cần bố cục riêng, tách brief theo tỷ lệ và đối chiếu lại.

## Duyệt trước khi giao

Mở trang HTML tổng để phát một đường tiếng, nhảy theo cảnh hoặc dừng rồi dùng ← → so từng frame. Trên điện thoại, vuốt ngang để đổi bản. Chọn **Duyệt riêng** để ghi góp ý đúng timeline. Giữ nguyên vị trí tương đối của HTML và MP4. Trang duyệt chạy cục bộ.

Xem trọn từng bản, đối chiếu hình và tiếng với nguồn. Kiểm tra mọi cảnh báo của `screen` và `direction-vNN.json`. Khi chốt, dùng `--render` và chạy `sh engine/edit.sh qc <mp4> --aspect 16:9` với tỷ lệ tương ứng. Bàn giao ngày quay, tên tập, tên tệp, tỷ lệ, thời lượng và các điểm cần xác nhận. Đầu ra hiện tại là MP4 H.264/AAC 30 fps Rec.709 SDR.
