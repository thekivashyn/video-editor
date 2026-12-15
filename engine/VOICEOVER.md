# Lời review và voice-over cho Tri Lowtech

**[Mở bàn nghe 30 giọng và 60 mẫu](../tiktok/tri-lowtech/edits/voice-lab/index.html)**. Khi chưa chốt giọng và chưa được giao quyền chọn, đưa bàn nghe cho anh trước khi lồng tiếng. Có thể soạn lời và kiểm tra thời lượng trước. Sao và ghi chú lưu trong trình duyệt, không tự gửi vào chat. Để dùng cho tập này, anh chọn giọng rồi gửi mã hoặc sao chép lời nhắn. Khi đổi máy, mang theo HTML và dùng Xuất ghi chú rồi Nhập ghi chú.

[Chọn giọng](GIONG-NAM-VI.md) · [Bản lời EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc/voice-copy-v01.json) · [Cách giữ hình và tiếng thật](TRI-LOWTECH.md)

## Trước khi viết

Mỗi tập chốt một câu người mua đang phân vân. Chọn cảnh đủ trả lời rồi viết hai cách mở. Đọc lần một không nhìn hình để bỏ câu khó hiểu. Đọc lần hai khi xem hình để bỏ câu chỉ nhắc lại chữ. Nếu câu không cho người xem biết cần nghe gì, nhìn đâu hoặc tự kiểm tra ra sao, thử để trống.

