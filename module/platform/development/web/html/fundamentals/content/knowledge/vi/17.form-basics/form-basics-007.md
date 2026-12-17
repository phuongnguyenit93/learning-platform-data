# Thuộc tính form để liên kết điều khiển bên ngoài phần tử form

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Giải thích khái niệm **biểu mẫu sở hữu điều khiển (form owner)** và vì sao một ô nhập không nhất thiết phải nằm bên trong thẻ `<form>` để tham gia biểu mẫu đó.
2. Viết thuộc tính `form="id-cua-form"` trên các điều khiển hỗ trợ để gắn chúng với một `<form id="…">` ở vị trí khác trong cùng tài liệu.
3. Phân biệt `id`, `name`, `for` và `form`; không nhầm liên kết **nhãn–điều khiển** với liên kết **điều khiển–biểu mẫu**.
4. Hiểu cách các trường bên ngoài biểu mẫu tham gia **gửi dữ liệu, kiểm tra ràng buộc và đặt lại giá trị**.
5. Sử dụng nút gửi bên ngoài biểu mẫu và các thuộc tính ghi đè dành cho nút gửi như `formaction` hoặc `formmethod` khi thật sự cần.
6. Kiểm tra `element.form`, `form.elements`, `FormData` và hành vi bằng DevTools, kể cả khi CSS/JavaScript tải chậm hoặc không hoạt động.

Bài thuộc chương **Nền tảng biểu mẫu** trong module **WEB_HTML**. Một tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận cần bảo toàn quan hệ giữa nhãn, ô nhập, biểu mẫu và nút gửi. Nắm được thuộc tính `form` giúp bạn bố trí giao diện linh hoạt **mà không phải chuyển mọi thao tác sang JavaScript**, đồng thời hiểu cách trình duyệt dựng DOM và quyết định điều khiển nào thực sự thuộc một biểu mẫu.

## 1. Điều khiển nằm ngoài form có thể thuộc form không?

Trong cách viết quen thuộc, mọi điều khiển được đặt giữa thẻ mở và thẻ đóng của biểu mẫu:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Trình duyệt mặc định liên kết các điều khiển phù hợp ở bên trong với biểu mẫu cha gần nhất, trừ khi có quy tắc hoặc thuộc tính chỉ định khác.

Nhưng trong một bố cục thực tế, bạn có thể muốn:

- Đặt **nút “Gửi đăng ký”** ở một thanh thao tác cuối trang, ngoài vùng chứa `<form>`.
- Đặt bộ lọc hoặc ô nhập ở một vùng riêng, trong khi thông tin chính của biểu mẫu ở khu vực khác.
- Đặt một số điều khiển ở bên cạnh phần giải thích mà vẫn gửi chung với biểu mẫu.
- Giữ cấu trúc DOM hợp lý dù CSS trình bày các vùng ở những vị trí khác nhau.

HTML cung cấp thuộc tính **`form`** trên những phần tử điều khiển thích hợp để chỉ định biểu mẫu sở hữu chúng.

~~~html
<form id="registration" action="/dang-ky" method="post">
  <p>Điền email của bạn ở vùng bên dưới.</p>
</form>

<label for="contact-email">Email đăng ký</label>
<input
  id="contact-email"
  name="email"
  type="email"
  form="registration"
  required>

<button type="submit" form="registration">Gửi đăng ký</button>
~~~

Trong ví dụ, cả `<input>` và `<button>` đều nằm **ngoài** phần tử `<form>` trong cây DOM, nhưng vẫn thuộc biểu mẫu có `id="registration"`.

Khi người dùng kích hoạt nút gửi, trình duyệt xử lý **biểu mẫu `registration`**, bao gồm cả ô email đã liên kết, theo các quy tắc gửi và kiểm tra dữ liệu của HTML.

### Minh họa quan hệ

~~~text
DOM của trang
├── form#registration
│   └── p (lời giới thiệu)
├── label[for="contact-email"]
├── input#contact-email[form="registration"]
└── button[form="registration"][type="submit"]

Quan hệ biểu mẫu (form owner)
          ┌── input#contact-email
form#registration
          └── button[type="submit"]
~~~

Điểm quan trọng: **cấu trúc lồng nhau trong DOM** và **quan hệ sở hữu điều khiển của biểu mẫu** không phải lúc nào cũng trùng nhau. Thuộc tính `form` cho phép chỉ định quan hệ này mà không cần tạo một biểu mẫu bao trùm toàn bộ giao diện.

## 2. Cú pháp và điều kiện để thuộc tính form hoạt động

Công thức:

~~~html
<form id="my-form" action="/endpoint" method="post"></form>

<input form="my-form" name="example" type="text">
~~~

Giá trị thuộc tính `form` là **ID của phần tử `<form>` đích**, không phải URL, tên biến, tên của trường hoặc bộ chọn CSS.

| Thành phần | Vai trò |
| --- | --- |
| `<form id="my-form">` | Biểu mẫu đích có `id` duy nhất trong tài liệu. |
| `form="my-form"` | Chỉ định biểu mẫu sở hữu điều khiển. |
| `name="example"` | Tên khóa của trường khi tạo dữ liệu gửi biểu mẫu, nếu điều khiển đủ điều kiện gửi. |
| `id="some-input"` | Định danh riêng cho điều khiển, thường được `<label for>` tham chiếu. |
| `<label for="some-input">` | Gắn tên nhãn với điều khiển có `id="some-input"`. |

### Đúng và sai khi chỉ định ID

~~~html
<form id="checkout" action="/dat-hang" method="post"></form>

<!-- ĐÚNG: chỉ có ID, không thêm dấu # -->
<input type="text" name="note" form="checkout">

<!-- SAI Ý ĐỊNH: dấu # là cú pháp thường gặp trong CSS/fragment URL,
     không phải giá trị ID mà thuộc tính form cần -->
<input type="text" name="otherNote" form="#checkout">

<!-- SAI Ý ĐỊNH: form không nhận URL làm giá trị -->
<input type="text" name="anotherNote" form="/dat-hang">
~~~

Trong ví dụ này, những điều khiển dùng `form="#checkout"` hoặc `form="/dat-hang"` không được gắn với `checkout` theo cách tác giả mong muốn.

### Form phải có ID phù hợp

~~~html
<!-- Không có id để điều khiển ngoài tham chiếu tới -->
<form action="/save" method="post"></form>

<!-- form="save" không tự tham chiếu đến action="/save" -->
<input name="title" form="save">
~~~

Phải gắn `id="save"` vào biểu mẫu nếu muốn sử dụng `form="save"`. Các ID phải duy nhất trong tài liệu; nếu trùng ID, kết quả tra cứu và liên kết có thể không như dự kiến. Không tạo nhiều biểu mẫu có cùng `id` rồi hy vọng trình duyệt chọn đúng theo vị trí hiển thị.

