# Kiểm tra điều hướng khi CSS hoặc JavaScript chưa tải

> **Chương:** Điều hướng tài liệu  
> **Trọng tâm:** Thiết kế và kiểm thử điều hướng dựa trên HTML có ngữ nghĩa, để người dùng vẫn mở trang, đi tới các mục nội dung và sử dụng các đường dẫn quan trọng khi CSS hoặc JavaScript tải chậm, không tải được hay gặp lỗi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một liên kết `<a href="...">` hoạt động theo hành vi mặc định của trình duyệt mà không cần JavaScript.
2. Xác định những thành phần điều hướng cần có trong HTML ban đầu: `<nav>`, tên liên kết, danh sách menu, liên kết bỏ qua điều hướng (*skip link*), đích `id` và điều hướng trong cùng tài liệu.
3. Phân biệt **CSS chưa tải**, **JavaScript chưa tải**, **tài nguyên tải lỗi** và **chính tài liệu HTML chưa tới được người dùng**.
4. Tổ chức menu và các mục mở rộng theo hướng tăng cường dần (*progressive enhancement*), bảo đảm chức năng nền tảng không phụ thuộc vào script.
5. Kiểm thử đường dẫn, thao tác bàn phím, thứ tự focus, liên kết fragment và nội dung trang khi tắt CSS hoặc JavaScript.
6. Phân tích kết quả kiểm thử mạng chậm, nhận biết lỗi do CSS che nội dung hay JavaScript thay thế hành vi điều hướng.
7. Viết tiêu chí chấp nhận rõ ràng cho chức năng điều hướng có khả năng tiếp cận và chịu lỗi tài nguyên.

## 1. Vì sao phải kiểm tra điều hướng khi thiếu tài nguyên?

Một trang web thường tải **HTML** trước hoặc song song với nhiều tài nguyên khác: CSS, JavaScript, hình ảnh, phông chữ và dữ liệu API. Những tài nguyên đó có thể hoàn tất ở những thời điểm khác nhau hoặc thất bại độc lập. Người dùng có thể đang ở mạng di động yếu, dùng thiết bị chậm, bật công cụ chặn script hoặc gặp lỗi máy chủ cung cấp CSS.

Ví dụ, một học viên truy cập trang hướng dẫn HTML. Học viên cần:

- Đi từ trang chủ đến trang danh sách bài học.
- Chọn bài “Điều hướng tài liệu”.
- Sử dụng liên kết “Bỏ qua điều hướng” để nhảy tới nội dung chính.
- Chuyển nhanh tới mục “Thực hành” trong chính bài học.
- Quay về danh sách bài học khi xong.

Các thao tác này về bản chất là **điều hướng giữa tài liệu hoặc các vị trí trong tài liệu**. Chúng có thể được mô tả ngay bằng HTML. Nếu toàn bộ menu chỉ xuất hiện sau khi JavaScript dựng giao diện hoặc chỉ nhận sự kiện `click`, quá trình tải chậm có thể làm người dùng **không tìm thấy đường đi**, dù nội dung trang đã có mặt.

Tư duy **tăng cường dần (progressive enhancement)** là: bắt đầu bằng cấu trúc và chức năng HTML có thể sử dụng, dùng CSS cải thiện trình bày và JavaScript bổ sung tương tác khi cần. Bài học tập trung vào việc **kiểm tra** xem mục tiêu này có thực sự được đáp ứng hay không.

### 1.1. Bốn tình huống khác nhau cần phân biệt

| Tình huống | Người dùng có thể nhận được gì? | Nội dung cần kiểm tra |
| --- | --- | --- |
| **HTML đã tải, CSS chưa tải** | Nội dung và liên kết ở dạng trình bày mặc định của trình duyệt | Tên liên kết, thứ tự đọc, skip link, khả năng nhấp và Tab |
| **HTML đã tải, JavaScript chưa chạy** | Các phần tử HTML gốc và hành vi mặc định | Menu, liên kết, fragment, biểu mẫu có hoạt động nền tảng không |
| **CSS hoặc JavaScript tải thất bại** | Trạng thái thiếu tài nguyên có thể kéo dài | Có mất hoàn toàn điều hướng hoặc bị kẹt ở trạng thái tải không |
| **HTML chưa tải được** | Người dùng chưa có nội dung trang | Cần cơ chế phục vụ tài liệu, trạng thái lỗi mạng hoặc cache; semantic HTML không tự cứu được trường hợp này |

**Giới hạn cần hiểu:** câu “trang vẫn dùng được khi JavaScript lỗi” chỉ đúng khi nội dung và chức năng cần thiết **đã có trong HTML** hoặc có phương án dự phòng phù hợp từ máy chủ. Một ứng dụng chỉ trả về `<div id="app"></div>` rồi tải toàn bộ menu và nội dung bằng JavaScript sẽ không có cùng mức dự phòng.

## 2. Nền tảng: đường dẫn thực trong HTML

Một siêu liên kết có khả năng điều hướng cần có phần tử `<a>` và thuộc tính `href` phù hợp:

~~~html
<a href="/">Trang chủ</a>
<a href="/khoa-hoc">Danh sách khóa học</a>
<a href="/bai-hoc/dieu-huong">Bài học điều hướng</a>
~~~

Trình duyệt hiểu đích của các liên kết ngay trong quá trình phân tích HTML thành DOM. Trong điều kiện bình thường, liên kết có `href` nhận focus bằng **Tab**, kích hoạt bằng **Enter** và có thể mở qua menu ngữ cảnh của trình duyệt.

Đặt CSS cho liên kết hoặc gắn JavaScript để theo dõi lượt nhấp có thể bổ sung trải nghiệm, nhưng **không phải điều kiện** để trình duyệt biết đích điều hướng.

### 2.1. Tên liên kết phải mô tả đích đến

~~~html
<!-- Tốt: tên mô tả rõ đích. -->
<a href="/tai-lieu/html">Đọc tài liệu HTML cơ bản</a>

<!-- Khó hiểu khi người dùng chỉ duyệt danh sách liên kết. -->
<a href="/tai-lieu/html">Xem thêm</a>
~~~

Người dùng trình đọc màn hình có thể điều hướng theo danh sách liên kết. “Đọc tài liệu HTML cơ bản” giúp hiểu hành động ngay cả khi không nghe các câu xung quanh. Với liên kết ngắn như “Xem thêm”, phải cân nhắc ngữ cảnh và cung cấp tên rõ ràng hơn nếu có thể.

