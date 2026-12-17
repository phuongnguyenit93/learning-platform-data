# Cân đối chất lượng, dung lượng và số biến thể tài nguyên

> **Chương:** Ảnh thích ứng  
> **Trọng tâm:** Chọn kích thước, định dạng, mức nén và số phiên bản ảnh vừa đủ để nội dung vẫn rõ nét trên những màn hình khác nhau mà không tải quá nhiều byte hoặc tạo ra quá nhiều tệp cần quản lý.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ba yếu tố cần cân đối khi cung cấp ảnh thích ứng: **chất lượng nhìn thấy**, **dung lượng truyền tải** và **số biến thể ảnh**.
2. Phân biệt kích thước hiển thị bằng **CSS pixel**, kích thước ảnh bằng **pixel nguồn** và mật độ điểm ảnh thiết bị (**DPR**).
3. Dùng `srcset` với mô tả `w` và `sizes` để gợi ý cho trình duyệt chọn tài nguyên phù hợp, thay vì ép mọi thiết bị tải cùng một ảnh lớn.
4. Biết khi nào dùng `srcset` với `1x`/`2x`, `<picture>` với các định dạng ảnh, hoặc nguồn ảnh được cắt khác nhau theo bố cục (*art direction*).
5. So sánh JPEG, WebP, AVIF, PNG và SVG theo đặc tính nội dung, khả năng tương thích và chi phí tải.
6. Tính số biến thể ảnh, ước lượng chi phí lưu trữ, xác định nhóm kích thước hợp lý và tránh tạo tổ hợp không cần thiết.
7. Chọn chiến lược tải ảnh quan trọng hoặc ảnh nằm ngoài màn hình đầu tiên, dự trữ không gian bố cục và cung cấp văn bản thay thế.
8. Thiết lập quy trình kiểm tra bằng trình duyệt để xác minh ảnh được chọn đúng, không vỡ nét quá mức, không tải quá nặng và vẫn có nội dung sử dụng được khi tài nguyên gặp lỗi.

## 1. Bài toán thực tế: ảnh đẹp nhưng tải quá nặng

Giả sử trang chi tiết khóa HTML có một ảnh giới thiệu đặt ở đầu trang. Ảnh gốc rộng 2.400 pixel, nhưng trên điện thoại vùng hiển thị ảnh chỉ rộng khoảng 360 CSS pixel. Nếu mọi thiết bị đều tải ảnh 2.400 pixel, nhiều người dùng sẽ phải tải dữ liệu lớn hơn nhu cầu thực tế.

Ở chiều ngược lại, nếu chỉ tạo một ảnh 360 pixel cho tất cả thiết bị, ảnh có thể bị mờ trên màn hình lớn hoặc màn hình có mật độ điểm ảnh cao. Nếu bạn giải quyết bằng cách xuất mọi độ rộng từ 300 đến 2.400 pixel, dưới nhiều định dạng và nhiều kiểu cắt ảnh, kho tài nguyên sẽ phình to và quy trình triển khai khó bảo trì.

Ba câu hỏi luôn phải đặt cùng nhau:

| Mục tiêu | Câu hỏi cần trả lời | Rủi ro nếu chỉ tối ưu mục tiêu này |
| --- | --- | --- |
| **Chất lượng** | Ảnh có đủ rõ tại kích thước người dùng thực sự nhìn thấy không? | Dùng ảnh quá lớn hoặc mức nén quá thấp khiến tải chậm. |
| **Dung lượng** | Người dùng phải tải bao nhiêu KB cho ảnh phù hợp? | Nén quá mạnh khiến ảnh bệt màu, mất chữ hoặc chi tiết. |
| **Số biến thể** | Cần tạo, lưu, kiểm thử và cập nhật bao nhiêu tệp? | Xuất quá nhiều phiên bản làm tăng chi phí vận hành và khả năng sai lệch. |

Không có một “kích thước tốt nhất” cho mọi ảnh. Một logo vector, ảnh chân dung giảng viên, ảnh chụp màn hình có chữ và ảnh bìa khóa học có yêu cầu rất khác nhau.

**Nguyên tắc:** Tối ưu **ảnh được hiển thị trong ngữ cảnh cụ thể**, không tối ưu con số KB hoặc số pixel riêng lẻ.

## 2. Ba đại lượng cần hiểu trước khi chọn biến thể

### 2.1. CSS pixel: ảnh được bố trí rộng bao nhiêu?

Một vùng ảnh có thể rộng 360 CSS pixel trên điện thoại và 700 CSS pixel trên máy tính. Đây là **kích thước trong bố cục CSS**, không phải số pixel vật lý của màn hình.

~~~css
.anh-khoa-hoc {
  display: block;
  width: 100%;
  max-width: 700px;
  height: auto;
}
~~~

Ví dụ trên cho ảnh giãn theo vùng chứa nhưng không vượt quá 700 CSS pixel. Nếu vùng chứa rộng 360 pixel thì ảnh hiển thị rộng 360 pixel; nếu vùng chứa rộng 1.000 pixel thì ảnh chỉ hiển thị rộng tối đa 700 pixel.

### 2.2. Pixel nguồn: tệp ảnh có bao nhiêu điểm ảnh?

Một tệp JPEG có kích thước 800 × 533 pixel chứa gần 426.400 pixel ảnh. Tệp 1.600 × 1.067 pixel chứa hơn bốn lần số pixel đó, dù dung lượng nén **không nhất thiết** tăng chính xác bốn lần vì thuật toán nén còn phụ thuộc chi tiết ảnh.

Kích thước pixel là yếu tố ảnh hưởng tới độ rõ khi phóng hoặc hiển thị trên thiết bị mật độ cao, nhưng **không đủ** để dự đoán dung lượng. Hai tệp 800 × 533 pixel có thể rất khác KB nếu một ảnh là phong cảnh nhiều chi tiết, còn ảnh kia là nền đơn sắc.

### 2.3. DPR: cùng chiều rộng CSS nhưng nhu cầu pixel có thể khác

**Device Pixel Ratio (DPR)** mô tả mối quan hệ giữa pixel vật lý và CSS pixel của thiết bị trong ngữ cảnh hiển thị.

Một ước lượng ban đầu cho nhu cầu độ rộng ảnh:

\[
W_{\text{mong muốn}} \approx W_{\text{hiển thị (CSS px)}} \times \text{DPR}
\]

Ví dụ:

| Vùng hiển thị | DPR giả định | Độ rộng pixel nguồn tham khảo |
| --- | ---: | ---: |
| 360 CSS px | 1 | 360 px |
| 360 CSS px | 2 | 720 px |
| 700 CSS px | 1 | 700 px |
| 700 CSS px | 2 | 1.400 px |

Các số trên là **mốc thiết kế tham khảo**, không phải mệnh lệnh bắt trình duyệt tải đúng tệp có độ rộng đó. Trình duyệt còn xét các ứng viên có sẵn, thuật toán lựa chọn, mức phóng to, điều kiện mạng và các yếu tố triển khai. Bạn cũng không nhất thiết phải cung cấp mọi độ rộng theo DPR tối đa: ở một số ảnh, lợi ích thị giác của biến thể lớn hơn rất ít so với chi phí byte tăng thêm.

### 2.4. Chất lượng cảm nhận khác độ phân giải

Một ảnh 1.600 pixel bị nén mạnh có thể nhìn xấu hơn ảnh 1.200 pixel được nén hợp lý. Các yếu tố chất lượng thường gồm:

- **Độ nét:** chi tiết khuôn mặt, vật thể, biểu đồ và chữ nhỏ có còn đọc được không?
- **Hiện tượng nén:** có khối vuông, nhòe, quầng ở cạnh chữ hoặc vệt màu không?
- **Màu sắc:** màu thương hiệu, vùng chuyển sắc và độ tương phản có bị sai khác rõ rệt không?
- **Bố cục/cắt ảnh:** chủ thể quan trọng có bị cắt khỏi khung khi lên màn hình hẹp không?
- **Kích thước hiển thị:** khác biệt quan sát ở 700 CSS pixel có thể không giống khác biệt khi phóng ảnh lên toàn màn hình.

Vì vậy, hãy đánh giá bằng **ảnh hiển thị ở kích thước sử dụng thực tế**, không chỉ mở ảnh ở 100% pixel trong phần mềm chỉnh sửa.

## 3. Một ảnh cho mọi thiết bị: đơn giản nhưng thường lãng phí

Ví dụ đơn giản nhất:

~~~html
<img
  src="/images/khoa-html-1600.jpg"
  width="1200"
  height="800"
  alt="Giảng viên đang hướng dẫn một nhóm học viên viết HTML">
~~~

~~~css
img {
  max-width: 100%;
  height: auto;
}
~~~

CSS giúp ảnh **không tràn khung**, nhưng không làm giảm số byte của tệp được tải: điện thoại vẫn có thể tải ảnh 1.600 pixel.

Ở đây `width="1200"` và `height="800"` cho trình duyệt biết **tỷ lệ khung hình dự kiến 3:2** để dự trữ không gian bố cục; giá trị của hai thuộc tính không phải lời yêu cầu phải tải tệp đúng 1.200 pixel. Nên dùng cặp kích thước phản ánh tỷ lệ thực của các ảnh ứng viên.

Trong ví dụ của toàn bài, các đường dẫn ảnh đều mang tính minh họa. Khi triển khai, phải **thực sự tạo và phục vụ** các tệp tương ứng; HTML không tự tạo ra biến thể.

## 4. `srcset` và `sizes`: cho trình duyệt chọn ảnh theo bố cục

Với ảnh chụp có **cùng nội dung và cùng tỷ lệ khung hình**, ta có thể tạo một số bản có độ rộng khác nhau rồi khai báo trong `srcset`.

### 4.1. Mẫu dùng mô tả `w`

~~~html
<img
  src="/images/khoa-html-800.jpg"
  srcset="
    /images/khoa-html-480.jpg 480w,
    /images/khoa-html-800.jpg 800w,
    /images/khoa-html-1200.jpg 1200w,
    /images/khoa-html-1600.jpg 1600w
  "
  sizes="(max-width: 732px) calc(100vw - 32px), 700px"
  width="1200"
  height="800"
  alt="Giảng viên hướng dẫn học viên viết một trang HTML">
~~~

~~~css
.noi-dung-bai-hoc {
  max-width: 700px;
  margin-inline: auto;
  padding-inline: 16px;
}

.noi-dung-bai-hoc img {
  display: block;
  width: 100%;
  height: auto;
}
~~~

**Giả định bố cục:** ảnh nằm trong một vùng có tối đa 700 CSS pixel **phần nội dung**, với đệm 16 pixel mỗi phía trên màn hình hẹp. Mốc `732px` minh họa độ rộng khung chứa 700 + 16 + 16. Trong dự án thật, `sizes` phải tương ứng với CSS thực tế và những phần tử bao quanh ảnh.

Các thành phần có ý nghĩa:

- `src`: tệp dự phòng cho các môi trường không sử dụng được `srcset`; ở đây chọn bản 800 pixel thay vì bản lớn nhất.
- `srcset`: tập ứng viên kèm **độ rộng nội tại thật của từng tệp**. `480w` nghĩa là ảnh tương ứng thực sự rộng 480 pixel.
- `sizes`: mô tả **độ rộng ảnh dự kiến hiển thị trong bố cục**, theo các điều kiện phương tiện. Trình duyệt dùng thông tin này cùng DPR để lựa chọn ứng viên.
- `width` và `height`: cung cấp tỷ lệ khung hình, giúp tránh thay đổi bố cục khi ảnh tải về.
- `alt`: mô tả nội dung có ý nghĩa của ảnh cho trường hợp ảnh không hiển thị và cho công nghệ hỗ trợ.

Với `srcset` dùng mô tả độ rộng `w`, cần khai báo `sizes` phù hợp; nếu không có thông tin kích thước tương ứng, trình duyệt trong các ngữ cảnh thông thường có thể coi ảnh sẽ hiển thị khoảng `100vw`, khiến lựa chọn tài nguyên kém chính xác.

**Không lấy breakpoint CSS làm thay thế cho độ rộng nguồn.** `480w` không có nghĩa “chỉ tải ảnh này khi viewport 480 pixel”; nó mô tả kích thước **tệp ứng viên**.

### 4.2. Trình duyệt chọn ứng viên thế nào?

Giả sử ảnh được hiển thị khoảng 360 CSS pixel trên thiết bị DPR 2. Nhu cầu tham khảo là 720 pixel. Trong danh sách 480, 800, 1.200, 1.600, bản 800 pixel là một lựa chọn hợp lý.

Nếu ảnh hiển thị 700 CSS pixel trên DPR 2, nhu cầu tham khảo là 1.400 pixel. Bản 1.600 pixel có thể phù hợp hơn bản 1.200 pixel khi cần giữ độ nét.

Tuy nhiên, lựa chọn cuối cùng **thuộc về trình duyệt**. Trình duyệt có thể cân nhắc cache, băng thông, thuật toán tối ưu hoặc những yếu tố khác. Đừng viết logic dựa trên giả định “thiết bị DPR 2 chắc chắn sẽ tải bản 2x”. Hãy xem `currentSrc` và Network trong DevTools để biết tệp thật sự được sử dụng.

### 4.3. Khi nào dùng `1x` và `2x`?

Với hình có kích thước hiển thị gần như cố định, ví dụ một ảnh đại diện rộng 64 CSS pixel, có thể dùng **mô tả mật độ**:

~~~html
<img
  src="/images/giang-vien-64.jpg"
  srcset="
    /images/giang-vien-64.jpg 1x,
    /images/giang-vien-128.jpg 2x
  "
  width="64"
  height="64"
  alt="Chân dung giảng viên Minh">
~~~

Mẫu này phù hợp khi ảnh được bố trí ổn định ở khoảng 64 × 64 CSS pixel. Không trộn `1x`/`2x` với mô tả `480w`/`800w` **trong cùng một giá trị `srcset`**. Với ảnh thay đổi mạnh theo chiều rộng bố cục, dạng `w` kết hợp `sizes` thường linh hoạt hơn.

### 4.4. `sizes` sai gây tải lãng phí hoặc ảnh mờ

Giả sử một thẻ ảnh hiển thị ở 50% độ rộng viewport nhưng `sizes="100vw"`. Trình duyệt được báo rằng ảnh sẽ rộng cả màn hình và có thể chọn tệp lớn hơn nhu cầu.

Ngược lại, nếu ảnh hiển thị 700 CSS pixel mà `sizes="200px"`, trình duyệt có thể chọn nguồn quá nhỏ và ảnh bị giảm độ nét.

**Quy tắc:** `sizes` mô tả độ rộng **rendered CSS** của ảnh; `srcset` mô tả độ rộng **nguồn**. Hai thông tin này phải hợp tác với nhau. Kiểm tra trên từng bố cục, kể cả bố cục có sidebar hoặc card nhiều cột.

## 5. Chọn định dạng ảnh: chất lượng không chỉ do số pixel

Định dạng có thể ảnh hưởng đáng kể đến dung lượng ở mức chất lượng nhìn thấy tương đương, nhưng kết quả **phụ thuộc nội dung ảnh và bộ mã hóa cụ thể**.

