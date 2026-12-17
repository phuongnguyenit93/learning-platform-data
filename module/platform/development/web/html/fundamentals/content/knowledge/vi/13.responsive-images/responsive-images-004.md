# Art direction và thay đổi bố cục ảnh theo màn hình

Một banner khóa học trông đẹp trên màn hình máy tính khi giảng viên đứng bên phải và phần tiêu đề nằm ở bên trái. Nếu chỉ thu nhỏ toàn bộ banner để vừa điện thoại, nhân vật có thể quá bé, chữ trong ảnh khó đọc và phần cần chú ý bị mất. Cách giải quyết không nhất thiết là tải lại cùng ảnh ở độ phân giải nhỏ hơn: đôi khi cần **đổi vùng cắt, bố cục hoặc phiên bản ảnh** để chủ thể vẫn rõ trong khung hẹp. Đó là *art direction* trong thiết kế ảnh thích ứng.

Trong chương **Ảnh thích ứng** của module **WEB_HTML**, bài này tập trung vào việc chọn đúng **nội dung hình ảnh được trình bày theo điều kiện màn hình** bằng HTML có ngữ nghĩa. Bạn sẽ dùng `<picture>`, `<source>` và `<img>` để trình duyệt quyết định nguồn ảnh khi phân tích tài liệu, đồng thời giữ mô tả thay thế, tỷ lệ bố cục và nội dung quan trọng khi mạng chậm hoặc tải tài nguyên gặp lỗi.

Sau bài học, bạn có thể:

- Phân biệt **art direction** với việc chỉ thay độ phân giải ảnh.
- Tạo các nguồn ảnh có bố cục ngang/dọc bằng `<picture>` và `<source media>`.
- Hiểu thứ tự lựa chọn nguồn, vai trò của `<img>` dự phòng và cách kết hợp định dạng.
- Dùng `srcset`/`sizes` đúng khi mỗi bố cục còn có nhiều kích thước ảnh.
- Giữ thông tin tương đương, `alt` hữu ích và hạn chế dịch chuyển bố cục.
- Kiểm tra ảnh thực sự được chọn trên các kích thước màn hình khác nhau.

## 1. Art direction là gì?

**Art direction** là quyết định **phiên bản hình ảnh nào nên xuất hiện trong một bố cục nhất định** để giữ trọng tâm truyền thông. Người thiết kế có thể thay vùng cắt, vị trí nhân vật, tỷ lệ khung hình hoặc cách sắp xếp các yếu tố của ảnh.

Hãy hình dung cùng một buổi học:

| Bố cục | Cách chuẩn bị ảnh | Lý do |
| --- | --- | --- |
| Desktop, banner ngang 16:9 | Ảnh rộng có giảng viên và nhóm học viên; để khoảng trống bên trái cho tiêu đề HTML bên ngoài ảnh. | Khung lớn cho thấy không gian lớp học. |
| Điện thoại, thẻ ảnh dọc 3:4 | Cắt gần hơn vào giảng viên và màn hình đang hướng dẫn. | Chủ thể không bị thu nhỏ quá mức. |
| Máy tính bảng, ảnh gần vuông | Chọn crop cân bằng giữa người hướng dẫn và phần thao tác. | Tránh bỏ phí khung hình hoặc cắt mất thông tin. |

Cả ba ảnh cần truyền tải **cùng mục đích nội dung**, ví dụ “giảng viên đang hướng dẫn học HTML”. Khác biệt nằm ở cách bố cục chứ không nên là thay đổi nội dung quan trọng một cách âm thầm.

Art direction thường được dùng cho:

- Banner trang chủ với ảnh ngang trên desktop và ảnh dọc trên điện thoại.
- Ảnh sản phẩm: desktop thể hiện cả sản phẩm và bối cảnh, mobile phóng gần phần cần xem.
- Ảnh chân dung: thay crop để gương mặt luôn rõ.
- Hình minh họa bố cục: phiên bản ngang nhiều thành phần chuyển thành phiên bản dọc dễ theo dõi.

**Không có nghĩa** mọi ảnh đều cần nhiều bản cắt. Nếu một ảnh đã rõ ở mọi màn hình, chỉ cần dùng CSS và chọn kích thước tải phù hợp.

## 2. Phân biệt art direction và resolution switching

Cả hai đều thuộc phạm vi ảnh thích ứng, nhưng giải quyết hai vấn đề khác nhau.

| Mục đích | Câu hỏi | Kỹ thuật thường dùng |
| --- | --- | --- |
| **Resolution switching** (thay độ phân giải) | Nội dung và bố cục ảnh giữ nguyên; thiết bị cần tệp rộng bao nhiêu pixel? | `<img srcset="...">` và `sizes`, hoặc `1x`/`2x`. |
| **Art direction** (thay bố cục ảnh) | Ở khung hẹp, nên dùng crop hoặc bố cục khác để chủ thể vẫn rõ? | `<picture>` với các `<source media="...">`. |
| **Chỉ cắt bằng CSS** | Dùng một tệp ảnh nhưng đổi khung cắt, vị trí lấy nét trong từng bố cục? | `object-fit`, `object-position` và media queries CSS. |
| **Thay định dạng** | Trình duyệt có hỗ trợ AVIF/WebP không, nếu không thì dùng gì? | `<picture>` với `<source type="...">` và `<img>` dự phòng. |

Ví dụ hai tệp `anh-480.jpg` và `anh-1200.jpg` cùng tỷ lệ 16:9, cùng góc chụp, chỉ khác số pixel là **resolution switching**. Hai tệp `anh-ngang.jpg` và `anh-doc.jpg` với chủ thể được bố trí khác nhau là **art direction**.