### 2.2. Đường dẫn phải trỏ tới tài nguyên thực sự tồn tại

~~~html
<a href="/khoa-hoc">Khóa học</a>
<a href="bai-tiep-theo.html">Bài tiếp theo</a>
<a href="https://example.org/huong-dan">Hướng dẫn tham khảo</a>
~~~

- `/khoa-hoc` là đường dẫn từ gốc website.
- `bai-tiep-theo.html` là đường dẫn tương đối, được phân giải từ URL cơ sở của tài liệu.
- `https://example.org/huong-dan` là URL tuyệt đối.

Những địa chỉ trên chỉ là **ví dụ**: trong website thật, máy chủ phải cung cấp trang hoặc tài nguyên tương ứng. Tạo một liên kết có cú pháp hợp lệ **không** bảo đảm đích tồn tại. Khi kiểm tra điều hướng, hãy xác minh cả **hành vi mở liên kết** lẫn **trang đích**.

Nếu ứng dụng dùng định tuyến phía trình duyệt (*client-side routing*), máy chủ cũng cần giải quyết đường dẫn khi người dùng mở trực tiếp URL hoặc tải lại trang. Một đường dẫn chỉ chạy được sau khi nhấp trong phiên JavaScript hiện tại nhưng trả lỗi khi mở ở tab mới **chưa đạt yêu cầu điều hướng bền vững**.

## 3. Cấu trúc điều hướng bằng `<nav>`

`<nav>` dùng để đánh dấu một **vùng điều hướng** quan trọng trong tài liệu. Một nhóm liên kết thường có thể được tổ chức bằng danh sách `<ul>` và `<li>` để thể hiện các lựa chọn cùng cấp.

~~~html
<header>
  <p>Nền tảng học HTML</p>

  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
      <li><a href="/ho-tro">Hỗ trợ</a></li>
    </ul>
  </nav>
</header>
~~~

Khi CSS chưa tải:

1. Danh sách vẫn chứa ba mục có nội dung dễ đọc.
2. Liên kết vẫn có đích `href`.
3. Người dùng bàn phím vẫn có thể dùng Tab và Enter.
4. Công nghệ hỗ trợ có thể nhận ra landmark `navigation` từ `<nav>`.

Điểm quan trọng là **mã HTML đã mô tả điều hướng**. CSS có thể hiển thị các mục thành hàng ngang, menu dạng cột hoặc theo bố cục đáp ứng; các lựa chọn điều hướng vẫn tồn tại nếu kiểu dáng bị lỗi.

### 3.1. Nhiều vùng điều hướng thì đặt tên khác nhau

Một trang bài học có thể có menu website và mục lục nội bộ:

~~~html
<nav aria-label="Điều hướng website">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Danh sách khóa học</a>
</nav>

<main>
  <h1>Điều hướng tài liệu HTML</h1>

  <nav aria-label="Mục lục bài học">
    <ul>
      <li><a href="#khai-niem">Khái niệm</a></li>
      <li><a href="#vi-du">Ví dụ</a></li>
      <li><a href="#thuc-hanh">Thực hành</a></li>
    </ul>
  </nav>

  <section id="khai-niem">
    <h2>Khái niệm</h2>
    <p>Nội dung giải thích.</p>
  </section>
  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>Mã minh họa.</p>
  </section>
  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>Bài tập tự kiểm tra.</p>
  </section>
</main>
~~~

Tên truy cập ở `aria-label` giúp phân biệt hai landmark điều hướng. Không cần bọc **mọi** liên kết lẻ trong `<nav>`; `<nav>` thích hợp cho các nhóm liên kết điều hướng đáng kể.

### 3.2. Đánh dấu trang hiện tại mà không khóa liên kết

~~~html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc" aria-current="page">Khóa học</a>
  <a href="/ho-tro">Hỗ trợ</a>
</nav>
~~~

`aria-current="page"` diễn đạt rằng đích của liên kết là **trang hiện tại**. Điều này giúp công nghệ hỗ trợ nhận biết vị trí đang xem; không cần thay thế liên kết thật bằng một thẻ `<span>` chỉ để thể hiện trạng thái đã chọn.

Nếu CSS chưa tải, tên liên kết và thông tin `aria-current` vẫn có trong HTML. CSS có thể thêm kiểu nhận diện mục hiện tại khi được tải thành công.

## 4. Skip link: bỏ qua menu lặp lại để đến nội dung chính

Những website có menu dài nên có một **liên kết bỏ qua điều hướng** (*skip link*) ở gần đầu tài liệu. Người dùng chỉ sử dụng bàn phím có thể chuyển thẳng đến nội dung chính thay vì Tab qua hàng chục liên kết lặp lại.

~~~html
<body>
  <a href="#noi-dung-chinh">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/khoa-hoc">Khóa học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="noi-dung-chinh" tabindex="-1">
    <h1>Bài học HTML</h1>
    <p>Nội dung chính bắt đầu ở đây.</p>
  </main>
</body>
~~~

Khi nhấn Tab từ đầu trang, người dùng có thể gặp liên kết “Bỏ qua điều hướng”, kích hoạt bằng Enter và tới vùng có `id="noi-dung-chinh"`. `tabindex="-1"` cho phép vùng đích nhận focus khi chuyển focus bằng cơ chế phù hợp mà **không thêm nó vào thứ tự Tab thông thường**. Chi tiết focus sau khi kích hoạt fragment có thể khác nhau giữa trình duyệt, vì vậy cần kiểm tra với thiết bị mục tiêu.

### 4.1. CSS chỉ cải thiện cách hiển thị của skip link

Có thể đặt skip link ở ngoài vùng nhìn thấy khi chưa focus, rồi đưa nó vào màn hình khi có focus:

~~~css
.skip-link {
  position: absolute;
  left: -9999px;
  top: 0;
}

.skip-link:focus {
  left: 1rem;
  top: 1rem;
  z-index: 1000;
  padding: 0.75rem 1rem;
  background: white;
  color: black;
  outline: 3px solid currentColor;
}
~~~

~~~html
<a class="skip-link" href="#noi-dung-chinh">Bỏ qua điều hướng</a>
~~~

Nếu CSS **không tải**, liên kết hiển thị theo kiểu mặc định và vẫn có thể kích hoạt. **Không** dùng `display: none`, `visibility: hidden` hoặc thuộc tính `hidden` để giấu skip link, vì chúng làm liên kết không còn nhận focus theo cách thông thường.

