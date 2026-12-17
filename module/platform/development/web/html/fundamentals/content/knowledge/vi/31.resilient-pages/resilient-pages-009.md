# Đánh giá trải nghiệm khi CSS không tải hoặc chỉ tải một phần

Một trang học HTML trông hoàn chỉnh trong môi trường phát triển: menu nằm ngang, biểu mẫu được căn thành hai cột, nút có màu thương hiệu và thông báo lỗi nổi bật. Nhưng khi stylesheet không tải, người dùng thấy trang gần như không có kiểu dáng. Khi **chỉ một phần CSS** hoạt động, tình huống còn khó đoán hơn: nút có chữ trắng nhưng nền xanh biến mất, một panel bị ẩn vì CSS nền vẫn còn nhưng CSS mở panel không được tải, hoặc CSS thay thứ tự card trong khi trình tự đọc bằng bàn phím đi theo DOM khác.

Một trang chịu lỗi không nhất thiết **đẹp như bản thiết kế cuối** khi CSS hỏng. Nó phải giữ được điều quan trọng hơn: **nội dung có thể đọc, cấu trúc có thể hiểu và tác vụ cốt lõi có thể hoàn thành**.

Ví dụ không phụ thuộc vào CSS:

```html
<main>
  <h1>Học cấu trúc HTML</h1>
  <p>
    Nội dung chính và liên kết bài tiếp theo vẫn hiện
    ngay cả khi stylesheet không tải.
  </p>

  <a href="/html/bai-tiep">Đọc bài tiếp theo</a>

  <form action="/tim-kiem" method="get">
    <label for="q">Tìm bài học</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</main>
```

Trình duyệt có **user-agent stylesheet** và hành vi mặc định cho nhiều phần tử. Nếu CSS do website cung cấp không sẵn có, heading, link, label, input và button vẫn có ý nghĩa riêng, dù hình thức thay đổi.

Bài này thuộc chương **Trang chịu lỗi**, học phần **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi. Chủ đề trực tiếp là **đánh giá trải nghiệm khi CSS không tải hoặc chỉ tải một phần**, không phải tìm cách đạt pixel-perfect layout trong mọi điều kiện.

> **Tiêu chuẩn đánh giá:** Khi bỏ CSS, người dùng còn hiểu trang nói gì không? Khi chỉ một stylesheet hoặc nhóm quy tắc hoạt động, có xuất hiện trạng thái **khó đọc, khó thao tác hoặc gây hiểu lầm** nào không? Hãy kiểm tra bằng tác vụ thực, không chỉ nhìn một ảnh chụp giao diện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt không có author CSS, CSS tải chậm, chỉ một stylesheet lỗi, CSS bị chặn theo policy và quy tắc CSS bị parser bỏ qua.
2. Giải thích tại sao “tắt CSS” không đồng nghĩa browser không còn bất kỳ kiểu dáng nào.
3. Xác định nội dung và thao tác **cốt lõi** cần được bảo toàn khi CSS không sẵn có.
4. Đánh giá heading, landmark, danh sách, bảng, link và form ở dạng HTML thuần.
5. Chỉ ra rủi ro của việc dùng CSS `order`, `grid-area` hoặc positioning để “sửa” một DOM có thứ tự sai.
6. Phân biệt `hidden`, `display: none`, `visibility: hidden`, `opacity: 0` và trạng thái mà JavaScript quản lý.
7. Tránh tạo thông tin quan trọng chỉ bằng `::before`, `::after`, background image hoặc icon font.
8. Thiết kế màu chữ và nền chống tình trạng **stylesheet tải một phần**.
9. Đặt font fallback và kiểm tra độ dễ đọc khi web font hoặc CSS font bị lỗi.
10. Dùng khai báo CSS nền trước enhancement như Grid, custom property, media query và `@supports`.
11. Phát hiện chuỗi phụ thuộc CSS qua `@import`, CSS chunk, CSS-in-JS và những thành phần được tải có điều kiện.
12. Giải thích `rel="stylesheet"`, `media`, `rel="preload"` và các trường hợp stylesheet không được áp dụng.
13. Sử dụng DevTools Network, Console và Rendering để tái hiện nhiều dạng lỗi CSS.
14. Thiết kế kiểm thử bàn phím, focus, zoom, forced colors, reduced motion và screen reader.
15. Phân loại lỗi: chỉ thẩm mỹ, ảnh hưởng khả năng đọc hay chặn tác vụ.
16. Viết một tài liệu HTML có nội dung và form hoạt động khi CSS/JS đều thất bại.
17. Lập báo cáo before/after có bằng chứng về hành vi, không chỉ “CSS đã tải”.
18. Hoàn thành các bài tập có đáp án về đánh giá trang chịu lỗi.

## 2. “Không tải CSS” và “chỉ tải một phần” nghĩa là gì?

Từ “CSS hỏng” có thể mô tả nhiều tình huống khác nhau.

| Tình huống | Ví dụ | Điều browser có thể làm |
| --- | --- | --- |
| Không có author CSS | `/assets/site.css` trả 404 | Áp dụng user-agent styles và mọi CSS khác còn hợp lệ |
| Chỉ một file lỗi | `base.css` tải, `components.css` lỗi | Phần quy tắc từ base còn, component có thể về mặc định |
| CSS tới chậm | Network throttling khiến stylesheet đợi lâu | Browser có thể trì hoãn render hoặc hiển thị sau khi CSS sẵn sàng |
| Quy tắc không hỗ trợ | Browser không hiểu một thuộc tính | Bỏ qua khai báo không hợp lệ/không hỗ trợ theo cơ chế CSS |
| `@import` lỗi | `site.css` có import đến file 404 | Những quy tắc còn hợp lệ/khác vẫn có thể áp dụng |
| Điều kiện CSS không khớp | `media="print"` trong lúc xem màn hình | Stylesheet không áp dụng cho media hiện tại theo quy tắc |
| CSS bị CSP chặn | Chính sách `style-src` ngăn tải/inline style | Quy tắc bị chặn không được áp dụng |
| CSS do JS thêm không tới | Dynamic chunk hoặc JS exception | Giao diện chỉ có CSS đã sẵn có |
| Mạng ngắt giữa response | CSS chưa nhận đủ byte | Kết quả tùy fetch, parser và browser; không được giả định mọi quy tắc đầu tệp đều được áp dụng |
| Browser extension/user override | Chặn stylesheet hoặc thay màu | Giao diện có thể khác môi trường phát triển |

### 2.1. Điểm cần phân biệt về “chỉ tải một phần”

Ở cấp trang, “CSS một phần” thường có nghĩa **một số stylesheet hoặc nhóm quy tắc áp dụng, số khác không**.

Không nên tự khẳng định rằng nếu CSS bị cắt giữa đường truyền thì browser chắc chắn áp dụng “nửa đầu file”. Cách browser xử lý response lỗi, streaming, parse và commit có các điều kiện riêng. Muốn kiểm thử có kiểm soát, nên **chặn một file cụ thể**, **làm lỗi một `@import`**, hoặc **tạo quy tắc không hỗ trợ** thay vì dựa vào một mạng ngắt ngẫu nhiên.

### 2.2. Một file CSS trả 200 chưa chắc đã áp dụng

Hãy kiểm tra:

- `Content-Type` có phù hợp và browser có áp dụng quy tắc MIME không?
- Có bị CSP từ chối không?
- Media query của `link` có phù hợp không?
- Có thuộc tính `disabled` hoặc script thay trạng thái không?
- CSS parser có bỏ qua một khai báo không hợp lệ không?
- Cascade, specificity hoặc `@layer` có khiến quy tắc bị ghi đè không?
- Shadow DOM/constructable stylesheet có nằm ở đúng scope không?

**Request thành công** và **kiểu dáng thực tế được áp dụng** là hai chuyện khác nhau.

## 3. Khi bỏ author CSS, trình duyệt không trở thành màn hình chữ trần

Trình duyệt có quy tắc mặc định cho phần tử HTML, ví dụ:

- `h1` thường được trình bày như heading lớn hơn đoạn văn.
- `p` là khối với khoảng cách mặc định tùy browser.
- `ul`/`ol` có marker và khoảng lùi.
- `a href` có kiểu biểu thị liên kết và thường hỗ trợ focus/keyboard.
- `button`, `input`, `select` có giao diện và hành vi native.
- `details`/`summary` cho phép mở/đóng khi browser hỗ trợ.

Đây là **user-agent styles**, không phải bảo đảm pixel tuyệt đối. Người dùng có thể có user styles, cài đặt accessibility, zoom, forced colors hoặc stylesheet tùy chỉnh.

### 3.1. Ba nguồn kiểu dáng cần nhớ

Theo cascade, có nhiều nguồn và quy tắc ưu tiên; nói gọn:

1. **User-agent styles:** giá trị nền do browser cung cấp.
2. **User styles/preferences:** kiểu hoặc thiết lập của người dùng khi có.
3. **Author styles:** stylesheet, `style` và inline style do website cung cấp.

Việc tắt **author styles** không nhất thiết loại bỏ UA/user styles. Và chặn một file CSS trong Network cũng **không tự tắt** các quy tắc author CSS khác trong `<style>` hoặc `style=""`.

### 3.2. Phân biệt các chế độ thử

| Cách thử | Đúng câu hỏi nào? | Giới hạn |
| --- | --- | --- |
| Tắt author CSS | Trang còn dùng được khi không có thiết kế do website? | Không tái hiện chính xác mỗi loại lỗi mạng |
| Chặn `site.css` trong Network | Nếu một URL stylesheet thất bại? | Các nguồn CSS khác vẫn còn |
| Chặn `components.css` | Khi component chunk không tải? | Không cho thấy toàn bộ tác động nếu JS cũng fail |
| Throttle CSS chậm | Trong lúc chờ stylesheet, trang phản hồi ra sao? | Browser có thể trì hoãn paint, không phải lúc nào có “nháy unstyled” |
| Loại một quy tắc trong DevTools | Nếu thuộc tính/layout feature không được hỗ trợ? | Không thay thế kiểm thử browser thật |
| Bật forced colors | Trang có giữ thông tin/ranh giới và focus trong chế độ tương phản đặc biệt? | Không giống CSS 404 |

### 3.3. Không coi “trang trông đơn giản” là lỗi

Với CSS tắt, link màu mặc định và input vuông góc là bình thường. Lỗi đáng chú ý là **không thể biết link nào để bấm**, **không đọc được thứ tự**, **không nhập được dữ liệu**, hoặc **nội dung quan trọng bị mất**.

## 4. Tạo “hợp đồng nền” để biết phải kiểm tra gì

Trước khi kiểm thử, xác định người dùng phải hoàn thành tác vụ nào.

Ví dụ trang học HTML:

| Tác vụ | Điều cần được bảo toàn |
| --- | --- |
| Hiểu tên và mục tiêu bài | `title`, `h1`, mô tả và heading có nghĩa |
| Chuyển sang mục học khác | `nav` và `a href` thật |
| Đọc ví dụ code | `pre`/`code`, đoạn văn giải thích theo thứ tự |
| Đọc bảng so sánh | `table`, `caption`, `th scope` |
| Gửi câu trả lời | `form action method`, `label`, `name`, submit |
| Biết dữ liệu sai | Thông báo lỗi chữ và liên kết tới trường lỗi |
| Mở hướng dẫn thêm | `details` hoặc link tới trang đầy đủ |
| Hiểu biểu đồ | Alt, tóm tắt, bảng dữ liệu/bản chữ |
| Tác vụ không cần thiết | Animation, icon trang trí có thể mất mà không chặn mục tiêu |

### 4.1. Mẫu tiêu chí nghiệm thu

> Khi mọi author stylesheet của trang bị vô hiệu, người học vẫn đọc được bài, di chuyển giữa các mục, nhận biết trường biểu mẫu, gửi form tới server và hiểu lỗi nhập liệu. Khi một stylesheet riêng bị chặn, nội dung không biến mất, nút vẫn có nhãn và độ tương phản không bị mất nghiêm trọng.

### 4.2. Tiêu chí không nên dùng một mình