| Nguồn đã rà | Ý dùng được | Cách chuyển thành lời mới |
| --- | --- | --- |
| [Vật Vờ Studio · bàn phím của từng thành viên](https://www.youtube.com/watch?v=3lmxwI9pE_0) | Phần mô tả đặt câu hỏi từ cách mỗi người dùng bàn phím. | Mở theo công việc. “Nhập số cả ngày mà bàn chỉ còn từng này chỗ, đặt chuột đâu?” Chỉ dùng khi có góc rộng. |
| [GEARVN · AKKO](https://www.youtube.com/watch?v=Dls5wy3AgoE) | Mục lục dành đoạn riêng ở 5 phút 34 giây cho tiếng phím. | “Bật tiếng lên nghe thử nha.” Ngừng đọc trước cú chạm. Giữ tiếng ngân rồi cho biết góc thu. |
| [Kim L trên Tinh tế · Keychron V1](https://tinhte.vn/thread/danh-gia-ban-phim-co-keychron-v1-sau-2-nam-su-dung.3796313/) | Bài viết chỉ ra một bất tiện theo công việc cần nhập số. | Chuyển từ lời khen chung sang điều kiện sử dụng. “Nếu hay nhập mã hàng, thử đưa tay từ cụm số qua chuột xem có vừa tầm không.” |
| [TikTok Creative Codes](https://ads.tiktok.com/business/library/Creative_Codes_ENG.pdf) | Cấu trúc mở, thân, kết và vai trò riêng của tiếng động, nhạc, lời. | Mở bằng một thắc mắc, thân cho thử, kết cho tự kiểm tra. Chọn một lời mời hành động. |

Phạm vi trên gồm tiêu đề, mô tả, mục lục công khai, bài viết và hướng dẫn. Không có dữ liệu giữ chân riêng của các kênh. Học cách đặt câu hỏi và tổ chức phép thử. Tự viết câu cho đúng món và đúng cảnh. Không lấy lời, âm thanh hay giọng của người làm kênh khác.

## Các kiểu câu để thử

| Dạng tập | Mở | Thân | Kết |
| --- | --- | --- | --- |
| Thử âm | “Cùng một bàn, nghe có khác không?” | Im khi gõ. Sau đó nói vị trí mic, bề mặt và thứ đã thay đổi. | “Giữ nguyên âm lượng, nghe lại xem bạn thích góc nào.” |
| Lắp ráp | “Cái chốt này, quay mặt nào lên?” | “Nhìn cái rãnh sát ngón tay nè.” Chừa tiếng khớp. | “Buông tay ra rồi nhìn lại khe này.” |
| Cổng cắm | “Cắm vô thì nhìn đâu để biết máy đã nhận?” | Chỉ cổng, sau đó chỉ đúng dấu hiệu trên máy quay. | “Thử lại với đúng sợi cáp bạn định dùng.” |
| Bố trí | “Đủ chỗ đặt phím rồi, còn chỗ rê chuột không?” | Cho tay rê hết khoảng trống trên mặt bàn. | “Lúc đo nhớ chừa cả đường tay mình rê qua nữa.” |
| Chọn phiên bản | “Hai hộp này khác nhau ở chữ nào?” | So hai nhãn rõ mã, chỉ nêu đặc điểm đã đối chiếu. | “Trước khi chọn, so dòng này với mã trong giỏ.” |

Mỗi câu trên là gợi ý biên tập, cần footage tương ứng. Bỏ câu tự nhận đã dùng lâu, mua bằng tiền cá nhân, lời hứa giá tốt nhất hoặc so sánh thiếu đối chứng. Thông số hãng cần dẫn nguồn trong cùng câu đọc. Với tên model dài, có thể để đúng mã trên hình rồi nói “bàn phím này” khi đã rõ chủ thể. Tránh đọc cả mã lẫn tên đầy đủ nhiều lần. Khi quá thời lượng, rút ý phụ trước, giữ điều kiện của kết luận.

## Chạy cục bộ

Lệnh dưới chỉ liệt kê và rà câu, không tạo âm thanh hoặc ghi vào dự án.

```sh
sh engine/edit.sh voices
ep=tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc
sh engine/edit.sh narrate "$ep/timeline-v02.json" "$ep/voice-copy-v01.json"
```

Có thể tạo bộ nghe thử bằng model đã có, chọn thư mục mới. Viết cách đọc số trong câu thử.

```sh
sh engine/edit.sh audition tiktok/tri-lowtech/edits/voice-lab/thu-v02 --text "Cùng một bàn, nghe có khác không?"
```

Khi chủ kênh yêu cầu lồng tiếng và đã chọn giọng, dùng đúng mã. Ví dụ với Adam bản Turbo và phiên bản còn trống.

```sh
sh engine/edit.sh narrate "$ep/timeline-v02.json" "$ep/voice-copy-v01.json" --code B13 --output "$ep/timeline-v03.json"
sh engine/edit.sh plan "$ep/timeline-v03.json"
```

`narrate` dùng timeline do `direct` hoặc `studio` tạo cùng báo cáo direction gốc của bản hình. Timeline mới ở cạnh bản cũ. Không dùng lại timeline đã có lớp lời đọc. Dự án mới tạo file kịch bản theo mẫu gọn sau.

```json
{
  "direction": "direction-v02.json",
  "hold_terms": ["Red Switch"],
  "pronounce": {"EK398S": "e ca ba chín tám ét"},
  "lines": [
    {"shot": "open", "copy": [
      {"form": "question", "text": "Cùng một bàn, nghe có khác không?"},
      {"form": "instruction", "text": "Nghe thử tiếng gõ nha."}
    ]},
    {"shot": "beat-05", "copy": [
      {"form": "observation", "evidence": ["trên thảm"], "text": "Phía dưới có lót thảm."}
    ]}
  ]
}
```

- Dùng ID `scene` theo thứ tự. Mỗi cảnh tối đa một câu hoặc cụm câu. Không liệt kê cảnh muốn im. So tên file, mốc cắt và `reviewed` với ứng viên từ direction. Cảnh thử tiếng, lời camera được bảo vệ, hoặc đoạn có `field_audio` loại speech được chừa nguyên.
- AI biên tập viết phương án dài và ngắn theo cảnh. Bộ chọn dựa vào `copy_desk`, dấu hiệu `evidence`, `claim` đúng cảnh, số liệu, từ tạm giữ, câu đã dùng và vai trò. Chỉ ghi `experience_confirmed: true` ở phương án khi anh đã xác nhận. Đây là kiểm tra theo quy tắc, chưa hiểu mọi ngụ ý, số viết bằng chữ hay câu tiếng lóng.
- `pronounce` chỉ thay cách đọc. Giữ chính tả gốc ở SRT. Nghe riêng mã máy, đơn vị, tên hãng. Nếu cách đọc chưa ổn thì sửa từ điển và dùng phiên bản mới.
- Khi có preset, engine đọc thử các câu đủ điều kiện rồi chọn theo thời lượng WAV thật. Chừa 120 ms đầu và 180 ms cuối cảnh. Nếu tất cả quá dài, dừng để rút lời. Giữ tốc độ model, không cắt đuôi. Các tệp trong `timeline-vNN-voice` gồm WAV đánh số, `requests.json`, `review.json` và `voice.srt`. Chỉ những WAV trỏ trong timeline mới được phối. SRT đi riêng, không tự ghi đè chữ cũ.
- Cả bốn bộ đã thử đọc offline. `sh engine/edit.sh voices` liệt kê mã. `--code` thay cho cặp `--model` và `--preset`. Các tên model nhận được là `nano`, `turbo`, `korva` và `supertonic`. Cố định mã trong `engine/voice_catalog.py`. Chỉ nạp một bộ trong mỗi tiến trình, đặt Hugging Face offline và tắt tải tự động của Korva và Supertonic.
- Tệp cục bộ nằm trong `engine/tools`. Turbo dùng ONNX FP32 và codec MOSS trong `vieneu-turbo/codec/hub`. Thư viện bổ sung nằm ở `voice-runtime`. Mỗi gói mới có `source.json` lưu revision, kích thước và mã băm từ kho. Các thư mục model và WAV chỉ có trên máy làm việc.
- Để đóng gói lại trang từ tám bộ WAV có sẵn, chạy `sh engine/edit.sh voice-gallery`. Lệnh thay trang `voice-lab/index.html`, giữ nguyên các WAV. Chép riêng HTML để nghe trên máy khác. Mẫu MP3 trên trang dùng để chọn giọng, timeline dùng WAV mới tạo từ lời của từng tập.
- Kiểm tra file đã phối ở loa điện thoại. Nhạc tự hạ khi có voice-over. Soát cả SFX, tiếng gốc không gắn cờ và phụ đề. Khi đổi bản cắt, làm lại lời theo bản hình mới. Chạy `rights --strict` và `screen` trên đúng bản. Dấu SHA giúp phát hiện WAV bị thay. Cần tự rà quyền, nhãn AI và giỏ hàng.

## Rút kinh nghiệm từ bài đã đăng

Chạy [post-insights](README.md#đọc-số-liệu-sau-đăng) với timeline đã đăng và snapshot thật. Mốc retention có giọng sẽ có `narration.text`, `preset`, `model` và `offset` tính từ đầu câu. Đọc cả mốc trước và sau câu đó. Nếu người xem rời trước cú gõ đầu, thử rút câu mở trong tập kế tiếp và giữ nguyên góc thử. Nếu rời ngay sau khi đã nghe đủ, xem phần kết có cung cấp điều kiện dùng hay chỉ lặp lại.

Lưu một dòng trong ghi chú tập gồm link bài, tuổi bài, câu đã dùng, mốc rời, bằng chứng và một thay đổi muốn thử. Khi làm tập kế tiếp, đọc lại ghi chú cùng loại sản phẩm và tạo thêm một phương án đối chứng. Không dùng lượt xem của hai bài khác chủ đề để kết luận giọng nào hay hơn. Đây là vòng phản hồi biên tập, không có tác vụ tự quét tài khoản hoặc huấn luyện model.