| Định dạng | Tình huống thường phù hợp | Điều cần cân nhắc |
| --- | --- | --- |
| **JPEG** | Ảnh chụp, ảnh có nhiều tông màu; cần dự phòng tương thích rộng | Nén mất dữ liệu; không hỗ trợ alpha trong dạng JPEG thông dụng. |
| **WebP** | Nhiều ảnh chụp và đồ họa, có bản nén mất dữ liệu hoặc không mất dữ liệu | Thường cho dung lượng tốt nhưng vẫn phải so sánh chất lượng thực tế. |
| **AVIF** | Ảnh có thể hưởng lợi từ nén hiện đại và hỗ trợ trình duyệt phù hợp | Kết quả nén tốt phụ thuộc ảnh; mã hóa/xử lý có thể tốn tài nguyên và cần kiểm thử tương thích. |
| **PNG** | Sơ đồ, ảnh cần độ chính xác pixel hoặc transparency theo nhu cầu | Có thể rất lớn đối với ảnh chụp nhiều chi tiết; nén không mất dữ liệu. |
| **SVG** | Logo, biểu tượng và đồ họa vector phù hợp | Phù hợp với hình dạng, đường nét; không phải lựa chọn mặc định cho ảnh chụp. Cần xử lý SVG từ nguồn không tin cậy an toàn. |

**Không có xếp hạng tuyệt đối.** Một ảnh chụp có thể giảm mạnh dung lượng khi chuyển từ PNG sang WebP; nhưng một hình đồ thị sắc nét với ít màu có thể hoạt động tốt bằng SVG hoặc PNG. Hãy chọn định dạng theo loại nội dung rồi đánh giá bằng kết quả thực tế.

### 5.1. Ưu tiên ảnh đúng nội dung trước khi tối ưu định dạng

Nếu ảnh gồm ảnh chụp giảng viên đang đứng cạnh màn hình có nhiều dòng chữ nhỏ, chỉ nén mạnh để đạt chỉ tiêu KB có thể khiến chữ không còn đọc được. Khi chữ là thông tin quan trọng, hãy:

- Cung cấp thông tin đó bằng **văn bản HTML thực**, thay vì buộc người đọc giải mã chữ bên trong ảnh.
- Chọn ảnh chụp rõ hơn, crop hợp lý hoặc bổ sung chú thích.
- Giữ mức nén đủ để các chi tiết có vai trò vẫn đọc được.

Ảnh không nên là cách duy nhất cung cấp lời hướng dẫn thực hành. Một trang học tốt vẫn đọc được mục tiêu và các bước từ HTML nếu ảnh tải thất bại.

### 5.2. `<picture>` để cung cấp định dạng hiện đại và dự phòng

~~~html
<picture>
  <source
    type="image/avif"
    srcset="
      /images/khoa-html-480.avif 480w,
      /images/khoa-html-800.avif 800w,
      /images/khoa-html-1200.avif 1200w,
      /images/khoa-html-1600.avif 1600w
    "
    sizes="(max-width: 732px) calc(100vw - 32px), 700px">

  <source
    type="image/webp"
    srcset="
      /images/khoa-html-480.webp 480w,
      /images/khoa-html-800.webp 800w,
      /images/khoa-html-1200.webp 1200w,
      /images/khoa-html-1600.webp 1600w
    "
    sizes="(max-width: 732px) calc(100vw - 32px), 700px">

  <img
    src="/images/khoa-html-800.jpg"
    srcset="
      /images/khoa-html-480.jpg 480w,
      /images/khoa-html-800.jpg 800w,
      /images/khoa-html-1200.jpg 1200w,
      /images/khoa-html-1600.jpg 1600w
    "
    sizes="(max-width: 732px) calc(100vw - 32px), 700px"
    width="1200"
    height="800"
    alt="Giảng viên hướng dẫn một nhóm học viên viết HTML">
</picture>
~~~

Ở đây:

1. `<source type="image/avif">` cung cấp nhóm ứng viên AVIF cho trình duyệt hỗ trợ.
2. Nếu định dạng đó không được hỗ trợ, trình duyệt có thể xét nhóm `image/webp`.
3. `<img>` là **phần tử bắt buộc để hiển thị ảnh** và cũng cung cấp nguồn JPEG dự phòng; thông tin `alt` nằm tại đây.
4. Mỗi nhóm nguồn có `srcset` dùng `w` nên cần `sizes` phù hợp.
5. Tất cả nguồn trong ví dụ phải mô tả **cùng một nội dung**, cùng tỷ lệ 3:2 và có độ rộng khớp với mô tả.

Việc chọn nguồn theo `type` là **dự phòng khả năng hỗ trợ định dạng**, không phải một bộ xử lý lỗi mạng hoàn chỉnh. Nếu trình duyệt đã chọn một tệp AVIF nhưng URL đó trả lỗi 404, không thể mặc định rằng trình duyệt sẽ tự thử tiếp bản WebP hoặc JPEG. Vì vậy, phải kiểm tra từng URL ảnh có thật và trả nội dung đúng loại.

### 5.3. Khi có nhiều định dạng, số biến thể tăng rất nhanh

Với **4 độ rộng × 3 định dạng**, một ảnh gốc đã tạo ra **12 tệp xuất**. Nếu có hai kiểu cắt ảnh độc lập cho màn hình rộng và hẹp, số bản có thể thành **24** trước khi tính các ngôn ngữ hoặc phiên bản thiết kế khác.

Nhưng **12 tệp trên máy chủ không có nghĩa một lượt xem tải cả 12**. Trình duyệt thường chọn một nguồn thích hợp cho một lần hiển thị ảnh; chi phí lớn nhất nằm ở việc tạo, lưu trữ, quản lý và cache nhiều phiên bản, còn chi phí truyền tải của mỗi người dùng phụ thuộc tài nguyên **thật sự được chọn**.

## 6. Cắt ảnh theo bố cục (*art direction*) chỉ khi cần

Đôi khi một bức ảnh ngang dùng cho desktop không thể thu nhỏ nguyên vẹn trên màn hình hẹp: khuôn mặt chủ thể quá nhỏ hoặc thông tin chính lệch ra ngoài vùng nhìn. Khi đó có thể tạo **hai bố cục cắt ảnh** giữ cùng ý nghĩa:

~~~html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="
      /images/giang-vien-mobile-480.jpg 480w,
      /images/giang-vien-mobile-800.jpg 800w
    "
    sizes="100vw">

  <img
    src="/images/giang-vien-desktop-1200.jpg"
    srcset="
      /images/giang-vien-desktop-800.jpg 800w,
      /images/giang-vien-desktop-1200.jpg 1200w,
      /images/giang-vien-desktop-1600.jpg 1600w
    "
    sizes="(max-width: 1000px) 100vw, 1000px"
    alt="Giảng viên đang hướng dẫn học viên tại phòng thực hành">
</picture>
~~~

Đây là ví dụ **art direction**: nguồn mobile ưu tiên một ảnh crop riêng, còn ảnh mặc định ưu tiên bản ngang. Khi dùng khác tỷ lệ, phải kiểm tra kích thước bố cục và dự trữ không gian phù hợp để tránh nhảy giao diện. Thực tế có thể dùng CSS `aspect-ratio` hoặc các thuộc tính kích thước thích hợp theo breakpoint; không nên tái sử dụng một tỷ lệ cố định không đúng cho mọi crop.