- “Không có lỗi trong Console.”
- “Tổng số request CSS bằng 0.”
- “Lighthouse vẫn có điểm tốt.”
- “Ảnh chụp nhìn cũng ổn.”

Những chỉ dấu này không thay việc kiểm tra **người dùng thực hiện được gì**.

## 5. Tài liệu HTML nền: ngữ nghĩa trước layout

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cấu trúc tài liệu HTML | WEB_HTML</title>
</head>
<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng bài học">
      <a href="/html">Danh sách bài</a>
      <a href="/html/ve-cau-truc">Cấu trúc</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main id="main">
    <h1>Cấu trúc tài liệu HTML</h1>

    <p>
      HTML xác định ý nghĩa và quan hệ nội dung,
      CSS cải thiện cách trình bày.
    </p>

    <section aria-labelledby="parts">
      <h2 id="parts">Các vùng chính</h2>
      <ol>
        <li>Header mô tả đầu trang hoặc vùng.</li>
        <li>Main chứa nội dung chính của tài liệu.</li>
        <li>Footer cung cấp thông tin cuối trang.</li>
      </ol>
    </section>

    <p>
      <a href="/html/bai-tiep">Đọc bài tiếp theo</a>
    </p>
  </main>

  <footer>
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 5.1. Những điều vẫn còn khi không có CSS

- `lang="vi"` cho biết ngôn ngữ tài liệu.
- `title` và heading cho biết đây là bài nào.
- `nav`, `main` và `footer` có vai trò ngữ nghĩa.
- Link có URL thật.
- `ol` giữ thứ tự các bước.
- Nội dung không cần background image mới hiểu được.

### 5.2. Không dùng `div` chỉ để thay mọi phần tử

```html
<div class="heading">Bài học HTML</div>
<div class="nav-item" onclick="goToLesson()">Mở bài</div>
```

Không có CSS, đây chỉ là `div` không mang sẵn heading hay link. Nếu JS lỗi, `onclick` không cung cấp điều hướng.

Tốt hơn:

```html
<h1>Bài học HTML</h1>
<a href="/html/bai-1">Mở bài</a>
```

### 5.3. Không lặp heading chỉ để đạt kích thước chữ

Chọn `h2` vì đây là tiểu mục của `h1`, không phải vì nó có font-size mong muốn khi bỏ CSS. Thứ bậc heading nên dựa vào nội dung, sau đó CSS có thể thay kích thước cho thiết kế.

## 6. Thứ tự DOM phải hợp lý khi Grid và Flex không còn

Một layout hai cột thường trông đúng khi CSS tải:

```css
.page {
  display: grid;
  grid-template-columns: 15rem minmax(0, 1fr);
  gap: 2rem;
}
```

Nhưng CSS không tồn tại thì các phần tử được đọc theo **thứ tự DOM**, không theo cột hiển thị trước đó.

### 6.1. Ví dụ DOM sai thứ tự

```html
<div class="page">
  <aside>
    <h2>Phụ lục tham khảo</h2>
    <p>Mười liên kết dài...</p>
  </aside>

  <main>
    <h1>Bài học chính</h1>
    <p>Nội dung người dùng cần đọc trước.</p>
  </main>
</div>
```

Nếu CSS dùng positioning hoặc `order` để làm main trông ở vị trí trước, người dùng có thể đọc nội dung phụ quá dài trước khi tới bài chính khi CSS lỗi.

### 6.2. Giải pháp: DOM theo thứ tự đọc

```html
<div class="page">
  <main id="main">
    <h1>Bài học chính</h1>
    <p>Nội dung cần đọc đầu tiên.</p>
  </main>

  <aside aria-labelledby="related">
    <h2 id="related">Tài liệu liên quan</h2>
    <ul>
      <li><a href="/html/chu-de-a">Chủ đề A</a></li>
      <li><a href="/html/chu-de-b">Chủ đề B</a></li>
    </ul>
  </aside>
</div>
```

CSS có thể bố trí vùng bên cạnh mà không buộc thay đổi thứ tự DOM.

### 6.3. CSS visual order không sửa accessibility order

`order`, `grid-area` và absolute positioning chủ yếu thay **thứ tự hoặc vị trí nhìn thấy**, không tự đổi trình tự DOM, focus hoặc thứ tự công nghệ hỗ trợ. Sự lệch này có thể xảy ra **ngay cả khi CSS tải đầy đủ**, không chỉ khi nó hỏng.

### 6.4. Cần kiểm tra gì?

1. Tắt author CSS.
2. Đọc từ đầu tới cuối, ghi thứ tự thông tin.
3. Dùng Tab để xem thứ tự focus.
4. Bật CSS lại, so thứ tự thị giác với thứ tự focus.
5. Sửa DOM nếu trình tự không phù hợp, đừng chỉ tăng `z-index` hoặc `order`.

## 7. Điều hướng, skip link và nhãn liên kết

Trang thiếu CSS vẫn phải có đường tới nội dung chính.

### 7.1. Skip link trong HTML

```html
<a href="#main">Bỏ qua điều hướng</a>

<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/html">Học HTML</a>
  <a href="/tro-giup">Trợ giúp</a>
</nav>

<main id="main">
  <h1>Nội dung bài</h1>
</main>
```

Có CSS, skip link có thể được trình bày kín đáo và dễ thấy khi focus. Không có CSS, link **có thể hiện thường trực**; đây thường là trạng thái an toàn hơn việc skip link hoàn toàn biến mất.

### 7.2. Không dùng pseudo-element làm tên liên kết

Sai:

```html
<a href="/html/bai-tiep" class="next-link"></a>
```

```css
.next-link::after {
  content: "Bài tiếp theo →";
}
```

Không có CSS, link không có chữ. Thay bằng:

```html
<a href="/html/bai-tiep">Bài tiếp theo</a>
```

```css
.next-link::after {
  content: " →";
}
```

Ở đây mũi tên là trang trí, chữ quan trọng nằm sẵn trong HTML.

### 7.3. Link không nên chỉ được nhận biết bằng màu

Nếu CSS một phần làm mất underline nhưng vẫn giữ cùng màu chữ với đoạn văn, người dùng có thể không nhận ra link. Dùng gạch chân hoặc tín hiệu khác rõ ràng trong phong cách đã thiết kế; khi CSS bị tắt, UA style thường cung cấp một kiểu link cơ bản.

### 7.4. Không xóa focus outline mà không có thay thế

Sai:

```css
*:focus {
  outline: none;
}
```

Nếu quy tắc xóa outline vẫn tải nhưng quy tắc tạo focus ring tùy chỉnh ở stylesheet khác bị lỗi, điều khiển có thể **không còn dấu focus dễ thấy**.

Tốt hơn, đặt style focus rõ cùng nơi với các quy tắc có liên quan và không dùng global outline removal vô cớ:

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Kiểm tra `:focus`/`:focus-visible` theo browser mục tiêu; nếu dự phòng không hỗ trợ pseudo-class nào đó, UA focus style vẫn có thể hữu ích nếu không bị loại bỏ.

## 8. Biểu mẫu native là phép thử chịu lỗi quan trọng

Form có thể dùng được dù không có stylesheet:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm bài học</label>

  <input
    id="q"
    name="q"
    type="search"
    autocomplete="off">

  <button type="submit">Tìm kiếm</button>
</form>
```

### 8.1. Vì sao vẫn hoạt động?

- `form` định nghĩa hành động gửi.
- `action` là URL đích.
- `method="get"` dùng cho tìm kiếm.
- `name="q"` tạo cặp tên–giá trị.
- `label for` liên kết tên với control.
- `button type="submit"` có hành vi native.

CSS chỉ quyết định căn lề, chiều rộng và màu sắc, không tạo ra ý nghĩa gửi dữ liệu.

### 8.2. Form không có label vì dùng placeholder

Sai:

```html
<input name="email" placeholder="Email">
```

Placeholder không phải nhãn bền vững. Khi người dùng gõ, placeholder biến mất và người dùng có thể quên trường yêu cầu gì; công nghệ hỗ trợ cũng có những khác biệt.

Tốt hơn:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

### 8.3. Không giấu label bằng class chỉ có CSS

Nếu giao diện muốn dùng nhãn visually hidden, phải kiểm tra điều gì xảy ra khi CSS thiếu hoặc chỉ một phần quy tắc ẩn được tải. Với nội dung quan trọng, **label hiện bằng chữ** là phương án dễ kiểm tra nhất.

### 8.4. Trạng thái lỗi có chữ độc lập với màu

```html
<div role="alert">
  <p>Chưa thể gửi. Vui lòng kiểm tra email.</p>
</div>

<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <p id="email-error">Email chưa đúng định dạng.</p>

  <input
    id="email"
    name="email"
    type="email"
    aria-invalid="true"
    aria-describedby="email-error"
    required>

  <button type="submit">Gửi lại</button>
</form>
```

CSS có thể tô màu viền đỏ, nhưng chữ thông báo và mối quan hệ với input phải sẵn có khi CSS không tải.

### 8.5. Server vẫn bắt buộc validate

Nếu không có CSS, form vẫn gửi; nếu JavaScript cũng không có, form vẫn gửi. Nhưng server phải kiểm tra dữ liệu, phân quyền và bảo vệ CSRF khi phù hợp. CSS/HTML validation không thay server validation.

## 9. Bảng, danh sách, code và ký hiệu ngữ nghĩa

Khi stylesheet bị chặn, các phần tử ngữ nghĩa thường giữ nhiều thông tin mà layout `div` tùy chỉnh không giữ.

### 9.1. Bảng dữ liệu thực sự

```html
<table>
  <caption>Kết quả đo tải tài nguyên</caption>
  <thead>
    <tr>
      <th scope="col">Tài nguyên</th>
      <th scope="col">Thời gian</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>400 ms</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>650 ms</td>
    </tr>
  </tbody>
</table>
```

Bỏ CSS, dữ liệu vẫn có caption và quan hệ hàng/cột qua `th`. Với bảng rộng trên mobile, cần kiểm tra cuộn/đọc mà không mất dữ liệu; thiếu CSS có thể khiến giao diện kém gọn nhưng không nên phá cấu trúc bảng bằng markup sai.

### 9.2. Danh sách có thứ tự

```html
<ol>
  <li>Mở DevTools.</li>
  <li>Chọn tab Network.</li>
  <li>Reload trang.</li>
</ol>
```

Marker số thứ tự là một phần của ngữ nghĩa list, không chỉ được vẽ bằng CSS counters.

### 9.3. Ví dụ code

```html
<p>Phần tử heading cấp một được viết:</p>
<pre><code>&lt;h1&gt;Tiêu đề trang&lt;/h1&gt;</code></pre>
```

Nếu CSS mất, `pre` có thể gây cuộn ngang ở một số kích thước; nội dung code vẫn tồn tại. Trang cần kiểm tra ở viewport hẹp và cung cấp cách cuộn/đọc hợp lý với CSS đầy đủ.

### 9.4. Không dùng table để dựng layout

Layout tables có thể tạo thứ tự đọc và quan hệ header/cell sai. Nếu muốn hai cột trình bày, dùng cấu trúc `main`/`aside` và CSS Grid hoặc Flex với fallback.

## 10. Ảnh, media và icon khi CSS không có

### 10.1. Ảnh thông tin có alt

```html
<figure>
  <img
    src="/images/dom-tree.webp"
    alt="Cây DOM: html chứa head và body;
         body chứa header, main và footer"
    width="960"
    height="540">

  <figcaption>
    Các vùng ngữ nghĩa tạo nên cấu trúc đọc của trang.
  </figcaption>
</figure>
```

Ảnh có thể có kích thước quá lớn khi thiếu CSS responsive; bản chữ và `alt` vẫn giúp người dùng hiểu nội dung. Cần thử nhiều viewport, không suy rằng mỗi ảnh lớn đều tự co xuống khi không có author CSS.

### 10.2. Không dùng background image làm nguồn duy nhất

Sai:

```html
<div class="alert-graphic"></div>
```

```css
.alert-graphic {
  background-image: url("/images/deadline-warning.png");
  height: 120px;
}
```

Nếu ảnh hoặc CSS lỗi, thông tin hạn nộp không có trong HTML.

Tốt hơn:

```html
<aside aria-labelledby="deadline">
  <h2 id="deadline">Lưu ý hạn nộp</h2>
  <p>Hạn nộp bài được hiển thị trong trang bài tập.</p>
