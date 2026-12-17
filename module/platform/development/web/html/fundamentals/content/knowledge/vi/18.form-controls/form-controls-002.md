# password và giới hạn của việc chỉ che ký tự hiển thị

Khi người dùng nhập mật khẩu vào một biểu mẫu, trình duyệt thường hiển thị dấu chấm hoặc ký hiệu che thay vì các ký tự thật. Cách hiển thị này giúp giảm nguy cơ người đứng gần nhìn thấy mật khẩu qua màn hình, nhưng **không có nghĩa mật khẩu đã được mã hóa, không thể bị đọc hoặc đã được gửi an toàn**. Trong HTML, `<input type="password">` chủ yếu là một **điều khiển nhập văn bản nhạy cảm với cách hiển thị được che**, không phải hệ thống bảo mật hoàn chỉnh.

Bài này thuộc chương **Điều khiển biểu mẫu** của module **WEB_HTML**. Mục tiêu chung của module là viết HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc gặp lỗi. Trọng tâm của bài là **cách khai báo trường mật khẩu và những giới hạn của việc chỉ che ký tự hiển thị**, kết hợp hành vi trình duyệt, khả năng tiếp cận, quá trình gửi dữ liệu và nguyên tắc xử lý phía máy chủ.

Sau khi học, bạn có thể:

- Viết trường mật khẩu có `<label>`, `id`, `name`, `type="password"` và thuộc tính phù hợp với mục đích biểu mẫu.
- Giải thích vì sao các dấu chấm trên màn hình **không** mã hóa dữ liệu, không ngăn JavaScript có quyền truy cập đọc giá trị và không bảo vệ đường truyền.
- Dùng `autocomplete="current-password"` và `autocomplete="new-password"` đúng ngữ cảnh để hỗ trợ trình quản lý mật khẩu.
- Phân biệt ràng buộc nhập ở trình duyệt với kiểm tra và bảo vệ thật sự ở phía máy chủ.
- Viết nút **Hiện/Ẩn mật khẩu** có thể dùng bằng bàn phím, với phương án hoạt động khi JavaScript không tải.
- Thiết kế và kiểm tra biểu mẫu mật khẩu phù hợp với kết nối chậm, lỗi máy chủ, chức năng tự điền và công nghệ hỗ trợ.

## 1. Trường password thực sự làm gì?

Mẫu cơ bản nhất:

```html
<form action="/dang-nhap" method="post">
  <label for="mat-khau">Mật khẩu</label>
  <input
    id="mat-khau"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >
  <button type="submit">Đăng nhập</button>
</form>
```

Khi người dùng gõ vào ô này, trình duyệt **thường che ký tự** bằng dấu chấm hoặc ký hiệu tương tự. Cách biểu diễn cụ thể phụ thuộc trình duyệt, hệ điều hành, cài đặt của người dùng và đôi khi có tính năng hiển thị ký tự vừa nhập trong thời gian ngắn. Điều quan trọng là **giá trị thật vẫn được giữ** để biểu mẫu có thể gửi đến máy chủ.

Trong đoạn mã:

- `type="password"` báo cho trình duyệt rằng đây là trường nhập mật khẩu và yêu cầu cách hiển thị phù hợp.
- `id="mat-khau"` là đích cho `<label for="mat-khau">`; người dùng có thể chọn nhãn để đưa focus vào ô.
- `name="password"` là tên trường được dùng khi tạo dữ liệu gửi từ biểu mẫu. Thiếu `name` thì giá trị của trường thông thường **không được đưa vào dữ liệu gửi form**.
- `autocomplete="current-password"` thông báo đây là **mật khẩu hiện tại**, giúp trình duyệt hoặc trình quản lý mật khẩu hiểu ngữ cảnh.
- `required` bật kiểm tra bắt buộc nhập của trình duyệt trong những tình huống hỗ trợ constraint validation.
- `method="post"` yêu cầu gửi dữ liệu theo phương thức POST; việc này khác với GET và được giải thích ở phần sau.

**Cần tạo endpoint `/dang-nhap` thật** khi triển khai ứng dụng. Một trang HTML chỉ có form không thể tự xác minh mật khẩu hoặc đăng nhập nếu máy chủ chưa xử lý yêu cầu.

### 1.1. Che ký tự không đồng nghĩa bảo vệ mật khẩu

Hãy phân biệt:

| Điều xảy ra | `type="password"` có thực hiện không? |
| --- | --- |
| Che phần lớn ký tự khi người dùng nhập | **Có**, đó là mục đích chính. |
| Cho công nghệ hỗ trợ nhận biết đây là trường mật khẩu | **Có thể**, qua ngữ nghĩa và API của trình duyệt. |
| Lưu giá trị thật để gửi cùng biểu mẫu | **Có**, nếu trường hợp lệ để gửi và có `name`. |
| Mã hóa giá trị mật khẩu trước khi gửi | **Không**. |
| Bảo vệ kết nối HTTP bằng TLS/HTTPS | **Không**. |
| Ngăn mọi JavaScript trong cùng trang đọc giá trị | **Không**. |
| Ngăn mã độc, tiện ích mở rộng nguy hiểm hoặc người có quyền trên thiết bị | **Không**. |
| Bảo đảm máy chủ băm mật khẩu, chống dò đoán và lưu an toàn | **Không**. |

Một kiểu nhập đúng chỉ là **một lớp của trải nghiệm sử dụng**. Bảo vệ mật khẩu cần những lớp khác ở đường truyền, ứng dụng và máy chủ.

## 2. Giá trị mật khẩu đi đâu khi người dùng gõ?

Về mặt DOM, `<input>` là một phần tử trong cây tài liệu. Khi được nhập, nó có thuộc tính/giá trị trạng thái hiện tại mà mã JavaScript có quyền chạy trong trang có thể truy cập.

Ví dụ minh họa **chỉ để hiểu cơ chế**, không được dùng để thu thập hoặc ghi log mật khẩu thật:

```javascript
const oNhap = document.querySelector('input[type="password"]');

if (oNhap) {
  // Giá trị vẫn tồn tại trong bộ nhớ của trang.
  const soKyTu = oNhap.value.length;
  console.log("Số đơn vị ký tự đang nhập:", soKyTu);

  // KHÔNG làm trong ứng dụng thật:
  // console.log(oNhap.value);
}
```

Việc trường đang hiện dấu chấm trên màn hình **không làm thuộc tính `value` biến thành các dấu chấm**. Điều đó giúp form hoạt động, nhưng cũng có nghĩa script không đáng tin cậy chạy trong trang có thể gây rủi ro nếu được phép truy cập dữ liệu.

Sơ đồ luồng dữ liệu khái niệm:

