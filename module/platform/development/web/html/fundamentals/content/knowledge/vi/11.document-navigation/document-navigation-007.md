# Nội dung có thể truy cập bằng bàn phím qua cấu trúc HTML tự nhiên

Trong mô-đun **WEB_HTML**, chúng ta tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML để tạo cây DOM và tải thêm CSS, JavaScript, ảnh, video. Một nền tảng HTML tốt giúp người dùng **đọc và thực hiện những tác vụ quan trọng ngay cả khi tài nguyên tải chậm hoặc một phần script bị lỗi**.

Ở chương **Điều hướng tài liệu**, trọng tâm là **khả năng sử dụng trang bằng bàn phím dựa trên cấu trúc HTML tự nhiên**. Người dùng có thể không dùng chuột do giới hạn vận động, thiết bị không có chuột, công nghệ hỗ trợ hoặc đơn giản vì thao tác bằng bàn phím nhanh hơn. Chọn đúng phần tử và tổ chức nội dung hợp lý giúp trình duyệt cung cấp nhiều hành vi bàn phím mà người lập trình không phải tự viết lại.

Một liên kết `<a href="...">` đã có hành vi điều hướng; một nút `<button>` đã có hành vi kích hoạt; một ô `<input>` có thể nhận focus và nhập dữ liệu; heading `<h1>` đến `<h6>` và landmark `<main>`, `<nav>` giúp người dùng công nghệ hỗ trợ tìm đúng vùng. Ngược lại, `<div onclick="...">` trông giống nút **không tự có** những khả năng đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa **cấu trúc ngữ nghĩa**, **khả năng nhận focus** và **thứ tự di chuyển focus bằng Tab**.
2. Chọn liên kết, nút, trường nhập liệu, danh sách, heading và landmark theo vai trò thực.
3. Thiết kế thứ tự DOM hợp lý, liên kết bỏ qua điều hướng (*skip link*) và nhiều vùng `nav` có tên rõ ràng.
4. Dùng `tabindex`, `disabled`, `readonly` và thuộc tính ẩn đúng mục đích mà không tạo bẫy bàn phím.
5. Giữ chỉ báo focus dễ nhìn và thao tác được khi phóng to hoặc dùng CSS tùy chỉnh.
6. Thử các tác vụ bằng Tab, Shift+Tab, Enter, Space và phím mũi tên theo loại điều khiển; quan sát DOM và cây trợ năng.
7. Nhận ra giới hạn của HTML tự nhiên: một widget phức tạp vẫn có thể cần quản lý focus và bàn phím bằng JavaScript.

## 2. Hai loại điều hướng thường bị nhầm với nhau

Nói “điều hướng bằng bàn phím” không chỉ có một nghĩa. Cần phân biệt:

| Khía cạnh | Cách hoạt động điển hình | Phần tử HTML hỗ trợ |
| --- | --- | --- |
| **Di chuyển focus tuần tự** | Tab đến phần tử có thể tương tác tiếp theo; Shift+Tab quay về trước. | `a[href]`, `button`, `input`, `select`, `textarea`, `summary` trong `details`... |
| **Kích hoạt điều khiển** | Enter hoặc Space tùy loại phần tử. | Liên kết, nút, checkbox, radio, các điều khiển gốc. |
| **Điều hướng theo cấu trúc tài liệu** | Trình đọc màn hình có thể chuyển giữa heading, landmark, danh sách, bảng theo phím tắt riêng của phần mềm. | `h1`…`h6`, `main`, `nav`, `table`, `ul`, `ol`... |
| **Đi đến một phần của trang bằng liên kết** | Kích hoạt `href="#muc"` để tới phần tử mang `id="muc"`. | `a[href]` cùng đích `id`. |
| **Thao tác widget đặc thù** | Dùng phím mũi tên trong nhóm radio, chọn mục trong `select` hoặc các mô hình widget riêng. | Điều khiển gốc; widget tùy chỉnh có thể cần thêm JavaScript/ARIA. |

**Quan trọng:** Heading và landmark có ích cho điều hướng theo cấu trúc, nhưng **không mặc nhiên là điểm dừng của Tab**. Nếu người dùng nhấn Tab trên một trang có nhiều `h2`, trình duyệt không nhất thiết di chuyển focus đến từng heading. Tương tự, một `nav` không tự nhận focus chỉ vì nó là landmark; các liên kết bên trong mới là những mục tiêu tương tác thường gặp.

Những phím tắt của trình đọc màn hình, thứ tự duyệt vùng và lời công bố có thể khác giữa phần mềm, hệ điều hành và chế độ tương tác. Nội dung HTML đúng không bảo đảm mọi người dùng thấy một trải nghiệm y hệt, nhưng cung cấp cơ sở chung để những công cụ ấy hoạt động.

## 3. Phần tử tương tác gốc đã có hành vi bàn phím

### 3.1. `<a href>` dành cho điều hướng

```html
<p>
  <a href="/don-hang/1024">Xem chi tiết đơn DH-1024</a>
</p>
```

Với `href` hợp lệ, liên kết thường nằm trong chuỗi focus bằng Tab và có thể được kích hoạt bằng **Enter**. Người dùng còn có thể mở đích trong tab mới, sao chép URL và dùng các chức năng duyệt trang của trình duyệt. Nếu `href` là đường dẫn tương đối, URL đích được phân giải dựa trên URL cơ sở của tài liệu.

Không nên sử dụng một `span` hoặc `div` chỉ có `onclick` để điều hướng:

```html
<!-- Không phù hợp: chỉ xử lý click, không có đích URL thật. -->
<span class="link-look" onclick="openOrder()">Xem đơn hàng</span>

<!-- Phù hợp: có liên kết thật. -->
<a href="/don-hang/1024">Xem đơn DH-1024</a>
```

Một `<a>` **không có `href`** không có cùng ngữ nghĩa và hành vi bàn phím mặc định như hyperlink. Đừng tạo `<a href="#">` chỉ để nó có thể được focus rồi ngăn điều hướng bằng JavaScript: ký tự `#` còn có hành vi fragment, không biểu thị một tác vụ “không làm gì”.

### 3.2. `<button>` dành cho hành động

