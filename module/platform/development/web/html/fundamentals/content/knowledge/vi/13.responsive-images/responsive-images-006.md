# Vai trò của `<img>` bên trong `<picture>`

**Chương:** Ảnh thích ứng  
**Học phần:** WEB_HTML

Một trang học HTML có thể cần ảnh minh họa **khổ ngang** cho màn hình máy tính và ảnh **cắt tập trung vào chủ thể** cho điện thoại. Để phục vụ các kích thước màn hình, mật độ điểm ảnh và định dạng ảnh khác nhau, HTML cung cấp `<picture>` cùng các phần tử `<source>` và `<img>`.

Điểm dễ nhầm: **`<picture>` không tự hiển thị một tệp ảnh; các `<source>` cũng không phải nhiều ảnh độc lập. Chính `<img>` là phần tử ảnh được trình duyệt trình bày và đưa vào cây tiếp cận.** Các `<source>` giúp trình duyệt quyết định tài nguyên nào nên dùng để hiển thị qua `<img>` đó.

Bài này tập trung vào vai trò của `<img>` bên trong `<picture>`: làm phần tử hiển thị, giữ ảnh dự phòng, mang văn bản thay thế, góp phần ổn định bố cục và quyết định cách tải/giải mã. Đây là một phần của WEB_HTML: xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn có nội dung hữu ích khi mạng chậm hoặc gặp lỗi.

Sau bài học, bạn có thể:

- Viết cấu trúc `<picture>` hợp lệ với các `<source>` đứng trước một `<img>`.
- Phân biệt vai trò **chọn nguồn** của `<source>` với vai trò **hiển thị và thay thế nội dung** của `<img>`.
- Giải thích ảnh dự phòng trong `src` của `<img>` được dùng khi nào, và vì sao lỗi tải ảnh đã chọn không nhất thiết dẫn tới việc thử `src` khác.
- Đặt `alt`, `width`, `height`, `loading`, `decoding`, `srcset` và `sizes` tại vị trí có ý nghĩa.
- Phân biệt **chọn định dạng**, **thay đổi bố cục/cắt ảnh** (*art direction*) và **chọn độ phân giải**.
- Kiểm tra URL ảnh đang hiển thị qua `currentSrc`, DOM và DevTools; thiết kế trang vẫn hiểu được khi ảnh tải chậm hoặc thất bại.

## 1. Nhìn nhanh: ba phần tử làm ba công việc khác nhau

Ví dụ tối giản:

```html
<picture>
  <source
    type="image/webp"
    srcset="/images/bai-hoc.webp"
  >
  <img
    src="/images/bai-hoc.jpg"
    alt="Màn hình hiển thị một trang HTML có tiêu đề và các đoạn văn"
    width="960"
    height="540"
  >
</picture>
```

Trong ví dụ này:

- `<picture>` là **vùng chứa** mô tả những phương án ảnh cho cùng một vị trí nội dung.
- `<source>` cung cấp **một tập nguồn ứng viên** có thể dùng nếu điều kiện của nguồn phù hợp; ở đây là ảnh WebP.
- `<img>` là **phần tử ảnh thực sự**: có nội dung thay thế `alt`, các kích thước khai báo và một URL `src` được dùng khi không có nguồn `<source>` nào phù hợp.

### 1.1. Sơ đồ ý nghĩa

```text
<picture>                          Một vị trí ảnh trong tài liệu
├── <source ...>                   Phương án A: điều kiện/định dạng
├── <source ...>                   Phương án B: điều kiện/định dạng
└── <img src="..." alt="...">      Phần tử ảnh thực tế + phương án mặc định
         |
         v
    Trình duyệt chọn tài nguyên để hiển thị bằng <img>
```

Sơ đồ không có nghĩa trình duyệt tạo nhiều ảnh rồi chỉ ẩn bớt bằng CSS. Với cấu trúc này, trình duyệt chọn nguồn phù hợp cho **một** phần tử `<img>`.

### 1.2. Bảng trách nhiệm

| Thành phần | Nhiệm vụ chính | Có mang `alt` cho ảnh không? | Có phải ảnh độc lập được hiển thị không? |
| --- | --- | --- | --- |
| `<picture>` | Nhóm các lựa chọn nguồn cho ảnh | Không | Không |
| `<source>` bên trong `<picture>` | Khai báo `srcset`, có thể kèm `media`, `type`, `sizes` | Không | Không |
| `<img>` bên trong `<picture>` | Hiển thị ảnh được chọn, cung cấp `src` dự phòng, ngữ nghĩa và thông tin bố cục | **Có** | **Có: đây là phần tử ảnh** |

**Kết luận ngắn:** Nếu không viết `<img>`, một `<picture>` chỉ có các `<source>` không phải cấu trúc ảnh hoàn chỉnh và hợp lệ theo mô hình nội dung HTML. Đừng xem `<img>` như một chi tiết tùy chọn chỉ dành cho trình duyệt cũ.

## 2. Cấu trúc HTML hợp lệ: `<source>` trước, `<img>` sau

Một `<picture>` hợp lệ chứa **không hoặc nhiều** phần tử `<source>` rồi đến **một** phần tử `<img>`, với một số phần tử hỗ trợ script được phép theo quy tắc HTML.

```html
<picture>
  <source media="(max-width: 640px)" srcset="/images/hep.webp">
  <source type="image/webp" srcset="/images/rong.webp">
  <img src="/images/rong.jpg" alt="Khung cảnh phòng học" width="1200" height="675">
</picture>
```

Cấu trúc ví dụ có hai `<source>` rồi một `<img>`. Trình duyệt kiểm tra các điều kiện lựa chọn để xác định tệp ảnh sẽ hiển thị.

### 2.1. Không đặt `<img>` trước các `<source>`

```html
<!-- Sai thứ tự con của picture -->
<picture>
  <img src="/images/rong.jpg" alt="Phòng học">
  <source srcset="/images/rong.webp" type="image/webp">
</picture>
```

Ở cách viết này, `<source>` không còn đứng đúng vị trí trong cấu trúc lựa chọn của `<picture>`. Hãy đặt các `<source>` trước `<img>`.

### 2.2. Không dùng nhiều `<img>` như nhiều phương án bên trong cùng `<picture>`

```html
<!-- Sai mục đích và mô hình nội dung -->
<picture>
  <img src="/images/hep.jpg" alt="Ảnh khổ hẹp">
  <img src="/images/rong.jpg" alt="Ảnh khổ rộng">
</picture>
```

Nếu muốn trình duyệt lựa chọn tệp theo điều kiện, chuyển các phương án thành `<source>` rồi giữ **một `<img>`**. Nếu thật sự muốn hiển thị hai hình độc lập, hãy dùng hai `<img>` riêng ngoài cách tổ chức một `<picture>`.