### 4.2. Kiểm tra đích của liên kết trong cùng tài liệu

Các liên kết có fragment:

~~~html
<a href="#thuc-hanh">Chuyển đến phần thực hành</a>

<section id="thuc-hanh">
  <h2>Thực hành</h2>
  <p>Kiểm tra menu khi CSS hoặc JavaScript chưa tải.</p>
</section>
~~~

không cần JavaScript để yêu cầu trình duyệt di chuyển đến phần tử đích. Tuy nhiên, `id` phải khớp với fragment, không được lặp trong cùng tài liệu và phần tử đích không nên bị ẩn theo cách khiến người dùng không đọc được nội dung.

Một liên kết `href="#"` đơn thuần không phải phương án thay thế tốt cho đích thật. Nó thường đưa người dùng về đầu tài liệu hoặc dẫn đến hành vi thiếu rõ ràng, không cung cấp một mục nội dung cụ thể.

## 5. Tránh menu chỉ hoạt động sau khi JavaScript chạy

### 5.1. Mẫu phụ thuộc JavaScript: lỗi thường gặp

~~~html
<!-- Rủi ro: không có liên kết thực khi JS chưa chạy. -->
<div class="menu">
  <span onclick="diChuyen('/khoa-hoc')">Khóa học</span>
  <span onclick="diChuyen('/ho-tro')">Hỗ trợ</span>
</div>
~~~

Vấn đề:

- Các `<span>` không mang ngữ nghĩa liên kết và không có `href`.
- Nếu hàm `diChuyen()` chưa được tải hoặc gặp lỗi, người dùng không đến được trang đích.
- `<span>` không có hành vi liên kết mặc định bằng bàn phím như `<a href>`.
- Người dùng khó mở đích ở tab mới, sao chép địa chỉ hoặc dùng menu ngữ cảnh như liên kết thông thường.

Sửa bằng HTML:

~~~html
<nav aria-label="Điều hướng chính">
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/ho-tro">Hỗ trợ</a>
</nav>
~~~

Nếu sau này cần JavaScript để điều hướng nhanh trong ứng dụng một trang, có thể tăng cường các liên kết **đã có `href`**. Chỉ chặn hành vi mặc định khi ứng dụng thật sự sẵn sàng xử lý, và phải có đường lỗi/đường quay lại điều hướng bình thường. Máy chủ vẫn cần cung cấp nội dung hoặc đường xử lý đúng khi liên kết được mở trực tiếp.

### 5.2. Mẫu menu thu gọn không cần JavaScript: `<details>` và `<summary>`

Nếu muốn một nhóm điều hướng có thể mở/đóng mà không phải tự viết logic, có thể cân nhắc phần tử HTML `<details>`:

~~~html
<details>
  <summary>Danh mục bài học</summary>
  <nav aria-label="Danh mục bài học">
    <ul>
      <li><a href="/bai-hoc/html">HTML cơ bản</a></li>
      <li><a href="/bai-hoc/css">CSS cơ bản</a></li>
      <li><a href="/bai-hoc/js">JavaScript cơ bản</a></li>
    </ul>
  </nav>
</details>
~~~

Trình duyệt hỗ trợ thao tác mở/đóng cho `<summary>` bằng chuột và bàn phím. Các liên kết bên trong vẫn là đường dẫn thực. Mẫu này phù hợp với nhiều nhóm nội dung mở rộng đơn giản, nhưng **không phải** giải pháp mặc định cho mọi thanh điều hướng phức tạp. Hãy kiểm tra trải nghiệm trên màn hình nhỏ, bàn phím và trình đọc màn hình.

Nếu phần điều hướng đặc biệt quan trọng, cân nhắc để nó **mở sẵn**:

~~~html
<details open>
  <summary>Danh mục bài học</summary>
  <nav aria-label="Danh mục bài học">
    <a href="/bai-hoc/html">HTML cơ bản</a>
    <a href="/bai-hoc/css">CSS cơ bản</a>
  </nav>
</details>
~~~

`open` là thuộc tính boolean: có mặt thì nội dung được mở; `open="false"` **không** có nghĩa đóng. Nếu muốn đóng, bỏ thuộc tính `open`.

### 5.3. Tăng cường dần menu bằng JavaScript khi cần

Với một menu cần nút thu gọn tùy chỉnh, có thể giữ điều hướng **hiện sẵn trong HTML**, rồi chỉ làm xuất hiện nút điều khiển sau khi JavaScript gắn xử lý thành công:

~~~html
<button
  id="nut-menu"
  type="button"
  aria-controls="menu-bai-hoc"
  aria-expanded="true"
  hidden>
  Ẩn điều hướng
</button>

<nav id="menu-bai-hoc" aria-label="Danh mục bài học">
  <ul>
    <li><a href="/bai-hoc/html">HTML cơ bản</a></li>
    <li><a href="/bai-hoc/css">CSS cơ bản</a></li>
  </ul>
</nav>

<script>
  const nutMenu = document.getElementById("nut-menu");
  const menuBaiHoc = document.getElementById("menu-bai-hoc");

  if (nutMenu && menuBaiHoc) {
    nutMenu.addEventListener("click", () => {
      const seMo = menuBaiHoc.hidden;
      menuBaiHoc.hidden = !seMo;
      nutMenu.setAttribute("aria-expanded", String(seMo));
      nutMenu.textContent = seMo ? "Ẩn điều hướng" : "Hiện điều hướng";
    });

    // Chỉ hiện nút khi bộ xử lý đã được gắn.
    nutMenu.hidden = false;
  }
</script>
~~~

**Diễn biến mong đợi:**

1. Trước khi script chạy, nút điều khiển bị ẩn; menu đã hiện với các liên kết thật.
2. Nếu script tải lỗi, menu vẫn đọc và nhấp được, không xuất hiện nút giả không hoạt động.
3. Sau khi đăng ký sự kiện thành công, nút xuất hiện; người dùng có thể đóng hoặc mở menu.
4. `aria-expanded` được đồng bộ với trạng thái mở rộng để công nghệ hỗ trợ nhận biết thay đổi.
5. Khi đóng menu, các liên kết trong vùng ẩn không còn tham gia điều hướng Tab thông thường; người dùng vẫn có nút bên ngoài để mở lại.