```html
<button type="button" id="close-notice">Đóng thông báo</button>
```

Nút gốc có thể được focus và thường kích hoạt bằng **Enter hoặc Space**, có tên truy cập từ nội dung của nút, hỗ trợ trạng thái `disabled` và các hành vi sẵn có khác. Nút chỉ thực hiện hành động tại chỗ có thể cần JavaScript để hoàn thành hành động; nhưng **chính phần tử nút** đã cung cấp ngữ nghĩa và thao tác kích hoạt bàn phím.

Trong biểu mẫu:

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
```

Ở đây, người dùng có thể nhập từ khóa và kích hoạt nút gửi mà không cần script. Trình duyệt tạo request tới `/tim-kiem` theo dữ liệu được nhập; máy chủ phải thật sự xử lý route và trả kết quả. `type="submit"` nêu rõ mục đích gửi form. Với nút xử lý JavaScript **không nhằm gửi**, dùng `type="button"` để tránh gửi form ngoài ý muốn.

### 3.3. Trường nhập liệu và nhãn

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" name="ho-ten" autocomplete="name" required>

  <label for="email">Email</label>
  <input id="email" name="email" type="email"
         autocomplete="email" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

`label for="ho-ten"` kết nối nhãn với `input id="ho-ten"`. Nhãn giúp người dùng hiểu trường nhập và thường cho phép nhấp vào vùng nhãn để focus điều khiển. `name` xác định tên dữ liệu được gửi trong form; `id` là định danh trong tài liệu để liên kết với `label`. Chúng có mục đích khác nhau.

`required` và `type="email"` có thể kích hoạt một số kiểm tra ràng buộc gốc trong trình duyệt, nhưng máy chủ vẫn phải kiểm tra và xử lý dữ liệu đầu vào. Không chỉ dùng `placeholder` làm nhãn vì khi nhập, chữ gợi ý có thể biến mất; trợ năng và cách đọc còn phụ thuộc công cụ.

## 4. Thứ tự focus dựa chủ yếu vào cấu trúc DOM

Trên một trang HTML thông thường, thứ tự Tab đi theo **thứ tự focus tuần tự do trình duyệt xác định**, chủ yếu dựa trên thứ tự phần tử trong DOM và các quy tắc như `tabindex`, loại phần tử và trạng thái điều khiển.

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/san-pham">Sản phẩm</a>
  <a href="/tro-giup">Trợ giúp</a>
</nav>

<main>
  <h1>Tra cứu đơn hàng</h1>
  <form action="/tim-don" method="get">
    <label for="ma-don">Mã đơn</label>
    <input id="ma-don" name="ma" required>
    <button type="submit">Tra cứu</button>
  </form>
</main>
```

Trong bố cục phổ biến, người dùng nhấn Tab sẽ lần lượt đi qua ba liên kết, ô nhập mã đơn rồi nút Tra cứu. `h1` và `label` **không cần** tự trở thành các mục dừng Tab vì vai trò của chúng là mô tả nội dung/điều khiển, không phải tự thực hiện hành động.

### Thứ tự DOM, thứ tự đọc và thứ tự nhìn thấy

CSS Flexbox, Grid và thuộc tính `order` có thể thay đổi **vị trí hiển thị** mà không đổi thứ tự DOM. Nếu thành phần B xuất hiện **trước** A trên màn hình nhưng người dùng Tab qua A rồi mới tới B, thứ tự focus có thể khó hiểu. Trình đọc màn hình có thể tiếp tục đọc theo thứ tự DOM trong khi mắt nhìn thấy thứ tự khác.

**Nguyên tắc:** Sắp xếp HTML theo luồng nội dung và tương tác hợp lý ngay từ đầu; chỉ dùng CSS để trình bày, không dùng đảo trật tự hình ảnh như cách vá một DOM tổ chức sai. Với giao diện đáp ứng nhiều kích thước, thử thao tác bàn phím ở cả desktop và mobile, bởi thứ tự thị giác có thể thay đổi.

`tabindex` dương không phải công cụ tốt để “vá” thứ tự DOM. Quy tắc focus tích hợp cùng các thay đổi bố cục/hiển thị sẽ khó bảo trì nếu mỗi điều khiển được đánh số Tab thủ công.

## 5. `tabindex`: khi nào cần, khi nào tránh?

`tabindex` là thuộc tính toàn cục ảnh hưởng tới khả năng focus và việc tham gia thứ tự focus tuần tự. Tuy nhiên, sử dụng nó **không thay thế ngữ nghĩa của phần tử**.

| Giá trị | Ý nghĩa thực hành | Cách dùng |
| --- | --- | --- |
| Không khai báo | Phần tử gốc dùng quy tắc focus tự nhiên của nó. | Ưu tiên cho `a[href]`, `button`, form controls. |
| `tabindex="0"` | Cho phần tử tham gia thứ tự focus theo thứ tự tự nhiên. | Chỉ khi có trường hợp hợp lý cần focus một phần tử vốn không mặc định focus được. |
| `tabindex="-1"` | Thường không tham gia thứ tự Tab, nhưng có thể được focus bằng script và dùng làm đích focus trong các tình huống thích hợp. | Tiêu đề/vùng nhận focus khi điều hướng đến kết quả hoặc liên kết bỏ qua. |
| `tabindex="1"` trở lên | Tạo **thứ tự ưu tiên Tab dương**; các mục dương được duyệt trước những phần tử có thứ tự tự nhiên, theo quy tắc trình duyệt. | Nên tránh vì dễ gây thứ tự khó hiểu. |

Ví dụ dùng `-1` cho một vùng được điều hướng đến:

```html
<a href="#noi-dung">Bỏ qua điều hướng</a>
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>

<main id="noi-dung" tabindex="-1">
  <h1>Khóa học HTML</h1>
  <p>Hướng dẫn tạo tài liệu có ngữ nghĩa.</p>
</main>
```

Đích `main` có thể nhận focus khi được điều hướng tới hoặc bằng script nếu ứng dụng cần quản lý focus, nhưng không bị thêm vào chuỗi Tab thông thường chỉ vì có `tabindex="-1"`. Chi tiết hành vi focus sau liên kết phân mảnh có thể khác theo trình duyệt và công nghệ hỗ trợ; hãy kiểm tra thực tế.

