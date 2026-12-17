# Hỗ trợ dán và trình quản lý mật khẩu bằng điều khiển HTML cùng autocomplete phù hợp

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **cho phép dán** và sử dụng **trình quản lý mật khẩu** là một phần quan trọng của biểu mẫu đăng nhập, đăng ký và xác minh tài khoản.
- Dùng đúng `input type`, `name`, `id`, `label`, `autocomplete` và `form` để trình duyệt nhận diện mục đích các trường.
- Phân biệt các giá trị `autocomplete="username"`, `autocomplete="current-password"`, `autocomplete="new-password"`, `autocomplete="email"` và `autocomplete="one-time-code"` theo **ngữ nghĩa của thông tin**.
- Giữ việc dán, điền tự động, nhập bằng bàn phím, công nghệ hỗ trợ và gửi form HTML **không phụ thuộc JavaScript**.
- Nhận biết những mã dễ gây hại như `onpaste="return false"`, chỉ xử lý `keyup`, vô hiệu hóa điền tự động hoặc dựng lại trường mật khẩu làm mất giá trị đã nhập.
- Thêm điều khiển hiện/ẩn mật khẩu theo hướng tăng cường, không làm mất nhãn, focus hoặc giá trị do trình quản lý mật khẩu điền.
- Trình bày lỗi kiểm tra dễ hiểu và bảo đảm **máy chủ** mới là nơi xác minh mật khẩu, mã một lần, giới hạn thử và quyền truy cập.
- Kiểm thử biểu mẫu với thao tác dán, trình quản lý mật khẩu, bàn phím, thiết bị di động, mạng chậm và khi JavaScript bị tắt.

## 1. Vì sao không nên bắt người dùng tự gõ mọi ký tự?

Một người thuê phòng có thể cần đăng nhập để lưu tin yêu thích, đăng ký xem phòng hoặc kiểm tra yêu cầu đã gửi. Họ có thể sử dụng mật khẩu **dài và duy nhất**, được sinh bởi trình quản lý mật khẩu thay vì nhớ và gõ thủ công.

Nếu website chặn dán mật khẩu hoặc không cho công cụ điền tự động hoạt động, người dùng có thể phải:

1. Đọc một chuỗi dài trong ứng dụng khác.
2. Chuyển qua lại giữa hai màn hình để gõ từng ký tự.
3. Tăng nguy cơ nhập sai hoặc chọn mật khẩu đơn giản hơn cho dễ nhớ.
4. Gặp khó khăn nếu có hạn chế vận động, thị lực hoặc dùng công nghệ hỗ trợ.

**Không chặn dán không phải là bỏ qua bảo mật.** Dán chỉ là một phương thức nhập; bảo mật thực sự cần HTTPS, cơ chế xác thực phía máy chủ, giới hạn thử và quản lý phiên phù hợp.

Ba cách đưa dữ liệu vào trường nhập cần được tôn trọng:

| Cách nhập | Tình huống thường gặp | Điều biểu mẫu cần bảo đảm |
| --- | --- | --- |
| Gõ trực tiếp | Người dùng nhập tên, email hoặc mật khẩu | Có nhãn, focus và thông báo lỗi rõ. |
| Dán từ clipboard | Dán mật khẩu dài, mã xác minh hoặc mã đặt lịch | Không chặn dán; giá trị vẫn được kiểm tra khi gửi. |
| Điền tự động / trình quản lý mật khẩu | Điền tên đăng nhập và mật khẩu đã lưu, gợi ý mật khẩu mạnh | Trường có ngữ nghĩa/`autocomplete` phù hợp, không bị xóa sau khi điền. |

**Trình duyệt và công cụ quản lý mật khẩu không có một thuật toán nhận diện thống nhất.** `autocomplete` là thông tin hữu ích để chúng nhận biết trường, nhưng không bảo đảm công cụ nào cũng điền cùng một cách. Vì vậy, hãy thiết kế HTML rõ ràng và **kiểm tra thực tế** thay vì dựa vào một mẹo làm việc trên một trình duyệt duy nhất.

## 2. HTML có ngữ nghĩa giúp trình duyệt nhận biết trường

Ví dụ đơn giản nhất của biểu mẫu đăng nhập:

```html
<form action="/dang-nhap" method="post">
  <label for="ten-dang-nhap">Email hoặc tên đăng nhập</label>
  <input
    id="ten-dang-nhap"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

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

Các thành phần đều có nhiệm vụ:

| Thành phần | Công dụng |
| --- | --- |
| `form action="/dang-nhap"` | Xác định endpoint nhận dữ liệu. Máy chủ phải thực sự triển khai endpoint này. |
| `method="post"` | Gửi yêu cầu đăng nhập bằng POST, không đặt mật khẩu trong query của URL. |
| `label for` + `id` | Đặt tên điều khiển để người dùng và công nghệ hỗ trợ hiểu. |
| `name="username"` / `name="password"` | Tên trường trong dữ liệu gửi. |
| `type="password"` | Hiển thị nội dung ở trạng thái che ký tự theo hành vi điều khiển mật khẩu. |
| `autocomplete="username"` | Cho biết đây là định danh dùng để đăng nhập. |
| `autocomplete="current-password"` | Cho biết đây là **mật khẩu hiện có** của tài khoản. |
| `required` | Hỗ trợ kiểm tra đầu vào trước khi gửi bằng trình duyệt. |
| `button type="submit"` | Gửi form theo cơ chế HTML thông thường, kể cả khi JavaScript không chạy. |

**`type="password"` không mã hóa giá trị trong request.** Nó chủ yếu che cách trình bày trên màn hình. Dùng HTTPS và xử lý mật khẩu an toàn ở phía máy chủ mới bảo vệ đường truyền và trạng thái tài khoản.

### `id` và `name` không thay thế nhau

`label for="mat-khau"` tham chiếu tới `id="mat-khau"`; trình duyệt xây dựng dữ liệu gửi dựa trên `name="password"`. Nếu quên `name`, trường có thể không xuất hiện trong form data như máy chủ mong đợi.

```html
<!-- Có nhãn và id nhưng thiếu name: không gửi giá trị dưới tên password -->
<label for="mk-thieu-name">Mật khẩu</label>
<input id="mk-thieu-name" type="password" autocomplete="current-password">
```

Hãy đặt `id` duy nhất trong tài liệu, `name` ổn định và đúng với hợp đồng endpoint. Không cần đổi `name` ngẫu nhiên sau mỗi lần tải trang để “ngăn autofill”; điều đó dễ làm hỏng cả chức năng gửi form lẫn nhận diện của trình quản lý mật khẩu.

## 3. Chọn `autocomplete` theo mục đích thật của trường

`autocomplete` là một thuộc tính HTML giúp mô tả **loại thông tin** người dùng cần cung cấp. Nó không đơn giản là công tắc bật/tắt gợi ý.

Những giá trị quan trọng cho biểu mẫu xác thực:

| Trường trong nghiệp vụ | `type` phù hợp | `autocomplete` thường phù hợp |
| --- | --- | --- |
| Tên đăng nhập của tài khoản hiện có | `text` hoặc `email` tùy chính sách tài khoản | `username` |
| Mật khẩu khi đăng nhập | `password` | `current-password` |
| Mật khẩu hiện tại khi đổi mật khẩu | `password` | `current-password` |
| Mật khẩu mới khi tạo tài khoản | `password` | `new-password` |
| Mật khẩu mới khi đổi mật khẩu | `password` | `new-password` |
| Nhập lại mật khẩu mới để đối chiếu | `password` | `new-password` |
| Mã xác minh chỉ dùng một lần | `text`, có thể với `inputmode="numeric"` | `one-time-code` |
| Email liên hệ không dùng làm tên đăng nhập | `email` | `email` |
| Số điện thoại liên hệ | `tel` | `tel` |
| Họ và tên | `text` | `name` |

Điểm dễ nhầm: **nếu người dùng dùng email làm định danh đăng nhập**, trường `input type="email"` vẫn có thể cần `autocomplete="username"`, vì trong **ngữ cảnh đăng nhập** email đó giữ vai trò username.

```html
<label for="email-dang-nhap">Email đăng nhập</label>
<input
  id="email-dang-nhap"
  name="username"
  type="email"
  autocomplete="username"
  required
