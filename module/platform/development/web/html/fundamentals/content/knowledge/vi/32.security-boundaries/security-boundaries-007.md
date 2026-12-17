# Giới hạn của hidden input, disabled và xác thực phía trình duyệt

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **ranh giới tin cậy** giữa HTML/DOM trong trình duyệt và HTTP request mà server nhận: trình duyệt giúp nhập liệu, nhưng **không chứng minh quyền, giá, danh tính hay tính đúng đắn**.
- Phân biệt `<input type="hidden">`, thuộc tính toàn cục `hidden`, CSS `display: none`, `disabled` và `readonly` về giao diện, khả năng nhận focus, dữ liệu được gửi và constraint validation.
- Dự đoán các cặp `name=value` của form submission, bao gồm trường ẩn, điều khiển disabled, trường readonly, checkbox bỏ chọn và điều khiển trong `<fieldset disabled>`.
- Hiểu vì sao `required`, `type="email"`, `pattern`, `min`/`max`, `accept` và JavaScript validation **không thay thế việc xác thực dữ liệu, kiểm tra quyền, ràng buộc nghiệp vụ ở server**.
- Sử dụng `willValidate`, `ValidityState`, `checkValidity()`, `reportValidity()` và phân biệt `novalidate`/`formnovalidate`/`form.submit()`/`form.requestSubmit()`.
- Nhận diện nguy cơ IDOR/BOLA, mass assignment, giá hoặc vai trò đặt trong hidden input, sự nhầm lẫn về CSRF token, tham số trùng tên và thiếu kiểm tra quyền ở cấp đối tượng.
- Viết form có nhãn và hướng dẫn rõ, gửi được **không cần JavaScript**; thiết kế phản hồi lỗi phía server dễ hiểu và không làm lộ thông tin.
- Kiểm tra hành vi bằng `FormData`, DevTools Network/Elements và một hệ thống thử nghiệm được phép sử dụng.
- Lập checklist server: xác thực, phân quyền, parse/schema/size, chống CSRF khi cần, lấy dữ liệu có thẩm quyền, ghi dữ liệu an toàn và trả phản hồi hợp lệ.

Bài thuộc chương **Ranh giới bảo mật** của module **WEB_HTML**. Module tập trung vào HTML ngữ nghĩa, dễ tiếp cận, form, liên kết, bảng và đa phương tiện; đồng thời giải thích DOM, tài nguyên và cách một trang vẫn hữu dụng khi mạng, CSS hoặc JavaScript chậm/lỗi. Ở đây, ta học cách giữ **trải nghiệm nhập liệu tốt** mà không nhầm các lựa chọn giao diện với **biện pháp bảo mật ở backend**.

> **Nguyên tắc:** Mọi giá trị từ trình duyệt vượt qua một ranh giới không tin cậy. `hidden` không phải bí mật, `disabled` không phải khóa quyền, `readonly` không phải chữ ký, và “trình duyệt báo valid” không phải xác nhận của server.

## 1. Phân biệt tương tác trên browser và quyền tại server

Ví dụ biểu mẫu:

~~~html
<form action="/dang-ky" method="post">
  <input type="hidden" name="plan_id" value="basic">
  <input type="hidden" name="price" value="100000">

  <label for="email">Email (bắt buộc)</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Đăng ký</button>
</form>
~~~

Trong luồng nhập liệu bình thường, browser giúp người dùng điền email, kiểm tra cú pháp `type="email"` và gửi `plan_id`/`price` từ hidden inputs. Nhưng backend **không thể chỉ dựa vào request này** để kết luận:

- Gói chắc chắn là `basic` hay giá chắc chắn là 100.000 đồng.
- Địa chỉ email tồn tại hoặc do người gửi sở hữu.
- Người gửi đã đăng nhập hay có quyền mua/sửa gói.
- Người gửi đã thực sự bấm nút “Đăng ký” của UI chính thức.
- Mọi field đều đã đi qua HTML constraint validation.
- Hệ thống đã có quyền trừ tiền hoặc cập nhật đơn hàng.

Người dùng có thể kiểm tra/chỉnh DOM trong trình duyệt của họ; một client HTTP khác cũng có thể gửi request đến cùng endpoint mà **không hề đọc HTML**. Điều cần bảo vệ là server và dữ liệu phía sau, không phải khả năng người dùng mở DevTools.

### 1.1. Sơ đồ ranh giới

~~~text
Máy chủ trả tài liệu HTML
           │
           ▼
 Trình duyệt tạo DOM và hiển thị form
   ├─ hidden / disabled / readonly
   ├─ required / pattern / min / max
   └─ JS kiểm tra để phản hồi nhanh
           │
           │ Client có thể gửi giá trị khác
           ▼
        HTTP request
           │
  ===== RANH GIỚI TIN CẬY =====
           │
           ▼
  Backend xử lý theo quyền đã chứng thực
   ├─ xác thực danh tính
   ├─ phân quyền trên hành động và đối tượng
   ├─ parse, giới hạn độ dài/số lượng
   ├─ validate kiểu và schema
   ├─ kiểm tra nghiệp vụ, nguồn dữ liệu đáng tin
   ├─ chống CSRF nếu áp dụng
   ├─ truy vấn/ghi nhất quán
   └─ phản hồi thành công hoặc lỗi
~~~

**HTTPS** giúp bảo mật kênh truyền, nhưng không khiến dữ liệu do chính client tạo ra trở thành có thể tin tưởng. Một request hợp lệ về TLS vẫn có thể chứa giá trị không hợp lệ hoặc thao tác trái quyền.

### 1.2. Bốn câu hỏi phải tách

| Câu hỏi | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Người dùng biết phải nhập gì và nhập có dễ không? | HTML/CSS/JS và khả năng tiếp cận. | `<label>`, hướng dẫn, phản hồi validation. |
| Dữ liệu có đúng kiểu/định dạng không? | Browser hỗ trợ UX; **server kiểm tra lại**. | Email có cú pháp đúng, số lượng 1–20. |
| Người gửi có quyền thực hiện trên đối tượng này không? | **Server** theo session/chính sách. | Có được sửa tài liệu mang ID `DOC-204` không? |
| Giá, vai trò, trạng thái nghiệp vụ có đúng không? | **Server / hệ thống có thẩm quyền**. | Giá lấy từ catalog, quyền từ chính sách truy cập. |

HTML native vẫn rất có giá trị: label, kiểm tra sớm, bàn phím di động phù hợp, form submit không JS, công nghệ hỗ trợ nhận biết trạng thái. **Không bỏ kiểm tra browser vì server đã có validation**; hai lớp giải quyết hai bài toán khác nhau.

## 2. `<input type="hidden">`: gửi thông tin không hiển thị, không phải bí mật

### 2.1. Một hidden input hoạt động thế nào?

~~~html
<form action="/tai-lieu/sua" method="post">
  <input type="hidden" name="document_id" value="DOC-204">

  <label for="document-title">Tên tài liệu</label>
  <input
    id="document-title"
    name="title"
    value="Hướng dẫn HTML"
    required>

  <button type="submit">Lưu thay đổi</button>
</form>
~~~

`type="hidden"` tạo một điều khiển **không được vẽ như ô người dùng nhập** và không nhận focus theo cách thông thường. Nếu có `name`, không bị disabled và thỏa những điều kiện khác của thuật toán form submission, cặp dữ liệu của nó **vẫn được gửi**.

Những ứng dụng hợp lệ:

- Mang ID bản ghi như **tham chiếu** cho server tra cứu.
- Mang mã phiên bản để server kiểm tra xung đột cập nhật.
- Mang ngữ cảnh biểu mẫu cần server xác nhận.
- Mang token CSRF ngẫu nhiên được server tạo và **kiểm tra** theo cơ chế phù hợp.
- Mang metadata phục vụ luồng thao tác, **không dùng thay quyết định quyền**.

Hidden input **không cấp quyền, không mã hóa, không bí mật và không ràng buộc server phải nhận đúng giá trị do chính server render**.

### 2.2. Người dùng vẫn có thể xem và sửa

Trên một trang thử nghiệm do bạn kiểm soát:

~~~js
const field = document.querySelector(
  'input[name="document_id"]'
);

console.log(field.value); // "DOC-204"
field.value = "DOC-205";
~~~

Đây chỉ là minh họa trạng thái **trong DOM của người dùng**. Không dùng thao tác này trên hồ sơ không thuộc quyền kiểm thử. Backend phải xác minh người gửi **được phép thao tác với ID đã gửi**, kể cả khi ID có vẻ “khó đoán”.

Giá trị hidden có thể thấy ở HTML source, Elements, Network request payload hoặc `FormData`. **Không chứa mật khẩu, private API keys, access token bí mật dài hạn, thông tin cá nhân không được phép tiết lộ** trong hidden input.

### 2.3. Hidden input không được constraint validation

~~~html
<form action="/nhan" method="post">
  <!-- Ví dụ sai: required/pattern không bảo vệ hidden input -->
  <input
    type="hidden"
    name="record_id"
    value=""
    required
    pattern="[0-9]{6}">

  <label for="display-name">Tên</label>
  <input id="display-name" name="name" required>

  <button type="submit">Gửi</button>
</form>
~~~

Theo HTML Standard, input ở **Hidden state bị loại khỏi constraint validation**. Browser không bắt hidden input phải thỏa `required` hay `pattern` giống input text. Nếu `record_id` rỗng, sai hoặc vắng mặt, **server** phải tự xử lý. Property `willValidate` của hidden input là `false`.

### 2.4. `type="hidden"` không giống `hidden` hay CSS ẩn

~~~html
<!-- Input ở Hidden state -->
<input type="hidden" name="source" value="article">

<!-- Input text bị ẩn bởi global attribute -->
<input type="text" hidden name="internal_note" value="example">

<!-- Input text bị ẩn bằng CSS -->
<input
  type="text"
  name="other_note"
  value="example"
  style="display: none">
~~~

- `type="hidden"` là **loại input** đặc biệt, bị loại khỏi constraint validation.
- Global `hidden` nói phần tử không được trình bày thông thường, **không đổi `type="text"` thành Hidden state**.
- CSS `display: none` điều khiển render, **không phải cơ chế kiểm tra hoặc bảo mật**.
- Một điều khiển ẩn bằng CSS/global hidden vẫn có thể tham gia form submission tùy loại, `name`, disabledness và các điều kiện khác.
- Không dùng input `required` bị ẩn khỏi giao diện để bắt người dùng giải lỗi họ không thể tương tác.

Cả ba trường hợp đều có thể đọc từ DOM/HTML. **Không cách nào giữ một giá trị bí mật khỏi người điều khiển browser**.

### 2.5. Trường `_charset_` là trường hợp đặc biệt

Một hidden input có `name="_charset_"` có quy tắc riêng khi form được gửi: nó được dùng để biểu diễn **character encoding** của submission theo thuật toán HTML. Đây là một ngoại lệ về xử lý giá trị, **không** liên quan đến việc chứng minh quyền hoặc bí mật. Trong form thông thường, hãy cấu hình UTF-8 đúng ở HTML/server và parse request đúng encoding.

## 3. `disabled`: không thao tác và thường không được gửi

### 3.1. Sự hiện diện của thuộc tính là đủ để disabled

~~~html
<label for="locked-code">Mã tham chiếu</label>
<input
  id="locked-code"
  name="reference_code"
  value="REF-204"
  disabled>
~~~

Khi disabled hiệu lực:

- Người dùng thường **không thể chỉnh** control.
- Control thường **không nhận keyboard focus**.
- Nó không tham gia **constraint validation**.
- Nó **không được gửi** như entry của form.
- Browser thường hiển thị kiểu không khả dụng.

