# `picture`, `source` và lựa chọn nguồn theo điều kiện

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML, tạo DOM và tải các tài nguyên được tham chiếu. Vì vậy, một trang tốt cần cung cấp nội dung quan trọng ngay cả khi ảnh tải chậm, định dạng ảnh không được hỗ trợ hoặc JavaScript không chạy.

Ở chương **Ảnh thích ứng**, phần tử `<picture>` và các phần tử con `<source>` cho phép tác giả cung cấp **nhiều nguồn ảnh phù hợp với những điều kiện khác nhau**. Trình duyệt đánh giá điều kiện về kích thước màn hình, khả năng hỗ trợ định dạng và danh sách ảnh ứng viên rồi chọn tài nguyên. Khác với việc dùng JavaScript để tự thay URL ảnh, lựa chọn bằng HTML này hoạt động theo cơ chế tải ảnh của trình duyệt.

Một ví dụ điển hình: trên màn hình lớn, một ảnh bìa dùng bố cục ngang, còn trên điện thoại, ảnh được **cắt và bố cục lại** để nhân vật chính không quá nhỏ. Một ví dụ khác: cùng nội dung ảnh nhưng có định dạng AVIF/WebP và JPEG dự phòng. Cả hai trường hợp đều có thể dùng `picture`, nhưng chúng giải quyết **hai mục tiêu khác nhau**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò khác nhau của `picture`, `source` và `img` trong một nhóm ảnh thích ứng.
2. Viết `source[media]` để chọn cách cắt/bố cục ảnh theo điều kiện màn hình (*art direction*).
3. Viết `source[type]` để cung cấp định dạng ảnh thay thế khi trình duyệt hỗ trợ.
4. Kết hợp `srcset`, các descriptor `w` hoặc `x`, và `sizes` để khai báo những ứng viên có độ phân giải phù hợp.
5. Giải thích thứ tự chọn `source`, vai trò của `img` dự phòng và giới hạn của việc dự phòng khi tài nguyên bị lỗi mạng.
6. Viết văn bản thay thế `alt`, khai báo kích thước và kiểm soát bố cục để tránh ảnh tải chậm làm trang bị xô lệch.
7. Kiểm tra nguồn ảnh thực sự được chọn bằng DOM và DevTools, ở nhiều chiều rộng/mật độ điểm ảnh.

## 2. Phân biệt `img`, `picture` và `source`

Ba phần tử có vai trò riêng:

| Phần tử | Vai trò | Nội dung cần nhớ |
| --- | --- | --- |
| `<img>` | Biểu diễn **hình ảnh được hiển thị** trong tài liệu. | Chứa `src`, `alt`, kích thước; có thể dùng riêng hoặc nằm trong `picture`. |
| `<picture>` | Nhóm các nguồn ảnh để trình duyệt **chọn một nguồn phù hợp** cho `img`. | Bản thân `picture` không thay thế vai trò của `img`. |
| `<source>` | Khai báo **nguồn ứng viên** và điều kiện chọn như `media`, `type`. | Trong `picture`, dùng `srcset`, không dùng `src` như khi khai báo nguồn video/audio. |

Cấu trúc cơ bản:

```html
<picture>
  <source media="(max-width: 600px)"
          srcset="/images/lop-hoc-doc.jpg">
  <img
    src="/images/lop-hoc-ngang.jpg"
    alt="Học viên cùng trao đổi trong một lớp học"
    width="1200"
    height="600">
</picture>
```

Ở đây:

- Nếu điều kiện `(max-width: 600px)` phù hợp, trình duyệt có thể chọn tài nguyên khai báo ở `source`.
- Nếu không có `source` nào đáp ứng được điều kiện, trình duyệt dùng thông tin của `img`.
- `img` là phần tử duy nhất trong nhóm này mang `alt` và tạo hình ảnh có ý nghĩa trong nội dung.
- `source` là **void element**: không viết `</source>`.

Hãy luôn cung cấp `img` trong `picture`, đặt sau những `source` cần xét. Đừng viết một `picture` chỉ có các `source` rồi kỳ vọng chúng tự hiển thị như ảnh. Nếu không cần điều kiện chọn nguồn đặc biệt, một `img` đơn giản thường đủ.

## 3. Trình duyệt chọn nguồn theo quy trình nào?

Khi xử lý `picture`, trình duyệt xem các `source` liên quan **theo thứ tự xuất hiện**. Nó xét những yêu cầu như:

1. `media` của `source` có phù hợp với môi trường hiện tại không?
2. Nếu có `type`, trình duyệt có hỗ trợ định dạng được khai báo không?
3. `srcset` có cung cấp những ứng viên ảnh có thể dùng không?
4. Với `source` thích hợp đầu tiên, từ danh sách ứng viên `srcset` và `sizes` nếu có, trình duyệt chọn một tài nguyên theo quy tắc lựa chọn ảnh.
5. Nếu không chọn được `source` nào, trình duyệt xét các thuộc tính nguồn của `img`.

Sơ đồ khái quát:

```mermaid
flowchart TD
  A["Gặp picture với các source và img"] --> B["Xét source theo thứ tự DOM"]
  B --> C{"media phù hợp, type được hỗ trợ và nguồn hợp lệ?"}
  C -->|Không| D{"Còn source tiếp theo?"}
  D -->|Có| B
  D -->|Không| E["Dùng nguồn ứng viên của img"]
  C -->|Có| F["Xét srcset và sizes để chọn ứng viên"]
  E --> G["Tải và hiển thị qua img"]
  F --> G
```

**Không phải** trình duyệt cứ đọc tất cả `source` rồi tải tất cả ảnh. Mục tiêu của cơ chế là chọn nguồn phù hợp, nhưng việc tải trước (*preload*), ảnh lưu trong cache hoặc thay đổi viewport có thể dẫn đến nhiều request ở những thời điểm khác nhau. Do đó, chỉ nhìn vào HTML không đủ khẳng định chính xác số lần request thực tế.

### Thứ tự `source` là một phần của kết quả

```html
<picture>
  <source media="(max-width: 900px)"
          srcset="/images/anh-trung-binh.jpg">
  <source media="(max-width: 600px)"
          srcset="/images/anh-hep.jpg">
  <img src="/images/anh-rong.jpg"
       alt="Sản phẩm đặt trên bàn"
       width="1200" height="800">
</picture>
```