Ví dụ được đặt script **sau** các phần tử mục tiêu trong HTML nên có thể truy cập DOM của chúng. Nếu đưa script ngoài lên `<head>`, cần dùng cơ chế tải thích hợp như `defer` hoặc chờ DOM sẵn sàng. Đừng ẩn menu bằng CSS từ đầu rồi đợi JavaScript làm hiện: lỗi script có thể khiến toàn bộ điều hướng biến mất.

## 6. CSS có thể làm điều hướng khó sử dụng như thế nào?

CSS thường được dùng để tạo menu ngang, menu di động, thanh cố định và trạng thái focus. Tuy nhiên, kiểu dáng cũng có thể **vô tình giấu hoặc đảo thứ tự điều hướng**.

| Cách tạo kiểu | Rủi ro cần kiểm tra |
| --- | --- |
| `display: none` hoặc `visibility: hidden` | Liên kết không hiển thị và thường không nhận focus; nếu chỉ JavaScript mới bỏ kiểu ẩn, menu có thể biến mất lâu dài khi script lỗi. |
| `opacity: 0` | Mục có thể vô hình nhưng vẫn nhận focus hoặc tương tác, gây cảm giác bàn phím đang “đi vào khoảng trống”. |
| `pointer-events: none` | Có thể chặn tương tác bằng con trỏ, nhưng **không** thay thế cơ chế khóa bàn phím hoặc xác định trạng thái ngữ nghĩa. |
| `order` của Flexbox hoặc Grid | Thứ tự hình ảnh có thể khác thứ tự DOM; Tab và công nghệ hỗ trợ vẫn có thể đi theo DOM. |
| `position: fixed`/`sticky` | Thanh menu có thể che phần tiêu đề khi đi theo liên kết fragment. |
| `outline: none` không có thay thế | Người dùng bàn phím khó biết đang focus vào đâu. |
| CSS tải chậm | Menu có thể tạm ở dạng danh sách dọc; cần bảo đảm vẫn đọc, nhấp và Tab được. |

### 6.1. Thứ tự DOM phải phản ánh thứ tự đọc hợp lý

Không nên sử dụng CSS để tạo thứ tự hiển thị đảo hoàn toàn so với thứ tự mã nguồn khi điều hướng cần đi theo trình tự. Ví dụ, menu hiển thị theo chiều “Hỗ trợ → Khóa học → Trang chủ” bằng `flex-direction: row-reverse` nhưng thứ tự DOM vẫn “Trang chủ → Khóa học → Hỗ trợ” có thể khiến người dùng bàn phím khó dự đoán vị trí focus.

Hãy sắp xếp phần tử theo thứ tự logic **trong HTML trước**, sau đó dùng CSS để tổ chức vị trí và khoảng cách.

### 6.2. Menu cố định và đích fragment bị che

Với thanh header cố định, khi kích hoạt `href="#thuc-hanh"`, tiêu đề đích có thể nằm phía sau header. Có thể thêm khoảng bù CSS khi cần:

~~~css
html {
  scroll-padding-top: 5rem;
}

[id] {
  scroll-margin-top: 1rem;
}
~~~

CSS chỉ cải thiện vị trí cuộn; **đích fragment và các `id` vẫn phải tồn tại trong HTML** để liên kết hoạt động nếu CSS không tải. Không thay liên kết thật bằng một sự kiện cuộn JavaScript chỉ để bù khoảng cách.

## 7. Kiểm tra điều hướng khi CSS chưa tải

Mục tiêu là đánh giá **cấu trúc HTML và khả năng thao tác**, thay vì chỉ kiểm tra giao diện có còn giống bản thiết kế không.

### 7.1. Chuẩn bị môi trường

Bạn có thể dùng công cụ nhà phát triển (*DevTools*) để mô phỏng việc tài nguyên CSS không được tải. Cách thao tác cụ thể khác nhau theo trình duyệt và phiên bản; hãy tìm chức năng chặn request tới tệp `.css`, tắt stylesheet hoặc vô hiệu hóa CSS rồi tải lại trang.

Để kết quả đáng tin cậy:

1. Mở trang từ một URL thực sự được website phục vụ.
2. Ghi lại đường dẫn đang kiểm tra và các thao tác phải thực hiện.
3. Chặn tài nguyên CSS hoặc vô hiệu hóa stylesheet trong môi trường thử nghiệm.
4. **Tải lại trang**, để chắc chắn đang quan sát trạng thái ban đầu khi thiếu CSS.
5. Dùng cả bàn phím lẫn chuột để kiểm tra.

Lưu ý: “tắt stylesheet sau khi trang đã tải” khác với “CSS chưa bao giờ tải”. Trường hợp thứ hai có thể làm lộ trạng thái hiển thị ban đầu khác, nên cần **thử ít nhất một lần từ lúc tải lại trang**.

### 7.2. Những điều phải kiểm tra

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Menu chính | Tên mục và `href` hiện diện; không bị thay bằng hình ảnh thiếu văn bản hoặc vùng rỗng. |
| Skip link | Có thể nhìn thấy theo cách mặc định hoặc được làm hiện khi focus; liên kết đến đúng `<main>`. |
| Mục lục nội bộ | Các liên kết fragment dẫn tới đúng `id`. |
| Thứ tự đọc | Logo/điều hướng/nội dung chính đi theo trình tự hiểu được. |
| Bàn phím | Có thể Tab đến các liên kết, Enter để kích hoạt, không mắc kẹt ở thành phần vô hình. |
| Tên liên kết | Mỗi liên kết có tên mô tả đủ rõ để người dùng biết đích. |
| Trang đích | Các đường dẫn quan trọng mở được trang hoặc tài nguyên hợp lệ. |
| Trạng thái hiện tại | Các thông tin ngữ nghĩa như `aria-current="page"` không phụ thuộc hoàn toàn vào CSS. |

**Điều không nên coi là lỗi:** khi CSS không tải, dấu đầu dòng của menu xuất hiện, chữ về phông mặc định hoặc các mục xếp dọc. Đây là cách trình bày mặc định; trọng tâm kiểm thử là **khả năng sử dụng và ý nghĩa của nội dung**.

## 8. Kiểm tra điều hướng khi JavaScript chưa tải hoặc không chạy

### 8.1. Thử trạng thái không có JavaScript

