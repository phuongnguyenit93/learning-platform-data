# Constraint validation và các điều kiện khiến điều khiển không hợp lệ

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM, tải tài nguyên và cung cấp sẵn nhiều hành vi tương tác. Một biểu mẫu được viết bằng HTML chuẩn có thể **nhập, kiểm tra ràng buộc cơ bản và gửi dữ liệu** ngay cả khi JavaScript tải chậm hoặc không chạy.

Ở chương **Xác thực và gửi biểu mẫu**, kỹ thuật **constraint validation** giúp trình duyệt xác định một số điều khiển có thỏa mãn ràng buộc HTML hay không: trường bắt buộc đã có giá trị chưa, email có đúng cú pháp cơ bản không, số nằm trong khoảng cho phép không, chuỗi có khớp `pattern` không… Cơ chế này cải thiện trải nghiệm điền biểu mẫu nhưng **không phải biện pháp bảo mật và không thay thế kiểm tra phía máy chủ**.

Chúng ta sẽ học theo hướng “đọc một điều khiển và dự đoán đúng trạng thái”: ràng buộc nào áp dụng, tại sao giá trị bị coi là không hợp lệ, trình duyệt phản hồi thế nào và khi nào quy trình gửi bị ngăn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích constraint validation của HTML và phân biệt **trạng thái hợp lệ của điều khiển** với **việc máy chủ chấp nhận dữ liệu**.
2. Dùng đúng `required`, `type`, `minlength`, `maxlength`, `pattern`, `min`, `max` và `step` trên các loại điều khiển phù hợp.
3. Đọc các cờ `ValidityState` như `valueMissing`, `typeMismatch`, `patternMismatch`, `rangeUnderflow`, `stepMismatch` và `customError`.
4. Giải thích các trường hợp **không tham gia constraint validation**: `input type="hidden"`, điều khiển `disabled` và những trường hợp `readonly` theo quy tắc áp dụng.
5. Quan sát `willValidate`, `validity`, `validationMessage` và sử dụng `checkValidity()`, `reportValidity()`, `setCustomValidity()`.
6. Phân biệt hành vi `novalidate`, `formnovalidate`, `requestSubmit()` và `submit()`.
7. Tạo thông báo lỗi dễ hiểu, liên kết được với điều khiển và vẫn hỗ trợ người dùng bàn phím/công nghệ hỗ trợ.
8. Kiểm thử một form hoàn chỉnh trong trình duyệt và nêu rõ **những kiểm tra bắt buộc phải có ở backend**.

## 2. Constraint validation là gì?

*Constraint validation* là cơ chế của HTML giúp trình duyệt **đánh giá các ràng buộc áp dụng cho điều khiển biểu mẫu**. Ràng buộc có thể đến từ loại input, thuộc tính HTML hoặc thông báo tùy chỉnh do JavaScript đặt.

Ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email"
         type="email" required>

  <button type="submit">Đăng ký</button>
</form>
```

Trong ví dụ, `required` tạo yêu cầu nhập giá trị và `type="email"` tạo quy tắc kiểm tra **cú pháp email cơ bản**. Khi người dùng kích hoạt nút gửi theo quy trình HTML thông thường:

- Nếu trường trống, trình duyệt có thể chặn gửi vì `valueMissing`.
- Nếu nhập một chuỗi không đúng cú pháp email, trình duyệt có thể chặn gửi vì `typeMismatch`.
- Nếu cú pháp được chấp nhận, quy trình có thể tiếp tục gửi tới `/dang-ky`, nhưng **máy chủ vẫn phải kiểm tra** dữ liệu, tài khoản có tồn tại không và các điều kiện nghiệp vụ.

Không nên hiểu chữ *valid* là “email thực sự nhận được thư” hoặc “người dùng có quyền đăng ký”. Nó chỉ nói các **ràng buộc đã khai báo và đang được áp dụng** không phát hiện lỗi.

### 2.1. Ba tầng cần phân biệt

| Tầng | Đang kiểm tra điều gì? | Ví dụ |
| --- | --- | --- |
| **HTML constraint validation** | Điều khiển có thỏa các quy tắc có thể xác định trong trình duyệt không? | Email đúng hình thức, số lượng từ 1 đến 5. |
| **Kiểm tra nghiệp vụ** | Dữ liệu có phù hợp sản phẩm/tình huống thực tế không? | Suất học còn chỗ, ngày hẹn là ngày làm việc. |
| **Xác thực và phân quyền phía máy chủ** | Người gửi là ai và có được phép thực hiện hành động không? | Chỉ chủ tài khoản được sửa thông tin của mình. |

Một input `type="number" min="1" max="5"` có thể chấp nhận giá trị `3` theo HTML, nhưng backend vẫn có thể từ chối nếu chỉ còn một sản phẩm trong kho. Các tầng kiểm tra **bổ sung nhau**, không thay thế nhau.

## 3. Điều khiển có phải ứng viên được kiểm tra không?

Không phải mọi phần tử nằm trong `form` đều được constraint validation kiểm tra. HTML xác định **điều khiển có tham gia kiểm tra** hay không trước khi xét từng ràng buộc.

Ví dụ:

```html
<form action="/luu" method="post">
  <input type="hidden" name="source" value="course">

  <label for="display-name">Tên hiển thị</label>
  <input id="display-name" name="display_name"
         required minlength="3">

  <button type="submit">Lưu</button>
</form>
```

`input type="hidden"` có thể **được gửi**, nhưng **không tham gia constraint validation**. Ngược lại, ô tên hiển thị có thể bị kiểm tra `required` và `minlength`.

### 3.1. `willValidate`

Trong DOM, `willValidate` cho biết phần tử có là ứng viên của constraint validation tại thời điểm kiểm tra hay không:

```js
const nameInput = document.querySelector("#display-name");
console.log(nameInput.willValidate); // true trong cấu hình ví dụ.
```

Các trường hợp cần nhớ:

| Điều khiển/trạng thái | Thường tham gia constraint validation? | Lý do |
| --- | --- | --- |
| `input type="text"` đang hoạt động | Có | Có thể áp dụng các ràng buộc như `required`, `minlength`. |
| `input type="email"` đang hoạt động | Có | Có thể áp dụng `required`, `typeMismatch`, `pattern`. |
| `input type="number"` đang hoạt động | Có | Có thể áp dụng `min`, `max`, `step` và `required`. |
| `select` hoặc `textarea` đang hoạt động | Có | Có quy tắc kiểm tra phù hợp với loại phần tử. |
| `input type="hidden"` | Không | Hidden state bị loại khỏi constraint validation. |
| `input type="button"`, `reset` hoặc `submit` | Thông thường không | Không phải trường cần kiểm tra giá trị người dùng nhập. |
| Điều khiển có `disabled` | Không | Bị vô hiệu hóa, không tham gia kiểm tra. |
| Input hoặc textarea có `readonly` trong trạng thái hỗ trợ | Thông thường không | Trường chỉ đọc bị loại khỏi quá trình constraint validation theo quy tắc áp dụng. |

**Quan trọng:** `willValidate === false` **không** có nghĩa trường sẽ không được gửi. Hidden input và nhiều input `readonly` vẫn có thể tạo entry `name/value` trong request. Chuyện “kiểm tra hợp lệ” và chuyện “được gửi” là hai cơ chế khác nhau.

## 4. Tổng quan `ValidityState` và các lý do không hợp lệ

Khi một điều khiển là ứng viên kiểm tra, trình duyệt cung cấp đối tượng `validity` kiểu `ValidityState`. Những cờ boolean trong đối tượng mô tả **nguyên nhân** có thể khiến giá trị không hợp lệ.

| Cờ | Khi nào thường là `true`? | Ví dụ |
| --- | --- | --- |
| `valueMissing` | Điều khiển bắt buộc nhưng chưa có giá trị/lựa chọn thỏa quy tắc. | Email `required` trống, checkbox bắt buộc chưa chọn. |
| `typeMismatch` | Giá trị không đúng cú pháp của loại input có quy tắc kiểm tra kiểu, nổi bật là `email` và `url`. | `type="email"` nhập `abc`. |
| `patternMismatch` | Chuỗi không khớp biểu thức `pattern` hợp lệ trên loại input có hỗ trợ. | Mã tài khoản chỉ cho chữ và số nhưng chứa dấu cách. |
| `tooShort` | Dữ liệu do người dùng cung cấp ngắn hơn `minlength` áp dụng. | Trường yêu cầu tối thiểu 5 đơn vị độ dài nhưng nhập `abc`. |
| `tooLong` | Dữ liệu do người dùng cung cấp vượt `maxlength` áp dụng. | Trường giới hạn 10 đơn vị nhưng nhập dài hơn. |
| `rangeUnderflow` | Giá trị thấp hơn `min` hợp lệ trên loại điều khiển hỗ trợ khoảng. | Số lượng `min="2"` nhưng nhập `1`. |
| `rangeOverflow` | Giá trị lớn hơn `max` hợp lệ. | Số lượng `max="10"` nhưng nhập `11`. |
| `stepMismatch` | Giá trị không nằm trên các bước hợp lệ do `step` và cơ sở bước xác định. | `min="2" step="2"` nhưng nhập `3`. |
| `badInput` | Trình duyệt không thể chuyển đầu vào người dùng sang giá trị thuộc kiểu yêu cầu. | Điều khiển số có nội dung không chuyển được thành số. |
| `customError` | JavaScript đã đặt thông báo lỗi tùy chỉnh không rỗng bằng `setCustomValidity()`. | Hai ô xác nhận email không giống nhau. |
| `valid` | Không còn cờ lỗi áp dụng nào đang bật. | Một email hợp cú pháp, thỏa các ràng buộc khác. |

Một điều khiển có thể **vi phạm nhiều ràng buộc cùng lúc**. Ví dụ một số vừa lớn hơn `max`, vừa sai bước `step`. Không nên cho rằng luôn chỉ tồn tại duy nhất một cờ lỗi.

### 4.1. Xem trạng thái trong Console

```html
<label for="age">Tuổi</label>
<input id="age" name="age" type="number"
       min="18" max="65" step="1" required>
