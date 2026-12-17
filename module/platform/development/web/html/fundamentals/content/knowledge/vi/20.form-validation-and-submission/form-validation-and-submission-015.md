# Kiểm tra biểu mẫu với bàn phím, trình đọc màn hình và kết nối gián đoạn

Trong chương **Xác thực và gửi biểu mẫu** của **WEB_HTML**, một biểu mẫu không được đánh giá là hoạt động tốt chỉ vì người viết trang có thể dùng chuột điền dữ liệu và nhấn **Gửi** trên kết nối ổn định. Người dùng có thể di chuyển hoàn toàn bằng bàn phím, nghe nội dung qua trình đọc màn hình, phóng to giao diện hoặc sử dụng mạng chập chờn. Lúc đó, điều quan trọng là **nhập được, hiểu được lỗi, sửa được và biết kết quả gửi dữ liệu**.

Bài học này xây dựng quy trình kiểm thử thực hành cho ba khía cạnh có liên quan nhưng không giống nhau:

1. **Bàn phím:** mọi chức năng thiết yếu có truy cập và kích hoạt được không; điểm focus có nhìn thấy và đi theo thứ tự hợp lý không?
2. **Trình đọc màn hình:** mỗi trường có tên, vai trò, trạng thái và hướng dẫn rõ ràng không; lỗi được thông báo và có thể tìm lại không?
3. **Kết nối gián đoạn:** khi tải chậm, offline hoặc mất phản hồi, người dùng có hiểu trạng thái, tránh gửi lặp ngoài ý muốn và giữ được dữ liệu đã nhập không?

Trong phạm vi **WEB_HTML**, ưu tiên xây dựng tài liệu HTML có ngữ nghĩa, nhãn trường đúng, xác thực rõ ràng và cơ chế gửi form **không phụ thuộc hoàn toàn vào JavaScript**. Các phần kiểm tra mạng và máy chủ bổ sung để nhận diện giới hạn của HTML: một yêu cầu đã được gửi **chưa chắc** đã được server xử lý thành công.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập một danh sách kiểm thử biểu mẫu theo các giai đoạn **hiểu form → nhập dữ liệu → xác thực → gửi → nhận phản hồi**.
- Dùng `Tab`, `Shift+Tab`, `Enter`, `Space` và các phím điều hướng phù hợp để kiểm tra form không cần chuột.
- Xác minh nhãn `<label>`, `<fieldset>`/`<legend>`, tên nút, mô tả `aria-describedby` và trạng thái lỗi `aria-invalid` bằng công nghệ hỗ trợ.
- Phân biệt xác thực ràng buộc ở trình duyệt với kiểm tra dữ liệu ở server; kiểm tra cả trường hợp lỗi trước khi gửi và lỗi sau khi server phản hồi.
- Mô phỏng mạng chậm, offline và request thất bại; quan sát đúng trạng thái mà không suy luận rằng lỗi mạng đồng nghĩa thao tác chắc chắn chưa được thực hiện.
- Kiểm tra cách bảo toàn dữ liệu, phản hồi kết quả, chống gửi lặp và phục hồi sau lỗi kết nối.
- Ghi lại **bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng** cho từng lỗi.

## 2. Ba nhóm kiểm thử bổ sung cho nhau

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ lỗi thường gặp |
|---|---|---|
| **Bàn phím** | Người dùng có đi qua các trường, chọn giá trị, gửi và sửa lỗi mà không dùng chuột không? | Focus biến mất; nút chỉ phản hồi sự kiện `click` trên phần tử giả nút; thứ tự Tab sai. |
| **Trình đọc màn hình** | Người dùng có nghe được tên, hướng dẫn, trạng thái bắt buộc và thông báo lỗi không? | Ô chỉ có placeholder; nhóm radio thiếu legend; lỗi hiển thị nhưng không gắn với trường. |
| **Kết nối gián đoạn** | Khi phản hồi chậm hoặc thất bại, người dùng có biết đã gửi thành công hay chưa và còn dữ liệu để thử lại không? | Nút luôn báo “Đã lưu” ngay khi click; form xóa dữ liệu khi mạng lỗi; POST bị gửi hai lần. |

Hãy kiểm thử cả **hành vi HTML gốc** và **hành vi sau khi ứng dụng thêm JavaScript**. Một form có `<label>` và `<button type="submit">` đã có nhiều đặc tính tốt từ trình duyệt; một bản nâng cấp bằng JavaScript không nên làm mất các đặc tính đó.

### 2.1. Kiểm thử theo hành trình người dùng

Một hành trình cơ bản:

```text
Đọc mục đích biểu mẫu
       |
       v
Xác định trường và hướng dẫn
       |
       v
Nhập / chọn dữ liệu
       |
       v
Thử gửi
       |
       +---- Dữ liệu không hợp lệ ----> Nhận lỗi, tìm trường, sửa
       |                                      |
       |                                      v
       |                                  Thử lại
       v
Gửi yêu cầu qua mạng
       |
       +---- Có xác nhận từ server ------> Hiển thị kết quả chính xác
       |
       +---- Chậm / thất bại / không rõ -> Giữ dữ liệu, giải thích, kiểm tra trạng thái
```

Không đánh đồng **“trình duyệt cho phép submit”** với **“server chấp nhận và lưu dữ liệu”**. Xác thực phía client nhằm giúp sửa lỗi sớm; server vẫn phải kiểm tra tính hợp lệ, quyền và các điều kiện nghiệp vụ.

## 3. Chuẩn bị một biểu mẫu HTML làm mốc kiểm thử

Để kiểm tra nhất quán, dùng form có đủ các loại điều khiển phổ biến: trường văn bản, email, select, radio, checkbox, textarea và nút submit. Mỗi trường có **nhãn nhìn thấy được**, các hướng dẫn dài nằm ngoài input và một vùng dành cho thông báo khi server trả về kết quả.

### 3.1. Ví dụ HTML hoàn chỉnh