Ở màn hình rộng **500 px**, cả hai `media` đều đúng, nhưng **`source` đầu tiên** đã phù hợp nên `anh-trung-binh.jpg` có thể được chọn; `anh-hep.jpg` đứng sau không có cơ hội trong trường hợp này.

Nếu chủ đích là ưu tiên ảnh dành cho màn hình hẹp, hãy sắp lại:

```html
<picture>
  <source media="(max-width: 600px)"
          srcset="/images/anh-hep.jpg">
  <source media="(max-width: 900px)"
          srcset="/images/anh-trung-binh.jpg">
  <img src="/images/anh-rong.jpg"
       alt="Sản phẩm đặt trên bàn"
       width="1200" height="800">
</picture>
```

Khi đó:

| Viewport minh họa | Nguồn được ưu tiên |
| --- | --- |
| 500 px | `anh-hep.jpg` |
| 750 px | `anh-trung-binh.jpg` |
| 1100 px | `anh-rong.jpg` từ `img` |

Các con số trên dùng **chiều rộng viewport bằng CSS px**, không phải tổng số pixel vật lý trên màn hình. Một điện thoại có màn hình mật độ điểm ảnh cao vẫn có thể có viewport CSS 390 px. Với nhiều điều kiện tương tác, dùng DevTools để kiểm tra chứ không suy đoán từ kích thước ảnh vật lý.

## 4. `media`: chọn cách trình bày ảnh theo điều kiện

`media` trong `source` là **media query**. Trình duyệt đánh giá nó tương tự ý tưởng media query trong CSS, chẳng hạn theo chiều rộng viewport. Với ảnh thích ứng, một mục tiêu thường gặp là *art direction*: **đưa ra các ảnh khác nhau về bố cục hoặc khung cắt**, không chỉ đổi độ phân giải.

### 4.1. Ví dụ ảnh bìa ngang và ảnh bìa dọc

Giả định có hai tệp đã được biên tập:

- `/images/nhom-hoc-vien-ngang.jpg`: ảnh 1200 × 600 px, dùng cho vùng rộng.
- `/images/nhom-hoc-vien-doc.jpg`: ảnh 600 × 800 px, đã cắt và sắp nhân vật chính rõ hơn cho màn hình hẹp.

```html
<figure class="hero-figure">
  <picture>
    <source
      media="(max-width: 600px)"
      srcset="/images/nhom-hoc-vien-doc.jpg"
      width="600"
      height="800">
    <img
      src="/images/nhom-hoc-vien-ngang.jpg"
      alt="Nhóm học viên trao đổi quanh bàn cùng một giảng viên"
      width="1200"
      height="600">
  </picture>
  <figcaption>Không gian trao đổi trong buổi học.</figcaption>
</figure>
```

```css
.hero-figure {
  margin-inline: 0;
}

.hero-figure img {
  display: block;
  width: 100%;
  height: auto;
}
```

Phân tích:

- Khi điều kiện màn hình hẹp đúng, phần tử `source` cung cấp **bản cắt dọc**.
- Khi điều kiện không đúng, `img` cung cấp **bản ngang**.
- `width` và `height` trên `img` giúp trình duyệt biết tỷ lệ kích thước của bản dự phòng; kích thước tương ứng trên `source` có thể giúp những trình duyệt hỗ trợ tính đúng tỷ lệ của bản được chọn từ sớm.
- CSS `width: 100%; height: auto` cho ảnh thích ứng với bề rộng vùng chứa mà vẫn giữ tỷ lệ của ảnh. Không đặt `height` CSS cố định nếu điều đó khiến ảnh méo, trừ khi bạn cố ý tạo vùng cắt với `object-fit`.
- Văn bản `alt` mô tả **nội dung chung** của cả hai bản cắt; `figcaption` giải thích ngữ cảnh, không cần lặp lại nguyên văn `alt`.

Điều kiện `media` thuộc về **môi trường trình duyệt**, không tự phản ánh kích thước chính xác của container chứa ảnh. Nếu một card chỉ rộng 300 px nhưng nằm trên màn hình desktop rộng 1400 px, `media="(max-width: 600px)"` vẫn là sai theo viewport. Lúc đó nên xem lại thiết kế responsive, các nguồn ảnh và giá trị `sizes`.

### 4.2. Khi nào cần *art direction*?

Chọn ảnh khác nhau theo breakpoint khi **nội dung cần được bố cục lại**:

- Ảnh quảng bá ngang bị mất chủ thể nếu chỉ thu nhỏ trên điện thoại.
- Banner desktop có chữ lồng trong bitmap; phiên bản mobile cần ảnh được biên tập riêng. **Tốt hơn**, nếu chữ là thông tin quan trọng, hãy cân nhắc đưa chữ thành HTML thực thay vì chỉ nhúng vào ảnh.
- Một bức ảnh nhóm cần cắt gần đối tượng chính trên màn hình hẹp.

Nếu cùng một ảnh vẫn truyền đạt đầy đủ nội dung ở mọi độ rộng và bạn chỉ muốn tải tệp nhỏ hơn/ảnh sắc nét hơn, **`img srcset` và `sizes` thường đủ**. Không cần dùng `picture` cho mọi ảnh.

## 5. `type`: ưu tiên định dạng ảnh có hỗ trợ

`type` cho trình duyệt biết **MIME type** của tài nguyên do `source` cung cấp. Điều này cho phép thử định dạng mới trước, rồi dùng định dạng phổ biến làm nguồn dự phòng.

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/san-pham.avif">
  <source
    type="image/webp"
    srcset="/images/san-pham.webp">
  <img
    src="/images/san-pham.jpg"
    alt="Chiếc bình nước màu xanh đặt trên mặt bàn"
    width="800"
    height="600">