```

```js
const age = document.querySelector("#age");

console.log(age.willValidate);
console.log(age.validity.valid);
console.log(age.validity.valueMissing);
console.log(age.validity.rangeUnderflow);
console.log(age.validity.rangeOverflow);
console.log(age.validity.stepMismatch);
console.log(age.validationMessage);
```

`validationMessage` là thông báo được trình duyệt tạo cho trạng thái không hợp lệ hoặc thông báo tùy chỉnh. **Không dựa vào chuỗi này để viết logic**, vì văn bản và ngôn ngữ có thể khác nhau giữa trình duyệt và cấu hình người dùng. Hãy dựa vào **cờ `validity`** hoặc các quy tắc nghiệp vụ đã định nghĩa.

## 5. `required` và `valueMissing`

`required` là thuộc tính boolean chỉ rằng giá trị/lựa chọn **không được thiếu** theo quy tắc của loại điều khiển hỗ trợ.

```html
<label for="full-name">Họ và tên (bắt buộc)</label>
<input id="full-name" name="full_name" required>
```

Trường này không hợp lệ khi giá trị rỗng, vì `valueMissing`. Nhưng **đừng suy rằng nhập dấu cách sẽ luôn bị coi là rỗng**: với input văn bản thông thường, chuỗi chỉ gồm khoảng trắng vẫn có thể thỏa `required`. Nếu nghiệp vụ yêu cầu tên không chỉ là khoảng trắng, phải kiểm tra thêm ở backend và có thể hỗ trợ phía client.

### 5.1. Checkbox bắt buộc

```html
<label>
  <input type="checkbox" name="accepted" value="yes" required>
  Tôi xác nhận đã đọc quy định tham gia
</label>
```

Checkbox này không hợp lệ khi chưa được chọn. Khi được chọn và gửi, nó có thể tạo entry `accepted=yes`; khi không được chọn, checkbox thông thường **không tạo entry**, đồng thời form có thể bị chặn gửi bởi `required`.

`required` là ràng buộc ở trình duyệt, không chứng minh sự đồng ý có giá trị pháp lý. Với quy trình cần bằng chứng đồng ý, ứng dụng phải tuân thủ yêu cầu nội dung, thời điểm, xác nhận và lưu vết phù hợp.

### 5.2. Radio bắt buộc theo nhóm

```html
<fieldset>
  <legend>Chọn hình thức tham gia</legend>

  <label>
    <input type="radio" name="attendance"
           value="online" required>
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="attendance"
           value="offline">
    Trực tiếp
  </label>
</fieldset>
```

Các radio cùng `name` tạo một nhóm lựa chọn loại trừ nhau. Khi nhóm có một radio bắt buộc, **cần có lựa chọn hợp lệ trong nhóm** theo quy tắc HTML; không cần đánh dấu `required` cho từng radio chỉ để bắt người dùng chọn một. `fieldset` và `legend` giúp tên nhóm được trình bày có ngữ nghĩa.

Trước khi có radio được chọn, nhóm có thể không hợp lệ; sau khi người dùng chọn một mục, giá trị của radio được chọn mới tham gia dữ liệu form.

### 5.3. `select required` với lựa chọn placeholder

```html
<label for="topic">Chủ đề hỗ trợ</label>
<select id="topic" name="topic" required>
  <option value="">-- Chọn chủ đề --</option>
  <option value="order">Đơn hàng</option>
  <option value="account">Tài khoản</option>
</select>
```

Với `select` một lựa chọn như ví dụ, `option value=""` đầu tiên có thể đóng vai trò **lựa chọn nhắc người dùng**; khi chưa chọn mục hợp lệ, `valueMissing` có thể bật. Hãy dùng một giá trị không rỗng và có ý nghĩa cho các lựa chọn thật.

Đừng đặt `value="choose"` cho placeholder rồi kỳ vọng `required` tự coi đó là chưa chọn: `choose` là chuỗi **không rỗng**. Nếu backend không chấp nhận giá trị này, phải có kiểm tra riêng.

### 5.4. `required` không áp dụng đồng loạt cho mọi loại input

Một `input type="hidden" required` không biến hidden input thành trường bắt buộc được trình duyệt kiểm tra. Các loại input có hành vi phù hợp và trạng thái tham gia kiểm tra mới chịu ràng buộc. Không nên thêm `required` bừa vào mọi phần tử rồi giả định tất cả sẽ bị chặn khi trống.

## 6. `typeMismatch`: cú pháp email và URL

`type="email"` và `type="url"` là hai trường hợp rõ nhất của kiểm tra loại dữ liệu ở HTML.

```html
<p>
  <label for="contact">Email</label>
  <input id="contact" name="email" type="email" required>
</p>

<p>
  <label for="website">Website (không bắt buộc)</label>
  <input id="website" name="website" type="url"
         placeholder="https://example.org">
</p>
```

Các nhận xét:

- `abc` không đúng hình thức email cơ bản nên có thể gây `typeMismatch`.
- `an@example.com` có thể vượt qua kiểm tra cú pháp email, nhưng **không chứng minh** hộp thư tồn tại hoặc người dùng sở hữu nó.
- `example.org` chưa phải URL tuyệt đối có scheme theo quy tắc mà `type="url"` đòi hỏi; `https://example.org` là dạng thường được chấp nhận.
- Trường URL không bắt buộc có thể để trống; giá trị rỗng không tự gây `typeMismatch`.

### 6.1. `multiple` trên email

```html
<label for="recipients">Các email nhận thông báo</label>
<input id="recipients" name="recipients"
       type="email" multiple
       placeholder="an@example.com, binh@example.org">
```

Với `multiple` trên email, người dùng có thể nhập **danh sách địa chỉ phân tách bằng dấu phẩy** theo cú pháp được hỗ trợ. Trình duyệt kiểm tra các phần tử của danh sách, nhưng vẫn không xác nhận có thể gửi thư tới những địa chỉ đó.

Không nhầm `multiple` của email với `multiple` của `select` hay input tệp: mỗi loại có ý nghĩa cụ thể.

## 7. `pattern` và `patternMismatch`

`pattern` đặt một biểu thức chính quy để so khớp giá trị của **những loại input văn bản có hỗ trợ**, ví dụ `text`, `search`, `tel`, `url`, `email`, `password`. Khi giá trị không rỗng và không khớp biểu thức hợp lệ, `patternMismatch` có thể là `true`.

Ví dụ tên tài khoản:

```html
<label for="username">Tên tài khoản</label>
<input
  id="username"
  name="username"
  type="text"
  required
  pattern="[A-Za-z][A-Za-z0-9_]{3,15}"
  title="Bắt đầu bằng chữ cái, dài 4 đến 16 ký tự; chỉ dùng chữ, số và dấu gạch dưới">

<p id="username-help">
  Dùng 4–16 ký tự: bắt đầu bằng chữ cái tiếng Anh,
  sau đó là chữ cái, chữ số hoặc dấu gạch dưới.
</p>
```

Trong mẫu:

- `An_1` khớp.
- `1An_` không khớp vì không bắt đầu bằng chữ cái.
- `an` không khớp vì có ít hơn 4 ký tự.
- `An-123` không khớp vì có dấu `-` không được liệt kê.

Một chi tiết quan trọng: `pattern` của HTML được dùng để **so khớp toàn bộ giá trị**, nên không cần viết `^...$` chỉ để biểu thị bắt đầu và kết thúc. Nếu biểu thức không hợp lệ, ràng buộc pattern không hoạt động theo ý định; phải kiểm tra cú pháp và thử trong trình duyệt.

### 7.1. `pattern` không thay `required`

```html
<input name="promo" pattern="[A-Z]{3}[0-9]{3}">
```

Khi không có `required`, giá trị rỗng thường **không** bị coi là `patternMismatch`. Nếu mã là bắt buộc, thêm `required`:

```html
<input name="promo" required pattern="[A-Z]{3}[0-9]{3}">
```

Ngược lại, nếu mã khuyến mãi là tùy chọn, không nên ép người dùng nhập chỉ để thỏa `pattern`.

### 7.2. Các lưu ý khi viết regex trong HTML

- Giá trị `pattern` là **nguồn biểu thức**, không bọc trong cặp dấu `/.../` như một literal regex JavaScript.
- Trình duyệt hiện đại phân tích `pattern` theo quy tắc Regular Expression của HTML, dùng cờ **`v`** trong các triển khai theo chuẩn hiện hành. Một số ký tự đặc biệt và cách escape khác với thói quen regex cũ; hãy thử mẫu thực tế trong trình duyệt mục tiêu.
- `pattern` không thay backend validation: client có thể gửi request mà không chạy kiểm tra trình duyệt.
- `type="number"` không dùng `pattern` như một cách hợp lệ để giới hạn chữ số; dùng `min`/`max`/`step` và kiểm tra số phía server.
- `title` có thể được trình duyệt dùng trong gợi ý kiểm tra, nhưng **không chỉ dựa vào tooltip**. Cung cấp hướng dẫn trực tiếp bằng văn bản gần trường.

Ở ví dụ trên, có thể thêm `aria-describedby="username-help"` vào input để công nghệ hỗ trợ liên hệ hướng dẫn với điều khiển. Đặt văn bản hướng dẫn đủ rõ ngay cả khi trình duyệt không hiển thị hộp thoại lỗi.

## 8. `minlength`, `maxlength`, `tooShort` và `tooLong`

`minlength` và `maxlength` đặt ràng buộc độ dài cho các input văn bản phù hợp và `textarea`.

```html
<label for="message">Nội dung yêu cầu</label>
<textarea
  id="message"
  name="message"
  rows="5"
  minlength="10"
  maxlength="500"
  required></textarea>
<p>Nhập từ 10 đến 500 đơn vị độ dài ký tự theo quy tắc HTML.</p>
```

Nếu người dùng nhập `Xin chào`, giá trị có thể quá ngắn so với `minlength="10"`. Nếu nhập dài quá giới hạn cho phép, `tooLong` có thể là `true`, dù nhiều trình duyệt chủ động ngăn nhập vượt `maxlength`.

**Chi tiết kỹ thuật:** Độ dài đối với các ràng buộc này tính theo **đơn vị mã UTF-16**, không phải lúc nào cũng bằng số ký tự người dùng nhìn thấy. Một emoji ngoài BMP có thể chiếm hai đơn vị mã. Khi sản phẩm đòi hỏi đếm *ký tự hiển thị*, cần thiết kế cách đếm phù hợp ở backend và giao diện.

### 8.1. Không đánh đồng `minlength` với `required`

```html
<input name="note" minlength="5">
```

Nếu trường tùy chọn và đang rỗng, `minlength` **không biến nó thành bắt buộc**. Thêm `required` khi người dùng phải nhập:

```html
<input name="note" minlength="5" required>
```

### 8.2. Giá trị do script đặt có khác?

Theo quy tắc constraint validation, các cờ độ dài `tooShort`/`tooLong` có những điều kiện gắn với **giá trị do người dùng chỉnh sửa**. Không nên lấy ví dụ `input.value = "ab"` trong Console rồi khẳng định mọi trình duyệt bắt buộc trả `tooShort=true` như khi người dùng tự nhập. Để kiểm thử độ dài, hãy **thao tác nhập thực** trên trường trong trình duyệt.

Về bảo mật và nghiệp vụ, backend vẫn cần kiểm tra độ dài bất kể dữ liệu được nhập bằng bàn phím, điền tự động, API hay request tùy chỉnh.

## 9. `min`, `max` và giới hạn giá trị

`min` và `max` áp dụng cho những loại input có miền giá trị phù hợp, như `number`, `range`, một số loại ngày/giờ. Không có nghĩa `min="18"` trên input văn bản sẽ kiểm tra tuổi.

```html
<label for="age">Tuổi</label>
<input
  id="age"
  name="age"
  type="number"
  min="18"
  max="65"
  required>
```

| Giá trị nhập | Kết quả về khoảng |
| --- | --- |
| `18` | Thỏa `min`. |
| `40` | Nằm trong khoảng. |
| `65` | Thỏa `max`. |
| `17` | `rangeUnderflow` có thể là `true`. |
| `66` | `rangeOverflow` có thể là `true`. |
| Chuỗi không chuyển được sang số | Có thể gây `badInput`, tùy tương tác và trình duyệt. |

Thêm `min`/`max` có thể giới hạn giao diện điều khiển nhưng **không bảo đảm** dữ liệu gửi qua một HTTP client khác sẽ thuộc khoảng cho phép. Server phải kiểm tra kiểu số, phạm vi và các quy tắc thực tế.

### 9.1. Ngày và giờ

```html
<label for="booking-date">Ngày tham gia</label>
<input id="booking-date" name="date"
       type="date"
       min="2026-12-16"
       max="2026-12-31"
       required>
```

Giá trị của `type="date"` có định dạng máy xử lý như `2026-12-20`, dù giao diện có thể trình bày theo ngôn ngữ và vùng của thiết bị. Ngày `2027-01-01` nằm ngoài giới hạn `max` của ví dụ. Những ràng buộc này chỉ nói về **ngày lịch**, không tự kiểm tra suất còn trống hoặc giờ mở cửa.

Không tự suy ra định dạng ngày hiển thị trên màn hình từ chuỗi `value`; cách hiển thị có thể phụ thuộc trình duyệt và cài đặt vùng.

## 10. `step` và `stepMismatch`

`step` mô tả **bước tăng hợp lệ** so với *cơ sở bước* (*step base*) mà HTML xác định. Quy tắc này quan trọng với `number`, `range` và nhiều điều khiển ngày/giờ.

```html
<label for="quantity">Số lượng</label>
<input
  id="quantity"
  name="quantity"
  type="number"
  min="2"
  max="10"
  step="2"
  value="2"
  required>
```

Trong cấu hình này, các giá trị hợp lệ theo khoảng và bước là:

```text
2, 4, 6, 8, 10
```

`3` nằm giữa `min` và `max` nhưng **không đúng bước**, nên có thể bị `stepMismatch`. `11` vừa vượt `max` vừa không khớp bước. `step="any"` cho phép các giá trị không bị ràng buộc theo bước, nhưng những kiểm tra khác như `min`/`max` vẫn áp dụng.

### 10.1. Step base là gì?

Đừng hiểu `step="2"` luôn có nghĩa “chỉ chấp nhận số chẵn”. Cơ sở bước thường lấy từ `min` nếu có; nếu không, một số trường hợp dùng `value` ban đầu hoặc cơ sở mặc định của loại input.

So sánh:

```html
<!-- Các giá trị hợp lệ theo bước: 1, 3, 5, 7, 9. -->
<input type="number" name="a"
       min="1" max="9" step="2">

<!-- Các giá trị hợp lệ theo bước: 2, 4, 6, 8, 10. -->
<input type="number" name="b"
       min="2" max="10" step="2">
```

