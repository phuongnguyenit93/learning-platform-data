# Kiểm tra heading, landmark, label, alt và tên truy cập

Một trang học HTML trông có vẻ hoàn chỉnh: tiêu đề lớn ở đầu trang, thanh điều hướng màu xanh, các ô nhập có chữ gợi ý, biểu tượng kính lúp để tìm kiếm và hình minh họa bên cạnh bài đọc. Nhưng khi dùng bàn phím hoặc trình đọc màn hình, người học có thể gặp một giao diện khác:

- Dòng chữ to chỉ là `<div class="title">`, nên không xuất hiện trong danh sách heading.
- Thanh menu dùng `<div>` mà không có landmark điều hướng.
- Ô email chỉ có `placeholder`, nên tên điều khiển không ổn định khi người dùng nhập dữ liệu.
- Nút kính lúp không có tên truy cập, công nghệ hỗ trợ chỉ thông báo “button”.
- Ảnh chỉ có tên tệp `img-004.png` thay vì mô tả ý nghĩa của sơ đồ.

Đây không chỉ là lỗi trang trí. Chúng ảnh hưởng trực tiếp tới khả năng **hiểu cấu trúc, tìm nội dung, nhập dữ liệu và thao tác**. Một trang có HTML parse thành DOM hợp lệ vẫn có thể **không đạt yêu cầu ngữ nghĩa hoặc khả năng tiếp cận**.

Bài thuộc chương **Kiểm tra và gỡ lỗi** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; hiểu cách trình duyệt tạo DOM, tải tài nguyên và giữ nội dung hữu ích khi tải chậm hoặc lỗi. Vì vậy, việc kiểm tra không dừng ở ảnh chụp giao diện: phải kiểm tra **DOM thật, cây trợ năng (*accessibility tree*), tên truy cập và hành vi khi có/không có tài nguyên phụ trợ**.

Sau bài, bạn có thể:

1. Kiểm tra thứ tự và mức heading `<h1>`–`<h6>` theo cấu trúc nội dung.
2. Nhận diện các landmark `banner`, `main`, `navigation`, `complementary`, `contentinfo`, `search` và `region` khi thích hợp.
3. Kiểm tra quan hệ `<label>` với `<input>`, `<select>`, `<textarea>`, nhóm `<fieldset>/<legend>` và thông báo lỗi.
4. Viết và đánh giá `alt` theo vai trò ảnh: thông tin, trang trí, chức năng, phức tạp.
5. Giải thích **accessible name** khác **accessible description**, văn bản nhìn thấy và `title`.
6. Sử dụng công cụ kiểm tra HTML, DevTools Accessibility, kiểm tra tự động và công nghệ hỗ trợ như những nguồn bằng chứng bổ sung nhau.
7. Gỡ lỗi trang có heading giả, landmark trùng, tên nút thiếu, ID trùng và cập nhật DOM làm hỏng liên kết nhãn.
8. Tạo checklist và quy trình kiểm thử có thể lặp lại trước khi xuất bản.

## 1. Năm đối tượng cần kiểm tra và câu hỏi tương ứng

| Đối tượng | Câu hỏi kiểm tra | Lỗi thường thấy |
| --- | --- | --- |
| **Heading** | Người dùng có thể hiểu các phần và thứ bậc nội dung không? | Chữ to không phải heading; mức heading bị chọn chỉ vì cỡ chữ. |
| **Landmark** | Người dùng có thể nhanh chóng đến nội dung chính, điều hướng, tìm kiếm, phần bổ trợ và chân trang không? | Không có `main`; nhiều `nav` không tên; `section` được gắn region vô tội vạ. |
| **Label** | Mỗi điều khiển nhập liệu có tên mô tả đúng mục đích không? | Chỉ có placeholder; `for` sai ID; radio không có tên nhóm. |
| **Alt** | Nội dung hay chức năng của ảnh có được thay thế đúng khi không nhìn thấy ảnh không? | Tên tệp; “ảnh” vô nghĩa; ảnh trang trí bị đọc lặp; nút ảnh không tên. |
| **Accessible name** | Công nghệ hỗ trợ công bố phần tử này với tên gì, từ đâu ra? | Icon button không tên; `aria-label` sai; `aria-labelledby` trỏ thiếu ID. |

Đừng bắt đầu bằng câu hỏi “Trang có bao nhiêu thuộc tính ARIA?”. Nên bắt đầu từ **nội dung và tác vụ người dùng cần làm**. HTML native đúng ngữ nghĩa thường cung cấp nền tảng tốt hơn việc gắn nhiều role/ARIA vào các `div` chung chung.

## 2. Bốn lớp kiểm tra: nguồn, DOM, cây trợ năng, trải nghiệm

Khi gỡ lỗi, phân biệt:

```text
HTML nguồn được máy chủ trả về
               |
               v
HTML parser tạo DOM (có thể tự sửa markup)
               |
               v
JavaScript thay/đổi thêm nút DOM
               |
               v
Trình duyệt suy diễn role, name, state, description
               |
               v
Accessibility tree gửi thông tin tới công nghệ hỗ trợ
               |
               v
Người dùng thao tác bằng bàn phím, giọng đọc, cảm ứng...
```

Ví dụ nguồn HTML có `<label for="email">`, nhưng JavaScript sau đó thay input và đổi `id`. Đọc source có thể thấy đúng, còn **DOM hiện tại đã sai**.

Hoặc DOM có:

```html
<button type="button" aria-label="Tìm kiếm">
  <svg aria-hidden="true" viewBox="0 0 24 24">
    <circle cx="10" cy="10" r="7"></circle>
  </svg>
</button>
```

Màn hình chỉ hiện icon, nhưng công nghệ hỗ trợ có thể nhận tên **“Tìm kiếm”** nhờ `aria-label`.

**Quy tắc:** Không dùng một ảnh chụp hay chỉ một đoạn View Source làm bằng chứng đủ cho trợ năng. Đối chiếu **Elements/DOM**, tab **Accessibility** và thử thao tác thực tế.

## 3. Quy trình kiểm tra một trang theo thứ tự có ích

Một quy trình thực tế:

1. Xác định tác vụ: người học đọc bài, tìm phần, điền form, mở link, xem sơ đồ.
2. Đọc cấu trúc HTML nguồn và DOM hiện tại.
3. Kiểm tra **heading** theo thứ bậc nội dung.
4. Kiểm tra **landmark** và tên các vùng quan trọng.
5. Kiểm tra **label** và nhóm điều khiển của form.
6. Kiểm tra **alt** và ảnh đóng vai trò chức năng.
7. Kiểm tra **accessible name/description/state** của nút, link, input và vùng.
8. Thử **chỉ dùng bàn phím**, phóng to chữ và công nghệ hỗ trợ.
9. Thử khi CSS, JavaScript, ảnh hoặc kết nối bị lỗi.
10. Sửa HTML theo nguyên nhân gốc, kiểm tra lại toàn bộ luồng thao tác.

Phương pháp này tránh việc tìm được một lỗi rồi lập tức thêm `aria-label` vào mọi phần tử. Có thể vấn đề thật nằm ở **heading giả**, **label không liên kết**, **ID trùng** hoặc **tên link không mô tả đích**.

## 4. Heading là cấu trúc nội dung, không phải kích thước chữ

HTML cung cấp sáu mức heading: `<h1>` tới `<h6>`. Chúng diễn đạt **thứ bậc nội dung**, không tự quy định mức độ quan trọng về mặt nghiệp vụ.

Ví dụ hợp lý:

```html
<main>
  <h1>Học HTML cơ bản</h1>

  <section>
    <h2>Cấu trúc tài liệu</h2>
    <p>...</p>

    <h3>Phần tử head</h3>
    <p>...</p>

    <h3>Phần tử body</h3>
    <p>...</p>
  </section>

  <section>
    <h2>Biểu mẫu HTML</h2>
    <p>...</p>
  </section>
</main>
```

Cấu trúc logic:

```text
H1 Học HTML cơ bản
  H2 Cấu trúc tài liệu
    H3 Phần tử head
    H3 Phần tử body
  H2 Biểu mẫu HTML
```

Người dùng trình đọc màn hình thường có thể di chuyển qua các heading theo mức và xem danh sách heading. Điều này chỉ hữu ích nếu markup diễn đạt **cấu trúc thực**.

## 5. Không dùng CSS để giả heading

Ví dụ sai về ngữ nghĩa:

```html
<div class="large-title">Học HTML cơ bản</div>
<p class="section-title">Biểu mẫu HTML</p>
```

```css
.large-title { font-size: 2rem; font-weight: 700; }
.section-title { font-size: 1.5rem; font-weight: 700; }
```

Mắt có thể nhận biết hai dòng là tiêu đề, nhưng các phần tử vẫn là `div` và `p` trong DOM. CSS không biến chúng thành heading semantic.

Cách sửa:

```html
<h1>Học HTML cơ bản</h1>
<h2>Biểu mẫu HTML</h2>
```

Nếu muốn thay hình thức, dùng CSS lên heading thật:

```css
h1 { font-size: 2rem; }
h2 { font-size: 1.5rem; }
```

**Đừng chọn `h4` vì kiểu chữ mặc định nhỏ** trong khi nội dung thực sự là mục cấp 2. Chọn mức theo cấu trúc, sau đó chỉnh kiểu bằng CSS.

## 6. Mức heading và hiện tượng nhảy cấp

Ví dụ cần xem xét:

```html
<h1>Học HTML</h1>
<h3>Liên kết và URL</h3>
<h5>URL tương đối</h5>
```

Mức heading từ `h1` sang `h3` rồi `h5` có thể làm người đọc không biết phần cấp 2 và cấp 4 nằm ở đâu.

Cách tổ chức thường rõ hơn:

```html
<h1>Học HTML</h1>
<h2>Liên kết và URL</h2>
<h3>URL tương đối</h3>
```

**Phân biệt lỗi và khuyến nghị:** Nhảy mức heading không tự động chứng minh một tài liệu vi phạm mọi tiêu chí WCAG hoặc không hợp lệ theo cú pháp HTML. Nhưng nó thường là **dấu hiệu cấu trúc khó hiểu**, cần đánh giá trong ngữ cảnh nội dung. Tránh nhảy cấp không có lý do.

Tương tự, HTML không mặc định cấm mọi trang có nhiều `h1`. Tuy nhiên với **trang bài học thông thường**, một `h1` cho chủ đề chính, `h2` cho các phần lớn và `h3` cho phần con thường dễ hiểu, dễ bảo trì hơn.

