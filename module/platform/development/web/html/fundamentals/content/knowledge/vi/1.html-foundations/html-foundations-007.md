# HTML ngữ nghĩa, khả năng tiếp cận và khả năng hoạt động cơ bản

Một trang web tốt cần **diễn đạt đúng ý nghĩa của nội dung**, cho phép nhiều cách tương tác và vẫn cung cấp chức năng thiết yếu khi mạng chậm hoặc một tài nguyên bị lỗi. Trong nền tảng HTML, ba yêu cầu này gắn chặt với nhau: phần tử có ngữ nghĩa giúp trình duyệt tạo DOM có cấu trúc, giúp công nghệ hỗ trợ hiểu trang và giúp người dùng thao tác ngay cả khi chưa có CSS hoặc JavaScript.

Sau bài học, bạn có thể:

- Chọn phần tử HTML theo vai trò của nội dung, tổ chức tiêu đề và các vùng chính của trang.
- Tạo tên, mô tả và trạng thái dễ hiểu cho liên kết, nút, hình ảnh, bảng và biểu mẫu.
- Phân biệt hỗ trợ có sẵn của HTML với những việc cần bổ sung bằng CSS, JavaScript hoặc xử lý phía máy chủ.
- Giải thích vì sao thứ tự mã nguồn, cách trình duyệt tạo DOM và cách tải tài nguyên ảnh hưởng đến khả năng sử dụng.
- Kiểm tra một trang bằng bàn phím, trình đọc màn hình và tình huống tải lỗi cơ bản.

## 1. HTML ngữ nghĩa là gì?

**Ngữ nghĩa** là ý nghĩa mà phần tử HTML truyền đạt về nội dung hoặc chức năng. Ví dụ, `<h1>` nói rằng đây là tiêu đề cấp cao, `<nav>` đánh dấu vùng điều hướng, `<button>` là một lệnh có thể kích hoạt, còn `<a href="...">` là liên kết tới một địa chỉ.

Ngược lại, `<div>` và `<span>` chủ yếu dùng để nhóm nội dung, không tự xác định vai trò cụ thể. CSS có thể làm một `<div>` trông giống nút nhưng không tự cấp cho nó hành vi bàn phím, khả năng nhận focus hay vai trò nút như `<button>`.

| Nhu cầu | Phần tử nên dùng | Vì sao |
| --- | --- | --- |
| Tiêu đề theo cấp bậc | `<h1>` đến `<h6>` | Truyền đạt cấu trúc; người dùng công nghệ hỗ trợ có thể duyệt theo tiêu đề. |
| Phần nội dung có chủ đề và tiêu đề riêng | `<section>` | Nhóm một chủ đề có ý nghĩa trong tài liệu. |
| Bài viết, nhận xét hoặc mục nội dung tương đối độc lập | `<article>` | Nội dung vẫn có thể hiểu khi tách khỏi trang. |
| Điều hướng quan trọng | `<nav>` | Nhận diện vùng các liên kết điều hướng. |
| Nội dung chính của trang | `<main>` | Cung cấp điểm đến để bỏ qua nội dung lặp lại. |
| Nội dung bổ trợ liên quan | `<aside>` | Phân biệt nội dung phụ với luồng chính. |
| Nhấn mạnh ý nghĩa | `<strong>`, `<em>` | Thể hiện mức độ quan trọng hoặc trọng âm, không chỉ đổi kiểu chữ. |
| Thời gian có giá trị máy đọc được | `<time datetime="2026-12-16">16/12/2026</time>` | Phân biệt cách hiển thị và giá trị ngày chuẩn. |
| Nhóm chung để phục vụ bố cục | `<div>`, `<span>` | Phù hợp khi không có phần tử ngữ nghĩa cụ thể. |

Không phải nội dung nào cũng cần một `<section>` hoặc `<article>`. Nếu chỉ cần một hộp để căn lề, `<div>` là lựa chọn đúng. Đừng chọn thẻ vì kiểu hiển thị mặc định của trình duyệt: kiểu chữ, màu sắc và khoảng cách thuộc trách nhiệm của CSS.

### 1.1. Cấu trúc tài liệu và thứ tự đọc

