# Xây dựng biểu mẫu đăng ký có nhãn, hướng dẫn và thông báo lỗi

Một trang giới thiệu khóa học HTML có thể hiển thị đầy đủ tiêu đề, mục lục và hình minh họa nhưng người học vẫn không đăng ký được: họ không biết ô nào bắt buộc, hai nút radio “Có/Không” không có câu hỏi chung, lỗi chỉ được đánh dấu bằng màu đỏ và sau khi gửi biểu mẫu mạng bị ngắt, trang lại thông báo “Đăng ký thành công”. Đó là những lỗi vừa ảnh hưởng **ngữ nghĩa HTML**, vừa ảnh hưởng **khả năng tiếp cận** và **độ tin cậy của trải nghiệm**.

Trong bài thực hành thuộc chương **Mẫu trang và thực hành**, bạn sẽ xây dựng **một biểu mẫu đăng ký nhận tài liệu WEB_HTML** với HTML làm nền tảng. Form có nhãn nhìn thấy, hướng dẫn nhập, các ràng buộc cơ bản, nhóm lựa chọn và một mẫu phản hồi lỗi rõ ràng. CSS và JavaScript có thể làm giao diện thuận tiện hơn, nhưng **không phải điều kiện duy nhất để người học gửi yêu cầu**.

Mục tiêu của module **WEB_HTML** là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn có thể dùng khi tải chậm hoặc gặp lỗi. Vì vậy, sản phẩm ở bài này phải giữ được đường gửi form bằng HTML gốc, thông tin lỗi phải xuất hiện bằng chữ, và **chỉ máy chủ mới có quyền xác nhận kết quả xử lý đăng ký**.

**Lưu ý về ví dụ:** Các URL như `/dang-ky-tai-lieu` và địa chỉ `example.org` trong bài là **endpoint minh họa**, không phải dịch vụ đang chạy. Để triển khai thật, phải có máy chủ nhận POST, kiểm tra dữ liệu, xử lý bảo mật và trả phản hồi phù hợp. Bài không giả định có dữ liệu thực hành riêng hay một hệ thống đăng ký đã tồn tại.

Sau bài học, bạn có thể:

1. Chuyển yêu cầu đăng ký thành bảng trường, ràng buộc và tiêu chí nghiệm thu.
2. Viết `<form>`, `<label>`, `<input>`, `<select>`, `<fieldset>`, `<legend>`, `<textarea>` và `<button>` đúng mục đích.
3. Phân biệt **tên truy cập** của trường với **hướng dẫn** và **thông báo lỗi**.
4. Áp dụng `required`, `type="email"`, `minlength`, `maxlength` và validation của trình duyệt mà không hiểu nhầm là bảo mật phía server.
5. Thiết kế trang trả về khi máy chủ phát hiện lỗi: giữ giá trị hợp lệ, tóm tắt lỗi, chỉ rõ lỗi từng trường và đặt quan hệ ARIA đúng.
6. Cải thiện trải nghiệm bằng JavaScript mà không chặn đường submit gốc.
7. Kiểm thử bàn phím, trình đọc màn hình, độ phóng to, mất CSS/JS và lỗi mạng.
8. Xác định kết quả **chưa gửi / đang gửi / đã nhận / đã xác nhận / lỗi** mà không thông báo thành công giả.

## 1. Đề bài dự án và phạm vi

Xây dựng trang **“Đăng ký nhận tài liệu học HTML”**. Người dùng cung cấp những thông tin giả định:

- **Họ và tên:** bắt buộc, không chỉ gồm khoảng trắng.
- **Email liên hệ:** bắt buộc, dùng định dạng email cơ bản.
- **Chủ đề quan tâm:** chọn **một** trong “Cấu trúc HTML”, “Biểu mẫu và kiểm tra dữ liệu”, “Khả năng tiếp cận”.
- **Hình thức nhận tài liệu:** chọn một trong “Email” và “Liên kết tải trên trang”; đây là trường chọn đơn, bắt buộc.
- **Ghi chú:** tùy chọn, giới hạn độ dài.
- **Đồng ý nhận thông tin về yêu cầu này:** một checkbox xác nhận theo lời mô tả cụ thể của biểu mẫu, bắt buộc trong ví dụ.

Khi submit, trình duyệt gửi form bằng `POST` tới endpoint giả định `/dang-ky-tai-lieu`. Máy chủ kiểm tra lại toàn bộ dữ liệu, có thể trả lỗi và hiển thị lại form. **Không có “đăng ký thành công” chỉ vì người dùng nhấn nút.**

Đây là dự án luyện **HTML và khả năng tiếp cận**, không phải hướng dẫn thu thập dữ liệu cá nhân không cần thiết. Khi làm sản phẩm thật, hãy áp dụng nguyên tắc **tối thiểu hóa dữ liệu**, giải thích mục đích sử dụng và tuân thủ quy định liên quan theo ngữ cảnh triển khai.

## 2. Tiêu chí nghiệm thu trước khi viết code

| Tiêu chí | Cách kiểm chứng | Tình huống thất bại cần tránh |
| --- | --- | --- |
| Có một `h1` nêu mục đích trang | Đọc heading list hoặc xem DOM | Chỉ có logo ảnh, không có tiêu đề thật |
| Mỗi control có nhãn rõ | Dùng bàn phím, click nhãn, Accessibility pane | Chỉ có placeholder |
| Nhóm radio có câu hỏi chung | Kiểm tra `fieldset/legend` | Chỉ nghe “Email”, “Liên kết” không biết đang chọn gì |
| Hướng dẫn được liên kết | Kiểm tra `aria-describedby` | Hướng dẫn chỉ là chữ đứng xa input |
| Trường bắt buộc được đánh dấu | Kiểm tra `required` và chữ giải thích | Chỉ đổi màu viền thành đỏ |
| Lỗi có văn bản cụ thể | Test input trống, email sai, thiếu lựa chọn | Chỉ hiện icon chấm than |
| Lỗi server gắn với trường | Kiểm tra `aria-invalid`, error ID và text | Lỗi chỉ hiện ở đầu trang, không biết trường nào |
| Giá trị vẫn có thể sửa sau lỗi | Submit dữ liệu sai rồi xem response | Xóa hết nội dung người dùng vừa nhập |
| Không JavaScript vẫn gửi được | Tắt JavaScript và submit | Nút chỉ có `onclick` |
| Không CSS vẫn đọc/điều hướng được | Chặn stylesheet | Trường “mất nhãn” do CSS |
| Kết quả nghiệp vụ đáng tin | Kiểm tra response server thật | Báo thành công ngay ở click event |
| Không cần ảnh/font ngoại để hiểu | Chặn tài nguyên phụ | Mục đích form chỉ nằm trong banner |

Viết tiêu chí **trước** mã giúp bài thực hành có đích kiểm tra, không chỉ là một giao diện “trông đúng”.

## 3. Phác thảo cấu trúc nội dung

Một form có thể chia thành:

```text
Trang
 |
 +-- Header: tên dự án / điều hướng thật (nếu cần)
 |
 +-- Main
     |
     +-- H1: Đăng ký nhận tài liệu học HTML
     +-- Giới thiệu mục đích và cách sử dụng dữ liệu
     +-- Vùng thông báo tổng quát khi có lỗi server
     |
     +-- Form action=/dang-ky-tai-lieu method=post
          |
          +-- Thông tin liên hệ
          |    +-- Họ tên + hint + error
          |    +-- Email + hint + error
          |
          +-- Chủ đề quan tâm (select)
          |
          +-- Hình thức nhận tài liệu (fieldset/legend)
          |    +-- Radio Email
          |    +-- Radio Liên kết tải trên trang
          |
          +-- Ghi chú (textarea + giới hạn)
          +-- Checkbox xác nhận (label rõ)
          +-- Button submit
          |
          +-- Hướng dẫn hỗ trợ / link thật
```

Phác thảo này mô tả **luồng thông tin**, không buộc mọi nhóm phải là `<section>`. Nếu form là trọng tâm trang, có thể đặt form trực tiếp trong `<main>` sau heading và lời giới thiệu.

## 4. Cơ chế form HTML gốc

Form nền tảng:

```html
<form action="/dang-ky-tai-lieu" method="post">
  <label for="register-email">Email</label>
  <input
    id="register-email"
    name="email"
    type="email"
    required
  >
  <button type="submit">Gửi đăng ký</button>
</form>
```

Ý nghĩa:

- `action`: địa chỉ nhận yêu cầu khi submit.
- `method="post"`: gửi dữ liệu biểu mẫu trong thân request, phù hợp với hành động tạo yêu cầu đăng ký.
- `name="email"`: tên trường trong dữ liệu gửi.
- `id="register-email"`: định danh phần tử, dùng liên kết `label for`.
- `type="email"`: bật semantic/kiểm tra định dạng cơ bản và gợi ý bàn phím nhập email.
- `required`: trường không được để trống theo ràng buộc native.
- `type="submit"`: kích hoạt cơ chế submit của form.

Form **không cần `onclick`** để có chức năng gửi. Nhưng nó chỉ thực sự hoàn tất đăng ký nếu **máy chủ hỗ trợ endpoint** và xử lý thành công.

## 5. Phân biệt `id`, `name` và `for`

Ba thuộc tính có vai trò khác nhau:

| Thuộc tính | Đối tượng | Vai trò |
| --- | --- | --- |
| `id="student-email"` | Control | Định danh duy nhất trong document. |
| `for="student-email"` | `label` | Liên kết nhãn tới control có ID tương ứng. |
| `name="email"` | Control | Tên key được gửi trong form data. |

Ví dụ đúng:

```html
<label for="student-email">Địa chỉ email</label>
<input id="student-email" name="email" type="email">
```

Ví dụ lỗi:

```html
<label for="student-email">Địa chỉ email</label>
<input id="email" name="email" type="email">
```

Trong ví dụ lỗi, `for` không khớp `id`; nhãn nhìn thấy **không được liên kết đúng** với input.

**Đừng sửa bằng cách đổi `name`**. Đó là tên gửi cho backend, không phải khóa mà `for` dùng.

## 6. Nhãn nhìn thấy trước, placeholder chỉ là ví dụ

Không nên dùng:

```html
<input
  type="email"
  name="email"
  placeholder="Nhập địa chỉ email"
  required
>
```

Đây là một ô có gợi ý, nhưng thiếu **nhãn nhìn thấy ổn định**. Placeholder có thể biến mất khi gõ, mờ và khó nhớ sau khi nhập.

Mẫu tốt hơn:

```html
<label for="email">Địa chỉ email (bắt buộc)</label>
<input
  id="email"
  name="email"
  type="email"
  placeholder="Ví dụ: ban@example.org"
  autocomplete="email"
  required
>
```

Lời nhãn trả lời “**Đây là ô gì?**”; placeholder chỉ gợi ý **định dạng mẫu**. Để giúp người dùng nhận dạng trường bắt buộc, có thể ghi chữ “(bắt buộc)” và đồng thời dùng `required`.

## 7. Nhãn explicit và implicit

Explicit label:

```html
<label for="full-name">Họ và tên</label>
<input id="full-name" name="fullName" type="text">
```

Implicit label:

```html
<label>
  Họ và tên
  <input name="fullName" type="text">
</label>
```

Cả hai có thể tạo quan hệ nhãn đúng khi dùng phù hợp. Bài này dùng **explicit label** để dễ đặt hướng dẫn và lỗi bên cạnh control, và để bạn luyện kiểm tra cặp `for/id`.

**Không bọc nhiều điều khiển không liên quan trong cùng một `label`.** Với một nhóm radio, câu hỏi chung được diễn đạt bằng `legend` chứ không phải một label dùng chung cho hai radio.

## 8. Hướng dẫn nhập khác với tên trường

Giả sử người học chưa biết họ tên sẽ xuất hiện thế nào trên chứng nhận. Ta có thể cung cấp hướng dẫn:

```html
<label for="full-name">Họ và tên (bắt buộc)</label>

<p id="full-name-hint">
  Nhập tên bạn muốn dùng khi nhận tài liệu.
</p>

<input
  id="full-name"
  name="fullName"
  type="text"
  autocomplete="name"
  aria-describedby="full-name-hint"
  required
>
```

`aria-describedby` tham chiếu phần tử có ID chứa **mô tả/hướng dẫn**. Nó không thay label.

Khi trình đọc màn hình focus input, ứng dụng có thể cung cấp:

- Loại control (textbox).
- Tên truy cập “Họ và tên (bắt buộc)”.
- Trạng thái required.
- Mô tả “Nhập tên bạn muốn dùng…”.

Thứ tự/cách phát âm phụ thuộc tổ hợp trình duyệt và công nghệ hỗ trợ. **Không suy chỉ từ markup rằng mọi screen reader đọc đúng cùng một câu**; cần thử thực tế.

## 9. Dùng nhiều mô tả với `aria-describedby`

Một control có thể cần hướng dẫn chung và lỗi cụ thể:

```html
<label for="email">Email (bắt buộc)</label>
<p id="email-hint">
  Chúng tôi dùng email này để liên hệ về yêu cầu của bạn.
</p>

<input
  id="email"
  name="email"
  type="email"
  required
  aria-invalid="true"
  aria-describedby="email-hint email-error"
>

<p id="email-error">
  Hãy nhập địa chỉ email hợp lệ.
</p>
```

`aria-describedby` có thể chứa **danh sách ID cách nhau bởi khoảng trắng**, trong đó ID phải tồn tại và duy nhất.

Không gắn `aria-invalid="true"` hoặc error text vào **trạng thái ban đầu chưa được kiểm tra**. Ví dụ trên thể hiện **trạng thái đã có lỗi**, chẳng hạn máy chủ vừa trả lại form.

Khi lỗi được sửa, phải cập nhật cả ba:

1. Văn bản thông báo lỗi/ẩn thông báo không còn phù hợp.
2. Giá trị `aria-invalid`, thường bỏ hoặc đặt `false` nếu không còn lỗi.
3. Danh sách ID của `aria-describedby` nếu bạn đã bỏ phần tử lỗi.

## 10. Chọn trường và ràng buộc có chủ đích

| Trường dự án | HTML chính | Ràng buộc native | Kiểm tra ở máy chủ |
| --- | --- | --- | --- |
| Họ tên | `input type=text` | `required`, có thể dùng `maxlength` | Trim, giới hạn, kiểm tra nội dung có ý nghĩa. |
| Email | `input type=email` | `required` và kiểu email | Định dạng, độ dài, logic liên hệ cần thiết. |
| Chủ đề | `select` | `required` với option rỗng | Giá trị phải nằm trong allowlist. |
| Kênh nhận | `input type=radio` theo nhóm | Một radio trong nhóm đánh dấu `required` | Giá trị nằm trong danh sách cho phép. |
| Ghi chú | `textarea` | `maxlength` | Kiểm tra độ dài sau normalize, xử lý an toàn. |
| Xác nhận | `input type=checkbox` | `required` | Đúng lựa chọn xác nhận và chính sách dịch vụ. |

**Không để trình duyệt là lớp kiểm tra duy nhất**: request có thể được gửi bằng công cụ khác, JavaScript có thể sửa DOM, và client validation có thể bị bỏ qua.

Các ràng buộc của ví dụ là **quy tắc học tập**, không phải chuẩn bắt buộc cho mọi sản phẩm.

## 11. `required` và đánh dấu bắt buộc bằng chữ

`required` là Boolean attribute: sự hiện diện có ý nghĩa, kể cả khi viết `required=""`.

```html
<label for="email">Địa chỉ email (bắt buộc)</label>
<input id="email" name="email" type="email" required>
```

Trình duyệt biết trường là required. Nhưng trong giao diện, nên có **mô tả bằng chữ** để người dùng biết trường nào bắt buộc trước khi submit.

Có thể có một câu hướng dẫn:

```html
<p>
  Các trường ghi “(bắt buộc)” cần được nhập trước khi gửi.
</p>
```

Không chỉ đánh dấu required bằng dấu sao đỏ rồi không giải thích ý nghĩa. Nếu dùng ký hiệu `*`, hãy giải thích ký hiệu bằng chữ, và bảo đảm người dùng công nghệ hỗ trợ cũng hiểu.

`aria-required="true"` có thể hữu ích với widget tùy biến khi áp dụng đúng, nhưng **không thay thế `required` trên input native** khi cần native constraint validation.

## 12. `type="email"` là kiểm tra cú pháp cơ bản, không xác minh hộp thư

Một input:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required
>
```

Trình duyệt có thể báo lỗi nếu giá trị không đúng định dạng email cơ bản. Tuy nhiên:

- Không chứng minh địa chỉ đang tồn tại.
- Không chứng minh người gửi sở hữu hộp thư.
- Không ngăn mọi dữ liệu nguy hiểm hoặc mọi logic gian lận.
- Không thay xác thực máy chủ.
- Không nên dùng regex tự viết thiếu cơ sở để cố liệt kê “tất cả email hợp lệ”.

Nếu hệ thống cần xác minh quyền sở hữu email, đó là quy trình **xác nhận qua kênh liên hệ thích hợp** của sản phẩm, không phải thuộc tính HTML có thể giải quyết riêng.

## 13. `minlength`, `maxlength` và dữ liệu khoảng trắng

Ví dụ:

```html
<label for="full-name">Họ và tên</label>
<input
  id="full-name"
  name="fullName"
  type="text"
  minlength="2"
  maxlength="80"
  required
>
```

Ràng buộc này có ích để hướng dẫn độ dài nhập. Nhưng nó **không đủ** cho quy tắc “không chỉ gồm khoảng trắng”.

Giá trị như `"   "` có ký tự nhưng thiếu nội dung thực. Với quy tắc này:

- Trình duyệt native không tự biết tên thật theo nghiệp vụ.
- Máy chủ nên trim/normalize theo chính sách rồi kiểm tra có giá trị có nghĩa.
- JavaScript có thể bổ sung phản hồi sớm, nhưng không thay server.
- Không nên loại bỏ những ký tự tên hợp lệ ở nhiều ngôn ngữ bằng regex ASCII quá hẹp.

`minlength` và `maxlength` trên các trường văn bản liên quan đến giới hạn độ dài theo quy tắc HTML/DOM, không thay cho kiểm tra business rules hoặc chặn mọi thao tác nhập/copy/programmatic update.

## 14. `autocomplete` giảm sai sót khi nhập

Khi trường có dữ liệu cá nhân phổ biến, `autocomplete` thích hợp có thể giúp người dùng điền chính xác và nhanh:

```html
<label for="full-name">Họ và tên</label>
<input
  id="full-name"
  name="fullName"
  autocomplete="name"
>

<label for="contact-email">Email</label>
<input
  id="contact-email"
  name="email"
  type="email"
  autocomplete="email"
>
```

Đừng đặt `autocomplete="off"` cho mọi trường chỉ để “đỡ phiền” nếu điều đó làm người học phải nhập lại thông tin. Việc dùng autocomplete cần xét quyền riêng tư và loại dữ liệu; trong bài học này chỉ minh họa tên/email phổ biến.

Không phải mọi browser sẽ tự điền, và việc tự điền không xác nhận dữ liệu còn đúng. Người dùng phải có cơ hội xem lại trước khi gửi.

## 15. `<select>` cho lựa chọn chủ đề

```html
<label for="topic">Chủ đề quan tâm (bắt buộc)</label>

<select id="topic" name="topic" required>
  <option value="">-- Chọn một chủ đề --</option>
  <option value="structure">Cấu trúc HTML</option>
  <option value="forms">Biểu mẫu và kiểm tra dữ liệu</option>
  <option value="a11y">Khả năng tiếp cận</option>
</select>
```

Điểm quan trọng:

- `label for/id` cho tên trường.
- Option đầu có `value=""` để trường bắt buộc chưa có lựa chọn hợp lệ.
- Mỗi `value` là mã dữ liệu gửi, text option là mô tả người dùng đọc.
- Máy chủ **không được tin** bất kỳ giá trị nào client gửi; kiểm tra allowlist `structure/forms/a11y`.
- Không chỉ dựa vào text của option để suy mã nghiệp vụ.

Không nên đặt lựa chọn đầu là một giá trị thật rồi coi như người dùng đã chủ động chọn. Nếu mục đích yêu cầu chọn, hãy có trạng thái **chưa chọn** rõ ràng.

## 16. Nhóm radio có câu hỏi chung bằng `fieldset/legend`

```html
<fieldset>
  <legend>
    Bạn muốn nhận tài liệu bằng cách nào? (bắt buộc)
  </legend>

  <div>
    <input
      id="receive-email"
      name="delivery"
      type="radio"
      value="email"
      required
    >
    <label for="receive-email">Qua email</label>
  </div>

  <div>
    <input
      id="receive-link"
      name="delivery"
      type="radio"
      value="link"
    >
    <label for="receive-link">Liên kết tải trên trang</label>
  </div>
</fieldset>
```

- `legend` đặt tên **nhóm câu hỏi**.
- Mỗi radio có label riêng.
- Các radio cùng `name="delivery"` tạo một nhóm chọn đơn.
- `required` trên một radio trong nhóm phù hợp có thể làm nhóm phải có một lựa chọn.
- Trong ví dụ, không chọn mặc định để người học chủ động quyết định.

Không dùng một `<label>` chung cho cả hai radio. Nếu máy chủ phát hiện thiếu lựa chọn, thông báo lỗi nên liên hệ tới **nhóm** và chỉ ra rõ “Hãy chọn một hình thức nhận tài liệu”.

## 17. Checkbox xác nhận và mục đích cụ thể

```html
<div>
  <input
    id="contact-consent"
    name="consent"
    type="checkbox"
    value="yes"
    required
  >
  <label for="contact-consent">
    Tôi đồng ý cho hệ thống dùng email này để
    phản hồi yêu cầu nhận tài liệu.
  </label>
</div>
```

Checkbox phải diễn đạt **một lựa chọn có mục đích rõ**, không chỉ ghi “Tôi đồng ý” mà không biết đồng ý điều gì.

Đây là **xác nhận giả định của bài tập**. Trong sản phẩm thực, phải xác định mục đích xử lý dữ liệu, cơ sở pháp lý phù hợp và thiết kế cách thông báo/đồng ý theo yêu cầu của sản phẩm và pháp luật liên quan. **Không suy rằng mọi form liên hệ đều bắt buộc phải có checkbox đồng ý**; chỉ thu thập xác nhận khi thật sự cần.

Với HTML native, một checkbox required chỉ hợp lệ khi được chọn. Máy chủ vẫn cần xử lý rõ trường hợp tên `consent` không được gửi.

## 18. Ghi chú tùy chọn bằng `textarea`

```html
<label for="notes">Ghi chú thêm (không bắt buộc)</label>

<p id="notes-hint">
  Nếu cần, nêu câu hỏi liên quan đến bài HTML; tối đa 500 ký tự.
</p>

<textarea
  id="notes"
  name="notes"
  rows="4"
  maxlength="500"
  aria-describedby="notes-hint"
></textarea>
```

`textarea` có văn bản đóng vai trò **giá trị** giữa thẻ mở và đóng trong HTML server-rendered, khác `value` attribute thường dùng trên `input`. Không đặt nội dung dữ liệu người dùng không được escape trực tiếp vào markup.

Không nên thêm `required` nếu ghi chú thực sự tùy chọn. Một thông báo “không bắt buộc” trong label cần khớp với hành vi thật.

## 19. Nút gửi: chỉ một hành động rõ ràng

```html
<button type="submit">Gửi yêu cầu nhận tài liệu</button>
```

Tên nút mô tả **hành động**. Tránh icon-only button không tên hoặc một `<div role="button">` khi HTML native đã có `<button>`.

Không viết:

```html
<button type="button" onclick="register()">
  Gửi