### Cùng tài liệu, không phải kết nối tới trang khác

Thuộc tính `form` dùng để liên kết phần tử với biểu mẫu phù hợp trong **cùng cây tài liệu/DOM**. Nó không cho phép một ô nhập ở trang A gửi trực tiếp như một phần của biểu mẫu ở trang B chỉ bằng cách viết ID, và cũng không kết nối xuyên qua các ranh giới tài liệu như `<iframe>`.

Trong môi trường sử dụng Shadow DOM, việc liên kết còn chịu các quy tắc của **cây DOM** và cấu trúc component; không mặc định rằng `form` có thể trỏ xuyên qua mọi shadow boundary. Đối với ví dụ cơ bản, hãy đặt điều khiển và biểu mẫu trong cùng DOM tài liệu thông thường.

## 3. Phần tử nào hỗ trợ thuộc tính form?

Thuộc tính `form` được định nghĩa cho **một số phần tử liên kết với biểu mẫu** (form-associated elements), không phải mọi phần tử HTML.

| Phần tử | Ví dụ thuộc tính `form` | Công dụng |
| --- | --- | --- |
| `<input>` | `<input name="email" form="signup">` | Ô nhập văn bản, email, checkbox, radio, tệp… |
| `<select>` | `<select name="course" form="signup">` | Chọn một hoặc nhiều giá trị. |
| `<textarea>` | `<textarea name="message" form="signup">` | Nhập văn bản nhiều dòng. |
| `<button>` | `<button type="submit" form="signup">` | Gửi, đặt lại hoặc thực hiện hành động liên quan tới biểu mẫu. |
| `<fieldset>` | `<fieldset form="signup">` | Liên kết bản thân nhóm điều khiển với biểu mẫu; **không tự gắn tất cả con**. |
| `<output>` | `<output form="signup" name="total">` | Liên hệ một giá trị kết quả tính toán với biểu mẫu; không mặc định trở thành cặp tên–giá trị được gửi. |
| `<object>` | `<object form="signup" data="…">` | Phần tử nhúng có hỗ trợ liên kết biểu mẫu trong đặc tả; trường hợp chuyên biệt, hiếm dùng trong biểu mẫu cơ bản. |

Không dùng `form="signup"` trên `<div>` hoặc `<span>` rồi mong mọi ô nhập nằm bên trong tự liên kết. Hai thẻ đó là phần tử chứa thông thường, không thay thế cấu trúc form-associated của HTML.

**Chú ý về `<label>`:** Nhãn được liên kết với điều khiển bằng `for="id-dieu-khien"` hoặc bằng cách bọc điều khiển theo cách hợp lệ. Thuộc tính `form` **không thay thế** `for` của nhãn; cũng không cần đặt `form` lên nhãn để ô nhập bên ngoài thuộc biểu mẫu.

## 4. Ví dụ hoàn chỉnh: biểu mẫu đăng ký có điều khiển ở nhiều vị trí