### 5.1. Không thêm `tabindex="0"` vào mọi `div`, `section` hay heading

```html
<!-- Không cần thiết: tạo rất nhiều điểm dừng Tab dù không có thao tác. -->
<section tabindex="0">
  <h2 tabindex="0">Thông tin giao hàng</h2>
  <p tabindex="0">Thời gian dự kiến là 2–3 ngày.</p>
</section>
```

Việc cho mọi đoạn văn nhận focus thường tạo ra quá nhiều điểm dừng Tab mà không giúp người dùng thực hiện tác vụ. Heading và đoạn văn đã có thể được đọc theo cấu trúc bằng công nghệ hỗ trợ; chúng không cần tự tham gia Tab chỉ để được nhận biết.

### 5.2. `tabindex` không biến `div` thành nút

```html
<!-- Không phù hợp: focus được nhưng thiếu hành vi bàn phím của button. -->
<div tabindex="0" onclick="saveData()">Lưu</div>

<!-- Phù hợp hơn. -->
<button type="button" id="save-button">Lưu</button>
```

Phần tử tùy biến có thể cần role, trạng thái, xử lý Enter/Space và quản lý focus đúng chuẩn. Nếu có phần tử gốc đáp ứng mục đích, nên chọn nó thay vì phải tự tạo toàn bộ hành vi.

## 6. Liên kết bỏ qua điều hướng (*skip link*)

Một trang có header, menu chính và nhiều liên kết lặp lại trên mỗi trang có thể khiến người dùng bàn phím phải nhấn Tab qua nhiều mục trước khi tới nội dung chính. **Skip link** cho phép đi thẳng vào vùng nội dung quan trọng.

### 6.1. HTML

```html
<body>
  <a class="skip-link" href="#noi-dung">Bỏ qua điều hướng đến nội dung chính</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/gioi-thieu">Giới thiệu</a>
      <a href="/san-pham">Sản phẩm</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Chính sách giao hàng</h1>
    <p>Thông tin giao hàng dành cho khách hàng.</p>
  </main>
</body>
```

Liên kết được đặt **trước những điều hướng lặp lại** và có `href="#noi-dung"`. Đích có `id="noi-dung"` duy nhất. Đây là điều hướng bằng URL fragment thật, không yêu cầu JavaScript để cố gắng cuộn trang bằng mã.

### 6.2. CSS: ẩn khỏi bố cục khi không focus, hiện rõ khi focus

```css
.skip-link {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  z-index: 1000;
  padding: 0.75rem 1rem;
  color: #111;
  background: #fff;
  border: 2px solid currentColor;
  transform: translateY(-200%);
}

.skip-link:focus,
.skip-link:focus-visible {
  transform: translateY(0);
}
```

Lưu ý: đoạn CSS này là **một mẫu tham khảo**. Nếu header có kích thước đặc biệt, biến đổi tọa độ hoặc bị cắt bởi `overflow: hidden`, cần kiểm tra để liên kết **thực sự nhìn thấy** khi nhận focus. Tránh dùng `display: none` hoặc `visibility: hidden` để ẩn skip link khi không focus, vì phần tử sẽ không tham gia chuỗi Tab và người dùng khó kích hoạt nó. Trong tình huống CSS không tải, skip link sẽ hiển thị như một liên kết thông thường — vẫn dùng được.

### 6.3. Thử skip link bằng bàn phím

1. Đưa focus về đầu tài liệu, ví dụ tải lại trang rồi nhấn Tab theo cách trình duyệt hỗ trợ.
2. Kiểm tra liên kết “Bỏ qua điều hướng” có thể nhận focus và hiển thị rõ.
3. Nhấn Enter, xác nhận viewport chuyển đến `main`/nội dung chính.
4. Nhấn Tab tiếp và kiểm tra focus tiếp tục di chuyển theo mục tiêu hợp lý trong nội dung chính, không bị đưa trở lại đầu menu một cách khó hiểu.
5. Thử với trình đọc màn hình, đặc biệt khi trang có header cố định hoặc ứng dụng can thiệp focus bằng JavaScript.

Một liên kết fragment có thể làm thay đổi URL trên thanh địa chỉ; đây là hành vi tự nhiên. Đừng thêm các sự kiện ngăn mặc định nếu không có nhu cầu thực sự và đã thay thế đầy đủ hành vi điều hướng.

## 7. Landmark và heading giúp tìm vùng, không thay thế Tab

Các phần tử ngữ nghĩa thường tạo ra vùng hoặc mốc điều hướng cho công nghệ hỗ trợ:

| Phần tử | Vai trò trong tài liệu | Cách dùng hợp lý |
| --- | --- | --- |
| `header` | Giới thiệu trang hoặc vùng chứa. | Logo, tiêu đề ứng dụng và điều hướng đầu trang. |
| `nav` | Một vùng liên kết điều hướng quan trọng. | Menu chính, điều hướng bài học, mục lục. |
| `main` | Nội dung chính của tài liệu. | Một vùng nội dung chính đang hiển thị. |
| `aside` | Nội dung bổ sung, liên quan gián tiếp. | Hướng dẫn liên quan, ghi chú phụ. |
| `footer` | Thông tin cuối trang hoặc vùng. | Liên hệ, bản quyền, chính sách. |
| `h1`–`h6` | Cấu trúc tiêu đề theo cấp bậc. | Chủ đề trang, mục lớn và mục con. |
| `section` | Một phần nội dung có chủ đề; có thể thành landmark `region` khi có tên truy cập. | Vùng có chủ đề riêng, thường có heading. |

Ví dụ hai `nav` nên có tên phân biệt:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-viet">Bài viết</a></li>
  </ul>
</nav>

<main>
  <h1>Hướng dẫn đặt hàng</h1>

  <nav aria-label="Mục lục hướng dẫn">
    <ol>
      <li><a href="#chon-san-pham">Chọn sản phẩm</a></li>
      <li><a href="#thanh-toan">Thanh toán</a></li>
    </ol>
  </nav>

  <section aria-labelledby="chon-san-pham">
    <h2 id="chon-san-pham">Chọn sản phẩm</h2>
    <p>Thêm sản phẩm vào giỏ hàng.</p>
  </section>

  <section aria-labelledby="thanh-toan">
    <h2 id="thanh-toan">Thanh toán</h2>
    <p>Kiểm tra tổng tiền trước khi xác nhận.</p>
  </section>