```text
Người dùng nhập mật khẩu
          |
          v
<input type="password">
  - Hiển thị thường được che
  - Giá trị thật tồn tại trong trạng thái biểu mẫu/DOM
          |
          v
Người dùng gửi form (POST)
          |
          v
Trình duyệt tạo nội dung yêu cầu HTTP
          |
          v
Kết nối HTTPS/TLS (nếu website được cấu hình đúng)
          |
          v
Máy chủ nhận và kiểm tra thông tin đăng nhập
          |
          v
Xác thực, quản lý phiên và lưu trữ an toàn
```

**Lưu ý quan trọng:** TLS bảo vệ dữ liệu **khi truyền qua mạng** giữa các điểm kết nối TLS; dữ liệu vẫn cần tồn tại dưới dạng có thể xử lý ở trình duyệt và phía máy chủ. Do đó, có thể thấy trường dữ liệu trong Developer Tools ở môi trường người dùng có quyền, ngay cả khi kết nối HTTPS được bảo vệ đúng. Không thử bằng mật khẩu thật trong công cụ hoặc ví dụ chia sẻ công khai.

### 2.1. Có thể đọc giá trị bằng JavaScript không?

Về mặt kỹ thuật, có. Chẳng hạn:

```javascript
const input = document.getElementById("mat-khau");
const daNhap = Boolean(input && input.value.length > 0);
```

Đoạn này chỉ kiểm tra ô có chứa giá trị hay không. **Không nên gửi giá trị mật khẩu tới dịch vụ phân tích hành vi, console, URL hoặc nơi lưu trữ tùy tiện.** Không có cơ chế bảo mật nào từ `type="password"` ngăn một script chạy cùng ngữ cảnh trang đọc trực tiếp giá trị.

Khi thiết kế hệ thống, cần hạn chế script bên thứ ba, ngăn lỗ hổng XSS, dùng chính sách bảo mật nội dung phù hợp và quản trị quyền truy cập. Đây là các việc **ngoài phạm vi một thuộc tính HTML**, nhưng cần biết để không đánh giá sai khả năng bảo vệ của việc che ký tự.

## 3. Các thuộc tính quan trọng của trường password

Một trường mật khẩu là một loại `<input>`, nên có nhiều thuộc tính chung với các trường nhập khác.

| Thuộc tính | Vai trò | Điều cần tránh hiểu sai |
| --- | --- | --- |
| `type="password"` | Chọn giao diện nhập mật khẩu có ký tự được che. | Không phải mã hóa. |
| `id` + `<label for>` | Cấp tên hiển thị và tên có thể tiếp cận cho điều khiển. | `placeholder` không thay thế nhãn. |
| `name` | Định danh trường khi gửi form. | `id` không tự thay thế `name`. |
| `autocomplete="current-password"` | Gợi ý đây là mật khẩu của tài khoản đã có. | Không phải yêu cầu trình duyệt buộc phải tự điền. |
| `autocomplete="new-password"` | Gợi ý đây là mật khẩu mới khi đăng ký/đổi mật khẩu. | Không phải chức năng tự tạo mật khẩu an toàn của HTML. |
| `required` | Kiểm tra trường có giá trị trước khi gửi trong quy trình xác thực ràng buộc thông thường. | Không thay kiểm tra phía máy chủ. |
| `minlength` / `maxlength` | Đặt giới hạn độ dài đầu vào ở trình duyệt. | Không chứng minh mật khẩu đủ mạnh hay server đã xác thực. |
| `pattern` | Áp quy tắc biểu thức chính quy nếu thật sự cần. | Mẫu quá chặt có thể loại bỏ mật khẩu dài, hợp lệ. |
| `aria-describedby` | Kết nối trường với hướng dẫn/lỗi bằng ID. | Không thay thế `<label>`. |
| `disabled` | Vô hiệu hóa điều khiển và thông thường không gửi giá trị trong form. | Không phải cách bảo vệ bí mật. |
| `readonly` | Không cho người dùng sửa trực tiếp theo cách thông thường. | Giá trị có thể vẫn được gửi và truy cập qua script; không phải bảo mật. |

Các giá trị `minlength`/`maxlength` được hiểu theo **đơn vị mã UTF-16** trong xử lý ràng buộc HTML, nên không phải lúc nào cũng đúng với số ký tự mà người dùng nhìn thấy, nhất là với emoji hoặc ký tự kết hợp. Máy chủ vẫn cần thống nhất chính sách độ dài và cách tính của hệ thống; tránh tạo thông báo “12 ký tự” nếu thực tế cách kiểm đếm có khác biệt quan trọng.

### 3.1. Một trường mật khẩu dễ sử dụng

```html
<label for="mat-khau-dang-ky">Mật khẩu mới</label>
<p id="goi-y-mat-khau">
  Dùng mật khẩu dài, khó đoán và chưa dùng cho tài khoản khác.
  Bạn có thể dùng một cụm mật khẩu dễ nhớ.
</p>

<input
  id="mat-khau-dang-ky"
  name="password"
  type="password"
  autocomplete="new-password"
  aria-describedby="goi-y-mat-khau"
  minlength="12"
  required
>
```

Cách tổ chức này có lợi vì:

1. Nhãn **luôn nhìn thấy**, không biến mất khi bắt đầu gõ.
2. Chỉ dẫn nằm trong một đoạn văn thật, giúp người dùng đọc trước hoặc sau khi nhập.
3. `aria-describedby` gắn nội dung gợi ý với điều khiển trong cây tiếp cận.
4. `autocomplete` giúp trình quản lý mật khẩu nhận biết đây là mật khẩu **mới**.
5. `minlength` cung cấp gợi ý và kiểm tra tại trình duyệt nhưng **không thay kiểm tra phía máy chủ**.

Con số 12 trong ví dụ là **quy tắc giả định của bài thực hành**, không phải một tiêu chuẩn cố định cho mọi ứng dụng. Hệ thống thật cần chọn chính sách phù hợp với mô hình rủi ro, cho phép mật khẩu dài và tránh các hạn chế không cần thiết đối với những cụm mật khẩu an toàn.

### 3.2. Vì sao không nên chỉ dùng placeholder?

Cách viết khó tiếp cận:

```html
<!-- Không nên: thiếu nhãn hiển thị bền vững. -->
<input
  type="password"
  name="password"
  placeholder="Mật khẩu">
```

`placeholder` là gợi ý tạm thời, có thể biến mất khi người dùng nhập và không thay thế một **tên điều khiển có ý nghĩa**. Người dùng quay lại trường có thể không biết nó yêu cầu gì; một số công nghệ hỗ trợ cũng xử lý placeholder khác nhau.

Cách viết tốt hơn:

```html
<label for="password-login">Mật khẩu</label>
<input
  id="password-login"
  name="password"
  type="password"
  autocomplete="current-password"
  required>
```

Một trường mật khẩu không cần biểu tượng ổ khóa để được nhận biết. Nếu thêm icon, hãy bảo đảm nó không thay thế nhãn và có xử lý văn bản thay thế phù hợp khi mang ý nghĩa.

## 4. Đăng nhập: current-password, username và POST

