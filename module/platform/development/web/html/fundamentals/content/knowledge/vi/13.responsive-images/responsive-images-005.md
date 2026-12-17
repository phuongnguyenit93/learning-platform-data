# Type hint để cung cấp nhiều định dạng có ảnh dự phòng

Trong chương **Ảnh thích ứng** của học phần **WEB_HTML**, chúng ta học cách để trình duyệt chọn một tệp ảnh phù hợp từ nhiều định dạng, đồng thời giữ phương án tương thích khi trình duyệt không hỗ trợ định dạng được ưu tiên. Công cụ chính là **`<picture>`**, các phần tử **`<source type="...">`** và một phần tử **`<img>` dự phòng**.

Ở đây, *type hint* là gợi ý về **kiểu nội dung (MIME type)** của tệp ảnh, ví dụ `image/avif` hoặc `image/webp`. Trình duyệt có thể dùng gợi ý đó để **bỏ qua định dạng mà nó biết mình không hỗ trợ**, thay vì phải tải thử tất cả các tệp. Tuy nhiên, ảnh dự phòng cho định dạng không được hỗ trợ **khác** với cơ chế thay thế khi tệp đã chọn bị lỗi mạng.

Mục tiêu của **WEB_HTML** là tạo tài liệu có ngữ nghĩa, dễ tiếp cận, trong đó nội dung vẫn có ý nghĩa khi CSS, JavaScript hoặc ảnh tải chậm, bị chặn hay gặp lỗi. Vì thế, bên cạnh cách chọn ảnh, bài học luôn chú ý đến `alt`, cấu trúc HTML và chiến lược kiểm thử.

Sau bài học, bạn có thể:

- Dùng `<picture>`, `<source srcset type>` và `<img src alt>` đúng vai trò.
- Giải thích trình duyệt chọn nguồn ảnh đầu tiên phù hợp theo `media` và `type`, rồi dùng `img` khi không có `source` phù hợp.
- Phân biệt **dự phòng do không hỗ trợ định dạng** với **lỗi tải tệp thực tế**.
- Kết hợp nhiều định dạng với `srcset`, `sizes` và ảnh có kích thước thích ứng.
- Giữ văn bản thay thế và thông tin quan trọng truy cập được khi ảnh không xuất hiện.
- Kiểm tra định dạng ảnh được chọn, MIME của phản hồi và các lỗi triển khai phổ biến.

## 1. Vì sao cần nhiều định dạng ảnh?

Một ảnh được phân phối qua web có thể có nhiều phiên bản: AVIF, WebP, JPEG hoặc PNG. Những phiên bản này có thể mô tả **cùng một nội dung thị giác**, nhưng khác nhau về khả năng nén, tính năng và mức hỗ trợ ở từng trình duyệt, thiết bị hoặc môi trường sử dụng.

Ví dụ, một dự án có ba tệp cùng thể hiện sơ đồ cấu trúc trang:

```text
/images/cau-truc.avif
/images/cau-truc.webp
/images/cau-truc.jpg
```

Giả sử cả ba đều có cùng nội dung và kích thước 960 × 600 pixel:

- Ảnh **AVIF** được đặt làm lựa chọn ưu tiên nếu trình duyệt hỗ trợ.
- Ảnh **WebP** được dùng nếu trình duyệt không nhận AVIF nhưng nhận WebP.
- Ảnh **JPEG** là lựa chọn cơ sở cho những môi trường không nhận hai định dạng phía trước.

Đây chỉ là một **chiến lược ví dụ**; không có quy tắc rằng AVIF luôn nhỏ nhất hoặc luôn tốt nhất cho mọi loại ảnh. Cần kiểm tra chất lượng, kích thước thực tế, độ trong suốt và yêu cầu sản phẩm trước khi chọn bộ định dạng.

| Định dạng | MIME type thông dụng | Điểm cần cân nhắc |
| --- | --- | --- |
| AVIF | `image/avif` | Có thể nén hiệu quả; cần xác minh khả năng hỗ trợ những tính năng mã hóa cụ thể được dùng. |
| WebP | `image/webp` | Hỗ trợ nhiều tình huống ảnh web; có thể làm phương án thay thế cho AVIF. |
| JPEG | `image/jpeg` | Phổ biến cho ảnh chụp không cần kênh trong suốt; không hỗ trợ độ trong suốt như PNG. |
| PNG | `image/png` | Có thể lưu ảnh trong suốt, thích hợp với một số đồ họa hoặc hình cần chi tiết sắc nét. |
| SVG | `image/svg+xml` | Đồ họa vector, thích hợp cho một số biểu tượng/sơ đồ; có đặc điểm và ràng buộc an toàn riêng. |

Các giá trị MIME phải phản ánh **định dạng thật của tệp**. Đổi phần mở rộng từ `.jpg` sang `.avif` không biến dữ liệu JPEG thành AVIF.

## 2. Mẫu cơ bản: `picture`, `source type` và `img` dự phòng

Ví dụ tối thiểu:

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/cau-truc.avif">
  <source
    type="image/webp"
    srcset="/images/cau-truc.webp">
  <img
    src="/images/cau-truc.jpg"
    width="960"
    height="600"
    alt="Sơ đồ trang gồm header ở trên, main ở giữa và footer ở dưới">
