# Tránh lồng liên kết, nút và các phần tử tương tác không phù hợp

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **liên kết điều hướng** và **nút thực hiện hành động** để chọn đúng phần tử HTML.
2. Giải thích vì sao không đặt `<a>` bên trong `<a>`, `<button>` bên trong `<button>` hoặc lồng `<a>` và `<button>` vào nhau.
3. Nhận biết những phần tử tương tác khác không được đặt làm con của liên kết hoặc nút, kể cả trường hợp dùng thuộc tính `tabindex`.
4. Viết lại thẻ sản phẩm, biểu mẫu và các vùng có nhiều thao tác thành cấu trúc hợp lệ, dễ dùng bằng chuột, bàn phím và công cụ đọc màn hình.
5. Kiểm tra HTML nguồn, cây DOM và thứ tự nhận tiêu điểm bằng công cụ phát triển trình duyệt.

Bài thuộc chương **Cú pháp và lồng phần tử** của module **WEB_HTML**. HTML đúng ngữ nghĩa giúp trình duyệt tạo DOM ổn định, người dùng nhận biết chính xác thao tác và trang vẫn dùng được khi CSS, JavaScript hoặc tài nguyên phụ tải chậm hay gặp lỗi.

## 1. Liên kết và nút giống nhau ở giao diện, khác nhau ở mục đích

Một phần tử **tương tác** là phần tử mà người dùng có thể thao tác, ví dụ liên kết có `href`, nút, ô nhập, hộp chọn hoặc trình phát đa phương tiện có điều khiển. HTML quy định những phần tử nào được chứa bên trong phần tử khác thông qua **mô hình nội dung (content model)**. Vẻ ngoài có thể được CSS thay đổi, nhưng quy tắc lồng thẻ và ngữ nghĩa vẫn phải được tôn trọng.

| Nhu cầu của người dùng | Phần tử phù hợp | Ví dụ |
| --- | --- | --- |
| Đi tới trang hoặc vị trí khác | `<a href="...">` | Xem chi tiết, đọc tài liệu, đến phần liên hệ |
| Thực hiện hành động ngay trên trang | `<button type="button">` | Mở hộp thoại, chuyển trạng thái, bật bộ lọc |
| Gửi biểu mẫu | `<button type="submit">` | Gửi thông tin, tìm kiếm |
| Nhập hoặc chọn dữ liệu | `<input>`, `<select>`, `<textarea>` | Nhập email, chọn thành phố, viết nhận xét |

Ví dụ đúng:

~~~html
<a href="/huong-dan">Đọc hướng dẫn</a>
<button type="button" id="open-help">Mở trợ giúp</button>
~~~

Liên kết có địa chỉ đích hoạt động bằng **Enter** khi nhận tiêu điểm. Nút thông thường hoạt động bằng **Enter hoặc Space**. Nút cũng có ngữ nghĩa hành động mà trình duyệt và công nghệ hỗ trợ có thể nhận biết. Nếu dùng `<a href="#">` để làm nút, trang dễ nhảy lên đầu và thiếu cách tương tác bằng Space như nút thật. Ngược lại, dùng `<button onclick="location.href='...'">` để điều hướng sẽ bỏ qua nhiều hành vi sẵn có của liên kết như mở trong tab mới, sao chép địa chỉ và xem đích liên kết.

> **Nguyên tắc chọn thẻ:** Đi đến một URL thì dùng liên kết có `href`. Làm một việc thì dùng nút có kiểu `type` phù hợp. CSS chỉ quyết định hình thức, không thay thế ý nghĩa của phần tử.

## 2. Những quy tắc lồng thẻ bắt buộc

### 2.1. Bên trong liên kết `<a>`

Phần tử `<a>` có mô hình nội dung **transparent (trong suốt)**: nội dung được phép đặt bên trong phụ thuộc vào ngữ cảnh cha của liên kết. Chẳng hạn, bạn có thể đặt tiêu đề và đoạn văn trong một liên kết bao trọn nội dung thẻ bài viết, khi ngữ cảnh bên ngoài cho phép các phần tử đó.

