# Thiết kế biểu mẫu hoạt động cơ bản khi không có JavaScript

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **luồng gửi biểu mẫu HTML gốc**: người dùng nhập dữ liệu, trình duyệt kiểm tra các ràng buộc cơ bản, tạo yêu cầu HTTP và nhận phản hồi từ máy chủ.
- Viết biểu mẫu dùng `<form>` với `action`, `method`, các điều khiển có `name`, nhãn `<label>` và nút `type="submit"` mà **không cần JavaScript** để gửi dữ liệu.
- Chọn `GET` cho thao tác tra cứu thích hợp và `POST` cho thao tác gửi/lưu dữ liệu; phân biệt `action`, URL, query string và dữ liệu trong thân yêu cầu.
- Dùng `required`, các kiểu `input`, `minlength`, `maxlength`, `min`, `max` và các ràng buộc HTML phù hợp để hỗ trợ kiểm tra đầu vào, đồng thời hiểu rằng **máy chủ luôn phải kiểm tra lại**.
- Tổ chức trường nhập dễ tiếp cận bằng `<label>`, `<fieldset>`, `<legend>`, văn bản hướng dẫn và thông báo lỗi có liên kết rõ với trường.
- Giữ được **trạng thái và phản hồi dễ hiểu** sau khi gửi biểu mẫu mà không cần JavaScript: trang kết quả, thông báo lỗi, hiển thị lại giá trị được phép và liên kết quay lại.
- Đánh giá biểu mẫu khi CSS/JavaScript bị chặn, mạng chậm hoặc máy chủ trả lỗi; bổ sung JavaScript chỉ như **lớp tăng cường**, không phải điều kiện duy nhất để thao tác cơ bản hoạt động.

Đây là bài thuộc chương **Nền tảng biểu mẫu** trong module **WEB_HTML**. Module tập trung xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, bao gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu thành DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc gặp lỗi. Đối với biểu mẫu, mục tiêu là thiết kế **chức năng gửi và nhận phản hồi bằng khả năng gốc của HTML và HTTP**, sau đó mới cân nhắc tăng cường trải nghiệm.

## 1. Nguyên tắc: HTML làm phần cốt lõi, JavaScript là tùy chọn

Một biểu mẫu HTML có thể gửi dữ liệu mà không cần tác giả tự viết sự kiện `onclick`, `onsubmit` hoặc gọi `fetch()`:

~~~html
<form action="/tim-kiem" method="get">
  <label for="search-term">Từ khóa</label>
  <input id="search-term" name="q" type="search" required>

  <button type="submit">Tìm kiếm</button>
</form>
~~~

Khi người dùng nhập `HTML` và nhấn **Tìm kiếm**, trình duyệt có thể gửi yêu cầu đến:

~~~text
GET /tim-kiem?q=HTML
~~~

URL thực tế phụ thuộc vào địa chỉ website, giá trị nhập, cách mã hóa và các trường được gửi. Không cần JavaScript để trình duyệt thực hiện **gửi biểu mẫu gốc**.

Tuy nhiên, đây mới là **phía trình duyệt**. Máy chủ phải có route `/tim-kiem` nhận tham số `q`, xử lý truy vấn và trả về trang kết quả. Nếu không triển khai route này, biểu mẫu vẫn có cú pháp HTML đúng nhưng có thể dẫn đến `404 Not Found` hoặc kết quả không mong muốn.

### Luồng hoạt động không cần JavaScript

~~~text
Tài liệu HTML được tải
          │
          ▼
Trình duyệt phân tích <form>, <label>, <input>, <button> thành DOM
          │
          ▼
Người dùng nhập dữ liệu và kích hoạt nút gửi
          │
          ▼
Kiểm tra ràng buộc HTML nếu áp dụng
          │
          ├── Không hợp lệ → trình duyệt báo và giữ người dùng ở biểu mẫu
          │
          └── Hợp lệ → trình duyệt thu thập các trường được gửi
                         │
                         ▼
                    Tạo yêu cầu HTTP
                         │
                         ▼
                  Máy chủ nhận yêu cầu
                         │
                         ├── Kiểm tra dữ liệu, quyền truy cập và bảo mật
                         ├── Xử lý yêu cầu hoặc trả lỗi
                         └── Trả HTML / chuyển hướng / phản hồi phù hợp
                                          │
                                          ▼
                            Trình duyệt hiển thị trang kết quả
~~~

Điểm cốt lõi: **HTML biểu diễn cấu trúc và thao tác gửi**, còn **máy chủ quyết định dữ liệu có hợp lệ, được phép và xử lý thành công hay không**. JavaScript có thể giúp kiểm tra tức thời, gợi ý, xem trước hoặc cập nhật nội dung mà không tải lại trang, nhưng không nên là thành phần duy nhất giữ chức năng gửi cơ bản.

### Những điều không cần JavaScript

- Nhập văn bản, email, số, chọn một mục từ `<select>` hoặc đánh dấu checkbox.
- Gắn nhãn trường thông qua `<label>`.
- Nhóm các lựa chọn bằng `<fieldset>` và `<legend>`.
- Kiểm tra một số ràng buộc có sẵn trước khi gửi.
- Gửi biểu mẫu bằng nút `type="submit"` hoặc bằng phím Enter trong ngữ cảnh phù hợp.
- Gửi bằng `GET`/`POST` và hiển thị trang HTML mà máy chủ trả về.
- Mở liên kết quay lại, trang trợ giúp hoặc trang kết quả.

**Không tự động có:** cơ sở dữ liệu, gửi email thông báo, xác thực tài khoản, xử lý thanh toán, CSRF protection, lưu dữ liệu hoặc trang lỗi cụ thể. Các khả năng đó cần backend hay hạ tầng tương ứng.

## 2. Bộ khung một biểu mẫu HTML đúng nghĩa

~~~html
<form action="/lien-he" method="post">
  <div>
    <label for="contact-name">Họ và tên</label>
    <input
      id="contact-name"
      name="full_name"
      type="text"
      autocomplete="name"
      required>
  </div>

  <div>
    <label for="contact-email">Email liên hệ</label>
    <input
      id="contact-email"
      name="email"
      type="email"
      autocomplete="email"
      required>
  </div>

  <div>
    <label for="contact-message">Nội dung</label>
    <textarea
      id="contact-message"
      name="message"
      rows="5"
      required></textarea>
  </div>

  <button type="submit">Gửi liên hệ</button>
</form>
~~~

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò trong luồng gửi | Nếu thiếu hoặc sai |
| --- | --- | --- |
| `<form>` | Xác định nhóm điều khiển và cơ chế gửi. | Các trường rời rạc không tự tạo yêu cầu gửi chung. |
| `action` | URL đích nhận yêu cầu. | Bỏ trống/không khai báo thường dùng URL của tài liệu hiện tại; dễ gửi nhầm route nếu không có chủ đích. |
| `method` | Phương thức gửi, phổ biến là `get` hoặc `post`. | Nếu bỏ, mặc định là `get`; có thể khiến dữ liệu xuất hiện trên URL. |
| `<label for="...">` | Tên điều khiển cho người nhìn thấy và công nghệ hỗ trợ. | Trường khó nhận biết mục đích, nhất là với trình đọc màn hình. |
| `id` | Định danh để nhãn và thành phần khác tham chiếu. | `for` không trùng ID sẽ không gắn đúng nhãn; ID phải duy nhất. |
| **`name`** | Tên khóa được gửi kèm giá trị điều khiển. | Trường thường **không được gửi** nếu thiếu `name`, dù đã có `id`. |
| `type` | Kiểu dữ liệu/giao diện và một số cách kiểm tra mặc định. | `type="text"` thường là dạng nhập văn bản cơ bản. |
| `required` | Yêu cầu có giá trị hợp lệ để gửi trong ngữ cảnh áp dụng. | Nếu không có, trường có thể được bỏ qua. |
| `<button type="submit">` | Kích hoạt hành vi gửi gốc của trình duyệt. | Nút `type="button"` không tự gửi; nút mặc định trong form có thể là submit. |