</picture>
```

Thứ tự lựa chọn thường là:

1. Nếu `image/avif` được hỗ trợ và nguồn hợp lệ, xét `san-pham.avif`.
2. Nếu không hỗ trợ AVIF, xét `image/webp`.
3. Nếu không có `source` phù hợp, dùng `san-pham.jpg` từ `img`.

Điểm cần phân biệt: `type` cho biết **định dạng**, không phải kích thước viewport. Một nguồn AVIF có thể được cung cấp cho cả desktop và mobile. Nếu tệp thật là JPEG nhưng `type` khai báo `image/avif`, tác giả đã khai báo sai và kết quả phụ thuộc cách trình duyệt xử lý nội dung trả về.

**Bản dự phòng phải tồn tại thật.** `img src` không phải “phép màu” xử lý mọi lỗi. Nếu trình duyệt chọn một `source` vì `media`/`type` phù hợp nhưng URL đó trả 404 hoặc nội dung bị hỏng, trình duyệt **không bảo đảm** tự thử tuần tự các `source` còn lại hoặc `img src` như trong trường hợp **không hỗ trợ định dạng**. Cần kiểm tra request, response, MIME và tệp trên máy chủ.

## 6. Kết hợp `media` và `type`

Một sản phẩm thực tế có thể vừa cần ảnh **dọc/ngang khác nhau**, vừa muốn ưu tiên **AVIF/WebP/JPEG**. Cần sắp các nguồn theo ý định:

```html
<picture>
  <!-- Ảnh dọc cho màn hình hẹp, ưu tiên định dạng mới. -->
  <source media="(max-width: 600px)"
          type="image/avif"
          srcset="/images/bia-mobile.avif"
          width="600" height="800">
  <source media="(max-width: 600px)"
          type="image/webp"
          srcset="/images/bia-mobile.webp"
          width="600" height="800">
  <source media="(max-width: 600px)"
          type="image/jpeg"
          srcset="/images/bia-mobile.jpg"
          width="600" height="800">

  <!-- Ảnh ngang cho màn hình rộng. -->
  <source type="image/avif"
          srcset="/images/bia-desktop.avif"
          width="1200" height="600">
  <source type="image/webp"
          srcset="/images/bia-desktop.webp"
          width="1200" height="600">

  <!-- Dự phòng chung, đồng thời là phần tử ảnh ngữ nghĩa. -->
  <img src="/images/bia-desktop.jpg"
       alt="Hai người đang thảo luận bên máy tính"
       width="1200" height="600">
</picture>
```

Với viewport 390 px và trình duyệt hỗ trợ AVIF, `bia-mobile.avif` là ứng viên đầu tiên phù hợp. Nếu không hỗ trợ AVIF nhưng hỗ trợ WebP, `bia-mobile.webp` là ứng viên tiếp theo; nếu chỉ hỗ trợ JPEG, `bia-mobile.jpg` được chọn nhờ `source type="image/jpeg" media=...`. Trên viewport lớn, nhóm mobile không phù hợp, trình duyệt xét AVIF/WebP desktop rồi đến JPEG ở `img`.

**Vì sao phải có dòng JPEG mobile?** Nếu bỏ nó, trên một trình duyệt không dùng được AVIF/WebP, màn hình hẹp sẽ rơi về JPEG desktop; ảnh vẫn có thể hiển thị nhưng **không còn khung cắt dọc**. Khi yêu cầu art direction là quan trọng, nguồn dự phòng cũng cần phù hợp về bố cục.

Trong thực tế, không phải trang nào cũng cần nhiều nguồn như vậy. Mỗi biến thể là một tệp cần xuất bản, lưu trữ, cache và kiểm thử. Chọn số lượng biến thể cân đối với lợi ích về giao diện và kích thước tải.

## 7. `srcset`: một nguồn có thể có nhiều ảnh ứng viên

`srcset` có thể khai báo **nhiều URL ứng viên**, giúp trình duyệt chọn tệp phù hợp thay vì chỉ dùng một ảnh cho mọi thiết bị.

Hai kiểu descriptor thường gặp:

| Descriptor | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `1x`, `2x` | `anh.jpg 1x, anh@2x.jpg 2x` | Ứng viên theo mật độ điểm ảnh; phù hợp khi chiều rộng hiển thị của ảnh đã ổn định. |
| `480w`, `960w` | `anh-480.jpg 480w, anh-960.jpg 960w` | Ứng viên theo **chiều rộng nội tại tính bằng pixel** của từng tệp ảnh. |

### 7.1. Ứng viên theo mật độ điểm ảnh: `x` descriptor

```html
<img
  src="/images/logo-200.png"
  srcset="/images/logo-200.png 1x,
          /images/logo-400.png 2x"
  alt="Logo Khóa học HTML"
  width="200"
  height="80">
```

Ở đây hai tệp có cùng nội dung và tỷ lệ khung hình, nhưng ứng viên `2x` có nhiều pixel hơn để tạo hình sắc nét trên màn hình mật độ cao. `width="200"` và `height="80"` biểu thị kích thước nội tại dùng cho bố cục, không tự xác định kích thước tệp được tải.

Trình duyệt có thể cân nhắc tỷ lệ điểm ảnh của thiết bị, mức zoom và các yếu tố tải ảnh khi chọn ứng viên. Đừng khẳng định “thiết bị DPR 2 **luôn** tải `2x`”: trình duyệt có quyền thực hiện lựa chọn dựa trên môi trường.

### 7.2. Ứng viên theo chiều rộng: `w` descriptor

```html
<img
  src="/images/anh-lop-800.jpg"
  srcset="/images/anh-lop-480.jpg 480w,
          /images/anh-lop-800.jpg 800w,
          /images/anh-lop-1600.jpg 1600w"
  sizes="(min-width: 800px) 800px, 100vw"
  alt="Giảng viên hướng dẫn học viên tại bàn thực hành"
  width="800"
  height="450">
```

Ba descriptor `480w`, `800w` và `1600w` mô tả **chiều rộng thực của từng ảnh**, không có nghĩa ảnh sẽ xuất hiện trên trang đúng bằng 480/800/1600 CSS px. Thuộc tính `sizes` cung cấp thông tin về **kích thước hiển thị dự kiến** (*slot size*) để trình duyệt cân nhắc chọn ảnh.

Trong ví dụ:

- Nếu viewport rộng ít nhất 800 CSS px, tác giả khai báo vùng hiển thị dự kiến rộng **800 CSS px**.
- Nếu viewport nhỏ hơn, kích thước dự kiến bằng **100vw**, tức chiều rộng viewport.
- Trình duyệt phối hợp slot size, DPR và chính sách tải để chọn một ứng viên. Ví dụ viewport 400 CSS px ở DPR 2 cần mật độ tương ứng khoảng 800 pixel cho vùng 400 CSS px, nên ảnh 800w là một ứng viên phù hợp; đây là minh họa, **không phải cam kết chọn tệp**.

Để giá trị `sizes` có ích, CSS thực tế cần gần khớp với kích thước đã khai báo:

```css
.lesson-image {
  display: block;
  width: 100%;
  max-width: 800px;
  height: auto;
}
```

Nếu ảnh nằm trong cột chỉ rộng 320 px nhưng `sizes="100vw"` trên màn hình 1200 px, trình duyệt có thể chọn tệp **lớn hơn cần thiết**. `sizes` không phải một thuộc tính CSS làm ảnh thay đổi kích thước; nó là **thông tin để lựa chọn tài nguyên**. Chiều rộng thực khi hiển thị vẫn do bố cục/CSS chi phối.

### 7.3. Không trộn `w` và `x` trong cùng một danh sách `srcset`

```html
<!-- Không phù hợp: trộn kiểu w và x trong cùng srcset. -->
<img src="/images/a.jpg"
     srcset="/images/a-480.jpg 480w, /images/a-2x.jpg 2x"
     alt="Ví dụ ảnh">