Tuy nhiên, **bên trong một `<a>` không được có**:

- Một `<a>` khác, kể cả `<a>` con không có `href`.
- Phần tử thuộc nhóm **interactive content**, như `<button>`, `<input>`, `<select>`, `<textarea>` hoặc phần tử media có bộ điều khiển.
- Bất kỳ phần tử con cháu nào **có khai báo thuộc tính `tabindex`**. Kể cả `tabindex="-1"` vẫn là có khai báo và không hợp lệ trong `<a>`.

Ví dụ sai:

~~~html
<!-- Sai: liên kết chứa liên kết -->
<a href="/khoa-hoc">
  Xem khóa học <a href="/giang-vien">Giảng viên</a>
</a>

<!-- Sai: liên kết chứa nút -->
<a href="/khoa-hoc">
  HTML cơ bản
  <button type="button">Lưu khóa học</button>
</a>

<!-- Sai: phần tử bên trong liên kết có tabindex -->
<a href="/khoa-hoc">
  <span tabindex="-1">HTML cơ bản</span>
</a>
~~~

Đừng dựa vào việc trang trông có vẻ đúng: trình phân tích HTML có thể tự kết thúc liên kết thứ nhất khi gặp liên kết thứ hai. Cây DOM cuối cùng sẽ khác với cách bạn lồng thẻ trong mã nguồn.

Ví dụ đúng khi **toàn bộ vùng chỉ có một thao tác điều hướng**:

~~~html
<article>
  <a href="/khoa-hoc/html">
    <h2>HTML cơ bản</h2>
    <p>Tìm hiểu cấu trúc trang và liên kết.</p>
  </a>
</article>
~~~

Trong ví dụ trên, `<h2>` và `<p>` không phải điều khiển tương tác độc lập; chúng có thể nằm trong liên kết vì `<article>` cho phép loại nội dung này. Nếu cần nút **Lưu khóa học**, hãy tách nút ra khỏi liên kết (xem phần 4).

### 2.2. Bên trong nút `<button>`

Nội dung nút phải thuộc nhóm **phrasing content** (nội dung trong dòng) và không được có phần tử tương tác con cháu hay phần tử con cháu khai báo `tabindex`.

Ví dụ sai:

~~~html
<!-- Sai: nút lồng nút -->
<button type="button">
  Tùy chọn
  <button type="button">Xóa</button>
</button>

<!-- Sai: nút chứa liên kết có href -->
<button type="button">
  Đọc thêm <a href="/chi-tiet">Chi tiết</a>
</button>

<!-- Sai: nút chứa trường nhập -->
<button type="button">
  Tìm <input type="search" name="q">
</button>

<!-- Sai: nút chứa phần tử có tabindex -->
<button type="button">
  <span tabindex="0">Mở</span>
</button>
~~~

Ví dụ đúng:

~~~html
<button type="button">
  <span aria-hidden="true">★</span>
  <span>Lưu vào danh sách</span>
</button>
~~~

Các `<span>` là phần tử trình bày nội dung chữ, không phải điều khiển lồng bên trong nút. Ký hiệu ngôi sao được ẩn khỏi công nghệ hỗ trợ bằng `aria-hidden="true"` vì tên hành động đã có chữ **Lưu vào danh sách**. Không gắn `role="button"`, `tabindex` hoặc trình xử lý nhấp chuột riêng lên `<span>` bên trong.

Lưu ý: đặt `<div>`, `<h2>` hoặc `<p>` trực tiếp bên trong `<button>` cũng không đáp ứng mô hình **phrasing content** của nút, dù các phần tử này không phải nút. Muốn có bố cục nhiều khối, hãy đặt nút và nội dung ngoài nút trong một vùng chứa phù hợp.

### 2.3. Các trường hợp khác dễ nhầm