### 2.3. Không đặt chú thích trực tiếp bên trong `<picture>`

Một chú thích ảnh nên dùng `<figure>` và `<figcaption>` khi chúng phù hợp ngữ nghĩa:

```html
<figure>
  <picture>
    <source type="image/webp" srcset="/images/so-do.webp">
    <img
      src="/images/so-do.jpg"
      alt="Sơ đồ các thành phần của một trang HTML"
      width="960"
      height="540"
    >
  </picture>
  <figcaption>Sơ đồ cấu trúc trang HTML.</figcaption>
</figure>
```

`<figcaption>` nằm bên trong `<figure>` nhưng **ở ngoài `<picture>`**. Phần tử `<picture>` không tự tạo chú thích hoặc ngữ nghĩa “figure”.

## 3. Vai trò cốt lõi của `<img>`: phần tử ảnh thực sự

Hãy xét ví dụ:

```html
<picture>
  <source srcset="/images/bang-ma.avif" type="image/avif">
  <source srcset="/images/bang-ma.webp" type="image/webp">
  <img
    src="/images/bang-ma.jpg"
    alt="Ảnh chụp bảng mã HTML với các cặp thẻ mở và thẻ đóng"
    width="1000"
    height="600"
  >
</picture>
```

Dù WebP hoặc AVIF được chọn để tải, trong DOM vẫn có **một `<img>`**:

```text
picture
├── source[type="image/avif"]
├── source[type="image/webp"]
└── img[alt="Ảnh chụp bảng mã HTML với các cặp thẻ mở và thẻ đóng"]
```

### 3.1. `<img>` được đưa vào bố cục

Các thuộc tính như `width`, `height`, và CSS điều khiển kích thước hiển thị được áp dụng cho **phần tử `<img>`**, không phải vì `<source>` tạo ra một ô ảnh mới. Nếu CSS chọn `picture img`, nó chọn phần tử đang hiển thị.

```css
picture img {
  display: block;
  max-width: 100%;
  height: auto;
}
```

Khai báo CSS này giúp phần tử không tràn vùng chứa trên màn hình hẹp, trong khi kích thước nội tại hoặc tỷ lệ khung hình vẫn tham gia tính bố cục.

### 3.2. `<img>` mang ngữ nghĩa ảnh và văn bản thay thế

```html
<img
  src="/images/bang-ma.jpg"
  alt="Ảnh chụp bảng mã HTML với các cặp thẻ mở và thẻ đóng"
>
```

Thuộc tính `alt` cung cấp nội dung thay thế khi ảnh không tải được và cho các phương thức sử dụng không dựa vào hình ảnh, bao gồm công nghệ hỗ trợ.

**`alt` đặt trên `<img>`, không đặt trên `<picture>` hay `<source>`.**

```html
<!-- Không đúng vị trí để cung cấp alt của ảnh -->
<picture alt="Sơ đồ HTML">
  <source srcset="/images/so-do.webp" type="image/webp">
  <img src="/images/so-do.jpg">
</picture>
```

Sửa bằng cách đặt `alt` đúng chỗ:

```html
<picture>
  <source srcset="/images/so-do.webp" type="image/webp">
  <img src="/images/so-do.jpg" alt="Sơ đồ HTML gồm head và body">
</picture>
```

### 3.3. `<img>` giữ đường dự phòng khi không có `<source>` phù hợp

Một trình duyệt không hỗ trợ định dạng được nêu trong `<source>` sẽ bỏ qua nguồn đó trong quá trình lựa chọn. Nếu không có nguồn nào phù hợp, nó có thể dùng `src` hoặc các ứng viên thuộc chính `<img>`.

```html
<picture>
  <source type="image/avif" srcset="/images/anh.avif">
  <img src="/images/anh.jpg" alt="Trang HTML minh họa">
</picture>
```

Nếu AVIF không được hỗ trợ, tệp JPEG trong `src` là phương án dự phòng được khai báo. Vì vậy, **đừng xóa `src` với suy nghĩ “đã có `<source>` rồi”**. Một URL dự phòng có thật giúp cấu trúc ảnh bền vững hơn.

Lưu ý: cơ chế chọn nguồn phù hợp **khác** với việc xử lý lỗi mạng. Nếu trình duyệt đã chọn tệp AVIF nhưng tệp đó bị lỗi tải, **không nên giả định** trình duyệt sẽ tự thử JPEG trong `img.src`. Phải kiểm tra đường dẫn nguồn; khi không thể hiển thị ảnh, `alt` và nội dung quanh ảnh vẫn cần cung cấp thông tin thiết yếu.

## 4. Trình duyệt chọn nguồn như thế nào?

Việc chọn nguồn chịu ảnh hưởng của điều kiện `media`, khả năng hỗ trợ `type`, thông tin `srcset`, `sizes` và các yếu tố lựa chọn tài nguyên của trình duyệt.

Ví dụ:

```html
<picture>
  <source
    media="(max-width: 640px)"
    type="image/webp"
    srcset="/images/nhom-hoc-vien-hep.webp"
  >
  <source
    type="image/webp"
    srcset="/images/nhom-hoc-vien-rong.webp"
  >
  <img
    src="/images/nhom-hoc-vien-rong.jpg"
    alt="Ba học viên đang cùng xem một trang HTML"
    width="1200"
    height="675"
  >
</picture>
```

Giải thích từng bước:

1. Trình duyệt gặp `<picture>` và xét các `<source>` theo **thứ tự từ trên xuống**.
2. Nếu khung nhìn thỏa `(max-width: 640px)` và trình duyệt dùng được WebP, nguồn hẹp đầu tiên phù hợp.
3. Nếu điều kiện thứ nhất không phù hợp nhưng định dạng WebP được hỗ trợ, nguồn WebP tiếp theo có thể được chọn.
4. Nếu không có `<source>` nào thích hợp, nguồn trên `<img>` được dùng để lựa chọn ảnh.
5. Trong nguồn đã được xét, khi có nhiều ứng viên `srcset`, trình duyệt còn quyết định ứng viên dựa trên kích thước hiển thị dự kiến, mật độ điểm ảnh và các cân nhắc tải tài nguyên.

Không nên hiểu quy trình trên là “trình duyệt tải tất cả ảnh rồi hiện một ảnh”. Mục tiêu của các lựa chọn là để trình duyệt có thể chọn một tài nguyên thích hợp cho **một phần tử ảnh**; quyết định cuối cùng thuộc thuật toán chọn ảnh của trình duyệt.

### 4.1. Thứ tự `<source>` quan trọng

Đặt trường hợp đặc biệt trước trường hợp tổng quát:

```html
<picture>
  <source media="(max-width: 640px)" srcset="/images/mobile.jpg">
  <source srcset="/images/desktop.jpg">
  <img src="/images/desktop.jpg" alt="Nhóm học viên">
</picture>
```