`disabled` là **boolean content attribute**:

~~~html
<!-- VẪN bị disabled, vì thuộc tính có mặt -->
<input name="code" value="REF-204" disabled="false">
~~~

Muốn bật lại, bỏ thuộc tính hoặc dùng `input.disabled = false` bằng JS. **Dù UI disabled, client vẫn có thể tự tạo một request có tên `code`**; server phải kiểm tra dữ liệu như bình thường.

### 3.2. FormData không chứa input disabled

~~~html
<form id="check-form">
  <label for="email">Email</label>
  <input id="email" name="email" value="an@example.org">

  <label for="plan">Gói đã chọn</label>
  <input
    id="plan"
    name="plan"
    value="basic"
    disabled>

  <button type="submit">Tiếp tục</button>
</form>
~~~

~~~js
const form = document.getElementById("check-form");
const data = new FormData(form);

console.log(data.get("email")); // "an@example.org"
console.log(data.has("plan"));  // false
~~~

Nếu server cần biết gói nào được chọn, có thể:

1. **Ưu tiên** suy từ phiên hoặc trạng thái workflow phía server khi có thể.
2. Hiển thị gói như văn bản, dùng hidden ID làm **tham chiếu để kiểm tra lại** khi thật sự cần.
3. Cho phép chọn gói qua radio/`<select>` nếu đó là quyết định được ủy quyền cho người dùng; server phải kiểm tra gói có tồn tại, còn hiệu lực và người dùng được phép chọn.

**Không gửi giá bằng một input disabled rồi kỳ vọng server nhận được giá. Không chuyển giá đó thành hidden rồi xem là giá đáng tin.**

### 3.3. `<fieldset disabled>` và ngoại lệ `<legend>`

~~~html
<form id="review-form">
  <fieldset disabled>
    <legend>Thông tin đang khóa</legend>

    <label for="locked-name">Họ tên</label>
    <input id="locked-name" name="name" value="Lê An">

    <label for="locked-mail">Email</label>
    <input
      id="locked-mail"
      name="email"
      value="an@example.org">
  </fieldset>

  <button type="submit">Tiếp tục</button>
</form>
~~~

Các input hậu duệ của fieldset có thể bị disabled **hiệu lực** dù chính nó **không có** thuộc tính `disabled`:

~~~js
const name = document.getElementById("locked-name");

console.log(name.hasAttribute("disabled")); // false
console.log(name.matches(":disabled"));     // true
~~~

Quy tắc HTML có **ngoại lệ** cho hậu duệ thuộc `<legend>` con đầu tiên của fieldset bị disabled. Vì vậy, nói “mọi hậu duệ luôn disabled” là quá rộng. Khi kiểm tra trải nghiệm/entry list, hãy đánh giá **disabledness hiệu lực**, không chỉ xem thuộc tính trực tiếp.

### 3.4. Không phải niêm phong bảo mật

~~~html
<label for="total-price">Tổng tiền hiển thị</label>
<input
  id="total-price"
  value="500000"
  disabled>
~~~

Backend **không thể kết luận** tổng tiền trong input này được xác nhận, không thể sửa hay đã thanh toán. Đây chỉ là cách trình bày; giá và số tiền thực phải được tính hoặc truy vấn từ **nguồn dữ liệu có thẩm quyền tại server**, theo trạng thái đơn hàng hợp lệ.

Một control disabled cũng **không giúp giấu thông tin**: giá trị vẫn hiện trong DOM/source. Vì disabled thường bị bỏ qua trong thứ tự Tab, cần cung cấp lý do khóa hoặc cách tiếp tục bằng văn bản nếu điều đó quan trọng.

## 4. `readonly`: thường gửi được, nhưng không chứng minh tính đúng đắn

### 4.1. So sánh hai trường

~~~html
<form id="readonly-demo" action="/cap-nhat" method="post">
  <label for="read-code">Mã tham chiếu</label>
  <input
    id="read-code"
    name="reference_code"
    value="REF-204"
    readonly>

  <label for="disabled-code">Mã chỉ hiển thị</label>
  <input
    id="disabled-code"
    name="other_code"
    value="REF-205"
    disabled>

  <button type="submit">Tiếp tục</button>
</form>
~~~

~~~js
const data = new FormData(
  document.getElementById("readonly-demo")
);

console.log(data.get("reference_code")); // "REF-204"
console.log(data.has("other_code"));      // false
~~~

| Tiêu chí | `readonly` trên loại hỗ trợ | `disabled` |
| --- | --- | --- |
| Người dùng chỉnh theo tương tác thường? | Không. | Không. |
| Thường có thể nhận focus? | **Có**. | **Không**. |
| Form submission thông thường? | **Có**, nếu đủ điều kiện. | **Không**. |
| Constraint validation khi thuộc tính hiệu lực? | Không. | Không. |
| Script/client có thể sửa không? | **Có**. | **Có**. |
| Biện pháp giữ bí mật/phân quyền? | **Không**. | **Không**. |

### 4.2. `readonly` không áp dụng cho mọi điều khiển

Các loại input dạng text (như `text`, `email`, `number`, `date`) và `textarea` có thể hỗ trợ readonly. Nhưng `readonly` **không khóa** `<select>`, checkbox, radio, file input hay button theo quy tắc dành cho text input.

Ví dụ **không dùng để bảo vệ checkbox**:

~~~html
<label>
  <input type="checkbox" name="accept" readonly>
  Tôi đồng ý
</label>
~~~

Đừng trông chờ readonly ngăn người dùng chọn checkbox. Thiết kế control/flow đúng tính năng và kiểm tra server.

### 4.3. Readonly và required không là cơ chế kiểm tra dữ liệu

~~~html
<label for="account-id">Mã tài khoản</label>
<input
  id="account-id"
  name="account_id"
  value=""
  readonly
  required>
~~~

Trong trường hợp readonly hiệu lực, control bị loại khỏi constraint validation; `required` không khiến server nhận một mã tài khoản hợp lệ. Backend nên lấy định danh người dùng từ **session/chủ thể đã xác thực** hoặc kiểm tra độc lập mã được gửi cùng quyền liên quan.

Nếu người dùng chỉ cần **đọc** một giá trị và server không cần nhận lại, sử dụng HTML văn bản:

~~~html
<dl>
  <dt>Gói</dt>
  <dd>Cơ bản</dd>
  <dt>Giá hiển thị</dt>
  <dd>100.000 đồng</dd>
</dl>
~~~

Loại bỏ những field gửi lại không cần thiết giúp giảm khả năng backend vô tình tin giá hoặc trạng thái từ client.

## 5. So sánh hidden, CSS ẩn, disabled và readonly

| Cách khai báo | Trình bày/nhận focus thông thường | Có thể xuất hiện trong form data nếu có `name`? | Tham gia native constraint validation? | Có bảo vệ dữ liệu? |
| --- | --- | --- | --- | --- |
| `<input type="hidden">` | Không trình bày như control, không focus. | **Có**, nếu không disabled và đủ điều kiện. | **Không**. | Không. |
| `<input hidden type="text">` | Global `hidden` làm phần tử không được trình bày bình thường. | **Có thể** theo quy tắc control. | Không tự thành Hidden state; còn phụ thuộc loại và tình huống. | Không. |
| `<input style="display:none">` | CSS không vẽ phần tử. | **Có thể** theo quy tắc control. | CSS không tự loại control khỏi validation. | Không. |
| `<input disabled>` | Không thao tác/focus bình thường. | **Không**. | **Không**. | Không. |
| `<input readonly>` trên loại hỗ trợ | Thường vẫn hiển thị/focus nhưng không sửa. | **Có** nếu đủ điều kiện. | **Không** trong trạng thái readonly hiệu lực. | Không. |
| `<input type="email" required>` | Ô nhập có bàn phím/validation phù hợp. | **Có** nếu đủ điều kiện. | **Có** nếu không bị loại. | Không; giúp UX. |

Bảng nói về **hành vi form thông thường**, không khái quát mọi tình huống của HTML Standard. `fieldset disabled`, loại control, form owner, tên field, submitter và trạng thái checkbox/radio đều có thể tác động.

### 5.1. `type="password"` cũng không tạo một bí mật không thể đọc

~~~html
<label for="new-password">Mật khẩu</label>
<input
  id="new-password"
  name="password"
  type="password"
  autocomplete="new-password">
~~~

`type="password"` che ký tự trên giao diện nhập; nó **không mã hóa giá trị trong DOM**, không ngăn phần mềm trên client quan sát và không tự bảo vệ đường truyền. Dùng **HTTPS**, xác thực và chính sách lưu trữ mật khẩu phía server; tránh đưa mật khẩu trong hidden input, response HTML, log hoặc URL.

### 5.2. Không tạo field bắt buộc nhưng bị ẩn khỏi UI

~~~html
<!-- Thiết kế gây khó dùng -->
<input
  type="email"
  name="contact"
  hidden
  required>
~~~

Một input vẫn là loại email nhưng bị ẩn khỏi trải nghiệm nhập có thể gây lỗi validation người dùng không biết sửa ở đâu. Nếu server cần contact, hãy cung cấp trường **có nhãn và có thể thao tác**, hoặc để server lấy địa chỉ từ hồ sơ đã xác thực theo quyền. **Không coi `hidden` và `disabled` là cách sửa một form thiếu dữ liệu.**

## 6. Dữ liệu nào thật sự được gửi? `FormData` và successful controls

Browser không sao chép nguyên HTML thành request. Nó xây dựng danh sách **các entry tên–giá trị** theo thuật toán form, dựa trên form owner và trạng thái hiện tại của những control đủ điều kiện.

### 6.1. Thí nghiệm một form

~~~html
<form id="sample-form" action="/nhan" method="post">
  <input type="hidden" name="step" value="review">

  <label for="full-name">Họ và tên</label>
  <input
    id="full-name"
    name="full_name"
    value="Lê An">

  <label for="locked">Mã khóa</label>
  <input
    id="locked"
    name="locked"
    value="REF-204"
    disabled>

  <label for="readonly-ref">Mã đọc được</label>
  <input
    id="readonly-ref"
    name="reference"
    value="REF-204"
    readonly>

  <label>
    <input
      id="updates"
      type="checkbox"
      name="updates"
      value="yes">
    Nhận cập nhật
  </label>

  <button type="submit" name="intent" value="save">
    Lưu
  </button>
</form>
~~~

Nếu checkbox chưa chọn, JS sau khi DOM đã có:

~~~js
const form = document.getElementById("sample-form");
const data = new FormData(form);

console.table([...data.entries()]);
~~~

Các entry kỳ vọng:

| Tên | Giá trị |
| --- | --- |
| `step` | `review` |
| `full_name` | `Lê An` |
| `reference` | `REF-204` |

Không có `locked` vì disabled, không có `updates` vì checkbox bỏ chọn. Cũng không có `intent` khi chỉ tạo `new FormData(form)` **không chỉ định submitter**. Khi người dùng thật sự bấm nút có `name="intent"`, dữ liệu của nút **submitter đó** có thể tham gia request theo thuật toán. API `new FormData(form, submitButton)` được trình duyệt hiện đại hỗ trợ để mô phỏng việc có submitter, nhưng nên kiểm tra môi trường.

### 6.2. Trạng thái hiện tại không nhất thiết bằng thuộc tính ban đầu

Nếu người dùng đổi tên thành “Lê Bình”:

~~~js
const input = document.getElementById("full-name");