Ví dụ dưới đây có một vùng thông tin khóa học, một vùng riêng cho email và lựa chọn hình thức học, cùng thanh nút gửi ở cuối trang. Chúng vẫn liên hệ tới cùng một biểu mẫu.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký khóa học HTML | Thư viện học Web</title>
  <meta name="description"
        content="Thực hành liên kết các điều khiển ở ngoài phần tử form.">
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 42rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }
    .group {
      margin: 1rem 0;
      padding: 1rem;
      border: 1px solid #aaa;
    }
    label {
      display: block;
      margin-bottom: 0.25rem;
    }
    input, select, textarea {
      max-width: 100%;
      margin-bottom: 0.75rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký khóa học HTML</h1>
    <p>Chọn hình thức học và nhập thông tin liên hệ.</p>

    <form id="course-registration"
          action="/dang-ky"
          method="post">
      <p>
        Biểu mẫu này nhận dữ liệu từ các điều khiển
        ở những vùng khác của tài liệu.
      </p>
      <input type="hidden" name="courseId" value="html-basic">
    </form>

    <section class="group" aria-labelledby="contact-title">
      <h2 id="contact-title">Thông tin liên hệ</h2>

      <label for="learner-email">Email của bạn</label>
      <input
        id="learner-email"
        name="email"
        type="email"
        form="course-registration"
        autocomplete="email"
        required>

      <label for="learning-mode">Hình thức học</label>
      <select
        id="learning-mode"
        name="mode"
        form="course-registration"
        required>
        <option value="">Chọn hình thức</option>
        <option value="online">Trực tuyến</option>
        <option value="offline">Trực tiếp</option>
      </select>
    </section>

    <section class="group" aria-labelledby="note-title">
      <h2 id="note-title">Ghi chú</h2>

      <label for="learner-note">Nội dung muốn trao đổi</label>
      <textarea
        id="learner-note"
        name="note"
        form="course-registration"
        rows="3"></textarea>
    </section>

    <div class="group">
      <button type="submit" form="course-registration">
        Gửi đăng ký
      </button>
      <button type="reset" form="course-registration">
        Nhập lại
      </button>
    </div>
  </main>
</body>
</html>
~~~

### Giải thích ví dụ

1. `<form id="course-registration">` là **biểu mẫu sở hữu** các điều khiển được liên kết tới nó.
2. Trường `courseId` nằm trong biểu mẫu nên liên kết qua cấu trúc lồng nhau thông thường. Nó là **mã minh họa công khai**, không phải dữ liệu đáng tin tuyệt đối từ phía người dùng.
3. `<input name="email">`, `<select name="mode">` và `<textarea name="note">` ở ngoài form nhưng cùng khai báo `form="course-registration"`.
4. Nút gửi và nút đặt lại cũng ở ngoài form, nhưng đều chỉ định cùng **form owner**.
5. Nhãn và trường nhập vẫn liên kết nhờ cặp `for`/`id`, độc lập với nơi đặt biểu mẫu.
6. Trường email và ô chọn có `required` nên tham gia kiểm tra ràng buộc khi gửi biểu mẫu theo cách thông thường.

**Phạm vi chạy thử:** `action="/dang-ky"` là đường dẫn ví dụ. Muốn gửi thành công thật sự, phải có một server xử lý `POST /dang-ky`. Nếu chỉ mở tệp HTML bằng `file://`, bạn vẫn có thể kiểm tra cấu trúc, nhãn, ràng buộc và `FormData`, nhưng không nên kỳ vọng có dịch vụ nhận đăng ký.

### Không cần JavaScript để liên kết

Phần `form="course-registration"` là tính năng **gốc của HTML**. CSS dùng để trình bày các nhóm và nút; JavaScript không phải chạy trước thì quan hệ biểu mẫu mới có hiệu lực.

Khi CSS bị chặn hoặc tải chậm, nội dung vẫn xuất hiện theo thứ tự DOM: mô tả, ô email, ô chọn, ô ghi chú và các nút. Khi JavaScript không hoạt động, người dùng vẫn có thể nhập và gửi bằng cơ chế biểu mẫu HTML, miễn là địa chỉ `action` hợp lệ và server đang hoạt động.

## 5. Phân biệt form, id, name và for

Bốn tên này dễ bị nhầm vì đều là thuộc tính HTML xuất hiện gần biểu mẫu.

~~~html
<form id="user-profile" action="/profile" method="post"></form>

<label for="display-name">Tên hiển thị</label>
<input
  id="display-name"
  name="displayName"
  form="user-profile"
  type="text">
~~~

| Thuộc tính | Đặt ở đâu trong ví dụ? | Trả lời câu hỏi gì? |
| --- | --- | --- |
| `id="user-profile"` | `<form>` | “Biểu mẫu này có ID gì?” |
| `form="user-profile"` | `<input>` | “Ô nhập thuộc biểu mẫu nào?” |
| `id="display-name"` | `<input>` | “Ô nhập này có ID gì để nhãn và script tìm?” |
| `for="display-name"` | `<label>` | “Nhãn mô tả điều khiển nào?” |
| `name="displayName"` | `<input>` | “Khi gửi, giá trị của ô dùng khóa dữ liệu gì?” |

Đừng viết `form="display-name"` chỉ vì ô có `id="display-name"`: giá trị `form` phải là **ID của phần tử form**, không phải ID của chính ô nhập.

### Gắn form không tự tạo nhãn

~~~html
<!-- Có form owner nhưng vẫn thiếu nhãn mô tả -->
<input type="email" name="email" form="register">
~~~

Khả năng gửi dữ liệu và khả năng tiếp cận là **hai việc khác nhau**. Hãy cung cấp nhãn:

~~~html
<form id="register" action="/register" method="post"></form>

<label for="email">Địa chỉ email</label>
<input
  id="email"
  name="email"
  type="email"
  form="register"
  required>
~~~

`placeholder="Email"` không thay cho một nhãn rõ nghĩa: placeholder có thể biến mất khi nhập hoặc không được thông báo theo cách người dùng cần. Cũng không nên chỉ dựa vào vị trí trực quan của trường gần câu giải thích; tên truy cập của điều khiển cần được thiết kế có chủ đích.

## 6. Các quy tắc liên kết biểu mẫu dễ bỏ sót

### 6.1. Form không cần là phần tử cha của điều khiển

~~~html
<input name="searchTerm" form="search-form" type="search">

<form id="search-form" action="/tim-kiem" method="get"></form>

<button type="submit" form="search-form">Tìm kiếm</button>
~~~

Biểu mẫu ở **sau** ô nhập trong tài liệu vẫn có thể được tham chiếu theo ID, miễn là nó tồn tại ở DOM thích hợp lúc trình duyệt xử lý và gửi. Việc đặt form trước các điều khiển thường dễ đọc hơn, nhưng không phải điều kiện bắt buộc.

### 6.2. Thuộc tính form có thể ghi đè quan hệ theo tổ tiên

Giả sử trang có hai form độc lập:

~~~html
<form id="form-a" action="/a" method="post">
  <label for="field-a">Ghi chú của A</label>
  <input id="field-a" name="noteA" type="text">

  <label for="field-b">Ghi chú gửi sang B</label>
  <input
    id="field-b"
    name="noteB"
    type="text"
    form="form-b">
</form>

<form id="form-b" action="/b" method="post">
  <button type="submit">Gửi biểu mẫu B</button>
</form>
~~~

Trong tình huống này:

- `field-a` không khai báo `form`, nên thuộc `form-a` theo cấu trúc lồng nhau.
- `field-b` tuy nằm **trong** `form-a` nhưng khai báo `form="form-b"`; nó thuộc `form-b`, không thuộc `form-a`.
- Khi gửi `form-b`, trường `noteB` có thể tham gia dữ liệu gửi theo điều kiện thông thường.

Đây là tính năng hữu ích nhưng có thể làm mã khó bảo trì nếu lạm dụng. Hãy đặt các điều khiển theo cấu trúc dễ hiểu; chỉ chỉ định chủ sở hữu khác khi có nhu cầu thực sự.

### 6.3. Một điều khiển không đồng thời thuộc hai biểu mẫu

Không thể viết:

~~~html
<!-- Không phải cú pháp liên kết cùng lúc tới hai form -->
<input name="query" form="form-a form-b">
~~~

Giá trị `form` là **một ID biểu mẫu**, không phải danh sách ID phân cách bằng dấu cách. Một điều khiển có một **form owner** tại một thời điểm. Nếu muốn gửi cùng một thông tin tới hai nơi, hãy thiết kế luồng dữ liệu ở server hoặc tạo các điều khiển phù hợp cho từng biểu mẫu, thay vì cố gán hai owner.

### 6.4. Không lồng các thẻ form vào nhau

~~~html
<!-- Sai: lồng form trong form -->
<form id="outer">
  <form id="inner">
    <input name="email" type="email">
  </form>
</form>
~~~

HTML không hỗ trợ lồng `<form>` theo cách này. Trình duyệt có thể xử lý/sửa cây DOM khác với ý định, khiến điều khiển thuộc biểu mẫu không mong muốn.

**Cách sửa:** Dùng hai biểu mẫu độc lập hoặc một biểu mẫu duy nhất; nếu cần điều khiển ở ngoài, dùng `form="id"`.

### 6.5. Điểm đặc biệt của fieldset

`<fieldset>` có thể mang thuộc tính `form`, nhưng **giá trị đó không tự truyền xuống mọi điều khiển con**.

~~~html
<form id="survey" action="/survey" method="post"></form>

<fieldset form="survey">
  <legend>Thông tin khảo sát</legend>

  <label for="age-group">Nhóm tuổi</label>
  <select id="age-group" name="age">
    <option value="adult">Người lớn</option>
  </select>
</fieldset>
~~~

Ở đây, bản thân `fieldset` được liên kết với `survey`, nhưng `<select>` ở bên ngoài phần tử `<form>` **chưa tự động thuộc survey** chỉ vì nằm trong fieldset.

Muốn trường chọn tham gia biểu mẫu, hãy khai báo cho chính điều khiển:

~~~html
<form id="survey-fixed" action="/survey" method="post"></form>

<fieldset form="survey-fixed">
  <legend>Thông tin khảo sát</legend>

  <label for="age-group-fixed">Nhóm tuổi</label>
  <select
    id="age-group-fixed"
    name="age"
    form="survey-fixed">
    <option value="adult">Người lớn</option>
  </select>
</fieldset>
~~~

**Quy tắc thực hành:** Đừng dựa vào `form` trên **phần tử chứa/nhóm** để suy ra các con bên trong đã liên kết; hãy kiểm tra `.form` trên từng điều khiển mà bạn cần gửi.

## 7. Điều khiển ngoài form được gửi như thế nào?

Giả sử:

~~~html
<form id="profile" action="/save-profile" method="post">
  <input type="hidden" name="source" value="web">
</form>

<label for="full-name">Họ tên</label>
<input
  id="full-name"
  type="text"
  name="fullName"
  form="profile"
  value="Nguyễn A">

<button type="submit" form="profile">Lưu hồ sơ</button>
~~~

Khi gửi, biểu mẫu có thể bao gồm:

~~~text
source = web
fullName = Nguyễn A
~~~

Điều này **không phụ thuộc** vào việc `<input id="full-name">` có nằm trong `<form>` hay không. Trình duyệt chọn các điều khiển **thuộc biểu mẫu** và đủ điều kiện đóng góp dữ liệu theo quy tắc gửi form của HTML.

### Form owner không đồng nghĩa mọi phần tử đều thành dữ liệu gửi

Một số nguyên tắc cần nhớ:

| Trường hợp | Có góp mặt như tên–giá trị khi gửi? |
| --- | --- |
| `<input name="email" form="profile">` với giá trị hợp lệ | Thường có, nếu không bị `disabled` và đủ điều kiện khác. |
| `<input id="email" form="profile">` nhưng thiếu `name` | Không tạo cặp tên–giá trị tương ứng. |
| `<input name="email" disabled form="profile">` | Không được gửi theo quy tắc thông thường. |
| `<input type="checkbox" name="agree" form="profile">` chưa chọn | Không gửi cặp giá trị checkbox chưa chọn. |
| Checkbox đã chọn có `name` | Có, với `value` khai báo hoặc mặc định `on` nếu không đặt value. |
| `<button type="button" form="profile">` | Không gửi biểu mẫu chỉ vì có `form`; cần sự kiện/hành động thích hợp. |
| `<button type="submit" form="profile">` khi được dùng để gửi | Là **submitter**; tên/giá trị của nút chỉ được gửi khi nó có `name` và là nút gửi được kích hoạt. |
| `<output form="profile">` | Có quan hệ với biểu mẫu nhưng không mặc định tạo mục dữ liệu gửi như `<input>`. |

**Chỉ có `form` chưa đủ để gửi dữ liệu**: phần tử còn cần các điều kiện riêng như `name`, trạng thái `disabled`, `checked` và loại điều khiển. Máy chủ cũng không được tin rằng các giá trị nhận được đã được kiểm tra đúng chỉ vì HTML có `required`.

### Nút gửi ngoài form vẫn có thể kích hoạt kiểm tra ràng buộc

~~~html
<form id="join" action="/join" method="post"></form>

<label for="join-email">Email</label>
<input
  id="join-email"
  name="email"
  type="email"
  required
  form="join">

<button type="submit" form="join">Tham gia</button>
~~~

Nếu email trống hoặc sai định dạng, trình duyệt hỗ trợ constraint validation thường ngăn việc gửi theo cách thông thường và báo trạng thái không hợp lệ. Ô email **ở ngoài form vẫn tham gia kiểm tra** vì nó thuộc form.

Nhớ rằng thông báo lỗi và cách đưa focus tới trường có thể khác giữa trình duyệt; khi thiết kế giao diện lớn, nên thử người dùng bàn phím và công nghệ hỗ trợ để chắc chắn lỗi được nêu rõ.

### Nút reset ngoài form

~~~html
<form id="options" action="/filter" method="get"></form>

<label for="keyword">Từ khóa</label>
<input id="keyword" name="q" form="options" value="HTML">

<button type="reset" form="options">Đặt lại bộ lọc</button>
~~~

Nút `type="reset"` tác động lên các điều khiển **thuộc biểu mẫu được chỉ định**, kể cả khi chúng nằm ngoài DOM subtree của form. Reset trả về giá trị/trạng thái mặc định của điều khiển theo quy tắc HTML; nó **không có nghĩa xóa mọi trường thành chuỗi rỗng**. Trong ví dụ, ô từ khóa có mặc định `value="HTML"` nên reset có thể trả về “HTML”.

## 8. Nút gửi ở ngoài form và thuộc tính ghi đè

Một nút gửi có thể nằm trong thanh công cụ cố định hoặc vùng hành động cuối trang nhưng vẫn chỉ định biểu mẫu:

~~~html
<form id="article-editor" action="/articles/save" method="post">
  <label for="article-title">Tiêu đề</label>
  <input id="article-title" name="title" required>
</form>

<footer>
  <button type="submit" form="article-editor">Lưu bài viết</button>
</footer>
~~~

`form="article-editor"` chỉ định **biểu mẫu bị gửi**, còn `type="submit"` chỉ định **hành động gửi**. Nút có thể đặt ở bất kỳ vùng cấu trúc HTML hợp lệ trong cùng tài liệu, không nhất thiết phải nằm trong footer.

### 8.1. Thuộc tính riêng của submitter có thể ghi đè form

Một nút gửi có thể chỉ định điểm đến và phương thức khác với giá trị mặc định trên phần tử form:

~~~html
<form id="editor" action="/bai-viet/luu" method="post">
  <label for="headline">Tiêu đề bài viết</label>
  <input id="headline" name="headline" required>
</form>

<div>
  <button type="submit" form="editor">
    Lưu bản nháp
  </button>

  <button
    type="submit"
    form="editor"
    formaction="/bai-viet/xuat-ban"
    formmethod="post">
    Xuất bản
  </button>
</div>
~~~

Khi dùng nút đầu, biểu mẫu gửi đến `/bai-viet/luu` theo `method="post"` của form. Khi dùng nút thứ hai, thuộc tính `formaction` có thể **ghi đè action của form** thành `/bai-viet/xuat-ban`.

| Thuộc tính của submitter | Thường ghi đè thuộc tính nào trên form? | Công dụng |
| --- | --- | --- |
| `formaction` | `action` | Thay URL đích khi dùng nút đó để gửi. |
| `formmethod` | `method` | Thay phương thức gửi, ví dụ `get` hoặc `post`. |
| `formenctype` | `enctype` | Thay kiểu mã hóa dữ liệu, hữu ích với tệp tải lên. |
| `formtarget` | `target` | Thay ngữ cảnh mở phản hồi, ví dụ cùng tab hoặc tab khác. |
| `formnovalidate` | Cơ chế kiểm tra ràng buộc của form | Bỏ qua kiểm tra ràng buộc phía trình duyệt cho lần gửi được kích hoạt bởi submitter đó. |

Các thuộc tính ghi đè này **không dùng thay cho `form`**. `form` xác định **ai là form owner**, còn `formaction`/`formmethod`… xác định **cách gửi khi một nút cụ thể là submitter**.

### 8.2. Ví dụ với nút “Lưu tạm chưa cần hoàn chỉnh”

~~~html
<form id="draft-editor" action="/save-draft" method="post">
  <label for="draft-title">Tiêu đề</label>
  <input id="draft-title" name="title" required>
</form>

<button
  type="submit"
  form="draft-editor"
  formnovalidate>
  Lưu nháp chưa hoàn chỉnh
</button>
~~~

`formnovalidate` là một thuộc tính Boolean có ý nghĩa **bỏ qua kiểm tra ràng buộc HTML khi gửi bằng nút đó**. Nó không bảo đảm server sẽ chấp nhận dữ liệu và **không vô hiệu hóa việc kiểm tra, xác thực hoặc phân quyền phía server**.

Đừng dùng `formnovalidate` cho hành động gửi dữ liệu chính thức chỉ để “sửa” các lỗi không điền được biểu mẫu; hãy giải quyết vấn đề nhãn, cấu trúc hoặc ràng buộc trước.

### 8.3. Nút mặc định có thể vô tình gửi form

Trong HTML, một `<button>` không khai báo `type` và có liên kết với form thường mặc định là **submit button**. Nếu nút chỉ mở trợ giúp hoặc bật bộ lọc, hãy viết:

~~~html
<button type="button" form="editor" id="show-help">
  Hiện hướng dẫn
</button>
~~~

Nút trên **không tự gửi form** chỉ vì khai báo `form`. Việc mở hướng dẫn cần được triển khai bằng mã xử lý phù hợp.

**Không sử dụng `<a href="#">` như nút submit**: hyperlink và điều khiển gửi có vai trò khác nhau, cả trong DOM lẫn thao tác bàn phím.

## 9. Kiểm tra qua DOM và FormData

### 9.1. Thuộc tính DOM `.form`

Trình duyệt cung cấp thuộc tính `form` trên nhiều điều khiển hỗ trợ liên kết biểu mẫu:

~~~html
<form id="survey-form" action="/survey" method="post"></form>
<input id="answer" name="answer" form="survey-form">
<button id="send" type="submit" form="survey-form">Gửi</button>
~~~

Trong Console:

~~~js
const input = document.getElementById("answer");
const button = document.getElementById("send");
const form = document.getElementById("survey-form");

console.log(input.form === form);  // true
console.log(button.form === form); // true
console.log(input.closest("form")); // null: input ở ngoài form
~~~

`input.form` trả về phần tử form owner (hoặc `null` nếu không có), trong khi `closest("form")` chỉ tìm một **tổ tiên DOM** khớp selector. Hai kết quả có thể khác nhau, và **đó chính là lý do tồn tại thuộc tính `form`**.

### 9.2. `form.elements` bao gồm điều khiển liên kết ngoài

~~~js
const form = document.getElementById("survey-form");

console.table([...form.elements].map((control) => ({
  tag: control.tagName.toLowerCase(),
  type: control.type || "(không có)",
  name: control.name || "(không có)",
  outsideForm: !form.contains(control)
})));
~~~

Trong ví dụ, `form.elements` bao gồm các phần tử liên quan đến biểu mẫu theo cơ chế hỗ trợ của trình duyệt, kể cả những điều khiển có `form="survey-form"` ở ngoài DOM subtree của `<form>`. Tập phần tử này **không đồng nghĩa** tất cả chúng sẽ tạo cặp tên–giá trị trong dữ liệu gửi (nút bấm và phần tử nhóm có quy tắc riêng).

### 9.3. Dùng `FormData` để quan sát dữ liệu trước khi gửi

Trong bản thử nghiệm, điền giá trị vào các trường rồi chạy:

~~~js
const form = document.getElementById("survey-form");
const data = new FormData(form);

console.table([...data.entries()].map(([name, value]) => ({
  name,
  value
})));
~~~

`new FormData(form)` thu thập các điều khiển đủ điều kiện gửi thuộc biểu mẫu, bao gồm điều khiển bên ngoài đã liên kết bằng `form`. Đoạn này **chưa tự gửi yêu cầu HTTP**; chỉ tạo một đối tượng dữ liệu trong bộ nhớ để xem kết quả.

**Lưu ý về submitter:** Dữ liệu của một nút submit được kích hoạt có thể được đưa vào payload khi trình duyệt thực hiện submit thực tế. `new FormData(form)` không tự giả định một nút gửi cụ thể đã được chọn. Nếu môi trường hỗ trợ constructor hai tham số, có thể dùng `new FormData(form, submitter)` với submitter hợp lệ để xây dữ liệu có xét nút đó.

Không in dữ liệu cá nhân thật, mật khẩu hoặc mã truy cập nhạy cảm lên Console trong quá trình kiểm tra; hãy dùng **giá trị giả**.

### 9.4. Ghi nhận nút nào đã gửi

Nếu một form có hai nút ở các vị trí khác nhau:

~~~html
<form id="task-form" action="/tasks/save" method="post">
  <input name="title" value="Bài tập HTML">
</form>

<button type="submit" form="task-form" name="intent" value="draft">
  Lưu nháp
</button>
<button type="submit" form="task-form" name="intent" value="publish">
  Xuất bản
</button>
~~~

Bạn có thể quan sát `SubmitEvent.submitter`:

~~~js
const taskForm = document.getElementById("task-form");

taskForm.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ dùng để thử nghiệm: ngăn gửi thật.
  console.log("Nút gửi:", event.submitter?.textContent.trim());
  console.log("Ý định:", event.submitter?.value);
});
~~~

