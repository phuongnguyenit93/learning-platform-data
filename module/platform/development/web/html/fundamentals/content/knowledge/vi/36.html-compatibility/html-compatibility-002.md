# Nhận diện thẻ và thuộc tính trình bày lỗi thời để chọn cấu trúc ngữ nghĩa tương đương

Bạn tiếp quản một website có từ nhiều năm trước. Mã nguồn chứa `<center>` để căn giữa, `<font color="red" size="5">` để làm chữ nổi bật, `<table>` để dựng hai cột và `<marquee>` để chạy thông báo. Trên máy người phát triển, mọi thứ vẫn xuất hiện; browser thậm chí không báo lỗi rõ ràng. Tuy nhiên, khi người dùng phóng to, tắt CSS, dùng bàn phím hoặc trình đọc màn hình, trang bộc lộ các vấn đề: heading thực ra chỉ là chữ lớn, cấu trúc nội dung lẫn với bảng layout, thông báo cần đọc liên tục di chuyển và nội dung chính nằm sau nhiều ô trang trí.

Vấn đề không phải mọi đoạn HTML cũ đều **không chạy**. Nhiều browser tiếp tục hỗ trợ cách phân tích và hiển thị mã legacy vì tính tương thích ngược. Vấn đề là **ý nghĩa của tài liệu, cách trình bày và hành vi tương tác bị trộn lẫn**, khiến nội dung khó bảo trì, khó truy cập và dễ hỏng khi môi trường thay đổi.

Cách nâng cấp đúng không phải thay mọi thẻ lạ bằng `<div>` hoặc `<span>`. Ta cần phân biệt ba câu hỏi:

1. Phần tử/thuộc tính này đang truyền **ý nghĩa nội dung**, tạo **hành vi** hay chỉ tạo **hình thức**?
2. Nó còn phù hợp với HTML hiện hành và mục tiêu trang web hiện đại không?
3. Khi chuyển đổi, cấu trúc ngữ nghĩa nào và quy tắc CSS nào giữ nguyên **tác vụ người dùng**, kể cả khi CSS/JavaScript không tải?

Ví dụ:

```html
<!-- Legacy: dùng kích cỡ và căn giữa để giả làm heading. -->
<center>
  <font size="6" color="navy">Hướng dẫn HTML</font>
</center>
```

Thay bằng:

```html
<h1 class="page-title">Hướng dẫn HTML</h1>
```

```css
.page-title {
  color: #163b67;
  text-align: center;
  font-size: 2rem;
}
```

Khi CSS không tải, `<h1>` vẫn là heading thật; công nghệ hỗ trợ có thể dùng nó để điều hướng cấu trúc. Còn việc căn giữa và chọn màu là nhu cầu hiển thị nên đặt trong CSS.

Bài này thuộc chương **Tương thích HTML** của học phần **WEB_HTML**: xây dựng tài liệu HTML ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, liên kết, bảng, biểu mẫu và nội dung đa phương tiện hợp lý; đồng thời hiểu browser parse thành DOM và tải tài nguyên sao cho trang vẫn dùng được khi chậm hoặc lỗi. Trọng tâm của bài là **nhận diện mã trình bày legacy và chọn cấu trúc tương đương dựa trên mục đích thực**.

> **Nguyên tắc:** Giữ ý nghĩa trong HTML, đặt trình bày trong CSS và dùng hành vi native khi có thể. Không đổi semantics chỉ để có cùng hình dáng; cũng không đánh đổi khả năng sử dụng để đạt một screenshot giống trang cũ.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt phần tử HTML **obsolete/non-conforming**, thuộc tính trình bày legacy, phần tử vẫn hợp lệ và thuộc tính CSS.
2. Giải thích vì sao trình duyệt vẫn hiển thị nhiều tag cũ dù tác giả không nên tiếp tục viết chúng.
3. Nhận diện `center`, `font`, `basefont`, `big`, `tt`, `strike` và các thẻ trình bày cũ phổ biến.
4. Đọc ngữ cảnh để chọn `h1`–`h6`, `strong`, `em`, `del`, `ins`, `code`, `kbd`, `samp`, `var` hoặc chỉ dùng class CSS.
5. Phân biệt các phần tử **vẫn hợp lệ** như `b`, `i`, `u`, `s`, `small`, `mark`, `hr` và `br` theo ý nghĩa đúng.
6. Thay thuộc tính `align`, `bgcolor`, `valign`, `cellpadding`, `cellspacing` và những kiểu trình bày bảng cũ bằng CSS thích hợp.
7. Không nhầm thuộc tính trình bày legacy với thuộc tính còn ý nghĩa/hợp lệ như `img alt`, `img width`, `img height`, `input size` hoặc `ol start`.
8. Phân biệt bảng dữ liệu thật và bảng chỉ để dựng layout; chuyển bảng layout thành landmark và CSS khi phù hợp.
9. Thay `frameset`/`frame`, `marquee`/`blink` và các cơ chế legacy bằng cấu trúc/hành vi thực sự cần thiết, thay vì đổi tên thẻ máy móc.
10. Thay `acronym`, `nobr`, `listing`, `xmp`, `plaintext` và `isindex` theo mục tiêu nội dung khi gặp mã cũ.
11. Sử dụng `<!doctype html>` và DevTools để phân biệt parsing, DOM, quirks mode và tính hợp lệ của source.
12. Giữ liên kết, id, form action/name, trật tự đọc và chức năng bàn phím khi tái cấu trúc.
13. Thiết kế CSS để tắt stylesheet vẫn còn nội dung và tác vụ cốt lõi.
14. Hiểu ngoại lệ môi trường HTML email, nơi một số thuộc tính cũ vẫn được dùng có chủ đích vì tương thích client.
15. Kiểm thử chuyển đổi bằng validator, Elements/Computed, bàn phím, trình đọc màn hình, zoom, CSS-off và JS-off.
16. Thực hành nâng cấp một trang legacy đầy đủ, so sánh trước/sau và giải bài tập có đáp án.

## 2. Từ vựng quan trọng: cũ, lỗi thời, không hợp lệ, vẫn được hỗ trợ

Trong lúc rà soát, không nên gọi tất cả thẻ trông cũ là “sai HTML”.

| Nhãn | Ý nghĩa thực hành | Ví dụ/ghi chú |
| --- | --- | --- |
| **Obsolete/non-conforming** | Không nên xuất hiện trong HTML mới; thường có thay thế tốt hơn | `<center>`, `<font>`, `<strike>`, `<frameset>` |
| **Presentational legacy** | Mã gắn trình bày trực tiếp vào HTML, nên chuyển sang CSS cho trang web hiện đại | `align`, `bgcolor`, `cellpadding` theo ngữ cảnh |
| **Deprecated** | Thuật ngữ thường gặp trong tài liệu cũ; ý nghĩa chính xác phụ thuộc chuẩn/phiên bản | Không dùng “deprecated” như danh sách cố định cho mọi phiên bản HTML |
| **Conforming và có semantics** | Vẫn có mục đích hợp lệ dù tên hoặc kiểu mặc định trông cổ điển | `<b>`, `<i>`, `<u>`, `<s>`, `<small>` |
| **Thuộc tính hợp lệ theo phần tử** | Không được loại bỏ chỉ vì giống thông số trình bày | `width`/`height` trên `img`, `alt` trên `img`, `size` trên một số input |
| **Browser vẫn render** | Browser cố hỗ trợ nội dung web cũ | Không chứng minh markup được phép sử dụng trong tài liệu mới |

### 2.1. Tại sao “browser vẫn chạy” chưa phải bằng chứng?

Browser hiện đại có nhiều thuật toán khôi phục lỗi và tương thích ngược. Một `<font>` cũ có thể được parse thành node và được vẽ, nhưng điều đó không thay đổi lời khuyên tác giả: viết HTML mới theo cấu trúc có nghĩa và trình bày bằng CSS.

### 2.2. Không phải mọi thay thế có cùng semantics

Nếu một tác giả cũ dùng `<font size="6">` để làm tiêu đề, thay bằng `<span class="large">` chỉ giữ kích thước chữ nhưng **vẫn thiếu heading**. Ngược lại, nếu font lớn chỉ để nhấn mạnh một số liệu mà không phải heading, đổi thành `<h2>` lại tạo cấu trúc sai. **Bối cảnh quyết định phần tử mới.**

### 2.3. HTML email là trường hợp cần ghi chú riêng

Một số email client dùng engine render và bộ lọc HTML/CSS khác browser, khiến thuộc tính trình bày như `bgcolor`, `align` hoặc layout table đôi khi có giá trị tương thích thực dụng. Điều đó **không biến chúng thành khuyến nghị mặc định cho ứng dụng web hiện đại**. Phải phân biệt phạm vi triển khai và test trên client mục tiêu.

### 2.4. Không tự sáng tạo “chứng chỉ tương thích”

Một trang có `<!doctype html>` và không có Console error vẫn có thể sử dụng markup không conforming. Tính hợp lệ của authoring nên đối chiếu đặc tả/validator, còn khả năng sử dụng cần kiểm thử riêng.

## 3. Browser parse legacy HTML như thế nào?

HTML source được xử lý qua tokenizer/tree construction để tạo **DOM**. Trong quá trình đó, browser có cơ chế tương thích với nhiều lỗi cú pháp và nhiều phần tử lịch sử. Vì vậy, DOM cuối có thể khác trực giác của người đọc source.

### 3.1. Ví dụ legacy vẫn tạo DOM

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang cũ</title>
</head>
<body>
  <center>
    <font color="red">Thông báo</font>
  </center>
</body>
</html>
```

Trong các browser có hỗ trợ tương thích, `center` và `font` có thể xuất hiện trong DOM và tạo hiệu ứng thị giác; điều này không làm chúng trở thành cấu trúc nên viết trong HTML mới.

### 3.2. Source khác DOM

HTML parser có thể tự chèn `tbody` vào một số bảng, tự sửa lồng thẻ hoặc xử lý các phần tử không đúng vị trí. Việc xem **View Source** và **Elements** song song giúp phát hiện những khác biệt; đừng kết luận chỉ từ ảnh chụp trang.

### 3.3. Standards mode và quirks mode

Đặt doctype hiện đại ở đầu tài liệu:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tài liệu HTML</title>
  </head>
  <body>
    <main>
      <h1>Nội dung</h1>
    </main>
  </body>
</html>
```

`<!doctype html>` giúp browser chọn **no-quirks/standards mode** trong trường hợp chuẩn. Trang legacy thiếu hoặc có doctype lịch sử nhất định có thể dùng **quirks mode**, làm một số quy tắc layout/CSS khác với dự kiến.

Không nên sửa hình ảnh sai bằng cách cố giữ quirks mode nếu mục tiêu là hiện đại hóa. Tuy nhiên, thay doctype có thể ảnh hưởng layout nên cần kiểm thử hồi quy.

### 3.4. DevTools là bằng chứng cho hành vi, không phải validator

DevTools Elements cho biết DOM và Computed cho biết giá trị CSS thực tế. Trình kiểm tra HTML phù hợp sẽ giúp phát hiện obsolete/non-conforming markup. Hai công cụ trả lời **hai câu hỏi khác nhau**.

## 4. Quy trình quyết định: ý nghĩa, hành vi hay giao diện?

Trước mỗi lần thay tag/attribute, hỏi theo thứ tự:

1. **Nội dung mang vai trò gì?** Tiêu đề, nhấn mạnh, code, dữ liệu cũ, thông báo, danh sách, bảng, liên kết hay chỉ là văn bản?
2. **Người dùng làm gì?** Đọc, theo dõi thay đổi, đi tới URL, gửi form, mở/đóng nội dung?
3. **HTML có phần tử native phù hợp không?** `h2`, `strong`, `a`, `button`, `del`, `details`, `table`...
4. **Phần nào chỉ là trình bày?** Màu, căn giữa, font-size, khoảng cách, border, bố cục cột.
5. **Nếu bỏ CSS/JS, ý nghĩa và tác vụ còn không?**
6. **Nếu refactor ảnh hưởng selector hoặc URL fragment, đã có kế hoạch giữ tương thích chưa?**

### 4.1. Bảng chọn nhanh

| Ý định cũ | HTML ngữ nghĩa | Trình bày bằng CSS nếu cần |
| --- | --- | --- |
| Tiêu đề chính | `h1` | `font-size`, `text-align`, `color` |
| Tiểu mục | `h2`–`h6` theo cấu trúc | Kích thước/spacing |
| Thông tin quan trọng | `strong` khi mức độ quan trọng tăng | `font-weight`, màu bổ sung |
| Nhấn mạnh giọng đọc | `em` | `font-style` nếu cần |
| In đậm không tăng quan trọng | `b` trong ý nghĩa phù hợp, hoặc class nếu chỉ hình thức | `font-weight` |
| Chữ nghiêng do quy ước | `i` khi thể hiện giọng/thuật ngữ/định danh khác | `font-style` |
| Văn bản bị xóa trong bản sửa | `del` | `text-decoration` có thể là bổ sung |
| Văn bản không còn chính xác | `s` | Kiểu gạch ngang có thể bổ sung |
| Phần code | `code` | `font-family:monospace` |
| Phím/tổ hợp phím | `kbd` | Bordered keycap style |
| Output chương trình | `samp` | Font/viền |
| Tên biến | `var` | Chữ nghiêng/monospace tùy thiết kế |
| Phần chỉ trang trí | HTML thường/class | CSS colors/layout |
| Nút thực hiện hành động | `button` | Kiểu nút |
| Đi tới một URL | `a href` | Kiểu link |

### 4.2. Không có “một thẻ mới thay được mọi thẻ cũ”

Ví dụ `<strike>` có thể đang mô tả giá cũ, một phần được xóa trong revision hoặc một nhiệm vụ đã lỗi thời. Ba trường hợp có thể dùng `s`, `del` hoặc một cấu trúc khác nhau. Phải **đọc ý nghĩa của nội dung**, không tìm/replace hàng loạt thẻ chỉ theo tên.

## 5. `<center>`: căn giữa không phải ngữ nghĩa

Legacy:

```html
<center>
  <font size="6">Bài học HTML</font>
  <p>Đọc trước khi làm bài.</p>
</center>
```

Tách ý nghĩa và hình thức:

```html
<header class="lesson-header">
  <h1>Bài học HTML</h1>
  <p>Đọc trước khi làm bài.</p>
</header>
```

```css
.lesson-header {
  text-align: center;
}
```

### 5.1. Căn chữ khác căn khối

`text-align:center` căn nội dung inline bên trong một box, không phải cách căn giữa mọi khối có kích thước cố định.

Căn giữa container:

```css
.lesson-header {
  max-width: 48rem;
  margin-inline: auto;
}
```

