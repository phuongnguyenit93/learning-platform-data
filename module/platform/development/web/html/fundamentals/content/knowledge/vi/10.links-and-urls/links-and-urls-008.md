# Phân biệt liên kết để di chuyển với `button` để thực hiện hành động

Trong chương **Liên kết và URL** của **WEB_HTML**, hai thành phần có thể trông giống nhau trên giao diện nhưng phục vụ hai mục đích khác nhau: **liên kết** `<a href="...">` giúp người dùng **đi đến một địa chỉ hoặc một vị trí trong tài liệu**; **nút** `<button>` giúp người dùng **thực hiện một hành động**, chẳng hạn gửi biểu mẫu, mở hộp thoại hoặc thay đổi trạng thái giao diện.

Chọn đúng phần tử làm cho trang HTML có **ngữ nghĩa rõ ràng, dễ tiếp cận**, hoạt động đúng với bàn phím và công nghệ hỗ trợ, đồng thời giữ được chức năng cốt lõi khi mạng chậm hoặc JavaScript gặp lỗi. Đây không đơn thuần là lựa chọn giữa chữ gạch chân và hình chữ nhật có viền: **ý định của thao tác quyết định phần tử HTML**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Quyết định khi nào dùng `<a href>` và khi nào dùng `<button>` dựa trên kết quả mà người dùng mong đợi.
- Viết liên kết tới trang khác, vị trí trong cùng trang, email, số điện thoại và tài nguyên tải xuống.
- Dùng nút đúng loại `type="button"`, `type="submit"`, `type="reset"` trong hoặc ngoài biểu mẫu.
- Hiểu những khác biệt quan trọng về bàn phím, thứ tự focus, khả năng mở tab mới và ngữ nghĩa mà công nghệ hỗ trợ nhận biết.
- Tránh các mẫu sai như `href="#"` cho hành động, `<a>` không có `href` giả làm liên kết, hoặc `<div onclick>` giả làm nút.
- Thiết kế tương tác có phương án dự phòng khi JavaScript không hoạt động.

## 2. Quy tắc chọn nhanh: đi đâu hay làm gì?

Hãy hỏi: **Sau khi kích hoạt thành phần, điều chính mà người dùng muốn là đến một tài nguyên/vị trí mới, hay thực hiện thao tác trên trạng thái/dữ liệu?**

| Ý định của người dùng | Phần tử phù hợp | Ví dụ |
|---|---|---|
| Mở trang “Giới thiệu” | Liên kết `<a href="/gioi-thieu">` | Đi tới một URL khác. |
| Đọc phần “Liên hệ” ở cuối trang | Liên kết `<a href="#lien-he">` | Điều hướng đến một vị trí có `id`. |
| Mở tài liệu PDF có URL riêng | Liên kết `<a href="/tai-lieu.pdf">` | Truy cập tài nguyên. |
| Mở ứng dụng email để soạn thư | Liên kết `<a href="mailto:...">` | Kích hoạt một địa chỉ có lược đồ URL phù hợp. |
| Mở/đóng vùng nội dung bằng script | Nút `<button type="button">` | Thay đổi trạng thái giao diện. |
| Mở hộp thoại xác nhận | Nút `<button type="button">` | Gọi hành động trong trang. |
| Gửi dữ liệu biểu mẫu | Nút `<button type="submit">` | Kích hoạt quá trình gửi form. |
| Xóa một mục đã lưu | Nút `<button type="button">` hoặc nút submit của form POST | Hành động có thể thay đổi dữ liệu. |
| Chọn bộ lọc và gửi truy vấn tìm kiếm | Nút `<button type="submit">` trong form GET | Người dùng **gửi biểu mẫu**, dù kết quả có URL mới. |

Quy tắc “đi đâu / làm gì” là điểm khởi đầu, nhưng cần xét **ngữ cảnh HTML**. Chẳng hạn, nút **Tìm kiếm** gửi một biểu mẫu có thể đưa người dùng sang trang kết quả; nó vẫn là **nút submit** vì thao tác chính là **gửi các giá trị của form**. Ngược lại, liên kết “Xem các kết quả tìm kiếm” tới một URL cố định là liên kết.

## 3. Dùng `<a href>` cho điều hướng

