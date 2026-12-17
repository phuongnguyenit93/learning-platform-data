# button, submit, reset và đặt type tường minh

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt vai trò của `<button type="button">`, `<button type="submit">` và `<button type="reset">` trong một biểu mẫu HTML.
2. Giải thích vì sao một `<button>` **không ghi `type`** thường trở thành nút gửi khi có form owner, gây gửi biểu mẫu ngoài ý muốn.
3. Viết nút gửi và nút đặt lại phù hợp, hiểu hành vi kiểm tra ràng buộc, các sự kiện `submit`/`reset` và dữ liệu được gửi.
4. Phân biệt `<button>` với `<input type="button">`, `<input type="submit">`, `<input type="reset">` và liên kết `<a href>`.
5. Sử dụng đúng `disabled`, `name`/`value`, thuộc tính `form` và những thuộc tính ghi đè dành cho submitter.
6. Xây dựng nút có tên rõ ràng, dùng được bằng bàn phím, không phụ thuộc vào CSS hoặc JavaScript để thực hiện thao tác gửi biểu mẫu cơ bản.

Bài thuộc chương **Điều khiển biểu mẫu** của module **WEB_HTML**. Module hướng tới việc viết HTML đúng ngữ nghĩa, dễ tiếp cận và hiểu cách trình duyệt phân tích tài liệu, dựng DOM, tải tài nguyên. Một nút HTML được khai báo đúng loại tận dụng được hành vi gốc của trình duyệt, giúp biểu mẫu vẫn có thể gửi khi JavaScript tải chậm hoặc không hoạt động, miễn là máy chủ có endpoint xử lý phù hợp.

## 1. Nút trong HTML không chỉ có một chức năng

Hãy xem ba nút:

~~~html
<button type="button">Hiện trợ giúp</button>
<button type="submit">Gửi đăng ký</button>
<button type="reset">Nhập lại</button>
~~~

Cả ba có thể trông gần giống nhau sau khi áp dụng CSS, nhưng **hành vi mặc định** của chúng khác nhau:

| `type` | Ý nghĩa | Hành vi gốc |
| --- | --- | --- |
| `button` | Nút thao tác thông thường | Không tự gửi hay đặt lại biểu mẫu; cần chức năng được cung cấp riêng, thường bằng JavaScript. |
| `submit` | Nút gửi biểu mẫu | Yêu cầu trình duyệt thực hiện quy trình gửi của form owner: kiểm tra ràng buộc, phát sự kiện và gửi khi đủ điều kiện. |
| `reset` | Nút đặt lại biểu mẫu | Yêu cầu trình duyệt khôi phục giá trị/trạng thái mặc định của các điều khiển thuộc form owner. |

**Cách nhớ ngắn:**

~~~text
button → hành động do bạn thiết kế
submit → gửi biểu mẫu
reset  → khôi phục giá trị mặc định của biểu mẫu
~~~

`type` là thuộc tính quy định **loại nút**; nó không phải tên, màu sắc hay trạng thái nút. Chẳng hạn `type="submit"` **không** có nghĩa nút đang được nhấn, cũng không có nghĩa server đã nhận dữ liệu thành công.

### Ví dụ có ngữ cảnh

~~~html
<form action="/dang-ky" method="post">
  <label for="student-email">Email</label>
  <input id="student-email" name="email" type="email" required>

  <button type="submit">Gửi đăng ký</button>
  <button type="reset">Nhập lại</button>
  <button type="button" id="show-help">Hiện hướng dẫn</button>
</form>
~~~

Nếu người dùng nhấn:

1. **Gửi đăng ký:** trình duyệt kiểm tra email rồi gửi form khi điều kiện cho phép.
2. **Nhập lại:** trường email trở về giá trị ban đầu, không gửi yêu cầu chỉ vì thao tác reset.
3. **Hiện hướng dẫn:** HTML chỉ khai báo một nút thông thường; để nút thực sự hiện hướng dẫn, ứng dụng còn phải triển khai hành vi.

Đường dẫn `/dang-ky` là endpoint **minh họa**. Để đăng ký thành công, cần có máy chủ nhận và xử lý yêu cầu. Nếu chỉ mở ví dụ bằng `file://`, có thể thử điều khiển và kiểm tra của trình duyệt nhưng không nên kỳ vọng gửi dữ liệu đến một dịch vụ có thật.

## 2. Vì sao nên luôn ghi `type` tường minh?

Đây là một lỗi dễ mắc khi xây biểu mẫu:

~~~html
<form action="/save" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title">
  <button>Lưu</button>
</form>
~~~

Nút `<button>Lưu</button>` không có `type`. Khi thuộc một biểu mẫu, một `<button>` thông thường không chỉ định loại sẽ hoạt động như **nút submit** theo quy tắc HTML, trừ các trường hợp chuyên biệt của nền tảng có quy tắc khác.

Ở ví dụ này, nếu “Lưu” có mục đích gửi dữ liệu, nên viết rõ:

~~~html
<button type="submit">Lưu</button>
~~~

Nếu mục đích chỉ là **hiện hộp hướng dẫn** hoặc **mở menu**, phải viết:

~~~html
<button type="button" id="open-tips">Hiện hướng dẫn</button>
~~~

Việc ghi `type` làm rõ ý định cho người đọc mã, tránh hành vi thay đổi khi một component được chuyển từ ngoài vào trong `<form>`, hoặc khi sau này một nút được liên kết với form bằng thuộc tính `form`.

### Tình huống lỗi thường gặp: mở modal nhưng lại gửi form

~~~html
<form action="/update-profile" method="post">
  <label for="profile-name">Họ tên</label>
  <input id="profile-name" name="name" required>

  <!-- Sai ý định: có thể submit thay vì chỉ mở hộp hướng dẫn -->
  <button id="open-guide">Xem hướng dẫn điền thông tin</button>

  <button type="submit">Lưu hồ sơ</button>
</form>
~~~

Khi nhấp **Xem hướng dẫn**, trình duyệt có thể kích hoạt quy trình submit, khiến validation chạy hoặc điều hướng đến endpoint. Đây không phải lỗi do CSS hay do giao diện “nhận sai sự kiện”: nguyên nhân là **loại nút không được khai báo đúng**.

Sửa:

~~~html
<button type="button" id="open-guide">
  Xem hướng dẫn điền thông tin
</button>
~~~

Sau đó ứng dụng mới gắn hành vi mở hộp hướng dẫn. Nếu JavaScript chưa sẵn sàng, nút `type="button"` sẽ không tự làm điều gì; hãy cân nhắc cung cấp hướng dẫn dưới dạng văn bản hoặc liên kết có thể dùng mà không cần script.