</main>
```

Người dùng có thể dùng liên kết mục lục với Enter; người dùng trình đọc màn hình còn có thể duyệt heading hoặc landmark theo cơ chế của phần mềm. **Hai lợi ích bổ sung nhau** nhưng khác hành vi. Không cần `role="navigation"` trên `nav` hay `role="main"` trên `main`: phần tử gốc đã mang ngữ nghĩa tương ứng.

Đừng dùng `section` cho mọi khối bọc CSS rồi đặt tên cho tất cả: quá nhiều landmark tên lặp lại làm việc điều hướng bằng công nghệ hỗ trợ nặng nề. Chỉ tạo mốc khi vùng đủ ý nghĩa để người dùng muốn tìm tới.

## 8. Điều hướng bảng, danh sách và nội dung văn bản

Với người chỉ sử dụng bàn phím và trình đọc màn hình, cấu trúc văn bản rõ ràng có thể quan trọng không kém điều khiển tương tác.

### 8.1. Danh sách thật thay vì ký tự đầu dòng giả

```html
<h2>Các bước xác nhận đơn hàng</h2>
<ol>
  <li>Kiểm tra địa chỉ.</li>
  <li>Chọn phương thức thanh toán.</li>
  <li>Xác nhận yêu cầu.</li>
</ol>
```

`ol` và `li` nêu rõ thứ tự các bước; chúng không tự tạo điểm dừng Tab, nhưng công nghệ hỗ trợ có thể diễn giải cấu trúc danh sách. Không nên dùng các `div` chứa “1.”, “2.”, “3.” chỉ để mô phỏng danh sách.

### 8.2. Bảng có tiêu đề

```html
<table>
  <caption>Trạng thái hai đơn hàng gần nhất</caption>
  <thead>
    <tr>
      <th scope="col">Mã đơn</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">
        <a href="/don-hang/1024">DH-1024</a>
      </th>
      <td>Đang giao</td>
    </tr>
    <tr>
      <th scope="row">
        <a href="/don-hang/1025">DH-1025</a>
      </th>
      <td>Chờ xác nhận</td>
    </tr>
  </tbody>
</table>
```

`caption`, `th` và `scope` biểu diễn quan hệ hàng/cột. Hai liên kết mã đơn có thể nhận focus khi dùng Tab; **bản thân từng ô bảng không nhất thiết là một điểm dừng Tab**. Một số trình đọc màn hình có chế độ duyệt bảng bằng phím riêng, dựa trên ngữ nghĩa của bảng. Không thêm `tabindex="0"` cho mọi `td` để ép người dùng Tab qua toàn bộ ô, trừ khi có yêu cầu widget tương tác đã được thiết kế và kiểm chứng riêng.

## 9. Chọn điều khiển form gốc để có hành vi phím phù hợp

Các điều khiển form khác nhau có mô hình bàn phím khác nhau. Một bảng khái quát:

| Điều khiển | Thao tác phổ biến | Lưu ý |
| --- | --- | --- |
| `input type="text"`, `type="email"`, `textarea` | Tab để đến trường; gõ văn bản; Shift+Tab rời trường. | Có `label`, hướng dẫn lỗi khi nhập sai. |
| `input type="checkbox"` | Tab tới checkbox; Space để bật/tắt. | Dùng `label` mô tả trạng thái lựa chọn. |
| Nhóm `input type="radio"` cùng `name` | Tab tới nhóm; phím mũi tên thường đổi lựa chọn tùy trình duyệt/hệ điều hành. | `fieldset` + `legend` cung cấp tên nhóm. |
| `select` | Tab để focus; dùng bàn phím để chọn mục theo hành vi của nền tảng. | Không giả định tổ hợp phím giống nhau trên mọi thiết bị. |
| `button` | Tab để focus; Enter/Space để kích hoạt. | `type="button"` cho hành động không gửi form. |
| `details`/`summary` | Summary là điều khiển mở/đóng bản thân `details` khi được kích hoạt. | Trình duyệt hiện đại thường hỗ trợ thao tác bàn phím; kiểm tra thực tế. |

Ví dụ nhóm lựa chọn:

```html
<form action="/dat-hang" method="post">
  <fieldset>
    <legend>Phương thức giao hàng</legend>

    <div>
      <input id="standard" type="radio" name="delivery"
             value="standard" checked>
      <label for="standard">Giao tiêu chuẩn</label>
    </div>

    <div>
      <input id="express" type="radio" name="delivery"
             value="express">
      <label for="express">Giao nhanh</label>
    </div>
  </fieldset>

  <div>
    <input id="agree" type="checkbox" name="agree" required>
    <label for="agree">Tôi đã đọc điều kiện giao hàng</label>
  </div>

  <button type="submit">Xác nhận đặt hàng</button>
</form>
```

`fieldset` và `legend` giúp xác định ý nghĩa của nhóm radio; thuộc tính `name="delivery"` khiến hai radio cùng thuộc một lựa chọn. Form vẫn có thể gửi theo cơ chế HTML, nhưng máy chủ cần có route `/dat-hang`, kiểm tra dữ liệu và có những biện pháp an toàn phù hợp.

**Không nên tự viết một widget radio bằng hàng loạt `div` có `onclick`** trừ khi thực sự có yêu cầu đặc biệt và sẵn sàng tái tạo đầy đủ mô hình focus, bàn phím, trạng thái, tên truy cập.

## 10. Mở rộng nội dung bằng `<details>` và `<summary>`

Một phần câu hỏi thường gặp không nhất thiết phải lập trình nút mở/đóng:

```html
<section aria-labelledby="faq-title">
  <h2 id="faq-title">Câu hỏi thường gặp</h2>

  <details>
    <summary>Tôi có thể đổi địa chỉ giao hàng không?</summary>
    <p>Bạn có thể yêu cầu thay đổi trước khi đơn được bàn giao.</p>
  </details>

  <details>
    <summary>Làm sao để xem phí giao hàng?</summary>
    <p>Phí giao hàng được hiển thị trước khi xác nhận thanh toán.</p>
  </details>