| Cấu trúc | Đúng hay sai? | Lý do |
| --- | --- | --- |
| `<a href="/a"><strong>Đọc</strong></a>` | **Đúng** | `<strong>` chỉ nhấn mạnh văn bản. |
| `<button><span>Mở</span></button>` | **Đúng** | `<span>` không trở thành điều khiển riêng. |
| `<a href="/a"><button>Đi</button></a>` | **Sai** | Liên kết chứa phần tử tương tác. |
| `<button><a href="/a">Đi</a></button>` | **Sai** | Nút chứa liên kết tương tác. |
| `<a href="/a"><a href="/b">B</a></a>` | **Sai** | Liên kết không được có liên kết con. |
| `<button><button>Đóng</button></button>` | **Sai** | Nút không được có nút con. |
| `<label>Email <input name="email"></label>` | **Đúng** | `<label>` có thể bọc **chính** điều khiển được gắn nhãn. |
| `<label><input><button>Gửi</button></label>` | **Sai** | Một nhãn không được chứa thêm phần tử có thể gắn nhãn khác ngoài điều khiển được gắn nhãn của nó. |
| `<form><form>...</form></form>` | **Sai** | Không được lồng phần tử `<form>` trong `<form>`. |

Quy tắc dành riêng cho `<label>` rất quan trọng: **không phải cứ một phần tử tương tác nằm trong phần tử khác là sai**. `<label>` bọc chính `<input>` của nó là mẫu HTML chuẩn, giúp người dùng nhấp vào nhãn để chọn hoặc đặt tiêu điểm vào điều khiển. Phải xét **mô hình nội dung của từng thẻ**, không áp dụng một câu cấm chung cho mọi trường hợp.

Ví dụ biểu mẫu hợp lệ:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
  <a href="/huong-dan-tim-kiem">Hướng dẫn tìm kiếm</a>
</form>
~~~

Trường nhập, nút gửi và liên kết nằm **cùng cấp** trong biểu mẫu; không có nút nào bọc phần tử tương tác khác. Trong biểu mẫu, `<button>` mặc định có thể là nút gửi; hãy viết rõ `type="submit"` khi gửi dữ liệu và `type="button"` khi nút chỉ thao tác giao diện để tránh gửi biểu mẫu ngoài ý muốn.

## 3. Vì sao việc lồng sai gây lỗi thật?

### 3.1. Trình duyệt có thể tạo DOM khác mã nguồn

Ví dụ nguồn không hợp lệ:

~~~html
<a href="/san-pham">
  Sản phẩm
  <a href="/chinh-sach">Chính sách đổi trả</a>
</a>
~~~

Khi phân tích HTML, trình duyệt có quy tắc phục hồi cú pháp. Nó có thể **tự đóng liên kết trước** khi gặp liên kết mới và bỏ qua thẻ đóng dư. Vì thế:

- Nội dung nào thực sự thuộc liên kết có thể khác với điều tác giả dự định.
- CSS chọn phần tử, JavaScript truy xuất DOM và hành vi nhấp có thể cho kết quả bất ngờ.
- Chỉ nhìn thấy trang hiển thị bình thường không chứng minh HTML hợp lệ.

Tương tự, với hai `<button>` lồng nhau, thuật toán phân tích HTML có thể đóng nút trước khi mở nút mới. Với những cặp thẻ tương tác khác, trình duyệt có thể giữ cấu trúc DOM không hợp lệ về nội dung. **Hành vi phục hồi không phải là cách sửa mã nguồn.**

### 3.2. Người dùng bàn phím không có đường tương tác rõ ràng

Người dùng có thể nhấn **Tab** để đi qua các liên kết và nút. Nếu một vùng “nhấp được” bọc thêm một nút, việc nhấn Tab hoặc Enter có thể khiến không rõ thao tác nào sẽ xảy ra, hoặc một trong các điều khiển khó tiếp cận. Một `<span tabindex="0">` trong liên kết có thể làm xuất hiện điểm dừng bàn phím thứ hai trong cùng thao tác, đồng thời vi phạm quy tắc nội dung của `<a>`.