Nút gửi nằm ngoài form vẫn có thể trở thành **submitter**. Đây là cách nhận diện nút được dùng khi cần phân biệt hai thao tác, miễn môi trường trình duyệt hỗ trợ API. Trong ứng dụng thật, **máy chủ phải xác thực ý định, dữ liệu và quyền**; không dựa hoàn toàn vào giá trị `intent` do client gửi.

### 9.5. `requestSubmit()` và `submit()` khác nhau

Khi cần gửi biểu mẫu bằng JavaScript:

~~~js
const form = document.getElementById("task-form");
const publishButton = document.querySelector(
  'button[form="task-form"][value="publish"]'
);

form.requestSubmit(publishButton);
~~~

`requestSubmit(submitter)` thực hiện quy trình gửi giống kích hoạt nút gửi phù hợp, bao gồm kiểm tra ràng buộc và sự kiện `submit` khi đáp ứng điều kiện. Submitter có thể nằm ngoài form nhưng **phải thuộc form**.

Trái lại, `form.submit()` kiểu cũ **không thực hiện kiểm tra ràng buộc HTML và không phát sự kiện `submit`** theo cùng cách. Nếu muốn giữ hành vi chuẩn, thường ưu tiên `requestSubmit()` hoặc để người dùng kích hoạt nút thật. Đừng dùng `submit()` như một mẹo vượt qua kiểm tra dữ liệu.