Có thể dùng cả hai tùy thiết kế; tránh coi `text-align:center` là công thức thay `center` cho mọi trường hợp.

### 5.2. Khi nào dùng `header`?

Nếu vùng đó đúng là phần mở đầu của trang/section, `header` hữu ích. Nếu chỉ là một đoạn được căn giữa trong bài, có thể dùng `p class="centered-note"`. Đừng thêm `header` chỉ vì tag cũ có tên `center`.

### 5.3. Khi CSS lỗi

`h1` vẫn là heading, `p` vẫn là đoạn văn. Nếu CSS căn giữa không tải, mất thẩm mỹ nhưng **không mất cấu trúc**.

## 6. `<font>`, `<basefont>`, `<big>` và quy tắc typography

### 6.1. `font color/face/size`

Legacy:

```html
<font face="Arial" size="5" color="blue">
  Bài học tuần này
</font>
```

Nếu là heading:

```html
<h2 class="lesson-week-title">Bài học tuần này</h2>
```

```css
.lesson-week-title {
  font-family: Arial, Helvetica, sans-serif;
  font-size: 1.5rem;
  color: #174a84;
}
```

Nếu không phải heading, dùng `p` hoặc phần tử nội dung thích hợp rồi CSS, không tự tạo một heading giả.

### 6.2. `basefont`

`basefont` từng được dùng để định kiểu chữ mặc định của tài liệu. Trong web hiện đại, dùng CSS trên vùng phù hợp:

```css
body {
  font: 1rem/1.6 system-ui, sans-serif;
}
```

Không mặc định gắn font trực tiếp lên từng `span`.

### 6.3. `big`

Legacy:

```html
<big>Điều quan trọng!</big>
```

Nếu đây là cảnh báo quan trọng trong một đoạn:

```html
<p><strong>Chú ý:</strong> Hạn nộp là 17:00.</p>
```

Nếu chỉ muốn chữ lớn để trình bày một con số, dùng class CSS thay vì tạo semantic importance không có thật:

```html
<p class="summary-number">120 bài học</p>
```

```css
.summary-number {
  font-size: 1.75rem;
  line-height: 1.25;
}
```

### 6.4. Đừng quy đổi máy móc `size="5"` sang px

Thang kích thước lịch sử của `font size` không tương đương trực tiếp với một font-size CSS cố định trên mọi browser. Chọn hệ typography hiện tại theo khả năng đọc và hệ phân cấp, kiểm tra zoom/font fallback, không tối ưu chỉ để khớp pixel trang cũ.

### 6.5. Cân nhắc accessibility của font

- Dùng chữ thật thay vì ảnh chứa chữ.
- Không cố định chiều cao làm cắt khi zoom.
- Kiểm tra tiếng Việt có dấu.
- Giữ màu chữ/nền tương phản.
- Tránh dùng cỡ chữ nhỏ như cách duy nhất phân cấp thông tin.

## 7. `<tt>`: font monospace không chỉ có một ý nghĩa

`tt` biểu diễn kiểu teletype/monospace theo lịch sử; khi gặp nó, cần xác định **vì sao đoạn văn dùng monospace**.

| Nội dung trong `tt` | Phần tử nên cân nhắc | Ví dụ |
| --- | --- | --- |
| Một đoạn mã | `code` | `<code>const x = 1;</code>` |
| Người dùng cần nhập phím/lệnh | `kbd` | `<kbd>Ctrl</kbd> + <kbd>S</kbd>` |
| Kết quả chương trình | `samp` | `<samp>Saved</samp>` |
| Tên biến trong diễn giải | `var` | `<var>n</var>` |
| Dòng chữ chỉ muốn monospace | `span class` hoặc phần tử văn bản phù hợp | CSS `font-family:monospace` |

### 7.1. Đoạn code nhiều dòng

Legacy:

```html
<tt>
  &lt;h1&gt;Hello&lt;/h1&gt;
</tt>
```

Nếu là ví dụ code:

```html
<pre><code>&lt;h1&gt;Hello&lt;/h1&gt;</code></pre>
```

`pre` giữ khoảng trắng/xuống dòng cho mã nhiều dòng. `code` đánh dấu nội dung mã.

### 7.2. Không dùng `pre` để căn khoảng trắng layout

`pre` có semantics liên quan nội dung định dạng trước, không phải công cụ thay bảng/CSS Grid. Nếu trang cũ dùng `pre` để đặt hai cột bằng dấu cách, hãy thiết kế lại bằng cấu trúc HTML và CSS.

### 7.3. Chú ý escape ký tự HTML trong code

Để hiển thị literal `<h1>` trong bài code, viết `&lt;h1&gt;` trong HTML source; nếu ghi trực tiếp `<h1>`, browser có thể tạo heading node chứ không hiển thị đoạn code.

## 8. `<strike>`, `<s>`, `<del>` và `<ins>`: đều có thể gạch nhưng ý nghĩa khác

Legacy:

```html
<strike>Giá cũ: 250.000đ</strike>
```

Không nên thay toàn bộ `strike` bằng `del` theo thói quen. Đọc mục đích:

### 8.1. `s`: thông tin không còn đúng hoặc không còn liên quan

```html
<p>
  <s>Chương trình nhận đăng ký tới 30/11.</s>
  Đăng ký đã đóng.
</p>
```

`s` vẫn là phần tử hợp lệ, có semantics cho nội dung không còn chính xác/liên quan; nó **không có nghĩa văn bản đã bị xóa khỏi một bản sửa tài liệu**.

### 8.2. `del`: nội dung đã bị xóa trong một lần chỉnh sửa

```html
<p>
  Thời gian học:
  <del datetime="2026-12-10">18:00</del>
  <ins datetime="2026-12-10">19:00</ins>
</p>
```

`del` và `ins` biểu diễn thay đổi tài liệu (deletion/insertion). `datetime` là dữ kiện thời gian của thay đổi, không phải thời gian hiển thị của giờ học; dùng giá trị hợp lệ theo yêu cầu thuộc tính.

### 8.3. CSS line-through chỉ là hình thức

```html
<p class="archived-label">Đợt tuyển sinh cũ</p>
```

```css
.archived-label {
  text-decoration: line-through;
}
```

Nếu chỉ muốn hiệu ứng vẽ một đường ngang mà không có ý nghĩa “xóa/không còn đúng”, CSS là phần trình bày. Nhưng đừng dùng đường gạch duy nhất để truyền thông tin trạng thái; thêm chữ “đã hết hạn” hoặc trạng thái tương đương.

### 8.4. Không thay `del` bằng `s` để trông “HTML mới”

Cả hai đều là HTML hiện hành với ý nghĩa khác. Đây là một ví dụ vì sao **semantic equivalence quan trọng hơn tên thẻ trông hiện đại**.

## 9. `<b>`, `<i>`, `<u>`, `<small>` vẫn có mục đích hợp lệ

Nhiều hướng dẫn đơn giản hóa quá mức: “b, i, u đều deprecated”. Kết luận này **không đúng** với HTML hiện hành.

### 9.1. `b` không tự động thay bằng `strong`

`b` biểu thị đoạn văn được làm nổi bật để gây chú ý mà không truyền ý nghĩa tăng tầm quan trọng hoặc stress emphasis theo cách `strong`/`em` làm. Có thể phù hợp với từ khóa, một số tên trong phần tóm tắt hoặc lead-in; `strong` mới đúng khi nhấn mạnh **mức độ quan trọng**.

```html
<p>
  <b>Từ khóa:</b> DOM, parser, accessibility.
</p>

<p>
  <strong>Cảnh báo quan trọng:</strong>
  Không gửi mật khẩu trong form không đáng tin.
</p>
```

Nếu chỉ cần nét đậm cho phong cách thương hiệu, CSS `font-weight` đủ.

### 9.2. `i` và `em`

`i` có thể đánh dấu một giọng khác, thuật ngữ kỹ thuật hoặc cách gọi phân biệt trong văn cảnh. `em` thể hiện stress emphasis có thể thay nghĩa câu khi nhấn.

```html
<p>
  Thuật ngữ <i>progressive enhancement</i>
  mô tả cách nâng cấp trải nghiệm theo khả năng.
</p>

<p>
  Tôi <em>không</em> yêu cầu tắt JavaScript.
</p>
```

Khi chỉ muốn chữ nghiêng cho caption, CSS `font-style:italic` là lựa chọn trình bày.

### 9.3. `u` không phải “thẻ underline đã biến mất”

`u` vẫn là phần tử hợp lệ cho một số dạng annotation không được diễn đạt bằng lời, chẳng hạn chú thích một lỗi chính tả trong ngữ cảnh. Tránh dùng nó chỉ để tạo một đoạn gạch chân trông như link vì sẽ làm người dùng hiểu nhầm.

```html
<p>
  Từ cần kiểm tra chính tả:
  <u class="spelling-error">acessibility</u>.
</p>
```

CSS có thể thay kiểu gạch:

```css
.spelling-error {
  text-decoration: underline wavy red;
}
```

Với sửa lỗi trong một tài liệu học, có thể giải thích trực tiếp “từ sai chính tả” trong chữ; chỉ đánh dấu bằng màu/gạch không đủ cho mọi người.

### 9.4. `small` dùng cho side comments/fine print

```html
<p>
  Tải tài liệu miễn phí.
  <small>Phiên bản tham khảo có thể được cập nhật.</small>
</p>
```

`small` không phải chỉ là “chữ nhỏ” hay một phần tử obsolete cần xóa; nó có semantics. Nếu đoạn văn không phải side comment mà tác giả chỉ muốn cỡ nhỏ, CSS phù hợp hơn.

### 9.5. `mark` làm nổi bật nội dung liên quan

```html
<p>
  Kết quả: tìm thấy <mark>HTML semantic</mark>
  trong phần hướng dẫn.
</p>
```

`mark` có vai trò đánh dấu mức độ liên quan/highlight theo ngữ cảnh; đừng thay `mark` bằng `span style=background:yellow` nếu cần giữ semantics đó.

### 9.6. Đừng gán semantics giả cho hình thức

Một chữ được tô đỏ không tự là lỗi; một chữ in nghiêng không tự là `em`; một chữ lớn không tự là `h2`. Hỏi ý nghĩa thật trước khi thay thế.

## 10. `<br>` và `<hr>` không lỗi thời, nhưng dễ bị dùng sai

### 10.1. `br` là ngắt dòng có ý nghĩa trong nội dung

```html
<address>
  Bộ phận hỗ trợ HTML<br>
  Tầng 2, tòa nhà học tập<br>
  Thành phố ví dụ
</address>
```

Trong địa chỉ/thơ, ngắt dòng có thể mang ý nghĩa. Nhưng dùng nhiều `<br>` liên tiếp để tạo khoảng cách giữa section là lạm dụng trình bày; dùng `p`/`section` và CSS `margin`.

### 10.2. `hr` là ranh giới chủ đề

```html
<section>
  <h2>Điểm mạnh</h2>
  <p>HTML ngữ nghĩa bền vững.</p>
</section>

<hr>

<section>
  <h2>Giới hạn</h2>
  <p>CSS tương thích cần kiểm thử.</p>
</section>
```

`hr` thể hiện thematic break trong nội dung, không chỉ là đường kẻ trang trí. Nếu chỉ muốn viền dưới heading, dùng CSS `border-bottom`.

### 10.3. Một quy tắc thiết kế

Nếu xóa CSS, dấu ngắt dòng hoặc thematic break vẫn cần thiết cho **ý nghĩa** thì HTML semantic phù hợp. Nếu tác giả chỉ muốn tạo khoảng trắng hoặc đường kẻ, CSS nên xử lý.

## 11. Thuộc tính trình bày `align` trên paragraph, heading và container

Legacy:

```html
<h1 align="center">Học HTML</h1>
<p align="right">Ngày cập nhật: 15/12/2026</p>
<div align="center">Nội dung học</div>
```

Thay:

```html
<header class="page-header">
  <h1>Học HTML</h1>
  <p class="updated">Ngày cập nhật: 15/12/2026</p>
</header>
```

```css
.page-header h1 {
  text-align: center;
}

.updated {
  text-align: end;
}
```

### 11.1. `text-align:end` và ngôn ngữ viết

`start`/`end` có thể thích hợp hơn `left`/`right` khi thiết kế cần hỗ trợ ngôn ngữ hướng phải sang trái. Nhưng phải kiểm tra hỗ trợ browser mục tiêu và ngữ cảnh directionality; `end` không luôn nghĩa “bên phải”.

### 11.2. Không thay hết bằng style inline

`<p style="text-align:center">` là HTML hợp lệ với CSS inline, nhưng khi có nhiều phần tử cùng style, class + stylesheet giúp bảo trì và kiểm thử nhất quán. HTML email hoặc tài liệu đơn lẻ có ràng buộc riêng có thể dùng inline có chủ đích.

### 11.3. Bố cục không có nghĩa là semantics

Dùng `section` vì nó là một phần nội dung có chủ đề, không vì cần một div được căn giữa. Dùng `main` cho nội dung chính duy nhất ở cấp tài liệu, không vì cần phần tử có chiều rộng lớn.

## 12. `bgcolor`, `background`, `text`, `link`, `vlink` trên `body`

Legacy:

```html
<body bgcolor="white" text="black"
      link="blue" vlink="purple"
      background="paper.gif">
  <h1>Hướng dẫn</h1>
</body>
```

Web hiện đại:

```html
<body class="course-page">
  <main>
    <h1>Hướng dẫn</h1>
  </main>
</body>
```

```css
.course-page {
  color: #1c2733;
  background-color: #fff;
  background-image: url("/images/paper.webp");
}

.course-page a:link {
  color: #154f91;
}

.course-page a:visited {
  color: #5b3682;
}

.course-page a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

### 12.1. Background image là trang trí, không phải nguồn nội dung

Nếu ảnh giấy nền bị lỗi, chữ vẫn phải đọc được. Không đặt thông tin như hạn nộp hoặc thông điệp an toàn chỉ trong background image.

### 12.2. Màu link cần trạng thái và tương phản

Các trạng thái link có `:link`, `:visited`, `:hover` và `:focus-visible` theo CSS hiện đại. Hãy giữ chỉ dấu link dễ nhận biết, chẳng hạn underline, không xóa outline chung rồi quên thay thế.

### 12.3. Quyền riêng tư của `:visited`

Browser hạn chế các style và thông tin có thể quan sát về visited links để ngăn dò lịch sử duyệt. Không xây chức năng nghiệp vụ dựa trên việc đọc ra trạng thái visited qua script/computed style.

### 12.4. Không thay mọi `bgcolor` bằng class trên `body`

Một trang có `bgcolor` trên table/cell cần CSS trên **đúng vùng**. Quyết định theo bố cục hiện tại thay vì tìm/replace mọi thuộc tính cùng tên bằng một selector quá rộng.

## 13. `img align`, `hspace`, `vspace`, `border`

Legacy:

```html
<img src="/images/dom.webp"
     align="left"
     hspace="16"
     vspace="8"
     border="0"
     alt="Cây DOM">