```

Chọn một **kiểu descriptor nhất quán** cho danh sách ứng viên. Nếu dùng `w`, khai báo `sizes` tương ứng để trình duyệt có thông tin kích thước hiển thị. Nếu dùng `x`, thường không cần `sizes` để mô tả slot width theo cách trên.

Các ứng viên cùng một `srcset` nên thể hiện **cùng nội dung và khung cắt** ở độ phân giải khác nhau. Nếu chúng là **hai bố cục/cách cắt khác nhau**, hãy dùng `picture` với các `source` có điều kiện `media`.

## 8. Kết hợp `picture` với `srcset` và `sizes`

`source` bên trong `picture` cũng có thể mang nhiều ứng viên `srcset` và khai báo `sizes`. Ta có thể chọn **một nhóm art direction trước**, sau đó để trình duyệt chọn độ phân giải phù hợp trong nhóm ấy.

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/nhom-doc-400.jpg 400w,
            /images/nhom-doc-800.jpg 800w"
    sizes="100vw"
    width="400"
    height="600">

  <source
    media="(min-width: 601px)"
    srcset="/images/nhom-ngang-900.jpg 900w,
            /images/nhom-ngang-1800.jpg 1800w"
    sizes="(min-width: 900px) 900px, 100vw"
    width="900"
    height="450">

  <img
    src="/images/nhom-ngang-900.jpg"
    alt="Nhóm học viên đang trao đổi trong lớp"
    width="900"
    height="450"
    class="feature-image">
</picture>
```

```css
.feature-image {
  display: block;
  width: 100%;
  max-width: 900px;
  height: auto;
}
```

Khi viewport 500 CSS px, `source` đầu tiên được xét, cùng hai ứng viên có khung cắt dọc. Khi viewport 1000 CSS px, trình duyệt xét `source` thứ hai với ảnh ngang và slot size dự kiến 900 CSS px. Các giá trị 400w, 800w, 900w, 1800w phải tương ứng với **chiều rộng pixel thực** của các tệp mà bạn xuất bản.

**Giới hạn của ví dụ:** `sizes="100vw"` giả định ảnh ở màn hình hẹp chiếm xấp xỉ toàn bộ chiều rộng viewport. Nếu trang có padding 20 px mỗi bên hoặc một sidebar, cần hiệu chỉnh `sizes` theo bố cục thực, chẳng hạn dùng một biểu thức `calc(...)` hợp lệ hoặc các breakpoint đúng. Đây là trách nhiệm của tác giả; trình duyệt không suy ra mọi quy tắc bố cục ứng dụng từ `sizes`.

## 9. `img` dự phòng không đồng nghĩa “luôn thử ảnh tiếp theo khi lỗi”

Trong một nhóm `picture`, `img` đảm nhiệm ít nhất ba việc:

1. Là phần tử ảnh thực tế trong DOM và trong luồng nội dung.
2. Cung cấp `alt` cùng các thuộc tính của ảnh như `width`, `height`, `loading` và `decoding` khi thích hợp.
3. Cung cấp nguồn dự phòng khi **không có `source` nào được chọn**, ví dụ điều kiện `media` không khớp hoặc định dạng không được hỗ trợ.

Một nguồn hợp lệ về cú pháp **vẫn có thể tải lỗi**:

```html
<picture>
  <source type="image/avif"
          srcset="/images/khong-ton-tai.avif">
  <img src="/images/co-ton-tai.jpg"
       alt="Ảnh giới thiệu khóa học"
       width="800" height="450">
</picture>
```

Nếu trình duyệt hỗ trợ AVIF, nó có thể chọn `khong-ton-tai.avif`. Khi URL đó trả lỗi 404, **không được giả định** trình duyệt sẽ quay lại tự tải JPEG. Cần đảm bảo các nguồn đã khai báo thực sự tồn tại, phân phối với MIME hợp lý và không bị lỗi khi triển khai.

### Khi không tải được ảnh, người dùng còn gì?

`alt` trên `img` mô tả nội dung thay thế hữu ích khi hình ảnh không thể được xem, bao gồm với công nghệ hỗ trợ. Một trang có thể có `figcaption` bổ sung ngữ cảnh. Tuy nhiên, văn bản `alt` **không thay cho** việc kiểm tra đường dẫn `src`/`srcset` đúng; người dùng nhìn thấy ảnh vẫn cần tệp được tải thành công.

Nếu ảnh là biểu đồ chứa thông tin phức tạp, nên cung cấp mô tả dài hơn, bảng dữ liệu hoặc nội dung giải thích trong HTML gần đó. Không để dữ liệu quan trọng chỉ tồn tại trong một bitmap.

## 10. `alt` và ngữ nghĩa khi thay các bản cắt

Mọi hình ảnh dùng `picture` vẫn được thể hiện qua **một `img`** nên thường chỉ có **một `alt`**. Hãy viết `alt` nêu được **thông tin chung cần thiết** khi bất kỳ nguồn nào được chọn:

```html
<picture>
  <source media="(max-width: 600px)"
          srcset="/images/san-pham-cat-gan.jpg">
  <img
    src="/images/san-pham-toan-canh.jpg"
    alt="Bình giữ nhiệt màu xanh có nắp vặn"
    width="1000" height="700">
</picture>
```

Hai bản cắt khác nhau về khung hình nhưng đều thể hiện **cùng bình giữ nhiệt**, nên `alt` nhất quán. Nếu bản mobile cắt mất thông tin thiết yếu mà bản desktop có (ví dụ sơ đồ gồm hai bước nhưng mobile chỉ còn một bước), đây không còn đơn thuần là lựa chọn ảnh tương đương; hãy sửa bản cắt hoặc bổ sung nội dung HTML để cả hai trải nghiệm đều đủ thông tin.