</button>
```

rồi coi đó là đường gửi nền: nếu JavaScript không chạy, nút không submit form. Nếu cần JS nâng cấp, vẫn giữ `type="submit"` và cho phép browser xử lý native form.

**Không gọi việc nhấn nút là “đã đăng ký thành công”.** Đó mới là thao tác yêu cầu gửi dữ liệu.

## 20. Mẫu trang HTML đầy đủ: trạng thái ban đầu

Ví dụ bên dưới có thể được lưu thành HTML để kiểm tra phần giao diện, nhưng **endpoint POST là giả định**, nên muốn gửi hoàn chỉnh phải nối backend tương ứng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký nhận tài liệu WEB_HTML</title>
</head>
<body>
  <main id="main">
    <h1>Đăng ký nhận tài liệu học HTML</h1>

    <p>
      Điền thông tin dưới đây để gửi yêu cầu nhận tài liệu.
      Những trường ghi “(bắt buộc)” cần được hoàn tất.
    </p>

    <form action="/dang-ky-tai-lieu" method="post">
      <div>
        <label for="full-name">
          Họ và tên (bắt buộc)
        </label>

        <p id="full-name-hint">
          Nhập tên bạn muốn dùng khi nhận tài liệu.
        </p>

        <input
          id="full-name"
          name="fullName"
          type="text"
          autocomplete="name"
          minlength="2"
          maxlength="80"
          aria-describedby="full-name-hint"
          required
        >
      </div>

      <div>
        <label for="email">
          Địa chỉ email (bắt buộc)
        </label>

        <p id="email-hint">
          Dùng địa chỉ bạn có thể nhận phản hồi.
        </p>

        <input
          id="email"
          name="email"
          type="email"
          autocomplete="email"
          aria-describedby="email-hint"
          required
        >
      </div>

      <div>
        <label for="topic">
          Chủ đề quan tâm (bắt buộc)
        </label>

        <select id="topic" name="topic" required>
          <option value="">-- Chọn một chủ đề --</option>
          <option value="structure">Cấu trúc HTML</option>
          <option value="forms">
            Biểu mẫu và kiểm tra dữ liệu
          </option>
          <option value="a11y">
            Khả năng tiếp cận
          </option>
        </select>
      </div>

      <fieldset>
        <legend>
          Hình thức nhận tài liệu (bắt buộc)
        </legend>

        <div>
          <input
            id="delivery-email"
            type="radio"
            name="delivery"
            value="email"
            required
          >
          <label for="delivery-email">Qua email</label>
        </div>

        <div>
          <input
            id="delivery-link"
            type="radio"
            name="delivery"
            value="link"
          >
          <label for="delivery-link">
            Liên kết tải trên trang
          </label>
        </div>
      </fieldset>

      <div>
        <label for="notes">
          Ghi chú thêm (không bắt buộc)
        </label>
        <p id="notes-hint">
          Tối đa 500 ký tự.
        </p>
        <textarea
          id="notes"
          name="notes"
          rows="4"
          maxlength="500"
          aria-describedby="notes-hint"
        ></textarea>
      </div>

      <div>
        <input
          id="consent"
          type="checkbox"
          name="consent"
          value="yes"
          required
        >
        <label for="consent">
          Tôi đồng ý để hệ thống dùng thông tin
          này để phản hồi yêu cầu nhận tài liệu.
        </label>
      </div>

      <p>
        <button type="submit">
          Gửi yêu cầu nhận tài liệu
        </button>
      </p>
    </form>

    <p>
      <a href="/huong-dan/dang-ky">
        Đọc hướng dẫn đăng ký
      </a>
    </p>
  </main>
</body>
</html>
```

Đây là **mẫu nền**, chưa có server-side error response và chưa có CSS. Điểm có thể kiểm tra ngay bằng cách mở file trong trình duyệt là nhãn, thứ tự Tab, hành vi required, định dạng email, radio, select và tên nút. Việc gửi tới `/dang-ky-tai-lieu` chỉ thành công khi chạy dưới server có endpoint tương ứng.

## 21. Vì sao không vẽ toàn bộ form bằng JavaScript?

Một phương án mong manh:

```html
<main id="app"></main>
<script src="/js/render-registration.js"></script>
```

Nếu script không tải hoặc gặp lỗi cú pháp, người học có thể chỉ thấy vùng trống, **không có label, input hay đường gửi**.

Mẫu ở phần 20 có nội dung và form trong HTML ban đầu nên:

- HTML parser tạo DOM ngay khi nhận được markup.
- Browser và công nghệ hỗ trợ có thể nhận cấu trúc form mà không cần JS.
- Người dùng thấy hướng dẫn trước khi mọi ảnh/font phụ tải xong.
- Đường submit native vẫn tồn tại nếu server hỗ trợ.
- JS nâng cấp sau này không phải tự xây lại mọi label và ID.

Đó là cách thực hành **progressive enhancement** phù hợp với mục tiêu WEB_HTML.

## 22. Native constraint validation hoạt động thế nào?

Trình duyệt có thể áp dụng những ràng buộc như:

- `required`: trường không được bỏ trống theo loại control.
- `type="email"`: định dạng email cơ bản.
- `minlength` và `maxlength`: giới hạn độ dài của một số control dạng text.
- `pattern`: mẫu biểu thức chính quy khi thực sự cần; không nên lạm dụng cho tên người hay email.
- `min`, `max`, `step` cho các kiểu dữ liệu phù hợp.

Mã kiểm tra trạng thái trong Console:

```javascript
const form = document.querySelector("form");

console.log(form.checkValidity());
// true nếu các điều khiển thuộc diện validation đều hợp lệ.

const email = document.querySelector("#email");
console.log(email.validity.valueMissing);
console.log(email.validity.typeMismatch);
```

`checkValidity()` kiểm tra ràng buộc nhưng **không tự thực hiện đăng ký**. `reportValidity()` có thể yêu cầu trình duyệt hiển thị phản hồi validation gốc nếu không hợp lệ.

**Giới hạn:** Cách xuất hiện tooltip lỗi và thông điệp bản địa hóa thuộc trình duyệt, hệ điều hành và cấu hình; không nên khẳng định cùng một câu lỗi ở mọi môi trường.

## 23. Vì sao submit event có thể không xảy ra khi dữ liệu sai?

Với form không `novalidate`, trình duyệt có thể chặn submit khi control vi phạm native constraint validation.

Ví dụ:

```javascript
form.addEventListener("submit", () => {
  console.log("Đã tới giai đoạn submit");
});
```

Nếu email trống và `required`, browser có thể báo lỗi control trước, và **không phát submit event** theo luồng submit hợp lệ thông thường. Vì thế không nên viết JS chỉ chờ submit để giả định đã biết mọi lỗi native.

Nếu cần quan sát trường không hợp lệ:

```javascript
form.addEventListener("invalid", (event) => {
  console.log("Trường không hợp lệ:", event.target.name);
}, true);
```

Sự kiện `invalid` trên form control **không nổi bọt theo cách thông thường**, nên ví dụ dùng capture (`true`) ở form để nghe từ các phần tử con.

**Không gọi `preventDefault()` một cách máy móc** trên `invalid` chỉ để ẩn UI lỗi gốc, trừ khi bạn thực sự thay bằng cơ chế thông báo lỗi có thể tiếp cận và đã kiểm thử.

## 24. Ba lớp lỗi cần tách rõ

Một form có thể thất bại vì những lý do khác nhau:

| Loại lỗi | Ví dụ | Nguồn xác định | Cách báo |
| --- | --- | --- | --- |
| Ràng buộc native | Email trống/sai kiểu, chưa chọn radio | Trình duyệt | Gắn tới trường, hướng dẫn sửa; native feedback có thể được dùng. |
| Quy tắc nghiệp vụ/server | Tên chỉ là dấu cách, chủ đề không hợp lệ, email không được chấp nhận | Máy chủ | Error summary và lỗi từng trường, giữ giá trị hợp lệ. |
| Lỗi truyền tải/hệ thống | Mất mạng, server không phản hồi, timeout | Kết quả request/hệ thống | Không tuyên bố thành công; hướng thử lại/kiểm tra trạng thái. |

Không dùng một thông điệp **“Email không hợp lệ”** cho cả trường hợp mạng mất. Ngược lại, không báo “Máy chủ lỗi” khi người dùng chỉ quên tick checkbox.

Đặc biệt, **lỗi mạng sau khi gửi** không chứng minh request chưa từng đến máy chủ. Với thao tác có thể tạo bản ghi, cần giải pháp chống gửi trùng và cách kiểm tra trạng thái phù hợp.

## 25. Thiết kế thông báo lỗi hữu ích

Một thông báo lỗi tốt cho biết:

1. **Trường nào** cần sửa.
2. **Điều gì** chưa đạt.
3. **Cách sửa** để gửi tiếp.

So sánh:

| Lỗi kém | Lỗi hữu ích |
| --- | --- |
| “Sai!” | “Hãy nhập địa chỉ email hợp lệ, ví dụ ban@example.org.” |
| “Trường bắt buộc” (không rõ trường) | “Hãy chọn một chủ đề quan tâm.” |
| “Không thành công” | “Không thể gửi yêu cầu lúc này. Vui lòng kiểm tra kết nối và thử lại.” |
| “Invalid value” | “Họ và tên cần có ít nhất hai ký tự có nghĩa theo quy tắc của biểu mẫu.” |
| Chỉ viền đỏ | Viền + chữ lỗi + liên kết tên/mô tả tương ứng |

Thông báo cần dùng ngôn ngữ người học hiểu, không lộ stack trace, query SQL hay thông tin hệ thống nhạy cảm.

**Tránh khẳng định quá mức:** Nếu máy chủ trả lỗi không rõ liệu yêu cầu đã được xử lý, thông báo nên nói “Chưa thể xác nhận kết quả” thay vì luôn nói “Chưa gửi”.

## 26. Lỗi cấp trang và lỗi từng trường phục vụ hai mục đích

Khi máy chủ trả lại form sau một submit sai, có thể hiển thị:

- **Error summary:** đầu form hoặc gần đầu nội dung chính, cho biết có bao nhiêu vấn đề và link tới từng trường.
- **Inline error:** ngay bên dưới hoặc gần trường để người dùng biết phải sửa gì.
- **ARIA association:** nối input với hint và error khi lỗi tồn tại.
- **Focus/navigation:** hỗ trợ chuyển tới summary hoặc trường sai, theo cơ chế đang dùng và đã thử nghiệm.

Ví dụ summary:

```html
<div id="error-summary"
     role="alert"
     tabindex="-1"
     aria-labelledby="error-summary-title">
  <h2 id="error-summary-title">
    Có 2 vấn đề cần sửa
  </h2>
  <ul>
    <li>
      <a href="#full-name">Nhập họ và tên.</a>
    </li>
    <li>
      <a href="#email">Nhập email hợp lệ.</a>
    </li>
  </ul>
</div>
```

`role="alert"` có thể phù hợp khi **lỗi được thêm động và cần thông báo kịp thời**, nhưng không cần lạm dụng cho mọi lỗi tĩnh hay mỗi ký tự gõ. Một summary server-rendered xuất hiện trong trang mới không tự bảo đảm mọi screen reader sẽ công bố; bạn còn cần heading rõ và điều hướng bàn phím. `tabindex="-1"` giúp có thể focus summary bằng script khi cần, **không tự chuyển focus**.
## 27. `aria-invalid` và liên kết lỗi đúng lúc

Khi máy chủ xác định email không hợp lệ, hãy phản hồi bằng văn bản và trạng thái có liên hệ trực tiếp:

```html
<label for="register-email">Email (bắt buộc)</label>

<p id="register-email-hint">
  Dùng địa chỉ bạn có thể nhận tài liệu.
</p>

<input
  id="register-email"
  name="email"
  type="email"
  value="ban-khong-hop-le"
  required
  aria-invalid="true"
  aria-describedby="register-email-hint register-email-error"
>

<p id="register-email-error" class="field-error">
  Email chưa đúng định dạng. Ví dụ: ban@example.org.
</p>
```

