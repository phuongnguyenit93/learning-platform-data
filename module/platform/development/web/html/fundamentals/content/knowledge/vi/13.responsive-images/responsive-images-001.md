# srcset và các biến thể ảnh theo mật độ điểm ảnh

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **pixel CSS**, **pixel vật lý của thiết bị** và **tỉ lệ điểm ảnh thiết bị (device pixel ratio – DPR)** khi hiển thị ảnh trên trang web.
2. Viết phần tử `<img>` với `src` và `srcset` dùng các chỉ định mật độ `1x`, `2x`, `3x` đúng cú pháp.
3. Chuẩn bị nhiều phiên bản ảnh cùng nội dung, cùng tỉ lệ khung hình nhưng khác độ phân giải, để hình ảnh sắc nét trên các màn hình khác nhau.
4. Giải thích vì sao trình duyệt **tự chọn ứng viên**, không nhất thiết luôn tải đúng tệp `2x` trên thiết bị có DPR bằng 2.
5. Nhận biết khi nào dùng `srcset` theo mật độ điểm ảnh (`x`) và khi nào cần chuyển sang mô hình theo chiều rộng (`w` kết hợp `sizes`).
6. Giữ ảnh có văn bản thay thế, kích thước bố cục ổn định và phương án sử dụng khi mạng chậm hoặc ảnh tải lỗi; kiểm tra bằng DevTools và Network.

Đây là bài thuộc chương **Ảnh thích ứng** của module **WEB_HTML**. Một trang HTML đúng ngữ nghĩa, dễ tiếp cận không chỉ có ảnh rõ nét: nội dung quan trọng còn phải được hiểu qua `alt`, vùng ảnh không nên gây nhảy bố cục khi tải chậm, và trình duyệt cần được cung cấp các tài nguyên phù hợp thay vì luôn bắt mọi thiết bị tải ảnh lớn nhất.

## 1. Vấn đề: một kích thước ảnh không phù hợp với mọi màn hình

Giả sử bạn thiết kế thẻ bài học có ảnh minh họa hiển thị rộng **360 pixel CSS**, cao **240 pixel CSS**:

~~~css
.lesson-image {
  width: 360px;
  max-width: 100%;
  height: auto;
}
~~~

Trên một màn hình có mật độ điểm ảnh thấp, vùng ảnh 360 × 240 pixel CSS có thể tương ứng khoảng 360 × 240 pixel vật lý. Trên màn hình có DPR bằng 2, cùng vùng hiển thị ấy có thể chiếm khoảng 720 × 480 pixel vật lý.

Nếu chỉ cấp tệp ảnh 360 × 240 pixel cho cả hai trường hợp, trình duyệt có thể phải phóng ảnh trên màn hình mật độ cao. Chất lượng nhìn thấy còn phụ thuộc nội dung ảnh, thuật toán phóng và điều kiện thiết bị, nhưng những chi tiết nhỏ như đường nét, chữ trong ảnh hoặc họa tiết có thể kém sắc nét hơn.

Ngược lại, nếu bắt mọi người tải ảnh 1080 × 720 pixel dù chỉ cần hiển thị trong vùng 360 × 240 pixel CSS, những người dùng mạng chậm có thể phải tải nhiều dữ liệu ảnh không cần thiết.

**Mục tiêu của ảnh theo mật độ điểm ảnh:** cung cấp **các biến thể của cùng một hình ảnh** để trình duyệt có thể chọn độ phân giải tương ứng với điều kiện hiển thị và tải tài nguyên.

## 2. Pixel CSS, pixel thiết bị và DPR

### 2.1. Pixel CSS không nhất thiết là một pixel vật lý

Trong CSS:

~~~css
img {
  width: 360px;
}
~~~

con số `360px` là **360 pixel CSS**. Trên thiết bị có mật độ điểm ảnh cao, mỗi pixel CSS có thể được biểu diễn bởi nhiều pixel vật lý.

**DPR (device pixel ratio)** mô tả tỉ lệ giữa pixel vật lý và pixel CSS trong ngữ cảnh hiển thị hiện tại. Để hình dung, với một ảnh đang được trình bày rộng 360 pixel CSS:

| DPR giả định | Chiều rộng tương ứng tính theo pixel thiết bị | Ứng viên ảnh minh họa |
| --- | ---: | --- |
| 1 | 360 | 360 pixel ảnh – `1x` |
| 1,5 | 540 | Trình duyệt cân nhắc trong các ứng viên được cung cấp |
| 2 | 720 | 720 pixel ảnh – `2x` |
| 3 | 1080 | 1080 pixel ảnh – `3x` |

Phép nhân dùng để hiểu **nhu cầu về độ chi tiết**, không phải công thức bắt buộc trình duyệt phải chọn đúng một tệp. Giá trị DPR có thể chịu ảnh hưởng của thiết bị, zoom của trình duyệt hoặc môi trường giả lập; quyết định tải ảnh còn có thể xét điều kiện mạng, cache và chính sách chọn tài nguyên của trình duyệt.

Ví dụ tại DPR = 2:

~~~text
Kích thước hiển thị CSS:      360 × 240
Mật độ điểm ảnh hiện tại:             2
Mức chi tiết tham khảo:       720 × 480 pixel ảnh
~~~

**Không nhầm:** Một ảnh có nhãn `2x` **không được hiển thị rộng gấp đôi** trên trang. Nó thường có **số pixel nguồn theo mỗi chiều gấp đôi** so với biến thể `1x`, nhưng vẫn được dùng cho cùng vùng hiển thị CSS.

### 2.2. Mật độ 1x, 2x và 3x nói về ứng viên nguồn

Giả sử ba tệp có cùng cảnh, cùng bố cục và tỉ lệ 3:2:

| Tên tệp minh họa | Kích thước pixel thật của tệp | Mật độ được khai báo |
| --- | --- | --- |
| `lesson-360.jpg` | 360 × 240 | `1x` |
| `lesson-720.jpg` | 720 × 480 | `2x` |
| `lesson-1080.jpg` | 1080 × 720 | `3x` |

Cùng một hình ảnh được xuất ở ba độ phân giải. Tên tệp chỉ là **quy ước đặt tên**; trình duyệt không đoán mật độ từ số `720` hay hậu tố `@2x` trong tên. Nó sử dụng **descriptor** (chỉ định ứng viên) được viết trong `srcset`.

## 3. Cú pháp `srcset` với chỉ định mật độ `x`

Mẫu cơ bản:

~~~html
<img
  src="images/lesson-360.jpg"
  srcset="
    images/lesson-360.jpg 1x,
    images/lesson-720.jpg 2x,
    images/lesson-1080.jpg 3x
  "
  width="360"
  height="240"
  alt="Một người đang viết cấu trúc tài liệu HTML trên máy tính">
~~~

Ý nghĩa:

- `src`: địa chỉ ảnh mặc định/dự phòng cho trình duyệt không hỗ trợ `srcset`; nên trỏ đến một phiên bản ảnh **có thể dùng được**.
- `srcset`: danh sách **ứng viên tài nguyên ảnh**, phân tách bằng dấu phẩy.
- `1x`, `2x`, `3x`: chỉ định mật độ pixel của từng ứng viên, so với kích thước hiển thị theo CSS của ảnh.
- `width="360"` và `height="240"`: khai báo kích thước để trình duyệt có cơ sở dành tỉ lệ khung hình trước khi tải ảnh; CSS có thể điều chỉnh kích thước hiển thị.
- `alt`: mô tả nội dung hoặc chức năng của ảnh trong **ngữ cảnh** trang, không phụ thuộc ảnh có tải thành công hay không.

Ảnh trong ví dụ có kích thước nguồn minh họa, **chưa phải các tệp được cung cấp sẵn**. Muốn chạy thử, bạn cần tự chuẩn bị ba tệp ảnh ở đúng vị trí và kích thước; nếu không, trình duyệt có thể báo lỗi tải.

### Một ứng viên trong `srcset` được viết thế nào?

~~~text
URL_ẢNH [khoảng trắng] MẬT_ĐỘx
~~~

Ví dụ:

~~~text
images/lesson-720.jpg 2x
~~~

Danh sách:

~~~html
srcset="photo.jpg 1x, photo@2x.jpg 2x, photo@3x.jpg 3x"
~~~

Dấu phẩy phân tách các ứng viên; khoảng trắng phân tách URL và chỉ định mật độ. Mỗi ứng viên chỉ có **một chỉ định mật độ** phù hợp; không lặp hai ứng viên cùng `2x` trong một danh sách chỉ định `x`.

### Trình duyệt có thể dùng `src` như ứng viên 1x không?

Với `<img>` sử dụng `srcset` theo mật độ:

~~~html
<img
  src="photo.jpg"
  srcset="photo@2x.jpg 2x"
  width="320"
  height="200"
  alt="Cảnh thư viện học tập">
~~~

Giá trị `src` có thể đóng vai trò ứng viên `1x` khi `srcset` **chưa khai báo ứng viên 1x**. Tuy vậy, để người học dễ đọc và dễ quản lý phiên bản, việc viết tường minh cả `1x` và `2x` trong `srcset` như ví dụ đầu bài thường rõ ràng hơn.

Điều quan trọng: `src` **không phải cơ chế tự động thử lại một ảnh khác nếu ứng viên đã chọn bị lỗi mạng**. Nếu trình duyệt chọn tệp `2x` và tệp đó bị thiếu, không thể mặc định rằng nó sẽ chuyển sang tải `src`. Hãy bảo đảm mọi đường dẫn trong `srcset` đều tồn tại; `alt` vẫn phải cung cấp thông tin thay thế thích hợp.

## 4. Trình duyệt chọn ảnh như thế nào?

Hãy hình dung bạn cung cấp:

~~~html
<img
  src="images/map-400.png"
  srcset="
    images/map-400.png 1x,
    images/map-800.png 2x,
    images/map-1200.png 3x
  "
  width="400"
  height="250"
  alt="Sơ đồ các khu vực học tập">
~~~

Trên thiết bị có DPR gần 1, ứng viên `1x` có thể phù hợp. Ở DPR gần 2, ứng viên `2x` có thể phù hợp hơn. Nếu DPR nằm giữa các mức như 1,5, trình duyệt sẽ chọn trong các ứng viên nó có; không có yêu cầu phải tạo tệp `1.5x`.

**Không phải quy tắc máy móc “DPR = 2 thì luôn tải 2x”**. Trình duyệt có quyền cân nhắc:

- DPR và zoom đang được áp dụng.
- Những ứng viên thực sự được cung cấp.
- Điều kiện mạng hoặc chế độ giảm dữ liệu (tùy trình duyệt).
- Ảnh đã có trong cache hoặc trạng thái tải.
- Những thuật toán và chính sách chọn ảnh của trình duyệt.

Do đó:

1. **Tác giả cung cấp ứng viên hợp lý**; không ra lệnh buộc một độ phân giải cho từng thiết bị.
2. **Trình duyệt quyết định** ứng viên nào được dùng.
3. **Người kiểm thử xác nhận** tệp đã được chọn bằng `currentSrc` và tab Network, thay vì chỉ suy luận từ `devicePixelRatio`.

### `srcset` thường giúp giảm tải dư thừa

Ví dụ hai ảnh có cùng nội dung, một ảnh 360 × 240 và một ảnh 720 × 480: ảnh `2x` có **số pixel gấp bốn lần** về diện tích (2 lần chiều rộng × 2 lần chiều cao). Kích thước tệp sau nén **không nhất thiết gấp bốn lần**; nó phụ thuộc ảnh, định dạng và mức nén. Tuy vậy, việc tải một phiên bản lớn hơn nhu cầu thường làm tăng chi phí truyền dữ liệu.