</picture>
```

Đọc từ trên xuống:

1. **`<picture>`** là phần tử chứa các lựa chọn nguồn ảnh.
2. **`<source type="image/avif" srcset="...">`** đề xuất ảnh AVIF, kèm gợi ý về định dạng.
3. **`<source type="image/webp" srcset="...">`** đề xuất ảnh WebP nếu lựa chọn trước không phù hợp.
4. **`<img src="...">`** vừa là **phần tử ảnh thực sự để trình duyệt trình bày**, vừa cung cấp tài nguyên JPEG khi không có `source` phù hợp.
5. **`alt`** nêu nội dung ảnh cho người không nhìn thấy ảnh hoặc khi hình không hiển thị.
6. **`width` và `height`** cung cấp kích thước nội tại để trình duyệt dự trù không gian theo tỷ lệ ảnh.

`<source>` bên trong `<picture>` **không trực tiếp vẽ ra một ảnh độc lập**. Trình duyệt tìm nguồn phù hợp rồi sử dụng phần tử `img` để hiển thị kết quả. Vì vậy, thuộc tính `alt` đặt trên **`<img>`**, không đặt trên các `<source>`.

### Cách chọn nguồn theo `type`

Với đoạn mã trên, xét những tình huống giả định:

| Trình duyệt giả định | Lựa chọn mong đợi |
| --- | --- |
| Hỗ trợ AVIF và WebP | Chọn nguồn AVIF đầu tiên. |
| Không hỗ trợ AVIF, có hỗ trợ WebP | Bỏ qua AVIF, chọn WebP. |
| Không hỗ trợ cả AVIF lẫn WebP | Dùng ảnh JPEG từ `img`. |
| Không hỗ trợ phần tử `picture` nhưng vẫn xử lý `img` | Phần tử `img` cung cấp ảnh cơ sở và văn bản `alt`. |

**Thứ tự nguồn quan trọng.** Trình duyệt không tự thử tải tất cả định dạng rồi so sánh dung lượng để chọn ảnh nhỏ nhất. Với điều kiện tương ứng, nó xét các `source` theo thứ tự và chọn **nguồn đầu tiên có điều kiện phù hợp và định dạng được hỗ trợ**, sau đó lựa chọn tài nguyên cụ thể trong `srcset` của nguồn đó.

## 3. Type hint hoạt động như thế nào?

Trong ngữ cảnh `picture`, thuộc tính `type` của `source` khai báo **MIME type dự kiến** của những tài nguyên trong `srcset`:

```html
<source type="image/avif" srcset="/images/banner.avif">
```

Trình duyệt có thể nhận ra mình **không hỗ trợ `image/avif`** ngay khi đọc HTML, bỏ qua `source` này và xét nguồn sau, thay vì yêu cầu `banner.avif` rồi mới phát hiện không giải mã được.

Cần phân biệt ba lớp:

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| Type hint trong HTML | `type="image/avif"` trên `source` | Cho trình duyệt biết định dạng dự kiến để chọn nguồn. |
| Đường dẫn tài nguyên | `srcset="/images/banner.avif"` | Chỉ nơi trình duyệt có thể lấy tệp ảnh. |
| Phản hồi HTTP | `Content-Type: image/avif` | Máy chủ khai báo kiểu nội dung của phản hồi đã gửi. |

Ba lớp cần **nhất quán**. Một type hint không chuyển đổi dữ liệu ảnh, không sửa cấu hình máy chủ và không đảm bảo tài nguyên đích có thể giải mã thành công. Khi triển khai, hãy xuất ra tệp đúng định dạng và cấu hình máy chủ/CDN phục vụ chúng với loại nội dung phù hợp.

### `type` là gợi ý hỗ trợ, không phải bộ chuyển đổi định dạng

Ví dụ sau sai về mặt dữ liệu:

```html
<!-- Sai: tệp thật vẫn là JPEG, dù type khai báo AVIF -->
<source type="image/avif" srcset="/images/banner.jpg">
```

Trình duyệt có thể chọn nguồn vì nó hỗ trợ AVIF nhưng sau đó không xử lý tài nguyên như mong đợi, tùy dữ liệu và cơ chế kiểm tra kiểu thực tế. Cách đúng là có **tệp AVIF thật** và đường dẫn tới tệp đó:

```html
<source type="image/avif" srcset="/images/banner.avif">
```

Khi dùng nhiều ứng viên kích thước trong cùng một `source`, chúng nên là **cùng loại định dạng mà `type` đã khai báo**. Nếu muốn trộn AVIF và WebP, hãy tách thành hai `source`, thay vì gắn một `type` cho danh sách trộn định dạng.

### Không bắt buộc mọi `source` đều có `type`

Nếu chỉ thay đổi tệp ảnh theo kích thước màn hình và mọi tệp đều cùng định dạng đã biết, `media` có thể là điều kiện chọn nguồn chính. Tuy nhiên, khi mục tiêu là **dự phòng giữa nhiều định dạng**, việc khai báo `type` đúng trên từng `source` cho phép trình duyệt phân biệt những định dạng nó hỗ trợ.

```html
<picture>
  <source
    media="(max-width: 40rem)"
    srcset="/images/banner-nho.jpg">
  <img
    src="/images/banner-lon.jpg"
    alt="Người học đang xem hướng dẫn HTML"
    width="960"
    height="540">
</picture>
```

Đoạn này chọn **cách trình bày ảnh theo điều kiện màn hình**, không phải một chuỗi dự phòng nhiều định dạng. Không nên nhầm hai mục đích.

## 4. Dự phòng do không hỗ trợ định dạng khác với lỗi tải ảnh

Cụm từ “ảnh dự phòng” có thể khiến người học hiểu sai rằng trình duyệt sẽ tự tải lần lượt AVIF → WebP → JPEG cho **mọi loại lỗi**. Trên thực tế, `picture` chủ yếu giúp chọn nguồn trước khi tải, dựa trên những điều kiện như `media` và `type`.

Hãy xét:

```html
<picture>
  <source type="image/avif" srcset="/images/khong-ton-tai.avif">
  <source type="image/webp" srcset="/images/co-that.webp">
  <img src="/images/co-that.jpg"
       alt="Ba bước xử lý trang: phân tích HTML, tạo DOM và vẽ kết quả">