Một bố cục trang bài học thường có các vùng sau:

```html
<a class="skip-link" href="#noi-dung-chinh">Bỏ qua điều hướng để đến nội dung</a>

<header>
  <p>Học HTML cơ bản</p>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
  </nav>
</header>

<main id="noi-dung-chinh">
  <article>
    <h1>Viết HTML ngữ nghĩa</h1>
    <p>Giới thiệu về cấu trúc nội dung.</p>

    <section aria-labelledby="muc-tieu">
      <h2 id="muc-tieu">Mục tiêu</h2>
      <p>Chọn đúng phần tử cho từng loại nội dung.</p>
    </section>

    <section aria-labelledby="vi-du">
      <h2 id="vi-du">Ví dụ</h2>
      <p>Một biểu mẫu sử dụng nhãn rõ ràng.</p>
    </section>
  </article>
</main>

<footer>
  <p>Thông tin liên hệ của trang học.</p>
</footer>
```

Các lưu ý khi tổ chức cấu trúc:

1. Dùng một `<main>` thể hiện nội dung chính của trang. `<header>` và `<footer>` có thể thuộc toàn trang hoặc thuộc một `<article>`/`section` cụ thể, tùy nơi đặt.
2. Sắp xếp tiêu đề theo cấp logic (`h1` cho chủ đề chính, `h2` cho mục lớn, `h3` cho mục con). Không nhảy cấp chỉ để lấy cỡ chữ; CSS có thể điều chỉnh kích thước.
3. Đặt nội dung trong **thứ tự đọc hợp lý ngay từ mã nguồn**. Thay đổi vị trí bằng CSS không đảm bảo thứ tự đọc và thứ tự Tab cũng thay đổi tương ứng.
4. Chỉ dùng `<nav>` cho nhóm liên kết điều hướng đáng kể; nếu có nhiều vùng điều hướng, đặt tên để phân biệt bằng `aria-label` hoặc `aria-labelledby`.
5. Một `<section>` nên có tiêu đề hoặc tên xác định chủ đề. Không tự động bọc mọi đoạn trong một `<section>`.

Trong ví dụ, `aria-labelledby="muc-tieu"` tham chiếu `id="muc-tieu"`: tên của vùng được lấy từ văn bản tiêu đề. `aria-label` ở `<nav>` cung cấp tên trực tiếp. Hai thuộc tính này hữu ích khi cần phân biệt các vùng; không phải phần tử nào cũng cần ARIA.

## 2. Khả năng tiếp cận bắt đầu từ HTML đúng

**Khả năng tiếp cận (accessibility)** là khả năng người dùng có những nhu cầu và cách tương tác khác nhau vẫn nhận biết, hiểu và sử dụng nội dung. Người dùng có thể chỉ dùng bàn phím, dùng trình đọc màn hình, phóng to giao diện, tắt hình ảnh hoặc có khó khăn trong việc nhìn, nghe, ghi nhớ hay điều khiển chuột.

HTML ngữ nghĩa cung cấp nhiều tính năng sẵn có: `<button>` nhận focus và kích hoạt bằng bàn phím, `<input>` có cơ chế nhập liệu, `<label>` gắn tên cho trường, `<table>` truyền đạt quan hệ hàng/cột. Tuy nhiên, dùng thẻ đúng chưa tự bảo đảm mọi yêu cầu tiếp cận: độ tương phản, cỡ vùng bấm, thông báo lỗi, phụ đề và khả năng sử dụng khi phóng to vẫn cần được kiểm tra.

### 2.1. Tên dễ hiểu và mục đích tương tác

Văn bản của liên kết và nút phải diễn đạt được mục đích trong ngữ cảnh. Hạn chế lặp đi lặp lại các tên như “Xem thêm” khi người dùng cần biết sẽ mở nội dung nào.

```html
<!-- Điều hướng: dùng liên kết có href thật. -->
<a href="/bai-hoc/html-bieu-mau">Đọc bài về biểu mẫu HTML</a>

<!-- Thao tác tại trang: dùng nút. -->
<button type="button" id="mo-bo-loc">Mở bộ lọc</button>

<!-- Gửi biểu mẫu: chỉ rõ loại nút. -->
<button type="submit">Gửi đăng ký</button>
```