Một biểu mẫu đăng nhập cơ bản thường có **tên tài khoản hoặc email** và **mật khẩu hiện tại**. Đặt các trường trong cùng một form giúp trình duyệt và trình quản lý mật khẩu liên kết chúng với nhau.

```html
<form action="/dang-nhap" method="post">
  <div>
    <label for="login-email">Email tài khoản</label>
    <input
      id="login-email"
      name="email"
      type="email"
      autocomplete="username"
      required>
  </div>

  <div>
    <label for="login-password">Mật khẩu</label>
    <input
      id="login-password"
      name="password"
      type="password"
      autocomplete="current-password"
      required>
  </div>

  <button type="submit">Đăng nhập</button>
</form>
```

Trong trường hợp này:

- `autocomplete="username"` dùng được ngay cả khi tên đăng nhập thực tế là địa chỉ email. Đây là thông tin nhận diện tài khoản cho chức năng tự điền.
- `autocomplete="current-password"` giúp trình duyệt nhận ra ô mật khẩu của tài khoản **đã tồn tại**.
- `method="post"` gửi dữ liệu dưới dạng thân yêu cầu theo cơ chế form thông thường, thay vì đưa trực tiếp các cặp tên/giá trị vào truy vấn URL như `GET`.
- `required` chỉ kiểm tra trường không rỗng tại trình duyệt; nó không biết tài khoản có tồn tại hay mật khẩu có đúng.

**Không dùng GET để gửi mật khẩu.** Nếu viết `method="get"`, dữ liệu biểu mẫu có thể xuất hiện trong URL, lịch sử, log máy chủ, hệ thống phân tích và bị chia sẻ ngoài ý muốn. POST tránh việc đặt mật khẩu vào query string theo cách gửi form thông thường nhưng **POST tự nó không mã hóa đường truyền**.

Trong ứng dụng triển khai thật, cần phục vụ trang qua **HTTPS**, gửi đến endpoint HTTPS hợp lệ, kiểm soát việc chuyển hướng và bảo vệ thông tin nhạy cảm trong log/hệ thống giám sát. Nếu ứng dụng ở dưới một URL HTTPS và `action="/dang-nhap"`, đường dẫn tương đối theo gốc origin dùng scheme HTTPS của trang hiện tại; vẫn phải kiểm tra hạ tầng để không chuyển dữ liệu xuống HTTP không an toàn.

### 4.1. POST có thay cho HTTPS không?

Không. Hai khái niệm khác nhau:

| Cơ chế | Mục đích chính | Không bảo đảm |
| --- | --- | --- |
| `type="password"` | Che ký tự trong giao diện nhập. | Bảo mật mạng và lưu trữ. |
| `method="post"` | Đưa dữ liệu form vào nội dung yêu cầu HTTP thay vì URL query theo cách thông thường. | Mã hóa dữ liệu khi gửi. |
| HTTPS/TLS | Bảo vệ tính bí mật và toàn vẹn trong quá trình truyền qua kết nối được thiết lập đúng. | Máy khách/máy chủ hoàn toàn miễn nhiễm mã độc. |
| Xác thực và bảo vệ máy chủ | Kiểm tra thông tin đăng nhập, giới hạn lạm dụng, quản lý phiên. | Không tự sửa những lỗi UX hoặc lộ mật khẩu phía trình duyệt. |
| Băm mật khẩu phù hợp khi lưu | Giảm tác hại nếu kho dữ liệu mật khẩu bị rò rỉ. | Không thay HTTPS hoặc chặn tấn công đoán mật khẩu. |

Người dùng nên đăng nhập vào **đúng website đáng tin cậy**. Một trang giả mạo có thể dựng trường `type="password"` giống hệt trang thật; che ký tự không giúp người dùng biết trang đó có phải chính chủ hay không.

## 5. Đăng ký và đổi mật khẩu: new-password

Một biểu mẫu **tạo tài khoản** thường cần dùng `autocomplete="new-password"` thay vì `current-password`.

```html
<form action="/tao-tai-khoan" method="post">
  <label for="register-email">Email</label>
  <input
    id="register-email"
    name="email"
    type="email"
    autocomplete="username"
    required>

  <label for="register-password">Mật khẩu mới</label>
  <p id="register-hint">
    Dùng ít nhất 12 đơn vị ký tự theo quy tắc của ví dụ này.
    Ưu tiên mật khẩu dài, riêng biệt cho tài khoản.
  </p>
  <input
    id="register-password"
    name="password"
    type="password"
    autocomplete="new-password"
    aria-describedby="register-hint"
    minlength="12"
    required>

  <label for="register-confirm">Nhập lại mật khẩu mới</label>
  <input
    id="register-confirm"
    name="confirm_password"
    type="password"
    autocomplete="new-password"
    required>

  <button type="submit">Tạo tài khoản</button>
</form>
```

Việc lặp lại mật khẩu chỉ là **lựa chọn thiết kế**; nhiều sản phẩm ưu tiên nút hiện/ẩn mật khẩu thay vì bắt người dùng nhập hai lần. Nếu có trường xác nhận, kiểm tra hai trường khớp nhau ở phía máy chủ, dù có JavaScript kiểm tra sớm để cải thiện trải nghiệm.

Trong biểu mẫu **đổi mật khẩu**, có thể có cả mật khẩu hiện tại và mật khẩu mới:

```html
<label for="old-password">Mật khẩu hiện tại</label>
<input
  id="old-password"
  name="current_password"
  type="password"
  autocomplete="current-password"
  required>

<label for="changed-password">Mật khẩu mới</label>
<input
  id="changed-password"
  name="new_password"
  type="password"
  autocomplete="new-password"
  required>
```

Giá trị `autocomplete` khác nhau cho hai trường giúp trình quản lý mật khẩu không nhầm mật khẩu đã lưu với mật khẩu mới chuẩn bị được thiết lập.

### 5.1. Có nên tắt autocomplete để “bảo mật hơn”?

Không nên mặc định đặt `autocomplete="off"` trên mọi ô mật khẩu. Trình quản lý mật khẩu giúp người dùng tạo và dùng mật khẩu dài, riêng biệt, giảm việc tái sử dụng. Nhiều trình duyệt còn có thể **bỏ qua** yêu cầu tắt autocomplete với những biểu mẫu đăng nhập vì lợi ích và hành vi của trình quản lý mật khẩu.

Thực hành tốt hơn là gắn **token đúng ngữ cảnh**, đặt trường username/định danh rõ ràng và kiểm tra tính tương thích với tính năng tự điền. Nếu ứng dụng có yêu cầu bảo mật đặc biệt, đánh giá cụ thể thay vì ngăn người dùng dùng trình quản lý mật khẩu một cách tùy ý.

### 5.2. Không ngăn người dùng dán mật khẩu

Cấm `paste` trên trường mật khẩu thường gây khó khăn cho người dùng trình quản lý mật khẩu hoặc người dùng cần hỗ trợ nhập. Ví dụ cách làm không nên có:

```javascript
// KHÔNG khuyến nghị:
passwordInput.addEventListener("paste", (event) => {
  event.preventDefault();
});
```

Cách cấm dán không chứng minh rằng người dùng đang nhập thủ công an toàn hơn. Nó có thể thúc đẩy người dùng chọn mật khẩu ngắn hoặc dễ nhớ theo cách không an toàn. Không viết logic chặn copy/paste hoặc autofill khi không có lý do cụ thể, đã đánh giá đầy đủ.

## 6. Nút Hiện/Ẩn mật khẩu và giới hạn của nó

Một số người dùng nhập sai mật khẩu vì không nhìn được ký tự. **Nút Hiện/Ẩn mật khẩu** có thể giúp họ xác minh nội dung đang nhập, đặc biệt trên thiết bị cảm ứng. Tuy nhiên, khi bấm “Hiện”, ký tự thật xuất hiện trên màn hình và người đứng gần có thể nhìn thấy. Vì vậy, nút phải do **người dùng chủ động kích hoạt**, có nhãn rõ và không tự mở mật khẩu ngoài ý muốn.

### 6.1. HTML nền không phụ thuộc JavaScript

```html
<form action="/dang-nhap" method="post">
  <label for="pw-toggle-demo">Mật khẩu</label>

  <input
    id="pw-toggle-demo"
    name="password"
    type="password"
    autocomplete="current-password"
    required>

  <button
    id="pw-toggle-button"
    type="button"
    aria-controls="pw-toggle-demo"
    hidden>
    Hiện mật khẩu
  </button>

  <button type="submit">Đăng nhập</button>
</form>
```

Phần quan trọng:

- `<input type="password">` hoạt động bằng HTML.
- Nút chuyển chế độ bắt đầu có thuộc tính `hidden`, nên khi JavaScript **không chạy**, người dùng không gặp một nút không làm gì.
- `type="button"` để nút hiện/ẩn **không vô tình gửi form**. Nút đăng nhập có `type="submit"` riêng.
- `aria-controls` là tham chiếu bổ sung tới ô được điều khiển; mức độ công bố tùy công nghệ hỗ trợ. Tên nút rõ ràng vẫn là điều quan trọng nhất.

### 6.2. JavaScript bổ sung hành vi, không tạo form từ đầu

Đặt đoạn script sau khi các phần tử HTML đã tồn tại, hoặc đưa script vào tệp được nạp với `defer`:

```javascript
const matKhau = document.getElementById("pw-toggle-demo");
const nutHien = document.getElementById("pw-toggle-button");

if (matKhau && nutHien) {
  nutHien.hidden = false;

  nutHien.addEventListener("click", () => {
    const dangHien = matKhau.type === "text";

    matKhau.type = dangHien ? "password" : "text";
    nutHien.textContent = dangHien
      ? "Hiện mật khẩu"
      : "Ẩn mật khẩu";
  });
}
```

Cơ chế:

1. Khi script chạy thành công, nút được hiển thị.
2. Nhấn nút lần đầu, trường đổi từ `password` sang `text`, và tên nút đổi thành “Ẩn mật khẩu”.
3. Nhấn lần nữa, trường trở lại `password`, tên nút trở lại “Hiện mật khẩu”.
4. Dữ liệu trong ô vẫn là **cùng giá trị mật khẩu**; mã chỉ thay cách hiển thị.
5. Nút là phần tử `<button>` thực, nên có chức năng bàn phím sẵn có. Người dùng có thể nhấn Tab tới nút và kích hoạt bằng Enter/Space theo cách trình duyệt hỗ trợ.

Ví dụ dùng **nhãn nút thay đổi theo hành động** nên không cần đồng thời thêm `aria-pressed`. Nếu chọn mô hình toggle button với nhãn cố định (ví dụ “Hiển thị mật khẩu”), có thể dùng `aria-pressed="false/true"` nhưng phải cập nhật trạng thái nhất quán và thử trên trình đọc màn hình. Đừng sử dụng cả nhãn thay đổi lẫn trạng thái pressed mâu thuẫn khiến người dùng không biết nút sẽ làm gì.

### 6.3. Những điều cần kiểm tra với nút hiện/ẩn

- Khi đang ở chế độ hiện, **văn bản mật khẩu là rõ trên màn hình**, không còn tác dụng che khỏi người quan sát.
- Không đưa mật khẩu vào `title`, `aria-label`, `data-*`, thuộc tính HTML động khác, log hoặc bất kỳ thông điệp trạng thái nào.
- Không tự chuyển sang hiển thị khi focus vào trường, mất focus hoặc khi xảy ra lỗi xác thực.
- Khi chuyển đổi `type`, một số môi trường có thể ảnh hưởng vị trí con trỏ, trình quản lý mật khẩu hoặc cách đọc của công nghệ hỗ trợ; kiểm tra trên thiết bị mục tiêu.
- Nếu JavaScript lỗi, trường password và nút submit phải **vẫn dùng được**.
- Nếu giao diện cung cấp thêm thông báo trạng thái, bảo đảm nó không đọc mật khẩu và không phát thông báo thừa cho trình đọc màn hình.

Đừng coi nút hiện/ẩn là công cụ bảo mật bổ sung; đây là **công cụ hỗ trợ kiểm tra đầu vào**.

## 7. Kiểm tra ràng buộc: trình duyệt hỗ trợ, máy chủ quyết định

HTML có một số cơ chế kiểm tra dữ liệu cơ bản:

```html
<label for="pw-rules">Mật khẩu mới</label>
<p id="pw-rules-help">
  Ví dụ này yêu cầu từ 12 đơn vị ký tự trở lên.
</p>
<input
  id="pw-rules"
  name="new_password"
  type="password"
  autocomplete="new-password"
  minlength="12"
  required
  aria-describedby="pw-rules-help">
```

Khi người dùng nhập không đạt quy tắc, trình duyệt có thể chặn gửi form theo quy trình constraint validation thông thường và đưa ra thông báo lỗi. Tuy nhiên, dữ liệu vẫn có thể tới endpoint qua các phương thức khác, JavaScript tùy biến hoặc ứng dụng khác. **Máy chủ phải kiểm tra lại mọi quy tắc**, không tin rằng client luôn gửi dữ liệu đúng.

### 7.1. minlength, maxlength và chính sách mật khẩu

Không nên đưa ra những giới hạn độ dài tùy tiện khiến người dùng phải rút ngắn mật khẩu hoặc không thể dùng cụm mật khẩu. Khi hệ thống có yêu cầu tối thiểu, thông báo cần rõ và thống nhất giữa client/server.

Ví dụ:

```html
<input
  type="password"
  name="new_password"
  autocomplete="new-password"
  minlength="12"
  required>
```

Đoạn trên **chưa đủ** vì thiếu nhãn; nó chỉ minh họa thuộc tính độ dài. Một ví dụ đầy đủ phải có `<label>`, hướng dẫn và xử lý lỗi như các phần trước.