</picture>
```

Nếu trình duyệt **hỗ trợ AVIF**, nó có thể chọn nguồn đầu tiên. Khi `khong-ton-tai.avif` trả về 404, **không có bảo đảm trình duyệt tự chuyển sang nguồn WebP hoặc JPEG tiếp theo**. Tình trạng thường gặp là ảnh báo lỗi; văn bản `alt` phải vẫn diễn đạt được thông tin quan trọng.

Phân biệt hai tình huống:

| Tình huống | Điều mong đợi |
| --- | --- |
| Trình duyệt biết không hỗ trợ `type="image/avif"` | Bỏ qua `source` AVIF và kiểm tra lựa chọn tiếp theo. |
| Trình duyệt hỗ trợ AVIF nhưng URL được chọn bị 404, lỗi mạng hoặc dữ liệu hỏng | **Không giả định** sẽ tự thử `source` tiếp theo; ảnh có thể lỗi. |

Vì vậy có **hai lớp dự phòng** cần thiết kế độc lập:

1. **Tương thích định dạng:** `picture/source type` và `img src` giúp trình duyệt chọn lựa theo khả năng hỗ trợ.
2. **Tính hữu dụng khi tài nguyên lỗi:** `alt`, chú thích, đoạn văn hoặc dữ liệu HTML có ngữ nghĩa bảo đảm người dùng còn nhận được nội dung chính.

Nếu ứng dụng bắt buộc thay tệp lỗi bằng một ảnh khác, nó có thể xử lý sự kiện lỗi trên `img` hoặc thông qua quy trình phân phối tài nguyên. Nhưng đó là **cơ chế bổ sung do ứng dụng thiết kế**, không phải điều kiện để các chức năng liên kết và nội dung của trang hoạt động. Đừng phụ thuộc hoàn toàn vào JavaScript để người dùng hiểu ảnh đang thể hiện gì.

## 5. Kết hợp nhiều định dạng với `srcset` và `sizes`

Chọn **định dạng** chỉ là một phần của ảnh thích ứng. Trên thiết bị nhỏ, không nên buộc trình duyệt tải tệp lớn hơn rất nhiều so với kích thước hiển thị. Với `srcset` dùng bộ mô tả chiều rộng (`w`) và thuộc tính `sizes`, trình duyệt có thể chọn **kích thước ứng viên phù hợp** trong định dạng đã chọn.

Giả sử có bộ ảnh cùng nội dung, cùng tỷ lệ 3:2:

```text
anh-480.avif   anh-960.avif
anh-480.webp   anh-960.webp
anh-480.jpg    anh-960.jpg
```

Ví dụ:

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/anh-480.avif 480w,
            /images/anh-960.avif 960w"
    sizes="(max-width: 48rem) 100vw, 46rem">

  <source
    type="image/webp"
    srcset="/images/anh-480.webp 480w,
            /images/anh-960.webp 960w"
    sizes="(max-width: 48rem) 100vw, 46rem">

  <img
    src="/images/anh-960.jpg"
    srcset="/images/anh-480.jpg 480w,
            /images/anh-960.jpg 960w"
    sizes="(max-width: 48rem) 100vw, 46rem"
    width="960"
    height="640"
    alt="Người học xem tài liệu HTML trên màn hình máy tính">
</picture>
```

Quy trình chọn nguồn gồm **hai bước liên quan nhưng khác nhau**:

1. Từ trên xuống, xét `source` phù hợp về `type` và `media` (nếu có). Nếu không có nguồn phù hợp, dùng `img`.
2. Trong **danh sách `srcset` của nguồn được chọn**, dựa trên `sizes`, mật độ điểm ảnh và những yếu tố khác, trình duyệt quyết định ứng viên nào thích hợp. Đây là quyết định của trình duyệt, không phải công thức đảm bảo tải đúng một tệp ở mọi thiết bị.

### `480w` và `960w` là gì?

Ký hiệu `w` chỉ **chiều rộng nội tại của tệp ảnh ứng viên**, không phải chiều rộng mà CSS nhất định sẽ vẽ. Trong ví dụ:

- `anh-480.avif 480w`: tệp này thực sự rộng 480 pixel.
- `anh-960.avif 960w`: tệp này thực sự rộng 960 pixel.

Không gán `960w` cho một tệp chỉ rộng 480 pixel: trình duyệt sẽ tính toán kích thước sai. Trong một danh sách `srcset`, không trộn bộ mô tả `w` và bộ mô tả mật độ `1x`/`2x`. Khi dùng `w`, `sizes` thường cần thiết để xác định kích thước bố cục dự kiến.

### `sizes` không thay thế CSS

```html
sizes="(max-width: 48rem) 100vw, 46rem"
```

Nghĩa là trình duyệt được thông báo rằng khi viewport tối đa 48rem, ảnh dự kiến chiếm khoảng 100% chiều rộng viewport; ở trường hợp khác, ảnh dự kiến khoảng 46rem. Đây là **gợi ý về kích thước hiển thị để chọn tài nguyên**, không phải lệnh trực tiếp đặt chiều rộng của ảnh.

Giao diện thật có thể dùng CSS:

```css
.khung-anh {
  max-width: 46rem;
}

.khung-anh img {
  display: block;
  width: 100%;
  height: auto;
}
```

Nếu vùng chứa có padding, lề hoặc chia cột, hãy điều chỉnh `sizes` theo **chiều rộng hiển thị thực tế**. Khai báo `sizes` lớn hơn kích thước thực có thể làm trình duyệt chọn tệp quá nặng; khai báo quá nhỏ có thể gây mờ trên màn hình mật độ điểm ảnh cao.

### Trường hợp chỉ cần `1x` và `2x`

Khi kích thước hiển thị gần như cố định, có thể viết các ứng viên theo mật độ:

```html
<picture>
  <source type="image/webp"
          srcset="/images/bieu-tuong.webp 1x,
                  /images/bieu-tuong-2x.webp 2x">
  <img src="/images/bieu-tuong.png"
       srcset="/images/bieu-tuong.png 1x,
               /images/bieu-tuong-2x.png 2x"
       width="96"
       height="96"
       alt="Biểu trưng của bộ tài liệu WEB_HTML">
</picture>
```

Ở đây các ảnh ứng viên khác nhau về độ phân giải nhưng **cùng nội dung thị giác**. Không nhất thiết dùng `sizes` khi chỉ dùng mô tả mật độ `x`. Hãy chọn bộ mô tả `w` hoặc `x` phù hợp, không gộp hai kiểu trong cùng danh sách nguồn.

## 6. Kết hợp điều kiện `media` và định dạng `type`

`type` trả lời câu hỏi “**Trình duyệt có hỗ trợ định dạng này không?**”; `media` trả lời câu hỏi “**Điều kiện hiển thị này có phù hợp không?**”. Có thể kết hợp cả hai để tạo ảnh thích ứng thay đổi **bố cục/cách cắt ảnh** (*art direction*), nhưng cần cẩn thận thứ tự nguồn.

Ví dụ có hai cách cắt ảnh:

- Trên màn hình hẹp: cắt gần nhân vật chính.
- Trên màn hình rộng: dùng khung hình rộng bao gồm nhân vật và bối cảnh.

Mỗi cách cắt có AVIF và WebP, còn JPEG là ảnh dự phòng:

```html
<picture>
  <source
    media="(max-width: 40rem)"
    type="image/avif"
    srcset="/images/chan-dung-hep.avif">

  <source
    media="(max-width: 40rem)"
    type="image/webp"
    srcset="/images/chan-dung-hep.webp">

  <source
    type="image/avif"
    srcset="/images/chan-dung-rong.avif">

  <source
    type="image/webp"
    srcset="/images/chan-dung-rong.webp">

  <img
    src="/images/chan-dung-rong.jpg"
    width="960"
    height="600"
    alt="Người hướng dẫn đang trình bày bài học HTML">
</picture>
```

Phân tích cách chọn:

| Viewport | AVIF được hỗ trợ? | WebP được hỗ trợ? | Nguồn theo thứ tự trên |
| --- | --- | --- | --- |
| Hẹp (khớp `max-width: 40rem`) | Có | Bất kỳ | `chan-dung-hep.avif` |
| Hẹp | Không | Có | `chan-dung-hep.webp` |
| Rộng | Có | Bất kỳ | `chan-dung-rong.avif` |
| Rộng | Không | Có | `chan-dung-rong.webp` |
| Bất kỳ | Không | Không | `chan-dung-rong.jpg` từ `img` |

Chú ý: ví dụ đơn giản này chỉ có **JPEG khung rộng làm dự phòng**. Nếu yêu cầu người dùng màn hình hẹp vẫn phải thấy bản cắt hẹp khi không hỗ trợ AVIF/WebP, hãy bổ sung một `source media="(max-width: 40rem)"` với `srcset` là tệp JPEG khung hẹp, **đặt trước** các nguồn dành cho màn hình rộng.

```html
<!-- Có thể chèn sau nguồn WebP hẹp và trước nguồn AVIF rộng -->
<source media="(max-width: 40rem)"
        type="image/jpeg"
        srcset="/images/chan-dung-hep.jpg">
```

Khi thiết kế art direction, không chỉ kiểm tra định dạng mà phải thử **tất cả nhóm điều kiện media liên quan**. Một thay đổi vị trí `source` có thể khiến ảnh rộng được chọn trước ảnh hẹp, hoặc khiến nguồn dự phòng không bao giờ có cơ hội được xét tới.

### Tỷ lệ ảnh và không gian dự trù

Khi các ảnh chỉ khác định dạng hoặc độ phân giải nhưng cùng khung hình, `width`/`height` trên `img` giúp trình duyệt giữ tỷ lệ ngay từ đầu, giảm hiện tượng nội dung bị đẩy xuống khi ảnh xuất hiện.

Khi art direction thay **tỷ lệ khung hình** giữa các phiên bản, một bộ `width`/`height` cố định trên `img` có thể không khớp cho mọi lựa chọn. Với môi trường hỗ trợ, có thể khai báo kích thước tương ứng trên các `source` hoặc điều chỉnh bố cục CSS dựa trên thiết kế. Dù chọn cách nào, hãy kiểm tra **layout shift**, việc cắt nội dung và tính dễ đọc trên các màn hình thực tế.

## 7. `source` cho `picture` khác `source` cho âm thanh/video

Cùng tên phần tử `source`, nhưng cách trỏ tài nguyên khác nhau theo phần tử chứa:

```html
<!-- Đúng cho picture: dùng srcset -->
<picture>
  <source type="image/webp" srcset="/images/vi-du.webp">
  <img src="/images/vi-du.jpg"
       alt="Trang mẫu có một tiêu đề và hai đoạn văn">
</picture>
```

```html
<!-- Đúng cho video: dùng src -->
<video controls>
  <source src="/video/huong-dan.webm" type="video/webm">
  <source src="/video/huong-dan.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phát video.
</video>
```

Đừng sao chép máy móc `<source src="...">` của `video` vào `picture`: trong `picture`, danh sách nguồn ảnh cần được khai báo bằng **`srcset`**.

Tương tự, đoạn sau không mô tả đúng định dạng ứng viên ảnh theo mô hình `picture`:

```html
<!-- Không dùng type trên img để thay thế source type -->
<img src="/images/vi-du.avif"
     type="image/avif"
     alt="Sơ đồ tài liệu HTML">
```

Muốn cung cấp AVIF với JPEG dự phòng theo khả năng hỗ trợ, dùng `picture` với `source type="image/avif"` và `img src="...jpg"`. Phần tử `img` không sử dụng thuộc tính `type` như cơ chế lựa chọn giữa các tệp trong `picture`.