Phần tử `<a>` trở thành **siêu liên kết** khi có `href` hợp lệ. Thuộc tính này chứa URL của đích đến; đích có thể là trang web, một phần trong trang, tệp hoặc lược đồ URL như `mailto:` và `tel:`.

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc/html">Khóa học HTML</a>
  <a href="/gioi-thieu">Giới thiệu</a>
</nav>
```

Ba liên kết có **URL rõ ràng**, không phụ thuộc JavaScript để trình duyệt biết đích đến. Người dùng thường có thể nhấn `Enter` khi liên kết được focus, mở trong tab mới bằng chức năng trình duyệt, sao chép địa chỉ hoặc lưu bookmark. Điều này quan trọng khi mạng chậm: trình duyệt biết đường đi ngay từ HTML, trước cả khi các script ứng dụng tải xong.

### 3.1. URL tuyệt đối, tương đối và fragment

```html
<!-- URL tuyệt đối -->
<a href="https://developer.mozilla.org/">Tài liệu MDN</a>

<!-- Đường dẫn từ gốc website hiện tại -->
<a href="/huong-dan/html">Hướng dẫn HTML</a>

<!-- Đường dẫn tương đối so với URL hiện tại -->
<a href="bai-tiep-theo.html">Bài tiếp theo</a>

<!-- Vị trí trong cùng tài liệu -->
<a href="#vi-du">Đi tới phần ví dụ</a>

<section id="vi-du">
  <h2>Ví dụ</h2>
  <p>Đây là phần đích của liên kết fragment.</p>
</section>
```

| Kiểu URL | Cách được phân giải | Điều cần kiểm tra |
|---|---|---|
| `https://...` | Có thông tin lược đồ và máy chủ. | Địa chỉ tồn tại, dùng HTTPS khi phù hợp. |
| `/huong-dan/html` | Tính từ **gốc website**. | Ứng dụng có được triển khai ở đúng gốc hay dưới một đường dẫn con? |
| `bai-tiep-theo.html` | Tương đối với **URL cơ sở** của tài liệu. | Thư mục hiện tại và có dùng phần tử `<base>` không? |
| `#vi-du` | Vị trí của phần tử có `id="vi-du"` trong cùng tài liệu. | `id` tồn tại và không bị trùng. |

Một phần tử `<base href="...">` trong `<head>` có thể thay đổi cách phân giải nhiều URL tương đối; vì thế, nếu đường dẫn đưa đến sai trang, hãy kiểm tra **URL nguồn, `<base>` và đích đã phân giải** trong trình duyệt.

### 3.2. Email, điện thoại và tệp tải xuống

```html
<p>
  Hỗ trợ:
  <a href="mailto:hotro@example.org">Gửi email cho bộ phận hỗ trợ</a>
  hoặc <a href="tel:+842812345678">Gọi số hỗ trợ</a>.
</p>

<p>
  <a href="/tai-lieu/huong-dan.pdf" download>
    Tải hướng dẫn (PDF)
  </a>
</p>
```

`mailto:` và `tel:` yêu cầu trình duyệt/hệ điều hành có ứng dụng hoặc trình xử lý phù hợp. Thuộc tính `download` gợi ý tải tệp thay vì điều hướng khi được trình duyệt cho phép, nhưng có giới hạn, đặc biệt với URL khác nguồn (*cross-origin*) hoặc chính sách phản hồi của server. Không hứa rằng mọi thiết bị đều tự tải thay vì mở PDF.

Nếu một tài nguyên là tệp tải về hoặc mở được trực tiếp bằng URL, **liên kết** thường là cách tự nhiên để người dùng truy cập. Nếu sản phẩm cần **tạo một tệp mới ngay lúc nhấn** (ví dụ xuất báo cáo từ bộ lọc hiện tại), nút có thể phù hợp để kích hoạt hành động tạo/xuất, sau đó ứng dụng trả về tệp hoặc URL.

### 3.3. Liên kết mở cửa sổ hoặc tab mới

```html
<a
  href="https://example.org/tai-lieu"
  target="_blank"
  rel="noopener"
>
  Mở tài liệu bên ngoài (tab mới)
</a>
```

`target="_blank"` yêu cầu mở trong ngữ cảnh duyệt mới, tùy thiết lập trình duyệt. Dùng `rel="noopener"` để ngăn trang đích truy cập `window.opener`; các trình duyệt hiện đại thường mặc định ngăn điều này với `_blank`, nhưng khai báo tường minh vẫn rõ ý. Có thể dùng thêm `noreferrer` nếu cần hạn chế gửi thông tin Referer, nhưng đây là quyết định khác về quyền riêng tư. Nên báo trước khi một liên kết sẽ mở tab mới, nhất là với người dùng công nghệ hỗ trợ.

