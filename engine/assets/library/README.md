# Kho dựng phim

**[Mở kho nghe thử trên máy](index.html)** · [Báo cáo các bản TikTok cũ](audit-tiktok-2026-12-13.md) · [Nguồn và mã kiểm tra](catalog.json)

Chọn loại tài nguyên rồi tìm theo cảnh, ví dụ `mo hop`, `tiếng giấy`, `du lịch`, `giao diện`, `mũi tên` hoặc `chuyển cảnh`. Bấm **Nguồn** để xem tác giả, bấm nhãn **CC0** hoặc **Mixkit** để xem điều khoản. Trang nghe thử và tìm trong kho chạy offline. Cần mạng khi tra nguồn hoặc mở liên kết nền tảng.

## Chọn nhanh theo cảnh

| Cảnh | Nhạc gợi ý | Tiếng và hình |
| --- | --- | --- |
| Mở hộp, review | [Happier Tune](music/happier-tune.mp3) | [Tiếng giấy](sfx/foley-paper-01.wav) hoặc [mở hộp gỗ](sfx/foley-wooded-box-open.wav) nếu khớp thao tác |
| Hướng dẫn, phần mềm | [Chill Lofi Loop](music/chill-lofi-loop.wav) | [Click](sfx/ui-click-001.wav), [dấu tích](graphic/icon-checkmark.png) |
| Vlog, du lịch | [Sunset Plains](music/sunset-plains.wav) | [Nền rừng](ambience/forest-ambience.mp3) hoặc [sóng nước](ambience/vistula-river.mp3) |
| Montage, trước và sau | [Funked Up](music/funked-up.mp3) | [Tiếng lướt](sfx/swish-swish-1.wav), [tia sáng](graphic/particle-star-01.png) |
| Phỏng vấn hoặc thử tiếng thiết bị | Ưu tiên lời thoại và tiếng thật | Hạ hoặc bỏ nhạc, tránh đè tiếng thao tác bằng Foley |

Trong CapCut hoặc After Effects, nhập WAV, MP3 và PNG từ [nhạc](music/), [SFX](sfx/), [tiếng nền](ambience/) và [đồ họa](graphic/). Trong 154 PNG mới có 79 icon trong suốt và 75 particle nền đen. Engine tự tách nền khi render. Trong ứng dụng khác, chọn chế độ hòa trộn Screen cho particle. Sao chép nguyên thư mục của từng [mẫu After Effects](after-effects/) sang thư mục dựng trước khi sửa. Thay footage mẫu và kiểm tra tiếng đi kèm. Ba project đã được kiểm tra chữ ký tệp và giải mã phần media phụ. Chưa mở project trong After Effects trên máy này.

## Nguồn và phạm vi sử dụng

Đợt đầu ngày 13/12/2026 bổ sung 386 mục. [Bảng nguồn và danh sách nhạc bổ sung](music-2026-12-13.md) ghi riêng đợt mở rộng. Sáu bản TikTok Studio cũ chỉ dùng để đối chiếu.