<p>Đây là phần nội dung đi quanh ảnh...</p>
```

Hãy xác định mục đích: muốn ảnh nằm cạnh đoạn văn, hay đây là một `figure` độc lập?

### 13.1. Nếu ảnh là minh họa độc lập

```html
<figure class="dom-figure">
  <img
    src="/images/dom.webp"
    alt="Cây DOM gồm html, head và body"
    width="800"
    height="500">

  <figcaption>
    DOM biểu diễn cấu trúc các node tài liệu.
  </figcaption>
</figure>
```

```css
.dom-figure {
  margin-inline: 0;
}

.dom-figure img {
  max-width: 100%;
  height: auto;
  border: 0;
}
```

### 13.2. Nếu thật sự cần chữ bao quanh ảnh

```css
.article-inline-image {
  float: inline-start;
  max-width: min(40%, 18rem);
  height: auto;
  margin-inline-end: 1rem;
  margin-block-end: 0.5rem;
}
```

Cân nhắc dùng CSS Flow/Flex/figure tùy thiết kế; `float:inline-start` cần kiểm thử mức hỗ trợ trong browser mục tiêu. Không giả định `align="left"` luôn thay bằng một thuộc tính đúng cho mọi bài toán.

### 13.3. Thuộc tính `width` và `height` trên `img` vẫn hợp lệ

```html
<img
  src="/images/dom.webp"
  alt="Sơ đồ DOM: html chứa head và body"
  width="960"
  height="540">
```

Đây **không phải** loại bỏ theo máy móc. `width` và `height` trên `img` vẫn có mục đích và hỗ trợ browser tính tỉ lệ ảnh/dự trù layout khi ảnh chưa đến. Kết hợp CSS responsive:

```css
img {
  max-width: 100%;
  height: auto;
}
```

### 13.4. `alt` là semantics quan trọng

Không thay `alt` bằng tooltip `title` hay caption chung chung. Ảnh mang thông tin cần mô tả phù hợp; ảnh hoàn toàn trang trí thường dùng `alt=""`. Với sơ đồ nhiều dữ kiện, bổ sung nội dung bằng chữ ngoài ảnh.

### 13.5. Giữ ảnh như link nếu thực sự điều hướng

Nếu mã cũ dùng `<a href="..."><img ...></a>`, cần bảo đảm link vẫn có tên dễ hiểu. Ảnh là nội dung duy nhất trong link thì alt nên mô tả **đích/hành động**, không chỉ màu sắc.

## 14. Thuộc tính trình bày của bảng: `cellpadding`, `cellspacing`, `bgcolor`, `align`, `valign`

Legacy table:

```html
<table width="700" cellpadding="10" cellspacing="4"
       border="1" bgcolor="#eeeeee" align="center">
  <tr bgcolor="white">
    <th align="left">Bài</th>
    <th align="right">Thời lượng</th>
  </tr>
  <tr>
    <td valign="top">HTML căn bản</td>
    <td align="right">90 phút</td>
  </tr>
</table>
```

Mục tiêu chuyển đổi là **giữ quan hệ dữ liệu** và đưa kiểu dáng ra CSS, không biến mọi thứ thành `div`.

### 14.1. Markup dữ liệu sau khi tách trình bày

```html
<table class="course-table">
  <caption>Danh sách bài học và thời lượng</caption>

  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">HTML căn bản</th>
      <td>90 phút</td>
    </tr>

    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>120 phút</td>
    </tr>
  </tbody>
</table>
```

Trong ví dụ, phần tử đầu cột “Bài” ở mỗi dòng được chuyển sang `th scope="row"` vì nó nhận diện hàng. Điều này là một cải tiến **ngữ nghĩa**, không phải điều CSS có thể tự tạo.

### 14.2. CSS tương đương về ý định

```css
.course-table {
  width: min(100%, 44rem);
  margin-inline: auto;
  background-color: #f2f5f8;
  border-collapse: separate;
  border-spacing: 0.25rem;
}

.course-table th,
.course-table td {
  padding: 0.625rem;
  border: 1px solid #687484;
  vertical-align: top;
}

.course-table thead th {
  text-align: start;
  background-color: #fff;
}

.course-table td:last-child {
  text-align: end;
}
```

### 14.3. Bảng ánh xạ có điều kiện

| Thuộc tính legacy | CSS thường dùng | Lưu ý |
| --- | --- | --- |
| `cellpadding` | `padding` trên `th,td` | Không có quy đổi 1:1 cho mọi layout |
| `cellspacing` | `border-spacing` | `border-spacing` có tác dụng khi dùng mô hình biên phù hợp |
| `border` | `border` và `border-collapse` | CSS quyết định viền bảng và viền ô riêng |
| `bgcolor` | `background-color` | Giữ tương phản màu chữ/nền |
| `align` trên ô | `text-align` | Xem loại dữ liệu và hướng viết |
| `valign` trên ô | `vertical-align` | Có ý nghĩa trong table-cell layout |
| `width` trình bày trên bảng/ô | `width`, `min-width`, `max-width` | Tránh cố định cột không co được |
| `nowrap` ở ô | `white-space:nowrap` khi thực sự cần | Có thể gây tràn ngang ở mobile |

### 14.4. `cellspacing` và `border-collapse` cần nhất quán

`border-spacing` có tác dụng trong mô hình viền tách biệt; khi dùng `border-collapse:collapse`, khoảng cách giữa các ô được xử lý theo mô hình khác. Đừng áp dụng hai thuộc tính theo thói quen rồi tin sẽ giữ chính xác khoảng cách cũ.

### 14.5. Không loại bỏ các thuộc tính mang quan hệ dữ liệu

Các thuộc tính như `colspan`, `rowspan`, `scope` và `headers` có thể rất quan trọng với bảng dữ liệu. Chúng **không phải** chỉ là kiểu dáng legacy. Không xóa chúng trong một lần “dọn CSS”.

### 14.6. `table border`: chú ý ngữ cảnh chuẩn

Một số thuộc tính truyền thống có lịch sử quy định phức tạp giữa các phiên bản HTML và có thể vẫn được parser/browser xử lý. Đừng ghi một kết luận “mọi `border` trong HTML đều bất hợp lệ” mà không xét **phần tử** và đặc tả đang áp dụng. Với trang web mới, nên đặt đường viền trình bày trong CSS và để validator kiểm tra trường hợp cụ thể.

## 15. Bảng dùng làm layout khác bảng dữ liệu thật

Trong dự án cũ, nhiều trang dùng `table` để tạo header/sidebar/content:

```html
<table width="100%" cellspacing="0">
  <tr>
    <td width="220">
      <font size="4">Menu</font>
      <p><a href="/html">HTML</a></p>
    </td>
    <td>
      <font size="6">Bài học HTML</font>
      <p>Nội dung bài...</p>
    </td>
  </tr>
</table>
```

Đây là một **bảng bố cục**, không phải dữ liệu hàng/cột. Trình đọc màn hình có thể diễn giải cấu trúc bảng ngoài ý muốn.

### 15.1. Thay bằng landmark và CSS

```html
<div class="course-layout">
  <main id="main">
    <h1>Bài học HTML</h1>
    <p>Nội dung bài...</p>
  </main>

  <nav aria-label="Danh mục học">
    <h2>Menu</h2>
    <ul>
      <li><a href="/html">HTML</a></li>
    </ul>
  </nav>
</div>
```

```css
.course-layout {
  display: block;
}

@supports (display: grid) {
  @media (min-width: 48rem) {
    .course-layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 14rem;
      gap: 2rem;
    }
  }
}
```

Ở đây `main` đứng trước `nav` trong DOM vì nội dung chính được ưu tiên đọc; trong sản phẩm thật có thể đặt navigation trước main nếu đó là thứ tự thông tin phù hợp, kèm skip link. Điều quan trọng là **thứ tự DOM hợp lý cả khi Grid không chạy**, không đơn thuần giống screenshot.

### 15.2. Có nên thêm `role="presentation"` vào mọi bảng legacy?

Không. Nếu bảng là **dữ liệu thực**, `role="presentation"` có thể làm mất semantic table cần cho công nghệ hỗ trợ. Nếu vì tương thích email/legacy chưa thể chuyển bảng layout, có thể xem xét presentation role và test support, nhưng đó là phương án chuyển tiếp, không giải pháp thay cấu trúc đúng cho web mới.

### 15.3. Đừng “div hóa” bảng số liệu

Đổi bảng giá hoặc lịch học có cột hàng thật thành hàng loạt `div` rồi CSS Grid có thể khiến quan hệ header-cell khó tiếp cận. Khi là dữ liệu bảng, **giữ `table`, cải thiện caption/th/scope**.

### 15.4. Chiều rộng cố định không phải nội dung

Một bảng layout cũ `width="900"` chỉ phản ánh thiết kế desktop quá khứ. Thay bằng CSS responsive và kiểm thử zoom 200–400%, màn hình hẹp. Nhưng số `900` không nhất thiết cần giữ; chọn kích thước theo yêu cầu hiện tại.

## 16. Thuộc tính trông “giống style” nhưng vẫn hợp lệ và cần giữ

Một trong các lỗi refactor nguy hiểm nhất là xóa tất cả các thuộc tính có tên giống CSS, bất kể **chúng thuộc phần tử nào**.

### 16.1. `width` và `height` của `img`

```html
<img
  src="/images/dom-tree.webp"
  alt="Cây DOM với html, head và body"
  width="960"
  height="540">
```

Hai giá trị giúp browser tính tỉ lệ hiển thị ban đầu và hạn chế layout shift khi ảnh tải chậm. Chúng không cùng loại với `cellspacing` hay `font size` legacy.

### 16.2. `width`/`height` của video/canvas có ý nghĩa theo phần tử

Ví dụ `canvas width="800" height="400"` xác định kích thước bitmap drawing buffer mặc định theo quy tắc canvas, không thể thay đồng nhất bằng CSS `width:800px;height:400px` mà không xem ảnh hưởng tới độ phân giải/coordinate system.

```html
<canvas width="800" height="400">
  <p>Xem bảng dữ liệu dưới biểu đồ.</p>
</canvas>
```

Nếu có biểu đồ thông tin, vẫn cần bản dữ liệu HTML ngoài canvas để dùng được khi JS không chạy.

### 16.3. `size` trên `input`

```html
<label for="code">Mã bài</label>
<input
  id="code"
  name="code"
  type="text"
  size="12">
```

`size` của input là thuộc tính theo ngữ cảnh control, không phải `font size`. Cần đánh giá cụ thể; nếu muốn responsive, CSS vẫn có thể kiểm soát chiều rộng hiển thị.

### 16.4. `start` trên `ol`

```html
<ol start="4">
  <li>Kiểm tra browser.</li>
  <li>Thử không CSS.</li>
</ol>
```

`start` mang ý nghĩa thứ tự đếm của danh sách, không phải một hiệu ứng trình bày cần xóa.

### 16.5. `type` không phải luôn thuộc tính lỗi thời

`type` của `input`, `button`, `source` và một số phần tử khác có vai trò thật. Không áp dụng regex “xóa mọi `type=...`” khi di trú, vì có thể đổi hành vi submit hoặc media resource selection.

### 16.6. `align` có thể là tên thuộc tính trong ngữ cảnh khác, nhưng dùng trên tag cũ vẫn cần xét

Chính xác tên thuộc tính chỉ là **một nửa** dữ kiện. Ví dụ `align` trên `p` là lối trình bày cũ; còn các cơ chế căn nội dung hiện đại có thể nằm trong CSS hoặc API khác. Luôn xét tag, version và mục tiêu.

## 17. `<marquee>` và `<blink>`: không thay bằng chuyển động khác một cách máy móc

Legacy:

```html
<marquee behavior="scroll" direction="left">
  Bài kiểm tra đóng vào 17:00.
</marquee>
```

Hoặc:

```html
<blink>Khẩn cấp!</blink>
```

Các cơ chế này lỗi thời hoặc không chuẩn trong web hiện đại; chuyển động liên tục/nhấp nháy có thể gây khó đọc và ảnh hưởng người dùng nhạy cảm với chuyển động.

### 17.1. Bản thay thế đúng mục đích thông báo

```html
<aside class="notice" aria-labelledby="notice-title">
  <h2 id="notice-title">Thông báo hạn nộp</h2>
  <p>
    Bài kiểm tra đóng vào <strong>17:00</strong>.
  </p>
</aside>
```

```css
.notice {
  padding: 1rem;
  border-inline-start: 0.3rem solid currentColor;
  background-color: #fff7d6;
  color: #222;
}
```

Khi CSS lỗi, heading và thời hạn vẫn đọc được.

### 17.2. Có cần animation để thay `marquee`?

Không nếu mục tiêu là thông báo. Dùng animation chỉ khi nó mang lợi ích có thể kiểm chứng và vẫn có bản tĩnh đủ thông tin. Nếu có animation, tôn trọng `prefers-reduced-motion`, khả năng tạm dừng và tránh nội dung thay đổi quá nhanh. Không chuyển một chuyển động khó dùng thành một chuyển động CSS khó dùng tương tự.

### 17.3. Tránh auto scroll như điều kiện xem nội dung

Thông tin quan trọng không nên chỉ xuất hiện trong một dải chạy quá nhanh. Dùng đoạn văn/tin nhắn tĩnh và link đến thông tin chi tiết.

## 18. `<frameset>`, `<frame>`, `<noframes>`: thay kiến trúc trang, không chỉ thẻ

Website cũ đôi khi dùng:

```html
<frameset cols="25%,75%">
  <frame src="/menu.html" name="menu">
  <frame src="/content.html" name="content">
  <noframes>
    <p>Trình duyệt không hỗ trợ frames.</p>
  </noframes>
</frameset>
```

Đây là cấu trúc frameset lịch sử, không phải mô hình nên chọn cho một trang HTML mới.

### 18.1. Thay bằng một tài liệu có landmark

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Khóa HTML</title>
</head>
<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <h1>Khóa HTML</h1>
  </header>

  <nav aria-label="Danh sách bài">
    <a href="/html/bai-1">Bài 1</a>
    <a href="/html/bai-2">Bài 2</a>
  </nav>

  <main id="main">
    <h2>Bài học hiện tại</h2>
    <p>Nội dung bài học có trong tài liệu này.</p>
  </main>
</body>
</html>
```