Những điểm cần kiểm tra:

- `aria-invalid="true"` được thêm **sau khi có căn cứ trường sai**, không phải đặt sẵn cho mọi trường.
- `aria-describedby` gồm cả ID của hướng dẫn lẫn ID của thông báo lỗi.
- Lỗi bằng **chữ thật**, không chỉ màu đỏ hoặc một biểu tượng.
- `value` được giữ để người dùng sửa thay vì phải nhập lại từ đầu.
- Phần tử thông báo lỗi có ID tồn tại trong DOM.
- Khi sửa xong và xác minh lại, trạng thái và văn bản liên quan phải đồng bộ.

`aria-errormessage` là một thuộc tính khác có thể tham chiếu lỗi, nhưng độ hỗ trợ/cách công bố có thể khác nhau giữa tổ hợp trình duyệt và công nghệ hỗ trợ. Với bài thực hành này, **`aria-describedby` cộng văn bản lỗi nhìn thấy** là mẫu dễ kiểm tra, không cần dùng đồng thời nhiều cơ chế nếu có thể gây lặp.

## 28. Ví dụ trang lỗi trả về từ máy chủ

Giả sử hệ thống nhận một request có:

- `fullName` chỉ gồm khoảng trắng.
- `email` sai định dạng (ví dụ request được gửi ngoài luồng validation native).
- `topic="forms"`.
- `delivery="email"`.
- `notes="Xin gợi ý bài về label"`.

Máy chủ kiểm tra, xác định **hai lỗi** và trả HTML minh họa sau. Đây là **bản phản hồi giả định đã được dựng từ dữ liệu kiểm tra**; trong hệ thống thật, giá trị người dùng phải được escape khi chèn vào HTML.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Kiểm tra lại thông tin đăng ký</title>
</head>
<body>
  <main>
    <h1>Đăng ký nhận tài liệu học HTML</h1>

    <div id="error-summary"
         tabindex="-1"
         aria-labelledby="error-summary-title">
      <h2 id="error-summary-title">
        Có 2 vấn đề cần sửa trước khi gửi
      </h2>
      <ul>
        <li>
          <a href="#full-name">
            Họ và tên: hãy nhập nội dung có nghĩa.
          </a>
        </li>
        <li>
          <a href="#email">
            Email: hãy nhập địa chỉ hợp lệ.
          </a>
        </li>
      </ul>
    </div>

    <form id="registration-form"
          action="/dang-ky-tai-lieu"
          method="post">
      <div>
        <label for="full-name">
          Họ và tên (bắt buộc)
        </label>
        <p id="full-name-hint">
          Nhập tên muốn dùng khi nhận tài liệu.
        </p>

        <input id="full-name"
               name="fullName"
               value="  "
               type="text"
               minlength="2"
               maxlength="80"
               required
               aria-invalid="true"
               aria-describedby="full-name-hint full-name-error">

        <p id="full-name-error" class="field-error">
          Họ và tên không thể chỉ gồm khoảng trắng.
        </p>
      </div>

      <div>
        <label for="email">
          Email (bắt buộc)
        </label>
        <p id="email-hint">
          Dùng địa chỉ bạn có thể nhận phản hồi.
        </p>

        <input id="email"
               name="email"
               type="email"
               value="ban-khong-hop-le"
               required
               aria-invalid="true"
               aria-describedby="email-hint email-error">

        <p id="email-error" class="field-error">
          Hãy nhập địa chỉ email hợp lệ,
          ví dụ ban@example.org.
        </p>
      </div>

      <div>
        <label for="topic">
          Chủ đề quan tâm (bắt buộc)
        </label>
        <select id="topic" name="topic" required>
          <option value="">-- Chọn một chủ đề --</option>
          <option value="structure">Cấu trúc HTML</option>
          <option value="forms" selected>
            Biểu mẫu và kiểm tra dữ liệu
          </option>
          <option value="a11y">Khả năng tiếp cận</option>
        </select>
      </div>

      <fieldset>
        <legend>
          Hình thức nhận tài liệu (bắt buộc)
        </legend>

        <input id="delivery-email"
               name="delivery"
               type="radio"
               value="email"
               required
               checked>
        <label for="delivery-email">Qua email</label>

        <input id="delivery-link"
               name="delivery"
               type="radio"
               value="link">
        <label for="delivery-link">
          Liên kết tải trên trang
        </label>
      </fieldset>

      <div>
        <label for="notes">
          Ghi chú (không bắt buộc)
        </label>
        <p id="notes-hint">Tối đa 500 ký tự.</p>
        <textarea id="notes"
                  name="notes"
                  rows="4"
                  maxlength="500"
                  aria-describedby="notes-hint">Xin gợi ý bài về label</textarea>
      </div>

      <div>
        <input id="consent"
               name="consent"
               type="checkbox"
               value="yes"
               required
               checked>
        <label for="consent">
          Tôi đồng ý để hệ thống dùng thông tin
          này nhằm phản hồi yêu cầu nhận tài liệu.
        </label>
      </div>

      <button type="submit">
        Gửi lại yêu cầu
      </button>
    </form>
  </main>
</body>
</html>
```

### Đọc và đánh giá ví dụ

- Summary có heading `h2`, hai link dẫn tới hai trường lỗi.
- Các trường lỗi vẫn có label nhìn thấy.
- `aria-describedby` kết hợp hint và lỗi chỉ trên trường đang sai.
- `aria-invalid` chỉ đặt trên trường lỗi.
- `topic`, `delivery`, `notes` và `consent` giữ lựa chọn trước đó vì chúng không sai trong tình huống giả định.
- Form vẫn có `action` và `method` thật; khi người dùng sửa lỗi, submit tiếp mà **không cần JS**.
- Đây không phải trang thành công; không có câu nào nói yêu cầu đã được chấp nhận.

Cơ chế render thực tế phải escape giá trị đầu vào, tạo/kiểm tra CSRF token theo yêu cầu backend và xác định cách quản lý session. Đoạn HTML này **không tự thực thi logic server**.

## 29. Summary, anchor và focus: tránh gây kẹt bàn phím

Link trong summary:

```html
<a href="#email">Email: hãy nhập địa chỉ hợp lệ.</a>
```

có thể giúp người dùng đi tới trường có `id="email"`. Người dùng bàn phím cần thử xem sau Enter focus/viewport đến nơi có ích hay không, vì hành vi điều hướng fragment và focus có chi tiết khác nhau theo trình duyệt.

Với một trang mới do server render, summary nằm **gần đầu `main`** giúp người dùng tìm lỗi theo thứ tự đọc. Nếu thêm JS tùy chọn:

```javascript
const summary = document.querySelector("#error-summary");

if (summary) {
  summary.focus();
}
```

Vì summary có `tabindex="-1"`, script có thể chuyển focus tới nó mà không thêm summary vào thứ tự Tab bình thường. Nhưng:

- Không chuyển focus liên tục sau mỗi ký tự.
- Không tự chuyển focus khi người dùng đang sửa trường.
- Không đặt thêm nhiều `role="alert"` dẫn đến công bố lặp.
- Chỉ tự focus khi tình huống và thời điểm phản hồi đã được kiểm thử.

Nếu JavaScript lỗi, heading và link trong summary vẫn tồn tại nên trang **không trở thành màn hình trống**.

## 30. Khi không có JavaScript, đường sửa lỗi vẫn phải đầy đủ

Một luồng không cần JS:

```text
Người học điền form HTML
             |
             v
Trình duyệt kiểm tra native constraints
             |
             v
POST /dang-ky-tai-lieu
             |
             v
Máy chủ kiểm tra quy tắc dữ liệu/nghiệp vụ
             |
       +-----+------+
       |            |
     Hợp lệ       Không hợp lệ
       |            |
       v            v
 Lưu/xử lý      Trả lại HTML form
 kết quả thật    có summary, lỗi, giá trị cũ
       |            |
       v            v
 Trang xác nhận  Người học sửa và gửi lại
```

Điểm cốt lõi: **server phải trả phản hồi HTML có thể đọc/điều hướng** khi nhận request dạng form thông thường, không được giả định luôn có SPA hoặc JavaScript client xử lý JSON.

Đối với biểu mẫu thật, máy chủ có thể chọn chiến lược trả HTML trực tiếp khi lỗi hoặc redirect với trạng thái được lưu qua session. Dù dùng cách nào, người học vẫn phải **thấy được vấn đề, giữ được dữ liệu phù hợp và có thể sửa**.

## 31. Vì sao phải kiểm tra lại ở máy chủ?

Các thuộc tính `required`, `minlength`, `type` là **trợ giúp cho người dùng**, không phải ranh giới bảo mật.

Máy chủ cần kiểm tra lại tối thiểu:

1. Những trường bắt buộc có dữ liệu.
2. Họ tên sau xử lý khoảng trắng có nội dung phù hợp.
3. Email có định dạng/độ dài mà hệ thống hỗ trợ.
4. `topic` chỉ là một trong các mã cho phép.
5. `delivery` thuộc danh sách hợp lệ.
6. Ghi chú không vượt giới hạn và được xử lý an toàn.
7. Trường xác nhận có đúng giá trị cần thiết cho chính sách form.
8. Dữ liệu được xử lý dưới chính sách xác thực, CSRF, giới hạn tần suất và quyền phù hợp.
9. Không nhận kết quả vượt quá trạng thái nghiệp vụ mà server thực sự xác minh.

**Không cần tin một field chỉ vì nó có `<select>` hay `type=radio`:** người gửi có thể dùng request tự tạo ngoài trình duyệt hoặc sửa DOM.

Với email, kiểm tra cú pháp không đồng nghĩa kiểm chứng quyền sở hữu hộp thư. Nếu cần xác nhận, dùng quy trình riêng.

## 32. Định dạng dữ liệu gửi đi

Form `method="post"` không ghi `enctype` dùng mặc định `application/x-www-form-urlencoded` cho những control thông thường. Trình duyệt gửi những **successful controls** phù hợp theo quy tắc HTML.

Ví dụ dữ liệu logic sau khi submit hợp lệ:

```text
fullName=Nguyen+Thi+Lan
email=lan%40example.org
topic=forms
delivery=email
notes=Toi+muon+hoc+ve+label
consent=yes
```

Đây chỉ là biểu diễn minh họa, không phải chuỗi raw request chắc chắn giống hệt ở mọi hệ thống do còn quy tắc encoding và giá trị thực.

Nhớ:

- `name` xác định key gửi.
- Radio chỉ gửi **lựa chọn được chọn** trong nhóm.
- Checkbox không được chọn thông thường **không có key được gửi**.
- Input bị `disabled` không tham gia gửi theo quy tắc form thông thường.
- Input `readonly` và `disabled` **không giống nhau**.
- Một nút `type="button"` không tự submit form.
- `type="submit"` kích hoạt submit theo cơ chế HTML.

Nếu form có file upload, cần xem `enctype="multipart/form-data"` và kiểm soát file ở server. Bài tập hiện tại **không có upload**, nên không thêm phức tạp này.

## 33. Trả mã lỗi HTTP và nội dung đúng

Nếu dữ liệu không qua validation ở server, có thể dùng một phản hồi **HTTP 422 Unprocessable Content** kèm HTML chứa form lỗi. Đây là **một lựa chọn triển khai hợp lý**, không phải bắt buộc cho mọi ứng dụng; nhiều hệ thống có các mô hình khác cần nhất quán.

Một hợp đồng minh họa:

| Kết quả | Hành vi |
| --- | --- |
| Dữ liệu hợp lệ, xử lý thành công | Lưu/đăng ký ở server rồi trả kết quả đáng tin. |
| Dữ liệu không hợp lệ | Trả lại form có summary, lỗi từng trường và giá trị được bảo toàn. |
| Thiếu/không hợp lệ CSRF token | Xử lý như lỗi bảo mật theo thiết kế server; không lộ chi tiết nhạy cảm. |
| Server gặp sự cố | Trả thông báo không xác nhận thành công, cho hướng xử lý/kiểm tra trạng thái. |
| Gửi lại cùng yêu cầu | Có quy tắc tránh bản ghi trùng nếu nghiệp vụ yêu cầu. |

Không nên dùng mỗi HTTP status làm lời giải thích cho người học. **Văn bản hiển thị trong body mới là chỗ người dùng hiểu cách tiếp tục**.

## 34. Post/Redirect/Get cho nhánh thành công

Một mẫu phổ biến sau khi máy chủ xử lý POST thành công:

```text
POST /dang-ky-tai-lieu
          |
          v