`step` không phải phép làm tròn giá trị bí mật ở backend; nó tạo một **ràng buộc kiểm tra phía client**. Máy chủ phải tự xác định bước nghiệp vụ được phép.

### 10.2. `step` trên thời gian

```html
<label for="appointment">Giờ hẹn</label>
<input id="appointment" name="appointment"
       type="time"
       min="09:00"
       max="17:00"
       step="1800">
```

Với `type="time"`, `step` được biểu diễn bằng **giây**; `1800` tương ứng 30 phút. Dựa vào `min="09:00"`, các giá trị như `09:00`, `09:30`, `10:00` có thể thỏa bước. Việc loại trừ giờ nghỉ trưa hoặc kiểm tra lịch trống vẫn cần quy tắc bổ sung phía ứng dụng.

## 11. `badInput`: không chuyển đổi được giá trị sang kiểu yêu cầu

`badInput` mô tả tình huống trình duyệt **không thể chuyển đầu vào người dùng** thành giá trị thuộc kiểu của điều khiển. Ví dụ thường thấy là input số trong lúc người dùng nhập một chuỗi chưa hoàn thành hoặc không thể diễn giải như số.

```html
<label for="price">Giá trị thử nghiệm</label>
<input id="price" name="price" type="number">
```

```js
const price = document.querySelector("#price");
console.log(price.validity.badInput);
console.log(price.value);
console.log(price.valueAsNumber);
```

**Cẩn thận khi thử:** Nhiều trình duyệt không cho gõ ký tự không hợp lệ vào input số, hoặc tạm cho nhập một biểu thức chưa hoàn chỉnh nhưng `value` ở DOM lại rỗng. Vì vậy, không thể cam kết một chuỗi thử nghiệm nhất định sẽ tạo `badInput=true` trên **mọi** thiết bị.

`badInput` khác `typeMismatch`. `typeMismatch` chủ yếu nói về cú pháp ở một số loại input như email/URL; `badInput` liên quan đến **khả năng chuyển đổi đầu vào** của điều khiển có kiểu dữ liệu cụ thể.

Nếu nghiệp vụ cần số tiền chính xác, đừng dùng kết quả `valueAsNumber` hay tính toán float phía client làm quyết định thanh toán cuối cùng. Backend phải xác thực và tính bằng biểu diễn số phù hợp.

## 12. `customError` và `setCustomValidity()`

Không phải tất cả quy tắc đều diễn tả được bằng thuộc tính HTML đơn lẻ. Ví dụ hai trường email phải giống nhau, hoặc ngày bắt đầu phải trước ngày kết thúc. Khi JavaScript đang chạy, tác giả có thể dùng `setCustomValidity()` để đưa ra một **thông báo lỗi tùy chỉnh**.

Ví dụ xác nhận email:

```html
<form id="email-form" action="/dang-ky" method="post">
  <p>
    <label for="email-first">Email</label>
    <input id="email-first" name="email"
           type="email" required>
  </p>

  <p>
    <label for="email-repeat">Nhập lại email</label>
    <input id="email-repeat" name="email_repeat"
           type="email" required>
  </p>

  <button type="submit">Gửi đăng ký</button>
</form>
```

```js
const email = document.querySelector("#email-first");
const repeat = document.querySelector("#email-repeat");

function updateMatchValidity() {
  // Luôn xóa lỗi tùy chỉnh cũ trước khi đánh giá lại.
  repeat.setCustomValidity("");

  if (repeat.value !== "" && repeat.value !== email.value) {
    repeat.setCustomValidity("Hai địa chỉ email chưa trùng nhau.");
  }
}

email.addEventListener("input", updateMatchValidity);
repeat.addEventListener("input", updateMatchValidity);
updateMatchValidity();
```

Khi hai giá trị khác nhau và ô xác nhận không rỗng, `repeat.validity.customError` sẽ là `true`. Vì trường có `required`, trường xác nhận rỗng có thể bị `valueMissing` dù lỗi tùy chỉnh đã được xóa.

**Lỗi phổ biến:** Gọi `setCustomValidity("Có lỗi")` nhưng **không gọi lại `setCustomValidity("")`** khi người dùng đã sửa đúng. Khi đó, `customError` vẫn bật và trình duyệt tiếp tục xem trường không hợp lệ.

### 12.1. Tăng cường bằng JavaScript, không thay validation phía server

Nếu JavaScript bị tắt, hai input `type="email" required` vẫn được kiểm tra cú pháp và có mặt trong form. Tuy nhiên, kiểm tra “hai email giống nhau” bằng `setCustomValidity()` **không còn chạy**, nên backend phải thực hiện kiểm tra tương ứng nếu đó là quy tắc bắt buộc.

Đối với quy tắc liên quan nhiều trường, dữ liệu từ server hoặc điều kiện sản phẩm thay đổi, xử lý đáng tin cậy phải nằm ở backend. JavaScript chỉ giúp phản hồi sớm và dễ hiểu hơn.

## 13. Constraint Validation API: `checkValidity()` và `reportValidity()`

Trình duyệt cung cấp các phương thức và thuộc tính để kiểm tra trạng thái:

| API | Tác dụng | Cần lưu ý |
| --- | --- | --- |
| `element.willValidate` | Cho biết điều khiển có là ứng viên kiểm tra không. | Hidden/disabled thường là `false`. |
| `element.validity` | Đối tượng `ValidityState` chứa cờ lỗi. | Có thể nhiều cờ cùng bật. |
| `element.validationMessage` | Chuỗi thông báo lỗi hiện hành. | Văn bản có thể khác giữa trình duyệt/ngôn ngữ. |
| `element.checkValidity()` | Trả boolean hợp lệ; có thể phát sự kiện `invalid` trên điều khiển lỗi. | Không nhất thiết bật giao diện thông báo lỗi tương tác. |
| `element.reportValidity()` | Kiểm tra và thường hiển thị phản hồi lỗi theo cơ chế trình duyệt. | Hình thức hiển thị khác nhau theo môi trường. |
| `element.setCustomValidity(message)` | Đặt hoặc xóa lỗi tùy chỉnh; chuỗi rỗng để xóa. | Không xóa những lỗi built-in khác. |
| `form.checkValidity()` | Kiểm tra những điều khiển liên quan trong form. | Trả `false` nếu có ứng viên không hợp lệ. |
| `form.reportValidity()` | Kiểm tra và báo lỗi theo cách tương tác. | Không phải cơ chế gửi form. |

### 13.1. Ví dụ đọc cờ lỗi

```html
<form id="sample-form" action="/luu" method="post">
  <label for="code">Mã 4 chữ số</label>
  <input id="code" name="code"
         required pattern="[0-9]{4}">
  <button type="submit">Gửi</button>
</form>
```

```js
const code = document.querySelector("#code");
const form = document.querySelector("#sample-form");

console.log(code.willValidate);
console.log(code.validity.valueMissing);
console.log(code.validity.patternMismatch);
console.log(code.validity.valid);
console.log(form.checkValidity());
```

Nếu ô rỗng, lỗi chính là `valueMissing`. Nếu người dùng nhập `12ab`, trường không rỗng nhưng `patternMismatch` có thể bật. Nếu nhập `1234`, các ràng buộc trên được thỏa, nên `code.validity.valid` là `true`.

### 13.2. Kiểm tra không đồng nghĩa gửi

```js
const form = document.querySelector("#sample-form");

if (!form.checkValidity()) {
  console.log("Biểu mẫu còn trường không hợp lệ.");
}

// Để yêu cầu trình duyệt trình bày lỗi cho người dùng:
// form.reportValidity();
```

Hai phương thức chỉ **kiểm tra và có thể báo lỗi**; chúng không tự gửi một request tới `action`. Khi cần gửi theo cách HTML, để nút `type="submit"` hoạt động hoặc dùng `requestSubmit()` khi thực sự cần lập trình.

## 14. Sự kiện `invalid` và `submit`: thứ tự có ý nghĩa

Trong quy trình gửi bằng trình duyệt, tương tác thường đi qua:

```mermaid
flowchart TD
  A["Người dùng kích hoạt nút submit"] --> B{"Form có bỏ qua interactive validation?"}
  B -->|Không| C{"Các điều khiển đủ điều kiện có hợp lệ?"}
  C -->|Không| D["Phát invalid trên điều khiển lỗi; không tiếp tục submit"]
  C -->|Có| E["Phát submit trên form"]
  B -->|Có| E
  E --> F{"submit có bị preventDefault?"}
  F -->|Có| G["Ứng dụng tự xử lý nếu được thiết kế"]
  F -->|Không| H["Trình duyệt tạo và gửi dữ liệu form"]
```

Với một form không có `novalidate`, khi ràng buộc bị vi phạm:

1. Trình duyệt xác định các điều khiển không hợp lệ.
2. Sự kiện `invalid` có thể phát trên **các điều khiển** liên quan.
3. Quy trình gửi thông thường bị ngăn trước sự kiện `submit` của form.

Do đó, **không** đặt toàn bộ logic hiển thị lỗi ở `form.addEventListener("submit", ...)` rồi kỳ vọng handler luôn chạy khi form lỗi. Nếu constraint validation chặn gửi, sự kiện `submit` có thể **không xảy ra**.

### 14.1. `invalid` không bubble như `submit`

```js
const form = document.querySelector("#sample-form");

// invalid không bubble; dùng capture để quan sát từ form.
form.addEventListener("invalid", (event) => {
  console.log("Trường không hợp lệ:", event.target.name);
}, true);

form.addEventListener("submit", (event) => {
  console.log("Form đã vượt qua validation phía trình duyệt.");
  // Không gọi preventDefault nếu muốn browser gửi form tự nhiên.
});
```

`invalid` không bubble theo cơ chế thông thường, nên ví dụ dùng `true` (capture) để quan sát từ form. Với sản phẩm thật, không lạm dụng `preventDefault()` trên sự kiện `invalid` chỉ để tắt thông báo của trình duyệt, trừ khi đã thiết kế hệ thống phản hồi lỗi thay thế đầy đủ và dễ tiếp cận.

### 14.2. `submit` vẫn có thể bị chặn bằng JavaScript

```js
form.addEventListener("submit", (event) => {
  // Chỉ ví dụ cơ chế chặn:
  // event.preventDefault();
  // Sau đó phải tự xử lý request và phản hồi nếu ứng dụng cần.
});
```

Gọi `preventDefault()` trong `submit` ngăn điều hướng/gửi tự nhiên. Nếu script sau đó lỗi hoặc không gửi request nào, **form không còn hoạt động**. Khi mục tiêu là progressive enhancement, hãy giữ một đường gửi HTML gốc làm mặc định và chỉ chặn khi logic thay thế đã được thiết kế cẩn thận.

## 15. `novalidate`, `formnovalidate` và bỏ qua kiểm tra tương tác

HTML cho phép bỏ qua **interactive constraint validation** trong một số tình huống.

### 15.1. `novalidate` trên form

```html
<form action="/luu" method="post" novalidate>
  <label for="email-no-validate">Email</label>
  <input id="email-no-validate" name="email"
         type="email" required>

  <button type="submit">Gửi</button>
</form>
```

`novalidate` làm quy trình gửi **không bắt buộc chặn** bởi kiểm tra tương tác gốc trước khi gửi. Điều này **không xóa các thuộc tính `required`/`type`** hoặc mọi khả năng quan sát `validity` của điều khiển: có thể vẫn gọi `checkValidity()` để kiểm tra bằng script.

Tuy nhiên, không nên thêm `novalidate` chỉ vì muốn form “đỡ phiền”. Nếu không thay bằng một cơ chế kiểm tra và hiển thị lỗi tương đương, người dùng có thể gửi dữ liệu thiếu rồi chỉ nhận thông báo từ server sau một vòng tải trang.

### 15.2. `formnovalidate` trên một nút gửi

```html
<form action="/bai-viet/luu" method="post">
  <label for="title">Tiêu đề bài viết</label>
  <input id="title" name="title" required minlength="5">

  <label for="body-text">Nội dung</label>
  <textarea id="body-text" name="content" required></textarea>

  <button type="submit" name="action" value="publish">
    Xuất bản
  </button>

  <button type="submit" name="action" value="draft"
          formnovalidate>
    Lưu nháp
  </button>
</form>
```

Nếu người dùng nhấn **Xuất bản**, form được kiểm tra theo ràng buộc HTML bình thường. Khi nhấn **Lưu nháp**, `formnovalidate` trên nút gửi có thể bỏ qua kiểm tra tương tác để cho phép lưu nội dung chưa hoàn chỉnh.

**Nhưng backend phải phân biệt rõ hai hành động:**

- `action=publish`: kiểm tra đầy đủ trước khi xuất bản.
- `action=draft`: chấp nhận bản nháp chưa đủ dữ kiện theo quy tắc nghiệp vụ, nhưng vẫn phải kiểm tra quyền truy cập, dữ liệu nguy hiểm và CSRF khi áp dụng.

Đừng coi `formnovalidate` là cấp quyền xuất bản hoặc đường vòng an toàn. Đây chỉ là **cấu hình hành vi kiểm tra phía trình duyệt của lần gửi**.

## 16. `requestSubmit()` khác `submit()`

JavaScript đôi khi cần kích hoạt gửi form sau khi người dùng nhấn một điều khiển khác. Hai API có tên gần giống nhưng hành vi khác nhau:

```html
<form id="enrollment" action="/ghi-danh" method="post">
  <label for="student-email">Email học viên</label>
  <input id="student-email" name="email"
         type="email" required>

  <button id="send-enrollment" type="submit"
          name="intent" value="enroll">
    Ghi danh
  </button>
</form>
```

```js
const enrollment = document.querySelector("#enrollment");
const sendButton = document.querySelector("#send-enrollment");

// Yêu cầu gửi như khi kích hoạt nút Ghi danh:
// enrollment.requestSubmit(sendButton);

// Không dùng tùy tiện để thay thế:
// enrollment.submit();
```

| API | Constraint validation | Sự kiện `submit` | Nút gửi và dữ liệu của nút |
| --- | --- | --- | --- |
| `form.requestSubmit(submitter)` | Có, trừ khi lần gửi được cấu hình bỏ qua. | Có nếu vượt qua bước kiểm tra. | Có thể dùng submitter được chỉ định. |
| `form.submit()` | **Bỏ qua** kiểm tra tương tác của form. | **Không** phát sự kiện `submit` thông thường. | Không có hành vi submitter giống kích hoạt nút. |

Trong đa số biểu mẫu HTML thông thường, bạn **không cần gọi API nào**: một nút `button type="submit"` đã đủ. Nếu cần gửi bằng JavaScript và muốn giữ cơ chế kiểm tra/tương tác gốc, thường chọn `requestSubmit()` thay vì `submit()`.

## 17. CSS cho trạng thái hợp lệ và không hợp lệ

CSS có pseudo-class `:valid`, `:invalid` và trong những trình duyệt hỗ trợ là `:user-valid`/`:user-invalid` để trình bày trạng thái.

```css
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
button:focus-visible {
  outline: 3px solid #1d4ed8;
  outline-offset: 2px;
}

input:user-invalid,
select:user-invalid,
textarea:user-invalid {
  border: 2px solid #b42318;
}
```

`:invalid` có thể khớp **ngay khi tải trang** đối với trường `required` đang trống. Nếu dùng `input:invalid { border: red; }` mà không cân nhắc thời điểm, một form mới mở có thể hiện hàng loạt trường đỏ trước khi người dùng thao tác. `:user-invalid` được thiết kế để phản ánh ngữ cảnh tương tác của người dùng theo quy tắc trình duyệt, nhưng **cần kiểm tra mức hỗ trợ và hành vi** trên môi trường mục tiêu.

**Không dùng màu là tín hiệu duy nhất**. Hãy hiển thị đoạn văn bản lỗi rõ nghĩa, có mối liên hệ với trường, và giữ chỉ báo focus khi di chuyển bằng bàn phím.

### 17.1. Đừng xóa `outline` để trang “đẹp hơn”

```css
/* Không nên xóa mọi focus nếu không có kiểu thay thế. */
*:focus {
  outline: none;
}
```

Một form có thể hoàn toàn hợp lệ về cấu trúc nhưng không dùng được bằng bàn phím nếu focus không thể nhìn thấy. Kiểm thử Tab/Shift+Tab và việc trình duyệt đưa focus tới trường không hợp lệ khi báo lỗi.

## 18. Thông báo lỗi dễ tiếp cận

