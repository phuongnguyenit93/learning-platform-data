# `input` dạng `text`, `search`, `email`, `url` và `tel`

Trong một biểu mẫu liên hệ, trường **họ tên**, **địa chỉ email**, **đường dẫn website** và **số điện thoại** có thể đều trông như một ô nhập một dòng. Tuy nhiên, chúng không có cùng ý nghĩa: trình duyệt có thể đề xuất cách nhập, bàn phím trên điện thoại có thể thay đổi và một số kiểu trường có quy tắc kiểm tra cú pháp riêng.

Bài này thuộc chương **Điều khiển biểu mẫu** của học phần **WEB_HTML**. Chúng ta sẽ tập trung vào năm giá trị của thuộc tính `type` trên phần tử `input`: **`text`, `search`, `email`, `url` và `tel`**. Mục tiêu là chọn đúng kiểu dữ liệu, đặt nhãn rõ ràng, tận dụng khả năng kiểm tra sẵn có của trình duyệt và thiết kế biểu mẫu vẫn có thể sử dụng khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi.

Đây là bài học về **HTML có ngữ nghĩa và khả năng tiếp cận**, không phải bài xây dựng hệ thống xác minh email, chuẩn hóa số điện thoại quốc tế hay bảo mật biểu mẫu phía máy chủ từ đầu đến cuối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn đúng một trong năm kiểu đầu vào theo **ý nghĩa dữ liệu** chứ không theo vẻ ngoài.
2. Viết trường `input` có `type`, `id`, `name` và `label` phù hợp.
3. Hiểu `required`, `minlength`, `maxlength`, `pattern` và các trạng thái hợp lệ/không hợp lệ đối với từng kiểu.
4. Phân biệt kiểm tra **cú pháp** email/URL với xác minh dữ liệu có thật và kiểm tra nghiệp vụ phía máy chủ.
5. Sử dụng `autocomplete`, `inputmode`, `enterkeyhint`, `placeholder`, `readonly` và `disabled` có cân nhắc.
6. Tạo form tìm kiếm và form liên hệ bằng HTML chuẩn, có thể gửi dữ liệu mà không phụ thuộc JavaScript tùy chỉnh.
7. Kiểm tra hành vi bằng bàn phím, thiết bị di động, DevTools và tình huống tải tài nguyên gặp lỗi.

## 2. So sánh năm giá trị của `type`

`input` là phần tử **rỗng** (*void element*), không chứa nội dung con và không cần `</input>`. Cấu trúc nền tảng:

```html
<label for="field-id">Tên trường</label>
<input id="field-id" name="field-name" type="text">
```

Bảng phân biệt:

| Kiểu | Dữ liệu thường nhập | Hành vi/ý nghĩa nổi bật |
| --- | --- | --- |
| `type="text"` | Họ tên, mã tra cứu, tiêu đề, văn bản ngắn | Nhập một dòng văn bản; không mặc định kiểm tra định dạng chuyên biệt |
| `type="search"` | Từ khóa, cụm tìm kiếm | Ô tìm kiếm; một số trình duyệt có nút xóa hoặc kiểu hiển thị và bàn phím dành cho tìm kiếm |
| `type="email"` | Địa chỉ email | Trình duyệt có thể kiểm tra cú pháp email khi ràng buộc hợp lệ được đánh giá |
| `type="url"` | Địa chỉ URL | Trình duyệt có thể kiểm tra cú pháp URL tuyệt đối khi trường không rỗng |
| `type="tel"` | Số điện thoại | Hỗ trợ ngữ nghĩa điện thoại và thường gợi ý bàn phím thuận tiện hơn trên di động, **không có quy tắc định dạng số điện thoại toàn cầu tích hợp** |

**Giống nhau:** cả năm thường hiển thị một trường nhập văn bản **một dòng**. Khi điền vào form và có `name`, giá trị của trường có thể được gửi cùng dữ liệu biểu mẫu. Dữ liệu được gửi là văn bản; `type` không tự lưu dữ liệu vào cơ sở dữ liệu hoặc tạo API xác minh.

**Khác nhau:** ngữ nghĩa ảnh hưởng đến bàn phím di động, khả năng tự động điền, kiểu giao diện và cách trình duyệt kiểm tra một số ràng buộc. Không nên dùng `type="text"` cho tất cả chỉ vì “trên màn hình chúng giống nhau”.

### Một ví dụ tổng hợp

```html
<form action="/lien-he" method="post">
  <p>
    <label for="full-name">Họ tên</label>
    <input id="full-name" name="full_name" type="text">
  </p>

  <p>
    <label for="email">Email</label>
    <input id="email" name="email" type="email">
  </p>

  <p>
    <label for="site">Website</label>
    <input id="site" name="website" type="url">
  </p>

  <p>
    <label for="phone">Điện thoại</label>
    <input id="phone" name="phone" type="tel">
  </p>

  <button type="submit">Gửi</button>
</form>
```

Form có thể gửi một yêu cầu `POST` tới `/lien-he` theo hành vi HTML chuẩn **nếu endpoint này được máy chủ triển khai**. `type="email"` không khiến email được gửi tự động đến địa chỉ đã nhập; `type="tel"` cũng không gọi điện.

## 3. `label`, `id`, `name` và `value`: nền tảng chung

Trước khi nói về từng kiểu, cần hiểu những thuộc tính quyết định cách form hoạt động.

```html
<form action="/dang-ky" method="post">
  <label for="display-name">Tên hiển thị</label>
  <input
    id="display-name"
    name="display_name"
    type="text"
    value="Người học">
  <button type="submit">Lưu</button>
</form>
```

| Thành phần | Mục đích |
| --- | --- |
| `label for="display-name"` | Gắn **nhãn người dùng đọc** với điều khiển có ID tương ứng |
| `id="display-name"` | Định danh phần tử trong tài liệu; phải duy nhất để liên kết từ `label` và những tham chiếu khác |
| `name="display_name"` | Tên khóa dữ liệu khi form được gửi |
| `value="Người học"` | Giá trị ban đầu của điều khiển |
| `action="/dang-ky"` | URL xử lý gửi form |
| `method="post"` | Phương thức gửi; không đồng nghĩa dữ liệu đã được bảo mật hoặc lưu |
| `button type="submit"` | Điều khiển gửi form có hành vi bàn phím chuẩn |

**`id` không thay cho `name`**. Một `input` có ID nhưng không có `name` thường không đóng góp cặp tên–giá trị vào dữ liệu gửi form. Ngược lại, có `name` mà không có nhãn thì máy chủ vẫn có thể nhận dữ liệu, nhưng người dùng có thể không biết cần nhập gì.

### 3.1. Nhãn phải tồn tại ngay cả khi ô có gợi ý

Ví dụ chưa tốt:

```html
<input
  type="email"
  name="email"
  placeholder="Nhập email của bạn">
```

`placeholder` chỉ là gợi ý tạm trong ô trống, thường biến mất khi người dùng nhập. Nó không phải **nhãn** thay thế bền vững. Cách phù hợp hơn:

```html
<label for="contact-email">Địa chỉ email</label>
<input
  id="contact-email"
  name="email"
  type="email"
  placeholder="ten@example.com">
```

Nhãn luôn có thể nhận biết; placeholder đưa một **ví dụ về dạng dữ liệu**, không lặp lại hoặc thay nội dung nhãn. Một số người dùng cần nhãn hiển thị rõ để ghi nhớ trường đang nhập sau khi giá trị đã được điền.

### 3.2. Có thể bọc `input` trong `label`