## 7. `<section>` không tự làm heading bên trong đổi cấp

Ví dụ:

```html
<h1>Bài học HTML</h1>
<section>
  <h1>Biểu mẫu</h1>
</section>
```

Không nên giả định trình duyệt tự tính `h1` thứ hai thành heading cấp 2 chỉ vì nó nằm trong `section`. **Các mức `h1`–`h6` được khai báo tường minh**, không có cơ chế outline tự động phổ quát để “giảm cấp” như ý tác giả.

Nếu “Biểu mẫu” là phần của bài “Bài học HTML”, viết:

```html
<h1>Bài học HTML</h1>
<section aria-labelledby="form-heading">
  <h2 id="form-heading">Biểu mẫu</h2>
</section>
```

Ở ví dụ này, `aria-labelledby` đặt tên cho `section` để nó có thể trở thành một **region landmark có tên** trong ánh xạ trợ năng phù hợp. Nếu không cần thêm một landmark region, không nhất thiết phải đặt `aria-labelledby` lên mọi `section`.

## 8. Heading phải mô tả đúng phần theo sau

Một trang có đủ `h1`–`h3` vẫn có thể khó dùng nếu heading chung chung:

```html
<h2>Thông tin</h2>
<h2>Chi tiết</h2>
<h2>Xem thêm</h2>
```

Các tên này không giúp người học tìm phần đang cần. Trong bài học cụ thể, tốt hơn:

```html
<h2>Cách liên kết nhãn với ô nhập</h2>
<h2>Kiểm tra lỗi biểu mẫu</h2>
<h2>Ví dụ thực hành và đáp án</h2>
```

Không bắt buộc mọi heading phải thật dài; mục tiêu là **nhận diện được phần và phân biệt được với heading khác**. Nếu hai vùng cùng có heading “Thông tin”, cân nhắc đặt tên cụ thể hơn.

Kiểm tra bằng cách chỉ đọc **danh sách heading** mà không xem đoạn văn: người đọc có hình dung được cấu trúc và tìm phần cần đến không?

## 9. Heading ẩn và heading được tạo động

Một giao diện có thể sử dụng `hidden` để ẩn một panel:

```html
<section id="dap-an" hidden>
  <h2>Đáp án bài tập</h2>
  <p>...</p>
</section>
```

Trong trạng thái ẩn, heading thường không xuất hiện như một heading đang hiện trong cây trợ năng. Khi hiển thị panel, heading trở thành phần nội dung có thể điều hướng.

Nếu JavaScript thay `innerHTML` của panel, heading có thể bị xóa hoặc đổi cấp. Cần kiểm tra **sau mỗi trạng thái tương tác**, không chỉ lúc vừa tải trang.

Đừng tạo một heading ẩn chỉ để “có đủ h1” nếu nó không giúp hiểu giao diện. Nếu có tiêu đề hỗ trợ công nghệ hỗ trợ và muốn ẩn **chỉ về mặt thị giác**, cần kỹ thuật visually-hidden đúng, không dùng `display:none`/`hidden` rồi kỳ vọng screen reader vẫn truy cập được.

## 10. Landmark là gì?

**Landmark** là các vùng có vai trò định hướng trang; chúng giúp người dùng công nghệ hỗ trợ chuyển nhanh tới khu vực quan trọng.

Một số phần tử HTML thường mang landmark role ngầm định:

| HTML | Landmark thường có | Lưu ý |
| --- | --- | --- |
| `<main>` | `main` | Nội dung chính riêng của trang. |
| `<nav>` | `navigation` | Điều hướng. |
| `<header>` ở cấp trang phù hợp | `banner` | Header trong `article/section` không mặc định là banner của trang. |
| `<footer>` ở cấp trang phù hợp | `contentinfo` | Footer trong một `article` không mặc định là contentinfo toàn trang. |
| `<aside>` | `complementary` | Thông tin bổ trợ liên quan, không phải mọi ghi chú đều cần aside. |
| `<form>` có accessible name phù hợp | `form` | Form không tên không nhất thiết xuất hiện như form landmark. |
| `<search>` hoặc vùng có `role="search"` | `search` | Dành cho chức năng tìm kiếm theo ngữ nghĩa, xét hỗ trợ môi trường. |
| `<section>` có accessible name phù hợp | `region` | Không nên tạo quá nhiều region không cần thiết. |

Không có nghĩa mỗi trang bắt buộc dùng **tất cả** loại landmark. Trang có bài đọc tĩnh có thể chỉ cần banner, main, nav và contentinfo khi phù hợp.

## 11. Một bộ khung trang có landmark rõ ràng

Ví dụ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học kiểm tra HTML</title>
</head>
<body>
  <header>
    <p><strong>Học WEB_HTML</strong></p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Danh mục bài học</a>
    </nav>
  </header>

  <main id="noi-dung-chinh">
    <h1>Kiểm tra HTML dễ tiếp cận</h1>
    <p>Học cách kiểm tra heading, landmark và biểu mẫu.</p>
  </main>

  <footer>
    <p>Thông tin và hỗ trợ khóa học.</p>
  </footer>
</body>
</html>
```

Trong ngữ cảnh trực tiếp dưới `body` thích hợp, `header` thường ánh xạ thành banner, `main` thành main, `nav` thành navigation, `footer` thành contentinfo.

**Lưu ý:** Quy tắc landmark của `header/footer` phụ thuộc **ngữ cảnh tổ tiên**. Không phải mọi thẻ `header` trong mọi thành phần đều tạo banner mới.

## 12. `<header>` và `<footer>` bên trong bài viết

Ví dụ:

```html
<main>
  <article>
    <header>
      <h2>Cách kiểm tra biểu mẫu</h2>
      <p>Hướng dẫn cho người học HTML.</p>
    </header>

    <p>Đầu tiên, kiểm tra nhãn của từng ô nhập.</p>

    <footer>
      <p>Biên tập học liệu: nhóm nội dung.</p>
    </footer>
  </article>
</main>
```

`header` và `footer` của `article` ở đây là phần mở/kết của **bài viết**, không phải banner/contentinfo toàn trang.

Một lỗi gỡ sai là thấy nhiều `header` rồi kết luận tất cả đều trùng `banner`. Hãy kiểm tra **computed role trong Accessibility tree**, không chỉ đếm tag.

Nếu thật sự có nhiều banner/contentinfo cấp trang không chủ ý, hãy xem lại cấu trúc và role trước khi thêm `aria-label` nhằm che lỗi.

## 13. `<main>` và đường tắt tới nội dung chính

Với trang bài học, nên có một **nội dung chính** được xác định rõ:

```html
<a class="skip-link" href="#main-content">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
  </nav>
</header>

<main id="main-content" tabindex="-1">
  <h1>Học HTML</h1>
  <p>...</p>
</main>
```

Một CSS gợi ý giúp skip link nổi bật khi focus:

```css
.skip-link {
  position: absolute;
  inset-inline-start: 0.5rem;
  inset-block-start: 0.5rem;
  transform: translateY(-180%);
  background: #ffffff;
  color: #000000;
  padding: 0.5rem;
}

.skip-link:focus {
  transform: translateY(0);
}
```

Khi CSS không tải, liên kết vẫn là HTML thật. `tabindex="-1"` có thể giúp đích nhận focus khi điều hướng fragment trong những tình huống phù hợp; không đưa `main` vào thứ tự Tab bình thường.

**Điểm kiểm tra:** Chỉ dùng Tab và Enter để thử skip link, xem người dùng có thực sự đến nội dung chính không. `<main>` giúp landmark navigation; skip link giúp cả người dùng bàn phím có đường bỏ qua khối điều hướng lặp.

## 14. Hai vùng `<nav>` cần được phân biệt

Một trang có điều hướng chính và mục lục bài:

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<main>
  <h1>Kiểm tra HTML</h1>

  <nav aria-label="Mục lục bài học">
    <a href="#heading">Heading</a>
    <a href="#label">Nhãn biểu mẫu</a>
  </nav>
</main>
```

Tên **Điều hướng chính** và **Mục lục bài học** giúp người dùng phân biệt hai navigation landmarks.

Không nhất thiết cần `aria-label` cho một `nav` duy nhất dễ hiểu trong trang nhỏ. Tuy nhiên, khi có **nhiều landmark cùng vai trò**, tên phân biệt là một cách rất hữu ích.

`aria-label` ở đây **đặt tên cho vùng**, không thay thế text của liên kết bên trong. Mỗi `<a>` vẫn phải có tên mô tả đích.

## 15. `<section>` và `<aside>`: tránh landmark thừa

`<section>` được dùng để nhóm một phần nội dung có chủ đề. Khi có **accessible name**, nó có thể được ánh xạ thành landmark `region`:

```html
<section aria-labelledby="forms-title">
  <h2 id="forms-title">Kiểm tra biểu mẫu</h2>
  <p>...</p>
</section>
```

Không cần gắn `aria-label="..."` lên mọi `section` chỉ để có nhiều vùng. **Quá nhiều landmark** làm thao tác chuyển vùng trở nên tốn công.

`<aside>` thường mang vai trò `complementary`:

```html
<aside aria-labelledby="tips-title">
  <h2 id="tips-title">Mẹo sử dụng bàn phím</h2>
  <p>Nhấn Tab để chuyển qua các điều khiển.</p>
</aside>
```

Nếu có nhiều aside, tên vùng cụ thể giúp phân biệt. Nhưng đừng chuyển mọi hộp màu hay ghi chú ngắn thành `aside` theo thói quen.

## 16. Form và search landmark

Một biểu mẫu có tên rõ giúp người dùng nhận diện mục đích:

```html
<form action="/tim-kiem" method="get"
      role="search"
      aria-label="Tìm bài học">
  <label for="search-query">Từ khóa</label>
  <input id="search-query" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

`role="search"` phù hợp nếu toàn form thật sự là **công cụ tìm kiếm**. Không gắn role search cho form đăng ký lớp hoặc đặt hàng.

Một `<form>` thông thường có accessible name có thể được nhận là `form` landmark:

```html
<form action="/dang-ky" method="post"
      aria-labelledby="signup-title">
  <h2 id="signup-title">Đăng ký nhận tài liệu</h2>

  <label for="signup-email">Email</label>
  <input id="signup-email" name="email"
         type="email" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Không phải mọi `<form>` không tên đều được trình bày như landmark riêng. Nếu đã có heading, liên kết tên `aria-labelledby` có thể phù hợp khi cần phân biệt nhiều form.