>
```

Trái lại, trên biểu mẫu chỉ xin email để liên hệ, `autocomplete="email"` thường đúng hơn:

```html
<label for="email-lien-he">Email liên hệ</label>
<input
  id="email-lien-he"
  name="email"
  type="email"
  autocomplete="email"
>
```

Hai trường cùng có định dạng email nhưng **vai trò đối với tài khoản khác nhau**. Hãy chọn token theo ý nghĩa dữ liệu, không chỉ theo việc muốn hiện bàn phím có dấu `@`.

### Ngữ nghĩa của `current-password` và `new-password`

- `current-password`: dùng khi cần xác nhận **mật khẩu đang có** của tài khoản, ví dụ đăng nhập hoặc nhập mật khẩu cũ để đổi.
- `new-password`: dùng khi người dùng **tạo hoặc đặt lại mật khẩu mới**. Nó giúp trình duyệt/trình quản lý mật khẩu nhận biết nhu cầu đề xuất một mật khẩu mới và có thể lưu sau khi quy trình hoàn tất.
- `one-time-code`: dùng cho mã xác minh ngắn hạn, **không phải mật khẩu lâu dài**.

Đừng khai báo `current-password` trên ô “Mật khẩu mới” chỉ vì cùng là `type="password"`. Một công cụ có thể điền nhầm mật khẩu cũ vào nơi người dùng phải tạo mật khẩu mới.

## 4. Đăng ký tài khoản và đổi mật khẩu

### Đăng ký: cho phép tạo mật khẩu mạnh

```html
<form action="/dang-ky" method="post">
  <label for="email-tao-tk">Email dùng để đăng nhập</label>
  <input
    id="email-tao-tk"
    name="username"
    type="email"
    autocomplete="username"
    required
  >

  <label for="mat-khau-moi">Tạo mật khẩu</label>
  <p id="goi-y-mat-khau">
    Chọn mật khẩu dài, duy nhất. Bạn có thể dán hoặc dùng
    trình quản lý mật khẩu để tạo và điền giá trị.
  </p>
  <input
    id="mat-khau-moi"
    name="new_password"
    type="password"
    autocomplete="new-password"
    aria-describedby="goi-y-mat-khau"
    required
  >

  <button type="submit">Tạo tài khoản</button>
</form>
```

Không đặt `pattern` tùy tiện yêu cầu phải có một chữ hoa, một chữ thường, một số và một ký tự đặc biệt nếu sản phẩm chưa có lý do chính đáng. Những giới hạn ký tự không cần thiết có thể loại bỏ mật khẩu mạnh do công cụ sinh ra và khiến người dùng chọn mẫu dễ đoán.

Quy tắc độ dài, ký tự được hỗ trợ, xác thực và chống lạm dụng phải thống nhất với chính sách thật của dịch vụ. Máy chủ kiểm tra lại, còn HTML cung cấp hướng dẫn dễ hiểu. Không cắt mật khẩu người dùng bằng JavaScript hoặc âm thầm biến đổi chữ hoa/thường: **mật khẩu phải được xác minh theo đúng giá trị và quy tắc của hệ thống**.

### Nhập lại mật khẩu mới: cùng ngữ nghĩa `new-password`

Một số quy trình yêu cầu nhập lại mật khẩu để phát hiện sai sót. Nếu sản phẩm có trường này, dùng `autocomplete="new-password"` cho **cả hai ô**, không đánh dấu ô thứ hai là mật khẩu hiện tại.

```html
<label for="moi">Mật khẩu mới</label>
<input id="moi" name="new_password" type="password"
       autocomplete="new-password" required>

<label for="nhap-lai">Nhập lại mật khẩu mới</label>
<input id="nhap-lai" name="confirm_password" type="password"
       autocomplete="new-password" required>
```

Việc so sánh hai ô có thể được hỗ trợ bằng JavaScript để báo lỗi sớm, nhưng **máy chủ vẫn phải kiểm tra hai giá trị trùng nhau**. Tùy mục tiêu, cũng có thể chọn chỉ một ô mật khẩu mới kèm điều khiển hiện/ẩn để giảm số lần nhập; không có một mẫu bắt buộc cho mọi sản phẩm.

### Đổi mật khẩu: phân biệt mật khẩu hiện tại và mật khẩu mới

```html
<form action="/tai-khoan/doi-mat-khau" method="post">
  <label for="mat-khau-hien-tai">Mật khẩu hiện tại</label>
  <input
    id="mat-khau-hien-tai"
    name="current_password"
    type="password"
    autocomplete="current-password"
    required
  >

  <label for="mat-khau-thay-the">Mật khẩu mới</label>
  <input
    id="mat-khau-thay-the"
    name="new_password"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Đổi mật khẩu</button>
</form>
```

Trình quản lý mật khẩu có thể dùng token để nhận biết **một giá trị cũ cần xác minh** và **một giá trị mới cần tạo/lưu**. Đừng giả định mọi công cụ đều tự cập nhật thông tin đăng nhập sau một request; cần thử nghiệm trải nghiệm lưu và cập nhật trên trình duyệt mục tiêu.

Nếu quy trình cho phép đặt lại mật khẩu qua liên kết khôi phục mà **không yêu cầu mật khẩu cũ**, trường tạo mật khẩu vẫn dùng `new-password`. Token khôi phục phải do máy chủ kiểm tra về tính hợp lệ, thời hạn và ngữ cảnh; không đặt thông tin bí mật vào ví dụ rồi xem đó là cơ chế xác thực hoàn chỉnh.

## 5. Cho phép dán: đừng chặn một phương thức nhập hợp lệ

### Mẫu mã nên tránh

```html
<!-- Không nên: người dùng không thể dán mật khẩu bình thường -->
<input
  type="password"
  name="password"
  onpaste="return false"
  autocomplete="off"
