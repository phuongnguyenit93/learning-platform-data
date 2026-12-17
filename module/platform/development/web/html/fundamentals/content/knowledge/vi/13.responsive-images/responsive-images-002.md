# Width descriptor, `sizes` và cách mô tả kích thước dự kiến

Một bài học HTML có thể được đọc trên điện thoại rộng 360 px, máy tính bảng và màn hình máy tính lớn. Nếu luôn tải cùng một ảnh rất lớn, người dùng màn hình nhỏ có thể phải tải nhiều dữ liệu hơn mức cần thiết. Nếu chỉ cung cấp ảnh nhỏ, nội dung lại dễ bị mờ trên màn hình có mật độ điểm ảnh cao.

HTML giải quyết vấn đề **cùng một ảnh, nhiều độ phân giải** bằng cách kết hợp:

- `srcset`: liệt kê các tệp ảnh ứng viên.
- **Width descriptor** `480w`, `768w`, `1200w`: mô tả **chiều rộng thực của tệp ảnh ứng viên tính bằng pixel nội tại**.
- `sizes`: mô tả **chiều rộng dự kiến của vùng hiển thị ảnh (source size/slot) tính bằng đơn vị CSS**, thường phụ thuộc viewport.
- `src`: cung cấp địa chỉ ảnh mặc định và phương án cho trình duyệt không hiểu cơ chế nâng cao.

Ví dụ mở đầu:

```html
<img
  src="/images/so-do-768.jpg"
  srcset="
    /images/so-do-480.jpg 480w,
    /images/so-do-768.jpg 768w,
    /images/so-do-1200.jpg 1200w"
  sizes="(max-width: 720px) calc(100vw - 32px), 688px"
  width="1200"
  height="800"
  alt="Sơ đồ các thành phần chính của tài liệu HTML">
```

Trình duyệt sử dụng những thông tin này cùng với khả năng của thiết bị và điều kiện tải để chọn **một ứng viên phù hợp**, thay vì bắt buộc tải cả ba ảnh. Cú pháp ở trên không tạo ba hình ảnh trên trang; nó tạo **một phần tử `img` với nhiều nguồn thay thế cho cùng nội dung**.

Đây là bài học thuộc chương **Ảnh thích ứng** trong mô-đun **WEB_HTML**, tập trung vào cách trình duyệt phân tích HTML, quyết định tải tài nguyên và giữ trang có ngữ nghĩa, dễ tiếp cận khi mạng chậm hoặc ảnh gặp lỗi.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích width descriptor `w` khác gì với pixel CSS, thuộc tính `width` và mật độ `x`.
2. Viết `srcset` hợp lệ với nhiều ảnh có cùng nội dung ở các độ rộng khác nhau.
3. Viết `sizes` gồm điều kiện media và kích thước dự kiến, có giá trị dự phòng cuối.
4. Ước lượng độ rộng cần thiết bằng **kích thước hiển thị CSS × device pixel ratio (DPR)**.
5. Đồng bộ `sizes` với quy tắc CSS thực tế, nhất là bố cục responsive.
6. Hiểu vì sao trình duyệt có thể chọn ứng viên khác với phép tính thủ công.
7. Kết hợp `alt`, `width`, `height`, `loading` và `src` để trang dễ tiếp cận, ít dịch chuyển bố cục và hoạt động tốt khi tải chậm.
8. Dùng DevTools để kiểm tra `currentSrc`, chiều rộng hiển thị, kích thước ảnh tải và lượng dữ liệu.
9. Phát hiện lỗi như thiếu `sizes`, khai báo `100%` sai cú pháp, trộn `w` với `x` hoặc đặt width descriptor không đúng tệp nguồn.

## 2. Bốn khái niệm cần phân biệt trước khi viết mã

Một lỗi phổ biến là gọi tất cả các giá trị “width” là cùng một thứ. Trên thực tế có ít nhất bốn khái niệm:

| Khái niệm | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Chiều rộng nội tại của tệp ảnh | Pixel ảnh | Một tệp 1200 × 800 có chiều rộng nội tại 1200 pixel. |
| Width descriptor trong `srcset` | `w` | `1200w` nói rằng ứng viên ảnh ấy rộng **1200 pixel nội tại**. |
| Chiều rộng vùng hiển thị (*slot*) | CSS px | Ví dụ CSS khiến ảnh rộng 600 CSS px trên trang. |
| Device pixel ratio, DPR | Tỷ lệ | Ví dụ khoảng 2 điểm ảnh thiết bị ứng với 1 CSS px, tùy môi trường. |

Giả sử ảnh được trình bày rộng **300 CSS px** trên thiết bị có DPR xấp xỉ **2**. Một ứng viên có độ rộng khoảng **600 pixel nội tại** có thể đủ để cung cấp gần 2 pixel nguồn cho mỗi CSS px:

```text
Chiều rộng slot:    300 CSS px
DPR:                2
Nhu cầu tham khảo:  300 × 2 = 600 pixel ảnh
```

Nếu có các ảnh 320, 640 và 960 pixel, một trình duyệt có thể ưu tiên ứng viên 640 pixel. Nhưng **đây là cách ước lượng để hiểu nguyên lý, không phải quy tắc bắt buộc trình duyệt luôn chọn đúng tệp nhỏ nhất thỏa mãn**. Trình duyệt còn có thể xét băng thông, bộ nhớ đệm, thuật toán riêng, chế độ tiết kiệm dữ liệu và những yếu tố khác.

### CSS px không nhất thiết bằng pixel vật lý

`360px` trong viewport hoặc trong CSS nói đến **đơn vị CSS**, không khẳng định màn hình vật lý chỉ có 360 cột điểm ảnh. Mật độ thiết bị thay đổi cách ảnh nguồn được lấy mẫu để hiển thị.

### `width="1200"` trên `img` khác `1200w` trong `srcset`

```html
<img
  src="/images/minh-hoa-1200.jpg"
  srcset="/images/minh-hoa-600.jpg 600w,
          /images/minh-hoa-1200.jpg 1200w"
  sizes="600px"
  width="1200"
  height="800"
  alt="Sơ đồ mô tả cấu trúc phần tử HTML">
```