### 3.3. Công cụ đọc màn hình có thể thông báo khó hiểu

Liên kết và nút có **vai trò** (role) và **tên truy cập** (accessible name). Khi nhét điều khiển này vào điều khiển khác, cấu trúc trình bày cho công nghệ hỗ trợ có thể trở nên khó đoán: người dùng khó xác định đang ở thao tác điều hướng hay thao tác hành động. Viết hai phần tử độc lập giúp mỗi điều khiển có tên và mục đích riêng.

### 3.4. Sự kiện nhấp có thể thực hiện hai thao tác

Ví dụ một thẻ bài viết được gắn `onclick` để mở trang, trong khi nút con dùng để lưu:

~~~html
<!-- Tránh mẫu này: vùng cha và nút con cùng xử lý nhấp -->
<div onclick="window.location.href='/bai-viet'">
  <h2>Bài viết</h2>
  <button type="button" onclick="saveArticle()">Lưu</button>
</div>
~~~

Do **event bubbling** (sự kiện nổi bọt), nhấp nút có thể chạy trình xử lý của nút rồi chạy tiếp trình xử lý của vùng cha, dẫn tới điều hướng ngoài ý muốn. `event.stopPropagation()` có thể ngăn sự kiện nổi bọt trong một trường hợp, nhưng không giải quyết toàn bộ vấn đề ngữ nghĩa, bàn phím, vùng nhấp và thứ tự tiêu điểm. Cách thiết kế rõ ràng hơn là để **liên kết và nút độc lập**.

## 4. Thiết kế các mẫu giao diện thường gặp

### 4.1. Thẻ sản phẩm hoặc khóa học có cả “Xem” và “Lưu”

**Sai:** đặt nút lưu bên trong liên kết bao cả thẻ.

~~~html
<a class="course-card" href="/khoa-hoc/html">
  <h2>HTML từ cơ bản</h2>
  <p>Học cấu trúc tài liệu và khả năng truy cập.</p>
  <button type="button">Lưu khóa học</button>
</a>
~~~

**Đúng:** các thao tác cùng cấp bên trong `<article>`.

~~~html
<article class="course-card">
  <h2>
    <a href="/khoa-hoc/html">HTML từ cơ bản</a>
  </h2>
  <p>Học cấu trúc tài liệu và khả năng truy cập.</p>
  <button type="button" id="save-course">Lưu khóa học</button>
  <p id="save-result" role="status"></p>
</article>
~~~

Ở đây:

- Liên kết **HTML từ cơ bản** là điểm điều hướng.
- Nút **Lưu khóa học** là điểm thực hiện hành động.
- `role="status"` cho phép thông báo kết quả thao tác theo cách phù hợp với nhiều công nghệ hỗ trợ khi nội dung được cập nhật.
- Mỗi thành phần có thể được nhận tiêu điểm và kích hoạt riêng.

Nếu muốn thử nút trên trang tĩnh, thêm đoạn mã sau **sau phần HTML trên**. Đây chỉ là mô phỏng thông báo; chưa lưu dữ liệu vào máy chủ hay bộ nhớ trình duyệt:

~~~html
<script>
  const saveButton = document.getElementById("save-course");
  const saveResult = document.getElementById("save-result");

  saveButton.addEventListener("click", () => {
    saveResult.textContent = "Đã ghi nhận yêu cầu lưu khóa học.";
  });
</script>
~~~

Nếu JavaScript không chạy, liên kết vẫn hoạt động bình thường. Khi thiết kế sản phẩm thực tế, một nút quan trọng chỉ hoạt động qua JavaScript cần có phản hồi và xử lý lỗi phù hợp; đừng chỉ vẽ nút mà không cung cấp hành vi.

### 4.2. Khi toàn bộ thẻ là một liên kết