Ngoài cách dùng `for`/`id`, HTML cho phép nhãn bao phần tử:

```html
<label>
  Tên người liên hệ
  <input name="contact_name" type="text">
</label>
```

Cách này tạo liên kết nhãn–điều khiển theo quan hệ bao chứa. Trong form lớn, dùng `for`/`id` thường rõ ràng và thuận tiện khi cần tham chiếu trường từ phần thông báo lỗi.

### 3.3. Dữ liệu gửi không phải toàn bộ thông tin trong DOM

Khi gửi form thông thường, trình duyệt tạo tập dữ liệu từ các **điều khiển thành công** (*successful controls*) theo quy tắc HTML. Chẳng hạn:

- Trường có `name` và không bị vô hiệu hóa thường có thể được gửi.
- Trường `disabled` không được đưa vào dữ liệu form.
- Trường `readonly` thuộc kiểu có hỗ trợ vẫn có thể được gửi cùng giá trị, dù người dùng không thể sửa trực tiếp.
- Một trường tùy chọn rỗng với `name` vẫn có thể xuất hiện trong dữ liệu dưới dạng giá trị rỗng; cách máy chủ phân biệt “rỗng” với “không có khóa” phụ thuộc cách gửi và xử lý.

Vì vậy, **không dựa vào HTML để bảo đảm dữ liệu đã được kiểm tra nghiệp vụ**: máy chủ phải phân tích và kiểm tra chính các giá trị nhận được.

## 4. `type="text"`: văn bản một dòng, không có định dạng chuyên biệt

Dùng `text` cho giá trị ngắn không thuộc một loại đầu vào có kiểu HTML chuyên biệt hơn, chẳng hạn tên người, tên tổ chức hoặc tiêu đề.

```html
<label for="student-name">Họ tên người học</label>
<input
  id="student-name"
  name="student_name"
  type="text"
  autocomplete="name"
  required>
```

Ở đây:

- `autocomplete="name"` giúp trình duyệt nhận biết trường hỏi tên đầy đủ và có thể đề xuất tự động điền.
- `required` yêu cầu giá trị không để trống khi trình duyệt kiểm tra tính hợp lệ để gửi form.
- Không có thuộc tính nào tự xác nhận tên “đúng người” hoặc hợp lệ về mặt pháp lý.

### 4.1. Kiểu mặc định khi bỏ `type`

```html
<input name="note">
```

Khi không có `type`, trạng thái mặc định của `input` là **text**. Tuy nhiên, nên khai báo `type="text"` tường minh trong ví dụ học tập và những đoạn mã cần được đọc nhanh, vì người khác sẽ hiểu ý định ngay.

Không dựa vào việc bỏ `type` cho những trường **đáng lẽ là email hoặc URL**, vì bạn sẽ mất phần ngữ nghĩa/kiểm tra dành riêng cho kiểu đó.

### 4.2. Văn bản một dòng khác với đoạn văn dài

`text` không dành cho bài viết nhiều dòng. Nếu người dùng cần nhập nội dung phản hồi dài:

```html
<label for="message">Nội dung phản hồi</label>
<textarea id="message" name="message" rows="5"></textarea>
```

`textarea` là điều khiển đa dòng. Không cố biến `input type="text"` thành vùng nhập nhiều dòng chỉ bằng CSS chiều cao.

### 4.3. Giá trị chỉ chứa dấu cách

`required` trên trường văn bản thường kiểm tra xem giá trị có **rỗng** không, chứ không mặc định áp dụng mọi quy tắc “chỉ dấu cách là không hợp lệ” của ứng dụng. Nếu hệ thống cần họ tên có chữ thực, hãy xác định quy tắc riêng và kiểm tra phía máy chủ. Không nên áp dụng một biểu thức chính quy quá hẹp khiến tên nhiều ngôn ngữ bị từ chối.

## 5. `type="search"`: nhập truy vấn tìm kiếm

Một ô tìm kiếm có ý nghĩa khác ô nhập tên người dùng, dù dữ liệu đều là chuỗi:

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="query">Tìm bài học</label>
  <input
    id="query"
    name="q"
    type="search"
    placeholder="Ví dụ: bảng HTML">
  <button type="submit">Tìm kiếm</button>
</form>
```

Các điểm cần chú ý:

1. `type="search"` đánh dấu **mục đích nhập từ khóa**.
2. `role="search"` trên `form` tạo một vùng tìm kiếm theo ARIA; nó **khác** kiểu của riêng ô `input` và chỉ nên dùng khi form thực sự thực hiện tìm kiếm.
3. `method="get"` phù hợp cho nhiều truy vấn tìm kiếm không làm thay đổi dữ liệu máy chủ; kết quả thường có URL mang tham số như `/tim-kiem?q=b%C3%A0ng`.
4. Trình duyệt có thể hiển thị **nút xóa** hoặc bàn phím với phím “Tìm” tùy hệ điều hành, nhưng **không bảo đảm mọi trình duyệt có cùng giao diện**.
5. Nếu chưa có endpoint `/tim-kiem`, HTML chỉ tạo được yêu cầu gửi, **không tự tạo kết quả tìm kiếm**.

### 5.1. Có nên đặt `required` cho ô tìm kiếm?

Điều này phụ thuộc ứng dụng:

- Nếu cần ít nhất một truy vấn trước khi tìm, `required` có thể phù hợp.
- Nếu trang cho phép truy vấn rỗng để xem tất cả bài học, **không nên** đặt `required` chỉ theo thói quen.
- Nếu cần bỏ dấu cách dư hoặc xử lý từ khóa phức tạp, máy chủ phải chuẩn hóa và diễn giải truy vấn theo quy tắc rõ ràng.

Ví dụ yêu cầu từ khóa:

```html
<input
  id="search-course"
  name="q"
  type="search"
  required
  minlength="2">
```

Đây là một chính sách tìm kiếm minh họa; không phải yêu cầu HTML rằng mọi truy vấn phải có tối thiểu hai ký tự. Nếu trang chấp nhận một ký tự hoặc ký hiệu đặc biệt, ràng buộc này có thể gây khó khăn không cần thiết.

### 5.2. Tìm kiếm không tự tìm trong nội dung trang

`type="search"` chỉ xác định điều khiển và một phần hành vi nhập liệu. Nó **không có chức năng quét toàn bộ DOM** hoặc tìm văn bản trong trang hiện tại. Muốn tìm trong tài liệu, ứng dụng cần xử lý yêu cầu ở máy chủ hoặc có logic tìm kiếm được thiết kế riêng.

Phần cơ bản nên có HTML và một đích tìm kiếm có thể xử lý `GET` khi JavaScript không chạy, nếu kiến trúc sản phẩm hỗ trợ.

## 6. `type="email"`: địa chỉ email và kiểm tra cú pháp

Ví dụ:

```html
<label for="account-email">Email nhận thông báo</label>
<input
  id="account-email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

Đối với `type="email"`, trình duyệt có thể:

- Hiển thị bàn phím di động thuận tiện để nhập địa chỉ email.
- Đưa ra gợi ý tự động điền địa chỉ người dùng từng sử dụng.
- Kiểm tra xem chuỗi nhập có **dạng địa chỉ email** phù hợp với quy tắc của HTML hay không.
- Ngăn quá trình gửi form thông thường khi giá trị không thỏa ràng buộc áp dụng.

### 6.1. Cú pháp đúng không có nghĩa địa chỉ tồn tại