**`id` và `name` không thay thế nhau.** `id` kết nối nhãn, CSS hoặc API DOM; `name` là tên trường trong tập dữ liệu gửi. Một `<input id="email" type="email">` vẫn có thể có nhãn đúng nhưng không gửi giá trị khi thiếu `name`.

### Vì sao cần `<label>`?

~~~html
<!-- Chưa tốt: chỉ dùng placeholder -->
<input type="email" name="email" placeholder="Nhập email">
~~~

`placeholder` là lời gợi ý, **không thay thế nhãn**: nó có thể biến mất khi người dùng nhập, thường có độ tương phản thấp và không cho biết trạng thái bắt buộc hoặc định dạng một cách ổn định.

Sửa:

~~~html
<label for="subscribe-email">Địa chỉ email</label>
<input
  id="subscribe-email"
  name="email"
  type="email"
  placeholder="ten@example.com"
  autocomplete="email"
  required>
~~~

Nhãn có văn bản hiển thị giúp người dùng biết trường cần điền gì. Khi nhấp vào `<label>` liên kết với trường nhập, trình duyệt thường chuyển focus đến điều khiển tương ứng; công nghệ hỗ trợ có thể sử dụng quan hệ ấy để công bố tên trường.

Một cách khác là **bọc điều khiển bên trong nhãn**:

~~~html
<label>
  Địa chỉ email
  <input type="email" name="email" required>
</label>
~~~

Cả hai cách đều hợp lệ khi sử dụng đúng. Với biểu mẫu nhiều trường, `for` và `id` thường dễ quản lý hơn, miễn là mọi ID duy nhất.

## 3. Chọn `GET` hay `POST` dựa vào mục đích

### 3.1. `GET` cho tra cứu và điều hướng không làm thay đổi trạng thái đáng kể

~~~html
<form action="/tim-kiem" method="get" role="search">
  <label for="query">Tìm bài học</label>
  <input
    id="query"
    name="q"
    type="search"
    minlength="2"
    required>
  <button type="submit">Tìm</button>
</form>
~~~

Ví dụ người dùng nhập “HTML cơ bản”, trình duyệt có thể điều hướng đến URL tương tự:

~~~text
https://example.org/tim-kiem?q=HTML+c%C6%A1+b%E1%BA%A3n
~~~

`GET` là lựa chọn phù hợp cho thao tác **tra cứu/đọc**: tham số trên URL có thể được sao chép, lưu dấu trang hoặc chia sẻ. Việc có thể dùng lại URL là lợi ích quan trọng với kết quả tìm kiếm, bộ lọc không làm thay đổi dữ liệu và trang danh mục.

**Không dùng GET để gửi mật khẩu hoặc thông tin nhạy cảm.** Dữ liệu trên URL có thể xuất hiện trong lịch sử duyệt, nhật ký máy chủ, các hệ thống giám sát và một số ngữ cảnh chia sẻ/referrer. Cũng không nên dùng GET cho thao tác **xóa hoặc thay đổi dữ liệu máy chủ**, bởi URL có thể bị gọi lại, thu thập hoặc mở ngoài ý muốn.

### 3.2. `POST` cho yêu cầu gửi/lưu dữ liệu

~~~html
<form action="/dang-ky" method="post">
  <label for="signup-email">Email</label>
  <input
    id="signup-email"
    name="email"
    type="email"
    required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Với một biểu mẫu POST thông thường, trình duyệt gửi dữ liệu trong **phần thân yêu cầu** thay vì đưa toàn bộ giá trị trường lên URL. Mặc định với `POST` thông thường, kiểu mã hóa thường là `application/x-www-form-urlencoded`.

Điều này **không đồng nghĩa POST tự bảo mật dữ liệu**. Cần dùng HTTPS, xác thực và ủy quyền thích hợp; máy chủ phải xác minh dữ liệu, chống gửi giả mạo khi áp dụng, giới hạn yêu cầu, xử lý thông tin cá nhân và lưu trữ phù hợp.

### 3.3. Bảng chọn phương thức

| Nhu cầu | Phương thức thường chọn | Lý do |
| --- | --- | --- |
| Tìm bài học theo từ khóa | `GET` | URL kết quả dễ chia sẻ, không thay đổi dữ liệu. |
| Lọc sản phẩm theo danh mục | `GET` | Bộ lọc thể hiện trên query string. |
| Gửi phản hồi, đăng ký nhận tài liệu | `POST` | Yêu cầu tạo/gửi dữ liệu cho backend. |
| Cập nhật hồ sơ | `POST` trong HTML gốc, backend xử lý tương ứng | Biểu mẫu HTML nguyên bản hỗ trợ `GET` và `POST` cho HTTP; các phương thức khác cần kiến trúc bổ sung. |
| Xóa một mục | `POST` tới endpoint xử lý hành động, có xác thực/CSRF phù hợp | Tránh dùng GET cho thao tác thay đổi hoặc xóa. |
| Tải tệp lên | `POST` với `enctype="multipart/form-data"` | Truyền nội dung tệp đúng cách. |

HTML có thêm `method="dialog"` khi biểu mẫu nằm trong `<dialog>`: nó dùng để đóng dialog và xử lý giá trị trả về theo cơ chế dialog, **không phải một yêu cầu HTTP gửi lên máy chủ**. Trong bài này, khi nói biểu mẫu hoạt động với backend, chúng ta tập trung vào `GET` và `POST`.

### 3.4. `action` nên trỏ tới đâu?

`action="/dang-ky"` trỏ tới đường dẫn gốc của cùng origin với trang. `action="dang-ky"` là URL tương đối, được phân giải theo URL cơ sở của tài liệu; `action="https://api.example.net/nhan"` là URL tuyệt đối tới origin khác. Một form gửi qua điều hướng tài liệu thông thường không giống `fetch()` và không tự có cơ chế CORS của fetch; nhưng máy chủ đích vẫn cần hỗ trợ phương thức, nội dung gửi, xác thực, HTTPS và chính sách của hệ thống.

Khi không khai báo `action` hoặc dùng giá trị rỗng, trình duyệt thường gửi về URL tài liệu hiện tại. Điều này có thể hữu ích với trang server-rendered xử lý cả `GET` và `POST` trên cùng route, nhưng **đừng phụ thuộc vào mặc định khi chưa biết backend xử lý URL nào**.

## 4. Trường nào thực sự được gửi? Khái niệm “successful controls”

Khi gửi biểu mẫu, trình duyệt không gửi nguyên cây DOM. Nó xây dựng **tập cặp tên – giá trị** từ các điều khiển đủ điều kiện. Đây là nguyên nhân phổ biến khiến tác giả thấy dữ liệu trên màn hình nhưng backend không nhận.

Ví dụ:

~~~html
<form action="/loc" method="get">
  <label for="category">Danh mục</label>
  <select id="category" name="category">
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </select>

  <label>
    <input type="checkbox" name="has_exercises" value="yes">
    Có bài tập
  </label>

  <button type="submit">Lọc</button>
</form>
~~~

Nếu người dùng chọn HTML và đánh dấu checkbox, yêu cầu có thể có query:

~~~text
/loc?category=html&has_exercises=yes
~~~

Nếu checkbox **không được chọn**, cặp `has_exercises=yes` thường **không được gửi**. Điều đó khác với việc được gửi giá trị `false`. Máy chủ phải hiểu rõ quy ước này.

### Quy tắc thực hành với các loại điều khiển

| Điều khiển/trạng thái | Có thể được gửi? | Ghi nhớ |
| --- | --- | --- |
| `<input name="email" value="...">` | Có nếu đủ điều kiện và không bị vô hiệu hóa. | `name` quyết định tên khóa. |
| `<input id="email">` không `name` | Thường không. | `id` không thay `name`. |
| `<input disabled name="code">` | Không. | `disabled` làm trường không được gửi và không nhận focus thông thường. |
| `<input readonly name="code">` | Có thể có, nếu đủ điều kiện. | `readonly` ngăn sửa trực tiếp cho các kiểu áp dụng, không thay bảo mật server. |
| Checkbox/radio không chọn | Không. | Máy chủ phải xử lý trường vắng mặt. |
| Checkbox/radio được chọn và có `name` | Có. | Dùng `value` rõ ràng; nếu thiếu thường dùng mặc định `on`. |
| `<select name="topic">` | Có giá trị option được chọn. | Gửi `value` của `<option>`, không nhất thiết chữ hiển thị. |
| `<textarea name="note">` | Gửi nội dung hiện tại. | `<textarea>` không có thuộc tính `value` trong HTML nguồn; nội dung mặc định nằm giữa hai thẻ. |
| Nút `type="submit"` có `name` | Chỉ submitter được kích hoạt có thể góp cặp tên–giá trị. | Nhiều nút gửi có thể thể hiện các hành động khác nhau. |
| `<input type="hidden">` có `name` | Có thể được gửi. | Người dùng có thể sửa bằng DevTools; không đáng tin về bảo mật. |

### Checkbox, radio và ý nghĩa nhóm

Một nhóm **radio** đại diện cho một lựa chọn duy nhất khi chúng chia sẻ cùng `name`:

~~~html
<fieldset>
  <legend>Hình thức nhận tài liệu</legend>

  <label>
    <input
      type="radio"
      name="format"
      value="pdf"
      checked
      required>
    PDF
  </label>

  <label>
    <input
      type="radio"
      name="format"
      value="html">
    HTML trực tuyến
  </label>
</fieldset>
~~~

Khi chọn PDF, trình duyệt gửi `format=pdf`. Nếu chọn HTML trực tuyến, gửi `format=html`. `checked` là trạng thái mặc định, không có nghĩa người dùng không thể đổi.

Một nhóm **checkbox** có thể gửi nhiều cặp cùng tên:

~~~html
<fieldset>
  <legend>Chủ đề quan tâm</legend>

  <label>
    <input type="checkbox" name="topics" value="html">
    HTML
  </label>

  <label>
    <input type="checkbox" name="topics" value="css">
    CSS
  </label>

  <label>
    <input type="checkbox" name="topics" value="accessibility">
    Khả năng tiếp cận
  </label>
</fieldset>
~~~

Nếu chọn HTML và CSS, tập dữ liệu gửi có thể gồm hai cặp `topics=html` và `topics=css`. Backend cần phân tích **nhiều giá trị của cùng một tên**, không vô tình chỉ giữ giá trị cuối.

Không dùng `name` giống nhau cho các trường độc lập nếu backend không mong đợi nhiều giá trị; đừng nhầm `name` nhóm radio với `id` riêng của từng radio khi dùng `for`.

## 5. Nhãn, nhóm, hướng dẫn và thứ tự đọc dễ tiếp cận

### 5.1. `<fieldset>` và `<legend>` cho nhóm lựa chọn

Nếu trang hỏi “Bạn muốn nhận định dạng nào?”, thông tin này là **tên của cả nhóm**, không phải tên riêng của từng radio. `<fieldset>`/`<legend>` diễn đạt đúng:

~~~html
<fieldset>
  <legend>Bạn muốn nhận tài liệu ở định dạng nào?</legend>

  <label for="format-pdf">
    <input
      id="format-pdf"
      type="radio"
      name="format"
      value="pdf"
      required>
    PDF
  </label>

  <label for="format-html">
    <input
      id="format-html"
      type="radio"
      name="format"
      value="html">
    Trang HTML
  </label>
</fieldset>
~~~

Trong trường hợp này, `legend` cho biết câu hỏi chung và từng `label` cho biết lựa chọn riêng. Trình đọc màn hình có thể công bố nhóm và lựa chọn theo cấu trúc; không cần thay toàn bộ bằng `<div>` và một chuỗi `aria-label`.

### 5.2. Kết nối hướng dẫn và lỗi với trường

Một nhãn nói **trường gì**, còn mô tả có thể nói **nhập thế nào**:

~~~html
<div>
  <label for="display-name">Tên hiển thị</label>
  <p id="name-help">Từ 3 đến 30 ký tự.</p>
  <input
    id="display-name"
    name="display_name"
    type="text"
    minlength="3"
    maxlength="30"
    aria-describedby="name-help"
    required>
</div>
~~~

`aria-describedby` tham chiếu ID của văn bản hướng dẫn và cho phép công nghệ hỗ trợ dùng mô tả ấy. Đây là **bổ sung** cho `<label>`, không thay tên trường.

Nếu phản hồi từ máy chủ báo lỗi ở trường, có thể dùng thêm ID của thông báo lỗi:

~~~html
<div>
  <label for="email-error-example">Email</label>
  <p id="email-help">Nhập địa chỉ để nhận tài liệu.</p>
  <p id="email-error">Email đã được đăng ký. Hãy dùng địa chỉ khác.</p>
  <input
    id="email-error-example"
    name="email"
    type="email"
    value="minh@example.org"
    aria-invalid="true"
    aria-describedby="email-help email-error"
    required>
</div>
~~~

Đây là **trạng thái được server render sau khi xác thực nghiệp vụ thất bại**. Khi biểu mẫu ban đầu chưa có lỗi, **không nên đánh dấu mọi trường bằng `aria-invalid="true"`**. Máy chủ cần xuất ra nội dung lỗi chính xác, liên kết với trường và hiển thị khi cần; không chỉ tạo văn bản “Có lỗi” ở đầu trang rồi để người dùng tự đoán vị trí.

### 5.3. Thứ tự DOM có ý nghĩa hơn bố cục đẹp

Với người dùng chỉ dùng bàn phím, thứ tự Tab của điều khiển thường liên quan tới **thứ tự DOM**, không phải thứ tự hiển thị do CSS Grid/Flexbox sắp xếp. Viết các nhóm câu hỏi theo trình tự tự nhiên, tránh dùng `tabindex` dương để ép thứ tự thủ công.

Ví dụ thứ tự có ý nghĩa: tiêu đề → mục đích → tên → email → lựa chọn → xác nhận → nút gửi. CSS có thể biến các trường thành hai cột, nhưng khi CSS không tải, người đọc vẫn nên gặp đúng mạch ấy.

### 5.4. Không đặt biểu mẫu lồng trong biểu mẫu

HTML không cho phép lồng một `<form>` trực tiếp trong `<form>` khác. Trình duyệt có thể xử lý HTML sai cấu trúc theo cách khác tác giả tưởng, dẫn tới trường gửi về biểu mẫu không mong muốn. Nếu trang có nhiều thao tác khác nhau, dùng **các form riêng** hoặc tổ chức các trường và nút gửi trong một form rõ ràng.