Liên kết đưa người dùng đến vị trí hoặc tài nguyên khác; nút thực hiện một hành động. Nút `type="button"` chỉ có ý nghĩa khi ứng dụng cung cấp xử lý cho hành động đó; nếu không có JavaScript, nút ví dụ “Mở bộ lọc” sẽ không làm gì. Với tác vụ quan trọng, nên ưu tiên khả năng HTML thực hiện được ngay từ đầu, hoặc cung cấp đường dẫn/trang thay thế. Không dùng `<a href="#">` làm nút giả hay gắn sự kiện nhấp vào `<div>` rồi bỏ qua thao tác bàn phím.

**Tên có thể tiếp cận** thường lấy từ nội dung của liên kết/nút hoặc từ nhãn liên kết với trường nhập. Khi một nút chỉ có biểu tượng, cần cung cấp tên:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"
       width="20" height="20">
    <path d="M5 5L19 19M19 5L5 19" stroke="currentColor"
          stroke-width="2" fill="none" />
  </svg>
</button>
```

`aria-hidden="true"` ở SVG chỉ ẩn biểu tượng trang trí khỏi công nghệ hỗ trợ; `aria-label` đặt tên cho nút. Cũng cần có hành vi đóng hộp thoại thực tế và quản lý focus phù hợp; đoạn trên chỉ minh họa cách đặt tên.

Nguyên tắc thực hành: **ưu tiên phần tử HTML gốc trước khi thêm ARIA**. Một `<button>` đã có vai trò nút; viết `role="button"` cho nó thường dư thừa. ARIA bổ sung thông tin ngữ nghĩa/trạng thái, không tự cài đặt thao tác bàn phím hoặc xử lý sự kiện.

### 2.2. Hình ảnh và nội dung không phải văn bản

Thuộc tính `alt` thay thế ý nghĩa của hình ảnh khi người dùng không nhìn thấy ảnh hoặc tệp ảnh không tải được.

```html
<!-- Hình mang thông tin: mô tả điều cần biết. -->
<img src="/images/dom-tree.png"
     alt="Cây DOM có phần tử html chứa head và body; body chứa main và footer"
     width="640" height="360">

<!-- Hình chỉ để trang trí: alt rỗng. -->
<img src="/images/hoa-van.svg" alt="">
```

- Viết `alt` ngắn, mô tả **thông tin hoặc chức năng**, không nhất thiết mô tả từng chi tiết thị giác. Ảnh phức tạp như biểu đồ cần phần giải thích hoặc bảng dữ liệu ở gần.
- Ảnh liên kết cần tên thể hiện đích hoặc hành động của liên kết; tránh tên chỉ là “hình ảnh”.
- Hình trang trí có `alt=""` để trình đọc màn hình bỏ qua; việc bỏ hẳn `alt` không có nghĩa tương đương.
- `<figure>` kết hợp `<figcaption>` khi cần chú thích. `alt` và chú thích có nhiệm vụ khác nhau, nên tránh lặp y nguyên thông tin.

Video có lời nói nên có phụ đề đồng bộ phù hợp, và nội dung quan trọng bằng âm thanh nên có bản chép lời khi cần. Ví dụ:

```html
<video controls width="640" poster="/media/minh-hoa.jpg">
  <source src="/media/gioi-thieu.mp4" type="video/mp4">
  <track kind="captions" src="/media/gioi-thieu.vi.vtt"
         srclang="vi" label="Tiếng Việt" default>
  Trình duyệt không hỗ trợ phát video này.