### 10.1. Ảnh trang trí

Nếu hình ảnh thuần túy trang trí, thông tin thật đã có dưới dạng văn bản, `alt=""` có thể đúng:

```html
<section class="banner">
  <h2>Khóa học HTML cơ bản</h2>
  <p>Học cách xây dựng trang web dễ tiếp cận.</p>
  <picture>
    <source media="(max-width: 600px)"
            srcset="/images/hoa-tiet-doc.svg"
            type="image/svg+xml">
    <img src="/images/hoa-tiet-ngang.svg"
         alt=""
         width="1200"
         height="300">
  </picture>
</section>
```

Không bỏ hẳn thuộc tính `alt` chỉ vì ảnh là trang trí; `alt=""` truyền đạt rõ rằng **ảnh không cần tên thay thế**. Nếu ảnh là liên kết duy nhất để đi đến trang khác, văn bản thay thế hoặc tên truy cập của liên kết cần giúp người dùng hiểu đích, thay vì để cả ảnh và liên kết không có tên.

### 10.2. Không đặt `alt` trên `source`

`source` cung cấp URL ảnh ứng viên, **không** phải một ảnh đứng riêng để có văn bản thay thế. Viết `alt` trên từng `source` không phải cách khai báo các mô tả khác nhau cho các bản art direction trong `picture`. Đảm bảo mô tả chung trên `img` đủ đúng cho những bản đã chọn; nếu cần giải thích riêng theo nội dung, dùng thêm HTML ngữ nghĩa gần hình.

## 11. Hiệu năng, tỷ lệ khung hình và bố cục ổn định

Ảnh là tài nguyên có thể lớn. Khi trình duyệt tải HTML trước rồi mới hoàn tất ảnh, một khung ảnh không có kích thước dự kiến có thể khiến nội dung bên dưới bị đẩy xuống. Với ảnh thích ứng, nên:

- Cung cấp `width` và `height` phù hợp trên `img` để trình duyệt suy ra **tỷ lệ khung hình** ngay từ sớm.
- Khi các bản `source` có tỷ lệ khác nhau, cân nhắc khai báo `width`/`height` **tương ứng trên từng `source`**. Các trình duyệt hỗ trợ có thể lấy tỷ lệ theo nguồn được chọn; hãy kiểm tra vì hành vi hỗ trợ có thể khác nhau.
- Dùng CSS `max-width: 100%; height: auto` hoặc bố cục thích hợp để ảnh không vượt quá vùng chứa.
- Nếu chủ đích là một hộp cắt cố định, sử dụng `aspect-ratio` và `object-fit: cover` một cách có kiểm soát; tránh cắt mất phần thông tin quan trọng.
- Tạo ảnh ứng viên với kích thước và định dạng hợp lý; `picture` không tự làm nhỏ một tệp vốn quá lớn.
- Kiểm tra tài nguyên trong Network, kích thước được chuyển tải, cache và số request thực tế.

### 11.1. `loading`, `decoding` và ảnh quan trọng đầu trang

```html
<picture>
  <source type="image/webp"
          srcset="/images/bai-viet.webp">
  <img
    src="/images/bai-viet.jpg"
    alt="Học viên đang thực hành trên máy tính"
    width="900"
    height="600"
    loading="lazy"
    decoding="async">
</picture>
```

`loading="lazy"` trên `img` là **gợi ý tải trì hoãn**; `decoding="async"` là gợi ý về cách giải mã ảnh. Các hành vi này phụ thuộc trình duyệt và môi trường. Với ảnh ngay đầu trang, ảnh nội dung quan trọng đang hiển thị hoặc ảnh có ảnh hưởng lớn tới chỉ số hiển thị, **không nên mặc định thêm `loading="lazy"`**. Cần thử trên thiết bị và mạng thực tế.

Không kỳ vọng bản thân `loading="lazy"` là phương án dự phòng nội dung: khi ảnh chưa tải, văn bản HTML và `alt` vẫn phải đủ ý nghĩa. Một số trình duyệt có điều kiện đặc biệt khi xử lý tải trì hoãn trong môi trường không chạy JavaScript, vì thế đừng khẳng định `lazy` luôn hoạt động như nhau trong mọi cấu hình.

### 11.2. `picture` khác thay ảnh bằng CSS `display: none`

Một cách làm dễ gây lãng phí là đặt hai `img` độc lập trong DOM rồi dùng media query CSS để giấu một trong hai:

```html
<!-- Không nên dùng làm cơ chế lựa chọn tài nguyên chính. -->
<img class="desktop-only" src="/images/banner-ngang.jpg"
     alt="Banner giới thiệu khóa học">
<img class="mobile-only" src="/images/banner-doc.jpg"
     alt="Banner giới thiệu khóa học">
```

Hai `img` vẫn là **hai phần tử ảnh độc lập** và trình duyệt có thể gửi request cho cả hai dù CSS ẩn một cái; đồng thời có thể tạo ra nội dung trùng lặp trong cây trợ năng nếu không xử lý đúng. Với một nội dung có các bản cắt thay thế, `picture` + **một `img`** biểu đạt mục đích rõ hơn.

## 12. Kiểm tra trình duyệt đã chọn ảnh nào

Không chỉ nhìn `src` của `img` rồi kết luận đó là tệp đang được hiển thị. Khi `picture` hoặc `srcset` có hiệu lực, thuộc tính DOM `currentSrc` của phần tử `img` cho biết **URL của tài nguyên ảnh hiện đang được chọn**.

```html
<picture>
  <source media="(max-width: 600px)"
          srcset="/images/khung-hep.jpg">
  <img id="anh-kiem-tra"
       src="/images/khung-rong.jpg"
       alt="Ảnh minh họa lớp học"
       width="1000" height="600">
</picture>
```

```js
const image = document.querySelector("#anh-kiem-tra");

console.log("Thuộc tính src gốc:", image.getAttribute("src"));
console.log("Địa chỉ img.src:", image.src);
console.log("Nguồn được chọn:", image.currentSrc);
console.log("Độ rộng nội tại CSS px:", image.naturalWidth);
console.log("Độ rộng hiển thị CSS px:", image.getBoundingClientRect().width);
console.log("DPR báo cáo:", window.devicePixelRatio);
console.log("Media có khớp?", matchMedia("(max-width: 600px)").matches);
```

