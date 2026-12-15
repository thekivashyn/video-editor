# Tri Lowtech · Dựng từ phép thử

[Bàn duyệt EK398S](../tiktok/tri-lowtech/edits/ban-phim-ek398s/series/08-nghe-hai-goc/desk-v02.html) · [Story card đã chạy](../tiktok/tri-lowtech/edits/ban-phim-ek398s/studio-nghe-hai-goc-v02.json) · [Skill kênh](../skills/tri-lowtech-editing/SKILL.md)

## Dựng để người xem thấy kết quả

Đối chiếu ngày 15/12/2026. [TikTok Shop Việt Nam về nội dung rác](https://seller-vn.tiktok.com/university/essay?knowledge_id=804038757336849&lang=vi-VN) nêu rủi ro khi đăng hàng loạt clip gần giống nhau, chỉ quay tay cầm sản phẩm hoặc dùng lời chung chung mà thiếu góc nhìn riêng. [Quy định về chất lượng video bán hàng](https://seller-vn.tiktok.com/university/essay?knowledge_id=5393782430680848&lang=vi-VN) cũng lưu ý thông tin sai lệch, chẳng hạn minh họa khác mẫu gắn giỏ. Mỗi tập cần có lý do riêng để xem, một phép thử và kết luận vừa đủ với điều đã quay.

[TikTok for Business](https://ads.tiktok.com/resources/help/article/creative-best-practices?redirected=1) khuyên nêu ý chính trong 3 giây đầu và tập trung vào đoạn mở 6 giây đầu cho quảng cáo. Kênh dùng các mốc này để thử cách kể. TikTok không công bố điểm đậu hay tỷ lệ trùng nguồn an toàn. Không thêm đếm ngược giả, hứa kết quả ngoài footage, dùng tiếng giả trong phép thử hay đổi riêng crop, nhạc và chữ để tạo tập mới.

### Chọn một câu chuyện theo footage

| Khi có sẵn | Mở A và B | Thân bài và kết |
| --- | --- | --- |
| Sự cố có cách sửa | A cho thấy đèn tuột. B bắt đầu từ cận rãnh đế và câu “Vặn bên nào?” | Thấy rõ chiều xoay, buông tay và thử nghiêng. Chỉ nói về lần lắp này. |
| Tình huống đời thường | A bắt đầu từ động tác nhấc hộp trong cốp, cắt khớp tay sang bàn. B bắt đầu bằng món đồ nằm gọn trong tay. | Giữ bối cảnh riêng của anh, chỉ ra thao tác gấp cụ thể. Tránh để cảnh xe lấn át sản phẩm. |
| Thử âm | A nghe một nhịp gõ trước khi chữ xuất hiện. B thấy vị trí tay và mic rồi nghe cùng đoạn thử chung. | Dành chỗ cho đuôi âm, ghi điều kiện mặt bàn và khoảng cách nếu biết. Không suy ra dB từ hai góc thu. |
| Tìm chi tiết dễ bỏ sót | A rút đầu thu khỏi hốc. B cho thấy cạnh phím rồi hỏi “Cất đầu thu ở đâu?” | Trở lại góc rộng để tự tìm lại. Chỉ đọc nhãn thấy rõ, tách việc thấy chữ khỏi việc kiểm tra kết nối. |

Khi không có lời đọc, dùng một nhận xét gắn với hành động thật, ví dụ “Mình xoay ngược ở bước này” nếu đã xác minh. Không tự thêm trải nghiệm, giọng AI hoặc lời chứng thực. Mỗi cảnh sau phần mở cần làm rõ một bước, một điều kiện dùng, một khác biệt hoặc một hạn chế. Thiếu chất liệu cho 30 giây thì đổi câu hỏi hoặc tìm thêm thao tác. Đừng kéo dài cảnh trống.

### Lập kế hoạch và rà cả đợt

1. Trước khi dựng, gom đường dẫn các **timeline đã chọn** có cùng footage vào `previous_timelines` trong deck hoặc brief, tính tương đối từ file đó. Bỏ qua bản A/B bị loại, bản nháp và bản cũ của chính tập đang sửa. `studio` của Tri Lowtech mặc định lập kế hoạch theo thứ tự góc trong deck, nhớ cả hai mở và mọi cảnh thân của góc trước, rồi trả góc được hỏi lên đầu báo cáo. Đoạn đã giữ cho bản B có thể chưa hề lên sóng. Lịch sử ngoài deck chỉ gồm các file đã khai báo.
2. Với phiên bản mới, `story_edit` mặc định bật cho Tri Lowtech. `direct` ưu tiên take có 3 giây đầu ít lặp khi có lựa chọn và vẫn giữ các điều kiện về chứng cứ, tiếng, thời lượng. Đặt `allow_reuse` trên beat cần nhắc lại. Trong `copy` đưa ít nhất hai câu khác ý, nêu dấu hiệu thật bằng `evidence`. Lời mời chờ đến cuối và câu mở đã dùng bị hạ ưu tiên. Đọc `hook_notes` và `matches_shot` trong `copy_review`. Chữ viết tay, giọng và chữ nằm trong video cần người duyệt. Các bản cũ có báo cáo trước nâng cấp dùng cách chọn cũ khi chạy lại đúng phiên bản. Đặt `story_edit: false` để so với cách chọn cũ.
3. Trong `product_test`, đánh dấu **kết quả** bằng `payoff` trùng y hệt một `label` trong `checks`. `answer_by` ràng buộc lúc bắt đầu bằng chứng đầu, `payoff_by` tùy chọn ràng buộc lúc **xem hết** kết quả theo giây trên phim. Ví dụ với phép thử hai góc bên dưới, thêm `"payoff": "B · Góc cao", "payoff_by": 8` khi phải nghe đủ cả hai góc trong 8 giây. Nếu phép thử cần lâu hơn, cho thêm thời gian và đặt một mốc tiến triển sớm. Giữ cả đoạn đã duyệt thay vì cắt cụt để kịp giờ.
4. Ở `studio --mode hooks`, xem `hook-review-vNN.json`. Sau khi đối chiếu hình và tiếng, máy so câu mở, mốc bằng chứng đầu, phần nguồn đã giữ chỗ trong 3 giây đầu, thời điểm trả lời xong rồi độ khớp chủ đề. Mốc sau giây 6 lấy từ kế hoạch toàn tập. Phát thử cả A/B bật và tắt tiếng. Chọn thủ công khi bối cảnh có ích hơn phương án được máy ưu tiên.
5. Chạy `story-review` trên đúng các timeline sau khi đã chốt hoặc khi sửa thủ công. `series` cũng in nhắc nhở trước khi render cho kênh. Báo cáo tính giao các khoảng trên cùng đường dẫn nguồn, làm tròn theo frame. Cùng tên tệp ở hai buổi khác nhau được tách riêng. Không nhận diện được cảnh trùng qua file đã mã hóa lại ở đường dẫn khác. Với `rebuild`, kiểm tra nguồn và mốc cắt trước khi đọc direction của `series`. So lại hình thực tế khi chữ nằm trong lớp đồ họa.
6. Sau đăng, nhập các mốc giữ chân vào `post-insights`. Nếu có giảm giữa hai mốc, đọc `experiment`, xem lại toàn khoảng đó và chỉ thử thay đổi một yếu tố. Khoảng lấy mẫu dài có thể chứa nhiều cảnh. Thiếu biểu đồ thì chưa xác định được người xem rời lúc nào. So các bài cùng nhóm có tuổi bài tương đương, ghi thêm tỷ lệ xem hết, chia sẻ và lượt bấm sản phẩm khi có số liệu.

```sh
ep=tiktok/tri-lowtech/edits
sh engine/edit.sh story-review "$ep/gay-selfie-m1-mini/series.json" "$ep/ek398s-take-two/series.json"
```

Các mốc nhắc duyệt nội bộ gồm mở trùng từ 1 giây trong 3 giây đầu, một cặp dùng chung từ 30% số giây nguồn riêng của tập sau, hoặc chiếu lại từ 2 giây trong tập. Khi có mở trùng, máy tìm một phép thử từ giây 3 dài ít nhất 0,8 giây còn nguyên, chưa dùng trong các tập trước. Đối chiếu câu hỏi và ngữ cảnh trước khi dùng. Giữ tiếng gốc, kiểm tra đồng bộ, tránh lặp lại cảnh vừa chuyển lên và rà thời lượng toàn tập. Công cụ không sửa timeline hoặc lịch đăng.

Ảnh dừng có thể nằm trong file MOV. Khi thêm một ảnh dừng vào intake, ghi `still_source` là tên clip camera và `still_at` là giây nguồn. Planner giảm ưu tiên mở bằng ảnh đó. Khi đọc manifest kèm intake, báo cáo tách phần thời lượng này khỏi cảnh quay và bỏ qua ảnh dừng khi tìm mở B. Tệp không có nhãn vẫn cần rà thủ công. [Ví dụ năm cách mở có mốc camera](../tiktok/tri-lowtech/edits/ra-cach-dung-2026-12-15/thu-hook-v01.md)

## Chọn câu hỏi và giữ đủ cảnh trả lời

Ghi câu hỏi người mua, mẫu và biến thể vào hồ sơ sản phẩm. Xem nguyên đoạn raw. Đánh dấu giây bắt đầu và kết thúc của chi tiết cần giữ, kể cả lúc tay buông hoặc tiếng ngân. Khi chọn take, để thêm khoảng trống trước và sau cho chuyển cảnh, fade và thời gian đọc. Giữ riêng hai góc quay nếu đang so hai góc.

Đặt `product_test` ở cấp brief của `direct` với profile `product`, hoặc bên trong từng phần tử của `angles` trong deck của `studio`. Các trường này do người dựng khai báo. Brief đã có vẫn dùng được khi chưa thêm phép thử.

```json
{
  "hold_terms": ["EK398 Beta", "Red Switch", "4.000 mAh", "1.900 mAh"],
  "product_test": {
    "answer_by": 3,
    "match_gain": true,
    "checks": [
      {
        "label": "A · Góc nghiêng", "source": "IMG_3102.MOV",
        "in": 34.2, "out": 36.16, "sound": true,
        "background": "Nghe lại âm nền vì loa có phát phim ở các đoạn liền kề."
      },
      {
        "label": "B · Góc cao", "source": "IMG_3107.MOV",
        "in": 113.78, "out": 115.94, "sound": true, "background": "clear"
      },
      {
        "label": "Từ phím sang chuột", "source": "IMG_3107.MOV",
        "in": 20.91, "out": 22.45
      }
    ]
  }
}
```

| Trường | Cách dùng |
| --- | --- |
| `checks` | Mỗi khoảng có tên riêng và nằm trọn trong một ứng viên đã duyệt, đúng tên nguồn trong intake. Với `candidates` nhập tay, ghi `reviewed: true` sau khi xem. Các khoảng trên cùng nguồn không chồng nhau. |
| `answer_by` | Tùy chọn. Mốc muộn nhất để bắt đầu phép thử đầu tiên, tính bằng giây trên bản dựng. Ví dụ trên dùng giây 3. Chỉ đưa vào `checks` những hình, tiếng thực sự trả lời câu hỏi. |
| `sound` | Đặt `true` khi chính tiếng camera là bằng chứng. Dành tối thiểu 0,8 giây để so khớp sóng. Engine gán vai trò `proof` cho cả cảnh, tắt nhạc lót trong cảnh, bảo vệ khỏi SFX, lời đọc và lọc gió. Cảnh chỉ kiểm hình có thể bỏ trường này. |
| `match_gain` | Tùy chọn khi so ít nhất hai đoạn tiếng. Engine dùng cùng mức tăng cho các cảnh so, lấy mức thấp nhất trong các mức đã tính để giữ khoảng trống cho đỉnh. Vị trí mic, khoảng cách, lực tay và mức thu của máy vẫn có thể khác. Chỉ diễn giải theo bản thu, tránh kết luận độ ồn tuyệt đối. |
| `background` | Người duyệt nghe trọn phần tiếng camera sẽ lên hình. Chỉ ghi `"clear"` khi không nghe thấy nguồn cần rà. Nếu có thoại, nhạc ngoài hoặc chưa chắc, ghi nhận xét hoặc để trống. `rights` gắn cờ `background`, `publish-pack` dừng trước khi tạo gói mới. Sau khi thay đoạn hoặc nghe lại, cập nhật brief rồi dựng phiên bản mới. |
| `hold_terms` | Danh sách từ tạm giữ cho đúng sản phẩm. Deck và từng góc có thể bổ sung cho nhau. Gợi ý chữ và bài đăng chứa từ đó bị loại. Chữ nhập tay, caption đăng và nhãn giỏ vi phạm sẽ báo lỗi. Soát cả biệt danh, biến thể viết khác và lời nói bằng tai. |

Với demo lắp ráp, có thể chỉ dùng `{"product_test":{"checks":[{"label":"Buông tay khỏi khớp","source":"IMG_3092.MOV","in":120,"out":122}]}}`. Hai mốc 120 và 122 là số minh họa, phải thay sau khi xem raw. Khi chỉ kiểm hình, chọn riêng cách xử lý tiếng.

## Chạy thử tại dự án

Từ gốc workspace, dùng bản có sẵn để rà lại phương án. Lệnh sau chạy bước lập kế hoạch và không xuất thêm MP4.

```sh
ep=tiktok/tri-lowtech/edits/ban-phim-ek398s
sh engine/edit.sh studio "$ep/intake/intake.json" "EK398S gõ ở bàn này nghe thế nào?" \
  --deck "$ep/studio-nghe-hai-goc-v02.json" --version v02 --mode plan
```

Để thử góc mới, dùng deck và phiên bản mới. Chạy lần lượt `--mode plan`, `--mode copy`, `--mode hooks` hoặc `--mode full --desk <đường-dẫn-html>`. Dùng chung phiên bản khi nội dung giữ nguyên. Khi sửa deck, raw hoặc câu chữ sau khi đã tạo file, tăng số phiên bản.

- Trong `studio-vNN.json`, xem `product_test.a` và `product_test.b` của góc cần dựng. Nếu thiếu một góc thu ở mở B, chuyển phép thử đó xuống phần thân dùng chung hoặc chọn một hook khác. Rà `missing` trước khi đề nghị quay thêm.
- Trong `direction-vNN.json`, xem `product_test.checks` để đối chiếu thời gian trên phim với raw. Nhìn `sound.shots` để so `independent_db` với `source_db`. Đọc lý do loại câu trong `copy_review` và `post_copy`. Có thể dùng `mute_source`, `zoom`, `anchor_x`, `anchor_y`, `screen_blur`, `wind_filter` và `stabilize` riêng ở từng cảnh của story card.
- Trong `screening-vNN.json`, xem `product_test` và `human_review`. Máy lấy hình ở đầu, giữa, cuối mỗi khoảng. `source_match` là tương quan trung vị giữa các cửa sổ âm thanh nổi bật của raw và MP4. Khi khớp đủ rõ, engine ước lượng mức tăng từ năng lượng của hai tín hiệu mono 4 kHz. `gain_spread_db` là độ chênh giữa các mức tăng đo được. Rà khi chênh hơn 1 dB hoặc từng đoạn lệch dự kiến hơn 1,5 dB. Đây là ngưỡng nhắc nghe lại.
- Trên bàn duyệt, bấm tên để lặp một khoảng, bấm tên khác để đổi, bấm lại để tiếp tục phát. Thử bằng loa điện thoại và tai nghe ở cùng mức âm. Chú ý giây đầu, tiếng ngân và lúc nhạc vào lại.
- Chạy `sh engine/edit.sh rights <timeline> --strict --report <file.json>`. Dấu vân tay SHA-256 và các điểm cắt giúp phát hiện thay nguồn sau khi nghe. Nhãn `camera` chỉ ghi nhận đúng nguồn đã kiểm tra. Hệ thống không nhận diện bản quyền nhạc trong mic hay dự đoán TikTok sẽ tắt tiếng.