**Không phải ảnh nào cũng cần hai crop.** Một ảnh đã rõ ở tất cả bố cục, hoặc ảnh chứa sơ đồ không được mất phần tử, thường nên dùng cùng nội dung/crop ở nhiều độ rộng. Crop mới chỉ đáng tạo khi nó **cải thiện việc nhận diện chủ thể hoặc cách đọc nội dung** đủ rõ.

Nếu crop làm mất thông tin quan trọng, cần đổi bố cục hoặc bổ sung văn bản, không chỉ tăng số biến thể.

## 7. Tính số biến thể và chi phí vận hành

Tối ưu ảnh thích ứng không chỉ là tối ưu mạng. Mỗi bản xuất thêm có thể cần được:

- Tạo khi cập nhật ảnh nguồn.
- Kiểm tra có đúng tỷ lệ, crop, kích thước và định dạng.
- Lưu trữ, phân phối qua máy chủ hoặc CDN.
- Đặt tên, cấu hình cache và làm mới khi nguồn thay đổi.
- Kiểm thử trên những trình duyệt và bố cục liên quan.

### 7.1. Công thức ước lượng đơn giản

Khi mọi crop có cùng số độ rộng và định dạng:

\[
N_{\text{tệp}} = N_{\text{crop}} \times N_{\text{độ rộng}} \times N_{\text{định dạng}}
\]

Ví dụ:

| Phương án | Số crop | Độ rộng / crop | Định dạng | Tổng bản xuất |
| --- | ---: | ---: | ---: | ---: |
| Một JPEG duy nhất | 1 | 1 | 1 | 1 |
| JPEG thích ứng | 1 | 4 | 1 | 4 |
| JPEG + WebP | 1 | 4 | 2 | 8 |
| JPEG + WebP + AVIF | 1 | 4 | 3 | 12 |
| Hai crop, ba định dạng | 2 | 4 | 3 | 24 |

Đây là **mô hình đơn giản để lập kế hoạch**. Nếu crop mobile chỉ cần hai độ rộng, còn crop desktop cần ba độ rộng, công thức phù hợp hơn là cộng các nhóm:

\[
N_{\text{tệp}} = \sum_{\text{crop}} N_{\text{độ rộng của crop}} \times N_{\text{định dạng của crop}}
\]

Ví dụ hai crop, mỗi crop dùng JPEG và WebP: mobile có 2 độ rộng, desktop có 3 độ rộng thì tổng số bản là `(2 + 3) × 2 = 10`, **không nhất thiết phải tạo 12 hoặc 24 bản**.

### 7.2. Bộ số liệu giả định để so sánh

Bảng sau là **dữ liệu minh họa được đặt ra cho bài tập**, **không phải kết quả đo benchmark của các định dạng**. Giả định các bản cùng nội dung/crop 3:2 và được chọn ở mức chất lượng cảm nhận gần tương đương trong mục tiêu bài học.

| Độ rộng nguồn | JPEG (KB) | WebP (KB) | AVIF (KB) |
| --- | ---: | ---: | ---: |
| 480 px | 55 | 37 | 30 |
| 800 px | 120 | 78 | 63 |
| 1.200 px | 230 | 146 | 126 |
| 1.600 px | 380 | 245 | 213 |
| **Tổng lưu 4 bản** | **785** | **506** | **432** |

Nếu xuất đủ 12 tệp cho một crop, tổng dung lượng giả định:

\[
785 + 506 + 432 = 1.723 \text{ KB}
\]

Nếu xuất hai crop đều có bộ tệp y hệt về dung lượng, tổng giả định:

\[
1.723 \times 2 = 3.446 \text{ KB}
\]

Con số này đo **tổng byte của các file đã lưu**, không phải dữ liệu mỗi người dùng phải tải. Nó cũng chưa tính overhead của hệ thống lưu trữ, CDN hoặc phiên bản cache.

### 7.3. So sánh công bằng phải cùng độ rộng và chất lượng cảm nhận

Trong dữ liệu ví dụ, tại **800 px**:

- JPEG: 120 KB.
- WebP: 78 KB.
- AVIF: 63 KB.

WebP giả định giảm:

\[
\frac{120 - 78}{120} \times 100\% = 35\%
\]

So với JPEG 800 px, AVIF giả định giảm:

\[
\frac{120 - 63}{120} \times 100\% = 47{,}5\%
\]

Nhưng không thể kết luận “WebP luôn giảm 35%” hay “AVIF luôn giảm 47,5%” vì các số chỉ là **giả định của ví dụ**. Kết luận thực tế phải dựa vào chính ảnh nguồn, công cụ mã hóa, mức nén và kiểm tra thị giác.

Một phép so sánh **không công bằng** là lấy JPEG 1.600 px so với WebP 480 px rồi gán toàn bộ chênh lệch cho định dạng. Sự khác biệt đó còn đến từ kích thước pixel.

## 8. Làm thế nào chọn số độ rộng vừa đủ?

### 8.1. Bắt đầu từ kích thước ảnh thực sự được hiển thị

Đừng chọn danh sách độ rộng chỉ vì quen dùng các số 320, 640, 960, 1280. Hãy đo:

1. Ảnh chiếm bao nhiêu CSS pixel trong bố cục mobile, tablet và desktop?
2. Có những trường hợp phổ biến nào ở DPR 1 và DPR 2?
3. Ảnh được phóng lên toàn màn hình hay chỉ là thumbnail nhỏ?
4. Giới hạn độ phân giải của ảnh nguồn là bao nhiêu?
5. Độ nét tăng thêm có thật sự đáng để tải nhiều hơn trên các thiết bị mục tiêu không?

Ví dụ, với vùng hiển thị có chiều rộng điển hình 360–700 CSS pixel và mục tiêu tham khảo đến khoảng DPR 2, các ứng viên **480, 800, 1.200 và 1.600 px** là một bộ bắt đầu hợp lý để kiểm thử, không phải quy tắc cứng.

### 8.2. Khoảng cách giữa các biến thể

Nếu các bản chỉ chênh nhau 40 hoặc 50 pixel, việc thêm nhiều tệp có thể đem lại rất ít lợi ích về byte và chất lượng. Ngược lại, nếu chỉ có bản 320 và 2.400 pixel, trình duyệt có ít lựa chọn ở vùng hiển thị trung bình.

Hãy chọn một số mốc có khoảng cách đủ ý nghĩa. Đo lưu lượng thực tế sau đó điều chỉnh; **không cần tạo một kích thước cho mỗi viewport**.

### 8.3. Bắt đầu ít rồi mở rộng dựa trên bằng chứng

Một quy trình hợp lý cho mỗi loại ảnh:

1. Chọn **một định dạng dự phòng đáng tin cậy** và vài độ rộng.
2. Kiểm tra chất lượng trên các bố cục mục tiêu.
3. Thêm một định dạng hiện đại nếu giảm byte rõ ràng mà không tăng độ phức tạp quá mức.
4. Thêm crop riêng chỉ khi bố cục nhỏ làm mất nội dung quan trọng.
5. Chỉ thêm độ rộng mới nếu Network cho thấy nhiều lượt tải có lựa chọn đang quá lớn hoặc quá nhỏ.

Không phải dự án nào cũng cần JPEG + WebP + AVIF cho **tất cả ảnh**. Với một icon SVG dùng lại khắp trang, bài toán số biến thể gần như khác hẳn ảnh chụp bìa lớn.

### 8.4. Kiểm soát biến thể bằng quy ước tạo và cache

Nếu có hệ thống dựng ảnh tự động hoặc CDN biến đổi ảnh theo tham số, vẫn cần giới hạn kích thước cho phép để tránh phát sinh vô số biến thể từ những giá trị chiều rộng tùy ý.

Ví dụ quy ước:

~~~text
Ảnh khóa học: 480 / 800 / 1200 / 1600 px
Định dạng xuất: WebP + JPEG dự phòng
Tỷ lệ khung hình: 3:2
Crop riêng: chỉ với ảnh bìa thật sự cần
Tên tệp minh họa: khoa-html-800.webp
~~~

Thông số xuất, chính sách cache và cách xử lý ảnh nguồn nên được quản lý nhất quán trong quy trình biên tập. Khi cập nhật ảnh nguồn, những biến thể liên quan cần được tạo lại và cache phải được làm mới đúng cách; không để một bản 480 px là ảnh mới còn bản 1.200 px là ảnh cũ.

## 9. Ưu tiên tải đúng ảnh: dung lượng thấp vẫn chưa đủ

Hiệu suất ảnh ảnh hưởng đến thời điểm nội dung trở nên hữu dụng. Với ảnh trong màn hình đầu, đặc biệt ảnh chính của trang, việc trì hoãn tải có thể làm chậm sự xuất hiện nội dung quan trọng. Ngược lại, tải quá sớm tất cả ảnh phía dưới sẽ tiêu tốn băng thông.

### 9.1. Ảnh quan trọng trong màn hình đầu

~~~html
<img
  src="/images/khoa-html-800.jpg"
  srcset="
    /images/khoa-html-480.jpg 480w,
    /images/khoa-html-800.jpg 800w,
    /images/khoa-html-1200.jpg 1200w,
    /images/khoa-html-1600.jpg 1600w
  "
  sizes="(max-width: 732px) calc(100vw - 32px), 700px"
  width="1200"
  height="800"
  fetchpriority="high"
  alt="Giảng viên giải thích cấu trúc trang HTML">
~~~

`fetchpriority="high"` là **gợi ý ưu tiên tải**, không phải bảo đảm thứ tự mạng. Chỉ cân nhắc cho một ảnh thực sự quan trọng đối với nội dung xuất hiện sớm, thường liên quan đến chỉ số **Largest Contentful Paint (LCP)**. Không gắn `fetchpriority="high"` lên toàn bộ thư viện ảnh.

Với ảnh xuất hiện ngay trong màn hình đầu, **tránh mặc định gắn `loading="lazy"`**, vì có thể trì hoãn việc tải ảnh mà người dùng cần thấy sớm.

### 9.2. Ảnh phía dưới màn hình đầu

~~~html
<img
  src="/images/bai-tap-800.jpg"
  srcset="
    /images/bai-tap-480.jpg 480w,
    /images/bai-tap-800.jpg 800w,
    /images/bai-tap-1200.jpg 1200w
  "
  sizes="(max-width: 732px) calc(100vw - 32px), 700px"
  width="1200"
  height="800"
  loading="lazy"
  decoding="async"
  alt="Ảnh chụp màn hình ví dụ có danh sách HTML">
~~~

`loading="lazy"` cho phép trình duyệt trì hoãn tải ảnh không cần thiết ngay lập tức; `decoding="async"` là gợi ý giải mã bất đồng bộ. Cả hai **không** tạo ra ảnh nhỏ hơn: muốn giảm byte, vẫn phải chọn biến thể thích hợp và nén hợp lý.

Hành vi lazy loading có những điều kiện và giới hạn theo trình duyệt; cần thử thực tế. Đặc biệt khi muốn nội dung vẫn hoạt động nếu JavaScript không chạy, kiểm tra xem chiến lược lazy load trên trình duyệt mục tiêu có ảnh hưởng đến việc hiển thị ảnh thiết yếu không. Không dùng JavaScript tùy chỉnh làm **cách duy nhất** gán `src` cho tất cả ảnh nội dung.

### 9.3. Dự trữ tỷ lệ để tránh xô lệch bố cục

~~~html
<img
  src="/images/khoa-html-800.jpg"
  width="1200"
  height="800"
  alt="Lớp học HTML">
~~~

~~~css
img {
  max-width: 100%;
  height: auto;
}
~~~

Cặp `width`/`height` cung cấp tỷ lệ để trình duyệt có thể dự trữ chiều cao tương ứng khi chưa có ảnh. Điều này giúp hạn chế **Cumulative Layout Shift (CLS)**. Với ảnh có nhiều crop khác tỷ lệ, cần xử lý tỷ lệ theo bố cục thay vì gán sai kích thước của một crop cho tất cả nguồn.

## 10. Ảnh có ngữ nghĩa: giảm byte nhưng không giảm thông tin

Ảnh thích ứng vẫn là nội dung HTML. Phần tử `<img>` cần thuộc tính `alt` thích hợp theo vai trò của ảnh, dù ảnh được cung cấp bởi `srcset` hay `<picture>`.

### 10.1. Ảnh mang thông tin

~~~html
<figure>
  <img
    src="/images/so-do-dom-800.png"
    width="800"
    height="500"
    alt="Sơ đồ DOM: html chứa head và body; body chứa header, main và footer">
  <figcaption>Sơ đồ cấu trúc DOM của một trang HTML đơn giản.</figcaption>
</figure>
~~~

`alt` mô tả ý nghĩa quan trọng mà hình truyền tải; `figcaption` có thể cung cấp chú thích và ngữ cảnh chung. Với sơ đồ phức tạp, cần bổ sung giải thích dạng văn bản trong trang, không cố nhồi mọi chi tiết vào một thuộc tính `alt` quá dài.

### 10.2. Ảnh chỉ trang trí

~~~html
<img
  src="/images/hoa-van-nhe.svg"
  width="240"
  height="80"
  alt="">
~~~

Với ảnh thuần trang trí không cung cấp nội dung riêng, `alt=""` thường phù hợp để công nghệ hỗ trợ không đọc một mô tả vô ích.

### 10.3. Khi tài nguyên không tải được

Nếu ảnh lỗi mạng, không tải được hoặc bị chặn:

- Phần tử `<img>` và `alt` vẫn có giá trị ngữ nghĩa; cách hiển thị trực quan của văn bản thay thế tùy trình duyệt.
- Tiêu đề, mô tả và các bước hướng dẫn **nên hiện diện bằng HTML**, không chỉ nằm bên trong ảnh.
- Nếu ảnh là biểu đồ hoặc sơ đồ chứa dữ liệu thiết yếu, cung cấp bảng hoặc đoạn diễn giải thay thế.
- Nếu ảnh là một liên kết, tên liên kết vẫn cần ý nghĩa ngay cả khi ảnh không xuất hiện.

Đừng coi `<picture>` với nhiều định dạng là cơ chế tự bảo đảm tải thành công nếu **mọi URL đều sai** hoặc máy chủ lỗi. Tính bền vững đến từ nội dung thay thế, các URL hợp lệ và quy trình xử lý lỗi phù hợp.

## 11. Quy trình kiểm thử chất lượng, dung lượng và biến thể

Một bộ ảnh “đã tạo đủ file” chưa có nghĩa trình duyệt thực sự tải tối ưu. Cần kiểm tra trên **các độ rộng màn hình**, **DPR**, **điều kiện mạng** và **trường hợp tài nguyên lỗi**.

### 11.1. Kiểm tra lựa chọn nguồn thật

Mở trang thử trong trình duyệt, bật DevTools và:

1. Dùng chế độ mô phỏng thiết bị hoặc đổi kích thước cửa sổ.
2. Quan sát độ rộng CSS mà ảnh thực sự hiển thị.
3. Xem cột **Name**, **Type**, **Size/Transferred** trong Network, lọc các request ảnh.
4. Kiểm tra ảnh được chọn và độ rộng pixel của tệp.
5. Lặp lại với màn hình hẹp/rộng, mức phóng to và DPR khác nhau nếu công cụ hỗ trợ.
6. Thử bật và tắt cache để biết khác biệt giữa tải mới và dùng lại tài nguyên.