>
```

Một số mã khác cũng cản trở:

```js
// Không nên gắn các xử lý này vào trường mật khẩu.
matKhau.addEventListener('paste', (event) => {
  event.preventDefault();
});

// Cũng không nên ngăn thao tác bàn phím dùng để dán.
matKhau.addEventListener('keydown', (event) => {
  if (event.ctrlKey && event.key.toLowerCase() === 'v') {
    event.preventDefault();
  }
});
```

Vấn đề không chỉ là phím Ctrl+V: người dùng có thể dán từ menu ngữ cảnh, Shift+Insert, thiết bị cảm ứng, menu công nghệ hỗ trợ hoặc trình quản lý mật khẩu. Chặn một đường rồi cố chặn hết những đường còn lại vừa làm giảm khả năng sử dụng vừa không bảo đảm bảo mật.

**Khuyến nghị:** để các thao tác dán mặc định của trình duyệt hoạt động và xác thực giá trị sau khi nhập hoặc khi gửi form.

### Không kiểm tra chỉ dựa vào phím được nhấn

Đoạn mã sau dễ bỏ sót thao tác dán và autofill:

```js
// Không nên coi keyup là nguồn duy nhất biết dữ liệu đã thay đổi.
input.addEventListener('keyup', () => {
  capNhatTrangThai();
});
```

`keyup` phản ánh hoạt động của bàn phím, không phải mọi cách thay đổi giá trị. Người dùng có thể dán, kéo thả, tự động điền, sử dụng phương pháp nhập (IME) hoặc trợ năng.

Khi cần cập nhật gợi ý trực tiếp từ tương tác người dùng, sự kiện `input` thường phù hợp hơn:

```js
const email = document.getElementById('email-dang-nhap');

if (email) {
  email.addEventListener('input', () => {
    // Chỉ cập nhật thông tin hướng dẫn trong giao diện.
    // Không gửi hoặc ghi log nội dung mật khẩu ở đây.
  });
}
```

Tuy nhiên, **không được mặc định rằng mọi trình quản lý mật khẩu đều kích hoạt cùng một chuỗi `input`/`change`**. Một số công cụ điền dữ liệu theo cơ chế riêng. Vì vậy, khi người dùng nhấn Gửi, hãy đọc **giá trị thực hiện tại của form** và để máy chủ kiểm tra, thay vì chỉ tin một biến “đã gõ đủ” được cập nhật bằng sự kiện bàn phím.

### Đừng tự động sửa mật khẩu khi dán

Với họ tên, ứng dụng đôi khi cắt khoảng trắng ở hai đầu theo chính sách. **Mật khẩu không phải loại dữ liệu được tùy tiện chuẩn hóa theo cách đó**.

```js
// Không nên âm thầm sửa giá trị người dùng nhập.
password.value = password.value.trim();
password.value = password.value.toLowerCase();
```

Những thao tác này có thể làm thay đổi mật khẩu thật, gây lỗi đăng nhập và cản trở trình quản lý mật khẩu. Nếu hệ thống có quy tắc xác thực mật khẩu chuyên biệt, cần áp dụng nhất quán tại nơi tạo và kiểm tra tài khoản, thông báo rõ cho người dùng; không bí mật chỉnh chuỗi mỗi lần dán.

## 6. `autocomplete="off"` có thực sự tắt được trình quản lý mật khẩu?

Không nên hiểu `autocomplete="off"` là lệnh bảo mật chắc chắn để cấm trình duyệt hoặc công cụ quản lý mật khẩu điền dữ liệu.

- Nó có thể ảnh hưởng đến một số hành vi tự điền của trình duyệt.
- Trên nhiều trình duyệt, các trường đăng nhập và mật khẩu có thể vẫn được trình quản lý mật khẩu nhận biết hoặc đề xuất điền.
- Nó không ngăn người dùng dán hay dùng phần mềm bên ngoài để nhập.
- Dùng `off` đại trà trên form xác thực có thể làm việc sử dụng mật khẩu duy nhất, mạnh trở nên khó hơn.

Một mẫu dễ gây hại:

```html
<!-- Không nên đặt off cho cả form chỉ để ngăn lưu mật khẩu -->
<form action="/dang-nhap" method="post" autocomplete="off">
  <input name="username" type="text" autocomplete="off">
  <input name="password" type="password" autocomplete="off">
</form>
```

Thay vì cố chống lại công cụ điền mật khẩu, hãy đặt token **đúng mục đích** trên từng trường:

```html
<form action="/dang-nhap" method="post">
  <label for="ten-tai-khoan">Tên tài khoản</label>
  <input id="ten-tai-khoan" name="username" type="text"
         autocomplete="username" required>

  <label for="mat-khau-tai-khoan">Mật khẩu</label>
  <input id="mat-khau-tai-khoan" name="password"
         type="password" autocomplete="current-password" required>

  <button type="submit">Đăng nhập</button>
</form>
```

Nếu có yêu cầu bảo mật đặc biệt đối với dữ liệu nhạy cảm trên thiết bị dùng chung, cần xử lý bằng chính sách phiên, đăng xuất, xác thực lại và thiết kế sản phẩm phù hợp. **Không dùng `autocomplete="off"` như một lời bảo đảm rằng bí mật sẽ không được thiết bị lưu.**

## 7. Mã xác minh một lần (OTP): giữ chuỗi và cho phép dán cả mã

Mã xác minh có thể được gửi qua email, SMS hoặc một phương thức khác. Trong trường hợp mã gồm **đúng sáu chữ số**, nên dùng một trường văn bản duy nhất:

```html
<form action="/xac-minh" method="post">
  <label for="ma-xac-minh">Mã xác minh 6 chữ số</label>
  <p id="huong-dan-ma">
    Bạn có thể nhập hoặc dán toàn bộ mã. Mã có thời hạn sử dụng.
  </p>
  <input
    id="ma-xac-minh"
    name="code"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    maxlength="6"
    aria-describedby="huong-dan-ma"
    required
  >
  <button type="submit">Xác minh mã</button>