Trong trình duyệt đang thử nghiệm, vô hiệu hóa JavaScript hoặc chặn request tới các tệp script, rồi tải lại trang. Nếu ứng dụng có nội dung được dựng từ script trước đó, bắt buộc tải lại hoặc mở phiên thử mới để kiểm tra **HTML ban đầu**.

Thực hiện các thao tác:

1. Mở trang từ URL trực tiếp.
2. Tìm menu điều hướng và chọn một trang đích.
3. Sử dụng liên kết skip tới nội dung chính.
4. Sử dụng mục lục `href="#..."` để di chuyển trong trang.
5. Thử nút mở/đóng hoặc vùng `<details>` nếu trang có chức năng đó.
6. Quay lại bằng nút Back của trình duyệt và kiểm tra lịch sử điều hướng.
7. Mở liên kết quan trọng trong tab mới, rồi tải lại trang đích.

Nếu menu chỉ xuất hiện sau khi script tải xong, một trong hai việc cần thay đổi: **đưa các liên kết nền tảng vào HTML ban đầu**, hoặc thiết kế đường dự phòng thực sự cho trường hợp không có JavaScript.

### 8.2. `<noscript>` không thay thế điều hướng nền tảng

`<noscript>` có thể hiển thị thông tin trong các trường hợp trình duyệt không hỗ trợ hoặc không thực thi script theo cơ chế tương ứng:

~~~html
<noscript>
  <p>
    Một số chức năng nâng cao cần JavaScript.
    Bạn vẫn có thể <a href="/khoa-hoc">xem danh sách khóa học</a>.
  </p>
</noscript>
~~~

Nhưng **không nên chỉ dựa vào `<noscript>`**. Nếu JavaScript được bật nhưng tệp script lỗi giữa chừng hoặc API không trả dữ liệu, nội dung `<noscript>` thường **không tự xuất hiện**. Các liên kết cốt lõi nên tồn tại trong HTML thông thường:

~~~html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>
~~~

### 8.3. Đừng chặn mặc định liên kết khi chưa xử lý được

Trong một ứng dụng một trang, mã JavaScript có thể đăng ký sự kiện click và gọi `event.preventDefault()` để không tải lại tài liệu. Nếu ứng dụng **chặn mặc định trước khi có khả năng xử lý hoặc không có đường lỗi**, người dùng có thể nhấp liên kết nhưng trang không đổi.

Nguyên tắc thiết kế:

- Liên kết HTML phải có `href` hợp lệ ngay từ đầu.
- JavaScript chỉ thay thế điều hướng mặc định khi sẵn sàng thực hiện và có cách báo lỗi/phục hồi.
- Liên kết phải hoạt động nếu người dùng mở ở tab mới, copy URL hoặc tải lại trang đích.
- Máy chủ cần phục vụ URL trực tiếp tương ứng, hoặc cung cấp cách xử lý hợp lệ cho nội dung đó.

Không nên biến một thao tác đi đến trang khác thành `<div onclick="...">` chỉ vì toàn bộ ứng dụng đang sử dụng JavaScript.

## 9. Mạng chậm: kiểm tra trạng thái chuyển tiếp

Việc “chạy được khi tắt JavaScript” chưa đủ chứng minh trải nghiệm tốt khi **JavaScript chỉ đang tải chậm**. Có thể có khoảng thời gian trang đã hiển thị HTML nhưng script chưa gắn sự kiện, hoặc CSS chưa hoàn tất khiến menu thay đổi bố cục.

### 9.1. Kịch bản thử nghiệm

Bạn có thể dùng Network throttling trong DevTools để mô phỏng mạng chậm hoặc chặn từng loại tài nguyên:

| Kịch bản | Điều cần quan sát |
| --- | --- |
| HTML đến trước CSS | Menu và nội dung có nhìn thấy và chọn được theo kiểu mặc định không? |
| HTML đến trước JS | Liên kết có phản hồi với Enter/nhấp ngay cả khi script chưa chạy không? |
| CSS tải thất bại | Menu có mất hoàn toàn hoặc bị che bằng một rule phụ thuộc script không? |
| JS tải thất bại | Menu, skip link và fragment còn hoạt động không? |
| JS chạy nhưng API lỗi | Các liên kết nền tảng còn có mặt; có thông báo lỗi/đường quay lại phù hợp không? |
| Đổi kích thước từ rộng sang hẹp | Menu có thể đọc, nhận focus và không tràn gây mất mục hay không? |

Khi mô phỏng mạng, hãy phân biệt **tài nguyên bị chặn** với **tài nguyên tải chậm**. Thử nghiệm tải chậm cần quan sát trang trong lúc đang tải, không chỉ sau khi mọi request hoàn tất.

### 9.2. Cơ chế tải có thể ảnh hưởng đến việc tương tác

Trong HTML, CSS và JavaScript có thể ảnh hưởng đến tiến trình phân tích và kết xuất trang. Một script cổ điển không có cơ chế trì hoãn có thể chặn quá trình phân tích HTML ở một số ngữ cảnh; các stylesheet có thể trì hoãn việc kết xuất. Với script ngoài phù hợp, `defer` cho phép tải mà không chặn việc phân tích tài liệu theo cách script thông thường làm, rồi chạy sau khi HTML đã được phân tích.

~~~html
<head>
  <meta charset="utf-8">
  <title>Bài học điều hướng</title>
  <link rel="stylesheet" href="/assets/site.css">
  <script defer src="/assets/site.js"></script>
</head>
~~~

Hai đường dẫn `/assets/site.css` và `/assets/site.js` là **ví dụ**, không phải tệp đã được tạo trong bài học này. Với trang thật, kiểm tra mã trạng thái và thời điểm tải của chúng. Dùng `defer` là một lựa chọn kỹ thuật hữu ích, nhưng **không** bảo đảm trang có điều hướng dự phòng nếu nội dung được tạo hoàn toàn bằng script đó.

### 9.3. Quan sát “chớp trạng thái” và nút chưa sẵn sàng

Một lỗi phổ biến là hiển thị nút menu khi HTML vừa đến nhưng chưa có sự kiện click; người dùng nhấn và không có phản hồi. Hãy giữ nút điều khiển JS ẩn cho tới khi xử lý được gắn hoàn tất, đồng thời **giữ các đường dẫn quan trọng hiện trong HTML**. Mẫu ở mục 5.3 giải quyết trực tiếp tình huống này.

Tránh chỉ dùng CSS để giấu toàn bộ menu đến khi script gắn lớp `ready`. Nếu JavaScript lỗi, lớp này không bao giờ xuất hiện và menu vẫn bị ẩn.