Nếu đặt `<source>` không có điều kiện lên **trước**, nó có thể phù hợp trước và khiến nguồn mobile phía sau không được xét như người viết mong đợi.

### 4.2. `media` là điều kiện lựa chọn, không phải CSS để ẩn/hiện

```html
<source
  media="(max-width: 640px)"
  srcset="/images/mobile.jpg"
>
```

`media` mô tả **khi nào nguồn này phù hợp**. Nó không có nghĩa trình duyệt tạo thêm một ảnh rồi CSS ẩn ảnh đó. Khi khung nhìn thay đổi, trình duyệt có thể đánh giá lại lựa chọn tài nguyên.

Giá trị `(max-width: 640px)` trong ví dụ là điều kiện dựa trên chiều rộng khung nhìn, không phải kích thước tệp ảnh và không nhất thiết là bề rộng ô chứa ảnh.

### 4.3. `type` cho biết định dạng ứng viên

```html
<source type="image/avif" srcset="/images/anh.avif">
<source type="image/webp" srcset="/images/anh.webp">
```

`type` là gợi ý kiểu MIME của nguồn. Trình duyệt có thể loại bỏ phương án có định dạng không hỗ trợ **trước khi tải**, rồi xem phương án sau. Cần khai báo đúng với nội dung tệp thật; ghi `type="image/avif"` cho một tệp thực chất là JPEG không biến nó thành AVIF.

### 4.4. Không dùng `src` trên `<source>` để thay cho `srcset` trong `<picture>`

Ví dụ đúng:

```html
<source srcset="/images/anh.webp" type="image/webp">
```

Trong ngữ cảnh `<picture>`, thuộc tính cung cấp tài nguyên cho `<source>` là **`srcset`**. Đừng sao chép cách viết `<source src="...">` thường thấy trong `<video>`/`<audio>` rồi mong `<picture>` lựa chọn ảnh theo cách tương tự.

## 5. Ba bài toán cần phân biệt

Người học thường gộp mọi tình huống vào câu “ảnh responsive”. Trên thực tế, có ít nhất ba nhu cầu khác nhau.

### 5.1. Đổi định dạng, giữ nguyên nội dung ảnh

```html
<picture>
  <source type="image/avif" srcset="/images/ban-do.avif">
  <source type="image/webp" srcset="/images/ban-do.webp">
  <img
    src="/images/ban-do.jpg"
    alt="Bản đồ các khu vực của thư viện"
    width="1000"
    height="600"
  >
</picture>
```

Ảnh AVIF, WebP và JPEG nên truyền đạt **cùng nội dung** ở đây. Mục tiêu là dùng định dạng phù hợp với khả năng hỗ trợ và hiệu quả tải.

Nếu tệp AVIF có cắt ảnh khác làm mất một khu vực quan trọng, vấn đề không còn đơn thuần là tối ưu định dạng mà đã ảnh hưởng nội dung được truyền đạt.

### 5.2. Art direction: chọn cách cắt ảnh phù hợp bố cục

Trên màn hình rộng, ảnh cho thấy toàn bộ lớp học; trên điện thoại, ảnh cắt gần nhóm học viên để chủ thể vẫn rõ.

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/lop-hoc-cat-gan.jpg"
  >
  <img
    src="/images/lop-hoc-toan-canh.jpg"
    alt="Nhóm học viên đang thảo luận trước màn hình hiển thị mã HTML"
    width="1200"
    height="675"
  >
</picture>
```

Cả hai biến thể nên bảo toàn **ý nghĩa chính** mà `alt` mô tả. Nếu ảnh mobile và desktop thể hiện thông tin thực chất khác nhau, một `alt` chung có thể không đủ; cần xem lại cách thiết kế nội dung, không chỉ thay tệp ảnh.

Đây là lý do `<picture>` đặc biệt hữu ích cho **art direction**: có thể chọn nguồn với khung hình khác nhau dựa trên điều kiện `media`.

### 5.3. Đổi độ phân giải, không đổi khung cảnh

Nếu chỉ cần cùng một bức ảnh ở nhiều kích cỡ, có thể dùng `srcset` và `sizes` trực tiếp trên **`<img>`**, không nhất thiết phải có `<picture>`:

```html
<img
  src="/images/anh-800.jpg"
  srcset="
    /images/anh-400.jpg 400w,
    /images/anh-800.jpg 800w,
    /images/anh-1200.jpg 1200w
  "
  sizes="(max-width: 640px) 100vw, 800px"
  alt="Màn hình máy tính đang mở tài liệu HTML"
  width="1200"
  height="675"
>
```

Khi dùng các mô tả `400w`, `800w`, `1200w`:

- Chúng là **chiều rộng nội tại của từng tệp ảnh**, không phải giá trị CSS bắt trình duyệt phải hiển thị ảnh ở đúng bề rộng đó.
- `sizes` mô tả bề rộng hiển thị **dự kiến** của ảnh tại các điều kiện khung nhìn.
- Trình duyệt kết hợp `sizes`, mật độ điểm ảnh và thông tin khác để chọn tài nguyên; không có bảo đảm tuyệt đối rằng một kích cỡ cụ thể luôn được chọn.

Nếu có cùng một ảnh ở định dạng AVIF và JPEG với các kích cỡ khác nhau, có thể kết hợp hai cách:

```html
<picture>
  <source
    type="image/avif"
    srcset="
      /images/anh-400.avif 400w,
      /images/anh-800.avif 800w,
      /images/anh-1200.avif 1200w
    "
    sizes="(max-width: 640px) 100vw, 800px"
  >
  <img
    src="/images/anh-800.jpg"
    srcset="
      /images/anh-400.jpg 400w,
      /images/anh-800.jpg 800w,
      /images/anh-1200.jpg 1200w
    "
    sizes="(max-width: 640px) 100vw, 800px"
    alt="Màn hình máy tính đang mở tài liệu HTML"
    width="1200"
    height="675"
  >