</section>
```

Trình duyệt hỗ trợ `details` tạo hành vi mở/đóng từ `summary`, cùng trạng thái có thể được công nghệ hỗ trợ nhận biết. Đây là lựa chọn tốt cho nội dung tiết lộ đơn giản và không cần script để hoạt động trong trình duyệt hỗ trợ.

Đừng dùng `details` cho mọi mẫu tương tác: một dialog, combobox, menu ứng dụng hay bảng dữ liệu tương tác có yêu cầu focus riêng. Phần tử gốc giúp giảm công việc tự xây dựng, nhưng không xóa mọi yêu cầu kiểm thử.

## 11. Chỉ báo focus phải rõ và không bị che

Người dùng bàn phím cần biết **phần tử nào đang nhận focus**. Trình duyệt thường có viền focus mặc định; CSS tùy chỉnh không nên xóa đi mà không có phương án tương đương.

```css
/* Giữ kiểu focus dễ nhìn cho điều khiển tương tác. */
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
summary:focus-visible {
  outline: 3px solid #134cbd;
  outline-offset: 3px;
}
```

Trong thực tế, cần kiểm tra độ tương phản của outline với nền giao diện và trạng thái hover/disabled. `:focus-visible` để trình duyệt quyết định khi nào nên hiển thị dấu hiệu focus theo heuristic tương tác. Đừng chỉ dựa vào `:hover`: người dùng bàn phím không có con trỏ chuột để hover. Nếu cần dự phòng cho môi trường khác nhau, có thể thiết kế kiểu `:focus` phù hợp.

**Không làm thế này nếu không có thay thế tương đương:**

```css
/* Rủi ro: loại bỏ dấu hiệu focus. */
*:focus {
  outline: none;
}
```

### 11.1. Focus có thể bị che bởi header cố định

Một liên kết phân mảnh đưa người dùng tới `h2` nhưng header cố định có thể phủ lên tiêu đề. CSS `scroll-margin-block-start` trên các đích điều hướng là một lựa chọn:

```css
[id] {
  scroll-margin-block-start: 5rem;
}
```

Giá trị `5rem` chỉ minh họa; cần kiểm tra dựa trên kích thước header thật và mức zoom. Dù cuộn trang trông đúng, hãy kiểm tra **focus thực tế**: chỉ di chuyển viewport chưa chắc khiến thao tác Tab tiếp tục tại vùng người dùng vừa tìm đến nếu ứng dụng đang can thiệp focus.

### 11.2. Đừng che điều khiển đang được focus

Với menu nổi, lớp phủ hoặc thanh cố định, điều khiển được focus có thể nằm ngoài viewport hay bị đè lên. Khi xây giao diện nhiều lớp, phải đảm bảo mục đang focus vẫn nhìn thấy và dễ sử dụng. Việc này liên quan đến cách tổ chức DOM, CSS và quản lý trạng thái; không thể giải quyết chỉ bằng cách thêm `tabindex` vào từng phần tử.

## 12. `disabled`, `readonly`, `hidden`, `inert` và nội dung tạm ẩn

Trạng thái của phần tử ảnh hưởng trực tiếp đến việc có thể nhận focus hoặc thao tác bằng bàn phím.

| Cơ chế | Hành vi thường gặp | Khi cân nhắc |
| --- | --- | --- |
| `disabled` trên điều khiển hỗ trợ | Điều khiển bị vô hiệu hóa và thường bị bỏ qua trong Tab; không tham gia gửi form theo cách thông thường. | Hành động chưa khả dụng do điều kiện nghiệp vụ. |
| `readonly` trên trường hỗ trợ | Không cho sửa giá trị, nhưng nhiều trường vẫn nhận focus và có thể đọc/sao chép. | Hiển thị dữ liệu cần giữ nguyên trong form. |
| `hidden` | Ẩn phần tử khỏi hiển thị; thường không tham gia điều hướng và cây trợ năng. | Nội dung chưa được trình bày. |
| CSS `display: none` / `visibility: hidden` | Phần tử thường không được hiển thị và không tham gia thứ tự focus theo cách thông thường. | Ẩn thật sự nội dung không cần tương tác. |
| `inert` trên vùng chứa | Ngăn tương tác và focus vào các phần tử trong vùng, thường loại khỏi cây trợ năng. | Làm một vùng nền không tương tác trong lúc giao diện khác hoạt động. |
| `aria-hidden="true"` | Ẩn vùng khỏi cây trợ năng nhưng **không tự ngăn focus bàn phím**. | Chỉ dùng cho nội dung thực sự trang trí, không chứa mục tiêu focus cần truy cập. |

Ví dụ:

```html
<label for="code">Mã xác nhận (chỉ đọc)</label>
<input id="code" name="code" value="AB-204" readonly>

<button type="button" disabled>Gửi lại mã</button>
```

Đừng dùng `aria-hidden="true"` trên vùng chứa liên kết hoặc nút vẫn focus được: người dùng có thể Tab tới một điều khiển mà trình đọc màn hình không công bố đúng nội dung. Nếu muốn phần tử không tương tác, hãy dùng cơ chế phù hợp với trạng thái thật và kiểm tra trên trình duyệt mục tiêu.

Đối với nút đang bị vô hiệu hóa, người dùng có thể không nhận được lời giải thích nếu nó bị bỏ qua trong Tab. Thiết kế nên đưa ra thông tin rõ ràng về điều kiện để sử dụng tính năng, thay vì tạo một thao tác “mất tích” không có hướng dẫn.

## 13. Những thành phần cần JavaScript quản lý focus

HTML gốc đã giải quyết nhiều tình huống thông dụng, nhưng **không phải mọi giao diện phức tạp đều tự có hành vi bàn phím hoàn chỉnh**:

- **Dialog/modal** cần focus được đưa vào vùng phù hợp khi mở, giữ người dùng trong ngữ cảnh cần thiết và trả focus về chỗ hợp lý khi đóng. Phần tử `<dialog>` cùng phương thức `showModal()` cung cấp nhiều hành vi nền tảng, nhưng vẫn cần kiểm tra nội dung, nút đóng và trình tự focus.
- **Menu ứng dụng, tabs, combobox, treeview, grid tương tác** có mô hình phím riêng; vai trò ARIA không tự bổ sung hành vi. Cần tham khảo thiết kế tương tác chuẩn và triển khai bàn phím thực sự.
- **Nội dung được thay động** như kết quả tìm kiếm hoặc lỗi form có thể cần thông báo trạng thái và quản lý focus để người dùng biết nội dung đã thay đổi.

Ví dụ với kết quả tìm kiếm được cập nhật sau khi người dùng kích hoạt (mẫu minh họa, không phải ứng dụng hoàn chỉnh):

```html
<section aria-labelledby="result-title">
  <h2 id="result-title" tabindex="-1">Kết quả tìm kiếm</h2>
  <p id="result-status" role="status"></p>
  <div id="results"></div>