Một địa chỉ có hình dạng đúng **không bảo đảm** hộp thư có thật, đang nhận thư hoặc thuộc quyền kiểm soát của người nhập. Xác minh quyền sở hữu địa chỉ thường cần quy trình riêng, ví dụ gửi email chứa liên kết xác nhận.

Đừng đánh đồng:

| Điều cần kiểm tra | Ai thực hiện? |
| --- | --- |
| Người dùng có để trống trường bắt buộc không | Trình duyệt với `required`; máy chủ vẫn phải kiểm tra |
| Chuỗi có cú pháp email được HTML chấp nhận không | Trình duyệt với `type="email"`; máy chủ kiểm tra lại |
| Tên miền thực sự có thể nhận thư không | Hệ thống phía máy chủ hoặc dịch vụ kiểm tra phù hợp |
| Người dùng có quyền truy cập hộp thư không | Quy trình xác minh email |
| Có nên gửi thông tin nhạy cảm đến địa chỉ này không | Chính sách và kiểm soát nghiệp vụ của ứng dụng |

Không nên nói “HTML đã xác minh email” khi thực ra trình duyệt mới chỉ kiểm tra định dạng.

### 6.2. Khi nào sử dụng `multiple`?

Nếu ứng dụng cho phép nhập **nhiều địa chỉ email trong một trường**, HTML hỗ trợ thuộc tính `multiple` trên `type="email"`:

```html
<label for="invite-emails">
  Email người được mời (phân tách bằng dấu phẩy)
</label>
<input
  id="invite-emails"
  name="invite_emails"
  type="email"
  multiple>
```

Người dùng có thể nhập danh sách phân tách bằng **dấu phẩy** như:

```text
an@example.com, binh@example.org
```

Khi kiểm tra tính hợp lệ, trình duyệt đánh giá từng địa chỉ theo quy tắc danh sách email của HTML. Tuy nhiên, máy chủ vẫn phải tách, chuẩn hóa, giới hạn số lượng và kiểm tra quyền mời người khác. Không tự giả định rằng dấu chấm phẩy `;` là ký tự phân tách chuẩn cho `multiple`.

**Lưu ý về `required` và `multiple`:** một số trường hợp chuỗi trắng/rỗng với `multiple` có hành vi khác trực giác; đừng chỉ dựa vào ràng buộc phía trình duyệt để kiểm tra số người được mời. Máy chủ phải xác định rõ có bắt buộc ít nhất một email hợp lệ hay không.

### 6.3. Không đặt giới hạn email quá hẹp bằng `pattern`

Một ví dụ nên tránh:

```html
<!-- Có thể từ chối nhiều địa chỉ email hợp lệ vì hạn chế vô lý. -->
<input
  type="email"
  name="email"
  pattern="[a-z]+@[a-z]+\.com">
```

Biểu thức này chỉ chấp nhận một tập con rất nhỏ và loại bỏ địa chỉ có chữ số, dấu chấm, dấu gạch nối, tên miền khác `.com`... Nếu ứng dụng không có yêu cầu nghiệp vụ cụ thể, **`type="email"` đã đem lại kiểm tra cú pháp cơ bản**; không nên tự chồng thêm quy tắc kém chính xác.

## 7. `type="url"`: nhập một URL

Một trường website:

```html
<label for="portfolio">Đường dẫn website cá nhân</label>
<input
  id="portfolio"
  name="portfolio_url"
  type="url"
  placeholder="https://example.com"
  autocomplete="url">
```

`type="url"` có thể kiểm tra chuỗi nhập có cú pháp **URL tuyệt đối** theo quy tắc HTML áp dụng, nếu trường không rỗng. Giá trị như `https://example.com` là ví dụ thông thường. Chuỗi `example.com` thiếu scheme như `https://` có thể bị đánh giá không hợp lệ trong trường URL dù người dùng hiểu đó là tên miền.

### 7.1. URL có cú pháp hợp lệ chưa chắc an toàn hoặc truy cập được

Ba điều khác nhau:

1. **Cú pháp URL**: chuỗi có dạng URL mà trình duyệt chấp nhận.
2. **URL có thể truy cập**: máy chủ đích tồn tại, DNS và đường mạng cho phép kết nối.
3. **URL được ứng dụng cho phép hoặc an toàn**: scheme, tên miền, nội dung và mục đích phù hợp với chính sách.

`type="url"` chỉ giúp với tầng đầu. Nó **không kiểm tra website tồn tại**, không tự ngăn mọi scheme không mong muốn, không xác nhận trang thuộc sở hữu người nhập và không tự xử lý rủi ro khi máy chủ truy cập một URL do người dùng cung cấp.

Nếu ứng dụng chỉ cho phép liên kết web an toàn, máy chủ cần kiểm tra scheme như `https:` hoặc những scheme được cho phép. Không nên chỉ dùng `pattern="https://.*"` và coi đó là lớp bảo vệ đầy đủ.

### 7.2. Gợi ý về định dạng cho người dùng

Nên nói rõ yêu cầu nếu ứng dụng cần URL có tiền tố:

```html
<label for="site-url">Website (gồm https://)</label>
<input
  id="site-url"
  name="site_url"
  type="url"
  placeholder="https://example.org"
  aria-describedby="site-help">
<p id="site-help">
  Nhập đầy đủ địa chỉ, ví dụ https://example.org.
</p>
```

`aria-describedby` liên kết một đoạn hướng dẫn có ID với trường. Cách này tốt hơn việc chỉ ghi yêu cầu trong placeholder, vì hướng dẫn vẫn tồn tại khi người dùng đã nhập dữ liệu.

### 7.3. URL không đồng nghĩa một liên kết hiển thị

Một ô `type="url"` chỉ là nơi **nhập chuỗi URL**. Nó không biến nội dung đã nhập thành liên kết để truy cập ngay. Nếu người dùng cần mở một website, hãy sử dụng `<a href="...">` khi có URL đã được kiểm tra và mã hóa để đưa vào HTML một cách an toàn.

## 8. `type="tel"`: số điện thoại không có một định dạng toàn cầu

Trường điện thoại:

```html
<label for="contact-phone">Số điện thoại</label>
<input
  id="contact-phone"
  name="phone"
  type="tel"
  autocomplete="tel">
```

`type="tel"` cho trình duyệt biết đây là đầu vào liên quan đến số điện thoại. Trên nhiều thiết bị di động, trình duyệt có thể hiển thị **bàn phím thuận tiện cho số điện thoại**. Nhưng HTML **không định nghĩa một quy tắc hợp lệ chung** cho mọi số điện thoại trên thế giới.

Vì vậy, trình duyệt **không mặc định từ chối** một chuỗi chỉ vì nó không khớp định dạng số điện thoại của một quốc gia. Điều này khác `email` và `url` có kiểm tra cú pháp chuyên biệt.

### 8.1. Tại sao không nên dùng `type="number"` cho số điện thoại?

Điện thoại không phải đại lượng để cộng/trừ:

- Có thể có **số 0 ở đầu**, ví dụ trong nhiều kiểu quay số nội địa.
- Có thể có dấu `+` để biểu diễn mã quốc gia.
- Có thể có khoảng trắng, dấu ngoặc, dấu gạch nối hoặc phần mở rộng (`ext`) tùy hệ thống.
- Không cần nút tăng/giảm giá trị như một đại lượng số học.

Do đó, **`type="tel"`** phù hợp hơn `number`. Tránh ép người dùng vào một trường số khiến dữ liệu mất thông tin hoặc không nhập được dấu cần thiết.

### 8.2. `pattern` chỉ phù hợp khi yêu cầu cụ thể