## 10. Trợ năng, cấu trúc đọc và bố cục

Thuộc tính `form` không tự quyết định vị trí điều khiển trong:

- Cây DOM.
- Thứ tự đọc của người dùng trình đọc màn hình.
- Thứ tự Tab của các điều khiển thông thường.
- Bố cục CSS.

Nó chỉ xác định **quan hệ với biểu mẫu sở hữu**, không phải “dịch” điều khiển vào DOM của form.

Ví dụ:

~~~html
<main>
  <h1>Tìm tài liệu</h1>

  <form id="search" action="/search" method="get"></form>

  <div class="search-controls">
    <label for="search-keyword">Từ khóa</label>
    <input
      id="search-keyword"
      type="search"
      name="q"
      form="search">
    <button type="submit" form="search">Tìm tài liệu</button>
  </div>
</main>
~~~

Dù form rỗng về mặt DOM, người dùng vẫn gặp nhãn, ô tìm kiếm, nút gửi theo thứ tự hợp lý. **Dùng `<label>` đúng cách và đặt các phần tử theo thứ tự DOM thuận đọc** là trách nhiệm riêng của người viết giao diện.

### Những điều nên kiểm tra bằng bàn phím

1. Nhấn **Tab** từ đầu trang: người dùng có đi từ ô nhập đến nút gửi theo thứ tự hợp lý không?
2. Khi focus vào ô nhập, nhãn có thể được nhận biết không?
3. Khi trường `required` bị bỏ trống, người dùng có nhận thông báo lỗi và biết trường nào cần sửa không?
4. Sau khi nhập giá trị hợp lệ, nhấn **Enter** trong trường hoặc kích hoạt nút gửi có hoạt động như mong đợi không?
5. Nút `reset` có mô tả rõ rằng dữ liệu sẽ trở về mặc định không?