### `type="false"` và `type=""` có phải cách tắt submit?

Không. `type` của `<button>` không phải thuộc tính Boolean. Nó là thuộc tính dạng từ khóa; các giá trị thông dụng cho loại nút là `button`, `submit`, `reset`. Giá trị không hợp lệ hoặc để trống **không phải** cách an toàn để chọn “nút bình thường”:

~~~html
<!-- Không nên: type không hợp lệ, không diễn đạt vai trò mong muốn -->
<button type="false">Mở hướng dẫn</button>

<!-- Không nên: không rõ ý định -->
<button type="">Mở hướng dẫn</button>

<!-- Nên -->
<button type="button">Mở hướng dẫn</button>
~~~

**Phân biệt:** `disabled` là thuộc tính Boolean, nhưng `type` là thuộc tính chọn **loại nút**. Cách viết rõ ràng nhất là chỉ định đúng từ khóa.

## 3. `type="submit"`: quy trình gửi biểu mẫu

Khi người dùng kích hoạt một nút submit thuộc biểu mẫu, trình duyệt có thể thực hiện chuỗi hành vi:

~~~text
Người dùng kích hoạt nút submit
             │
             ▼
Xác định form owner và nút gửi (submitter)
             │
             ▼
Kiểm tra ràng buộc HTML nếu áp dụng
        ┌────┴─────┐
     Không hợp lệ  Hợp lệ
        │            │
   Báo lỗi, dừng     ▼
                 Sự kiện submit
                      │
                 Có preventDefault?
                  ┌───┴───┐
                 Có      Không
                  │         │
              Dừng gửi      ▼
                       Tạo/gửi yêu cầu
                       theo action, method…
~~~

Sơ đồ thể hiện quy trình **thông thường**, không mô tả mọi ngoại lệ như `novalidate`, `formnovalidate`, phương thức `dialog` hoặc các cơ chế xử lý chuyên biệt.

### Ví dụ gửi dữ liệu có ràng buộc

~~~html
<form action="/newsletter" method="post">
  <label for="subscriber">Email nhận bài học</label>
  <input
    id="subscriber"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Đăng ký nhận tin</button>
</form>
~~~

Với trình duyệt hỗ trợ constraint validation, `required` khiến trường không được để trống khi gửi, và `type="email"` yêu cầu giá trị có cú pháp email phù hợp. Khi trường không hợp lệ, trình duyệt thường báo lỗi và không tiếp tục gửi theo quy trình thông thường.

Tuy nhiên:

- Kiểm tra của trình duyệt chỉ là **hỗ trợ trải nghiệm người dùng**, không thay thế kiểm tra ở máy chủ.
- Dữ liệu gửi từ client có thể bị sửa, bỏ qua HTML hoặc tạo bằng một chương trình khác.
- `action` và `method` cần được cấu hình đúng với backend; thêm `type="submit"` không tự tạo endpoint.
- Giao diện báo lỗi, vị trí focus và nội dung thông báo mặc định có thể khác nhau theo trình duyệt và ngôn ngữ.

### Không nhầm nút submit với sự kiện click

Một nút submit có thể phát sinh sự kiện `click` khi được kích hoạt, nhưng **việc gửi form là hành vi mặc định độc lập với script**. Nếu bạn chỉ muốn quan sát hoặc xử lý dữ liệu khi form gửi, sự kiện `submit` trên chính `<form>` thường diễn tả ý định tốt hơn việc chỉ nghe `click` của một nút:

~~~js
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ cho bản demo không muốn gửi server.
  console.log("Form đã qua bước chuẩn bị submit.");
});
~~~

Lưu ý: `submit` thông thường chỉ được phát sau khi kiểm tra ràng buộc cho phép gửi, nếu việc kiểm tra được áp dụng. Khi dữ liệu không hợp lệ, bạn có thể thấy sự kiện `invalid` trên trường, **không phải** sự kiện `submit` tương ứng.

## 4. `type="reset"`: trở về trạng thái mặc định, không phải “xóa hết”

Ví dụ:

~~~html
<form>
  <label for="course-title">Tên khóa học</label>
  <input id="course-title" name="course" value="HTML cơ bản">

  <label for="level">Trình độ</label>
  <select id="level" name="level">
    <option value="basic" selected>Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </select>

  <label>
    <input type="checkbox" name="notifications" checked>
    Nhận thông báo
  </label>

  <button type="reset">Khôi phục mặc định</button>
</form>
~~~

Sau khi người dùng đổi tên khóa học, chọn “Nâng cao” và bỏ chọn checkbox, nhấn **Khôi phục mặc định** thường sẽ đưa:

- Trường tên về `HTML cơ bản` vì đó là giá trị mặc định từ thuộc tính `value`.
- Ô chọn về `Cơ bản` vì option đó có `selected` ở trạng thái mặc định.
- Checkbox về **được chọn** vì có `checked` mặc định.

Do vậy, một nút `reset` **không luôn làm các trường rỗng**.

### Reset tác động đến những điều khiển nào?

Thao tác reset áp dụng cho những điều khiển **thuộc form owner** theo quy tắc của HTML, không chỉ cho các node trực tiếp nằm bên trong thẻ `<form>`. Ví dụ một điều khiển nằm ngoài form nhưng có `form="id"` phù hợp vẫn có thể được reset.

Reset không đồng nghĩa với:

- Xóa dữ liệu người dùng đã gửi lên máy chủ.
- Hủy một yêu cầu HTTP đã gửi.
- Phục hồi tất cả trạng thái JavaScript do ứng dụng tự quản lý bên ngoài cơ chế form.
- Làm mới dữ liệu tải từ API.
- Gỡ bỏ các tệp đã tải lên máy chủ trong một lần thao tác trước đó.

### Vì sao nút reset cần được cân nhắc?

Nút reset thường ở cạnh nút submit và có thể bị nhấn nhầm, làm mất nội dung người dùng vừa điền. Với biểu mẫu dài, hậu quả này có thể gây khó chịu. **Không bắt buộc phải có nút reset** trong mọi form.

Nếu form chỉ có vài trường, thao tác đặt lại thực sự cần và dễ hiểu, hãy đặt tên cụ thể như **“Khôi phục bộ lọc mặc định”**. Tránh tên “Xóa” nếu hành vi là khôi phục các giá trị cũ chứ không xóa.

### Sự kiện `reset`

Bạn có thể quan sát hoặc chặn thao tác reset trong JavaScript:

~~~js
const form = document.querySelector("form");

form.addEventListener("reset", (event) => {
  console.log("Người dùng yêu cầu đặt lại biểu mẫu.");
  // event.preventDefault(); // Nếu thực sự cần hủy thao tác reset.
});
~~~

Sự kiện `reset` diễn ra **trước khi** hành vi đặt lại mặc định hoàn tất và có thể được hủy bằng `preventDefault()`. Chỉ chặn khi ứng dụng có lý do rõ ràng, chẳng hạn một luồng xác nhận do người dùng mong đợi. Không nên làm nút reset trông hoạt động nhưng âm thầm bỏ qua thao tác.

## 5. `type="button"`: hành động tự thiết kế

Một nút thông thường dùng cho hành động **không trực tiếp gửi hay đặt lại form**, ví dụ:

- Hiện/ẩn hướng dẫn.
- Thêm một mục vào danh sách các trường.
- Mở hộp thoại chọn tùy chọn.
- Xem trước dữ liệu trước khi gửi.
- Tăng/giảm số lượng trên giao diện.

Mẫu:

~~~html
<button type="button" id="toggle-help" aria-expanded="false"
        aria-controls="help-text">
  Hiện hướng dẫn
</button>

<p id="help-text" hidden>
  Hãy nhập email hợp lệ trước khi nhấn Gửi đăng ký.
</p>
~~~

Đây là cấu trúc HTML ban đầu. Để bật/tắt lời hướng dẫn, có thể thêm JavaScript:

~~~js
const toggle = document.getElementById("toggle-help");
const help = document.getElementById("help-text");

toggle.addEventListener("click", () => {
  const willShow = help.hidden;
  help.hidden = !willShow;
  toggle.setAttribute("aria-expanded", String(willShow));
  toggle.textContent = willShow ? "Ẩn hướng dẫn" : "Hiện hướng dẫn";
});
~~~

Ở đây:

1. `type="button"` bảo đảm nút **không tự submit form** nếu mã được đặt gần các điều khiển khác.
2. `hidden` biểu diễn vùng nội dung đang bị ẩn trong DOM và thường khỏi cây trợ năng.
3. `aria-expanded` phản ánh trạng thái mở/đóng.
4. `aria-controls` tham chiếu phần tử mà nút điều khiển.

**Giới hạn của ví dụ:** Nếu JavaScript không hoạt động, nút “Hiện hướng dẫn” không mở đoạn văn vì đoạn này bị ẩn mặc định. Đối với thông tin **thiết yếu**, nên hiển thị sẵn bằng HTML rồi chỉ thu gọn sau khi JavaScript khởi tạo, hoặc cung cấp một liên kết đến phần hướng dẫn luôn đọc được. Tính năng căn bản không nên bị mất chỉ vì mã tải lỗi.

### Vì sao không dùng thẻ `<a href="#">` thay nút?

~~~html
<!-- Không phù hợp khi mục đích là mở/đóng nội dung -->
<a href="#" onclick="toggleHelp()">Hiện hướng dẫn</a>
~~~

`<a href>` có ngữ nghĩa **điều hướng tới một URL hoặc đoạn trong tài liệu**, khác với thao tác thay đổi trạng thái giao diện. Dùng `<button type="button">` cho hành động và `<a href>` cho điều hướng. Hai phần tử có hành vi bàn phím khác nhau và công nghệ hỗ trợ sẽ trình bày vai trò của chúng khác nhau.

## 6. `<button>` và `<input type="…">` khác gì?

HTML cũng có những biến thể nút qua `<input>`:

~~~html
<input type="button" value="Hiện hướng dẫn">
<input type="submit" value="Gửi đăng ký">
<input type="reset" value="Nhập lại">
~~~

Về mục đích hành vi, chúng gần tương ứng với:

~~~html
<button type="button">Hiện hướng dẫn</button>
<button type="submit">Gửi đăng ký</button>
<button type="reset">Nhập lại</button>
~~~

| So sánh | `<button>` | `<input type="button/submit/reset">` |
| --- | --- | --- |
| Cách khai báo tên thấy được | Nội dung giữa thẻ mở và thẻ đóng | Thường là thuộc tính `value` |
| Có thể chứa văn bản cùng phần tử trong dòng phù hợp | Có | Không, `<input>` là phần tử rỗng |
| Loại hành động | Qua `type="button/submit/reset"` | Qua chính `type` của input |
| Có thể có `name`, `value` để tham gia dữ liệu khi phù hợp | Có | Có |
| Khả năng dùng bàn phím | Có hành vi nút gốc | Có hành vi nút gốc |
| Khả năng thiết kế chữ và biểu tượng | Linh hoạt hơn | Bị giới hạn bởi mô hình input |

Ví dụ nút có một biểu tượng trang trí:

~~~html
<button type="submit">
  <span aria-hidden="true">✓</span>
  Hoàn tất đăng ký
</button>
~~~

Nội dung chữ **“Hoàn tất đăng ký”** là tên nhận biết được; dấu ✓ chỉ trang trí. Với một nút chỉ có icon mà không có chữ, bạn cần cung cấp **tên truy cập** phù hợp và thử với công nghệ hỗ trợ, nhưng khi có thể hãy ưu tiên chữ hiển thị.

### Đừng nhầm `value` với nhãn của `<button>`

~~~html
<button type="submit" name="intent" value="save">
  Lưu bản nháp
</button>
~~~

Trong ví dụ:

- Văn bản **Lưu bản nháp** là nội dung nút người dùng thấy.
- `name="intent"` và `value="save"` mô tả cặp dữ liệu có thể được gửi khi **nút này là submitter được kích hoạt**.

Một nút có `value="save"` **không tự hiển thị chữ “save”** như trường hợp `<input type="submit" value="save">`.

## 7. Dữ liệu của nút gửi: `name`, `value` và submitter

Một biểu mẫu có thể có hai nút gửi phục vụ hai mục đích:

~~~html
<form id="editor" action="/bai-viet" method="post">
  <label for="article-title">Tiêu đề</label>
  <input id="article-title" name="title" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>

  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
~~~

Khi người dùng kích hoạt **Lưu nháp**, quy trình gửi thông thường có thể gồm:

~~~text
title = [tiêu đề đã nhập]
intent = draft
~~~

Khi kích hoạt **Xuất bản**, có thể gồm:

~~~text
title = [tiêu đề đã nhập]
intent = publish
~~~