Các URL và dữ liệu trong ví dụ là minh họa. Để gửi thành công, server phải triển khai endpoint `/dang-ky-buoi-hoc`, nhận POST và trả về trang kết quả hoặc trang form có lỗi.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký buổi học HTML</title>
  <style>
    main { max-width: 42rem; margin-inline: auto; padding: 1rem; }
    .field { margin-block: 1rem; }
    label { display: inline-block; margin-block-end: 0.35rem; }
    input:not([type="radio"]):not([type="checkbox"]),
    select, textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.6rem;
      font: inherit;
    }
    button { padding: 0.6rem 1rem; font: inherit; }
    fieldset { margin-block: 1rem; }
    :focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
    .help { margin-block: 0.3rem; }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký buổi học HTML</h1>
    <p>
      Điền thông tin để đăng ký. Các trường ghi
      “bắt buộc” cần được hoàn thành.
    </p>

    <form action="/dang-ky-buoi-hoc" method="post">
      <div class="field">
        <label for="full-name">Họ và tên (bắt buộc)</label>
        <input id="full-name"
               name="fullName"
               type="text"
               autocomplete="name"
               required>
      </div>

      <div class="field">
        <label for="contact-email">Email liên hệ (bắt buộc)</label>
        <input id="contact-email"
               name="email"
               type="email"
               autocomplete="email"
               required
               aria-describedby="email-help">
        <p id="email-help" class="help">
          Thông tin xác nhận sẽ được gửi đến địa chỉ này.
        </p>
      </div>

      <div class="field">
        <label for="topic">Chủ đề muốn học</label>
        <select id="topic" name="topic">
          <option value="semantic">HTML ngữ nghĩa</option>
          <option value="forms">Biểu mẫu HTML</option>
          <option value="images">Hình ảnh HTML</option>
        </select>
      </div>

      <fieldset>
        <legend>Hình thức tham gia (bắt buộc)</legend>
        <div>
          <input id="mode-online"
                 name="mode"
                 type="radio"
                 value="online"
                 required>
          <label for="mode-online">Trực tuyến</label>
        </div>
        <div>
          <input id="mode-onsite"
                 name="mode"
                 type="radio"
                 value="onsite">
          <label for="mode-onsite">Trực tiếp</label>
        </div>
      </fieldset>

      <div class="field">
        <label for="questions">Câu hỏi gửi trước buổi học</label>
        <textarea id="questions"
                  name="questions"
                  rows="4"
                  aria-describedby="questions-help"></textarea>
        <p id="questions-help" class="help">
          Có thể bỏ trống. Không gửi mật khẩu hoặc mã xác thực.
        </p>
      </div>

      <div class="field">
        <input id="updates"
               name="updates"
               type="checkbox"
               value="yes">
        <label for="updates">
          Tôi muốn nhận thông tin về các buổi học tiếp theo
        </label>
      </div>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

**Điểm cần kiểm tra ngay từ HTML:**

- Mỗi `<label for="x">` trỏ tới một `id="x"` duy nhất.
- `name` mô tả khóa gửi dữ liệu, **không thay thế nhãn**.
- `<fieldset>`/`<legend>` cung cấp tên cho **cả nhóm radio**; mỗi radio có nhãn riêng.
- `aria-describedby` nối lời hướng dẫn với trường; nó bổ sung mô tả, không thay thế tên trường.
- `required` và `type="email"` cung cấp ràng buộc HTML, nhưng không thể bảo đảm server sẽ chấp nhận dữ liệu.
- Nút `<button type="submit">` hoạt động với cơ chế biểu mẫu gốc, không cần JavaScript để bắt sự kiện click và tự tạo request.

Nếu CSS tải thất bại, tên trường và điều khiển vẫn có trong HTML. Nếu JavaScript không chạy, form vẫn có thể gửi POST nhờ trình duyệt, **miễn là server có endpoint hợp lệ**.

## 4. Kiểm thử bằng bàn phím: đi qua toàn bộ form

### 4.1. Trước khi thử

Đặt con trỏ ngoài vùng biểu mẫu hoặc tải lại trang, sau đó **cất chuột**. Thực hiện một lượt chỉ với bàn phím; đừng dùng chuột để sửa khi gặp điểm kẹt.

Bảng thao tác cơ bản:

| Phím | Mục đích kiểm tra | Kết quả mong đợi |
|---|---|---|
| `Tab` | Đi tới điều khiển tương tác tiếp theo. | Focus di chuyển theo thứ tự đọc hợp lý. |
| `Shift+Tab` | Quay lại điều khiển trước. | Có thể quay lui, không mắc kẹt. |
| `Enter` | Kích hoạt liên kết/nút phù hợp, đôi khi submit từ ô văn bản. | Chỉ hành động dự kiến xảy ra. |
| `Space` | Kích hoạt button hoặc thay đổi checkbox/radio theo quy ước của trình duyệt. | Giá trị/điều khiển thay đổi đúng. |
| Phím mũi tên | Di chuyển giữa radio trong nhóm và option của select, tùy giao diện. | Có thể lựa chọn bằng bàn phím. |
| `Esc` | Đóng một số menu/hộp thoại khi phù hợp. | Không mất dữ liệu hoặc rơi vào trạng thái kẹt. |

Chi tiết phím của select, radio và công cụ hỗ trợ thay đổi theo **trình duyệt, hệ điều hành và chế độ tương tác**. Bài kiểm thử cần quan sát thực tế thay vì giả định một tổ hợp phím duy nhất đúng trên mọi máy.

### 4.2. Kiểm tra điểm focus và thứ tự

Với form ở mục 3:

1. Nhấn `Tab` đến “Họ và tên”, tiếp đến email và select chủ đề.
2. Quan sát thứ tự di chuyển vào **nhóm radio**, textarea, checkbox và nút gửi.
3. Nhấn `Shift+Tab` để quay ngược; không có điều khiển nào bị bỏ qua nếu điều khiển đó cần thao tác.
4. Ở từng bước, xác định **focus đang ở đâu** bằng đường viền hoặc chỉ báo tương phản đủ rõ.
5. Phóng to trang, cuộn rồi lặp lại. Focus không nên bị che sau thanh điều hướng cố định, một hộp thoại hoặc vùng ngoài màn hình.

Nếu nút hoặc trường có thể thao tác bằng chuột nhưng **không thể tới bằng Tab hoặc thao tác bàn phím phù hợp**, hãy kiểm tra phần tử HTML. Một `<div onclick="...">` được tô giống nút thường không có ngữ nghĩa hay bàn phím như `<button>`.

Ví dụ CSS giữ chỉ báo focus:

```css
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
button:focus-visible,
a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Không xóa `outline` chỉ vì thiết kế muốn “sạch”. Nếu đổi cách chỉ báo, phải giữ được **tín hiệu focus nhìn thấy rõ** trong các trạng thái và mức phóng to cần hỗ trợ.

### 4.3. Kiểm tra từng loại điều khiển

**Ô nhập văn bản và email:** gõ một giá trị, dùng phím xóa và sửa; đảm bảo nhãn vẫn xác định được trường khi đã nhập. Không dựa vào placeholder biến mất.

**Radio:** chuyển giữa “Trực tuyến” và “Trực tiếp” bằng thao tác bàn phím của môi trường; chỉ một radio cùng `name="mode"` được chọn.

**Checkbox:** focus vào lựa chọn nhận tin, nhấn `Space` để đổi trạng thái; không nên có tương tác bất ngờ như gửi form.

**Select:** focus và chọn một option bằng bàn phím. Nếu ứng dụng tự dựng “select giả”, phải kiểm tra đầy đủ hơn về vai trò, phím, focus và thông báo lựa chọn; ưu tiên select HTML gốc khi phù hợp.

**Nút submit:** focus nút rồi kích hoạt bằng Enter hoặc Space; nếu form thiếu trường bắt buộc, người dùng cần được hướng đến lỗi. Khi form hợp lệ, chỉ thao tác gửi phù hợp được bắt đầu.

### 4.4. Gửi ngầm định bằng Enter

Trong một số cấu trúc form, nhấn `Enter` khi focus ở ô nhập có thể kích hoạt **implicit submission**, sử dụng nút gửi mặc định theo quy tắc trình duyệt. Hãy thử ít nhất một lần để tránh lỗi “Enter gây gửi nháp/xóa/đăng ký” ngoài dự kiến.

Nếu form có nhiều nút như “Lưu nháp”, “Xem trước”, “Gửi chính thức”, kiểm tra **nút mặc định** và ghi rõ ý định từng nút. Đừng chỉ kiểm tra bằng cách click nút “Gửi chính thức”.

### 4.5. Không tự ý sửa thứ tự focus bằng `tabindex`

Với HTML có cấu trúc tốt, **thứ tự DOM** thường là nền tảng để Tab hợp lý. Không dùng hàng loạt `tabindex="1"`, `tabindex="2"`… để “xếp thứ tự” vì dễ làm thứ tự focus mâu thuẫn với thứ tự đọc. `tabindex="-1"` có thể hữu ích để **chuyển focus bằng mã** đến bản tóm tắt lỗi, nhưng không nên dùng để loại bỏ các điều khiển quan trọng khỏi hành trình bàn phím.

## 5. Kiểm thử với trình đọc màn hình

### 5.1. Chọn môi trường và ghi nhận phiên bản

Một số kết hợp thường dùng khi có sẵn thiết bị/phần mềm:

- **NVDA** với Firefox hoặc Chrome trên Windows.
- **VoiceOver** với Safari trên macOS hoặc iOS.
- **TalkBack** với Chrome trên Android.

Không cần mặc định có tất cả để bắt đầu học; nhưng nên thử hơn một kết hợp đối với sản phẩm được dùng rộng rãi. Ghi tên **trình duyệt, hệ điều hành, trình đọc màn hình và phiên bản** trong báo cáo để có thể tái hiện kết quả.

Lưu ý: phím lệnh của trình đọc màn hình và chế độ duyệt/form khác nhau theo phần mềm. Sử dụng hướng dẫn chính thức của công cụ đang kiểm thử, đừng giả định phím Tab là cách duy nhất trình đọc màn hình điều hướng.

### 5.2. Mỗi điều khiển cần thông tin nào?

Trong một lượt kiểm thử, tập trung nghe và đối chiếu:

| Thông tin | Câu hỏi kiểm thử | Nguồn HTML thường dùng |
|---|---|---|
| **Name** (tên truy cập) | Người dùng nghe được trường hoặc nút là gì không? | `<label>`, văn bản trong `<button>`. |
| **Role** | Công nghệ hỗ trợ có nhận ra textbox, checkbox, radio, combobox, button không? | Phần tử HTML gốc phù hợp. |
| **State** | Giá trị đã chọn, required, invalid, disabled có được phản ánh hợp lý không? | `required`, `checked`, `disabled`, `aria-invalid` khi cần. |
| **Description** | Hướng dẫn ngắn/quy tắc nhập có liên hệ với trường không? | Văn bản có `id` và `aria-describedby`. |
| **Group** | Với radio, người dùng biết đang trả lời câu hỏi nào không? | `<fieldset>` và `<legend>`. |
| **Error** | Khi nhập sai, lỗi có nội dung rõ và biết trường nào cần sửa không? | Thông báo lỗi bằng HTML, liên kết ngữ nghĩa với trường, quản lý focus/thông báo. |

Các công nghệ hỗ trợ **không nhất thiết phát âm từng thông tin theo cùng một thứ tự**. Kiểm thử cần xác nhận người dùng **nhận được ý nghĩa**, không bắt lỗi chỉ vì một trình đọc màn hình dùng cách diễn đạt khác.

### 5.3. Quy trình nghe biểu mẫu

1. Đọc tiêu đề `<h1>` và đoạn hướng dẫn. Người dùng có hiểu mục đích form và các trường bắt buộc không?
2. Di chuyển đến ô **Họ và tên**: tên trường có đủ nghĩa không? Có nghe “bắt buộc” theo cách hiểu được không?
3. Tới ô **Email liên hệ**: ngoài tên, mô tả “Thông tin xác nhận…” có thể được truy cập không?
4. Tới `<select>`: có biết đang chọn **chủ đề** và nghe/tra cứu các option không?
5. Tới nhóm radio: có nhận được câu hỏi **“Hình thức tham gia”** và từng lựa chọn riêng không?
6. Tới checkbox: có nghe câu “Tôi muốn nhận…” và trạng thái đã chọn/chưa chọn không?
7. Tới nút **Gửi đăng ký**: tên nút có phản ánh hành động và có kích hoạt được không?
8. Tạo lỗi, thử sửa và kiểm tra kết quả sau submit. Người dùng có biết **điều gì sai, ở đâu, cần làm gì tiếp** không?

### 5.4. Placeholder không phải nhãn

Ví dụ chưa phù hợp:

```html
<!-- Chỉ có gợi ý, thiếu label -->
<input name="email"
       type="email"
       placeholder="Email của bạn">
```

Gợi ý có thể biến mất sau khi nhập và không phải nguồn tên truy cập ổn định. Sửa:

```html
<label for="email-test">Email liên hệ</label>
<input id="email-test"
       name="email"
       type="email"
       placeholder="ten@vidu.vn">
```

Đừng kết luận một trường đã có nhãn đúng chỉ vì **một** công nghệ hỗ trợ đôi lúc công bố placeholder như tên dự phòng.

### 5.5. Kiểm tra tên qua Accessibility Tree

Trong Developer Tools, chọn input, mở bảng **Accessibility** (tên bảng có thể khác giữa trình duyệt) và xem:

- **Name:** ví dụ “Email liên hệ (bắt buộc)”.
- **Role:** textbox hoặc kiểu điều khiển phù hợp.
- **Description:** nội dung từ `aria-describedby` khi có.
- **States:** required, checked, invalid, disabled tùy điều khiển.

Ví dụ Console kiểm tra label liên kết:

```js
const email = document.getElementById("contact-email");

console.log("ID:", email.id);
console.log("Name khi gửi dữ liệu:", email.name);
console.log(
  "Các label liên kết:",
  [...(email.labels ?? [])]
    .map(label => label.textContent.trim())
);
console.log(
  "ID phần mô tả:",
  email.getAttribute("aria-describedby")
);
```

`email.labels` giúp kiểm tra quan hệ label từ DOM. Tuy nhiên, API này **không tự tính toàn bộ accessible name** theo thuật toán của công nghệ hỗ trợ. Dùng Accessibility Tree hoặc trình đọc màn hình để kiểm tra tên thực tế.

## 6. Kiểm thử xác thực: trước khi gửi và sau khi server phản hồi

### 6.1. Hai lớp xác thực có trách nhiệm khác nhau

**Xác thực HTML ở trình duyệt** có thể kiểm tra một số ràng buộc như:

- `required`: đã có giá trị cần thiết chưa?
- `type="email"`: giá trị có định dạng email phù hợp với quy tắc HTML không?
- `minlength`, `maxlength`, `min`, `max`, `pattern`: một số yêu cầu độ dài, khoảng và mẫu nhập.

**Xác thực phía server** vẫn phải kiểm tra lại dữ liệu và nghiệp vụ, ví dụ email đã được đăng ký, quyền tham gia lớp, giới hạn chỗ hoặc tính hợp lệ của mã. Client có thể bị sửa và một số kiểm tra HTML bị bỏ qua khi form sử dụng `novalidate` hoặc nút `formnovalidate`.

Bảng phân biệt:

| Trường hợp | Có thể kiểm tra ở HTML trước submit? | Phải xác minh ở server? |
|---|---|---|
| Ô họ tên bắt buộc nhưng rỗng | Có, với `required`. | Có. |
| Email thiếu ký tự cần thiết cho định dạng | Có, với `type="email"` theo quy tắc của trình duyệt. | Có. |
| Email đã tồn tại trong hệ thống | Không thể biết chỉ bằng HTML tĩnh. | Có. |
| Lớp đã đủ số chỗ | Không thể tin cậy dữ liệu HTML tĩnh. | Có. |
| Người gửi có quyền tạo bản ghi không | Không thể tin client để quyết định. | Có. |

### 6.2. Thử lỗi ràng buộc native

Với form ở mục 3:

1. Để trống toàn bộ, nhấn **Gửi đăng ký**.
2. Quan sát xem trình duyệt ngăn gửi, chuyển focus đến trường nào, thông báo lỗi có đọc/nhìn được không.
3. Điền tên nhưng để email rỗng; thử lại.
4. Nhập email sai định dạng, ví dụ `sai-dia-chi`; kiểm tra phản hồi.
5. Điền đủ tên/email nhưng không chọn radio bắt buộc; thử lại.
6. Điền hợp lệ rồi thử submit tới endpoint thực hành.

Thông báo lỗi **native** phụ thuộc ngôn ngữ và trình duyệt. Tránh viết bài kiểm thử yêu cầu nguyên văn cùng một câu lỗi trên mọi môi trường. Yêu cầu quan trọng là người dùng biết **trường nào cần sửa và bằng cách nào**.

### 6.3. Kiểm tra Constraint Validation API

```js
const form = document.querySelector("form");
const email = document.getElementById("contact-email");