Với các trình duyệt hiện đại, phần tử `<search>` là một tùy chọn native cho vùng tìm kiếm, nhưng nên thử hỗ trợ ở môi trường đích. `form role="search"` là mẫu dễ nhận diện khi xây ví dụ tương thích.

## 17. Landmark không thay thế heading và ngược lại

Ví dụ một trang chỉ có:

```html
<main>
  <p>Nội dung bài học về ảnh.</p>
</main>
```

`main` cho biết nội dung chính, nhưng người dùng vẫn thiếu **tên/chủ đề bài** để hiểu trang.

Ví dụ khác:

```html
<h1>Nội dung chính</h1>
<nav><a href="/">Trang chủ</a></nav>
<p>Đoạn dài...</p>
```

Có h1 không đồng nghĩa đã có `main` landmark. Heading và landmark phục vụ **hai kiểu điều hướng bổ sung nhau**:

- Heading: cấu trúc, chủ đề và các mục con.
- Landmark: vùng chức năng hoặc vùng quan trọng của trang.

Một trang tốt thường dùng **cả hai** khi nội dung có độ phức tạp phù hợp.

## 18. `<label>`: tên của điều khiển nhập liệu

Phần tử `<label>` đặt nhãn cho **labelable form controls** như nhiều loại `input` (ngoại trừ một số như `type=hidden`), `select`, `textarea` và `button`.

Mẫu explicit label:

```html
<label for="email">Địa chỉ email</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required
>
```

Quan hệ được thiết lập bằng:

- `for="email"` trên `label`.
- `id="email"` duy nhất trên input tương ứng.

`name="email"` có chức năng gửi dữ liệu, **không thay `id` để liên kết nhãn**. Nhãn có thể được bấm để focus/chọn điều khiển theo loại control.

Một nhãn tốt mô tả **dữ liệu người dùng cần nhập**, không chỉ “Ô số 1” hoặc “Nhập ở đây”.

## 19. Explicit và implicit label

**Explicit**: dùng `for` trỏ tới `id`.

```html
<label for="full-name">Họ và tên</label>
<input id="full-name" name="fullName" type="text">
```

**Implicit**: bọc điều khiển trong `label`.

```html
<label>
  Họ và tên
  <input name="fullName" type="text">
</label>
```

Cả hai đều có thể cung cấp tên truy cập cho điều khiển khi dùng đúng ngữ cảnh. Explicit label thường hữu ích khi bố cục tách nhãn và input.

Không làm:

```html
<label for="wrong-id">Họ và tên</label>
<input id="full-name" name="fullName">
```

Ở đây `for` không trỏ đúng, nên một dòng chữ nhìn giống nhãn có thể **không trở thành label của input**.

Cũng không nên bọc nhiều **labelable controls** không liên quan trong cùng một `label`. Mỗi ô cần quan hệ nhãn rõ, với nhóm điều khiển dùng `fieldset/legend` khi phù hợp.

## 20. `placeholder` không thay thế nhãn

Ví dụ:

```html
<input
  id="email"
  name="email"
  type="email"
  placeholder="Ví dụ: ban@example.org"
>
```

`placeholder` hiển thị **gợi ý định dạng**, nhưng không phải lựa chọn tốt để thay tên trường vì:

- Có thể biến mất khi người dùng nhập.
- Có thể có tương phản kém.
- Không mô tả đầy đủ mục đích hoặc tình trạng bắt buộc.
- Tùy trình duyệt/công nghệ hỗ trợ, nó có thể được dùng làm nguồn tên dự phòng cho một số control, nhưng **không bảo đảm trải nghiệm tương đương label hiển thị**.

Cách viết:

```html
<label for="email">Địa chỉ email (bắt buộc)</label>
<input
  id="email"
  name="email"
  type="email"
  placeholder="Ví dụ: ban@example.org"
  autocomplete="email"
  required
>
```

`required` đánh dấu kiểm tra bắt buộc trong HTML, nhưng chữ “(bắt buộc)” giúp người dùng nhận biết bằng văn bản; phải giữ quy tắc tương ứng ở máy chủ. Nếu form có nhiều trường bắt buộc, có thể có hướng dẫn chung miễn người dùng vẫn hiểu rõ trường nào yêu cầu nhập.

## 21. Nhãn, hướng dẫn và thông báo lỗi là ba loại nội dung

Một ô email có:

1. **Label**: điều khiển này là gì?
2. **Description/instruction**: cần nhập theo quy tắc nào?
3. **Error**: hiện có vấn đề gì cần sửa?

Ví dụ:

```html
<label for="contact-email">Email liên hệ</label>

<p id="email-help">
  Dùng email bạn có thể nhận thông báo.
</p>

<input
  id="contact-email"
  name="email"
  type="email"
  aria-describedby="email-help"
  required
>
```

`aria-describedby` tham chiếu đoạn **mô tả**, không thay thế tên từ `label`.

Khi có lỗi xác thực do ứng dụng phát hiện:

```html
<label for="email-error-input">Email liên hệ</label>

<input
  id="email-error-input"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error"
>

<p id="email-error">
  Hãy nhập địa chỉ email hợp lệ.
</p>
```

Đừng đặt `aria-invalid="true"` khi trường chưa được đánh giá là sai. Cập nhật thông báo lỗi, liên kết mô tả và trạng thái ARIA **đồng bộ**; tiếp tục kiểm tra đầu vào ở phía server.

## 22. Nhóm radio và checkbox: `<fieldset>/<legend>`

Các lựa chọn có thể có **tên riêng** và **tên câu hỏi chung**.

```html
<fieldset>
  <legend>Bạn muốn học nội dung nào trước?</legend>

  <input
    id="topic-html"
    type="radio"
    name="topic"
    value="html"
    required
  >
  <label for="topic-html">Cấu trúc HTML</label>

  <input
    id="topic-form"
    type="radio"
    name="topic"
    value="form"
  >
  <label for="topic-form">Biểu mẫu</label>
</fieldset>
```

- `legend` mô tả **nhóm câu hỏi**.
- Mỗi `label` mô tả **từng lựa chọn**.
- Cùng `name="topic"` giúp các radio thuộc một nhóm dữ liệu.
- `fieldset` và `legend` là cấu trúc HTML native, thường dễ hiểu hơn việc tạo nhóm chỉ bằng `div`.

Nếu chỉ viết hai radio với label “Có/Không” nhưng không có câu hỏi chung, người dùng di chuyển tới lựa chọn có thể không biết **đang trả lời điều gì**.

## 23. `id` trùng làm hỏng quan hệ nhãn

Giả sử một template được clone hai lần:

```html
<label for="email">Email người học</label>
<input id="email" name="studentEmail">

<label for="email">Email người hướng dẫn</label>
<input id="email" name="teacherEmail">
```

Hai `id="email"` gây **ID trùng** trong document. Các label có thể liên kết sai và những API chọn phần tử theo ID có thể trả kết quả không như dự định.

Sửa:

```html
<label for="student-email">Email người học</label>
<input id="student-email" name="studentEmail" type="email">

<label for="teacher-email">Email người hướng dẫn</label>
<input id="teacher-email" name="teacherEmail" type="email">
```

Với component được tạo động, mỗi instance cần **ID duy nhất** và cập nhật tất cả chỗ tham chiếu như `for`, `aria-labelledby`, `aria-describedby` và `aria-controls`.

Không nghĩ rằng chỉ đổi `name` là giải quyết được `for/id`. Hai thuộc tính này phục vụ **vai trò khác nhau**.

## 24. Không phải mọi phần tử đều nhận `<label for>`

`<label>` liên kết với những phần tử **labelable**. Nó không tự biến `div` hoặc bất kỳ custom markup nào thành input.

Ví dụ sai ý định:

```html
<label for="fake">Tìm kiếm</label>
<div id="fake" contenteditable="true"></div>
```

`<div contenteditable>` có thể chỉnh sửa được, nhưng không phải đối tượng được liên kết bởi `<label for>` như một input native thông thường.

Với mục đích nhập văn bản, ưu tiên:

```html
<label for="query">Từ khóa tìm kiếm</label>
<input id="query" name="q" type="search">
```

Nếu một ứng dụng thật sự cần widget tùy biến, phải bổ sung role, tên, trạng thái, thao tác bàn phím và các đặc tính tương tác theo mô hình ARIA phù hợp. Đây là công việc lớn hơn nhiều so với gắn một thuộc tính `aria-label`.

## 25. `alt` được chọn theo vai trò của ảnh

`alt` cung cấp nội dung thay thế cho `<img>`; nó không phải “mô tả thị giác dài nhất có thể”. Tác giả cần xét **ảnh đóng góp điều gì cho ngữ cảnh**.

| Vai trò | `alt` gợi ý | Ghi chú |
| --- | --- | --- |
| Ảnh thông tin | Mô tả ý chính mà người đọc cần. | Có thể cần đoạn giải thích dài ngoài ảnh. |
| Ảnh trang trí | `alt=""`. | Không bỏ `alt` nếu có thể diễn đạt ý định trang trí. |
| Ảnh lặp thông tin ở chữ gần đó | Thường `alt=""` nếu hoàn toàn dư thừa. | Tránh đọc lặp. |
| Ảnh là nội dung duy nhất của link | Tên đích hoặc hành động. | Ví dụ “Mở hướng dẫn HTML”. |
| Icon trong nút chỉ chứa ảnh | Tên hành động của nút. | Thường tốt hơn dùng `<button>` có text/label rõ. |
| Biểu đồ có số liệu | Ý chính ngắn; dữ liệu chi tiết ở text/bảng. | Không nhồi mọi số vào `alt`. |
| Logo là nơi duy nhất có tên đơn vị | Tên đơn vị. | Nếu chữ đã có gần đó, xét tránh trùng. |

Cùng một ảnh có thể cần `alt` khác nhau ở hai trang vì **vai trò trong nội dung khác nhau**.

## 26. Ảnh thông tin và ảnh trang trí

Ảnh thông tin:

```html
<figure>
  <img
    src="/images/dom-tree.png"
    alt="Cây DOM có Document ở gốc, bên dưới là html,
         rồi head và body"
    width="800"
    height="480"
  >
  <figcaption>Cấu trúc cơ bản của cây DOM.</figcaption>
</figure>
```