## 4. Dùng `<button>` cho hành động

`<button>` là phần tử điều khiển tương tác. Nó có thể mở hộp thoại, thay đổi lựa chọn, bật/tắt trạng thái hoặc gửi một biểu mẫu.

```html
<button type="button" id="mo-huong-dan">Mở hướng dẫn</button>
<button type="button" id="sao-chep">Sao chép mã</button>
```

Các nút trên có **tên truy cập từ văn bản hiển thị**, giúp người dùng biết thao tác. Tuy nhiên, nút `type="button"` **không tự biết phải thực hiện hành động nào**: hành vi cụ thể cần được kết nối với JavaScript hoặc một cơ chế tương tác thích hợp. Nếu JavaScript không chạy, nút tự tạo bằng HTML mà không có handler sẽ không thực hiện thao tác mong đợi. Có thể dùng phần tử HTML sẵn có (chẳng hạn `<details>`/`<summary>` cho khối mở rộng) hoặc chỉ thêm nút bằng JavaScript khi tính năng đã được khởi tạo.

### 4.1. Ba giá trị quan trọng của `type`

| Cách viết | Ý nghĩa | Tình huống |
|---|---|---|
| `<button type="button">` | Nút hành động thông thường, không tự gửi form. | Mở popup, hiển thị chi tiết, sao chép. |
| `<button type="submit">` | Gửi biểu mẫu chứa nút hoặc form được liên kết. | Tìm kiếm, đăng nhập, lưu dữ liệu. |
| `<button type="reset">` | Đưa các điều khiển form về **giá trị mặc định ban đầu**. | Trường hợp giao diện thật sự cần đặt lại. |

**Lỗi thường gặp:** một `<button>` không có `type` khi gắn với form có **mặc định là nút submit**. Nếu mục tiêu là hành động JavaScript trong form, hãy ghi rõ `type="button"` để tránh gửi form ngoài ý muốn.

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search" required>

  <button type="submit">Tìm kiếm</button>
  <button type="reset">Nhập lại</button>
  <button type="button" id="hien-meo">Hiện mẹo tìm kiếm</button>
</form>
```

Nếu server có xử lý `GET /tim-kiem?q=html`, nút **Tìm kiếm** có thể gửi truy vấn và nhận trang kết quả mà **không cần JavaScript**. Nút **Nhập lại** trở về giá trị mặc định của các trường, **không** xóa dữ liệu đã lưu trên server và cũng không phải thao tác “Hoàn tác” các thay đổi đã gửi đi. Nút **Hiện mẹo** cần được triển khai chức năng; nếu dùng nó thật, đừng để nút không phản hồi khi script lỗi.

### 4.2. Hành động thay đổi dữ liệu

Ví dụ thao tác xóa một mục trên server cần **hành động gửi dữ liệu** có chủ đích, không nên dùng liên kết GET gây xóa:

```html
<form action="/ghi-chu/42/xoa" method="post">
  <button type="submit">Xóa ghi chú này</button>