### Không nhầm với thương lượng định dạng ở máy chủ

Một hệ thống khác có thể chọn định dạng từ cùng một URL thông qua các request header như `Accept`, hoặc CDN có thể tự chuyển đổi ảnh. Đó là chiến lược **thương lượng nội dung ở phía máy chủ**.

`<picture>` lại mô tả các ứng viên ngay trong HTML. Hai phương pháp có thể phối hợp, nhưng không nên để thông tin `type`, phần mở rộng và phản hồi HTTP mâu thuẫn. Nếu dùng CDN có biến đổi định dạng tự động, cần kiểm tra `Content-Type`, chính sách cache và hành vi ở các trình duyệt mục tiêu.

## 8. Hiệu năng tải ảnh và khả năng sử dụng khi mạng chậm

Nhiều định dạng không tự động bảo đảm trang nhanh. Chất lượng tệp xuất ra, kích thước đúng, cache, vị trí ảnh trên trang và thứ tự tải tài nguyên đều quan trọng.

### Các thực hành hữu ích

1. **Xuất đúng nội dung:** các bản AVIF/WebP/JPEG trong cùng nhóm định dạng nên truyền đạt cùng thông tin. Không bỏ chi tiết quan trọng ở bản nén nhỏ.
2. **Đặt lựa chọn ưu tiên trước:** nếu AVIF mang lại hiệu quả tốt trong trường hợp thực tế, đặt nguồn AVIF trên WebP. Hãy đo kích thước tệp và chất lượng thay vì mặc định mọi ảnh đều như nhau.
3. **Cung cấp bản cơ sở:** đặt `img src` đến tệp rộng khả năng tương thích và thật sự tồn tại.
4. **Dự trù không gian:** dùng `width`/`height` hợp lý và CSS responsive để tránh thay đổi bố cục đột ngột.
5. **Không lazy-load ảnh quan trọng ngay đầu trang theo thói quen:** `loading="lazy"` thích hợp hơn với ảnh xa vùng nhìn ban đầu, khi trì hoãn tải có lợi.
6. **Tránh tải trước quá nhiều ứng viên:** preload sai loại ảnh hoặc sai điều kiện có thể khiến thiết bị tải nguồn thừa.
7. **Đặt văn bản cốt lõi trong HTML:** người dùng đọc được tiêu đề, mô tả, hướng dẫn và liên kết dù hình vẫn đang tải.

Ví dụ đặt `loading="lazy"` trên chính `img` nằm trong `picture`:

```html
<picture>
  <source type="image/avif" srcset="/images/anh-phu.avif">
  <source type="image/webp" srcset="/images/anh-phu.webp">
  <img
    src="/images/anh-phu.jpg"
    width="800"
    height="500"
    loading="lazy"
    alt="Ảnh chụp màn hình minh họa giao diện bài tập">
</picture>
```

Không đặt `loading` trên `source` với kỳ vọng mỗi nguồn có chiến lược tải riêng. Trình duyệt sử dụng phần tử `img` làm điểm hiển thị và xử lý các thuộc tính tải ảnh như `loading` ở đó.

### Ví dụ khi ảnh không tải

```html
<article>
  <h2>Sơ đồ xử lý tài liệu</h2>
  <p>
    Trình duyệt phân tích HTML để tạo DOM, kết hợp với CSS
    rồi tính toán và vẽ giao diện.
  </p>

  <figure>
    <picture>
      <source type="image/avif" srcset="/images/xu-ly.avif">
      <source type="image/webp" srcset="/images/xu-ly.webp">
      <img
        src="/images/xu-ly.jpg"
        width="900"
        height="360"
        alt="Luồng ba bước: phân tích HTML, tạo DOM, vẽ giao diện">
    </picture>
    <figcaption>Hình 1. Luồng xử lý trang ở mức khái quát.</figcaption>
  </figure>
</article>
```

Nếu ảnh không xuất hiện, đoạn văn trước ảnh vẫn mô tả điều quan trọng. `alt` cung cấp phương án thay thế ngắn cho hình ảnh, còn `figcaption` cho biết vai trò của hình trong tài liệu. Người đọc không bị buộc phải đợi mạng để hiểu toàn bộ ý chính.

## 9. `alt` thuộc về `img`, không thuộc từng định dạng

Việc cung cấp nhiều định dạng không thay đổi yêu cầu về **văn bản thay thế**. `<picture>` không có một `alt` riêng để áp dụng cho mọi nguồn, và các `source` cũng không nhận `alt` thay cho `img`.

Ví dụ đúng với ảnh thông tin:

```html
<picture>
  <source srcset="/images/bieu-do.avif" type="image/avif">
  <source srcset="/images/bieu-do.webp" type="image/webp">
  <img
    src="/images/bieu-do.png"
    alt="Biểu đồ cho thấy số bài hoàn thành tăng từ 8 lên 16 qua hai tuần"
    width="720"
    height="420">
</picture>
```

Nếu biểu đồ có nhiều dữ liệu quan trọng, cần đưa bảng số liệu hoặc mô tả chi tiết bằng HTML, thay vì nhồi tất cả con số vào một `alt` rất dài.

Với ảnh trang trí:

```html
<picture>
  <source srcset="/images/hoa-tiet.avif" type="image/avif">
  <source srcset="/images/hoa-tiet.webp" type="image/webp">
  <img src="/images/hoa-tiet.png" alt="" width="800" height="120">
</picture>
```

`alt=""` là giá trị rỗng **có chủ đích**, thường giúp công nghệ hỗ trợ bỏ qua ảnh trang trí. Không bỏ hẳn `alt`: khi thuộc tính vắng mặt, một số công nghệ có thể đọc tên tệp hoặc đường dẫn, gây nhiễu.

Với ảnh là **nội dung duy nhất của liên kết**, `alt` cần diễn đạt đích đến hoặc hành động:

```html
<a href="/">
  <picture>
    <source srcset="/images/logo.avif" type="image/avif">
    <source srcset="/images/logo.webp" type="image/webp">
    <img src="/images/logo.png"
         alt="Về trang chủ WEB_HTML"
         width="160"
         height="50">
  </picture>
</a>
```

Ở đây, `alt` đóng góp tên liên kết. Viết `alt="Logo màu xanh"` chỉ mô tả bề ngoài, không cho biết nơi liên kết đưa người dùng tới. Nếu liên kết đã có nhãn chữ đầy đủ ngay bên cạnh ảnh, có thể dùng `alt=""` cho logo để tránh đọc lặp.

**Art direction không được thay ý nghĩa cốt lõi mà `alt` mô tả.** Nếu bản ảnh hẹp và ảnh rộng truyền đạt hai thông tin khác nhau, một `alt` duy nhất trên `img` có thể không thay thế được cả hai. Hãy cân nhắc chỉnh lại ảnh, lời văn hoặc bố cục để thông điệp nhất quán.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ có `source`, quên `img` | Không có phần tử ảnh chính và ảnh cơ sở cho trường hợp không hỗ trợ. | Luôn có `img src alt` phù hợp bên trong `picture`. |
| Viết `<source src="anh.avif">` trong `picture` | Nhầm cú pháp nguồn ảnh với `video`/`audio`; nguồn không được lựa chọn như mong đợi. | Dùng `srcset` trên `source`. |
| Đặt `type="image/avif"` trên `img` để tạo fallback | Không phải cơ chế cung cấp nhiều nguồn theo định dạng. | Dùng `source type` trong `picture`. |
| Dùng `type="image/webp"` nhưng tệp thực là PNG | Gợi ý định dạng sai; trình duyệt có thể chọn hoặc xử lý không đúng kỳ vọng. | Xuất tệp đúng định dạng, thống nhất MIME và phần mở rộng. |
| Đặt nguồn JPEG đầu tiên không điều kiện, rồi mới AVIF | Nguồn đầu có thể luôn phù hợp, khiến AVIF không được chọn. | Đặt các định dạng ưu tiên trước và dùng `img` làm cơ sở. |
| Cho rằng 404 ở nguồn AVIF sẽ tự thử WebP | Dễ gây ảnh lỗi dù có tệp WebP/JPEG trên máy chủ. | Kiểm tra mọi URL; coi `picture` là dự phòng khả năng hỗ trợ, không phải bảo đảm xử lý mọi lỗi mạng. |
| Các ứng viên `480w`/`960w` không khớp kích thước tệp thật | Trình duyệt chọn sai độ phân giải, có thể gây mờ hoặc tải quá lớn. | Dùng `w` bằng chiều rộng nội tại chính xác. |
| Dùng `sizes` nhưng không khớp vùng hiển thị thực tế | Tệp được chọn có thể nặng hoặc nhỏ hơn cần thiết. | Đo kích thước ảnh trong bố cục và điều chỉnh `sizes`. |
| Có `figcaption` nên bỏ `alt` | Chú thích không mặc nhiên thay thế nội dung của ảnh. | Viết `alt` phù hợp với thông tin/chức năng hoặc `alt=""` cho ảnh trang trí. |
| Trộn ảnh crop hẹp và rộng khác thông điệp nhưng dùng chung một `alt` sai | Người dùng không nhìn ảnh có thể nhận mô tả không đúng biến thể đang xem. | Giữ thông điệp tương đương hoặc cung cấp giải thích bằng HTML. |
| Tải nhiều định dạng bằng nhiều thẻ `img` rồi ẩn bớt bằng CSS | Có thể tạo tải thừa, lặp nội dung truy cập được và phức tạp hóa giao diện. | Dùng một `picture` với một `img` cho cùng một ảnh. |

## 11. Ví dụ HTML hoàn chỉnh: nhiều định dạng và ảnh cơ sở

Tài liệu sau có thể lưu thành `index.html`. Các đường dẫn `/images/...` là **ví dụ cấu trúc thư mục**, cần bổ sung tệp thật khi triển khai. Để bài tập có kết quả trực quan, hãy xuất đủ các định dạng từ **cùng một ảnh gốc** và kiểm tra rằng từng tệp chứa cùng thông tin.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ảnh thích ứng với định dạng dự phòng</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 50rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    .anh-noi-dung img {
      display: block;
      width: 100%;
      height: auto;
    }

    figcaption {
      margin-top: 0.5rem;
    }

    a:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Hình ảnh với nhiều định dạng</h1>
  </header>

  <main>
    <article>
      <h2>Sơ đồ cấu trúc tài liệu</h2>

      <p>
        Trang HTML có phần đầu, nội dung chính và chân trang.
        Ba vùng được sắp xếp theo thứ tự từ trên xuống.
      </p>

      <figure class="anh-noi-dung">
        <picture>
          <source
            type="image/avif"
            srcset="/images/cau-truc-480.avif 480w,
                    /images/cau-truc-960.avif 960w"
            sizes="(max-width: 48rem) 100vw, 48rem">

          <source
            type="image/webp"
            srcset="/images/cau-truc-480.webp 480w,
                    /images/cau-truc-960.webp 960w"
            sizes="(max-width: 48rem) 100vw, 48rem">

          <img
            src="/images/cau-truc-960.jpg"
            srcset="/images/cau-truc-480.jpg 480w,
                    /images/cau-truc-960.jpg 960w"
            sizes="(max-width: 48rem) 100vw, 48rem"
            width="960"
            height="600"
            alt="Sơ đồ: header ở đầu trang, main ở giữa, footer ở cuối">
        </picture>
        <figcaption>
          Hình 1. Ba vùng cơ bản của tài liệu HTML.
        </figcaption>
      </figure>

      <p>
        Đọc thêm về
        <a href="#ghi-chu">cách kiểm tra khi ảnh không tải</a>.
      </p>
    </article>

    <section id="ghi-chu" aria-labelledby="tieu-de-ghi-chu">
      <h2 id="tieu-de-ghi-chu">Khi ảnh không tải</h2>
      <p>
        Thông tin chính vẫn được giải thích bằng văn bản.
        Văn bản thay thế trên ảnh bổ sung mô tả ngắn về sơ đồ.
      </p>
    </section>
  </main>