Thông thường, **chỉ cặp `name`/`value` của submitter được dùng** mới được thêm vào dữ liệu, không gửi đồng thời cả hai nút. Nếu nút không có `name`, nó không đóng góp cặp tên–giá trị riêng dù vẫn kích hoạt gửi.

Đừng dựa vào `intent="publish"` do client gửi như bằng chứng người dùng **có quyền xuất bản**. Máy chủ phải xác thực người dùng, kiểm tra dữ liệu và phân quyền cho hành động.

### Theo dõi nút nào khởi tạo sự kiện submit

~~~js
const editor = document.getElementById("editor");

editor.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ dùng khi chạy thử, tránh gửi đến endpoint giả.

  const button = event.submitter;
  console.log("Nút gửi:", button?.textContent.trim());
  console.log("Ý định:", button?.value);
});
~~~

`SubmitEvent.submitter` tham chiếu nút hoặc phần tử gửi phù hợp đã dùng để submit khi có. Điều này hữu ích hơn việc chỉ nghe sự kiện `click`, vì một biểu mẫu có thể được gửi bằng bàn phím hoặc qua API thích hợp.

**Lưu ý:** `submitter` có thể không tồn tại trong một số kịch bản hoặc môi trường cũ; nên xử lý linh hoạt thay vì mặc định luôn có. Nếu nút submit bị vô hiệu hóa hoặc kiểm tra ràng buộc thất bại, quy trình cũng có thể không đi đến sự kiện `submit`.

## 8. Thuộc tính `form`: nút nằm ngoài phần tử form

Nút không nhất thiết phải là con của `<form>` trong DOM:

~~~html
<form id="profile-form" action="/profile" method="post">
  <label for="profile-email">Email</label>
  <input id="profile-email" name="email" type="email" required>
</form>

<footer>
  <button type="submit" form="profile-form">Lưu hồ sơ</button>
  <button type="reset" form="profile-form">Khôi phục mặc định</button>
  <button type="button" id="preview-profile">Xem trước</button>
</footer>
~~~

Ý nghĩa:

- `form="profile-form"` chỉ đến **ID của biểu mẫu**, không phải URL hay CSS selector `#profile-form`.
- Nút `submit` ở ngoài vẫn có thể kích hoạt gửi biểu mẫu đó.
- Nút `reset` ở ngoài vẫn có thể đặt lại các điều khiển thuộc biểu mẫu.
- Nút `type="button"` không tự thuộc một biểu mẫu để thực hiện gửi và cần được cài đặt hành động xem trước.

Đặt `form="profile-form"` lên nút `type="button"` khi không có nhu cầu liên kết owner là không cần thiết; nếu nút điều khiển UI chung, có thể để nó hoàn toàn độc lập.

### Cú pháp đúng

~~~html
<form id="survey" action="/survey" method="post"></form>

<!-- Đúng -->
<button type="submit" form="survey">Nộp khảo sát</button>

<!-- Sai ý định: form không nhận CSS selector có dấu # -->
<button type="submit" form="#survey">Nộp khảo sát</button>
~~~

Một nút không có form owner sẽ **không biết phải gửi biểu mẫu nào** chỉ vì có `type="submit"`. Khi có nhiều biểu mẫu trên cùng trang, cần kiểm tra chính xác nút thuộc form nào.

### Nút bên ngoài không thay đổi thứ tự Tab

Thuộc tính `form` xác định quan hệ sở hữu, **không chuyển nút vào trong DOM subtree** của form. Nút vẫn xuất hiện trong thứ tự đọc và điều hướng bàn phím theo vị trí DOM thực tế, trừ khi có những quy tắc khác áp dụng.

Hãy đặt các nút ở nơi hợp lý trong thứ tự tài liệu; không dựa vào CSS để đảo mạnh thứ tự trực quan so với thứ tự Tab.

## 9. Ghi đè cách gửi của form từ từng nút submit

Khi một form có nhiều hành động, nút gửi có thể ghi đè một số thuộc tính của form:

~~~html
<form id="article" action="/drafts/save" method="post">
  <label for="article-name">Tên bài</label>
  <input id="article-name" name="title" required>
</form>

<button type="submit" form="article">
  Lưu nháp
</button>

<button
  type="submit"
  form="article"
  formaction="/articles/publish"
  formmethod="post">
  Xuất bản
</button>
~~~

Khi dùng nút **Lưu nháp**, form dùng `action="/drafts/save"`. Khi dùng nút **Xuất bản**, form có thể dùng `formaction="/articles/publish"` thay cho action mặc định.

| Thuộc tính dành cho submitter | Tác dụng |
| --- | --- |
| `formaction` | Ghi đè URL gửi của `<form action>`. |
| `formmethod` | Ghi đè phương thức của `<form method>`, ví dụ `get` hoặc `post`. |
| `formenctype` | Ghi đè kiểu mã hóa dữ liệu khi gửi, chẳng hạn `multipart/form-data`. |
| `formtarget` | Ghi đè ngữ cảnh mở phản hồi. |
| `formnovalidate` | Khi có mặt, bỏ qua kiểm tra ràng buộc HTML cho lần gửi dùng nút đó. |

Các thuộc tính này có ý nghĩa **khi nút là nút gửi**; chúng không biến `<button type="button">` thành nút submit.

### Trường hợp `formnovalidate`

~~~html
<form id="draft-form" action="/draft/save" method="post">
  <label for="draft-title">Tiêu đề bài</label>
  <input id="draft-title" name="title" required>

  <button type="submit" formnovalidate>
    Lưu nháp chưa hoàn chỉnh
  </button>

  <button type="submit" formaction="/draft/publish">
    Xuất bản
  </button>
</form>
~~~

Nút **Lưu nháp** bỏ qua kiểm tra ràng buộc của trình duyệt khi gửi, cho phép lưu công việc chưa hoàn chỉnh theo ý thiết kế. Nhưng `formnovalidate` là một **thuộc tính Boolean**, nên `formnovalidate="false"` **vẫn có hiệu lực**. Để không bỏ qua kiểm tra, phải **bỏ thuộc tính**.

Lưu ý:

1. Không dùng cách này để vượt qua kiểm tra dữ liệu hay bảo mật của server.
2. Máy chủ phải phân biệt hành động “lưu nháp” với “xuất bản” theo quyền và điều kiện riêng.
3. Với dữ liệu nhạy cảm, tránh gửi bằng GET để không đưa thông tin vào URL.
4. Kiểm tra URL và phương thức thật trong Network trước khi triển khai.

## 10. Nút gửi, kiểm tra ràng buộc và JavaScript

### 10.1. `event.preventDefault()` chặn bước gửi tự động