</video>
<p><a href="/media/gioi-thieu-transcript.html">Đọc bản chép lời video</a></p>
```

`controls` cho phép dùng các điều khiển phát có sẵn. Bản chép lời là đường dẫn độc lập, còn tệp `.vtt` cần được cung cấp thật. Với `<iframe>`, đặt `title` diễn đạt nội dung khung để người dùng phân biệt được các khung.

### 2.3. Bàn phím và trạng thái focus

Hãy thử dùng trang mà không chạm chuột: `Tab` tiến đến phần tử tương tác, `Shift+Tab` đi ngược, `Enter` kích hoạt liên kết/nút, và `Space` thường kích hoạt nút hoặc điều khiển phù hợp. Phím thực tế còn tùy hệ điều hành, trình duyệt và loại phần tử.

Thứ tự focus thường đi theo DOM, vì vậy hãy viết thứ tự mã nguồn hợp lý. Tránh `tabindex` có giá trị dương để ép một thứ tự riêng; nó khó duy trì và thường gây bất ngờ. Không loại bỏ viền focus nếu chưa có chỉ báo thay thế rõ ràng.

Liên kết “Bỏ qua điều hướng” trong ví dụ ở mục 1 giúp người dùng bàn phím đến nội dung chính nhanh hơn. CSS có thể giấu liên kết khỏi tầm nhìn thông thường nhưng phải làm nó xuất hiện khi nhận focus:

```css
.skip-link {
  position: absolute;
  left: 0;
  top: -5rem;
}
.skip-link:focus {
  top: 0.5rem;
  z-index: 1000;
  background: white;
  color: black;
}
:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
```

Quy tắc trên giả định liên kết có `class="skip-link"`. Trong trường hợp CSS không tải, liên kết vẫn hiển thị và sử dụng được; đó là một hành vi dự phòng chấp nhận được.

## 3. Biểu mẫu rõ ràng và hoạt động không phụ thuộc JavaScript

Một biểu mẫu cần được hiểu ở cả ba cấp độ: người dùng nhìn thấy tên trường và chỉ dẫn, công nghệ hỗ trợ nhận được tên/mô tả, và máy chủ nhận được cặp `name=value` để xử lý.

```html
<form action="/dang-ky" method="post">
  <p>Các trường ghi “bắt buộc” cần được điền.</p>

  <p>
    <label for="ho-ten">Họ và tên (bắt buộc)</label>
    <input id="ho-ten" name="hoTen" type="text"
           autocomplete="name" required>
  </p>

  <p>
    <label for="email">Địa chỉ email (bắt buộc)</label>
    <span id="goi-y-email">Dùng địa chỉ bạn có thể nhận thư.</span>
    <input id="email" name="email" type="email"
           autocomplete="email" aria-describedby="goi-y-email" required>
  </p>

  <fieldset>
    <legend>Bạn muốn nhận loại tài liệu nào?</legend>
    <label>
      <input type="radio" name="loaiTaiLieu" value="bai-hoc" checked>
      Bài học
    </label>
    <label>
      <input type="radio" name="loaiTaiLieu" value="bai-tap">
      Bài tập
    </label>
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Ý nghĩa của các thành phần:

| Thành phần | Tác dụng |
| --- | --- |
| `<label for="email">` và `id="email"` | Liên kết tên hiển thị với đúng trường; nhấp nhãn có thể đưa focus vào trường. |
| `name="email"` | Đặt tên dữ liệu được gửi tới máy chủ; `id` không thay thế `name`. |
| `type="email"`, `required` | Trình duyệt cung cấp kiểm tra đầu vào cơ bản trước khi gửi. |
| `autocomplete="name"` / `"email"` | Giúp trình duyệt nhận diện loại dữ liệu để hỗ trợ điền biểu mẫu. |
| `aria-describedby="goi-y-email"` | Cho phép công nghệ hỗ trợ liên hệ trường với chỉ dẫn bổ sung. |
| `<fieldset>` và `<legend>` | Đặt tên chung cho nhóm điều khiển liên quan. |
| `action` và `method` | Chỉ định nơi và cách gửi dữ liệu, kể cả khi JavaScript không chạy. |

Không dùng `placeholder` thay nhãn: chữ gợi ý biến mất khi nhập và có thể khó nhận biết. Không đánh dấu mọi trường bằng `aria-required` khi đã có `required` HTML. Việc kiểm tra tự động của trình duyệt giúp người dùng, nhưng **máy chủ vẫn phải xác thực dữ liệu**, xử lý lỗi và trả phản hồi rõ ràng. Trong ví dụ, `/dang-ky` là đường dẫn minh họa; để biểu mẫu hoạt động thực tế, ứng dụng phải có endpoint xử lý `POST` này.