Server kiểm tra và lưu kết quả thật
          |
          v
HTTP 303 See Other
Location: /dang-ky-tai-lieu/ket-qua/...
          |
          v
GET trang kết quả
          |
          v
H1: Yêu cầu đã được ghi nhận
Có mã/mốc/trạng thái theo dữ liệu server
```

**Post/Redirect/Get (PRG)** giúp tránh trường hợp reload trang kết quả làm trình duyệt vô tình gửi lại POST.

Với form thật:

- Redirect chỉ nên xảy ra **sau khi kết quả nghiệp vụ đã được xác định**.
- Không đặt toàn bộ dữ liệu cá nhân nhạy cảm vào URL kết quả.
- URL kết quả phải có kiểm soát truy cập phù hợp nếu chứa thông tin cá nhân.
- Đừng gọi `GET` là bằng chứng mới để khẳng định “đã đăng ký” nếu dữ liệu server chưa xác nhận trạng thái tương ứng.

**Không nhầm PRG với bảo vệ tuyệt đối chống gửi trùng.** Cần cơ chế idempotency/deduplication phía server khi một thao tác có thể gửi lại do mạng hoặc người dùng nhấn nhiều lần.

## 35. Trạng thái gửi và trạng thái nghiệp vụ phải khớp

Một form có thể trải qua:

| Trạng thái | Thông điệp đúng |
| --- | --- |
| Chưa gửi | “Điền thông tin để gửi yêu cầu.” |
| Browser chặn do form sai | Lỗi từng trường, chưa có POST bình thường. |
| Đang chuyển request | “Đang gửi yêu cầu…” nếu thực sự biết đang xử lý. |
| Server trả lỗi validation | “Có vấn đề cần sửa trước khi gửi.” |
| Server chấp nhận **yêu cầu chờ xử lý** | “Đã nhận yêu cầu; chờ xác nhận bước tiếp theo.” |
| Server xác nhận hoàn tất | “Đăng ký đã được xác nhận” nếu đúng nghiệp vụ. |
| Không rõ kết quả do lỗi mạng | “Chưa thể xác nhận kết quả. Hãy kiểm tra trạng thái hoặc liên hệ hỗ trợ.” |

Một hành động **click** không đủ để nói đã lưu bản ghi. Một `fetch()` được resolve chỉ là kết quả giao tiếp, cần kiểm tra `response.ok` và body hợp đồng. Một biểu mẫu native điều hướng tới trang kết quả cần có nội dung server đáng tin.

Nếu không biết request có đến server hay không, đừng tự động khẳng định “bạn chưa gửi” hoặc “đã gửi” khi chưa xác minh.

## 36. Lỗi mạng và nguy cơ gửi trùng

Giả sử người học nhấn gửi, mạng đứt trước khi trình duyệt nhận response. Có thể xảy ra:

1. Request chưa đến server.
2. Request đã đến nhưng chưa xử lý xong.
3. Server đã lưu đăng ký nhưng response bị mất.

Giao diện **không có đủ thông tin để khẳng định chính xác một trong ba** chỉ từ lỗi kết nối.

Cách thiết kế tùy nghiệp vụ:

- Hiển thị “Chưa thể xác nhận kết quả gửi”.
- Cung cấp cách kiểm tra trạng thái từ nguồn server.
- Nếu cho phép gửi lại, cân nhắc **idempotency key**, chống trùng email/yêu cầu theo quy tắc phù hợp hoặc cơ chế xác nhận riêng.
- Đừng giữ thông báo “Đang gửi…” vĩnh viễn không có đường thoát.
- Không xoá dữ liệu người học vừa nhập chỉ vì một lần request lỗi.

Phần kiểm soát idempotency thuộc backend, không thể giải quyết chỉ bằng thuộc tính HTML.

## 37. Bảo toàn dữ liệu sau lỗi nhưng không tiết lộ bí mật

Khi trả lại form có lỗi:

- Giữ họ tên, email, chủ đề, radio, ghi chú **nếu an toàn và phù hợp**.
- Giữ trạng thái checkbox theo quy tắc nghiệp vụ và tính riêng tư.
- **Không tự động điền lại password, OTP, token bí mật** vào form từ HTML trả về.
- Không đặt thông tin nhạy cảm trong URL query, log công khai hoặc vùng HTML không có kiểm soát.
- Escape dữ liệu trước khi chèn vào thuộc tính và text node.
- Tránh tạo lại quá nhiều thành phần làm mất nơi người dùng đang sửa.

Bảo toàn dữ liệu giúp người dùng sửa ít hơn, nhưng phải cân bằng với yêu cầu **bảo mật và mục đích xử lý dữ liệu**.

## 38. Ngăn XSS khi render lại dữ liệu người dùng

Một lỗi nghiêm trọng là chèn giá trị người dùng thẳng vào HTML server-rendered:

```html
<!-- Không được tạo markup theo phép nối chuỗi dữ liệu thô -->
<input name="fullName" value="DỮ_LIỆU_CHƯA_ESCAPE">
```

Nếu dữ liệu chứa dấu nháy kép hoặc ký tự markup, việc nối chuỗi thiếu escape có thể làm hỏng HTML và gây lỗ hổng injection.

Trong template server:

- Escape đúng **ngữ cảnh thuộc tính HTML** khi gắn vào `value="..."`.
- Escape đúng **ngữ cảnh text HTML** khi chèn giữa thẻ.
- Không chèn raw user input vào `innerHTML` của client.
- Dùng DOM API `textContent` để đưa dữ liệu thành chữ.
- Kiểm soát loại URL nếu giá trị người dùng được dùng làm link.
- Không trông chờ native validation để bảo vệ server.

Ví dụ client thêm text an toàn:

```javascript
const message = document.querySelector("#status-message");

// message phải là phần tử tồn tại trong DOM.
// API textContent diễn giải chuỗi như văn bản,
// không phải HTML markup.
message.textContent = serverMessage;
```

Ở đây `serverMessage` là một chuỗi dữ liệu, không phải mã HTML được cho phép chạy. Cần kiểm soát nguồn thông báo, không đưa lỗi nội bộ nhạy cảm của server ra giao diện.

## 39. CSRF, xác thực và giới hạn spam không phải thuộc tính `required`

Một form `POST` có thể thay đổi trạng thái phía server. Trong ứng dụng có session/cookie xác thực, cần đánh giá và triển khai **bảo vệ CSRF** theo kiến trúc bảo mật phù hợp. Với form công khai, vẫn cần xem xét abuse/spam, rate limits và xác minh theo nguy cơ.

Một token CSRF thường được **server sinh và xác minh**. Không hard-code một chuỗi bí mật dùng chung trong bài tĩnh rồi gọi đó là bảo vệ an toàn.

Cú pháp ô ẩn minh họa (giá trị phải được backend cung cấp và kiểm tra):

```html
<input
  type="hidden"
  name="csrfToken"
  value="TOKEN_DO_SERVER_SINH_CHO_YEU_CAU_HOP_LE"
>
```

**Đừng đưa placeholder này vào sản phẩm thật.** Server cần thực hiện cơ chế đầy đủ, xác định nguồn request và bảo vệ theo chính sách.

Bên cạnh đó:

- Xác thực/ủy quyền quyết định ai được phép thực hiện thao tác.
- Rate limiting giúp hạn chế spam/abuse.
- Ghi log phù hợp hỗ trợ phát hiện lỗi nhưng tránh rò rỉ dữ liệu cá nhân.
- Không dùng CAPTCHA như cách thay thế mọi lớp bảo vệ; nếu dùng cần phương án tiếp cận phù hợp.

## 40. CSS tùy chọn: làm rõ nhãn, hint, lỗi và focus

Form không cần CSS để giữ ngữ nghĩa, nhưng CSS có thể giúp bố cục dễ đọc.

```css
:root {
  font-family: system-ui, sans-serif;
  line-height: 1.5;
}

main {
  max-width: 44rem;
  margin-inline: auto;
  padding: 1rem;
}

form > div,
form > fieldset {
  margin-block: 1.25rem;
}

label {
  display: inline-block;
  font-weight: 600;
}

input:not([type="radio"]):not([type="checkbox"]),
select,
textarea {
  display: block;
  width: 100%;
  box-sizing: border-box;
  padding: 0.55rem;
  margin-block: 0.25rem;
  font: inherit;
}

fieldset label {
  font-weight: 400;
}

[aria-invalid="true"] {
  border: 2px solid #9b1b1b;
}

.field-error {
  color: #9b1b1b;
  font-weight: 600;
}

button {
  font: inherit;
  padding: 0.6rem 1rem;
}

:focus {
  outline: 3px solid #1a5fd1;
  outline-offset: 2px;
}

#error-summary {
  border: 2px solid #9b1b1b;
  padding: 1rem;
}
```

**Không dựa riêng vào màu đỏ:** Nội dung lỗi đã được viết thành chữ; màu/border chỉ giúp nhận diện thêm. Màu sắc trong ví dụ là lựa chọn minh họa cần **kiểm tra tương phản với nền thực**, không phải cam kết tự động đạt WCAG.

Khi CSS bị chặn, HTML ở phần 20/28 vẫn có label, hint và link sửa lỗi.

## 41. JavaScript nâng cấp: kiểm tra họ tên chỉ có khoảng trắng

Native `required` và `minlength` hỗ trợ nhiều kiểm tra cơ bản, nhưng quy tắc của dự án yêu cầu họ tên không chỉ gồm khoảng trắng. Có thể thêm một lớp validation **tùy chọn**, vẫn để form submit native khi hợp lệ.

Đoạn JS sau giả định markup phần 20 được gắn `id="registration-form"` trên `<form>`, và file được tải bằng `defer`. Nó không gọi `fetch`, không thay đường submit gốc và **không báo thành công**.

```javascript
const form = document.querySelector("#registration-form");
const nameInput = document.querySelector("#full-name");

function setNameError(text) {
  let error = document.querySelector("#full-name-error");

  if (text) {
    if (!error) {
      error = document.createElement("p");
      error.id = "full-name-error";
      error.className = "field-error";
      nameInput.insertAdjacentElement("afterend", error);
    }

    error.textContent = text;

    nameInput.setAttribute("aria-invalid", "true");
    nameInput.setAttribute(
      "aria-describedby",
      "full-name-hint full-name-error"
    );
  } else {
    if (error) error.remove();

    nameInput.removeAttribute("aria-invalid");
    nameInput.setAttribute(
      "aria-describedby",
      "full-name-hint"
    );
  }
}

nameInput.addEventListener("input", () => {
  if (nameInput.hasAttribute("aria-invalid") &&
      nameInput.value.trim().length >= 2) {
    setNameError("");
  }
});

form.addEventListener("submit", (event) => {
  const normalizedName = nameInput.value.trim();

  if (normalizedName.length < 2) {
    event.preventDefault();

    setNameError(
      "Họ và tên cần có ít nhất hai ký tự có nghĩa."
    );

    nameInput.focus();
  }

  // Khi hợp lệ, không preventDefault:
  // trình duyệt gửi form HTML đến server.
});
```

Để dùng với mẫu phần 20, thay:

```html
<form action="/dang-ky-tai-lieu" method="post">
```

bằng:

```html
<form
  id="registration-form"
  action="/dang-ky-tai-lieu"
  method="post"