</picture>
```

Điểm cần chú ý: **`srcset` và `sizes` có thể đặt cả trên `<source>` lẫn `<img>`**, tùy muốn mô tả lựa chọn nào. Nhưng chỉ `<img>` là phần tử có `alt` và hiện diện như ảnh đối với người dùng.

### 5.4. So sánh nhanh

| Nhu cầu | Giải pháp thường dùng | Vai trò của `<img>` |
| --- | --- | --- |
| Chọn định dạng AVIF/WebP/JPEG | `<picture>` với `<source type>` | Cung cấp JPEG dự phòng và `alt` |
| Cắt ảnh khác cho mobile | `<picture>` với `<source media>` | Là ảnh hiển thị sau lựa chọn; truyền đạt một mô tả thay thế phù hợp |
| Chọn ảnh lớn/nhỏ của cùng khung cảnh | `<img srcset sizes>`; có thể ở trong `<picture>` | Vẫn chọn nguồn ứng viên và hiển thị ảnh |
| Chỉ thu nhỏ một ảnh theo vùng chứa | CSS `max-width: 100%; height: auto` | Phần tử được áp dụng CSS; không nhất thiết cần `<picture>` |

## 6. `alt`: một phần tử ảnh, một mô tả phù hợp

`<picture>` không tự trở thành một hình có tên truy cập. Đối với công nghệ hỗ trợ, phần tử có ý nghĩa ảnh là `<img>`; do đó `alt` phải truyền đạt thông tin mà hình cung cấp **ở mọi biến thể được chọn**.

### 6.1. Ảnh mang thông tin

```html
<picture>
  <source media="(max-width: 600px)" srcset="/images/so-do-nho.png">
  <img
    src="/images/so-do-lon.png"
    alt="Luồng xử lý gồm ba bước: nhập HTML, tạo DOM, hiển thị trang"
    width="1200"
    height="600"
  >
</picture>
```

Nếu cả hai biến thể chứa cùng ba bước, `alt` có thể dùng chung. Mô tả quan hệ quan trọng, không chỉ nói “hình minh họa” hoặc lặp lại tên file.

Nếu sơ đồ phức tạp, đặt phần diễn giải chi tiết ở **văn bản xung quanh** hoặc một mô tả dài phù hợp. `alt` cần súc tích nhưng đủ truyền đạt vai trò chính.

### 6.2. Ảnh trang trí

```html
<picture>
  <source type="image/webp" srcset="/images/hoa-van.webp">
  <img
    src="/images/hoa-van.png"
    alt=""
    width="1000"
    height="180"
  >
</picture>
```

Khi ảnh chỉ là họa tiết và không bổ sung thông tin, `alt=""` là lựa chọn phù hợp. **Không bỏ hẳn thuộc tính `alt` chỉ vì ảnh trang trí.** Một giá trị rỗng có chủ ý khác với việc chưa cung cấp nội dung thay thế.

### 6.3. Ảnh có chữ quan trọng

Nếu ảnh có chữ như sơ đồ học tập, không nên giả định người dùng có thể đọc hết chữ trong ảnh. Cân nhắc đưa nội dung chữ quan trọng thành **HTML văn bản thật** ngay gần ảnh hoặc trong phần mô tả; điều này đặc biệt hữu ích khi ảnh không tải, trình duyệt phóng to hoặc người dùng sử dụng công nghệ hỗ trợ.

### 6.4. Nhiều biến thể nhưng chỉ một `alt`

Trong một `<picture>`, các `<source>` không có `alt` riêng cho từng file. Nếu hai bản cắt ảnh giữ nội dung trọng tâm khác nhau đến mức cần hai mô tả không tương thích, hãy thay đổi chiến lược biên tập: chọn các biến thể cùng truyền đạt một ý nghĩa chính, bổ sung văn bản giải thích hoặc thiết kế hai thành phần ảnh độc lập khi thực sự là hai nội dung khác nhau.

## 7. `src` của `<img>` và hai nghĩa thường bị nhầm của “fallback”

Từ *fallback* có thể mô tả hai việc khác nhau:

1. **Fallback trong lựa chọn nguồn:** các `<source>` không phù hợp thì trình duyệt dựa vào `<img>` và các thuộc tính nguồn của nó.
2. **Fallback khi tệp ảnh không tải được:** nếu URL đang được chọn lỗi mạng hoặc tệp hỏng, trình duyệt có thể không tự chuyển sang `img.src`; lúc này người dùng cần nội dung thay thế và giao diện xử lý lỗi hợp lý.

### 7.1. Khi nguồn thay thế không được hỗ trợ

```html
<picture>
  <source type="image/avif" srcset="/images/bieu-do.avif">
  <img src="/images/bieu-do.jpg" alt="Biểu đồ số lượt truy cập theo tháng">
</picture>
```

Một môi trường không dùng được AVIF sẽ có phương án JPEG đã khai báo. Đó là mục tiêu của `src` trong trường hợp này.

### 7.2. Khi URL đã chọn trả về lỗi

Giả sử môi trường hỗ trợ AVIF và chọn `/images/bieu-do.avif`, nhưng máy chủ trả về 404. Đừng suy luận rằng JPEG chắc chắn được tải ngay sau đó; **lựa chọn nguồn ban đầu** và **khôi phục sau lỗi tải** không phải cùng cơ chế.

Kiểm tra tab Network của DevTools để xác nhận URL nào đã được yêu cầu và mã phản hồi. Nếu ảnh mang thông tin quan trọng, hãy bảo đảm `alt` cùng văn bản diễn giải không làm người đọc mất ý nghĩa khi ảnh không hiển thị. Trong các ứng dụng phức tạp, có thể triển khai cách xử lý lỗi tài nguyên riêng, nhưng không nên phụ thuộc JavaScript chỉ để đọc được nội dung cốt lõi.

### 7.3. Nếu tất cả URL đều lỗi

```html
<figure>
  <picture>
    <source type="image/webp" srcset="/images/khong-ton-tai.webp">
    <img
      src="/images/khong-ton-tai.jpg"
      alt="Sơ đồ luồng từ mã HTML đến DOM rồi đến màn hình"
    >
  </picture>
  <figcaption>
    Quá trình trình duyệt phân tích HTML và tạo cây DOM.
  </figcaption>
</figure>
```

Dù tệp ảnh lỗi, tên và mô tả về nội dung sơ đồ vẫn có trong HTML. Việc một trình duyệt hiển thị biểu tượng ảnh lỗi hoặc cách trình bày `alt` có thể khác nhau; đừng để hình ảnh là **nguồn thông tin duy nhất** của tài liệu học tập.

## 8. `width`, `height` và ổn định bố cục

Khi hình ảnh chưa tải xong, trình duyệt cần dự trù chỗ để tránh văn bản xung quanh nhảy vị trí.

```html
<picture>
  <source type="image/webp" srcset="/images/giao-dien.webp">
  <img
    src="/images/giao-dien.jpg"
    alt="Ảnh chụp giao diện học HTML"
    width="1200"
    height="675"
  >