</section>
```

```js
// Ví dụ: chỉ dùng khi ứng dụng đã có luồng tìm kiếm thật.
function announceResults(count) {
  const status = document.querySelector("#result-status");
  status.textContent = "Đã tìm thấy " + count + " kết quả.";

  // Khi có lý do đưa người dùng đến vùng kết quả:
  // document.querySelector("#result-title").focus();
}
```

`role="status"` có thể giúp công nghệ hỗ trợ thông báo một thay đổi không khẩn cấp mà không phải di chuyển focus. `tabindex="-1"` trên heading cho phép ứng dụng focus nó khi việc chuyển ngữ cảnh là hợp lý. **Không tự focus heading sau mọi lần gõ phím**: chuyển focus bất ngờ có thể gây mất vị trí và gián đoạn nhập liệu.

Khi JavaScript dùng để tăng cường, hãy giữ **HTML nền** có liên kết thật, form gửi được và nội dung thiết yếu có sẵn khi hợp lý. Với tính năng chỉ tồn tại trong JS, cần dự phòng rõ ràng và không đưa ra điều khiển không thực hiện được thao tác khi script chưa tải.

## 14. Ví dụ hoàn chỉnh: trang trợ giúp có thể dùng bằng bàn phím

Ví dụ sau dùng các phần tử HTML gốc: skip link, `nav` có tên, `main`, heading theo thứ bậc, mục lục trong trang, bảng, form GET và `details`. Mã dựa vào việc máy chủ thực sự phục vụ `/tra-cuu`, `/tro-giup` và các URL liên kết; HTML không tự tạo route hoặc logic tra cứu.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trợ giúp đơn hàng</title>
    <style>
      .skip-link {
        position: absolute;
        inset-block-start: 0.5rem;
        inset-inline-start: 0.5rem;
        padding: 0.5rem;
        background: white;
        color: black;
        border: 2px solid currentColor;
        transform: translateY(-200%);
        z-index: 100;
      }
      .skip-link:focus { transform: translateY(0); }
      a:focus-visible,
      button:focus-visible,
      input:focus-visible,
      summary:focus-visible {
        outline: 3px solid #134cbd;
        outline-offset: 3px;
      }
      [id] { scroll-margin-block-start: 5rem; }
    </style>
  </head>
  <body>
    <a class="skip-link" href="#noi-dung">
      Bỏ qua điều hướng đến nội dung chính
    </a>

    <header>
      <p><a href="/">Cửa hàng Mẫu</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/don-hang">Đơn hàng</a></li>
          <li>
            <a href="/tro-giup" aria-current="page">Trợ giúp</a>
          </li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung" tabindex="-1">
      <h1>Trợ giúp đơn hàng</h1>
      <p>Chọn một chủ đề hoặc tra cứu đơn hàng của bạn.</p>

      <nav aria-label="Mục lục trang trợ giúp">
        <ol>
          <li><a href="#tra-cuu">Tra cứu đơn hàng</a></li>
          <li><a href="#trang-thai">Ý nghĩa trạng thái</a></li>
          <li><a href="#cau-hoi">Câu hỏi thường gặp</a></li>
        </ol>
      </nav>

      <section aria-labelledby="tra-cuu">
        <h2 id="tra-cuu">Tra cứu đơn hàng</h2>
        <form action="/tra-cuu" method="get">
          <label for="ma-don">Mã đơn hàng</label>
          <input id="ma-don" name="ma" required>
          <button type="submit">Tra cứu</button>
        </form>
      </section>

      <section aria-labelledby="trang-thai">
        <h2 id="trang-thai">Ý nghĩa trạng thái</h2>
        <table>
          <caption>Các trạng thái xử lý đơn hàng</caption>
          <thead>
            <tr>
              <th scope="col">Trạng thái</th>
              <th scope="col">Ý nghĩa</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Đã xác nhận</th>
              <td>Yêu cầu đã được tiếp nhận.</td>
            </tr>
            <tr>
              <th scope="row">Đang giao</th>
              <td>Đơn đang được vận chuyển.</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section aria-labelledby="cau-hoi">
        <h2 id="cau-hoi">Câu hỏi thường gặp</h2>
        <details>
          <summary>Không có mã đơn thì làm sao?</summary>
          <p>
            Xem email xác nhận hoặc
            <a href="/tro-giup/lien-he">liên hệ hỗ trợ</a>.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <p><a href="/chinh-sach">Chính sách hỗ trợ</a></p>
    </footer>
  </body>
</html>
```

### 14.1. Tác vụ thử được ngay

1. Tab tới skip link đầu trang, nhấn Enter để đi tới `main`.
2. Trong các liên kết điều hướng, dùng Tab/Shift+Tab và Enter; kiểm tra tên liên kết tự giải thích mục đích.
3. Dùng mục lục để tới `#tra-cuu` và `#cau-hoi`; kiểm tra sau đó Tab không quay bất ngờ về menu.
4. Nhập mã vào form, thử kích hoạt nút bằng Enter/Space; với điều kiện máy chủ triển khai route, request GET có thể hoạt động khi không có JavaScript.
5. Focus `summary` của câu hỏi, dùng phím kích hoạt tương ứng để mở nội dung và truy cập liên kết bên trong.
6. Thử CSS bị chặn: skip link hiện như liên kết thường; heading, danh sách, bảng và form vẫn có cấu trúc phù hợp.

