# Studio Originals

Kho gồm 4 bản nhạc, 12 hiệu ứng âm thanh, 2 nền không gian, 3 lớp đồ họa trong suốt và 4 chất liệu nhãn. Âm thanh được tổng hợp từ dao động, nhiễu có seed và nhạc phổ trong workspace. Đồ họa và chất liệu được vẽ bằng mã. [Nghe thử 15 âm thanh · 43 giây](sampler.m4a) · [Xem đồ họa](guide-sheet.jpg) · [Xem texture và nhãn thực tế](texture-sheet.jpg) · [Catalog và tag](catalog.json)

## Nghe và chọn theo cảnh

| Mốc nghe thử | Asset | Khi dùng |
| --- | --- | --- |
| 00:00 | Desk Grid · 96 BPM | Thử khoảng bàn, mở phụ kiện, ráp đồ. Nhịp trầm và piano điện chừa chỗ cho lời |
| 00:07 | Signal Path · 104 BPM | Giới thiệu một tính năng, chuyển từ overview sang thao tác màn hình |
| 00:14,5 | Late Platform · 88 BPM | Bước sang địa điểm khác, montage phố hoặc cảnh gia đình |
| 00:21,8 | Bốn dấu ngắn | Nhãn chiều ngang, trạng thái giao diện, chi tiết chất liệu, điểm kết thao tác |
| 00:26,6 | Ba chuyển cảnh | Lật chất liệu mềm, lia nhanh, chuyển sang góc chụp khác |
| 00:30,6 | Ba câu nhạc ngắn | Mở chương, chốt câu hoặc chuyển điểm đến |
| 00:35,5 | Hai nền không gian | B-roll phòng làm việc và hành trình. Chừa tiếng máy thật cho cảnh thử tiếng |

Mỗi track nhạc dài khoảng 41–44 giây, lưu ở dạng WAV stereo 48 kHz. Chọn một đoạn vừa với timeline và canh fade theo nhịp kết. Khoảng nhạc nền cho cảnh cần tiếng thật được xử lý bởi `design_sound`. Tất cả cue giả lập ở đây phục vụ dựng và dẫn mắt. Dùng tiếng camera khi chứng minh tiếng gõ hoặc âm của sản phẩm.

## Gọi từ brief hoặc terminal

Trong danh sách `effects` của cảnh, thêm `{"purpose":"detail","at":0.35,"asset_tags":["measure"],"audio":true}`. Engine chọn `caliper-index`, đọc thời điểm âm mạnh và canh vào mốc hình, đồng thời áp dụng giới hạn số cue và né cảnh thử tiếng. Để chỉ định đúng phiên bản đã duyệt, dùng `"asset":"caliper-index"`.

Tìm đường dẫn nhạc, SFX hoặc graphic theo tag từ thư mục workspace.

```sh
python3 engine/studio_assets.py music desk space --channel tri-lowtech
python3 engine/studio_assets.py sfx route location --channel vochongconhau --purpose transition
python3 engine/studio_assets.py graphic measure width
python3 engine/studio_assets.py texture assembly setup --channel tri-lowtech
python3 engine/studio_assets.py texture paper --channel tri-lowtech --variant tap-03/chi-tiet
```

## Canh guide sau khi crop

Dùng lớp `span` để đánh dấu hai đầu một vật tĩnh, `focus` cho chi tiết đứng yên, `compare` cho vạch chia giữa hai hình đã canh. Tạo PNG riêng trong thư mục chỉnh sửa của tập với `--box X Y W H` theo tỷ lệ khung cuối, gốc trên trái. Gắn PNG bằng `graphics` trong cut và chốt thời lượng hiển thị. Với chủ thể di chuyển, dùng `pointer.track`.

```sh
python3 engine/assets/studio/guides.py span /tmp/desk-width.png --box 0.18 0.52 0.54 0.022
```

Các PNG mẫu có khung 1080 × 1920, nền alpha và viền tối để thấy nét trên vùng sáng. WAV và PNG đã sẵn sàng để dùng lại. Khi cần tái tạo âm thanh, chạy [build.py](build.py) với Python có NumPy. [Bộ tạo guide](guides.py)

## Chất liệu nhãn theo cảnh

Đưa PNG đã chọn vào trường `texture` của cue `style: "paper"`. Renderer lấy vùng giữa ảnh theo tỉ lệ của nhãn và hòa chất liệu ở mức 28% dưới chữ. Khi nhiều lựa chọn cùng điểm, truyền `--variant` với một mã tập hoặc cảnh cố định để lần dựng sau chọn lại cùng asset.

| Asset | Tag gợi ý | Cảnh thích hợp |
| --- | --- | --- |
| `signal-grid` | `tutorial`, `interface` | Tên mục cài đặt hoặc bước ghép thiết bị |
| `bench-ticks` | `assembly`, `measure` | Ghi chú dụng cụ, vị trí bắt vít hoặc kích thước |
| `kraft-fibre` | `unboxing`, `packaging` | Mở lớp gói, phân biệt vật liệu |
| `brushed-alloy` | `comparison`, `finish` | So sánh hai bề mặt hoàn thiện |

Tạo lại PNG và bảng mẫu trên macOS bằng `swift engine/assets/studio/textures.swift`. Có thể thêm thư mục đích để xuất một bản riêng. Bảng mẫu dùng chính renderer caption của engine. [Công thức chất liệu](textures.swift)

## Âm thanh theo chất liệu hình

[Felt Workbench](music/felt-workbench.wav) là vòng nhạc 48 giây ở 90 BPM, có đoạn phối thưa từ 21,33 đến 32 giây. [Paper Edge Swish](sfx/paper-edge-swish.wav) đạt điểm nhấn quanh 0,15 giây, [Split Slide Tick](sfx/split-slide-tick.wav) quanh 0,17 giây. Khi dùng hai tiếng này cho chuyển cảnh, engine đo điểm nhấn và canh vào giữa chuyển động. Cả ba WAV dùng stereo 48 kHz. [Mã tổng hợp gốc](material_score.py)