</body>
</html>
```

Đọc theo thứ tự:

1. Trình duyệt xử lý HTML và xác định các ứng viên ảnh từ `picture`.
2. Nếu hỗ trợ AVIF, nguồn đầu tiên thường phù hợp; nếu không thì xét WebP, rồi lựa chọn JPEG của `img`.
3. Trong định dạng được chọn, ứng viên chiều rộng được quyết định theo `srcset`/`sizes`, mật độ màn hình và thuật toán của trình duyệt.
4. `img` giữ `alt` và kích thước nội tại; `figure` và `figcaption` cung cấp khung nội dung có ngữ nghĩa.
5. Nếu tệp CSS tùy chỉnh không tải, văn bản, cấu trúc tiêu đề, liên kết và `alt` vẫn nằm trong HTML; nếu JavaScript không chạy, việc chọn định dạng bằng `picture` vẫn là hành vi trình duyệt gốc.

## 12. Cách kiểm tra trong trình duyệt và trên máy chủ

Chỉ nhìn ảnh hiển thị thành công là chưa đủ để biết `source type` hoạt động đúng. Hãy kiểm tra **nguồn thực tế được chọn** và **phản hồi HTTP**.

### Quan sát bằng DevTools

1. Mở trang thử nghiệm trên một trình duyệt có hỗ trợ AVIF và WebP.
2. Trong **Network**, lọc yêu cầu hình ảnh; quan sát URL ảnh thực sự được tải.
3. Trong **Elements**, chọn phần tử `img` bên trong `picture`. Ở Console, đọc `currentSrc`:

```js
const img = document.querySelector("picture img");
console.log(img?.currentSrc);
console.log(img?.naturalWidth, img?.naturalHeight);
```

`currentSrc` cho biết URL nguồn hình ảnh **đang được chọn** cho phần tử `img`, có thể khác `img.src`. `naturalWidth`/`naturalHeight` thường phản ánh kích thước nội tại sau khi ảnh được giải mã; khi ảnh tải thất bại, các giá trị này có thể bằng `0`. Để phân tích chi tiết, đối chiếu URL với Network và trạng thái tải, không chỉ dựa vào một thuộc tính.

4. Kiểm tra **Status** của phản hồi: tài nguyên có trả `200` hoặc trạng thái hợp lệ từ cache không, hay báo `404`/`403`?
5. Kiểm tra **Response Headers**: `Content-Type` có khớp định dạng thực tế như `image/avif`, `image/webp` hoặc `image/jpeg` không?
6. Thay đổi độ rộng viewport và mật độ thiết bị trong chế độ mô phỏng. Quan sát URL ứng viên có đổi phù hợp theo `srcset`/`sizes` không. Trình duyệt có thể giữ tài nguyên đã tải từ cache hoặc chọn theo thuật toán tối ưu riêng, nên không nên suy ra quy tắc bất biến từ một lần đổi kích thước.

### Ma trận kiểm thử cần có

| Thử nghiệm | Điều cần xác nhận |
| --- | --- |
| Trình duyệt hỗ trợ AVIF | Nguồn AVIF đầu tiên được chọn khi điều kiện khác phù hợp. |
| Trình duyệt không hỗ trợ AVIF nhưng có WebP | Nguồn WebP được dùng. |
| Trình duyệt không hỗ trợ hai định dạng ưu tiên | `img src` hoặc `img srcset` cung cấp ảnh cơ sở. |
| Màn hình hẹp và rộng | Ứng viên độ rộng/khung hình có phù hợp bố cục và nội dung không? |
| Đường dẫn nguồn được chọn trả 404 | Trải nghiệm khi ảnh lỗi vẫn có thông tin văn bản; không giả định tự động thử nguồn sau. |
| CSS không tải | Cấu trúc tài liệu vẫn đọc được; `alt` và mô tả văn bản còn phù hợp. |
| JavaScript bị tắt | `picture`, liên kết và các phần tử HTML gốc vẫn hoạt động. |
| Người dùng phóng to trang hoặc dùng trình đọc màn hình | Nội dung ảnh hoặc chức năng của ảnh được truyền đạt tương đương. |

Khi không có sẵn trình duyệt cũ hoặc công cụ giả lập định dạng không được hỗ trợ, hãy kiểm thử trên các trình duyệt/thiết bị mục tiêu thật sự. Không thể chứng minh toàn bộ chuỗi dự phòng định dạng chỉ bằng cách tạm đổi tên tệp hay chặn URL AVIF: chặn URL tạo **lỗi tải**, không biến trình duyệt thành môi trường **không hỗ trợ AVIF**.

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1: Dự đoán nguồn được chọn

Cho HTML:

```html
<picture>
  <source type="image/avif" srcset="/images/hoa.avif">
  <source type="image/webp" srcset="/images/hoa.webp">
  <img src="/images/hoa.png"
       width="400"
       height="300"
       alt="Một bông hoa màu vàng trên nền trắng">
</picture>
```

Hãy nêu URL mong đợi trong ba môi trường:

1. Hỗ trợ AVIF và WebP.
2. Không hỗ trợ AVIF nhưng hỗ trợ WebP.
3. Không hỗ trợ AVIF và WebP.

Giả sử cả ba tệp đều tồn tại và điều kiện lựa chọn không có ràng buộc nào khác.

### Bài 2: Phát hiện lỗi với tệp đã chọn

Trình duyệt hỗ trợ AVIF. Trang có:

```html
<picture>
  <source type="image/avif" srcset="/images/loi-404.avif">
  <source type="image/webp" srcset="/images/co-that.webp">
  <img src="/images/co-that.jpg"
       alt="Sơ đồ gồm ba bước tạo DOM">