Với JavaScript trong Console của môi trường phát triển:

~~~js
const anh = document.querySelector("img");

if (anh) {
  console.log("Nguồn được chọn:", anh.currentSrc);
  console.log("Độ rộng CSS:", anh.getBoundingClientRect().width);
  console.log("Độ rộng nguồn:", anh.naturalWidth);
  console.log("DPR:", window.devicePixelRatio);
}
~~~

`currentSrc` cho biết URL ảnh đã được trình duyệt chọn. `naturalWidth` mô tả độ rộng nội tại theo cách trình duyệt phơi bày qua DOM và có thể chịu ảnh hưởng của xử lý ảnh/thiết bị; không nên coi nó luôn là số pixel gốc tuyệt đối trong mọi môi trường. Khi cần xác nhận chính xác kích thước tệp nguồn, kiểm tra metadata và tài nguyên được tải.

**Không kết luận chỉ từ `src`:** trong ảnh có `srcset` hoặc `<picture>`, URL thực sự được chọn có thể khác `src`.

### 11.2. Ma trận kiểm thử ngắn gọn

| Mã | Kịch bản | Cần quan sát |
| --- | --- | --- |
| IMG-01 | Điện thoại, DPR 1 | Ảnh đủ rõ; không chọn tệp cực lớn so với vùng hiển thị. |
| IMG-02 | Điện thoại, DPR 2 | Ảnh không mờ rõ rệt; byte tải chấp nhận được. |
| IMG-03 | Desktop, DPR 1 | Kích thước nguồn tương xứng bố cục. |
| IMG-04 | Desktop, DPR 2 | Chi tiết đủ cho màn hình sắc nét; tránh tải bản lớn không cần thiết. |
| IMG-05 | Chặn AVIF hoặc dùng trình duyệt không hỗ trợ | WebP/JPEG được chọn theo khả năng định dạng, đường dẫn dự phòng có thật. |
| IMG-06 | Chặn URL ảnh đã chọn | Trang vẫn có tiêu đề, mô tả và văn bản thay thế thích hợp. |
| IMG-07 | Tắt CSS | Ảnh và văn bản vẫn có thứ tự ngữ nghĩa; không phụ thuộc CSS để “tạo” nội dung chính. |
| IMG-08 | Tắt JavaScript | Ảnh quan trọng có `src`/`srcset` HTML sẵn; không chờ JS mới có nội dung. |
| IMG-09 | Mạng chậm | Ảnh chính không bị trì hoãn vô lý; ảnh ngoài màn hình có chiến lược tải phù hợp. |
| IMG-10 | Nhiều lần tải sau thay đổi ảnh | Cache không giữ nhầm bản cũ; các biến thể cùng một phiên bản nội dung. |

**Lưu ý kiểm thử:** DevTools cho phép mô phỏng một số thông số nhưng không thay thế hoàn toàn việc thử trên thiết bị thật. Thay đổi kích thước cửa sổ không nhất thiết thay đổi DPR. Nếu thiết bị hoặc trình duyệt có cơ chế tiết kiệm dữ liệu, lựa chọn ảnh có thể khác dự đoán ban đầu.

### 11.3. Đo chất lượng theo ngữ cảnh

Ở mỗi biến thể:

1. Mở cùng một vùng ảnh ở kích thước hiển thị thật.
2. Kiểm tra chủ thể chính, chi tiết cạnh, chữ trong hình, vùng chuyển màu và nền có nhiều hoa văn.
3. Đối chiếu bản nén nhẹ hơn và bản nén mạnh hơn.
4. Ghi lại dung lượng mỗi tệp, điểm tốt/xấu của chất lượng và chênh lệch thị giác.
5. Chọn bản **nhỏ nhất vẫn đáp ứng yêu cầu nội dung**, thay vì bản nhỏ nhất bằng mọi giá.

Nếu dùng chỉ số khách quan như SSIM hoặc PSNR để hỗ trợ đánh giá, vẫn cần kiểm tra bằng mắt tại kích thước sử dụng thực tế. Chúng không thay thế nhu cầu đọc chữ, nhận diện hình hoặc đảm bảo các thông tin quan trọng còn nguyên.

## 12. Bài toán thiết kế: chọn một bộ ảnh có giới hạn biến thể

**Dữ kiện giả định:** Một trang chi tiết khóa HTML dùng ảnh bìa 3:2. Kích thước vùng ảnh phổ biến:

- Điện thoại: **360 CSS px**, DPR **2**.
- Máy tính phổ thông: **700 CSS px**, DPR **1**.
- Máy tính màn hình sắc nét: **700 CSS px**, DPR **2**.
- Kho nguồn đủ độ phân giải để xuất tới **1.600 px**.

Nhóm đang cân nhắc bốn bản **480, 800, 1.200 và 1.600 px**. Dung lượng giả định của từng định dạng lấy từ bảng mục 7.2. Mục tiêu là **đủ nét**, giảm lượng byte tải xuống và không tạo quá nhiều tệp.

### 12.1. Xác định độ rộng mục tiêu tham khảo

Áp dụng ước lượng:

\[
W_{\text{tham khảo}} = W_{\text{CSS}} \times \text{DPR}
\]

Ta có:

| Trường hợp | Phép tính | Mốc tham khảo | Ứng viên hợp lý để kiểm thử |
| --- | --- | --- | --- |
| Điện thoại DPR 2 | 360 × 2 | 720 px | 800 px |
| Desktop DPR 1 | 700 × 1 | 700 px | 800 px |
| Desktop DPR 2 | 700 × 2 | 1.400 px | 1.600 px |

Đây là lựa chọn **khởi đầu để đánh giá**, không phải dự báo tuyệt đối tệp mà mọi trình duyệt sẽ tải.

### 12.2. So sánh chi phí truyền tải ở trường hợp minh họa

Theo bảng giả định:

- Điện thoại DPR 2, nếu chọn **WebP 800 px**: **78 KB**.
- Desktop DPR 1, nếu chọn **WebP 800 px**: **78 KB**.
- Desktop DPR 2, nếu chọn **WebP 1.600 px**: **245 KB**.

Nếu dùng **một JPEG 1.600 px cho cả ba trường hợp**, mỗi lượt tải mới có thể phải nhận **380 KB** dù vùng ảnh nhỏ. Với tình huống mobile giả định, chênh lệch giữa 380 và 78 KB là 302 KB, tức khoảng **79,5%** dữ liệu ảnh. Nhưng mức chênh lệch này đến từ **cả kích thước và định dạng**, không phải chỉ do WebP.

Đổi lại, nếu một ảnh có chữ rất nhỏ hoặc ảnh dùng để phóng chi tiết, cần kiểm tra xem 800 px có đáp ứng nhu cầu sử dụng thật hay không. Không áp dụng máy móc một ngân sách KB khi nó làm mất thông tin.

### 12.3. Chọn chiến lược phân phối

Có thể cân nhắc:

**Phương án A — Đơn giản:** 4 JPEG, tổng giả định 785 KB trên hệ thống. Dễ xuất và kiểm tra, nhưng người dùng có thể tải nhiều byte hơn ở cùng chất lượng cảm nhận.

**Phương án B — Cân bằng:** 4 WebP + 4 JPEG dự phòng, **8 tệp**, tổng giả định 506 + 785 = **1.291 KB**. Cho phép trình duyệt hỗ trợ WebP tải bản nhỏ hơn; giảm số tổ hợp so với ba định dạng.