console.log(input.getAttribute("value")); // thường "Lê An"
console.log(input.value);                 // "Lê Bình" sau khi nhập
~~~

Form sử dụng **giá trị hiện tại** khi xây entry. Tương tự:

- Checkbox bỏ chọn **không tạo cặp dữ liệu**; nếu checkbox checked nhưng không khai báo `value`, giá trị mặc định thường là `on`.
- Radio group đóng góp lựa chọn hiện tại theo quy tắc.
- `<select>` và `<textarea>` dùng giá trị đang được chọn/nhập.
- Input không có `name` thường không đóng góp cặp tên–giá trị.
- Input disabled không đóng góp entry dù vẫn có `value` trong DOM.
- Control ở ngoài DOM subtree của `<form>` có thể thuộc form nhờ `form="id"`.
- Nút bấm submitter có `name`/`value` có thể đóng góp khi được sử dụng để gửi.

### 6.3. Vắng mặt khác rỗng

Nếu backend không nhận key `newsletter`, nguyên nhân có thể là checkbox bỏ chọn, disabled, thiếu `name`, không thuộc form, hoặc client cố ý bỏ đi. Nó **không tự có nghĩa** “người dùng đã xác nhận không nhận tin” trong tất cả nghiệp vụ.

Khi nhận request:

~~~text
field không tồn tại
field tồn tại nhưng là chuỗi rỗng
field tồn tại với chuỗi "false"
field tồn tại với nhiều giá trị
field tồn tại nhưng sai loại
~~~

là **các tình huống khác nhau**. Server phải chọn chính sách cho từng field.

### 6.4. Tên trùng có thể gây hiểu nhầm

~~~html
<input type="hidden" name="plan" value="basic">

<label for="plan-choice">Gói</label>
<select id="plan-choice" name="plan">
  <option value="basic">Cơ bản</option>
  <option value="plus">Nâng cao</option>
</select>
~~~

Form có thể tạo **nhiều entry cùng tên `plan`**. Một framework có thể chọn giá trị đầu, giá trị cuối hoặc mảng theo cách parse/cấu hình; không có quy tắc chung “hidden luôn thắng” cho mọi backend.

Phần bảo mật cần quy định **số lần xuất hiện được phép** của field, tránh kiểu nhập nhằng tham số. Với `plan` được kỳ vọng chỉ có một giá trị, server nên **từ chối nhiều giá trị ngoài dự kiến** thay vì lặng lẽ lấy giá trị bất kỳ.

### 6.5. FormData không phải bằng chứng phía server

~~~js
const data = new FormData(form);
console.log(data.get("reference"));
~~~

Console giúp học viên **quan sát những gì browser thông thường chuẩn bị gửi**. Nhưng nó không xác nhận request cuối cùng là gì nếu script khác thay đổi form sau đó, trình duyệt dùng submitter khác, hoặc client gửi request thủ công. DevTools Network cung cấp request thực; backend vẫn không được tin dữ liệu chưa kiểm tra.

## 7. Constraint validation: phản hồi sớm, không bảo vệ backend

HTML có thể kiểm tra nhiều lỗi nhập liệu:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email (bắt buộc)</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <label for="quantity">Số lượng</label>
  <input
    id="quantity"
    name="quantity"
    type="number"
    min="1"
    max="20"
    step="1"
    required>

  <label for="code">Mã gồm sáu chữ số</label>
  <input
    id="code"
    name="code"
    inputmode="numeric"
    pattern="[0-9]{6}"
    required>

  <button type="submit">Gửi</button>
</form>
~~~

Trình duyệt có thể ngăn submit tương tác khi email trống/sai cú pháp, số ngoài giới hạn hoặc mã không khớp `pattern`. Nhưng những kiểm tra này **không chứng minh**:

- Email đã được xác minh quyền sở hữu.
- Số lượng có thể mua với tồn kho thực.
- Mã sáu chữ số thuộc người gửi.
- Phí phải thanh toán được tính đúng.
- Payload không bị sửa ngoài trình duyệt.
- Mọi field đều có giá trị hợp lệ ở server.

### 7.1. Các ràng buộc phổ biến và giới hạn

| HTML/API | Hữu ích cho UX | Máy chủ còn phải kiểm tra |
| --- | --- | --- |
| `required` | Bắt trường không được trống theo luật tương ứng. | Field có tồn tại, không chỉ có chuỗi rỗng/khoảng trắng nếu nghiệp vụ cấm. |
| `type="email"` | Kiểm tra cú pháp email. | Format theo quy tắc nghiệp vụ, xác nhận địa chỉ nếu cần. |
| `type="url"` | Kiểm tra cú pháp URL. | URL scheme, host, chống SSRF nếu backend truy cập URL, quyền. |
| `min`, `max`, `step` | Giới hạn giá trị số/ngày ở loại phù hợp. | Parse kiểu an toàn, range, tồn kho/giới hạn nghiệp vụ. |
| `pattern` | So khớp regex theo quy tắc HTML ở input phù hợp. | Định dạng thật và quyền; không thay output encoding. |
| `minlength`, `maxlength` | Hỗ trợ giới hạn độ dài khi nhập. | Giới hạn bytes/Unicode, request size, database field limits. |
| `accept` trên file input | Gợi ý loại tệp cho bộ chọn. | Nội dung thật, kích thước, MIME, an toàn tệp. |
| `multiple` | Cho phép nhiều lựa chọn. | Số phần tử tối đa, tính hợp lệ từng phần tử. |

**Chi tiết:** HTML `minlength`/`maxlength` liên quan đến dữ liệu **người dùng nhập** và không nhất thiết được kiểm tra nếu giá trị được script gán bằng `.value`. Vì vậy không thể dùng `checkValidity()` sau một phép gán tự động để thay schema phía server.

### 7.2. `willValidate` và `ValidityState`

~~~js
const email = document.getElementById("email");
const hidden = document.querySelector(
  'input[type="hidden"]'
);

console.log(email.willValidate);  // thường true nếu đủ điều kiện
console.log(hidden?.willValidate);// false nếu hidden tồn tại

console.log(email.validity.valueMissing);
console.log(email.validity.typeMismatch);
console.log(email.validity.valid);
console.log(email.validationMessage);
~~~

- `willValidate`: control có là **ứng viên** của constraint validation không?
- `validity`: các cờ trạng thái như `valueMissing`, `typeMismatch`, `rangeOverflow`, `patternMismatch`.
- `validationMessage`: thông điệp browser có thể công bố theo ngôn ngữ/ngữ cảnh.

`willValidate === false` **không** đồng nghĩa “an toàn” hay “được phép”; hidden, disabled hoặc readonly phù hợp đều có thể bị loại khỏi validation.

### 7.3. `checkValidity()` và `reportValidity()`

~~~js
const form = document.querySelector("form");

const passes = form.checkValidity();
console.log("Hợp lệ theo browser:", passes);

if (!passes) {
  form.reportValidity();
}
~~~

- `checkValidity()` đánh giá constraint theo API, trả boolean; có thể phát `invalid` ở control sai.
- `reportValidity()` kiểm tra tương tác và có thể hiển thị phản hồi của browser.
- Cả hai là API **phía client**, không chạy validation của server.

### 7.4. `setCustomValidity()` chỉ là trạng thái lỗi của browser

~~~js
const code = document.getElementById("code");

function validateCode() {
  const valid = /^[0-9]{6}$/.test(code.value);

  code.setCustomValidity(
    valid ? "" : "Hãy nhập đúng sáu chữ số."
  );
}

code.addEventListener("input", validateCode);
validateCode();
~~~

Nếu đặt thông báo lỗi không rỗng, trường tiếp tục có trạng thái invalid cho tới khi **xóa bằng `setCustomValidity("")`** hoặc xử lý thích hợp. Đây là ví dụ tăng cường UX; backend vẫn phải kiểm tra mã và quyền.

### 7.5. Không chỉ dựa CSS `:valid`/`:invalid`

~~~css
input:invalid {
  border: 2px solid crimson;
}
~~~

Chỉ tô viền đỏ **không đủ** để giải thích lỗi. Dùng label, hướng dẫn, thông báo bằng chữ, liên kết lỗi đến field. Với form không JS, server vẫn có thể render lại trang kèm lỗi khi nhận request sai.

## 8. Các đường gửi request có thể bỏ qua validation tương tác

Không cần lợi dụng lỗ hổng trình duyệt: HTML và JavaScript **đã có những cơ chế hợp lệ** không chạy constraint validation trước request.

### 8.1. `novalidate`

~~~html
<form action="/dang-ky" method="post" novalidate>
  <label for="new-email">Email</label>
  <input id="new-email" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
~~~

`novalidate` bỏ **interactive constraint validation của form** trong luồng submit. Nó không bảo server ngừng kiểm tra; thường được dùng khi ứng dụng muốn **server trả lỗi có cấu trúc** hoặc thiết kế validation khác.

### 8.2. `formnovalidate` trên submitter

~~~html
<form action="/bai-viet" method="post">
  <label for="title">Tiêu đề khi xuất bản</label>
  <input id="title" name="title" required>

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

Nhấn “Lưu bản nháp” có thể bỏ constraint validation trong browser, nhưng server **vẫn phải kiểm tra quyền tạo draft, giới hạn dữ liệu và bảo vệ nội dung**. Cặp `intent=draft` chỉ là **dữ liệu client gửi**, không phải bằng chứng được phép thực hiện workflow đó.

### 8.3. `form.submit()` và `requestSubmit()`

~~~js
const form = document.querySelector("form");
const submitter = form.querySelector(
  'button[type="submit"]'
);

// Hai cách dưới đây dùng để so sánh; KHÔNG chạy liên tiếp
// trong một lần thử để tránh gửi hai request.

// Cơ chế cũ: bỏ submit event và validation tương tác.
form.submit();

// Mô phỏng submit qua một submitter thật,
// bao gồm validation phù hợp.
form.requestSubmit(submitter);
~~~

`form.submit()` theo API bỏ qua constraint validation và `submit` event thông thường. `requestSubmit()` hoạt động theo luồng tương tự nhấn submitter, xét `formnovalidate`/`novalidate` khi có.

Client `fetch()`, HTTP library và các công cụ request có thể gửi dữ liệu **mà không cần bất cứ validation HTML nào**.

### 8.4. Hidden/disabled/readonly không tham gia validation

~~~html
<form action="/nhan" method="post">
  <input type="hidden" name="record" value="">
  <input name="read_ref" value="" readonly>
  <input name="blocked_ref" value="" disabled>

  <label for="note">Ghi chú</label>
  <input id="note" name="note" required>

  <button type="submit">Gửi</button>
</form>
~~~

Form có thể hợp lệ **theo những control là ứng viên** mặc dù hidden `record` rỗng, readonly không có giá trị, disabled không được gửi. Backend không thể suy “nút gửi đã chạy nghĩa là tất cả field nó cần đã được kiểm tra”.

### 8.5. Nguyên tắc xử lý kết quả

~~~text
Browser validation
  → giúp phát hiện lỗi nhập vô tình

HTTP request
  → dữ liệu client không đáng tin

Server syntax/schema validation
  → dữ liệu hiểu được, đúng giới hạn

Server authentication/authorization
  → chủ thể có quyền với hành động/đối tượng

Server business validation
  → trạng thái workflow, tồn kho, giá, quyền ghi

Transaction + response
  → quyết định có thực sự thay đổi dữ liệu
~~~

**Không dùng việc nút submit được bật, form có `:valid` hay hidden ID trông đúng để kết luận nghiệp vụ thành công.**