### 14.2. Tại sao ví dụ không dùng `tabindex="1"` hay `role="button"` trên `div`?

Không cần dùng các kỹ thuật đó để phục hồi hành vi vốn đã có ở HTML. DOM được viết theo thứ tự nội dung hợp lý; điều khiển gốc tự tham gia thứ tự Tab và công bố vai trò theo khả năng của trình duyệt/công nghệ hỗ trợ. Chỉ `main` dùng `tabindex="-1"` vì đây là một đích điều hướng cần nhận focus mà không trở thành điểm dừng Tab thường trực.

## 15. Kiểm thử theo tác vụ, không chỉ kiểm tra “có nhấn Tab được”

### 15.1. Một chuỗi kiểm thử tối thiểu

| Bước | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| 1 | Chỉ dùng bàn phím từ đầu trang. | Focus xuất hiện rõ; không cần chuột để bắt đầu. |
| 2 | Duyệt bằng Tab/Shift+Tab. | Thứ tự hợp lý so với nội dung và bố cục; không nhảy bất ngờ. |
| 3 | Dùng Enter trên liên kết, Space/Enter trên nút. | Tác vụ tương ứng được kích hoạt; không nhầm hành động và điều hướng. |
| 4 | Dùng skip link. | Đi được đến nội dung chính, không bắt buộc Tab qua menu dài. |
| 5 | Truy cập form. | Mỗi trường có nhãn; có thể nhập, chọn và gửi; phản hồi lỗi có thể hiểu được. |
| 6 | Mở `details`. | Summary có focus và có thể mở/đóng bằng bàn phím trong môi trường thử. |
| 7 | Phóng to chữ và thu hẹp màn hình. | Focus không bị che, nội dung không tràn gây mất điều khiển. |
| 8 | Tắt CSS và JavaScript. | Nội dung chính, liên kết và form cơ bản vẫn hữu ích. |
| 9 | Thử với trình đọc màn hình. | Landmark, heading, bảng, nút, liên kết và nhãn form được công bố đủ rõ. |
| 10 | Chạy HTML validator. | Không có lỗi cấu trúc hoặc lồng phần tử làm DOM sai bất ngờ. |

### 15.2. Quan sát phần tử đang focus trong DevTools

Trong Console, có thể kiểm tra:

```js
document.activeElement
```

Sau mỗi lần Tab, kết quả thường là phần tử đang nhận focus (trong cùng document). Khi focus thuộc một iframe, shadow DOM hoặc môi trường khác, cần kiểm tra ngữ cảnh riêng; `document.activeElement` ở tài liệu ngoài không luôn chỉ trực tiếp tới phần tử sâu nhất trong cây con.

Có thể tạm dùng công cụ phát triển để quan sát `:focus`, `:focus-visible` và Accessibility panel. Tuy nhiên, **đừng kiểm thử chỉ bằng chuột**: một nút trông đúng khi click chưa chắc được kích hoạt đúng bằng bàn phím.

### 15.3. Kiểm tra chuẩn và nguyên tắc trợ năng

Những tiêu chí WCAG thường liên quan bao gồm:

- **2.1.1 Keyboard:** chức năng cần dùng được bằng bàn phím, trừ những ngoại lệ theo tiêu chuẩn.
- **2.1.2 No Keyboard Trap:** người dùng có thể rời một thành phần bằng bàn phím mà không bị kẹt.
- **2.4.1 Bypass Blocks:** có cơ chế bỏ qua các khối lặp lại, ví dụ skip link hoặc cấu trúc phù hợp.
- **2.4.3 Focus Order:** khi điều hướng tuần tự ảnh hưởng ý nghĩa hoặc thao tác, thứ tự focus cần giữ tính nhất quán và khả năng vận hành.
- **2.4.7 Focus Visible:** chỉ báo focus cần nhìn thấy được trong những điều kiện áp dụng.

Đây là hướng đánh giá, không phải danh sách kiểm thử đầy đủ mọi tiêu chí WCAG. Một trang có `main`, `nav` và `button` hợp lệ vẫn có thể không tiếp cận được nếu focus bị che, nội dung quá tương phản thấp, nút không có tên rõ, hay JS tạo bẫy focus.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `div onclick` thay liên kết | Không có đích URL và hành vi Tab/Enter gốc. | Dùng `a href` thật cho điều hướng. |
| Dùng `a href="#"` như nút thao tác | Có hành vi fragment không đúng ý định, phụ thuộc script. | Dùng `button type="button"` cho hành động. |
| Bỏ `label` của `input` | Trường thiếu tên rõ ràng đối với nhiều người dùng. | Kết nối `label for` với `input id`. |
| Thêm `tabindex="0"` cho mọi heading | Chuỗi Tab dài, nhiều điểm dừng không có thao tác. | Dùng heading ngữ nghĩa và cơ chế điều hướng của công nghệ hỗ trợ. |
| Dùng `tabindex="1"`, `"2"` để ép thứ tự | Tab đi theo thứ tự tách khỏi DOM và khó bảo trì. | Sắp DOM hợp lý; ưu tiên thứ tự tự nhiên. |
| Đảo thứ tự bằng CSS `order` | Thứ tự nhìn thấy có thể khác Tab/đọc. | Giữ trật tự DOM nhất quán với luồng thị giác quan trọng. |
| Xóa mọi `outline` | Không nhìn thấy phần tử đang focus. | Giữ hoặc thay bằng chỉ báo focus đủ rõ. |
| Ẩn skip link bằng `display: none` | Không truy cập được link bằng Tab. | Dùng kỹ thuật ẩn thị giác nhưng vẫn nhận focus; hiện rõ khi focus. |
| Có nhiều `nav` nhưng không phân biệt tên | Landmark trùng kiểu, khó lựa chọn đúng. | Đặt tên ngắn, riêng cho từng `nav` khi cần. |
| Đặt `aria-hidden="true"` lên vùng vẫn có link | Focus đi tới nội dung mà cây trợ năng bỏ qua. | Không ẩn khỏi trợ năng các điều khiển còn tương tác. |
| Tự dựng radio/checkbox bằng `div` | Thiếu phím Space/mũi tên/trạng thái phù hợp. | Ưu tiên `input` gốc với `label`, `fieldset`, `legend`. |
| Chỉ kiểm tra click chuột | Không phát hiện bẫy Tab, focus bị che, lỗi Enter/Space. | Kiểm thử riêng bằng bàn phím và công nghệ hỗ trợ. |
| JS tự chuyển focus sau mỗi lần nhập | Người dùng mất vị trí và khó tiếp tục thao tác. | Chỉ chuyển focus khi thay đổi ngữ cảnh thực sự cần và đã kiểm chứng. |