Đối với người dùng mạng chậm, có một `1x` nhẹ và các phiên bản lớn hơn để trình duyệt cân nhắc sẽ hữu ích hơn cách luôn đưa tệp độ phân giải cao nhất vào `src` cho mọi người.

## 5. Chuẩn bị biến thể ảnh đúng cách

Không phải ba tệp bất kỳ đều tạo thành một bộ `1x`/`2x`/`3x` tốt.

### 5.1. Giữ cùng nội dung và cùng tỉ lệ khung hình

Với bộ ảnh có tỷ lệ 3:2:

~~~text
lesson-360.jpg        360 × 240    → 1x
lesson-720.jpg        720 × 480    → 2x
lesson-1080.jpg      1080 × 720    → 3x
~~~

Các tệp nên có **cùng cảnh, cùng vùng cắt, cùng tỉ lệ khung hình**, chỉ khác số pixel và có thể khác mức nén tối ưu. Nếu ảnh `1x` là chân dung còn ảnh `2x` bị cắt thành cảnh rộng, người dùng trên hai thiết bị có thể nhận nội dung khác nhau mà không rõ lý do.

Trường hợp **cố ý thay đổi bố cục hoặc vùng cắt theo màn hình** gọi là **art direction** và thường cần `<picture>` cùng điều kiện `media`; đây là một vấn đề khác với chỉ thay mật độ điểm ảnh.

### 5.2. Xuất ảnh từ nguồn đủ chất lượng

Nếu nguồn gốc chỉ có 360 × 240 pixel, việc phóng thành 720 × 480 **không tự tạo thêm chi tiết thật**. Thuật toán nâng độ phân giải có thể làm ảnh trông khác, nhưng không thay cho việc xuất từ nguồn có độ phân giải đủ lớn.

Quy trình thực hành:

1. Chọn ảnh nguồn có chất lượng và quyền sử dụng phù hợp.
2. Xác định kích thước hiển thị CSS dự kiến, ví dụ **320 × 200**.
3. Xuất cùng ảnh ở **320 × 200** (1x), **640 × 400** (2x), **960 × 600** (3x) nếu thực sự cần.
4. Nén hợp lý, so sánh độ sắc nét và dung lượng tệp.
5. Đặt tên tệp rõ ràng, ví dụ `classroom-320.jpg`, `classroom-640.jpg`, `classroom-960.jpg`.
6. Đảm bảo đường dẫn trong HTML khớp với tên tệp và tệp đã có trên máy chủ.

Không nhất thiết phải tạo đủ ba mức. Với một số ảnh và đối tượng thiết bị, hai mức `1x` và `2x` đã đáp ứng nhu cầu. Mức `3x` chỉ nên thêm nếu có lợi ích chất lượng đáng kể so với chi phí truyền tải.

### 5.3. Tên tệp không quyết định mật độ

Hai cách sau có thể đúng khi giá trị `srcset` mô tả chính xác ảnh:

~~~html
<img src="photo-small.jpg"
     srcset="photo-small.jpg 1x, photo-large.jpg 2x"
     width="300" height="200" alt="Một bàn học có sách">
~~~

~~~html
<img src="photo.jpg"
     srcset="photo.jpg 1x, photo@2x.jpg 2x"
     width="300" height="200" alt="Một bàn học có sách">
~~~

Hậu tố `@2x` chỉ giúp người lập trình nhận biết quy ước. Trình duyệt không đòi hỏi tên tệp phải có `@2x`.

### 5.4. Kiểm tra định dạng và kích thước thực của tệp

Khai báo `2x` trên một ảnh thực sự chỉ có kích thước bằng `1x` sẽ khiến browser **tưởng ảnh có mật độ cao hơn thực tế**, không tạo ra nét hơn. Hãy kiểm tra kích thước pixel thật bằng công cụ xem ảnh, quy trình xuất ảnh hoặc thông tin tài nguyên trong DevTools; đừng tin chỉ vào tên tệp.

## 6. `width`, `height` và ổn định bố cục khi ảnh tải chậm

Trang có thể tải HTML trước khi tài nguyên ảnh đến nơi. Nếu không dành không gian cho ảnh, nội dung phía dưới có thể bị đẩy xuống khi ảnh xuất hiện, gây **dịch chuyển bố cục (layout shift)**.

Ví dụ nên dùng:

~~~html
<img
  class="course-cover"
  src="images/course-320.jpg"
  srcset="images/course-320.jpg 1x, images/course-640.jpg 2x"
  width="320"
  height="200"
  alt="Bìa khóa học với cửa sổ trình soạn thảo HTML">
~~~

~~~css
.course-cover {
  max-width: 100%;
  height: auto;
  display: block;
}
~~~

**Vai trò của từng thông tin:**

- `width="320"`, `height="200"` giúp trình duyệt suy ra **tỉ lệ khung hình 8:5** và dành không gian phù hợp trước khi ảnh tải hoàn tất.
- `max-width: 100%` tránh làm ảnh tràn khỏi vùng chứa hẹp hơn 320 pixel CSS.
- `height: auto` giữ tỉ lệ khung hình khi chiều rộng hiển thị bị điều chỉnh.
- Các biến thể `1x` và `2x` vẫn cùng tỉ lệ 8:5, nên không làm thay đổi bố cục chỉ vì browser chọn tệp khác.
- `alt` giúp truyền đạt thông tin khi ảnh không hiển thị, và hỗ trợ người đọc màn hình khi ảnh mang nội dung.

Không nhầm: `width="320"` và `height="200"` ở `<img>` **không buộc tệp `2x` phải có đúng 320 × 200 pixel vật lý**. Thuộc tính kích thước và mật độ ứng viên phục vụ những mục đích khác nhau.

### Nếu ảnh có tỉ lệ khác nhau thì sao?

Không nên khai báo:

~~~html
<!-- Sai về dữ kiện: hai tệp khác hẳn tỉ lệ khung hình -->
<img
  src="images/photo-320x200.jpg"
  srcset="images/photo-320x200.jpg 1x, images/photo-640x640.jpg 2x"
  width="320"
  height="200"
  alt="Cảnh lớp học">
~~~

Tệp `2x` trên thực tế là hình vuông, còn tệp `1x` là hình chữ nhật 8:5. Trình duyệt có thể co giãn hoặc cắt ảnh theo CSS đang áp dụng; nội dung nhìn thấy và cách tính kích thước có thể không khớp thiết kế. Hãy xuất biến thể cùng tỉ lệ (ví dụ 320 × 200 và 640 × 400), hoặc xử lý trường hợp thay bố cục bằng một thiết kế `<picture>` phù hợp.

## 7. Khi nào dùng `x` và khi nào dùng `w` kết hợp `sizes`?

HTML có **hai cách thông dụng** mô tả các ứng viên `srcset`:

| Chỉ định | Ví dụ | Dùng khi |
| --- | --- | --- |
| Theo mật độ `x` | `photo-1x.jpg 1x, photo-2x.jpg 2x` | Kích thước hiển thị theo CSS tương đối ổn định; muốn cung cấp bản cho màn hình có DPR khác nhau. |
| Theo chiều rộng `w` | `photo-400.jpg 400w, photo-800.jpg 800w` | Ảnh có thể hiển thị ở nhiều chiều rộng tùy viewport hoặc bố cục; browser cần biết chiều rộng nguồn của từng tệp. |

### Cách `x` – dành cho một vùng hiển thị có kích thước đã biết

~~~html
<img
  src="photo-320.jpg"
  srcset="photo-320.jpg 1x, photo-640.jpg 2x"
  width="320"
  height="200"
  alt="Một người học đang đọc mã HTML">
~~~

Ứng viên được mô tả theo **mật độ**, không phải theo kích thước viewport. Đây là cách đơn giản cho logo raster, icon bitmap hoặc một ảnh có kích thước hiển thị dự kiến khá cố định.

### Cách `w` + `sizes` – dành cho ảnh thay đổi chiều rộng theo layout

Giả sử ảnh có thể rộng gần toàn bộ màn hình trên điện thoại nhưng chỉ rộng 400 pixel CSS trên màn hình lớn:

~~~html
<img
  src="photo-400.jpg"
  srcset="
    photo-400.jpg 400w,
    photo-800.jpg 800w,
    photo-1200.jpg 1200w
  "
  sizes="(max-width: 480px) calc(100vw - 32px), 400px"
  width="400"
  height="250"
  alt="Bàn học với máy tính và sách hướng dẫn HTML">
~~~

Giả định các tệp có cùng tỉ lệ 8:5 và chiều rộng pixel **thực tế** lần lượt là 400, 800, 1200.

- `400w`, `800w`, `1200w` là **chiều rộng pixel nguồn** của ứng viên, không phải mức DPR.
- `sizes` mô tả **kích thước hiển thị theo CSS dự kiến** tại các điều kiện viewport. Trong ví dụ, nếu viewport tối đa 480 pixel CSS, dự kiến ảnh rộng `100vw - 32px`; nếu lớn hơn, dự kiến 400 pixel CSS.
- Trình duyệt kết hợp kích thước dự kiến, DPR và những ứng viên được cung cấp để chọn tài nguyên.
- Cần đảm bảo `sizes` phản ánh kích thước layout thực tế; viết sai có thể khiến trình duyệt tải ảnh quá lớn hoặc quá nhỏ.

**Không trộn** descriptor `x` và `w` trong cùng một danh sách `srcset`. Với danh sách `w`, phải cung cấp `sizes` phù hợp trong ngữ cảnh thông thường; nếu thiếu, browser thường giả định kích thước mặc định tương đương `100vw`, có thể không khớp bố cục. Với danh sách `x`, `sizes` không phải công cụ điều khiển lựa chọn theo chiều rộng như trường hợp `w`.

### Tại sao không dùng `x` cho mọi ảnh?

Với ảnh có chiều rộng CSS thay đổi rất nhiều theo màn hình, một tập biến thể được đặt tên theo mật độ dựa trên **một kích thước hiển thị giả định** có thể dẫn tới tải dư thừa hoặc thiếu chi tiết ở các kích thước khác. Khi ảnh là một cột linh hoạt, banner hoặc ảnh chiếm phần lớn viewport, nên xem xét `w` và `sizes` để browser có thông tin sát bố cục.

**Trọng tâm bài này vẫn là descriptor `x`**; phần `w` giúp tránh áp dụng nhầm công cụ.

## 8. Kết hợp định dạng ảnh và mật độ bằng `<picture>`

Nếu muốn cung cấp định dạng hiện đại mà vẫn có ảnh dự phòng, có thể đặt `<source>` trong `<picture>`:

~~~html
<picture>
  <source
    type="image/avif"
    srcset="images/class-320.avif 1x, images/class-640.avif 2x">
  <source
    type="image/webp"
    srcset="images/class-320.webp 1x, images/class-640.webp 2x">
  <img
    src="images/class-320.jpg"
    srcset="images/class-320.jpg 1x, images/class-640.jpg 2x"
    width="320"
    height="200"
    alt="Người học đang thực hành viết tài liệu HTML">
</picture>
~~~

Giải thích:

1. Trình duyệt xét những `<source>` phù hợp (theo điều kiện và hỗ trợ định dạng) theo thứ tự.
2. Với định dạng được chọn, các ứng viên `1x` và `2x` vẫn biểu diễn **cùng hình ảnh** ở độ phân giải khác nhau.
3. `<img>` luôn là phần tử ảnh cuối trong `<picture>`, chứa `alt`, kích thước và nguồn JPEG dự phòng.
4. Các tệp phải thực sự có đúng định dạng được khai báo; đổi đuôi tệp `.jpg` thành `.avif` không biến dữ liệu JPEG thành AVIF.