`maxlength` có thể cần khi hệ thống có giới hạn kỹ thuật chính đáng nhưng **không nên đặt thấp** đến mức chặn những mật khẩu dài hữu ích. Nếu máy chủ áp giới hạn kích thước đầu vào để tránh lạm dụng, hãy công bố rõ và xử lý nhất quán.

### 7.2. Vì sao cần thận trọng với pattern?

`pattern` cho phép kiểm tra một biểu thức chính quy, nhưng mật khẩu mạnh **không nhất thiết** cần có một chữ hoa, một chữ số và một ký tự đặc biệt theo công thức cứng nhắc. Những quy tắc quá hạn chế có thể cản trở mật khẩu dài hoặc do trình quản lý tạo.

Không nên sao chép máy móc mẫu regex từ mạng vào một form bảo mật. Nếu có chính sách cụ thể, cần được giải thích, kiểm tra trên máy chủ và bảo đảm thông báo lỗi rõ ràng. Nhiều hệ thống có thể ưu tiên **độ dài, kiểm tra mật khẩu phổ biến hoặc đã lộ và hạn chế thử đăng nhập** thay vì chỉ dựa trên thành phần ký tự.

### 7.3. Thông báo lỗi phải gắn với trường

Sau khi máy chủ kiểm tra và phát hiện lỗi, trang trả về có thể hiển thị thông báo ngay cạnh trường:

```html
<label for="pw-failed">Mật khẩu mới</label>
<p id="pw-hint">
  Hãy chọn một mật khẩu dài, riêng biệt cho tài khoản này.
</p>
<input
  id="pw-failed"
  name="new_password"
  type="password"
  autocomplete="new-password"
  aria-describedby="pw-hint pw-error"
  aria-invalid="true"
  required>
<p id="pw-error">
  Mật khẩu chưa đáp ứng quy tắc đã công bố. Hãy kiểm tra và nhập lại.
</p>
```

`aria-invalid="true"` phù hợp **khi trường đã được xác định không hợp lệ**, không cần đặt sẵn từ trước khi người dùng có cơ hội nhập. `aria-describedby` liên kết hướng dẫn và thông báo lỗi với trường; không nên xóa nhãn.

Đừng phản hồi lỗi bằng cách chèn chính mật khẩu vừa nhập vào HTML hoặc URL. Nếu biểu mẫu bị gửi lỗi, cần cân nhắc cách để người dùng nhập lại an toàn mà không làm lộ giá trị qua log hoặc trang được cache.

## 8. Mật khẩu phải được xử lý an toàn ở phía máy chủ

Bài này nói về điều khiển HTML, nhưng hiểu rõ **ranh giới trách nhiệm** giúp tránh kết luận sai về việc che ký tự.

Các bước quan trọng khi xây dựng hệ thống đăng nhập thật:

1. **HTTPS:** bảo vệ kết nối giữa trình duyệt và máy chủ; triển khai chuyển hướng và cấu hình TLS phù hợp.
2. **POST cho biểu mẫu:** không đặt mật khẩu vào query string của URL.
3. **Xác thực ở máy chủ:** kiểm tra danh tính, chính sách nhập và quyền truy cập, không dựa hoàn toàn vào `required`/`minlength` ở client.
4. **Lưu mật khẩu bằng hàm băm chuyên dùng cho mật khẩu:** dùng cơ chế hiện đại có chi phí tính toán và salt riêng, ví dụ Argon2id hoặc giải pháp phù hợp được triển khai đúng như scrypt/bcrypt. Không lưu mật khẩu văn bản thuần và không dùng hàm băm nhanh đơn giản như SHA-256 một lần để thay thế cơ chế băm mật khẩu.
5. **Bảo vệ khỏi thử đoán:** áp dụng các biện pháp chống lạm dụng phù hợp như giới hạn tốc độ và kiểm tra hoạt động bất thường; cân nhắc xác thực đa yếu tố khi cần.
6. **Hạn chế lộ dữ liệu:** không ghi mật khẩu vào access log, analytics, công cụ theo dõi lỗi, thông báo gửi email hoặc console. Thiết kế lọc dữ liệu nhạy cảm.
7. **Quản lý phiên:** sau đăng nhập cần bảo vệ session/cookie phù hợp, ví dụ các thuộc tính `Secure`, `HttpOnly`, `SameSite` khi áp dụng; đây không phải chức năng của trường password.
8. **Phản hồi lỗi rõ và an toàn:** hướng dẫn người dùng thử lại hoặc khôi phục tài khoản, tránh vô tình tiết lộ thông tin nhạy cảm về tài khoản.

Dù trường `type="password"` hoạt động hoàn hảo, ứng dụng vẫn **không an toàn** nếu máy chủ lưu mật khẩu dạng rõ hoặc chấp nhận đăng nhập qua kết nối HTTP không được bảo vệ.

### 8.1. Mật khẩu “đã được che” có thể vẫn lộ ở đâu?

| Nơi | Rủi ro nếu thiết kế không đúng |
| --- | --- |
| Màn hình | Nút hiện mật khẩu có thể làm người bên cạnh nhìn thấy. |
| DOM/JavaScript của trang | Script có quyền có thể đọc giá trị khi người dùng nhập. |
| Console và công cụ giám sát | Lập trình viên có thể vô tình log nội dung mật khẩu. |
| URL nếu dùng GET hoặc tự ghép query | Dữ liệu có thể xuất hiện trong lịch sử, log và nơi nhận referrer. |
| Đường truyền HTTP không có TLS | Dữ liệu có thể bị đọc hoặc sửa trên mạng không tin cậy. |
| Máy chủ và cơ sở dữ liệu | Lưu văn bản thuần hoặc log sai có thể làm lộ mật khẩu khi hệ thống gặp sự cố. |
| Thiết bị không an toàn | Mã độc, keylogger hoặc tiện ích nguy hiểm có thể thu thập dữ liệu trước khi gửi. |

Mục tiêu là giảm rủi ro ở **nhiều lớp**, không mong một thuộc tính HTML giải quyết tất cả.

## 9. Khả năng tiếp cận và trải nghiệm nhập mật khẩu

Trường mật khẩu liên quan trực tiếp đến thao tác đăng nhập, nên một lỗi nhỏ có thể khiến người dùng không tiếp cận được tài khoản của họ.

### 9.1. Nhãn và chỉ dẫn rõ ràng

- Luôn có `<label>` hiển thị; không dùng placeholder làm tên duy nhất.
- Nếu cần quy tắc nhập, đặt gần trường và tham chiếu bằng `aria-describedby`.
- Đừng dùng màu đỏ hoặc biểu tượng cảnh báo làm **cách duy nhất** chỉ ra lỗi; có thông báo bằng văn bản.
- Đặt tên trường đúng mục đích: “Mật khẩu hiện tại”, “Mật khẩu mới”, “Nhập lại mật khẩu mới”.
- Nếu có nút hiện/ẩn, đặt nút gần trường, dùng nhãn hành động rõ và không ép người dùng dùng chuột.