- `getAttribute("src")` trả chuỗi tác giả viết trực tiếp trên `img`.
- `image.src` thường trả URL được phân giải từ **`src` của `img`**, **không nhất thiết là nguồn đang hiển thị**.
- `image.currentSrc` cho biết ảnh hiện được chọn qua `picture`/`srcset` khi đã có nguồn hiện hành.
- `naturalWidth` mô tả chiều rộng nội tại tính bằng CSS px của ảnh theo cách trình duyệt báo cáo; không luôn trùng với số pixel thô của tệp khi có xử lý mật độ điểm ảnh.
- `devicePixelRatio` là một yếu tố liên quan lựa chọn ứng viên, nhưng không tự xác định tuyệt đối ảnh nào được tải.

### 12.1. Quy trình thử cụ thể

1. **Mở đúng URL của trang** trong trình duyệt và tải lại; đừng chỉ xem một tệp HTML qua `file://` nếu các đường dẫn trông chờ máy chủ.
2. Mở **DevTools → Elements** để xác nhận `picture`, các `source`, `img` và `alt` xuất hiện đúng trong DOM.
3. Ở **Network**, lọc tài nguyên ảnh, xem URL đã yêu cầu, mã HTTP, content type, kích thước chuyển tải và có sử dụng cache không.
4. Đổi **chiều rộng viewport** qua chế độ thiết bị hoặc thay kích thước cửa sổ, sau đó kiểm tra `currentSrc`. Một số thay đổi có thể cần tải lại hoặc chờ trình duyệt chọn lại nguồn.
5. Thử **DPR/zoom** và xem ứng viên `1x`/`2x` hoặc `w` có thay đổi như dự kiến hay không; không dựa vào tên thiết bị để suy ra lựa chọn.
6. Thử hỗ trợ định dạng bằng các trình duyệt mục tiêu. Với `type`, kiểm tra cách hệ thống bỏ qua định dạng không hỗ trợ và chọn nguồn phù hợp tiếp theo.
7. Tạm chặn request ảnh ở Network hoặc dùng một URL lỗi để đánh giá **văn bản thay thế, khoảng trống bố cục và phản hồi khi tải thất bại**. Đừng dùng cách này để suy ra mọi trình duyệt sẽ chọn ảnh dự phòng khác.
8. Tắt CSS/JavaScript để kiểm tra nội dung chính, heading, liên kết và `alt`; `picture` là cơ chế HTML, không đòi hỏi một script tùy chỉnh để phân tích và chọn nguồn.

**Lưu ý cache:** Nếu hai lần thử cùng sử dụng một URL đã tải, Network có thể hiển thị phản hồi từ cache. Bật/tắt cache hoặc đổi môi trường thử có chủ đích để không diễn giải nhầm “không có request mới” là “không chọn nguồn”.

## 13. Ví dụ hoàn chỉnh: trang giới thiệu khóa học

Giả định website có các tệp sau, với nội dung ảnh đã được biên tập phù hợp cho mỗi khung cắt:

```text
/images/khoa-hoc-mobile.avif       (600 × 800)
/images/khoa-hoc-mobile.webp       (600 × 800)
/images/khoa-hoc-mobile.jpg        (600 × 800)
/images/khoa-hoc-desktop.avif      (1200 × 600)
/images/khoa-hoc-desktop.webp      (1200 × 600)
/images/khoa-hoc-desktop.jpg       (1200 × 600)
/images/giang-vien-480.jpg         (480 × 320)
/images/giang-vien-960.jpg         (960 × 640)
```

Các URL minh họa cần được máy chủ thực sự phục vụ trong dự án; chỉ viết `srcset` không tạo tệp. Phần HTML dưới đây vừa có art direction, vừa có dự phòng định dạng:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa học HTML ngữ nghĩa</title>
    <style>
      body { margin: 0; font-family: system-ui, sans-serif; }
      main { max-width: 960px; margin-inline: auto; }
      .hero img, .teacher img {
        display: block;
        max-width: 100%;
        height: auto;
      }
      figure { margin-inline: 0; }
    </style>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Danh sách khóa học</a>
      </nav>
    </header>

    <main>
      <h1>Khóa học HTML ngữ nghĩa</h1>
      <p>Học cách tạo tài liệu dễ đọc và dễ tiếp cận.</p>

      <figure class="hero">
        <picture>
          <source media="(max-width: 600px)"
                  type="image/avif"
                  srcset="/images/khoa-hoc-mobile.avif"
                  width="600" height="800">
          <source media="(max-width: 600px)"
                  type="image/webp"
                  srcset="/images/khoa-hoc-mobile.webp"
                  width="600" height="800">
          <source media="(max-width: 600px)"
                  type="image/jpeg"
                  srcset="/images/khoa-hoc-mobile.jpg"
                  width="600" height="800">
          <source type="image/avif"
                  srcset="/images/khoa-hoc-desktop.avif"
                  width="1200" height="600">
          <source type="image/webp"
                  srcset="/images/khoa-hoc-desktop.webp"
                  width="1200" height="600">
          <img
            src="/images/khoa-hoc-desktop.jpg"
            alt="Học viên và giảng viên trao đổi bên bàn học"
            width="1200"
            height="600">
        </picture>
        <figcaption>Buổi học thực hành theo nhóm.</figcaption>
      </figure>

      <section aria-labelledby="teacher-title">
        <h2 id="teacher-title">Giảng viên</h2>
        <figure class="teacher">
          <img
            src="/images/giang-vien-480.jpg"
            srcset="/images/giang-vien-480.jpg 480w,
                    /images/giang-vien-960.jpg 960w"
            sizes="(min-width: 480px) 480px, 100vw"
            alt="Giảng viên đang hướng dẫn học viên thao tác trên máy"
            width="480"
            height="320">
          <figcaption>Giảng viên hỗ trợ thực hành trực tiếp.</figcaption>
        </figure>
        <p>
          <a href="/dang-ky">Đến trang đăng ký khóa học</a>.
        </p>
      </section>
    </main>
  </body>