</aside>
```

CSS có thể thêm viền, màu hoặc ảnh trang trí mà không làm nội dung biến mất.

### 10.3. Icon font lỗi và icon bị ẩn bởi CSS

Nếu nút chỉ chứa một glyph icon font, mất file font hoặc mất CSS mapping có thể biến nó thành ô vuông/ô trống. Dùng chữ thật:

```html
<button type="submit">
  <span aria-hidden="true">🔎</span>
  Tìm kiếm
</button>
```

Tên “Tìm kiếm” vẫn xuất hiện khi icon hoặc CSS lỗi.

### 10.4. Audio/video có bản chữ bên ngoài

```html
<video controls preload="metadata" width="800" height="450">
  <source src="/media/lesson.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/lesson.vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default>
  <p>
    Trình duyệt không hỗ trợ video.
    <a href="/media/lesson.mp4">Mở tệp video</a>.
  </p>
</video>

<p>
  <a href="/html/lesson-transcript">
    Đọc bản văn hướng dẫn
  </a>.
</p>
```

Nếu CSS video bị thiếu, native controls vẫn có thể dùng. Bản transcript ngoài video giúp khi nguồn media lỗi, không chỉ khi browser không hỗ trợ `video`.

## 11. Trạng thái ẩn/hiện: CSS mất có thể làm thay đổi ý nghĩa

Đây là nhóm lỗi khó phát hiện: khi CSS bị thiếu, một nội dung đáng lẽ chưa hiển thị lại hiện ra; hoặc khi CSS chỉ tải một phần, nội dung cần dùng bị giấu.

### 11.1. `display: none` thuộc author CSS

```html
<p class="private-note">Thông tin phụ chưa cần hiển thị.</p>
```

```css
.private-note {
  display: none;
}
```

Khi stylesheet lỗi, paragraph **có thể xuất hiện**. Vì thế không được dùng CSS như **biện pháp bảo mật thông tin**. Nếu dữ liệu nhạy cảm không được phép tới người dùng, server phải không gửi nó vào HTML.

### 11.2. `hidden` có ngữ nghĩa ẩn của HTML

```html
<p hidden>
  Thông báo phụ chưa nên hiển thị.
</p>
```

Browser có quy tắc cho hidden state, nhưng **author CSS có thể ghi đè cách trình bày** trong những điều kiện nhất định. Đừng suy từ việc có attribute rằng mọi CSS trong trang sẽ luôn bảo toàn trạng thái ẩn.

### 11.3. Các kỹ thuật ẩn không tương đương

| Kỹ thuật | Ảnh hưởng chung | Rủi ro |
| --- | --- | --- |
| `hidden` | Trạng thái HTML không nên trình bày | Author CSS có thể override, cần kiểm thử |
| `display:none` | Loại khỏi layout/hiển thị và thường khỏi cây trợ năng | Mất file CSS có thể làm nội dung hiện |
| `visibility:hidden` | Giữ chỗ trong layout nhưng không hiển thị theo quy tắc | Có thể khiến khoảng trống khó hiểu |
| `opacity:0` | Làm trong suốt, thường vẫn chiếm chỗ và có thể nhận focus | Tạo điều khiển vô hình vẫn tương tác được |
| `aria-hidden="true"` | Ẩn khỏi accessibility tree | Không tự ngăn focus hoặc click |
| `inert` | Tắt tương tác/focus theo hỗ trợ | Không thay quyền truy cập server |

### 11.4. Đừng dùng `opacity: 0` làm cơ chế khóa tác vụ

```css
.action {
  opacity: 0;
}
```

Một button có thể vẫn ở vị trí có thể click/tab dù vô hình. Nếu CSS chỉ tải một phần, người dùng có thể focus vào vùng trống. Trạng thái enabled/disabled phải dựa vào semantics và logic phù hợp, không chỉ màu hay độ trong suốt.

### 11.5. `hidden="until-found"` có cơ chế riêng

Không tùy tiện áp quy tắc `[hidden] { display: none !important; }` toàn cục mà không xét `hidden="until-found"` và hành vi tìm nội dung của trình duyệt. Với HTML có các trạng thái ẩn khác nhau, cần đọc quy tắc hiện hành và thử trong browser mục tiêu.

## 12. Nội dung tạo bởi CSS là dấu hiệu phải xem xét

Pseudo-element `::before` và `::after` có thể thêm chữ:

```css
.required::after {
  content: " *";
}
```

Nếu “dấu sao” là tín hiệu duy nhất trường bắt buộc, khi CSS mất người dùng không biết yêu cầu. Dấu sao cũng không tự giải thích ý nghĩa cho mọi người.

### 12.1. Tốt hơn: HTML giải thích rõ

```html
<p>Các trường ghi “Bắt buộc” cần được điền.</p>

<label for="name">
  Họ tên (bắt buộc)
</label>
<input id="name" name="name" required>
```

Bạn vẫn có thể dùng CSS để thêm icon trang trí, nhưng chữ và `required` phải có ý nghĩa độc lập.

### 12.2. Không dùng CSS counter làm nguồn duy nhất của bước quan trọng

CSS counters có ích để trình bày, nhưng nếu thứ tự bước mang ý nghĩa, hãy dùng:

```html
<ol>
  <li>Nhận HTML.</li>
  <li>Tạo DOM.</li>
  <li>Hiển thị nội dung.</li>
</ol>
```

Thay vì tạo tất cả số bước qua `::before` trên các `div` không có ngữ nghĩa.

### 12.3. CSS không phải nơi chứa mật khẩu/giá trị bảo mật

Không giấu bí mật bằng `display:none`, không đặt dữ liệu nhạy cảm trong `content: "...";` và nghĩ rằng “người dùng không thấy” nghĩa là dữ liệu an toàn. CSS và HTML được gửi tới client có thể bị đọc hoặc thay đổi.

## 13. CSS chỉ tải một phần: màu chữ và màu nền bị tách rời

Đây là tình huống điển hình của một giao diện nhìn được khi **toàn bộ CSS** chạy nhưng trở nên khó đọc khi chỉ một file bị lỗi.

### 13.1. Cấu trúc rủi ro

`/css/components.css`:

```css
.primary-button {
  color: white;
  font-weight: bold;
}
```

`/css/theme.css`:

```css
.primary-button {
  background: #0b57b7;
}
```

Khi `components.css` tải nhưng `theme.css` lỗi, nút có thể thành **chữ trắng trên nền sáng mặc định**, tương phản không đủ.

### 13.2. Cải thiện bằng cặp màu độc lập

Trong file nền của component:

```css
.primary-button {
  color: #fff;
  background-color: #124b93;
  border: 2px solid #124b93;
  font: inherit;
  padding: 0.6rem 1rem;
}
```

CSS theme tùy chọn có thể override **cùng cặp màu** khi phù hợp:

```css
.primary-button {
  color: #fff;
  background-color: #3641a0;
  border-color: #3641a0;
}
```

Nếu theme không tải, component vẫn có cặp màu dễ đọc.

### 13.3. Không phải bảo đảm tuyệt đối

Nếu ngay file component bị thiếu, button về native style; nếu file theme riêng tải mà component không tải, vẫn cần kiểm tra. Đặt **màu foreground/background có quan hệ trong cùng một khối độc lập** giảm một kiểu mismatch, nhưng không bảo đảm chống mọi tổ hợp file lỗi.

### 13.4. Thử nghiệm phải có cả hai hướng

1. Chặn `theme.css`, giữ `components.css`.
2. Chặn `components.css`, giữ `theme.css`.
3. Chặn cả hai.
4. Thử trạng thái hover/focus/disabled/error.
5. Đánh giá tương phản và nhãn thực khi mỗi tổ hợp xảy ra.

## 14. Font, line-height và khoảng trắng khi CSS thiếu

Web font là một tài nguyên khác, nhưng CSS quy định cách chọn font. Nếu CSS font riêng không tải, browser dùng font mặc định hoặc font còn được khai báo từ nơi khác.

### 14.1. Một stack có dự phòng

```css
body {
  font-family:
    "Lesson Sans",
    system-ui,
    "Segoe UI",
    Arial,
    sans-serif;
  line-height: 1.6;
}
```

Nếu `Lesson Sans` không có, font tiếp theo được thử theo quy tắc chọn glyph. Cần bảo đảm tiếng Việt có dấu được hỗ trợ.

### 14.2. Khi cả CSS không tải

Danh sách font trong stylesheet cũng không tồn tại; browser dùng font mặc định của người dùng/trình duyệt. Trang vẫn cần:

- Văn bản thật thay vì chữ trong ảnh.
- Heading đúng.
- Không dùng khoảng trắng thủ công để căn cột.
- Không dùng chữ quá dài không có điểm ngắt như một điều kiện duy nhất để thao tác.

### 14.3. Không cố định chiều cao chỉ vừa một font

```css
.card-title {
  height: 1.4rem;
  overflow: hidden;
}
```

Nếu font khác hoặc zoom cao, một dòng chữ có thể bị cắt mất. Với nội dung quan trọng, ưu tiên bố cục cho phép dòng chữ phát triển:

```css
.card-title {
  line-height: 1.4;
  overflow-wrap: anywhere;
}
```

Khi dùng `overflow-wrap: anywhere`, kiểm tra cách ngắt trong các loại nội dung cụ thể; không áp dụng cho mọi vùng code hoặc dữ liệu định dạng cố định một cách vô cớ.

### 14.4. Phản ứng với font thay đổi

Với CSS một phần, giao diện có thể dùng font thương hiệu ở heading nhưng font mặc định ở button, gây thay đổi chiều rộng/chiều cao. Kiểm tra focus, nhãn đầy đủ, vị trí phần tử và nội dung không bị tràn.

## 15. Kiến trúc CSS tăng cường lũy tiến

Một cách tổ chức phù hợp:

1. Markup HTML tự có thứ tự và ý nghĩa.
2. CSS nền trang trí đủ để đọc trong browser mục tiêu.
3. CSS layout nâng cao được thêm sau.
4. Những component không cốt lõi có thể có stylesheet riêng.
5. Khi một phần nâng cao mất, **mức nền vẫn đọc và thao tác được**.

Ví dụ:

```css
/* Mức nền: hoạt động ở cả layout một cột. */
body {
  max-width: 72rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

.lesson-layout {
  display: block;
}

.lesson-sidebar {
  margin-block-start: 2rem;
}

/* Mức nâng cao: Grid khi browser hỗ trợ. */
@supports (display: grid) {
  @media (min-width: 48rem) {
    .lesson-layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 16rem;
      gap: 2rem;
    }

    .lesson-sidebar {
      margin-block-start: 0;
    }
  }
}
```

### 15.1. Vì sao có baseline `display:block`?

Ngay cả khi Grid không được hỗ trợ hoặc block CSS nâng cao bị bỏ qua, layout vẫn có mô hình một cột có thể đọc. Trong nhiều tình huống, `display:block` là mặc định của phần tử block; việc khai báo minh họa rõ chủ đích fallback.

### 15.2. Không dùng `@supports` để ẩn nội dung cốt lõi

Sai về ý định:

```css
.lesson-content {
  display: none;
}