## 9. Các lỗi bảo mật phát sinh khi tin hidden, disabled hoặc browser validation

### 9.1. Hidden ID và IDOR/BOLA

~~~html
<form action="/tai-lieu/cap-nhat" method="post">
  <input
    type="hidden"
    name="document_id"
    value="DOC-204">

  <label for="new-title">Tiêu đề</label>
  <input
    id="new-title"
    name="title"
    required>

  <button type="submit">Lưu</button>
</form>
~~~

Nếu server chỉ lấy `document_id` rồi cập nhật bản ghi, **không kiểm tra người gửi có quyền trên đối tượng đó**, hệ thống có nguy cơ **Insecure Direct Object Reference (IDOR)** hoặc **Broken Object Level Authorization (BOLA)**. ID có thể là số liên tiếp, UUID hoặc slug khó đoán: **khó đoán không thay thế quyền truy cập**.

Thiết kế đúng:

~~~text
Người dùng đã xác thực
      │
      ▼
POST yêu cầu sửa document_id
      │
      ▼
Server kiểm tra session, xác định principal/tenant
      │
      ▼
Truy vấn document trong phạm vi người dùng có quyền
      │
      ├─ Không được phép → từ chối theo chính sách
      │
      └─ Được phép → kiểm tra title → cập nhật
~~~

Hãy thiết kế truy vấn/logic phân quyền sao cho **không thể cập nhật đối tượng bên ngoài phạm vi được phép** chỉ bằng thay ID ở request.

### 9.2. Hidden giá/chiết khấu không phải nguồn giá đáng tin

~~~html
<input type="hidden" name="product_id" value="course-basic">
<input type="hidden" name="price" value="100000">
<input type="hidden" name="discount" value="0">
~~~

Không dùng `price`, `discount` được gửi từ client để quyết định số tiền thu thực. Nên:

1. Nhận `product_id` làm tham chiếu.
2. Server kiểm tra sản phẩm còn được bán, gói đã chọn hợp lệ.
3. Tính giá/chiết khấu theo catalog, chính sách, voucher đã kiểm tra quyền và trạng thái.
4. Kiểm tra giới hạn số lượng, tồn kho/điều kiện nghiệp vụ.
5. Chốt số tiền trong giao dịch có tính nhất quán, không tin giá trên UI.

Giá hiển thị trên trang là **thông tin cho người dùng**, không phải chứng cứ do client tự ký.

### 9.3. Disabled role không chứng minh vai trò

~~~html
<label for="role">Vai trò tài khoản</label>
<input
  id="role"
  name="role"
  value="member"
  disabled>
~~~

Input này không được gửi trong luồng submit thông thường. Nhưng kể cả client gửi thêm `role=admin`, backend **không được cấp quyền** dựa vào field client tự tạo. Vai trò thực phải dựa trên chính sách/phân quyền server, những thao tác đổi vai trò phải có endpoint và quyền riêng.

### 9.4. Mass assignment khi binding mọi request field

Một lỗi thiết kế:

~~~text
POST /profile
  displayName = "An"
  role = "admin"
  accountOwnerId = "other-user"

Backend làm:
  updateUser(request.body)
~~~

Nếu framework tự map mọi key sang field của model mà không kiểm soát, client có thể tác động vào **thuộc tính đáng lẽ không được phép sửa**. Đây là **mass assignment**.

Cách tiếp cận an toàn:

~~~text
allowedUpdates = {
  displayName: validateDisplayName(request.displayName),
  biography: validateBiography(request.biography)
}

update profile trong phạm vi principal có quyền
// Không bind role / ownerId / balance từ request này.
~~~

Đây là **pseudocode** mô tả allowlist, không phải code backend chạy trực tiếp. Dùng DTO hoặc schema liệt kê field được phép và **kiểm tra quyền đối tượng**. Allowlist field không thay phân quyền, và phân quyền không thay schema.

### 9.5. Trùng tên/tham số dư và cách parse mơ hồ

~~~text
plan=basic&plan=plus
role=member&role=admin
quantity=2&quantity=100000
~~~

Tùy backend, một key có nhiều giá trị có thể được parse thành first/last/array. Nếu logic kiểm tra một giá trị nhưng logic thực thi dùng giá trị khác, có thể sinh lỗi nghiêm trọng. Server cần **quy tắc duy nhất**: field nào scalar, field nào danh sách, tối đa bao nhiêu phần tử, chấp nhận key lạ không.

### 9.6. Kiểm tra phía client không bảo vệ transaction

Một form có:

~~~html
<input type="number" name="quantity" min="1" max="20">
~~~

Backend vẫn phải kiểm tra lượng thực, tồn kho, quyền mua, giá và trạng thái đơn hàng **ngay khi ghi giao dịch**. Nếu kiểm tra trước nhưng trạng thái có thể thay đổi do request song song, cần transaction/locking/constraint phù hợp; HTML validation không giải quyết race conditions.

### 9.7. Lỗi phân biệt kiểm tra dữ liệu và phân quyền

Hai request có thể cùng `document_id=DOC-204`, `title` đúng định dạng. Một request đến từ người sở hữu, một request từ người không được phép. **Schema validation** giống nhau không quyết định quyền; server phải **kiểm tra principal và quan hệ với đối tượng**.

Các câu hỏi khác nhau:

- Input có đúng định dạng? → Validation.
- Đối tượng có tồn tại? → Lookup.
- Người gửi có được biết đối tượng tồn tại không? → Chính sách tiết lộ thông tin.
- Người gửi có được sửa nó không? → Authorization.
- Thao tác có hợp lệ ở trạng thái hiện tại không? → Business rules.

**Không trả dữ liệu nhạy cảm trong thông báo lỗi** để giải thích vì sao một ID lạ không được phép, nếu việc tiết lộ đó trái chính sách.

## 10. CSRF token trong hidden input: một ứng dụng hợp lệ nhưng dễ hiểu sai

### 10.1. Tại sao có thể đặt CSRF token ở hidden input?

Một ứng dụng xác thực bằng **cookie phiên** có thể cần bảo vệ những request thay đổi trạng thái khỏi **Cross-Site Request Forgery (CSRF)**. Trong nhiều thiết kế, server sinh một token khó đoán gắn với phiên hoặc ngữ cảnh bảo vệ, rồi đặt trong HTML form:

~~~html
<form action="/tai-lieu/cap-nhat" method="post">
  <input
    type="hidden"
    name="csrf_token"
    value="TOKEN_DO_SERVER_TAO_CHO_PHIEN_NAY">

  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <button type="submit">Lưu</button>
</form>
~~~

**Đây là placeholder minh họa**, không phải token bảo mật thực có thể copy vào production. Server phải sinh token bằng cơ chế phù hợp và kiểm tra token nhận lại.

Điều này **không mâu thuẫn** với “hidden input không bí mật”:

- Người dùng kiểm soát browser **có thể xem token trên trang của mình**.
- Một website **khác origin** bình thường không được đọc trực tiếp DOM của trang đã xác thực nhờ **Same-Origin Policy**, nếu không có lỗ hổng hay cấu hình sai.
- Kẻ tấn công CSRF thường cố khiến browser nạn nhân gửi một request **mà không thể đọc token hợp lệ** của phiên nạn nhân.
- Server **chỉ chấp nhận token đúng** theo cơ chế thiết kế, không tin bất kỳ chuỗi nào client gửi.

Token CSRF **không dùng để chứng minh người dùng sở hữu tài liệu**, cũng không làm một form được phép ghi mọi trường tùy ý. Sau kiểm tra CSRF vẫn cần xác thực, phân quyền và validation.

### 10.2. Các điều kiện bảo vệ CSRF thực sự cần

Tùy mô hình ứng dụng, kết hợp:

1. Token đủ khó đoán, được sinh từ nguồn ngẫu nhiên mật mã hoặc cơ chế ký theo thiết kế.
2. Token **được server kiểm tra**, gắn đúng phiên/ngữ cảnh bảo vệ hoặc dùng signed double-submit pattern đúng cách.
3. Cookie/session có `Secure`, `HttpOnly`, `SameSite` phù hợp; cấu hình đúng trong HTTPS.
4. Kiểm tra `Origin`/`Referer` hoặc cơ chế chống cross-site phù hợp như phòng thủ nhiều lớp.
5. Các thao tác thay đổi trạng thái dùng method thích hợp (**không dùng GET để xóa/sửa**).
6. Không để lỗi XSS cho phép mã bên ngoài đọc token, giả request dưới quyền người dùng.
7. Không đưa token vào URL, analytics hoặc log dễ lộ; không cache response có token phiên ở nơi công khai.
8. Xử lý token hết hạn, thiếu hoặc sai bằng phản hồi an toàn mà không tiết lộ giá trị token hợp lệ.

**Chỉ đặt một hidden input tên `csrf_token` không tự ngăn CSRF.** Nếu server không xác minh, cơ chế không có tác dụng.

### 10.3. Đừng nhầm CSRF và IDOR

| Câu hỏi | Biện pháp |
| --- | --- |
| Request có đi qua biện pháp chống giả mạo yêu cầu cross-site không? | CSRF token và phòng thủ phù hợp. |
| Người gửi là ai? | Session/xác thực. |
| Người gửi có được sửa tài liệu này? | **Phân quyền trên đối tượng**. |
| Nội dung/title có hợp lệ? | **Schema và business validation**. |
| Giá/role có thể lấy từ client? | Không; xác định qua dữ liệu/chính sách server. |

Một request có CSRF token **đúng** nhưng yêu cầu sửa tài liệu không thuộc quyền vẫn phải bị từ chối.

### 10.4. Khi nào cần CSRF?

CSRF thường quan trọng cho các ứng dụng **tự động đính kèm credentials**, đặc biệt cookie phiên, trên request thay đổi trạng thái. Với những API dựa vào token bearer mà browser không tự đính kèm trong request cross-site, mô hình rủi ro có thể khác; phải phân tích cấu hình thật, không dán chung một mẫu.

`SameSite` là lớp giảm rủi ro hữu ích nhưng **không mặc định thay mọi biện pháp**; các tình huống site/subdomain, endpoint GET gây thay đổi trạng thái và browser cũ có thể thay đổi kết luận. Tham khảo OWASP CSRF Prevention Cheat Sheet để chọn mẫu phù hợp.

## 11. Quy trình kiểm tra dữ liệu phía server

### 11.1. Một request hợp lệ về cú pháp vẫn có thể bị từ chối

Giả sử form sửa tài liệu có:

~~~text
document_id = DOC-204
title       = Hướng dẫn HTML nâng cao
csrf_token  = [token phiên]
~~~

Quy trình cần xét:

1. **Xác thực**: người gửi đã đăng nhập hay có một quyền truy cập hợp lệ khác?
2. **CSRF protection** (khi áp dụng): request có đi qua cơ chế chống giả mạo?
3. **Giới hạn request**: Content-Type, kích thước body, tốc độ, số field và cấu trúc có hợp lệ?
4. **Parse và schema**: field nào được chấp nhận, kiểu và số lượng giá trị có đúng?
5. **Phân quyền đối tượng**: `DOC-204` có nằm trong tập tài liệu người gửi được sửa?
6. **Business rules**: tài liệu có đang khóa, đã xuất bản hay có hạn chế trạng thái?
7. **Chuyển đổi/chuẩn hóa dữ liệu**: xử lý khoảng trắng/Unicode theo hợp đồng API, không âm thầm đổi ý nghĩa.
8. **Ghi trong transaction**: cập nhật có kiểm soát và chống xung đột khi cần.
9. **Phản hồi**: thành công bằng kết quả thật; lỗi bằng status và thông điệp phù hợp, không lộ dữ liệu nội bộ.