### 9.2. Hỗ trợ bàn phím và trình quản lý mật khẩu

Biểu mẫu phải vận hành được bằng Tab, Shift+Tab, Enter và các cơ chế tiêu chuẩn mà trình duyệt hỗ trợ. Nút `<button>` thật được ưu tiên hơn một `<span onclick>` giả nút.

Thứ tự DOM nên là: nhãn/trường nhập → nút hiện/ẩn (nếu có) → nút gửi hoặc điều khiển tiếp theo. Tránh dùng `tabindex` dương để sắp xếp focus vì dễ tạo thứ tự không nhất quán.

Trình quản lý mật khẩu có thể đề xuất mật khẩu, tự điền hoặc lưu thông tin đăng nhập. Hãy thử các trường `autocomplete="username"`, `current-password` và `new-password` trên các trình duyệt mục tiêu. Không gắn giả định rằng **mọi** trình duyệt sẽ tự động điền giống nhau: chính sách, người dùng và trình quản lý mật khẩu quyết định.

### 9.3. Yêu cầu phù hợp với thiết bị cảm ứng

Trên điện thoại, bàn phím ảo có thể che phần biểu mẫu; người dùng dễ gõ nhầm. Nút hiện/ẩn có thể hữu ích nhưng cần kiểm tra nó không chiếm mất không gian của trường, không làm nhầm với nút submit và vẫn có vùng kích hoạt đủ dễ dùng.

Một số thuộc tính như `autocapitalize="off"`, `spellcheck="false"` có thể được cân nhắc tùy môi trường, nhưng trình duyệt thường đã có xử lý riêng cho trường mật khẩu. Không dựa vào chúng để bảo vệ bí mật; chúng chỉ liên quan đến hành vi nhập/gợi ý.

### 9.4. Không yêu cầu người dùng đọc lại mật khẩu để báo lỗi

Khi đăng nhập sai, thông báo nên đưa ra bước tiếp theo rõ ràng mà không làm lộ mật khẩu, ví dụ “Thông tin đăng nhập chưa đúng. Hãy thử lại hoặc sử dụng chức năng khôi phục tài khoản.” Không nhúng giá trị mật khẩu vào thông báo hoặc hướng dẫn người dùng chụp ảnh màn hình hiển thị mật khẩu.

## 10. Trang đăng nhập hoàn chỉnh, không phụ thuộc JavaScript để gửi