CSS có thể bố trí menu và main cạnh nhau. Server có thể render nội dung tương ứng theo URL, không cần nhiều frame để tạo thanh điều hướng.

### 18.2. `iframe` không phải cách thay thế một-một cho `frame`

`iframe` vẫn là phần tử hợp lệ để **nhúng tài liệu khác khi mục đích thật sự là embedding** (bản đồ, bài demo, nguồn bên thứ ba). Nó không phải lời khuyên dựng toàn bộ kiến trúc website mới bằng nhiều iframe.

### 18.3. Khi cần iframe thật

```html
<section aria-labelledby="demo-title">
  <h2 id="demo-title">Bản xem trước ví dụ</h2>

  <iframe
    src="/examples/semantic.html"
    title="Bản xem trước trang HTML ngữ nghĩa"
    loading="lazy">
  </iframe>

  <p>
    <a href="/examples/semantic.html">
      Mở ví dụ trong trang riêng
    </a>.
  </p>
</section>
```

Cần kiểm thử focus, tên iframe, policy `sandbox`, same-origin/cross-origin và link dự phòng nếu tài liệu nhúng lỗi. Không dùng CSS để che iframe lỗi rồi mất toàn bộ bài học.

### 18.4. Đường dẫn cũ và target có thể bị ảnh hưởng

Frameset cũ thường có `target="content"`, script truy cập `parent.frames` và lịch sử điều hướng đặc biệt. Khi di trú, cần xác định link nào đang phụ thuộc frame target, giữ URL có ý nghĩa và kiểm thử back/forward/bookmark, không chỉ thay markup trong một lần.

## 19. `<acronym>`, `<dir>`, `<nobr>`: ba trường hợp rất khác nhau

### 19.1. `acronym` → `abbr` khi là chữ viết tắt

Legacy:

```html
<acronym title="Document Object Model">DOM</acronym>
```

Hiện đại:

```html
<p>
  <abbr title="Document Object Model">DOM</abbr>
  là mô hình biểu diễn cấu trúc tài liệu.
</p>
```

Khi người đọc chưa quen, diễn giải lần đầu bằng chữ đầy đủ cũng hữu ích:

```html
<p>
  Document Object Model (DOM) là biểu diễn
  dạng cây của tài liệu HTML.
</p>
```

`title` không phải lúc nào cũng dễ tiếp cận bằng bàn phím/touch; không để ý nghĩa thiết yếu **chỉ** trong tooltip.

### 19.2. Phần tử `dir` cũ ≠ thuộc tính `dir` hiện hành

Legacy directory list element:

```html
<dir>
  <li>Tài liệu</li>
  <li>Biểu mẫu</li>
</dir>
```

Có thể chuyển thành:

```html
<ul>
  <li>Tài liệu</li>
  <li>Biểu mẫu</li>
</ul>
```

Nhưng thuộc tính toàn cục `dir` cho **hướng văn bản** vẫn có mục đích hợp lệ:

```html
<p dir="rtl">مثال عربي</p>
```

Không xóa `dir="rtl"` khi sửa phần tử `<dir>` cũ.

### 19.3. `nobr` và ngắt dòng

Legacy:

```html
<nobr>Mã đăng ký: HTML-2027-S1</nobr>
```

Nếu thật sự cần tránh ngắt một nhãn ngắn:

```html
<span class="unbroken-code">HTML-2027-S1</span>
```

```css
.unbroken-code {
  white-space: nowrap;
}
```

Nhưng `white-space:nowrap` cho một chuỗi rất dài có thể làm tràn viewport. Khi cần cho phép ngắt ở vị trí hợp lý, dùng CSS wrap hoặc phần tử `wbr`:

```html
<p>
  Đường dẫn tham khảo:
  /html/huong-dan/<wbr>tai-nguyen/<wbr>gioi-thieu
</p>
```

`wbr` là điểm gợi ý ngắt dòng, không phải phần tử obsolete cần xóa.

### 19.4. Phân biệt nội dung không thể ngắt với dữ liệu quan trọng

Một mã nghiệp vụ thường cần giữ nguyên khi copy, nên chèn `wbr` phải kiểm thử cách copy và screen reader. Với URL thực sự cần điều hướng, ưu tiên `a href` hơn việc chỉ hiện một chuỗi được ngắt cho đẹp.

## 20. `<xmp>`, `<listing>`, `<plaintext>`: đừng sao chép cơ chế parse cũ

Các phần tử lịch sử như `xmp`, `listing`, `plaintext` từng được dùng để thể hiện văn bản/code nhưng có cách parse đặc biệt và không phù hợp cho HTML mới.

### 20.1. Ví dụ `xmp` legacy

```html
<xmp>
<h1>Xin chào</h1>
</xmp>
```

Mục tiêu thật là **hiển thị source HTML**. Viết hiện đại:

```html
<pre><code>&lt;h1&gt;Xin chào&lt;/h1&gt;</code></pre>
```

### 20.2. Escape là bắt buộc khi hiển thị literal markup

Trong HTML source:

| Ký tự muốn hiển thị | Ký tự entity thường dùng |
| --- | --- |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `&` | `&amp;` |
| `"` trong một số ngữ cảnh attribute | `&quot;` |

Khi code ví dụ chứa dữ liệu người dùng, phải xử lý escape đúng theo **ngữ cảnh output**, không chỉ thay một ký tự đơn lẻ rồi cho vào `innerHTML`.

### 20.3. `plaintext` có thể làm parser xem phần còn lại như text

Không dùng `plaintext` làm “cách dễ dàng” để hiển thị code; nó có hành vi parse đặc biệt trong HTML legacy và có thể khiến phần markup sau đó không được phân tích theo ý định.

### 20.4. `pre` cũng không thay thế mọi mục đích của code

Nếu đoạn ngắn ở giữa câu, chỉ `code` là đủ. Nếu ký tự là câu trả lời chương trình, `samp` có semantics rõ hơn. Nếu cần trình bày file log nhiều dòng, có thể dùng `pre` với `samp` hoặc `code` theo nội dung.

## 21. `<isindex>`, `<applet>`, `<bgsound>` và những thứ không có bản thay thế trực tiếp

### 21.1. `isindex`: tìm kiếm bằng form thật

Legacy có thể gặp phần tử tìm kiếm cổ:

```html
<isindex prompt="Tìm tài liệu">
```

Hiện đại:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm tài liệu</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
```

Trang phải có endpoint GET thực sự xử lý query. Thay markup nhưng không triển khai server search **không** phải hoàn thành chức năng.

### 21.2. `applet`: không có bản plugin tương đương mặc định

`applet` dùng cho Java applet cổ, không còn là nền tảng phổ biến/được hỗ trợ trong browser hiện đại. Không khẳng định “thay bằng `object` là xong”. Cần xác định chức năng applet:

- Nếu chỉ hiển thị hình/biểu đồ: dùng HTML, SVG, canvas với bản dữ liệu thay thế.
- Nếu tính toán: có thể dùng JavaScript có kiểm tra khả năng hoặc server xử lý.
- Nếu là một công cụ tương tác: thiết kế lại hành vi keyboard/accessibility và fallback.
- Nếu là phần mềm yêu cầu đặc thù: cung cấp giải pháp thay thế chính thức, không dựa vào plugin đã mất.

### 21.3. `bgsound`: không tự phát tiếng nền

`bgsound` là cơ chế âm thanh nền lịch sử ở một số môi trường. Nếu audio có ý nghĩa:

```html
<section aria-labelledby="audio-heading">
  <h2 id="audio-heading">Hướng dẫn bằng âm thanh</h2>

  <audio controls preload="metadata">
    <source src="/media/lesson.mp3" type="audio/mpeg">
    <p>
      Trình duyệt không hỗ trợ audio.
      <a href="/media/lesson.mp3">Mở tệp âm thanh</a>.
    </p>
  </audio>

  <p>
    <a href="/html/lesson-transcript">
      Đọc bản chép lời của hướng dẫn
    </a>.
  </p>
</section>
```

Không áp đặt autoplay như hình thức thay thế. Bản transcript nằm **ngoài** audio để còn đọc khi phần tử được hỗ trợ nhưng nguồn media lỗi.

### 21.4. Thẻ trình bày không chuẩn của từng browser

Một số codebase có `<blink>`, `<spacer>`, `<layer>`, `<multicol>` hoặc các thẻ từ thư viện/browser cũ. Không có bảng thay thế một-một cho mọi tag. Xác định chức năng, rồi chọn HTML semantic, CSS hoặc thành phần ứng dụng hiện đại theo nhu cầu.

### 21.5. Nguyên tắc khi không có tương đương semantic trực tiếp

Nếu một phần tử chỉ tồn tại để trình bày, có thể dùng `div`/`span` như container trung tính **khi cần**, sau đó CSS. Nếu có hành vi/ý nghĩa thực, phải chọn phần tử phù hợp; không ép một semantics sai chỉ để có tag “đẹp”.

## 22. Anchor cũ: `name`, liên kết fragment và hành vi điều hướng

Trang cũ có thể dùng:

```html
<a name="chuong-3"></a>
<h2>Chương 3: Biểu mẫu</h2>
```

Bản hiện đại:

```html
<h2 id="chuong-3">Chương 3: Biểu mẫu</h2>
```

Và link:

```html
<a href="#chuong-3">Chuyển tới chương 3</a>
```

### 22.1. Quan trọng nhất: không làm gãy deep link

Nếu ngoài website đã có link `/guide#chuong-3`, khi đổi ID thành `forms` thì link cũ có thể hỏng. Giữ ID cũ nếu không có lý do để đổi, hoặc thiết kế cơ chế chuyển tiếp được kiểm thử.

### 22.2. Một số thuộc tính `name` vẫn còn vai trò khác

`name` trên `input`/`textarea` rất quan trọng cho submission:

```html
<form action="/lien-he" method="post">
  <label for="message">Nội dung</label>
  <textarea id="message" name="message" required></textarea>
  <button type="submit">Gửi</button>
</form>
```

Đừng viết script xóa **mọi** attribute tên `name` chỉ vì đang di trú anchor `a name` cũ.

### 22.3. Link điều hướng và button hành động

Legacy thường có `<a href="#" onclick="save()">Lưu</a>`. Đây không phải một link điều hướng thật. Nếu mục đích là thao tác tại chỗ, dùng button:

```html
<button type="button" id="save-draft">
  Lưu bản nháp
</button>
```

Nếu cần lưu server khi JavaScript không chạy, thiết kế `form method="post" action="/drafts"` làm đường nền thay vì tạo button JS-only không hoạt động.

### 22.4. Không thay URL bằng `javascript:`

`<a href="javascript:...">` tạo phụ thuộc script, có rủi ro bảo mật và không đại diện mục tiêu điều hướng thông thường. Dùng link URL thật để đi tới tài nguyên, button/form cho hành động.

## 23. Những “false friends”: tên trông cũ nhưng không đồng nghĩa lỗi thời

| Phần tử/thuộc tính | Có nên xóa vì “trông cũ” không? | Ý nghĩa cần nhớ |
| --- | --- | --- |
| `b` | Không | Tạo sự chú ý mà không mặc định tăng importance |
| `i` | Không | Alternate voice/term theo ngữ cảnh |
| `u` | Không | Unarticulated annotation; tránh giả link |
| `s` | Không | Không còn chính xác/liên quan; khác `del` |
| `small` | Không | Side comment/fine print |
| `mark` | Không | Highlight phần liên quan |
| `em`/`strong` | Không | Nhấn mạnh/độ quan trọng |
| `code`/`kbd`/`samp`/`var` | Không | Các loại nội dung máy tính |
| `br` | Không | Ngắt dòng có nghĩa |
| `hr` | Không | Ngắt chủ đề |
| `wbr` | Không | Cơ hội ngắt dòng |
| `pre` | Không | Nội dung cần giữ whitespace |
| `table` | Không | Bảng dữ liệu thật |
| `th scope`/`colspan` | Không | Quan hệ bảng/nhóm ô |
| `img alt` | Không | Văn bản thay thế |
| `img width/height` | Không | Kích thước/tỉ lệ ban đầu |
| `input name/type/size` | Không | Dữ liệu/kiểu/kích thước control |
| `ol start` | Không | Giá trị bắt đầu đếm |
| `lang`/`dir` (global attribute) | Không | Ngôn ngữ/hướng chữ |
| `style` (global attribute) | Không, nhưng xét bảo trì | Inline CSS vẫn hợp lệ; thường tách stylesheet cho web |
| `iframe` | Không, khi thật sự nhúng | Embedded content có title/policy/fallback |
| `object` | Không, theo mục đích | Tài nguyên nhúng, không thay applet/plugin đã mất một cách tự động |

### 23.1. Vì sao bảng này quan trọng?

Refactor hàng loạt dựa trên tên thẻ thường gây lỗi âm thầm: xóa `alt` khiến ảnh mất tên; xóa `name` khiến form thiếu trường; xóa `width/height` của ảnh khiến layout shift lớn hơn; đổi `s` thành `del` làm sai ý nghĩa của giá giảm.

### 23.2. Chọn semantics dựa trên nội dung mới nhất

Một thẻ từng được dùng với ý nghĩa khác theo HTML cũ; HTML hiện hành có mô tả mục đích riêng. Khi chuyển đổi, hãy đọc ý định hiện tại của trang, không chỉ áp dụng kiến thức “mọi thẻ style là sai”.

## 24. Ca thực tế: một trang HTML legacy có nhiều lớp sai mục đích

Giả sử đây là code được nhận bàn giao:

```html
<html>
<head>
  <title>Lớp HTML</title>
</head>
<body bgcolor="#ffffff" text="#222222"
      link="#0000ff" vlink="#551a8b">

  <center>
    <font face="Arial" color="navy" size="6">
      Khóa học HTML căn bản
    </font>
  </center>

  <marquee>Đăng ký trước 17:00 ngày 15/01/2027</marquee>

  <table width="100%" cellspacing="8" cellpadding="6">
    <tr>
      <td width="180" valign="top" bgcolor="#eeeeee">
        <font size="4"><b>Danh mục</b></font>
        <br><br>
        <a href="/html/bai-1">Bài 1</a>
        <br>
        <a href="/html/bai-2">Bài 2</a>
      </td>

      <td valign="top">
        <font color="#123366" size="5">
          Cấu trúc HTML
        </font>

        <p align="justify">
          HTML định nghĩa nội dung và mối quan hệ
          giữa các phần tử.
        </p>

        <img
          src="/images/dom.webp"
          align="left"
          hspace="12"
          border="0"
          alt="sơ đồ">

        <p>
          Browser biến source HTML thành DOM.
        </p>

        <br><br>

        <font color="red">
          Câu trả lời sai phải điền lại.
        </font>

        <form action="/bai-tap" method="post">
          <input name="answer" placeholder="Đáp án">
          <input type="submit" value="Gửi">
        </form>

        <p><strike>Buổi trước 18:00</strike>
        Buổi mới 19:00</p>

        <p><a href="#" onclick="goNext()">Bài tiếp</a></p>
      </td>
    </tr>
  </table>
</body>
</html>
```