Không đặt `alt` trên `<source>` để thay cho `alt` của `<img>`. Nếu ảnh mang thông tin, phần mô tả nằm ở `<img>` để có một ý nghĩa nhất quán giữa các lựa chọn tài nguyên.

Việc dùng `<picture>` không bắt buộc cho bài toán `1x`/`2x` đơn thuần; `<img srcset>` thường đã đủ. `<picture>` hữu ích khi có thêm nhu cầu chọn định dạng hoặc thay đổi nội dung hình ảnh theo điều kiện cụ thể.

## 9. Nội dung thay thế và sử dụng khi ảnh tải lỗi

`srcset` giúp **tối ưu lựa chọn ảnh**, nhưng không giải quyết thay cho ngữ nghĩa hình ảnh. Nếu ảnh là một phần của nội dung, phải có lời mô tả phù hợp:

~~~html
<figure>
  <img
    src="images/dom-480.png"
    srcset="images/dom-480.png 1x, images/dom-960.png 2x"
    width="480"
    height="300"
    alt="Sơ đồ DOM: nút html có hai nhánh head và body">
  <figcaption>Cấu trúc cây DOM đơn giản của một tài liệu.</figcaption>
</figure>
~~~

- `alt` truyền đạt nội dung quan trọng khi ảnh không xem được hoặc khi trình đọc màn hình cần văn bản thay thế.
- `<figcaption>` giúp cung cấp chú thích/cách hiểu ảnh trong dòng nội dung.
- Nếu ảnh chỉ mang tính **trang trí** và không thêm thông tin, `alt=""` thường phù hợp hơn mô tả dài.
- Nếu ảnh là **liên kết duy nhất**, văn bản thay thế cần giúp nhận biết **đích hoặc chức năng** của liên kết, không chỉ mô tả màu sắc/đồ họa.
- Sơ đồ có nhiều mối quan hệ, số liệu hoặc hướng dẫn quan trọng có thể cần thêm **mô tả chi tiết bằng văn bản** ngoài `alt` ngắn gọn.

**Điều gì xảy ra khi một ảnh bị lỗi?** Nếu tài nguyên được chọn trong `srcset` không tải được, phần ảnh có thể hiển thị trạng thái lỗi. Trình duyệt không bảo đảm tự thử tất cả ứng viên còn lại. Vì vậy:

1. Kiểm tra mọi tệp và đường dẫn được khai báo.
2. Giữ `alt` có ý nghĩa; không chuyển nội dung quan trọng thành chữ chỉ nằm bên trong hình.
3. Nếu ảnh cung cấp hướng dẫn thiết yếu, hãy diễn đạt lại thông tin cốt lõi trong HTML nhìn thấy được.
4. Đảm bảo văn bản, liên kết và điều khiển của trang vẫn dùng được khi ảnh tải chậm.

### `loading="lazy"` có liên quan không?

Có, nhưng nó giải quyết **thời điểm tải**, không phải **độ phân giải**:

~~~html
<img
  src="images/gallery-320.jpg"
  srcset="images/gallery-320.jpg 1x, images/gallery-640.jpg 2x"
  width="320"
  height="200"
  loading="lazy"
  alt="Khu vực đọc sách của thư viện">
~~~

`loading="lazy"` gợi ý trình duyệt trì hoãn việc tải ảnh nằm xa vùng nhìn thấy. Trình duyệt quyết định chi tiết thực thi. Không tự động áp dụng lazy loading cho ảnh quan trọng xuất hiện ngay đầu trang; trì hoãn không phù hợp có thể làm nội dung chính xuất hiện chậm. Nếu ảnh nằm trong vùng nhìn thấy ban đầu, thường để hành vi tải mặc định và đo hiệu năng thực tế trước khi tối ưu.

## 10. Bài thực hành: trang danh sách khóa học có ảnh 1x và 2x

### Chuẩn bị dữ liệu ảnh

Tạo một thư mục:

~~~text
responsive-demo/
├── index.html
└── images/
    ├── html-course-320.jpg
    ├── html-course-640.jpg
    ├── css-course-320.jpg
    └── css-course-640.jpg
~~~

Bạn cần **tự chuẩn bị hoặc xuất bốn ảnh thật**:

- `html-course-320.jpg` và `css-course-320.jpg`: mỗi tệp có kích thước 320 × 200 pixel.
- `html-course-640.jpg` và `css-course-640.jpg`: mỗi tệp có kích thước 640 × 400 pixel.
- Hai biến thể có cùng tiền tố biểu diễn **cùng ảnh** với cùng vùng cắt; hai khóa học có thể dùng hai ảnh khác nhau.

Nếu chưa có ảnh, vẫn có thể đọc/kiểm tra HTML nhưng ảnh sẽ báo lỗi. Các đường dẫn ví dụ không đại diện cho tài nguyên có sẵn trong dự án.