Không nên dùng `tabindex` số dương để “sửa” bố cục khiến thứ tự Tab bị đảo; hãy sửa thứ tự DOM hoặc cách bố trí trước. `form` không phải công cụ điều khiển thứ tự focus.

### Mô tả và thông báo lỗi

Với một điều khiển ở ngoài form, bạn vẫn có thể gắn mô tả bằng `aria-describedby`:

~~~html
<form id="contact-form" action="/contact" method="post"></form>

<label for="message">Lời nhắn</label>
<p id="message-hint">Tối đa 500 ký tự.</p>
<textarea
  id="message"
  name="message"
  form="contact-form"
  maxlength="500"
  aria-describedby="message-hint"></textarea>

<button type="submit" form="contact-form">Gửi lời nhắn</button>
~~~

`aria-describedby` gắn **văn bản hướng dẫn** với điều khiển; `form` gắn **điều khiển** với biểu mẫu. Hai quan hệ độc lập nhưng bổ sung nhau.

## 11. Trường hợp tải tệp, dữ liệu nhạy cảm và kiểm tra phía server

### Điều khiển tải tệp ở ngoài biểu mẫu

~~~html
<form
  id="upload-form"
  action="/upload"
  method="post"
  enctype="multipart/form-data">
</form>

<label for="document">Chọn tài liệu</label>
<input
  id="document"
  type="file"
  name="document"
  form="upload-form">

<button type="submit" form="upload-form">Tải tài liệu lên</button>
~~~

Đây là một trường hợp `form` hữu ích, nhưng bản thân việc gắn owner **không thay thế** các yêu cầu của chức năng upload:

- Server phải có endpoint xử lý `POST /upload`.
- Biểu mẫu cần `enctype="multipart/form-data"` để gửi tệp bằng cơ chế form phù hợp.
- Server phải kiểm tra kích thước, loại dữ liệu, nội dung và quyền tải lên theo yêu cầu ứng dụng.
- Đừng coi phần mở rộng tệp, `accept` hay một ràng buộc ở client là kiểm tra bảo mật đầy đủ.

### Không gửi dữ liệu bí mật chỉ vì trường bị ẩn

~~~html
<!-- KHÔNG làm: giữ một khóa máy chủ trong input hidden -->
<input
  type="hidden"
  form="upload-form"
  name="serverApiSecret"
  value="DEMO-DO-NOT-USE">
~~~

Thuộc tính `form` và `type="hidden"` không tạo vùng bí mật. Giá trị gửi xuống trình duyệt có thể được người dùng xem/sửa. Máy chủ phải giữ các khóa thực sự bí mật ở phía server, và kiểm tra quyền với **mọi yêu cầu nhận được**.

### Tình huống có nhiều form

Khi một trang có form đăng nhập, form tìm kiếm và form cập nhật hồ sơ, hãy đặt ID khác nhau, ví dụ `search-form`, `login-form`, `profile-form`. Một thuộc tính `form` sai có thể khiến dữ liệu đi vào nhầm form và **nhầm đích gửi**.

Kiểm tra đặc biệt kỹ:

- Ô mật khẩu có bị gắn nhầm sang form tìm kiếm GET không?
- Nút “Lưu hồ sơ” có thực sự thuộc form hồ sơ không?
- Có thuộc tính `formaction` trên nút nào đưa dữ liệu sang endpoint không mong muốn không?
- Có trường nào bị đưa vào URL qua `method="get"` trong khi dữ liệu không nên xuất hiện ở query string không?

Không nên dùng GET để gửi mật khẩu hoặc thông tin xác thực nhạy cảm; đồng thời, chỉ dùng POST **không tự tạo an toàn** nếu thiếu HTTPS, xác thực phiên, kiểm tra quyền và các biện pháp chống tấn công phù hợp.

## 12. Kiểm tra trong DevTools

### 12.1. Kiểm tra mã nguồn và DOM

1. Mở ví dụ HTML phần 4 bằng trình duyệt.
2. Chọn **View Page Source / Xem nguồn trang** để thấy `<form id="course-registration">` và các điều khiển ở bên ngoài nó.
3. Mở **DevTools → Elements / Inspector**; kiểm tra mỗi điều khiển có `form="course-registration"`.
4. Chọn một input, tìm nhãn có `for` trỏ đúng `id`.
5. So sánh cây DOM hiện tại và HTML gốc nếu có JavaScript chỉnh sửa form hoặc ID sau khi trang tải.

### 12.2. Liệt kê điều khiển bên ngoài và form owner

Trong Console của trang thử nghiệm:

~~~js
const controls = [...document.querySelectorAll(
  "input[form], select[form], textarea[form], button[form], fieldset[form]"
)];

console.table(controls.map((control) => ({
  element: control.tagName.toLowerCase(),
  name: control.getAttribute("name") || "(không có)",
  declaredForm: control.getAttribute("form"),
  actualOwner: control.form?.id ?? "(không liên kết)",
  outsideOwner: control.form
    ? !control.form.contains(control)
    : "(không có owner)"
})));
~~~