Nếu **chỉ có một thao tác duy nhất: mở trang chi tiết**, việc bọc phần nội dung bằng một `<a>` có thể hợp lệ:

~~~html
<article class="article-card">
  <a class="article-card__link" href="/bai-viet/html">
    <h2>Khám phá HTML</h2>
    <p>Các khái niệm đầu tiên cần nắm.</p>
  </a>
</article>
~~~

~~~css
.article-card__link {
  display: block;
  padding: 1rem;
  border: 1px solid #888;
}

.article-card__link:focus-visible {
  outline: 3px solid #245bc2;
  outline-offset: 3px;
}
~~~

CSS làm **vùng liên kết** rộng hơn và cho thấy tiêu điểm bàn phím; không cần đặt `onclick` trên `<article>`. Sau này nếu thêm nút lưu, hãy chuyển sang bố cục **các thao tác cùng cấp** như phần 4.1.

### 4.3. Hàng thao tác: điều hướng, mở hộp thoại và xóa

Ví dụ hợp lệ:

~~~html
<nav aria-label="Thao tác tài liệu">
  <a href="/tai-lieu">Quay về danh sách</a>
</nav>

<div class="actions">
  <button type="button" id="open-dialog">Xem tùy chọn</button>
  <button type="button" id="remove-item">Xóa mục</button>
</div>
~~~

Hai nút có mục đích riêng. Trong ứng dụng thực tế, chúng cần được gắn hành vi xử lý tương ứng, và thao tác xóa có thể cần cơ chế xác nhận khi phù hợp. `<nav>` dùng cho nhóm điều hướng; nhóm các nút tác vụ không nhất thiết phải đặt trong `<nav>`.

### 4.4. Nhãn và điều khiển của biểu mẫu

**Sai:** nhét cả nút gửi vào nhãn của ô nhập.

~~~html
<label>
  Email
  <input type="email" name="email">
  <button type="submit">Đăng ký</button>
</label>
~~~

**Đúng:** nhãn chỉ gắn với một điều khiển; nút nằm ngoài nhãn.

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Có thể bọc `<input>` trong `<label>` nếu muốn liên kết ngầm, nhưng không đặt thêm một phần tử có thể gắn nhãn khác bên trong cùng nhãn. Cũng không đặt một `<form>` khác vào trong `<form>`.

## 5. Có thể khắc phục bằng CSS, ARIA hoặc JavaScript không?

**Không thể sửa quy tắc lồng thẻ chỉ bằng việc thay đổi giao diện.**

- `pointer-events: none` có thể ảnh hưởng đến nhấp chuột, nhưng không biến cấu trúc HTML sai thành đúng và không tự giải quyết bàn phím hay công nghệ hỗ trợ.
- `tabindex="-1"` không làm cho phần tử con có khai báo `tabindex` trở nên hợp lệ bên trong `<a>` hoặc `<button>`.
- `role="button"` trên `<span>` không tạo đầy đủ hành vi của nút gốc; nếu dùng một phần tử tùy biến, bạn còn phải xử lý tiêu điểm, bàn phím, trạng thái và tên truy cập. Phần tử gốc `<button>` thường là lựa chọn đơn giản, tin cậy hơn.
- `event.stopPropagation()` chỉ can thiệp luồng sự kiện; không thay đổi mô hình nội dung HTML.
- `aria-label` có thể cung cấp tên truy cập cho một nút chỉ có biểu tượng, nhưng không hợp thức hóa việc lồng nút vào liên kết hoặc ngược lại.

Hãy sửa cấu trúc **ngay từ HTML nguồn**. Dùng CSS để bố trí các nút và liên kết cạnh nhau nếu giao diện yêu cầu chúng ở gần nhau.

## 6. Tự kiểm tra bằng trình duyệt

### 6.1. So sánh mã nguồn với DOM