console.log("Form hợp lệ?", form.checkValidity());
console.log("Email hợp lệ?", email.checkValidity());
console.log("Trạng thái email:", email.validity);
console.log("Thông điệp native:", email.validationMessage);
```

- `checkValidity()` trả Boolean cho kết quả ràng buộc (và có thể phát sự kiện `invalid` ở điều khiển không hợp lệ); **không phải** yêu cầu gửi dữ liệu.
- `reportValidity()` có thể yêu cầu trình duyệt **hiển thị phản hồi xác thực tương tác**. Môi trường có thể khác nhau về giao diện.
- `validity` cung cấp các cờ ràng buộc như `valueMissing` hoặc `typeMismatch`.
- `validationMessage` là thông báo do trình duyệt tạo, có thể thay đổi theo ngôn ngữ và triển khai.

Không dùng kết quả `checkValidity() === true` làm bằng chứng server đã chấp nhận dữ liệu.

### 6.4. Lỗi server cần giữ dữ liệu người dùng

Sau POST, server có thể trả lại biểu mẫu với thông tin đã nhập, lỗi rõ ràng và hướng dẫn sửa. Ví dụ **đoạn HTML do server dựng sau khi phát hiện email đã tồn tại**:

```html
<section aria-labelledby="loi-form">
  <h2 id="loi-form" tabindex="-1">
    Không thể hoàn tất đăng ký
  </h2>
  <p>Có 1 vấn đề cần sửa:</p>
  <ul>
    <li>
      <a href="#email-sua">Email này đã được đăng ký. Hãy dùng địa chỉ khác.</a>
    </li>
  </ul>
</section>

<form action="/dang-ky-buoi-hoc" method="post">
  <label for="ten-sua">Họ và tên</label>
  <input id="ten-sua"
         name="fullName"
         value="Nguyễn An"
         required>

  <label for="email-sua">Email liên hệ</label>
  <input id="email-sua"
         name="email"
         type="email"
         value="an@example.org"
         aria-invalid="true"
         aria-describedby="email-error"
         required>
  <p id="email-error">
    Email này đã được đăng ký. Hãy dùng địa chỉ khác.
  </p>

  <button type="submit">Gửi lại đăng ký</button>
</form>
```

Đây là **một biến thể minh họa riêng** của form (không phải khối cần dán thêm vào trang gốc nguyên vẹn). Khi server dựng trang lỗi thực tế, cần giữ lại **đầy đủ các trường và lựa chọn** mà người dùng đã gửi, trừ dữ liệu nhạy cảm không nên điền lại.

Các điểm cần thử:

- Tóm tắt lỗi xuất hiện gần đầu form và có câu **dễ hiểu**.
- Liên kết `href="#email-sua"` giúp đến đúng trường.
- Trường email có `aria-invalid="true"` **chỉ sau khi đã biết sai**; thông báo lỗi được liên hệ bằng `aria-describedby`.
- Họ tên đã nhập vẫn còn; người dùng không cần bắt đầu lại.
- Sau khi sửa đúng, trạng thái lỗi và thông báo phải được cập nhật hoặc loại bỏ phù hợp.

Nếu ứng dụng dùng JavaScript để chèn lỗi **không tải lại trang**, có thể chuyển focus có chủ đích đến phần tóm tắt lỗi (ví dụ phần tử `tabindex="-1"`) và/hoặc dùng vùng thông báo thích hợp. Đừng vừa tự chuyển focus, vừa phát nhiều `role="alert"` cho cùng một thông báo khiến người dùng nghe lặp. Quản lý focus và thông báo phải được kiểm thử với công nghệ hỗ trợ thật.

## 7. Kiểm thử kết nối chậm và gián đoạn

Trong phần này, mục tiêu không phải “đo tốc độ bằng mọi giá”, mà là xác nhận **trạng thái và dữ liệu vẫn được xử lý rõ ràng** khi giao tiếp với server không đáng tin cậy.

### 7.1. Các trạng thái cần phân biệt

| Trạng thái | Người dùng cần biết | Hướng xử lý thường phù hợp |
|---|---|---|
| **Chưa gửi** | Dữ liệu vẫn đang nằm trong form. | Tiếp tục nhập hoặc sửa. |
| **Đang gửi** | Yêu cầu đã bắt đầu; chưa có xác nhận thành công. | Cho biết đang xử lý, tránh nhiều thao tác gửi trùng. |
| **Server xác nhận thành công** | Kết quả nào đã được ghi/tiếp nhận? | Hiển thị thông báo và tham chiếu cụ thể nếu có. |
| **Server trả lỗi xác thực** | Trường nào sai, phải sửa gì? | Giữ dữ liệu, liên kết lỗi với trường. |
| **Server trả lỗi tạm thời** | Yêu cầu chưa thể hoàn tất theo phản hồi nhận được. | Giải thích và cung cấp cách tiếp tục phù hợp. |
| **Không nhận được phản hồi/timeout** | Kết quả **có thể chưa rõ**: server có thể đã xử lý. | Giữ dữ liệu, hướng dẫn kiểm tra trạng thái trước khi gửi lại hành động quan trọng. |

**Phân biệt đặc biệt quan trọng:** một request POST có thể đã đến server và được xử lý, nhưng kết nối đứt **trước khi trình duyệt nhận phản hồi**. Khi đó, người dùng nhìn thấy lỗi mạng không có nghĩa “chắc chắn chưa lưu”. Đừng tự động gửi lại mọi POST mà không cân nhắc nguy cơ **tạo bản ghi hoặc giao dịch trùng**.

### 7.2. Mô phỏng trong Developer Tools

Trong môi trường thực hành với dữ liệu giả định:

1. Mở **Network**, chọn chế độ giới hạn tốc độ phù hợp (*throttling*, ví dụ Slow 3G nếu trình duyệt có tùy chọn).
2. Mở form và điền dữ liệu. Kiểm tra nhãn, bố cục, khả năng focus trong khi CSS/font/script tải chậm.
3. Gửi một lần và quan sát **Request Method**, **Status**, **Timing**, **Payload**, phản hồi và điều hướng.
4. Lặp lại với chế độ **Offline** khi trang HTML đã tải: xem có thông báo rõ và dữ liệu còn không.
5. Thử chuyển từ online sang offline **ngay trước**, **trong lúc** và **sau khi** gửi, nếu môi trường kiểm thử cho phép.
6. Kiểm tra trường hợp server trả mã lỗi có kiểm soát, ví dụ 400/422 cho dữ liệu không hợp lệ hoặc 503 cho dịch vụ tạm thời không khả dụng.
7. Trở lại mạng bình thường, thử phục hồi theo hướng dẫn mà ứng dụng hiển thị.

Công cụ DevTools chỉ mô phỏng một phần điều kiện mạng. **Service Worker**, cache, trình duyệt, proxy và mạng di động thực tế có thể làm kết quả khác nhau. Trên trang có Service Worker, cần biết tài nguyên hoặc request có được trả từ cache hay không khi đánh giá khả năng offline.

### 7.3. Trạng thái `navigator.onLine` không bảo đảm server truy cập được

```js
console.log("Báo hiệu online:", navigator.onLine);