Tránh nhầm `srcset` với một cơ chế art direction tự động: nếu chỉ liệt kê các ứng viên theo độ rộng mà không quy định điều kiện bố cục, trình duyệt chọn theo nhu cầu tài nguyên và độ phân giải, không biết chủ thể nào phải được ưu tiên trong mỗi khung.

## 3. Ba phần tử tạo nên một ảnh có art direction

Trong HTML, mẫu phổ biến gồm:

- `<picture>`: phần tử bao các lựa chọn nguồn của **một hình ảnh**.
- `<source>`: mô tả nguồn có điều kiện, thông qua `media`, `type` hoặc cả hai, và `srcset`.
- `<img>`: phần tử hình ảnh thật, chứa `alt`, nguồn dự phòng `src` và các thuộc tính hiển thị.

Ví dụ:

```html
<picture>
  <source
    media="(max-width: 639px)"
    srcset="/images/lop-hoc-doc.jpg"
  >
  <img
    src="/images/lop-hoc-ngang.jpg"
    alt="Giảng viên hướng dẫn nhóm học viên thực hành HTML"
    width="1600"
    height="900"
  >
</picture>
```

Ý nghĩa:

1. Khi media query `(max-width: 639px)` khớp, trình duyệt có thể chọn nguồn `lop-hoc-doc.jpg`.
2. Khi media query không khớp, phần tử `<img>` cung cấp nguồn `lop-hoc-ngang.jpg`.
3. `alt` đặt trên `<img>` có tác dụng cho cả hai phiên bản.
4. Không cần JavaScript để trình duyệt lựa chọn nguồn.

`<picture>` không tự hiển thị ảnh độc lập. `<source>` không có `alt` hoặc nội dung ảnh hiển thị riêng. Trong cấu trúc này, `<img>` **bắt buộc ở cuối** để biểu diễn ảnh và cung cấp nguồn dự phòng.

Nếu không có `<img>`, đoạn `<picture>` không cung cấp cơ chế hình ảnh hoàn chỉnh như ví dụ mong muốn.

## 4. Thiết kế bộ ảnh trước khi viết HTML

Giả sử bạn chuẩn bị các tài nguyên của một banner:

| Tài nguyên ví dụ | Kích thước | Bố cục | Mục đích |
| --- | --- | --- | --- |
| `/images/khoa-html-wide.jpg` | 1600 × 900 | Ngang 16:9, thấy nhóm học viên | Màn hình rộng. |
| `/images/khoa-html-square.jpg` | 900 × 900 | Vuông 1:1, tập trung hai người | Máy tính bảng. |
| `/images/khoa-html-portrait.jpg` | 720 × 960 | Dọc 3:4, giảng viên và laptop ở giữa | Điện thoại. |

Đây là **ba crop được chuẩn bị từ cùng nội dung**, không phải ba bức ảnh về ba chủ đề khác nhau.

Khi chuẩn bị, hãy kiểm tra:

- Chủ thể nào cần còn nhìn rõ ở cả ba ảnh?
- Có chữ hoặc biểu tượng nằm ngay trong bitmap không? Nếu có, crop khác liệu có cắt mất hoặc khiến chữ khó đọc không?
- Có phần nào của ảnh mang thông tin quan trọng chỉ tồn tại ở một phiên bản không?
- Các bản ảnh có cùng ngữ cảnh và phục vụ được một `alt` mô tả thống nhất không?
- Đã biết kích thước và tỷ lệ thực tế của từng tệp để trình duyệt có thể đặt chỗ trước chưa?

Nếu banner cần chữ “Khóa HTML cơ bản”, thường nên đặt chữ thật trong HTML cạnh ảnh thay vì nhúng trực tiếp chữ vào bitmap. Chữ HTML có thể co giãn, được công nghệ hỗ trợ đọc và vẫn còn khi ảnh tải lỗi.

## 5. Ví dụ hoàn chỉnh: ảnh ngang, vuông và dọc