`alt` truyền ý chính của sơ đồ. Nếu sơ đồ có nhiều nhánh chi tiết, nên cung cấp thêm đoạn giải thích hoặc bảng để không phải nhồi nội dung dài vào thuộc tính.

Ảnh trang trí:

```html
<h2>Thực hành với biểu mẫu</h2>

<img
  src="/images/decorative-divider.svg"
  alt=""
  width="600"
  height="20"
>

<p>Tạo một nhãn cho ô nhập email.</p>
```

Dòng kẻ không có thông tin riêng nên `alt=""` thích hợp.

Không ghi `alt="ảnh trang trí"` cho ảnh trang trí: người dùng không cần nghe rằng có một họa tiết vô nghĩa. Cũng không xóa thuộc tính `alt` rồi mặc định công nghệ hỗ trợ sẽ tự hiểu ý tác giả.

## 27. Ảnh bên trong liên kết hoặc nút

Một link chỉ có ảnh:

```html
<a href="/bai-hoc/kiem-tra-html">
  <img
    src="/icons/open-lesson.svg"
    alt="Mở bài Kiểm tra HTML"
    width="32"
    height="32"
  >
</a>
```

`alt` có vai trò tạo **tên cho liên kết** vì link không có text khác.

Nếu đã có chữ trong cùng link:

```html
<a href="/bai-hoc/kiem-tra-html">
  <img src="/icons/open-lesson.svg" alt=""
       width="24" height="24">
  Mở bài Kiểm tra HTML
</a>
```

Ảnh lúc này có thể là trang trí, và link đã có tên nhờ text.

Đừng đặt `alt="mũi tên xanh"` khi chức năng thực là **mở bài học**. Trong ảnh chức năng, **hành động/đích** quan trọng hơn mô tả hình dáng.

## 28. Biểu đồ và hình ảnh chứa chữ

Một biểu đồ có tỷ lệ hoàn thành giả định:

- Bài A: 60%.
- Bài B: 75%.
- Bài C: 90%.

Chỉ có:

```html
<img src="/images/chart.png" alt="Biểu đồ">
```

không truyền tải dữ liệu. Một bản tốt hơn:

```html
<p>
  Tỷ lệ hoàn thành tăng từ 60% ở bài A
  lên 90% ở bài C.
</p>

<img
  src="/images/chart.png"
  alt="Biểu đồ cột: tỷ lệ hoàn thành tăng qua ba bài"
  width="600"
  height="300"
>

<table>
  <caption>Tỷ lệ hoàn thành của ba bài (dữ liệu giả định)</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">A</th><td>60%</td></tr>
    <tr><th scope="row">B</th><td>75%</td></tr>
    <tr><th scope="row">C</th><td>90%</td></tr>
  </tbody>
</table>
```

Nếu một banner có chữ “Bắt đầu học”, hãy ưu tiên **HTML text và liên kết thật**, không biến toàn bộ tiêu đề/CTA thành ảnh chữ chỉ vì muốn đẹp.

## 29. Khi ảnh lỗi hoặc bị chặn, thông tin còn không?

Một trang WEB_HTML cần còn sử dụng được khi mạng chậm hoặc lỗi:

```html
<main>
  <h1>Học cấu trúc biểu mẫu</h1>

  <p>
    Trường email cần có label liên kết đúng bằng for và id.
  </p>

  <img
    src="/images/form-label.png"
    alt="Nhãn Email được liên kết với ô nhập email"
    width="640"
    height="360"
  >
</main>
```

Nếu ảnh không tải, `alt` vẫn là văn bản thay thế theo cơ chế HTML/công nghệ hỗ trợ, và **đoạn văn chính đã giải thích quy tắc cần học**.

Nhưng không giả định mọi môi trường luôn hiển thị `alt` bằng chữ rõ ràng bên trong khung ảnh lỗi. Nếu một bước thao tác, số liệu hoặc điều kiện quan trọng chỉ nằm trong ảnh, đưa thông tin đó vào **văn bản HTML thật**.

Một ảnh có `alt` tốt không tự chứng minh toàn bộ trang đã tiếp cận được: vẫn phải xem bố cục, heading, tên nút, liên kết và điều hướng.

## 30. Accessible name là gì?

**Accessible name** (*tên truy cập*) là chuỗi tên mà trình duyệt cung cấp cho công nghệ hỗ trợ để nhận diện một phần tử, thường đi cùng **role** và **state**.

Ví dụ:

```html
<button type="button">Lưu bài học</button>
```

Phần tử có role `button` và tên truy cập thường từ nội dung text **“Lưu bài học”**.

Ví dụ khác:

```html
<label for="search">Từ khóa</label>
<input id="search" type="search">
```

Input có thể được công bố với role tương ứng và tên **“Từ khóa”** từ `label`.

Accessible name **không nhất thiết bằng**:

- Nội dung `textContent` trực tiếp của phần tử.
- Thuộc tính `title`.
- Thuộc tính `placeholder`.
- Chữ duy nhất xuất hiện trên ảnh hoặc qua CSS.
- Tên biến JavaScript hoặc tên class CSS.

Tên được trình duyệt **tính theo thuật toán** dựa trên role, thuộc tính, quan hệ DOM và ngữ nghĩa HTML. Vì vậy, khi kiểm tra phải xem **computed accessible name**, không tự suy từ một selector đơn lẻ.

## 31. Tên, mô tả, vai trò và trạng thái khác nhau

| Khái niệm | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Role** | `button`, `textbox`, `navigation`. | Đây là loại đối tượng gì? |
| **Accessible name** | “Tìm kiếm”, “Email”, “Mục lục bài học”. | Đối tượng tên là gì? |
| **Accessible description** | “Nhập địa chỉ email để nhận tài liệu”. | Giải thích bổ sung gì? |
| **State/value** | `expanded=false`, `required=true`, `checked=true`. | Trạng thái hiện tại thế nào? |

Ví dụ:

```html
<label for="email-register">Email</label>
<p id="email-register-help">
  Dùng địa chỉ bạn có thể nhận tài liệu.
</p>

<input
  id="email-register"
  name="email"
  type="email"
  required
  aria-describedby="email-register-help"
>
```

Ở đây tên thường là **“Email”**; mô tả lấy từ `#email-register-help`; trạng thái bắt buộc từ `required`.

Đừng dùng `aria-describedby` để thay tên. Nó cung cấp **description**, không phải label chính.

## 32. Các nguồn tên truy cập và mức ưu tiên: hiểu đúng phạm vi

Tên truy cập được tính theo **Accessible Name and Description Computation** kết hợp quy tắc của HTML Accessibility API Mappings. Đối với những phần tử có thể đặt tên, các nguồn hay gặp:

- `aria-labelledby` trỏ tới nội dung có tên.
- `aria-label` chứa một chuỗi tên.
- Nguồn native: `<label>` của input, text của button/link, `alt` của ảnh.
- `title` trong một số trường hợp là nguồn dự phòng hoặc mô tả, tùy vai trò và các nguồn khác.

Một quy tắc thực hành **được đơn giản hóa**: nếu đã cung cấp `aria-labelledby` hợp lệ cho một đối tượng hỗ trợ tên, nó thường có ưu tiên cao hơn `aria-label` và tên native. Nhưng **không phải mọi phần tử đều cho phép đặt tên tùy ý**, và còn các quy tắc về phần tử ẩn, role, tham chiếu và xử lý nội dung.

Vì vậy:

- Không viết “`aria-label` luôn thắng mọi thứ ở mọi phần tử”.
- Không khẳng định `title` chắc chắn là tên nếu đã có nguồn tên khác.
- Không đo tên bằng `element.textContent` rồi coi đó là kết quả thuật toán.
- Không dùng `aria-label` để che giấu tên nhìn thấy mà chưa đánh giá tác động.

**Hãy kiểm tra tên computed thực tế** trong Accessibility pane của DevTools và thử với công nghệ hỗ trợ khi cần.

## 33. `aria-labelledby`: tái sử dụng chữ đang nhìn thấy

Ví dụ icon button có nhãn nhìn thấy trong một phần khác:

```html
<h2 id="filter-title">Bộ lọc bài học</h2>

<button
  type="button"
  aria-labelledby="filter-title filter-action"
>
  <span id="filter-action">Mở bộ lọc</span>
</button>
```

Tên nút có thể được tính bằng nội dung của hai phần tử tham chiếu theo thứ tự: **“Bộ lọc bài học Mở bộ lọc”**.

Đối với landmark:

```html
<nav aria-labelledby="toc-title">
  <h2 id="toc-title">Mục lục bài học</h2>
  <a href="#heading-section">Heading</a>
  <a href="#label-section">Nhãn biểu mẫu</a>
</nav>
```

Tên navigation lấy từ heading đã có, tránh duy trì hai chuỗi độc lập một ở `aria-label` và một ở `h2`.

**Kiểm tra:**

1. Các `id` được tham chiếu có tồn tại và **duy nhất**?
2. Nội dung tham chiếu có phải nhãn mô tả đúng vùng/nút?
3. Khi JavaScript thay text của heading, tên truy cập có thay theo đúng ý định?
4. Có tham chiếu nhầm sang một heading khác sau khi clone template không?

Không ghép một danh sách ID dài tùy tiện để tạo tên quá dài hoặc lặp nội dung.

## 34. `aria-label`: dùng khi không có chữ hiển thị phù hợp

Một nút chỉ có icon:

```html
<button
  type="button"
  aria-label="Đóng hộp thoại"
>
  <svg
    viewBox="0 0 24 24"
    width="20"
    height="20"
    aria-hidden="true"
    focusable="false"
  >
    <path d="M4 4L20 20M20 4L4 20"
          stroke="currentColor"
          stroke-width="2"></path>
  </svg>
</button>
```

`aria-label` cung cấp tên **“Đóng hộp thoại”**, còn SVG mang tính trang trí trong nút được ẩn khỏi công nghệ hỗ trợ.

Tuy nhiên, nếu có chữ nhìn thấy:

```html
<button type="button">Đóng hộp thoại</button>
```

thì **không cần thêm `aria-label` chỉ để lặp cùng câu**. Tên native từ nội dung là đơn giản và dễ đồng bộ hơn.

Một lỗi:

```html
<button type="button" aria-label="Mở">
  Lưu thay đổi
</button>
```