**Phương án C — Nhiều định dạng:** 4 AVIF + 4 WebP + 4 JPEG, **12 tệp**, tổng giả định **1.723 KB**. Có thể tiết kiệm thêm lưu lượng trên các trình duyệt hỗ trợ AVIF nhưng tăng chi phí tạo và kiểm thử biến thể.

Chưa cần crop mobile riêng nếu cùng một bố cục ảnh vẫn cho chủ thể rõ trên điện thoại. Sau khi kiểm thử, chỉ bổ sung crop nếu có bằng chứng về vấn đề bố cục/chủ thể.

**Kết luận thực hành:** Phương án B có thể là điểm khởi đầu hợp lý cho tình huống minh họa nếu hệ thống hỗ trợ xuất WebP và yêu cầu tương thích cần JPEG. Phương án C đáng cân nhắc khi đo thực tế cho thấy AVIF giảm byte đủ nhiều để bù thêm quy trình. Lựa chọn cuối cùng phụ thuộc dữ liệu và thiết bị mục tiêu.

## 13. Những lỗi thường gặp và cách sửa

### Lỗi 1 — Dùng ảnh lớn nhất làm `src` cho mọi màn hình

~~~html
<!-- Ảnh lớn cố định: điện thoại có thể tải thừa dữ liệu. -->
<img
  src="/images/khoa-html-2400.jpg"
  alt="Lớp học HTML">
~~~

Nếu cùng một ảnh được dùng ở nhiều chiều rộng, hãy cung cấp một số ứng viên vừa đủ bằng `srcset` và `sizes`; giữ `src` là nguồn dự phòng hợp lý.

### Lỗi 2 — Ghi mô tả `w` không đúng độ rộng file

~~~html
<!-- Sai nếu file 480.jpg thật sự chỉ rộng 480 px. -->
<img
  src="/images/480.jpg"
  srcset="/images/480.jpg 800w, /images/800.jpg 1200w"
  sizes="100vw"
  alt="Lớp học HTML">
~~~

Mô tả `w` phải phản ánh **kích thước pixel của tài nguyên**, không phải độ rộng bạn muốn hiển thị. Ghi sai khiến trình duyệt ước lượng mật độ ứng viên sai và có thể chọn ảnh quá nhỏ.

### Lỗi 3 — `sizes="100vw"` khi ảnh chỉ chiếm một phần trang

~~~html
<!-- Thiếu chính xác nếu card chỉ rộng khoảng 300 CSS px. -->
<img
  src="/images/card-600.jpg"
  srcset="/images/card-300.jpg 300w, /images/card-600.jpg 600w, /images/card-900.jpg 900w"
  sizes="100vw"
  alt="Hình minh họa bài học">
~~~

Hãy mô tả đúng độ rộng card theo bố cục, ví dụ `sizes="(max-width: 600px) 90vw, 300px"` **chỉ khi** đó thực sự là quy tắc hiển thị. Không sao chép `sizes` giữa các layout khác nhau mà không kiểm tra CSS.

### Lỗi 4 — Tạo quá nhiều crop/định dạng mà không kiểm thử

Nếu có 6 độ rộng × 3 định dạng × 3 crop = 54 tệp cho **mỗi ảnh**, phải tự hỏi các crop có thật sự cần, các mốc độ rộng có quá gần nhau và có định dạng nào không mang lại lợi ích đáng kể. Số tệp lớn không tự động đem lại hiệu suất cao.

### Lỗi 5 — Dùng `loading="lazy"` cho ảnh bìa quan trọng

~~~html
<!-- Rủi ro nếu đây là ảnh chính đang hiện ngay trên màn hình đầu. -->
<img
  src="/images/hero-1200.jpg"
  loading="lazy"
  alt="Giới thiệu khóa HTML">
~~~

Ảnh chủ đạo cần xuất hiện sớm thường không nên trì hoãn tải bằng lazy loading. Chỉ áp dụng gợi ý ưu tiên cao nếu đã xác định ảnh thực sự cần ưu tiên, tránh cạnh tranh tài nguyên không cần thiết.

### Lỗi 6 — Có nhiều `<source>` nhưng `<img>` không có `alt`

~~~html
<!-- Thiếu alt cho ảnh mang thông tin. -->
<picture>
  <source srcset="/images/khoa-html.webp" type="image/webp">
  <img src="/images/khoa-html.jpg">
</picture>
~~~

Sửa:

~~~html
<picture>
  <source srcset="/images/khoa-html.webp" type="image/webp">
  <img
    src="/images/khoa-html.jpg"
    width="1200"
    height="800"
    alt="Giảng viên hướng dẫn học viên thực hành HTML">
</picture>
~~~

### Lỗi 7 — Tệp ảnh lỗi thì toàn bộ thông tin biến mất

Nếu ảnh chứa toàn bộ các bước bài tập và HTML chỉ có `<img>` với `alt="Bài tập"`, người dùng không đọc được yêu cầu chi tiết khi ảnh lỗi hoặc dùng trình đọc màn hình. Sửa bằng cách đưa các bước vào danh sách `<ol>`/`<li>` và dùng ảnh minh họa bổ trợ, không phải nguồn thông tin duy nhất.

## 14. Bài tập thực hành

### Bài A — Chọn ứng viên theo độ rộng

Một ảnh bìa có bốn độ rộng nguồn: **480, 800, 1.200, 1.600 px**. Ba tình huống:

1. Ảnh hiển thị 360 CSS px trên DPR 2.
2. Ảnh hiển thị 700 CSS px trên DPR 1.
3. Ảnh hiển thị 700 CSS px trên DPR 2.

Hãy tính độ rộng mục tiêu tham khảo của mỗi tình huống và nêu ứng viên bạn sẽ ưu tiên **kiểm thử đầu tiên**. Giải thích vì sao không thể khẳng định trình duyệt sẽ luôn tải đúng ứng viên đó.

### Bài B — Tính số biến thể và chi phí lưu

Một ảnh gốc có **2 crop** (ngang và dọc), mỗi crop có **3 độ rộng**, mỗi độ rộng xuất **JPEG và WebP**.

1. Tổng số tệp xuất là bao nhiêu?
2. Nếu bỏ crop dọc vì không cải thiện bố cục, còn bao nhiêu tệp?
3. Nếu thêm AVIF cho tất cả độ rộng của một crop còn lại, có bao nhiêu tệp?
4. Vì sao số tệp lưu trên hệ thống **không bằng** số tệp một trình duyệt phải tải trong mỗi lượt xem?

### Bài C — Sửa `srcset` và `sizes`

Mã ban đầu:

~~~html
<img
  src="/images/khoa-1600.jpg"
  srcset="
    /images/khoa-480.jpg 800w,
    /images/khoa-800.jpg 1200w,
    /images/khoa-1600.jpg 1600w
  "
  sizes="100vw"
  alt="Giới thiệu khóa học">
~~~

Biết rằng các tệp có độ rộng đúng như số trong **tên tệp**; trên desktop ảnh chỉ rộng tối đa **700 CSS px**, trên mobile ảnh rộng khoảng **viewport trừ 32 px**.

Hãy sửa mô tả `w`, đề xuất một `sizes` phù hợp, giữ một nguồn `src` dự phòng vừa phải và thêm kích thước để dự trữ tỷ lệ khung hình **3:2**.

### Bài D — Chọn chiến lược hợp lý

Nhóm sản phẩm đang cân nhắc:

- Cách 1: mọi thiết bị tải JPEG 1.600 px.
- Cách 2: cung cấp 4 JPEG bằng `srcset` và `sizes`.
- Cách 3: cung cấp 4 JPEG và 4 WebP bằng `<picture>`.
- Cách 4: thêm cả AVIF và hai crop tùy màn hình.