## 6. Kiểm tra đầu vào bằng khả năng gốc của HTML

Các ràng buộc HTML giúp người dùng phát hiện một số lỗi **trước khi gửi** mà không cần JavaScript. Đây gọi là **constraint validation**.

| Thuộc tính/kiểu | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| `required` | Bắt buộc có giá trị hợp lệ đối với kiểu điều khiển áp dụng. | `<input name="email" required>` |
| `type="email"` | Hỗ trợ nhập và kiểm tra định dạng email cơ bản. | `<input type="email" name="email">` |
| `type="url"` | Hỗ trợ kiểm tra cú pháp URL. | `<input type="url" name="website">` |
| `type="number"` | Điều khiển số, có thể kết hợp các ràng buộc. | `<input type="number" min="1" max="20">` |
| `min` / `max` | Giới hạn giá trị tối thiểu/tối đa cho kiểu phù hợp. | `<input type="number" min="1" max="10">` |
| `step` | Quy định bước/giá trị hợp lệ đối với kiểu số hoặc ngày giờ phù hợp. | `<input type="number" min="0" step="0.5">` |
| `minlength` / `maxlength` | Giới hạn độ dài ký tự đối với trường văn bản áp dụng. | `<textarea minlength="10" maxlength="500">` |
| `pattern` | Đặt quy tắc regex cho một số kiểu nhập văn bản. | `<input type="text" pattern="[0-9]{6}">` |
| `multiple` | Cho phép nhiều giá trị trong những kiểu hỗ trợ. | `<input type="email" multiple>` |
| `accept` | Gợi ý loại tệp được chọn trên `type="file"`. | `<input type="file" accept=".pdf,application/pdf">` |

Ví dụ trường số lượng:

~~~html
<label for="lesson-count">Số bài muốn nhận</label>
<input
  id="lesson-count"
  name="lesson_count"
  type="number"
  min="1"
  max="20"
  step="1"
  required>
~~~

Khi người dùng nhập `0` hoặc `25`, trình duyệt hỗ trợ constraint validation thường ngăn gửi và thông báo rằng giá trị không nằm trong khoảng cho phép.

Nhưng **giới hạn HTML không phải ranh giới bảo mật**: người dùng có thể sửa DOM, tạo yêu cầu HTTP trực tiếp, tắt validation hoặc dùng một khách HTTP khác. Máy chủ phải tự xác nhận `lesson_count` là số nguyên nằm trong khoảng 1–20, không chỉ tin `min` và `max`.

### 6.1. Kiểu `email` không chứng minh hộp thư tồn tại

~~~html
<label for="newsletter-email">Email nhận bản tin</label>
<input
  id="newsletter-email"
  name="email"
  type="email"
  autocomplete="email"
  required>
~~~

`type="email"` giúp nhận biết một số lỗi cú pháp như không giống địa chỉ email hợp lệ. Nó **không** chứng minh tên miền nhận thư hoạt động, người nhập sở hữu hộp thư hoặc địa chỉ chưa bị khóa.

Tương tự, `type="url"` không thử rằng URL có phản hồi HTTP 200, và `accept=".pdf"` không chứng minh tệp tải lên thật sự là PDF hợp lệ.

### 6.2. Khi dùng `pattern`

Ví dụ mã gồm đúng sáu chữ số ASCII:

~~~html
<label for="access-code">Mã truy cập 6 chữ số</label>
<p id="access-code-help">Chỉ dùng các chữ số 0–9.</p>
<input
  id="access-code"
  name="access_code"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  aria-describedby="access-code-help"
  required>
~~~

`pattern` hỗ trợ kiểm tra mẫu cho các kiểu điều khiển phù hợp. Với HTML hiện đại, mẫu được áp dụng cho **toàn bộ giá trị** của trường khi kiểm tra pattern; không cần tự thêm ký tự bắt đầu/kết thúc chuỗi chỉ để đạt yêu cầu “đúng sáu chữ số”. `inputmode="numeric"` là gợi ý bàn phím, không tự giới hạn giá trị nhập.

Đừng dùng mẫu regex quá chặt cho tên người, địa chỉ, số điện thoại quốc tế hoặc email nếu không có lý do nghiệp vụ rõ ràng. Một biểu mẫu kiểm tra “quá thông minh” có thể từ chối dữ liệu hợp lệ của người dùng thật.

### 6.3. Vai trò của `novalidate` và `formnovalidate`

~~~html
<form action="/dang-ky" method="post" novalidate>
  <!-- Các trường -->
</form>
~~~

`novalidate` là thuộc tính boolean **bỏ qua kiểm tra ràng buộc tương tác của trình duyệt khi gửi form**; nó không làm dữ liệu được coi là hợp lệ ở máy chủ. Khi xây biểu mẫu cần hoạt động không JS, **đừng thêm `novalidate` theo thói quen** nếu bạn muốn tận dụng validation gốc.

Với nhiều nút gửi, `formnovalidate` trên một submitter có thể bỏ qua validation khi gửi bằng nút đó, chẳng hạn nút “Lưu bản nháp”:

~~~html
<form action="/bai-viet" method="post">
  <label for="post-title">Tiêu đề</label>
  <input id="post-title" name="title" required>

  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>

  <button
    type="submit"
    name="intent"
    value="draft"
    formnovalidate>
    Lưu bản nháp
  </button>
</form>
~~~

Ví dụ này yêu cầu backend phân biệt `intent=publish` và `intent=draft`, đồng thời tự kiểm tra quy tắc riêng cho hai hành động. Không dùng `formnovalidate` cho nút xuất bản chỉ để né kiểm tra dữ liệu.

### 6.4. Giao diện lỗi mặc định không hoàn toàn giống nhau

Trình duyệt có thể hiện gợi ý lỗi và chuyển focus đến trường không hợp lệ khi người dùng nhấn gửi. Cách hiển thị, nội dung ngôn ngữ và hỗ trợ công nghệ tiếp cận **khác nhau theo trình duyệt và hệ điều hành**. Vì thế cần:

- Viết `<label>` rõ ràng và hướng dẫn định dạng ngay trong HTML.
- Không dựa riêng vào màu viền đỏ để thông báo lỗi.
- Kiểm tra với bàn phím và môi trường mục tiêu.
- Cung cấp thông báo lỗi **từ máy chủ** khi giá trị vượt validation cú pháp nhưng không hợp lệ về nghiệp vụ.

## 7. Ví dụ hoàn chỉnh: đăng ký nhận tài liệu HTML không cần JavaScript

Đây là trang gửi yêu cầu đăng ký nhận tài liệu. Biểu mẫu có nhãn, mô tả, nhóm radio, checkbox xác nhận và nút gửi gốc. Giả sử máy chủ dự kiến có route `POST /dang-ky/nhan-tai-lieu` và sẽ trả về HTML kết quả hoặc thông báo lỗi.