- Đợt đầu có 19 bản nhạc, 208 hiệu ứng, 2 nền môi trường và 154 PNG do người đăng công bố theo [CC0](https://creativecommons.org/publicdomain/zero/1.0/). [Ví dụ bộ nhạc](https://opengameart.org/content/lo-fi-and-chill-collection) · [Ví dụ âm giao diện](https://opengameart.org/content/interface-sounds) · [Giấy phép đi kèm](licenses/). CC0 cho phép dùng thương mại trong phạm vi quyền của bên công bố. Kiểm tra thêm quyền của bên thứ ba nếu có. Giữ nguồn để đối chiếu khi phát sinh khiếu nại.
- Ba project dùng [Mixkit Video Templates Free License](https://mixkit.co/license/#videoTemplateFree). Các bản có sẵn trong kho audio cũ theo điều khoản riêng cho [nhạc](https://mixkit.co/license/modal/musicFree/) và [hiệu ứng](https://mixkit.co/license/modal/sfxFree/). Dùng trong sản phẩm dựng, giữ tệp stock nội bộ, tránh phân phối riêng tệp mẫu hoặc thành phần đi kèm.
- Mục CapCut lưu các liên kết mở mẫu chính chủ. Khi dùng trong ứng dụng, kiểm tra từng thành phần, nhạc, phạm vi thương mại, thời hạn, thị trường và nền tảng đăng. [Thư viện CapCut](https://www.capcut.com/explore/for-commercial-use) · [Điều khoản tài nguyên](https://article.capcut.com/clause/material-license-agreement)
- [TikTok VN](cml-vn-2026-12-13.json) lưu tên, tác giả, ID và thời lượng của 863 ID từ bảng chung và 11 bộ lọc thể loại trong 30 ngày, tra qua Discovery của kênh Tri Lowtech. Dữ liệu này giúp tìm lại bài trong ứng dụng. Đối chiếu đúng bản ghi và quyền vào thời điểm sử dụng. Không lấy tên trùng làm bằng chứng cấp phép cho file tải từ nơi khác.

Trong `catalog.json`, mỗi mục có đường dẫn tương đối từ `engine/assets`, mã SHA-256 và nhóm nguồn. Tệp tải mới có URL, tác giả, giấy phép và mã gói gốc ở `groups`. Các bản OGG được giải mã thành WAV PCM 48 kHz, giữ cả mã nội dung gốc và mã tệp dùng dựng. Ghi chú nội bộ của các bản cũ nằm ở [audio](../audio/README.md) và [studio](../studio/README.md).

## AI chọn theo cảnh

Bản dựng mới qua `direct` hoặc `studio` tự bật `auto_assets`. Không cần thay file cũ. Engine dùng ghi chú của **take được chọn**, thể loại video, mức chuyển động đo từ khung hình, thời lượng cảnh, vai trò âm thanh, nhịp ước tính và độ nổi của tiếng nhạc. Quét bản đã xuất bằng `screen` để rà lại phần tiếng thử. Tệp `direction-vNN.json` lưu đề xuất, nguồn, mã bài, mốc vào, quyết định theo cảnh và các hiệu ứng thực sự được trộn.

| Tùy chọn trong brief, deck hoặc card | Xử lý |
| --- | --- |
| `"auto_assets": true` | Chọn bài theo phần lớn thời lượng của nhóm cảnh. Giữ mạch khi cắt nhanh. Có thể đổi nhạc khi chuyển sang cảnh khác chủ đề dài ít nhất 6 giây sau ít nhất 12 giây nhạc. |
| `"auto_assets": {"music":"continuous"}` | Giữ một bài và tự thay đổi mức nhạc. |
| `"auto_assets": {"music":"scene"}` | Đổi bài khi phong cách cảnh thay đổi. Hợp cho các chương rõ ràng. |
| `"auto_assets": {"music":"cml"}` | Bỏ nhạc nền tự động, đưa tối đa 3 gợi ý TikTok VN phù hợp thời lượng vào `auto_assets.cml`. Chọn lại trong ứng dụng khi đăng. |
| `"auto_assets": {"music":"off","sfx":false,"graphics":false}` | Tắt từng loại độc lập. Các cue đặt tay vẫn được giữ. Bỏ `music` chỉ định trước khi chọn off hay cml. |
| `"auto_assets": {"style":"synthwave","variant":"rgb-02"}` | Ưu tiên một thể loại, đổi seed để thử bài khác. Xem danh sách thể loại ở [bảng nhạc](music-2026-12-13.md). |
| `"auto_assets": false` | Giữ quy trình trước đây. `creative_direction` vẫn xử lý các chuyển cảnh của nó nếu được bật. |

- Agent ghi chú ý định âm nhạc bằng `"music_style":"acoustic"` ở beat cần đổi không khí. Chỉ dùng ghi chú hình ảnh đã kiểm tra với `reviewed: true` để đề xuất động tác, hiệu ứng hoặc icon. Không chọn khi chỉ thấy tên file. Khi có `frame_edit` hoặc `evidence_time`, dùng mốc đó. Khi thiếu, dùng mốc gợi ý gần đầu cảnh và rà thủ công. Đỉnh âm thanh gần mốc trong khoảng 120 ms có thể dùng để canh tiếng.
- Ưu tiên thao tác thật. Đoạn `audio_role: "proof"` tự tắt nhạc và bỏ hiệu ứng tự sinh. Với `speech` hạ nền. Với `product` chỉ cho thêm cue tự động nếu nguồn không có tiếng đáng kể. Tránh ghép tiếng giả lên lời và tiếng sản phẩm. Vẫn cần kiểm tra các lớp trộn sẵn. Khi có voice-over, nhạc tự hạ theo tín hiệu lời.
- Icon xét các góc trong vùng an toàn, tránh chủ thể được đánh dấu, vùng làm mờ sau crop và khung chữ. Bỏ qua nếu không đủ chỗ. Tối đa 6 icon cho mỗi video, cách nhau ít nhất 5 giây. Kiểm tra ở cỡ điện thoại vì bố cục còn phụ thuộc footage thật.
- `music` chỉ định sẽ được giữ. Khi đổi bài, engine ghi các bài tiếp theo vào `music_changes` theo giây tuyệt đối của timeline, fade ở mối nối. `rights` rà tất cả các bài và `--clean-to` bỏ cả hai trường. Sau khi đổi thứ tự hoặc độ dài cảnh, chạy lại `direct` để tính các mốc chuyển bài mới.
- BPM và điểm vào ở trang nghe thử là số ước tính từ âm thanh. Nhạc ít trống có thể bị đo nhịp gấp đôi hoặc bằng nửa nhịp thực. Mục TikTok VN có bộ lọc thể loại và thời lượng riêng. Các gợi ý tại đó chỉ dùng để tra cứu trong ứng dụng.

## Đưa vào workflow

Trong trang nghe thử, **Chép JSON** tạo một đoạn để ghép vào brief, cut hoặc timeline. Nếu đã có danh sách SFX hay đồ họa, thêm phần tử vào danh sách hiện có. Chỉnh mốc giây theo cảnh thật.

```json
{
  "music": {"asset":"chill-lofi-loop","db":-26},
  "sfx": [{"asset":"ui-click-001","at":0.24,"db":-15}],
  "graphics": [{"asset":"icon-checkmark","start":0.24,"end":1.3,
                "x":0.8,"y":0.35,"width":0.14,"motion":"rise","opacity":0.9}]
}
```

`width` giới hạn kích thước theo cạnh ngắn khung hình. `x` và `y` chạy từ 0 đến 1 trên phần còn trống sau khi đặt PNG. `motion` nhận `still`, `rise` hoặc `slide`. Khi chọn SFX tự động bằng tag, engine ưu tiên bộ Studio rồi tìm hiệu ứng CC0 phù hợp. Nhạc tự động lấy từ Studio và các file CC0 đã phân tích. Có thể chỉ định `asset` để khóa bài cụ thể.

Từ thư mục gốc workspace, có thể tìm theo từ khóa hoặc giải mã kiểm tra lại cả kho.

```sh
sh engine/edit.sh library --kind music 'du lich'
sh engine/edit.sh library --kind sfx 'chuyển cảnh'
sh engine/edit.sh library --check
sh engine/edit.sh library --refresh
```

`--refresh` tạo lại trang HTML từ catalog và danh sách CML VN đã lưu mới nhất. Lệnh không tải thêm nhạc hay cấp quyền sử dụng tệp mới.

## Trước khi đăng TikTok

1. Với affiliate hoặc quảng bá, ưu tiên [Commercial Music Library](https://ads.tiktok.com/resources/help/article/commercial-music-library) đúng thị trường và loại bài. Nếu chọn trong TikTok, xuất riêng bản chỉ có thoại, SFX và tiếng hiện trường đã rà soát. Nếu dùng nhạc bên ngoài, lưu chứng từ quyền phù hợp và kiểm tra mục xác nhận sử dụng nhạc. [Hướng dẫn của TikTok](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/commercial-use-of-music-on-tiktok?lang=en)
2. Chạy `rights` trên timeline đúng phiên bản sẽ xuất. Ví dụ sau để rà một bản cũ. Hai lệnh cuối ghi tệp mới nếu tên còn trống. Chọn số phiên bản phù hợp với tập đang dựng.
   
   ```sh
   tap=tiktok/tri-lowtech/edits/ban-phim-ek398s/series/06-cum-so-tren-ban
   sh engine/edit.sh rights "$tap/timeline-v08.json"
   sh engine/edit.sh rights "$tap/timeline-v08.json" --report "$tap/rights-v08.json"
   sh engine/edit.sh rights "$tap/timeline-v08.json" --clean-to "$tap/timeline-v09.json"
   ```

3. `--clean-to` chỉ bỏ lớp `music`, giữ SFX, lời đọc và clip gốc. Render timeline mới và nghe trọn bản xuất, chú ý nhạc trong file đã trộn, quán cà phê, TV, màn hình và loa. Nếu đăng qua `publish-pack`, cập nhật cut và series sang phiên bản đã duyệt vì lệnh này dựng lại timeline từ cut.
4. `rights --strict` báo lỗi nếu nhạc hoặc SFX còn cần xác minh. `publish-pack` lưu `audio_sources` cho bài mới và nháp, dừng nếu tệp thiếu, đổi nội dung, khớp bản TikTok Studio hoặc nhạc nền chưa rõ nguồn. SFX chưa rõ nguồn được cảnh báo để nghe và kiểm tra. Phần lời đọc và tiếng máy quay cần rà thủ công. Việc đối chiếu SHA-256 không nhận diện nhạc trong bản phối hoặc tệp chuyển mã, cũng không kiểm tra bản MP4 đã xuất có đúng nhạc của timeline hay không.
5. Nếu bài bị tắt tiếng, xem **View details** để xác định lý do. Dùng tùy chọn thay âm thanh nếu có, hoặc gửi chứng từ nếu TikTok có hướng khiếu nại phù hợp. [Hỗ trợ âm thanh bị gỡ](https://support.tiktok.com/en/log-in-troubleshoot/troubleshooting/a-sound-was-removed-from-my-video)

Với âm thanh mới từ ngoài kho, lưu bằng chứng thật cạnh tệp. Ví dụ cho `bed.wav`, dùng `shasum -a 256 bed.wav` rồi điền `bed.wav.rights.json` theo mẫu dưới đây. Chỉ khai báo phạm vi đã xác nhận. Engine kiểm tra mã tệp, nền tảng và sự hiện diện của chứng từ. Người đăng cần đối chiếu nội dung, thời hạn và phạm vi quyền.

```json
{
  "source": "URL nguồn hoặc người cấp phép",
  "license": "Tên giấy phép thực tế",
  "platforms": ["tiktok"],
  "commercial": true,
  "sha256": "mã SHA-256 của bed.wav",
  "evidence": "chung-tu.pdf"
}
```
