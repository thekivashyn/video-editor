# Góc máy, ánh sáng và hoàn thiện hình

## Shot list nhanh

Chọn góc theo điều cần chứng minh. Với động tác quan trọng, quay đủ lúc chuẩn bị, chạm và kết quả để có điểm nối. Giữ thêm khoảng một nhịp ở hai đầu cảnh khi có thể.

| Góc | Khi dùng |
| --- | --- |
| Toàn hoặc 3/4 | Đặt sản phẩm vào bối cảnh, thấy tỷ lệ và chỗ đặt thật. Hợp cảnh mở bằng kết quả hoặc cảnh kết. |
| Top-down | Thấy bố cục linh kiện, vị trí lỗ và trình tự tay ráp. Chừa chỗ cho tay di chuyển. |
| Cận ngang hoặc chéo 45° | Thấy độ dày, vân, lực chạm và mặt tiếp xúc. Ưu tiên đưa máy gần và kiểm tra điểm nét. |
| Qua vai hoặc POV | Giữ hướng thao tác tự nhiên khi cắm, bấm, đặt đồ hoặc mở ứng dụng. |
| Góc người và cảnh nối | Thấy phản ứng, vị trí hoặc hướng di chuyển. Với hội thoại và hành động nối góc, giữ hướng nhìn và hướng chuyển động nhất quán. |

Tập lắp bàn là ví dụ cho bộ cảnh đủ thông tin gồm bàn hoàn thiện, top-down các mảnh, cận vặn mặt tròn, một cú lật thấy trọn chuyển động và góc đặt cạnh màn hình. [Adobe – Shot list](https://www.adobe.com/creativecloud/video/discover/shot-list.html) · [Adobe – Nối góc máy](https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/sequence-shot.html)

## Khi quay

- Quay dọc theo khung bàn giao. Chừa không gian cho chữ và controls. Với hình sản phẩm, bắt đầu bằng camera chính 1x nếu phù hợp, giữ máy ổn định và tránh để màn hình sáng lấn điểm nhìn.
- Dùng một nguồn sáng chính mềm, cùng tông với ánh sáng trên chủ thể. Cho đèn RGB rọi nền. Khi đổi setup, quay một khung giấy trắng hoặc thẻ xám dưới đúng nguồn sáng để đối màu về sau. Nếu thấy LED hoặc màn hình có sọc, thử lại exposure hoặc shutter và xem clip test trước khi quay cả loạt.
- Khoá AE/AF khi khoảng cách chủ thể ổn định. Bật **Lock White Balance** trong phần Record Video nếu máy có tùy chọn. Nếu cần khóa shutter, ISO và tint riêng, dùng chế độ tay của Blackmagic Camera. Giữ một cấu hình nhất quán cho các góc cùng setup. [Apple – Khóa nét và phơi sáng](https://support.apple.com/en-ge/guide/iphone/-iph3dc593597/ios) · [Apple – Lock White Balance](https://support.apple.com/en-asia/guide/iphone/-iphc1827d32f/ios) · [Blackmagic Camera](https://www.blackmagicdesign.com/products/blackmagiccamera/techspecs)

## Khi nhận footage

1. Dùng `sh engine/edit.sh inspect <file>` để xem độ phân giải, fps, rotation, audio và color transfer. Chọn vài khung đầu, giữa và cuối mỗi setup. Chú ý đèn đổi màu, chọn sai ống kính do auto, nhòe do rung và lệch trục khi cắt.
2. Đưa HLG/PQ về SDR Rec.709 một lần bằng chuyển trực tiếp `intent=perceptual` của engine. Dùng cảnh tham chiếu đủ nét, da hoặc vật trung tính dưới cùng ánh sáng. Cân exposure và trắng rồi match các góc liền kề. Khi vùng sáng bị bệt, dùng `sh engine/edit.sh highlights <mp4> <mốc-giây>` trên cùng khung của các bản xuất và nhìn chi tiết bên trong vùng sáng, ví dụ nét chữ trên giấy. Xem waveform để kiểm vùng sáng và tối, RGB Parade để dò ám trên vùng trung tính, vectorscope để so độ bão hòa. [Apple – Color Conform](https://images.apple.com/final-cut-pro/docs/HDR_WideColor.pdf#page=11) · [Adobe – Video scopes](https://helpx.adobe.com/premiere/desktop/correct-color/color-mode-fundamentals/working-with-video-scopes.html)
3. Chỉ sau khi match, tinh chỉnh look theo kênh. Với ánh RGB đổi theo thời gian, chọn đoạn ổn định hoặc giảm đúng dải màu đang lấn. So màu sản phẩm với nguồn tham chiếu đáng tin. Chỉ thêm denoise, sharpen hoặc stabilization khi nhìn thấy lợi ích ở cỡ xuất. Soát viền giả, mất vân, rung nền và vùng crop sau xử lý. [Adobe – Cân màu giữa các cảnh](https://www.adobe.com/learn/premiere-pro/web/color-correction-techniques) · [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)