Tên truy cập “Mở” không khớp chữ nhìn thấy “Lưu thay đổi”. Sửa bằng cách bỏ thuộc tính ARIA sai hoặc dùng tên thống nhất. Đây cũng liên quan nguyên tắc **Label in Name**: tên truy cập của điều khiển có nhãn nhìn thấy nên chứa phần text nhìn thấy để người dùng điều khiển bằng giọng nói dễ tìm đúng đối tượng.

## 35. `aria-hidden` có thể làm mất tên hoặc nội dung

`aria-hidden="true"` loại trừ một phần tử và các hậu duệ khỏi cây trợ năng theo cơ chế phù hợp. Nó **không phải** cách ẩn thị giác.

Ví dụ icon trang trí:

```html
<button type="button">
  <svg aria-hidden="true" focusable="false"
       width="16" height="16">
    <!-- Hình minh họa -->
  </svg>
  Lưu
</button>
```

Đúng ý định: icon trang trí không làm tên button rối; text **“Lưu”** là tên.

Ví dụ nguy hiểm:

```html
<div aria-hidden="true">
  <button type="button">Gửi biểu mẫu</button>
</div>
```

Nút vẫn có thể nhận focus bằng bàn phím trong một số hoàn cảnh nhưng lại bị ẩn với công nghệ hỗ trợ, tạo **mâu thuẫn nghiêm trọng**. Không đặt `aria-hidden="true"` lên tổ tiên chứa điều khiển tương tác có thể focus.

`hidden`/`display:none` và `aria-hidden` có quy tắc khác nhau; các tham chiếu `aria-labelledby` tới nội dung ẩn còn có chi tiết thuật toán riêng. Khi gặp tình huống phức tạp, cần đọc computed name thực tế thay vì suy rằng “ẩn = không bao giờ được tính”.

## 36. Nút có tên đúng còn phải có hành vi đúng

Ví dụ:

```html
<div
  role="button"
  tabindex="0"
  aria-label="Gửi biểu mẫu"
>
  Gửi
</div>
```

Nó có thể được công bố như button, nhưng markup này **không tự cung cấp mọi hành vi button native** như xử lý Enter/Space, disabled semantics hoặc submit form.

Cách tốt hơn:

```html
<button type="submit">Gửi biểu mẫu</button>
```

Nút native có role, tên từ text, keyboard behavior và hành vi submit theo HTML.

**Bài học:** Sửa tên truy cập **không thay thế** sửa phần tử gốc. Một `div` được gắn role/ARIA vẫn cần toàn bộ tương tác mà role đó hứa với người dùng.

Tương tự:

- Điều hướng dùng `<a href>` thật.
- Hành động dùng `<button>`.
- Nhập văn bản dùng `<input>`/`<textarea>`.
- Nhãn dùng `<label>`.
- Nhóm lựa chọn dùng `<fieldset>/<legend>` khi phù hợp.

## 37. `<svg>` và icon: phân biệt trang trí với thông tin

SVG được nhúng inline có thể đóng vai trò:

**Trang trí trong nút có chữ:**

```html
<button type="button">
  <svg aria-hidden="true" focusable="false"
       viewBox="0 0 24 24" width="18" height="18">
    <path d="M3 12L9 18L21 6"
          fill="none" stroke="currentColor"
          stroke-width="2"></path>
  </svg>
  Xác nhận
</button>
```

**Ảnh thông tin độc lập:**

```html
<svg
  role="img"
  aria-labelledby="svg-title"
  viewBox="0 0 120 40"
  width="240"
  height="80"
>
  <title id="svg-title">
    Sơ đồ: A dẫn tới B
  </title>
  <rect x="5" y="10" width="35" height="20"></rect>
  <rect x="80" y="10" width="35" height="20"></rect>
  <path d="M40 20H80" stroke="currentColor"></path>
</svg>
```

Việc đặt tên SVG có thể khác nhau theo môi trường; `role="img"` và `aria-labelledby` là một mẫu có ý nghĩa, cần thử cây trợ năng. Nếu sơ đồ phức tạp, cung cấp **mô tả/bảng văn bản** bên ngoài.

Không đặt `alt` trực tiếp lên `svg` rồi chắc chắn nó hoạt động giống `<img alt>`; đây là những phần tử khác loại, có quy tắc đặt tên khác.

## 38. Background image và nội dung tạo bởi CSS

CSS có thể tạo ảnh nền:

```css
.hero {
  background-image: url("/images/hero.svg");
}
```

Không có thuộc tính `alt` cho CSS background giống `img`. Vì vậy, chỉ dùng nó cho mục đích **trang trí**, hoặc đặt ý nghĩa bắt buộc trong văn bản HTML thật.

Không nên:

```css
.price::after {
  content: "Học phí: 500.000 đồng";
}
```

khi đây là dữ liệu quan trọng. CSS có thể lỗi/tải chậm, nội dung tạo ra không phải nền tảng ổn định cho mọi công nghệ hỗ trợ và dữ liệu dễ không đồng bộ.

Cách khác:

```html
<p>
  <strong>Học phí minh họa:</strong>
  500.000 đồng.
</p>
```

Thông tin trong ví dụ là **giả định học tập**; với dữ liệu thật cần nguồn và mốc cập nhật đáng tin cậy.

## 39. Công cụ kiểm tra HTML và giới hạn của validator

Bộ kiểm tra cú pháp/markup như **Nu Html Checker** có thể giúp phát hiện:

- Lỗi cú pháp, thẻ lồng không phù hợp.
- Một số thuộc tính không hợp lệ hoặc thiếu thông tin theo quy tắc.
- ID bị trùng.
- Một số lỗi cấu trúc gây DOM khác ý định.

Nhưng một tài liệu **hợp lệ về cú pháp** vẫn có thể có:

- `alt="ảnh"` vô nghĩa.
- Nút tên “Bấm vào đây” nhưng hành động lại xóa dữ liệu.
- Heading cấp đúng nhưng nội dung không mô tả.
- Landmark lặp tên khiến khó định hướng.
- Label đúng ID nhưng mô tả sai mục đích trường.
- Màu sắc và thứ tự đọc gây khó khăn.

**Validator không hiểu ý nghĩa nghiệp vụ của nội dung.** Nó là một lớp kiểm tra hữu ích, không phải chứng nhận toàn bộ khả năng tiếp cận.

Khi kiểm tra, dùng **phiên bản HTML thực tế mà người dùng nhận**, không chỉ template trước khi render dữ liệu động.

## 40. DevTools: xem DOM và computed accessibility

Các trình duyệt hiện đại có công cụ kiểm tra trợ năng trong Developer Tools. Tên menu/vị trí có thể thay đổi theo trình duyệt và phiên bản.

Một quy trình chung:

1. Mở trang thử nghiệm.
2. Mở Developer Tools và chọn tab **Elements/Inspector**.
3. Chọn phần tử cụ thể, ví dụ nút kính lúp.
4. Mở vùng **Accessibility** hoặc chức năng tương đương.
5. Xem **computed role**, **accessible name**, **description**, state và nguồn tạo name nếu công cụ có hỗ trợ.
6. So sánh với text hiển thị và mục đích thao tác.
7. Chọn label/input/heading/landmark và kiểm tra tiếp.
8. Thử tương tác làm thay đổi DOM rồi kiểm tra lại trạng thái.

Ví dụ cần gỡ:

```html
<button type="button">
  <img src="/icons/search.svg" alt="">
</button>
```

Nếu accessibility pane báo role button nhưng **name rỗng**, đây là bằng chứng rõ rằng người dùng công nghệ hỗ trợ khó biết chức năng. Sửa thành:

```html
<button type="button" aria-label="Tìm kiếm">
  <img src="/icons/search.svg" alt="">
</button>
```

Nếu đã có chữ “Tìm kiếm” hiển thị trong button, ưu tiên dùng chữ đó làm tên hơn là thêm ARIA trùng lặp.

## 41. JavaScript kiểm tra heading: chỉ là chẩn đoán

Trong Console, có thể liệt kê heading hiện có:

```javascript
const headings = Array.from(
  document.querySelectorAll("h1, h2, h3, h4, h5, h6")
);

console.table(
  headings.map((heading) => ({
    level: Number(heading.tagName.slice(1)),
    text: heading.textContent.trim(),
    hiddenByAttribute: heading.hasAttribute("hidden")
  }))
);
```

Đoạn mã giúp phát hiện heading có cấp kỳ lạ hoặc tên rỗng. Nhưng nó **không phải bộ kiểm tra accessibility hoàn chỉnh**:

- `textContent` có thể chứa cả văn bản ẩn.
- Một heading bị `display:none` không được phát hiện chỉ từ `hiddenByAttribute`.
- Heading có `aria-label` hoặc nội dung phức tạp có thể có accessible name khác textContent.
- “Nhảy cấp” cần xem **cấu trúc thực của nội dung**, không chỉ thuật toán kiểm số.
- Heading được tạo động có thể xuất hiện sau thời điểm chạy mã.

Để kết luận, đọc **cây trợ năng thực tế** và thử điều hướng bằng heading ở công nghệ hỗ trợ.

## 42. JavaScript kiểm tra label và ID: gợi ý, không phải kết luận

Kiểm tra ID trùng:

```javascript
const ids = Array.from(
  document.querySelectorAll("[id]")
).map((el) => el.id);

const duplicated = ids.filter(
  (id, index) => id && ids.indexOf(id) !== index
);

console.log([...new Set(duplicated)]);
```

Kiểm tra label native của một số form controls:

```javascript
const controls = document.querySelectorAll(
  "input:not([type='hidden']), select, textarea"
);

console.table(
  Array.from(controls).map((control) => ({
    tag: control.tagName.toLowerCase(),
    id: control.id,
    labels: Array.from(control.labels || [])
      .map((label) => label.textContent.trim())
      .join(" | "),
    ariaLabel: control.getAttribute("aria-label"),
    ariaLabelledby: control.getAttribute("aria-labelledby")
  }))
);
```

**Giới hạn quan trọng:**

- `control.labels` phản ánh liên kết `<label>` native, không phải toàn bộ thuật toán accessible name.
- Một control có thể có tên hợp lệ từ `aria-labelledby`/`aria-label` dù `labels.length === 0`.
- Một label có text không phù hợp vẫn có thể được liên kết đúng về kỹ thuật.
- Điều khiển ẩn/có vai trò đặc biệt cần đánh giá khác.
- Tên computed phải được kiểm tra qua accessibility inspection và công nghệ hỗ trợ.