> **Giới hạn của ví dụ:** đoạn HTML tự nó **không** gửi email, lưu tài khoản hay tạo dữ liệu trên máy chủ. Các URL trong ví dụ là route minh họa; để chạy thật, cần triển khai backend, xác thực dữ liệu và các biện pháp bảo vệ phù hợp.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận tài liệu HTML</title>
    <link rel="stylesheet" href="/assets/forms.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học Web</a></p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Đăng ký nhận tài liệu HTML</h1>
      <p>
        Điền thông tin để nhận tài liệu học tập.
        Những trường có ghi “bắt buộc” cần được hoàn thành.
      </p>

      <form action="/dang-ky/nhan-tai-lieu" method="post">
        <div>
          <label for="full-name">
            Họ và tên (bắt buộc)
          </label>
          <input
            id="full-name"
            name="full_name"
            type="text"
            autocomplete="name"
            minlength="2"
            maxlength="100"
            required>
        </div>

        <div>
          <label for="email">
            Email nhận tài liệu (bắt buộc)
          </label>
          <p id="email-note">
            Hãy dùng địa chỉ bạn có thể nhận thư.
          </p>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            aria-describedby="email-note"
            required>
        </div>

        <div>
          <label for="topic">Chủ đề quan tâm</label>
          <select id="topic" name="topic" required>
            <option value="">-- Chọn chủ đề --</option>
            <option value="html">HTML cơ bản</option>
            <option value="forms">Biểu mẫu</option>
            <option value="accessibility">
              Khả năng tiếp cận
            </option>
          </select>
        </div>

        <fieldset>
          <legend>Định dạng tài liệu (bắt buộc)</legend>

          <label for="format-pdf">
            <input
              id="format-pdf"
              type="radio"
              name="format"
              value="pdf"
              required>
            PDF
          </label>

          <label for="format-html">
            <input
              id="format-html"
              type="radio"
              name="format"
              value="html">
            Trang HTML
          </label>
        </fieldset>

        <div>
          <label for="note">Ghi chú thêm (không bắt buộc)</label>
          <textarea
            id="note"
            name="note"
            rows="4"
            maxlength="500"></textarea>
        </div>

        <div>
          <label for="confirm">
            <input
              id="confirm"
              name="consent"
              type="checkbox"
              value="yes"
              required>
            Tôi đồng ý gửi thông tin trên để nhận tài liệu.
          </label>
        </div>

        <button type="submit">Gửi đăng ký</button>
      </form>

      <p>
        Nếu không muốn đăng ký, bạn vẫn có thể
        <a href="/tai-lieu/html">đọc tài liệu HTML trực tuyến</a>.
      </p>
    </main>

    <footer>
      <p>Ví dụ minh họa chức năng biểu mẫu HTML.</p>
    </footer>
  </body>
</html>
~~~

### Phân tích từ HTML đến dữ liệu gửi

Giả sử người dùng điền:

| Trường | Giá trị |
| --- | --- |
| `full_name` | Lê Minh |
| `email` | minh@example.org |
| `topic` | HTML cơ bản → giá trị `html` |
| `format` | PDF → giá trị `pdf` |
| `note` | Xin gửi bản dễ in. |
| `consent` | Đã đánh dấu → giá trị `yes` |

Trình duyệt có thể tạo một phần thân yêu cầu mã hóa kiểu `application/x-www-form-urlencoded` tương đương về nội dung với:

~~~text
full_name=Lê Minh
email=minh@example.org
topic=html
format=pdf
note=Xin gửi bản dễ in.
consent=yes
~~~

Khối trên là **biểu diễn dễ đọc của các cặp tên–giá trị**, **không** phải chuỗi byte đã mã hóa gửi trên mạng. Trong yêu cầu thực, các ký tự tiếng Việt, dấu cách và ký tự đặc biệt được mã hóa theo quy tắc URL encoding; các cặp được kết nối bằng ký tự `&`. Backend phải giải mã dữ liệu đúng chuẩn.

Nếu người dùng không chọn giá trị của `<select>` còn `required`, hoặc không đánh dấu checkbox `required`, trình duyệt có thể ngăn gửi và yêu cầu hoàn thành trước khi đi tới route POST. Nhưng **backend vẫn phải kiểm tra lại `topic`, `format` và `consent`**, vì các yêu cầu trực tiếp không nhất thiết đi qua validation của trình duyệt.

### Vì sao biểu mẫu vẫn có tác dụng khi CSS/JS lỗi?

- `<form action=... method="post">` và nút gửi là HTML, không cần event handler.
- Mọi điều khiển cần gửi đều có `name`.
- Các nhãn và `fieldset`/`legend` vẫn nằm trong DOM nếu stylesheet không tải.
- `required` và `type="email"` là ràng buộc HTML.
- Trình duyệt có thể điều hướng tới trang phản hồi do máy chủ trả về.
- Liên kết tới tài liệu trực tuyến vẫn hiện, ngay cả khi đường dẫn CSS hỏng.

Nếu route `/dang-ky/nhan-tai-lieu` không tồn tại, không được gọi đó là “biểu mẫu hoạt động hoàn chỉnh”. **Phía server là một phần bắt buộc** của trải nghiệm gửi thành công, dù giao diện không sử dụng JavaScript.

## 8. Máy chủ cần phản hồi ra sao để biểu mẫu không cần JavaScript vẫn dễ dùng?

Người dùng nhấn “Gửi đăng ký” cần biết **thành công hay thất bại**. Không thể chỉ xử lý ở backend mà trả một trang trắng, cũng không nên ép người dùng có JavaScript mới thấy thông báo.

### 8.1. Khi gửi thành công

Máy chủ có thể trả một trang HTML kết quả:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Đăng ký thành công</title>
  </head>
  <body>
    <main>
      <h1>Đã nhận yêu cầu đăng ký</h1>
      <p>
        Cảm ơn bạn. Hệ thống đã tiếp nhận thông tin
        để xử lý yêu cầu nhận tài liệu.
      </p>
      <p>
        <a href="/tai-lieu/html">
          Tiếp tục đọc tài liệu HTML
        </a>
      </p>
    </main>
  </body>
</html>
~~~

Thông điệp chỉ nên khẳng định đúng điều đã xảy ra. Nếu máy chủ chỉ **xếp yêu cầu vào hàng đợi**, không nên ghi “Email đã gửi thành công” khi chưa gửi.

Với thao tác POST, ứng dụng có thể chọn mẫu **Post/Redirect/Get**: sau khi lưu/xử lý thành công, server trả chuyển hướng thích hợp như `303 See Other` đến một URL trang kết quả, rồi trình duyệt tải trang ấy bằng GET. Điều này giúp giảm trường hợp người dùng tải lại trang kết quả và **gửi lại POST**. PRG là chiến lược thường hữu ích, không phải hành vi mà `<form>` tự tạo ra.

### 8.2. Khi dữ liệu không hợp lệ ở máy chủ

Máy chủ phải đưa ra lỗi dễ hiểu và giúp người dùng **sửa mà không mất toàn bộ thông tin**. Ví dụ trường email chưa đạt quy tắc nghiệp vụ:

~~~html
<main>
  <h1>Đăng ký nhận tài liệu HTML</h1>

  <div role="alert">
    <h2>Chưa thể gửi đăng ký</h2>
    <p>
      Địa chỉ email này chưa được chấp nhận.
      Hãy kiểm tra trường Email bên dưới.
    </p>
  </div>

  <form action="/dang-ky/nhan-tai-lieu" method="post">
    <div>
      <label for="retry-name">Họ và tên</label>
      <input
        id="retry-name"
        name="full_name"
        value="Lê Minh"
        required>
    </div>

    <div>
      <label for="retry-email">Email</label>
      <p id="retry-email-error">
        Email không đáp ứng yêu cầu đăng ký.
      </p>
      <input
        id="retry-email"
        name="email"
        type="email"
        value="minh@example.org"
        aria-invalid="true"
        aria-describedby="retry-email-error"
        required>
    </div>

    <button type="submit">Gửi lại đăng ký</button>
  </form>
</main>
~~~