Giải thích:

- `declaredForm` cho biết giá trị tác giả **viết vào thuộc tính**.
- `actualOwner` lấy từ quan hệ DOM thực tế, có thể không trùng ý định khi `id` sai hoặc thiếu.
- `outsideOwner` kiểm tra điều khiển có nằm **ngoài DOM subtree** của form owner hay không.

Đoạn mã này không kiểm tra mọi phần tử form-associated, không xác định nhãn đúng hay không và không chứng minh backend đã nhận dữ liệu. Đó là **bước rà soát cấu trúc**, không phải trình kiểm thử end-to-end.

### 12.3. Kiểm tra dữ liệu gửi mà không gọi server

Ví dụ với form `course-registration`:

~~~js
const form = document.getElementById("course-registration");
const values = [...new FormData(form).entries()];

console.table(values.map(([name, value]) => ({ name, value })));
~~~

Khi nhập giá trị hợp lệ, bảng thường có những khóa như `courseId`, `email`, `mode`, `note`. Các trường này nằm ở những vị trí khác nhau trong HTML nhưng **đều có form owner là `course-registration`**.

Nếu một trường không xuất hiện, hãy kiểm tra theo thứ tự:

1. Có `name` hay không?
2. Có `form="course-registration"` đúng ID hay không?
3. Trường có bị `disabled` hoặc nằm trong một vùng `fieldset disabled` áp dụng cho nó không?
4. Với checkbox/radio: đã được chọn chưa?
5. Điều khiển thuộc form thật sự nào theo thuộc tính `.form`?

### 12.4. Kiểm tra Network khi gửi thật

Khi đã có máy chủ thử nghiệm hợp lệ:

1. Mở tab **Network**, bật ghi nhận yêu cầu.
2. Nhập **dữ liệu giả** vào các trường, nhấn nút gửi.
3. Quan sát phương thức yêu cầu (GET/POST), URL đích và trường dữ liệu nếu DevTools hiển thị.
4. Đối chiếu trường ngoài form với dữ liệu server thực sự nhận.
5. Thử sửa `form="course-registration"` thành ID không tồn tại rồi so sánh; **khôi phục giá trị đúng sau thử nghiệm**.

Không dùng dữ liệu cá nhân hoặc mật khẩu thật trong ảnh chụp hay báo cáo thử nghiệm. Nếu `action` chưa có endpoint, lỗi HTTP là dự kiến và **không chứng minh rằng thuộc tính `form` không hoạt động**.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Viết `form="#register"` | Có dấu `#`, không khớp ID `register`. | Dùng `form="register"`. |
| Dùng `form="/register"` | Nhầm `form` với `action` URL. | Gắn `id` trên form, `form="id"` trên điều khiển. |
| Form chỉ có `name`, không có `id` | Điều khiển ngoài không có ID form để tham chiếu. | Thêm `id` duy nhất vào `<form>`. |
| Hai form có cùng `id` | Quan hệ owner có thể sai hoặc nhập nhằng. | Đảm bảo `id` duy nhất. |
| Ô nhập bên ngoài có `form` nhưng thiếu `name` | Không tạo cặp dữ liệu gửi cho ô đó. | Khai báo `name` phù hợp. |
| Label ở ngoài form không có `for` | Người dùng công nghệ hỗ trợ có thể không có tên điều khiển rõ ràng. | Gắn `for` với `id` của ô nhập. |
| Đặt `form` lên `<fieldset>` rồi tưởng mọi con tự thuộc form | Điều khiển con ngoài form có thể không được gửi. | Gắn `form` lên từng input/select/textarea cần thiết. |
| Dùng `form="a b"` để gắn hai form | Không có cơ chế nhiều form owner bằng danh sách ID. | Thiết kế một owner hoặc tách điều khiển rõ ràng. |
| Lồng hai thẻ `<form>` | Cấu trúc HTML không hợp lệ, DOM có thể khác dự định. | Dùng hai form độc lập; liên kết ngoài qua `form`. |
| Nút ngoài form thiếu `form` | Nút không biết phải gửi biểu mẫu nào. | Thêm `form="id"` và `type="submit"`. |
| Nút mở trợ giúp không có `type="button"` | Có thể vô tình gửi form. | Ghi rõ `type="button"`. |
| `formnovalidate="false"` vẫn bỏ qua ràng buộc | Đây là thuộc tính Boolean. | Bỏ `formnovalidate` nếu muốn kiểm tra ràng buộc. |
| Giả định `new FormData(form)` luôn chứa nút gửi đã nhấp | Constructor một tham số không tự biết submitter. | Kiểm tra `SubmitEvent.submitter` hoặc API phù hợp. |
| Dùng `form.submit()` rồi chờ sự kiện `submit` và validation | API này bỏ qua cơ chế tương ứng. | Ưu tiên `requestSubmit()` hoặc nút gửi thật. |
| Dữ liệu mật khẩu bị gửi bằng GET do nút ghi đè `formmethod` | Dữ liệu có thể xuất hiện trong URL. | Kiểm tra phương thức, endpoint và bảo mật server. |
| Chỉ dùng JS để thu thập các trường ngoài form | Phụ thuộc script, dễ mất chức năng khi lỗi. | Dùng quan hệ `form` gốc khi phù hợp. |

## 14. Bài tập thực hành

### Bài 1: Liên kết ô nhập và nút bên ngoài

Cho:

~~~html
<form id="feedback" action="/feedback" method="post"></form>

<label for="feedback-message">Phản hồi</label>
<textarea id="feedback-message" name="message"></textarea>

<button type="submit">Gửi phản hồi</button>
~~~

**Yêu cầu:** Giữ `<textarea>` và `<button>` ở ngoài form; bổ sung những thuộc tính cần thiết để cả hai thuộc biểu mẫu `feedback`. Giải thích vì sao `for="feedback-message"` trên nhãn không thay thế được liên kết form owner.

### Bài 2: Dự đoán FormData

Cho:

~~~html
<form id="quiz" action="/quiz" method="post">
  <input type="hidden" name="topic" value="html">
</form>

<input
  id="answer"
  name="answer"
  value="A"
  form="quiz">

<input
  name="debug"
  value="test"
  disabled
  form="quiz">

<button type="submit" form="quiz">Nộp bài</button>
~~~

**Yêu cầu:** Dự đoán các cặp dữ liệu của `new FormData(document.getElementById("quiz"))`. Giải thích vì sao trường `debug` không xuất hiện.

### Bài 3: Tìm form owner chính xác

~~~html
<form id="a">
  <input id="one" name="one" value="1">
  <input id="two" name="two" value="2" form="b">
</form>
<form id="b"></form>
~~~

**Yêu cầu:** Xác định `document.getElementById("one").form.id` và `document.getElementById("two").form.id`. Giải thích ngắn gọn.

