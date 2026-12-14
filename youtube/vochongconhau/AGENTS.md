# Dựng YouTube cho Vợ Chồng Có Nhau

## Nhận footage

- Lưu clip camera dành riêng cho YouTube ở `youtube/vochongconhau/raw/YYYY-MM-DD/`. Giữ tên file camera.
- Dùng lại clip có sẵn trong `tiktok/vochongconhau/raw/<thu-muc-buoi-quay>/` bằng đường dẫn nguồn. Khi hai bên có footage của cùng một buổi, dùng cùng tên thư mục buổi quay để intake đọc cả hai.
- Mỗi tập có một thư mục `edits/<ten-tap>/` cho brief, ghi chú timecode, bản cut, timeline và phụ đề. Nếu tập có hai bản khác tỷ lệ, thêm `-doc` hoặc `-ngang` vào tên phiên bản khi xuất.

## Từ raw đến bản dựng

1. Chạy intake từ gốc workspace. Đổi `YYYY-MM-DD` thành tên chính xác của buổi quay và `ten-tap` thành tên tập chữ thường không dấu, ngăn bằng gạch ngang.

   ```sh
   sh engine/edit.sh intake vochongconhau YYYY-MM-DD ten-tap --platform youtube --brief 'Một câu mô tả tập'
   ```

   Thêm `--include-shared` để đọc cả folder TikTok cùng tên. Cờ này dùng được khi cả buổi chỉ có raw bên TikTok. Trong `intake.json`, mỗi mục có `file` để điền vào cut và `path` trỏ tới file camera. Mã `file` có tiền tố `youtube-` hoặc `tiktok-` để phân biệt clip trùng tên.

2. Xem bảng hình mẫu và clip gốc, ghi timecode của cảnh đáng dùng. Chọn một khoảnh khắc mở tập, các đoạn dẫn người xem qua câu chuyện và một cảnh kết. Giữ đối thoại, phản ứng và tiếng tại chỗ của hai vợ chồng. Dùng cảnh rộng để định vị, cảnh cận để cho thấy chi tiết và lời dẫn ngắn ở chỗ cần nối thời gian hoặc địa điểm.

   Tham khảo Brandon Li khi dựng travel vlog. Bám góc nhìn của người đang đi chơi, nối cảnh theo chuyển động hoặc phản ứng, và giữ một khoảnh khắc có sức nặng cho đoạn tới nơi. Cho tiếng của địa điểm mới vào sớm khi hợp điểm cắt. Chia nhạc theo chặng, chừa khoảng chỉ có thoại hoặc tiếng hiện trường. [Phỏng vấn về kể chuyện du lịch](https://www.musicbed.com/articles/filmmaking/directing/the-art-of-the-travel-film-a-conversation-with-brandon-li/) · [Phỏng vấn về phối âm](https://www.mirrorlessons.com/2015/10/02/going-nomad-to-film-the-world-with-the-sony-a7s-an-interview-with-filmmaker-brandon-li/)

3. Ghi `edits/ten-tap/cut-v01.json`. Lấy khoảng `in` và `out` theo giây từ clip gốc. Ví dụ cho một cảnh, thay `youtube-IMG_0123.MOV` bằng giá trị `file` trong intake và chỉnh mốc theo footage thật.

   ```json
   {
     "aspect": "9:16",
     "shots": [
       {"id": "mo-tap", "source": "youtube-IMG_0123.MOV", "in": 1.2, "out": 5.8, "role": "dialogue"}
     ]
   }
   ```

   Với chuyến quay dọc bằng điện thoại, giữ khung 9:16 cho bản chính và điền `"aspect": "9:16"` ở cấp ngoài cùng của cut. Đặt chữ tránh mặt người và vùng điều khiển dưới cùng. Dùng 16:9 cho footage ngang hoặc khi brief cần một bản ngang riêng. Rà chủ thể tại đầu, giữa và cuối cảnh nếu đổi tỷ lệ khung.

   Với tập nhiều buổi quay, lưu intake từng buổi trong các thư mục tập khác nhau để giữ bảng hình mẫu. Dùng các mốc đã duyệt để đặt thêm mục trong `clips` của timeline, với `file` tính từ thư mục chứa timeline. Chọn `export_shoot` là tên một buổi có clip xuất hiện trong tập.

4. Ghép timeline, rà cảnh và xuất bản xem. Tăng phiên bản của cut và timeline tương ứng mỗi khi sửa một bản đã xuất.

   ```sh
   episode=youtube/vochongconhau/edits/ten-tap
   sh engine/edit.sh assemble "$episode/intake/intake.json" "$episode/cut-v01.json" "$episode/timeline-v01.json"
   sh engine/edit.sh review "$episode/intake/intake.json" "$episode/cut-v01.json"
   sh engine/edit.sh render "$episode/timeline-v01.json" --preview
   ```

## Dựng từ ghi chú và đối chiếu tỷ lệ

Khi có ghi chú đã rà, dùng [quy trình dựng theo nội dung](../../engine/WORKFLOW.md) với `profile` là `vlog`, `role` là `dialogue` ở câu cần giữ. Dùng đúng tên `file` gồm tiền tố nền tảng khi gắn ghi chú và SRT. Với chuyến đi quay dọc, đặt 9:16 đầu tiên để khóa cảnh cho bản chính.

```sh
episode=youtube/vochongconhau/edits/ten-tap
sh engine/edit.sh direct "$episode/brief-v01.json" "$episode/timeline-v01.json" --aspects 9:16 16:9 --preview --desk "$episode/desk-v01.html"
```

Bàn duyệt tổng mở hai bản cùng lúc. Bản dọc và ngang có thư mục riêng `9x16/` và `16x9/`. [Xem ví dụ Ô Trấn](../../local/vochongconhau/edits/o-tran-da-khung/desk-v01.html).

## Duyệt và bàn giao

- Tạo [bàn duyệt theo cảnh](../../engine/README.md#duyệt-và-nhận-góp-ý-trên-mp4) bằng `sh engine/edit.sh screen <timeline> <mp4> --desk <desk-vNN.html>` trên bản xem toàn tập. Chọn **Cần xem** để rà chỗ ngắt thoại hoặc đổi hướng di chuyển. Khi nhận góp ý, dùng cùng timeline và MP4 với `--notes <visual-review-vNN.json> --report <editorial-screening-vNN.json>` để tra mốc raw.
- Bản xem ngang 960 × 540. Bản ngang bàn giao 1920 × 1080. Bản dọc bàn giao 1080 × 1920. Engine xuất MP4 H.264/AAC, Rec.709 SDR, 30 fps.
- Xem trọn bản dựng. Rà khung, độ rõ và đồng bộ của thoại, chuyển cảnh, mức nhạc dưới lời và phụ đề. Soát tên người, tên địa điểm và dấu tiếng Việt.
- Khi duyệt xong, render bỏ `--preview`. File tự vào `exports/<thu-muc-buoi-quay>/<ten-tap>/`. Chạy `sh engine/edit.sh qc <mp4> --aspect 16:9` cho bản ngang. Với bản dọc, dùng `--aspect 9:16`. Thêm `--preview` nếu kiểm tra bản xem.
- Chuẩn bị tiêu đề, mô tả, ảnh thumbnail và phụ đề `.srt` theo tập khi cần bàn giao đăng YouTube. Nếu dùng nhạc, lưu nguồn và giấy phép áp dụng cho YouTube. Bàn giao cùng tên file, ngày quay và ghi chú duyệt.