Đây là **đoạn minh họa cấu trúc phản hồi lỗi**, đã rút gọn số trường để người đọc tập trung vào liên kết giữa thông báo và điều khiển. Trong hệ thống thực, backend nên tái hiển thị **đầy đủ các trường cần thiết**, giữ lại các giá trị an toàn và buộc người dùng kiểm tra lại những giá trị nhạy cảm nếu phù hợp. Các giá trị ở `value` phải được **escape đúng ngữ cảnh thuộc tính HTML** trước khi đưa vào phản hồi; không chèn thẳng dữ liệu người dùng chưa xử lý vào markup để tránh XSS.

Trang lỗi có thể dùng mã trạng thái HTTP thích hợp theo thiết kế của hệ thống (ví dụ lỗi đầu vào thường là `400` hoặc `422`). Không giả định mọi máy chủ phải dùng một mã duy nhất.

### 8.3. Lỗi không chỉ thuộc về một trường

Ví dụ người dùng chưa đăng nhập, dịch vụ đang bảo trì hoặc hệ thống gặp lỗi. Hãy hiển thị một thông báo cấp trang với bước tiếp theo: đăng nhập, thử lại sau, hoặc liên kết tới nội dung thay thế. Không gắn `aria-invalid="true"` lên email nếu lỗi thực tế nằm ở máy chủ.

### 8.4. Bảo vệ dữ liệu và lỗi lặp

Máy chủ cần xét đến:

- Kiểm tra kiểu, độ dài, miền giá trị và quy tắc nghiệp vụ của mọi trường.
- Phòng chống gửi lặp, spam, lạm dụng và yêu cầu quá tần suất.
- Quyền truy cập của người gửi; kiểm tra CSRF khi hệ thống dựa trên phiên/cookie và thao tác thay đổi dữ liệu.
- Mã hóa/escape đầu ra để không tạo lỗi XSS khi hiển thị lại giá trị.
- Xử lý dữ liệu cá nhân theo phạm vi cần thiết và dùng HTTPS.
- Không tin giá trị hidden, disabled, query string hay các ràng buộc do trình duyệt đưa ra là bằng chứng về tính xác thực.

Các biện pháp này thuộc trách nhiệm hệ thống, không thay bằng một thuộc tính HTML duy nhất.

## 9. Tệp tải lên và một số trường hợp đặc biệt

### 9.1. Tải tệp lên không cần JavaScript

~~~html
<form
  action="/nop-bai"
  method="post"
  enctype="multipart/form-data">
  <label for="assignment-file">Chọn tệp bài làm PDF</label>
  <input
    id="assignment-file"
    name="assignment"
    type="file"
    accept=".pdf,application/pdf"
    required>

  <button type="submit">Nộp bài</button>
</form>
~~~

`enctype="multipart/form-data"` cần thiết cho việc gửi **nội dung tệp** trong biểu mẫu HTML thông thường. `accept` là gợi ý bộ chọn tệp; nó **không thay** kiểm tra phía server về MIME thực, cấu trúc tệp, kích thước, loại nguy hiểm và nơi lưu trữ.

Nếu quên `enctype="multipart/form-data"`, dữ liệu gửi có thể không chứa byte tệp như server mong đợi. Đồng thời, máy chủ cần được triển khai hỗ trợ multipart, hạn mức kích thước và trả phản hồi sau khi nhận tệp.

### 9.2. Nút gửi khác nhau cho cùng biểu mẫu

HTML có cơ chế **submitter override** qua `formaction`, `formmethod` và các thuộc tính liên quan. Ví dụ:

~~~html
<form action="/tim-kiem" method="get">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" name="q" required>

  <button type="submit">Tìm bài học</button>
  <button
    type="submit"
    formaction="/tim-kiem/tai-lieu">
    Tìm trong tài liệu
  </button>
</form>
~~~

Nút thứ hai thay đích gửi thành `/tim-kiem/tai-lieu` trong lần kích hoạt tương ứng, mà không cần JavaScript. Hãy thiết kế các endpoint và tên nút rõ ràng để người dùng biết hành động sẽ xảy ra.

Không nên dùng `type="reset"` như một nút “Hủy” mặc định. Nút reset có thể xóa công sức nhập của người dùng và không tương đương việc quay về trang trước. Nếu thật sự cần hủy, một **liên kết** tới trang trước hoặc trang danh sách thường phù hợp hơn.

### 9.3. Trường ẩn có thể hữu ích nhưng không đáng tin cậy

~~~html
<input type="hidden" name="source" value="html-course">
~~~

Trường hidden có thể gửi kèm thông tin phụ như nguồn đăng ký, nhưng người dùng có thể thay giá trị trước khi gửi. Nó **không thể dùng làm bằng chứng người gửi có quyền**, giá tiền hoặc trạng thái thanh toán.

Nếu backend dùng **CSRF token**, token phải được sinh và kiểm tra đúng trên máy chủ; không nên tự chèn một token cố định trong tài liệu mẫu rồi coi như đã bảo vệ. Với form không cần JavaScript, backend vẫn có thể đưa token động vào một `<input type="hidden">` khi render trang.

## 10. Tăng cường bằng JavaScript mà không phá hành vi gốc

Thiết kế **progressive enhancement** nghĩa là HTML có chức năng cơ bản, sau đó CSS và JavaScript tăng trải nghiệm nếu có sẵn.

Một cải tiến an toàn là thông báo trạng thái “đang gửi” khi người dùng kích hoạt, **không ngăn hành vi gửi gốc**:

~~~html
<form id="basic-contact" action="/lien-he" method="post">
  <label for="contact-email-extra">Email</label>
  <input
    id="contact-email-extra"
    name="email"
    type="email"
    required>

  <button type="submit">Gửi liên hệ</button>
  <p id="submit-hint" role="status"></p>
</form>

<script>
  const form = document.getElementById("basic-contact");
  const hint = document.getElementById("submit-hint");

  form.addEventListener("submit", () => {
    hint.textContent = "Đang chuyển yêu cầu đến máy chủ...";
    // Không gọi preventDefault(): trình duyệt tiếp tục gửi form.
  });
</script>
~~~

Khi JavaScript bị chặn, nút vẫn gửi theo `action` và `method`. Khi JavaScript chạy, một thông báo ngắn có thể xuất hiện, nhưng vì trình duyệt sẽ điều hướng ngay nên **không bảo đảm người dùng thấy kịp**; đây chỉ là minh họa về nguyên tắc **không chặn hành vi gốc**.

Nếu muốn gửi nền bằng `fetch()` để tránh tải lại trang, phải có thiết kế đầy đủ cho lỗi mạng, trạng thái chờ, retry, hiển thị lỗi theo trường, xử lý xác thực và **phương án khi script thất bại**. Đừng đặt `event.preventDefault()` ngay đầu luồng rồi bỏ mặc người dùng nếu `fetch()` lỗi. Trong bài này, chúng ta ưu tiên form HTML thuần để bảo đảm chức năng nền.

### CSS cũng không được trở thành điều kiện để hiểu biểu mẫu

~~~css
form {
  max-width: 36rem;
}

form > div,
fieldset {
  margin-block: 1rem;
}

label {
  display: block;
  font-weight: 600;
}

input,
select,
textarea,
button {
  font: inherit;
}

input:focus-visible,
select:focus-visible,
textarea:focus-visible,
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

Các quy tắc này cải thiện khoảng cách, chữ và vòng focus. Nếu stylesheet tải lỗi, nhãn, câu hỏi, trường nhập và nút gửi vẫn nằm trong DOM. Không đặt nội dung bắt buộc hoặc thông báo quyền riêng tư **chỉ trong CSS `::before`/`::after`**.

## 11. Kiểm thử biểu mẫu khi không có JavaScript

### 11.1. Thử theo từng lớp