**Không tự động thêm `aria-label` cho mọi control có `labels.length === 0`** mà chưa phân loại ý định.

## 43. `alt` và tên ảnh: kiểm tra nhanh bằng Console

Một lệnh liệt kê `alt`:

```javascript
const images = Array.from(
  document.querySelectorAll("img")
);

console.table(
  images.map((image) => ({
    src: image.getAttribute("src"),
    hasAlt: image.hasAttribute("alt"),
    alt: image.getAttribute("alt"),
    insideLink: Boolean(image.closest("a")),
    insideButton: Boolean(image.closest("button"))
  }))
);
```

Diễn giải đúng:

- `hasAlt === false`: cần xem ảnh thiếu `alt` có phù hợp hay không; đa số ảnh nội dung nên có.
- `alt === ""`: có thể **đúng** với ảnh trang trí.
- `insideLink === true`: cần kiểm tra link có **tên truy cập tổng thể** từ ảnh hoặc text khác.
- `alt` dài không có nghĩa tốt; có thể bị nhồi thông tin dư thừa.
- Ảnh có `alt` ngắn nhưng biểu đồ thiếu bản dữ liệu tương đương vẫn có vấn đề.

Cần xem **ảnh thật và nội dung xung quanh** để quyết định, không chỉ đếm độ dài thuộc tính.

## 44. Công cụ tự động: mạnh ở lỗi phát hiện được, yếu ở ngữ cảnh

Các công cụ như **axe-core**, **WAVE** hoặc một số kiểm tra của Lighthouse có thể giúp phát hiện:

- Form control không có tên truy cập.
- Ảnh thiếu `alt`.
- Một số landmark/heading bất thường.
- Một số tên role/ARIA không hợp lệ.
- Một số vấn đề tương phản và liên kết cấu trúc.

Nhưng chúng **không tự đánh giá hết**:

- `alt` có diễn đạt đúng ý nghĩa ảnh không?
- Heading có mô tả đúng nội dung thật không?
- Landmark có quá nhiều khiến người dùng khó định hướng không?
- Label nói đúng nghiệp vụ hay chỉ liên kết đúng ID?
- Thông báo lỗi có dễ hiểu khi thực hiện tác vụ không?
- Người dùng có hoàn thành thao tác bằng bàn phím/trình đọc màn hình không?

Một báo cáo công cụ “0 lỗi” **không tương đương trang đã tiếp cận được hoàn toàn**. Một báo cáo có cảnh báo heading cũng **không tự chứng minh chắc chắn vi phạm tiêu chí** khi chưa xét ngữ cảnh.

Dùng công cụ tự động để **ưu tiên vấn đề**, rồi kiểm tra thủ công mục đích và trải nghiệm.

## 45. Kiểm thử thủ công bằng bàn phím

Một vòng kiểm tra không cần phần mềm đặc biệt:

1. Tải trang, không dùng chuột.
2. Nhấn Tab lần lượt từ đầu.
3. Xác định skip link nếu có và thử Enter.
4. Quan sát focus visible và thứ tự focus.
5. Đi tới form: nhãn từng ô có còn rõ khi đã nhập dữ liệu?
6. Dùng Space/Enter trên nút đúng theo hành vi native.
7. Dùng phím mũi tên trong nhóm radio theo hành vi trình duyệt.
8. Mở/đóng panel native `<details>` nếu có.
9. Kiểm tra link ảnh và icon button có hành vi/tên hiển thị tương xứng.
10. Thử khi phóng to 200% hoặc tăng cỡ chữ.

Bàn phím giúp phát hiện nút `div` giả, focus mất sau thay DOM, điều khiển ẩn nhưng còn focus, hoặc liên kết không có đích.

**Nhưng bài test bàn phím không thay thế kiểm tra accessible name.** Một icon button có thể click/Enter tốt mà vẫn được công bố chỉ là “button” với trình đọc màn hình.

## 46. Thử với trình đọc màn hình: nghe vai trò, tên và vị trí

Các tổ hợp cần thử tùy người dùng mục tiêu, ví dụ NVDA với một trình duyệt tương thích trên Windows hoặc VoiceOver với Safari trên macOS/iOS. Hành vi có thể thay đổi theo phiên bản và cài đặt.

Một quy trình:

- Mở danh sách heading, kiểm tra thứ bậc và khả năng tìm đến mục con.
- Mở danh sách landmark/rotor nếu công nghệ hỗ trợ có.
- Chuyển tới nội dung chính, mục lục bài và form.
- Đến từng input và nghe **label, required/invalid và mô tả**.
- Chuyển tới các nút/icon link; nghe **tên hành động**.
- Kiểm tra ảnh thông tin được công bố có ý nghĩa; ảnh trang trí không gây tiếng ồn.
- Thử thông báo lỗi xuất hiện sau submit hoặc nhấn nút.
- Thay đổi trạng thái mở/đóng, thử lại tên và state đã đồng bộ chưa.

Nếu tên thực tế khác mong muốn, quay lại DOM và Accessibility pane để tìm **nguồn tên**. Đừng sửa bằng cách thêm `aria-label` ngẫu nhiên cho đến khi nghe “đúng”.

## 47. Lỗi do JavaScript thay DOM và clone template

Một trang có HTML ban đầu đúng:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

Nhưng script:

```javascript
const input = document.querySelector("#email");
input.id = "contact-email";
```

Sau thay đổi, `label for="email"` không còn trỏ đúng tới input. Mã nguồn ban đầu vẫn đúng, nhưng **DOM sống bị hỏng quan hệ**.

Sửa đồng bộ:

```javascript
const input = document.querySelector("#email");
const label = document.querySelector('label[for="email"]');

input.id = "contact-email";
label.htmlFor = "contact-email";
```

Với template clone nhiều lần, tốt hơn tạo ID duy nhất **ngay trong hàm tạo instance** và gắn đủ quan hệ liên quan.

Nếu script thay nội dung một `<button>`, tên truy cập từ text có thể đổi theo; nếu tồn tại `aria-label` cũ, tên computed có thể **không đổi như bạn nghĩ**. Đây là lý do kiểm tra **sau tương tác**, không chỉ lúc tải.

## 48. Tình huống tổng hợp: trang có lỗi cần gỡ

Xét đoạn HTML cố ý có nhiều lỗi:

```html
<div class="page-title">Học HTML</div>

<div class="navigation">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</div>

<div>
  <h3>Đăng ký nhận tài liệu</h3>

  <form action="/dang-ky" method="post">
    <input
      id="email"
      name="email"
      type="email"
      placeholder="Nhập email"
    >

    <button type="submit">
      <img src="/icons/send.svg" alt="">
    </button>
  </form>

  <img src="/images/dom-diagram.png" alt="ảnh">
</div>
```

**Đề kiểm tra:**

1. Dòng “Học HTML” có là `h1` thật không?
2. Vùng điều hướng có `navigation` landmark không?
3. Trang có `main` landmark không?
4. Heading `h3` có hợp lý khi chưa có `h1`/`h2` thật?
5. Input email có label liên kết rõ ràng không?
6. Nút submit chỉ chứa ảnh `alt=""` có tên truy cập hữu ích không?
7. `alt="ảnh"` giúp người dùng hiểu sơ đồ DOM không?
8. Nếu ảnh không tải, người học còn biết sơ đồ truyền đạt điều gì không?

Không nên bắt đầu bằng cách gắn `role="heading"` và `aria-level` lên `div` khi có thể thay thẳng bằng heading native đúng.

## 49. Bản sửa đầy đủ, không lệ thuộc ảnh hoặc JavaScript

Một phiên bản tốt hơn:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML — Đăng ký nhận tài liệu</title>
</head>
<body>
  <a href="#main-content">Bỏ qua điều hướng</a>

  <header>
    <p><strong>Học WEB_HTML</strong></p>

    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <h1>Học HTML</h1>

    <section aria-labelledby="signup-title">
      <h2 id="signup-title">Đăng ký nhận tài liệu</h2>

      <p>
        Điền email để gửi yêu cầu nhận tài liệu.
      </p>

      <form action="/dang-ky" method="post">
        <label for="signup-email">
          Địa chỉ email (bắt buộc)
        </label>

        <input
          id="signup-email"
          name="email"
          type="email"
          autocomplete="email"
          required
        >

        <button type="submit">
          Gửi yêu cầu đăng ký
        </button>
      </form>
    </section>

    <section aria-labelledby="diagram-title">
      <h2 id="diagram-title">Sơ đồ DOM</h2>

      <p>
        Trong một tài liệu HTML, nút Document có
        phần tử html làm phần tử gốc; html
        chứa head và body.
      </p>

      <figure>
        <img
          src="/images/dom-diagram.png"
          alt="Cây DOM: Document dẫn tới html,
               bên dưới html có head và body"
          width="640"
          height="360"
        >
        <figcaption>
          Quan hệ cơ bản giữa các nút chính của tài liệu.
        </figcaption>
      </figure>
    </section>
  </main>

  <footer>
    <p>Hướng dẫn HTML và hỗ trợ người học.</p>
  </footer>