## 10. Ví dụ hoàn chỉnh: một trang bài học có điều hướng bền vững

Ví dụ dưới đây hoạt động như một tài liệu HTML độc lập về mặt nội dung. Các đường dẫn `/khoa-hoc`, `/ho-tro` và `/tai-lieu/html` minh họa route cần có **máy chủ phục vụ** khi triển khai. Liên kết trong cùng trang và skip link không cần script để hoạt động.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Học cách kiểm tra điều hướng HTML khi thiếu CSS hoặc JavaScript.">
    <title>Kiểm tra điều hướng tài liệu HTML</title>
    <style>
      .skip-link {
        position: absolute;
        left: -9999px;
        top: 0;
      }
      .skip-link:focus {
        left: 1rem;
        top: 1rem;
        z-index: 1000;
        background: white;
        color: black;
        padding: 0.75rem;
        outline: 3px solid currentColor;
      }
    </style>
  </head>
  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng
    </a>

    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng website">
        <ul>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/ho-tro">Hỗ trợ</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Kiểm tra điều hướng tài liệu</h1>
      <p>
        Các liên kết trong bài học này vẫn hiện diện
        khi JavaScript không chạy.
      </p>

      <nav aria-label="Mục lục bài học">
        <ul>
          <li><a href="#khai-niem">Khái niệm</a></li>
          <li><a href="#vi-du">Ví dụ</a></li>
          <li><a href="#thuc-hanh">Thực hành</a></li>
        </ul>
      </nav>

      <section id="khai-niem">
        <h2>Khái niệm</h2>
        <p>
          Dùng phần tử a với href hợp lệ để
          trình duyệt biết đích điều hướng.
        </p>
      </section>

      <section id="vi-du">
        <h2>Ví dụ</h2>
        <p>
          <a href="/tai-lieu/html">Đọc tài liệu HTML</a>
          hoặc xem phần thực hành ngay phía dưới.
        </p>
      </section>

      <section id="thuc-hanh">
        <h2>Thực hành</h2>
        <ol>
          <li>Nhấn Tab để tìm skip link.</li>
          <li>Nhấn Enter và xác nhận đến vùng main.</li>
          <li>Chọn liên kết nội bộ để đến một section.</li>
          <li>Tắt JavaScript rồi thử lại.</li>
        </ol>

        <details>
          <summary>Xem thêm gợi ý kiểm tra</summary>
          <p>
            Kiểm tra các đích id, tên liên kết
            và thứ tự điều hướng bàn phím.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <p>Thông tin chung của nền tảng học tập.</p>
    </footer>
  </body>
</html>
~~~

### Phân tích khả năng chịu lỗi của trang mẫu

1. **HTML có cấu trúc:** `<header>`, `<nav>`, `<main>`, `<section>`, `<footer>` mô tả đúng các vùng.
2. **Liên kết thực:** mọi mục điều hướng có `href`. Các đích nội bộ tồn tại với `id` duy nhất, khớp tên fragment.
3. **Bàn phím:** skip link xuất hiện theo cách phù hợp khi nhận focus; nội dung chính có đích rõ ràng.
4. **Không có JavaScript:** menu, mục lục và `<details>` vẫn có cơ chế cơ bản do trình duyệt cung cấp.
5. **CSS bị lỗi:** kiểu của skip link không còn, nhưng liên kết vẫn hiển thị và hoạt động theo kiểu mặc định; các vùng nội dung vẫn có thứ bậc.
6. **Giới hạn có chủ đích:** các đường dẫn tới trang khác chỉ hoạt động nếu website có route thực tế; HTML không bảo đảm máy chủ đã triển khai những trang đó.

## 11. Quy trình kiểm thử có thể lặp lại

Để tránh kết luận chỉ từ cảm giác “menu vẫn trông bình thường”, hãy ghi lại một **ma trận kiểm thử**. Có thể thực hiện bằng trình duyệt và DevTools; một phần kiểm tra có thể tự động hóa sau này, nhưng thao tác bàn phím và trải nghiệm thực tế vẫn cần quan sát.

| Mã | Điều kiện | Thao tác | Tiêu chí đạt |
| --- | --- | --- | --- |
| NAV-01 | Mọi tài nguyên bình thường | Mở URL trang bài học trực tiếp | Nội dung chính, menu và đường dẫn hiển thị đầy đủ. |
| NAV-02 | Chặn CSS rồi tải lại | Tab qua menu, kích hoạt một liên kết | Link đọc được, nhận focus và mở đích hợp lệ. |
| NAV-03 | Chặn JavaScript rồi tải lại | Chọn một mục menu chính | Điều hướng HTML hoạt động, không cần handler script. |
| NAV-04 | Không có CSS/JS | Nhấn skip link | Di chuyển đến đúng vùng nội dung chính. |
| NAV-05 | Không có JavaScript | Kích hoạt liên kết `#thuc-hanh` | Đến đúng section, fragment hợp lệ. |
| NAV-06 | Không có JavaScript | Mở/đóng `<details>` | Nội dung mở/đóng được bằng cơ chế trình duyệt. |
| NAV-07 | Mạng chậm | Nhấp link trong lúc JS còn tải | Link vẫn có đích và không bị chặn vô cớ. |
| NAV-08 | Script tải lỗi | Thử menu tùy chỉnh đã được tăng cường dần | Menu nền tảng vẫn nhìn thấy và có link hoạt động. |
| NAV-09 | Trang đích mở trực tiếp | Dán URL đích vào thanh địa chỉ, tải lại | Máy chủ trả đúng nội dung hoặc phản hồi hợp lệ. |
| NAV-10 | Màn hình hẹp/phóng to | Dùng Tab qua toàn bộ menu | Không bỏ sót mục, không bị che focus hoặc mất khả năng sử dụng. |

### 11.1. Cách ghi kết quả

Với mỗi ca thử, ghi:

- **Môi trường:** trình duyệt, hệ điều hành, kích thước màn hình và cách mô phỏng lỗi.
- **Thao tác:** bạn đã nhấp vào đâu, nhấn phím gì, thử URL nào.
- **Kết quả thực tế:** link có mở đúng đích không, focus đến đâu, phần nào không thấy hoặc không dùng được.
- **Kết luận:** đạt/chưa đạt và lý do cụ thể.

Ví dụ báo lỗi:

> NAV-03 — Khi chặn JavaScript và tải lại trang, menu không có liên kết “Khóa học”. Mã HTML ban đầu chỉ chứa `<div id="menu"></div>`. Kết luận: chưa đạt. Cần xuất các liên kết vào HTML hoặc bổ sung đường điều hướng dự phòng trước khi script chạy.

Không cần ghi “mọi thứ đều hỏng” khi chỉ một route không tồn tại. Hãy phân biệt **lỗi thiết kế điều hướng** (không có link) với **lỗi trang đích** (HTTP 404, 500) và **lỗi mạng** (không kết nối được).

### 11.2. Có thể dùng Console để kiểm tra cấu trúc, nhưng không thay thao tác thật

Khi JavaScript được bật trong môi trường phát triển, có thể dùng mã chẩn đoán:

~~~js
// Liệt kê các liên kết hiện có trong HTML/DOM.
const links = [...document.querySelectorAll("a[href]")];

console.table(
  links.map((link) => ({
    ten: link.textContent.trim(),
    href: link.getAttribute("href")
  }))
);

// Kiểm tra các fragment đơn giản dùng id ASCII trong cùng trang.
const internalLinks = links.filter((link) => {
  const href = link.getAttribute("href");
  return href && href.startsWith("#") && href.length > 1;
});

console.table(
  internalLinks.map((link) => {
    const id = link.getAttribute("href").slice(1);
    return { fragment: "#" + id, timThayDich: !!document.getElementById(id) };
  })
);
~~~

Đây là phép kiểm tra **giản lược** cho fragment viết trực tiếp theo `id` đơn giản. Với URL có ký tự percent-encode hoặc fragment phức tạp, việc phân giải đích phải tuân theo quy tắc URL thực tế. Console giúp tìm lỗi tên `id` và `href`; nhưng **vì Console cần JavaScript để chạy**, nó không thể thay thế bước tắt JavaScript và thử điều hướng bằng tay.

## 12. Tình huống sửa lỗi tổng hợp

Cho trang ban đầu:

~~~html
<header>
  <div id="menu"></div>
</header>

<a href="#" onclick="goToContent()">Bỏ qua menu</a>

<main id="noi-dung">
  <h1>Hướng dẫn HTML</h1>
  <div class="chu-to">Thực hành</div>
  <p>Bài tập dành cho học viên.</p>
</main>

<script src="/assets/menu.js"></script>
~~~

Giả sử `menu.js` có nhiệm vụ tạo toàn bộ menu bằng JavaScript; `goToContent()` là hàm cũng nằm trong script đó. Mạng đang chậm nên script chưa tải xong.

**Hãy tìm ít nhất bốn vấn đề:** người dùng có biết có menu không, skip link có đích thật không, trang có heading cho phần “Thực hành” không, script có thể làm chặn quá trình phân tích không, và chuyện gì xảy ra nếu script vĩnh viễn không tải?

### Một cách sửa có nền tảng HTML

~~~html
<a href="#noi-dung">Bỏ qua điều hướng</a>

<header>
  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
    </ul>
  </nav>
</header>

<main id="noi-dung" tabindex="-1">
  <h1>Hướng dẫn HTML</h1>
  <section aria-labelledby="thuc-hanh">
    <h2 id="thuc-hanh">Thực hành</h2>
    <p>Bài tập dành cho học viên.</p>
  </section>
</main>
~~~

Trong bản sửa, menu và skip link có thể hoạt động ngay khi HTML có mặt. Thẻ `<h2>` nêu rõ mục “Thực hành”. Nếu còn cần JavaScript để tăng cường hành vi, có thể tải nó riêng và giữ những liên kết cơ bản trong HTML.

**Phân biệt phạm vi:** việc sửa cấu trúc HTML không có nghĩa hai route `/` và `/khoa-hoc` đã được máy chủ triển khai. Chúng vẫn cần được kiểm tra tại website thật.

## 13. Bài tập thực hành

### Bài A — Lập kế hoạch kiểm thử

Bạn phụ trách một trang bài học có:

- Menu chung với ba liên kết: “Trang chủ”, “Khóa học”, “Hỗ trợ”.
- Mục lục bài học với hai liên kết tới `#ly-thuyet` và `#thuc-hanh`.
- Skip link tới `#noi-dung-chinh`.
- Một vùng `<details>` chứa gợi ý làm bài.
- Một số quy tắc CSS và một script bổ sung hiệu ứng menu.

Hãy viết **ít nhất sáu ca kiểm thử** bao gồm: thiếu CSS, thiếu JavaScript, màn hình hẹp, kiểm tra fragment, điều hướng bàn phím và đường dẫn mở trực tiếp. Mỗi ca cần ghi điều kiện, thao tác và kết quả mong đợi.

### Bài B — Sửa điều hướng phụ thuộc script

Mã hiện tại:

~~~html
<div id="navigation">
  <span onclick="openPage('/khoa-hoc')">Khóa học</span>
  <span onclick="openPage('/ho-tro')">Hỗ trợ</span>
</div>
<div onclick="scrollToMain()">Bỏ qua menu</div>
<main id="noi-dung-chinh">
  <h1>Bài học điều hướng</h1>
</main>
~~~

Hãy thay bằng:

1. Một `<nav>` có tên truy cập.
2. Hai `<a>` có `href` thật.
3. Một skip link đến `<main>`.
4. Một cách dùng `tabindex="-1"` phù hợp cho vùng đích.

Giải thích vì sao giải pháp sau khi sửa vẫn hoạt động nếu không có các hàm `openPage()` và `scrollToMain()`.

### Bài C — Đánh giá mẫu menu thu gọn

Hai phương án:

~~~html
<!-- Phương án 1: menu luôn ẩn cho đến khi script chạy. -->
<nav id="menu1" hidden>
  <a href="/khoa-hoc">Khóa học</a>
</nav>
<button onclick="showMenu1()">Hiện menu</button>
~~~

~~~html
<!-- Phương án 2: menu có sẵn trong HTML. -->
<details>
  <summary>Danh mục bài học</summary>
  <nav aria-label="Danh mục bài học">
    <a href="/khoa-hoc">Khóa học</a>
  </nav>
</details>
~~~

Hãy giải thích phương án nào có hành vi nền tảng tốt hơn khi script không chạy. Nếu đây là menu **quan trọng nhất** của trang và cần luôn thấy lựa chọn, bạn sẽ thay đổi gì?