Khi máy chủ phát hiện email đã được dùng, trang trả về có thể đặt thông báo lỗi ngay cạnh trường và liên kết nó bằng `aria-describedby`:

```html
<label for="email-loi">Địa chỉ email (bắt buộc)</label>
<input id="email-loi" name="email" type="email" required
       value="ban@example.com"
       aria-invalid="true" aria-describedby="loi-email">
<p id="loi-email">Địa chỉ email này đã được đăng ký. Hãy dùng email khác.</p>
```

Chỉ thêm `aria-invalid="true"` khi đã xác định trường không hợp lệ; xóa trạng thái khi lỗi được sửa. Khi thông báo thay đổi động bằng JavaScript, có thể dùng một vùng thông báo phù hợp (`role="status"` hoặc `role="alert"` tùy mức khẩn cấp), đồng thời giữ nội dung lỗi hiển thị bằng chữ. Phản hồi lỗi nên chỉ rõ **trường nào sai và cách sửa**, không chỉ đổi màu viền đỏ.

## 4. Bảng dữ liệu và quan hệ hàng/cột

Dùng `<table>` cho dữ liệu có quan hệ theo hàng và cột. Đừng dùng bảng chỉ để chia trang thành nhiều cột trình bày: CSS Grid hoặc Flexbox thích hợp hơn cho bố cục.

```html
<table>
  <caption>Lịch học HTML cơ bản</caption>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">1</th>
      <td>Cấu trúc tài liệu và DOM</td>
      <td>60 phút</td>
    </tr>
    <tr>
      <th scope="row">2</th>
      <td>Biểu mẫu và khả năng tiếp cận</td>
      <td>90 phút</td>
    </tr>
  </tbody>
</table>
```

`<caption>` đặt tên và bối cảnh cho bảng. `<th scope="col">` xác định tiêu đề cột và `<th scope="row">` xác định tiêu đề hàng. Với bảng phức tạp có tiêu đề nhiều tầng, có thể cần `id` và `headers`, nhưng hãy ưu tiên bảng đơn giản, dễ hiểu trước.

## 5. Trình duyệt tạo DOM và tải tài nguyên như thế nào?

Một cách hình dung đơn giản về quá trình tải trang:

1. Trình duyệt nhận dữ liệu HTML từ mạng và **phân tích cú pháp dần dần** để tạo cây DOM (Document Object Model). Thẻ, thuộc tính và văn bản trở thành các nút mà JavaScript có thể truy cập.
2. Trình duyệt phát hiện tài nguyên tham chiếu như CSS, JavaScript, hình ảnh và phông chữ, rồi yêu cầu tải chúng. Các tài nguyên có thể tải song song, nhưng thời điểm thực thi và khả năng hiển thị khác nhau theo loại.
3. CSS góp phần tạo kiểu và bố cục. JavaScript có thể đọc/sửa DOM hoặc bổ sung chức năng. Sau đó trình duyệt vẽ giao diện và cập nhật khi tài nguyên hoặc nội dung thay đổi.

Vì DOM được tạo từ **cấu trúc HTML thực tế**, dùng đúng thẻ ngay trong tài liệu gốc giúp nội dung có ý nghĩa trước khi các bước tăng cường hoàn tất. Trình đọc màn hình sử dụng thông tin về DOM và cây tiếp cận do trình duyệt cung cấp; nó không chỉ dựa vào hình thức CSS.

Không phải mọi tài nguyên đều làm trình phân tích HTML dừng như nhau:

- Script thông thường không có `async`/`defer` có thể chặn quá trình phân tích khi trình duyệt gặp nó và phải tải/thực thi script.
- `<script src="/assets/site.js" defer></script>` cho phép phân tích HTML tiếp tục; script được chạy sau khi tài liệu đã được phân tích xong và trước `DOMContentLoaded` (đối với script classic bên ngoài). Nhiều script `defer` giữ thứ tự xuất hiện.
- `async` phù hợp với script độc lập: chạy khi đã tải xong nên không đảm bảo thứ tự so với các script khác hay thời điểm DOM đã sẵn sàng.
- CSS có thể trì hoãn hiển thị; hình ảnh có thể xuất hiện sau phần văn bản. Đặt `width` và `height` cho ảnh giúp trình duyệt dự trù chỗ, giảm xê dịch bố cục.