>
```

và thêm external script vào `head`:

```html
<script src="/js/registration-enhance.js" defer></script>
```

**Ý nghĩa kỹ thuật:**

- Nếu JS bị lỗi, form vẫn có native validation và server-side validation.
- Nếu tên chỉ gồm khoảng trắng nhưng đủ ký tự, JS có thể báo trước khi gửi.
- Khi form thỏa mãn điều kiện, JS **không chiếm quyền submit**.
- Nếu email thiếu, native constraint validation có thể chặn trước `submit`; không cần JS tự tái triển khai mọi quy tắc.
- Lỗi được bổ sung bằng `textContent`, không diễn giải HTML đầu vào.
- Khi người dùng sửa đúng, JS xóa mô tả lỗi và trạng thái invalid theo quy tắc của ví dụ.
- Server vẫn **phải** kiểm tra họ tên và mọi trường.

Đây là **một enhancement nhỏ**, không phải framework quản lý form hoàn chỉnh. Nếu script chạy trên **trang lỗi được server render** đã có lỗi khác hoặc nút được thay động, cần điều chỉnh state/handler để không xóa nhầm thông báo server chưa được xử lý. Dù vậy, không cần JavaScript mới có đường sửa lỗi: trang response server ở phần 28 đã có.

## 42. Đừng dùng `novalidate` nếu chưa thiết kế cơ chế thay thế

Một mẫu thường thấy:

```html
<form action="/dang-ky-tai-lieu" method="post" novalidate>
```

`novalidate` yêu cầu bỏ native constraint validation khi submit theo quy tắc form tương ứng. Nó có thể hợp lý cho một hệ thống **custom validation được thiết kế/kiểm thử đầy đủ**, nhưng cũng có nguy cơ:

- Người dùng không nhận phản hồi native tức thời.
- Nếu JS bị lỗi, request vẫn có thể gửi dữ liệu rõ ràng sai.
- Hướng dẫn/nhãn không còn đi kèm thông báo mà tác giả kỳ vọng.
- Nếu server không render lỗi tốt, trải nghiệm sau submit kém.

Trong dự án này, **giữ native validation** và thêm hỗ trợ khi có nhu cầu. Server-side validation bắt buộc trong mọi trường hợp.

Không đặt `novalidate` chỉ để “JavaScript submit handler chắc chắn chạy”, vì điều đó đổi hành vi người dùng mà không giải quyết vấn đề ở gốc.

## 43. Khi nào nên dùng thông báo động `role="status"`?

Một nâng cấp có thể kiểm tra dữ liệu bổ sung từ API, ví dụ “địa chỉ email đã được dùng trong một yêu cầu chưa xử lý” nếu nghiệp vụ cho phép. Khi một request chạy:

```html
<p id="availability-status" role="status">
  Chưa kiểm tra thông tin bổ sung.
</p>
```

Script có thể cập nhật:

```javascript
const status = document.querySelector("#availability-status");

status.textContent = "Đang kiểm tra thông tin bổ sung…";

// Chỉ sau khi có phản hồi đáng tin:
// status.textContent = "Đã nhận kết quả kiểm tra.";
```

Nhưng:

- `role="status"` không tự tạo response từ server.
- Không công bố thông báo liên tục theo từng phím khi không cần thiết.
- Không báo “Đăng ký thành công” nếu mới chỉ kiểm tra email.
- Không đưa thông tin nhạy cảm như việc một email có tồn tại trong hệ thống ra công khai nếu điều đó gây rủi ro enumeration.
- `role="alert"` nên dành cho tình huống quan trọng phù hợp, không phải mọi input event.

Phân biệt **tên control**, **mô tả hướng dẫn**, **lỗi trường** và **trạng thái bất đồng bộ**; chúng có vai trò riêng trong accessibility tree.

## 44. Tránh chặn toàn bộ nút gửi khi chờ tài nguyên không liên quan

Một anti-pattern:

```javascript
window.addEventListener("load", () => {
  document.querySelector("#submit").disabled = false;
});
```

Nếu nút đã bị `disabled` ngay trong HTML, người dùng phải chờ cả ảnh và những tài nguyên tải trang mới được thao tác. Nếu JS lỗi, nút có thể không bao giờ được mở.

Với form HTML gốc, nên để nút submit **hoạt động ngay** khi đủ điều kiện. Nếu ứng dụng có bước đang gửi và cần ngăn nhấn lặp, việc vô hiệu hóa nút tạm thời phải có:

- Thông báo trạng thái rõ.
- Cách khôi phục nếu request lỗi.
- Cơ chế chống gửi trùng ở server, vì disable nút **không đủ** đảm bảo idempotency.
- Kiểm tra việc phần tử bị disabled có ảnh hưởng tới dữ liệu gửi hay không.

Đừng chờ `window.load` chỉ để gắn label hoặc chạy validation trên DOM đã có; dùng `defer` hoặc readiness phù hợp khi cần JS.

## 45. Tên truy cập và mô tả sau khi render lỗi

Với một input có:

```html
<label for="email">Email</label>
<p id="email-hint">Dùng địa chỉ liên hệ.</p>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-hint email-error"
>
<p id="email-error">Hãy nhập email hợp lệ.</p>
```

Cần kiểm tra computed accessibility:

| Thành phần | Kỳ vọng |
| --- | --- |
| Role | Textbox hoặc vai trò tương ứng với `type=email`. |
| Name | “Email”, lấy từ `label`. |
| Description | Nội dung hướng dẫn và thông báo lỗi theo tham chiếu. |
| State | Invalid khi `aria-invalid="true"`, những trạng thái native khác nếu có. |

**Không được giả định `aria-describedby` là nguồn tên chính.** Nếu input không có label, việc thêm description chưa sửa được vấn đề tên truy cập.

Nếu người dùng sửa lỗi, hãy kiểm tra lại sau khi thông báo bị bỏ: không được để `aria-describedby` trỏ tới ID đã xóa hoặc giữ `aria-invalid="true"` vì mã quên cập nhật.

## 46. DevTools: kiểm tra DOM thực tế, không chỉ View Source

Quy trình dùng Developer Tools trong trình duyệt:

1. Mở trang thử nghiệm, chọn **Inspect** trên input email.
2. Trong DOM/Elements, xác nhận `id` khớp `label[for]`.
3. Mở vùng **Accessibility** tương ứng.
4. Đọc **computed role, accessible name, description, invalid/required state**.
5. Submit dữ liệu sai để tới trạng thái lỗi.
6. Kiểm tra `aria-invalid` và ID ở `aria-describedby`.
7. Nhấn các link trong error summary.
8. Sau khi sửa, kiểm tra thông báo/ARIA có được cập nhật phù hợp.
9. Kiểm tra event listeners và DOM sau JavaScript enhancement.
10. Nếu input bị thay bằng script, so sánh lại quan hệ nhãn **sau thay DOM**.

Tên tab và giao diện DevTools có thể thay đổi theo phiên bản trình duyệt; dùng công cụ tương đương mà môi trường cung cấp.

**Đừng chỉ nhìn HTML nguồn**: server template có thể được dựng khác, browser parser có thể sửa cây, và JS có thể thay input/ID sau khi tải.

## 47. Kiểm tra bằng Console: ID và label

Phát hiện ID trùng:

```javascript
const ids = Array.from(
  document.querySelectorAll("[id]")
).map((element) => element.id);

const duplicates = ids.filter(
  (id, i) => id && ids.indexOf(id) !== i
);

console.log([...new Set(duplicates)]);
```

Kiểm tra nhãn native của control:

```javascript
const controls = document.querySelectorAll(
  "input:not([type='hidden']), select, textarea"
);