</form>
```

Vì sao **`type="text"`**?

- Mã `004251` là một chuỗi **sáu ký tự**, không phải số dùng để tính toán; việc ép sang số có thể làm mất số `0` đầu.
- `inputmode="numeric"` chỉ gợi ý bàn phím có chữ số; không phải ràng buộc bảo mật.
- `autocomplete="one-time-code"` giúp một số trình duyệt/hệ điều hành đề xuất mã nhận được trong ngữ cảnh hỗ trợ.
- `pattern="[0-9]{6}"` chỉ phù hợp với **chính sách minh họa mã ASCII gồm sáu chữ số**; nếu mã thực có chữ hoặc độ dài khác, phải thay đổi.
- Một ô duy nhất giúp dán cả mã và dùng công nghệ hỗ trợ đơn giản hơn so với sáu ô độc lập.

Máy chủ phải kiểm tra **mã có khớp, còn hạn, chưa dùng, thuộc đúng tài khoản/yêu cầu, và số lần thử**. `maxlength`, `pattern` và `autocomplete` không thể thay thế những kiểm tra đó.

### Vì sao sáu ô riêng dễ gây khó?

```html
<!-- Mẫu cần cân nhắc kỹ: người dùng có thể khó dán cả mã -->
<input maxlength="1" aria-label="Số thứ nhất">
<input maxlength="1" aria-label="Số thứ hai">
<input maxlength="1" aria-label="Số thứ ba">
<input maxlength="1" aria-label="Số thứ tư">
<input maxlength="1" aria-label="Số thứ năm">
<input maxlength="1" aria-label="Số thứ sáu">
```

Nếu dùng sáu ô tách biệt, tác giả phải xử lý chuyển focus, xóa lùi, dán toàn bộ mã, thứ tự đọc, tên trường và hành vi trình quản lý mã. Một trường văn bản duy nhất thường đơn giản, ít lỗi hơn. Có thể thiết kế kiểu **sáu ô nhìn thấy** bằng CSS xung quanh một điều khiển thực duy nhất khi thật sự cần, nhưng phải kiểm thử khả năng tiếp cận và không tạo nhiều trường gây nhầm lẫn.

### Không tự gửi bí mật chỉ vì vừa điền đủ ký tự

Một số giao diện tự gửi OTP ngay khi đủ sáu ký tự. Điều này có thể gây bất ngờ, nhất là khi công cụ vừa dán hoặc điền tự động giá trị. Nút “Xác minh mã” rõ ràng giúp người dùng kiểm tra và chủ động gửi.

Nếu sản phẩm có lý do để tự gửi, cần cân nhắc thông báo trạng thái, cơ hội sửa sai, giới hạn thử ở backend và tránh gửi trùng; không suy ra rằng người dùng đã đồng ý xác minh chỉ vì một sự kiện `input` vừa xảy ra.

## 8. Hiện/ẩn mật khẩu mà không làm hỏng autofill

Cho người dùng tùy chọn hiện mật khẩu có thể giúp phát hiện lỗi gõ và hỗ trợ các phương thức nhập. Tuy nhiên, chức năng này là **bổ sung**: trường mật khẩu phải vẫn dùng được khi JavaScript không chạy.

Cách thiết kế cơ bản:

1. Giữ `input type="password"` trong HTML ban đầu.
2. Thêm một `button type="button"` có tên rõ, **ẩn mặc định** vì cần script mới hoạt động.
3. Khi JavaScript đã gắn xử lý, hiện nút.
4. Nhấn nút để đổi `type` giữa `password` và `text` **trên chính phần tử đang tồn tại**, không tạo lại input.
5. Cập nhật nhãn nút “Hiện mật khẩu” / “Ẩn mật khẩu” để thể hiện hành động tiếp theo.

```html
<label for="mat-khau-hien">Mật khẩu</label>
<input
  id="mat-khau-hien"
  name="password"
  type="password"
  autocomplete="current-password"
  required
>

<button id="nut-hien-mat-khau" type="button" hidden>
  Hiện mật khẩu
</button>

<script>
  const matKhau = document.getElementById('mat-khau-hien');
  const nutHien = document.getElementById('nut-hien-mat-khau');

  if (matKhau && nutHien) {
    nutHien.addEventListener('click', () => {
      const dangHien = matKhau.type === 'text';
      matKhau.type = dangHien ? 'password' : 'text';
      nutHien.textContent = dangHien
        ? 'Hiện mật khẩu'
        : 'Ẩn mật khẩu';
    });

    // Nút chỉ xuất hiện khi JavaScript thực sự sẵn sàng.
    nutHien.hidden = false;
  }
</script>
```

**Lưu ý thiết kế:**

- Nút là `type="button"` để không vô tình gửi form khi người dùng chỉ muốn xem mật khẩu.
- Không xóa hoặc thay thế `input` trong DOM; điều đó giúp giữ giá trị đã nhập và tránh làm gián đoạn focus không cần thiết.
- Không đặt mặc định trạng thái hiện mật khẩu, đặc biệt ở nơi công cộng hoặc thiết bị dùng chung.
- Nhãn nút được cập nhật theo trạng thái, không dùng một biểu tượng con mắt **không có tên truy cập** làm điều khiển duy nhất.
- Không cần chặn sao chép/dán hoặc biến trường mật khẩu thành `readonly` để quản lý trạng thái hiện/ẩn.
- Một số trình quản lý mật khẩu có thể phản ứng khác nhau khi `type` thay đổi; cần thử nghiệm thực tế, không hứa rằng mọi công cụ đều hoạt động giống nhau.
- Nếu muốn giữ tên nút không đổi, có thể dùng cơ chế trạng thái như `aria-pressed` đúng mẫu toggle button; tránh công bố trạng thái hai lần một cách mâu thuẫn.

## 9. Ví dụ hoàn chỉnh: trang đăng nhập ưu tiên HTML gốc

Trang ví dụ dưới đây cung cấp trường username và mật khẩu có ngữ nghĩa, cho phép dán, dùng trình quản lý mật khẩu, có liên kết khôi phục và tùy chọn hiện mật khẩu. JavaScript chỉ tăng cường một nút; **hành động gửi form vẫn là POST HTML bình thường**.

Các URL là minh họa. Website thật phải có endpoint `/dang-nhap` và `/quen-mat-khau`, bảo vệ kết nối bằng HTTPS và triển khai logic xác thực phía máy chủ.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng nhập tài khoản | Ví dụ</title>
    <style>
      body {
        max-width: 32rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.5 system-ui, sans-serif;
      }

      label {
        display: block;
        margin-block-start: 1rem;
        font-weight: 600;
      }

      input {
        display: block;
        box-sizing: border-box;
        width: 100%;
        padding: 0.65rem;
        font: inherit;
      }

      button {
        padding: 0.6rem 1rem;
        font: inherit;
        margin-block-start: 1rem;
      }

      :focus-visible {
        outline: 3px solid #1b6495;
        outline-offset: 3px;
      }

      .goi-y {
        max-width: 55ch;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đăng nhập</h1>
      <p class="goi-y">
        Bạn có thể dùng trình quản lý mật khẩu hoặc dán
        thông tin đăng nhập. Không cần gõ lại thủ công.
      </p>

      <form action="/dang-nhap" method="post">
        <!-- Máy chủ phải triển khai bảo vệ CSRF phù hợp nếu cần. -->

        <label for="tai-khoan">Email đăng nhập</label>
        <input
          id="tai-khoan"
          name="username"
          type="email"
          autocomplete="username"
          autocapitalize="off"
          spellcheck="false"
          required
        >

        <label for="mat-khau-login">Mật khẩu</label>
        <input
          id="mat-khau-login"
          name="password"
          type="password"
          autocomplete="current-password"
          required
        >

        <button id="nut-doi-kieu" type="button" hidden>
          Hiện mật khẩu
        </button>

        <div>
          <button type="submit">Đăng nhập</button>
        </div>
      </form>

      <p>
        <a href="/quen-mat-khau">
          Quên mật khẩu? Xem cách khôi phục tài khoản
        </a>
      </p>
    </main>

    <script>
      const matKhau = document.getElementById('mat-khau-login');
      const nut = document.getElementById('nut-doi-kieu');

      if (matKhau && nut) {
        nut.addEventListener('click', () => {
          const dangHien = matKhau.type === 'text';
          matKhau.type = dangHien ? 'password' : 'text';
          nut.textContent = dangHien
            ? 'Hiện mật khẩu'
            : 'Ẩn mật khẩu';
        });

        nut.hidden = false;
      }
    </script>
  </body>
</html>
```