### Bài D — Kiểm tra khi tải chậm

Một ứng dụng hiển thị menu sau khi gọi API. Khi API phản hồi sau nhiều giây, người dùng nhìn thấy trang nhưng không có liên kết điều hướng nào.

Hãy đề xuất cách thay đổi HTML và cách kiểm tra để:

- Người dùng vẫn có đường đi tới “Trang chủ” và “Danh sách khóa học”.
- Menu không bị một rule CSS giữ ở trạng thái ẩn khi script thất bại.
- Link có thể mở ở tab mới và trang đích tải được khi người dùng dán URL trực tiếp.
- Người dùng bàn phím vẫn dùng được skip link và mục lục nội bộ.

### Tự đối chiếu

<details>
<summary>Mở phần gợi ý sau khi tự giải</summary>

**Bài A:** Có thể dùng các ca NAV-02 đến NAV-10 của ma trận ở mục 11, nhưng cần ghi rõ URL và thao tác của trang đang kiểm thử. Với thiếu CSS, kiểm tra menu đọc được và Tab hoạt động. Với thiếu JS, thử link và fragment. Với màn hình hẹp, kiểm tra focus không bị che và mọi mục vẫn truy cập được. Với liên kết mở trực tiếp, xác minh máy chủ phục vụ URL đích.

**Bài B — Một đáp án:**

~~~html
<a href="#noi-dung-chinh">Bỏ qua điều hướng</a>

<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Bài học điều hướng</h1>
</main>
~~~

Mã dùng hành vi liên kết của trình duyệt, không phải chờ các hàm JavaScript. Muốn đi tới `/khoa-hoc` hay `/ho-tro`, máy chủ vẫn phải cung cấp các trang tương ứng.

**Bài C:** Phương án 2 có thao tác mở/đóng nội dung bằng phần tử `<details>` chuẩn. Phương án 1 bị lỗi khi không có JavaScript: menu bị `hidden` và nút click không có xử lý. Nếu menu quan trọng cần thấy ngay, có thể dùng `<nav>` chứa liên kết hiển thị sẵn, hoặc cho `<details open>` khi phù hợp.

**Bài D:** Đưa liên kết nền tảng vào HTML ban đầu, để menu hiện trước khi JavaScript chạy. Không dùng CSS để mặc định ẩn toàn bộ menu chỉ đợi class do script thêm. Dùng các `<a href>` thật và đảm bảo route máy chủ có thể mở trực tiếp. Kiểm tra bằng cách chặn API/script rồi tải lại, dùng Tab/Enter và mở liên kết trong tab mới.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao `<a href="/khoa-hoc">` có thể điều hướng khi JavaScript không chạy?
2. `<nav>` mang ngữ nghĩa gì và vì sao không nên dùng nó cho mọi liên kết đơn lẻ?
3. Khi nào nên dùng `aria-label` để phân biệt hai vùng `<nav>`?
4. Skip link cần thành phần gì ở đầu trang và đích gì trong phần nội dung chính?
5. Sự khác nhau giữa “CSS chưa tải” và “CSS tải lỗi” quan trọng thế nào khi kiểm thử?
6. Tại sao `<noscript>` không đủ để xử lý mọi trường hợp JavaScript lỗi?
7. Một menu chỉ chứa `<span onclick>` mất những lợi ích nào so với `<a href>`?
8. Vì sao một URL cần kiểm thử khi mở trực tiếp ở tab mới hoặc tải lại trang?
9. CSS `opacity: 0` có thể tạo tình huống nguy hiểm gì cho người dùng bàn phím?
10. Một nút điều khiển menu chỉ nên xuất hiện từ thời điểm nào nếu hành vi nút phụ thuộc JavaScript?
11. Khi người dùng chọn `href="#thuc-hanh"` nhưng không thấy mục tương ứng, nên kiểm tra những gì?
12. Nếu chính HTML chưa tải được, việc gắn `<main>` hoặc `<nav>` có tự giải quyết lỗi mạng không?

## 15. Ghi nhớ và checklist

Điều hướng bền vững bắt đầu từ **HTML có ngữ nghĩa và các liên kết thật**. `<nav>` nhóm các đích điều hướng quan trọng; `<a href>` cung cấp hành vi mặc định; `<main>` và các `id` tạo điểm đến trong tài liệu; skip link giúp người dùng bàn phím bỏ qua các phần lặp lại. CSS cải thiện bố cục, JavaScript tăng cường trải nghiệm nhưng không nên là điều kiện để nhìn thấy và sử dụng những đường dẫn cốt lõi.

Checklist trước khi kết thúc kiểm thử:

- Trang có các liên kết quan trọng **ngay trong HTML ban đầu** không?
- Mỗi liên kết có tên và `href` rõ ràng, đích hoạt động khi mở trực tiếp không?
- Menu chính vẫn đọc được khi CSS bị chặn; thứ tự DOM vẫn hợp lý không?
- Khi JavaScript bị tắt hoặc tải thất bại, các thao tác điều hướng căn bản có còn hoạt động không?
- Skip link có thể nhận focus, đưa người dùng tới đúng vùng chính không?
- Các liên kết fragment có `id` duy nhất, đúng kiểu chữ và không bị che hoặc ẩn không?
- Một menu mở/đóng phụ thuộc script có giữ liên kết cơ bản khả dụng trước khi script khởi tạo không?
- Khi mạng chậm, nút chưa có xử lý có được tránh hoặc trì hoãn hiển thị không?
- Trên màn hình hẹp và với bàn phím, người dùng có thấy focus và truy cập được mọi mục quan trọng không?
- Có ghi rõ các lỗi thuộc HTML, CSS, JS, máy chủ hay mạng để sửa đúng nguyên nhân không?

Thực hiện những bước trên giúp tài liệu HTML dễ tiếp cận, hoạt động có thể dự đoán và giữ được chức năng điều hướng thiết yếu ngay cả khi tài nguyên bổ trợ tải chậm hoặc gặp lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — The a element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)
- [HTML Living Standard — The nav element](https://html.spec.whatwg.org/multipage/sections.html#the-nav-element)
- [MDN — `a`: The Anchor element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — `nav`: The Navigation Section element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/nav)
- [W3C WAI — Bypass Blocks (WCAG 2.4.1)](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html)
- [MDN — Progressive enhancement](https://developer.mozilla.org/en-US/docs/Glossary/Progressive_Enhancement)