Nếu một ứng dụng **thực sự chỉ chấp nhận chính xác 10 chữ số ASCII**, có thể dùng:

```html
<label for="internal-phone">Số điện thoại (10 chữ số)</label>
<input
  id="internal-phone"
  name="phone"
  type="tel"
  inputmode="numeric"
  pattern="[0-9]{10}"
  title="Nhập đúng 10 chữ số, không có khoảng trắng.">
```

Đây **chỉ là tình huống minh họa một quy tắc nghiệp vụ đã được xác định trước**, không phải chuẩn số điện thoại quốc tế hoặc khuyến nghị áp dụng cho mọi khách hàng. Quy tắc đó từ chối số quốc tế và nhiều cách nhập hợp lệ trong những bối cảnh khác.

Trong hệ thống phục vụ nhiều quốc gia, nên hỗ trợ mã quốc gia, mô tả cách nhập, kiểm tra/chuẩn hóa với thư viện phù hợp ở máy chủ và không tự đặt mẫu chỉ dựa vào số lượng chữ số mà người viết quen thuộc.

### 8.3. Hướng dẫn khi chấp nhận số quốc tế

```html
<label for="global-phone">Điện thoại liên hệ</label>
<input
  id="global-phone"
  name="phone"
  type="tel"
  autocomplete="tel"
  placeholder="+84 912 345 678"
  aria-describedby="phone-help">

<p id="phone-help">
  Có thể nhập mã quốc gia, ví dụ +84. Định dạng sẽ
  được kiểm tra khi gửi.
</p>
```

Giá trị trên chỉ là **ví dụ định dạng**, không khẳng định số đang hoạt động. Máy chủ phải có quy tắc xử lý, thông báo lỗi cụ thể và không lưu hoặc hiển thị số cá nhân ngoài mục đích được phép.

## 9. Các ràng buộc HTML được dùng cho năm kiểu nhập

Một trường có thể dùng các thuộc tính hỗ trợ kiểm tra:

| Thuộc tính | Vai trò | Điều cần chú ý |
| --- | --- | --- |
| `required` | Bắt buộc người dùng cung cấp giá trị | Không xác minh nội dung là thật; form có thể bỏ qua trình duyệt |
| `minlength` | Độ dài tối thiểu | Dùng cho chuỗi; độ dài được quy định theo đơn vị mã UTF-16 |
| `maxlength` | Độ dài tối đa | Dùng cho chuỗi; không phải giới hạn số chữ số trong mọi ngữ cảnh |
| `pattern` | Yêu cầu giá trị không rỗng khớp biểu thức chính quy | Cần phù hợp nghiệp vụ; không nhầm với kiểm tra dữ liệu ngoài đời |
| `readonly` | Người dùng không sửa trực tiếp, nhưng điều khiển có thể nhận focus và được gửi | Không dùng để bảo mật hay làm bằng chứng giá trị đáng tin |
| `disabled` | Vô hiệu hóa tương tác và thông thường không gửi giá trị | Khác `readonly`; cần cung cấp thông tin ở nơi khác nếu cần |
| `autocomplete` | Gợi ý loại dữ liệu để trình duyệt tự điền | Không đồng nghĩa tự động xác minh |
| `inputmode` | Gợi ý bàn phím nhập liệu | Không đổi `type` hay tạo kiểm tra cú pháp |
| `placeholder` | Gợi ý ví dụ ngắn trong trường | Không thay `label` |
| `size` | Gợi ý chiều rộng hiển thị dựa trên số ký tự | Không phải giới hạn độ dài giá trị |

### 9.1. `required` và chuỗi rỗng

```html
<input type="text" name="project" required>
```

Nếu người dùng chưa nhập gì, trình duyệt có thể ngăn gửi form vì trường thiếu giá trị. Tuy nhiên, `required` không thay cho chính sách “phải có nội dung ý nghĩa” nếu chuỗi toàn dấu cách bị xem là không hợp lệ trong nghiệp vụ.

Với `type="email"` hoặc `type="url"`, một trường **không `required`** có thể để trống mà không bị lỗi chỉ vì không nhập email/URL. Khi nhập một giá trị không rỗng, kiểm tra định dạng vẫn có thể áp dụng.

### 9.2. `minlength` và `maxlength`

```html
<label for="short-title">Tiêu đề (3 đến 80 đơn vị mã)</label>
<input
  id="short-title"
  name="title"
  type="text"
  minlength="3"
  maxlength="80"
  required>
```

Trong HTML, độ dài được tính bằng **đơn vị mã UTF-16**. Với một số emoji hoặc ký tự ngoài mặt phẳng đa ngôn ngữ cơ bản, số đơn vị mã có thể lớn hơn số ký tự mà người dùng cảm nhận. Vì thế các giới hạn ký tự cần được chọn phù hợp và kiểm tra bằng dữ liệu thật.

Ràng buộc độ dài của trình duyệt cũng có những quy tắc về thời điểm đánh giá và cách giá trị được chỉnh sửa; đừng xem nó như một bộ lọc tuyệt đối cho dữ liệu mà máy chủ nhận được.

### 9.3. `pattern` không phải thông báo lỗi

Ví dụ:

```html
<label for="course-code">Mã khóa học (3 chữ cái và 3 chữ số)</label>
<input
  id="course-code"
  name="course_code"
  type="text"
  pattern="[A-Z]{3}[0-9]{3}"
  aria-describedby="code-help">
<p id="code-help">
  Ví dụ: WEB001. Chỉ dùng chữ cái viết hoa A–Z và chữ số 0–9.
</p>
```

`pattern` được diễn giải theo cú pháp biểu thức chính quy của HTML với chế độ hiện hành (các trình duyệt hiện đại dùng các quy tắc Unicode của cờ `v`). Một giá trị phải khớp **toàn bộ mẫu**, không chỉ chứa một đoạn con khớp. Nếu trường rỗng và không có `required`, `pattern` không tự làm trường trở thành bắt buộc.

Ví dụ này hợp lý nếu **định dạng mã do hệ thống tự định nghĩa**. Không nên áp đặt một `pattern` như vậy cho họ tên, email hay số điện thoại toàn cầu. Quan trọng hơn, cần mô tả lỗi dễ hiểu; chuỗi regex không tự cung cấp thông điệp trợ giúp cho người học.

### 9.4. Tránh đặt luật xác thực chỉ ở phía trình duyệt

Người dùng có thể gửi yêu cầu trực tiếp tới máy chủ mà không sử dụng form HTML, thay đổi thuộc tính trong DevTools hoặc dùng một thiết bị không thực hiện kiểm tra ràng buộc như mong đợi. **Mọi điều kiện về dữ liệu, quyền truy cập và an toàn phải được kiểm tra lại phía máy chủ**.

Ví dụ máy chủ phải xác minh mã khóa học thuộc danh sách được phép; kiểm tra có được phép mời email khác; giới hạn độ dài và nội dung trước khi lưu; chuẩn hóa URL/điện thoại theo quy tắc hệ thống. `required` hay `pattern` chỉ hỗ trợ trải nghiệm ban đầu.

## 10. Bàn phím di động: `type`, `inputmode` và `enterkeyhint`

Ba thuộc tính/khái niệm liên quan nhưng khác nhau:

- **`type`**: mô tả loại điều khiển và có thể mang hành vi kiểm tra cú pháp riêng.
- **`inputmode`**: *gợi ý* bố cục bàn phím ảo phù hợp với loại ký tự cần nhập.
- **`enterkeyhint`**: *gợi ý* nhãn/hành động của phím Enter trên bàn phím ảo, chẳng hạn `search`, `next` hoặc `done`.