</form>
```

Đây là minh họa về **ngữ nghĩa HTML và phương thức HTTP**: một máy chủ thật còn phải xác thực quyền, kiểm tra yêu cầu, chống CSRF, xử lý lỗi và có thể yêu cầu xác nhận trước hành động không thể hoàn tác. Đoạn HTML không tự xóa dữ liệu nếu không có server xử lý. Liên kết `<a href="/ghi-chu/42/xoa">` tạo ra một **điều hướng GET** và không phù hợp để gây thay đổi dữ liệu quan trọng.

## 5. Khác biệt về bàn phím và công nghệ hỗ trợ

`<a href>` và `<button>` đều có khả năng focus bằng bàn phím theo mặc định, nhưng cách tương tác không giống nhau:

| Thuộc tính/hành vi | Liên kết `<a href>` | Nút `<button>` |
|---|---|---|
| Vai trò ngữ nghĩa phổ biến | `link` | `button` |
| Kích hoạt bằng bàn phím | `Enter` | `Enter` hoặc `Space` |
| Hành vi khi nhấn `Space` mặc định | Thường cuộn trang. | Kích hoạt nút theo cơ chế của trình duyệt. |
| Hỗ trợ mở tab mới/sao chép URL qua giao diện trình duyệt | Có, khi `href` hợp lệ. | Không có URL điều hướng tích hợp. |
| Có thể `disabled` tự nhiên | Không có thuộc tính `disabled` dành cho anchor. | Có thuộc tính `disabled`. |
| Có thể tự gửi form | Không. | Có nếu là nút submit liên kết với form. |

Trình đọc màn hình và các công nghệ hỗ trợ có thể thông báo một thành phần là “liên kết” hoặc “nút” dựa trên ngữ nghĩa. Người dùng dựa vào thông báo đó để dự đoán cách dùng. Vì vậy, một liên kết **trông giống nút** vẫn nên là liên kết khi mục tiêu là điều hướng; còn một nút **trông giống văn bản gạch chân** vẫn nên là nút khi mục tiêu là hành động.

### 5.1. Tên có thể truy cập

Tên của phần tử nên mô tả đích đến hoặc hành động:

```html
<!-- Không rõ đích nếu đứng riêng trong danh sách liên kết -->
<a href="/khoa-hoc/html">Bấm vào đây</a>

<!-- Rõ đích -->
<a href="/khoa-hoc/html">Xem khóa học HTML cơ bản</a>

<!-- Rõ hành động -->
<button type="button">Hiển thị mục lục</button>
```

Nút chỉ có biểu tượng cần tên có thể truy cập, ví dụ:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <span aria-hidden="true">×</span>
</button>
```

Trong ứng dụng thật, nút đóng cần được nối với chức năng đóng hộp thoại. `aria-label` **không tự gắn hành vi**, chỉ cung cấp tên cho công nghệ hỗ trợ. Khi có chữ hiển thị đầy đủ, thường không cần thêm `aria-label` trùng lặp.

### 5.2. Không làm mất focus

Các thành phần tương tác gốc thường đã được bàn phím hỗ trợ; tránh xóa đường viền focus mà không thay bằng chỉ báo tương đương. Ví dụ CSS:

```css
a:focus-visible,
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Hãy thử `Tab`, `Shift+Tab`, `Enter` và `Space`. Không dùng `<div onclick="...">` hoặc `<span onclick="...">` chỉ vì có thể CSS hóa thành nút: chúng **không tự có vai trò điều khiển, thứ tự focus hay cách dùng bàn phím giống nút**. Khi phần tử gốc phù hợp, ưu tiên phần tử gốc thay vì phải tự viết lại các đặc tính này bằng ARIA và JavaScript.

## 6. Những mẫu dễ nhầm và cách sửa

### 6.1. Liên kết rỗng hoặc `href="#"` cho hành động

```html
<!-- Sai mục đích: nhấn để mở menu nhưng giả làm liên kết -->
<a href="#" onclick="showMenu()">Mở menu</a>

<!-- Đúng loại phần tử khi menu mở bằng JavaScript -->
<button type="button" id="nut-menu">Mở menu</button>
```

`href="#"` là fragment trỏ về đầu tài liệu (trong nhiều ngữ cảnh), có thể khiến trang cuộn/đổi URL và vẫn thiếu ngữ nghĩa hành động. Nếu JavaScript không hoạt động, nó không mở được menu. Nếu thành phần có mục đích **đi đến trang menu**, hãy viết một liên kết thực sự, chẳng hạn `<a href="/danh-muc">`. Nếu là nút mở/đóng menu, dùng `<button>` và quản lý trạng thái truy cập như `aria-expanded` khi cần.

### 6.2. `<a>` không có `href`

```html
<!-- Có thẻ a nhưng chưa có đích -->
<a class="link">Xem bài học</a>

<!-- Liên kết thực sự -->
<a href="/bai-hoc/1">Xem bài học</a>
```

Một `<a>` không có `href` **không phải siêu liên kết điều hướng**, thông thường không được focus hoặc kích hoạt như liên kết. Nếu URL chưa có, hãy xác định đích phù hợp trước khi tạo liên kết; không thêm `href="#"` để giả lập.

### 6.3. Nút dùng JavaScript để chuyển trang

```html
<!-- Không thuận tiện cho việc sao chép/mở tab mới -->
<button type="button" onclick="location.href='/khoa-hoc/html'">
  Xem khóa học HTML