</picture>
```

Hãy giải thích vì sao không thể chắc chắn ảnh WebP sẽ được tải sau khi AVIF báo 404. Nêu **hai việc cần làm** để nội dung của sơ đồ vẫn tiếp cận được.

### Bài 3: Sửa cú pháp `source`

```html
<picture>
  <source src="/images/bieu-do.avif" type="image/avif">
  <img src="/images/bieu-do.jpg">
</picture>
```

Hãy sửa cú pháp `source`, bổ sung văn bản thay thế cho ảnh thể hiện số lượng bài hoàn thành tăng từ 10 lên 20 qua hai tuần và nêu lý do `type` không thay thế `srcset`.

### Bài 4: Kết hợp `media` và định dạng

Bạn có các tệp:

```text
anh-hep.avif
anh-hep.webp
anh-hep.jpg
anh-rong.avif
anh-rong.webp
anh-rong.jpg
```

Yêu cầu: màn hình tối đa `40rem` dùng ảnh hẹp; các màn hình khác dùng ảnh rộng. Trong mỗi trường hợp, ưu tiên AVIF, sau đó WebP, sau đó JPEG. Hãy đề xuất **thứ tự các `source`** và nội dung `img src` cuối cùng.

### Bài 5: Chọn kích thước ứng viên

Một ảnh hiển thị rộng khoảng `320 CSS px` trên điện thoại có mật độ điểm ảnh `2x`. Có các ảnh JPEG với chiều rộng nội tại 320px, 640px và 960px. Hãy giải thích vì sao tài nguyên rộng khoảng 640px có thể là lựa chọn phù hợp, và vì sao trình duyệt không nhất thiết luôn chọn chính xác tệp đó.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `/images/hoa.avif`; (2) `/images/hoa.webp`; (3) `/images/hoa.png`. Trình duyệt xét danh sách nguồn có type được hỗ trợ theo thứ tự.

**Bài 2:** Khi trình duyệt hỗ trợ AVIF, nó có thể chọn `loi-404.avif` trước khi tải và phát hiện lỗi. `picture` không bảo đảm sẽ thử lại các nguồn sau cho mọi lỗi mạng. Cần **khắc phục URL/tệp AVIF trên máy chủ** và **cung cấp `alt` cùng mô tả HTML** cho các dữ kiện quan trọng của sơ đồ.

**Bài 3:** Ví dụ:

```html
<picture>
  <source srcset="/images/bieu-do.avif" type="image/avif">
  <img src="/images/bieu-do.jpg"
       alt="Biểu đồ cho thấy số bài hoàn thành tăng từ 10 lên 20 qua hai tuần">
</picture>
```

Trong `picture`, `srcset` chỉ định tài nguyên ứng viên của `source`, còn `type` chỉ cung cấp gợi ý định dạng; cả hai phục vụ mục đích riêng. Với biểu đồ nhiều giá trị, nên thêm bảng HTML để có số liệu đầy đủ.

**Bài 4:** Đặt ba nguồn hẹp theo thứ tự AVIF → WebP → JPEG, tất cả đều có `media="(max-width: 40rem)"`; tiếp đó hai nguồn rộng AVIF → WebP; cuối cùng đặt `<img src="/images/anh-rong.jpg" alt="...">` làm ảnh cơ sở cho màn hình rộng không hỗ trợ các định dạng ưu tiên. Để kiểm tra ngữ nghĩa, văn bản `alt` phải mô tả được cả khung ảnh hẹp và rộng.

**Bài 5:** Với vùng hiển thị khoảng 320 CSS px và DPR 2, nhu cầu mật độ tương ứng có thể vào khoảng 640 pixel ảnh. Nhưng `sizes`, các ứng viên có sẵn, mức zoom, chính sách tối ưu của trình duyệt và yếu tố tải tài nguyên có thể ảnh hưởng lựa chọn; `srcset` không phải câu lệnh ép tải một tệp cố định.

</details>

## Ghi nhớ

- Đặt các `<source type="image/..."` **trước** `<img>` trong `<picture>`; `type` cho biết định dạng dự kiến, còn `srcset` chỉ định các nguồn ảnh.
- Trình duyệt xét các nguồn theo thứ tự và chọn nguồn phù hợp về điều kiện cũng như định dạng được hỗ trợ; `<img src>` là phương án cơ sở nếu không có `source` phù hợp.
- **Không hỗ trợ định dạng** và **tải tệp bị lỗi** là hai tình huống khác nhau. `picture` không bảo đảm tự thử tệp dự phòng cho lỗi 404, lỗi mạng hoặc tệp hỏng.
- `srcset` và `sizes` giúp chọn ứng viên kích thước thích hợp **bên trong** định dạng được chọn; `media` giúp chọn các phiên bản ảnh theo điều kiện hiển thị.
- Viết `alt` trên **`img`**, giữ văn bản quan trọng trong HTML và kiểm thử URL, MIME, tỷ lệ ảnh, khả năng truy cập lẫn cách trang hoạt động khi tài nguyên lỗi.

Khi thiết kế ảnh thích ứng trong **WEB_HTML**, hãy xem `type` như một **gợi ý tương thích định dạng**, không phải công cụ sửa mọi lỗi tải. Kết hợp `picture` đúng cú pháp, một tệp cơ sở đáng tin cậy và nội dung HTML có ngữ nghĩa sẽ giúp trang vừa hiệu quả trên các thiết bị khác nhau, vừa hữu ích khi điều kiện mạng không thuận lợi.