Validation chỉ có ích khi người dùng **biết lỗi ở đâu, vì sao và sửa thế nào**. Một thông báo ngắn như “Sai” hoặc chỉ viền đỏ thường không đủ.

Ví dụ hướng dẫn và thông báo liên kết với input:

```html
<div class="field">
  <label for="account-id">Mã tài khoản</label>
  <input
    id="account-id"
    name="account_id"
    required
    pattern="[A-Za-z][A-Za-z0-9_]{3,15}"
    aria-describedby="account-hint account-error">

  <p id="account-hint">
    Bắt đầu bằng chữ cái, dài 4–16 ký tự;
    chỉ dùng chữ cái tiếng Anh, chữ số và dấu gạch dưới.
  </p>
  <p id="account-error"></p>
</div>
```

Nếu ứng dụng có JavaScript để tạo thông báo riêng, có thể điền lỗi cụ thể vào `#account-error` và đặt `aria-invalid="true"` **khi trường đã được xác định không hợp lệ**. Khi lỗi được sửa, xóa nội dung lỗi và cập nhật trạng thái để tránh công bố lỗi cũ.

Đừng gán `aria-invalid="true"` cho mọi trường ngay khi tải trang. Nó là thông tin trạng thái dành cho công nghệ hỗ trợ, không thay thế ràng buộc `required`/`pattern` hoặc logic xác thực.

### 18.1. Ưu tiên lời hướng dẫn để phòng lỗi

- Với ngày, ghi rõ khoảng ngày hợp lệ thay vì chỉ “Ngày không đúng”.
- Với mật khẩu, ghi điều kiện trước khi người dùng nhập; không chỉ dùng `title` hay tooltip.
- Với `minlength`, nói rõ độ dài tối thiểu.
- Với số, ghi đơn vị và khoảng hợp lệ.
- Với nhiều trường liên quan, giải thích **quan hệ** giữa chúng: “Email xác nhận phải trùng Email”.

### 18.2. Lỗi do server phát hiện

Những lỗi như “Email đã được sử dụng”, “Không có quyền thực hiện” hoặc “Suất học đã hết” không thể được đảm bảo kiểm tra chỉ bằng HTML. Khi backend trả lại trang lỗi:

1. Giữ các giá trị **không nhạy cảm** người dùng đã nhập khi phù hợp.
2. Có tóm tắt ngắn ở đầu form về lỗi cần sửa.
3. Gắn thông báo riêng gần trường liên quan và nối bằng `aria-describedby` khi cần.
4. Dùng `aria-invalid` phù hợp nếu có lỗi trường cụ thể.
5. Không để thông báo chỉ xuất hiện trong toast vài giây rồi biến mất, khiến người dùng không kịp đọc.
6. Không hiển thị dữ liệu bí mật, token hoặc thông tin nội bộ của server trong lỗi.

Nếu trang được render từ server, các thông báo này có thể xuất hiện **ngay trong HTML phản hồi**, không bắt buộc dùng JavaScript.

## 19. Ví dụ hoàn chỉnh: đăng ký khóa học bằng HTML gốc

Giả định ứng dụng minh họa có endpoint `POST /dang-ky`. Form yêu cầu người dùng điền tên tài khoản, email, tuổi, chương trình muốn học và xác nhận đã đọc quy định. Các điều kiện minh họa:

| Trường | Ràng buộc HTML |
| --- | --- |
| Tên tài khoản | Bắt buộc, 4–16 ký tự theo mẫu chỉ gồm chữ ASCII, số, dấu gạch dưới; bắt đầu bằng chữ. |
| Email | Bắt buộc, dạng email cơ bản. |
| Tuổi | Bắt buộc, số từ 18 đến 65, bước nguyên 1. |
| Chương trình | Bắt buộc chọn một giá trị không rỗng. |
| Xác nhận | Bắt buộc đánh dấu checkbox. |