Khi cần thử form mà chưa có server:

~~~html
<form id="demo" action="/submit-demo" method="post">
  <label for="demo-name">Họ tên</label>
  <input id="demo-name" name="name" required>
  <button type="submit">Gửi thử</button>
</form>
<p id="result" role="status"></p>
~~~

~~~js
const form = document.getElementById("demo");
const result = document.getElementById("result");

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const data = new FormData(form, event.submitter);
  result.textContent = "Biểu mẫu hợp lệ và đã được xử lý thử tại trình duyệt.";
  console.table([...data.entries()].map(([name, value]) => ({
    name,
    value
  })));
});
~~~

Với trình duyệt hiện đại hỗ trợ constructor hai tham số của `FormData`, `new FormData(form, event.submitter)` có thể đưa thông tin submitter có `name`/`value` vào dữ liệu. Nếu không cần thông tin nút gửi, `new FormData(form)` đơn giản hơn. Bất kể dùng cách nào, ví dụ này **chưa gửi dữ liệu lên server** vì đã gọi `preventDefault()`.

**Chú ý:** Form có `required` trống có thể bị trình duyệt ngăn gửi trước khi sự kiện `submit` xảy ra. Muốn kiểm tra trạng thái lỗi, hãy thử nhấn khi trường trống và khi đã nhập hợp lệ.

### 10.2. `requestSubmit()` và `submit()`

Khi mã JavaScript cần yêu cầu gửi một form:

~~~js
const form = document.getElementById("demo");
form.requestSubmit();
~~~

`requestSubmit()` thực hiện quy trình gửi theo cơ chế biểu mẫu thông thường: kiểm tra ràng buộc nếu áp dụng, phát sự kiện `submit` và gửi nếu không bị chặn. Có thể truyền một **submitter hợp lệ thuộc form** để chỉ định nút nào đóng vai trò gửi:

~~~js
const form = document.getElementById("article");
const publishButton = document.querySelector(
  'button[form="article"][formaction="/articles/publish"]'
);

form.requestSubmit(publishButton);
~~~

Ngược lại, phương thức cũ:

~~~js
form.submit();
~~~

bỏ qua quy trình **kiểm tra ràng buộc HTML và sự kiện `submit`** theo cách mà thao tác gửi bình thường thực hiện. Vì vậy, không nên dùng `form.submit()` để “né” validation hoặc kỳ vọng các listener `submit` sẽ chạy.

**Ưu tiên:** để người dùng nhấn nút submit thật; khi cần gửi qua mã, dùng `requestSubmit()` trong môi trường hỗ trợ và kiểm tra đúng ngữ cảnh.

### 10.3. Nút disabled và trạng thái chờ gửi

~~~html
<button type="submit" disabled>
  Đang xử lý...
</button>
~~~

`disabled` là thuộc tính Boolean, khiến nút không thể được kích hoạt theo cách thông thường và thường **không thể nhận focus bằng Tab**. Nó hữu ích để phản ánh trạng thái thực sự không được phép thao tác.

Tuy nhiên, nếu nút bị disable từ HTML trước khi JavaScript khởi tạo và chỉ JavaScript mới có thể bật lại, trang có thể **kẹt vĩnh viễn** khi script tải lỗi. Với form gửi thông thường, nên để nút khả dụng ban đầu và chỉ disable có chủ đích khi yêu cầu thật sự đang được xử lý, đồng thời cung cấp phản hồi rõ ràng.

`aria-disabled="true"` chỉ nêu **trạng thái ngữ nghĩa** cho công nghệ hỗ trợ; nó **không tự chặn sự kiện click**, không thay thế hành vi gốc của `disabled`. Chỉ sử dụng khi bạn chủ động triển khai đúng mô hình tương tác và giải thích được lý do cần thiết.

## 11. Ví dụ hoàn chỉnh: biểu mẫu đăng ký có cả ba loại nút

Ví dụ này tự chứa trong một tệp `index.html`, có thể mở bằng trình duyệt. JavaScript chỉ dùng để minh họa nút `type="button"` và ghi nhận dữ liệu thử, **không yêu cầu máy chủ thật**. Nếu tắt JavaScript, nút submit vẫn có hành vi gửi form gốc; để gửi thành công lúc đó, cần thay URL `action` bằng endpoint tồn tại.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành button, submit, reset và type trong biểu mẫu HTML.">
  <title>Thực hành các loại nút trong biểu mẫu HTML</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 40rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.5;
    }
    label {
      display: block;
      margin-top: 1rem;
    }
    input, select, button {
      font: inherit;
      margin: 0.25rem 0.4rem 0.25rem 0;
    }
    button:focus-visible, input:focus-visible, select:focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
    .actions { margin-top: 1rem; }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký nhận bài học HTML</h1>
    <p>Nhập email và chọn nội dung yêu thích.</p>

    <form id="lesson-form" action="/dang-ky-demo" method="post">
      <label for="email">Địa chỉ email</label>
      <input
        id="email"
        name="email"
        type="email"
        autocomplete="email"
        required>

      <label for="topic">Chủ đề quan tâm</label>
      <select id="topic" name="topic">
        <option value="html" selected>HTML</option>
        <option value="css">CSS</option>
        <option value="accessibility">Khả năng tiếp cận</option>
      </select>

      <div class="actions">
        <button type="submit" name="intent" value="subscribe">
          Gửi đăng ký
        </button>

        <button type="reset">
          Khôi phục mặc định
        </button>

        <button type="button" id="preview">
          Xem trước lựa chọn
        </button>
      </div>
    </form>

    <p id="feedback" role="status" aria-live="polite"></p>
  </main>

  <script>
    const form = document.getElementById("lesson-form");
    const feedback = document.getElementById("feedback");
    const preview = document.getElementById("preview");

    preview.addEventListener("click", () => {
      const topic = document.getElementById("topic");
      const selectedText = topic.options[topic.selectedIndex].textContent;
      feedback.textContent = "Bạn đang chọn: " + selectedText + ".";
    });

    form.addEventListener("submit", (event) => {
      event.preventDefault(); // Chế độ demo, không gửi tới server.
      feedback.textContent =
        "Đăng ký đã được kiểm tra và ghi nhận trong trang thử nghiệm; " +
        "chưa gửi đến máy chủ.";
    });

    form.addEventListener("reset", () => {
      feedback.textContent = "Các trường sẽ trở về giá trị mặc định.";
    });
  </script>
</body>
</html>
~~~

### Thử các hành vi