### Điều gì khiến ví dụ hỗ trợ dán và trình quản lý mật khẩu?

1. `input` có **`type`, `name`, `id` và `label` phù hợp**; trường đăng nhập dùng `autocomplete="username"`, mật khẩu dùng `current-password`.
2. Không chặn `paste`, không can thiệp clipboard và không yêu cầu người dùng chỉ nhập bằng phím.
3. Không đặt `autocomplete="off"`; trình duyệt và công cụ quản lý mật khẩu có tín hiệu ngữ nghĩa rõ ràng.
4. Không đặt JavaScript tự xóa `value` sau khi trang tải hoặc sau mỗi lần đổi focus.
5. Nút hiện mật khẩu chỉ bổ sung khi script hoạt động; **form gốc không phụ thuộc vào nút**.
6. `button type="submit"` và `method="post"` cho phép gửi khi JavaScript tắt.
7. `label` và dấu focus hỗ trợ bàn phím/công nghệ hỗ trợ; liên kết khôi phục có tên rõ.
8. Mật khẩu không được đưa lên URL query và không bị in ra màn hình hoặc Console.

### Những việc ví dụ chưa thực hiện

HTML không tự xác thực được mật khẩu. Trang này **không** cung cấp sẵn backend, phiên người dùng, chống thử sai nhiều lần, CSRF, xác minh email, lưu tài khoản hay dịch vụ khôi phục. Những việc đó phải được triển khai phía máy chủ. Nếu chỉ mở file HTML tĩnh, bạn có thể kiểm tra cấu trúc và thao tác nhập, **không thể kết luận đăng nhập thực sự hoạt động**.

## 10. Điền tự động trong ứng dụng có JavaScript: tránh xóa dữ liệu vô tình

Trong giao diện dựng động, một số cách làm có thể khiến người dùng thấy mật khẩu đã được điền rồi biến mất:

- Trình duyệt điền dữ liệu, sau đó script khởi tạo form và đặt lại `value=""`.
- Framework dựng lại toàn bộ `input` với `key`/định danh thay đổi sau một lần cập nhật.
- Script chỉ giữ giá trị trong biến nội bộ được cập nhật bởi `keyup`, rồi vẽ lại input theo biến rỗng.
- Biểu mẫu chỉ tạo trường mật khẩu sau nhiều tương tác làm công cụ khó nhận ra ngữ cảnh username–password.
- Một lớp phủ che giao diện, buộc người dùng phải qua thao tác tùy biến mới có thể gửi thông tin đã điền.

Một ví dụ nên tránh:

```js
// Không nên tự ý xóa giá trị, đặc biệt sau khi trình quản lý đã điền.
window.addEventListener('load', () => {
  document.querySelectorAll('input').forEach((field) => {
    field.value = '';
  });
});
```

Hướng thiết kế tốt hơn:

1. Để **các trường quan trọng xuất hiện sớm trong HTML** khi kiến trúc cho phép.
2. Giữ `name`, `id`, `type`, `autocomplete` và thứ tự trường ổn định.
3. Không ghi đè giá trị hiện có chỉ để “đồng bộ trạng thái” trong giai đoạn khởi tạo.
4. Nếu framework có trạng thái điều khiển (*controlled input*), cần thiết kế cách đồng bộ với dữ liệu thực của DOM và autofill; thử với các trình quản lý mật khẩu cụ thể.
5. Không buộc submit phụ thuộc biến đếm số lần gõ; khi gửi phải kiểm tra **giá trị đang có**.
6. Nếu có quá trình đăng nhập hai bước (nhập username, sang màn hình mật khẩu), giữ đủ ngữ cảnh nhận dạng tài khoản và thử khả năng điền của trình quản lý. Không giả định mọi công cụ nhận biết tốt bằng form một trang.

### Không lạm dụng `readonly` và trường ẩn để “đánh lừa” autofill

Một số thủ thuật đặt ô `readonly` rồi bỏ thuộc tính khi focus, hoặc thêm các ô tên/mật khẩu ẩn để đánh lạc hướng trình quản lý. Những thủ thuật này có thể cản trở dán, bàn phím và công nghệ hỗ trợ, đồng thời dễ hỏng khi trình duyệt thay đổi.

Thay vì chống lại công cụ điền tự động, hãy **cung cấp ngữ nghĩa đúng**, bảo vệ đăng nhập ở máy chủ và quản lý phiên hợp lý.

## 11. Lỗi nhập liệu phải rõ ràng và không làm mất mật khẩu

Trình duyệt có thể kiểm tra `required` hoặc `type="email"`, nhưng máy chủ vẫn phải kiểm tra request và thông tin tài khoản. Khi đăng nhập thất bại, giao diện cần diễn đạt lỗi mà không tiết lộ dữ liệu nhạy cảm.

Ví dụ phản hồi HTML minh họa:

```html
<main>
  <h1>Đăng nhập</h1>

  <p id="loi-dang-nhap" role="alert">
    Không thể đăng nhập với thông tin đã cung cấp.
    Vui lòng kiểm tra và thử lại.
  </p>

  <form action="/dang-nhap" method="post">
    <label for="email-loi">Email đăng nhập</label>
    <input
      id="email-loi"
      name="username"
      type="email"
      autocomplete="username"
      aria-describedby="loi-dang-nhap"
      required
    >

    <label for="mat-khau-loi">Mật khẩu</label>
    <input
      id="mat-khau-loi"
      name="password"
      type="password"
      autocomplete="current-password"
      aria-describedby="loi-dang-nhap"
      required
    >

    <button type="submit">Thử đăng nhập lại</button>
  </form>

  <p><a href="/quen-mat-khau">Khôi phục tài khoản</a></p>
</main>
```

Trong phản hồi lỗi thật, máy chủ có thể giữ lại email không nhạy cảm nếu chính sách cho phép và **escape đúng ngữ cảnh HTML**; không chèn mật khẩu đã nhập vào thuộc tính `value` để “giúp người dùng khỏi nhập lại”. Nếu công cụ quản lý mật khẩu hỗ trợ điền lại, người dùng có thể dùng công cụ đó.

### Báo lỗi gắn với một trường khi phù hợp

Một lỗi về cấu trúc email có thể gắn trực tiếp với trường:

```html
<label for="email-sai">Email đăng nhập</label>
<input
  id="email-sai"
  name="username"
  type="email"
  autocomplete="username"
  aria-invalid="true"
  aria-describedby="loi-email"
  required
>
<p id="loi-email">Vui lòng nhập địa chỉ email đúng định dạng.</p>
```

`aria-invalid="true"` phản ánh trường đang lỗi; thông báo `p` cung cấp nội dung đọc được. Nếu tài khoản/mật khẩu không khớp, một thông báo chung cho cả cặp thường phù hợp hơn việc khẳng định cụ thể “email không tồn tại” hoặc “mật khẩu của tài khoản đó sai”, tùy chính sách tránh tiết lộ thông tin tài khoản.

### Focus sau phản hồi lỗi

Nếu server trả một trang HTML hoàn toàn mới, trình duyệt thường xử lý focus theo lần điều hướng. Nếu ứng dụng dùng JavaScript cập nhật lỗi mà không tải lại, cần bảo đảm người dùng biết đã có lỗi: có thể dùng vùng thông báo phù hợp và chuyển focus tới tóm tắt lỗi hoặc trường cần sửa theo kịch bản.

Không **tự động focus sang trường mật khẩu sau mỗi lần nhận sự kiện `input`**; điều đó làm gián đoạn người dùng đang dán hoặc dùng công nghệ hỗ trợ. Nếu có nhiều lỗi, cung cấp tóm tắt và liên kết tới trường liên quan.

## 12. Máy chủ vẫn là nơi bảo vệ đăng nhập và mã xác minh

Điền tự động và dán dữ liệu chỉ là những cách nhập. Mọi request có thể được tự tạo hoặc sửa trước khi gửi. **Máy chủ không được coi giá trị do trình duyệt gửi là đáng tin**.

| Rủi ro / yêu cầu | Máy chủ phải làm gì? |
| --- | --- |
| Người dùng gửi giá trị trống hoặc quá dài | Kiểm tra kiểu dữ liệu, số lượng trường, độ dài và giới hạn request. |
| Username/email không hợp lệ | Áp dụng quy tắc định danh và hạn chế tiết lộ trạng thái tài khoản khi cần. |
| Mật khẩu không đúng | So khớp an toàn với dữ liệu xác thực được lưu đúng phương pháp, không so với chuỗi mật khẩu thuần văn bản trong cơ sở dữ liệu. |
| Lưu mật khẩu | Dùng thuật toán băm mật khẩu có cơ chế làm chậm và salt phù hợp, không lưu mật khẩu dạng rõ. |
| Thử mật khẩu nhiều lần | Giới hạn/giám sát lạm dụng và xác thực bổ sung theo mức rủi ro. |
| Mã OTP sai, hết hạn hoặc tái sử dụng | Kiểm tra thời hạn, ngữ cảnh, số lần thử và trạng thái đã sử dụng. |
| Yêu cầu đổi mật khẩu | Kiểm tra quyền, xác thực lại khi cần và bảo vệ thay đổi trạng thái tài khoản. |
| Request giả mạo khi có phiên cookie | Triển khai CSRF protection phù hợp với cơ chế phiên và endpoint. |
| Lộ dữ liệu khi truyền | Dùng HTTPS và cấu hình cookie phiên thích hợp. |
| Hiển thị giá trị người dùng gửi | Escape theo ngữ cảnh để tránh XSS. |
| Gửi trùng do mạng chậm | Áp dụng logic xử lý trạng thái, giao dịch hoặc chống gửi trùng theo nghiệp vụ. |

Một vài điểm cần nhớ:

- **`type="password"` không làm mật khẩu an toàn khi đi qua mạng HTTP không mã hóa.**
- **`autocomplete="off"` không phải biện pháp thay thế xác thực và bảo vệ phiên.**
- **`pattern`/`maxlength` ở client không ngăn request trực tiếp.**
- **Không ghi log mật khẩu hay mã OTP** vào Console, URL, phân tích hành vi hoặc nhật ký ứng dụng ở dạng rõ.
- **Không dùng GET cho mật khẩu/OTP**; với form xác thực, POST qua HTTPS thường là lựa chọn phù hợp.
- Các cơ chế hiện đại như passkey/WebAuthn có luồng và yêu cầu bảo mật riêng; nếu sản phẩm triển khai, cần tài liệu chuyên biệt thay vì giả vờ rằng đổi `autocomplete` là đủ.

## 13. Kiểm thử đúng cách: dán, autofill, bàn phím và lỗi mạng

Một biểu mẫu “chạy được khi tôi tự gõ” chưa đủ. Hãy kiểm tra theo nhiều phương thức nhập.

### Bảng kiểm thử

| Trường hợp | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Dán mật khẩu | Dán một chuỗi dài vào `input type="password"` | Chuỗi được chấp nhận như dữ liệu nhập; không có mã chặn `paste`. |
| Dán bằng menu ngữ cảnh | Dùng menu Dán thay vì Ctrl+V | Biểu mẫu vẫn hoạt động. |
| Điền bằng trình quản lý mật khẩu | Chọn một tài khoản đã lưu trong môi trường thử nghiệm | Username và password được điền đúng trường khi công cụ hỗ trợ. |
| Mật khẩu mới | Dùng công cụ tạo mật khẩu ở trang đăng ký/đổi mật khẩu | Ô `new-password` hỗ trợ gợi ý, không bị script xóa giá trị. |
| Email là username | Dùng `type="email" autocomplete="username"` ở form login | Vai trò đăng nhập được khai báo đúng. |
| Mã OTP có số 0 đầu | Dán `004251` | Giữ nguyên sáu ký tự, không ép sang `4251`. |
| Autofill không phát `keyup` | Điền tự động rồi nhấn Gửi | Form đọc giá trị thực; không bị lỗi trạng thái “chưa gõ”. |
| JavaScript bị tắt | Tải lại trang và dùng form | Vẫn có label, trường, nút submit, `action` và `method` thật. |
| Mạng chậm | Gửi form và chờ phản hồi | Không tuyên bố thành công trước khi máy chủ xác nhận; xử lý lỗi phù hợp. |
| Email sai định dạng | Gõ hoặc dán `khong-phai-email` | Trình duyệt phản hồi sớm; máy chủ vẫn từ chối request sai. |
| Lỗi mật khẩu | Dùng dữ liệu kiểm thử không khớp | Có thông báo rõ, không phản chiếu mật khẩu ra HTML. |
| Bàn phím | Tab qua các trường và kích hoạt nút | Focus nhìn thấy; thao tác hiện/ẩn và Gửi có tên rõ. |
| Trình đọc màn hình | Duyệt nhãn, hướng dẫn, lỗi | Tên và mục đích trường rõ, thông báo lỗi có thể truy cập. |
| Thiết bị di động | Thử nhập/điền/dán và mã tự điền | Không phụ thuộc một bố cục bàn phím hoặc một công cụ duy nhất. |

### Các bước kiểm tra trong DevTools