- `1200w` là **metadata của một ứng viên trong `srcset`**.
- `width="1200" height="800"` khai báo kích thước nội tại theo tỷ lệ của phần tử ảnh, giúp trình duyệt dự trữ tỷ lệ khung hình và hạn chế dịch chuyển bố cục; CSS có thể điều chỉnh kích thước ảnh hiển thị.
- `sizes="600px"` mô tả **slot dự kiến**, nghĩa là bố cục hiển thị ảnh khoảng 600 CSS px.

Các giá trị có thể giống nhau trong một tình huống nhưng **không thay thế nhau**.

## 3. Cú pháp `srcset` với width descriptor `w`

`srcset` chứa danh sách các **ứng viên** cách nhau bởi dấu phẩy. Mỗi ứng viên gồm URL của tệp ảnh và descriptor mô tả độ rộng:

```html
<img
  src="/images/bai-hoc-768.jpg"
  srcset="
    /images/bai-hoc-480.jpg 480w,
    /images/bai-hoc-768.jpg 768w,
    /images/bai-hoc-1200.jpg 1200w,
    /images/bai-hoc-1536.jpg 1536w"
  sizes="(max-width: 720px) calc(100vw - 32px), 688px"
  width="1200"
  height="800"
  alt="Minh họa cây DOM và các phần tử HTML">
```

Giả định các tệp trong ví dụ được xuất ở đúng kích thước:

| Tệp | Kích thước pixel thực | Width descriptor |
| --- | --- | --- |
| `bai-hoc-480.jpg` | 480 × 320 | `480w` |
| `bai-hoc-768.jpg` | 768 × 512 | `768w` |
| `bai-hoc-1200.jpg` | 1200 × 800 | `1200w` |
| `bai-hoc-1536.jpg` | 1536 × 1024 | `1536w` |

Các tệp phải thật sự tồn tại khi triển khai và nên biểu diễn **cùng một nội dung, cùng bố cục cắt ảnh và tỷ lệ khung hình** nếu chúng được đưa vào một bộ ảnh chọn theo độ phân giải. Các tên tệp chỉ là ví dụ: descriptor không tự đổi kích thước, nén hoặc tạo ra tệp ảnh.

### Quy tắc width descriptor

- Descriptor có dạng **số nguyên dương** theo sau bởi `w`, ví dụ `480w` hoặc `1536w`.
- Số phải phản ánh đúng chiều rộng nội tại của ứng viên; không viết `1200w` cho tệp thật chỉ rộng 600 pixel.
- Các ứng viên trong cùng danh sách không nên có descriptor trùng nhau.
- Không thêm dấu `px`: `480px` không phải width descriptor.
- Với một bộ `srcset`, không **trộn width descriptor `w` và density descriptor `x`** trong cùng danh sách.
- Để trình duyệt quyết định theo slot, nên luôn cung cấp `sizes` phù hợp cùng `srcset` kiểu `w`.

### `srcset` không phải thứ tự ưu tiên

```html
<img
  src="/images/hinh-768.jpg"
  srcset="/images/hinh-1200.jpg 1200w,
          /images/hinh-480.jpg 480w,
          /images/hinh-768.jpg 768w"
  sizes="600px"
  alt="Minh họa HTML">
```

Việc ứng viên `1200w` xuất hiện trước không có nghĩa trình duyệt bắt buộc tải nó trước. Thông tin quan trọng là **descriptor** và nhu cầu hiển thị được tính, không phải thứ tự viết trong danh sách.

Nên sắp xếp từ nhỏ đến lớn trong mã để con người dễ kiểm tra và bảo trì.

## 4. `sizes` mô tả **slot hiển thị dự kiến**, không mô tả tệp ảnh

Trong mô hình dùng width descriptor, trình duyệt cần biết **ảnh sẽ rộng bao nhiêu trong bố cục**. Nhưng trình tải tài nguyên có thể phải quyết định tải ảnh rất sớm, trước khi mọi CSS, font và bố cục cuối cùng được tính xong.

`sizes` cung cấp một chuỗi mô tả **kích thước nguồn dự kiến theo điều kiện media**.

```html
sizes="(max-width: 720px) calc(100vw - 32px), 688px"
```

Cách đọc:

1. Nếu viewport rộng tối đa 720 CSS px, dự kiến ảnh chiếm `100vw - 32px`.
2. Nếu không thỏa điều kiện trên, dùng `688px`.
3. Đây là gợi ý về **chiều rộng slot**, không phải một lệnh CSS để thay đổi kích thước hiển thị.

Nếu CSS thực tế hiển thị ảnh rộng khác, `sizes` không làm CSS tự đổi theo. Khi đó, trình duyệt có thể chọn ảnh nguồn không tối ưu.

### Cú pháp tổng quát

```text
sizes="(điều-kiện-media-1) độ-rộng-1,
       (điều-kiện-media-2) độ-rộng-2,
       độ-rộng-dự-phòng"
```

Trình duyệt xem các mục theo thứ tự và sử dụng **kích thước của điều kiện phù hợp đầu tiên**. Nếu không điều kiện nào phù hợp, nó lấy kích thước dự phòng ở cuối.

Ví dụ:

```html
sizes="
  (max-width: 480px) 100vw,
  (max-width: 900px) 50vw,
  600px"
```

- Viewport 400px: mục đầu đúng → slot khoảng 400 CSS px.
- Viewport 700px: mục đầu sai, mục thứ hai đúng → slot khoảng 350 CSS px.
- Viewport 1200px: hai mục đầu sai → slot 600 CSS px.

Những con số trên mô tả **giả định của tác giả về bố cục**. Để khai báo đúng, CSS của trang phải thật sự tạo ra các kích thước tương ứng.

### Các đơn vị và hàm thường gặp trong `sizes`

| Cách viết | Ý nghĩa |
| --- | --- |
| `320px` | Slot dự kiến rộng 320 CSS px. |
| `100vw` | Slot rộng khoảng 100% chiều rộng viewport. |
| `50vw` | Slot rộng khoảng một nửa viewport. |
| `40rem` | Slot dùng đơn vị rem. |
| `calc(100vw - 32px)` | Slot bằng viewport trừ 32 CSS px. |
| `min(100vw, 640px)` | Slot là giá trị nhỏ hơn giữa viewport và 640 CSS px, khi cú pháp/hỗ trợ phù hợp. |