### 19.1. Trang HTML

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký khóa học HTML</title>
    <style>
      body {
        max-width: 48rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      .field {
        margin-block: 1rem;
      }
      .field > label {
        display: block;
        font-weight: 600;
      }
      .field > input,
      .field > select {
        max-width: 100%;
        padding: 0.5rem;
      }
      :where(input, select, button):focus-visible {
        outline: 3px solid #1d4ed8;
        outline-offset: 2px;
      }
      :where(input, select):user-invalid {
        border: 2px solid #b42318;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đăng ký khóa học HTML</h1>
      <p>Các trường có ghi “bắt buộc” cần được hoàn thành.</p>

      <form action="/dang-ky" method="post">
        <div class="field">
          <label for="username">Tên tài khoản (bắt buộc)</label>
          <input
            id="username"
            name="username"
            autocomplete="username"
            required
            minlength="4"
            maxlength="16"
            pattern="[A-Za-z][A-Za-z0-9_]{3,15}"
            aria-describedby="username-help">
          <p id="username-help">
            Dài 4–16 ký tự; bắt đầu bằng chữ cái tiếng Anh,
            tiếp theo là chữ, số hoặc dấu gạch dưới.
          </p>
        </div>

        <div class="field">
          <label for="email">Email (bắt buộc)</label>
          <input id="email" name="email"
                 type="email" autocomplete="email" required>
        </div>

        <div class="field">
          <label for="age">Tuổi (bắt buộc, từ 18 đến 65)</label>
          <input id="age" name="age"
                 type="number" min="18" max="65"
                 step="1" required>
        </div>

        <div class="field">
          <label for="course">Chương trình muốn học</label>
          <select id="course" name="course" required>
            <option value="">-- Chọn chương trình --</option>
            <option value="html">HTML ngữ nghĩa</option>
            <option value="forms">Biểu mẫu HTML</option>
            <option value="media">Nội dung đa phương tiện</option>
          </select>
        </div>

        <p>
          <label>
            <input type="checkbox" name="read_rules"
                   value="yes" required>
            Tôi xác nhận đã đọc quy định tham gia (bắt buộc).
          </label>
          <a href="/quy-dinh">Đọc quy định tham gia</a>.
        </p>

        <button type="submit">Gửi đăng ký</button>
      </form>
    </main>
  </body>
</html>
```

### 19.2. Mẫu này hoạt động thế nào khi JavaScript tắt?

Nếu trình duyệt hỗ trợ HTML form và constraint validation:

1. Người dùng có thể Tab tới các ô, chọn mục và nhấn nút gửi.
2. `required`, `type`, `pattern`, `minlength`, `min`/`max`/`step` được trình duyệt đánh giá theo quy tắc áp dụng.
3. Khi có lỗi, trình duyệt có thể báo vị trí/loại lỗi và chặn bước gửi tương tác.
4. Khi không còn lỗi phía HTML, trình duyệt gửi các entry đủ điều kiện tới `/dang-ky`.
5. Backend vẫn phải xác thực người dùng, kiểm tra tên tài khoản có bị trùng không, quyền truy cập chương trình, tuổi thật nếu nghiệp vụ yêu cầu, bảo vệ CSRF khi phù hợp và lưu dữ liệu an toàn.

Nếu CSS không tải, các nhãn, heading, đoạn hướng dẫn và nút vẫn có cấu trúc HTML. CSS `:user-invalid` là **tăng cường hiển thị**, không phải điều kiện để form gửi được.

### 19.3. Đâu là giới hạn của kiểm tra HTML?

- `username` đúng pattern không có nghĩa tên đó chưa được sử dụng.
- `email` đúng cú pháp không có nghĩa hộp thư hoạt động hoặc người dùng sở hữu nó.
- `age=20` không chứng minh người gửi thực sự 20 tuổi.
- `course=forms` không chứng minh còn chỗ trong khóa học.
- Checkbox được chọn không thay thế nghĩa vụ giải thích điều khoản hoặc xử lý đồng ý trong những ngữ cảnh yêu cầu pháp lý.
- Bất kỳ thuộc tính phía client nào cũng có thể bị sửa/bỏ qua bằng request khác.

Vì vậy, endpoint cần **kiểm tra phía máy chủ** và trả lỗi dễ hiểu, không chỉ tin vào trạng thái `validity.valid` của trình duyệt.

## 20. Kịch bản kiểm thử theo từng điều kiện

Khi kiểm tra một form, đừng chỉ nhập dữ liệu tốt rồi bấm Gửi. Nên thử từng trạng thái vi phạm ràng buộc:

| Kiểm thử | Thao tác | Dấu hiệu cần quan sát |
| --- | --- | --- |
| Bắt buộc | Để trống email `required`. | `valueMissing`, quy trình gửi thường bị chặn. |
| Email sai kiểu | Nhập `abc` vào `type="email"`. | `typeMismatch`. |
| URL sai kiểu | Nhập `example.org` vào `type="url"`. | `typeMismatch` nếu trường có giá trị không hợp cú pháp. |
| Pattern | Nhập `1Minh` vào trường username. | `patternMismatch`. |
| Quá ngắn | Nhập 3 ký tự vào trường `minlength="4"`. | `tooShort` khi điều kiện kiểm tra độ dài áp dụng. |
| Quá dài | Nhập vượt `maxlength` bằng thao tác cho phép. | `tooLong` có thể phát sinh; browser có thể ngăn nhập dài. |
| Dưới min | Nhập `17` vào tuổi từ 18. | `rangeUnderflow`. |
| Trên max | Nhập `66` vào tuổi đến 65. | `rangeOverflow`. |
| Sai bước | Nhập `3` cho số lượng `min=2 step=2`. | `stepMismatch`. |
| Không chuyển đổi được | Thử đầu vào số chưa hoàn chỉnh/không diễn giải được. | `badInput` tùy khả năng nhập của trình duyệt. |
| Checkbox bắt buộc | Bỏ chọn checkbox `required`. | `valueMissing`. |
| Select bắt buộc | Để `option value=""` được chọn. | `valueMissing`. |
| Custom error | Đặt `setCustomValidity("Lỗi")`. | `customError`; gọi chuỗi rỗng để xóa. |
| Disabled | Thử một trường `disabled`. | `willValidate` thường `false`; không có entry khi gửi. |
| Hidden | Thử `input type="hidden"`. | Không có validation tương tác, nhưng có thể gửi dữ liệu. |
| Không script | Tắt JavaScript và tải lại. | Ràng buộc HTML gốc vẫn hoạt động; kiểm tra tùy chỉnh không chạy. |
| Server từ chối | Gửi dữ liệu hợp cú pháp nhưng sai nghiệp vụ. | Server trả lỗi rõ ràng, không tiết lộ nội bộ. |

### 20.1. Kiểm tra bằng DevTools

1. Mở **Elements**, xác định phần tử và thuộc tính ràng buộc hiện có.
2. Mở **Console**, đọc `willValidate`, `validity` và `validationMessage` của trường cần thử.
3. Thử nhập bằng **bàn phím thật** để quan sát các ràng buộc độ dài và `badInput`.
4. Gọi `form.checkValidity()` để kiểm tra mà không gửi request; gọi `form.reportValidity()` khi cần xem cơ chế báo lỗi gốc.
5. Mở **Network**, kích hoạt nút submit của một form hợp lệ và kiểm tra request có thực sự được gửi không.
6. Nếu form không gửi mà Network không có request, tìm ràng buộc HTML hoặc handler `preventDefault()` trước khi kết luận backend lỗi.
7. Thử khi tắt CSS/JavaScript, ở màn hình nhỏ, khi zoom và chỉ dùng Tab/Shift+Tab.

### 20.2. Vì sao không kiểm tra toàn bộ bằng `input.value = ...`?

Gán thuộc tính `value` bằng script không mô phỏng hoàn toàn một lần nhập của người dùng. Một số quy tắc kiểm tra độ dài gắn với **giá trị do người dùng cung cấp**, trình duyệt có thể chặn ký tự không đúng trên input số, và trạng thái `:user-invalid` phụ thuộc lịch sử tương tác. Vì vậy, hãy kết hợp **nhập thật**, API DOM và xem request cuối cùng.

## 21. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Tại sao sai? | Hướng sửa |
| --- | --- | --- |
| “Có `required` là dữ liệu chắc chắn đúng.” | Nó chủ yếu kiểm tra việc thiếu giá trị. | Kiểm tra thêm kiểu, phạm vi, nghiệp vụ và backend. |
| “Nhập dấu cách vào text required sẽ luôn bị chặn.” | Text thường coi dấu cách là giá trị không rỗng. | Kiểm tra ý nghĩa dữ liệu và xử lý trim nếu cần theo nghiệp vụ. |
| “Email đúng cú pháp nghĩa là email tồn tại.” | Browser không kiểm tra việc nhận thư/sở hữu. | Xác nhận địa chỉ qua quy trình riêng nếu cần. |
| “`pattern` tự khiến trường thành bắt buộc.” | Trường tùy chọn rỗng thường không gây mismatch. | Kết hợp `required` khi bắt buộc. |
| “`pattern` áp dụng cho `type="number"`.” | Pattern chỉ áp dụng một số kiểu văn bản. | Dùng `min`/`max`/`step` và server validation. |
| “`step=2` nghĩa là mọi số chẵn.” | Bước phụ thuộc cơ sở bước. | Xác định `min`/base rồi tính các giá trị hợp lệ. |
| “Chỉ cần kiểm tra `validity.valid` là bảo mật.” | Browser thuộc quyền kiểm soát người gửi. | Xác thực và kiểm tra phía máy chủ. |
| “`input hidden required` sẽ ngăn gửi khi trống.” | Hidden state không tham gia constraint validation. | Kiểm tra hidden data ở backend, không coi nó là bí mật. |
| “`readonly` và `disabled` hoàn toàn giống nhau.” | Disabled bị loại khỏi validation và gửi; readonly nhiều trường vẫn gửi. | Chọn trạng thái đúng nhu cầu và kiểm tra server. |
| “`setCustomValidity` tự hết lỗi khi sửa đúng.” | Chuỗi lỗi không rỗng sẽ giữ `customError`. | Gọi `setCustomValidity("")` khi hợp lệ. |
| “`form.checkValidity()` sẽ gửi dữ liệu.” | API chỉ đánh giá trạng thái. | Dùng nút submit hoặc `requestSubmit()` nếu cần. |
| “`submit()` và `requestSubmit()` giống nhau.” | `submit()` bỏ qua validation/sự kiện submit thông thường. | Chọn đúng API theo luồng dự kiến. |
| “Sự kiện submit luôn chạy dù form lỗi.” | Form không hợp lệ có thể bị chặn trước submit. | Theo dõi `invalid` trên điều khiển nếu cần. |
| “Sự kiện invalid bubble lên form.” | `invalid` không bubble theo cách thông thường. | Dùng listener trên trường hoặc capture ở form. |
| “`novalidate` xóa hết thuộc tính và trạng thái validity.” | Nó bỏ qua kiểm tra tương tác khi gửi, không xóa mọi quy tắc. | Dùng có mục đích; backend vẫn xác thực. |
| “Chỉ viền đỏ là đủ hướng dẫn sửa lỗi.” | Nhiều người không thấy/không hiểu màu. | Có thông báo cụ thể và liên hệ với trường. |
| “Tất cả trường sai phải đỏ ngay khi trang mở.” | Gây quá tải khi người dùng chưa tương tác. | Chọn thời điểm báo lỗi phù hợp và kiểm tra `:user-invalid`. |
| “HTML hợp lệ nên endpoint sẽ xử lý thành công.” | Route, quyền, dữ liệu nghiệp vụ có thể từ chối. | Kiểm tra request/response thật và backend validation. |

## 22. Bài thực hành: xác định cờ không hợp lệ và đường gửi

### 22.1. Bối cảnh

Một trang đăng ký buổi học minh họa dùng form sau. Giả định không có `novalidate`, không có JavaScript tùy chỉnh, và người dùng nhấn nút **Gửi đăng ký** theo cơ chế trình duyệt.

```html
<form id="lesson-signup" action="/dang-ky" method="post">
  <p>
    <label for="signup-name">Tên tài khoản</label>
    <input id="signup-name" name="username"
           required minlength="4" maxlength="12"
           pattern="[A-Za-z][A-Za-z0-9_]{3,11}">
  </p>

  <p>
    <label for="signup-email">Email</label>
    <input id="signup-email" name="email"
           type="email" required>
  </p>

  <p>
    <label for="signup-quantity">Số buổi</label>
    <input id="signup-quantity" name="quantity"
           type="number" min="2" max="10"
           step="2" value="2" required>
  </p>

  <p>
    <label for="signup-track">Chương trình</label>
    <select id="signup-track" name="track" required>
      <option value="">-- Chọn --</option>
      <option value="html">HTML</option>
      <option value="forms">Biểu mẫu</option>
    </select>
  </p>

  <p>
    <label>
      <input type="checkbox" name="confirmed"
             value="yes" required>
      Tôi xác nhận đã đọc thông tin buổi học
    </label>
  </p>

  <input type="hidden" name="source" value="course_page">

  <button type="submit" name="intent" value="register">
    Gửi đăng ký
  </button>
</form>
```

### 22.2. Nhiệm vụ

1. Với form chưa được người dùng chỉnh sửa, trường nào không hợp lệ? Nêu các cờ `ValidityState` chính.
2. Với username `1An_`, cờ nào có thể bật? Với `An` thì sao?
3. Email `khong-phai-email` gây lỗi loại nào? `an@example.com` có chứng minh email tồn tại không?
4. Với `quantity=3`, ràng buộc nào bị vi phạm? Với `quantity=12`, ràng buộc nào?
5. Nếu `track=""` và checkbox `confirmed` chưa chọn, vì sao hai điều khiển không hợp lệ?
6. Hidden input `source` có `willValidate` bằng gì? Nó có thể được gửi không?
7. Điền dữ liệu hợp lệ: username `An_123`, email `an@example.com`, quantity `4`, track `html` và đánh dấu xác nhận. Lập danh sách các entry được gửi theo thứ tự.
8. Nếu thay form bằng `<form ... novalidate>`, điều gì đổi trong **quy trình gửi tương tác**? Backend có thể bỏ kiểm tra không?
9. Nếu dùng `form.submit()` bằng JavaScript thay vì kích hoạt nút, có những khác biệt gì về validation, `submit` event và entry `intent`?
10. Viết đoạn JavaScript đọc `validity` của ô số buổi, gọi `form.checkValidity()` và xuất lý do lỗi mà không gửi request.

### 22.3. Tự đối chiếu: những cờ và nguyên nhân

| Trường/giá trị | Cờ lỗi điển hình | Giải thích |
| --- | --- | --- |
| Username rỗng | `valueMissing` | Có `required`. |
| Username `1An_` | `patternMismatch` | Không bắt đầu bằng chữ cái. |
| Username `An` nhập bằng bàn phím | `tooShort` và có thể `patternMismatch` | Ngắn hơn 4 và không khớp mẫu 4–12 ký tự. |
| Email rỗng | `valueMissing` | Có `required`. |
| Email `khong-phai-email` | `typeMismatch` | Không đúng cú pháp cơ bản của email. |
| Số buổi `3` | `stepMismatch` | Cơ sở 2, bước 2; giá trị hợp lệ 2, 4, 6, 8, 10. |
| Số buổi `12` | `rangeOverflow` | Lớn hơn max 10; vẫn đúng bước 2. |
| Select đang chọn `value=""` | `valueMissing` | Lựa chọn nhắc chưa đáp ứng `required`. |
| Checkbox chưa chọn | `valueMissing` | Checkbox có `required`. |
| Hidden input `source` | Không tham gia validation | `willValidate === false`, vẫn có thể được gửi. |

Với form ban đầu, username, email, select và checkbox đều thiếu dữ liệu/lựa chọn phù hợp; số buổi có giá trị `2` nên thỏa min/max/step. Browser thường chặn gửi theo quy trình tương tác và có thể hiển thị thông báo trên một điều khiển lỗi.

**Lưu ý về trường ngắn:** Việc bật `tooShort` phụ thuộc quy tắc kiểm tra giá trị do người dùng thay đổi; trong nhiệm vụ này ta giả định người dùng **tự nhập** `An`. Nếu bạn chỉ gán `input.value = "An"` bằng Console, kết quả cờ độ dài có thể khác.

### 22.4. Tự đối chiếu: các entry khi tất cả hợp lệ

Với dữ liệu đúng như câu 7 và nút **Gửi đăng ký** được kích hoạt, danh sách entry dự kiến:

| Thứ tự | `name` | Giá trị |
| --- | --- | --- |
| 1 | `username` | `An_123` |
| 2 | `email` | `an@example.com` |
| 3 | `quantity` | `4` |
| 4 | `track` | `html` |
| 5 | `confirmed` | `yes` |
| 6 | `source` | `course_page` |
| 7 | `intent` | `register` |

Với `method="post"` mặc định, các entry thường được mã hóa vào body theo `application/x-www-form-urlencoded`. Tên `intent` xuất hiện vì nút có `name`/`value` và **đã được dùng làm submitter**. Form có thể gửi yêu cầu tới `/dang-ky`, nhưng backend vẫn phải có route tương ứng và xử lý dữ liệu.

### 22.5. Tự đối chiếu: bỏ validation và dùng API

- Thêm `novalidate` trên form: quy trình gửi thông thường **không bị chặn bởi kiểm tra tương tác gốc**, nhưng các thuộc tính vẫn tồn tại; có thể vẫn đọc `validity` và gọi `checkValidity()`. Backend không được bỏ kiểm tra.
- Gọi `form.submit()`: bỏ qua constraint validation và không phát sự kiện `submit` bình thường; không có nút `intent=register` được kích hoạt theo cùng cách.
- Gọi `form.requestSubmit(button)`: đi qua cơ chế submit của form như kích hoạt nút, bao gồm validation khi áp dụng và dữ liệu của submitter.

Đoạn kiểm tra mà **không gửi request**:

```js
const form = document.querySelector("#lesson-signup");
const quantity = document.querySelector("#signup-quantity");

console.log("Có kiểm tra?", quantity.willValidate);
console.log("Dưới min?", quantity.validity.rangeUnderflow);
console.log("Trên max?", quantity.validity.rangeOverflow);
console.log("Sai bước?", quantity.validity.stepMismatch);
console.log("Hợp lệ?", quantity.validity.valid);

const ok = form.checkValidity();
console.log("Toàn form hợp lệ?", ok);
// Không dùng submit(), requestSubmit() hoặc click() trong đoạn này.
```

## 23. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraint-validation): mô hình ứng viên, ràng buộc, kiểm tra và lỗi.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission): thứ tự gửi và các bước kiểm tra tương tác.
- [WHATWG HTML Living Standard — Input](https://html.spec.whatwg.org/multipage/input.html): thuộc tính và quy tắc cụ thể theo trạng thái `type`.
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): hướng dẫn tổng quan và phân biệt validation HTML/JS.
- [MDN — ValidityState](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState): danh sách các cờ trạng thái.
- [MDN — HTMLInputElement.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity): kiểm tra hợp lệ của một input.
- [MDN — HTMLFormElement.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): kiểm tra và hiển thị phản hồi.
- [MDN — HTMLInputElement.setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): đặt/xóa lỗi tùy chỉnh.
- [MDN — HTMLFormElement.requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): gửi form theo quy trình gốc có submitter.
- [W3C WAI — Form validation](https://www.w3.org/WAI/tutorials/forms/validation/): cách trình bày lỗi và thông tin sửa lỗi dễ tiếp cận.
- [W3C WCAG — Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html): yêu cầu nhận diện lỗi nhập liệu.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cấu trúc HTML; không thay kiểm thử form hoặc validation phía máy chủ.

## Ghi nhớ

**Constraint validation xác định những điều khiển có thỏa ràng buộc HTML đang áp dụng hay không; nó không xác nhận dữ liệu là đáng tin hoặc nghiệp vụ sẽ thành công.** `required` phát hiện thiếu giá trị, `type` kiểm tra một số cú pháp, `pattern` so khớp chuỗi, `minlength`/`maxlength` kiểm tra độ dài, `min`/`max`/`step` kiểm tra khoảng và bước. Dùng `ValidityState` để biết **vì sao** điều khiển không hợp lệ, `checkValidity()`/`reportValidity()` để kiểm tra, `setCustomValidity("")` để xóa lỗi tùy chỉnh. Hidden/disabled và những trường chỉ đọc phù hợp có thể không tham gia constraint validation, trong khi một số vẫn được gửi. `novalidate`/`formnovalidate` và `submit()` thay đổi quy trình kiểm tra khi gửi; vì vậy **backend luôn phải xác thực, phân quyền và kiểm tra dữ liệu độc lập**. Viết nhãn, hướng dẫn và thông báo lỗi rõ nghĩa để người dùng vẫn hoàn thành form bằng bàn phím, khi CSS/JavaScript tải chậm hoặc gặp lỗi.