### 24.1. Các vấn đề phải xác minh

| Vấn đề | Loại lỗi | Nguy cơ |
| --- | --- | --- |
| Không có doctype | Mode/compatibility | Có thể rơi vào quirks mode |
| Không có `lang`/charset | Metadata | Khó xác định ngôn ngữ/mã ký tự |
| `center` và `font` làm heading | Semantics | Không có heading thật |
| `marquee` chứa hạn nộp | Chuyển động/nội dung | Khó đọc, có thể gây vấn đề tiếp cận |
| Table dùng dựng layout | Cấu trúc | Table announcements, DOM order khó quản lý |
| `br` để tạo spacing | Trình bày | Không có nhóm menu đúng |
| `img align/hspace` | Trình bày | Khó responsive |
| `alt="sơ đồ"` | Nội dung thay thế yếu | Không diễn đạt nội dung hình |
| Chỉ màu đỏ cho lỗi | Accessibility | Không biết trường nào lỗi |
| `input` không có `label` | Form | Trường khó nhận diện sau khi nhập |
| `strike` cho giờ cũ | Không rõ semantics | Phải xem là thông tin lỗi thời hay revision |
| `href="#" onclick` | Điều hướng giả | Không đi tới bài nếu JS lỗi |

### 24.2. Không tự suy đoán ý định chưa được xác nhận

“Câu trả lời sai phải điền lại” có thể là thông báo lỗi chung hay lỗi của trường cụ thể? “Buổi trước 18:00” là lịch đã thay đổi hay bản sửa tài liệu? Khi có ý nghĩa nghiệp vụ khác nhau, refactor cần hỏi người sở hữu nội dung hoặc dùng ngữ cảnh/kiểm thử đã có, không tùy tiện gán `role=alert` hay `del`.

### 24.3. Mục tiêu của bản sửa

- Học viên đọc được tiêu đề khóa và các bài.
- Hạn đăng ký không di chuyển.
- Có navigation landmark rõ.
- Nội dung chính có heading.
- Form có label và submit thật.
- Thông báo lỗi có chữ và liên kết khi phù hợp.
- Link bài tiếp có URL thật.
- Ảnh có mô tả phù hợp; nội dung chính vẫn hiểu khi ảnh hỏng.
- CSS mất thì vẫn dùng được.

## 25. Bản HTML hiện đại cho trang legacy ở phần trước

Đây là một phương án **di trú có chủ đích**, không phải chuyển đổi bằng cách đổi tên thẻ hàng loạt. Giả định đã được xác nhận:

- “Khóa học HTML căn bản” là tiêu đề trang.
- “Cấu trúc HTML” là tiêu đề bài hiện tại.
- “Đăng ký trước 17:00” là thông báo hạn, cần luôn đọc được.
- “Buổi trước 18:00, buổi mới 19:00” là thông tin lịch cũ đã không còn áp dụng, **không phải** lịch sử sửa một đoạn văn cần `del`/`ins`.
- Form trả lỗi khi người học gửi thiếu/sai câu trả lời; ví dụ hiển thị một response HTML **sau khi server xác nhận lỗi**, không phải trạng thái chưa từng gửi.
- URL `/html/bai-2` được giả định là đích thật cần triển khai.

### 25.1. `index.html` hoặc HTML response của server

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">

  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Cấu trúc HTML | Khóa HTML căn bản</title>

  <meta
    name="description"
    content="Bài học về cấu trúc HTML và cách browser tạo DOM.">

  <link rel="stylesheet" href="/assets/lesson.css">
</head>

<body>
  <a href="#main" class="skip-link">
    Bỏ qua điều hướng
  </a>

  <header class="site-header">
    <h1>Khóa học HTML căn bản</h1>
  </header>

  <aside class="deadline" aria-labelledby="deadline-title">
    <h2 id="deadline-title">Hạn đăng ký</h2>

    <p>
      Đăng ký trước <strong>17:00 ngày 15/01/2027</strong>
      (UTC+07:00).
    </p>
  </aside>

  <div class="course-layout">
    <main id="main">
      <article aria-labelledby="lesson-title">
        <header>
          <h2 id="lesson-title">Cấu trúc HTML</h2>

          <p>
            HTML định nghĩa nội dung và quan hệ giữa
            các phần tử trong tài liệu.
          </p>
        </header>

        <section aria-labelledby="dom-heading">
          <h3 id="dom-heading">Từ HTML source tới DOM</h3>

          <p>
            Trình duyệt phân tích tài liệu HTML để tạo
            cây DOM dùng cho việc trình bày và tương tác.
          </p>

          <ol>
            <li>Nhận dữ liệu tài liệu HTML.</li>
            <li>Phân tích token và cấu trúc node.</li>
            <li>Tạo cây DOM của tài liệu.</li>
          </ol>

          <figure class="dom-figure">
            <img
              src="/images/dom.webp"
              alt="Sơ đồ cây DOM: html chứa head và body;
                   body chứa main và nav"
              width="960"
              height="540">

            <figcaption>
              Hình minh họa mối quan hệ cha–con của
              các phần tử trong một tài liệu HTML.
            </figcaption>
          </figure>
        </section>

        <section aria-labelledby="schedule-heading">
          <h3 id="schedule-heading">Thông tin buổi học</h3>

          <p>
            <strong>Giờ cũ:</strong>
            <s>18:00</s>.
            <strong>Giờ hiện tại:</strong>
            19:00 (UTC+07:00).
          </p>

          <p>
            Hãy kiểm tra lịch học chính thức trước khi tham gia.
          </p>
        </section>

        <section aria-labelledby="quiz-heading">
          <h3 id="quiz-heading">Tự kiểm tra</h3>

          <p id="quiz-error" class="form-error">
            Chưa thể ghi nhận câu trả lời.
            Vui lòng nhập nội dung trước khi gửi lại.
          </p>

          <form action="/bai-tap" method="post">
            <label for="answer">
              HTML được browser phân tích thành gì?
            </label>

            <input
              id="answer"
              name="answer"
              type="text"
              required
              aria-invalid="true"
              aria-describedby="quiz-error">

            <button type="submit">
              Gửi câu trả lời
            </button>
          </form>
        </section>

        <p>
          <a href="/html/bai-2">
            Đọc bài tiếp theo: Cấu trúc trang
          </a>
        </p>
      </article>
    </main>

    <nav class="course-nav" aria-label="Danh mục học">
      <h2>Danh mục</h2>

      <ul>
        <li><a href="/html/bai-1">Bài 1: HTML cơ bản</a></li>
        <li><a href="/html/bai-2">Bài 2: Cấu trúc trang</a></li>
      </ul>
    </nav>
  </div>

  <footer class="site-footer">
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 25.2. Vì sao dùng `article` và `section`?

`article` phù hợp khi bài học là một đơn vị nội dung có thể hiểu độc lập. Các `section` nhóm những chủ đề có heading riêng (DOM, lịch học, câu hỏi). Nếu sản phẩm không coi bài học là một article độc lập, có thể dùng `main` với các section mà không cần article. **Không coi thứ bậc DOM là mẫu bắt buộc cho mọi trang.**

### 25.3. Hành vi của form là gì khi không có JavaScript?

Form có `action`, `method`, `name`, `label` và submit button; browser có thể gửi request POST tới server. **Server phải triển khai endpoint**, kiểm tra nội dung, xác thực/phân quyền và các biện pháp như CSRF protection khi phù hợp. HTML được cải tiến không tự tạo backend.

### 25.4. Lỗi form chỉ được render khi thật sự có lỗi

Ví dụ hiển thị trạng thái **sau một lần submit không hợp lệ**. Ở lần đầu tải bình thường, server nên bỏ đoạn `quiz-error`, bỏ `aria-invalid="true"` và thuộc tính `aria-describedby` trỏ tới đoạn không tồn tại. Khi có lỗi, server mới render thông báo, trạng thái và giữ dữ liệu không nhạy cảm đã nhập khi có thể.

### 25.5. `s` có thay mọi `strike` trong trang cũ không?

Không. Ở đây giờ cũ được xem là **không còn áp dụng**, nên `s` phù hợp. Nếu bạn đang trình bày lịch sử chỉnh sửa của một tài liệu với dấu thời gian biên tập, có thể chọn `del`/`ins`. Nếu người học chỉ cần biết giờ cũ và mới, ghi nhãn chữ như “Giờ cũ”/“Giờ hiện tại” đủ rõ ngay cả khi style gạch ngang không được trình bày.

### 25.6. Có thể đặt `nav` trước `main` không?

Có, tùy thiết kế và hành vi đọc mong muốn. Ví dụ đặt main trước nav để người đọc vào bài trước danh mục liên quan. Trong trang có thanh điều hướng chính đầu tiên, đặt nav trước main kết hợp skip link cũng hợp lý. Đừng dùng Grid `order` để giấu sự khác biệt giữa visual order và focus order.

### 25.7. Tính chịu lỗi của hình minh họa

Nếu `/images/dom.webp` lỗi, đoạn văn và danh sách ba bước vẫn giải thích cơ chế; `alt` cung cấp mô tả ngắn của sơ đồ. Với hình có dữ liệu phức tạp hơn, cần bản chữ hoặc bảng dữ liệu tương đương chứ không chỉ `alt="Sơ đồ"`.

## 26. CSS của bản mới: trình bày độc lập, không xóa semantics

Tệp `/assets/lesson.css`:

```css
:root {
  color-scheme: light;
}

body {
  max-width: 76rem;
  margin-inline: auto;
  padding: 1rem;

  font: 1rem/1.6 system-ui, sans-serif;
  color: #182431;
  background-color: #fff;
}

.site-header {
  text-align: center;
  padding-block: 1rem;
}

.site-header h1 {
  font-size: clamp(1.8rem, 4vw, 2.5rem);
  line-height: 1.2;
  margin-block: 0.5rem;
}

.deadline {
  border-inline-start: 0.3rem solid #835000;
  color: #242424;
  background-color: #fff4d8;
  padding: 1rem;
  margin-block: 1.25rem;
}

.deadline h2 {
  margin-block-start: 0;
}

.course-layout {
  display: block;
}

.course-nav {
  margin-block-start: 2rem;
}

.dom-figure {
  margin-inline: 0;
}

.dom-figure img {
  display: block;
  max-width: 100%;
  height: auto;
}

.form-error {
  border-inline-start: 0.3rem solid #9e2630;
  padding-inline-start: 0.75rem;
}

label {
  display: block;
  margin-block: 0.5rem;
}

input,
button {
  font: inherit;
}

button {
  padding: 0.5rem 0.9rem;
}

a {
  color: #164a88;
  text-decoration: underline;
}

a:focus-visible,
button:focus-visible,
input:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

@supports (display: grid) {
  @media (min-width: 48rem) {
    .course-layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 15rem;
      gap: 2rem;
    }

    .course-nav {
      margin-block-start: 0;
    }
  }
}

@media (prefers-reduced-motion: reduce) {
  * {
    scroll-behavior: auto;
  }
}
```

### 26.1. Khi CSS không tải

- `h1`, `h2`, `h3` vẫn phản ánh cấu trúc bài học.
- Deadline vẫn là heading + đoạn chữ, không cần nền vàng.
- Link có URL thật, form có label và button submit native.
- `main` đứng trước danh mục trong DOM.
- Danh sách bước là `ol`, không cần CSS counter.
- Thông báo lỗi có chữ, không chỉ border đỏ.
- Ảnh có alt; nội dung bài không chỉ nằm trong ảnh.

### 26.2. Khi chỉ một phần CSS tải

Ví dụ có thể tách phần Grid ở cuối ra `layout.css` nếu hệ thống có nhiều file. Khi file layout lỗi, màn hình trở về luồng một cột. Đừng tách **màu chữ trắng của button** và **nền button** sang hai file phụ thuộc nhau, vì một file lỗi có thể làm text khó đọc.

### 26.3. Không dùng CSS để bảo vệ dữ liệu

Nếu dữ liệu bí mật không được phép cho người chưa đăng nhập, server phải không gửi dữ liệu đó. `display:none` hay class ẩn chỉ là hiển thị, không phải kiểm soát truy cập.

### 26.4. Không bắt buộc font trang trí

`system-ui` có font dự phòng của hệ điều hành. Nếu sử dụng web font, thêm danh sách fallback và kiểm thử tiếng Việt có dấu; trang vẫn phải đọc được khi font URL lỗi.

### 26.5. Khả năng hỗ trợ CSS

`clamp`, `@supports`, Grid và `:focus-visible` cần được thử trên browser mục tiêu. Nếu một thuộc tính không hỗ trợ, bản nền của HTML vẫn phải dùng được. CSS có thể thêm dự phòng `font-size` trước `clamp` khi cần hỗ trợ browser cũ hơn theo ma trận đã xác định.

## 27. Kiểm thử trước/sau: giữ ý nghĩa, không chỉ giữ ảnh chụp

### 27.1. Bảng đối chiếu kết quả mong đợi

| Kiểm tra | Trang legacy thường gặp | Bản mới cần đạt |
| --- | --- | --- |
| Heading trong accessibility tree | `font size` có thể chỉ là text | `h1`/`h2` đúng mục đích |
| Menu | `br` và bảng layout | `nav` + `ul` + link |
| Bài học | Table cell | `main`, `article`/`section` khi phù hợp |
| Cảnh báo | `marquee` | Heading + text tĩnh |
| Màu/size | `font`/`bgcolor` | CSS |
| Ảnh | `align/hspace`, alt yếu | `figure` + alt ý nghĩa + CSS |
| Input | Placeholder là nhãn duy nhất | `label` + `name` + submit |
| Lỗi nhập | Chỉ chữ đỏ | Thông báo chữ, liên kết với input |
| Giờ cũ | `strike` chưa rõ nghĩa | `s` hoặc `del` theo ngữ cảnh |
| Bài tiếp | `href="#" onclick` | `a href` tới URL thật |
| Không có CSS | Table còn layout kỳ lạ | Nội dung đọc theo DOM có nghĩa |
| Không JS | Link giả không hoạt động | Link/form vẫn dùng khi server triển khai |

### 27.2. Test no-JS

Tắt JavaScript, reload. Thử link bài tiếp, mở các trang menu, nhập và gửi form. Nếu backend có endpoint, browser phải gửi request bình thường; không tuyên bố “form hoạt động” chỉ vì input vẫn nhận chữ.