`sizes` nhận **độ dài CSS phù hợp cho source size**, không dùng trực tiếp phần trăm như một chiều rộng CSS thông thường. Ví dụ, `sizes="100%"` **không hợp lệ**; nếu ảnh dự kiến rộng viewport, dùng `100vw`. Nếu ảnh chỉ rộng vùng chứa không được xác định bởi viewport, bạn cần suy ra hoặc xấp xỉ kích thước slot theo layout thực tế, thay vì thay bừa bằng `100%`.

### Giá trị dự phòng cuối nên rõ ràng

```html
<!-- Dễ hiểu: có kích thước dự phòng -->
sizes="(max-width: 600px) 100vw, 600px"
```

Giá trị `600px` cuối cùng được dùng khi viewport không thỏa điều kiện. Nếu thiếu mô tả phù hợp, trình duyệt có thể phải dựa vào các giá trị mặc định, dẫn đến lựa chọn không như dự định.

## 5. Đồng bộ `sizes` với CSS thật

Đây là phần quan trọng nhất trong thực tế: không chọn `sizes` chỉ theo cảm giác. Hãy xem **CSS thực sự làm ảnh rộng bao nhiêu**.

Ví dụ trang bài học có chiều ngang phần nội dung tối đa 688px và chừa tổng 32px lề ngang trên màn hình nhỏ:

```html
<style>
  body {
    margin: 0;
  }

  .noi-dung {
    width: min(calc(100% - 32px), 688px);
    margin-inline: auto;
  }

  .anh-bai {
    display: block;
    width: 100%;
    height: auto;
  }
</style>

<main class="noi-dung">
  <h1>DOM trong HTML</h1>

  <img
    class="anh-bai"
    src="/images/dom-768.jpg"
    srcset="
      /images/dom-480.jpg 480w,
      /images/dom-768.jpg 768w,
      /images/dom-1200.jpg 1200w,
      /images/dom-1536.jpg 1536w"
    sizes="(max-width: 720px) calc(100vw - 32px), 688px"
    width="1200"
    height="800"
    alt="Sơ đồ cây DOM gồm phần tử html, head và body">
</main>
```

Ta có:

```text
CSS phần chứa:
  width = min(viewport - 32px, 688px)

CSS ảnh:
  width = 100% của phần chứa

=> Chiều rộng slot ảnh:
  min(viewport - 32px, 688px)
```

Với viewport 360px, slot dự kiến rộng 328px. Với viewport 1000px, phần chứa bị giới hạn ở 688px và ảnh cũng rộng 688px.

Khai báo `sizes="(max-width: 720px) calc(100vw - 32px), 688px"` mô phỏng đúng hai vùng bố cục này:

- Khi viewport không quá 720px, phần chứa không vượt 688px, slot được tính bằng `100vw - 32px`.
- Khi viewport trên 720px, chiều rộng bị giới hạn ở 688px.

**Lưu ý:** độ rộng viewport, giá trị `vw` và cách trình duyệt xử lý thanh cuộn có thể có chi tiết khác nhau trong từng môi trường; đây là mô hình nhất quán để học, không phải cam kết rằng giá trị thực luôn trùng từng pixel trong mọi tình huống.

### `sizes` không thiết lập CSS

```html
<img src="/images/anh.jpg"
     srcset="/images/anh-480.jpg 480w, /images/anh-960.jpg 960w"
     sizes="600px"
     alt="Minh họa">
```

Đoạn trên **không tự làm phần tử rộng 600 CSS px**. Nếu CSS sau đó quy định `width: 100%` trong một cột rộng 300px thì ảnh hiển thị rộng 300px, còn `sizes` vẫn nói với thuật toán lựa chọn tài nguyên rằng slot dự kiến là 600px.

Hậu quả có thể là tải ảnh quá lớn. Vì thế, khi sửa CSS, hãy kiểm tra lại `sizes`.

## 6. Tính ví dụ với viewport và DPR

Giả sử trang dùng CSS ở mục trước cùng bốn ảnh ứng viên 480, 768, 1200, 1536 pixel.

Để ước lượng ứng viên, dùng công thức học tập:

\[
\text{Độ rộng ảnh cần tham khảo} \approx \text{chiều rộng slot (CSS px)} \times \text{DPR}
\]

Đây là **mức phân giải tham khảo**. Trình duyệt có quyền chọn khác tùy chính sách.

### Trường hợp A: điện thoại, DPR 1

- Viewport: 360 CSS px.
- `sizes` khớp điều kiện tối đa 720px.
- Slot: `360 - 32 = 328` CSS px.
- DPR: 1.
- Nhu cầu tham khảo: `328 × 1 = 328` pixel nguồn.

Trong các ứng viên, `480w` có thể là lựa chọn phù hợp vì đủ rộng hơn 328 pixel.

### Trường hợp B: cùng điện thoại, DPR 2

- Viewport: 360 CSS px.
- Slot: 328 CSS px.
- DPR: 2.
- Nhu cầu tham khảo: `328 × 2 = 656` pixel.

Ứng viên `768w` có thể phù hợp hơn `480w` vì cung cấp khoảng `768 / 328 ≈ 2,34` pixel nguồn trên một CSS px.

### Trường hợp C: desktop, DPR 1

- Viewport: 1200 CSS px.
- Điều kiện `max-width: 720px` sai.
- Slot: 688 CSS px.
- DPR: 1.
- Nhu cầu tham khảo: 688 pixel.

Ứng viên `768w` có thể phù hợp.

### Trường hợp D: desktop, DPR 2

- Viewport: 1200 CSS px.
- Slot: 688 CSS px.
- DPR: 2.
- Nhu cầu tham khảo: 1376 pixel.

Ứng viên `1536w` có thể phù hợp nếu cần mật độ gần 2× và tài nguyên có sẵn.

| Viewport (CSS px) | DPR giả định | Slot từ `sizes` (CSS px) | Nhu cầu tham khảo (pixel) | Ứng viên minh họa |
| ---: | ---: | ---: | ---: | --- |
| 360 | 1 | 328 | 328 | `480w` |
| 360 | 2 | 328 | 656 | `768w` |
| 1200 | 1 | 688 | 688 | `768w` |
| 1200 | 2 | 688 | 1376 | `1536w` |