window.addEventListener("online", () => {
  console.log("Trình duyệt báo có kết nối mạng.");
});

window.addEventListener("offline", () => {
  console.log("Trình duyệt báo mất kết nối mạng.");
});
```

Các tín hiệu này chỉ phản ánh **ước lượng trạng thái kết nối** của môi trường. `navigator.onLine === true` **không bảo đảm endpoint có thể truy cập**, và `false` không thay thế phép thử server thật. Một ứng dụng có thể có kết nối cục bộ nhưng không truy cập được máy chủ, hoặc có cơ chế cache/offline riêng.

### 7.4. Phân biệt lỗi mạng và phản hồi HTTP lỗi

Nếu ứng dụng tăng cường form bằng `fetch()`:

- `fetch()` thường **reject** khi có lỗi mạng hoặc yêu cầu bị hủy theo cơ chế API.
- Các phản hồi HTTP như **400, 422 hoặc 503** thông thường vẫn làm Promise **resolve**; cần kiểm tra `response.ok` hoặc `response.status`.
- Một lần timeout/hủy phía client không bảo đảm server chưa nhận hoặc chưa xử lý request.
- Kết quả `response.ok === true` chỉ nói rằng HTTP status thuộc khoảng thành công. Ứng dụng vẫn cần một **hợp đồng phản hồi rõ** để biết dữ liệu đã thực sự được lưu hay chưa.

Ví dụ minh họa kiểm tra một GET **chỉ để đọc trạng thái**, không gửi dữ liệu người dùng:

```js
async function kiemTraDichVu() {
  try {
    const response = await fetch("/trang-thai", {
      method: "GET",
      cache: "no-store"
    });

    if (!response.ok) {
      console.log("Dịch vụ trả HTTP:", response.status);
      return;
    }

    console.log("Dịch vụ đã phản hồi yêu cầu kiểm tra.");
  } catch (error) {
    console.log("Không kiểm tra được dịch vụ:", error.name);
  }
}
```

Đường dẫn `/trang-thai` là ví dụ, chỉ hoạt động nếu server triển khai. Việc kiểm tra dịch vụ thành công cũng **không chứng minh một lệnh POST cụ thể đã được lưu**.

## 8. Thiết kế trải nghiệm gửi có thể phục hồi

### 8.1. Không xóa form trước khi có xác nhận

Tránh hành vi:

```js
// Mẫu không nên dùng:
form.addEventListener("submit", () => {
  form.reset(); // Xóa dữ liệu ngay khi bắt đầu gửi, chưa có kết quả
});
```

Nếu mạng lỗi hoặc server trả về thông báo cần sửa, dữ liệu của người dùng đã bị xóa quá sớm. Với gửi form native, hãy để server trả lại giá trị đã nhập khi có lỗi hoặc điều hướng tới trang xác nhận sau khi thành công.

Khi dùng JavaScript để gửi, chỉ làm sạch dữ liệu **sau khi đã xác nhận** hành động đã hoàn tất theo quy tắc ứng dụng. Với dữ liệu nhạy cảm, cân nhắc không lưu tại client và thiết kế xử lý phù hợp.

### 8.2. Trạng thái đang gửi phải rõ ràng

Ví dụ vùng trạng thái:

```html
<p id="submit-status" role="status" aria-live="polite"></p>
```

Khi ứng dụng có JavaScript tăng cường:
 
```js
const status = document.getElementById("submit-status");

// Khi bắt đầu một tác vụ có giám sát bằng JavaScript:
status.textContent = "Đang gửi yêu cầu. Chưa có xác nhận thành công.";