### 27.3. Test no-CSS

Tắt author stylesheet hoặc chặn đúng URL CSS. Đọc từ đầu đến cuối, dùng Tab và Shift+Tab, kiểm tra thứ tự focus, link và label. Khác biệt hình ảnh là bình thường; **mất nội dung và thao tác** mới là lỗi trọng tâm.

### 27.4. Test CSS một phần

Nếu stylesheet chia lớp, chặn từng file. Đặc biệt xem cặp màu foreground/background, focus ring và trạng thái ẩn/hiện. Một trang có đầy đủ CSS có thể tốt nhưng trạng thái CSS nửa chừng lại tệ hơn no-CSS.

### 27.5. Test hình tải lỗi

Chặn URL ảnh minh họa; xác nhận alt và nội dung chữ đủ giải thích ý chính. Không chỉ kiểm tra thấy icon ảnh hỏng rồi ghi Pass.

### 27.6. Test keyboard

Tab tới từng link, input, button; Enter trên link/submit, Space trên button ở điều kiện hỗ trợ thích hợp. Kiểm tra focus visible và thứ tự thao tác có logic.

### 27.7. Test screen reader

Đọc heading theo thứ bậc, landmark, danh sách các bài, nhãn form, thông báo lỗi và nội dung thay thế ảnh. Kiểm tra rằng không còn tiếng ồn do table layout vô nghĩa.

### 27.8. Test mobile/zoom

Phóng to 200–400% và thu viewport. Link và input không bị che/cắt, nội dung một cột vẫn dùng được. Nếu table dữ liệu thật rộng, cung cấp thiết kế responsive mà không phá quan hệ bảng.

## 28. Quy trình di trú từng bước cho dự án thật

Chuyển đổi HTML legacy thường ảnh hưởng CSS, JavaScript, tests, URL và nội dung. Một quy trình có kiểm soát giúp tránh “sửa đúng semantics nhưng làm hỏng chức năng”.

### 28.1. Bước 1 — lập danh sách legacy markup

Tìm các từ khóa nghi vấn trong template/source, ví dụ:

```text
<center>
<font
<basefont
<big>
<tt>
<strike>
<marquee>
<blink>
<frameset>
<frame
<noframes>
<acronym>
<nobr>
<isindex>
<xmp>
<listing>
<plaintext>
align=
bgcolor=
cellpadding=
cellspacing=
valign=
hspace=
vspace=
background=
```

Đây là **danh sách gợi ý để điều tra**, không phải bằng chứng mọi lần xuất hiện đều là lỗi. Cụm “align” có thể xuất hiện trong JavaScript, comments, CSS hoặc text; phải phân tích **cú pháp HTML và ngữ cảnh**.

### 28.2. Bước 2 — phân loại theo vai trò

Ghi cho từng đoạn:

- Nội dung mang ý nghĩa gì?
- Legacy tag/attribute nào chỉ trình bày?
- Có thuộc tính vẫn cần giữ không?
- Thành phần có liên quan CSS/JS selector không?
- Có người dùng/link ngoài đang trỏ vào ID/URL không?
- Có form backend, iframe, media hoặc tính năng cần fallback không?

### 28.3. Bước 3 — tạo baseline sử dụng

Trước khi sửa, kiểm tra:

- URL quan trọng, deep links.
- DOM và thứ tự đọc.
- Form fields và request payload.
- Hành vi keyboard.
- Ảnh/bảng dữ liệu.
- Tính năng khi CSS/JS bị chặn.
- Browser/viewport mục tiêu.

Một trang legacy có thể đã có nhiều vấn đề; baseline ghi lại chúng để phân biệt lỗi cũ và lỗi do refactor tạo ra.

### 28.4. Bước 4 — thay HTML theo semantics trước

Tạo `h1`, `nav`, `main`, `section`, `table` data đúng; sửa label/link/button, giữ name và endpoint. Đừng cùng lúc viết lại toàn bộ màu sắc/layout và semantics nếu không cần; làm nhỏ từng khu vực giúp xác định nguyên nhân lỗi.

### 28.5. Bước 5 — chuyển presentation sang CSS

Thiết kế class có mục đích:

```css
/* Tránh class mô tả vị trí cứng nhắc nếu mục đích thay đổi. */
.lesson-title { ... }
.deadline-notice { ... }
.course-navigation { ... }
.data-table { ... }
```

Class như `left-red-big` có thể phản ánh style tạm, không phải role ổn định. Nhưng không bắt buộc mọi class phải mô tả nghiệp vụ; tổ chức theo hệ thống thiết kế đang dùng miễn rõ ràng và dễ kiểm soát.

### 28.6. Bước 6 — sửa CSS selectors và JavaScript an toàn

Nếu CSS/JS cũ dùng:

```js
document.querySelector("font[size='6']");
```

sau khi đổi thành `h1`, selector này không còn match. Sửa dựa trên vai trò:

```js
document.querySelector(".lesson-title");
```

Trong HTML:

```html
<h1 class="lesson-title">Khóa HTML căn bản</h1>
```

Không nên để hành vi cốt lõi phụ thuộc JavaScript nếu HTML native đã đáp ứng. Kiểm tra các event listeners, class hooks, tests và các script bên thứ ba được cho phép theo dự án.

### 28.7. Bước 7 — kiểm thử hệ thống

Chạy validation markup, smoke tests, form submission, keyboard, screen reader, zoom, image/CSS/JS failure và nhiều browser theo phạm vi. Đối chiếu **ý nghĩa, hành vi và dữ liệu** trước khi xem pixel diff.

### 28.8. Bước 8 — phát hành và theo dõi

Theo dõi lỗi điều hướng, tỉ lệ form completion, console/runtime errors, asset load failure khi có monitoring phù hợp. Không thu mật khẩu/token hoặc dữ liệu cá nhân vào log ngoài chính sách.

## 29. Những rủi ro tương thích khi đổi tag trong codebase đang chạy

### 29.1. CSS selector cũ có thể đổi hành vi

`font[color=red]`, `td:first-child` hoặc `table > tr` có thể đang chọn đúng layout cũ. Khi HTML thay đổi, CSS có thể không còn áp dụng hoặc áp dụng nhầm sang bảng dữ liệu khác.

### 29.2. JavaScript query có thể phụ thuộc cấu trúc cũ

Ví dụ script chọn “ô thứ hai của hàng đầu” để tìm form; khi bỏ layout table, script không còn tìm được. Sửa selector theo ID/class/semantic role phù hợp và kiểm thử sự kiện.

### 29.3. Form serialization không được thay vô ý

Đổi `<input name="answer">` thành `<input id="answer">` mà bỏ `name` sẽ khiến trường không được gửi theo cách cũ. Giữ tên trường, action, method và logic server đã được thống nhất.

### 29.4. URL fragment và bookmark

`<a name="part-2">` có thể là đích của hàng nghìn liên kết bên ngoài. Khi di trú, gán `id="part-2"` trên heading hoặc phần tử phù hợp để giữ fragment.

### 29.5. Nội dung có thể thay thứ tự sau khi bỏ bảng layout

Bảng layout thường trộn sidebar và main theo hàng/cột. Chọn lại thứ tự DOM có nghĩa, sau đó mới đưa Grid vào để đạt bố cục nhìn; không dùng CSS `order` như lớp che DOM sai.

### 29.6. Kiểu mặc định của phần tử semantic mới khác thẻ cũ

`h1` mặc định có margin/font lớn; `button` có style native; `ul` có marker và padding. Khi thay tag, pixel có thể đổi. Sửa trong CSS **không xóa semantics** chỉ vì khác ảnh chụp cũ.

### 29.7. Sửa một trang nhưng tài nguyên chung còn legacy

Template header, footer, menu, form components hoặc CMS renderer có thể tiếp tục sinh `font`/`align`. Bài này chỉ minh họa cách di trú; trong dự án thật cần nguồn sinh HTML, không chỉ HTML sau render.

### 29.8. Đừng đánh mất khả năng in/đọc chậm

Một số người dùng in bài học, đọc offline, tắt CSS hoặc có trình duyệt cũ. HTML semantic giúp giữ nội dung; CSS đẹp không nên là điều kiện tồn tại của chữ.

## 30. Tương thích và progressive enhancement: dùng native trước

Các trang hiện đại có thể dùng JavaScript cho tìm kiếm tức thời, menu, dialog và các tương tác nâng cao. Nhưng quá trình loại HTML legacy không nên thay **mã cũ có đường hoạt động** bằng **một UI chỉ chạy khi JavaScript sẵn sàng**.

### 30.1. Link thật trước, preview sau

```html
<a href="/html/bai-2">
  Đọc bài tiếp theo
</a>
```

Sau đó có thể bổ sung preview nhanh bằng JS nếu có khả năng và nhu cầu. Không biến link thành `<a href="#">` chỉ để gọi handler.

### 30.2. Form hoạt động ở nền

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

JS có thể lọc nhanh trên client, nhưng nếu JS bị lỗi, form vẫn phải gửi GET tới endpoint hoạt động.

### 30.3. Native `details` thay cho nhiều accordion legacy

```html
<details>
  <summary>Giải thích thuật ngữ DOM</summary>
  <p>DOM là cấu trúc node của tài liệu được browser tạo.</p>
</details>
```

Khi browser mục tiêu hỗ trợ `details`, đây thường là cách ít phụ thuộc JS hơn một `div` click handler tự dựng. Vẫn cần kiểm thử keyboard và trường hợp browser chưa hỗ trợ theo ma trận đã chọn.

### 30.4. Đừng ẩn toàn body để tránh flash kiểu mới

Nếu CSS hoặc JS lỗi, `body{display:none}` kèm script mở có thể tạo màn hình trắng. Chấp nhận layout nền đơn giản tốt hơn để người dùng còn đọc nội dung.

### 30.5. Nâng cấp dùng được khi tài nguyên tải chậm

Sơ đồ ảnh có `alt` và bản chữ, web font có fallback, CSS có bố cục một cột trước Grid, link/form dùng native. Đây là cách gắn mục tiêu tương thích HTML với **khả năng chịu lỗi tài nguyên** của học phần WEB_HTML.

## 31. Kiểm tra bằng bàn phím và công nghệ hỗ trợ

### 31.1. Kịch bản bàn phím

1. Tab tới skip link (nếu có).
2. Nhấn Enter để tới vùng chính theo hành vi/browser.
3. Di chuyển giữa các link danh mục.
4. Tab đến label/input/button của form.
5. Nhập bằng keyboard, gửi bằng Enter hoặc Space theo control và browser.
6. Xác định focus ring có hiển thị không.
7. Dùng Shift+Tab quay lại.
8. Tắt CSS và thử lại.
9. Tắt JS và thử link/form native.
10. So thứ tự visual với thứ tự focus.

### 31.2. Kịch bản screen reader

1. Kiểm tra tên tài liệu và ngôn ngữ `lang=vi`.
2. Duyệt headings; phải thấy `h1` thật, không phải font lớn.
3. Duyệt landmarks main/nav.
4. Đọc danh sách bài; các `li` nằm trong `ul`.
5. Đọc mô tả ảnh; nội dung đủ ý nghĩa.
6. Đọc label, trạng thái required và error của input.
7. Duyệt liên kết; tên “Đọc bài tiếp theo” rõ khi tách khỏi ngữ cảnh.
8. Đọc đoạn `s` hay `del` và chữ nhãn xung quanh; không dựa vào việc mọi screen reader tự công bố gạch ngang.
9. Với bảng dữ liệu thật, kiểm tra caption và th/scope.
10. So với trang cũ còn bảng layout để nhận diện tiếng ồn đã được loại bỏ.

### 31.3. Vì sao không chỉ dùng automated accessibility checker?

Checker có thể phát hiện thiếu `alt` hay label nhưng không biết `font size=6` có đáng lẽ là heading hay không; cũng không xác nhận “Bài tiếp” trỏ URL đúng. Cần kết hợp **đánh giá ngữ nghĩa và hành vi người dùng thực**.

### 31.4. Không tự tuyên bố “screen reader luôn đọc đúng”

Browser, hệ điều hành và trình đọc màn hình khác nhau ở cách diễn giải `s`/`del`, `title`, `role` hoặc các trạng thái. Hãy đưa kết luận theo **tổ hợp đã thử** thay vì phán đoán toàn bộ hệ sinh thái.

## 32. HTML email là trường hợp cần phân biệt khỏi web thông thường

Một email client có thể dùng bộ lọc CSS và engine layout khác trang web trong browser. Vì vậy một số template email dùng:

```html
<table
  role="presentation"
  border="0"
  cellspacing="0"
  cellpadding="0"
  width="100%">
  <tr>
    <td
      bgcolor="#ffffff"
      align="center">
      <p>Thông báo bằng chữ</p>
    </td>
  </tr>
</table>
```

Mẫu trên có thể là **quyết định tương thích có chủ đích** trong môi trường HTML email, nơi CSS hiện đại hoặc một số property không được mọi client áp dụng.

### 32.1. Không đánh đồng ngoại lệ với tiêu chuẩn web

Đối với trang web HTML5 hiện đại, nên dùng `main`, `nav`, `section`, form/link semantic và CSS layout thay vì bảng trình bày. Một codebase email cần kiểm tra Gmail, Outlook, Apple Mail và những client mục tiêu để quyết định nơi nào cần thuộc tính legacy.

### 32.2. Bảng trình bày email không phải bảng dữ liệu

Trong email, `role="presentation"` có thể giảm tiếng ồn table semantics khi client giữ lại attribute. Nhưng bảng dữ liệu thật vẫn cần header/scope, và email client có thể xử lý ARIA khác nhau. Không tự động thêm role presentation vào mọi table.

### 32.3. Email có đường chữ và URL độc lập với ảnh

Dù dùng bảng/`bgcolor` vì tương thích client, nội dung chính phải là chữ thật, link `a href` hợp lệ; không đặt thông báo quan trọng vào một banner ảnh rồi hy vọng alt luôn được hiển thị khi client chặn ảnh.

### 32.4. Kết luận chính xác trong báo cáo kỹ thuật

Có thể ghi: “Trong **template email X**, thuộc tính `bgcolor` được giữ có chủ đích sau khi thử trên **client Y/Z**.” Không nên ghi: “`bgcolor` là best practice mặc định của mọi tài liệu HTML hiện đại.”

## 33. Một rubric đánh giá sau di trú

