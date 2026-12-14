# Thư viện âm thanh hậu kỳ

**[Mở kho nghe thử](../library/index.html)** · [Kiểm tra quyền và lưu bản dự phòng](../library/README.md) · [Rà các timeline TikTok cũ](../library/audit-tiktok-2026-12-13.md)

Các tệp trong thư viện dùng chung cho ba kênh. Chọn nhạc theo nhịp dựng của tập, rồi nghe lại với tiếng hiện trường. Ưu tiên hiệu ứng khớp thao tác như lật giấy, gắn linh kiện, mở hộp hoặc đặt đồ xuống.

## Tài sản tự tạo trong workspace

Bộ Studio Originals bổ sung nhạc nền, cue mở chương, dấu chỉ kích thước và nền không gian cho ba kênh. [Nghe sampler 43 giây](../studio/sampler.m4a) · [Chọn asset theo ý dựng](../studio/README.md)

## Nguồn âm thanh trên TikTok

- Tìm nhạc và âm thanh cho các tập mới trong TikTok Studio. Khi chốt bài, lưu tên track, link và đoạn sẽ dùng để dễ tìm lại. [TikTok Studio Sound Library](https://www.tiktok.com/tiktokstudio/sound-library)
- Với video affiliate, ưu tiên bài có trong Commercial Music Library cho thị trường đăng. Khi dùng lại trên nền tảng khác, kiểm tra quyền của bài cho nền tảng đó. [Hướng dẫn sử dụng nhạc thương mại của TikTok](https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/commercial-use-of-music-on-tiktok)

## Đưa âm thanh vào engine

Chạy từ thư mục gốc workspace. Với link HTTPS trỏ tới tệp âm thanh, `fetch` lưu thẳng vào `engine/assets/audio/<category>/<source>/`. Dùng `--name` khi đường dẫn tải thiếu tên có đuôi tệp.

```sh
sh engine/edit.sh audio fetch '<link HTTPS tới tệp WAV>' --category sfx --source mixkit --name 'click.wav'
```

Khi đã xác nhận quyền tải, dùng `import` để sao chép đúng tên tệp trong Downloads. Có thể đổi thư mục bằng `--from-dir`. Lưu chứng từ bên cạnh bản dùng dựng và chạy `rights` với timeline đã chốt. Lệnh nhập chỉ kiểm tra định dạng và tránh ghi đè.

```sh
sh engine/edit.sh audio import --source local-recording --category sfx --wait 120 'click.wav'
```

## Nhạc TikTok Studio cũ chỉ để tra cứu

Sáu tệp dưới đây được giữ nguyên để còn mở được project cũ. Engine loại chúng khỏi gợi ý nhạc và chặn đóng gói bài mới nếu vẫn nhận ra bản tải cũ. Tra lại đúng ID, bản ghi, vùng đăng và loại bài trong [Commercial Music Library](https://ads.tiktok.com/resources/help/article/commercial-music-library) khi đăng. Nếu cần ghép trực tiếp hoặc đăng chéo, chọn bản đã có quyền phù hợp cho từng nền tảng trong [kho dùng chung](../library/index.html).

| Track | Thời lượng | Thử ở cảnh |
| --- | ---: | --- |
| [Countless](<music/tiktok-studio/Countless.mp4>) · Official Sound Studio | 1:15 | Review có lời, giải thích món đồ hợp với ai |
| [Hazy Memories (Lofi)](<music/tiktok-studio/Hazy Memories (Lofi).mp4>) · Muspace Lofi | 0:59 | Cảnh cận chất liệu, test tại bàn, demo chậm |
| [Afternoon in Sicily (Lofi)](<music/tiktok-studio/Afternoon in Sicily (Lofi).mp4>) · Muspace Lofi | 1:37 | Setup ánh sáng ấm, reveal đồ gỗ hoặc phụ kiện bàn |
| [Funk Wire](<music/tiktok-studio/Funk Wire.mp4>) · Bass Echo Jazz Rap Sax | 0:46 | Mở hộp, bày linh kiện, ráp theo nhịp |
| [Bass Ignition](<music/tiktok-studio/Bass Ignition.mp4>) · Retro Gadget | 0:54 | Mở clip bằng cảnh cắm, bật hoặc test nhanh |
| [Digital Horizon](<music/tiktok-studio/Digital Horizon.mp4>) · Blinking Frog Blast | 0:43 | Reveal setup high-tech, cảnh chuyển từ trước sang sau |

Studio chỉ hiện nút **Favorites** cho các hiệu ứng sau. Dùng tên và tác giả để tìm lại trong TikTok. Khi cần trộn trực tiếp vào timeline, chọn SFX cục bộ ở mục dưới hoặc tiếng thu tại hiện trường.

| Hiệu ứng đã lưu | Tác giả | Điểm đặt |
| --- | --- | --- |
| `Mouse click sound` | moromi | Click giao diện, chọn preset |
| `PC typing keyboard Kacha` | Gloveity | Một cú gõ ngắn trên hình bàn phím. Clip test tiếng phím dùng âm thu thật |
| `Pong (sound effects such as pop-ups and telops)` | Y8MD | Caption chỉ thông số hoặc chốt một kết quả |
| `The muffled "whoosh" sound used to change scenes(1576257)` | AMAGURINEKO | Lia qua mặt bàn hoặc chuyển sang góc sau khi hoàn thiện |
| `click (camera shutter sound single shot)(1111055)` | LEOPARD | Dừng hình ngắn ở chi tiết hoặc trước/sau |

## Nhạc nền

| Track | Dùng khi | Nguồn |
| --- | --- | --- |
| [Gimme that Groove!](music/mixkit-gimme-that-groove-872.mp3) · Michael Ramir C. | Review, lắp ráp và montage cần bass, trống rõ nhịp | [Mixkit Funk](https://mixkit.co/free-stock-music/funk/) |
| [Hazy After Hours](music/mixkit-hazy-after-hours-132.mp3) · Alejandro Magaña | Cảnh setup high-tech, B-roll bàn phím, đèn hoặc quay màn hình | [Mixkit Sound Effects Music](https://mixkit.co/free-stock-music/instrument/sound-effects/) |
| [Walking in the Park](music/mixkit-walking-in-the-park-529.mp3) · Diego Nava | Vlog dạo phố, cảnh di chuyển, đoạn đi chơi nhẹ nhàng | [Mixkit Acoustic](https://mixkit.co/free-stock-music/acoustic/) |

## Foley, giao diện và ambience

| Âm thanh | Dùng khi | Nguồn |
| --- | --- | --- |
| [Paper quick movement](sfx/mixkit-paper-quick-movement-2380.wav) | Mở tờ hướng dẫn, chạm giấy gói | [Mixkit Paper](https://mixkit.co/free-sound-effects/paper/) |
| [Small wood plank pile drop](sfx/mixkit-small-wood-plank-pile-drop-3141.wav) | Các miếng gỗ va nhau, bày linh kiện | [Mixkit Wood](https://mixkit.co/free-sound-effects/wood/) |
| [Wood hammer put down](sfx/mixkit-wood-hammer-put-down-837.wav) | Một tiếng cộc ngắn khi đồ chạm mặt bàn | [Mixkit Tools](https://mixkit.co/free-sound-effects/tools/) |
| [Mechanical tool click](sfx/mixkit-mechanical-tool-click-1131.wav) | Có nhiều tiếng riêng để cắt lúc lắp khớp hoặc siết dụng cụ | [Mixkit Tools](https://mixkit.co/free-sound-effects/tools/) |
| [Modern technology select](sfx/mixkit-modern-technology-select-3124.wav) | Nhấn nút, chuyển tab, hiện trạng thái trong clip công nghệ | [Mixkit Click](https://mixkit.co/free-sound-effects/click/) |
| [Fast small sweep transition](sfx/mixkit-fast-small-sweep-transition-166.wav) | Chuyển từ thao tác sang cảnh kết quả | [Mixkit Transition](https://mixkit.co/free-sound-effects/transition/) |
| [Morning birds](ambience/mixkit-morning-birds-2472.m4a) | Lớp nền ngoài trời buổi sáng. Bản AAC nhẹ để dùng lại | [Mixkit Nature](https://mixkit.co/free-sound-effects/nature/) |

Nguồn tải là Mixkit. Tra điều khoản cho từng loại trước khi dùng ở nơi đăng mới. [Giấy phép nhạc](https://mixkit.co/license/modal/musicFree/) · [Giấy phép SFX](https://mixkit.co/license/)