Ví dụ dưới đây có **nội dung HTML trước tiên**, sau đó mới thêm JavaScript tùy chọn cho nút hiện/ẩn. Mọi URL trong ví dụ mang tính giả định: khi triển khai, cần có máy chủ HTTPS, endpoint xác thực và trang hỗ trợ thực tế.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Đăng nhập để sử dụng thư viện học HTML.">
  <title>Đăng nhập – Thư viện học HTML</title>
  <style>
    body {
      max-width: 32rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }
    label, input, button {
      display: block;
    }
    input {
      box-sizing: border-box;
      width: 100%;
      padding: 0.6rem;
      margin: 0.25rem 0 0.75rem;
    }
    button {
      padding: 0.6rem 0.9rem;
      margin: 0.5rem 0;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng nhập</h1>
    <p>Sử dụng tài khoản đã đăng ký để tiếp tục học.</p>

    <form action="/dang-nhap" method="post">
      <div>
        <label for="email">Email tài khoản</label>
        <input id="email"
               name="email"
               type="email"
               autocomplete="username"
               required>
      </div>

      <div>
        <label for="password">Mật khẩu</label>
        <input id="password"
               name="password"
               type="password"
               autocomplete="current-password"
               aria-describedby="password-hint"
               required>
        <p id="password-hint">
          Mật khẩu được che khi nhập, nhưng cần
          kết nối HTTPS để bảo vệ khi gửi.
        </p>

        <button type="button"
                id="toggle-password"
                aria-controls="password"
                hidden>
          Hiện mật khẩu
        </button>
      </div>

      <button type="submit">Đăng nhập</button>
    </form>

    <p>
      <a href="/khoi-phuc-tai-khoan">
        Quên mật khẩu? Đến trang khôi phục tài khoản
      </a>
    </p>
  </main>

  <script>
    const pwInput = document.getElementById("password");
    const toggle = document.getElementById("toggle-password");

    if (pwInput && toggle) {
      toggle.hidden = false;

      toggle.addEventListener("click", () => {
        const isVisible = pwInput.type === "text";
        pwInput.type = isVisible ? "password" : "text";
        toggle.textContent = isVisible
          ? "Hiện mật khẩu"
          : "Ẩn mật khẩu";
      });
    }
  </script>
</body>
</html>
```

Lý do ví dụ đáp ứng mục tiêu của bài:

1. **Nội dung có trước script:** form, nhãn, trường và nút submit đều là HTML thật. Nếu script lỗi, người dùng vẫn nhập/gửi được thông tin.
2. **Các trường có tên:** `id` liên kết label, `name` cho dữ liệu form.
3. **Đúng autocomplete:** username/email và current-password được mô tả rõ cho trình quản lý mật khẩu.
4. **Nút hiện/ẩn được ẩn ban đầu:** nếu script không chạy, không có nút vô hiệu xuất hiện.
5. **POST và endpoint rõ:** yêu cầu đăng nhập được gửi theo cơ chế form; **chỉ hoạt động thật** khi `/dang-nhap` xử lý dữ liệu.
6. **Chỉ dẫn về HTTPS:** người dùng được nhắc rằng che ký tự và bảo vệ kết nối là hai vấn đề riêng.
7. **Không dùng thư viện ngoài:** không có script từ bên thứ ba và không cần chờ ảnh/stylesheet ngoài để sử dụng form.
8. **Khả năng phục hồi:** nếu CSS trong `<style>` không áp dụng, biểu mẫu vẫn có các điều khiển và nhãn theo kiểu mặc định.

Trong ứng dụng thật, **không nên coi thông báo “mật khẩu được che” là đủ để bảo đảm an toàn**; phía máy chủ cần HTTPS, xác thực, xử lý phiên, hạn chế lạm dụng và bảo vệ lưu trữ như đã nói. Nếu đăng nhập không thành công, máy chủ cần trả thông báo bằng HTML dễ hiểu và đường khôi phục tài khoản hoạt động.

## 11. Kiểm tra trong trình duyệt và khi mạng lỗi

Đừng chỉ nhìn thấy dấu chấm rồi kết luận trường password đã an toàn. Hãy kiểm tra cả cách nhập, cách gửi, cơ chế tự điền và tình huống lỗi.

### 11.1. Danh sách kiểm tra với Developer Tools

1. **Kiểm tra DOM:** trong Elements, xác minh `type="password"`, `id`/`for`, `name` và `autocomplete` đúng.
2. **Kiểm tra hành vi nhập:** dùng dữ liệu **thử nghiệm không phải mật khẩu thật**, nhập vào trường và quan sát ký tự hiển thị được che.
3. **Kiểm tra nút hiện/ẩn:** dùng Tab tới nút, nhấn Enter/Space, xác minh có thể chuyển qua lại mà không gửi form; tên nút tương ứng trạng thái.
4. **Tắt JavaScript:** tải lại trang và xác nhận form vẫn hiển thị/gửi được, nút hiện/ẩn không xuất hiện nếu script chưa chạy.
5. **Kiểm tra trình quản lý mật khẩu:** quan sát đề xuất tự điền ở form đăng nhập và tạo mật khẩu mới ở form đăng ký. Kết quả có thể khác nhau theo trình duyệt.
6. **Kiểm tra Network với tài khoản giả định:** xác minh request gửi bằng POST tới HTTPS endpoint, không có mật khẩu trong URL hoặc log phát hành. Không chụp, chia sẻ hoặc lưu body chứa mật khẩu thật.
7. **Thử máy chủ trả lỗi:** ví dụ endpoint `/dang-nhap` trả trạng thái lỗi hoặc không kết nối được. Trang trả về cần có thông báo dễ hiểu và hướng xử lý; không in lại mật khẩu.
8. **Thử nhập thiếu/không hợp lệ:** đánh giá thông báo của trình duyệt khi `required` hoặc `minlength` được sử dụng. Sau đó kiểm thử cùng quy tắc phía máy chủ.
9. **Thử màn hình nhỏ và phóng to:** nhãn, trường, nút hiện/ẩn và nút gửi không chồng lấp, thứ tự focus hợp lý.
10. **Thử công nghệ hỗ trợ khi có:** trường được công bố là mật khẩu với tên rõ ràng; chỉ dẫn/lỗi liên kết đúng; nút hiện/ẩn có tên biểu đạt hành động hiện tại.

### 11.2. Khi mạng chậm hoặc máy chủ không khả dụng

| Tình huống | Khả năng của HTML | Điều hệ thống vẫn phải xử lý |
| --- | --- | --- |
| JavaScript tải chậm/lỗi | `<input type="password">`, label và nút submit vẫn hoạt động. | Nếu cần show/hide, chỉ là tính năng bổ sung; không làm gián đoạn form cơ bản. |
| CSS không áp dụng | Nội dung HTML và các điều khiển vẫn có ngữ nghĩa. | Giao diện có thể đơn giản hơn; kiểm tra khả năng đọc và focus. |
| Kết nối chậm khi gửi POST | Trình duyệt vẫn có thể tạo yêu cầu. | Thông báo tiến trình/lỗi phù hợp, tránh khiến người dùng bấm lặp không rõ kết quả. |
| Endpoint đăng nhập không tồn tại | Form vẫn có thể gửi nhưng nhận lỗi. | Máy chủ cần triển khai endpoint và trả phản hồi có ích. |
| Không có HTTPS | Ký tự vẫn được che trên giao diện. | Không xem đây là kết nối an toàn; cấu hình TLS trước khi triển khai. |
| Trình quản lý mật khẩu không hoạt động | Người dùng vẫn có thể nhập bằng bàn phím. | Giữ nhãn rõ và không cấm paste/copy tùy tiện. |
| Xác thực bị từ chối | Người dùng có thể thử lại bằng biểu mẫu. | Trả thông báo an toàn, không công bố mật khẩu hoặc dữ liệu nhạy cảm. |

**Không tự động thông báo “Đăng nhập thành công” sau khi người dùng bấm nút submit.** Một lần nhấn chỉ bắt đầu quá trình gửi; máy chủ còn phải xác minh danh tính và tạo phiên hợp lệ.

## 12. Lỗi thường gặp

| Cách làm chưa phù hợp | Vấn đề | Cách sửa |
| --- | --- | --- |
| Nghĩ `type="password"` đã mã hóa mật khẩu | Nhầm che ký tự với bảo vệ đường truyền/dữ liệu | Dùng HTTPS và bảo vệ máy chủ. |
| Gửi form đăng nhập bằng `method="get"` | Giá trị có thể nằm trong URL và log | Dùng POST tới HTTPS endpoint. |
| Chỉ dùng `placeholder="Mật khẩu"` | Thiếu nhãn bền vững, khó tiếp cận | Dùng `<label for>` liên kết với `id`. |
| Dùng `autocomplete="off"` trên mọi form | Có thể làm khó trình quản lý mật khẩu và bị browser bỏ qua | Dùng `current-password`/`new-password` phù hợp. |
| Nhầm `new-password` cho đăng nhập | Trình quản lý có thể hiểu sai mục đích trường | Đăng nhập dùng `current-password`. |
| Quên `name` | Giá trị có thể không được gửi cùng dữ liệu form | Khai báo tên trường rõ ràng. |
| Đặt nút hiện/ẩn là `type="submit"` | Nhấn để xem lại mật khẩu lại gửi form | Dùng `type="button"`. |
| Có nút hiện/ẩn hiển thị nhưng thiếu JavaScript | Nút không có tác dụng | Ẩn nút ban đầu, chỉ bật khi script đã gắn xử lý. |
| Tự hiện mật khẩu khi người dùng focus | Rủi ro người đứng gần nhìn thấy | Chỉ hiển thị khi người dùng chủ động chọn. |
| Ghi mật khẩu vào console/analytics | Lộ dữ liệu bí mật | Loại bỏ log, lọc dữ liệu nhạy cảm trong mọi lớp. |
| Dùng `minlength` rồi bỏ kiểm tra máy chủ | Client có thể bị vượt qua, chính sách không nhất quán | Kiểm tra lại ở server. |
| Cấm dán mật khẩu | Cản trở trình quản lý mật khẩu và thao tác hỗ trợ | Cho phép dán, chú trọng kiểm soát phía máy chủ. |
| Giới hạn `maxlength` quá ngắn | Chặn mật khẩu dài/cụm mật khẩu | Chọn giới hạn hợp lý, công bố rõ và nhất quán. |
| Ghi lỗi “Mật khẩu abc123 không đúng” | Trả lại bí mật vào UI/log | Thông báo lỗi không chứa giá trị mật khẩu. |
| Dùng JS tạo toàn bộ form và không có HTML dự phòng | Khi script lỗi, người dùng không thể đăng nhập | Đặt form cốt lõi trong HTML, bổ sung JS theo nhu cầu. |

## 13. Bài thực hành: form đăng nhập và tạo mật khẩu mới

**Bối cảnh:** Bạn đang xây dựng website học HTML có hai luồng: **Đăng nhập** cho người dùng đã có tài khoản và **Tạo tài khoản** cho người mới. Website chỉ dùng một endpoint giả định `POST /dang-nhap` và một endpoint giả định `POST /tao-tai-khoan`. Trang được triển khai qua HTTPS. Trong bài thực hành, **chỉ dùng thông tin tài khoản giả và mật khẩu thử nghiệm**, không dùng tài khoản thật.

### Phần A — Form đăng nhập

1. Viết HTML đầy đủ với `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>` và `<h1>`.
2. Tạo form `action="/dang-nhap" method="post"`.
3. Tạo trường email có `<label>`, `type="email"`, `name="email"`, `autocomplete="username"`, `required`.
4. Tạo trường mật khẩu có `<label>`, `type="password"`, `name="password"`, `autocomplete="current-password"`, `required`.
5. Thêm nút `<button type="submit">Đăng nhập</button>` và liên kết đến trang khôi phục tài khoản.
6. Đảm bảo form cơ bản không cần JavaScript để xuất hiện hoặc gửi yêu cầu.

### Phần B — Form tạo tài khoản

1. Tạo trường mật khẩu mới bằng `autocomplete="new-password"`, có label và đoạn gợi ý độ dài/chính sách rõ ràng.
2. Dùng `aria-describedby` để nối trường với đoạn gợi ý.
3. Thêm `minlength="12"` như **quy tắc giả định của bài tập**, và giải thích vì sao máy chủ vẫn phải tự kiểm tra.
4. Nếu có trường xác nhận, đặt label riêng và kiểm tra hai trường khớp ở máy chủ.
5. Không chặn dán, không tự đặt `autocomplete="off"` để cản trình quản lý mật khẩu.

### Phần C — Hiện/Ẩn và khả năng chịu lỗi

1. Thêm nút `type="button"` cho phép hiện/ẩn mật khẩu của form đăng nhập.
2. Nút bắt đầu có `hidden` và chỉ hiện sau khi JavaScript gắn sự kiện thành công.
3. Tên nút đổi qua lại giữa “Hiện mật khẩu” và “Ẩn mật khẩu” theo hành động.
4. Tắt JavaScript và xác minh ô mật khẩu vẫn được che, form vẫn có thể nhập/gửi.
5. Kiểm tra bằng bàn phím: Tab tới ô, Tab tới nút và dùng Enter/Space để chuyển chế độ.
6. Ghi lại sự khác biệt giữa **che ký tự**, **dữ liệu form**, **HTTPS** và **bảo vệ mật khẩu phía máy chủ**.
7. Thử trong Network với thông tin giả, xác minh POST không đưa mật khẩu vào URL. Không xuất/lưu ảnh chụp hoặc log chứa mật khẩu thật.

### Tự đối chiếu cấu trúc

Mẫu trường đăng nhập:

```html
<label for="login-pw">Mật khẩu</label>
<input
  id="login-pw"
  name="password"
  type="password"
  autocomplete="current-password"
  required>
```

Mẫu trường mật khẩu mới:

```html
<label for="new-pw">Mật khẩu mới</label>
<p id="new-pw-hint">Dùng mật khẩu dài, riêng biệt.</p>
<input
  id="new-pw"
  name="new_password"
  type="password"
  autocomplete="new-password"
  aria-describedby="new-pw-hint"
  minlength="12"
  required>
```

Mỗi trường phải nằm trong form thích hợp với `method="post"` và endpoint do máy chủ xử lý. Những ví dụ rút gọn chỉ minh họa điều khiển, **không phải một trang đăng nhập đã an toàn khi triển khai**.

### Câu hỏi kiểm tra hiểu biết

1. Vì sao `type="password"` không phải cơ chế mã hóa?
2. Người có quyền chạy JavaScript trong cùng trang có thể đọc giá trị đang nhập không?
3. `method="post"` có tự thay thế HTTPS không?
4. Vì sao trường mật khẩu nên có cả `id` và `name`?
5. `autocomplete="current-password"` khác `new-password` ở đâu?
6. Có nên cấm dán mật khẩu hoặc tắt autocomplete mặc định không? Vì sao?
7. Nút hiện/ẩn cần `type="button"` thay vì `type="submit"` vì sao?
8. Điều gì xảy ra với nút hiện/ẩn và khả năng gửi form khi JavaScript không tải trong ví dụ đã làm?
9. `required` và `minlength` có thay được bước kiểm tra phía máy chủ không?
10. Vì sao không nên lưu mật khẩu văn bản thuần trong cơ sở dữ liệu hoặc đưa giá trị vào log?
11. Nếu người dùng nhấn “Hiện mật khẩu”, điều gì thay đổi về tính riêng tư trên màn hình?
12. Khi máy chủ trả lỗi đăng nhập, giao diện nên hiển thị nội dung gì và tránh hiển thị nội dung gì?

**Đối chiếu nhanh:** (1) Nó chỉ thay cách hiển thị, không chuyển giá trị thành dữ liệu mã hóa. (2) Có, nếu script có quyền truy cập. (3) Không, POST và TLS giải quyết hai vấn đề khác nhau. (4) `id` nối nhãn; `name` là khóa dữ liệu gửi form. (5) Một bên cho mật khẩu hiện tại, bên kia cho mật khẩu đang tạo/đổi. (6) Thường không, vì cản trình quản lý mật khẩu và khả năng nhập. (7) Để không vô tình gửi form. (8) Nút bị ẩn, form HTML vẫn dùng được. (9) Không. (10) Chúng làm tăng rủi ro lộ bí mật. (11) Ký tự hiện rõ, người đứng gần có thể nhìn thấy. (12) Thông báo lỗi và đường thử lại/khôi phục rõ ràng, không đưa mật khẩu vừa nhập ra ngoài.

## 14. Ghi nhớ

- `<input type="password">` **che ký tự hiển thị**, không tự mã hóa, không ngăn JavaScript có quyền đọc giá trị và không bảo đảm máy chủ xử lý an toàn.
- Một trường mật khẩu tốt vẫn cần `<label>`, `id`, `name`, hướng dẫn rõ ràng và `autocomplete` đúng mục đích.
- Đăng nhập thường dùng `current-password`; tạo hoặc đổi mật khẩu dùng `new-password`. Không mặc định chặn dán hoặc vô hiệu hóa trình quản lý mật khẩu.
- **POST không thay HTTPS**; kiểm tra client không thay xác thực máy chủ. Cần kết nối TLS, chính sách xác thực, băm mật khẩu phù hợp, quản lý phiên và hạn chế ghi log dữ liệu bí mật.
- Nút **Hiện/Ẩn mật khẩu** là cải thiện trải nghiệm, không phải lớp bảo mật. Chỉ hiện giá trị khi người dùng chủ động chọn; giữ form cốt lõi hoạt động ngay cả khi JavaScript lỗi.
- Kiểm tra trên **trình duyệt, mạng và thiết bị thực tế**, với dữ liệu giả: nhập bằng bàn phím, quản lý mật khẩu, phản hồi lỗi và đường gửi POST. Mục tiêu là cả **dễ sử dụng** lẫn **không hiểu sai giới hạn bảo mật của HTML**.