</button>

<!-- Dùng liên kết khi mục tiêu là đến URL -->
<a href="/khoa-hoc/html">Xem khóa học HTML</a>
```

Đoạn dùng nút vẫn có thể chuyển trang khi script chạy, nhưng đánh mất các khả năng điều hướng tích hợp của liên kết. Trong **SPA** (*single-page application*), một router có thể bắt sự kiện nhấn liên kết để điều hướng phía client; điều hướng vẫn nên thể hiện bằng một `<a href>` có URL có thể truy cập, thay vì nút giả làm đường dẫn.

### 6.4. Không lồng các thành phần tương tác vào nhau

```html
<!-- Cấu trúc không phù hợp -->
<a href="/san-pham/7">
  Xem sản phẩm
  <button type="button">Thêm vào giỏ</button>
</a>

<!-- Hai thao tác độc lập -->
<article>
  <h2><a href="/san-pham/7">Xem sản phẩm 7</a></h2>
  <button type="button">Thêm sản phẩm 7 vào giỏ</button>
</article>
```

Không đặt nút trong liên kết hoặc liên kết trong nút: các thành phần tương tác lồng nhau có thể gây nhầm lẫn khi focus và kích hoạt, đồng thời vi phạm những quy tắc nội dung HTML. Hai thao tác khác nhau cần những điều khiển riêng. Trong ví dụ này, nút **Thêm vào giỏ** còn cần chức năng thực tế tương ứng; nếu gửi form để cập nhật giỏ hàng, cân nhắc nút submit của form.

### 6.5. Trạng thái vô hiệu hóa

```html
<button type="button" disabled>Đang xử lý</button>
```

Nút HTML hỗ trợ `disabled`: người dùng không thể tương tác như nút bình thường. Với liên kết, `aria-disabled="true"` chỉ **thông báo trạng thái cho công nghệ hỗ trợ**, không tự chặn điều hướng qua `href`. Nếu một đích chưa sẵn sàng, hãy cân nhắc hiển thị văn bản “Chưa có bài học” hoặc chưa cung cấp liên kết; đừng giả vờ rằng một anchor `href` đã bị vô hiệu hóa chỉ nhờ một thuộc tính ARIA.

## 7. Ví dụ đầy đủ: điều hướng, biểu mẫu và hành động nâng cao

Ví dụ sau có các thành phần với mục đích khác nhau:

- **Liên kết** tới hai phần của trang bằng fragment.
- **Biểu mẫu tìm kiếm GET** có nút submit thật.
- **Nội dung hướng dẫn** luôn có sẵn ngay trong HTML.
- **Nút “Thu gọn / Mở rộng”** chỉ được tạo khi JavaScript chạy thành công, nên khi script bị tắt người đọc vẫn xem được hướng dẫn.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học liên kết và nút</title>
  <style>
    a:focus-visible, button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Học liên kết và nút trong HTML</h1>
    <nav aria-label="Mục lục">
      <a href="#ly-thuyet">Lý thuyết</a>
      <a href="#thuc-hanh">Thực hành</a>
    </nav>
  </header>

  <main>
    <section id="ly-thuyet">
      <h2>Lý thuyết</h2>
      <p id="ghi-chu">
        Liên kết dẫn đến địa chỉ mới; nút dùng cho một hành động.
        Biểu mẫu có thể gửi bằng nút submit ngay cả khi không có JavaScript.
      </p>
      <div id="cho-nut"></div>
    </section>

    <section id="thuc-hanh">
      <h2>Thực hành tìm kiếm</h2>
      <form action="/tim-kiem" method="get" role="search">
        <label for="q">Từ khóa</label>
        <input id="q" type="search" name="q" required>
        <button type="submit">Tìm kiếm bài học</button>
      </form>
      <p>
        <a href="#ly-thuyet">Quay lại phần lý thuyết</a>.
      </p>
    </section>
  </main>

  <script>
    const note = document.getElementById("ghi-chu");
    const host = document.getElementById("cho-nut");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Thu gọn hướng dẫn";
    button.setAttribute("aria-controls", "ghi-chu");
    button.setAttribute("aria-expanded", "true");

    button.addEventListener("click", () => {
      const shouldHide = !note.hidden;
      note.hidden = shouldHide;
      button.textContent = shouldHide
        ? "Mở rộng hướng dẫn"
        : "Thu gọn hướng dẫn";
      button.setAttribute("aria-expanded", String(!shouldHide));
    });

    host.append(button);
  </script>
</body>
</html>
```