1. Mở **Elements** và kiểm tra từng `input` có `type`, `name`, `id`, `autocomplete` đúng mục đích; `label for` phải tham chiếu đúng `id`.
2. Mở thử trong môi trường tài khoản giả định: kiểm tra dán và điền bằng công cụ quản lý mật khẩu được phép sử dụng. Không thử thông tin đăng nhập thật của người khác.
3. Chuyển trạng thái hiện/ẩn và xác nhận **cùng một phần tử input** được giữ lại, giá trị không bị thay bằng chuỗi rỗng.
4. Tắt JavaScript và tải lại; thao tác bằng bàn phím, nhấn nút Gửi và quan sát hành vi HTML gốc.
5. Trong **Network**, xác nhận form dùng POST đúng endpoint và không đặt mật khẩu trong URL. **Không chụp, chia sẻ hoặc xuất HAR có chứa bí mật thật.**
6. Giả lập mạng chậm hoặc lỗi từ máy chủ; bảo đảm có thông báo thất bại, không xóa mọi nội dung trước khi người dùng biết tình trạng yêu cầu.
7. Kiểm tra lỗi với email không hợp lệ, mật khẩu sai, OTP quá hạn; xác minh **máy chủ** từ chối theo chính sách, không chỉ trình duyệt chặn.
8. Thử trên nhiều trình duyệt/thiết bị và ít nhất một phương thức hỗ trợ truy cập khi có điều kiện; kết quả autofill có thể khác nhau.
9. Nếu thay đổi quy tắc `autocomplete`, kiểm tra cả các kịch bản đăng nhập, đăng ký, đổi mật khẩu và khôi phục; một token đúng ở trang này có thể sai ở trang khác.

### Khi chỉ có file HTML, kiểm tra được đến đâu?

Bạn có thể kiểm tra DOM, nhập/dán, nhãn, trình duyệt kiểm tra `required` và hành vi nút hiện/ẩn. Nhưng nếu không có backend thật, **không thể kết luận việc xác thực tài khoản, bảo vệ phiên, lưu mật khẩu hoặc chống gửi trùng đã đúng**. Các bước đó cần môi trường kiểm thử máy chủ được phép và dữ liệu kiểm thử thích hợp.

## 14. Những lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Gắn `onpaste="return false"` trên mật khẩu/OTP | Cản dán, công cụ hỗ trợ và người dùng mật khẩu dài. | Cho dán bình thường; kiểm tra khi gửi. |
| Chặn Ctrl+V trong `keydown` | Không ngăn được mọi cách dán, làm giảm khả năng sử dụng. | Không chặn thao tác nhập theo phím. |
| Chỉ kiểm tra `keyup` để bật nút Gửi | Autofill/dán có thể không cập nhật trạng thái. | Đọc dữ liệu thực khi gửi; `input` chỉ dùng để hỗ trợ phản hồi sớm. |
| `autocomplete="off"` cho toàn bộ form đăng nhập | Có thể gây khó cho trình quản lý mật khẩu. | Dùng `username` và `current-password` thích hợp. |
| Ô tạo mật khẩu dùng `current-password` | Có thể khiến công cụ hiểu nhầm là mật khẩu đang có. | Dùng `new-password`. |
| Ô email liên hệ dùng `username` dù không phải thông tin đăng nhập | Mô tả sai vai trò trường. | Dùng `email` khi đúng mục đích liên hệ. |
| Email dùng làm username nhưng chỉ viết `autocomplete="email"` tại login | Có thể kém rõ trong ngữ cảnh cặp thông tin đăng nhập. | Cân nhắc `autocomplete="username"` cho trường đăng nhập. |
| Mỗi lần tải lại script gán `password.value=""` | Xóa mật khẩu đã được điền. | Không ghi đè giá trị khi khởi tạo tùy tiện. |
| Thay thế toàn bộ `input` khi người dùng vừa nhập | Có thể mất focus/giá trị và làm autofill khó hoạt động. | Giữ phần tử ổn định, cập nhật có kiểm soát. |
| Đặt `readonly` rồi bật khi focus để né autofill | Làm xấu trải nghiệm và có thể cản công nghệ hỗ trợ. | Sử dụng HTML có ngữ nghĩa bình thường. |
| OTP bằng `type="number"` | Có thể mất số 0 đầu. | Dùng `type="text" inputmode="numeric"` khi mã chỉ gồm số. |
| Chia OTP thành sáu input không hỗ trợ dán nguyên mã | Người dùng phải gõ từng số, quản lý focus phức tạp. | Ưu tiên một ô mã duy nhất. |
| Tự động gửi OTP ngay khi nhận đủ ký tự | Gây bất ngờ và có thể tăng số lần thử sai. | Cho nút xác minh rõ, cân nhắc nếu muốn tự gửi. |
| Dùng biểu tượng con mắt không có tên cho nút hiện/ẩn | Người dùng trợ năng không biết nút làm gì. | Nút có văn bản hoặc accessible name rõ. |
| Nút hiện mật khẩu thiếu `type="button"` | Có thể vô tình submit form. | Khai báo `type="button"`. |
| Phản hồi lỗi đưa mật khẩu cũ vào `value` | Có thể lộ thông tin nhạy cảm. | Không phản chiếu mật khẩu từ request. |
| Chỉ dùng `type="password"` để bảo vệ dữ liệu | Mật khẩu vẫn có thể bị lộ khi truyền/lưu không an toàn. | HTTPS, lưu hash thích hợp, quản lý phiên và backend. |
| Chặn dán để “chống bot” | Không thay thế được kiểm soát lạm dụng ở máy chủ. | Giới hạn thử và biện pháp xác thực/phát hiện phù hợp. |

## 15. Bài thực hành: sửa form đăng nhập cản trở dán và autofill

Giả sử trang đăng nhập của một ứng dụng cho thuê có những yêu cầu:

- Người dùng đăng nhập bằng **email và mật khẩu hiện có**.
- Người dùng có thể dán mật khẩu được sinh bởi trình quản lý.
- Có nút **Hiện mật khẩu** nhưng phải hoạt động bằng bàn phím và không làm mất giá trị.
- Nếu JavaScript không chạy, vẫn có thể nhập và gửi form bằng POST.
- Nếu đăng nhập sai, máy chủ trả thông báo phù hợp, không tiết lộ mật khẩu trong HTML.
- Trang xác minh tiếp theo có mã **đúng sáu chữ số ASCII**, có thể bắt đầu bằng `0`; người dùng phải dán được cả mã.

### Mã ban đầu có vấn đề

```html
<form autocomplete="off" action="/dang-nhap" method="get">
  <input type="text" name="email" placeholder="Email đăng nhập">

  <input type="text" name="password" placeholder="Mật khẩu"
         onpaste="return false">

  <div onclick="toggle()">Hiện mật khẩu</div>
  <button>Gửi</button>
</form>

<script>
  const pwd = document.querySelector('[name=password]');

  window.addEventListener('load', () => {
    pwd.value = '';
  });

  pwd.addEventListener('keyup', () => {
    // Cập nhật logic gửi dựa vào số ký tự gõ bằng bàn phím.
  });
</script>
```