Thứ tự kiểm tra chi tiết có thể khác theo kiến trúc, nhưng **không được bỏ các điều kiện tin cậy**. Ví dụ hệ thống thường kiểm tra loại/độ dài body sớm để tránh tiêu tốn tài nguyên trước khi parse.

### 11.2. Pseudocode an toàn về quyền và allowlist

~~~text
handleUpdateDocument(request):

  principal = requireAuthenticatedSession(request)
  rejectIfUntrustedOrigin(request, principal.session)

  fields = parseBodyWithLimits(
    request,
    maxBodyBytes = 16 KiB,
    expectedContentType = "application/x-www-form-urlencoded"
  )

  requireExactlyOne(fields, "document_id")
  requireExactlyOne(fields, "title")
  requireExactlyOne(fields, "csrf_token")
  rejectUnknownFields(fields)

  rejectIfInvalidCsrf(
    fields.csrf_token,
    principal.session,
    request
  )

  documentId = validateDocumentId(fields.document_id)
  title = validateTitle(fields.title)

  document = findDocumentAuthorizedForWrite(
    principal,
    documentId
  )

  if document does not exist within authorized scope:
    reject according to disclosure policy

  requireDocumentEditable(document)
  updateOnlyAllowedFieldsWithinTransaction(
    document,
    { title: title }
  )

  respondSuccessOrRedirectAfterCommit()
~~~

**Đây là pseudocode, không phải mã server chạy được.** Hàm `findDocumentAuthorizedForWrite` phải thực sự thực hiện **kiểm tra quyền**; `rejectIfNotAllowedOriginOrCsrf` phải được triển khai bằng cơ chế bảo vệ chính xác, không thể chỉ so chuỗi placeholder. Giới hạn 16 KiB là **một giá trị minh họa cho request rất nhỏ**, không phải tiêu chuẩn áp dụng cho mọi endpoint.

Không có câu lệnh:

~~~text
document.ownerId = fields.ownerId
document.role = fields.role
document.price = fields.price
~~~

bởi những trường đó **không thuộc allowlist được phép sửa** trong endpoint này.

### 11.3. Bảng phân loại lỗi đầu vào

| Trường hợp | Phía server cần làm | Phản hồi minh họa |
| --- | --- | --- |
| Thiếu `title` | Từ chối nếu schema yêu cầu, cung cấp hướng dẫn sửa. | 422 cho lỗi validation về mặt ngữ nghĩa. |
| `title` quá dài | Từ chối theo giới hạn, không cắt âm thầm nếu làm sai ý. | 422 hoặc status phù hợp API. |
| `document_id` lạ | Tìm trong phạm vi có quyền, không cập nhật tùy tiện. | 403 hoặc 404 tùy chính sách tiết lộ. |
| Gửi `role=admin` ngoài allowlist | Từ chối hoặc bỏ theo chính sách endpoint; không bind vào model. | 400/422 hoặc logging kiểm soát. |
| Hai `document_id` cùng tên | Từ chối theo schema single-value. | 400/422 phù hợp. |
| CSRF token thiếu/sai | Từ chối trước tác vụ thay đổi trạng thái. | 403 theo chính sách. |
| Chưa đăng nhập | Yêu cầu xác thực đúng luồng. | 401/redirect đăng nhập phù hợp ngữ cảnh. |
| Document đã bị khóa | Từ chối cập nhật dù title hợp lệ. | 409/422 hoặc status nghiệp vụ khác. |
| Ghi thành công | Kết luận sau khi thao tác đã commit. | 200 với trang kết quả hoặc 303 sau POST. |

Các HTTP status chỉ **minh họa cách thiết kế**: endpoint và framework có thể dùng mã khác có căn cứ. Không dùng status code thay cho thông điệp rõ và không để lỗi làm lộ tồn tại của đối tượng trái quyền.

### 11.4. Kiểm tra kiểu, số lượng và dữ liệu lớn

Một request có thể chứa:

- Chuỗi hàng triệu ký tự dù HTML ghi `maxlength="100"`.
- Một trường số là `"abc"`, `"NaN"` hoặc số vượt giới hạn.
- JSON chứa array/object thay vì string scalar.
- Nhiều bản sao cùng tên field.
- Một file lớn hoặc file có metadata giả mạo.
- Chuỗi Unicode không đúng quy ước mà nghiệp vụ cần.

Server nên kiểm tra **cả kích thước body tổng, kích thước từng field, số field, kiểu và giá trị cho phép**. Đừng chỉ chạy một regex rồi cho qua toàn bộ object. Với dữ liệu lớn, phải có các giới hạn tài nguyên và xử lý lỗi một cách có kiểm soát.

### 11.5. Validation không thay output encoding, query parameterization

Giả sử `title` chứa ký tự `<`, `>`, `&`. Một tiêu đề hợp lệ có thể có dấu đặc biệt. Server khi **trả lại HTML** phải escape theo ngữ cảnh (text node hay attribute), hoặc sử dụng template engine tự escape đúng. Khi truy vấn database, sử dụng **parameterized queries** hay ORM đúng cách để chống injection; không dựa vào regex “lọc dấu lạ”.

Không trộn các mục tiêu:

- **Validation**: dữ liệu có đáp ứng hợp đồng API?
- **Authorization**: ai được thay đổi gì?
- **Output encoding**: dữ liệu khi hiển thị trong HTML không biến thành markup/script ngoài ý muốn?
- **Query parameterization**: dữ liệu không trở thành câu lệnh SQL/NoSQL ngoài ý muốn.
- **CSRF protection**: request thay đổi trạng thái không bị website ngoài giả mạo trong bối cảnh credentials tự đính kèm.

## 12. Ví dụ HTML hoàn chỉnh: chỉnh tiêu đề tài liệu có thể dùng khi không JS

Ví dụ này cố ý:

- Gửi **document ID bằng hidden input** vì server cần biết tài liệu người dùng muốn cập nhật.
- Không gửi owner, vai trò, quyền hoặc giá từ client.
- Hiển thị mã tài liệu bằng **văn bản tĩnh**, không dùng disabled như biểu tượng bảo mật.
- Có `<label>`, hướng dẫn `aria-describedby`, `required`, nút submit.
- Có CSRF token **do server phải sinh thật**.
- Có liên kết dự phòng và không cần JS để gửi form.
- Có phần mô tả rõ backend phải kiểm tra quyền và phản hồi.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Chỉnh sửa tiêu đề tài liệu</title>
  </head>

  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Thư viện HTML</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/tai-lieu">Danh sách tài liệu</a></li>
          <li><a href="/ho-tro">Trợ giúp</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Chỉnh sửa tiêu đề</h1>

      <p>
        Chỉ được cập nhật tài liệu mà tài khoản của bạn
        có quyền chỉnh sửa.
      </p>

      <dl>
        <dt>Mã tài liệu đang xem</dt>
        <dd>DOC-204</dd>
      </dl>

      <form
        action="/tai-lieu/cap-nhat"
        method="post">

        <!-- Máy chủ phải xuất token CSRF thực, không
             dùng giá trị placeholder trong production. -->
        <input
          type="hidden"
          name="csrf_token"
          value="SERVER_GENERATED_CSRF_TOKEN">

        <input
          type="hidden"
          name="document_id"
          value="DOC-204">

        <label for="document-title">
          Tiêu đề mới (bắt buộc)
        </label>

        <p id="title-help">
          Từ 1 đến 100 ký tự. Không nhập mật khẩu
          hoặc thông tin riêng tư vào tiêu đề.
        </p>

        <input
          id="document-title"
          name="title"
          type="text"
          value="Hướng dẫn HTML"
          maxlength="100"
          required
          aria-describedby="title-help">

        <button type="submit">
          Lưu tiêu đề
        </button>
      </form>

      <p>
        <a href="/tai-lieu">Hủy và trở về danh sách</a>
      </p>
    </main>

    <footer>
      <p>Ví dụ học tập về ranh giới tin cậy.</p>
    </footer>
  </body>
</html>
~~~

### 12.1. Giới hạn của bản HTML

Mã trên là **mẫu giao diện**, không phải hệ thống đủ để chạy nghiệp vụ bảo mật:

- `DOC-204` là ID minh họa; server phải **kiểm tra người gửi có quyền sửa** ID đó.
- `SERVER_GENERATED_CSRF_TOKEN` là placeholder; server phải thay bằng token thật và xác minh khi POST.
- `maxlength="100"` chỉ là giới hạn hỗ trợ UX; server phải kiểm tra độ dài theo quy tắc đã chọn.
- Giá trị `title` do người dùng nhập phải được **escape khi render lại**.
- Route `POST /tai-lieu/cap-nhat` và các URL cần backend thật.
- Mặc dù HTML có nút submit, **trang không thể tự cập nhật database** nếu không có backend.
- Server phải chống request lặp/tác động đồng thời nếu nghiệp vụ có yêu cầu.

### 12.2. Nếu JavaScript hoặc CSS không tải

Trang vẫn có:

- Heading và cấu trúc `main`/`nav`.
- Label và input tên rõ ràng.
- Hướng dẫn giới hạn bằng chữ.
- Nút submit native và liên kết hủy.
- `required`/`maxlength` hỗ trợ browser có khả năng tương ứng.
- HTTP POST theo `action` khi người dùng bấm nút.

Nếu CSS không tải, trình duyệt vẫn thể hiện HTML bằng kiểu mặc định. **Không dùng JS để tạo token CSRF trên client**: token cần do backend sinh/kiểm tra. Không phụ thuộc JS để xác nhận quyền; đó là trách nhiệm server.

### 12.3. Tại sao không gửi giá, owner và role?

Vì mục đích form chỉ là **đổi tiêu đề**. Khi một endpoint nhận ít field rõ ràng, việc thiết kế allowlist và kiểm tra đơn giản hơn. Owner/role là trạng thái phía server. Người dùng có thể thấy những dữ liệu cần xem, nhưng không nên gửi lại như **nguồn quyết định quyền**.

## 13. Phản hồi server khi validation lỗi: dễ tiếp cận, không lộ bí mật

Một form đã gửi tới server nhưng title quá dài hoặc không đúng quy tắc có thể được server **render lại HTML với lỗi**. Mẫu dưới đây trình bày một đoạn response an toàn về mặt cấu trúc; những giá trị thực từ người dùng phải được escape khi chèn vào HTML.

### 13.1. Ví dụ giao diện lỗi server-rendered

~~~html
<main>
  <h1>Kiểm tra lại tiêu đề tài liệu</h1>

  <section aria-labelledby="error-summary-title">
    <h2 id="error-summary-title">
      Có một thông tin cần sửa
    </h2>
    <p>
      <a href="#document-title-retry">
        Tiêu đề: cần nhập từ 1 đến 100 ký tự.
      </a>
    </p>
  </section>

  <form action="/tai-lieu/cap-nhat" method="post" novalidate>
    <!-- Server thay placeholder bằng token hợp lệ mới -->
    <input
      type="hidden"
      name="csrf_token"
      value="NEW_SERVER_GENERATED_TOKEN">

    <!-- ID chỉ là selector; server phải kiểm tra quyền -->
    <input
      type="hidden"
      name="document_id"
      value="DOC-204">

    <label for="document-title-retry">
      Tiêu đề mới (bắt buộc)
    </label>

    <p id="title-hint-retry">
      Độ dài từ 1 đến 100 ký tự.
    </p>

    <p id="title-error">
      Tiêu đề vượt giới hạn. Hãy rút ngắn còn
      tối đa 100 ký tự.
    </p>

    <input
      id="document-title-retry"
      name="title"
      value="Tiêu đề minh họa đã được escape an toàn"
      required
      aria-invalid="true"
      aria-describedby="title-hint-retry title-error">

    <button type="submit">Kiểm tra và lưu lại</button>
  </form>