</picture>
```

Các thuộc tính `width="1200"` và `height="675"` giúp trình duyệt suy ra tỷ lệ khung hình dự kiến **1200:675**, kể cả khi hiển thị ảnh với chiều rộng nhỏ hơn.

Kết hợp CSS:

```css
figure img {
  display: block;
  width: 100%;
  height: auto;
}
```

Phần tử có thể co theo vùng chứa mà vẫn giữ tỷ lệ. Không nên bỏ cả hai thuộc tính kích thước chỉ vì đã có `width: 100%` trong CSS; kích thước khai báo có ích trước khi CSS hoặc ảnh được tải đầy đủ.

### 8.1. Nếu biến thể mobile và desktop có tỷ lệ khác nhau?

Ví dụ ảnh mobile là 640 × 800 còn ảnh desktop là 1200 × 675. Nếu chỉ khai báo kích thước desktop trên `<img>`, không gian được dự trù trước có thể **không đúng** tỷ lệ của ảnh mobile, tạo dịch chuyển bố cục khi tải.

Có một số hướng xử lý:

- Dùng các biến thể có **cùng tỷ lệ khung hình** nếu nội dung cho phép.
- Khai báo thông tin kích thước/tỷ lệ phù hợp với từng lựa chọn nguồn trong môi trường hỗ trợ; `<source>` bên trong `<picture>` có thể cung cấp `width`/`height` cho biến thể tương ứng.
- Thiết kế CSS dự trù tỷ lệ theo điều kiện màn hình và kiểm thử trên các khung nhìn thực tế.
- Tránh ép `height` cố định cho mọi màn hình nếu điều đó làm méo ảnh hoặc cắt mất phần quan trọng.

Ví dụ minh họa cách khai báo tỷ lệ riêng:

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/lop-hoc-doc.jpg"
    width="640"
    height="800"
  >
  <img
    src="/images/lop-hoc-ngang.jpg"
    alt="Nhóm học viên đang thảo luận về HTML"
    width="1200"
    height="675"
  >
</picture>
```

Việc xử lý kích thước và giữ chỗ có thể khác theo trình duyệt; với thiết kế thực tế, phải kiểm tra **ảnh đầu tiên trong trang, ảnh tải chậm và chuyển đổi khung nhìn**. Đừng xem khai báo kích thước là bảo đảm rằng mọi ảnh đều không bao giờ làm dịch chuyển bố cục.

## 9. Thuộc tính tải ảnh đặt trên `<img>`

Bên cạnh `src`, `alt`, `width`, `height`, `<img>` là nơi đặt các gợi ý tải ảnh thường gặp.

### 9.1. `loading="lazy"`

```html
<picture>
  <source type="image/webp" srcset="/images/vi-du.webp">
  <img
    src="/images/vi-du.jpg"
    alt="Ví dụ HTML trên màn hình"
    width="900"
    height="600"
    loading="lazy"
  >
</picture>
```

`loading="lazy"` gợi ý trình duyệt trì hoãn tải ảnh cho đến khi ảnh gần vùng nhìn hoặc có lý do để tải. Cách này thường phù hợp cho ảnh **bên dưới vùng nhìn ban đầu**.

Không nên đặt lazy loading một cách máy móc lên ảnh quan trọng ở đầu trang (*hero*), vì ảnh đó thường cần hiển thị sớm. Quyết định tải sớm hay muộn nên dựa vào vị trí và tầm quan trọng thực tế của ảnh.

### 9.2. `decoding="async"`

```html
<img
  src="/images/vi-du.jpg"
  alt="Ảnh ví dụ"
  decoding="async"
>
```

Đây là **gợi ý** về cách giải mã ảnh, không phải cam kết thời điểm hiển thị cụ thể. Trong `<picture>`, thuộc tính vẫn đặt trên phần tử `<img>` đang được hiển thị.

### 9.3. `fetchpriority`

Một ảnh quan trọng trong vùng hiển thị đầu tiên đôi khi có thể được gợi ý ưu tiên tải cao:

```html
<picture>
  <source type="image/webp" srcset="/images/anh-chinh.webp">
  <img
    src="/images/anh-chinh.jpg"
    alt="Không gian lớp học lập trình"
    width="1200"
    height="675"
    fetchpriority="high"
  >
</picture>
```

Đây chỉ là **gợi ý ưu tiên** cho trình duyệt. Không gắn `fetchpriority="high"` lên mọi ảnh, vì ưu tiên cao mất ý nghĩa khi tài nguyên nào cũng được ưu tiên. Nếu ảnh ở sâu dưới trang, `loading="lazy"` thường phù hợp hơn.

### 9.4. `srcset`/`sizes` trên chính `<img>`

Khi không có `<source>` thích hợp, trình duyệt cũng có thể dùng `srcset` và `sizes` của `<img>` để chọn kích cỡ của nguồn dự phòng. Vì vậy, `<img>` không chỉ là nơi ghi một `src` đơn lẻ: nó có thể tham gia đầy đủ quá trình chọn tài nguyên đáp ứng kích thước màn hình.

## 10. Ví dụ hoàn chỉnh: `<picture>` với ảnh cắt theo khung nhìn và định dạng