Ở đoạn mã này, script chạy sau phần nội dung HTML, tạo nút và handler rồi mới thêm nút vào DOM. Khi JavaScript không chạy, người dùng vẫn nhìn thấy phần lý thuyết và sử dụng được các liên kết cũng như form. Trạng thái `aria-expanded` phản ánh việc đoạn nội dung đang mở hay đóng, còn `aria-controls` chỉ đến vùng mà nút điều khiển. **ARIA bổ sung thông tin cho công nghệ hỗ trợ, không tự tạo chức năng thu gọn**.

URL `/tim-kiem` chỉ là ví dụ: để nhận kết quả thực tế, server phải xử lý tham số `q` và trả về nội dung phù hợp. Việc form tồn tại và có thể submit không có nghĩa mọi server đều hỗ trợ đường dẫn đó.

### Một lựa chọn không cần JavaScript: `<details>` và `<summary>`

Nếu chỉ cần người dùng mở/đóng nội dung bổ sung, HTML có điều khiển gốc:

```html
<details>
  <summary>Mẹo tìm kiếm</summary>
  <p>Dùng từ khóa ngắn và cụ thể để nhận kết quả phù hợp.</p>
</details>
```

`<summary>` là nhãn tương tác cho `<details>`; không cần nhét `<button>` bên trong nó để tái tạo cùng hành vi. Đây thường là lựa chọn đơn giản, bền vững khi yêu cầu chỉ là công bố nội dung.

## 8. Thiết kế giống nhau bằng CSS nhưng vẫn đúng ngữ nghĩa

Có thể trình bày một liên kết **giống nút** cho hành động điều hướng:

```html
<a class="cta" href="/dang-ky">Đến trang đăng ký</a>
<button class="cta" type="button">Mở hướng dẫn nhanh</button>
```