### Bài 4: Sửa fieldset ngoài form

~~~html
<form id="application" action="/apply" method="post"></form>

<fieldset form="application">
  <legend>Thông tin đăng ký</legend>
  <label for="full-name">Họ tên</label>
  <input id="full-name" name="fullName" required>
  <label for="level">Trình độ</label>
  <select id="level" name="level">
    <option value="beginner">Mới bắt đầu</option>
    <option value="advanced">Nâng cao</option>
  </select>
</fieldset>

<button type="submit" form="application">Gửi</button>
~~~

**Yêu cầu:** Sửa đoạn mã để cả ô tên và danh sách lựa chọn được gửi cùng `application` mà vẫn giữ fieldset ở bên ngoài form.

### Bài 5: Hai nút gửi ở cuối trang

Form có `id="article"`, `action="/article/draft"` và `method="post"`. Hãy viết hai nút **ngoài form**:

1. **Lưu nháp**: gửi theo `action` mặc định.
2. **Xuất bản**: gửi tới `/article/publish` bằng POST.

Giải thích vai trò của `form`, `type="submit"` và `formaction`.

### Bài 6: Tự kiểm tra bằng DevTools

Sử dụng ví dụ phần 4 và:

1. Mở Console, kiểm tra `document.getElementById("learner-email").form.id`.
2. Liệt kê `form.elements`; chỉ ra ít nhất một phần tử nằm ngoài DOM subtree của form.
3. Điền email hợp lệ, chọn hình thức học, rồi tạo `new FormData(form)` để xem dữ liệu.
4. Xóa tạm `form` của `<select>` trong DevTools; xem điều gì thay đổi.
5. Khôi phục thuộc tính và thử nút gửi với một trường `required` bỏ trống.

## 15. Tự đối chiếu bài tập

**Bài 1:**

~~~html
<form id="feedback" action="/feedback" method="post"></form>

<label for="feedback-message">Phản hồi</label>
<textarea
  id="feedback-message"
  name="message"
  form="feedback"></textarea>

<button type="submit" form="feedback">Gửi phản hồi</button>
~~~

`for` liên kết nhãn với textarea; `form` liên kết textarea và nút gửi với biểu mẫu. Hai quan hệ khác nhau.

**Bài 2:** `FormData` gồm `topic = html` và `answer = A`. Trường `debug` bị `disabled` nên không được thêm vào dữ liệu. Nút submit không có `name`, nên không có cặp tên–giá trị cho nó trong kết quả.

**Bài 3:** `one.form.id` là `"a"` vì nó thuộc form cha; `two.form.id` là `"b"` vì thuộc tính `form="b"` chỉ định chủ sở hữu khác.

**Bài 4:**

~~~html
<form id="application" action="/apply" method="post"></form>

<fieldset form="application">
  <legend>Thông tin đăng ký</legend>

  <label for="full-name">Họ tên</label>
  <input
    id="full-name"
    name="fullName"
    form="application"
    required>

  <label for="level">Trình độ</label>
  <select id="level" name="level" form="application">
    <option value="beginner">Mới bắt đầu</option>
    <option value="advanced">Nâng cao</option>
  </select>
</fieldset>

<button type="submit" form="application">Gửi</button>
~~~

**Bài 5:**

~~~html
<form id="article" action="/article/draft" method="post">
  <label for="article-name">Tiêu đề</label>
  <input id="article-name" name="title" required>
</form>

<button type="submit" form="article">Lưu nháp</button>
<button
  type="submit"
  form="article"
  formaction="/article/publish"
  formmethod="post">
  Xuất bản
</button>
~~~

Thuộc tính `form` xác định biểu mẫu sở hữu nút; `type="submit"` xác định chức năng gửi; `formaction` ghi đè endpoint riêng của nút “Xuất bản”.

**Bài 6:** Với ví dụ phần 4, `learner-email.form.id` phải bằng `"course-registration"`. `form.elements` bao gồm email, hình thức học, ghi chú và nút ngoài form, cùng trường hidden trong form. Khi xóa thuộc tính `form` khỏi `select` bên ngoài, nó không còn thuộc form và không được thu thập trong `FormData`. Khi nhập thiếu email, kiểm tra `required` phải được áp dụng cho trường được liên kết.

## 16. Checklist trước khi xuất bản

- [ ] Mỗi biểu mẫu được điều khiển ngoài tham chiếu có một `id` **duy nhất** trong tài liệu.
- [ ] Thuộc tính `form` trên điều khiển dùng **ID thuần**, không có dấu `#` hoặc đường dẫn URL.
- [ ] Các điều khiển cần gửi đã khai báo `name` phù hợp và không bị `disabled` ngoài ý định.
- [ ] Nút submit/reset ngoài biểu mẫu có `form="id"` đúng và `type` rõ ràng.
- [ ] Các nhãn dùng `for` trỏ đến đúng `id` của điều khiển; không nhầm với `form`.
- [ ] Không lồng các thẻ `<form>` vào nhau hoặc cố gắn một điều khiển với hai biểu mẫu cùng lúc.
- [ ] Nếu có fieldset ngoài form, từng điều khiển con cần thiết có liên kết owner riêng.
- [ ] Các trường bên ngoài vẫn được kiểm tra `required`, `type`, `pattern`… theo nhu cầu.
- [ ] Các nút có `formaction`/`formmethod`/`formenctype` đã được kiểm tra để tránh gửi sai endpoint hoặc để lộ dữ liệu trong URL.
- [ ] `formnovalidate` chỉ được dùng có chủ đích, không thay cho kiểm tra dữ liệu ở server.
- [ ] Thứ tự đọc và thứ tự Tab hợp lý; thông báo lỗi và mô tả có thể tiếp cận bằng bàn phím/công nghệ hỗ trợ.
- [ ] Đã kiểm tra `control.form`, `form.elements` và `FormData` với dữ liệu thử nghiệm.
- [ ] Nếu gửi dữ liệu thật, server thực sự xử lý `action`, xác thực và kiểm tra quyền/giá trị nhận được.
- [ ] Các thao tác chính vẫn sử dụng được khi CSS hoặc JavaScript không tải, vì quan hệ `form` là tính năng gốc của HTML.

**Ghi nhớ:** Thuộc tính `form="id-cua-bieu-mau"` trả lời câu hỏi **“Điều khiển này thuộc biểu mẫu nào?”**, không phải “Nó nằm ở đâu trên màn hình?”. Hãy giữ `id` của form rõ ràng, `name` của trường đúng mục đích, nhãn kết nối bằng `for` và kiểm tra dữ liệu ở server. Khi dùng đúng, bạn có thể bố trí nút và ô nhập linh hoạt mà vẫn giữ được ngữ nghĩa HTML, khả năng tiếp cận và cơ chế gửi biểu mẫu mặc định ngay cả khi tài nguyên tải chậm.