Không xây dựng mã JavaScript để tự ép trình duyệt chọn theo bảng. Đây là nhiệm vụ của thuật toán lựa chọn ảnh responsive đã có trong trình duyệt.

## 7. Width descriptor `w` khác density descriptor `x` ra sao?

Hai cách khai báo giải quyết các trường hợp gần nhau nhưng dựa trên thông tin khác nhau.

### Density descriptor: các bản 1×, 2×

```html
<img
  src="/images/logo-1x.png"
  srcset="
    /images/logo-1x.png 1x,
    /images/logo-2x.png 2x"
  width="160"
  height="60"
  alt="Logo của thư viện học HTML">
```

Ở đây, hai ứng viên được tác giả khai báo theo **mật độ**. Cách này phù hợp với logo hoặc hình có kích thước hiển thị tương đối ổn định, chẳng hạn luôn rộng khoảng 160 CSS px.

### Width descriptor: nhiều độ rộng nguồn

```html
<img
  src="/images/bai-viet-768.jpg"
  srcset="
    /images/bai-viet-480.jpg 480w,
    /images/bai-viet-768.jpg 768w,
    /images/bai-viet-1200.jpg 1200w"
  sizes="(max-width: 700px) 100vw, 700px"
  width="1200"
  height="800"
  alt="Minh họa cấu trúc bài viết HTML">
```

Ở đây, width descriptor cho phép trình duyệt suy ra mật độ hiệu dụng từ **độ rộng slot**. Cách này phù hợp hơn cho ảnh nội dung thay đổi độ rộng đáng kể theo viewport.

| Tiêu chí | `x` descriptor | `w` descriptor |
| --- | --- | --- |
| Ví dụ | `1x`, `2x` | `480w`, `1200w` |
| Mô tả | Mật độ dự kiến của tệp | Độ rộng nội tại của tệp ảnh |
| Khi hợp lý | Ảnh hiển thị có kích thước tương đối ổn định | Ảnh thay đổi chiều rộng theo layout |
| `sizes` | Thường không cần để chọn theo `x` | Rất quan trọng để mô tả slot |
| Có thể trộn `w` và `x` trong cùng `srcset`? | Không | Không |

Ví dụ **sai**:

```html
<!-- Sai: trộn hai loại descriptor trong cùng srcset -->
<img
  src="/images/hinh.jpg"
  srcset="/images/hinh-480.jpg 480w, /images/hinh-2x.jpg 2x"
  alt="Minh họa">
```

Hãy chọn một mô hình cho một danh sách ứng viên.

## 8. Điều gì xảy ra khi không viết `sizes`?

Khi `img` có `srcset` sử dụng width descriptor nhưng không có `sizes` hữu dụng, mô hình lựa chọn thông thường sẽ giả định kích thước nguồn là khoảng **`100vw`** (trong những trường hợp không có quy tắc đặc biệt như `sizes="auto"` được hỗ trợ).

Ví dụ:

```html
<!-- Thiếu sizes: mặc định có thể khiến trình duyệt dự đoán ảnh rộng cả viewport -->
<img
  src="/images/anh-768.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-768.jpg 768w,
          /images/anh-1536.jpg 1536w"
  alt="Minh họa">
```

Nếu viewport 1200px nhưng CSS thực tế giới hạn ảnh chỉ 400px, dự đoán 100vw lớn hơn slot thực. Trình duyệt có thể tải tệp lớn không cần thiết.

Dạng sửa phù hợp khi slot luôn khoảng 400 CSS px:

```html
<img
  src="/images/anh-768.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-768.jpg 768w,
          /images/anh-1536.jpg 1536w"
  sizes="400px"
  width="1200"
  height="800"
  alt="Minh họa">
```

Nhưng nếu layout thay đổi theo viewport, đừng đặt cứng `400px`; hãy mô tả các điều kiện media tương ứng.

## 9. Các mẫu `sizes` thường dùng

### Mẫu A: ảnh tràn ngang viewport

Nếu CSS thực sự làm ảnh rộng bằng viewport:

```html
<img
  src="/images/banner-1200.jpg"
  srcset="/images/banner-600.jpg 600w,
          /images/banner-1200.jpg 1200w,
          /images/banner-1800.jpg 1800w"
  sizes="100vw"
  width="1800"
  height="900"
  alt="Ảnh minh họa chủ đề học HTML">
```

Dùng `100vw` là hợp lý **chỉ khi** vùng hiển thị thực sự gần 100% viewport. Nếu trang có padding và ảnh không chiếm hết chiều ngang, cần trừ khoảng chừa đó.

### Mẫu B: vùng nội dung có độ rộng tối đa

Giả sử CSS làm ảnh rộng bằng vùng nội dung, vùng này không vượt 640px:

```html
<img
  src="/images/bai-800.jpg"
  srcset="/images/bai-480.jpg 480w,
          /images/bai-800.jpg 800w,
          /images/bai-1280.jpg 1280w"
  sizes="(max-width: 672px) calc(100vw - 32px), 640px"
  width="1280"
  height="853"
  alt="Ảnh minh họa một bài thực hành HTML">
```

Ngưỡng 672px ở đây xuất phát từ `640 + 32`, với giả định lề tổng là 32px và bố cục thực tế đúng như vậy.

### Mẫu C: ảnh ở nửa viewport trên màn hình lớn

Giả sử CSS quy định: ở màn hình nhỏ ảnh chiếm gần toàn viewport trừ 32px; từ 900px trở lên, ảnh nằm trong cột rộng khoảng một nửa viewport.

```html
<img
  src="/images/the-768.jpg"
  srcset="/images/the-480.jpg 480w,
          /images/the-768.jpg 768w,
          /images/the-1200.jpg 1200w"
  sizes="(min-width: 900px) 50vw, calc(100vw - 32px)"
  width="1200"
  height="800"
  alt="Ảnh minh họa thẻ bài viết">
```

Quan trọng: `50vw` **không tự trừ gap, padding hay phần cột khác**. Nếu vùng cột thực rộng `calc(50vw - 24px)`, hãy phản ánh chênh lệch đó trong `sizes` hoặc dùng một xấp xỉ có lý do, rồi đo thực tế.

### Mẫu D: nhiều điều kiện theo độ rộng viewport