## 17. Bài thực hành: sửa trang dùng chuột thành trang dùng được bằng bàn phím

### 17.1. Tình huống

Một trang trợ giúp đơn hàng có HTML sau:

```html
<div class="title">Hỗ trợ đơn hàng</div>

<div class="menu">
  <span onclick="go('/don-hang')">Đơn hàng</span>
  <span onclick="go('/tro-giup')">Trợ giúp</span>
</div>

<div class="search">
  <span>Nhập mã đơn</span>
  <input id="order">
  <div class="button" onclick="findOrder()">Tra cứu</div>
</div>

<div onclick="toggleFaq()">Làm sao đổi địa chỉ?</div>
<div id="faq">Bạn có thể liên hệ bộ phận hỗ trợ.</div>
```

Giả định máy chủ đã có URL `/don-hang`, `/tro-giup` và endpoint GET `/tra-cuu?ma=...`. Trang phải hoạt động với bàn phím, cho phép bỏ qua menu lặp lại, và vẫn tra cứu được khi JavaScript bị tắt.

### 17.2. Nhiệm vụ

1. Tạo `h1` phù hợp, đặt nội dung chính trong `main` và tạo một skip link tới vùng đó.
2. Thay hai vùng `span onclick` bằng liên kết `a[href]` trong `nav` có tên.
3. Viết `form action="/tra-cuu" method="get"`, `label`, `input name="ma"` và `button type="submit"`.
4. Biểu diễn câu hỏi mở rộng bằng `details`/`summary`; đảm bảo nội dung có thể đọc khi mở mà không cần script.
5. Không sử dụng `tabindex` dương và không thêm `tabindex="0"` vào các đoạn/heading không có thao tác.
6. Thêm CSS chỉ báo focus có thể quan sát; thử Tab, Shift+Tab, Enter, Space và phóng to chữ.
7. Tắt JavaScript/CSS để xác minh nội dung và đường đi cơ bản; kiểm tra xem `main`, `nav`, heading, nhãn và nút có vai trò phù hợp trong cây trợ năng.

### 17.3. Một đáp án tự đối chiếu

```html
<a href="#noi-dung">Bỏ qua điều hướng</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/don-hang">Đơn hàng</a>
    <a href="/tro-giup">Trợ giúp</a>
  </nav>
</header>

<main id="noi-dung" tabindex="-1">
  <h1>Hỗ trợ đơn hàng</h1>

  <section aria-labelledby="search-title">
    <h2 id="search-title">Tra cứu đơn hàng</h2>
    <form action="/tra-cuu" method="get">
      <label for="order">Nhập mã đơn</label>
      <input id="order" name="ma" required>
      <button type="submit">Tra cứu</button>
    </form>
  </section>

  <section aria-labelledby="faq-title">
    <h2 id="faq-title">Câu hỏi thường gặp</h2>
    <details>
      <summary>Làm sao đổi địa chỉ?</summary>
      <p>Bạn có thể liên hệ bộ phận hỗ trợ.</p>
    </details>
  </section>
</main>
```

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid #134cbd;
  outline-offset: 3px;
}
```

**Tự kiểm tra:** Skip link có `href` thật và đích `id`; hai mục điều hướng là liên kết có thể kích hoạt bằng Enter; form gửi dữ liệu bằng cơ chế HTTP GET gốc; câu hỏi dùng `details` không cần `onclick`; heading và `main` được nhận biết qua ngữ nghĩa mà không phải ép vào mọi vị trí Tab. CSS có thể trang trí thêm nhưng không phải điều kiện để người dùng sử dụng chức năng chính.

## 18. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Interactive elements](https://html.spec.whatwg.org/multipage/interactive-elements.html): ngữ nghĩa và hành vi các phần tử tương tác gốc.
- [WHATWG HTML Living Standard — Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): mô hình focus và điều hướng focus của HTML.
- [MDN — `tabindex`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex): ý nghĩa giá trị và hướng dẫn tránh `tabindex` dương.
- [MDN — `:focus-visible`](https://developer.mozilla.org/en-US/docs/Web/CSS/:focus-visible): lựa chọn kiểu focus theo tương tác.
- [W3C WAI — Keyboard accessibility](https://www.w3.org/WAI/WCAG21/Understanding/keyboard.html): khả năng vận hành bằng bàn phím.
- [W3C WAI — Bypass blocks](https://www.w3.org/WAI/WCAG21/Understanding/bypass-blocks.html): cơ chế bỏ qua các khối lặp lại.
- [W3C WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/): landmark, heading, vùng nội dung và điều hướng.
- [WAI ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/): mô hình bàn phím cho widget phức tạp, khi phần tử gốc chưa đáp ứng nhu cầu.
- [Nu HTML Checker](https://validator.w3.org/nu/): phát hiện nhiều lỗi HTML; không thay thế kiểm thử tác vụ thực tế bằng bàn phím.

## Ghi nhớ

**HTML ngữ nghĩa là điểm khởi đầu của điều hướng bằng bàn phím.** Sử dụng `a[href]` cho điều hướng, `button` cho hành động, `label` và điều khiển form gốc để nhập dữ liệu; tổ chức `main`, `nav`, heading và danh sách theo cấu trúc nội dung. Giữ thứ tự DOM hợp lý, cung cấp skip link qua menu lặp lại và chỉ báo focus nhìn thấy được. `tabindex="0"` hoặc ARIA **không thể tự biến** `div` thành điều khiển bàn phím đầy đủ; `tabindex` dương không phải cách sửa thứ tự focus. Kiểm thử bằng bàn phím thật, trình đọc màn hình khi có thể, và trong điều kiện CSS/JavaScript lỗi để đảm bảo trang không chỉ đẹp mà còn **thực sự sử dụng được**.