1. **Để trống email, nhấn Gửi đăng ký:** trình duyệt thường yêu cầu điền email, chưa phát sự kiện submit thành công.
2. **Nhập email hợp lệ, nhấn Gửi đăng ký:** listener `submit` báo đã xử lý demo và dùng `preventDefault()` để không gửi đến endpoint giả.
3. **Đổi Chủ đề thành CSS, nhấn Xem trước lựa chọn:** đoạn thông báo đổi thành “Bạn đang chọn: CSS.”, không submit form.
4. **Nhấn Khôi phục mặc định:** chủ đề trở về HTML vì option HTML có `selected`, email trở về trạng thái trống ban đầu, nội dung thông báo phản ánh yêu cầu reset.
5. **Tắt JavaScript:** giao diện CSS/HTML còn đọc được, nút reset vẫn khôi phục giá trị, nút submit vẫn có ý nghĩa gửi form gốc nhưng endpoint minh họa không tồn tại. Nút xem trước cần script nên không còn chức năng.
6. **Tắt CSS:** chữ, nhãn, ô nhập và ba nút vẫn có thứ tự đọc rõ ràng và loại hành động không thay đổi.

**Phạm vi ví dụ:** Mã mô phỏng không lưu hay đăng ký thực sự. Nếu phát triển ứng dụng thật, cần endpoint, xử lý validation ở server, bảo mật dữ liệu và phản hồi thành công/thất bại rõ ràng.

## 12. Bàn phím và khả năng tiếp cận

### 12.1. Chọn phần tử đúng ngữ nghĩa

Với một nút HTML gốc:

~~~html
<button type="submit">Gửi yêu cầu</button>
~~~

trình duyệt và công nghệ hỗ trợ đã nhận diện vai trò **button** và người dùng có thể kích hoạt bằng bàn phím theo hành vi hỗ trợ, thường là **Enter** và **Space**.

Không nên thay nút bằng:

~~~html
<!-- Không phù hợp: div không tự có đầy đủ hành vi nút -->
<div onclick="sendForm()">Gửi yêu cầu</div>
~~~

Nếu xây điều khiển tùy biến từ `<div>`, bạn phải tự xử lý focus, bàn phím, vai trò trợ năng và trạng thái. Với hầu hết trường hợp gửi form, `<button type="submit">` đã giải quyết đúng yêu cầu với ít mã hơn.

### 12.2. Tên nút phải nói rõ hành động

So sánh:

~~~html
<!-- Dễ gây nhầm nếu trang có nhiều biểu mẫu -->
<button type="submit">OK</button>
<button type="reset">Xóa</button>
~~~

với:

~~~html
<button type="submit">Đăng ký khóa học</button>
<button type="reset">Khôi phục các trường về mặc định</button>
~~~

Tên cụ thể giúp người đọc bằng mắt và người dùng trình đọc màn hình biết hành động và hệ quả. Đặc biệt, nút reset nên nói rõ **sẽ khôi phục dữ liệu** chứ không phải gửi hoặc xóa thông tin đã lưu ở máy chủ.

### 12.3. Không lồng điều khiển tương tác

Đoạn này không hợp lệ:

~~~html
<!-- Sai: button chứa liên kết có thể tương tác -->
<button type="submit">
  Gửi và <a href="/huong-dan">xem hướng dẫn</a>
</button>
~~~

Thẻ `<button>` không được có phần tử tương tác khác nằm bên trong. Hãy tách:

~~~html
<button type="submit">Gửi đăng ký</button>
<a href="/huong-dan">Xem hướng dẫn đăng ký</a>
~~~

Liên kết điều hướng đến tài liệu; nút gửi form. Người dùng có thể chọn mỗi hành động độc lập.

### 12.4. Giữ dấu focus nhìn thấy

Không viết CSS:

~~~css
/* Không nên xóa chỉ báo focus nếu không thay thế */
button:focus { outline: none; }
~~~

Thay bằng kiểu focus dễ nhận biết và đủ tương phản trong ngữ cảnh thiết kế:

~~~css
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Kiểm tra bằng **Tab**, **Shift+Tab**, **Enter**, **Space**. Nếu dùng nút ngoài form, thứ tự Tab vẫn dựa trên vị trí DOM, không dựa trên `form="id"`.

### 12.5. Tránh dựa hoàn toàn vào màu để phân biệt nút

Một nút “Xóa” có thể màu đỏ và nút “Lưu” có thể màu xanh, nhưng điều quan trọng là **tên nút và ngữ cảnh** phải thể hiện hành động. Người không phân biệt màu hoặc người đọc màn hình vẫn cần biết nút thực hiện điều gì.

## 13. Kiểm tra bằng DevTools và Console

### 13.1. Kiểm tra HTML nguồn và DOM

1. Mở ví dụ trong trình duyệt; có thể dùng tệp `file://` để xem hành vi nút và listener demo.
2. Mở **View Page Source / Xem nguồn trang**; tìm tất cả `<button>`.
3. Mở **DevTools → Elements/Inspector**; kiểm tra các thuộc tính `type`, `form`, `name`, `value` và `disabled`.
4. Với một nút bị thiếu `type`, so sánh thuộc tính viết trong HTML với giá trị property `button.type` trong DOM.
5. Thử xóa `type="button"` trên nút “Xem trước lựa chọn” trong bản demo; nhấp nút khi email hợp lệ và quan sát sự kiện submit ngoài ý muốn. Sau đó **khôi phục lại** `type="button"`.

### 13.2. Liệt kê loại nút trong Console

~~~js
const buttons = [...document.querySelectorAll("button")];

console.table(buttons.map((button) => ({
  text: button.textContent.trim(),
  writtenType: button.getAttribute("type") ?? "(không khai báo)",
  resolvedType: button.type,
  formOwner: button.form?.id || "(không có)",
  disabled: button.disabled
})));
~~~

`getAttribute("type")` cho biết thuộc tính đang có trong DOM. `button.type` cho biết **loại nút đã được trình duyệt diễn giải** theo quy tắc phần tử. Với nút bị thiếu `type` trong form thông thường, loại được diễn giải thường là `submit`.

Đoạn này chỉ đọc cấu trúc hiện tại. Nó không tự đánh giá nút dùng đúng mục đích, cũng không chứng minh endpoint đã hoạt động.

### 13.3. Quan sát sự kiện submit và reset

Trên trang thử nghiệm, trong Console:

~~~js
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  console.log("SUBMIT từ:", event.submitter?.textContent.trim());
  // Nếu muốn tránh gửi thật trong thử nghiệm, cần preventDefault.
});