// Chỉ sau khi nhận kết quả xác nhận từ server phù hợp:
// status.textContent = "Đăng ký đã được tiếp nhận. Mã xác nhận: ...";
```

`role="status"` thường đã cung cấp tính chất thông báo lịch sự. Không cần thêm nhiều thuộc tính ARIA trùng chức năng một cách máy móc; ví dụ dùng cả `role="status"` và `aria-live="polite"` là có thể nhưng đôi khi không cần. Hãy **kiểm tra công bố thực tế** thay vì cho rằng mọi thông báo đều được đọc ngay.

**Điều quan trọng:** một trạng thái hiển thị bằng JavaScript **không thay thế** trang phản hồi của server đối với form native. Nếu không có JS, server cần phản hồi với nội dung xác nhận hoặc lỗi rõ ràng.

### 8.3. Tránh gửi trùng, nhưng không khóa người dùng vĩnh viễn

Khi xử lý bằng JavaScript, một số ứng dụng tạm vô hiệu hóa nút submit hoặc dùng cờ đang gửi để tránh người dùng bấm nhiều lần. Cần kiểm tra:

1. Nút có thể được kích hoạt lặp trước khi ứng dụng kịp đặt trạng thái đang gửi không?
2. Nếu request lỗi, nút có được bật lại hoặc có cách khôi phục rõ ràng không?
3. Người dùng bàn phím có mất vị trí focus khi nút bị `disabled` không?
4. Nếu phản hồi mất nhưng server đã xử lý, nhấn lại có tạo bản ghi trùng không?
5. Server có cơ chế **idempotency** hoặc nhận diện yêu cầu trùng cho thao tác nhạy cảm hay không?

Không coi `disabled` là cơ chế bảo vệ duy nhất. Đặc biệt với **đặt hàng, thanh toán, đăng ký có giới hạn chỗ**, server phải có logic xử lý trùng thích hợp, ví dụ khóa idempotency cho cùng một ý định giao dịch hoặc kiểm tra bản ghi hiện có.

Không tự tạo lại POST sau lỗi kết nối đối với hành động có hậu quả nếu chưa xác định trạng thái; hướng dẫn người dùng **kiểm tra lịch sử hoặc mã xác nhận** trước khi thử lại. Việc retry có thể an toàn hơn với một GET chỉ đọc so với một POST thay đổi dữ liệu, nhưng vẫn phải xét tải server và logic ứng dụng.

### 8.4. Lưu dữ liệu tạm có giới hạn

Một số ứng dụng lưu bản nháp để giúp phục hồi. Tuy nhiên:

- **Không tự động lưu mật khẩu, mã xác thực, thông tin thanh toán hoặc dữ liệu nhạy cảm** vào `localStorage` hay URL.
- Nếu lưu bản nháp, cần giải thích cho người dùng, giới hạn thời gian tồn tại và có cơ chế xóa phù hợp.
- Không giả định trình duyệt **luôn** giữ dữ liệu khi nhấn Back hoặc reload.
- Nếu server hỗ trợ lưu nháp, cần rõ ràng trạng thái “đã lưu”, thời gian và cách khôi phục; bản nháp cũng có yêu cầu về quyền và bảo mật.
- Với file input, trình duyệt thường không cho chương trình tự đặt lại đường dẫn tệp vì lý do bảo mật; cần cho người dùng biết nếu họ phải chọn lại tệp.

### 8.5. Luồng POST–Redirect–GET

Một cách phổ biến để giảm nguy cơ gửi lại form khi refresh sau thành công là mô hình **POST → Redirect → GET**:

1. Trình duyệt gửi POST đến endpoint.
2. Server xử lý và lưu dữ liệu, rồi trả về redirect phù hợp (thường `303 See Other`) đến trang kết quả.
3. Trình duyệt thực hiện GET đến URL xác nhận.
4. Khi tải lại trang xác nhận, người dùng thường không phải gửi lại cùng POST.

Đây là **thiết kế phía server**, không phải thuộc tính HTML tự thực hiện. Nó hỗ trợ trải nghiệm refresh sau thành công nhưng **không tự ngăn mọi trường hợp gửi trùng** trong điều kiện mạng lỗi. Với thao tác quan trọng, nên có cơ chế idempotency thực sự ở server.

## 9. Kiểm tra cả trường hợp không có JavaScript

Với form HTML ở mục 3, bạn có thể tắt JavaScript trong Developer Tools hoặc trình duyệt rồi kiểm tra:

- Nhãn, heading, mô tả, radio, checkbox, select và nút submit có còn hiển thị và sử dụng được không?
- Trường `required` hoặc `type="email"` có phản hồi xác thực native khi chưa hợp lệ không?
- Form có gửi yêu cầu tới `action` bằng `method` đúng không?
- Server có trả trang thành công hoặc trả lại form kèm lỗi và dữ liệu đã nhập không?
- Nếu trang lỗi tải hoặc mất kết nối, người dùng có cách quay lại, khôi phục hoặc kiểm tra trạng thái phù hợp không?

**Giới hạn cần nói rõ:** HTML không tự bảo đảm dữ liệu đã được lưu an toàn khi mạng gián đoạn. Nếu cần lưu offline hoặc xếp hàng gửi lại khi có mạng, đó là **tính năng ứng dụng** bổ sung, có yêu cầu kỹ thuật, quyền riêng tư và chống gửi trùng. Không giả định Service Worker tự động xếp hàng POST hoặc đồng bộ nền.

### 9.1. Cẩn thận với script “nâng cấp” form

Một script bắt sự kiện `submit` rồi gọi `preventDefault()` sẽ **chặn hành vi gửi native**, dù mục đích chỉ là hiển thị spinner. Nếu mã tăng cường bị lỗi sau bước này, form có thể không gửi được.

Ví dụ chỉ để nhận diện **sự kiện**, không ngăn gửi:

```js
const form = document.querySelector("form");