| Mức | Biểu hiện | Hành động |
| --- | --- | --- |
| **P0 — Chặn tác vụ hoặc rủi ro nghiêm trọng** | Form không submit, link chính vô hiệu, dữ liệu bị lộ vì chỉ ẩn bằng CSS | Sửa trước phát hành |
| **P1 — Nội dung/accessibility sai đáng kể** | Heading biến mất, screen reader mất nhãn, layout table làm điều hướng khó, focus không nhìn thấy | Ưu tiên cao |
| **P2 — Tương thích/bố cục làm khó sử dụng** | Mobile tràn ngang, DOM order gây bất tiện, CSS một phần lệch cột | Sửa theo ảnh hưởng thực |
| **P3 — Khác biệt thẩm mỹ** | Font/màu/căn giữa không giống pixel cũ nhưng tác vụ còn tốt | Điều chỉnh sau |

### 33.1. Tiêu chí PASS không chỉ là “validator không báo lỗi”

Một tài liệu có markup conforming vẫn có thể khó dùng: link text mơ hồ, form action sai, ảnh không có bản thay thế đủ nghĩa. Ngược lại, loại bỏ mọi thẻ obsolete trong source nhưng tạo ứng dụng trống khi JS lỗi không phải là cải thiện resilience.

### 33.2. Đánh giá theo tác vụ cốt lõi

Người học có thể:

- Nhận biết đây là khóa/bài gì?
- Tới đúng mục nội dung?
- Đọc được thông báo thời hạn?
- Hiểu sơ đồ DOM ngay cả khi ảnh lỗi?
- Gửi câu trả lời và nhận lỗi?
- Đi tới bài tiếp?
- Sử dụng bàn phím/trình đọc màn hình?

Chỉ đánh dấu PASS khi đã thử đường đi cần thiết trên môi trường mục tiêu.

## 34. Bài tập thực hành

Các bài tập dùng mã và dữ kiện **minh họa**. Hãy ưu tiên giải thích **ý nghĩa** của markup và cách kiểm thử thay vì chỉ cung cấp CSS trông giống trang cũ.

### Bài 1: Phân loại tag

Trong danh sách `center`, `font`, `b`, `i`, `u`, `strike`, `s`, `small`, `mark`, `tt`, `br` và `hr`, phần tử nào là kiểu trình bày obsolete, phần tử nào vẫn có mục đích hợp lệ? Nêu ít nhất ba cặp dễ nhầm.

### Bài 2: Sửa tiêu đề làm bằng `font`

Cho:

```html
<center>
  <font color="blue" size="6">Bài học DOM</font>
</center>
```

Chuyển thành HTML và CSS sao cho trình đọc màn hình nhận biết tiêu đề trang, còn CSS có thể bị chặn mà vẫn đọc được.

### Bài 3: `b` hay `strong`?

Hãy chọn phần tử trong hai ngữ cảnh:

1. “**Cảnh báo:** Không gửi mật khẩu cho người lạ.”
2. “**Từ khóa:** parser, DOM, layout.”

Giải thích tại sao không có quy tắc “mọi `b` đều phải thay bằng `strong`”.

### Bài 4: `i` hay `em`?

Phân biệt cụm *progressive enhancement* là thuật ngữ với câu “Tôi **không** xóa dữ liệu” trong đó từ “không” được nhấn để thay đổi ý của người nói. Viết markup tương ứng.

### Bài 5: `strike`, `s` và `del`

Một trang có:

```html
<strike>Khóa học còn mở đăng ký.</strike>
<p>Đăng ký đã đóng.</p>
```

Và một bản soạn thảo sửa “18:00” thành “19:00”. Chọn `s` hoặc `del`/`ins` theo ngữ cảnh và nêu vai trò của nhãn chữ.

### Bài 6: `tt` đang chứa gì?

Cho ba nội dung trong `<tt>`: `npm run build` là lệnh người dùng gõ; `Build successful` là output; `const result = 1;` là mã nguồn. Chuyển thành markup có ngữ nghĩa thích hợp.

### Bài 7: `align` và `bgcolor`

```html
<body bgcolor="#ffffff" text="#222222">
  <p align="right">Cập nhật ngày 15/12/2026</p>
</body>
```

Chuyển phần trình bày vào CSS mà không thay đổi ý nghĩa paragraph.

### Bài 8: Sửa một bảng dữ liệu

```html
<table cellpadding="8" cellspacing="2" border="1">
  <tr>
    <td>Bài</td>
    <td>Phút</td>
  </tr>
  <tr>
    <td>HTML</td>
    <td>90</td>
  </tr>
</table>
```

Hãy bổ sung `caption`, `th`/`scope` và CSS thay attributes trình bày.

### Bài 9: Bảng layout hay bảng dữ liệu?

Một `table` có hai ô: menu điều hướng và nội dung bài; một `table` khác có cột “Bài” và “Thời lượng”. Bảng nào nên được tái cấu trúc thành `main`/`nav` + CSS Grid? Bảng nào giữ lại? Vì sao `role="presentation"` không phải lời giải cho cả hai?

### Bài 10: Không được xóa nhầm `width`, `height` và `name`

Một script dọn HTML xóa mọi thuộc tính tên `width`, `height`, `name`, `type` và `size`. Hãy nêu ít nhất bốn lỗi có thể gây ra trong `img`, `canvas`, `form`, `input` và `source`.

### Bài 11: Ảnh bên trái có khoảng hở

```html
<img src="/images/dom.webp"
     align="left" hspace="12"
     alt="Sơ đồ">
<p>DOM là biểu diễn cây của tài liệu HTML.</p>
```

Hãy thiết kế lại bằng `figure` hoặc CSS phù hợp, và sửa nội dung thay thế để ảnh lỗi không làm mất thông tin.

### Bài 12: Thay chữ chạy thông báo

```html
<marquee>Hạn nộp bài là 17:00 ngày 15/01/2027</marquee>
```

Hãy tạo HTML semantic, CSS tùy chọn và một lý do không cần animation. Nếu cần animation, nêu điều kiện hỗ trợ người dùng.

### Bài 13: Sửa `frameset`

Một trang có frame trái là menu, frame phải là bài học. Đề xuất tài liệu HTML mới có một `nav` và một `main`, giữ URL bài học và giải thích vì sao `iframe` không nên là thay thế trực tiếp.

### Bài 14: `acronym`, `dir` và `nobr`

Chuyển `<acronym title="Document Object Model">DOM</acronym>`, danh sách `<dir><li>...` và đoạn `<nobr>HTML-2027-S1</nobr>`. Thuộc tính `dir="rtl"` trên một `p` có cần xóa không?

### Bài 15: Hiển thị literal HTML

Chuyển:

```html
<xmp>
<h1>Xin chào</h1>
</xmp>
```

thành mẫu code HTML hợp lệ trong một bài học. Giải thích vì sao phải escape `<` và `>`.

### Bài 16: Deep link cũ

```html
<a name="chuong-5"></a>
<font size="5">Chương 5: Biểu mẫu</font>
```

Nhiều trang ngoài đang dẫn tới `/guide#chuong-5`. Hãy chuyển đổi mà giữ link cũ.

### Bài 17: Link giả và hành động thật

```html
<a href="#" onclick="save()">Lưu bản nháp</a>
<a href="#" onclick="goNext()">Bài tiếp theo</a>
```

Viết phương án HTML-first phù hợp cho hai hành động. Nếu lưu bản nháp phải hoạt động khi JS lỗi, cần gì phía server?

### Bài 18: Chuyển đổi trang không có CSS

Sau khi chuyển `font size=6` thành `h1`, thêm Grid và class màu, tester tắt stylesheet. Những nội dung và hành vi nào cần còn? Liệt kê ít nhất tám mục và mô tả cách thử.

### Bài 19: Quirks mode và compatibility

Một trang cũ không có doctype, dùng `font`/`center` nhưng vẫn hiển thị trong browser. Hãy giải thích:

1. Tại sao vẫn render?
2. Vì sao đó không chứng minh markup phù hợp hiện nay?
3. Thêm `<!doctype html>` có thể tác động gì?
4. Cần kiểm thử gì trước khi đưa vào production?

### Bài 20: Bài tổng hợp — kế hoạch di trú

Bạn được giao nâng cấp một trang có `frameset`, bảng layout, `font`, `marquee`, form thiếu label và link `href="#"`. Hãy lập kế hoạch theo thứ tự, nêu cách bảo vệ URL/`name`/tác vụ cũ, cách kiểm tra accessibility và tiêu chí nghiệm thu để chứng minh thay đổi thực sự tốt hơn.

## 35. Đáp án tham khảo và giải thích

### Đáp án bài 1

Nhóm **obsolete/presentational legacy** gồm `center`, `font`, `strike` và `tt` trong ngữ cảnh HTML mới. Nhóm **vẫn hợp lệ với semantics riêng** gồm `b`, `i`, `u`, `s`, `small`, `mark`, `br` và `hr`.

Các cặp dễ nhầm:

- `strike` cũ không mặc định đồng nghĩa `del`; `s` dùng khi thông tin không còn đúng/liên quan, `del` dùng cho nội dung bị xóa trong bản sửa.
- `b` không tự động đồng nghĩa `strong`: “trông đậm” khác “rất quan trọng”.
- `i` không tự động đồng nghĩa `em`: alternate voice/term khác stress emphasis.
- `u` vẫn có mục đích annotation, không chỉ là một thẻ underline cũ cần cấm.

### Đáp án bài 2

```html
<h1 class="page-title">Bài học DOM</h1>
```

```css
.page-title {
  text-align: center;
  color: #154e90;
  font-size: 2rem;
}
```

Khi CSS không tải, `h1` vẫn là heading và chữ vẫn hiển thị theo UA style. Không dùng `span class="large"` để giả heading.

### Đáp án bài 3

```html
<p>
  <strong>Cảnh báo:</strong>
  Không gửi mật khẩu cho người lạ.
</p>

<p>
  <b>Từ khóa:</b> parser, DOM, layout.
</p>
```

`strong` tăng tầm quan trọng; `b` có thể thu hút chú ý tới nhãn mà không tăng semantic importance. Nếu chỉ muốn đậm về mặt thiết kế, CSS `font-weight` cũng phù hợp.

### Đáp án bài 4

```html
<p>
  <i>Progressive enhancement</i>
  là một thuật ngữ thiết kế web.
</p>

<p>
  Tôi <em>không</em> xóa dữ liệu.
</p>
```

`i` nêu đoạn có giọng/thuật ngữ khác; `em` nhấn thay đổi cách hiểu phát ngôn.

### Đáp án bài 5

Nếu thông báo đã không còn đúng:

```html
<p>
  <s>Khóa học còn mở đăng ký.</s>
  Đăng ký đã đóng.
</p>
```

Nếu đang biểu diễn nội dung sửa của một tài liệu:

```html
<p>
  Giờ học:
  <del>18:00</del>
  <ins>19:00</ins>
</p>
```

Những thông tin quan trọng nên có chữ “Giờ cũ” và “Giờ mới” để người dùng không phải suy từ kiểu gạch ngang hay cách screen reader có/không công bố `del`.

### Đáp án bài 6

```html
<p>Chạy lệnh <kbd>npm run build</kbd>.</p>
<p>Kết quả: <samp>Build successful</samp>.</p>
<p>Mã ví dụ: <code>const result = 1;</code></p>
```

Nếu biến được nhắc như tên biến trong giải thích, có thể dùng `var`. CSS monospace chỉ là phần trình bày thêm.

### Đáp án bài 7

```html
<body class="lesson-page">
  <p class="updated">Cập nhật ngày 15/12/2026</p>
</body>
```

```css
.lesson-page {
  background-color: #fff;
  color: #222;
}

.updated {
  text-align: end;
}
```

Lưu ý `text-align:end` phụ thuộc writing direction; nếu thiết kế bắt buộc phải căn phải vật lý thì đánh giá ngôn ngữ/hướng viết trước.

### Đáp án bài 8

```html
<table class="lesson-table">
  <caption>Thời lượng của các bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Phút</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>90</td>
    </tr>
  </tbody>
</table>
```

```css
.lesson-table {
  border-collapse: separate;
  border-spacing: 2px;
}

.lesson-table th,
.lesson-table td {
  padding: 8px;
  border: 1px solid currentColor;
}
```

`caption`/`th` giúp công nghệ hỗ trợ hiểu dữ liệu; CSS chỉ thay khoảng cách và viền. Với bảng rộng, thêm giải pháp responsive không phá nghĩa.

### Đáp án bài 9

Bảng menu/content là **layout table**, nên thay bằng vùng semantic `nav`/`main` và CSS Grid/Flex. Bảng “Bài/Thời lượng” là bảng dữ liệu, giữ `table`, caption và headers. `role="presentation"` trên data table sẽ xóa ngữ nghĩa cần thiết; trên layout table có thể là giải pháp chuyển tiếp nhưng không tự tạo landmark hoặc thứ tự DOM tối ưu.

### Đáp án bài 10

Tác hại có thể gồm:

1. Xóa `width/height` trên `img` làm mất thông tin tỉ lệ, gây layout shift khi ảnh tải.
2. Xóa `width/height` trên `canvas` làm thay đổi kích thước drawing buffer/coordinate system mặc định.
3. Xóa `name` khỏi input/textarea khiến giá trị không đi vào dữ liệu submit đúng cách.
4. Xóa `type="submit"` của button có thể đổi hành vi nếu context khác; `type` của `input` quyết định loại control.
5. Xóa `type` trên `source` có thể ảnh hưởng khả năng browser lựa chọn media.
6. Xóa `size` trên input làm thay đổi chiều rộng native và có thể phá bố cục/hướng dẫn.

Bài học: kiểm tra **phần tử + thuộc tính + mục đích**, không xóa theo tên attribute toàn cục.

### Đáp án bài 11

```html
<figure class="dom-figure">
  <img
    src="/images/dom.webp"
    alt="Cây DOM gồm html chứa head và body"
    width="960"
    height="540">
  <figcaption>
    HTML được browser phân tích thành cấu trúc node DOM.
  </figcaption>
</figure>

<p>
  DOM biểu diễn quan hệ cha–con giữa các node.
</p>
```

```css
.dom-figure {
  max-width: 40rem;
  margin-inline: 0;
}

.dom-figure img {
  max-width: 100%;
  height: auto;
}
```

Nếu thật sự cần text wrap quanh ảnh, dùng float với margin có thử nghiệm phù hợp. Không bắt buộc giữ `align=left` nếu thiết kế mới dùng hình riêng.

### Đáp án bài 12

```html
<aside class="deadline" aria-labelledby="deadline">
  <h2 id="deadline">Thông báo hạn nộp</h2>
  <p>
    Hạn nộp bài là <strong>17:00 ngày 15/01/2027</strong>.
  </p>
</aside>
```

```css
.deadline {
  padding: 1rem;
  border-inline-start: 0.3rem solid currentColor;
  background-color: #fff7d6;
  color: #222;
}
```