1. Tạo `index.html` với một ví dụ sai từ phần 2.1 hoặc 2.2 và mở trong trình duyệt.
2. Mở **View Page Source / Xem nguồn trang** để xem nội dung HTML gốc.
3. Mở **DevTools → Elements / Inspector**, tìm phần tử `<a>` hoặc `<button>` và quan sát cây DOM.
4. So sánh xem thẻ con có còn nằm trong thẻ cha như bạn viết hay không.
5. Thay bằng ví dụ đúng, lưu và tải lại.

Không phải mọi lỗi lồng thẻ đều được trình duyệt tự sửa theo cùng một cách. Vì vậy, **mã nguồn + DOM + trình kiểm tra HTML** cung cấp góc nhìn đầy đủ hơn bất kỳ một cách kiểm tra đơn lẻ nào.

### 6.2. Thử với bàn phím

Trong trang có cả liên kết và nút độc lập:

1. Nhấn **Tab** để chuyển tiêu điểm; theo thứ tự bình thường, mỗi liên kết hoặc nút hoạt động là một điểm dừng riêng.
2. Khi liên kết được chọn, nhấn **Enter** để điều hướng.
3. Khi nút được chọn, nhấn **Enter hoặc Space** để kích hoạt hành động.
4. Quan sát khung viền hoặc dấu hiệu tiêu điểm; nếu CSS làm mất dấu hiệu này, người dùng bàn phím sẽ khó biết mình đang ở đâu.

Trước khi bấm Enter trên liên kết, bạn có thể xem địa chỉ đích trên thanh trạng thái hoặc dùng một URL thử nghiệm phù hợp để tránh rời mất trang đang kiểm tra.

### 6.3. Rà soát nhanh trong Console

Mở DevTools → **Console**, chạy:

~~~js
const suspicious = document.querySelectorAll(
  "a a, a button, a input, a select, a textarea, a [tabindex], " +
  "button a[href], button button, button input, " +
  "button select, button textarea, button [tabindex]"
);

console.log("Các phần tử cần xem lại:", suspicious.length);
console.log([...suspicious].map((node) => node.outerHTML.slice(0, 180)));
~~~

Đây là **bộ lọc gợi ý**, không phải trình xác thực HTML hoàn chỉnh: nó chưa bao quát mọi loại phần tử tương tác, và không phát hiện được trường hợp trình duyệt đã tự tách các thẻ lồng sai khi parse. Nếu kết quả là `0`, bạn **không thể kết luận** mã nguồn hoàn toàn hợp lệ. Hãy xem lại HTML nguồn, kiểm tra thao tác bàn phím và dùng **HTML validator** khi cần xác minh cú pháp toàn diện.

### 6.4. Thử khi tài nguyên tải lỗi

Một liên kết điều hướng thực sự có `href` và nút gửi biểu mẫu thực sự có `type="submit"`, `action`, `method` sẽ dựa trên khả năng sẵn có của trình duyệt thay vì buộc mọi thao tác phải qua JavaScript. Khi mạng chậm hoặc JavaScript bị lỗi, cấu trúc có ngữ nghĩa giúp phần nội dung và những tương tác HTML gốc vẫn có cơ hội hoạt động. Riêng những nút hành động được lập trình hoàn toàn bằng JavaScript cần có cơ chế dự phòng phù hợp với yêu cầu sản phẩm.

## 7. Bài tập thực hành

### Bài 1: Sửa thẻ bài viết

Đoạn mã sau có hai hành vi: mở bài viết và đánh dấu yêu thích.

~~~html
<a href="/bai-viet/42" class="card">
  <h2>Tìm hiểu DOM</h2>
  <p>Học cách trình duyệt tạo cây tài liệu.</p>
  <button type="button">Yêu thích</button>
</a>
~~~

**Yêu cầu:** Viết lại bằng `<article>` để phần tiêu đề điều hướng tới `/bai-viet/42`, nút **Yêu thích** độc lập với liên kết và đoạn mô tả vẫn dễ đọc.

### Bài 2: Phát hiện lỗi bàn phím và cú pháp