</main>
~~~

`novalidate` trong **phản hồi minh họa** cho phép thử gửi lại và nhận phản hồi server ngay cả khi browser có giới hạn riêng. Trong sản phẩm thật, **không nhất thiết phải thêm `novalidate`**; giữ native validation nếu thuận tiện và không xung đột với luồng lỗi. Trong mọi lựa chọn, server phải tiếp tục kiểm tra.

### 13.2. Cần phản hồi gì sau khi sửa thành công?

Sau POST, nếu cập nhật đã **commit** thành công, một cách thiết kế thường gặp là **Post/Redirect/Get (PRG)**:

~~~http
HTTP/1.1 303 See Other
Location: /tai-lieu/DOC-204
~~~

Browser sẽ điều hướng đến trang kết quả (GET) thay vì ở lại một trang POST có nguy cơ gửi lại khi refresh. Tuy nhiên, PRG **không thay** phân quyền, CSRF hay việc server xác minh giao dịch. URL trong ví dụ là minh họa.

### 13.3. Lỗi quyền và lỗi dữ liệu là hai lớp khác nhau

Nếu title sai nhưng tài liệu hợp quyền, server có thể trả trang form với lỗi định dạng. Nếu tài liệu không thuộc quyền người gửi:

- Không trả nguyên nội dung nhạy cảm của tài liệu.
- Không render tên chủ sở hữu, giá trị cũ hoặc metadata riêng của tài liệu lạ.
- Trả 403/404 theo chính sách tiết lộ thông tin.
- Nếu cần, ghi log sự kiện bảo mật **không chứa bí mật/token/chi tiết nhạy cảm**.

**Không nên tự động chuyển lỗi thiếu quyền thành lỗi “tiêu đề quá dài”** để tiếp tục hiển thị tài liệu người dùng không được phép biết.

### 13.4. Không giữ lại bí mật khi render lỗi

Khi render lại sau lỗi:

- Giữ các giá trị không nhạy cảm người dùng đã nhập nếu giúp sửa nhanh.
- Escape text/attribute đúng ngữ cảnh.
- Không điền lại **mật khẩu** vào `value` trong response.
- Không chèn CSRF token vào thông báo lỗi/log.
- Không để HTML response của một người bị cache công khai rồi trả cho người khác.
- Đừng chỉ dựa vào màu đỏ: thông báo lỗi phải có văn bản.

## 14. Kiểm thử an toàn bằng DevTools và tài khoản thử nghiệm

**Phạm vi:** Chỉ thực hiện trên trang, tài khoản, dữ liệu và endpoint mà bạn **có quyền kiểm thử**, tốt nhất ở môi trường local/staging riêng. Không dò ID tài liệu của người thật hoặc thử thao tác trái quyền trên dịch vụ ngoài.

### 14.1. Thử đúng hành vi FormData

Dùng ví dụ `sample-form` ở mục 6 trong một trang local:

~~~js
const form = document.getElementById("sample-form");

const entries = [...new FormData(form).entries()]
  .map(([name, value]) => ({
    name,
    value: name === "csrf_token" ? "[đã ẩn trong log]" : value
  }));

console.table(entries);
~~~

Đây là cách **kiểm tra browser chuẩn bị những gì** mà không cần gửi request. Thử:

1. Bỏ/chọn checkbox.
2. Đổi giá trị input text.
3. Thêm/bỏ disabled trên trường thử nghiệm.
4. So `new FormData(form)` trước/sau.
5. Quan sát input readonly vẫn có entry.
6. Kiểm tra field hidden có `willValidate === false`.

Nếu trang có CSRF token, **không copy token thật vào tài liệu báo cáo hoặc screenshot công khai**.

### 14.2. Network cho biết request thật

Khi gửi form trong môi trường được phép:

1. Mở DevTools → Network.
2. Tải trang với cache theo kịch bản thử.
3. Gửi form bằng nút submit.
4. Chọn request `POST` đúng endpoint.
5. Xem method, URL, status và **tên field** trong Form Data/Payload.
6. Xác nhận trường disabled không có trong request thông thường.
7. So response khi server xác nhận hợp lệ/lỗi/thiếu quyền.
8. Kiểm tra response không lộ token, session hoặc dữ liệu không thuộc quyền.
9. Ghi kết luận và môi trường thử, **không ghi lại giá trị nhạy cảm**.

**DevTools thấy field gửi đi không chứng minh server đã ghi dữ liệu.** Phải kiểm tra response và trạng thái nghiệp vụ thật.

### 14.3. Console để quan sát validation

~~~js
const form = document.querySelector("form");
const hidden = form.querySelector('input[type="hidden"]');
const title = form.querySelector('[name="title"]');

console.table({
  hiddenWillValidate: hidden?.willValidate,
  titleWillValidate: title?.willValidate,
  titleValid: title?.validity.valid,
  formValid: form.checkValidity()
});
~~~

Chạy trong môi trường thử nghiệm đã chuẩn bị. Chú ý `form.checkValidity()` có thể phát `invalid` event cho control sai; việc Console trả `true` **không kiểm tra quyền** và không chứng minh CSRF token đang được server xác minh.

### 14.4. Bộ tình huống thử nghiệp vụ

Với **hai tài khoản thử** A và B và hai tài liệu do bạn tạo:

| Tình huống được phép kiểm thử | Kỳ vọng server |
| --- | --- |
| A sửa tiêu đề tài liệu của A, title hợp lệ. | Được xử lý nếu đủ điều kiện khác. |
| A gửi title trống/quá dài. | Từ chối và chỉ lỗi rõ. |
| A gửi thiếu document ID. | Từ chối theo schema, không đoán ID. |
| A gửi hai document ID cùng tên. | Từ chối hoặc theo chính sách single-value chặt chẽ; không mơ hồ. |
| A gửi thêm field role/owner không thuộc allowlist. | Không thay role/owner; có thể từ chối request. |
| A yêu cầu sửa tài liệu thử của B. | **Bị từ chối do thiếu quyền**, bất kể format hợp lệ/CSRF token đúng. |
| Request thiếu/sai CSRF token trong ứng dụng cần bảo vệ CSRF. | Bị từ chối theo cơ chế CSRF. |
| Một tài liệu thử đã khóa theo workflow. | Không được sửa dù A là chủ và title hợp lệ. |
| Gửi lặp/trễ hai cập nhật cùng bản ghi. | Được giải quyết theo quy tắc nhất quán, không ghi đè trái ý. |

Đừng dùng dữ liệu thực của người khác để kiểm tra IDOR. Nếu chỉ có một tài khoản thử hoặc không có môi trường được phép, hãy viết **kế hoạch kiểm thử** thay vì thực hiện.

### 14.5. Kiểm thử khả năng sử dụng khi tài nguyên lỗi

- Tắt JavaScript: form vẫn gửi theo `action`/`method`; server validation vẫn chạy.
- Tắt CSS: label, hướng dẫn, thông báo lỗi và nút submit vẫn đọc được.
- Mạng chậm: nội dung HTML ban đầu có tiêu đề và hướng dẫn; không phải đợi JS mới có field.
- Tắt một tài nguyên tăng cường JS: không bị mất giá trị đang nhập, focus và nút gửi.
- Dùng Tab/Shift+Tab: kiểm tra thứ tự focus; input disabled không là bẫy điều hướng.
- Dùng Accessibility Inspector: label và mô tả được tính đúng; khi server báo lỗi, `aria-invalid` và `aria-describedby` phản ánh trạng thái.
- Dữ liệu không hợp lệ: người dùng được thông báo **phải sửa gì**, không chỉ nhận lỗi chung “Bad Request”.

## 15. Những lỗi phổ biến và cách sửa

### Lỗi 1 — Coi hidden input là một biến bí mật

~~~html
<input type="hidden" name="api_key" value="KEY_PRIVATE">
~~~

Dù không hiển thị, giá trị có thể đọc trong DOM/source/request. **Sửa:** không gửi bí mật không dành cho client; backend giữ secret.

### Lỗi 2 — Dùng hidden input làm bằng chứng vai trò

~~~html
<input type="hidden" name="role" value="member">
~~~

Client có thể gửi bất kỳ role; backend phải xác định quyền từ danh tính và chính sách, không từ field này.

### Lỗi 3 — Tin ID chỉ vì nó nằm trong hidden input

Một `document_id` không tự chứng minh quyền trên document. Backend cần **object-level authorization** với chủ thể thật.

### Lỗi 4 — Tin giá hoặc giảm giá client gửi

Giá trị trong `price`/`discount` phải được server tính/xác nhận từ dữ liệu và quy tắc có thẩm quyền, với transaction khi cần.

### Lỗi 5 — Viết `disabled="false"`

`disabled` là boolean attribute: có mặt vẫn disabled. Muốn không disabled, **bỏ thuộc tính** hoặc đặt property `disabled=false`.

### Lỗi 6 — Tưởng disabled input sẽ được gửi

Disabled controls thường không là entry của form. Đừng bắt backend kỳ vọng field đã bị vô hiệu hóa trong UI. Nếu cần dữ liệu, thiết kế nguồn server/field khác và validate.

### Lỗi 7 — Tưởng disabled ngăn client gửi tên field tương ứng

Dù control không tham gia submit gốc, request thủ công vẫn có thể chứa field. Server không được chấp nhận field trái schema/quyền.

### Lỗi 8 — Chỉ kiểm tra `hasAttribute("disabled")` trên input

Input có thể bị disabled do `<fieldset disabled>`, với ngoại lệ `<legend>` đầu tiên. Khi cần quan sát trạng thái hiệu lực, kiểm tra `:disabled` và cấu trúc.

### Lỗi 9 — Dùng `readonly` cho checkbox hoặc select

Readonly không áp dụng như trên text input. Thiết kế control đúng và không dựa vào readonly để xác nhận quy tắc server.

### Lỗi 10 — Nghĩ readonly input không được gửi

Nhiều input readonly vẫn gửi giá trị hiện tại, nên backend không được tin giá trị đó chỉ vì người dùng bình thường không sửa được.

### Lỗi 11 — Dùng `required`/`pattern` để “bảo vệ” hidden input

Input `type="hidden"` bị loại khỏi constraint validation. Server phải kiểm tra field ngay khi nhận request.

### Lỗi 12 — Tin `type="email"` xác thực người sở hữu email

Browser chỉ kiểm tra cú pháp, không chứng minh người gửi mở được hộp thư. Nếu nghiệp vụ yêu cầu, có luồng xác minh email riêng.

### Lỗi 13 — Tin `min`/`max` bảo vệ kho hàng hoặc tiền

Các ràng buộc này chỉ hỗ trợ UX. Server phải parse, kiểm tra giới hạn và kiểm soát tồn kho/giá trong transaction.

### Lỗi 14 — Chỉ kiểm tra browser rồi bỏ kiểm tra server

`checkValidity()`/`reportValidity()` không chạy trong mọi HTTP client. Mọi endpoint phải có schema và validation thực.

### Lỗi 15 — Gọi `form.submit()` rồi cho rằng submit event đã chạy

`form.submit()` bypass validation và submit event thông thường. `requestSubmit()` khác cơ chế. Backend phải tiếp tục kiểm tra.

### Lỗi 16 — Không tính đến `novalidate` hoặc `formnovalidate`