### Yêu cầu

1. Chỉ ra ít nhất **sáu lỗi** trong mẫu hiện tại.
2. Đổi phương thức thành `POST` và đặt URL `action` hợp lý; giải thích vì sao không đặt mật khẩu trong URL.
3. Gắn `label`/`id`, `name`, `type` và `autocomplete` có ngữ nghĩa đúng cho cả hai trường.
4. Bỏ việc chặn dán, chặn autocomplete và xóa mật khẩu sau khi tải.
5. Dùng `button type="button"` cho tính năng hiện/ẩn, chỉ bật khi JavaScript có thể xử lý; giữ nguyên phần tử `input`.
6. Tạo nút Gửi là `button type="submit"`, không phụ thuộc vào bộ đếm `keyup`.
7. Viết một trường OTP riêng sử dụng `autocomplete="one-time-code"` và giữ nguyên số 0 đầu.
8. Nêu các kiểm tra bắt buộc tại máy chủ; giải thích điều gì còn hoạt động khi CSS/JavaScript hoặc mạng gặp lỗi.

### Đáp án gợi ý: form đăng nhập

```html
<main>
  <h1>Đăng nhập tài khoản</h1>
  <p>Có thể dán hoặc dùng trình quản lý mật khẩu.</p>

  <form action="/dang-nhap" method="post">
    <label for="email-tk">Email đăng nhập</label>
    <input
      id="email-tk"
      name="username"
      type="email"
      autocomplete="username"
      required
    >

    <label for="mk-tk">Mật khẩu</label>
    <input
      id="mk-tk"
      name="password"
      type="password"
      autocomplete="current-password"
      required
    >

    <button id="nut-hien" type="button" hidden>Hiện mật khẩu</button>
    <button type="submit">Đăng nhập</button>
  </form>
</main>

<script>
  const field = document.getElementById('mk-tk');
  const toggle = document.getElementById('nut-hien');

  if (field && toggle) {
    toggle.addEventListener('click', () => {
      const isVisible = field.type === 'text';
      field.type = isVisible ? 'password' : 'text';
      toggle.textContent = isVisible
        ? 'Hiện mật khẩu'
        : 'Ẩn mật khẩu';
    });
    toggle.hidden = false;
  }
</script>
```

**Giải thích:** `type="email" autocomplete="username"` diễn đạt email là định danh đăng nhập; `type="password" autocomplete="current-password"` diễn đạt mật khẩu đang có. Không dùng `GET` để gửi mật khẩu vì URL có thể bị ghi lại trong lịch sử, log hoặc chia sẻ. Không có mã nào chặn `paste` hoặc xóa `value`. Nút hiện/ẩn dùng `type="button"` và chỉ hiện khi có script, nên form vẫn hoạt động khi JavaScript bị tắt.

### Đáp án gợi ý: mã OTP

```html
<form action="/xac-minh" method="post">
  <label for="ma-otp">Mã xác minh gồm 6 chữ số</label>
  <input
    id="ma-otp"
    name="code"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    maxlength="6"
    required
  >
  <button type="submit">Xác minh mã</button>
</form>
```

Mã `004251` giữ nguyên sáu ký tự khi là chuỗi. `pattern` chỉ hỗ trợ kiểm tra tại trình duyệt; **máy chủ** phải kiểm tra đúng tài khoản/yêu cầu, thời hạn, số lần thử và trạng thái sử dụng mã.

### Những lỗi đã sửa

Mẫu cũ thiếu nhãn, dùng `type="text"` cho mật khẩu, gửi bằng GET, chặn dán, dùng `autocomplete="off"`, tự xóa mật khẩu khi tải trang, dùng `div onclick` không có hành vi nút gốc và chỉ xử lý `keyup`. Những lỗi đó vừa giảm tính sử dụng vừa gây khó với công cụ quản lý mật khẩu.

### Tự kiểm chứng

1. Đưa đáp án vào tài liệu HTML hợp lệ có `<!doctype html>`, `html lang="vi"`, `meta charset="utf-8"` và `meta name="viewport" content="width=device-width, initial-scale=1"`.
2. Dán một mật khẩu dài vào trường. Giá trị không bị chặn hoặc tự xóa.
3. Dùng bàn phím Tab tới nút Hiện mật khẩu; nhấn Enter hoặc Space để bật/tắt. Giá trị vẫn còn nguyên.
4. Tắt JavaScript, tải lại: nút Hiện mật khẩu ẩn, nhưng email, mật khẩu và nút Đăng nhập vẫn hoạt động như form HTML.
5. Dùng trình quản lý mật khẩu trong môi trường kiểm thử và kiểm tra gợi ý/điền; chấp nhận khác biệt thực tế giữa công cụ.
6. Trong DevTools → Network, xác nhận form dùng POST và mật khẩu không xuất hiện trong URL; **không chia sẻ dữ liệu request chứa mật khẩu**.
7. Thử OTP `004251` bằng dán và gõ; xác nhận đủ sáu ký tự.
8. Với backend thử nghiệm được phép, gửi email/mật khẩu sai và mã hết hạn; kiểm tra máy chủ từ chối, trả lỗi dễ hiểu, không ghi/hiện bí mật.
9. Giả lập mạng chậm hoặc request lỗi; không thông báo đăng nhập/xác minh thành công khi chưa có phản hồi xác nhận.

## Ghi nhớ

- **Cho phép dán và điền tự động là hành vi cần hỗ trợ**, đặc biệt với mật khẩu dài, duy nhất và mã xác minh. Đừng chặn `paste` hoặc chỉ dựa vào `keyup`.
- Sử dụng `label`, `id`, `name` và `type` theo ngữ nghĩa; với form đăng nhập dùng `autocomplete="username"` và `autocomplete="current-password"`, còn mật khẩu mới dùng `new-password`.
- `autocomplete="one-time-code"` giúp nhận biết trường mã một lần; mã toàn chữ số nên lưu như **chuỗi** để giữ số 0 đầu, có thể dùng `inputmode="numeric"` để gợi ý bàn phím.
- `autocomplete` là tín hiệu cho trình duyệt và trình quản lý mật khẩu, **không bảo đảm mọi công cụ tự điền giống nhau**; `autocomplete="off"` cũng không phải biện pháp bảo mật.
- Giữ form HTML có `action`, `method="post"` và nút submit thật; JavaScript chỉ nên tăng cường như hiện/ẩn mật khẩu mà không xóa giá trị đã nhập.
- Mật khẩu và OTP phải được bảo vệ bằng HTTPS và các kiểm soát phía máy chủ: xác thực, giới hạn thử, quản lý phiên, bảo vệ thao tác đổi mật khẩu và xử lý lỗi an toàn. Khi CSS, JavaScript hoặc mạng lỗi, người dùng vẫn cần đường nhập/gửi và thông tin trạng thái đáng tin cậy.