console.table(
  Array.from(controls).map((control) => ({
    tag: control.tagName.toLowerCase(),
    id: control.id,
    name: control.name,
    labels: Array.from(control.labels || [])
      .map((label) => label.textContent.trim())
      .join(" | "),
    required: control.required,
    invalid: control.getAttribute("aria-invalid"),
    describedby: control.getAttribute("aria-describedby")
  }))
);
```

**Giới hạn:** `control.labels` chỉ cho biết nhãn HTML native; computed accessible name còn có nguồn khác như `aria-labelledby`. Danh sách ID trùng giúp chẩn đoán nhưng không tự bảo đảm tên/mô tả đúng nghiệp vụ.

Với form lớn, công cụ tự động như axe-core hoặc WAVE có thể bổ sung kiểm tra, nhưng không chứng minh form **dễ hiểu hoàn toàn**. Cần đánh giá bằng tác vụ thật.

## 48. Kiểm thử bằng bàn phím

Với form của dự án, chỉ dùng bàn phím:

1. Dùng Tab để tới input họ tên.
2. Kiểm tra focus có thấy rõ và label tương ứng.
3. Nhập tên, tới email và chọn chủ đề.
4. Dùng phím phù hợp để mở select/chọn option.
5. Di chuyển qua nhóm radio bằng Tab và các phím mũi tên theo hành vi nền tảng.
6. Tới checkbox, dùng Space để chọn/bỏ chọn.
7. Tới nút gửi và kích hoạt bằng Enter/Space theo cơ chế native.
8. Khi có lỗi, dùng các link trong summary để tới trường liên quan.
9. Không có trạng thái focus bị kẹt trong một khung lỗi hoặc phần tử ẩn.
10. Phóng to chữ và thử lại khi thông báo lỗi dài hơn.

**Lưu ý:** Việc nhấn Tab không nhất thiết đi qua **từng radio trong cùng một nhóm** theo cùng cách ở mọi trình duyệt. Người dùng thường chọn radio trong nhóm bằng phím mũi tên, tùy nền tảng.

Nếu JavaScript tự focus lỗi, phải thử xem điều đó có giúp hay làm mất ngữ cảnh.

## 49. Kiểm thử với công nghệ hỗ trợ

Nếu có môi trường phù hợp, thử một tổ hợp trình đọc màn hình và trình duyệt thực, ví dụ NVDA trên Windows hoặc VoiceOver trên macOS/iOS.

Kiểm tra:

- Trang được công bố với tiêu đề phù hợp và vùng `main`.
- Heading `h1` nói rõ đây là form đăng ký nhận tài liệu.
- Input đọc tên trường và required state.
- Hướng dẫn không bị lặp quá mức và có liên hệ với đúng trường.
- Radio group công bố câu hỏi `legend` và các lựa chọn.
- Lỗi server được phát hiện qua heading/summary hoặc thông báo phù hợp.
- Trường lỗi có trạng thái invalid và nội dung sửa lỗi có thể đọc.
- Nút gửi có tên từ text, không chỉ “button”.
- Sau submit thành công thật, trang kết quả nói đúng trạng thái được xác nhận.
- Khi CSS/ảnh không tải, nội dung chính vẫn đầy đủ.

**Không kết luận chỉ dựa vào một screen reader** rằng tất cả môi trường sẽ đọc giống nhau. Ghi lại trình duyệt, hệ điều hành, phiên bản và bước tái hiện.

## 50. Kiểm thử mạng chậm, lỗi tài nguyên và không JavaScript

Một ma trận đơn giản:

| Kịch bản | Thao tác kiểm thử | Kỳ vọng |
| --- | --- | --- |
| CSS lỗi | Chặn stylesheet | Form còn label, hướng dẫn và thứ tự hợp lý. |
| JS không tải | Chặn file enhancement | Native validation và POST vẫn có thể hoạt động. |
| Tắt scripting | Tắt JavaScript | Nút vẫn là `type=submit`, không chỉ icon click. |
| Ảnh lỗi | Chặn mọi ảnh trang trí | Nội dung form không mất thông tin. |
| Mạng chậm | Throttle tải trang | Không phải chờ ảnh/font mới nhập form được. |
| Email sai | Gõ `ban-khong-hop-le` | Trình duyệt báo lỗi hoặc server phản hồi đúng. |
| Họ tên toàn khoảng trắng | Nhập vài dấu cách | JS có thể cảnh báo; server bắt buộc từ chối. |
| Thiếu radio | Không chọn kênh | Native/group validation, hoặc server từ chối. |
| Sai code `topic` | Tạo request ngoài browser | Server từ chối giá trị không trong allowlist. |
| Server trả lỗi | Giả lập response error | Không báo thành công; giữ dữ liệu phù hợp. |
| Network rớt sau POST | Ngắt mạng lúc gửi | Không suy “chưa gửi/đã gửi” khi chưa xác minh. |
| Submit hai lần | Gửi lặp cùng ý định | Backend có hành vi chống trùng phù hợp. |
| Zoom 200% | Phóng to chữ | Label, lỗi và nút không bị che/cắt nghiêm trọng. |
| Trình đọc màn hình | Nghe tên/mô tả | Tên và trạng thái khớp nội dung hiện. |

Để kiểm thử backend, cần môi trường thử nghiệm hoặc giả lập có chủ đích; không thử gửi dữ liệu thật lên dịch vụ không do bạn kiểm soát.

## 51. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Sửa |
| --- | --- | --- |
| Placeholder thay label | Người dùng mất tên trường khi gõ | Dùng `<label>` nhìn thấy. |
| `for` không trùng `id` | Nhãn không liên kết đúng | Đồng bộ ID và for. |
| Hai trường dùng cùng ID | Label/ARIA liên kết nhầm | Mỗi instance có ID duy nhất. |
| Input có `name` nhưng không có label | Data gửi được, trợ năng kém | Thêm label đúng. |
| Radio không có legend | Không biết nhóm đang hỏi gì | `fieldset/legend`. |
| `required` chỉ được thể hiện bằng màu | Một số người dùng không nhận ra | Ghi “(bắt buộc)” bằng chữ. |
| `type=text` cho email và không có kiểm tra | Mất hỗ trợ native | Dùng `type=email`, kiểm tra server. |
| Tưởng `type=email` xác minh được hộp thư | Báo kết quả sai | Phân biệt cú pháp và xác thực. |
| Họ tên khoảng trắng vẫn qua `required` | Không đạt rule nghiệp vụ | Trim/validate server. |
| Mọi lỗi cùng câu “Sai” | Người dùng không biết sửa gì | Lỗi theo trường, chỉ cách sửa. |
| Chỉ viền đỏ | Thiếu thông tin cho một số người dùng | Chữ lỗi và ARIA phù hợp. |
| `aria-invalid=true` luôn có từ lúc tải | Control bị công bố sai trạng thái | Chỉ đặt sau khi có lỗi. |
| `aria-describedby` trỏ ID không tồn tại | Mô tả không được liên kết | Tạo ID đúng, giữ đồng bộ. |
| `aria-describedby` được dùng thay label | Input vẫn không có tên rõ | Dùng label hoặc nguồn tên hợp lệ. |
| Summary chỉ có text, không link | Khó tìm trường sai | Link tới ID trường. |
| Summary dùng role alert cho mọi lần gõ | Thông báo gây gián đoạn | Chỉ thông báo khi thật cần. |
| Sau lỗi server xóa hết input | Người dùng phải nhập lại | Render lại giá trị an toàn. |
| Sau lỗi re-render mật khẩu/token | Rủi ro lộ thông tin | Không lưu/điền lại bí mật. |
| Dữ liệu được chèn raw vào HTML | Nguy cơ XSS | Escape theo ngữ cảnh, dùng textContent. |
| Form chỉ gửi bằng `onclick` | Không dùng được khi JS lỗi | `type=submit` và action/method thật. |
| Dùng `novalidate` mà không có cơ chế khác | Mất phản hồi native | Giữ native hoặc xây/QA thay thế đầy đủ. |
| Click là báo “Đăng ký thành công” | Chưa có xác nhận server | Chờ kết quả nghiệp vụ. |
| Mạng lỗi là nói “Chưa gửi” | Có thể server đã nhận | Nêu không xác nhận được, cho cách kiểm tra. |
| Disable nút từ HTML rồi chỉ JS bật | JS lỗi làm nút vĩnh viễn không hoạt động | Nút nền hoạt động, nâng cấp có chọn lọc. |
| Frontend kiểm tra đủ thì khỏi server | Có thể bỏ qua validation | Server là nguồn kiểm tra cuối. |
| Error summary luôn focus lại khi gõ | Người dùng bị ngắt thao tác | Chỉ quản lý focus theo tình huống. |
| Chỉ thử khi mạng nhanh | Không phát hiện lỗi tải | Thử offline, chậm, 404/500, retry. |

## 52. Bài thực hành A–H: cấu trúc HTML

Mỗi bài là **tình huống độc lập** trong dự án form học WEB_HTML. Không cộng dồn dữ kiện của bài trước vào bài sau, trừ khi đề nêu rõ.

**Bài A — Nhãn.** Viết một ô email có label nhìn thấy, `type=email`, `required`, `autocomplete` và `name` phục vụ backend.

**Bài B — Hướng dẫn.** Thêm đoạn “Dùng email bạn có thể nhận phản hồi” cho ô A. Dùng thuộc tính nào để liên kết hướng dẫn với input? Hướng dẫn đó có thay thế label không?

**Bài C — Trường tên.** Viết trường họ và tên bắt buộc, có giới hạn tối đa 80 ký tự và gợi ý tên dùng khi nhận tài liệu. Máy chủ còn phải kiểm tra quy tắc gì mà `required` chưa làm được?

**Bài D — Select.** Viết chọn một chủ đề với mã `structure` và `forms`; người học phải chủ động chọn, không dùng giá trị thật làm mặc định.

**Bài E — Radio.** Viết nhóm radio “Qua email” / “Liên kết tải trên trang”, có câu hỏi chung và thuộc cùng `name`.

**Bài F — Ghi chú.** Viết `textarea` không bắt buộc, tối đa 500 ký tự và hint. Có nên thêm `required` không?

**Bài G — Checkbox.** Viết một checkbox xác nhận mục đích sử dụng dữ liệu theo giả định của form. Tại sao chỉ ghi “Tôi đồng ý” chưa đủ?

**Bài H — Submit.** Chỉ có `<button type="button" onclick="send()">Gửi</button>`. Hãy sửa để vẫn gửi được khi JavaScript bị tắt và giải thích vai trò của server.

## 53. Bài thực hành I–P: thông báo lỗi

**Bài I — Error inline.** Sau POST, server xác định email `ban-khong-hop-le` sai định dạng. Viết label, hint, input có `aria-invalid`, `aria-describedby` và lỗi bên dưới.

**Bài J — Error summary.** Server trả hai lỗi: thiếu họ tên và chưa chọn chủ đề. Viết một summary có heading và hai link tới `#full-name`, `#topic`.

**Bài K — Sửa lỗi.** Người dùng sửa email; JavaScript xóa thông báo lỗi nhưng giữ `aria-describedby="email-hint email-error"` và `aria-invalid="true"`. Có vấn đề gì?

**Bài L — Native validation.** Form có `required` và `type=email`. Khi email trống, vì sao listener `submit` có thể không được gọi? Nếu cần quan sát input invalid, dùng sự kiện nào và vì sao phải chú ý capture?

**Bài M — Nhãn với placeholder.** Ô chỉ có `placeholder="Email"`. Nêu hai lý do chưa đủ và viết hướng sửa.

**Bài N — Server errors.** Trình duyệt đã chấp nhận form nhưng server từ chối vì `fullName="   "`. Có nên coi là lỗi mạng hoặc lỗi email không? Lời báo nào hữu ích?

**Bài O — Giữ dữ liệu.** Sau lỗi email, người dùng đã chọn `topic=forms`, `delivery=email` và có ghi chú. Những trường này nên được xử lý ra sao khi render lại form?

**Bài P — Focus.** Trang có summary ở đầu form với `tabindex="-1"` nhưng JavaScript không chạy. Summary có tự nhận focus không? Người dùng còn cách nào tới trường lỗi?

## 54. Bài thực hành Q–X: độ tin cậy và kiểm thử

**Bài Q — Thành công giả.** Một listener click đổi text thành “Đăng ký thành công!” trước khi server xử lý. Vì sao sai? Sửa các trạng thái.

**Bài R — Mất mạng.** Người dùng gửi form, server có thể đã nhận nhưng trình duyệt bị timeout. UI có nên chắc chắn báo “chưa gửi” không? Nêu phương án.

**Bài S — `novalidate`.** Một nhóm thêm `novalidate` chỉ để lắng nghe `submit` trong JS. Hãy giải thích rủi ro và đề xuất lựa chọn phù hợp cho dự án.

**Bài T — ID trùng.** Component đăng ký được nhân đôi, cả hai có `id="email"`. Điều gì hỏng và cách sửa?

**Bài U — XSS.** Backend nối trực tiếp nội dung họ tên do người dùng nhập vào `value="..."` của HTML error response. Nêu rủi ro và phương án.

**Bài V — Lỗi giao dịch.** Form gửi thành công ở mức HTTP nhưng server trả trạng thái “đã nhận yêu cầu, chờ xác nhận”. Có được ghi “Đã có chỗ học” không?

**Bài W — Offline.** Khi không kết nối, có thể hứa “Yêu cầu sẽ tự gửi khi online” nếu hệ thống không có cơ chế lưu và đồng bộ không? Cách viết thay thế?

**Bài X — Kiểm thử.** Liệt kê tối thiểu tám tình huống cần kiểm tra cho form này, gồm trợ năng và lỗi tài nguyên.

## 55. Đáp án tự đối chiếu A–X

### A. Email có label và ràng buộc

```html
<label for="email">Địa chỉ email (bắt buộc)</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required
>
```

`name` phục vụ dữ liệu gửi, `id` phục vụ liên kết `for`.

### B. Hint không thay label

```html
<label for="email">Địa chỉ email</label>
<p id="email-hint">Dùng email bạn có thể nhận phản hồi.</p>
<input
  id="email"
  name="email"
  type="email"
  aria-describedby="email-hint"
  required
>
```

`aria-describedby` cung cấp mô tả bổ sung. Label vẫn xác định tên điều khiển.

### C. Họ tên và kiểm tra server

```html
<label for="full-name">Họ và tên (bắt buộc)</label>
<p id="name-hint">Dùng tên muốn nhận tài liệu.</p>
<input
  id="full-name"
  name="fullName"
  type="text"
  autocomplete="name"
  maxlength="80"
  required
  aria-describedby="name-hint"
>
```

Máy chủ phải kiểm tra tên sau trim không chỉ gồm khoảng trắng, giới hạn/định dạng theo chính sách và xử lý an toàn.

### D. Chọn chủ đề

```html
<label for="topic">Chủ đề (bắt buộc)</label>
<select id="topic" name="topic" required>
  <option value="">-- Chọn chủ đề --</option>
  <option value="structure">Cấu trúc HTML</option>
  <option value="forms">Biểu mẫu</option>
</select>
```

Option rỗng yêu cầu người dùng chủ động chọn, server vẫn kiểm tra allowlist.

### E. Radio có nhóm

```html
<fieldset>
  <legend>Hình thức nhận tài liệu (bắt buộc)</legend>
  <input id="d-email" name="delivery"
         type="radio" value="email" required>
  <label for="d-email">Qua email</label>

  <input id="d-link" name="delivery"
         type="radio" value="link">
  <label for="d-link">Liên kết tải trên trang</label>
</fieldset>
```

### F. Textarea tùy chọn

```html
<label for="notes">Ghi chú thêm (không bắt buộc)</label>
<p id="notes-hint">Tối đa 500 ký tự.</p>
<textarea id="notes" name="notes"
          rows="4" maxlength="500"
          aria-describedby="notes-hint"></textarea>
```

Không thêm `required` khi trường thực sự tùy chọn.

### G. Checkbox cụ thể

```html
<input id="consent" name="consent"
       type="checkbox" value="yes" required>
<label for="consent">
  Tôi đồng ý để hệ thống dùng email này
  nhằm phản hồi yêu cầu nhận tài liệu.
</label>
```

Đây là xác nhận giả định của bài; trong sản phẩm thật, quyết định thu thập đồng ý phụ thuộc mục đích và quy định cụ thể. Chỉ “Tôi đồng ý” không nói người dùng đồng ý điều gì.