Ví dụ:

```html
<label for="keywords">Từ khóa</label>
<input
  id="keywords"
  name="q"
  type="search"
  inputmode="search"
  enterkeyhint="search">
```

`inputmode="search"` và `enterkeyhint="search"` có thể giúp bàn phím di động hiển thị phím tìm kiếm phù hợp, **nhưng trình duyệt/hệ điều hành có thể bỏ qua gợi ý**. Chúng không tự điều hướng hay tạo kết quả tìm kiếm.

Ví dụ một trường text yêu cầu số mã gồm chữ số nhưng vẫn là **mã định danh**, không phải số lượng:

```html
<label for="numeric-code">Mã tra cứu gồm 6 chữ số</label>
<input
  id="numeric-code"
  name="code"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  autocomplete="off">
```

Vẫn dùng `type="text"` để giữ những số 0 ở đầu nếu có; `inputmode="numeric"` chỉ giúp nhập thuận tiện hơn và **không bảo đảm thiết bị không cho nhập ký tự khác**. `pattern` là ràng buộc cú pháp bổ sung, máy chủ vẫn cần kiểm tra.

### `autocomplete` nên chọn theo dữ liệu

Ví dụ các token thường gặp:

| Dữ liệu | Gợi ý `autocomplete` |
| --- | --- |
| Họ tên đầy đủ | `name` |
| Địa chỉ email | `email` |
| Số điện thoại | `tel` |
| Địa chỉ website của người dùng | `url` |
| Thông tin không nên đề xuất tự điền | Có thể cân nhắc `off`, nhưng trình duyệt vẫn có chính sách riêng |

Không dùng `autocomplete="email"` cho trường tìm kiếm chỉ vì người dùng thường gõ tên email vào đó. Với biểu mẫu liên hệ, đặt token đúng giúp người dùng giảm công nhập lặp lại, đặc biệt trên thiết bị di động.

## 11. Hướng dẫn, báo lỗi và khả năng tiếp cận

Một trường có `label` không đồng nghĩa toàn bộ trải nghiệm đã dễ tiếp cận. Người dùng còn cần biết **định dạng mong đợi**, **trường nào bắt buộc**, và **cách sửa khi giá trị không hợp lệ**.

### 11.1. Kết hợp nhãn, hướng dẫn và lỗi

Ví dụ:

```html
<div>
  <label for="website">Địa chỉ website (không bắt buộc)</label>
  <input
    id="website"
    name="website"
    type="url"
    placeholder="https://example.com"
    aria-describedby="website-hint">
  <p id="website-hint">
    Nhập URL đầy đủ bắt đầu bằng https:// nếu có website.
  </p>
</div>
```

`aria-describedby` giúp liên kết đoạn hướng dẫn với trường khi công nghệ hỗ trợ có hỗ trợ. Đoạn hướng dẫn **hiển thị thật trong `body`**, không chỉ là thông tin trong tooltip hoặc placeholder.

Khi có lỗi, một phương án có thể là:

```html
<div>
  <label for="email-error-example">Email liên hệ</label>
  <input
    id="email-error-example"
    name="email"
    type="email"
    value="khong-phai-email"
    required
    aria-invalid="true"
    aria-describedby="email-error-text">
  <p id="email-error-text">
    Email chưa đúng định dạng. Hãy nhập ví dụ như an@example.com.
  </p>
</div>
```

Đây là **trạng thái minh họa sau khi đã xác định có lỗi**, không phải trạng thái mặc định mà mọi trường nên có. Khi người dùng sửa đúng, giao diện cần cập nhật hoặc bỏ `aria-invalid="true"` và thông báo lỗi không còn áp dụng. Đừng gắn `aria-invalid="true"` cho tất cả các trường chỉ vì chúng có `required`.

### 11.2. Phân biệt `:invalid` với việc hiển thị lỗi ngay khi tải

CSS có thể chọn các trường không hợp lệ:

```css
input:invalid {
  border-color: #b00020;
}
```

Nhưng nếu dùng ngay khi trang mới tải, những trường bắt buộc còn rỗng có thể hiện viền lỗi trước khi người dùng thử nhập. Điều đó đôi khi làm trải nghiệm căng thẳng hoặc khó hiểu.

Bạn có thể thiết kế cách hiển thị sau khi người dùng tương tác/gửi, sử dụng `:user-invalid` khi hỗ trợ phù hợp hoặc cơ chế kiểm soát trạng thái của ứng dụng. Dù dùng cách nào, cần có **thông báo lỗi bằng văn bản** và dấu hiệu không chỉ dựa vào màu đỏ.

### 11.3. Không nên xóa dấu focus

```css
input:focus-visible {
  outline: 3px solid #0b57d0;
  outline-offset: 2px;
}
```

Dấu focus giúp người dùng biết đang nhập vào trường nào. Tránh `outline: none` nếu không có giải pháp tương đương rõ ràng. Kiểm tra cả trạng thái lỗi, trạng thái hover và khả năng phóng to màn hình.

### 11.4. Đừng dùng ARIA để sửa một thiếu sót có thể giải quyết bằng HTML

Thay vì:

```html
<div class="fake-input" role="textbox" contenteditable="true"></div>
```

hãy ưu tiên `<input type="text">` có `label` và `name` nếu yêu cầu thực sự chỉ là nhập văn bản một dòng. Phần tử HTML chuẩn đã có nhiều hành vi bàn phím, chỉnh sửa văn bản, tham gia form và hỗ trợ công nghệ trợ năng. Tái tạo bằng `div` cần rất nhiều xử lý và dễ bỏ sót.

## 12. Biểu mẫu hoàn chỉnh: tìm kiếm và liên hệ

Tình huống: một trang học HTML có thanh tìm bài học và form để người học gửi thông tin liên hệ. Hai form có **mục đích khác nhau**, nên không cần dồn tất cả trường vào cùng một form.