form.addEventListener("submit", event => {
  console.log("Form được yêu cầu submit.");
  console.log("Nút gửi:", event.submitter?.textContent.trim());
  // Không gọi event.preventDefault() nếu vẫn muốn
  // trình duyệt gửi form theo cơ chế HTML gốc.
});
```

Nếu thiết kế ứng dụng thực sự yêu cầu `fetch` để gửi không tải lại trang, hãy kiểm tra toàn bộ luồng lỗi, việc giữ dữ liệu, focus, thông báo trạng thái và server contract. Không nên thay thế native submission bằng JS mà **chưa có đường xử lý lỗi tương đương**.

## 10. Bảng kịch bản kiểm thử tối thiểu

Để không bỏ qua những tình huống quan trọng, lập ma trận:

| Mã | Điều kiện | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| K01 | Form mới tải, không dùng chuột | Tab qua từng trường/nút | Focus thấy rõ, thứ tự hợp lý, không kẹt. |
| K02 | Form có radio/checkbox | Chọn bằng bàn phím | Trạng thái thay đổi đúng, không gửi ngoài ý muốn. |
| K03 | Ô bắt buộc rỗng | Kích hoạt Gửi | Không gửi theo native validation, thông báo lỗi tìm được. |
| K04 | Email sai định dạng | Kích hoạt Gửi | Lỗi rõ, có thể sửa bằng bàn phím. |
| K05 | Trình đọc màn hình hoạt động | Duyệt từng trường | Name/role/state/description có ý nghĩa. |
| K06 | Trình đọc màn hình ở nhóm radio | Đọc và chọn một mục | Nghe được câu hỏi nhóm và nhãn lựa chọn. |
| K07 | Server trả lỗi dữ liệu | Xem lỗi, sửa, gửi lại | Có tóm tắt lỗi/nhãn lỗi, dữ liệu trước đó còn. |
| K08 | Kết nối chậm | Gửi dữ liệu hợp lệ | Không tuyên bố thành công trước xác nhận; trạng thái rõ. |
| K09 | Offline trước khi gửi | Thử submit | Không mất dữ liệu ngoài ý muốn; có đường phục hồi. |
| K10 | Mất kết nối sau khi request bắt đầu | Kiểm tra kết quả rồi cân nhắc thử lại | Không khẳng định đã lưu/chưa lưu nếu thiếu bằng chứng; tránh gửi trùng. |
| K11 | JavaScript bị tắt | Điền và submit | HTML native dùng được khi endpoint server hỗ trợ. |
| K12 | CSS bị tắt hoặc zoom lớn | Duyệt form và lỗi | Tên trường, cấu trúc, thông báo vẫn hiểu được. |
| K13 | Server phản hồi thành công | Tải lại/trở về | Không gửi trùng ngoài ý muốn; kết quả xác nhận dễ tìm. |

Tùy sản phẩm, bổ sung kịch bản tải tệp, biểu mẫu dài, nhiều nút submit, phiên đăng nhập hết hạn, lỗi `429`/giới hạn tốc độ hoặc thao tác có hậu quả tài chính. Tài liệu thực hành này không cố kết luận sản phẩm đạt tiêu chuẩn chỉ dựa trên ma trận tối thiểu.

## 11. Ghi nhận lỗi có thể tái hiện

Một báo cáo lỗi hữu ích cần chứa:

| Trường | Cần ghi |
|---|---|
| **Mã kiểm thử** | Ví dụ `K07`. |
| **Môi trường** | Trình duyệt, OS, phiên bản, trình đọc màn hình, kích thước viewport nếu liên quan. |
| **Điều kiện mạng** | Bình thường, throttled, offline, server cố ý trả mã lỗi. |
| **Dữ liệu thử** | Giá trị **giả định**, không dùng thông tin nhạy cảm thật. |
| **Các bước** | Ngắn gọn, đủ để người khác tái hiện. |
| **Kết quả mong đợi** | Người dùng phải nghe/thấy/làm được điều gì. |
| **Kết quả thực tế** | Thông báo, focus, request và trạng thái quan sát được. |
| **Bằng chứng** | Ảnh chụp DOM/Accessibility Tree, video thao tác bàn phím, Network log đã loại dữ liệu riêng tư. |
| **Mức ảnh hưởng** | Ai không thể hoàn thành thao tác, dữ liệu có bị mất/trùng không. |

Ví dụ ghi lỗi:

> **K07 — Không đọc được lỗi sau khi server từ chối email.** Môi trường thử: trình duyệt A + trình đọc màn hình B. Nhập email `an@example.org`, server trả trang form có lỗi “Email đã đăng ký”. Focus quay về đầu trang nhưng không có tóm tắt lỗi hoặc liên kết đến email; trình đọc màn hình không nhận được thông tin lỗi khi vào lại trường. **Mong đợi:** lỗi hiển thị bằng văn bản, gắn với trường email, có thể tìm và sửa bằng bàn phím; dữ liệu họ tên vẫn còn.

Tên sản phẩm trong ví dụ chỉ là ký hiệu thay cho môi trường kiểm thử thật. Hãy ghi cụ thể khi báo lỗi thực tế.

**Bảo vệ dữ liệu khi làm bằng chứng:** request payload, ảnh màn hình và video thao tác có thể chứa email, tên, cookie hoặc token. Dùng dữ liệu giả và **che hoặc loại bỏ bí mật** trước khi chia sẻ.

## 12. Những lỗi phổ biến và hướng khắc phục

| Mẫu lỗi | Hệ quả với người dùng | Hướng xử lý |
|---|---|---|
| Form chỉ thử bằng chuột | Không phát hiện lỗi focus và thao tác bàn phím. | Chạy lượt keyboard-only từ đầu đến cuối. |
| CSS dùng `outline: none` không có thay thế | Không thấy điểm focus. | Giữ chỉ báo focus nhìn rõ, kiểm thử zoom/màu. |
| Trường chỉ có placeholder | Tên trường có thể mất khi nhập; accessible name không ổn định. | Dùng `<label for>` liên kết với `id`. |
| Nhóm radio không có legend | Người nghe từng lựa chọn không biết câu hỏi chung. | Dùng `<fieldset>` và `<legend>`. |
| Lỗi chỉ được báo bằng màu đỏ | Người dùng không biết nguyên nhân/cách sửa. | Hiển thị lỗi bằng chữ, liên kết với trường. |
| `aria-invalid="true"` ngay khi trang tải | Báo lỗi trước khi người dùng thực sự sai. | Đánh dấu sau khi xác thực thất bại. |
| Lỗi được chèn động nhưng không thể tìm/đọc | Người dùng trình đọc màn hình không biết điều gì đã xảy ra. | Cân nhắc focus đến tóm tắt lỗi hoặc thông báo phù hợp; tránh công bố lặp. |
| Bắt `submit` rồi luôn `preventDefault()` | Không còn gửi native khi script lỗi. | Chỉ chặn nếu có luồng JS đầy đủ và xử lý mọi nhánh lỗi. |
| Hiển thị “Đã lưu” ngay khi nhấn Gửi | Có thể tạo xác nhận giả khi mạng/server lỗi. | Chỉ xác nhận theo phản hồi đáng tin cậy từ server. |
| Xóa form ngay khi gửi | Người dùng mất dữ liệu khi request thất bại. | Giữ dữ liệu cho đến khi có kết quả phù hợp. |
| Khóa nút gửi vĩnh viễn khi timeout | Người dùng không thể tiếp tục. | Có cơ chế phục hồi, kiểm tra trạng thái và mở lại thao tác khi an toàn. |
| Tự động retry mọi POST | Có thể tạo giao dịch/bản ghi trùng. | Có idempotency và logic trạng thái ở server; không retry mù quáng. |
| Tin rằng `navigator.onLine` bảo đảm kết nối tới server | Không phát hiện endpoint lỗi/mất kết nối riêng. | Kiểm tra request thật và phản hồi. |
| Tin rằng HTTP `200` luôn đồng nghĩa dữ liệu đã ghi | Server có thể trả kết quả chưa xác nhận lưu. | Xác định hợp đồng phản hồi và bằng chứng từ server. |
| Chỉ kiểm tra ẩn/hiện bằng CSS rồi tuyên bố đạt accessibility | Chưa kiểm tra ngữ nghĩa/đọc màn hình/focus. | Kiểm tra DOM, Accessibility Tree và công nghệ hỗ trợ thật. |
| Lưu bản nháp chứa mật khẩu vào `localStorage` | Tăng rủi ro lộ dữ liệu nhạy cảm. | Không tự lưu bí mật; áp dụng chính sách dữ liệu và bảo vệ thích hợp. |
| Tin rằng tắt JavaScript nghĩa là mọi form đều gửi được | Server có thể không có endpoint HTML hoặc form phụ thuộc script. | Thử thực tế với action/method và server đã triển khai. |

## 13. Bài tập thực hành

### Bài 1 — Lập kịch bản dùng bàn phím

Dùng HTML form ở mục 3.

Yêu cầu:

1. Viết thứ tự các điều khiển bạn kỳ vọng khi nhấn `Tab` từ đầu form đến nút Gửi.
2. Nêu cách thay đổi lựa chọn radio, checkbox và select **không dùng chuột**.
3. Tạo một dữ liệu nhập thiếu email, rồi mô tả kết quả mong đợi khi nhấn Gửi.
4. Nhấn `Enter` trong ô văn bản; kiểm tra có implicit submission hay không.
5. Đổi CSS để xóa `outline` và chứng minh vì sao phải khôi phục chỉ báo focus.

### Bài 2 — Kiểm tra trình đọc màn hình

Dùng một trình đọc màn hình bạn có thể truy cập. Ghi ít nhất năm điều khiển của form cùng:

- Name;
- Role;
- State nếu có;
- Description nếu có;
- một điểm chưa đạt và cách sửa nếu phát hiện.

Bắt buộc thử nhóm radio và ô email có `aria-describedby`. Nếu công cụ không thể phát âm một mô tả, kiểm tra DOM/Accessibility Tree rồi ghi rõ **chưa kiểm chứng bằng đọc thực tế**, không đánh dấu đạt chỉ từ HTML.

### Bài 3 — Sửa màn hình lỗi

Giả sử server trả về hai lỗi: **“Email này đã được đăng ký”** và **“Hãy chọn hình thức tham gia”**. Người dùng đã nhập tên “Nguyễn An”, email “an@example.org”, chọn chủ đề “Biểu mẫu HTML”, nhưng chưa chọn radio.

Yêu cầu:

1. Thiết kế phần tóm tắt gồm hai liên kết tới trường/nhóm liên quan.
2. Giữ họ tên, email và lựa chọn chủ đề người dùng đã nhập.
3. Đánh dấu lỗi email bằng `aria-invalid` và `aria-describedby` thích hợp.
4. Cung cấp lỗi của nhóm radio bằng chữ; liên hệ lời mô tả với nhóm nếu cần.
5. Trình bày cách dẫn người dùng bàn phím và trình đọc màn hình đến lỗi mà không làm công bố lặp.

### Bài 4 — Thử mạng chậm và mất kết nối

Một biểu mẫu POST gửi thông tin đăng ký tới `/dang-ky-buoi-hoc`. Dữ liệu dùng cho thí nghiệm hoàn toàn giả định. Hãy thử ba trường hợp:

- **A:** mạng chậm, server cuối cùng trả xác nhận thành công.
- **B:** offline trước khi nhấn Gửi, không có request đến server.
- **C:** mất phản hồi sau khi request đã bắt đầu, không rõ server có lưu hay chưa.

Với mỗi trường hợp, mô tả **thông báo cho người dùng**, **dữ liệu phải được giữ hay không**, và **có nên cho phép thử lại ngay hay cần kiểm tra trạng thái trước**. Giải thích đặc biệt sự khác nhau giữa B và C.

### Bài 5 — Tìm lỗi trong đoạn mã

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <input name="email" placeholder="Email">
  <button type="submit" id="gui">Gửi</button>
</form>

<script>
  const form = document.getElementById("dang-ky");
  form.addEventListener("submit", async event => {
    event.preventDefault();
    form.reset();
    document.getElementById("gui").disabled = true;
    document.body.insertAdjacentHTML(
      "beforeend",
      "<p>Đã lưu thành công!</p>"
    );

    await fetch(form.action, {
      method: "POST",
      body: new FormData(form)
    });
  });
</script>
```