### H. Submit native

```html
<form action="/dang-ky-tai-lieu" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi yêu cầu</button>
</form>
```

Không có `onclick` bắt buộc. Máy chủ phải triển khai endpoint và xử lý kết quả.

### I. Lỗi email sau POST

```html
<label for="email">Email</label>
<p id="email-hint">Dùng địa chỉ có thể nhận phản hồi.</p>
<input id="email" name="email" type="email"
       value="ban-khong-hop-le"
       aria-invalid="true"
       aria-describedby="email-hint email-error"
       required>
<p id="email-error">
  Hãy nhập email hợp lệ, ví dụ ban@example.org.
</p>
```

Giá trị ví dụ đã cố định; dữ liệu thực tế phải escape ở server.

### J. Summary hai lỗi

```html
<div id="error-summary" tabindex="-1"
     aria-labelledby="errors-heading">
  <h2 id="errors-heading">Có 2 vấn đề cần sửa</h2>
  <ul>
    <li><a href="#full-name">Nhập họ và tên.</a></li>
    <li><a href="#topic">Chọn chủ đề quan tâm.</a></li>
  </ul>
</div>
```

Form phải có các target ID đúng để link hoạt động.

### K. Xóa lỗi phải đồng bộ

Cần bỏ `aria-invalid="true"` hoặc cập nhật trạng thái phù hợp, đồng thời xóa `email-error` khỏi `aria-describedby` nếu phần tử lỗi đã bị xóa. Giữ `email-hint` để mô tả vẫn còn.

### L. Native chặn submit trước handler

Form không `novalidate` thường kiểm tra ràng buộc trước khi phát submit event. Khi email trống/sai kiểu, browser có thể không phát `submit`. `invalid` được phát trên control và không bubble theo cách bình thường; có thể nghe từ form ở **capture phase**:

```javascript
form.addEventListener("invalid", (event) => {
  console.log(event.target.name);
}, true);
```

### M. Placeholder không đủ

Placeholder có thể biến mất khi nhập và thường không là nhãn nhìn thấy ổn định. Dùng `label for/id`, để placeholder làm ví dụ nếu có ích.

### N. Tên toàn khoảng trắng

Đây là **lỗi quy tắc dữ liệu nghiệp vụ** ở server, không phải lỗi email hay lỗi mạng. Hiển thị cạnh trường họ tên: “Họ và tên không thể chỉ gồm khoảng trắng. Vui lòng nhập tên có nghĩa.”

### O. Giữ dữ liệu phù hợp

Render lại `topic=forms` bằng `selected`, `delivery=email` bằng `checked`, và nội dung ghi chú đã escape vào `textarea`; tránh xóa dữ liệu không sai. Không tự điền lại bí mật nhạy cảm.

### P. Summary không tự focus

`tabindex="-1"` chỉ cho phép focus bằng cơ chế phù hợp, **không tự chuyển focus**. Khi không JS, summary ở đầu form có heading và link dẫn tới ID trường, người dùng có thể đọc/navigate đến đó. Nếu muốn auto-focus, phải viết/kiểm thử script riêng.

### Q. Không báo thành công sớm

Click chỉ kích hoạt thao tác. Phải phân biệt **chưa gửi**, **đang gửi**, **server trả lỗi validation**, **chưa thể xác nhận vì mạng**, **đã được server xác nhận theo trạng thái thật**. Không nói thành công khi chưa có response nghiệp vụ.

### R. Mất mạng sau POST

Không thể khẳng định chưa gửi vì server có thể đã xử lý trước khi response mất. Nên nói “Chưa thể xác nhận kết quả; hãy kiểm tra trạng thái hoặc liên hệ hỗ trợ”, và có cơ chế tránh gửi trùng nếu nghiệp vụ yêu cầu.

### S. `novalidate`

Nó bỏ native constraint validation khi submit. Trong dự án, giữ `required`/`type=email` và native behavior, thêm JS tùy chọn; server vẫn kiểm tra. Chỉ dùng `novalidate` khi đã thay thế đầy đủ trải nghiệm validation và kiểm thử kỹ.

### T. ID trùng

`label for="email"` và `aria-describedby` có thể trỏ nhầm instance. Cấp ID duy nhất cho mỗi form/control, cập nhật mọi tham chiếu tương ứng.

### U. Render HTML an toàn

Nối raw user input vào thuộc tính có nguy cơ phá markup và XSS. Phải escape đúng ngữ cảnh thuộc tính HTML trong template server, và dùng `textContent` cho nội dung text trên client. Native validation không bảo vệ chống injection.

### V. Chỉ mới nhận yêu cầu

Không được viết “Đã có chỗ học” nếu server chỉ xác nhận đã nhận yêu cầu và vẫn chờ xử lý. Thông báo đúng là “Yêu cầu đã được ghi nhận, đang chờ xác nhận” nếu phù hợp với trạng thái thực.

### W. Offline không có queue

Không hứa tự gửi nếu ứng dụng không có cơ chế lưu và đồng bộ được kiểm chứng. Nên viết “Không thể kết nối để gửi yêu cầu. Chưa có xác nhận từ máy chủ. Hãy kiểm tra kết nối và thử lại hoặc kiểm tra trạng thái.”

### X. Bộ kiểm thử

Có thể chọn ít nhất tám tình huống: (1) nhãn/for/id đúng; (2) required/email sai; (3) thiếu radio; (4) tên chỉ khoảng trắng; (5) server trả validation errors; (6) giữ giá trị sau lỗi; (7) keyboard/focus; (8) screen reader name/description; (9) CSS/JS bị chặn; (10) mạng chậm/lỗi; (11) submit hai lần; (12) zoom/mobile; (13) ID trùng sau clone; (14) bảo vệ XSS/CSRF và kiểm tra server-side.

## 56. Checklist nghiệm thu sản phẩm cuối

### Cấu trúc HTML

- [ ] `<!doctype html>` và `<html lang="vi">` có mặt khi tạo trang hoàn chỉnh.
- [ ] Trang có `<main>` và `<h1>` mô tả mục đích đăng ký.
- [ ] Mọi control có tên truy cập từ label hoặc cơ chế phù hợp, **không chỉ placeholder**.
- [ ] Mỗi cặp `for/id` khớp; các ID duy nhất.
- [ ] Nhóm radio có `fieldset/legend`.
- [ ] Control có `name` đúng hợp đồng dữ liệu gửi.
- [ ] Form có `action` và `method` phù hợp; nút gửi là `type=submit`.
- [ ] Không có content quan trọng chỉ nằm trong ảnh/CSS/JS.

### Hướng dẫn và ràng buộc

- [ ] Trường bắt buộc được nêu rõ bằng chữ và `required` theo ngữ nghĩa native.
- [ ] Email có `type=email` và `autocomplete=email` khi phù hợp.
- [ ] Họ tên có hướng dẫn; quy tắc khoảng trắng được kiểm tra ở server.
- [ ] Select có trạng thái chưa chọn phù hợp.
- [ ] Hướng dẫn có ID tồn tại và được liên kết qua `aria-describedby` khi cần.
- [ ] Ghi chú tùy chọn không bị đánh dấu required sai.
- [ ] Không thêm `novalidate` nếu chưa có cơ chế thay thế đã được kiểm thử.

### Thông báo lỗi và khả năng tiếp cận

- [ ] Lỗi có chữ mô tả **vấn đề và cách sửa**, không chỉ viền/màu.
- [ ] Server error response có summary hoặc phương án tổng hợp dễ tìm.
- [ ] Summary link tới đúng ID của từng trường sai.
- [ ] Trường lỗi có `aria-invalid` và tham chiếu mô tả phù hợp.
- [ ] Sau khi sửa, lỗi và ARIA state được cập nhật đồng bộ.
- [ ] Focus không bị chuyển tùy tiện khiến người dùng mất vị trí.
- [ ] Không dùng alert/live region cho từng phím không cần thiết.
- [ ] Tên input, mô tả, required, invalid được kiểm tra trong Accessibility pane và bằng công nghệ hỗ trợ khi có thể.
- [ ] Các thông báo không lặp hoặc mâu thuẫn với text hiển thị.

### Độ bền và bảo mật

- [ ] Khi tắt JS, form vẫn có đường submit native tới backend thực.
- [ ] Khi CSS, ảnh/font tải lỗi, label và hướng dẫn vẫn đọc được.
- [ ] Backend kiểm tra lại mọi ràng buộc và mã option theo allowlist.
- [ ] Giá trị form được bảo toàn phù hợp sau lỗi, không tự điền lại bí mật.
- [ ] Dữ liệu người dùng được escape đúng ngữ cảnh HTML.
- [ ] Có đánh giá CSRF, xác thực, rate limiting và quyền riêng tư theo kiến trúc thật.
- [ ] Không báo đăng ký thành công chỉ từ click hoặc từ `window.load`.
- [ ] Khi mạng lỗi sau gửi, không kết luận mù quáng về kết quả.
- [ ] Khi nghiệp vụ có thể tạo bản ghi trùng, server có cơ chế xử lý phù hợp.
- [ ] Trang xác nhận thể hiện trạng thái mà server thực sự xác minh.
- [ ] Đã thử mobile, zoom, bàn phím, thông báo lỗi và tải chậm.

## 57. Tài liệu tiêu chuẩn và hướng dẫn đọc thêm

Các đường dẫn này giúp đối chiếu ngữ nghĩa và cách kiểm tra. Bài vẫn có ví dụ, quy trình và đáp án tự chứa.

- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): form, label, input, fieldset, legend, validation và thuật toán submit.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): `action`, `method`, `enctype` và ý nghĩa biểu mẫu.
- [MDN — `<label>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/label): explicit/implicit label và `for/id`.
- [MDN — `<fieldset>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/fieldset): nhóm các điều khiển.
- [MDN — `<legend>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/legend): tên nhóm trong fieldset.
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): native validation, validity state và giới hạn.
- [MDN — `HTMLFormElement.checkValidity()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity): kiểm tra hợp lệ.
- [MDN — `HTMLFormElement.reportValidity()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): yêu cầu phản hồi native.
- [MDN — `aria-describedby`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-describedby): mô tả bổ sung cho element.
- [MDN — `aria-invalid`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-invalid): đánh dấu control không hợp lệ theo trạng thái.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn, nhóm và thông báo lỗi.
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): hướng dẫn nhập và required fields.
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/): cách trình bày/kiểm tra lỗi biểu mẫu.
- [W3C WAI — Labels](https://www.w3.org/WAI/tutorials/forms/labels/): nhãn và quan hệ với control.
- [W3C — Accessible Name and Description Computation](https://www.w3.org/TR/accname-1.2/): tên và mô tả truy cập của phần tử.
- [MDN — HTTP 303 See Other](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303): mẫu redirect sau POST khi phù hợp.
- [MDN — HTTP 422 Unprocessable Content](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/422): một lựa chọn cho lỗi dữ liệu hợp lệ về cú pháp request nhưng không xử lý được.
- [OWASP — Cross Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): các chiến lược bảo vệ CSRF phù hợp kiến trúc.

**Ghi nhớ:** Biểu mẫu đăng ký tốt bắt đầu từ **HTML native có nhãn nhìn thấy, hướng dẫn riêng, `fieldset/legend` cho nhóm và `type=submit` với `action/method` thật**. `required` và `type=email` giúp người dùng phát hiện lỗi sớm, nhưng **máy chủ luôn phải kiểm tra lại**. Khi có lỗi, trả văn bản cụ thể ở **summary và cạnh trường**, liên kết bằng `aria-describedby`, đánh dấu `aria-invalid` đúng trạng thái và giữ dữ liệu an toàn để sửa. JavaScript chỉ nên **nâng cấp**, không được thay đường submit duy nhất; khi request lỗi, không giả định kết quả, và chỉ báo đăng ký thành công khi server xác nhận. Kiểm tra DOM, computed accessibility, bàn phím, trình đọc màn hình và tình huống không CSS/JS/mạng để bảo đảm form thực sự dùng được.