```html
<img
  src="/images/hinh-800.jpg"
  srcset="/images/hinh-400.jpg 400w,
          /images/hinh-800.jpg 800w,
          /images/hinh-1200.jpg 1200w"
  sizes="
    (max-width: 480px) calc(100vw - 24px),
    (max-width: 960px) 50vw,
    600px"
  width="1200"
  height="800"
  alt="Ảnh minh họa cấu trúc HTML">
```

`sizes` đánh giá điều kiện **từ trái sang phải**. Tại viewport 440px, dùng mục đầu tiên; tại 700px, dùng 50vw; trên 960px, dùng 600px. Không nhất thiết phải khai báo nhiều điểm ngắt: chỉ tạo điều kiện khi CSS thực sự làm đổi công thức slot.

## 10. Các giới hạn cần hiểu khi mô tả kích thước dự kiến

`sizes` không phải một bộ máy đọc toàn bộ CSS rồi đo chính xác ảnh trong mọi trường hợp. Nó mô tả **ước lượng theo điều kiện media**. Một số bố cục khiến việc dự báo khó hơn:

- Vùng cha có chiều rộng theo nội dung (intrinsic sizing) không xác định chỉ từ viewport.
- Ảnh nằm trong grid có nhiều cột tự co, gap động hoặc container phức tạp.
- Một khung có thể mở/đóng hoặc bị thay đổi chiều rộng theo tương tác.
- Quảng cáo, font hoặc nội dung bất đồng bộ khiến kích thước layout thay đổi sau khi tải.
- Các điều kiện responsive dựa vào kích thước container thay vì viewport.

Trong những trường hợp này, hãy **đo kích thước thực** ở những tình huống quan trọng, chọn `sizes` gần với thực tế nhất và giảm số lượng quy tắc không cần thiết. Nếu dùng kỹ thuật nâng cao `sizes="auto"` với ảnh tải trễ được trình duyệt hỗ trợ, cần kiểm tra hành vi và giá trị dự phòng; không nên coi đó là cách thay thế mọi việc thiết kế layout.

### `sizes="auto"` là gì?

Đối với ảnh sử dụng `loading="lazy"` trong những điều kiện được HTML và trình duyệt hỗ trợ, `auto` có thể cho phép trình duyệt lấy kích thước hiển thị thực của ảnh làm source size thay vì chỉ dựa trên giả định do tác giả viết.

Ví dụ cú pháp nâng cao:

```html
<img
  loading="lazy"
  src="/images/anh-800.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-800.jpg 800w,
          /images/anh-1200.jpg 1200w"
  sizes="auto, (max-width: 720px) 100vw, 640px"
  width="1200"
  height="800"
  alt="Minh họa tài liệu HTML">
```

`auto` chỉ có ý nghĩa trong trường hợp hợp lệ, chẳng hạn ảnh lazy-load đủ điều kiện; phần còn lại là **fallback** khi `auto` không áp dụng. Đây không phải thuộc tính bắt buộc cho mọi ảnh responsive. Đối với người mới học, cách viết `sizes` theo layout CSS rõ ràng vẫn là nền tảng cần nắm vững.

## 11. `src`, `width`, `height` và `alt` vẫn cần thiết

Cơ chế ảnh thích ứng tập trung vào **lựa chọn tài nguyên**, nhưng một ảnh HTML tốt còn cần thông tin khác.

### `src` là nguồn mặc định

```html
<img
  src="/images/anh-768.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-768.jpg 768w,
          /images/anh-1200.jpg 1200w"
  sizes="(max-width: 720px) 100vw, 720px"
  alt="Minh họa một bài học HTML">
```

`src` cung cấp địa chỉ mặc định và hỗ trợ các môi trường không sử dụng `srcset`. Trong trình duyệt hiện đại, khi `srcset` kiểu `w` hợp lệ, ảnh thực sự được chọn có thể không phải tệp trong `src`.

Không suy luận rằng có `src` thì trình duyệt chắc chắn phải tải nó **trước**, rồi mới tải `srcset`: thuật toán tải và preloader có thể lựa chọn sớm để tránh tải thừa.

### `width` và `height` giúp dự trữ tỷ lệ

```html
<img
  src="/images/so-do-1200.jpg"
  width="1200"
  height="800"
  alt="Sơ đồ ngữ nghĩa trang HTML">
```

Khi biết tỷ lệ 1200 : 800, trình duyệt có thể dự trữ diện tích phù hợp trước khi tải đủ ảnh. Điều này giúp hạn chế **layout shift** (nội dung bị xô lệch) khi tài nguyên đến muộn.

Kết hợp CSS:

```css
.anh-trong-bai {
  display: block;
  max-width: 100%;
  height: auto;
}
```

`width` và `height` nên phản ánh **tỷ lệ phù hợp của ảnh**. Khi các ứng viên khác tỷ lệ hoặc ảnh bị cắt theo kích thước khác, cần kiểm tra bố cục để không tạo khoảng giữ chỗ sai. Đối với bộ `srcset` cùng nội dung, cố gắng xuất các ứng viên cùng tỷ lệ khung hình.

### `alt` là yêu cầu về ý nghĩa, không phải độ phân giải

```html
<img
  src="/images/dom-768.jpg"
  srcset="/images/dom-480.jpg 480w,
          /images/dom-768.jpg 768w"
  sizes="(max-width: 720px) 100vw, 700px"
  width="1200"
  height="800"
  alt="Cây DOM có phần tử html, gồm head và body">
```

`alt` mô tả nội dung mang thông tin của hình ảnh. Nếu ảnh lỗi hoặc người dùng không nhìn thấy hình, văn bản thay thế vẫn giúp họ hiểu điều thiết yếu.

Nếu ảnh **thuần túy trang trí**, `alt=""` thường phù hợp hơn mô tả dài vô nghĩa. Khi ảnh chứa biểu đồ hoặc sơ đồ phức tạp, có thể cần giải thích bổ sung gần ảnh, không chỉ dồn tất cả vào một `alt` rất dài.

`srcset` và `sizes` không thay thế `alt`.

## 12. Tải trễ, ảnh quan trọng và điều kiện mạng chậm

Thuộc tính `loading="lazy"` cho phép trì hoãn tải một số ảnh ngoài vùng nhìn thấy, giúp tránh tranh băng thông với nội dung quan trọng:

```html
<img
  src="/images/bai-768.jpg"
  srcset="/images/bai-480.jpg 480w,
          /images/bai-768.jpg 768w,
          /images/bai-1200.jpg 1200w"
  sizes="(max-width: 720px) 100vw, 720px"
  width="1200"
  height="800"
  loading="lazy"
  alt="Minh họa của bài học phía dưới trang">
```

Đừng mặc định đặt `loading="lazy"` lên **mọi** ảnh. Ảnh quan trọng ngay đầu trang, đặc biệt ảnh có thể trở thành nội dung lớn nhất khi tải (*LCP*), thường cần được tải sớm hơn. Với ảnh quan trọng trong vùng nhìn thấy, có thể cân nhắc ưu tiên tải theo tình huống thực tế, chẳng hạn `fetchpriority="high"`, nhưng không lạm dụng ưu tiên cao cho nhiều tài nguyên.

Cơ chế ảnh responsive và tải trễ giải quyết hai câu hỏi khác nhau:

- `srcset` + `sizes`: **tải ứng viên nào?**
- `loading` và mức ưu tiên tải: **tải lúc nào hoặc ưu tiên đến đâu?**

Nếu người dùng có mạng chậm, mô tả `sizes` đúng giúp hạn chế tải tệp lớn không cần thiết. Tuy nhiên, nếu mọi ứng viên đều là ảnh lớn với dung lượng nặng do nén kém, hiệu quả vẫn thấp. Cần tối ưu định dạng, chất lượng nén và kích thước tệp nguồn.

## 13. `<picture>` và art direction: khi nội dung ảnh thay đổi

`srcset` theo width descriptor phù hợp khi nhiều tệp thể hiện **cùng một khung hình ở các độ phân giải**.

Nếu trên điện thoại bạn cần **ảnh được cắt theo bố cục khác** để chủ thể vẫn dễ nhìn, đó là bài toán *art direction*. Phần tử `<picture>` và `<source media>` có thể cung cấp nguồn khác theo điều kiện.

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/chu-de-cat-doc-600.jpg 600w,
            /images/chu-de-cat-doc-900.jpg 900w"
    sizes="100vw">

  <img
    src="/images/chu-de-ngang-1200.jpg"
    srcset="/images/chu-de-ngang-800.jpg 800w,
            /images/chu-de-ngang-1200.jpg 1200w"
    sizes="(max-width: 1000px) 100vw, 1000px"
    width="1200"
    height="675"
    alt="Người học đang xem một tài liệu HTML trên máy tính">
</picture>
```

Ở ví dụ:

- Khi viewport tối đa 600px, trình duyệt có thể dùng nhóm ảnh dọc trong `source`.
- Các trường hợp còn lại dùng nhóm ảnh ngang từ `img`.
- Mỗi nhóm width-descriptor có thể có mô tả `sizes` phù hợp với bố cục riêng.
- `alt` vẫn nằm trên `img` và nên mô tả thông tin thiết yếu đúng cho các cách cắt ảnh.

Ví dụ chỉ minh họa cú pháp; khi tỷ lệ ảnh dọc/ngang khác nhau, tác giả cần kiểm tra diện tích dự trữ và khả năng xô lệch bố cục. Không nên đưa ảnh có nội dung khác nhau một cách tùy tiện vào cùng nhóm `srcset` `w` nếu chúng không thực sự là các biến thể cùng một ảnh.

## 14. Kiểm tra bằng DevTools và DOM

Bạn có thể đọc tài nguyên mà trình duyệt thực sự chọn qua thuộc tính DOM `HTMLImageElement.currentSrc`:

```html
<img
  id="anh-minh-hoa"
  src="/images/dom-768.jpg"
  srcset="/images/dom-480.jpg 480w,
          /images/dom-768.jpg 768w,
          /images/dom-1200.jpg 1200w"
  sizes="(max-width: 720px) calc(100vw - 32px), 688px"
  width="1200"
  height="800"
  alt="Sơ đồ cây DOM">
```

```js
const anh = document.querySelector("#anh-minh-hoa");

console.log("Nguồn mặc định:", anh.src);
console.log("Nguồn thực tế:", anh.currentSrc);
console.log("Mô tả sizes:", anh.sizes);
console.log("Độ rộng hiển thị (CSS px):",
            anh.getBoundingClientRect().width);
console.log("DPR tham khảo:", window.devicePixelRatio);
```

Đừng khẳng định `currentSrc === src`: khi `srcset` có hiệu lực, hai giá trị có thể khác nhau. `getBoundingClientRect().width` giúp kiểm tra kích thước CSS thực của phần tử trong tình huống hiện tại.

### Quy trình quan sát

1. Mở trang trong trình duyệt và DevTools.
2. Chọn phần tử `img` trong bảng Elements.
3. Kiểm tra `srcset`, `sizes`, `src`, `width`, `height`, `alt`.
4. Mở Console và đọc `img.currentSrc`, `getBoundingClientRect().width` và `devicePixelRatio`.
5. Mở Network, lọc tài nguyên ảnh và xem tệp thực được tải cùng dung lượng của nó.
6. Mô phỏng viewport hẹp và rộng; kiểm tra ảnh có giữ đúng tỷ lệ, có tràn hoặc gây dịch chuyển bố cục không.
7. Thử tải lại với cache phù hợp khi muốn quan sát hành vi chọn ảnh; trình duyệt có thể **tái sử dụng ảnh đã tải** thay vì tải lại ứng viên nhỏ hơn.
8. Thử kết nối chậm, tắt ảnh hoặc làm lỗi URL để xác minh văn bản thay thế và bố cục vẫn hữu ích.

**Không lấy `naturalWidth` làm bằng chứng tuyệt đối cho chiều rộng pixel gốc của tệp được tải**, vì giá trị DOM có thể phản ánh điều chỉnh theo mật độ hoặc xử lý ảnh của trình duyệt. Khi cần kích thước pixel thật của tệp, hãy kiểm tra metadata của tài nguyên ảnh và thông tin trong Network hoặc công cụ xử lý ảnh.

### Không ép kết quả kiểm tra thành một quy luật chọn ảnh cố định

Hai trình duyệt có thể chọn hai ứng viên khác nhau trong cùng điều kiện. Việc chọn ứng viên thuộc quyền của tác nhân người dùng và có thể thay đổi. Điều cần kiểm tra là **mô tả `sizes` có đúng layout hay không, các ứng viên có hợp lệ không và trải nghiệm có tốt không**.

## 15. Những lỗi thường gặp

### Lỗi 1: Đặt `w` bằng kích thước hiển thị thay vì kích thước tệp

```html
<!-- Giả sử file anh-1200.jpg thật sự rộng 1200 pixel -->
<!-- Sai: khai báo 600w vì CSS hiển thị rộng 600px -->
<img
  src="/images/anh-1200.jpg"
  srcset="/images/anh-1200.jpg 600w"
  sizes="600px"
  alt="Minh họa">