```css
.cta {
  display: inline-block;
  padding: 0.65rem 1rem;
  border: 2px solid currentColor;
  border-radius: 0.4rem;
  background: transparent;
  color: inherit;
  font: inherit;
  text-decoration: none;
  cursor: pointer;
}
.cta:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

CSS tạo giao diện nhất quán, nhưng **không thay đổi vai trò**: anchor vẫn là liên kết tới trang đăng ký, còn button vẫn là nút hành động. Trong sản phẩm thật, nút “Mở hướng dẫn nhanh” phải có handler hoặc được thay bằng `<details>`/`<summary>` nếu chỉ cần xem thông tin; không để thành phần trông có thể nhấn nhưng không làm gì.

Không dùng `role="button"` trên liên kết chỉ để CSS hóa. Khi ép vai trò của một liên kết thành nút, lập trình viên có thể phải tự bổ sung cách kích hoạt bằng phím `Space` và các hành vi khác; cách đơn giản và đáng tin cậy là **dùng đúng phần tử gốc ngay từ đầu**.

## 9. Xem xét các tình huống thường gây tranh luận

### 9.1. Phân trang và “Tải thêm”

- **Trang 2** là URL thật, ví dụ `/tin-tuc?page=2`: dùng `<a href="/tin-tuc?page=2">Trang 2</a>`.
- **Tải thêm** chèn nội dung ngay vào danh sách hiện tại không làm người dùng đi tới URL mới: thường dùng `<button type="button">` với script tải và cập nhật DOM. Nếu mạng có thể lỗi, cần hiển thị trạng thái lỗi và cách thử lại.
- Nếu ứng dụng có cả việc tải thêm phía client lẫn URL của từng trang, vẫn nên thiết kế **đường dẫn truy cập được** cho người dùng không có JavaScript khi phù hợp.

### 9.2. Tab, lọc và sắp xếp

- Tab chuyển **giao diện trong một widget** mà không điều hướng đến tài nguyên mới thường là nút có `role="tab"` bên trong một `tablist`, với quản lý focus và trạng thái `aria-selected` theo mẫu tab truy cập được. Đây là ví dụ về **hành động thay đổi giao diện**.
- Tab là **liên kết tới các trang/URL riêng**, ví dụ “Tổng quan”, “Đánh giá”, “Thông số” mỗi mục có URL: giữ `<a href>`.
- Nút “Sắp xếp theo ngày” thao tác trực tiếp với danh sách hiện tại: thường dùng button. Nếu việc chọn bộ lọc gửi một form GET để tạo URL kết quả, nút `type="submit"` vẫn phù hợp.

### 9.3. Đăng xuất, xóa và những thao tác có tác động

- Nút **Đăng xuất** có thể gửi POST để hủy phiên. Không biến một URL GET có tác dụng thay đổi trạng thái thành liên kết chỉ vì nó dễ viết.
- Nút **Xóa** dữ liệu cần xử lý lỗi và bảo vệ người dùng khỏi thao tác ngoài ý muốn. Nếu thao tác thực hiện qua form, dùng submit; nếu qua JavaScript, dùng nút thường với xử lý tương ứng.
- Một liên kết **Xem lịch sử thay đổi** chỉ dẫn đến trang lịch sử; nó không tự sửa dữ liệu.

Nhìn vào **kết quả** thay vì kiểu CSS hoặc tên nút để đưa ra quyết định.

## 10. Những lỗi thường gặp

| Mẫu chưa phù hợp | Hậu quả có thể gặp | Cách sửa |
|---|---|---|
| `<button onclick="location.href='...'">` để mở trang thông thường | Mất khả năng điều hướng tích hợp như mở tab mới, sao chép địa chỉ; phụ thuộc JS. | Dùng `<a href="`đích`">`. |
| `<a href="#" onclick="...">` để mở menu | URL/scroll thay đổi, ngữ nghĩa là link nhưng hành động là nút. | Dùng `<button type="button">`. |
| `<a>` không có `href` để tạo liên kết | Không có URL điều hướng tích hợp; thường không focus bằng bàn phím. | Cung cấp `href` thật hoặc dùng văn bản thường. |
| `<div onclick>` cho hành động | Thiếu tương tác bàn phím và ngữ nghĩa nút mặc định. | Dùng `<button>`. |
| Quên `type="button"` trong form | Có thể gửi form ngoài ý muốn. | Ghi rõ `type` cho mọi nút. |
| Đặt nút trong liên kết hoặc ngược lại | Tạo thành phần tương tác lồng nhau, khó dự đoán focus/click. | Tách thành hai thành phần độc lập. |
| Dùng `aria-disabled="true"` trên anchor còn `href` rồi coi như bị khóa | Liên kết vẫn có thể hoạt động. | Ẩn/bỏ liên kết khi chưa sẵn sàng hoặc xử lý vô hiệu hóa đúng mức; đừng chỉ dựa vào ARIA. |
| Ẩn focus outline hoặc chỉ dùng màu để phân biệt tương tác | Người dùng bàn phím hoặc khó phân biệt màu không thấy điểm điều khiển. | Giữ focus rõ, nhãn mô tả và kiểu thể hiện nhất quán. |
| Nút cần JavaScript nhưng hiện như đã hoạt động trước khi script tải | Người dùng nhấn mà không có phản hồi trên kết nối chậm. | Ưu tiên HTML gốc hoặc chỉ hiển thị nút sau khi tính năng đã sẵn sàng. |
| Dùng link GET để xóa hoặc sửa dữ liệu server | Điều hướng GET có thể bị kích hoạt ngoài mong muốn; sai ý nghĩa phương thức. | Dùng form POST hoặc cơ chế hành động phù hợp và bảo vệ ở server. |

## 11. Bài tập thực hành

### Bài 1 — Chọn thành phần đúng

Giả sử đang xây trang học HTML. Với mỗi yêu cầu, hãy chọn **liên kết**, **nút thường** hoặc **nút submit trong form**, rồi giải thích:

1. “Xem bài về phần tử `<article>`” dẫn đến `/bai-hoc/article`.
2. “Hiện đáp án” mở/đóng một khối lời giải ngay trên trang.
3. “Lọc bài viết” gửi `GET /bai-viet?chu-de=html` từ một biểu mẫu.
4. “Xóa ghi chú đã lưu” gửi yêu cầu thay đổi dữ liệu tới server.
5. “Đi tới phần câu hỏi thường gặp” nhảy đến phần có `id="faq"` trong cùng trang.
6. “Tải PDF bài học” lấy tệp `/files/html.pdf` đã tồn tại.

### Bài 2 — Sửa đoạn HTML

Đoạn mã sau có nhiều điểm chưa phù hợp:

```html
<div onclick="location.href='/khoa-hoc/html'">Khóa học HTML</div>
<a href="#" onclick="moHuongDan()">Mở hướng dẫn</a>
<form action="/tim-kiem" method="get">
  <input name="q" type="search">
  <button id="xoa-noi-dung">Xóa ô nhập</button>
  <button>Tìm kiếm</button>