</body>
</html>
```

### Vì sao phiên bản này tốt hơn?

- Có `h1` cho tiêu đề trang và `h2` cho hai phần nội dung.
- Có `header/nav/main/footer` theo ngữ nghĩa thích hợp.
- `nav` được đặt tên để phân biệt với các vùng điều hướng khác nếu có.
- Input có `label for/id` liên kết đúng và `required`.
- Nút submit có text thật, không phụ thuộc icon.
- Ảnh có `alt` diễn đạt nội dung thay vì “ảnh”.
- Nội dung chính của sơ đồ còn có **đoạn văn** khi ảnh không tải.
- Form có `action`/`method` thật nên **có thể** hoạt động không JS nếu backend hỗ trợ endpoint.
- Không có script bắt buộc để đọc bài.
- Skip link cho phép bỏ qua điều hướng lặp lại.

**Không suy rằng toàn bộ trang đã đạt WCAG chỉ vì sửa những lỗi này.** Cần kiểm tra kết quả thực, màu, focus, tương phản, cách xử lý form ở server và những tính năng khác.

## 50. Ma trận kiểm thử thực tế

| Tình huống | Cần xem | Kết quả mong đợi |
| --- | --- | --- |
| CSS không tải | Heading/landmark/label còn không? | Cấu trúc HTML vẫn rõ. |
| JavaScript không tải | Form/link/nội dung còn dùng được không? | Đọc bài và submit nền khi backend có hỗ trợ. |
| Ảnh 404 | Thông tin sơ đồ còn không? | Văn bản giải thích và `alt` có ý nghĩa. |
| Màn hình nhỏ | Mức heading, label, focus có bị mất/cắt? | Có thể đọc và điều hướng. |
| Phóng to 200% | Text/label có còn trong vùng nhìn thấy? | Không mất tên hay nội dung. |
| Chỉ dùng bàn phím | Skip link, form, nút và link hoạt động? | Focus nhìn rõ, thứ tự hợp lý. |
| Trình đọc màn hình | Heading list, landmark list, input names? | Tên, role và state mô tả đúng mục đích. |
| Gửi form lỗi | Thông báo lỗi có đọc được không? | Hướng dẫn sửa, không báo thành công giả. |
| Component clone hai lần | `id`/`for` trùng? | Quan hệ ID duy nhất. |
| Panel mở/đóng | `hidden`, `aria-expanded`, focus? | State thống nhất với phần hiển thị. |
| Cập nhật DOM sau tải | Tên computed thay đổi? | Không mất label/name do thay nội dung. |
| Nội dung dịch sang ngôn ngữ khác | `lang` và tên truy cập có đúng ngôn ngữ? | Không trộn ngôn ngữ/nhãn sai. |

**Kết luận từ một lần thử** cần nêu môi trường thực tế: trình duyệt, phiên bản, hệ điều hành, công nghệ hỗ trợ, trạng thái trang và hành vi quan sát. Không tuyên bố mọi tổ hợp đều giống nhau.

## 51. Lỗi thường gặp: triệu chứng, nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách sửa/kiểm chứng |
| --- | --- | --- |
| Chữ tiêu đề to nhưng không có trong heading list | `div`/`span` được CSS làm to. | Dùng heading native đúng cấp. |
| Heading list có `h1 → h4` không rõ | Chọn mức theo font hoặc bỏ cấu trúc. | Sắp lại h2/h3 theo quan hệ nội dung. |
| Có nhiều “navigation” không phân biệt | Nhiều `nav` không tên. | Đặt tên theo mục đích `aria-label/labelledby`. |
| “main” không xuất hiện | Nội dung chỉ trong div. | Dùng `main` cho nội dung chính. |
| Header con bị báo là banner | Suy sai từ tên thẻ mà không xem ngữ cảnh. | Kiểm tra computed role thực tế. |
| Có hàng chục region | Gắn `aria-label` lên mọi section. | Giữ chỉ vùng đáng điều hướng. |
| Input được công bố “edit blank” | Thiếu label/name hoặc label hỏng. | Liên kết `for/id`, xem computed name. |
| Có placeholder nhưng vẫn khó hiểu | Placeholder bị dùng thay label. | Thêm label hiển thị. |
| Radio “Có/Không” không rõ câu hỏi | Không có tên nhóm. | Dùng `fieldset/legend`. |
| Nút kính lúp chỉ được đọc “button” | Icon không có tên chức năng. | Nút có chữ hoặc `aria-label` phù hợp. |
| Link ảnh không được đọc tên | Ảnh `alt=""` là nội dung duy nhất. | `alt` mô tả đích hoặc thêm text link. |
| Screen reader đọc cả tên tệp ảnh trang trí | Thiếu `alt=""`. | Đặt alt rỗng có chủ đích. |
| Screen reader đọc “ảnh ảnh…” | `alt="ảnh..."` thừa hoặc lặp. | Mô tả thông tin, bỏ từ thừa. |
| SVG icon trong nút làm tên rối | SVG không trang trí đúng cách. | Nút có text/label, SVG `aria-hidden` khi chỉ trang trí. |
| Nhìn thấy “Lưu” nhưng nghe “Xóa” | `aria-label` mâu thuẫn với text. | Giữ tên truy cập khớp nhãn nhìn thấy. |
| Label đúng trong source, sai sau khi JS chạy | Input đổi ID, label không đổi. | Sửa đồng bộ DOM và tham chiếu. |
| Công cụ báo 0 lỗi nhưng trang vẫn khó dùng | Vấn đề ngữ nghĩa/ngữ cảnh ngoài kiểm tra máy. | Kiểm thử thủ công và nhiệm vụ thật. |
| Ảnh lỗi khiến mất toàn bộ nội dung | Thông tin chỉ ở ảnh. | Bổ sung HTML text và alt phù hợp. |
| Nút `div role=button` không đáp ứng Space | Chỉ thêm role, thiếu tương tác. | Dùng `button` native. |
| Link `href="#"` không mở tài liệu khi JS lỗi | Đích không thật, phụ thuộc script. | Dùng `a href` thật. |

## 52. Bài thực hành A–G: tìm lỗi cấu trúc

Mỗi bài là **tình huống độc lập**, không được cộng dồn trạng thái hoặc ID từ bài khác.

**Bài A — Heading giả.** Trang có `<div style="font-size:32px">Tài liệu HTML</div>`. Vì sao dòng này không phải heading? Viết cách sửa.

**Bài B — Mức heading.** Trang có `<h1>HTML</h1><h3>Biểu mẫu</h3><h5>Nhãn</h5>`. Đề xuất cấu trúc mức heading dễ hiểu hơn. Có được kết luận nhảy cấp tự động là lỗi cú pháp không?

**Bài C — Nhiều nav.** Trang có thanh điều hướng chính và mục lục trong bài, đều là `<nav>` không tên. Đặt tên hai vùng bằng HTML/ARIA phù hợp.

**Bài D — Main và skip.** Trang có header và danh sách 50 link trước bài đọc. Hãy thêm `main` và một link bỏ qua điều hướng.

**Bài E — Section.** Bạn thêm `aria-label="Khu vực"` cho 20 `section`. Vì sao có thể gây khó hơn? Viết ví dụ đặt tên một section **thật sự quan trọng** bằng heading.

**Bài F — Header lồng.** `<header>` bên trong `<article>` có mặc định là banner cấp trang không? Phân biệt với header trực tiếp của trang.

**Bài G — Form tìm kiếm.** Viết form GET tìm bài học, có search landmark, label, input và button có tên.

## 53. Bài thực hành H–N: label và accessible name

**Bài H — `for/id` sai.** Cho:

```html
<label for="student-email">Email người học</label>
<input id="email" name="email" type="email">
```

Hãy sửa, nêu vì sao `name` không thay thế `id`.

**Bài I — Placeholder.** Một ô chỉ có `placeholder="Nhập email"`. Nêu hai lý do chưa đủ và viết mẫu đúng.

**Bài J — Nhóm radio.** Có hai radio “Có” và “Không” cho câu hỏi “Bạn đã đọc hướng dẫn chưa?”. Viết HTML có tên nhóm và label từng radio.

**Bài K — Icon button.** Nút có SVG kính lúp, không có text nhìn thấy. Viết một cách cung cấp tên **“Tìm kiếm”** và không để SVG gây đọc lặp.

**Bài L — Tên mâu thuẫn.** Cho `<button aria-label="Xóa">Lưu</button>`. Nêu vấn đề và sửa.

**Bài M — Description.** Một input có label “Mật khẩu” và hướng dẫn “Ít nhất 12 ký tự”. Thuộc tính nào giúp gắn **description**? Có thể dùng description thay label không?

**Bài N — Clone template.** Clone hai vùng form có `id="email"` và `for="email"`. Nêu lỗi và cách tổ chức ID.

## 54. Bài thực hành O–U: alt và kiểm thử

**Bài O — Trang trí.** Ảnh hoa văn chỉ chia hai đoạn. Viết `alt` đúng.

**Bài P — Link ảnh.** Một link chỉ có ảnh mũi tên để mở `/bai-hoc/html`. Viết `alt` cho ảnh theo chức năng.

**Bài Q — Biểu đồ.** Ảnh có các giá trị giả định 60%, 75%, 90% của ba bài. Chỉ `alt="biểu đồ"` có đủ không? Đề xuất cách bổ sung thông tin.

**Bài R — CSS background.** Hero background chứa duy nhất chữ “Đăng ký ngay”. Nếu CSS lỗi thì sao? Sửa theo ngữ nghĩa HTML.

**Bài S — Console.** Tại sao script đếm `control.labels.length` không đủ để kết luận control không có accessible name? Cần kiểm tra thêm gì?

**Bài T — DOM động.** Script đổi `input.id` nhưng giữ `label.htmlFor` cũ. Hậu quả và cách sửa?

**Bài U — QA.** Hãy nêu ít nhất sáu cách kiểm tra kết hợp để phát hiện lỗi heading, landmark, label, alt, name khi trang có CSS/JS/ảnh động.

### Đáp án tự đối chiếu

**Bài A:**

```html
<h1>Tài liệu HTML</h1>
```

`font-size` chỉ thay trình bày, không tạo heading semantic.

**Bài B:**

```html
<h1>HTML</h1>
<h2>Biểu mẫu</h2>
<h3>Nhãn</h3>
```

Đây là cấp bậc dễ theo dõi hơn nếu “Nhãn” thuộc “Biểu mẫu”. Nhảy cấp **không tự động là lỗi cú pháp**; đánh giá theo tổ chức thực tế.

**Bài C:**

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
</nav>

<main>
  <h1>Học HTML</h1>
  <nav aria-label="Mục lục bài học">
    <a href="#forms">Biểu mẫu</a>
  </nav>
  <h2 id="forms">Biểu mẫu</h2>
</main>
```

Hai navigation landmarks có tên khác nhau.

**Bài D:**

```html
<a href="#noi-dung-chinh">Bỏ qua điều hướng</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
  </nav>
</header>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Bài đọc HTML</h1>
  <p>Nội dung chính của bài.</p>
</main>
```

**Bài E:** Nhiều region tên giống nhau không giúp phân vùng; người dùng phải đi qua quá nhiều landmark. Chỉ đặt tên cho phần cần điều hướng, chẳng hạn:

```html
<section aria-labelledby="quiz-title">
  <h2 id="quiz-title">Bài kiểm tra kiến thức</h2>
  <p>...</p>
</section>
```

**Bài F:** `header` trong `article` là header của nội dung bài, **không mặc định là banner cấp trang**. Header cấp trang ở vị trí thích hợp thường tạo banner landmark. Kiểm tra computed role vì ngữ cảnh quyết định.