Một trang minh họa có thể chọn ba phiên bản theo chiều rộng viewport:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khóa HTML cơ bản | Học Web</title>
  <style>
    .anh-khoa-hoc {
      display: block;
      width: 100%;
      height: auto;
    }

    .noi-dung {
      max-width: 1000px;
      margin-inline: auto;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <main class="noi-dung">
    <h1>Khóa HTML cơ bản</h1>
    <p>Tìm hiểu cách trình duyệt phân tích HTML và xây dựng DOM.</p>

    <figure>
      <picture>
        <source
          media="(max-width: 599px)"
          srcset="/images/khoa-html-portrait.jpg"
          width="720"
          height="960"
        >
        <source
          media="(max-width: 959px)"
          srcset="/images/khoa-html-square.jpg"
          width="900"
          height="900"
        >
        <img
          class="anh-khoa-hoc"
          src="/images/khoa-html-wide.jpg"
          alt="Giảng viên hướng dẫn học viên thực hành HTML trên laptop"
          width="1600"
          height="900"
        >
      </picture>
      <figcaption>Một buổi thực hành xây dựng trang HTML.</figcaption>
    </figure>
  </main>
</body>
</html>
```

Giả sử các tệp ảnh tồn tại đúng đường dẫn và tỷ lệ như trong bảng, trình duyệt chọn:

| Chiều rộng viewport | Nguồn khớp đầu tiên | Bố cục |
| --- | --- | --- |
| 390px | `(max-width: 599px)` | Dọc 3:4 |
| 768px | `(max-width: 959px)` | Vuông 1:1 |
| 1280px | Không `<source>` nào khớp | Ngang 16:9 qua `<img>` |

Hai điều kiện `max-width` được xét **theo thứ tự trong mã nguồn**. Ở 390px, cả hai điều kiện đều có thể đúng nhưng trình duyệt dùng `<source>` phù hợp **đầu tiên**, nên phiên bản dọc được chọn.

Các ngưỡng 599px và 959px chỉ là **ví dụ thiết kế**, không phải kích thước chuẩn bắt buộc của điện thoại hay máy tính bảng. Hãy chọn breakpoint theo thời điểm bố cục của chính website bắt đầu không còn phù hợp.

### Lưu ý về tỷ lệ và kích thước

Trong ví dụ, `width` và `height` trên từng `<source>` mô tả kích thước/tỷ lệ của phiên bản ảnh tương ứng; các trình duyệt hiện đại có thể dùng thông tin đó để dành không gian phù hợp khi nguồn thay đổi. `width` và `height` trên `<img>` cho tỷ lệ của nguồn mặc định. Vẫn cần kiểm tra bố cục trên các trình duyệt mục tiêu, đặc biệt khi các phiên bản **khác tỷ lệ khung hình**.

CSS `width: 100%; height: auto` giúp ảnh co theo bề rộng vùng chứa mà giữ tỷ lệ. Không gắn chiều cao cố định nếu mục tiêu là thể hiện đầy đủ crop đã chuẩn bị.

## 6. Trình duyệt chọn `<source>` như thế nào?

Với một `<picture>`, trình duyệt xem các `<source>` theo **thứ tự xuất hiện**. Nguồn đầu tiên có điều kiện `media` phù hợp và `type` được hỗ trợ (nếu có) sẽ được dùng để lựa chọn ứng viên trong `srcset`. Nếu không tìm được `<source>` phù hợp, trình duyệt dùng thông tin nguồn từ `<img>`.

Ví dụ thứ tự dễ gây lỗi:

```html
<picture>
  <!-- Sai ý định: điều kiện rộng đứng trước, bắt luôn màn hình nhỏ -->
  <source media="(max-width: 959px)" srcset="/images/vuong.jpg">
  <source media="(max-width: 599px)" srcset="/images/doc.jpg">
  <img src="/images/ngang.jpg" alt="Buổi học HTML">
</picture>
```

Ở viewport 390px, nguồn vuông có thể được chọn trước, dù nguồn dọc nằm phía sau cũng phù hợp. Cách sắp xếp đúng:

```html
<picture>
  <source media="(max-width: 599px)" srcset="/images/doc.jpg">
  <source media="(max-width: 959px)" srcset="/images/vuong.jpg">
  <img src="/images/ngang.jpg" alt="Buổi học HTML">
</picture>
```

Không phải lúc nào cũng cần viết từ nhỏ đến lớn. Nguyên tắc thực tế là **đặt nguồn ưu tiên cao hơn trước khi các điều kiện có thể cùng khớp**, để trình duyệt chọn đúng thiết kế mong muốn.

### `media` kiểm tra viewport, không tự kiểm tra kích thước thẻ ảnh

Điều kiện như `(max-width: 599px)` là **media query**, thường xét chiều rộng viewport. Nó không tự chuyển theo chiều rộng của một card khi card nằm trong layout nhiều cột.

Ví dụ viewport rộng 1200px nhưng một card chỉ rộng 280px: nguồn dành cho mobile có `max-width: 599px` **không khớp** chỉ vì card nhỏ. Nếu vấn đề nằm ở chiều rộng vùng chứa, có thể cần thiết kế khác, dùng CSS để cắt ảnh theo khung hoặc thay đổi cách tổ chức thành phần. Hãy kiểm tra cả kích thước viewport **và** kích thước ảnh hiển thị thực tế.

## 7. Mỗi bố cục có nhiều kích thước: phối hợp `srcset` và `sizes`

Art direction quyết định **bố cục ảnh nào**. Sau đó trình duyệt vẫn cần chọn **tệp có độ phân giải đủ dùng** cho bố cục đó.

Giả sử bạn có:

- Crop dọc: `lop-doc-480.jpg` (480 × 640) và `lop-doc-720.jpg` (720 × 960).
- Crop ngang: `lop-ngang-800.jpg` (800 × 450), `lop-ngang-1200.jpg` (1200 × 675), `lop-ngang-1600.jpg` (1600 × 900).

Cùng một bố cục, các biến thể có **cùng tỷ lệ và cùng nội dung**, chỉ khác kích thước pixel.

```html
<picture>
  <source
    media="(max-width: 639px)"
    srcset="
      /images/lop-doc-480.jpg 480w,
      /images/lop-doc-720.jpg 720w
    "
    sizes="100vw"
    width="720"
    height="960"
  >
  <img
    src="/images/lop-ngang-1200.jpg"
    srcset="
      /images/lop-ngang-800.jpg 800w,
      /images/lop-ngang-1200.jpg 1200w,
      /images/lop-ngang-1600.jpg 1600w
    "
    sizes="(max-width: 1200px) 100vw, 1200px"
    alt="Giảng viên trình bày cấu trúc trang HTML cho học viên"
    width="1600"
    height="900"
  >
</picture>
```

Cách đọc:

1. `media` trên `<source>` chọn **crop dọc** khi viewport không quá 639px.
2. Nếu crop dọc được chọn, `srcset` cung cấp ứng viên 480w/720w và `sizes="100vw"` mô tả độ rộng hiển thị dự kiến.
3. Nếu nguồn dọc không được chọn, `<img>` có các biến thể **crop ngang** để trình duyệt chọn độ phân giải.
4. Các descriptor `480w` hoặc `1200w` phải phản ánh chiều rộng thực của tệp ảnh tương ứng.

`sizes` giúp trình duyệt biết **ảnh được dự kiến chiếm bao nhiêu CSS pixel** trong layout. Nó không làm thay đổi vùng cắt, không biến ảnh dọc thành ảnh ngang và không tự áp CSS vào phần tử. Ví dụ trên giả định ảnh thường chiếm bề rộng viewport khi màn hình hẹp và tối đa khoảng 1200 CSS pixel ở màn hình rộng. Nếu CSS của trang khác giả định đó, cần điều chỉnh `sizes`.

Trình duyệt cũng có thể xét mật độ điểm ảnh, bộ nhớ đệm và các điều kiện khác để chọn ứng viên. Do đó, một viewport 390 CSS pixel **không nhất thiết** dùng tệp 480w; trên màn hình có mật độ cao nó có thể chọn 720w.

### `1x`/`2x` có dùng cho art direction không?

Descriptor mật độ:

```html
<img
  src="/images/icon-1x.png"
  srcset="/images/icon-1x.png 1x, /images/icon-2x.png 2x"
  alt="Biểu tượng khóa HTML"
>
```

giúp chọn **độ sắc nét** theo mật độ thiết bị cho cùng một bố cục. Nó không mô tả viewport hẹp/rộng. Trong một danh sách `srcset`, **không trộn** descriptor `w` và `x`. Khi chọn theo `w`, mô tả `sizes` phù hợp; khi chọn theo `x`, trình duyệt dựa trên mật độ và các quy tắc lựa chọn nguồn khác.

## 8. Kết hợp art direction và định dạng ảnh

Có thể muốn cả hai điều kiện:

- **Màn hình nhỏ:** crop dọc.
- **Màn hình lớn:** crop ngang.
- Trong mỗi nhóm: ưu tiên AVIF nếu được hỗ trợ, sau đó WebP, cuối cùng JPEG.

Ví dụ:

```html
<picture>
  <!-- Nhóm crop dọc -->
  <source
    media="(max-width: 639px)"
    type="image/avif"
    srcset="/images/khoa-doc.avif"
    width="720"
    height="960"
  >
  <source
    media="(max-width: 639px)"
    type="image/webp"
    srcset="/images/khoa-doc.webp"
    width="720"
    height="960"
  >
  <source
    media="(max-width: 639px)"
    srcset="/images/khoa-doc.jpg"
    width="720"
    height="960"
  >

  <!-- Nhóm crop ngang -->
  <source type="image/avif" srcset="/images/khoa-ngang.avif">
  <source type="image/webp" srcset="/images/khoa-ngang.webp">

  <img
    src="/images/khoa-ngang.jpg"
    alt="Giảng viên hướng dẫn học viên thực hành HTML"
    width="1600"
    height="900"
  >
</picture>
```

Thứ tự quan trọng:

- Đặt **nhóm dọc trước nhóm ngang** nếu nhóm ngang không có `media`. Nếu nguồn ngang được đặt đầu và trình duyệt hỗ trợ định dạng đó, nó có thể được chọn cả trên màn hình nhỏ.
- Có một `<source>` JPEG **có điều kiện mobile** để môi trường hỗ trợ `<picture>` nhưng không hỗ trợ AVIF/WebP vẫn nhận crop dọc.
- `<img src>` cung cấp JPEG ngang làm nguồn cuối cho desktop và cũng là dự phòng cơ bản cho môi trường không xử lý `<picture>` như mong đợi.
- Không đặt `alt` lên `<source>`; văn bản thay thế nằm trên `<img>`.

**Lựa chọn định dạng được hỗ trợ không đồng nghĩa dự phòng lỗi mạng.** Nếu trình duyệt chọn AVIF nhưng URL tệp AVIF trả lỗi 404, nó không có nghĩa vụ tự thử lần lượt WebP rồi JPEG. Muốn có khả năng chống lỗi mạng tốt, phải triển khai tài nguyên đúng và giữ nội dung thay thế trong HTML.

Khi mỗi crop còn có nhiều độ phân giải, dùng `srcset`/`sizes` trong các `<source>` tương ứng như phần trước. Đừng tạo mọi tổ hợp kích thước và định dạng nếu hệ thống thực tế không cần; hãy đo chi phí vận hành và tốc độ tải.

## 9. Dùng CSS `object-fit` và `object-position` khi nào?

Không phải tình huống cắt ảnh nào cũng cần `<picture>`. Nếu chỉ muốn **cùng một tệp ảnh** hiển thị trong khung cao/thấp khác nhau, có thể dùng CSS để quyết định cách ảnh lấp đầy khung:

```html
<img
  class="anh-bia"
  src="/images/khoa-hoc-rong.jpg"
  alt="Giảng viên đang hướng dẫn học viên trong lớp HTML"
  width="1600"
  height="900"
>
```

```css
.anh-bia {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  object-position: 60% center;
}

@media (max-width: 639px) {
  .anh-bia {
    aspect-ratio: 3 / 4;
    object-position: 75% center;
  }
}
```

`object-fit: cover` làm ảnh phủ kín khung và **có thể cắt phần dư**. `object-position` chọn vị trí ưu tiên trong ảnh. Trên điện thoại, bạn có thể đưa khuôn mặt chủ thể gần giữa khung.

So sánh cách làm:

| Tiêu chí | CSS `object-fit` | `<picture>` art direction |
| --- | --- | --- |
| Số tệp ảnh | Có thể chỉ cần một. | Thường nhiều crop/biến thể. |
| Kiểm soát khung cắt | Dựa trên ảnh nguồn và vị trí CSS. | Có thể biên tập tệp riêng cho từng bố cục. |
| Lượng dữ liệu tải | Vẫn có thể tải tệp lớn chung. | Có thể cung cấp tệp nhỏ/crop phù hợp hơn. |
| Giữ điểm nhấn | Hiệu quả nếu chủ thể có thể lấy nét từ cùng ảnh. | Tốt hơn khi bố cục cần sắp lại chủ thể hoặc nhiều thành phần. |
| Hỗ trợ thiếu CSS | Ảnh vẫn có thể hiện, nhưng khung cắt không áp dụng. | Trình duyệt vẫn có thể chọn nguồn phù hợp qua HTML. |

Nếu mục tiêu chỉ là căn một ảnh trong ô có tỷ lệ khác, CSS thường đơn giản hơn. Nếu cần thay đổi **nội dung vùng ảnh thực sự được gửi xuống**, hãy dùng các bản ảnh đã biên tập và `<picture>`.

## 10. Tránh dùng hai `<img>` rồi ẩn một ảnh bằng CSS

Một cách viết dễ gặp là:

```html
<!-- Không khuyến nghị cho một hình ảnh có hai crop -->
<img class="desktop-only"
     src="/images/khoa-ngang.jpg"
     alt="Buổi học HTML">
<img class="mobile-only"
     src="/images/khoa-doc.jpg"
     alt="Buổi học HTML">
```

sau đó dùng CSS `display: none` để ẩn một ảnh tùy màn hình.

Vấn đề:

- DOM chứa **hai hình ảnh** cho cùng một nội dung, có thể gây lặp đối với công nghệ hỗ trợ nếu điều kiện CSS, chế độ đọc hoặc tải tài nguyên không diễn ra như dự kiến.
- Trình duyệt có thể **vẫn yêu cầu tải tài nguyên của cả hai `<img>`**, gây lãng phí băng thông. Không nên dựa vào `display: none` để bảo đảm ngăn tải ảnh.
- Việc duy trì hai `alt` và hai cấu trúc ảnh dễ khiến nội dung mất đồng nhất.

Mẫu `<picture>` với **một `<img>`** nói rõ ý định: đây là **một ảnh có nhiều nguồn tùy điều kiện**, đồng thời giúp trình duyệt chọn nguồn ngay trong quá trình tải tài liệu.

## 11. `alt` khi các crop khác nhau

Một phần tử `<picture>` có một `<img>`, vì vậy thông thường có **một `alt` chung** cho mọi nguồn. Điều này tạo ra yêu cầu quan trọng: các phiên bản ảnh phải truyền tải **thông tin tương đương**.

Ví dụ phù hợp:

- Desktop: thấy giảng viên và ba học viên trong lớp.
- Mobile: crop gần hơn vào giảng viên đang hướng dẫn một học viên.
- `alt="Giảng viên hướng dẫn học viên thực hành HTML"` vẫn đúng với cả hai.

Ví dụ không phù hợp:

- Desktop: sơ đồ thể hiện **tất cả** ba bước nộp bài.
- Mobile: crop chỉ còn bước cuối.
- `alt="Sơ đồ ba bước nộp bài"` sẽ không mô tả chính xác hình mobile; người dùng điện thoại mất hai bước quan trọng.

Với sơ đồ hoặc ảnh chứa thông tin quan trọng:

1. Tránh crop làm mất dữ liệu cần hiểu.
2. Nếu phải tổ chức lại, tạo phiên bản dọc vẫn chứa đầy đủ thông tin tương đương.
3. Viết `alt` mô tả **mục đích và nội dung chung** của cả các nguồn.
4. Với thông tin phức tạp, cung cấp lời giải thích hoặc bảng dữ liệu ở dạng HTML gần ảnh.

Ví dụ:

```html
<figure>
  <picture>
    <source media="(max-width: 639px)"
            srcset="/images/quy-trinh-doc.svg">
    <img src="/images/quy-trinh-ngang.svg"
         alt="Quy trình gồm ba bước: tạo tệp, viết HTML, mở trình duyệt"
         width="900"
         height="360">
  </picture>
  <figcaption>Quy trình xây dựng trang HTML đầu tiên.</figcaption>
</figure>

<ol>
  <li>Tạo tệp index.html.</li>
  <li>Viết cấu trúc HTML.</li>
  <li>Mở tệp trong trình duyệt để kiểm tra.</li>
</ol>
```

Danh sách `<ol>` vẫn mô tả rõ **thứ tự công việc** khi ảnh không tải. Hai tệp SVG giả định đều thể hiện cùng ba bước, chỉ khác bố cục ngang/dọc.

Với ảnh chỉ để trang trí, `alt=""` có thể phù hợp bất kể art direction. Với ảnh là liên kết, hãy mô tả **chức năng hoặc đích liên kết** thay vì cố mô tả mọi chi tiết crop.

## 12. Bảo toàn bố cục khi tỷ lệ ảnh thay đổi

Nếu ảnh desktop tỷ lệ 16:9 và ảnh mobile tỷ lệ 3:4, chiều cao ảnh hiển thị có thể thay đổi mạnh khi viewport vượt breakpoint. Đó có thể là thay đổi bố cục **có chủ đích**, nhưng vẫn cần tránh hiện tượng ảnh đang tải khiến nội dung xung quanh nhảy vị trí.

Các yếu tố cần kiểm tra:

- Khai báo kích thước `width`/`height` phản ánh tỷ lệ thực tế của ảnh dự phòng.
- Nếu môi trường hỗ trợ, khai báo thêm `width`/`height` đúng tỷ lệ trên từng `<source>` có bố cục khác nhau.
- Không viết một cặp kích thước sai cho cả ảnh dọc và ngang.
- Dùng CSS `width: 100%; height: auto` khi cần hiển thị trọn ảnh theo tỷ lệ của nguồn.
- Nếu muốn một **khung có chiều cao cố định**, hãy chủ động dùng `aspect-ratio` và `object-fit` rồi kiểm tra phần ảnh bị cắt.
- Xem ảnh ở kích thước ngay trước và ngay sau breakpoint (ví dụ 599px và 600px) để phát hiện chiều cao hoặc crop thay đổi khó chịu.

Ví dụ phần tử hiển thị trọn crop:

```css
.banner picture img {
  display: block;
  width: 100%;
  height: auto;
}
```

Trong trường hợp này, ảnh dọc **có thể làm khối ảnh cao hơn** trên mobile. Nếu mục tiêu là giữ cùng một tỷ lệ khung bất kể ảnh, cần thiết kế khác và chấp nhận cắt một phần nội dung, không nên ép méo hình.

Các trình duyệt mới hỗ trợ dùng kích thước của `<source>` trong `<picture>` để dự trù tỷ lệ ảnh theo nguồn, nhưng cần kiểm thử trên môi trường mục tiêu; không coi việc thêm thuộc tính là bảo đảm loại bỏ mọi layout shift.

## 13. Tải ảnh trong điều kiện mạng chậm

Art direction không chỉ là chuyện ảnh đẹp. Chọn crop mobile kích thước phù hợp có thể giúp hạn chế việc tải một ảnh desktop lớn mà màn hình nhỏ chỉ dùng một phần.

Tuy vậy, **crop khác không tự động đồng nghĩa tệp nhỏ hơn**. Cần xuất ảnh có kích thước và mức nén hợp lý cho từng bố cục. Ví dụ một ảnh dọc 720 × 960 được nén tốt có thể hữu ích hơn tải ảnh ngang 3000 × 1688 rồi cắt bằng CSS, nhưng phải đo kích thước tệp thực tế.

Đối với ảnh hero quan trọng ngay đầu trang:

```html
<picture>
  <source
    media="(max-width: 639px)"
    srcset="/images/hero-doc.webp"
    width="720"
    height="960"
  >
  <img
    src="/images/hero-ngang.webp"
    alt="Học viên thực hành xây dựng giao diện HTML"
    width="1600"
    height="900"
    fetchpriority="high"
  >
</picture>
```

`fetchpriority="high"` là gợi ý ưu tiên có thể hữu ích với ảnh quan trọng nhất của trang, nhưng **không cần dùng cho mọi ảnh** và nên đo hiệu quả thực tế. Tránh đặt `loading="lazy"` lên ảnh hero đang sớm xuất hiện trong viewport vì có thể làm chậm hiển thị.

Với ảnh ở xa phía dưới bài học, có thể dùng:

```html
<picture>
  <source media="(max-width: 639px)"
          srcset="/images/vi-du-doc.webp">
  <img src="/images/vi-du-ngang.webp"
       alt="Ảnh minh họa cách đặt các phần tử trong trang HTML"
       width="1200"
       height="675"
       loading="lazy">
</picture>
```

`loading="lazy"` là gợi ý trì hoãn tải, hành vi thực tế do trình duyệt quyết định.

**Cơ chế `<picture>` không cần JavaScript.** Ngay cả khi script của trang tải chậm hoặc lỗi, trình duyệt vẫn có thể phân giải `media`, chọn nguồn và tải ảnh theo HTML. Nội dung trọng yếu cần có heading, văn bản và `alt` phù hợp để người dùng vẫn hiểu trang trong trường hợp mọi ảnh tải thất bại.

## 14. Kiểm tra nguồn ảnh đã được chọn

Đừng chỉ nhìn giao diện rồi suy đoán tệp nào đã tải. Trình duyệt cung cấp `currentSrc` trên `HTMLImageElement` để xem URL nguồn đang được chọn.

Với HTML:

```html
<picture>
  <source media="(max-width: 639px)"
          srcset="/images/anh-doc.jpg">
  <img id="anh-minh-hoa"
       src="/images/anh-ngang.jpg"
       alt="Giảng viên đang hướng dẫn học HTML">
</picture>
```

Trong Console:

```javascript
const image = document.querySelector("#anh-minh-hoa");

image.getAttribute("src");
// "/images/anh-ngang.jpg" (giá trị được ghi trong mã nguồn của img)

image.src;
// URL tuyệt đối đã phân giải từ thuộc tính src của img

image.currentSrc;
// URL ứng viên thực tế được trình duyệt chọn, có thể là anh-doc.jpg

image.naturalWidth;
// Chiều rộng nội tại sau khi ảnh được tải/giải mã thành công
```

`image.src` và `image.currentSrc` có thể khác nhau khi trình duyệt chọn `<source>`. Đây là điểm rất hữu ích khi kiểm tra art direction.

Quy trình thử nghiệm:

1. Mở trang, bật Developer Tools và xem **Network**; lọc theo ảnh.
2. Đặt viewport ở 390px rồi tải lại. Kiểm tra `image.currentSrc` và URL yêu cầu.
3. Đổi sang 768px và 1280px, quan sát phiên bản vuông/ngang theo cấu hình thực tế.
4. Thử quanh breakpoint như 599px/600px hoặc 639px/640px; kiểm tra có khoảng trống điều kiện không.
5. Kiểm tra bản ảnh trên màn hình mật độ điểm ảnh cao và thấp, nhất là khi dùng `srcset`.
6. Thử mạng chậm, tạm chặn một URL ảnh hoặc dùng địa chỉ không tồn tại trong môi trường thử nghiệm. Kiểm tra `alt` và nội dung văn bản đi kèm.
7. Kiểm tra kích thước hiển thị và dịch chuyển bố cục; đừng chỉ đánh giá ảnh có tải thành công hay không.

Khi đổi kích thước viewport, trình duyệt có thể chọn lại nguồn, nhưng không nhất thiết tải lại nếu ứng viên thích hợp đã có trong bộ nhớ đệm. Hãy phân biệt **nguồn được chọn** với **số lượt yêu cầu mạng**.

## 15. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Mobile vẫn dùng ảnh desktop | `media` không khớp hoặc `<source>` được xếp sai thứ tự. | Kiểm tra điều kiện, thứ tự và `currentSrc`. |
| Ở màn hình nhỏ lại dùng ảnh vuông thay vì ảnh dọc | Nguồn `max-width` rộng nằm trước nguồn hẹp. | Đặt nguồn ưu tiên cho màn hình nhỏ ở trước. |
| Ảnh bị méo | Ép kích thước không đúng tỷ lệ ảnh được chọn. | Khai báo kích thước theo tỷ lệ thật; dùng `height: auto` hoặc crop có chủ đích. |
| Ảnh nhảy chiều cao khi tải | Không dự trù tỷ lệ đúng với phiên bản đang dùng. | Khai báo kích thước hợp lệ trên `img`/`source` và kiểm tra trình duyệt mục tiêu. |
| Nguồn `srcset` nặng hơn mong đợi | Descriptor `w`/`sizes` không đúng hoặc xuất ảnh quá lớn. | Đối chiếu kích thước tệp, độ rộng hiển thị và Network. |
| Dùng desktop AVIF trên mobile dù có crop mobile WebP | Nguồn desktop được đặt trước hoặc không có nguồn mobile dự phòng tương thích. | Nhóm nguồn theo media, sắp đúng thứ tự và có fallback theo bố cục. |
| Bản ảnh được chọn lỗi 404 mà không thử ảnh khác | `<picture>` chọn theo điều kiện hỗ trợ, không tự cung cấp mọi cơ chế retry mạng. | Sửa URL, quy trình xuất/triển khai ảnh; giữ `alt`/văn bản thay thế. |
| Mobile mất nội dung sơ đồ quan trọng | Crop bỏ các yếu tố mang thông tin. | Thiết kế bản dọc đủ thông tin hoặc dùng HTML diễn giải. |
| Dùng hai `img` và ẩn bằng CSS | Có thể tải thừa ảnh, lặp cấu trúc trong DOM. | Dùng một `<picture>` với một `<img>`. |
| Dùng `media` để đo bề rộng của một card thay vì viewport | Media query không hoạt động theo kích thước card như kỳ vọng. | Xem lại logic layout, có thể dùng CSS và cách tổ chức khác. |
| `alt` chỉ phù hợp bản desktop | Các crop không còn truyền tải nội dung tương đương. | Viết lại crop hoặc cấu trúc nội dung để `alt` đúng với mọi nguồn. |
| Ảnh quan trọng bị tải muộn | Gắn `loading="lazy"` lên ảnh đầu trang. | Cân nhắc tải mặc định/eager và đo hiệu năng. |

## 16. Bài thực hành: chọn bố cục đúng theo màn hình

Bạn đang thiết kế trang giới thiệu khóa HTML có các tệp giả định sau:

| Tệp | Kích thước | Nội dung |
| --- | --- | --- |
| `/images/banner-doc.jpg` | 720 × 960 | Ảnh lớp học crop dọc, thấy rõ giảng viên. |
| `/images/banner-vuong.jpg` | 900 × 900 | Ảnh crop vuông, thấy giảng viên và hai học viên. |
| `/images/banner-ngang.jpg` | 1600 × 900 | Ảnh ngang có toàn cảnh lớp học. |
| `/images/so-do-doc.svg` | 600 × 900 | Sơ đồ quy trình theo cột dọc, đầy đủ ba bước. |
| `/images/so-do-ngang.svg` | 1200 × 400 | Cùng ba bước theo hàng ngang. |

Bố cục mong muốn:

- Dưới 600px: ảnh dọc.
- Từ 600px đến dưới 960px: ảnh vuông.
- Từ 960px trở lên: ảnh ngang.

**Bài A:** Viết `<picture>` chọn đúng ba phiên bản ảnh lớp học, với `<img>` cuối cùng và một `alt` phù hợp cho cả ba ảnh.

**Bài B:** Giả sử bạn chỉ viết một `<img src="/images/banner-ngang.jpg">` và dùng CSS `width: 100%`. Tại sao cách đó chưa đáp ứng yêu cầu art direction?

**Bài C:** Viết `<picture>` cho sơ đồ ba bước, chọn phiên bản dọc dưới 600px. Thêm một `<ol>` cung cấp nội dung ba bước ở dạng văn bản khi ảnh lỗi.

**Bài D:** Với ảnh banner dọc, có hai bản cùng crop: `banner-doc-480.jpg` (480 × 640) và `banner-doc-720.jpg` (720 × 960). Viết `srcset` theo descriptor `w` và `sizes` thích hợp nếu ảnh thường chiếm toàn bộ bề rộng viewport dưới 600px.

**Bài E:** Dự đoán nguồn nào được chọn khi viewport rộng 420px:

```html
<picture>
  <source media="(max-width: 959px)" srcset="/images/banner-vuong.jpg">
  <source media="(max-width: 599px)" srcset="/images/banner-doc.jpg">
  <img src="/images/banner-ngang.jpg" alt="Buổi học HTML">
</picture>
```

Giải thích vì sao nguồn đó được chọn và sửa thứ tự.

**Bài F:** Một phiên bản mobile của sơ đồ chỉ còn bước 3, còn bản desktop có đủ ba bước. Điều này có vấn đề gì về nội dung và khả năng tiếp cận?

### Đáp án tự đối chiếu

**Bài A:**

```html
<picture>
  <source media="(max-width: 599px)"
          srcset="/images/banner-doc.jpg"
          width="720" height="960">
  <source media="(max-width: 959px)"
          srcset="/images/banner-vuong.jpg"
          width="900" height="900">
  <img src="/images/banner-ngang.jpg"
       alt="Giảng viên hướng dẫn học viên thực hành HTML"
       width="1600" height="900">
</picture>
```

**Bài B:** `width: 100%` chỉ làm ảnh ngang co giãn theo bề rộng phần tử. Chủ thể có thể rất nhỏ trên điện thoại; trình duyệt vẫn dùng **cùng một bố cục ảnh**, nên chưa có art direction.

**Bài C:**

```html
<figure>
  <picture>
    <source media="(max-width: 599px)"
            srcset="/images/so-do-doc.svg"
            width="600" height="900">
    <img src="/images/so-do-ngang.svg"
         alt="Quy trình tạo trang HTML gồm ba bước"
         width="1200" height="400">
  </picture>
  <figcaption>Quy trình tạo trang HTML.</figcaption>
</figure>
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Viết nội dung HTML đúng cấu trúc.</li>
  <li>Mở trang trong trình duyệt và kiểm tra.</li>
</ol>
```

**Bài D:** Trong `<source>` cho mobile:

```html
<source
  media="(max-width: 599px)"
  srcset="
    /images/banner-doc-480.jpg 480w,
    /images/banner-doc-720.jpg 720w
  "
  sizes="100vw"
  width="720"
  height="960"
>
```

Đây là phần nguồn mobile cần đặt trong `<picture>`, trước một `<img>` dự phòng. Hai tệp mobile phải giữ cùng vùng cắt/tỷ lệ để việc chọn độ phân giải không vô tình đổi nội dung.

**Bài E:** Nguồn `banner-vuong.jpg` được chọn vì `(max-width: 959px)` đứng trước và đã khớp với viewport 420px. Đổi thứ tự để nguồn `max-width: 599px` đứng trước nguồn `max-width: 959px` thì ảnh dọc được chọn khi màn hình hẹp.

**Bài F:** Crop mobile làm mất hai bước có ý nghĩa, nên người dùng mobile không còn nhận cùng thông tin. Một `alt` chung cũng khó diễn đạt đúng cả hai bản. Phải xuất lại sơ đồ dọc đủ ba bước và/hoặc cung cấp mô tả có cấu trúc bằng HTML, không chỉ cắt đi nội dung.

## 17. Checklist trước khi xuất bản

- Mỗi nguồn ảnh đã phục vụ một **bố cục khác thực sự cần thiết**, thay vì tạo nhiều bản cắt theo thói quen?
- Các `media` có khớp breakpoint thực tế của thiết kế, và nguồn được sắp đúng thứ tự ưu tiên?
- `<picture>` có một `<img>` ở cuối, với `src` và `alt` phù hợp?
- Các crop có truyền tải **cùng thông tin quan trọng** để `alt` đúng với mọi phiên bản?
- Nếu ảnh chứa chữ hoặc sơ đồ, văn bản cần thiết có được giữ trong HTML hoặc trong tất cả các phiên bản?
- `srcset` có mô tả đúng các ứng viên cùng crop và kích thước thật; `sizes` có phản ánh độ rộng ảnh hiển thị?
- Các phiên bản khác tỷ lệ có kích thước khai báo phù hợp để hạn chế layout shift?
- Ảnh hero có bị `loading="lazy"` làm chậm ngoài ý muốn?
- Khi định dạng nguồn được hỗ trợ nhưng URL ảnh lỗi, trang có `alt` và văn bản giải thích hữu ích?
- Đã kiểm tra `currentSrc`, Network, bộ nhớ đệm và kết quả quanh breakpoint trên màn hình nhỏ, vừa và lớn?
- Trang vẫn dễ sử dụng khi CSS, JavaScript hoặc mạng gặp lỗi?

**Ghi nhớ:** **Art direction** chọn bố cục/crop để nội dung hình ảnh vẫn rõ trên từng màn hình. `<picture>` với `<source media>` giúp trình duyệt chọn nguồn theo điều kiện, còn `<img>` cung cấp hình ảnh, `alt` và URL dự phòng. `srcset`/`sizes` xử lý lựa chọn độ phân giải **bên trong cùng bố cục**. Hãy bảo toàn thông tin giữa các crop và kiểm tra tài nguyên thực tế để trang HTML vẫn dễ tiếp cận khi tải chậm hoặc gặp lỗi.