</form>
```

Yêu cầu:

- Biến “Khóa học HTML” thành liên kết thực sự.
- Chọn phần tử phù hợp cho “Mở hướng dẫn”.
- Sửa `type` của hai nút trong form để không gửi form ngoài ý muốn. Giả sử nút “Xóa ô nhập” sẽ được nối JavaScript để làm trống ô tìm kiếm hiện tại.
- Bổ sung nhãn văn bản có thể truy cập cho ô tìm kiếm.

### Bài 3 — Kiểm thử bàn phím và mạng chậm

Tạo một trang có menu gồm ba liên kết tới các `id` khác nhau, một biểu mẫu GET với nút Tìm kiếm và một vùng nội dung bổ sung dùng `<details>`/`<summary>`. Kiểm tra:

1. Nhấn `Tab` để đi qua các điều khiển; dùng `Enter` để kích hoạt liên kết, `Enter` hoặc `Space` với nút.
2. Tắt JavaScript: điều hướng fragment, form GET và `<details>` có còn hoạt động không?
3. Thử URL fragment không tồn tại và URL form chưa được server triển khai: hiện tượng xảy ra khác nhau như thế nào?
4. Dùng Developer Tools kiểm tra `href` đã phân giải và vị trí focus.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) Liên kết có `href="/bai-hoc/article"`; (2) nút thường, hoặc `<details>` nếu chỉ cần bật/tắt nội dung; (3) nút submit trong form GET; (4) nút thực hiện hành động, thường là submit của form POST hoặc nút JS với cơ chế bảo vệ phù hợp; (5) liên kết `href="#faq"`; (6) liên kết tới PDF, có thể có `download` khi cần và được trình duyệt cho phép.

**Bài 2:** Một cách viết:

```html
<a href="/khoa-hoc/html">Khóa học HTML</a>
<button type="button" id="mo-huong-dan">Mở hướng dẫn</button>

<form action="/tim-kiem" method="get">
  <label for="tim">Tìm khóa học</label>
  <input id="tim" name="q" type="search">
  <button type="button" id="xoa-noi-dung">Xóa ô nhập</button>
  <button type="submit">Tìm kiếm</button>
</form>
```

Nút `mo-huong-dan` và `xoa-noi-dung` cần handler để hoạt động; nếu JavaScript bị tắt, có thể thay chức năng hiển thị hướng dẫn bằng `<details>` hoặc không hiện nút khi chưa sẵn sàng. Ở một trang thật, `/tim-kiem` phải được server xử lý.

**Bài 3:** Fragment hợp lệ dẫn đến phần tử đích cùng trang; fragment không tồn tại thường không cuộn đến vị trí mong đợi. Form gửi yêu cầu GET thật và sẽ phụ thuộc server có trang kết quả hay không. `<details>` có khả năng mở/đóng gốc mà không cần JavaScript.

</details>

## 12. Ghi nhớ và tài liệu tham khảo

- **Điều hướng đến URL/vị trí ⇒ `<a href>`. Thực hiện hành động ⇒ `<button>`.** Gửi form là trường hợp dùng nút submit, kể cả khi sau đó chuyển sang một URL kết quả.
- `href` tạo khả năng điều hướng tích hợp: mở tab mới, sao chép URL, bookmark và hoạt động khi chưa tải JavaScript.
- `type="button"` tránh submit không mong muốn; `type="submit"` gửi biểu mẫu; `type="reset"` phục hồi giá trị ban đầu của điều khiển form.
- Không dùng `href="#"` cho hành động, không giả nút bằng `div`/`span`, không lồng các điều khiển tương tác vào nhau.
- Chọn ngữ nghĩa đúng trước khi thiết kế CSS; kiểm tra bằng bàn phím, công nghệ hỗ trợ và khi CSS/JavaScript không sẵn sàng.

Tham khảo:

- [HTML Standard — The a element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)
- [HTML Standard — The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)
- [MDN — `<a>`: The Anchor element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — `<button>`: The Button element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)