### 12.1. Mẫu HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm bài và liên hệ | WEB_HTML</title>
  <meta
    name="description"
    content="Tìm bài học và gửi thông tin liên hệ trên trang WEB_HTML.">
  <style>
    body {
      max-width: 52rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    .field {
      margin-block: 1rem;
    }

    .field label {
      display: block;
      font-weight: 600;
      margin-block-end: 0.25rem;
    }

    .field input {
      display: block;
      width: 100%;
      max-width: 100%;
      box-sizing: border-box;
      padding: 0.65rem;
      font: inherit;
    }

    .field input:focus-visible {
      outline: 3px solid #0b57d0;
      outline-offset: 2px;
    }

    .hint {
      margin-block: 0.25rem 0;
      font-size: 0.9rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Tìm bài học và liên hệ</h1>

    <section aria-labelledby="search-title">
      <h2 id="search-title">Tìm bài học</h2>

      <form action="/tim-kiem" method="get" role="search">
        <div class="field">
          <label for="lesson-query">Từ khóa tìm kiếm</label>
          <input
            id="lesson-query"
            name="q"
            type="search"
            enterkeyhint="search"
            placeholder="Ví dụ: liên kết HTML">
        </div>
        <button type="submit">Tìm bài</button>
      </form>
    </section>

    <section aria-labelledby="contact-title">
      <h2 id="contact-title">Gửi thông tin liên hệ</h2>
      <p>Các trường có ghi “bắt buộc” cần được điền.</p>

      <form action="/lien-he" method="post">
        <div class="field">
          <label for="contact-name">Họ tên (bắt buộc)</label>
          <input
            id="contact-name"
            name="full_name"
            type="text"
            autocomplete="name"
            required
            maxlength="100">
        </div>

        <div class="field">
          <label for="contact-email">Email (bắt buộc)</label>
          <input
            id="contact-email"
            name="email"
            type="email"
            autocomplete="email"
            required
            maxlength="254">
        </div>

        <div class="field">
          <label for="contact-url">Website (không bắt buộc)</label>
          <input
            id="contact-url"
            name="website"
            type="url"
            autocomplete="url"
            placeholder="https://example.com"
            aria-describedby="url-instruction">
          <p class="hint" id="url-instruction">
            Nếu có website, nhập đường dẫn đầy đủ với https://.
          </p>
        </div>

        <div class="field">
          <label for="contact-phone">
            Số điện thoại (không bắt buộc)
          </label>
          <input
            id="contact-phone"
            name="phone"
            type="tel"
            autocomplete="tel"
            aria-describedby="phone-instruction">
          <p class="hint" id="phone-instruction">
            Có thể nhập mã quốc gia, ví dụ +84.
          </p>
        </div>

        <button type="submit">Gửi liên hệ</button>
      </form>
    </section>
  </main>
</body>
</html>
```

### 12.2. Lý do chọn các kiểu

- **Từ khóa** dùng `search`, trong form có vai trò tìm kiếm.
- **Họ tên** dùng `text` vì đó là chuỗi tên, không phải email, URL hoặc điện thoại.
- **Email** dùng `email`, có `required` và gợi ý tự động điền.
- **Website** dùng `url` nhưng là trường tùy chọn.
- **Điện thoại** dùng `tel`, không gắn mẫu chỉ chấp nhận một quốc gia nếu chưa có chính sách cụ thể.
- Các trường đều có `label` liên kết với `id`; `name` riêng để máy chủ nhận dữ liệu.
- Hai form có `action` và `method` thích hợp với mục đích minh họa.

**Giới hạn của ví dụ:** các endpoint `/tim-kiem` và `/lien-he` phải được triển khai ở máy chủ. Form `POST` cũng cần thiết kế bảo vệ yêu cầu phù hợp (chẳng hạn chống gửi giả mạo hoặc lạm dụng theo kiến trúc ứng dụng), không tự an toàn chỉ nhờ dùng `POST`. Không đưa dữ liệu cá nhân thật vào bản demo không rõ nơi lưu hoặc xử lý.

### 12.3. Khi CSS hoặc JavaScript không hoạt động

Vì nhãn, trường nhập, nút gửi và hướng dẫn đều nằm trong HTML:

- Nếu CSS không tải, người dùng vẫn có thể nhìn thấy nhãn và nhập dữ liệu theo trình tự tài liệu.
- Không có JavaScript tùy chỉnh mà các form vẫn **có khả năng gửi yêu cầu** tới endpoint qua hành vi trình duyệt.
- Trình duyệt vẫn có thể áp dụng kiểm tra ràng buộc HTML như `required` và `type="email"`, dù giao diện thông báo khác nhau.
- Nếu dịch vụ máy chủ không hoạt động, HTML không thể tự hoàn tất việc gửi; trang cần có thông báo lỗi và phương án liên hệ/tra cứu phù hợp do ứng dụng cung cấp.

**Progressive enhancement:** phần cốt lõi hoạt động nhờ HTML và máy chủ; JavaScript, nếu có, chỉ thêm gợi ý nâng cao, kiểm tra tức thời hoặc tự động hoàn thành mà không biến các form thành những ô nhập không có đích gửi.

## 13. Kiểm tra tính hợp lệ bằng DOM và trình duyệt

### 13.1. Xem giá trị và trạng thái hợp lệ trong Console

Với trang có trường email:

```html
<label for="demo-email">Email thử nghiệm</label>
<input id="demo-email" name="email" type="email" required>
```

Có thể kiểm tra:

```js
const emailField = document.querySelector("#demo-email");

if (emailField) {
  console.log("Kiểu:", emailField.type);
  console.log("Giá trị:", emailField.value);
  console.log("Có hợp lệ:", emailField.checkValidity());
  console.log("Trạng thái:", {
    valueMissing: emailField.validity.valueMissing,
    typeMismatch: emailField.validity.typeMismatch,
    patternMismatch: emailField.validity.patternMismatch,
    tooShort: emailField.validity.tooShort,
    tooLong: emailField.validity.tooLong
  });
}
```

Những trạng thái đáng biết:

| Trạng thái | Khi có thể xảy ra |
| --- | --- |
| `valueMissing` | Trường bắt buộc còn rỗng theo quy tắc kiểu và thuộc tính |
| `typeMismatch` | Giá trị không rỗng sai cú pháp chuyên biệt của `email` hoặc `url` |
| `patternMismatch` | Giá trị không rỗng không khớp `pattern` đã khai báo |
| `tooShort` | Giá trị không đáp ứng `minlength` trong trường hợp ràng buộc độ dài được đánh giá |
| `tooLong` | Giá trị vượt `maxlength` trong trường hợp ràng buộc độ dài được đánh giá |

`checkValidity()` cho kết quả boolean theo **Constraint Validation API**. Nó có thể phát sự kiện `invalid` trên điều khiển không hợp lệ và không tự làm nhiệm vụ lưu/kiểm tra dữ liệu ở máy chủ.

### 13.2. `reportValidity()` và `setCustomValidity()`

Nếu cần gọi kiểm tra theo hành động người dùng:

```js
const form = document.querySelector("#demo-form");

if (form) {
  form.reportValidity();
}
```

`reportValidity()` kiểm tra và có thể yêu cầu trình duyệt hiển thị thông báo. `setCustomValidity()` cho phép ứng dụng đặt lỗi tùy chỉnh:

```js
const field = document.querySelector("#demo-email");

if (field) {
  field.setCustomValidity("Hãy nhập địa chỉ email liên hệ.");
  // Khi vấn đề đã được giải quyết:
  field.setCustomValidity("");
}
```

Nếu quên xóa thông báo tùy chỉnh bằng chuỗi rỗng, trường có thể **vẫn bị coi là không hợp lệ** dù giá trị đã được sửa. Không nên đặt lỗi cố định từ khi trang tải mà chưa có điều kiện tương ứng.

Đối với bài học nền tảng, hãy ưu tiên thuộc tính HTML và thông báo lỗi có nội dung rõ ràng trước khi tạo một hệ kiểm tra riêng bằng JavaScript.

### 13.3. Không nhầm kiểm tra trình duyệt với phản hồi máy chủ

Ví dụ email có thể vượt qua `checkValidity()` nhưng máy chủ từ chối vì địa chỉ đã đăng ký, không được phép hoặc không thể nhận thư. Trong trường hợp đó, ứng dụng phải đưa ra thông điệp **có thể hiểu, được gắn với trường thích hợp**, không mặc định đổ lỗi cho cú pháp email.

Tương tự, một `url` có thể hợp lệ cú pháp nhưng bị từ chối do scheme không được phép, và số điện thoại có thể trông hợp lý nhưng không thuộc quốc gia mà ứng dụng chấp nhận.

## 14. Kiểm tra bằng bàn phím, thiết bị di động và khi tài nguyên lỗi

### 14.1. Bàn phím và thứ tự focus

Hãy thử:

1. Mở trang và dùng **Tab** để đi qua từng trường nhập.
2. Kiểm tra nhãn/trợ giúp có rõ nghĩa và điểm focus có thấy được không.
3. Dùng **Shift+Tab** quay lại, không có điểm nào bị bỏ qua không mong muốn.
4. Thử nhập dữ liệu sai định dạng rồi gửi bằng nút `submit` hoặc phím Enter khi phù hợp; xem trình duyệt xử lý ra sao.
5. Đọc và sửa thông báo lỗi; trường có nhận focus hoặc được chỉ dẫn rõ để người dùng quay lại không?

Việc nhấn Enter trong form có thể kích hoạt hành vi gửi ngầm theo quy tắc HTML và cấu trúc form; nó không phải một cách gửi đồng nhất trong mọi trường hợp. Luôn có **nút submit thật** nếu nhiệm vụ cần gửi.

### 14.2. Bàn phím trên điện thoại

Kiểm tra ít nhất:

- `email` có kiểu bàn phím nhập địa chỉ thuận tiện không?
- `url` có gợi ý ký tự và phím phù hợp không?
- `tel` có bố cục số điện thoại không, và người dùng có nhập được dấu `+` hoặc phần mở rộng khi cần không?
- `search` có phím “Tìm” hoặc cách thực hiện truy vấn dễ nhận biết không?
- Thuộc tính `inputmode` hoặc `enterkeyhint` có bị hệ điều hành bỏ qua không? Nếu có, **form vẫn phải dùng được**.

Đừng giả định một ảnh chụp bàn phím của một thiết bị đại diện cho mọi máy.

### 14.3. Khi không tải CSS hoặc JavaScript

Thử vô hiệu hóa CSS hoặc JavaScript trong điều kiện kiểm thử:

- Mọi trường còn có **nhãn văn bản thật** không?
- Các trường bắt buộc có được giải thích ngoài màu sắc/biểu tượng không?
- Nút gửi vẫn gửi yêu cầu đến endpoint khi máy chủ hoạt động không?
- Nếu tính năng tự động điền, gợi ý hoặc định dạng số điện thoại chỉ đến từ script, người dùng có biết cách nhập thủ công không?
- Sau khi máy chủ từ chối dữ liệu, trang có thể hiển thị lại form, các giá trị an toàn được giữ và thông báo lỗi có ý nghĩa không?

Đây là cách kiểm tra độ bền của HTML, không chỉ kiểm tra một thuộc tính `type` đơn lẻ.

## 15. Những ngộ nhận cần tránh

**“`text`, `email` và `tel` đều là ô một dòng nên dùng loại nào cũng được.”** Không. Kiểu khác nhau mang ý nghĩa dữ liệu khác nhau và có thể đổi trải nghiệm nhập trên di động, kiểm tra cú pháp và tính trợ năng.

**“`type="email"` bảo đảm hộp thư tồn tại.”** Không. Nó chỉ giúp kiểm tra cú pháp theo HTML; xác minh quyền sở hữu là quy trình riêng.

**“`type="tel"` sẽ tự biết số điện thoại Việt Nam hợp lệ.”** Không. HTML không tích hợp quy tắc số điện thoại cho tất cả quốc gia. Cần chính sách và kiểm tra phía máy chủ.

**“`type="url"` chỉ nhận website an toàn.”** Không. Kiểm tra cú pháp không thay việc kiểm tra scheme, khả năng truy cập hoặc chính sách sử dụng URL.

**“`placeholder` đã là nhãn.”** Không. Dùng `label` để đặt tên điều khiển, placeholder chỉ là ví dụ hoặc lời nhắc ngắn.

**“Có `id` thì chắc chắn máy chủ nhận được dữ liệu.”** Không. `name` quyết định khóa dữ liệu khi gửi form; `id` chủ yếu dùng trong tài liệu và tham chiếu nhãn.

**“Có `pattern` là không cần kiểm tra máy chủ.”** Không. Ràng buộc phía trình duyệt có thể bị bỏ qua hoặc chỉnh sửa; máy chủ phải kiểm tra lại.

**“Bắt buộc dùng JavaScript để kiểm tra `required`.”** Không. Trình duyệt có cơ chế kiểm tra ràng buộc HTML; JavaScript chỉ cần khi có xử lý bổ sung.

**“`inputmode="numeric"` biến trường text thành số.”** Không. Nó là gợi ý bàn phím ảo, không đổi kiểu dữ liệu, giới hạn ký tự hoặc quy tắc hợp lệ.

**“`defaultValue` trong DOM sẽ luôn bằng giá trị người dùng đang nhập.”** Không. Thuộc tính `value` trong HTML thường biểu thị giá trị mặc định, còn `input.value` phản ánh giá trị hiện tại của điều khiển; chúng có thể khác sau khi người dùng chỉnh sửa.

**“`disabled` và `readonly` giống nhau.”** Không. `disabled` thường không focus và không gửi giá trị; `readonly` ở kiểu hỗ trợ có thể focus và được gửi. Không dùng cả hai để tạo cơ chế bảo mật.

## 16. Bài tập thực hành

### Bài 1: Chọn đúng kiểu nhập

Cho năm dữ liệu sau:

1. Họ tên đầy đủ.
2. Từ khóa tìm bài học trong website.
3. Email để nhận thông báo.
4. Trang portfolio của người dùng.
5. Số điện thoại liên hệ có thể có mã quốc gia.

Chọn `type` phù hợp và giải thích một hành vi quan trọng của mỗi loại.

### Bài 2: Phát hiện lỗi nhãn và khóa dữ liệu

Cho mã:

```html
<form action="/contact" method="post">
  <input id="email" type="email" placeholder="Email">
  <button type="submit">Gửi</button>
</form>
```

Chỉ ra ít nhất hai điểm chưa tốt và sửa để người dùng hiểu trường, còn máy chủ có thể nhận giá trị dưới khóa `email`.

### Bài 3: Tìm kiếm không cần JavaScript

Viết form tìm kiếm gửi `GET` đến `/search` với khóa `q`. Trường phải có nhãn “Tìm bài học”, dùng `type="search"`, có nút gửi và đặt tên vùng tìm kiếm khi phù hợp. Giải thích vì sao form không tự tìm thấy dữ liệu nếu máy chủ chưa triển khai endpoint.

### Bài 4: Email tùy chọn và email bắt buộc

Viết hai trường `type="email"` khác nhau: một cho email liên hệ **bắt buộc**, một cho email phụ **tùy chọn**. Giải thích kết quả mong đợi khi để trống từng trường và khi nhập một chuỗi không phải email.

### Bài 5: URL và số điện thoại

Một form yêu cầu website và điện thoại. Nhóm phát triển đề nghị:

```html
<input type="text" name="website" placeholder="Website">
<input type="number" name="phone" placeholder="Điện thoại">
```

Hãy thay bằng kiểu phù hợp, thêm nhãn và nêu vì sao số điện thoại không nên dùng `number`.

### Bài 6: Ràng buộc mã và nhãn trợ giúp

Ứng dụng có mã tra cứu gồm **đúng 6 chữ số ASCII**, có thể bắt đầu bằng `0`. Viết điều khiển phù hợp với `inputmode` và `pattern`, có nhãn và văn bản hướng dẫn. Giải thích vì sao không dùng `type="number"` và vì sao kiểm tra phía máy chủ vẫn cần.

### Bài 7: Phân tích trạng thái hợp lệ

Trường:

```html
<label for="url">Website</label>
<input id="url" name="website" type="url">
```

Đánh giá sơ bộ các giá trị: rỗng, `https://example.org`, `example.org`. Vì sao “định dạng hợp lệ” vẫn không xác nhận website tồn tại hay được phép sử dụng?

### Bài 8: Khả năng tiếp cận và chịu lỗi

Một form chỉ được dựng bằng JavaScript sau khi tải trang; mọi trường chỉ có placeholder, nút gửi là `<div onclick>`, còn thông báo lỗi chỉ đổi viền đỏ. Hãy nêu ít nhất bốn cải tiến để form dùng được bằng bàn phím, trình đọc màn hình và khi script lỗi.

## 17. Đáp án tham khảo

### Đáp án bài 1

1. `text` cho họ tên: văn bản không có định dạng chuyên biệt.
2. `search` cho từ khóa: giao diện và ngữ nghĩa tìm kiếm.
3. `email` cho địa chỉ email: có kiểm tra cú pháp cơ bản.
4. `url` cho website: có kiểm tra cú pháp URL.
5. `tel` cho số điện thoại: hỗ trợ bàn phím phù hợp, không kiểm tra định dạng toàn cầu.

### Đáp án bài 2

```html
<form action="/contact" method="post">
  <label for="email">Địa chỉ email</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>
  <button type="submit">Gửi</button>
</form>
```

Mã ban đầu thiếu `name` nên giá trị không có khóa cần gửi, đồng thời không có `label` nên tên trường không đủ rõ với người dùng/công nghệ hỗ trợ. `required` là lựa chọn minh họa nếu ứng dụng thực sự yêu cầu email.

### Đáp án bài 3

```html
<form action="/search" method="get" role="search">
  <label for="search-query">Tìm bài học</label>
  <input id="search-query" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
```

Khi gửi, trình duyệt có thể tạo URL mang khóa `q`. Nhưng để trả kết quả, máy chủ `/search` phải đọc tham số, thực hiện truy vấn và tạo phản hồi. HTML không tự tìm trong cơ sở dữ liệu.

### Đáp án bài 4

```html
<label for="primary-email">Email liên hệ (bắt buộc)</label>
<input id="primary-email" name="primary_email"
       type="email" required>

<label for="secondary-email">Email phụ (không bắt buộc)</label>
<input id="secondary-email" name="secondary_email"
       type="email">
```

Trường đầu để trống thì thiếu giá trị bắt buộc; trường thứ hai được phép rỗng. Nếu nhập chuỗi không đúng cú pháp email, mỗi trường đều có thể bị đánh giá `typeMismatch`. Cả hai vẫn cần kiểm tra máy chủ.

### Đáp án bài 5

```html
<label for="website">Website</label>
<input id="website" name="website" type="url"
       placeholder="https://example.org">

<label for="phone">Điện thoại liên hệ</label>
<input id="phone" name="phone" type="tel"
       autocomplete="tel">
```

URL và điện thoại có kiểu HTML phù hợp. Điện thoại là chuỗi định danh có thể có dấu `+` hoặc số 0 đầu, không phải đại lượng số học nên không dùng `number`.

### Đáp án bài 6

```html
<label for="lookup-code">Mã tra cứu (6 chữ số)</label>
<input
  id="lookup-code"
  name="lookup_code"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  maxlength="6"
  required
  aria-describedby="lookup-help">
<p id="lookup-help">Ví dụ: 001234.</p>
```

`text` giữ nguyên các số 0 đầu; `inputmode="numeric"` gợi ý bàn phím số; `pattern` yêu cầu toàn giá trị khớp sáu chữ số ASCII. Máy chủ phải kiểm tra dữ liệu nhận được và tra cứu mã theo nghiệp vụ, không chỉ dựa vào thuộc tính HTML.

### Đáp án bài 7

- Giá trị rỗng: hợp lệ về yêu cầu độ trống vì trường không có `required`.
- `https://example.org`: ví dụ URL tuyệt đối có cú pháp hợp lệ.
- `example.org`: thiếu scheme, thường không đáp ứng yêu cầu của `type="url"`.

Trình duyệt không xác nhận DNS, khả năng truy cập máy chủ hay chính sách của ứng dụng. Đây là các kiểm tra khác.

### Đáp án bài 8

- Có HTML cơ bản gồm `form`, `label`, `input`, `button type="submit"` trước khi script chạy khi kiến trúc cho phép.
- Thêm `id`/`for` cho nhãn và `name` cho dữ liệu gửi.
- Dùng nút HTML thật thay `div onclick` để có hành vi bàn phím chuẩn.
- Thông báo lỗi bằng văn bản, liên kết với trường qua `aria-describedby` và đặt `aria-invalid` khi đã có lỗi.
- Giữ dấu focus rõ, kiểm tra Tab/Shift+Tab và Enter.
- Máy chủ xử lý `action`, phản hồi lỗi có thể đọc, không phụ thuộc duy nhất vào kiểm tra client-side.
- Chọn đúng kiểu `email`, `url`, `tel` theo dữ liệu thay vì dùng `text` cho tất cả.

## 18. Checklist trước khi hoàn thành biểu mẫu

1. **Đúng `type`:** dữ liệu là text, search, email, URL hay số điện thoại?
2. **Nhãn:** mỗi trường có `label` rõ ràng, không chỉ có placeholder?
3. **Gắn kết:** `for` khớp `id`; ID có duy nhất không?
4. **Dữ liệu gửi:** trường cần gửi có `name` đúng khóa mà máy chủ mong đợi?
5. **Bắt buộc:** `required` chỉ áp dụng khi người dùng thực sự phải nhập?
6. **Định dạng:** `email`/`url` tận dụng kiểm tra cú pháp phù hợp; `tel` không bị ép vào mẫu quốc gia tùy tiện?
7. **Hướng dẫn:** định dạng và ví dụ có được giải thích bằng văn bản không biến mất sau khi nhập?
8. **Di động:** bàn phím ảo và gợi ý `autocomplete`/`inputmode` có phù hợp không?
9. **Ràng buộc:** `minlength`, `maxlength` và `pattern` dựa trên nhu cầu thực, không vô tình loại dữ liệu hợp lệ?
10. **Lỗi:** thông báo giúp sửa, không chỉ dùng màu hoặc tooltip; trạng thái `aria-invalid` có được cập nhật?
11. **Focus:** trường/nút có thể dùng Tab, Shift+Tab và có dấu focus nhìn thấy?
12. **Gửi form:** `action` và `method` có phù hợp, nút gửi là `button type="submit"` thật?
13. **Máy chủ:** tất cả dữ liệu có được kiểm tra, chuẩn hóa và xử lý an toàn ở phía máy chủ?
14. **Chịu lỗi:** nếu CSS/JavaScript không tải, nhãn, trường và hành vi gửi cơ bản vẫn có ích?
15. **Kiểm thử:** đã thử dữ liệu rỗng, sai định dạng, đúng định dạng, màn hình nhỏ và trình đọc màn hình khi có điều kiện?

**Ghi nhớ:** `text`, `search`, `email`, `url` và `tel` không chỉ khác nhau ở bàn phím hay kiểu hiển thị. Chúng diễn đạt **ý nghĩa của dữ liệu người dùng nhập**. Khi kết hợp đúng `type` với `label`, `name`, hướng dẫn dễ hiểu, ràng buộc hợp lý và xử lý phía máy chủ, biểu mẫu trở nên rõ ràng và dễ tiếp cận hơn. Nếu phần nâng cao tải chậm hoặc lỗi, HTML có ngữ nghĩa vẫn cung cấp đường nhập và gửi dữ liệu cơ bản để người dùng tiếp tục nhiệm vụ.