Lưu trang HTML dưới đây thành `anh-thich-ung.html`. Đường dẫn `/images/...` là đường dẫn minh họa, cần thay bằng tệp có thật khi triển khai. Ví dụ ưu tiên các bản cắt có cùng tỷ lệ để dễ dự trù bố cục.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vai trò của img trong picture</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 55rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    figure {
      margin: 1.5rem 0;
    }

    figure img {
      display: block;
      max-width: 100%;
      height: auto;
    }

    figcaption {
      margin-top: 0.5rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Hình minh họa về lớp học HTML</h1>
    <p>
      Khung nhìn hẹp ưu tiên ảnh cắt gần nhóm học viên.
      Khung nhìn rộng ưu tiên bố cục toàn cảnh.
    </p>

    <figure>
      <picture>
        <source
          media="(max-width: 640px)"
          type="image/avif"
          srcset="/images/lop-hoc-hep.avif"
        >
        <source
          media="(max-width: 640px)"
          type="image/webp"
          srcset="/images/lop-hoc-hep.webp"
        >
        <source
          type="image/avif"
          srcset="/images/lop-hoc-rong.avif"
        >
        <source
          type="image/webp"
          srcset="/images/lop-hoc-rong.webp"
        >
        <img
          src="/images/lop-hoc-rong.jpg"
          alt="Ba học viên đang cùng xem mã HTML trên màn hình máy tính"
          width="1200"
          height="675"
          decoding="async"
        >
      </picture>

      <figcaption>
        Hình minh họa nhóm học viên học cấu trúc trang HTML.
      </figcaption>
    </figure>

    <p>
      Phần mô tả bằng văn bản vẫn có ý nghĩa nếu ảnh
      không hiển thị hoặc tải chậm.
    </p>
  </main>
</body>
</html>
```

### 10.1. Diễn giải thứ tự nguồn

| Điều kiện | Nguồn được ưu tiên xét | Nếu không phù hợp |
| --- | --- | --- |
| Khung nhìn tối đa 640px và hỗ trợ AVIF | `lop-hoc-hep.avif` | Xét nguồn tiếp theo |
| Khung nhìn tối đa 640px, hỗ trợ WebP nhưng không dùng AVIF | `lop-hoc-hep.webp` | Xét nguồn tiếp theo |
| Khung nhìn rộng và hỗ trợ AVIF | `lop-hoc-rong.avif` | Xét nguồn tiếp theo |
| Khung nhìn rộng và hỗ trợ WebP nhưng không dùng AVIF | `lop-hoc-rong.webp` | Xét nguồn tiếp theo |
| Không nguồn `<source>` nào phù hợp | `lop-hoc-rong.jpg` qua `<img>` | Hiển thị `alt`/xử lý ảnh lỗi nếu tệp cũng không tải được |

Với khung nhìn hẹp không hỗ trợ cả AVIF lẫn WebP, phương án JPEG trong `<img>` là **ảnh rộng**, không phải ảnh hẹp. Đây là giới hạn có chủ ý của bộ nguồn minh họa. Nếu cần bảo đảm art direction trên thiết bị như vậy, hãy bổ sung phương án JPEG hẹp **có điều kiện** trước các nguồn ảnh rộng:

```html
<source
  media="(max-width: 640px)"
  srcset="/images/lop-hoc-hep.jpg"
>
```

Điều kiện `media` và thứ tự các `<source>` quyết định liệu phương án JPEG hẹp có được chọn trước nguồn định dạng mới dành cho ảnh rộng hay không.

### 10.2. Vì sao không có `alt` trên mỗi `<source>`?

Hai bản cắt phục vụ cùng ý nghĩa: ba học viên đang cùng xem mã HTML. Người dùng cần **một thông điệp thay thế nhất quán** cho ảnh đang được hiển thị. Vì vậy `alt` nằm trên `<img>` duy nhất.

### 10.3. Vì sao dùng `<figure>`?

`<figure>` nhóm hình minh họa với chú thích `<figcaption>`. `<picture>` chỉ chọn nguồn; nếu muốn chú thích dưới hình, hãy đặt `figcaption` **ngoài** `picture` nhưng **trong** `figure`.

### 10.4. Khi CSS hoặc các tệp ảnh chưa tải

HTML vẫn có `<h1>`, đoạn giải thích, `alt` và chú thích. Trình duyệt có thể phân tích chúng thành DOM trước khi tải xong ảnh. Điều này không bảo đảm người dùng sẽ nhìn thấy một hình vẽ khi tệp lỗi, nhưng giữ cho **thông tin chính** của bài học không chỉ tồn tại trong pixel ảnh.

## 11. Quan sát trình duyệt đã chọn ảnh nào

Dù trong mã nguồn có nhiều `<source>`, thực tế luôn có một `<img>` để kiểm tra.

### 11.1. `img.src` và `img.currentSrc` không luôn giống nhau

```html
<picture>
  <source type="image/webp" srcset="/images/anh.webp">
  <img src="/images/anh.jpg" alt="Sơ đồ HTML">
</picture>
```

Trong Console:

```js
const anh = document.querySelector("picture img");

console.log(anh.getAttribute("src"));
// "/images/anh.jpg" — giá trị thuộc tính trong HTML

console.log(anh.src);
// URL tuyệt đối được phân giải từ thuộc tính src

console.log(anh.currentSrc);
// URL của tài nguyên trình duyệt đã chọn, có thể là WebP
```

`currentSrc` là thuộc tính hữu ích để biết **nguồn nào đã được chọn**. Nếu đọc quá sớm, trước khi lựa chọn nguồn hoàn tất, giá trị có thể chưa thể hiện tài nguyên cuối cùng. Sau khi ảnh tải xong, kết quả thường dễ đối chiếu hơn.

Không suy ra ảnh đang hiển thị JPEG chỉ vì `getAttribute("src")` trả về đường dẫn `.jpg`; `<source>` có thể đã được chọn và `currentSrc` trỏ tới `.webp` hoặc `.avif`.

### 11.2. Kiểm tra trạng thái tải

```js
const anh = document.querySelector("picture img");

anh.addEventListener("load", () => {
  console.log("Đã tải ảnh:", anh.currentSrc);
  console.log("Kích thước nội tại:", anh.naturalWidth, anh.naturalHeight);
});

anh.addEventListener("error", () => {
  console.log("Không tải được ảnh đã chọn:", anh.currentSrc);
});
```

Đăng ký listener trước lúc tài nguyên hoàn tất mới bảo đảm bắt được sự kiện tương ứng. Nếu mở Console sau khi ảnh tải xong, thêm listener sẽ **không phát lại** sự kiện `load` đã xảy ra.

Có thể kiểm tra nhanh tại một thời điểm:

```js
console.log({
  complete: anh.complete,
  naturalWidth: anh.naturalWidth,
  naturalHeight: anh.naturalHeight,
  currentSrc: anh.currentSrc
});
```

`complete` không đủ để kết luận tải thành công; nó cũng có thể ở trạng thái hoàn tất khi tài nguyên lỗi. Khi cần phân biệt, xem thêm `naturalWidth`, `naturalHeight` và dữ liệu Network.

### 11.3. Kiểm tra DevTools và thiết bị

Thực hiện một lượt thử:

1. Mở trang ví dụ với các tệp ảnh thực.
2. Mở DevTools → **Elements**, xác nhận trong `<picture>` có các `<source>` rồi một `<img>`.
3. Mở DevTools → **Network** và lọc ảnh (*Img* hoặc bộ lọc tương đương).
4. Thử khung nhìn rộng và hẹp; quan sát `currentSrc`, URL được yêu cầu và hình hiển thị.
5. Kiểm tra thiết bị có mật độ điểm ảnh khác hoặc thay đổi chế độ mô phỏng nếu công cụ cho phép.
6. Thử làm một URL trả về lỗi để quan sát thông tin `alt`, chú thích và thông báo lỗi mạng.
7. Tải lại với tốc độ mạng chậm để xem vùng bố cục có bị xê dịch lớn không.

Một số trình duyệt có bộ nhớ đệm hoặc giữ lại tài nguyên đã tải, vì vậy thay đổi kích thước khung nhìn không nhất thiết tạo ra yêu cầu mạng mới ngay. Để phân tích chính xác, kiểm tra cả `currentSrc`, Network, cache và trạng thái trang.

### 11.4. Kiểm tra với công nghệ hỗ trợ

Hãy đảm bảo:

- Ảnh thông tin có `alt` ngắn gọn nhưng đủ nghĩa.
- Ảnh trang trí có `alt=""`.
- `figcaption` cung cấp thông tin bổ sung, không phải một bản sao máy móc của `alt`.
- Khi ảnh mobile và desktop được chọn khác nhau, nội dung thay thế vẫn mô tả đúng ý nghĩa chính.
- Khi ảnh hoặc JavaScript lỗi, văn bản và cấu trúc trang vẫn giúp người dùng hiểu nội dung.

## 12. Sai lầm phổ biến

| Lỗi | Vì sao là vấn đề | Cách sửa |
| --- | --- | --- |
| `<picture><source ...></picture>` | Thiếu phần tử ảnh cuối cùng theo mô hình nội dung. | Thêm một `<img>` sau các `<source>`. |
| Đặt `<img>` trước `<source>` | Sai thứ tự cấu trúc lựa chọn. | Đặt các `<source>` trước `<img>`. |
| Dùng hai `<img>` để biểu diễn hai biến thể trong cùng `<picture>` | Đây không phải cách khai báo lựa chọn nguồn. | Dùng `<source>` cho các phương án, một `<img>` cho ảnh. |
| Đặt `alt` trên `<picture>` hoặc `<source>` | Không cung cấp văn bản thay thế đúng cho phần tử ảnh. | Đặt `alt` trên `<img>`. |
| Bỏ `src` của `<img>` vì đã có `<source>` | Làm mất nguồn mặc định hữu ích nếu không có nguồn phù hợp. | Cung cấp một tệp dự phòng phù hợp qua `img.src`. |
| Viết `<source src="anh.webp">` như trong video | Trong `<picture>`, nguồn ảnh được khai báo qua `srcset`. | Dùng `<source srcset="anh.webp">`. |
| Để `<source>` tổng quát lên trước nguồn mobile | Nguồn tổng quát có thể được chọn trước, che khuất ý định art direction. | Đặt điều kiện cụ thể trước nguồn chung. |
| Ghi `type` không đúng nội dung file | Trình duyệt có thể chọn/bỏ qua nguồn sai dự kiến. | Dùng MIME type chính xác như `image/avif`, `image/webp`. |
| Hiểu `img.src` là URL chắc chắn đang hiển thị | `<source>` có thể đã thắng lựa chọn. | Kiểm tra `img.currentSrc`. |
| Tưởng ảnh WebP lỗi mạng thì luôn tự thử JPEG | Lỗi tải khác với điều kiện lựa chọn nguồn. | Xác minh URL, cung cấp `alt` và nội dung dự phòng hữu ích. |
| Dùng `alt="hình ảnh"` cho sơ đồ có thông tin | Không truyền đạt ý nghĩa của hình. | Mô tả dữ liệu hoặc quan hệ quan trọng trong hình. |
| Chỉ đưa nội dung quan trọng vào ảnh | Khi ảnh lỗi, người đọc mất thông tin. | Cung cấp tiêu đề, mô tả hoặc dữ liệu trong HTML văn bản. |
| Bỏ kích thước khai báo | Khó giữ chỗ trước khi ảnh tải xong. | Thêm kích thước đúng, kiểm tra các tỷ lệ biến thể. |
| Đặt `loading="lazy"` cho mọi ảnh đầu trang | Có thể làm ảnh quan trọng xuất hiện muộn. | Chọn chính sách tải theo vị trí/tầm quan trọng. |
| Coi `<picture>` đồng nghĩa với `<figure>` | `<picture>` không tự tạo chú thích. | Khi cần caption, dùng `<figure>` bao quanh `<picture>` và `<figcaption>`. |

## 13. Bài thực hành

### Bài 1 — Chọn đúng vai trò

Cho đoạn HTML:

```html
<picture>
  <source type="image/webp" srcset="/assets/so-do.webp">
  <img
    src="/assets/so-do.jpg"
    alt="Sơ đồ ba bước tạo một trang web"
    width="900"
    height="500"
  >
</picture>
```

Hãy trả lời:

1. Phần tử nào là phần tử ảnh được hiển thị và có mặt trong cây tiếp cận?
2. Phần tử nào cung cấp phương án WebP?
3. `alt` được khai báo ở đâu và dùng khi nào?
4. Khi trình duyệt không hỗ trợ WebP, nguồn nào được sử dụng?
5. Nếu trình duyệt có hỗ trợ WebP nhưng `/assets/so-do.webp` trả về 404, có thể khẳng định JPEG sẽ tự được tải không?

### Bài 2 — Sửa cú pháp sai

```html
<picture alt="Học viên làm việc nhóm">
  <img src="/assets/lop.jpg">
  <source src="/assets/lop.webp" type="image/webp">
  <figcaption>Hoạt động nhóm.</figcaption>
</picture>
```

Hãy sửa để:

- Có một `<source>` đúng cú pháp và đứng trước `<img>`.
- Có `alt` đúng vị trí.
- Có chú thích hợp lệ bằng `<figure>`/`<figcaption>`.
- Có nguồn JPEG dự phòng.

### Bài 3 — Cắt ảnh phù hợp điện thoại

Bạn có hai tệp cùng nội dung chính: `/assets/nhom-hep.jpg` cho khung nhìn tối đa 640px, và `/assets/nhom-rong.jpg` cho màn hình lớn hơn. Viết `<picture>` có điều kiện `media` trên `<source>` và một `<img>` mang `alt` phù hợp.

Giải thích vì sao `<source>` hẹp phải đứng trước nguồn tổng quát nếu cả hai được khai báo trong cùng `<picture>`.

### Bài 4 — Chọn ảnh theo độ phân giải

Một ảnh có ba biến thể cùng khung cảnh:

- `/assets/giao-dien-400.jpg`: chiều rộng 400 pixel.
- `/assets/giao-dien-800.jpg`: chiều rộng 800 pixel.
- `/assets/giao-dien-1200.jpg`: chiều rộng 1200 pixel.

Giả sử ảnh hiển thị rộng bằng khung nhìn khi màn hình tối đa 640px, và hiển thị khoảng 800px ở màn hình lớn. Viết một `<img>` sử dụng `src`, `srcset` với các mô tả `w`, `sizes` và `alt`. Giải thích có cần `<picture>` hay không.

### Bài 5 — Khi ảnh lỗi tải

Trang giới thiệu quy trình HTML → DOM → hiển thị giao diện bằng một sơ đồ. Khi ảnh lỗi, người học không hiểu trình tự. Đề xuất cấu trúc HTML vẫn diễn đạt được ba bước mà không phụ thuộc vào ảnh. Có thể dùng `<ol>` bên cạnh `<figure>`.

### Bài 6 — Quan sát nguồn đã chọn

Cho:

```html
<picture>
  <source type="image/avif" srcset="/assets/anh.avif">
  <img src="/assets/anh.jpg" alt="Ảnh ví dụ">
</picture>
```

Trả lời:

1. `getAttribute("src")` của `<img>` trả về giá trị nào?
2. `currentSrc` có thể trả về giá trị nào khi AVIF được hỗ trợ và chọn?
3. Vì sao `complete === true` chưa đủ chứng minh tài nguyên đã tải thành công?

---

## 14. Đáp án tự đối chiếu

### Đáp án bài 1

1. `<img>` là phần tử ảnh hiển thị và mang ngữ nghĩa ảnh.
2. `<source type="image/webp">` khai báo phương án WebP.
3. `alt` nằm trên `<img>`; cung cấp thông tin thay thế khi ảnh không hiển thị và cho công nghệ hỗ trợ.
4. Trình duyệt có thể dùng `/assets/so-do.jpg` từ `img.src` nếu nguồn WebP không phù hợp.
5. **Không thể khẳng định.** Lỗi tải của nguồn đã chọn không đồng nghĩa với việc trình duyệt tự chuyển sang ảnh JPEG trong mọi trường hợp.

### Đáp án bài 2

```html
<figure>
  <picture>
    <source srcset="/assets/lop.webp" type="image/webp">
    <img
      src="/assets/lop.jpg"
      alt="Nhóm học viên đang trao đổi trước màn hình máy tính"
      width="960"
      height="540"
    >
  </picture>
  <figcaption>Hoạt động nhóm trong giờ học HTML.</figcaption>
</figure>
```

Kích thước trong đáp án chỉ là ví dụ; phải thay bằng kích thước hoặc tỷ lệ phù hợp của ảnh thật. `<source>` đứng trước `<img>`, `alt` nằm trên `<img>`, chú thích thuộc `<figure>`.

### Đáp án bài 3

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/assets/nhom-hep.jpg"
  >
  <img
    src="/assets/nhom-rong.jpg"
    alt="Nhóm học viên cùng thảo luận về bài học HTML"
    width="1200"
    height="675"
  >
</picture>
```

Nguồn khổ hẹp được xét khi điều kiện mobile phù hợp. `<img>` cung cấp khổ rộng mặc định. Nếu có `<source>` tổng quát không kèm `media`, phải đặt nguồn hẹp trước để nó được xét khi phù hợp. Kích thước khai báo cần phản ánh ảnh thực và cần kiểm tra nếu hai bản cắt có tỷ lệ khác nhau.

### Đáp án bài 4

```html
<img
  src="/assets/giao-dien-800.jpg"
  srcset="
    /assets/giao-dien-400.jpg 400w,
    /assets/giao-dien-800.jpg 800w,
    /assets/giao-dien-1200.jpg 1200w
  "
  sizes="(max-width: 640px) 100vw, 800px"
  alt="Màn hình giao diện học HTML với tiêu đề và các ví dụ"
  width="1200"
  height="675"
>
```

Không bắt buộc có `<picture>`: ba tệp cùng nội dung và chỉ khác độ phân giải; `<img srcset sizes>` có thể đáp ứng nhu cầu. Các giá trị kích thước minh họa cần được điều chỉnh theo tệp thật. Trình duyệt quyết định ứng viên dựa trên nhu cầu và điều kiện, không phải một quy tắc cứng “400px dùng đúng 400w”.

### Đáp án bài 5

```html
<section aria-labelledby="quy-trinh">
  <h2 id="quy-trinh">Quy trình từ HTML đến giao diện</h2>

  <ol>
    <li>Trình duyệt đọc và phân tích tài liệu HTML.</li>
    <li>Trình duyệt xây dựng cây DOM từ cấu trúc tài liệu.</li>
    <li>Trình duyệt sử dụng DOM và các nguồn lực liên quan để hiển thị trang.</li>
  </ol>

  <figure>
    <picture>
      <source type="image/webp" srcset="/assets/quy-trinh.webp">
      <img
        src="/assets/quy-trinh.png"
        alt="Sơ đồ minh họa trình tự HTML đến DOM rồi hiển thị giao diện"
        width="960"
        height="400"
      >
    </picture>
    <figcaption>Minh họa ba bước xử lý tài liệu.</figcaption>
  </figure>
</section>
```

Danh sách có thứ tự là **văn bản HTML thật**, nên giữ được thông tin cốt lõi khi ảnh không tải. `alt` mô tả vai trò của hình; `<figcaption>` bổ sung chú thích. Không nhất thiết sao chép nguyên cả danh sách vào `alt` nếu nội dung chi tiết đã được trình bày cạnh ảnh.

### Đáp án bài 6

1. `getAttribute("src")` trả về chuỗi `/assets/anh.jpg`.
2. `currentSrc` có thể là URL tuyệt đối trỏ đến `/assets/anh.avif` khi nguồn AVIF được trình duyệt chọn.
3. `complete` cho biết trạng thái hoàn tất theo thuật toán tải ảnh, nhưng **không tự bảo đảm ảnh đã tải thành công**. Cần xem thêm `naturalWidth` và trạng thái yêu cầu mạng.

## 15. Checklist áp dụng trong dự án

Khi viết hoặc review một `<picture>`, hãy đi theo trình tự:

1. **Xác định lý do dùng `<picture>`:** đổi định dạng, art direction, hay yêu cầu khác? Nếu chỉ có nhiều kích cỡ cùng khung cảnh, thử xem `<img srcset sizes>` đã đủ chưa.
2. **Giữ đúng thứ tự:** mọi `<source>` trước `<img>`; chỉ một `<img>` cho một ảnh.
3. **Đảm bảo `src` mặc định có thật:** nguồn dự phòng trên `<img>` phù hợp với nội dung.
4. **Đặt `alt` đúng:** trên `<img>`, mô tả ý nghĩa chung của các biến thể; dùng `alt=""` cho ảnh thuần trang trí.
5. **Giữ chỗ bố cục:** khai báo kích thước/tỷ lệ hợp lý, đặc biệt khi các bản cắt có tỷ lệ khác nhau.
6. **Dùng đúng `srcset`, `sizes`, `media`, `type`:** kiểm tra MIME type và thứ tự các phương án.
7. **Chọn chính sách tải hợp lý:** không tùy tiện lazy-load ảnh quan trọng đầu trang; cân nhắc hiệu quả tải.
8. **Kiểm tra `currentSrc` và Network:** xác nhận trình duyệt chọn đúng tệp ở các khung nhìn; không suy từ `img.src` một mình.
9. **Thử ảnh lỗi và mạng chậm:** nội dung xung quanh, `alt`, caption và cấu trúc HTML vẫn phải có ích.
10. **Không dùng `<picture>` để thay `<figure>`:** khi cần chú thích, đặt `<picture>` trong `<figure>` cùng `<figcaption>`.

**Ghi nhớ quan trọng nhất:** `<picture>` và `<source>` giúp trình duyệt **chọn tài nguyên**, còn `<img>` vẫn là **phần tử ảnh thực tế** — nơi đặt `alt`, thông tin kích thước và các gợi ý tải. Viết đúng ba phần này giúp ảnh thích ứng mà không đánh đổi ngữ nghĩa, khả năng tiếp cận hoặc nội dung cần thiết khi tài nguyên không tải được.