Thông báo ngắn không cần chuyển động. Animation nếu có phải không gây phụ thuộc để đọc nội dung, cần cân nhắc giảm chuyển động, dừng/tạm dừng và accessibility.

### Đáp án bài 13

```html
<a href="#main">Bỏ qua điều hướng</a>

<nav aria-label="Danh mục">
  <a href="/html/bai-1">Bài 1</a>
  <a href="/html/bai-2">Bài 2</a>
</nav>

<main id="main">
  <h1>Bài học hiện tại</h1>
  <p>Nội dung bài học.</p>
</main>
```

CSS chia cột là enhancement; link và nội dung vẫn dùng khi stylesheet lỗi. `iframe` phù hợp nhúng tài liệu riêng khi thật sự cần, không là cấu trúc mặc định thay toàn bộ frameset. Phải kiểm tra các link `target`/`parent.frames`/history của code cũ trước khi bỏ.

### Đáp án bài 14

```html
<p>
  <abbr title="Document Object Model">DOM</abbr>
  là cấu trúc node của tài liệu.
</p>

<ul>
  <li>Tài liệu</li>
  <li>Biểu mẫu</li>
</ul>

<span class="code">HTML-2027-S1</span>
```

```css
.code {
  white-space: nowrap;
}
```

`dir="rtl"` là global directionality attribute **vẫn hợp lệ**, không xóa. Với mã dài, `nowrap` có thể gây tràn; cân nhắc wrap hoặc `wbr` đúng vị trí.

### Đáp án bài 15

Trong **HTML source thực**:

```html
<pre><code>&lt;h1&gt;Xin chào&lt;/h1&gt;</code></pre>
```

`&lt;` và `&gt;` giúp browser hiển thị literal dấu góc thay vì parse nó thành phần tử `h1` thật. Nếu mã được sinh động từ dữ liệu không tin cậy, phải escape theo ngữ cảnh output để ngăn injection.

### Đáp án bài 16

```html
<h2 id="chuong-5">Chương 5: Biểu mẫu</h2>
```

Giữ nguyên ID `chuong-5` để `/guide#chuong-5` còn đích. Không biến `name` của form thành mục tiêu xóa toàn cục.

### Đáp án bài 17

Nếu lưu bản nháp là thao tác POST cần đường nền:

```html
<form action="/ban-nhap" method="post">
  <label for="draft">Nội dung</label>
  <textarea id="draft" name="draft"></textarea>
  <button type="submit">Lưu bản nháp</button>
</form>
```

Đi tới bài tiếp:

```html
<a href="/html/bai-tiep">Bài tiếp theo</a>
```

Server phải có endpoint POST xử lý dữ liệu, xác thực và CSRF/đảm bảo không lưu trùng khi phù hợp. Nếu JS bổ sung autosave, phải phân biệt bản nháp cục bộ với dữ liệu server đã xác nhận.

### Đáp án bài 18

Tối thiểu thử: heading thật; thứ tự nội dung; nav/link URL; danh sách; bảng dữ liệu; alt/bản chữ ảnh; label; form submit; thông báo lỗi; giờ/hạn nộp; skip link; focus keyboard. Chặn CSS rồi đọc tuyến tính, Tab/Enter, gửi form; chặn JS và ảnh riêng để phân biệt nguyên nhân. Không yêu cầu giao diện mất CSS phải giống pixel bản full CSS.

### Đáp án bài 19

Browser có cơ chế parse/hiển thị tương thích nên `font`/`center` vẫn có thể render. Điều đó không chứng minh author markup conforming. Doctype hiện đại có thể chuyển tài liệu từ quirks mode sang standards mode và thay cách layout, nên cần so sánh Computed/CSS, test mobile/zoom, DOM, form, link, keyboard và screen reader; đồng thời chạy validator và xác minh nội dung không thay đổi ngoài ý muốn.

### Đáp án bài 20

Một kế hoạch hợp lý:

1. Kiểm kê legacy tags/attributes và URL/selector/scripts liên quan.
2. Xác nhận nội dung và tác vụ cốt lõi với chủ sở hữu bài học.
3. Ghi baseline source/DOM, URL fragments, hành vi form và khả năng sử dụng.
4. Tạo tài liệu HTML có doctype, lang, charset, viewport.
5. Thay frameset bằng page shell có nav/main; giữ URL đích và xử lý frame target cũ.
6. Thay bảng layout bằng landmark + CSS layout nhưng giữ data tables thật.
7. Chuyển `font`/`bgcolor`/`align` sang CSS; dùng heading/strong/em khi đúng nghĩa.
8. Thay marquee bằng thông báo tĩnh có heading và chữ.
9. Gắn label/name/submit cho form; giữ method/action và backend validation.
10. Thay link `href="#"` bằng URL thật hoặc button/form đúng chức năng.
11. Sửa CSS/JS selectors và test automation phụ thuộc DOM cũ.
12. Kiểm thử no-CSS/no-JS/images-off, focus, screen reader, zoom, multiple browsers.
13. Chạy validator và kiểm tra quirks mode, nhưng không lấy “validator sạch” làm nghiệm thu duy nhất.
14. Phát hành có theo dõi và chuẩn bị rollback khi tác vụ chính gặp lỗi.

Phải sửa trước khi phát hành nếu liên kết chính gãy, form không gửi, heading/label quan trọng mất hoặc nội dung chỉ xuất hiện qua tài nguyên nâng cao.

## 36. Checklist rà soát một trang HTML legacy

1. **Scope:** đã xác định đây là web thông thường hay HTML email?
2. **Ngôn ngữ:** `lang` đúng nội dung?
3. **Doctype:** có `<!doctype html>` phù hợp?
4. **Charset:** khai báo UTF-8 và response phù hợp?
5. **Heading:** dùng `h1`–`h6` theo cấu trúc, không giả bằng `font`?
6. **Landmark:** `main`/`nav`/`header`/`footer` dùng đúng vai trò?
7. **Semantics:** quyết định theo ý nghĩa chứ không chỉ kiểu hiển thị?
8. **`center`:** chuyển căn chỉnh vào CSS theo mục đích?
9. **`font`:** đã tách màu, face và size khỏi nội dung?
10. **`basefont`:** đã thay bằng typography CSS khi phù hợp?
11. **`big`:** đã xác định đây là heading, nhấn mạnh hay chỉ chữ lớn?
12. **`tt`:** đã phân biệt `code`/`kbd`/`samp`/`var`?
13. **`strike`:** đã chọn `s` hay `del` theo nghĩa?
14. **`b`:** không tự động đổi toàn bộ sang `strong`?
15. **`i`:** không tự động đổi toàn bộ sang `em`?
16. **`u`:** không xóa annotation hợp lệ hoặc tạo link giả?
17. **`small`:** không gọi sai là obsolete?
18. **`mark`:** giữ semantics đánh dấu nội dung liên quan?
19. **`br`:** chỉ dùng cho ngắt dòng có nghĩa?
20. **`hr`:** chỉ dùng cho thematic break?
21. **`align`:** đã chuyển căn chữ/khối đúng cách?
22. **`bgcolor`:** đã có background-color và cặp màu có tương phản?
23. **`body link/vlink`:** đã chuyển sang CSS link states hợp lý?
24. **`img hspace/vspace`:** đã thay bằng margin/layout thích hợp?
25. **`img border`:** đã chuyển kiểu viền sang CSS khi cần?
26. **`img alt`:** giữ và viết alt đúng vai trò?
27. **`img width/height`:** không xóa máy móc thông tin tỉ lệ?
28. **Ảnh phức tạp:** có bản chữ/bảng dữ liệu?
29. **`cellpadding`:** đã xem xét padding trên cells?
30. **`cellspacing`:** đã xét `border-spacing`/`border-collapse`?
31. **Table presentation:** không gọi mọi `table` là lỗi thời?
32. **Data table:** có caption, th/scope và quan hệ dữ liệu?
33. **Layout table:** đã cân nhắc thay bằng main/nav và CSS?
34. **`colspan/rowspan`:** không xóa khi còn cần cho cấu trúc bảng?
35. **`marquee`:** đã biến nội dung quan trọng thành text tĩnh?
36. **`blink`:** tránh dùng nhấp nháy không cần thiết?
37. **`frameset`:** đã có kiến trúc điều hướng/URL mới?
38. **`iframe`:** chỉ dùng khi thật sự nhúng và có title/fallback?
39. **Frame target:** link/history/bookmark không bị gãy?
40. **`acronym`:** đã dùng `abbr` hoặc giải thích bằng chữ?
41. **`dir` element:** không nhầm với global `dir` attribute?
42. **`nobr`:** đã xem wrap/overflow ở màn hình hẹp?
43. **`wbr`:** không xóa cơ hội ngắt dòng hợp lệ?
44. **`xmp/listing`:** đã dùng `pre`/`code` có escape?
45. **`plaintext`:** không để parser nuốt phần HTML sau?
46. **`isindex`:** thay bằng form có endpoint hoạt động?
47. **`applet`:** đã thiết kế lại chức năng, không chỉ đổi thành object?
48. **`bgsound`:** không tự phát âm thanh thay vì controls?
49. **Anchor fragment:** giữ `id` của deep links?
50. **Form `name`:** không xóa mất payload submit?
51. **Input `type/size`:** không lầm với `font size` legacy?
52. **Link:** dùng URL thật để điều hướng?
53. **Button:** dùng control native cho hành động?
54. **Form:** có label, action, method, submit?
55. **Server:** kiểm tra dữ liệu, quyền và CSRF phù hợp?
56. **Errors:** thông báo bằng chữ, không chỉ màu?
57. **CSS:** không chứa thông tin cốt lõi trong generated content?
58. **No-CSS:** thứ tự DOM và nội dung còn nghĩa?
59. **No-JS:** link/form nền còn hoàn tất tác vụ?
60. **Images-off:** mô tả/bản chữ còn đủ?
61. **Partial CSS:** không tạo chữ trắng/nền trắng hoặc mất focus?
62. **Mobile/zoom:** không cắt text/form ở viewport hẹp?
63. **Keyboard:** Tab/Shift+Tab/Enter/Space hoạt động theo control?
64. **Screen reader:** heading/landmark/link/label/table đúng?
65. **Parser mode:** kiểm tra no-quirks/quirks khi đổi doctype?
66. **Validator:** nhận diện obsolete/non-conforming đúng ngữ cảnh?
67. **DevTools:** đối chiếu source với DOM và Computed CSS?
68. **Selector:** CSS/JS/test hooks đã cập nhật sau đổi tag?
69. **URLs:** deep links, anchors, target và history không gãy?
70. **Release:** lỗi chặn tác vụ/accessibility đã được xử lý trước phát hành?

## 37. Tài liệu tham khảo

Các tài liệu dưới đây là nguồn để kiểm tra khi cần xác nhận trạng thái phần tử/thuộc tính trong phiên bản HTML và browser mục tiêu.

- **WHATWG HTML Living Standard — Semantics:** https://html.spec.whatwg.org/multipage/semantics.html
- **WHATWG HTML Living Standard — Obsolete features:** https://html.spec.whatwg.org/multipage/obsolete.html
- **WHATWG HTML Living Standard — Tables:** https://html.spec.whatwg.org/multipage/tables.html
- **WHATWG HTML Living Standard — Forms:** https://html.spec.whatwg.org/multipage/forms.html
- **WHATWG HTML Living Standard — Parsing HTML documents:** https://html.spec.whatwg.org/multipage/parsing.html
- **Nu HTML Checker:** https://validator.w3.org/nu/
- **MDN — HTML elements reference:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements
- **MDN — HTML attributes reference:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes
- **MDN — HTML deprecated/obsolete features:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/font
- **MDN — `b` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/b
- **MDN — `i` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/i
- **MDN — `u` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/u
- **MDN — `s` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/s
- **MDN — `del` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/del
- **MDN — `img` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img
- **MDN — CSS text-align:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/text-align
- **MDN — CSS border-spacing:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/border-spacing
- **MDN — Quirks Mode and Standards Mode:** https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Quirks_mode_and_standards_mode
- **W3C WAI — HTML accessibility:** https://www.w3.org/WAI/tutorials/
- **W3C WAI — Images:** https://www.w3.org/WAI/tutorials/images/
- **W3C WAI — Tables:** https://www.w3.org/WAI/tutorials/tables/
- **W3C WAI — Forms:** https://www.w3.org/WAI/tutorials/forms/
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/

Lưu ý: HTML Living Standard và mức hỗ trợ trình duyệt có thể tiến triển. Một số thuộc tính đã thay đổi trạng thái giữa các thế hệ chuẩn; khi đưa ra quyết định cho một sản phẩm cụ thể, đối chiếu **đúng phần tử, đúng thuộc tính và ngữ cảnh sử dụng** thay vì dựa vào một danh sách “HTML5 deprecated” không rõ phiên bản. Những URL, tên file, endpoint và số liệu trong bài là ví dụ giáo dục; hệ thống thật phải cung cấp tài nguyên/đường dẫn và kiểm thử trước khi vận hành.

## 38. Tổng kết: đổi cách biểu diễn, không đánh mất ý nghĩa

Hãy ghi nhớ bốn nguyên tắc:

1. **Không gọi mọi tag trông cũ là obsolete.** `b`, `i`, `u`, `s`, `small`, `mark`, `br` và `hr` vẫn có semantics hợp lệ; `img width/height` và `input name/type` cũng có mục đích riêng.
2. **Đừng thay trình bày bằng semantics sai.** `font size=6` có thể là heading, cũng có thể chỉ là một số được làm lớn. Đọc mục đích trước khi chọn `h2`, `strong` hay `p` với class.
3. **Giữ nội dung và tác vụ trong HTML.** Chuyển `center`/`font`/`align`/`bgcolor` sang CSS khi phù hợp; thay `marquee` bằng thông báo tĩnh; đổi `frameset`/layout table thành kiến trúc có landmark, link và bảng dữ liệu đúng vai trò.
4. **Kiểm thử cả khả năng chịu lỗi và hồi quy.** Một bản refactor tốt phải giữ URL, ID, form payload, keyboard, screen reader, nội dung khi CSS/JS/ảnh lỗi và mức độ dễ đọc trên thiết bị thật. Browser vẫn render source cũ không phải chứng nhận tương thích; validator sạch cũng chưa đủ để chứng minh người dùng hoàn thành tác vụ.

Khi gặp HTML trình bày lỗi thời, câu hỏi tốt nhất không phải **“thẻ mới nào có cùng hình dáng?”** mà là **“nội dung này có ý nghĩa và tác vụ gì, và phần nào chỉ là cách vẽ?”**. Trả lời đúng câu hỏi đó sẽ giúp tài liệu HTML dễ tiếp cận, duy trì được cấu trúc DOM và tiếp tục có ích khi stylesheet, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.