### 5.1. HTML là nền tảng, CSS và JavaScript là tăng cường

**Progressive enhancement (tăng cường dần)** là cách xây dựng một phiên bản chức năng cốt lõi bằng HTML trước, sau đó cải thiện giao diện bằng CSS và thêm tiện ích bằng JavaScript. Người dùng với kết nối yếu hoặc trình duyệt giới hạn vẫn có thể đọc nội dung và dùng các luồng quan trọng.

Ví dụ về một trang có nền tảng tự hoạt động:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Gửi góp ý cho trang học HTML.">
  <title>Góp ý về bài học HTML</title>
  <link rel="stylesheet" href="/assets/site.css">
  <script src="/assets/site.js" defer></script>
</head>
<body>
  <a class="skip-link" href="#noi-dung">Đến nội dung chính</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Góp ý về bài học HTML</h1>
    <p>Chúng tôi đọc từng góp ý để cải thiện nội dung.</p>

    <details>
      <summary>Thông tin nào nên có trong góp ý?</summary>
      <p>Cho biết phần bài học, vấn đề bạn gặp và kết quả mong đợi.</p>
    </details>

    <form action="/gop-y" method="post">
      <p>
        <label for="noi-dung-gop-y">Nội dung góp ý (bắt buộc)</label>
        <textarea id="noi-dung-gop-y" name="noiDung" required></textarea>
      </p>
      <button type="submit">Gửi góp ý</button>
    </form>
  </main>

  <footer><p>Trang học HTML</p></footer>