Hãy đề xuất cách bắt đầu cho một website học HTML có nguồn lực bảo trì hạn chế. Trình bày rõ **điều kiện nào** khiến bạn thêm định dạng hoặc crop mới, cách bạn kiểm thử trước khi quyết định.

### Bài E — Nội dung quan trọng khi ảnh không tải

Một bài thực hành dùng một ảnh chụp màn hình để hiển thị **toàn bộ sáu bước viết mã**, còn HTML không có các bước đó. Tệp ảnh tải lỗi trên mạng yếu.

Hãy sửa cấu trúc trang để:

1. Người dùng vẫn có thể đọc đủ sáu bước.
2. Ảnh chụp màn hình chỉ minh họa cho nội dung.
3. Phần tử ảnh có `alt` phù hợp và dự trữ tỷ lệ.
4. Có thể dùng ảnh thích ứng hoặc lazy loading nếu đây là ảnh nằm sâu bên dưới màn hình đầu.

### Tự đối chiếu

<details>
<summary>Mở phần gợi ý sau khi tự làm bài</summary>

**Bài A:**

| Tình huống | Tính tham khảo | Ứng viên đầu tiên nên kiểm thử |
| --- | --- | --- |
| 360 CSS px, DPR 2 | 360 × 2 = 720 px | 800 px |
| 700 CSS px, DPR 1 | 700 × 1 = 700 px | 800 px |
| 700 CSS px, DPR 2 | 700 × 2 = 1.400 px | 1.600 px |

Trình duyệt còn xét cache, điều kiện mạng và cách chọn nguồn. Những con số trên không quyết định kết quả tuyệt đối.

**Bài B:** Ban đầu `2 × 3 × 2 = 12` tệp. Bỏ một crop thì còn `1 × 3 × 2 = 6`. Thêm AVIF cho ba độ rộng của crop còn lại thì thành `1 × 3 × 3 = 9`. Khi hiển thị, trình duyệt thường chọn một ứng viên thích hợp, không tải tất cả bản xuất; cần kiểm tra request thật.

**Bài C — Một cách sửa với bộ ứng viên có sẵn:**

~~~html
<img
  src="/images/khoa-800.jpg"
  srcset="
    /images/khoa-480.jpg 480w,
    /images/khoa-800.jpg 800w,
    /images/khoa-1600.jpg 1600w
  "
  sizes="(max-width: 732px) calc(100vw - 32px), 700px"
  width="1200"
  height="800"
  alt="Giảng viên giới thiệu nội dung khóa học">
~~~

Giả định vùng hiển thị thật sự có tối đa 700 CSS px và đệm 16 px mỗi phía ở màn hình nhỏ. `width`/`height` phản ánh tỷ lệ 3:2 của ảnh. Nếu có thể tạo thêm một bản 1.200 px sau khi kiểm thử, đó có thể là ứng viên trung gian đáng cân nhắc, nhưng không phải điều kiện để sửa những mô tả `w` sai.

**Bài D:** Có thể bắt đầu từ cách 2 để loại bỏ việc tải một ảnh lớn cho mọi thiết bị. Nếu có quy trình xuất WebP tốt và đo được lợi ích rõ ràng, cân nhắc cách 3. Chỉ thêm AVIF/crop nếu đo chất lượng, byte và bố cục cho thấy lợi ích đủ đáng kể so với số tệp tăng thêm. Với đội có công cụ ảnh/CDN sẵn, việc vận hành nhiều định dạng có thể rẻ hơn đội phải làm thủ công.

**Bài E:** Đưa các bước thành danh sách `<ol>` trong HTML. Dùng ảnh trong `<figure>` với `<img alt="Ảnh chụp màn hình minh họa đoạn mã sau bước ba">` và `<figcaption>` khi cần. Thêm `width`/`height` đúng tỷ lệ, lựa chọn `srcset` và `sizes` theo bố cục. Nếu ảnh ở dưới màn hình đầu, có thể cân nhắc `loading="lazy"` sau khi kiểm thử. Nội dung văn bản phải đọc được cả khi ảnh không tải.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao giảm số pixel ảnh không đồng nghĩa giảm dung lượng đúng một tỷ lệ cố định?
2. Mối quan hệ tham khảo giữa độ rộng CSS, DPR và độ rộng pixel nguồn là gì?
3. Trong `srcset`, `800w` mô tả tệp nguồn hay điều kiện viewport?
4. `sizes` nên mô tả độ rộng trong CSS hay độ rộng của tệp ảnh?
5. Khi nào `1x`/`2x` thuận tiện hơn mô tả `w`?
6. Vì sao không nên trộn mô tả `w` và `x` trong cùng danh sách `srcset`?
7. Khi nào nên thêm WebP hoặc AVIF bên cạnh JPEG?
8. Dùng `<picture>` cung cấp nhiều định dạng có bảo đảm ảnh vẫn hiện nếu URL đã chọn trả lỗi 404 không?
9. Vì sao hai crop làm tăng mạnh tổng số biến thể và khi nào chi phí đó có thể hợp lý?
10. Số tệp lưu trên máy chủ khác số tệp trình duyệt tải như thế nào?
11. Vì sao ảnh trong màn hình đầu thường không nên mặc định dùng `loading="lazy"`?
12. `width`/`height` và `alt` giúp giải quyết những nhu cầu riêng nào?
13. `currentSrc` có ích gì khi kiểm tra ảnh thích ứng?
14. Nếu ảnh biểu đồ chứa thông tin thiết yếu không tải, trang cần có giải pháp thay thế nào?

## 16. Ghi nhớ và checklist

Một chiến lược ảnh thích ứng tốt **không** phải là tạo càng nhiều biến thể càng tốt. Hãy bắt đầu từ **độ rộng ảnh thực tế**, **DPR mục tiêu**, **chất lượng cảm nhận** và **ngân sách tải phù hợp**, rồi chọn một số ứng viên có khoảng cách hợp lý.

Checklist trước khi triển khai:

- Ảnh đã chọn đúng loại nội dung và định dạng chưa?
- Tất cả mô tả `w` có khớp độ rộng tệp thật không?
- `sizes` có phản ánh CSS ở mobile, tablet và desktop không?
- Có thực sự cần 2 crop hay một crop đủ rõ ở các bố cục?
- Mỗi định dạng bổ sung có giảm byte rõ ràng trong thử nghiệm không?
- Số biến thể đã được ước lượng và có quy trình tạo lại/cache nhất quán chưa?
- Ảnh quan trọng có được tải sớm, ảnh ngoài màn hình có được trì hoãn hợp lý không?
- `width`/`height` hoặc cách dự trữ tỷ lệ khung hình đã tránh xô lệch bố cục chưa?
- `alt` và nội dung HTML có bảo đảm người dùng hiểu bài học khi ảnh lỗi không?
- Đã kiểm tra bằng Network, `currentSrc`, màn hình hẹp/rộng, DPR và tình huống không có CSS/JavaScript chưa?

**Kết luận:** Chất lượng, dung lượng và số biến thể là ba mặt của cùng một quyết định. Hãy chọn **bộ ảnh nhỏ nhất về chi phí vận hành nhưng vẫn đáp ứng chất lượng và trải nghiệm cần thiết**, thay vì ép mọi thiết bị tải tệp lớn nhất hoặc xuất mọi tổ hợp có thể.

### Tài liệu tham khảo

- [HTML Living Standard — Images](https://html.spec.whatwg.org/multipage/images.html)
- [MDN — Responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images)
- [MDN — The img element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img)
- [MDN — The picture element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture)
- [MDN — The source element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/source)
- [web.dev — Responsive images](https://web.dev/learn/images/responsive-images)