Hãy tìm ít nhất **sáu vấn đề** liên quan đến accessibility, dữ liệu, thông báo và kết nối mạng. Đề xuất cách sửa theo hướng ưu tiên HTML native, hoặc nêu những điều kiện bắt buộc nếu vẫn dùng `fetch()`.

### Bài 6 — Lập báo cáo lỗi

Tạo một báo cáo kiểm thử ngắn về tình huống: **người dùng nhấn Gửi, mạng mất sau hai giây, spinner chạy mãi và nút Gửi vẫn disabled**. Báo cáo cần có điều kiện thử, bước tái hiện, kết quả mong đợi, kết quả thực tế, mức ảnh hưởng và cách kiểm chứng sau khi sửa.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Thứ tự mong đợi gồm tên, email, chủ đề, nhóm radio (di chuyển giữa các radio có quy tắc riêng), textarea, checkbox, nút Gửi. Không nên tạo thứ tự Tab bằng `tabindex` dương. Trình duyệt hỗ trợ ràng buộc native có thể chặn submit khi email thiếu hoặc sai định dạng. Các phím chính xác trong select/radio thay đổi theo môi trường; cần ghi lại điều quan sát được.

**Bài 2:** Ô email phải có Name nhận từ label, Role phù hợp, trạng thái required và mô tả từ `email-help` khi được hỗ trợ. Nhóm radio phải có câu hỏi “Hình thức tham gia” từ legend và nhãn riêng từng radio. Nếu không thể chạy trình đọc màn hình thật, ghi rõ phạm vi thử mới chỉ là DOM/Accessibility Tree.

**Bài 3:** Tóm tắt có liên kết `href="#contact-email"` và `href="#mode-online"` (hoặc đích hợp lý trong fieldset). Đánh dấu email sai bằng `aria-invalid="true"` và liên hệ thông báo lỗi với trường, bảo toàn tên/email/chủ đề. Với nhóm radio, đưa câu báo lỗi bằng chữ gần legend và liên hệ ngữ nghĩa phù hợp. Trên trang lỗi mới tải có thể đưa tóm tắt ở vị trí đầu nội dung; nếu lỗi chèn động, có thể chuyển focus tới tóm tắt có `tabindex="-1"`. Không tự động vừa focus, vừa phát nhiều alert trùng nhau.

**Bài 4:** A: hiển thị đang gửi trước, chỉ xác nhận khi có phản hồi thành công rõ. B: nếu chắc chắn offline trước khi gửi và request không khởi tạo, có thể hướng dẫn thử lại khi kết nối được khôi phục; vẫn giữ dữ liệu. C: không rõ trạng thái server, **không khẳng định chưa lưu**, cần kiểm tra lịch sử hoặc mã xác nhận trước khi retry, đặc biệt với hành động có hậu quả. Trong cả ba trường hợp không tự xóa dữ liệu trước khi thành công.

**Bài 5:** Ít nhất: thiếu label/id, thiếu `type="email"` và khi cần `required`, gọi `reset()` trước khi tạo `FormData` làm mất dữ liệu, disabled nút có thể khiến mất focus và không được phục hồi, thông báo “Đã lưu” trước xác nhận, không xử lý lỗi mạng hay HTTP status, không có trạng thái lỗi/đang gửi có thể truy cập, không ngăn gửi trùng ở server, JS chặn native form khiến form mất chức năng nếu đoạn tăng cường lỗi. Sửa tối thiểu là dùng HTML gốc với label và submit, xử lý kết quả ở server; nếu cần fetch, phải giữ dữ liệu, kiểm tra phản hồi thật, xử lý tất cả nhánh thất bại, điều khiển focus/trạng thái và khôi phục nút.

**Bài 6:** Mong đợi phải có trạng thái chờ/lỗi có thời điểm và ý nghĩa rõ, cơ chế phục hồi, dữ liệu không bị xóa và tránh retry POST mù quáng nếu kết quả chưa rõ. Spinner và nút disabled vô thời hạn là lỗi nghiêm trọng vì người dùng không thể hoàn thành tác vụ hoặc biết trạng thái. Khi xác minh bản sửa, thử cả có mạng, mất mạng trước request và mất mạng sau request.

</details>

## 14. Ghi nhớ và tài liệu tham khảo

- **Kiểm thử form hoàn chỉnh là kiểm tra cả nhập liệu, xác thực, submit và phản hồi**, không chỉ thao tác click khi mạng tốt.
- **Bàn phím:** kiểm tra Tab/Shift+Tab, focus nhìn rõ, radio/checkbox/select, nút submit và hành vi Enter.
- **Trình đọc màn hình:** mỗi điều khiển cần Name/Role/State phù hợp; mô tả và lỗi phải tìm được, nhóm radio cần legend. Không dùng placeholder thay label.
- **Xác thực:** HTML giúp phát hiện một số lỗi sớm; server vẫn phải kiểm tra và trả lại thông tin sửa lỗi rõ, giữ dữ liệu phù hợp.
- **Mạng gián đoạn:** phân biệt đang gửi, được xác nhận, bị từ chối và **không rõ kết quả**. Không tuyên bố thành công khi chưa có căn cứ; không tự retry POST có hậu quả mà không có logic an toàn.
- **Khả năng phục hồi:** giữ dữ liệu, tránh khóa nút vĩnh viễn, cung cấp hướng dẫn thử lại/kiểm tra trạng thái. HTML native và server phản hồi rõ ràng là nền tảng khi JavaScript lỗi.
- **Bằng chứng kiểm thử:** ghi môi trường, bước tái hiện, kết quả mong đợi/thực tế và chứng cứ đã loại dữ liệu nhạy cảm.

Tài liệu tham khảo:

- [HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [HTML Standard — Constraints: form control validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api)
- [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation)
- [MDN — Navigator.onLine](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/onLine)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Form instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)
- [W3C WAI — Form validation](https://www.w3.org/WAI/tutorials/forms/validation/)
- [W3C WAI — Keyboard compatibility](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)