@supports (display: grid) {
  .lesson-content {
    display: block;
  }
}
```

Browser không hỗ trợ Grid hoặc chỉ tải CSS nền sẽ không thấy bài học. **Bản nền phải hiển thị nội dung**, không phải ẩn nó.

### 15.3. Kỹ thuật CSS không thay thế HTML semantic

Dù Grid, Flex và CSS Layers rất mạnh, chúng không tự tạo heading, nhãn, danh sách hay link có URL. Đánh giá chịu lỗi bắt đầu từ DOM, sau đó mới đến stylesheet.

## 16. CSS file tách lớp: phụ thuộc nào nguy hiểm?

Một trang có:

```html
<link rel="stylesheet" href="/css/base.css">
<link rel="stylesheet" href="/css/layout.css">
<link rel="stylesheet" href="/css/theme.css">
<link rel="stylesheet" href="/css/widgets.css">
```

### 16.1. Cách phân vùng tốt

- `base.css`: typography, khoảng trắng, focus, cặp màu thiết yếu.
- `layout.css`: Grid/Flex và responsive; khi mất, nội dung trở về luồng tài liệu có nghĩa.
- `theme.css`: màu và chi tiết tùy chọn, không làm mất tương phản nếu thiếu.
- `widgets.css`: kiểu component nâng cao; nếu mất, native controls/HTML vẫn dùng được.

### 16.2. Cách phân vùng dễ lỗi

- `base.css` đặt toàn bộ body `opacity:0`.
- `layout.css` mới đặt `opacity:1` khi hoàn tất.
- `theme.css` chỉ có nền button, `widgets.css` chỉ có chữ button.
- `widgets.css` ẩn label nhưng CSS khác mới thêm tooltip tên trường.
- CSS của dialog ẩn overlay nhưng JS vẫn báo đã mở modal.

Khi một file lỗi, giao diện có thể mất chữ, focus hoặc điều khiển.

### 16.3. “Critical CSS” cần hiểu đúng

Critical CSS thường nghĩa là tập quy tắc quan trọng cho hiển thị đầu trang, không phải **một file được phép ẩn nội dung cho đến khi phần khác tải**. Nếu có inline critical CSS và file còn lại async, hãy kiểm tra trạng thái **chỉ inline CSS đã áp dụng**.

### 16.4. Không có một số lượng file tối ưu cho mọi trang

Một file lớn ít nguy cơ lệch giữa các chunk nhưng có thể tăng bytes tải sớm; nhiều file cho phép cache/tải chọn lọc nhưng tăng khả năng mismatch. Chọn dựa trên dependency, bytes, thiết kế và khả năng bảo trì, rồi kiểm tra nhiều tổ hợp lỗi.

## 17. `@import`, CSS parser và chuỗi phụ thuộc bị đứt

CSS có thể tải thêm CSS:

```css
/* /css/site.css */
@import url("./theme.css");

body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}
```

Nếu `theme.css` lỗi, những quy tắc khác của `site.css` vẫn có thể được áp dụng tùy cấu trúc và cơ chế tải/parse. Nhưng nếu toàn bộ thiết kế phụ thuộc vào các biến hoặc màu được tạo bởi `theme.css`, giao diện có thể ở trạng thái nửa chừng.

### 17.1. Vì sao `@import` làm chẩn đoán khó hơn?

Trình duyệt biết URL import sau khi xử lý stylesheet chứa nó. Waterfall có thể cho thấy:

```text
HTML
  │
  └── /css/site.css
        │
        ├── /css/theme.css   ← lỗi 404
        │
        └── quy tắc còn lại
```

Request CSS phụ có thể ảnh hưởng thời gian load và quan hệ giữa các lớp kiểu dáng.

### 17.2. Parser CSS thường phục hồi từ một số lỗi

Nếu một declaration không hợp lệ hoặc không được hỗ trợ, browser có thể bỏ qua declaration đó rồi tiếp tục xử lý các quy tắc khác:

```css
.card {
  color: #222;
  totally-not-a-property: strange;
  background-color: #fff;
}
```

Ở đây khai báo không nhận diện không buộc browser hủy toàn bộ stylesheet. Tuy nhiên, **lỗi cú pháp nghiêm trọng, @rule không hợp lệ hoặc giá trị chỉ lỗi ở computed-value time** có thể có kết quả khác. Hãy đọc panel Styles/Computed để xác minh.

### 17.3. Không coi một stylesheet lỗi là “mọi CSS đã tắt”

Nếu `site.css` có thể áp dụng một phần trong khi `theme.css` lỗi, người dùng đang thấy **một tổ hợp style** khác hẳn chế độ tắt toàn bộ author CSS. Cả hai cần được kiểm thử.

### 17.4. Dùng `@layer` có cần fallback?

Cascade layers giúp tổ chức độ ưu tiên của các quy tắc, nhưng thứ tự layer, mức hỗ trợ của browser và quy tắc unlayered có các nguyên tắc riêng. Không nên ghép `@layer` vào kiến trúc chỉ vì thuận tiện mà bỏ qua khả năng browser không hỗ trợ.

Ví dụ có nền đọc được ở ngoài layer:

```css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}