form.addEventListener("reset", () => {
  console.log("RESET được yêu cầu");
});
~~~

Nếu ví dụ trang đã có listener gọi `preventDefault()` ở phần 11, bạn có thể thử an toàn với endpoint giả. Nếu thử trên form **khác**, hãy chủ động tránh gửi dữ liệu thật và không nhập dữ liệu nhạy cảm.

Đối chiếu:

- Nút `type="button"` không tự tạo `submit`.
- Nút `type="submit"` tạo quy trình gửi; khi trường không hợp lệ, `submit` có thể không xảy ra.
- Nút `type="reset"` yêu cầu đặt lại, không tự tạo `submit`.
- Sự kiện `reset` có thể xảy ra trước khi giá trị các điều khiển thực sự trở về mặc định.

### 13.4. Kiểm tra dữ liệu gửi

Giả sử form có ID `editor`:

~~~js
const editor = document.getElementById("editor");
const entries = [...new FormData(editor).entries()];

console.table(entries.map(([name, value]) => ({ name, value })));
~~~

`FormData` cho thấy các điều khiển đủ điều kiện đóng góp dữ liệu. Nếu biểu mẫu có nhiều submitter, constructor một tham số `new FormData(editor)` **không mặc định bao gồm nút gửi nào**; cần dùng submitter hợp lệ trong API hỗ trợ hoặc kiểm tra sự kiện `submit` thực tế.

### 13.5. Kiểm tra Network khi có server

Trong môi trường có endpoint thật:

1. Mở **Network**, bật ghi nhận yêu cầu.
2. Nhập **dữ liệu thử**, nhấn nút submit.
3. Xác nhận phương thức, URL đích và các trường gửi có đúng với thiết kế.
4. Nếu dùng `formaction`/`formmethod`, thử từng nút riêng.
5. Kiểm tra phản hồi của server, không chỉ dựa vào việc nút có đổi màu.
6. Nếu trang không gửi vì validation, kiểm tra các trường `required`, `type` và trạng thái `disabled` trước khi kết luận mạng lỗi.

Khi thử `reset`, không có yêu cầu HTTP gửi form chỉ vì thao tác đặt lại. Nếu ứng dụng tự gắn script gửi yêu cầu sau reset thì đó là hành vi bổ sung do ứng dụng viết, không phải chức năng mặc định của `type="reset"`.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `<button>Mở trợ giúp</button>` nằm trong form | Có thể vô tình gửi biểu mẫu. | Dùng `type="button"`. |
| Dùng `<button type="submit">` cho mở menu | Sai vai trò, kích hoạt gửi. | Dùng `type="button"` và triển khai mở menu. |
| Ghi `type="false"` | Từ khóa không hợp lệ; không có ý nghĩa tắt submit. | Chỉ định `button`, `submit` hoặc `reset` đúng mục đích. |
| Nghĩ `reset` luôn làm trống mọi ô | Reset về **giá trị mặc định**, không nhất thiết rỗng. | Đặt tên “Khôi phục mặc định” và thử các `value`/`selected`/`checked` ban đầu. |
| Bật nút reset không cần thiết trong form dài | Người dùng có thể mất công nhập dữ liệu. | Cân nhắc bỏ reset hoặc thiết kế cơ chế xác nhận phù hợp. |
| Nút submit ngoài form nhưng thiếu `form` | Không có form owner đúng để gửi. | Thêm `form="id"` với ID form hợp lệ. |
| Dùng `form="#id"` | Thuộc tính form yêu cầu ID thuần, không có dấu #. | Viết `form="id"`. |
| Dùng `type="button"` và chờ trình duyệt tự submit | Nút thường không gửi form. | Dùng `type="submit"` hoặc API phù hợp. |
| Gắn `formaction` lên nút `type="button"` và chờ tự gửi | Thuộc tính ghi đè không biến nút thường thành submit. | Dùng submitter khi định gửi. |
| Dùng `formnovalidate="false"` để bật validation | Thuộc tính Boolean vẫn có hiệu lực. | Bỏ `formnovalidate`. |
| Gọi `form.submit()` rồi mong listener `submit` chạy | API bỏ qua quy trình sự kiện và validation chuẩn. | Dùng `requestSubmit()` hoặc nút submit. |
| Tự gửi form trong `click` mà không ngăn gửi mặc định | Có thể tạo luồng gửi trùng hoặc ngoài ý định. | Thiết kế một quy trình gửi rõ ràng; xử lý `submit` thích hợp. |
| Chỉ dùng icon trên nút, không có tên truy cập | Người dùng khó biết hành động. | Bổ sung chữ hoặc tên truy cập được kiểm thử. |
| Đặt nút bên trong liên kết hoặc ngược lại | Lồng phần tử tương tác không hợp lệ. | Tách nút thao tác và liên kết điều hướng. |
| Nút bị `disabled` mặc định chờ JS kích hoạt | JS lỗi khiến hành động chính không thể dùng. | Thiết kế progressive enhancement và phản hồi trạng thái rõ ràng. |
| Chỉ kiểm tra phía client | Yêu cầu giả mạo có thể vượt ràng buộc trình duyệt. | Kiểm tra đầu vào, xác thực và phân quyền tại server. |

## 15. Bài tập thực hành

### Bài 1: Đoán hành vi của từng nút

Cho:

~~~html
<form id="example" action="/save" method="post">
  <input name="title" required>
  <button>Hiện mô tả</button>
  <button type="submit">Gửi</button>
  <button type="reset">Đặt lại</button>
</form>
~~~

**Yêu cầu:** Cho biết hành vi mặc định của từng nút. Sửa nút **Hiện mô tả** sao cho nó không gửi form.

### Bài 2: Reset đưa dữ liệu về đâu?

~~~html
<form>
  <input name="course" value="HTML">
  <label>
    <input type="checkbox" name="agree" checked>
    Tôi đồng ý
  </label>
  <button type="reset">Khôi phục</button>
</form>
~~~

Người dùng đổi ô `course` thành “CSS”, bỏ chọn checkbox, rồi bấm Khôi phục. **Yêu cầu:** Dự đoán giá trị/trạng thái cuối cùng và giải thích.

### Bài 3: Dùng đúng loại nút và thẻ

Một trang cần:

1. **Gửi đăng ký** tới endpoint của form.
2. **Hiện/ẩn hướng dẫn** ngay trên trang.
3. **Đọc điều khoản** ở trang `/dieu-khoan`.
4. **Khôi phục bộ lọc mặc định**.

**Yêu cầu:** Chọn `<button type="…">` hoặc `<a href>` cho từng hành động và viết HTML minh họa.