1. **Chỉ HTML:** mở trang, đọc tiêu đề, câu hỏi, hướng dẫn và tên nút; xác nhận trường nào bắt buộc.
2. **Dùng bàn phím:** Tab đến từng điều khiển, dùng Space với checkbox, các phím phù hợp với radio/select, thử gửi bằng nút và Enter trong ngữ cảnh được hỗ trợ.
3. **Kiểm tra nhãn:** nhấp vào label; trong DevTools Accessibility xem tên truy cập của trường và mô tả.
4. **Thử validation gốc:** bỏ trống trường bắt buộc; nhập email sai định dạng; nhập số vượt `min`/`max` nếu có.
5. **Tắt JavaScript:** trong DevTools chặn JS rồi tải lại trang. Gửi một bộ dữ liệu hợp lệ và xác nhận trình duyệt vẫn tạo yêu cầu.
6. **Chặn CSS:** quan sát thứ tự đọc, nhóm radio, mô tả và trạng thái focus.
7. **Network:** kiểm tra Request URL, Request Method, Form Data/Payload, Response và mã trạng thái. Với GET, xem query string trên URL; với POST, xem phần thân yêu cầu.
8. **Phản hồi máy chủ:** thử trường hợp thành công, dữ liệu không hợp lệ về nghiệp vụ, chưa đăng nhập, lỗi 5xx, mạng ngắt hoặc phản hồi lâu.
9. **Tải lại trang kết quả:** nếu xử lý POST, kiểm tra thiết kế có tránh gửi lặp không và trang kết quả có link tiếp tục hợp lý không.
10. **Thử trên điện thoại/trình đọc màn hình** nếu có điều kiện để phát hiện vấn đề nhãn, thứ tự, bàn phím và thông báo lỗi.

### 11.2. Các lỗi điển hình và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Bấm Gửi không thấy request | Trường đang invalid; nút không phải submit; JS chặn; thiếu form hợp lệ. | Kiểm tra validation, loại nút, Console và Network. |
| Backend nhận thiếu giá trị | Trường thiếu `name`, `disabled`, checkbox không chọn, sai cấu trúc form. | Xem payload trong Network và DOM. |
| Giá trị xuất hiện trên URL dù muốn gửi riêng tư | `method` mặc định là `GET` hoặc backend thiết kế sai. | Kiểm tra method và yêu cầu thực. |
| Nhấn Enter không gửi như mong đợi | Cấu trúc form/nút, focus và hành vi nhập của trường. | Thử nút submit rõ ràng; không giả định Enter luôn giống mọi trình duyệt. |
| Trình duyệt không cho gửi email nhập sai | `type="email"` và constraint validation gốc. | Sửa định dạng hoặc điều chỉnh ràng buộc đúng yêu cầu. |
| Nhìn thấy label nhưng trình đọc màn hình không công bố tên | `for` không trùng `id`; dùng placeholder thay label. | Kiểm tra DOM và Accessibility Inspector. |
| Form gửi nhưng nhận `404`/`405` | `action` sai hoặc route không hỗ trợ phương thức HTTP. | Xem Request URL, Method và phản hồi máy chủ. |
| Form gửi thành công nhưng reload tạo trùng dữ liệu | POST bị gửi lại hoặc backend thiếu cơ chế idempotency/bảo vệ lặp. | Xem luồng phản hồi, cân nhắc PRG và backend. |
| Upload gửi nhưng server không nhận tệp | Thiếu `enctype="multipart/form-data"`, sai `name` hoặc backend không xử lý multipart. | Xem Content-Type, payload và log server. |
| Người dùng không hiểu vì sao gửi thất bại | Chỉ báo lỗi bằng màu hoặc nội dung lỗi không gắn trường. | Kiểm tra HTML phản hồi, `aria-describedby` và câu chữ. |

### 11.3. Kiểm tra nhanh DOM bằng Console

Đây là công cụ hỗ trợ trong lúc phát triển; người dùng cuối **không cần chạy JavaScript** để gửi form.

~~~js
const forms = [...document.querySelectorAll("form")];

console.table(forms.map((form) => ({
  action: form.action,
  method: form.method,
  hasSubmitButton: !!form.querySelector(
    'button[type="submit"], input[type="submit"], button:not([type])'
  ),
  controlsWithName: [...form.elements]
    .filter((control) => control.name)
    .map((control) => control.name)
    .join(", ")
})));
~~~

Mã trên liệt kê URL đích đã phân giải, phương thức và các điều khiển có `name`. Nó có giới hạn: một điều khiển có thể gắn với form bằng thuộc tính `form` dù nằm ngoài cây con, và nút `<button>` có loại mặc định riêng theo ngữ cảnh. Vì vậy, bảng kết quả **không phải một trình kiểm tra HTML hoàn chỉnh**. Hãy luôn xem payload thực trong Network khi cần xác định dữ liệu gửi.

## 12. Các lỗi thiết kế cần tránh

**Lỗi 1 — Chỉ có `<input>` và nút với `onclick`, không có `<form>`.** Khi JS lỗi, người dùng mất khả năng gửi. Dùng form với `action`, `method` và submitter thật.

**Lỗi 2 — Chỉ đặt `id` mà quên `name`.** Nhãn có thể hoạt động nhưng giá trị không xuất hiện trong dữ liệu gửi.

**Lỗi 3 — Dùng `placeholder` thay `<label>`.** Placeholder biến mất khi nhập và không phải tên truy cập đáng tin cậy.

**Lỗi 4 — Dùng GET cho thao tác thay đổi dữ liệu hoặc trường nhạy cảm.** Query string có thể bị chia sẻ, ghi log hoặc mở lại không chủ ý. Chọn phương thức theo ý nghĩa HTTP và yêu cầu bảo mật.

**Lỗi 5 — Tin `required`/`pattern` là đủ để bảo vệ backend.** Mọi dữ liệu mạng phải được máy chủ xác minh, dù trình duyệt có validation.

**Lỗi 6 — Thêm `novalidate` mà không có phương án kiểm tra khác.** Điều này bỏ qua validation tương tác gốc khi gửi, trong khi bài học đang hướng đến hoạt động không JS.

**Lỗi 7 — Dùng `type="button"` cho nút Gửi rồi quên JS.** Nút đó không tự submit; dùng `type="submit"` khi muốn gửi.

**Lỗi 8 — Dùng `disabled` chỉ để “khóa” một giá trị cần gửi.** Trường disabled không được gửi; `readonly` có hành vi khác nhưng cũng không bảo vệ khỏi sửa yêu cầu phía khách.

**Lỗi 9 — Chỉ có thông báo “Có lỗi” không gắn với trường.** Người dùng không biết phải sửa gì. Viết lỗi cụ thể, dùng mô tả và `aria-invalid` khi thực sự lỗi.

**Lỗi 10 — Không có trang kết quả hoặc server trả HTML trống.** Form đã gửi nhưng người dùng không có phản hồi. Cần tiêu đề, thông báo và bước tiếp theo.

**Lỗi 11 — Xem `accept` là cơ chế bảo mật upload.** Kiểm tra MIME, nội dung, kích thước và quyền ở server vẫn bắt buộc.

**Lỗi 12 — Xóa hoặc đảo thứ tự DOM chỉ để tạo bố cục đẹp.** Khi CSS không tải, nhãn và trường không còn đi cùng nhau; thứ tự Tab và thứ tự đọc khó hiểu.

## 13. Thực hành

### Bài 1 — Sửa biểu mẫu phụ thuộc JavaScript

Đoạn sau có nhiều vấn đề:

~~~html
<div>
  <input id="email" placeholder="Email của bạn">
  <button type="button" onclick="sendForm()">Gửi</button>
</div>
~~~

Hãy viết lại thành biểu mẫu đăng ký nhận bản tin gửi `POST /dang-ky-ban-tin` mà **không cần JavaScript**, có:

1. Nhãn hiển thị rõ.
2. `id` và `name` đúng chức năng.
3. `type="email"` và `required`.
4. Nút gửi đúng loại.
5. Một đoạn giải thích ngắn về việc máy chủ phải triển khai route tương ứng.

### Bài 2 — Dự đoán các cặp dữ liệu được gửi

Xét:

~~~html
<form action="/chon" method="get">
  <label for="person">Họ tên</label>
  <input id="person" name="name" value="Lan">

  <label>
    <input type="checkbox" name="newsletter" value="yes">
    Nhận bản tin
  </label>

  <input type="hidden" name="source" value="course">
  <input type="text" name="internal_note" value="demo" disabled>

  <button type="submit">Xác nhận</button>
</form>
~~~

Nếu người dùng **không** chọn checkbox rồi nhấn nút, hãy liệt kê các cặp tên–giá trị trong URL GET. Nếu người dùng đánh dấu checkbox, có thêm cặp nào? Vì sao `internal_note` không được gửi?

### Bài 3 — Chọn GET/POST và cách xử lý

Với từng nghiệp vụ sau, hãy chọn phương thức và nêu lý do:

1. Tra cứu bài theo từ khóa.
2. Lọc danh sách tài liệu theo chủ đề.
3. Gửi biểu mẫu yêu cầu hỗ trợ.
4. Cập nhật số điện thoại trong hồ sơ.
5. Tải lên tệp bài làm PDF.

Trường hợp 5 cần những thuộc tính nào trên `<form>` và `<input>` để gửi tệp? Máy chủ phải kiểm tra gì?

### Bài 4 — Nhóm lựa chọn và hướng dẫn

Tạo biểu mẫu đăng ký khóa học gồm:

- Họ và tên bắt buộc.
- Email đúng kiểu nhập và bắt buộc.
- Một nhóm radio chọn “Trực tuyến” hoặc “Tại lớp”, chỉ được chọn một.
- Checkbox “Tôi đồng ý với điều khoản” bắt buộc.
- Nút “Gửi đăng ký”.
- Form `action="/khoa-hoc/dang-ky" method="post"`.

Hãy dùng `<fieldset>`/`<legend>` và nhãn phù hợp. Không dùng JavaScript. Sau đó thử bỏ trống email và checkbox để quan sát validation gốc.

### Bài 5 — Thiết kế phản hồi lỗi từ máy chủ

Giả sử người học nhập email đúng cú pháp nhưng hệ thống báo **địa chỉ đã đăng ký**. Hãy mô tả hoặc viết HTML phản hồi sao cho:

1. Có tiêu đề và thông báo lỗi cụ thể.
2. Lỗi gắn với trường email bằng `aria-describedby`.
3. Chỉ đánh dấu `aria-invalid="true"` cho trường thật sự có lỗi.
4. Giữ lại dữ liệu an toàn mà người dùng đã nhập.
5. Vẫn có thể gửi lại không cần JavaScript.

Tại sao `type="email"` không phát hiện được lỗi “đã đăng ký”?

### Bài 6 — Kiểm tra khi CSS/JS và mạng lỗi

Dùng ví dụ ở mục 7 trong một dự án có backend thử nghiệm, rồi:

1. Chặn JavaScript và CSS ngoài, tải lại trang.
2. Dùng bàn phím hoàn thành các trường.
3. Gửi với một trường bắt buộc bỏ trống.
4. Gửi bộ dữ liệu hợp lệ; xem Request Method, Request URL và payload.
5. Thử gửi tới route chưa triển khai; ghi nhận trạng thái HTTP.
6. Thử một lỗi nghiệp vụ để xem trang kết quả có chỉ rõ cách sửa không.

Đừng nhập dữ liệu cá nhân thật vào endpoint thử nghiệm không rõ độ bảo vệ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1 — Một cách sửa:**

~~~html
<form action="/dang-ky-ban-tin" method="post">
  <label for="newsletter-email">Email nhận bản tin</label>
  <input
    id="newsletter-email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Backend `POST /dang-ky-ban-tin` phải nhận, xác thực và xử lý dữ liệu, rồi phản hồi bằng HTML hoặc chuyển hướng tới trang kết quả. Nếu route chưa tồn tại, HTML chỉ gửi yêu cầu chứ không thể tự tạo chức năng đăng ký.

**Bài 2:** Khi checkbox không chọn, có `name=Lan` và `source=course`; khi checkbox chọn, có thêm `newsletter=yes`. `internal_note` không được gửi vì có `disabled`. Nút submit không có `name` nên không thêm cặp dữ liệu riêng.

**Bài 3:** (1) `GET`; (2) `GET`; (3) `POST`; (4) `POST` khi dùng HTML form gốc; (5) `POST` kèm `enctype="multipart/form-data"`, đầu vào `type="file" name="..."` và có thể có `accept` gợi ý. Máy chủ phải kiểm tra tệp, kích thước, quyền, định dạng và nơi lưu trữ.

**Bài 4 — Khung tham khảo:**

~~~html
<form action="/khoa-hoc/dang-ky" method="post">
  <label for="student-name">Họ và tên</label>
  <input id="student-name" name="name" required>

  <label for="student-email">Email</label>
  <input
    id="student-email"
    name="email"
    type="email"
    required>

  <fieldset>
    <legend>Hình thức học</legend>
    <label>
      <input type="radio" name="mode" value="online" required>
      Trực tuyến
    </label>
    <label>
      <input type="radio" name="mode" value="classroom">
      Tại lớp
    </label>
  </fieldset>

  <label>
    <input type="checkbox" name="agree" value="yes" required>
    Tôi đồng ý với điều khoản
  </label>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

**Bài 5:** Máy chủ cần xác minh email theo dữ liệu đăng ký đã lưu. Validation `type="email"` chỉ kiểm tra cú pháp cơ bản, không tra cơ sở dữ liệu. Phản hồi lỗi nên ghi lỗi cụ thể, gắn với trường, giữ giá trị an toàn và cho người dùng sửa rồi gửi lại.

**Bài 6:** HTML vẫn có nhãn, trường, radio, checkbox, nút gửi và các ràng buộc cơ bản khi thiếu CSS/JS. Yêu cầu HTTP và phản hồi phụ thuộc backend thật; hãy kiểm tra Network và xác nhận mọi luồng lỗi đều có thông điệp rõ.

</details>

## Ghi nhớ

Một biểu mẫu **hoạt động cơ bản khi không có JavaScript** bắt đầu từ `<form>` với `action`/`method` đúng, điều khiển có `name`, nhãn `<label>`, nhóm `<fieldset>`/`<legend>` khi cần và nút `type="submit"`. Chọn `GET` cho tra cứu phù hợp, `POST` cho việc gửi hoặc thay đổi dữ liệu, kết hợp ràng buộc HTML để hướng dẫn người dùng nhưng **luôn xác thực lại ở máy chủ**. Trả trang kết quả hoặc lỗi rõ ràng, giữ thứ tự DOM hợp lý và có liên kết thay thế. CSS và JavaScript nâng cao trải nghiệm; chúng không được là điều kiện duy nhất khiến form có thể gửi và nhận phản hồi.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [MDN — form: The Form element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form)
- [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)
- [MDN — label: The Label element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/label)
- [MDN — fieldset and legend](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/fieldset)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/)