Đây là tính năng hợp lệ, có thể bỏ interactive validation. Không xây bảo mật dựa vào giả định mọi submit được browser chặn lỗi trước.

### Lỗi 17 — Bỏ qua field thiếu hoặc trùng mà không có quy tắc

Vắng mặt, rỗng, sai kiểu, nhiều giá trị là những trạng thái khác nhau; server cần chính sách rõ.

### Lỗi 18 — Mass assign toàn bộ request vào model

Không map `request.body` vào model chứa `role`, `balance`, `ownerId`. Dùng DTO/allowlist chỉ gồm field được sửa, **đồng thời kiểm tra quyền**.

### Lỗi 19 — Coi CSRF token đúng là được phép sửa mọi đối tượng

CSRF chống một lớp giả mạo yêu cầu; không thay authentication, authorization hay validation.

### Lỗi 20 — Chỉ viết một hidden field CSRF mà không xác minh

Token cần được server sinh/kiểm tra theo mô hình phù hợp. Chuỗi tĩnh do người viết HTML nhập không là biện pháp bảo vệ.

### Lỗi 21 — Đưa token, session hoặc dữ liệu nhạy cảm vào log/URL

Dữ liệu trong query string có thể lộ qua history, log, analytics hoặc referer theo ngữ cảnh. Tránh gửi bí mật trong URL và loại bỏ/redact thông tin nhạy cảm khỏi log.

### Lỗi 22 — Biến thông báo validation thành chỉ một viền đỏ

Người dùng cần lỗi bằng văn bản, gần field, có hướng dẫn sửa; dùng label/`aria-describedby`/`aria-invalid` đúng ngữ cảnh.

### Lỗi 23 — Trả nguyên dữ liệu người dùng trong HTML mà không escape

Dữ liệu trả lại trong attribute/text cần output encoding theo ngữ cảnh để tránh XSS. Không dùng quy tắc validation để thay escape.

### Lỗi 24 — Tưởng client-side code khó đọc nghĩa là quy tắc được bảo vệ

Code bị minify, obfuscate hoặc tải trong module vẫn chạy trong máy client; server không được tin nó để ra quyết định quyền hoặc số tiền.

### Lỗi 25 — Tắt JavaScript là “tắt mọi bảo vệ”

Nếu chỉ dựa vào JS validation thì đúng là một lỗi kiến trúc; hệ thống tốt vẫn có server validation. Một form native với HTML đúng **vẫn có thể gửi** khi JS không hoạt động và được backend kiểm tra.

### Lỗi 26 — Biến GET thành thao tác thay đổi trạng thái

GET nên dùng cho thao tác đọc phù hợp, không dùng một link GET để xóa/cập nhật tiền/tài liệu. Với thao tác thay đổi trạng thái, dùng phương thức/CSRF/xác thực/authorization đúng ngữ cảnh.

### Lỗi 27 — Coi một status 200 là bằng chứng business action thành công

Chỉ khi backend đã xác nhận quyền, kiểm tra nghiệp vụ và commit mới được kết luận thành công. Cần phân biệt response HTML được render và trạng thái dữ liệu thật.

### Lỗi 28 — Để form chỉ có nút JS giả lập

Nếu một nút `type="button"` cần JS để gửi request, người dùng có thể mất khả năng thao tác khi script lỗi. Với luồng đơn giản, giữ `<form action method>` và `<button type="submit">` native.

## 16. Bài tập thực hành

### Bài 1 — Dự đoán FormData

Cho:

~~~html
<form id="demo">
  <input type="hidden" name="step" value="confirm">

  <label for="name">Tên</label>
  <input id="name" name="name" value="An">

  <input name="locked" value="A" disabled>
  <input name="reference" value="REF-01" readonly>

  <label>
    <input name="updates" type="checkbox" value="yes">
    Nhận tin
  </label>

  <button type="submit" name="intent" value="save">Lưu</button>
</form>
~~~

Ở trạng thái ban đầu, liệt kê các entry của `new FormData(document.getElementById("demo"))`. Vì sao `locked`, `updates`, `intent` vắng mặt? Khi người dùng bấm nút lưu thật, điều gì có thể khác?

### Bài 2 — Boolean attribute và fieldset

~~~html
<form id="fieldset-demo">
  <fieldset disabled>
    <legend>
      Tùy chọn
      <input type="text" name="legend_note" value="Ghi chú">
    </legend>

    <input
      id="inside"
      name="inside"
      value="A"
      disabled="false">
  </fieldset>
</form>
~~~

Hãy giải thích:

1. `disabled="false"` làm input enabled hay disabled?
2. Input `inside` bị disabled bởi những nguyên nhân nào?
3. Control bên trong **legend đầu tiên** có thể được xử lý thế nào?
4. Vì sao `hasAttribute("disabled")` không luôn bằng `matches(":disabled")` với các form control?

### Bài 3 — Readonly khác disabled

Cho:

~~~html
<label for="a">A</label>
<input id="a" name="a" value="10" readonly>

<label for="b">B</label>
<input id="b" name="b" value="20" disabled>
~~~

So sánh khả năng focus, sửa, submit và constraint validation. Có được dùng `readonly` để giữ giá 10 đồng khỏi bị thay đổi trong request không?

### Bài 4 — Hidden input và quyền sửa tài liệu

Một form gửi:

~~~text
document_id = DOC-204
title       = Tiêu đề mới
~~~

Server chỉ làm “update where id = document_id” mà không kiểm tra người gửi. Hãy chỉ ra rủi ro, giải thích vì sao UUID ngẫu nhiên chưa thay phân quyền và viết pseudocode bảo đảm tài liệu thuộc phạm vi người gửi có quyền.

### Bài 5 — Kiểm tra số lượng và đơn giá

Form có:

~~~html
<input type="hidden" name="product_id" value="course-basic">
<input type="hidden" name="unit_price" value="100000">
<label for="quantity">Số lượng</label>
<input
  id="quantity"
  name="quantity"
  type="number"
  min="1"
  max="20"
  step="1"
  required>
~~~

Server nên chấp nhận những field nào làm tham chiếu; tính lại gì; kiểm tra gì trước khi tạo đơn? Vì sao `unit_price` từ client không có thẩm quyền?

### Bài 6 — Browser validation bị bỏ qua

Một form có `required`, `pattern` và một nút `formnovalidate`. Hãy giải thích sự khác nhau giữa:

- Người dùng bấm nút submit bình thường.
- Người dùng bấm nút `formnovalidate`.
- Script gọi `form.submit()`.
- Script gọi `form.requestSubmit(button)`.
- Client HTTP gửi request tự tạo.

Trường hợp nào server vẫn phải kiểm tra?

### Bài 7 — Validation API

Viết JS cho input `<input id="code" name="code" pattern="[0-9]{6}">` để:

1. Đọc `willValidate`.
2. Đọc `validity.patternMismatch`.
3. Gọi `checkValidity()`.
4. Hiển thị lỗi qua `reportValidity()` khi cần.
5. Giải thích vì sao `checkValidity() === true` không xác minh người gửi được phép dùng mã đó.

### Bài 8 — Nhận nhiều field trùng tên

Server chỉ chấp nhận đúng **một** `plan`, nhưng nhận:

~~~text
plan=basic&plan=plus
~~~

Hãy nêu ít nhất hai kết quả parse có thể xảy ra ở các framework khác nhau, chính sách xử lý an toàn và vì sao không được lấy “giá trị đầu tiên” hay “giá trị cuối cùng” tùy tiện.

### Bài 9 — Mass assignment

Server nhận dữ liệu hồ sơ:

~~~text
displayName = An
bio         = Học HTML
role        = admin
ownerId     = other-user
~~~

Endpoint chỉ cho phép đổi `displayName` và `bio`. Hãy viết pseudocode allowlist và nêu cách phân quyền cho đối tượng tài khoản. Vì sao chỉ chặn `role` mà quên `ownerId` chưa đủ?

### Bài 10 — CSRF token và hidden input

Một form đặt:

~~~html
<input
  type="hidden"
  name="csrf_token"
  value="SERVER_GENERATED_TOKEN">
~~~

Trả lời:

1. Hidden input có bí mật đối với người đang sở hữu trang không?
2. Vì sao CSRF token thực vẫn có ích trong thiết kế đúng?
3. Server phải kiểm tra điều gì?
4. Token đúng có cấp quyền sửa một ID tài liệu bất kỳ không?
5. Vì sao không nên đưa CSRF token vào URL/log?

### Bài 11 — Phản hồi lỗi dễ tiếp cận

Một POST cập nhật tiêu đề bị server từ chối vì title dài quá 100 ký tự. Hãy viết một đoạn HTML phản hồi có:

- Tiêu đề trang nói rõ cần sửa.
- Link từ tóm tắt lỗi tới input.
- Label + văn bản quy tắc 1–100 ký tự.
- Văn bản lỗi cụ thể.
- `aria-invalid="true"` và `aria-describedby` trỏ tới hướng dẫn/lỗi.
- Nút submit native.
- Giá trị người dùng đã nhập được **escape** đúng ngữ cảnh khi server render.
- Không tiết lộ token hoặc mật khẩu trong văn bản lỗi.

### Bài 12 — Kiểm thử với hai tài khoản giả lập

Giả sử A có tài liệu T-A, B có tài liệu T-B, cả hai được tạo trong môi trường local. Lập bảng cho các yêu cầu:

1. A cập nhật T-A với title hợp lệ.
2. A cập nhật T-A với title trống.
3. A gửi request có field `role=admin`.
4. A gửi nhiều `document_id`.
5. A cập nhật T-B dù format title đúng.
6. A thiếu CSRF token trong ứng dụng bảo vệ bằng session cookie.
7. A cập nhật T-A sau khi tài liệu bị khóa.

Nêu **nhánh kiểm tra server** chịu trách nhiệm và trạng thái phản hồi kỳ vọng theo chính sách.

### Bài 13 — Trang không JavaScript

Viết form HTML GET tìm tài liệu và form POST cập nhật tên hồ sơ, mỗi form có label, nút submit, link điều hướng. Với POST, chỉ gửi field người dùng được sửa; nếu ứng dụng cần CSRF token, dùng giá trị **server sinh**. Giải thích đâu là validation UX, đâu là xác thực/phân quyền server.

### Bài 14 — Tìm sáu sai sót

Đọc mẫu sau:

~~~html
<form action="/purchase" method="post">
  <input type="hidden" name="user_role" value="customer">
  <input type="hidden" name="price" value="100000">
  <input type="hidden" name="item_id" value="course-1" required>

  <label for="amount">Số lượng</label>
  <input
    id="amount"
    name="amount"
    type="number"
    min="1"
    max="5">

  <label for="total">Tổng</label>
  <input
    id="total"
    name="total"
    value="100000"
    disabled="false">

  <button type="button" onclick="sendPurchase()">
    Mua ngay
  </button>
</form>
~~~

Chỉ ra **ít nhất sáu** vấn đề về bảo mật, dữ liệu form, validation, khả năng dùng không JavaScript và trải nghiệm. Viết khung sửa dùng HTML native và nêu những gì server phải làm.

## 17. Gợi ý tự đối chiếu và lời giải

<details>
<summary>Mở gợi ý cho 14 bài thực hành</summary>

**Bài 1:** `new FormData(form)` có `step=confirm`, `name=An` và `reference=REF-01`. `locked` không có vì disabled; `updates` không có vì checkbox bỏ chọn; `intent` không có vì constructor không truyền submitter. Khi bấm submit thật, `intent=save` có thể đi vào request.