```

**Sửa:** Descriptor phải trùng với chiều rộng nội tại:

```html
<img
  src="/images/anh-1200.jpg"
  srcset="/images/anh-1200.jpg 1200w"
  sizes="600px"
  alt="Minh họa">
```

### Lỗi 2: Viết `sizes="100%"`

```html
<!-- Không hợp lệ với cú pháp sizes -->
<img
  src="/images/anh-768.jpg"
  srcset="/images/anh-768.jpg 768w,
          /images/anh-1200.jpg 1200w"
  sizes="100%"
  alt="Minh họa">
```

**Sửa:** Nếu slot thật sự bằng viewport, dùng `100vw`. Nếu slot bằng phần chứa, mô tả công thức hoặc giá trị phản ánh chiều rộng phần chứa; không dùng phần trăm trực tiếp trong `sizes`.

### Lỗi 3: Thêm `sizes` nhưng CSS không khớp

```html
<!-- sizes nói 100vw dù CSS thực tế giới hạn ảnh khoảng 320px -->
<img
  class="anh-nho"
  src="/images/anh-768.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-768.jpg 768w,
          /images/anh-1200.jpg 1200w"
  sizes="100vw"
  alt="Minh họa">
```

Nếu lớp `anh-nho` làm ảnh rộng 320px, hãy điều chỉnh `sizes` cho đúng với quy tắc CSS, chẳng hạn `sizes="320px"` khi slot ổn định.

### Lỗi 4: Dùng `width` trên `img` để thay `sizes`

```html
<!-- Width trên img không phải mô tả slot theo breakpoint -->
<img
  width="1200"
  height="800"
  src="/images/anh-1200.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-1200.jpg 1200w"
  alt="Minh họa">
```

Kích thước HTML hỗ trợ tỷ lệ khung hình và kích thước ban đầu; nếu CSS làm ảnh responsive, bạn vẫn cần mô tả slot để lựa chọn ảnh được tối ưu.

### Lỗi 5: Trộn `w` và `x` trong một danh sách

```html
<!-- Sai -->
<img
  src="/images/anh.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-2x.jpg 2x"
  alt="Minh họa">
```

**Sửa:** Chọn một loại descriptor nhất quán; với ảnh nội dung co giãn theo viewport, thường dùng các ứng viên `w` và `sizes`.

### Lỗi 6: Các nguồn ảnh không cùng nội dung hoặc tỷ lệ

```html
<!-- Sai về kỳ vọng nếu file 480w là ảnh cắt khác hoàn toàn -->
<img
  src="/images/banner-ngang.jpg"
  srcset="/images/anh-chan-dung-480.jpg 480w,
          /images/banner-ngang-1200.jpg 1200w"
  sizes="100vw"
  alt="Minh họa khóa học">
```

**Sửa:** Nếu cần art direction, dùng `picture` với `source media`; nếu chỉ cần các độ phân giải, cung cấp những bản của cùng hình với tỷ lệ phù hợp.

### Lỗi 7: Quên `alt`, `width` và `height`

```html
<!-- Thiếu ngữ nghĩa thay thế và thông tin khung hình -->
<img
  src="/images/anh-768.jpg"
  srcset="/images/anh-480.jpg 480w,
          /images/anh-768.jpg 768w"
  sizes="100vw">
```

**Sửa:** Thêm `alt` phù hợp với chức năng hình ảnh, `width`/`height` phản ánh tỷ lệ nguồn, đồng thời kiểm tra CSS cho ảnh co giãn.

### Lỗi 8: Tưởng trình duyệt phải tải tất cả ứng viên

`srcset` không phải danh sách tài nguyên bắt buộc tải. Nó là **tập ứng viên để chọn**; trong điều kiện bình thường, trình duyệt không tải tất cả chỉ vì chúng xuất hiện trong HTML.

Tuy nhiên, lỗi CSS/markup, preloader, thay đổi URL hoặc các yêu cầu tải khác trong trang có thể khiến Network xuất hiện nhiều request. Hãy kiểm tra bối cảnh trước khi kết luận.

### Lỗi 9: Dùng ảnh lớn cho mọi ứng viên và chỉ đổi descriptor

```html
<!-- Sai nếu cả hai URL đều phục vụ thực tế cùng một ảnh 2400px -->
<img
  src="/images/anh-2400.jpg"
  srcset="/images/anh-2400.jpg 480w,
          /images/anh-2400.jpg 1200w"
  sizes="100vw"
  alt="Minh họa">
```

Đổi descriptor không thay đổi byte của ảnh. Cần xuất **các tệp có kích thước thật** tương ứng rồi kiểm tra dung lượng.

## 16. Bài thực hành: ảnh minh họa trong bài học HTML

**Bối cảnh.** Một trang bài học có ảnh minh họa, bố cục được quy định:

- Trên viewport không quá **720 CSS px**, vùng chứa rộng bằng viewport trừ **32px** tổng lề ngang.
- Trên viewport lớn hơn **720 CSS px**, vùng chứa có độ rộng cố định tối đa **688 CSS px**.
- Ảnh chiếm **100% chiều rộng vùng chứa**, chiều cao tự động.
- Bốn tệp ảnh cùng nội dung, cùng tỷ lệ 3:2:

| Đường dẫn | Kích thước thật |
| --- | --- |
| `/images/bai-480.jpg` | 480 × 320 |
| `/images/bai-768.jpg` | 768 × 512 |
| `/images/bai-1200.jpg` | 1200 × 800 |
| `/images/bai-1536.jpg` | 1536 × 1024 |

Trang hiện có:

```html
<main class="noi-dung">
  <h1>Học cách viết HTML đúng cấu trúc</h1>

  <img
    src="/images/bai-1200.jpg"
    width="1200"
    height="800"
    alt="Minh họa phần tử html gồm head và body">