**Bài G:**

```html
<form role="search" aria-label="Tìm bài học"
      action="/tim-kiem" method="get">
  <label for="search-q">Từ khóa</label>
  <input id="search-q" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

**Bài H:** Đổi `id="email"` thành `id="student-email"` hoặc đổi `for` để khớp. `name` dùng đặt tên trường khi gửi form, không tạo liên kết `label[for]`.

**Bài I:** Placeholder có thể biến mất khi nhập và có thể khó đọc/không phải label hiển thị ổn định. Sửa:

```html
<label for="input-email">Email (bắt buộc)</label>
<input
  id="input-email"
  name="email"
  type="email"
  placeholder="Ví dụ: ban@example.org"
  required
>
```

**Bài J:**

```html
<fieldset>
  <legend>Bạn đã đọc hướng dẫn chưa?</legend>

  <input id="read-yes" name="hasRead" type="radio" value="yes">
  <label for="read-yes">Có</label>

  <input id="read-no" name="hasRead" type="radio" value="no">
  <label for="read-no">Không</label>
</fieldset>
```

**Bài K:**

```html
<button type="submit" aria-label="Tìm kiếm">
  <svg aria-hidden="true" focusable="false"
       viewBox="0 0 24 24" width="20" height="20">
    <circle cx="10" cy="10" r="6"
            fill="none" stroke="currentColor"></circle>
    <path d="M15 15L21 21" stroke="currentColor"></path>
  </svg>
</button>
```

Nút có accessible name từ `aria-label`, icon trang trí được ẩn khỏi công nghệ hỗ trợ.

**Bài L:** Text nhìn thấy “Lưu” mâu thuẫn với tên “Xóa”, làm người dùng giọng nói/trình đọc màn hình khó thao tác. Nên dùng `<button>Lưu</button>` và bỏ `aria-label` sai.

**Bài M:** Dùng `aria-describedby` tham chiếu ID của đoạn hướng dẫn; label vẫn phải có:

```html
<label for="password">Mật khẩu</label>
<p id="password-help">Ít nhất 12 ký tự.</p>
<input id="password" type="password"
       aria-describedby="password-help">
```

**Bài N:** Tạo ID duy nhất cho từng instance và cập nhật `for`/`aria-labelledby`/`aria-describedby` tương ứng. Không giữ hai `id="email"` trong cùng document.

**Bài O:**

```html
<img src="/images/divider.svg" alt="" width="600" height="16">
```

**Bài P:**

```html
<a href="/bai-hoc/html">
  <img src="/icons/arrow.svg"
       alt="Mở bài học HTML"
       width="24" height="24">
</a>
```

Ảnh là nội dung duy nhất của link nên `alt` mô tả **đích** thay vì hình mũi tên.

**Bài Q:** `alt="biểu đồ"` chưa đủ. Nên có `alt` tóm tắt xu hướng và bảng/list trong HTML:

```html
<img src="/images/chart.png"
     alt="Tỷ lệ hoàn thành tăng từ bài A đến bài C">

<ul>
  <li>Bài A: 60%.</li>
  <li>Bài B: 75%.</li>
  <li>Bài C: 90%.</li>
</ul>
```

**Bài R:** Nếu ảnh nền CSS chứa nội dung duy nhất, người dùng có thể mất CTA khi CSS/ảnh lỗi. Sửa:

```html
<p>
  <a href="/dang-ky">Đăng ký ngay</a>
</p>
```

CSS background chỉ bổ trợ trang trí.

**Bài S:** `control.labels` chỉ phản ánh label native, không xét toàn bộ nguồn như `aria-labelledby`/`aria-label`. Cần xem computed accessible name trong DevTools và thử công nghệ hỗ trợ; vẫn đánh giá tên có đúng mục đích không.

**Bài T:** `for` không còn khớp `id`, label có thể không điều khiển/input đúng. Sửa đồng bộ `label.htmlFor` cùng `input.id` và kiểm tra ID duy nhất.

**Bài U:** Ví dụ: (1) validator HTML; (2) DevTools Elements xem DOM thật; (3) Accessibility pane xem role/name/description; (4) kiểm danh sách heading/landmark bằng công nghệ hỗ trợ; (5) thử Tab/Enter/Space; (6) chặn ảnh để xem alt và văn bản chính; (7) tắt CSS/JS; (8) kiểm tra ID trùng và form labels; (9) thử zoom/mobile; (10) kiểm tra tương tác sau khi DOM cập nhật.

## 55. Checklist cuối trước khi xuất bản

- Trang có một heading chính dễ nhận diện và các heading con theo **cấu trúc nội dung**?
- Có dùng `h1`–`h6` thật thay vì `div`/`p` chỉ được CSS làm to?
- Mức heading có theo thứ bậc, không nhảy cấp vô lý?
- Danh sách heading có đủ tên để người dùng tìm đúng phần?
- Heading ẩn/hiện hoặc được sinh động có đúng mức và còn trong cây trợ năng khi cần?
- Có `main` landmark cho nội dung chính và đường bỏ qua điều hướng dài nếu phù hợp?
- `header/footer/nav/aside/section/form` có đúng vai trò ngữ nghĩa và đúng ngữ cảnh?
- Nhiều navigation landmarks có tên phân biệt, không tạo hàng loạt region không cần thiết?
- Link trong các nav có tên và đích rõ, không chỉ là biểu tượng không tên?
- Mỗi input/select/textarea cần nhãn đã có `<label>` liên kết đúng hoặc nguồn tên phù hợp?
- Có tránh dùng `placeholder` làm **nhãn duy nhất**?
- Với nhóm radio/checkbox, có `fieldset/legend` hoặc cấu trúc nhóm phù hợp?
- Mọi `id` được tham chiếu bởi `for`/`aria-labelledby`/`aria-describedby` có duy nhất và tồn tại?
- Các form error/hướng dẫn dùng mô tả và trạng thái hợp lý; không báo sai khi chưa xác thực?
- Ảnh thông tin có `alt` theo ý nghĩa, ảnh trang trí dùng `alt=""`?
- Ảnh chức năng là nội dung duy nhất của link/button có tên mô tả **đích/hành động**?
- Biểu đồ/hình ảnh chứa chữ quan trọng có bản text/bảng tương đương không?
- SVG icon trong nút có được đánh dấu trang trí khi đã có tên khác?
- CSS background/pseudo-element có bị dùng làm nguồn duy nhất của thông tin quan trọng?
- Accessible name của nút/input/link có khớp text nhìn thấy và mục đích thao tác?
- `aria-labelledby`/`aria-label` có được dùng có chọn lọc, không che tên native đúng?
- Có tránh `aria-hidden="true"` trên nội dung tương tác có thể focus?
- Khi JavaScript clone hoặc đổi ID, label/ARIA references có được cập nhật đồng bộ?
- Nút/link/input có dùng phần tử native phù hợp và hoạt động bằng bàn phím?
- Đã kiểm tra **DOM thực tế và computed accessibility**, không chỉ View Source?
- Đã chạy công cụ kiểm tra tự động **và** kiểm thử thủ công theo ngữ cảnh?
- Có thử thao tác bằng bàn phím, zoom, mobile và công nghệ hỗ trợ khi có thể?
- Khi CSS, JS, ảnh hoặc mạng lỗi, tài liệu vẫn đọc và điều hướng được?
- Với mỗi lỗi phát hiện, đã xác định **nguyên nhân gốc** và kiểm tra lại sau sửa?
- Báo cáo QA có ghi môi trường, trạng thái, cách tái hiện và kết quả thay vì chỉ ghi “đã test”?

## 56. Tài liệu chuẩn để đọc thêm

Các tài liệu giúp đối chiếu ngữ nghĩa và thuật toán tính tên. Phần bài học vẫn đủ ví dụ và đáp án để tự thực hành.

- [WHATWG HTML Living Standard — Sections](https://html.spec.whatwg.org/multipage/sections.html): heading, section và cấu trúc trang.
- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): label, input, fieldset và legend.
- [W3C WAI — Page Structure Tutorials](https://www.w3.org/WAI/tutorials/page-structure/): heading, region và tổ chức nội dung.
- [W3C WAI — Page Regions](https://www.w3.org/WAI/tutorials/page-structure/regions/): landmark và đặt tên vùng.
- [W3C WAI — Headings](https://www.w3.org/WAI/tutorials/page-structure/headings/): cấu trúc cấp heading.
- [W3C WAI — Forms: Labels](https://www.w3.org/WAI/tutorials/forms/labels/): nhãn và hướng dẫn nhập liệu.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): ảnh trang trí, thông tin, chức năng và phức tạp.
- [W3C — Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/): thuật toán tên/mô tả truy cập.
- [W3C — HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/): ánh xạ ngữ nghĩa HTML sang accessibility API.
- [W3C — Using ARIA](https://www.w3.org/TR/using-aria/): ưu tiên HTML native và hạn chế của ARIA.
- [Nu Html Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và markup.
- [axe-core](https://github.com/dequelabs/axe-core): công cụ kiểm tra trợ năng tự động có giới hạn xác định.
- [WAVE Accessibility Evaluation Tool](https://wave.webaim.org/): hỗ trợ kiểm tra trang, kết hợp đánh giá thủ công.
- [MDN — Accessibility tree](https://developer.mozilla.org/en-US/docs/Glossary/Accessibility_tree): cây trợ năng và dữ liệu mà công nghệ hỗ trợ nhận được.

**Ghi nhớ:** Kiểm tra HTML tiếp cận được không phải là “có đủ thẻ và ARIA”. **Heading** diễn đạt cấu trúc bài, **landmark** giúp đến vùng chức năng, **label** đặt tên điều khiển, **alt** thay thế thông tin hoặc chức năng của ảnh, còn **accessible name** là kết quả trình duyệt **tính theo ngữ nghĩa DOM/ARIA** chứ không phải tên class hay cỡ chữ. Hãy ưu tiên phần tử HTML native, kiểm tra `for/id` và ID trùng, phân biệt name/description/state, xem **DOM thật và Accessibility tree**, chạy công cụ tự động **kèm** thao tác bàn phím/trình đọc màn hình, rồi thử lại khi JS, CSS hoặc ảnh lỗi. Một trang đạt mục tiêu khi người học thực sự **tìm được nội dung, hiểu từng điều khiển và hoàn thành tác vụ**, không chỉ khi giao diện trông đúng trong một ảnh chụp.