**Bài 2:** `disabled="false"` vẫn bật disabled. `inside` còn nằm trong disabled fieldset. Form control nằm trong `legend` con đầu tiên có ngoại lệ với disabledness do fieldset; xét chính nó và tổ tiên khác. `hasAttribute` chỉ nhìn thuộc tính tại element, còn `:disabled` phản ánh disabledness hiệu lực.

**Bài 3:** Readonly input phù hợp thường vẫn focus và gửi giá trị, nhưng không cho nhập sửa trực tiếp và bị loại khỏi constraint validation. Disabled thường không focus, không gửi, không validation. Cả hai đều không khóa giá trị ở cấp HTTP/server.

**Bài 4 — Pseudocode:**

~~~text
principal = authenticate(request)
id = validateDocumentId(request.document_id)
doc = queryEditableDocument(principal, id)

if doc does not exist in authorized scope:
  reject

title = validateTitle(request.title)
updateAuthorizedDocument(doc, title)
~~~

Không chỉ dùng ID; phải giới hạn theo principal, tenant, owner/quyền cộng tác và trạng thái. UUID khó đoán làm giảm nguy cơ đoán nhưng không chứng minh quyền.

**Bài 5:** `product_id` có thể là **tham chiếu** đến catalog; server phải xác nhận sản phẩm/giá còn hiệu lực, người dùng được mua, quantity là số nguyên trong giới hạn, tồn kho/điều kiện, voucher hợp lệ và tính tổng phía server trong transaction. Không lấy `unit_price` client làm nguồn quyết định số tiền.

**Bài 6:** Submit bình thường chạy interactive validation khi áp dụng. `formnovalidate` bỏ kiểm tra khi submitter đó được dùng. `form.submit()` bỏ validation và submit event thông thường. `form.requestSubmit(button)` dùng luồng submitter theo quy tắc. Request từ HTTP client không đi qua validation HTML. **Mọi đường** đều cần backend xác thực/phân quyền/validation.

**Bài 7 — Mẫu:**

~~~js
const code = document.getElementById("code");

console.log(code.willValidate);
console.log(code.validity.patternMismatch);

const valid = code.checkValidity();

if (!valid) {
  code.reportValidity();
}
~~~

`valid` nói browser chấp nhận cú pháp/constraint hiện tại, không chứng minh quyền dùng một mã hay giá trị nghiệp vụ.

**Bài 8:** Parser backend có thể trả `"basic"`, `"plus"` hoặc array hai giá trị, tùy thư viện/chính sách. Nếu endpoint kỳ vọng scalar, **từ chối request có nhiều entry `plan`**; không lấy giá trị đầu/cuối tùy tiện.

**Bài 9:**

~~~text
principal = authenticate(request)
profile = findProfileAuthorizedForEdit(principal, targetId)

input = parseWithAllowlist(
  request,
  allowed = ["displayName", "bio"]
)

displayName = validateDisplayName(input.displayName)
bio = validateBio(input.bio)

updateOnly(profile, { displayName, bio })
~~~

Chỉ chặn `role` là denylist thiếu sót; còn `ownerId`, thuộc tính mới hay nested fields có thể bị gán. Allowlist field và object-level authorization đều bắt buộc.

**Bài 10:** Người dùng có thể xem token trên trang của mình, nhưng attacker cross-site thông thường không đọc được DOM trang khác origin nếu không có lỗ hổng. Token phải khó đoán, được server sinh và kiểm tra theo phiên/ngữ cảnh hoặc mô hình đúng. CSRF token không cấp quyền sửa tài liệu ngoài phạm vi. Không log/token URL để tránh lộ.

**Bài 11 — Khung HTML:**

~~~html
<main>
  <h1>Tiêu đề chưa được lưu</h1>

  <section aria-labelledby="error-heading">
    <h2 id="error-heading">Có lỗi cần sửa</h2>
    <p>
      <a href="#title-fix">
        Tiêu đề dài quá 100 ký tự.
      </a>
    </p>
  </section>

  <form action="/tai-lieu/cap-nhat" method="post">
    <input
      type="hidden"
      name="document_id"
      value="DOC-204">

    <!-- Backend phải sinh và kiểm tra token thực -->
    <input
      type="hidden"
      name="csrf_token"
      value="SERVER_ISSUED_TOKEN">

    <label for="title-fix">Tiêu đề</label>
    <p id="title-rule">Từ 1 đến 100 ký tự.</p>
    <p id="title-error">
      Tiêu đề dài quá 100 ký tự. Hãy rút ngắn.
    </p>

    <input
      id="title-fix"
      name="title"
      value="Giá trị thử đã được escape đúng ngữ cảnh"
      aria-invalid="true"
      aria-describedby="title-rule title-error">

    <button type="submit">Lưu lại</button>
  </form>
</main>
~~~

Đây là HTML minh họa, không chứa **giá trị thật** của người dùng hay token. Nếu server chèn dữ liệu thực, phải escape theo ngữ cảnh. Với trường lỗi vượt `maxlength`, nên cân nhắc cách giữ dữ liệu để người dùng dễ sửa mà không bị browser tự cắt/ẩn dữ liệu; server có thể không thêm `maxlength` vào phản hồi lỗi để giữ toàn bộ nội dung cần chỉnh.

**Bài 12 — Kỳ vọng:**

| Yêu cầu | Kiểm tra chính | Kết quả |
| --- | --- | --- |
| A sửa T-A hợp lệ | Authentication, authorization, schema, business. | Thành công nếu tất cả hợp lệ. |
| A sửa T-A title trống | Validation/schema. | Từ chối, chỉ lỗi field. |
| A gửi thêm role | Allowlist/mass assignment. | Không đổi role, có thể từ chối. |
| A gửi hai document ID | Schema cardinality. | Từ chối vì mơ hồ. |
| A sửa T-B | Object-level authorization. | Từ chối dù format hợp lệ. |
| A thiếu CSRF token | CSRF protection. | Từ chối trong luồng cần token. |
| A sửa T-A bị khóa | Business rule/workflow. | Từ chối. |

**Bài 13:** Dùng `<form action="/tim-kiem" method="get">` cho tra cứu và `<form action="/ho-so/cap-nhat" method="post">` cho cập nhật, có label và nút submit native. Server phải có route, kiểm tra quyền, schema và CSRF trong ứng dụng cần nó. `required`/`type` là UX, không là xác thực.

**Bài 14 — Ít nhất tám lỗi:**

1. `user_role` trong hidden input không xác định quyền.
2. `price` hidden không thể là giá thanh toán đáng tin.
3. `item_id` hidden không được constraint validation, dù viết `required`.
4. `amount` thiếu `required`, có thể trống; server vẫn phải check.
5. `min`/`max` chỉ kiểm tra phía browser, không giới hạn request thủ công.
6. `total` disabled bị **loại khỏi form submission**.
7. `disabled="false"` vẫn disabled.
8. `button type="button"` không tự submit form; phụ thuộc JS/onclick.
9. Không có CSRF protection nếu ứng dụng dùng cookie phiên và cần nó.
10. Backend cần xác thực, phân quyền, tính giá/tổng và phản hồi nghiệp vụ thật.

Khung sửa:

~~~html
<form action="/purchase" method="post">
  <!-- Server sinh token thực khi có yêu cầu CSRF -->
  <input
    type="hidden"
    name="csrf_token"
    value="SERVER_ISSUED_TOKEN">

  <input
    type="hidden"
    name="item_id"
    value="course-1">

  <p>
    Giá hiển thị sẽ được hệ thống xác nhận lại
    trước khi chốt giao dịch.
  </p>

  <label for="quantity">Số lượng (1 đến 5)</label>
  <input
    id="quantity"
    name="quantity"
    type="number"
    min="1"
    max="5"
    step="1"
    required>

  <button type="submit">Tiếp tục mua</button>
</form>
~~~

Server lấy item ID làm **tham chiếu**, kiểm tra quyền, giá/giảm giá, số lượng, kho và nghiệp vụ, chứ không tin giá/role do client gửi. HTML chỉ tạo request; không tự thu tiền.

</details>

## 18. Ghi nhớ

- **Browser là phía không tin cậy đối với server**. HTML/CSS/JS giúp UX nhưng không chứng minh identity, permission, giá hay business state.
- `<input type="hidden">` không được hiển thị như field nhập nhưng vẫn có thể gửi dữ liệu; nó **không bí mật, không khóa và không được constraint validation**.
- Global `hidden` và CSS `display:none` không biến mọi input thành `type="hidden"`, cũng không giúp che bí mật khỏi client.
- `disabled` là boolean attribute; `disabled="false"` vẫn disabled. Điều khiển disabled thường **không focus, không gửi, không validation**; fieldset disabled có ngoại lệ ở `legend` đầu.
- `readonly` trên loại hỗ trợ thường **vẫn có focus, vẫn được gửi, không cho người dùng sửa thông thường và không tham gia constraint validation**. Không hỗ trợ giống vậy với select/checkbox/file input.
- `FormData` dùng trạng thái hiện tại và các control đủ điều kiện; checkbox bỏ chọn, input disabled hoặc thiếu name không tự có entry. Vắng, rỗng, trùng và sai kiểu là các trường hợp riêng.
- `required`, `type`, `pattern`, `min`/`max`, `maxlength` giúp giảm lỗi nhập; **không thay validation server** và không xác thực quyền.
- `novalidate`, `formnovalidate`, `form.submit()` hoặc client HTTP độc lập có thể gửi request không qua interactive validation. Server phải xử lý mọi đường.
- **IDOR/BOLA** phát sinh khi server nhận một object ID nhưng không kiểm tra quyền trên đối tượng. UUID khó đoán không thay object-level authorization.
- **Mass assignment** phát sinh nếu request có thể sửa field không được phép. Dùng allowlist/DTO và kiểm tra quyền đối tượng.
- Giá, giảm giá, quyền, chủ sở hữu và trạng thái workflow phải được lấy/xác nhận từ nguồn có thẩm quyền **phía server**, không từ hidden/readonly/disabled fields.
- CSRF token có thể nằm trong hidden input vì được **server sinh và kiểm tra**; hidden không tạo bảo mật. CSRF protection không thay authentication/authorization.
- Phản hồi lỗi cần nói rõ vấn đề, dùng label và hướng dẫn đọc được, escape dữ liệu khi render, tránh lộ token/secret và chỉ báo thành công sau khi nghiệp vụ commit.
- Một trang HTML tốt vẫn có nội dung và form submit native khi JS/CSS chậm hoặc lỗi; backend vẫn là nơi thực thi kiểm soát bảo mật.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Input Hidden state](https://html.spec.whatwg.org/multipage/input.html#hidden-state-(type=hidden))
- [WHATWG HTML Standard — Form control infrastructure, disabledness và constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [WHATWG HTML Standard — The fieldset element](https://html.spec.whatwg.org/multipage/form-elements.html#the-fieldset-element)
- [MDN — input type hidden](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/hidden)
- [MDN — disabled attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled)
- [MDN — readonly attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/readonly)
- [MDN — Form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)
- [MDN — Constraint validation API and usage](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation)
- [MDN — HTMLInputElement.willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate)
- [MDN — ValidityState](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [MDN — HTMLFormElement.requestSubmit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)
- [MDN — HTMLFormElement.submit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)
- [OWASP — Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [W3C WAI — Forms Tutorial: Labels](https://www.w3.org/WAI/tutorials/forms/labels/)
- [W3C WAI — Forms Tutorial: Validation](https://www.w3.org/WAI/tutorials/forms/validation/)