</main>
```

**Yêu cầu:**

1. Thêm `srcset` gồm đúng bốn ứng viên `480w`, `768w`, `1200w`, `1536w`.
2. Viết `sizes` khớp bố cục có ngưỡng 720 CSS px và chiều rộng giới hạn 688px.
3. Giải thích vì sao `sizes="100vw"` không phù hợp trên desktop trong trường hợp này.
4. Ước lượng nhu cầu ảnh cho viewport 360 CSS px với DPR 2.
5. Ước lượng nhu cầu ảnh cho viewport 1200 CSS px với DPR 1.
6. Giữ `alt`, `width` và `height`; nêu cách kiểm tra ứng viên được trình duyệt chọn.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

```html
<style>
  body {
    margin: 0;
  }

  .noi-dung {
    width: min(calc(100% - 32px), 688px);
    margin-inline: auto;
  }

  .noi-dung img {
    display: block;
    width: 100%;
    height: auto;
  }
</style>

<main class="noi-dung">
  <h1>Học cách viết HTML đúng cấu trúc</h1>

  <img
    src="/images/bai-768.jpg"
    srcset="
      /images/bai-480.jpg 480w,
      /images/bai-768.jpg 768w,
      /images/bai-1200.jpg 1200w,
      /images/bai-1536.jpg 1536w"
    sizes="(max-width: 720px) calc(100vw - 32px), 688px"
    width="1200"
    height="800"
    alt="Minh họa phần tử html gồm head và body">
</main>
```

**Giải thích:**

- Mỗi descriptor khớp chiều rộng nội tại của tệp tương ứng.
- Với viewport 360px, `sizes` lấy `360 - 32 = 328` CSS px. DPR 2 → nhu cầu tham khảo khoảng `328 × 2 = 656` pixel; `768w` có thể là lựa chọn hợp lý.
- Với viewport 1200px, `sizes` dùng 688 CSS px. DPR 1 → nhu cầu tham khảo khoảng 688 pixel; `768w` có thể hợp lý.
- `sizes="100vw"` trên desktop 1200px sẽ nói rằng slot là 1200px, dù CSS chỉ hiển thị ảnh 688px, có thể gây tải ảnh lớn không cần thiết.
- `width="1200" height="800"` giữ tỷ lệ 3:2; CSS làm ảnh co giãn theo vùng chứa.
- Dùng `document.querySelector(".noi-dung img").currentSrc` để xem ứng viên được chọn và `getBoundingClientRect().width` để xem độ rộng hiển thị. Không khẳng định trình duyệt **bắt buộc** chọn đúng một ứng viên cố định.

Các đường dẫn ảnh trong bài là **tài nguyên minh họa**, phải có tệp thật ở đúng URL trong ứng dụng để ví dụ hoạt động.

</details>

## 17. Danh sách kiểm tra triển khai

Khi kiểm tra một ảnh responsive trong trang thật:

1. Các URL trong `src` và `srcset` có tồn tại, tải đúng định dạng và trả về hình ảnh phù hợp không?
2. Các width descriptor có khớp **kích thước pixel thật** của từng tệp không?
3. Các ứng viên có cùng nội dung và tỷ lệ khung hình khi mục tiêu là thay độ phân giải không?
4. `sizes` có mô tả đúng slot được CSS tạo ra ở các breakpoint quan trọng không?
5. Có giá trị dự phòng rõ ràng ở cuối `sizes` không?
6. Có vô tình viết `100%` trong `sizes` hoặc trộn `w` với `x` không?
7. Trên viewport nhỏ, ảnh có bị tràn hay bị thu quá mạnh không?
8. Các ứng viên có dung lượng thật sự phù hợp, thay vì chỉ khác tên tệp hoặc descriptor không?
9. `width` và `height` có giúp trình duyệt dự trữ đúng tỷ lệ ảnh không?
10. `alt` có mô tả thông tin hữu ích hoặc để rỗng đúng trường hợp trang trí không?
11. Ảnh quan trọng đầu trang có được tải kịp thời; ảnh dưới màn hình có thể hưởng lợi từ lazy loading không?
12. Nếu một URL ảnh lỗi, nội dung trang có còn hiểu được và văn bản thay thế có hữu ích không?
13. Khi quan sát Network và `currentSrc`, tệp được chọn có hợp lý ở những viewport/DPR đã kiểm tra không?
14. Khi tắt CSS hoặc JavaScript, ảnh và nội dung liên quan có còn giữ ngữ nghĩa và thứ tự đọc hợp lý không?

## 18. Ghi nhớ

- **`w` descriptor** mô tả **chiều rộng nội tại bằng pixel của mỗi tệp ứng viên**, không phải chiều rộng phần tử hiển thị bằng CSS.
- **`sizes`** mô tả **chiều rộng slot dự kiến** theo điều kiện viewport và layout; nó không tự thiết lập CSS.
- Với ảnh responsive, cần thiết kế `srcset` **cùng** `sizes`, đồng thời làm cho mô tả khớp CSS thực tế.
- **Viewport, CSS px và DPR** là ba yếu tố khác nhau; có thể ước lượng độ phân giải cần thiết bằng `slot × DPR`, nhưng trình duyệt không bắt buộc tuân theo một công thức chọn file cố định.
- Không viết `sizes="100%"`; không dùng `1200w` cho tệp không rộng 1200 pixel; không trộn `w` và `x` trong cùng `srcset`.
- Giữ `src`, `alt`, `width`, `height` và chiến lược tải phù hợp để ảnh dễ tiếp cận, ít dịch chuyển bố cục và vẫn hữu ích khi mạng chậm hoặc gặp lỗi.
- Dùng DevTools, `currentSrc` và Network để kiểm tra hành vi thực tế; hãy tối ưu cả **kích thước pixel lẫn dung lượng byte** của các tệp ảnh.

**Tài liệu tham khảo:** [HTML Living Standard – Images](https://html.spec.whatwg.org/multipage/images.html), [MDN – Responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images), [MDN – `img` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img), [web.dev – Responsive images](https://web.dev/learn/images/responsive-images).