~~~html
<button type="button">
  Tìm bài học
  <span tabindex="0">Mở bộ lọc</span>
</button>
~~~

**Yêu cầu:** Giải thích vì sao `tabindex="0"` ở `<span>` là không phù hợp. Tách thành hai nút nếu đây thực sự là **hai hành động**; nếu chỉ có một hành động, giữ một nút và bỏ `tabindex` ở `<span>`.

### Bài 3: Kiểm tra biểu mẫu

~~~html
<form action="/tim" method="get">
  <label>
    Từ khóa
    <input type="search" name="q">
    <button>Tìm</button>
  </label>
</form>
~~~

**Yêu cầu:** Sửa nhãn để ô nhập và nút gửi là các phần tử phù hợp, thêm `type="submit"` rõ ràng và kiểm tra bằng Tab/Enter.

### Bài 4: Kiểm tra nguồn và DOM

Tạo thử hai liên kết `<a>` lồng nhau, rồi so sánh View Page Source với Elements. Ghi lại quan sát: phần tử nào được trình duyệt tự đóng, và vì sao không thể dựa vào việc giao diện vẫn hiển thị để khẳng định HTML đúng?

### Tự đối chiếu

**Bài 1:**

~~~html
<article class="card">
  <h2><a href="/bai-viet/42">Tìm hiểu DOM</a></h2>
  <p>Học cách trình duyệt tạo cây tài liệu.</p>
  <button type="button">Yêu thích</button>
</article>
~~~

Nút cần có xử lý khi được kích hoạt trong ứng dụng thực tế; đoạn HTML trên minh họa **cấu trúc đúng**.

**Bài 2:** `<span tabindex="0">` tạo điểm nhận tiêu điểm riêng bên trong một nút, vi phạm mô hình nội dung. Nếu là hai hành động:

~~~html
<button type="button">Tìm bài học</button>
<button type="button">Mở bộ lọc</button>
~~~

**Bài 3:**

~~~html
<form action="/tim" method="get">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" type="search" name="q">
  <button type="submit">Tìm</button>
</form>
~~~

**Bài 4:** Trình duyệt có thể tự đóng liên kết thứ nhất khi mở liên kết thứ hai; điều quan trọng là biết **nguồn sai khác DOM** và sửa mã nguồn. Kết quả DOM cụ thể có thể phụ thuộc vào cấu trúc toàn trang và thuật toán phân tích.

## 8. Danh sách kiểm tra trước khi hoàn thành giao diện

- [ ] Mỗi liên kết có `href` dẫn đến một đích điều hướng có ý nghĩa.
- [ ] Mỗi nút có mục đích hành động rõ ràng; `type="button"` hoặc `type="submit"` được chỉ định theo ngữ cảnh.
- [ ] Không có `<a>` trong `<a>`, `<button>` trong `<button>` hoặc `<a>` và `<button>` lồng nhau.
- [ ] Bên trong `<a>` và `<button>` không có điều khiển tương tác khác hay phần tử khai báo `tabindex`.
- [ ] Nội dung của `<button>` chỉ dùng các phần tử nội dung trong dòng phù hợp.
- [ ] Nhãn của biểu mẫu chỉ gắn với điều khiển cần gắn nhãn; không có `<form>` lồng trong `<form>`.
- [ ] Các thao tác trên cùng một thẻ được tổ chức độc lập, có tên dễ hiểu và thứ tự Tab hợp lý.
- [ ] Đã kiểm tra cả HTML nguồn, DOM trong DevTools và hành vi bằng bàn phím.

**Điều cần nhớ:** “Nhìn giống nút” không quyết định loại thẻ. Hãy dùng liên kết cho điều hướng, nút cho hành động và chọn cấu trúc cha – con theo mô hình nội dung của HTML. Cách làm này giúp DOM nhất quán, giảm xung đột sự kiện và hỗ trợ tốt hơn cho người dùng bàn phím, công nghệ hỗ trợ cũng như các tình huống tải trang không hoàn hảo.