### Bài 4: Hai nút submit

~~~html
<form id="post" action="/posts/save" method="post">
  <input name="title" value="Học HTML">
  <!-- Thêm hai nút ở đây -->
</form>
~~~

**Yêu cầu:** Viết nút **Lưu nháp** dùng action mặc định và nút **Xuất bản** dùng `formaction="/posts/publish"`, cùng phương thức POST. Thêm `name="intent"`/`value` để server phân biệt khi cần.

### Bài 5: Nút ngoài form

Cho một form:

~~~html
<form id="contact" action="/contact" method="post">
  <label for="message">Nội dung</label>
  <textarea id="message" name="message"></textarea>
</form>
~~~

**Yêu cầu:** Viết một nút **Gửi lời nhắn** nằm sau `</form>` nhưng vẫn gửi biểu mẫu `contact`. Nêu chính xác vai trò của `type` và `form`.

### Bài 6: Quan sát sự kiện qua DevTools

Tạo tệp HTML từ phần 11, sau đó:

1. Kiểm tra `button.type` của từng nút.
2. Nhấn Gửi khi email trống, ghi nhận điều gì xảy ra.
3. Nhập email hợp lệ rồi gửi; quan sát đoạn thông báo.
4. Đổi option rồi nhấn reset, so sánh giá trị trước/sau.
5. Bỏ tạm `type="button"` khỏi nút Xem trước trong DevTools; thử nhấn và quan sát.
6. Khôi phục `type="button"`; thử thao tác bằng Tab và Enter/Space.

## 16. Tự đối chiếu bài tập

**Bài 1:** Nút **Hiện mô tả** không có `type` nên trong biểu mẫu thông thường nó có thể hoạt động như submit. Nút **Gửi** là submit; nút **Đặt lại** là reset. Cách sửa:

~~~html
<button type="button">Hiện mô tả</button>
~~~

Nút này cần được gắn chức năng hiện mô tả nếu muốn thao tác thật sự có tác dụng.

**Bài 2:** Sau reset, ô `course` trở lại **“HTML”** và checkbox trở lại trạng thái **được chọn**, vì đó là hai giá trị mặc định khai báo bằng `value` và `checked`.

**Bài 3:** Một cách viết:

~~~html
<button type="submit">Gửi đăng ký</button>
<button type="button" id="toggle-instructions">Hiện/ẩn hướng dẫn</button>
<a href="/dieu-khoan">Đọc điều khoản sử dụng</a>
<button type="reset">Khôi phục bộ lọc mặc định</button>
~~~

Để đoạn mã hoạt động thực tế, các nút submit/reset cần form owner, nút hiện/ẩn cần xử lý tương tác, và liên kết cần một trang đích tồn tại. Đoạn trên minh họa **chọn đúng phần tử**, không phải toàn bộ ứng dụng.

**Bài 4:**

~~~html
<form id="post" action="/posts/save" method="post">
  <label for="post-title">Tiêu đề</label>
  <input id="post-title" name="title" value="Học HTML" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>
  <button
    type="submit"
    name="intent"
    value="publish"
    formaction="/posts/publish"
    formmethod="post">
    Xuất bản
  </button>
</form>
~~~

**Bài 5:**

~~~html
<form id="contact" action="/contact" method="post">
  <label for="message">Nội dung</label>
  <textarea id="message" name="message"></textarea>
</form>

<button type="submit" form="contact">Gửi lời nhắn</button>
~~~

`type="submit"` xác định **hành vi gửi**; `form="contact"` xác định **biểu mẫu được gửi**.

**Bài 6:** Ba nút trong ví dụ phần 11 có `button.type` lần lượt là `submit`, `reset`, `button`. Email trống bị constraint validation chặn; khi hợp lệ, listener demo ngăn gửi HTTP và thông báo trong trang. Reset trả option về HTML. Nếu bỏ `type="button"` khỏi nút Xem trước, nó có thể đồng thời chạy xử lý xem trước và kích hoạt submit, là lỗi đang được bài tập minh họa.

## 17. Checklist trước khi xuất bản

- [ ] Mọi `<button>` trong hoặc liên kết với form đã đặt `type` **tường minh** đúng ý định.
- [ ] Dùng `type="submit"` để gửi, `type="reset"` để khôi phục giá trị mặc định, `type="button"` cho thao tác tùy chỉnh.
- [ ] Không dùng `type="false"` hoặc bỏ `type` với ý định “không gửi”.
- [ ] Nút mở trợ giúp/menu không vô tình submit khi nằm trong form.
- [ ] Nút reset thực sự cần thiết, có tên giải thích rõ hậu quả và không làm mất dữ liệu nhập một cách bất ngờ.
- [ ] Nút gửi có tên rõ ràng, và `name`/`value` đúng nếu backend cần phân biệt submitter.
- [ ] Với nút ngoài form, `form="id"` trỏ đến form có ID duy nhất.
- [ ] `formaction`, `formmethod` và các ghi đè khác được kiểm tra, không chuyển dữ liệu nhạy cảm sang URL ngoài ý muốn.
- [ ] Không dựa vào validation phía client thay cho kiểm tra, xác thực và phân quyền ở server.
- [ ] Không gọi `form.submit()` rồi kỳ vọng kiểm tra ràng buộc và sự kiện submit bình thường.
- [ ] Nút có chữ/tên truy cập đủ nghĩa, dùng được bằng Tab, Enter và Space.
- [ ] Không lồng nút trong liên kết hoặc các phần tử tương tác khác.
- [ ] Chỉ báo focus còn nhìn thấy được; trạng thái disabled được sử dụng có chủ đích.
- [ ] Đã thử nút trong DOM, `button.type`, sự kiện `submit`/`reset` và dữ liệu FormData.
- [ ] Giao diện/biểu mẫu thiết yếu vẫn có thể sử dụng khi CSS hoặc JavaScript chưa tải xong.

**Ghi nhớ:** `type="submit"` mang nghĩa **gửi biểu mẫu**, `type="reset"` mang nghĩa **khôi phục giá trị mặc định**, còn `type="button"` là **nút thao tác cần chức năng riêng**. Hãy luôn khai báo `type` tường minh, vì một `<button>` thiếu `type` trong biểu mẫu thường sẽ gửi dữ liệu. Khi chọn đúng loại nút và giữ ngữ nghĩa gốc, biểu mẫu rõ ràng hơn, dễ điều khiển bằng bàn phím và bền vững hơn khi tài nguyên tải chậm hoặc gặp lỗi.