/* Tổ chức phần nâng cao khi được hỗ trợ. */
@layer components {
  .card {
    padding: 1rem;
    border: 1px solid currentColor;
  }
}
```

Nhớ rằng đối với normal declarations, quy tắc author không nằm trong layer có ưu tiên cascade khác quy tắc nằm trong layer. Khi áp dụng thực tế, cần xác định chủ ý thứ tự và không dựa vào thứ tự file một cách giản lược.

## 18. CSS custom properties: fallback có thật không?

Một component dùng token:

```css
.primary-button {
  color: var(--button-text);
  background-color: var(--button-bg);
}
```

Nếu stylesheet định nghĩa `--button-text`/`--button-bg` không tải, những khai báo trên có thể trở nên không hợp lệ ở **computed-value time**, và kết quả rơi về giá trị khác trong cascade/inheritance theo quy tắc.

### 18.1. Fallback trong `var()`

```css
.primary-button {
  color: var(--button-text, #ffffff);
  background-color: var(--button-bg, #124b93);
}
```

Nếu các biến **không được định nghĩa** hoặc không có giá trị dùng được theo quy tắc, fallback trong `var()` có thể giúp.

### 18.2. Fallback từng biến không bảo đảm tương phản

Giả sử CSS chỉ tải một phần:

```css
:root {
  --button-text: #ffffff;
  /* --button-bg không được định nghĩa vì file theme hỏng. */
}
```

Với fallback nền xanh như trên, vẫn có tương phản hợp lý. Nhưng nếu token khác được override thành xám nhạt, việc fallback từng biến độc lập có thể tạo một cặp màu không phù hợp.

Vì vậy, với màu quan trọng:

- Có cặp màu nền/foreground mặc định hợp lý.
- Cập nhật cặp màu cùng nhau khi đổi theme.
- Kiểm tra trạng thái partial load thực.
- Không coi `var()` fallback là chứng nhận đạt WCAG contrast.

### 18.3. Fallback cho thuộc tính CSS mới

```css
.sidebar {
  display: block;
  display: grid;
}
```

Browser không hỗ trợ `display:grid` có thể bỏ qua khai báo đó và giữ `display:block` theo cascade. Nhưng nếu phần sau lại dùng những giá trị không hỗ trợ ở property khác, phải kiểm tra toàn layout, không chỉ một dòng.

### 18.4. `@supports` đúng ngữ cảnh

```css
.page {
  display: block;
}

@supports (display: grid) {
  .page {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 16rem;
    gap: 1rem;
  }
}
```

Bản nền đã có trước; phần hỗ trợ được nâng cấp. Đây là **feature fallback**, khác với **network fallback** khi file chứa cả hai quy tắc đều 404. Vì thế HTML vẫn phải là lớp bền nhất.

## 19. Stylesheet có điều kiện: `media`, `disabled` và `preload`

Ví dụ:

```html
<link rel="stylesheet" href="/css/screen.css" media="screen">
<link rel="stylesheet" href="/css/print.css" media="print">
```

Khi xem trang trên màn hình, `print.css` có thể không được áp dụng. Đây có thể là **hành vi đúng theo media**, không phải lỗi 404.

### 19.1. Điều tra `media` trước khi kết luận

Nếu stylesheet không áp dụng:

1. Kiểm tra thuộc tính `media`.
2. Kiểm tra viewport và điều kiện media query.
3. Kiểm tra DevTools có đang giả lập print/forced colors không.
4. Xem stylesheet có bị disabled bằng JS hoặc DevTools không.
5. Xem cascade có ghi đè quy tắc không.

### 19.2. Preload CSS không tự dùng làm stylesheet

```html
<link rel="preload" as="style" href="/css/extra.css">
```

Tệp có thể tải sớm, nhưng `rel="preload"` **không tự áp dụng CSS** như `rel="stylesheet"`.

Nếu chức năng thực cần quy tắc trong `extra.css`, phải có cơ chế áp dụng stylesheet phù hợp:

```html
<link rel="stylesheet" href="/css/extra.css">
```

Không được chẩn đoán “CSS không chạy vì server lỗi” nếu thực tế chỉ preload mà chưa hề đưa vào stylesheet set.

### 19.3. CSS chờ JavaScript mới được gắn

```js
const link = document.createElement("link");
link.rel = "stylesheet";
link.href = "/css/widget.css";
document.head.append(link);
```

Nếu JavaScript không chạy, CSS widget không tồn tại trong tài liệu. Vì vậy, **tác vụ quan trọng không được phụ thuộc vào widget chỉ xuất hiện khi JS và CSS đều đến**, trừ khi có đường nền tương đương.

### 19.4. In trang và tài liệu đọc

`media="print"` có thể làm kiểu in đẹp hơn, nhưng nếu file in lỗi, nội dung quan trọng vẫn phải nằm trong HTML. Không sử dụng CSS để ẩn phần bài học khỏi print mà không có lý do rõ ràng; bản in có thể là cách học offline của người dùng.

## 20. CSS tới chậm: phân biệt tài nguyên chặn render và FOUC

Một stylesheet thông thường trong `head` có thể **chặn rendering** cho tới thời điểm thích hợp. Tình huống CSS tải chậm không nhất thiết tạo ra màn hình “unstyled” trong lúc chờ; browser có thể giữ hoặc trì hoãn paint để tránh FOUC.

### 20.1. FOUC là gì?

**Flash of Unstyled Content**: người dùng nhìn thấy nội dung trước khi một bộ style dự kiến áp dụng, sau đó giao diện thay đổi đáng kể.

FOUC có thể xảy ra với cách tải stylesheet bất đồng bộ, CSS-in-JS, dynamic imports hoặc stylesheet thêm muộn. Nhưng không phải mọi trang CSS chậm đều sẽ FOUC.

### 20.2. FOUC và trang trắng: điều nào tệ hơn?

Một nháy chuyển layout nhỏ có thể gây khó chịu, còn một trang trắng hoặc loading screen chặn mọi link trong nhiều giây là tác động lớn hơn đến tác vụ. Mục tiêu không phải ẩn mọi thứ cho tới khi đẹp hoàn chỉnh.

### 20.3. Mẫu nguy hiểm

```css
body {
  opacity: 0;
}
```

JavaScript dự kiến gắn class `ready` sau khi tải mọi CSS:

```css
body.ready {
  opacity: 1;
}
```

Nếu class không được gắn hoặc file chứa `.ready` không áp dụng, body có thể **vô hình** dù DOM và link đã có.

### 20.4. Tốt hơn: không khóa nội dung nền

Trình bày trực tiếp HTML và chọn CSS nền đủ đọc, chỉ chuyển trạng thái cho vùng nâng cao cụ thể sau khi sẵn sàng.

### 20.5. CSS partial làm lệch logic timing

Nếu một script chờ `load` của stylesheet mới hiện widget, sự kiện load của resource có ý nghĩa nhưng không chứng minh mọi quy tắc đem lại giao diện usable (có thể bị cascade ghi đè hoặc không hợp lệ). Cần kiểm tra người dùng có đọc/thao tác được không.

## 21. CSS-in-JS, Shadow DOM và CSS của component

Nhiều ứng dụng tải CSS theo route/component thay vì chỉ khai báo toàn bộ trong HTML.

### 21.1. CSS chunk tải lỗi

Một component menu có thể chỉ nhận style khi route được mở:

```text
HTML nguồn
    │
    ├── base.css (tải thành công)
    │
    ├── app.js (tải thành công)
    │
    └── click mở menu
           │
           └── menu.css (404)
```

Nếu menu chỉ được bố trí bằng `menu.css` nhưng markup đã được dựng, có thể xuất hiện một vùng rối hoặc panel phủ lên nội dung.

### 21.2. Cách giảm tác động

- Dùng native controls/HTML có nghĩa trước.
- Không giấu link điều hướng nền sau khi người dùng click một widget chưa sẵn sàng.
- Giữ **component cơ bản có thể dùng khi styles không đến**.
- Phần animation/overlay chỉ là enhancement nếu có đường dùng thay thế.
- Báo lỗi khi chức năng nâng cao không sẵn, không mặc định cho rằng load thành công.

### 21.3. Shadow DOM có phạm vi style riêng

Stylesheet bên ngoài shadow root thường không tự áp dụng vào bên trong như cùng một cây DOM thông thường. Với web component, style cần được cung cấp trong scope đúng.

Nếu CSS trong shadow root không tới, element có thể có layout khác dự kiến. Nếu JavaScript không định nghĩa custom element, hành vi còn phụ thuộc markup bên trong, slot, và browser; vì thế với tác vụ quan trọng, **đừng để cả nội dung và điều khiển chỉ sinh ra sau khi custom element khởi tạo**.

### 21.4. Constructable stylesheet/`adoptedStyleSheets` là enhancement

Nếu ứng dụng cần API mới để thêm stylesheet:

```js
const canAdoptSheets =
  "adoptedStyleSheets" in Document.prototype &&
  typeof CSSStyleSheet === "function";
```

Kiểm tra này chỉ là tín hiệu hỗ trợ API; thao tác tạo sheet và thay đổi DOM vẫn có thể thất bại. Cần fallback kiểu dáng/HTML phù hợp với môi trường mục tiêu, không bắt mọi người dùng phải có một API mới chỉ để đọc bài học.

### 21.5. Đừng cố giải quyết lỗi CSS bằng cách đổ tất cả nội dung vào Canvas

Canvas có thể vẽ giao diện đẹp, nhưng mất JavaScript hoặc CSS quanh canvas có thể khiến người dùng không tiếp cận được chữ, focus và form. Nếu có dữ liệu quan trọng, cung cấp HTML tương đương.

## 22. Widget tương tác: CSS thiếu một phần có thể khóa thao tác

### 22.1. Accordion bằng CSS/JS dễ rơi vào trạng thái mâu thuẫn

Giả sử:

```html
<button type="button" id="toggle">Xem câu trả lời</button>
<div class="answer">Nội dung câu trả lời.</div>
```

Một file CSS ẩn `.answer`, JS chuyển class mở, và file CSS khác mới định nghĩa trạng thái mở. Nếu file thứ hai lỗi, người dùng bấm nhưng **nội dung vẫn bị ẩn**.

### 22.2. Native `details` giảm phụ thuộc

```html
<details>
  <summary>Xem câu trả lời</summary>
  <p>
    Dùng cấu trúc HTML có nghĩa và kiểm tra trạng thái
    khi CSS không được áp dụng.
  </p>
</details>
```

Browser hỗ trợ tương tác mở/đóng theo ngữ nghĩa. Không cần CSS để tạo state mở cơ bản.

### 22.3. Nếu dùng `dialog`

```html
<a href="/tro-giup">Trang trợ giúp đầy đủ</a>

<button type="button" id="help-button" hidden>
  Xem trợ giúp trong hộp thoại
</button>

<dialog id="help-dialog" aria-labelledby="help-title">
  <h2 id="help-title">Trợ giúp</h2>
  <p>Mô tả cách sử dụng bài học.</p>
  <form method="dialog">
    <button>Đóng</button>
  </form>
</dialog>
```

Nếu JS không chạy, button vẫn ẩn, link nền vẫn dùng được. Nếu CSS dialog lỗi nhưng JS bật, native modal `showModal()` có thể vẫn hoạt động; vẫn cần kiểm thử focus, overflow và khả năng nhìn thấy trên browser mục tiêu.

### 22.4. Chỉ hiển thị JS-only control khi handler đã sẵn sàng

Một style đẹp cho nút không chứng minh hành vi click tồn tại. Nếu nút phụ thuộc JS, bắt đầu bằng `hidden` và chỉ hiện sau khi gắn handler; CSS được kiểm tra song song như enhancement.

### 22.5. Native `popover` không bảo đảm tự có layout đẹp

Popover API mang semantics và một số hành vi điều khiển theo browser hỗ trợ. Khi CSS thiếu, popover có thể không giống thiết kế, nhưng điều cần kiểm tra là nội dung có đọc được, focus/hành vi đóng mở có hợp lý và có link nền nếu tính năng thiết yếu.

## 23. Accessibility khi stylesheet còn thiếu: focus, contrast, zoom

Bản không CSS thường dễ đọc theo style mặc định, nhưng **bản CSS một phần có thể tệ hơn** vì một số quy tắc “phá mặc định” vẫn còn.

### 23.1. Focus không được mất

Quy tắc `outline: none` được tải nhưng focus ring thay thế không tải → người dùng bàn phím mất tín hiệu vị trí. Hãy giữ focus style tự nhiên hoặc tạo style thay thế trong một lớp được kiểm thử độc lập.

### 23.2. Màu sắc và tương phản

Chỉ `color:white` tải còn `background-color:navy` lỗi → chữ khó đọc. Đánh giá cả:

- Nội dung thường và tiêu đề.
- Link đã thăm/chưa thăm.
- Button, input và trạng thái disabled.
- Thông báo lỗi/thành công.
- Placeholder và helper text.
- Focus outline.

Không chỉ kiểm tra screenshot đầu trang.

### 23.3. Forced colors

Trong chế độ forced colors, browser có thể thay đổi màu do website chỉ định để hỗ trợ người dùng. Trang phải giữ ranh giới control, focus và trạng thái; không chỉ dùng background image/màu để biểu đạt lỗi hoặc lựa chọn.

### 23.4. Reflow ở zoom cao

Ở zoom 200–400% hoặc viewport hẹp, một file CSS responsive lỗi có thể khiến container cố định 1200px và sinh cuộn ngang khó thao tác.

Nên dùng cấu trúc cho phép nội dung co theo chiều ngang:

```css
main {
  max-width: 65rem;
  margin-inline: auto;
  padding: 1rem;
}

img,
video {
  max-width: 100%;
  height: auto;
}
```

Khi **chính file này** lỗi, hình có thể quá lớn; thông tin bằng chữ phải còn và form không bị đặt sau một vùng vô lý. Nếu hình quan trọng với trải nghiệm, kiểm tra cách giới hạn kích thước với markup và tổ chức tài nguyên.

### 23.5. Reduced motion

Nếu CSS animation của một progress bar thất bại, không được để trạng thái công việc chỉ được diễn đạt qua animation. Có text như “Đang gửi...” hoặc “Gửi thành công” và tôn trọng media query giảm chuyển động khi có CSS.

### 23.6. Screen reader không đọc “giao diện CSS”

Screen reader dùng DOM/accessibility tree và ngữ nghĩa; một số nội dung CSS-generated có thể được công bố tùy môi trường nhưng không nên làm nguồn duy nhất. Thử heading, label, link name, table headers và thông báo trạng thái thực.

## 24. Dùng DevTools để mô phỏng lỗi CSS có chủ đích

### 24.1. Lượt A: chặn tất cả author CSS

Cách triển khai tùy browser:

1. Mở trang trong môi trường thử.
2. Dùng tính năng **Disable stylesheets/author styles** nếu DevTools có; hoặc chặn các URL stylesheet và kiểm tra inline CSS còn.
3. Reload sau khi cấu hình.
4. Ghi chú **chế độ nào thật sự đã vô hiệu**.
5. Đọc trang từ đầu đến cuối.
6. Dùng keyboard, form và screen reader khi có.
7. Không sửa CSS chỉ vì giao diện mặc định khác bản thiết kế.

### 24.2. Lượt B: chặn một file CSS cụ thể

Nếu HTML có:

```html
<link rel="stylesheet" href="/css/base.css">
<link rel="stylesheet" href="/css/theme.css">
<link rel="stylesheet" href="/css/layout.css">
```

thử:

- Chỉ chặn `base.css`.
- Chỉ chặn `theme.css`.
- Chỉ chặn `layout.css`.
- Chặn `base.css` + `theme.css`.
- Bỏ chặn và trở lại trạng thái gốc.

Ghi cặp file nào còn chạy và hậu quả về màu, layout, focus, form.

### 24.3. Lượt C: CSS tới chậm

Dùng Network throttling, clear log, reload. Xem:

- CSS bắt đầu request ở thời điểm nào?
- TTFB/Content Download của stylesheet ra sao?
- Trang có giữ trắng vì stylesheet chặn rendering không?
- CSS được thêm muộn có gây FOUC hoặc CLS không?
- Người dùng có thể bắt đầu đọc/tương tác trước những tài nguyên không thiết yếu không?

### 24.4. Lượt D: CSS parser/cascade

Trong DevTools Styles/Computed:

- Bỏ chọn một thuộc tính quan trọng.
- Thay giá trị không hỗ trợ để xem declaration bị bỏ qua thế nào.
- Kiểm tra specificity, `@layer` và `var()`.
- Thử xóa một khai báo nền trong khi vẫn giữ màu chữ.
- Kiểm tra có phương án fallback ở computed style hay không.

### 24.5. Lượt E: CSS từ JavaScript

Chặn JS tạo stylesheet động, sau đó chặn chỉ CSS chunk mà JS tải. Hai trường hợp khác nhau:

- JS lỗi trước khi tạo DOM.
- JS chạy và tạo DOM, nhưng CSS cho component không đến.

Cả hai phải được đánh giá với tác vụ cốt lõi.

### 24.6. Cache có thể làm thử nghiệm sai

Nếu đã chặn URL nhưng tài nguyên vẫn từ memory/disk cache hoặc Service Worker, bạn có thể đang nhìn kiểu cũ. Kiểm tra Network, trạng thái Disable cache và SW. Đừng coi “đã bật request blocking” là bằng chứng stylesheet thực sự không được áp dụng.

## 25. Quy trình chẩn đoán: từ hiện tượng đến nguyên nhân

### 25.1. Tình huống 1: màn hình trắng

Hỏi:

1. DOM có chứa nội dung trong tab Elements không?
2. Có CSS `display:none`, `visibility:hidden` hoặc `opacity:0` trên vùng cha không?
3. Có script chờ style/loader để gỡ trạng thái ẩn không?
4. CSS nào đang áp dụng rule gây ẩn?
5. File chứa trạng thái hiển thị lại có bị 404/CSP chặn không?

Đừng sửa bằng `z-index:999999` khi nguyên nhân là logic hiển thị.

### 25.2. Tình huống 2: nút có chữ trắng trên nền trắng

1. Chọn nút trong Elements.
2. Xem Computed `color` và `background-color`.
3. Xem quy tắc nào cung cấp mỗi thuộc tính.
4. Xác minh stylesheet chứa background có tải/áp dụng không.
5. Sửa cặp màu dự phòng của component.
6. Thử lại cả trạng thái hover, focus, disabled.

### 25.3. Tình huống 3: form được submit nhưng lỗi không nhìn thấy

1. Response HTML có đoạn thông báo lỗi không?
2. Nó có bị CSS ẩn không?
3. Nó có `aria-describedby` hoặc text liên kết tới trường lỗi không?
4. Màu lỗi có bị mất trong partial CSS không?
5. Dùng bàn phím có tới trường lỗi được không?
6. Khi tắt JS/CSS, server còn trả hướng dẫn sửa không?

### 25.4. Tình huống 4: thứ tự đọc không khớp màn hình

1. Chạy Tab theo thứ tự.
2. Kiểm tra DOM order.
3. Tìm `order`, `grid-area`, `position:absolute`.
4. So sánh chế độ có và không CSS.
5. Sửa thứ tự markup hoặc bố cục để đọc/nhìn hợp lý.

### 25.5. Tình huống 5: chỉ một route bị lỗi style

1. Kiểm tra CSS chunk tải động.
2. Chú ý request có bị chặn/missing hash không.
3. Kiểm tra deployment có trộn phiên bản HTML/JS/CSS không.
4. Xem cache, CDN và asset manifest.
5. Không để route chính chỉ tồn tại khi JS và CSS cùng tải.

### 25.6. Quan hệ giữa Network, Elements và Performance

| Công cụ | Trả lời câu hỏi |
| --- | --- |
| Network | Tệp CSS có request, nhận byte, redirect và status ra sao? |
| Headers | MIME, CSP, cache policy và URL cuối là gì? |
| Console | Có CSS parsing/CSP/MIME, asset hoặc script error không? |
| Elements/Styles | Rule nào áp dụng hoặc bị gạch bỏ? |
| Computed | Giá trị cuối được tính là gì? |
| Performance | CSS/JS/layout/paint ảnh hưởng thời gian và tương tác thế nào? |
| Accessibility tree | Name/role/state có còn đúng không? |

Không dựa vào **một** cột Network để kết luận lỗi về visibility hoặc contrast.

## 26. Đánh giá mức độ nghiêm trọng: không phải mọi lỗi giao diện đều như nhau

Một rubric đơn giản dành cho bài thực hành:

| Mức | Dấu hiệu | Ví dụ | Ưu tiên |
| --- | --- | --- | --- |
| **P0 – Chặn tác vụ/có nguy cơ nghiêm trọng** | Không đọc/gửi/điều hướng được hoặc làm lộ dữ liệu không được phép | Body vô hình, submit không thể dùng, thông tin nhạy cảm gửi đến client rồi chỉ giấu bằng CSS | Khắc phục ngay |
| **P1 – Ảnh hưởng đáng kể đến accessibility/nội dung** | Tương phản kém, focus mất, thứ tự đọc sai, lỗi không thể nhận biết | Chữ trắng trên nền sáng, Tab qua overlay vô hình | Ưu tiên cao |
| **P2 – Khó sử dụng nhưng còn đường đi** | Layout vỡ, phải cuộn ngang không cần thiết, label khó theo dõi | Card xếp sai cột nhưng link còn | Sửa theo tác động |
| **P3 – Chủ yếu thẩm mỹ** | Màu, font, viền trang trí không giống thiết kế | Font mặc định thay font thương hiệu | Theo kế hoạch |

### 26.1. Rubric không thay đánh giá thực tế

Một card lệch nhỏ có thể thành P1 nếu che mất nút xác nhận trên mobile. Mức độ phải dựa trên **ảnh hưởng tới mục tiêu người dùng**, không chỉ tên lỗi.

### 26.2. Quan sát “đã đọc được” và “đã thao tác được”

Cần kiểm tra cả:

- Nội dung có thể hiểu.
- Điều hướng dùng được.
- Người dùng biết trạng thái.
- Form submit thực sự tới server.
- Kết quả không bị mất hoặc gây thao tác trùng.

### 26.3. Không lạm dụng chỉ số pixel

Pixel diff giúp phát hiện khác biệt giao diện, nhưng tắt CSS luôn làm khác ảnh chụp. Bài kiểm thử này cần **functional/semantic assertions**, không phải ép ảnh tắt CSS giống bản thiết kế.

## 27. Ví dụ hoàn chỉnh: một bài HTML vẫn dùng được khi CSS thiếu

Thiết kế một trang có:

- Heading, đoạn văn, danh sách và bảng dữ liệu.
- Link skip navigation, link bài tiếp.
- Form tìm kiếm GET với label và submit.
- Form tự kiểm tra POST có fieldset/legend, không phụ thuộc CSS/JS.
- `details` có câu giải thích.
- Ảnh có alt và mô tả bằng chữ.
- CSS nền tạo cặp màu dễ đọc.
- CSS layout nâng cao riêng có thể bị chặn mà không mất nội dung.
- JavaScript tùy chọn có nút “Xóa lọc”, chỉ hiện khi handler đã hoạt động.

### 27.1. `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">

  <title>Đánh giá CSS lỗi | WEB_HTML</title>
  <meta
    name="description"
    content="Bài thực hành kiểm tra trang khi CSS không tải.">

  <link rel="stylesheet" href="/assets/base.css">
  <link rel="stylesheet" href="/assets/layout.css">

  <script src="/assets/filter.js" defer></script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng bài học">
      <a href="/html">Tất cả bài</a>
      <a href="/html/trang-chiu-loi">Trang chịu lỗi</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <div class="page-layout">
    <main id="main">
      <h1>Kiểm tra khi CSS không tải</h1>

      <p>
        Khi stylesheet lỗi, bạn vẫn cần đọc được bài,
        tìm kiếm và gửi câu trả lời.
      </p>

      <section aria-labelledby="steps-title">
        <h2 id="steps-title">Ba bước kiểm tra</h2>

        <ol>
          <li>Tắt stylesheet và đọc lại thứ tự nội dung.</li>
          <li>Dùng bàn phím đi qua link và biểu mẫu.</li>
          <li>Chặn từng file CSS để kiểm tra trạng thái một phần.</li>
        </ol>

        <figure>
          <img
            src="/images/steps.webp"
            width="960"
            height="540"
            alt="Ba bước kiểm tra CSS: tắt, thử tác vụ, bật lại từng file">

          <figcaption>
            Sơ đồ minh họa đúng ba bước đã liệt kê bằng chữ.
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="table-title">
        <h2 id="table-title">Dữ liệu mẫu</h2>

        <table>
          <caption>Thời gian tải theo tài nguyên</caption>
          <thead>
            <tr>
              <th scope="col">Tài nguyên</th>
              <th scope="col">Thời gian</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">HTML</th>
              <td>400 ms</td>
            </tr>
            <tr>
              <th scope="row">CSS</th>
              <td>650 ms</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm bài học</h2>

        <form action="/tim-kiem" method="get">
          <label for="q">Từ khóa</label>
          <input id="q" name="q" type="search">
          <button type="submit" class="primary-button">
            Tìm kiếm
          </button>
        </form>
      </section>

      <section aria-labelledby="quiz-title">
        <h2 id="quiz-title">Tự kiểm tra</h2>

        <form action="/bai-tap/css-fallback" method="post">
          <fieldset>
            <legend>
              Điều gì quan trọng nhất khi CSS không tải?
            </legend>

            <label>
              <input type="radio"
                     name="answer"
                     value="usable"
                     required>
              Nội dung và tác vụ vẫn dùng được
            </label>

            <label>
              <input type="radio"
                     name="answer"
                     value="pixel-perfect">
              Mọi pixel giống hệt bản thiết kế
            </label>
          </fieldset>

          <button type="submit" class="primary-button">
            Gửi câu trả lời
          </button>
        </form>
      </section>

      <details>
        <summary>Giải thích thêm về CSS một phần</summary>
        <p>
          Khi một file CSS tải và file khác lỗi,
          hãy kiểm tra màu, trạng thái ẩn và focus.
        </p>
      </details>

      <p>
        <a href="/html/bai-tiep">Đọc bài tiếp theo</a>
      </p>
    </main>

    <aside aria-labelledby="more-title" class="sidebar">
      <h2 id="more-title">Tài liệu liên quan</h2>
      <ul>
        <li><a href="/html/forms">Biểu mẫu HTML</a></li>
        <li><a href="/html/accessibility">Accessibility</a></li>
      </ul>
    </aside>
  </div>

  <footer>
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 27.2. `/assets/base.css`

```css
body {
  max-width: 75rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
  color: #17232f;
  background-color: #fff;
}

a {
  color: #124b93;
  text-decoration: underline;
}

a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

.primary-button {
  color: #fff;
  background-color: #124b93;
  border: 2px solid #124b93;
  font: inherit;
  padding: 0.6rem 1rem;
  cursor: pointer;
}

img {
  max-width: 100%;
  height: auto;
}

table {
  border-collapse: collapse;
}

th,
td {
  border: 1px solid currentColor;
  padding: 0.35rem 0.5rem;
}

fieldset {
  margin-block: 1rem;
}

label {
  display: inline-block;
  margin-block: 0.25rem;
}
```

### 27.3. `/assets/layout.css`

```css
/* Bố cục nâng cao có thể bỏ mà HTML vẫn dùng. */
@supports (display: grid) {
  @media (min-width: 48rem) {
    .page-layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 16rem;
      gap: 2rem;
    }
  }
}

.sidebar {
  border-block-start: 1px solid currentColor;
  padding-block-start: 1rem;
}

@media (min-width: 48rem) {
  .sidebar {
    border-block-start: 0;
    padding-block-start: 0;
  }
}
```

### 27.4. Vì sao thiếu `layout.css` vẫn ổn?

- `main` vẫn đứng trước `aside` trong DOM.
- Link, bảng, form và details vẫn có ngữ nghĩa.
- `base.css` vẫn giữ chữ, nền, focus và cặp màu button.
- Chỉ mất bố cục hai cột hoặc thay đổi vài khoảng cách.

### 27.5. Nếu thiếu `base.css` nhưng layout còn?

- HTML native vẫn đọc được.
- `layout.css` chỉ đặt Grid và ranh giới nhẹ, không bắt buộc màu chữ trắng hay ẩn vùng nào.
- Phải kiểm tra ảnh lớn trên viewport và form native; có thể kém đẹp nhưng không nên chặn tác vụ.
- Không thể đảm bảo mọi browser/thiết bị đều có giao diện như ý, nên cần thực nghiệm.

### 27.6. Nếu cả hai CSS đều lỗi?

Browser còn HTML có semantic: heading, link, table, form, details. Thông điệp của bài vẫn đọc được. Đây là lý do cần bắt đầu từ markup đúng, không phải chỉ sắp xếp lại CSS.

### 27.7. Mục tiêu của ví dụ, không phải cam kết sản phẩm

Các đường dẫn và endpoint là minh họa; phải triển khai thật trên server. Form POST cần xử lý hợp lệ, bảo vệ CSRF/phân quyền theo nhu cầu. CSS ví dụ chưa thay bộ design system hoặc kiểm thử WCAG đầy đủ.

## 28. Ca nghiên cứu: khi chỉ một phần CSS hoạt động

### 28.1. Ca A: CSS màu chữ tới, CSS nền lỗi

**Hiện tượng:** nút nền sáng, chữ trắng không đọc được.

**Dấu hiệu:** `components.css` tải, `theme.css` 404.

**Giải pháp:** đặt cặp màu foreground/background ở baseline component; theme override cùng cặp; chặn từng file rồi kiểm thử lại.

### 28.2. Ca B: overlay hiện nhưng không có nút đóng

**Hiện tượng:** một panel che toàn bộ trang; CSS đóng/ẩn hoặc nút đóng không được tải.

**Dấu hiệu:** phần JS mở widget hoạt động, stylesheet widget bị lỗi.

**Giải pháp:** ưu tiên native `dialog`/`details` nếu phù hợp; cung cấp đường HTML link nền; không ẩn link trước khi mọi phần cần thiết sẵn sàng; kiểm thử Escape/focus và trạng thái.

### 28.3. Ca C: style script thêm muộn làm FOUC

**Hiện tượng:** danh sách bài xuất hiện một cột rồi bị sắp lại thành hai cột, khiến người dùng bấm sai vị trí.

**Dấu hiệu:** layout CSS chỉ được import sau khi JS load.

**Giải pháp:** đưa layout cần thiết vào stylesheet phát hiện sớm khi có ích; giữ DOM order đúng; tránh ẩn trang để che nháy; đo CLS và tác vụ thực.

### 28.4. Ca D: label chỉ là placeholder được “bổ sung” bằng CSS

**Hiện tượng:** input thiếu tên khi author CSS bị tắt; placeholder không đủ.

**Giải pháp:** đặt label text thật trong HTML, `for` trùng `id`, dùng CSS chỉ trình bày. Kiểm tra screen reader khi CSS bật/tắt.

### 28.5. Ca E: CSS `order` đảo menu

**Hiện tượng:** thứ tự focus 1→3→2 trong khi thị giác là 1→2→3.

**Giải pháp:** sửa DOM order, tránh dùng visual order để tạo logic điều hướng; kiểm thử keyboard cả khi CSS đầy đủ.

### 28.6. Ca F: CSS từ CDN thứ ba bị chặn

**Hiện tượng:** icon/font/style cho login widget không hiển thị. User có nút “Đăng nhập” không thể nhận ra.

**Giải pháp:** giữ chữ và form/link login native; cân nhắc self-host asset khi hợp lệ; không dựa vào CDN font để cung cấp tên thao tác.

### 28.7. Ca G: CSS lỗi làm bảng rất rộng

**Hiện tượng:** bảng hơn mười cột vượt viewport; người dùng khó tìm nút “Gửi”.

**Giải pháp:** đánh giá lượng cột và trình tự nội dung; dùng bảng thật khi đúng dữ liệu, cải thiện CSS scroll wrapper khi tải thành công, cung cấp thông tin cốt lõi theo dạng dễ theo dõi, tránh đưa điều khiển thiết yếu sau một bảng vô hạn.

## 29. Ví dụ số liệu để phân biệt hiệu năng và tính chịu lỗi

Giả sử một trang có ba CSS:

| Tệp | Bắt đầu | Hoàn tất | Vai trò |
| --- | ---: | ---: | --- |
| `base.css` | 100 ms | 400 ms | Chữ/nền/focus |
| `layout.css` | 120 ms | 720 ms | Grid |
| `theme.css` | 130 ms | 850 ms | Trang trí |

### 29.1. Không cộng tổng Time thành “trang chờ CSS 1.620 ms”

Thời lượng riêng:

\[
400-100=300\text{ ms}
\]

\[
720-120=600\text{ ms}
\]

\[
850-130=720\text{ ms}
\]

Tổng các thời lượng request:

\[
300+600+720=1620\text{ ms}
\]

Nhưng các request **chạy chồng lấp**, nên từ mốc 0 tới request cuối hoàn tất là **850 ms**, không phải 1.620 ms. Và thời điểm nội dung thực sự hiển thị còn phụ thuộc xử lý HTML, CSS, render, JS và browser.

### 29.2. Nếu `theme.css` 404 thì LCP có chắc tốt hơn?

Không. Browser có thể ngừng chờ một số tài nguyên, nhưng CSS lỗi còn có thể làm nội dung khó đọc, layout thay đổi hoặc khiến ảnh/phần tử LCP khác đi. Cần đo lại **LCP cùng chức năng/khả năng đọc**, không tối ưu bằng cách “làm lỗi stylesheet”.

### 29.3. Cải thiện nhận được đo bằng gì?

Một thay đổi CSS được coi là có ích khi:

- Nội dung cốt lõi không bị giấu.
- Tỷ lệ hoàn tất tác vụ không giảm.
- Focus, contrast và trạng thái lỗi đạt yêu cầu.
- Layout ổn định hơn khi file tùy chọn bị thiếu.
- Tốc độ và bytes không xấu đi không cần thiết.

## 30. Bài tập thực hành

### Bài 1: Phân biệt “không CSS” với “CSS một phần”

Có `base.css`, `layout.css`, `theme.css`. Hãy mô tả ba thử nghiệm khác nhau: tắt tất cả author styles, chặn riêng `theme.css`, và làm `layout.css` tải chậm. Với mỗi thử nghiệm, nêu điều gì được kiểm tra.

### Bài 2: DOM order

Cho:

```html
<div class="layout">
  <aside>Danh sách 30 tài liệu liên quan</aside>
  <main><h1>Bài học chính</h1><p>Nội dung bài.</p></main>
</div>
```

CSS dùng Grid để đặt main bên trái. Khi CSS lỗi, điều gì xảy ra với thứ tự đọc? Viết lại HTML hợp lý.

### Bài 3: Link không có chữ

```html
<a href="/html/bai-2" class="next"></a>
```

```css
.next::after {
  content: "Bài tiếp";
}
```

Hãy sửa để người dùng tìm được link khi CSS không áp dụng.

### Bài 4: Focus outline

`/css/base.css` có `*:focus{outline:none}`. `/css/focus.css` mới định nghĩa focus ring. Nếu `focus.css` 404, tác động là gì và sửa thế nào?

### Bài 5: Form tìm kiếm nền

Viết `form` GET gửi `q` tới `/tim-kiem`, có label và submit button. Giải thích vì sao CSS không cần thiết cho chức năng gửi.

### Bài 6: Thông báo lỗi

Một form báo lỗi bằng viền đỏ CSS mà không có chữ. Hãy thiết kế response HTML đủ rõ khi CSS không tải và có `aria-describedby` phù hợp.

### Bài 7: Màu bị tách file

`components.css` quy định `color:#fff` cho button; `theme.css` quy định `background:#0b57b7`. Đề xuất tổ chức quy tắc có cặp màu dự phòng khi theme lỗi.

### Bài 8: `display:none` và dữ liệu nhạy cảm

Một trang gửi mã bí mật trong HTML rồi dùng CSS để ẩn cho người chưa đăng nhập. Khi file CSS lỗi, mã hiện. Đây là lỗi gì và phải sửa ở đâu?

### Bài 9: `hidden` và `aria-hidden`

Giải thích vì sao `aria-hidden="true"` không phải cách thay thế cho `hidden` khi muốn một vùng có button không được tương tác.

### Bài 10: Feature fallback

Viết CSS có bố cục một cột mặc định, chuyển sang Grid hai cột khi browser hỗ trợ `display:grid` và viewport rộng ít nhất `48rem`.

### Bài 11: `var()` không có token

```css
.button {
  color: var(--text);
  background: var(--bg);
}
```

Nếu file định nghĩa biến không tới, điều gì có thể xảy ra? Hãy thêm fallback và nêu giới hạn của giải pháp.

### Bài 12: CSS preload

```html
<link rel="preload" as="style" href="/css/site.css">
```

Vì sao request có thể hoàn tất nhưng style vẫn không áp dụng? Hãy viết cách khai báo stylesheet bình thường.

### Bài 13: @import lỗi

`site.css` import `theme.css` rồi có quy tắc typography. Nếu import lỗi, có thể kết luận mọi CSS đã biến mất không? Cần xem gì trong DevTools?

### Bài 14: Tắt CSS nhưng form vẫn submit

Một form chỉ có placeholder, JS click handler và button `type=button`. Khi CSS/JS cùng lỗi, người dùng không gửi được. Hãy sửa markup cho form hoạt động.

### Bài 15: Chẩn đoán màn hình trắng

HTML có `h1` và `form` nhưng màn hình trắng khi chỉ một CSS file lỗi. Lập danh sách ít nhất sáu kiểm tra trước khi sửa.

### Bài 16: Tính thời gian request

Ba CSS có khoảng: `base.css` 100–400 ms, `layout.css` 120–720 ms, `theme.css` 130–850 ms. Tính thời lượng mỗi request, tổng thời lượng riêng và khoảng 0 tới request cuối. Giải thích vì sao không phải cùng một số.

### Bài 17: Ma trận đánh giá

Hãy đề xuất tối thiểu tám ca kiểm thử cho trang bài học có form, ảnh, bảng, card Grid và dialog, gồm chặn CSS riêng, no-CSS, CSS chậm, keyboard, zoom và screen reader.

### Bài 18: Bài tổng hợp

Một ứng dụng có:
- HTML chỉ gồm `<div id="root">`.
- JS tải CSS chunk rồi mới tạo form.
- `body{opacity:0}` ở CSS nền.
- Nút có chữ trắng trong `components.css`, nền xanh ở `theme.css`.
- Focus outline bị bỏ ở `base.css`, ring thay thế ở `focus.css`.

Nếu `theme.css` và `focus.css` lỗi đồng thời, người dùng gặp những rủi ro nào? Hãy đề xuất kế hoạch sửa theo mức độ ưu tiên và tiêu chí nghiệm thu khi CSS không tải hoặc chỉ tải một phần.

## 31. Đáp án tham khảo

### Đáp án bài 1

- **Tắt tất cả author styles:** kiểm tra HTML, thứ tự, link/form và semantic có còn dùng được không.
- **Chặn `theme.css`:** kiểm tra trạng thái màu, icon, focus, sự tương phản khi base/layout còn.
- **Làm `layout.css` tải chậm:** kiểm tra quá trình render/FOUC/layout shift và khả năng đọc trước/ sau khi Grid xuất hiện.

Ba thử nghiệm không tương đương nhau.

### Đáp án bài 2

Nếu CSS mất, `aside` đứng trước `main` trong DOM nên người dùng phải đi qua danh sách phụ trước nội dung bài.

Sửa:

```html
<div class="layout">
  <main>
    <h1>Bài học chính</h1>
    <p>Nội dung bài.</p>
  </main>

  <aside aria-label="Tài liệu liên quan">
    <h2>Tài liệu liên quan</h2>
    <p>Danh sách các tài liệu tham khảo.</p>
  </aside>
</div>
```

CSS có thể bố trí thành hai cột mà không làm sai trình tự DOM.

### Đáp án bài 3

```html
<a href="/html/bai-2" class="next">
  Bài tiếp
</a>
```

Có thể dùng `::after` để thêm mũi tên trang trí, nhưng chữ “Bài tiếp” phải có trong HTML.

### Đáp án bài 4

`base.css` vẫn bỏ focus ring, `focus.css` lỗi làm người dùng bàn phím khó xác định vị trí. Bỏ global outline removal; đặt focus style rõ với `outline` phù hợp trong base hoặc giữ UA focus mặc định. Thử lại khi chặn riêng `focus.css` và khi tắt toàn CSS.

### Đáp án bài 5

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
```

Browser tạo query string từ `name=q`; CSS chỉ định kiểu trình bày. Server phải nhận và xử lý yêu cầu.

### Đáp án bài 6

```html
<p role="alert">Chưa thể gửi vì email không hợp lệ.</p>

<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <p id="email-error">Nhập địa chỉ email hợp lệ.</p>

  <input
    id="email"
    name="email"
    type="email"
    aria-invalid="true"
    aria-describedby="email-error"
    required>

  <button type="submit">Gửi lại</button>
</form>
```

Chữ thông báo, nhãn và liên kết lỗi đến trường còn ngay cả khi CSS bị chặn.

### Đáp án bài 7

Có thể cho component định nghĩa cặp màu độc lập:

```css
.primary-button {
  color: #fff;
  background-color: #124b93;
  border: 2px solid #124b93;
}
```

Theme có thể ghi đè foreground/background cùng nhau, và kiểm thử khi riêng từng stylesheet không tải. Tránh đặt màu chữ duy nhất ở file này và nền duy nhất ở file khác.

### Đáp án bài 8

Đây là **lỗi kiểm soát truy cập/dữ liệu**, không chỉ lỗi CSS. Dữ liệu bí mật đã đến client nên có thể bị đọc dù CSS hoạt động. Phải xác thực/phân quyền phía server và **không đưa thông tin không được phép vào response**.

### Đáp án bài 9

`aria-hidden` tác động accessibility tree nhưng không tự ngăn focus/click. Một button có thể vẫn focusable dù bị ẩn khỏi screen reader. Nếu vùng không nên tương tác, dùng cơ chế ẩn/inert/disable phù hợp và kiểm tra focus, thay vì chỉ gắn ARIA.

### Đáp án bài 10

```css
.cards {
  display: block;
}

@supports (display: grid) {
  @media (min-width: 48rem) {
    .cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }
  }
}
```

Bản nền một cột vẫn đọc được khi không hỗ trợ Grid hoặc điều kiện media không khớp.

### Đáp án bài 11

Khi custom property không định nghĩa, khai báo `var()` có thể không hợp lệ ở computed-value time. Có thể thêm:

```css
.button {
  color: var(--text, #fff);
  background-color: var(--bg, #124b93);
}
```

Nhưng một biến được định nghĩa sai hoặc theme chỉ thay một màu vẫn có thể gây tương phản kém. Cần kiểm thử cặp màu và từng tổ hợp CSS.

### Đáp án bài 12

Preload chỉ gợi ý **tải tài nguyên sớm**, không tự áp dụng stylesheet. Khai báo thường:

```html
<link rel="stylesheet" href="/css/site.css">
```

Chỉ thêm preload khi có lý do thực sự và request matching đúng; không tự suy tối ưu nếu link stylesheet đã nằm sớm trong `head`.

### Đáp án bài 13

Không. Import lỗi không có nghĩa mọi quy tắc ở `site.css` và các nguồn CSS khác đều không áp dụng. Xem Network, Console, Styles/Computed để xác định quy tắc nào còn tồn tại, media/cascade/parse và khả năng component có dùng biến được import không.

### Đáp án bài 14

```html
<form action="/dang-ky" method="post">
  <label for="student">Họ tên</label>
  <input
    id="student"
    name="student"
    required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Đường server hoạt động khi JS bị lỗi. Server phải validate, kiểm tra quyền và trả trạng thái; không phụ thuộc CSS/JS để thực hiện tác vụ gốc.

### Đáp án bài 15

Kiểm tra:

1. DOM thực có nội dung không?
2. Computed style của body/main có `opacity:0`?
3. Có `display:none`/`visibility:hidden` trên vùng cha?
4. Có lớp JS phải gắn mới hiện nội dung?
5. File CSS chứa trạng thái “ready” có lỗi không?
6. Có CSS từ file khác ghi đè do cascade không?
7. Console có lỗi JS/CSP/MIME không?
8. Network có request CSS 404/blocked không?
9. Thử tắt toàn author styles xem nội dung hiện lại không.

Sửa gốc logic ẩn nội dung, không chỉ ép `z-index` cao hơn.

### Đáp án bài 16

Thời lượng:

\[
400-100=300\text{ ms}
\]

\[
720-120=600\text{ ms}
\]

\[
850-130=720\text{ ms}
\]

Tổng riêng:

\[
300+600+720=1620\text{ ms}
\]

Mốc từ bắt đầu điều hướng tới request CSS cuối hoàn tất: **850 ms**. Các request chồng lấp nên không được lấy tổng 1.620 ms làm thời gian trang. Mốc paint/LCP còn cần thông tin render.

### Đáp án bài 17

Ví dụ các ca:

1. Tắt tất cả author styles.
2. Chặn CSS nền riêng.
3. Chặn CSS layout riêng.
4. Chặn CSS theme riêng.
5. CSS chậm có throttling.
6. Browser không hỗ trợ Grid.
7. Dùng Tab/Shift+Tab và focus visible.
8. Zoom 200–400%/viewport hẹp.
9. Screen reader đọc heading, link, label và bảng.
10. Mô phỏng form validation error khi CSS lỗi.
11. Chặn ảnh và kiểm tra alt/bản chữ.
12. Kiểm tra dialog/detail native khi style mất.
13. Bật forced colors và reduced motion.
14. Thử có JS và không JS.

Với mỗi ca, ghi tác vụ còn hoàn thành được hay không, không chỉ số request.

### Đáp án bài 18

Các rủi ro:

- HTML chỉ có root nên nếu JS/chunk lỗi, có thể không có form/nội dung.
- `body{opacity:0}` tạo nguy cơ màn hình trắng nếu code trạng thái không mở được.
- `components.css` có chữ trắng nhưng `theme.css` lỗi nền: nút khó đọc.
- `base.css` xóa focus nhưng `focus.css` lỗi: không biết điều khiển nào đang focus.
- Các phụ thuộc CSS/JS làm khó dự đoán giao diện khi mạng chập chờn.

Kế hoạch theo ưu tiên:

1. Đưa heading, nội dung cốt lõi, link và form native vào HTML/server.
2. Bỏ cơ chế ẩn toàn body chờ JS/style.
3. Giữ UA focus hoặc đưa focus replacement vào base không phụ thuộc file khác.
4. Đặt cặp màu button ở component baseline.
5. Bổ sung CSS Grid chỉ như enhancement, không dùng để sửa DOM order.
6. Chặn riêng từng CSS và hai file cùng lúc, kiểm tra form, focus, contrast và nội dung.
7. So sánh cold/warm, CSS chậm, no-JS, zoom và screen reader.
8. Xác nhận server xử lý form và thông báo lỗi rõ.

Tiêu chí nghiệm thu: người dùng đọc, điều hướng, nhận biết trạng thái và gửi form được khi toàn bộ CSS không tải; khi chỉ theme/focus CSS lỗi, nút vẫn đọc được và focus vẫn thấy rõ.

## 32. Checklist xuất bản: đánh giá CSS không tải hoặc tải một phần

1. **Mục tiêu:** đã xác định tác vụ cốt lõi chưa?
2. **HTML nguồn:** nội dung chính hiện ngay cả khi JS/CSS không tải?
3. **Heading:** cấp heading đúng và thứ tự có nghĩa?
4. **Landmark:** `main`, `nav`, `aside` dùng đúng mục đích?
5. **DOM order:** thứ tự đọc đúng không cần Grid/Flex?
6. **Focus order:** có khớp logic nhìn và tác vụ?
7. **Skip link:** có `href` thật tới nội dung chính?
8. **Navigation:** các liên kết quan trọng có text trong HTML?
9. **Pseudo-elements:** không chứa tên/hướng dẫn duy nhất?
10. **Background:** không chứa thông điệp cốt lõi duy nhất?
11. **Icon font:** điều khiển vẫn có tên nếu glyph mất?
12. **Ảnh:** có alt và kích thước phù hợp?
13. **Sơ đồ:** có nội dung chữ/bảng khi phức tạp?
14. **Danh sách:** dùng `ol`/`ul` đúng ngữ nghĩa?
15. **Bảng:** có caption/header và giữ quan hệ dữ liệu?
16. **Code:** có `pre`/`code` và cách đọc trên viewport hẹp?
17. **Form:** có action/method/name và button submit?
18. **Label:** không chỉ dựa vào placeholder?
19. **Validation:** server kiểm tra dữ liệu và trả lỗi rõ?
20. **Lỗi:** có chữ/`aria-describedby`, không chỉ màu?
21. **Nội dung ẩn:** không dùng CSS làm bảo mật?
22. **Hidden state:** `hidden`/CSS/ARIA không mâu thuẫn?
23. **Opacity:** không để điều khiển vô hình vẫn focusable vô ý?
24. **CSS nền:** có cặp màu foreground/background dùng được?
25. **Theme:** file theme lỗi không làm chữ/nền mất tương phản?
26. **Focus:** không có global outline removal thiếu fallback?
27. **Font:** có font fallback hỗ trợ tiếng Việt?
28. **Chiều cao:** không cắt label khi zoom/font thay?
29. **Layout:** không dùng CSS visual order để sửa DOM sai?
30. **Responsive:** layout một cột còn đọc được?
31. **`@supports`:** có fallback trước rule nâng cao?
32. **CSS custom properties:** `var()` có fallback khi phù hợp?
33. **Partial theme:** đã thử biến chỉ được định nghĩa một phần?
34. **`@import`:** có kiểm tra khi file nhập lỗi?
35. **`@layer`:** đã hiểu cascade priority và browser support?
36. **Media:** `media` trên link và query phù hợp?
37. **Preload:** không nhầm tải sớm với áp dụng stylesheet?
38. **Async CSS:** không giấu toàn trang chờ style?
39. **CSS chunks:** đã thử route/widget CSS 404?
40. **JS-only widget:** không khóa link nền khi style không sẵn?
41. **Native:** đã cân nhắc `details`/`dialog`/form trước custom widgets?
42. **Keyboard:** Tab, Shift+Tab, Enter, Space hoạt động?
43. **Screen reader:** name/role/state đầy đủ?
44. **Focus:** ring nhìn được ở cả no-CSS và partial-CSS?
45. **Contrast:** chữ, nút, lỗi, placeholder có tương phản?
46. **Forced colors:** trạng thái/ranh giới không mất nghĩa?
47. **Reduced motion:** không phụ thuộc animation để báo trạng thái?
48. **Zoom:** thử viewport hẹp và phóng to 200–400%?
49. **No CSS:** đã thử tắt toàn author styles?
50. **Partial CSS:** đã chặn từng file và tổ hợp quan trọng?
51. **Slow CSS:** đã thử throttling mà không đồng nhất với 404?
52. **Cache:** có xác minh thật file bị chặn, không do memory cache?
53. **CSP/MIME:** đã kiểm tra khi CSS 200 nhưng không áp dụng?
54. **Computed:** biết rule nào tạo màu/ẩn/focus cuối cùng?
55. **Performance:** có xem render/FOUC/CLS khi CSS đến muộn?
56. **Endpoint:** form/link phải triển khai trên server thật?
57. **Bảo mật:** không bỏ CSP/chia sẻ dữ liệu vì muốn “lỗi ít”?
58. **Ghi nhận:** báo cáo có môi trường, bước tái hiện và bằng chứng?
59. **Ưu tiên:** phân biệt mất tác vụ với khác biệt thẩm mỹ?
60. **Nghiệm thu:** người dùng thật có thể đọc và hoàn thành tác vụ?

## 33. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Document structure and semantics:** https://html.spec.whatwg.org/multipage/semantics.html
- **WHATWG HTML Living Standard — Forms:** https://html.spec.whatwg.org/multipage/forms.html
- **CSS Cascading and Inheritance (W3C):** https://www.w3.org/TR/css-cascade-5/
- **MDN — Introduction to the CSS cascade:** https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_cascade/Cascade
- **MDN — CSS @supports:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@supports
- **MDN — CSS @import:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@import
- **MDN — CSS @layer:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@layer
- **MDN — CSS custom properties and var():** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/var
- **MDN — HTML hidden attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden
- **MDN — CSS :focus-visible:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-visible
- **MDN — display:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/display
- **MDN — Responsive design:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout/Responsive_Design
- **MDN — HTML and accessibility:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML
- **W3C WAI — Forms tutorial:** https://www.w3.org/WAI/tutorials/forms/
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/
- **Chrome for Developers — Network panel:** https://developer.chrome.com/docs/devtools/network/
- **Chrome for Developers — CSS overview:** https://developer.chrome.com/docs/devtools/css-overview/

Các URL, endpoint, tên tệp và số liệu timing trong bài đều là **ví dụ học tập**. DevTools và cách browser xử lý CSS streaming, tải có điều kiện, các tầng cache hoặc lỗi policy có thể thay đổi theo phiên bản; cần kiểm thử trên môi trường mục tiêu. Chưa có kết luận hiệu năng/accessibility cho một sản phẩm thực nếu chưa thu bằng chứng phù hợp.

## 34. Tổng kết: ba câu hỏi bắt buộc trước khi nói trang chịu lỗi

### 34.1. Khi **toàn bộ CSS không tải**, nội dung có còn nghĩa?

Tìm trong HTML thật: heading, đoạn văn, danh sách, bảng, link, form và văn bản thay thế. Nếu nội dung chính chỉ nằm trong `content:"..."`, background image hoặc UI sinh sau JS, cần sửa ở tầng markup/kiến trúc.

### 34.2. Khi **chỉ một phần CSS hoạt động**, có trạng thái nguy hiểm không?

Chặn từng file: theme, component, layout, focus, widget. Kiểm tra đặc biệt chữ/nền, focus ring, panel bị ẩn, nút vô hình, thứ tự DOM so với thứ tự thị giác và form error.

### 34.3. Khi CSS tới muộn, người dùng có bị khóa trong lúc chờ không?

Dùng throttling để phân biệt render-blocking, FOUC và giao diện bị ẩn bởi script/CSS. Không sửa FOUC bằng cách làm trắng trang vô thời hạn. Bảo đảm link và nội dung HTML nền là con đường đáng tin.

**Ghi nhớ:** Một trang HTML chịu lỗi không cần giữ toàn bộ kiểu dáng nếu stylesheet thất bại. Điều phải giữ là **khả năng hiểu, điều hướng, nhập và gửi dữ liệu**. CSS đầy đủ, CSS mất hoàn toàn và CSS chỉ hoạt động một phần là **ba tình huống khác nhau**; trạng thái một phần đôi khi nguy hiểm nhất vì màu, focus hoặc cơ chế ẩn/hiện có thể bị lệch. Hãy viết HTML semantic đúng thứ tự, không giấu thông tin bằng CSS, giữ cặp màu/focus dự phòng, dùng Grid/Flex như enhancement, và kiểm thử bằng DevTools kết hợp bàn phím, zoom, screen reader và tác vụ thật trước khi kết luận trang chịu lỗi đạt yêu cầu.