### Nội dung `index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ảnh thích ứng theo mật độ điểm ảnh | Thư viện học Web</title>
  <meta name="description"
        content="Thực hành srcset 1x và 2x cho ảnh khóa học HTML và CSS.">
  <style>
    body {
      font-family: system-ui, sans-serif;
      margin: 1rem;
    }
    .course-list {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr));
      gap: 1rem;
    }
    .course {
      padding: 1rem;
      border: 1px solid #aaa;
    }
    .course img {
      display: block;
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <main>
    <h1>Khóa học web cơ bản</h1>
    <p>Trình duyệt tự chọn biến thể ảnh có mật độ phù hợp.</p>

    <div class="course-list">
      <article class="course">
        <h2>Học HTML</h2>
        <img
          src="images/html-course-320.jpg"
          srcset="
            images/html-course-320.jpg 1x,
            images/html-course-640.jpg 2x
          "
          width="320"
          height="200"
          alt="Màn hình hiển thị bộ khung của một tài liệu HTML">
        <p>Tìm hiểu phần tử, ngữ nghĩa và cấu trúc trang.</p>
      </article>

      <article class="course">
        <h2>Học CSS</h2>
        <img
          src="images/css-course-320.jpg"
          srcset="
            images/css-course-320.jpg 1x,
            images/css-course-640.jpg 2x
          "
          width="320"
          height="200"
          alt="Bảng mẫu phối màu và bố cục giao diện CSS">
        <p>Thực hành tạo bố cục và định dạng nội dung.</p>
      </article>
    </div>
  </main>
</body>
</html>
~~~

Ví dụ có hai thẻ ảnh với `srcset` riêng. Nếu CSS không tải, HTML vẫn có heading, mô tả văn bản và `alt`. Nếu ảnh tải lỗi, người dùng vẫn có tiêu đề và nội dung khóa học để biết trang nói về gì. Trình duyệt có thể chọn `1x` hoặc `2x` theo điều kiện thực tế; bạn không cần tự đọc DPR rồi thay `src` bằng JavaScript.

### Trình tự thử nghiệm

1. Lưu `index.html` và đặt bốn tệp ảnh đúng vị trí như sơ đồ.
2. Mở trang trong trình duyệt. Bạn có thể dùng tệp `file://` để xem giao diện; để kiểm tra tải và cache như trên website, nên dùng máy chủ phát triển cục bộ.
3. Mở DevTools → **Elements / Inspector**, tìm hai phần tử `<img>` và xác nhận thuộc tính `srcset` chứa ứng viên `1x` và `2x`.
4. Mở DevTools → **Console**, dùng `currentSrc` để đọc đường dẫn ảnh đã được trình duyệt chọn.
5. Mở **Network**, tải lại trang khi bật ghi nhận yêu cầu. So sánh tệp thực sự được yêu cầu ở điều kiện mặc định và khi giả lập môi trường màn hình khác.
6. Thử chuyển sang chế độ kết nối chậm hoặc thay một tên tệp ảnh thành đường dẫn không tồn tại (chỉ trong bản thử nghiệm). Quan sát phần văn bản và `alt` còn giúp hiểu trang đến đâu.
7. Tắt CSS hoặc JavaScript ở môi trường thử nghiệm. Trang vẫn có các ảnh/biến thể được mô tả bằng HTML mà không cần JavaScript chọn nguồn.

## 11. Kiểm tra `currentSrc`, DPR và Network bằng DevTools

### 11.1. `currentSrc` là nguồn đã được trình duyệt chọn

Trong Console, chạy sau khi trang đã bắt đầu lựa chọn ảnh:

~~~js
const image = document.querySelector("img[srcset]");

console.log("src gốc:", image?.getAttribute("src"));
console.log("srcset gốc:", image?.getAttribute("srcset"));
console.log("Nguồn đang chọn:", image?.currentSrc);
console.log("DPR hiện tại:", window.devicePixelRatio);
~~~

`image.currentSrc` là URL nguồn **đang được dùng** cho ảnh trong thời điểm kiểm tra. `getAttribute("src")` chỉ đọc giá trị của thuộc tính `src`. Hai giá trị **có thể khác nhau** vì `srcset` cho phép trình duyệt chọn ứng viên khác với `src`.

Lưu ý:

- Khi ảnh chưa bắt đầu được lựa chọn hoặc chưa sẵn sàng, `currentSrc` có thể rỗng; hãy kiểm tra sau khi trang đã tải/đã chọn tài nguyên.
- `devicePixelRatio` chỉ cung cấp một thông tin về môi trường hiển thị, **không chứng minh** ứng viên `2x` chắc chắn được tải.
- Ảnh có thể được dùng từ **cache** thay vì xuất hiện như một yêu cầu mạng mới.
- Giá trị `naturalWidth` của `HTMLImageElement` có thể chịu ảnh hưởng bởi mật độ ứng viên và điều chỉnh của trình duyệt; **không dùng riêng `naturalWidth` để khẳng định số pixel thật của tệp ảnh nguồn**.

### 11.2. Liệt kê tất cả ảnh có `srcset` trên trang

~~~js
const images = [...document.querySelectorAll("img[srcset]")];

console.table(images.map((img) => ({
  alt: img.alt,
  src: img.getAttribute("src"),
  srcset: img.getAttribute("srcset"),
  currentSrc: img.currentSrc,
  displayWidthCss: Math.round(img.getBoundingClientRect().width),
  loaded: img.complete && img.naturalWidth > 0
})));
~~~

Đoạn mã là một **công cụ quan sát đơn giản**, không phải trình kiểm tra HTML hoàn chỉnh. Nó không xác nhận mọi URL có ảnh hợp lệ, nội dung ảnh có giống nhau hay `alt` mô tả đúng ngữ cảnh.

### 11.3. Kiểm tra bằng Network

1. Mở tab **Network / Mạng** trước khi tải lại trang.
2. Lọc các yêu cầu thuộc loại **Img/Image** nếu DevTools cung cấp tùy chọn.
3. Quan sát tên tệp ảnh, trạng thái, dung lượng truyền và thời điểm tải.
4. Có thể bật **Disable cache** trong DevTools khi cần quan sát yêu cầu mới; nhớ tắt lại sau khi thử.
5. Kiểm tra ảnh nguồn có tồn tại không, đặc biệt khi một biến thể bị lỗi 404.
6. Thử chế độ giả lập màn hình có DPR khác (nếu công cụ cung cấp), sau đó tải lại và quan sát `currentSrc` cùng Network.

**Giới hạn thử nghiệm:** Chế độ giả lập DPR trong DevTools không phải mọi lúc tương đương thiết bị vật lý, và thay đổi zoom hoặc cấu hình đôi khi không buộc browser tải lại ảnh đã chọn. Khi cần so sánh, hãy tải lại có kiểm soát và ghi nhận cache, môi trường, viewport, phiên bản trình duyệt.

### 11.4. Kiểm tra ảnh bị lỗi

Tạm đổi ứng viên `2x` thành một tên tệp không tồn tại:

~~~html
<img
  src="images/example-320.jpg"
  srcset="
    images/example-320.jpg 1x,
    images/khong-ton-tai.jpg 2x
  "
  width="320"
  height="200"
  alt="Sơ đồ minh họa cấu trúc một trang HTML">
~~~

Nếu môi trường hiện tại chọn ứng viên `2x` bị thiếu, ảnh có thể hỏng. Đừng suy luận rằng `src` sẽ tự động được tải như một lựa chọn dự phòng **sau lỗi**. Đây là bài kiểm tra để hiểu cơ chế lựa chọn ứng viên khác với cơ chế xử lý lỗi tải.

Khi hoàn thành thử nghiệm, **khôi phục các đường dẫn đúng**. Trong ứng dụng thật, có thể dùng cơ chế theo dõi lỗi và kiểm tra tài nguyên trước khi triển khai; không nên để cố ý một URL ảnh sai trong tài liệu xuất bản.

## 12. Những lỗi thường gặp và cách sửa

| Lỗi | Vì sao chưa đúng? | Cách xử lý |
| --- | --- | --- |
| `srcset="small.jpg 1x, large.jpg 2x"` nhưng `large.jpg` chỉ có số pixel bằng `small.jpg` | Descriptor không phản ánh mật độ thực, ảnh có thể vẫn mờ. | Xuất ảnh 2x từ nguồn đủ chi tiết và kiểm tra kích thước pixel. |
| Ảnh `1x` là cảnh A, `2x` là cảnh B | Hai biến thể theo mật độ hiển thị nội dung khác nhau. | Dùng cùng hình và vùng cắt; thay nội dung có chủ đích cần thiết kế `<picture>` phù hợp. |
| Chỉ định `2x` nhưng lại làm ảnh hiển thị rộng gấp đôi | Nhầm mật độ nguồn với kích thước CSS. | Giữ cùng vùng hiển thị, tăng độ phân giải nguồn. |
| Trộn `1x` và `800w` trong một `srcset` | Hai cơ chế khai báo ứng viên không được dùng lẫn trong một danh sách. | Chọn cơ chế `x` hoặc `w` nhất quán. |
| Không có `src` | Thiếu nguồn mặc định cho các môi trường không hỗ trợ `srcset`, khó bảo trì. | Thêm `src` hợp lý và đường dẫn thực. |
| Thiếu `alt` | Ảnh mang thông tin không có văn bản thay thế phù hợp. | Viết `alt` theo nội dung/chức năng; ảnh trang trí dùng `alt=""`. |
| Thiếu `width`/`height` và không dự trữ tỉ lệ | Nội dung có thể bị đẩy khi ảnh xuất hiện. | Khai báo kích thước theo tỉ lệ thực, dùng CSS đáp ứng. |
| Luôn tải ảnh lớn nhất bằng `src` | Thiết bị không cần mật độ cao có thể tải dữ liệu dư thừa. | Dùng ảnh cơ sở phù hợp và cung cấp ứng viên lớn qua `srcset`. |
| Đoán tệp đã tải chỉ dựa trên tên hoặc `devicePixelRatio` | Trình duyệt có quyền chọn ứng viên theo nhiều yếu tố. | Xem `currentSrc` và Network. |
| Dùng `sizes` để “chỉ định 2x” trong danh sách `x` | `sizes` phục vụ mô hình mô tả chiều rộng slot, không thay thế descriptor mật độ. | Dùng `1x`/`2x` cho bài toán mật độ; chuyển sang `w` + `sizes` khi layout linh hoạt. |
| Chọn `loading="lazy"` cho ảnh quan trọng phía trên đầu trang | Có thể làm ảnh trọng yếu xuất hiện muộn. | Dùng loading phù hợp theo vị trí và đo hiệu năng. |
| Nghĩ `src` sẽ tự tải khi `2x` bị 404 | `src` là nguồn mặc định, không phải cơ chế khôi phục lỗi bắt buộc. | Kiểm thử và sửa mọi đường dẫn, giữ `alt`. |

## 13. Bài tập thực hành

### Bài 1: Viết `srcset` cho ảnh mật độ cao

Một ảnh dự kiến hiển thị kích thước **300 × 180 pixel CSS**. Bạn có ba tệp đã xuất từ cùng một nguồn, cùng tỉ lệ 5:3:

~~~text
banner-300.jpg   300 × 180 pixel
banner-600.jpg   600 × 360 pixel
banner-900.jpg   900 × 540 pixel
~~~

**Yêu cầu:**

1. Viết thẻ `<img>` với `src` trỏ tới bản 300 × 180.
2. Khai báo `srcset` với `1x`, `2x` và `3x` đúng tệp.
3. Thêm `width`, `height` và văn bản `alt` phù hợp cho ảnh banner minh họa trang bài học.
4. Giải thích ảnh sẽ hiển thị kích thước nào theo CSS khi browser chọn bản `2x`.

### Bài 2: Tính mức chi tiết tham khảo

Ảnh hiển thị **240 × 160 pixel CSS**.

1. Ở DPR bằng 1, tệp 1x lý tưởng có kích thước tham khảo bao nhiêu?
2. Ở DPR bằng 2, tệp 2x tương ứng có kích thước tham khảo bao nhiêu?
3. Ở DPR bằng 3, tệp 3x tương ứng có kích thước tham khảo bao nhiêu?
4. Vì sao khi DPR bằng 2 không thể khẳng định trình duyệt chắc chắn tải bản `2x`?

### Bài 3: Phát hiện lỗi về tỉ lệ khung hình

Những tài nguyên sau được đặt vào cùng một danh sách `srcset`:

~~~text
cover-small.jpg   400 × 250
cover-large.jpg   800 × 600
~~~

**Yêu cầu:** Cho biết hai tệp có cùng tỉ lệ hay không. Đề xuất kích thước đúng cho biến thể `2x` nếu bản `1x` vẫn là 400 × 250.

### Bài 4: Phân biệt mật độ và chiều rộng

Một trang danh sách có ảnh thẻ bài rộng cố định 320 pixel CSS trên màn hình lớn. Một trang giới thiệu khác có ảnh banner rộng gần hết viewport trên điện thoại nhưng giới hạn 900 pixel CSS trên desktop.

**Yêu cầu:** Chọn hướng dùng descriptor `x` hay `w` kết hợp `sizes` cho mỗi trường hợp; giải thích ngắn gọn.

### Bài 5: Kiểm tra và giải thích kết quả thực tế

Sử dụng trang `index.html` phần 10 với các tệp ảnh thật:

1. In `window.devicePixelRatio` và `img.currentSrc` trong Console.
2. Quan sát tệp ảnh được tải trong Network.
3. Thử một môi trường DPR khác nếu công cụ cho phép.
4. Giải thích vì sao tệp được chọn không nhất thiết khớp chính xác với nhãn mật độ mà bạn dự đoán.
5. Cố ý làm hỏng **một tệp ảnh thử nghiệm**, ghi lại biểu hiện và cách giữ nội dung trang có thể hiểu được.

### Tự đối chiếu

**Bài 1:**

~~~html
<img
  src="banner-300.jpg"
  srcset="
    banner-300.jpg 1x,
    banner-600.jpg 2x,
    banner-900.jpg 3x
  "
  width="300"
  height="180"
  alt="Minh họa trang bài học HTML với các thẻ cấu trúc cơ bản">
~~~

Nếu CSS không thay đổi kích thước, bản `2x` vẫn được hiển thị khoảng **300 × 180 pixel CSS**; tệp nguồn có **600 × 360 pixel** để cung cấp nhiều chi tiết hơn.

**Bài 2:** 1x là **240 × 160**, 2x là **480 × 320**, 3x là **720 × 480** pixel ảnh. Đây là mức tham khảo theo phép nhân DPR, không phải mệnh lệnh chọn tệp. Trình duyệt có thể cân nhắc cache, mạng và thuật toán chọn ứng viên.

**Bài 3:** Tỉ lệ của ảnh nhỏ là `400/250 = 1,6`. Tỉ lệ ảnh lớn là `800/600 ≈ 1,33`; hai tỉ lệ **khác nhau**. Nếu tăng gấp đôi mỗi chiều từ 400 × 250, bản `2x` cần là **800 × 500 pixel**.

**Bài 4:** Thẻ ảnh có kích thước hiển thị khá cố định phù hợp với `x`; banner co giãn nhiều theo viewport nên ưu tiên xem xét `w` + `sizes`. Cả hai trường hợp vẫn cần tệp ảnh tồn tại, `alt` đúng và tối ưu kích thước tải.

**Bài 5:** Kết quả `currentSrc` và Network phụ thuộc môi trường thực nghiệm. Tiêu chí đúng là **biết cách quan sát**, không phải cố ép mọi thiết bị dùng cùng một tệp. Khi ứng viên được chọn lỗi, có thể thấy ảnh hỏng; nội dung bằng chữ và `alt` cần vẫn giúp người dùng nhận biết thông tin.

## 14. Checklist trước khi xuất bản

- [ ] Những tệp được đánh dấu `1x`, `2x`, `3x` thực sự có độ phân giải tương ứng với kích thước CSS dự kiến.
- [ ] Các biến thể theo mật độ biểu diễn **cùng ảnh**, cùng tỉ lệ khung hình và vùng cắt.
- [ ] `srcset` sử dụng đúng cú pháp URL + descriptor và phân tách bằng dấu phẩy; không trùng descriptor và không trộn `x` với `w`.
- [ ] `src` dẫn tới ảnh cơ sở hợp lệ; mọi đường dẫn ứng viên đều tồn tại khi triển khai.
- [ ] Không mặc định rằng browser luôn chọn tệp `2x` khi DPR bằng 2; đã xác minh bằng `currentSrc` và Network.
- [ ] Với ảnh có chiều rộng hiển thị thay đổi mạnh theo bố cục, đã xem xét `w` + `sizes`.
- [ ] Thẻ ảnh có `alt` phù hợp; thông tin quan trọng không chỉ được truyền bằng hình.
- [ ] Tỉ lệ ảnh được dự trữ bằng `width`/`height` hoặc cơ chế layout phù hợp để hạn chế dịch chuyển bố cục khi tải chậm.
- [ ] Tệp ảnh được tối ưu về dung lượng và định dạng, không tự động tải bản lớn nhất cho mọi người.
- [ ] Không dùng `loading="lazy"` một cách máy móc cho ảnh trọng yếu trong vùng nhìn thấy ban đầu.
- [ ] Đã thử ảnh lỗi, trang thiếu CSS/JavaScript và các môi trường DPR khác nhau khi có điều kiện.
- [ ] Đã kiểm tra trên bản HTML/tài nguyên thực tế được phân phối, không chỉ trên tên tệp hoặc dự đoán từ mã nguồn.

**Ghi nhớ:** `srcset` với `1x`, `2x` và `3x` cho phép một phần tử `<img>` **đề xuất nhiều độ phân giải của cùng hình ảnh**. Trình duyệt chọn tài nguyên; `width`, `height` và CSS định hình không gian hiển thị; `alt` truyền đạt ý nghĩa khi ảnh không xem được. Khi phối hợp đúng, ảnh vừa có cơ hội sắc nét trên màn hình mật độ cao, vừa tránh tải dữ liệu không cần thiết và giữ trang dễ sử dụng khi mạng chậm hoặc tài nguyên gặp lỗi.