</html>
```

### Phân tích ví dụ

1. Bìa khóa học cần **hai khung cắt khác nhau**, nên `picture` phù hợp. Các nguồn mobile đứng trước nhóm desktop để có thể được chọn khi điều kiện `media` đúng.
2. Mỗi khung cắt có AVIF/WebP và JPEG phù hợp; bản JPEG desktop nằm ở `img`, ảnh thực sự của tài liệu.
3. `alt` trên `img` mô tả nội dung ảnh ở cả hai khung cắt, còn `figcaption` nói về bối cảnh của ảnh.
4. Ảnh giảng viên **không cần art direction**; hai tệp khác độ phân giải cùng nội dung nên `img srcset` + `sizes` đủ.
5. Các `width`/`height` hỗ trợ đặt trước tỷ lệ ảnh; CSS cho phép ảnh thu lại trên vùng chứa hẹp.
6. `nav`, `h1`, `h2` và `a href` giữ cấu trúc, đường đi và chức năng chính kể cả khi script không chạy.

**Ràng buộc của ví dụ:** `sizes="(min-width: 480px) 480px, 100vw"` giả định ảnh giảng viên rộng tối đa 480 CSS px và gần bằng viewport ở màn hình nhỏ. Nếu bố cục thực có khoảng đệm hoặc sidebar, sửa `sizes` để không làm trình duyệt tải ảnh lớn hơn cần thiết.

## 14. Những lỗi thường gặp

| Lỗi hoặc ngộ nhận | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `<source src="anh.jpg">` bên trong `picture` | Không cung cấp nguồn qua thuộc tính đúng cho ảnh. | Dùng `srcset` trên `source` trong `picture`. |
| Chỉ viết `source`, bỏ `img` | Không có phần tử ảnh dự phòng và không có `alt` phù hợp. | Luôn có `img` cuối nhóm. |
| Đặt nguồn media rộng trước nguồn media hẹp dù cả hai có thể khớp | Nguồn rộng được chọn trước. | Sắp điều kiện theo mức độ ưu tiên, kiểm tra vùng giao nhau. |
| Đặt `alt` trên `source` | Không tạo mô tả thay thế cho ảnh. | Đặt `alt` trên `img`. |
| Dùng `type="image/avif"` nhưng tệp thật là JPEG | Tín hiệu hỗ trợ định dạng không khớp với tài nguyên. | Ghi đúng MIME type và phân phối tệp đúng. |
| Nghĩ `img src` luôn được tải khi `source` trả 404 | Có thể hiển thị ảnh lỗi thay vì ảnh dự phòng. | Kiểm tra URL, HTTP, MIME và các tệp được chọn. |
| Dùng `2x` và `800w` cùng một `srcset` | Danh sách ứng viên sai mô hình descriptor. | Chọn `x` hoặc `w` nhất quán. |
| Viết `480w` cho tệp thực tế rộng 800 px | Khai báo không phản ánh kích thước ứng viên. | Dùng đúng chiều rộng nội tại của file. |
| Dùng `w` nhưng khai báo `sizes` không khớp bố cục | Có thể tải ảnh lớn/nhỏ không phù hợp. | Đo vùng hiển thị và cập nhật `sizes`. |
| Dùng `media` với giả định nó biết chiều rộng của card | Chọn nguồn theo viewport thay vì container. | Hiểu điều kiện media; thiết kế lại cách chọn theo bố cục. |
| Chỉ dùng CSS ẩn một trong hai `img` | Có thể tải thừa và tạo nội dung ảnh trùng. | Dùng một `picture` với một `img` khi đó là cùng ảnh theo các bản cắt. |
| Không khai báo kích thước ảnh | Nội dung có thể xô lệch khi ảnh tải muộn. | Khai báo `width`/`height` và CSS tỷ lệ phù hợp. |
| `alt` chỉ ghi “ảnh”, “hình minh họa” | Không truyền đạt thông tin cần thiết. | Mô tả ý nghĩa ảnh trong ngữ cảnh. |
| Bật `loading="lazy"` cho ảnh bìa đầu trang mà không kiểm tra | Ảnh quan trọng có thể xuất hiện muộn. | Thử hiệu năng thực tế; thường ưu tiên tải ảnh quan trọng. |
| Nghĩ `picture` cần JavaScript mới chọn được nguồn | Thêm phụ thuộc không cần thiết. | Dùng HTML `picture`/`source` đúng cách, JavaScript chỉ tăng cường nếu có lý do. |

## 15. Bài thực hành: ảnh giới thiệu sản phẩm

**Tình huống.** Một trang giới thiệu bình giữ nhiệt có những tệp ảnh đã được xuất bản tại các URL sau:

| URL | Nội dung ảnh | Kích thước pixel |
| --- | --- | --- |
| `/images/binh-mobile-400.avif` | Bình chụp cận, khung dọc | 400 × 600 |
| `/images/binh-mobile-800.avif` | Cùng khung dọc, độ phân giải cao | 800 × 1200 |
| `/images/binh-mobile-400.jpg` | Cùng khung dọc, JPEG | 400 × 600 |
| `/images/binh-mobile-800.jpg` | Cùng khung dọc, JPEG độ phân giải cao | 800 × 1200 |
| `/images/binh-desktop-900.webp` | Bình trong bối cảnh nhà bếp, khung ngang | 900 × 450 |
| `/images/binh-desktop-1800.webp` | Cùng khung ngang, độ phân giải cao | 1800 × 900 |
| `/images/binh-desktop-900.jpg` | Cùng khung ngang, JPEG | 900 × 450 |
| `/images/binh-desktop-1800.jpg` | Cùng khung ngang, JPEG độ phân giải cao | 1800 × 900 |

**Quy tắc giao diện:**

- Khi viewport **tối đa 600 CSS px**, dùng **khung dọc**.
- Trên viewport **lớn hơn 600 CSS px**, dùng **khung ngang**.
- Ảnh hiển thị rộng gần bằng viewport khi dưới 900 CSS px, rộng tối đa khoảng 900 CSS px khi viewport lớn hơn.
- Ưu tiên AVIF cho khung dọc, WebP cho khung ngang; có JPEG dự phòng cho cả hai khung.
- Nội dung thay thế phải cho biết đây là **bình giữ nhiệt màu xanh có nắp vặn**.
- Không được yêu cầu JavaScript để chọn nguồn hoặc xem thông tin sản phẩm.

### 15.1. Yêu cầu

1. Viết `picture` với các `source` phù hợp, bao gồm một nhóm cho khung dọc và một nhóm cho khung ngang.
2. Dùng `srcset` với descriptor `w` ở các cặp ảnh có hai kích thước, cùng `sizes` phù hợp với quy tắc vùng hiển thị.
3. Đặt `media`, `type` và **thứ tự `source`** để bản dọc được ưu tiên ở màn hình hẹp, bản ngang ở màn hình rộng, có JPEG tương ứng khi cần.
4. Đặt `img` cuối nhóm với `src` JPEG ngang dự phòng, `alt` đúng và `width`/`height` theo tệp.
5. Viết CSS để ảnh co giãn không vượt quá 900 CSS px và không bị méo. Kiểm tra trường hợp khung dọc có tỷ lệ khác khung ngang.
6. Dùng DevTools để xem `currentSrc`, `naturalWidth`, Network và thử viewport 390 px, 768 px, 1200 px. Dự đoán **nhóm nguồn** sẽ khớp, nhưng không khẳng định một ứng viên độ phân giải nhất định sẽ luôn được chọn nếu chưa biết DPR/chính sách tải.
7. Tắt CSS/JavaScript và chặn tải ảnh để đánh giá ý nghĩa nội dung và văn bản thay thế.

### 15.2. Một lời giải để tự đối chiếu

```html
<figure class="product-photo">
  <picture>
    <!-- Bản cắt dọc, dùng AVIF nếu hỗ trợ. -->
    <source
      media="(max-width: 600px)"
      type="image/avif"
      srcset="/images/binh-mobile-400.avif 400w,
              /images/binh-mobile-800.avif 800w"
      sizes="100vw"
      width="400"
      height="600">

    <!-- JPEG vẫn giữ khung dọc khi AVIF không dùng được. -->
    <source
      media="(max-width: 600px)"
      type="image/jpeg"
      srcset="/images/binh-mobile-400.jpg 400w,
              /images/binh-mobile-800.jpg 800w"
      sizes="100vw"
      width="400"
      height="600">

    <!-- Khung ngang cho viewport rộng. -->
    <source
      type="image/webp"
      srcset="/images/binh-desktop-900.webp 900w,
              /images/binh-desktop-1800.webp 1800w"
      sizes="(min-width: 900px) 900px, 100vw"
      width="900"
      height="450">

    <img
      src="/images/binh-desktop-900.jpg"
      srcset="/images/binh-desktop-900.jpg 900w,
              /images/binh-desktop-1800.jpg 1800w"
      sizes="(min-width: 900px) 900px, 100vw"
      alt="Bình giữ nhiệt màu xanh có nắp vặn"
      width="900"
      height="450">
  </picture>
  <figcaption>Bình giữ nhiệt màu xanh.</figcaption>