</body>
</html>
```

Giả sử máy chủ hỗ trợ các đường dẫn `/bai-hoc` và `POST /gop-y`, cách trang phản ứng trong các tình huống sau là:

| Tình huống | Khả năng sử dụng còn lại |
| --- | --- |
| CSS tải thành công | Nội dung được trình bày đẹp hơn; cấu trúc và điều khiển HTML không đổi. |
| CSS không tải | Liên kết, tiêu đề, `<details>`, `<textarea>` và nút gửi vẫn hiển thị theo kiểu mặc định. |
| JavaScript không tải/bị tắt | `<details>` vẫn mở/đóng bằng trình duyệt; biểu mẫu vẫn gửi yêu cầu HTTP thông thường. |
| Ảnh minh họa không tải (nếu trang có ảnh) | `alt` phù hợp giúp truyền đạt ý nghĩa cần thiết thay ảnh. |
| Mạng chậm | Văn bản HTML có thể được đọc khi nhận và phân tích tới phần đó; chức năng cần phản hồi máy chủ vẫn phụ thuộc kết nối. |
| Máy chủ không đáp ứng | Form không thể hoàn tất gửi; HTML không thể thay thế việc xử lý của máy chủ. Cần phản hồi lỗi và cách thử lại phù hợp. |

Một vài hướng xử lý thực tế:

- Đặt nội dung quan trọng trực tiếp trong HTML hoặc bảo đảm nội dung có đường truy cập HTML phù hợp; đừng buộc người học phải chờ script tải xong mới thấy văn bản chính.
- Dùng liên kết với `href` hợp lệ và biểu mẫu có `action`, `method`, `name`; chỉ can thiệp việc gửi bằng JavaScript khi đã có luồng xử lý ổn định và đường dự phòng.
- Dùng các điều khiển gốc như `<details>/<summary>`, `<button>`, `<select>` khi phù hợp, thay vì dựng lại từ các phần tử không tương tác.
- Dùng `<noscript>` để giải thích rõ một tính năng **thực sự** đòi hỏi JavaScript; không coi nó là cách thay thế cho nội dung nền tảng bị thiếu.

Lưu ý: trang hoạt động không cần JavaScript không có nghĩa là mọi chức năng đều sử dụng được khi **mất mạng**. Gửi biểu mẫu tới máy chủ vẫn cần kết nối. Khả năng sử dụng cơ bản là giữ được phần nội dung và tương tác mà HTML/trình duyệt có thể cung cấp trong điều kiện thực tế.

## 6. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `<div onclick="...">` thay nút | Thiếu vai trò, focus và thao tác bàn phím mặc định | Dùng `<button type="button">` và cài đặt hành động cần thiết. |
| Dùng `<a href="#">` cho hành động | Tạo liên kết giả, có thể nhảy lên đầu trang | Dùng `<button>` cho hành động hoặc `href` thật cho điều hướng. |
| Dùng `<h4>` chỉ vì muốn chữ nhỏ | Cấu trúc tiêu đề khó hiểu | Chọn cấp tiêu đề theo nội dung, đổi cỡ chữ qua CSS. |
| Chỉ có `placeholder`, không có `<label>` | Người dùng khó biết trường nhận dữ liệu gì | Thêm nhãn hiển thị gắn qua `for`/`id`. |
| Ảnh mang thông tin nhưng `alt=""` | Mất ý nghĩa với người không thấy ảnh | Viết `alt` truyền tải thông tin hoặc cung cấp văn bản tương đương. |
| Xóa `outline` khi focus | Người dùng bàn phím không nhận ra vị trí | Giữ chỉ báo focus rõ, có thể dùng `:focus-visible`. |
| Xây phần nội dung chính hoàn toàn bằng script | Người dùng phải chờ script; lỗi tải làm trang trống | Cung cấp nội dung và tác vụ nền bằng HTML. |
| Chỉ kiểm tra dữ liệu ở trình duyệt | Yêu cầu trực tiếp tới server có thể bỏ qua kiểm tra | Xác thực và trả lỗi rõ ràng ở máy chủ. |

## 7. Tự thực hành và kiểm tra

**Bài thực hành:** Tạo một trang “Đăng ký nhận bài học HTML” với phần đầu trang, điều hướng, một bài viết giới thiệu, hình minh họa, bảng lịch học và biểu mẫu nhận email. Trang phải cho phép người dùng đọc lịch học và gửi biểu mẫu bằng HTML thuần (giả định máy chủ cung cấp endpoint nhận đăng ký). CSS và JavaScript chỉ là phần mở rộng tùy chọn.

Yêu cầu tối thiểu:

1. Có `<!doctype html>`, `<html lang="vi">`, `<meta charset>`, `<meta name="viewport">` và `<title>` diễn đạt nội dung.
2. Có một nội dung chính `<main>`, tiêu đề được sắp theo cấp, vùng `<nav>` có tên rõ ràng và liên kết bỏ qua điều hướng.
3. Hình thông tin có `alt` đúng mục đích; bảng có `<caption>` và tiêu đề hàng/cột với `scope`.
4. Trường email có `<label>`, `id`, `name`, `type="email"`, `required`; biểu mẫu có `action`, `method` và nút gửi.
5. Có ít nhất một mục mở rộng `<details>` hoạt động mà không cần JavaScript.

**Tự đối chiếu bằng thao tác thực tế:**

- Chỉ dùng bàn phím: có thể đến mọi điều khiển, thấy focus và kích hoạt liên kết, nút gửi, `<details>` không?
- Xem trang ở mức phóng to cao hoặc màn hình hẹp: nội dung có còn theo đúng thứ tự đọc, tránh bị che khuất không?
- Dùng trình đọc màn hình (nếu có): có thể duyệt danh sách tiêu đề, vùng chính, nhãn trường và quan hệ tiêu đề bảng không?
- Tắt JavaScript, thử chặn CSS/ảnh trong Developer Tools: nội dung cốt lõi có còn đọc được và biểu mẫu có luồng gửi thông thường không?
- Gửi email trống/không hợp lệ: trình duyệt phản hồi ra sao? Nếu máy chủ trả lỗi, trang có giải thích cách sửa và giữ lại dữ liệu hợp lệ khác không?

Một trang HTML có ngữ nghĩa tốt là nền tảng để xây dựng khả năng tiếp cận và chịu lỗi. Hãy bắt đầu bằng nội dung, cấu trúc, liên kết và biểu mẫu đúng chuẩn; sau đó nâng cao cách trình bày và tương tác trong khi liên tục kiểm tra bằng những cách sử dụng thực tế.