</figure>
```

```css
.product-photo {
  margin-inline: 0;
}

.product-photo img {
  display: block;
  width: 100%;
  max-width: 900px;
  height: auto;
}
```

**Tự đối chiếu kết quả chọn nhóm:**

| Viewport | Nhóm nguồn được ưu tiên nếu hỗ trợ định dạng | Vì sao? |
| --- | --- | --- |
| 390 CSS px | AVIF dọc; nếu không hỗ trợ thì JPEG dọc | Hai `source` đầu có `media` đúng. |
| 768 CSS px | WebP ngang nếu hỗ trợ, nếu không thì JPEG ngang | `media` mobile sai, nhóm desktop được xét. |
| 1200 CSS px | WebP ngang nếu hỗ trợ, nếu không thì JPEG ngang | Khung ngang và slot dự kiến 900 CSS px. |

Với nguồn JPEG ngang ở `img`, thuộc tính `srcset` tiếp tục cho trình duyệt lựa chọn ứng viên theo chiều rộng thay vì chỉ dùng tệp `src`. CSS trên đảm bảo kích thước thực không vượt quá 900 px **nếu vùng cha đủ rộng**; ở vùng cha hẹp, ảnh co theo 100% vùng cha. Do đó, `sizes` trong lời giải là **xấp xỉ có chủ đích** và cần điều chỉnh nếu bố cục thật có padding, cột lưới hoặc giới hạn container.

Lưu ý về tỷ lệ: khung dọc là 2:3, khung ngang là 2:1. Các thuộc tính `width`/`height` trên `source` nhằm giúp các trình duyệt hỗ trợ giữ tỷ lệ đúng cho nguồn được chọn, còn `img` mang kích thước của bản JPEG ngang. Hãy xác minh việc dự trữ không gian và độ ổn định bố cục trong trình duyệt mục tiêu, đặc biệt nếu ảnh là phần quan trọng đầu trang.

## 16. Nguồn tra cứu

- [WHATWG HTML Living Standard — The picture element](https://html.spec.whatwg.org/multipage/embedded-content.html#the-picture-element): cấu trúc và ý nghĩa của nhóm ảnh.
- [WHATWG HTML Living Standard — The source element](https://html.spec.whatwg.org/multipage/embedded-content.html#the-source-element): cách khai báo nguồn và điều kiện.
- [WHATWG HTML Living Standard — Images](https://html.spec.whatwg.org/multipage/images.html): thuật toán lựa chọn ảnh, `srcset`, `sizes` và nguồn ứng viên.
- [MDN — `<picture>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture): ví dụ art direction và dự phòng định dạng.
- [MDN — `<source>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/source): các thuộc tính `media`, `type` và `srcset`.
- [MDN — Responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images): phân biệt lựa chọn độ phân giải và art direction.
- [MDN — HTMLImageElement.currentSrc](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/currentSrc): xác nhận tài nguyên ảnh đang được chọn.
- [W3C WAI — Images tutorial](https://www.w3.org/WAI/tutorials/images/): cách viết văn bản thay thế theo ý nghĩa ảnh.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra lỗi cấu trúc HTML; không thể xác nhận các tệp ảnh trên máy chủ đều tồn tại.

## Ghi nhớ

**`<picture>` chọn nguồn; `<source>` mô tả điều kiện và danh sách ứng viên; `<img>` là ảnh thực sự được trình bày cùng văn bản `alt`.** Sắp các `source` theo mức ưu tiên, dùng `media` cho art direction và `type` cho dự phòng định dạng. Dùng `srcset`/`sizes` để trình duyệt chọn độ phân giải phù hợp với vùng hiển thị; khi chỉ cần đổi độ phân giải, `img` đơn lẻ thường là đủ. Bảo đảm tệp ảnh tồn tại thật, khai báo kích thước để giảm xô lệch, mô tả bằng `alt` đúng ngữ cảnh và kiểm chứng qua `currentSrc`/Network. Khi hình ảnh tải chậm hoặc lỗi, nội dung HTML chính vẫn cần có ý nghĩa và sử dụng được.
