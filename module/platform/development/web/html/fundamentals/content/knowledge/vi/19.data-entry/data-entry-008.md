# `readonly`, `disabled` và ảnh hưởng tới tương tác, gửi dữ liệu

Trong một biểu mẫu HTML, có những giá trị người dùng **được xem nhưng không được sửa**, chẳng hạn mã khóa học đã được cấp. Có những điều khiển **chưa thể sử dụng**, chẳng hạn nút “Đăng ký” khi khóa học đã đóng. Hai trường hợp trông có thể giống nhau trên màn hình, nhưng cần dùng cơ chế khác nhau:

- **`readonly`**: giữ một trường văn bản ở chế độ **chỉ đọc**. Người dùng không sửa trực tiếp được, nhưng thường vẫn có thể đặt tiêu điểm, chọn hoặc sao chép văn bản; nếu trường đủ điều kiện tham gia gửi form, giá trị của nó **vẫn được gửi**.
- **`disabled`**: **vô hiệu hóa** điều khiển. Nó không cho người dùng thao tác như một điều khiển đang bật, thông thường không nhận tiêu điểm và **không tham gia dữ liệu biểu mẫu được gửi**.

Ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="ma-khoa">Mã khóa học</label>
  <input id="ma-khoa" name="courseId"
         value="HTML-101" readonly>

  <label for="ma-uu-dai">Mã ưu đãi (chưa áp dụng)</label>
  <input id="ma-uu-dai" name="discountCode"
         value="WELCOME" disabled>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Với cấu trúc trên, khi gửi bằng cơ chế form thông thường, **`courseId=HTML-101` được đưa vào dữ liệu gửi**, còn **`discountCode` bị loại bỏ**. Cả hai trường đều có `name`, nhưng `disabled` thay đổi điều kiện tham gia gửi.

Đây là bài thuộc chương **Thiết kế dữ liệu nhập** trong mô-đun **WEB_HTML**. Ta sẽ liên hệ cú pháp form, DOM, kiểm tra hợp lệ, bàn phím, trình đọc màn hình, bảo mật và khả năng hoạt động khi CSS hoặc JavaScript tải chậm hay lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `readonly` và `disabled` theo **khả năng sửa, nhận tiêu điểm, kiểm tra hợp lệ và gửi dữ liệu**.
2. Biết những phần tử và loại `input` thực sự hỗ trợ `readonly` hoặc `disabled`.
3. Hiểu vì sao cả hai thuộc tính đều là **boolean attribute** và `readonly="false"` hay `disabled="false"` không có nghĩa là tắt.
4. Dự đoán chính xác các cặp tên–giá trị của form GET/POST, kể cả khi có điều khiển bị vô hiệu hóa.
5. Dùng `FormData` và `:disabled` để kiểm chứng, không chỉ dựa vào màu xám trên màn hình.
6. Hiểu `fieldset disabled` và ngoại lệ dành cho các điều khiển nằm trong `legend` đầu tiên.
7. Thiết kế lời giải thích và luồng bàn phím hợp lý khi một điều khiển chưa sử dụng được.
8. Dùng JavaScript chuyển trạng thái mà không làm mất dữ liệu hoặc vô tình bỏ trường cần gửi.
9. Phân biệt thuộc tính HTML thật với CSS `pointer-events` và ARIA `aria-disabled`.
10. Tự sửa một biểu mẫu đăng ký học trong đó mã khóa học cần giữ nguyên và mã ưu đãi chỉ được bật khi đủ điều kiện.

## 2. Mô hình tư duy: “chỉ đọc” không đồng nghĩa “không khả dụng”

Trước khi chọn thuộc tính, hãy hỏi hai điều:

1. Người dùng có được **xem, chọn, sao chép, chuyển tiêu điểm vào trường** hay không?
2. Giá trị này có cần **tham gia yêu cầu gửi biểu mẫu** hay không?

Ví dụ:

| Nhu cầu | Thuộc tính hoặc cấu trúc thường phù hợp |
| --- | --- |
| Mã khóa học phải được gửi nhưng người dùng không trực tiếp sửa | `readonly` trên `input` hỗ trợ |
| Ghi chú dài cần xem/sao chép, không được sửa | `readonly` trên `textarea` |
| Trường nhập chưa dùng được và không nên được gửi | `disabled` |
| Nút gửi chưa cho phép kích hoạt | `disabled` trên `button`, kèm lý do rõ ràng |
| Cả nhóm lựa chọn bị khóa tạm thời | `fieldset disabled` |
| Giá trị chỉ để xem, không cần là điều khiển | Văn bản HTML như `p`, `output` hoặc `dl` |
| Một `select` phải bị khóa nhưng mã lựa chọn vẫn cần gửi | Thiết kế riêng: văn bản hiển thị cộng trường ẩn hoặc giải pháp khác được máy chủ kiểm tra |

Hãy chọn theo **mô hình tương tác và dữ liệu**, không dựa vào việc trường nào phải có nền xám.

## 3. `readonly`: giá trị được giữ nhưng người dùng không sửa trực tiếp

`readonly` áp dụng cho các loại điều khiển nhập phù hợp, nổi bật là những `input` dạng văn bản và `textarea`.

```html
<form action="/ho-so/xac-nhan" method="post">
  <label for="ma-hoc-vien">Mã học viên</label>
  <input id="ma-hoc-vien"
         name="studentCode"
         value="HV-204"
         readonly>

  <label for="ghi-chu">Ghi chú đã duyệt</label>
  <textarea id="ghi-chu" name="approvedNote" readonly>Đã hoàn thành phần HTML cơ bản.</textarea>

  <button type="submit">Xác nhận thông tin</button>
</form>
```

Theo hành vi thông thường:

- Người dùng không thể thay đổi giá trị bằng cách gõ trực tiếp vào trường chỉ đọc.
- Trường `readonly` **vẫn có thể nhận tiêu điểm** và thường cho phép chọn/sao chép văn bản.
- Nếu trường có `name`, thuộc form, không bị vô hiệu hóa và đủ điều kiện tham gia gửi, **giá trị của nó vẫn nằm trong dữ liệu gửi**.
- `readonly` **không phải** cơ chế bảo vệ giá trị khỏi mã JavaScript, công cụ phát triển hoặc yêu cầu HTTP tự tạo.
- Trường chỉ đọc không tham gia **constraint validation** của trình duyệt theo cơ chế HTML.

### `textarea readonly` lấy giá trị ban đầu ở đâu?

```html
<label for="tom-tat">Tóm tắt đã duyệt</label>
<textarea id="tom-tat" name="summary" readonly>Không được chỉnh sửa tại bước này.</textarea>
```

Nội dung ban đầu của `textarea` nằm **giữa thẻ mở và thẻ đóng**. Không sử dụng thuộc tính `value` trong HTML như đối với `input` để đặt văn bản ban đầu của `textarea`.

### `readonly` không khóa giá trị trước mọi thay đổi

```js
const input = document.querySelector("#ma-hoc-vien");

console.log(input.readOnly);  // true
console.log(input.value);     // "HV-204"

input.value = "HV-205";       // Mã JavaScript vẫn có thể đổi giá trị.
console.log(input.value);     // "HV-205"
```

Đoạn mã chứng minh rằng `readonly` hạn chế **cách người dùng sửa trực tiếp qua giao diện**, không chứng minh giá trị là đáng tin cậy. Máy chủ phải xác thực dữ liệu gửi như với mọi trường khác.

## 4. `disabled`: tạm loại một điều khiển khỏi thao tác và dữ liệu gửi

`disabled` thường dùng khi một điều khiển **không thể hoặc chưa nên sử dụng**.

```html
<form action="/dang-ky" method="post">
  <label for="email">Email liên hệ</label>
  <input id="email"
         name="email"
         type="email"
         autocomplete="email"
         required>

  <label for="voucher">Mã ưu đãi (chưa mở)</label>
  <input id="voucher"
         name="voucher"
         value="SPRING"
         disabled>

  <p>Chương trình ưu đãi chưa áp dụng cho khóa học này.</p>

  <button type="submit">Gửi yêu cầu đăng ký</button>
</form>
```

Khi form được gửi theo cơ chế thông thường:

- Trường `voucher` không được gửi, mặc dù có `name` và `value`.
- Trường bị vô hiệu hóa không tham gia constraint validation.
- Người dùng thường không thể nhận tiêu điểm qua `Tab` hoặc chỉnh sửa trực tiếp trường bị vô hiệu hóa.
- Trình duyệt thường tạo kiểu hiển thị nhạt màu, nhưng **màu sắc chỉ là giao diện**, không phải quy tắc quyết định dữ liệu gửi.

**Không dùng `disabled` nếu giá trị của trường bắt buộc phải có trong dữ liệu gửi.**

### `disabled` cũng áp dụng với nút

```html
<button type="submit" disabled>Đăng ký</button>
<p>Đăng ký sẽ mở sau khi lớp học được công bố.</p>
```

Nút này không thể được kích hoạt như nút bình thường. Vì người dùng bàn phím không nhất thiết có thể tập trung vào nút bị vô hiệu hóa, lời giải thích nên nằm ở **văn bản hiển thị gần đó**, thay vì chỉ dựa vào tooltip xuất hiện khi rê chuột.

### Vô hiệu hóa không có nghĩa xóa giá trị DOM

```js
const field = document.querySelector("#voucher");

console.log(field.value);     // "SPRING"
console.log(field.disabled);  // true
```

Giá trị vẫn có thể tồn tại trong DOM; nó chỉ bị loại khỏi dữ liệu gửi theo cơ chế form. Điều này cho phép ứng dụng bật lại trường và giữ giá trị cũ trong một số tình huống, nhưng cũng đồng nghĩa rằng `disabled` **không bảo vệ thông tin nhạy cảm**.

## 5. Bảng so sánh chi tiết `readonly` và `disabled`

| Tiêu chí | `readonly` | `disabled` |
| --- | --- | --- |
| Ý nghĩa | Chỉ đọc, không cho sửa trực tiếp | Điều khiển không khả dụng |
| Người dùng tự sửa giá trị | Không | Không |
| Nhận tiêu điểm bằng bàn phím | Thông thường có | Thông thường không |
| Chọn/sao chép văn bản | Thường có thể đối với trường văn bản | Không nên dựa vào khả năng đó |
| Giá trị tham gia gửi form | **Có**, nếu đủ điều kiện khác | **Không** |
| Tham gia constraint validation | Không | Không |
| Có thể thay đổi `value` bằng JavaScript | Có | Có |
| Áp dụng cho `input type="text"` | Có | Có |
| Áp dụng cho `textarea` | Có | Có |
| Áp dụng cho `select` | **Không** | Có |
| Áp dụng cho checkbox/radio | **Không** | Có |
| Áp dụng cho `button` | **Không** | Có |
| Có thể áp dụng cho cả nhóm qua `fieldset` | Không | Có |
| Dùng làm bảo mật phía máy chủ | Không | Không |

Bảng này diễn tả các hành vi nền tảng thường gặp. Chi tiết chọn văn bản và cách thông báo với trình đọc màn hình có thể khác nhau theo trình duyệt và nền tảng; cần kiểm thử thực tế.

### Câu hỏi nhanh

> “Tôi muốn người học **nhìn thấy và sao chép** mã đơn hàng, đồng thời mã ấy phải được gửi khi xác nhận.”

→ Dùng trường văn bản `readonly` (nếu việc để nó là điều khiển có ý nghĩa), **không dùng `disabled`**.

> “Tôi muốn nút thanh toán **chưa thể bấm** và không được khởi tạo thao tác ở giao diện.”

→ Dùng `disabled` cho nút, kèm điều kiện và giải thích. Máy chủ vẫn phải từ chối mọi yêu cầu không đủ điều kiện.

## 6. Những loại phần tử nào hỗ trợ `readonly`?

`readonly` chỉ phù hợp với **một số dạng input cho phép nhập dữ liệu và `textarea`**.

Các `input type` hỗ trợ thuộc tính này gồm:

| Nhóm | Loại `input` |
| --- | --- |
| Văn bản thông thường | `text`, `search`, `tel`, `url`, `email`, `password` |
| Số | `number` |
| Ngày và giờ | `date`, `month`, `week`, `time`, `datetime-local` |
| Nội dung nhiều dòng | `textarea` (không phải input type) |

Ví dụ:

```html
<label for="ngay-duyet">Ngày phê duyệt</label>
<input id="ngay-duyet" name="approvedDate"
       type="date" value="2026-12-16" readonly>

<label for="diem">Điểm đã chốt</label>
<input id="diem" name="score"
       type="number" value="85" readonly>
```

Trong một số trình duyệt, giao diện lịch hoặc bộ chọn ngày ở trạng thái chỉ đọc có thể có chi tiết tương tác khác nhau. Không nên dựa vào một giao diện cụ thể để định nghĩa ngữ nghĩa; quan trọng là **người dùng không thể trực tiếp thay đổi giá trị** và giá trị vẫn có thể gửi theo quy tắc chung.

### Những loại không hỗ trợ `readonly`

Không dùng `readonly` để khóa:

- `<select>`.
- `<button>`.
- `input type="checkbox"` và `type="radio"`.
- `input type="file"`.
- `input type="range"`, `type="color"`.
- `input type="hidden"` hoặc các kiểu nút `submit`, `reset`, `button`, `image`.

Ví dụ sai ý định:

```html
<!-- readonly không có tác dụng khóa select như bạn mong đợi -->
<select name="level" readonly>
  <option value="basic" selected>Cơ bản</option>
  <option value="advanced">Nâng cao</option>
</select>
```

Không suy luận “trình duyệt không báo lỗi” nghĩa là thuộc tính đang hoạt động. Hãy kiểm tra mô hình nội dung, kiểu điều khiển và hành vi thực.

## 7. Những phần tử hỗ trợ `disabled`

`disabled` áp dụng cho các phần tử biểu mẫu như:

- `<input>`: nhiều loại input, gồm text, checkbox, radio, file, submit...
- `<textarea>`.
- `<select>`.
- `<button>`.
- `<fieldset>`.
- `<option>` và `<optgroup>`.

Ví dụ:

```html
<form action="/tai-lieu" method="get">
  <label for="loai">Loại bài</label>
  <select id="loai" name="type" disabled>
    <option value="lesson" selected>Bài học</option>
    <option value="exercise">Bài tập</option>
  </select>

  <label>
    <input type="checkbox" name="withAnswers" value="yes" disabled>
    Chỉ hiện bài có đáp án
  </label>

  <button type="submit">Xem tài liệu</button>
</form>
```

`type` và `withAnswers` không xuất hiện trong dữ liệu gửi khi các điều khiển đang bị vô hiệu hóa, ngay cả khi người dùng nhìn thấy giá trị mặc định.

### `disabled` trên `option` khác `disabled` trên `select`

```html
<label for="khoa">Chọn khóa học</label>
<select id="khoa" name="course">
  <option value="html" selected>HTML cơ bản</option>
  <option value="css" disabled>CSS – chưa mở đăng ký</option>
  <option value="javascript">JavaScript</option>
</select>
```

Trong ví dụ, **cả select vẫn khả dụng**, nhưng lựa chọn CSS không cho chọn qua tương tác thông thường. Nếu muốn không cho sử dụng **toàn bộ danh sách**, đặt `disabled` lên chính `select`.

Máy chủ vẫn phải kiểm tra liệu mã khóa học được gửi có còn được phép lựa chọn hay không, bởi người dùng có thể gửi yêu cầu HTTP không đi qua biểu mẫu trên trang.

## 8. Thuộc tính boolean: sự hiện diện là điều quyết định

`readonly` và `disabled` đều là **boolean attribute** trong HTML.

Những cách sau đều biểu thị trạng thái bật:

```html
<input readonly>
<input readonly="">
<input readonly="readonly">

<input disabled>
<input disabled="">
<input disabled="disabled">
```

Những cách sau **không tắt thuộc tính**:

```html
<!-- Vẫn chỉ đọc -->
<input readonly="false">

<!-- Vẫn bị vô hiệu hóa -->
<input disabled="false">
```

Muốn tắt, **bỏ thuộc tính** khỏi HTML:

```html
<input name="code" value="HTML-101">
<input name="voucher" value="SPRING">
```

Hoặc khi cần thay đổi bằng JavaScript:

```js
const code = document.querySelector("#ma-khoa");
const voucher = document.querySelector("#voucher");

code.readOnly = false;
voucher.disabled = false;
```

Tên thuộc tính trong HTML là `readonly`, còn tên thuộc tính DOM JavaScript là `readOnly` (chữ `O` viết hoa). `disabled` trong HTML tương ứng với `element.disabled` trong JavaScript trên các điều khiển hỗ trợ.

## 9. Tác động đến GET: trường nào xuất hiện trên URL?

Hãy xét biểu mẫu minh họa:

```html
<form id="loc-bai" action="/tai-lieu" method="get">
  <label for="ma-chuong">Mã chương</label>
  <input id="ma-chuong" name="chapter"
         value="forms" readonly>

  <label for="muc-do">Mức độ</label>
  <select id="muc-do" name="level" disabled>
    <option value="basic" selected>Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </select>

  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" value="html">

  <button type="submit">Lọc bài</button>
</form>
```

Khi người dùng không chỉnh từ khóa và gửi:

```text
GET /tai-lieu?chapter=forms&q=html
```

Diễn giải:

- `chapter=forms` **có trong URL** vì `input` chỉ đọc nhưng vẫn tham gia gửi.
- `level=basic` **không có** vì `select` bị vô hiệu hóa.
- `q=html` có mặt vì trường nhập đang bật và có `name`.
- Nút gửi không có `name` nên không bổ sung cặp tên–giá trị riêng.

Trong HTML nguồn, khi tự viết liên kết có nhiều query parameter, dùng `&amp;` cho dấu `&` trong thuộc tính:

```html
<a href="/tai-lieu?chapter=forms&amp;q=html">
  Xem tài liệu đã lọc
</a>
```

**Không đặt thông tin bí mật vào trường readonly rồi gửi bằng GET.** Query string có thể xuất hiện trong lịch sử, log hoặc liên kết được chia sẻ; `readonly` không có chức năng bảo mật.

## 10. Tác động đến POST: vị trí dữ liệu khác, quy tắc loại trường vẫn vậy

Với POST, các trường đủ điều kiện thường được mã hóa trong **request body** thay vì query string do form tạo.

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <label for="course-id">Mã khóa học</label>
  <input id="course-id" name="courseId"
         value="HTML-101" readonly>

  <label for="student-email">Email</label>
  <input id="student-email" name="email"
         type="email" autocomplete="email"
         value="hocvien@example.org" required>

  <label for="discount">Mã ưu đãi</label>
  <input id="discount" name="discountCode"
         value="WINTER" disabled>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Với mã hóa mặc định `application/x-www-form-urlencoded`, body có thể tương đương:

```text
courseId=HTML-101&email=hocvien%40example.org
```

Nó **không** chứa `discountCode=WINTER` do trường bị disabled. Dữ liệu trong body không tự biến POST thành phương thức an toàn hơn GET; khi có dữ liệu cần bảo vệ, vẫn phải dùng **HTTPS**, xác thực và kiểm tra quyền.

### Cùng một trạng thái, khác method

| Điều khiển | GET | POST |
| --- | --- | --- |
| `input readonly name="courseId" value="HTML-101"` | Query có `courseId=HTML-101` | Body có `courseId=HTML-101` |
| `input disabled name="discountCode" value="WINTER"` | Không gửi `discountCode` | Không gửi `discountCode` |
| `input enabled name="email" value="hocvien@example.org"` | Query có `email=…` | Body có `email=…` |

**GET/POST không thay đổi quy tắc cốt lõi về `readonly` và `disabled`.** Chúng chủ yếu thay đổi cách biểu mẫu gửi yêu cầu và ý nghĩa xử lý phía máy chủ.

## 11. Kiểm chứng bằng `FormData` và DOM

Bạn không cần gửi yêu cầu thật tới máy chủ để kiểm tra những giá trị **được dự kiến thu thập từ form**.

Dùng form `dang-ky` ở phần trước:

```js
const form = document.querySelector("#dang-ky");
const course = document.querySelector("#course-id");
const discount = document.querySelector("#discount");

console.log(course.readOnly);  // true
console.log(discount.disabled); // true

const data = new FormData(form);

console.log(data.get("courseId"));    // "HTML-101"
console.log(data.get("email"));       // "hocvien@example.org"
console.log(data.has("discountCode")); // false
```

`new FormData(form)` tạo tập các cặp tên–giá trị tại **thời điểm gọi**. Nó không tự gửi HTTP request. Nếu trạng thái điều khiển thay đổi, hãy **tạo FormData mới** để quan sát dữ liệu tương ứng:

```js
discount.disabled = false;

const dataMoi = new FormData(form);
console.log(dataMoi.get("discountCode")); // "WINTER"
```

Đừng chỉ nhìn `discount.value` và kết luận nó sẽ được gửi; một trường bị vô hiệu hóa vẫn có thể mang giá trị trong DOM.

### Kiểm tra trong DevTools

1. Mở trang có form và DevTools.
2. Quan sát thuộc tính `readonly`, `disabled` trong Elements.
3. Chạy `new FormData(form)` trong Console để xem trường có hay không.
4. Tắt `disabled` rồi thu thập lại dữ liệu, so sánh.
5. Nếu có endpoint kiểm thử, gửi form và xem Network → Request URL (GET) hoặc payload (POST).
6. Kiểm tra phản hồi máy chủ, không mặc định “trình duyệt đã gửi” nghĩa là máy chủ đã lưu thành công.

Nếu form có tệp tải lên, kết quả `FormData` còn có đối tượng `File`; không dùng `URLSearchParams` như một mô hình gửi tệp tổng quát.

## 12. `fieldset disabled`: vô hiệu hóa cả nhóm

Khi nhiều điều khiển cùng chưa được phép sử dụng, `<fieldset disabled>` giúp khóa nhóm mà không phải gắn `disabled` trên từng input.

```html
<form action="/dang-ky" method="post">
  <fieldset disabled>
    <legend>Thông tin thanh toán – chưa mở</legend>

    <label for="so-the">Số thẻ</label>
    <input id="so-the" name="cardNumber" autocomplete="cc-number">

    <label for="ten-the">Tên trên thẻ</label>
    <input id="ten-the" name="cardName">
  </fieldset>

  <button type="submit">Tiếp tục</button>
</form>
```

Hai input trong fieldset bị vô hiệu hóa theo **trạng thái kế thừa từ fieldset**, dù chúng không có thuộc tính `disabled` riêng. Chúng không được gửi theo cơ chế form khi fieldset vẫn vô hiệu hóa.

### Ngoại lệ: nội dung trong `legend` đầu tiên

HTML có một ngoại lệ quan trọng: các điều khiển nằm bên trong **phần tử `legend` con đầu tiên** của một fieldset bị disabled không tự động bị vô hiệu hóa chỉ vì fieldset đó.

Ví dụ:

```html
<form action="/dang-ky" method="post">
  <fieldset disabled>
    <legend>
      Tùy chọn nâng cao
      <label>
        <input type="checkbox" name="enableAdvanced" value="yes">
        Bật nhóm nâng cao
      </label>
    </legend>

    <label for="ma-nang-cao">Mã nâng cao</label>
    <input id="ma-nang-cao"
           name="advancedCode"
           value="A1">
  </fieldset>

  <button type="submit">Gửi</button>
</form>
```

Trong ví dụ:

- Checkbox trong `legend` đầu tiên **không bị fieldset khóa theo cùng quy tắc**; nó có thể là điều khiển dùng để bật nhóm.
- `advancedCode` ở ngoài legend vẫn bị vô hiệu hóa.
- Nếu chưa có JavaScript hoặc cơ chế xử lý tương ứng, checkbox **không tự bật fieldset**; cần mã ứng dụng để thay đổi trạng thái.
- Nếu checkbox được đánh dấu và gửi khi fieldset vẫn disabled, dữ liệu của nó có thể được thu thập theo quy tắc thông thường; mã nâng cao vẫn không được gửi.

### Thử với `matches(":disabled")`

Một điều khiển kế thừa disabled từ `fieldset` có thể có thuộc tính DOM `input.disabled === false` vì **bản thân input không gắn thuộc tính `disabled`**, nhưng vẫn thực sự bị vô hiệu hóa.

```js
const field = document.querySelector("#ma-nang-cao");

console.log(field.disabled);             // false nếu input không có attr disabled
console.log(field.matches(":disabled")); // true vì fieldset cha disabled
```

`:disabled` phản ánh trạng thái vô hiệu hóa theo mô hình HTML, gồm trường hợp kế thừa từ `fieldset`. Nếu logic kiểm tra có nhóm fieldset, **không chỉ đọc `input.disabled` riêng lẻ** rồi kết luận điều khiển đang bật.

## 13. Kiểm tra hợp lệ: `required` và `pattern` có tác dụng không?

Trình duyệt có thể áp dụng **constraint validation** cho nhiều điều khiển, chẳng hạn `required`, `min`, `max`, `pattern` hoặc kiểm tra kiểu `email`. Nhưng khi trường ở trạng thái `readonly` hoặc `disabled` phù hợp, nó **không tham gia** quá trình này.

### Với trường readonly

```html
<input type="email"
       name="emailApproved"
       value="hocvien@example.org"
       readonly>
```

Giá trị có thể được gửi, nhưng trình duyệt không dùng constraint validation của trường chỉ đọc để ngăn submit.

**Không khai báo `required` cùng `readonly`** trên trường input hỗ trợ chỉ đọc để “ép người dùng phải có dữ liệu”. Trường này không cho người dùng sửa, nên `required` không có tác dụng như mong muốn và tổ hợp thuộc tính đó không phù hợp với quy tắc HTML.

### Với trường disabled

```html
<input name="voucher"
       value=""
       disabled>
```

Trường bị khóa, không được gửi và không bị yêu cầu phải nhập trước khi submit. Khi **bật lại trường**, nếu nó có các ràng buộc thích hợp, việc kiểm tra hợp lệ mới có thể áp dụng.

### `willValidate` và `checkValidity()`

```html
<form id="example">
  <label for="read-only">Đã phê duyệt</label>
  <input id="read-only" name="approved"
         type="text" value="OK" readonly>

  <label for="off">Đang tạm khóa</label>
  <input id="off" name="pending"
         type="email" disabled>

  <label for="on">Email mới</label>
  <input id="on" name="email"
         type="email" required>
</form>
```

```js
const approved = document.querySelector("#read-only");
const pending = document.querySelector("#off");
const email = document.querySelector("#on");

console.log(approved.willValidate); // false
console.log(pending.willValidate);  // false
console.log(email.willValidate);    // true, khi không có điều kiện loại trừ khác

console.log(document.querySelector("#example").checkValidity());
// false nếu trường email bắt buộc đang rỗng
```

`willValidate` cho biết điều khiển có là ứng viên tham gia constraint validation hay không. `checkValidity()` kiểm tra các trường đang tham gia, **không kiểm tra mọi giá trị được gửi có đáng tin cậy**.

### Xác thực phía máy chủ vẫn bắt buộc

Ngay cả giá trị của trường `readonly` (được gửi) hoặc dữ liệu của một trường `disabled` (bị loại khỏi yêu cầu thông thường), phía máy chủ phải quyết định liệu giá trị nhận được có hợp lệ và người dùng có quyền dùng nó không. Người gửi có thể tạo yêu cầu HTTP riêng không tuân theo giao diện HTML.

## 14. Bàn phím và khả năng tiếp cận

### Trường readonly: giữ khả năng tiếp cận văn bản

```html
<label for="so-don">Số đơn hàng (chỉ đọc)</label>
<input id="so-don"
       name="orderNo"
       value="DH-2026-102"
       readonly
       aria-describedby="so-don-help">

<p id="so-don-help">
  Mã đã được tạo. Bạn có thể sao chép nhưng không sửa tại bước này.
</p>
```

Điều khiển chỉ đọc vẫn có thể được người dùng bàn phím đưa tiêu điểm tới, thường cho phép chọn và sao chép. Tên trường và lời giải thích giúp người dùng hiểu **vì sao không thể sửa**. Không cần thêm `aria-readonly="true"` vào input đã có thuộc tính `readonly` đúng vì ngữ nghĩa gốc thường đã được trình duyệt phơi bày.

### Trường disabled: giải thích ở ngoài điều khiển

```html
<label for="ma-giam">Mã giảm giá</label>
<input id="ma-giam" name="promoCode" disabled>

<p id="giai-thich-ma">
  Mã giảm giá chỉ mở khi khóa học có chương trình ưu đãi.
</p>
```

Người dùng không thể chắc chắn đưa tiêu điểm vào trường disabled, nên thông báo quan trọng phải **đọc được ở ngoài trường**. Nếu cần quan hệ mô tả, có thể thêm `aria-describedby="giai-thich-ma"` vào trường, nhưng **đừng chỉ dựa vào việc trường bị disabled được công nghệ hỗ trợ thông báo**.

### Không dùng màu làm cách giải thích duy nhất

Hai trường cùng có thể được CSS tô xám, nhưng một trường là `readonly` và trường kia là `disabled`. Nếu ý nghĩa khác nhau, hãy dùng nhãn như “Chỉ đọc”, “Chưa mở”, “Không khả dụng cho khóa học này”, thay vì yêu cầu người dùng tự suy đoán qua màu.

## 15. CSS: phân biệt giao diện với trạng thái thực

CSS có thể phản ánh trạng thái qua pseudo-class:

```css
input:disabled,
select:disabled,
button:disabled,
textarea:disabled {
  background-color: #eceff2;
  color: #394453;
  cursor: not-allowed;
}

input[readonly],
textarea[readonly] {
  background-color: #f7f9fb;
  border-style: dashed;
}

input:focus-visible,
textarea:focus-visible,
select:focus-visible,
button:focus-visible {
  outline: 3px solid #2459a4;
  outline-offset: 2px;
}
```

- `:disabled` khớp trạng thái vô hiệu hóa thực, gồm trường hợp kế thừa từ `fieldset`.
- `[readonly]` nhắm vào **phần tử thực sự có thuộc tính `readonly`**.
- `:focus-visible` giúp người dùng nhận biết tiêu điểm.
- Màu chữ và nền vẫn phải đủ độ tương phản trong giao diện thực.

### `:read-only` không đồng nghĩa với `[readonly]`

CSS có pseudo-class `:read-only`, nhưng nó **rộng hơn** việc phần tử mang thuộc tính HTML `readonly`. Nhiều phần tử không thể chỉnh sửa, kể cả các phần tử không phải input, có thể khớp `:read-only`.

Vì vậy, nếu muốn tạo kiểu riêng cho các trường được tác giả khóa bằng thuộc tính HTML, dùng:

```css
input[readonly],
textarea[readonly] {
  /* Chỉ các trường mang thuộc tính readonly */
}
```

Đừng viết `*:read-only` với suy nghĩ nó chỉ nhắm đến những input có `readonly`; điều đó có thể ảnh hưởng tới nhiều phần tử khác trên trang.

### `pointer-events: none` không thay cho `disabled`

```css
/* Không tương đương với disabled */
.field-locked {
  pointer-events: none;
}
```

CSS trên chủ yếu ảnh hưởng tới cách nhận tương tác con trỏ. Nó **không tự làm điều khiển bị loại khỏi FormData**, cũng không bảo đảm bị loại khỏi điều hướng bằng bàn phím hoặc constraint validation. Muốn vô hiệu hóa một điều khiển HTML, dùng thuộc tính **`disabled`** tương ứng.

## 16. ARIA: `aria-disabled` khác `disabled`

Có những thành phần tương tác tùy biến cần mô tả rằng chúng **chưa khả dụng**. `aria-disabled="true"` có thể thông báo trạng thái này cho công nghệ hỗ trợ, nhưng nó **không tự** ngăn sự kiện, không tự điều chỉnh hành vi bàn phím và không tự loại dữ liệu gửi.

```html
<!-- Chỉ thông báo trạng thái; không tự chặn click -->
<button type="button" aria-disabled="true">
  Tác vụ chưa mở
</button>
```

Nếu chỉ muốn một nút HTML gốc không được kích hoạt, cách đơn giản và nhất quán hơn là:

```html
<button type="button" disabled>
  Tác vụ chưa mở
</button>
```

Với một nút phải **vẫn có thể nhận tiêu điểm** để giải thích lý do chưa khả dụng, `aria-disabled` có thể là một phần của mẫu thiết kế đặc biệt. Nhưng khi đó ứng dụng phải chặn hành động thật từ mọi đường kích hoạt phù hợp, trình bày trạng thái rõ ràng và kiểm thử bằng bàn phím/công nghệ hỗ trợ.

Không coi `aria-disabled` là bản sao hoàn toàn của `disabled`. Không cần thêm nó vào mọi nút đã `disabled` vì ngữ nghĩa gốc đã diễn đạt trạng thái.

### `aria-readonly`

`aria-readonly="true"` dùng trong một số mẫu tương tác hoặc widget ARIA có trạng thái chỉ đọc. Với `input readonly` hoặc `textarea readonly` gốc, **ưu tiên thuộc tính HTML**. ARIA không thay thế cách trình duyệt thu thập giá trị gửi form.

## 17. Nếu `select` cần khóa nhưng vẫn phải gửi giá trị?

`<select>` **không hỗ trợ `readonly`**. Nếu đặt `disabled` lên select, dữ liệu của nó sẽ bị loại khỏi form.

Có ba cách thiết kế, tùy mục đích:

**Cách A — Nếu chỉ cần trình bày:** Hiển thị văn bản thay vì giả lập điều khiển chọn:

```html
<dl>
  <dt>Gói đã đăng ký</dt>
  <dd>Cơ bản</dd>
</dl>
```

Nếu không cần gửi dữ liệu, đây có thể là giải pháp đơn giản nhất.

**Cách B — Hiển thị giá trị và gửi một hidden input:**

```html
<form action="/dang-ky" method="post">
  <p>Gói đã chọn: <strong>Cơ bản</strong></p>

  <input type="hidden" name="plan" value="basic">

  <button type="submit">Xác nhận</button>
</form>
```

`hidden` giúp gửi mã `basic`, còn đoạn văn hiển thị tên dễ đọc. **Trường ẩn không phải trường bí mật và có thể bị sửa**; máy chủ phải xác thực xem người dùng có được đăng ký gói đó hay không.

**Cách C — Giữ select disabled để cho thấy các lựa chọn, đồng thời gửi hidden input:**

```html
<form action="/dang-ky" method="post">
  <label for="plan-display">Gói đã chốt</label>
  <select id="plan-display" disabled>
    <option value="basic" selected>Cơ bản</option>
    <option value="pro">Nâng cao</option>
  </select>

  <input type="hidden" name="plan" value="basic">
  <button type="submit">Xác nhận</button>
</form>
```

Lưu ý:

- `select` không cần `name` ở mẫu này vì bị disabled và chỉ mang vai trò hiển thị.
- `input hidden` có `name="plan"` để cung cấp đúng một cặp dữ liệu.
- **Không để hidden input và select đang bật cùng `name="plan"`** mà không dự định cách xử lý các giá trị trùng.
- Cần giữ văn bản hiển thị, lựa chọn và hidden value **đồng bộ** khi điều kiện thay đổi.
- Giá trị hidden vẫn không được tin cậy ở phía máy chủ.

Nếu muốn người dùng vẫn có thể đọc, sao chép và tham khảo một mã dài, một trường văn bản `readonly` có thể thích hợp hơn một `select disabled`.

## 18. Thay đổi trạng thái bằng JavaScript

`readonly` và `disabled` có thể được bật hoặc tắt theo điều kiện giao diện. Ví dụ: mã học viên luôn chỉ đọc, còn ô ghi chú chỉ được mở khi người dùng chọn “Cho phép nhập ghi chú”.

```html
<form id="form-ghi-chu" action="/ghi-chu" method="post">
  <label for="ma-hoc-vien">Mã học viên</label>
  <input id="ma-hoc-vien" name="studentId"
         value="HV-204" readonly>

  <label>
    <input id="bat-ghi-chu" type="checkbox">
    Tôi muốn thêm ghi chú
  </label>

  <label for="ghi-chu">Ghi chú bổ sung</label>
  <textarea id="ghi-chu"
            name="note"
            rows="4"
            disabled></textarea>

  <button type="submit">Gửi</button>
</form>

<script>
  const toggle = document.querySelector("#bat-ghi-chu");
  const note = document.querySelector("#ghi-chu");

  function syncNote() {
    note.disabled = !toggle.checked;
  }

  toggle.addEventListener("change", syncNote);
  syncNote();
</script>
```

Trong ví dụ:

- Ban đầu checkbox chưa chọn nên `note` disabled, không nằm trong FormData.
- Khi người dùng đánh dấu checkbox, script gỡ disabled; `note` trở thành trường có thể nhập và **có thể được gửi**.
- Nếu người dùng bỏ chọn sau khi đã nhập, trường bị khóa lại nhưng `note.value` có thể vẫn tồn tại trong DOM; vì đang disabled nên giá trị **không được gửi**.
- Mã học viên vẫn chỉ đọc, vẫn tham gia gửi nếu đủ điều kiện.
- Checkbox không có `name` vì ví dụ chỉ dùng nó làm điều khiển giao diện; dữ liệu máy chủ nhận là sự có mặt hoặc vắng mặt của `note`.

**Vấn đề phục hồi khi JavaScript lỗi:** mẫu này ban đầu để ghi chú disabled nên người dùng **không thể thêm ghi chú nếu script không chạy**. Nếu chức năng ghi chú là thiết yếu, hãy chọn thiết kế HTML nền tảng khác: để textarea hoạt động mặc định, chỉ dùng JavaScript như nâng cấp tùy chọn, hoặc cung cấp trang xử lý riêng không phụ thuộc script.

### Thay đổi thuộc tính và giá trị là hai việc khác nhau

```js
note.disabled = false;         // Mở khóa tương tác/gửi dữ liệu.
note.readOnly = true;          // Chỉ đọc nếu muốn giữ giá trị được gửi.
note.value = "Ghi chú có sẵn"; // Đổi nội dung; không tự bỏ khóa.
```

Đừng suy luận “đã gán `value` bằng JavaScript thì trường sẽ gửi”. Điều kiện `disabled` vẫn có thể loại trường khỏi dữ liệu gửi.

## 19. Thay đổi theo điều kiện: tránh vô tình bỏ dữ liệu cần thiết

Giả sử một trang yêu cầu ghi nhận loại tài liệu, nhưng khi dùng `disabled` để khóa trường thì nó biến mất khỏi request. Đây là lỗi nghiệp vụ thường gặp.

**Mẫu có rủi ro:**

```html
<form action="/luu" method="post">
  <label for="loai-tai-lieu">Loại tài liệu</label>
  <select id="loai-tai-lieu" name="documentType" disabled>
    <option value="certificate" selected>Chứng chỉ</option>
  </select>

  <button type="submit">Lưu</button>
</form>
```

Nếu máy chủ chờ trường `documentType`, dữ liệu sẽ thiếu.

**Giải pháp có chủ đích:**

```html
<form action="/luu" method="post">
  <p>Loại tài liệu: <strong>Chứng chỉ</strong></p>
  <input type="hidden" name="documentType" value="certificate">

  <button type="submit">Lưu</button>
</form>
```

Hoặc, tốt hơn trong những hệ thống có quy tắc đủ rõ, máy chủ có thể suy ra loại tài liệu từ bản ghi hoặc phiên thao tác **đã xác thực**, thay vì tin vào một trường do người dùng có thể sửa.

### Không dùng `readonly` hoặc `disabled` làm cơ chế phân quyền

Một người dùng có thể:

- Mở DevTools và bỏ thuộc tính.
- Gán lại giá trị từ Console.
- Gửi request trực tiếp bằng công cụ HTTP.
- Thay đổi giá trị hidden input.

Do đó, việc máy chủ chấp nhận `courseId` hay `documentType` phải dựa trên **xác thực, phân quyền và quy tắc nghiệp vụ**, không dựa vào việc trường trên giao diện đã bị khóa.

## 20. Kiểm tra thực tế với trạng thái ban đầu, thay đổi và reset

Một form có thể có ba trạng thái:

1. **Ban đầu:** giá trị được cung cấp từ HTML, thuộc tính `readonly`/`disabled` hiện tại.
2. **Sau tương tác:** mã JavaScript có thể bật/tắt điều khiển và người dùng có thể sửa các trường được mở.
3. **Sau reset:** giá trị của nhiều điều khiển được khôi phục theo cơ chế reset, nhưng **việc reset form không tự bỏ thuộc tính `disabled` hoặc `readonly`** đã được đặt.

Ví dụ:

```html
<form id="thu-nghiem">
  <label for="ma">Mã</label>
  <input id="ma" name="code" value="HTML-101" readonly>

  <label for="ghi-chu-reset">Ghi chú</label>
  <input id="ghi-chu-reset" name="note"
         value="Chưa mở" disabled>

  <button type="reset">Đặt lại</button>
</form>
```

```js
const form = document.querySelector("#thu-nghiem");
const code = document.querySelector("#ma");
const note = document.querySelector("#ghi-chu-reset");

console.log([...new FormData(form).entries()]);
// [["code", "HTML-101"]] — note đang disabled.

note.disabled = false;
note.value = "Nội dung mới";

console.log([...new FormData(form).entries()]);
// Có code và note.

form.reset();

console.log(note.value);    // "Chưa mở", theo giá trị mặc định.
console.log(note.disabled); // false, vì reset không tự bật lại disabled.
```

Điều này quan trọng nếu ứng dụng mong nút reset khôi phục **toàn bộ trạng thái giao diện**: khi cần, phải có mã riêng đồng bộ trạng thái `disabled`/`readonly` sau reset, thay vì kỳ vọng HTML tự thực hiện.

## 21. Những lỗi thường gặp

### Lỗi 1: Dùng `disabled` cho giá trị bắt buộc gửi

```html
<!-- Mã khóa học sẽ không có trong FormData -->
<input name="courseId" value="HTML-101" disabled>
```

**Sửa:** nếu cần giữ dưới dạng trường văn bản không được sửa trực tiếp, dùng `readonly`:

```html
<input name="courseId" value="HTML-101" readonly>
```

Và luôn kiểm tra giá trị ở máy chủ.

### Lỗi 2: Dùng `readonly` trên `select`

```html
<!-- readonly không khóa được select theo chuẩn -->
<select name="level" readonly>
  <option value="basic" selected>Cơ bản</option>
  <option value="advanced">Nâng cao</option>
</select>
```

**Sửa:** dùng giải pháp hiển thị văn bản/hidden input hoặc `disabled` nếu không cần gửi; không giả định `readonly` áp dụng cho mọi điều khiển.

### Lỗi 3: Ghi `disabled="false"` rồi nghĩ trường đang bật

```html
<!-- Vẫn bị vô hiệu hóa -->
<input name="voucher" value="WINTER" disabled="false">
```

**Sửa:** xóa thuộc tính `disabled`, hoặc dùng `element.disabled = false` khi thay đổi bằng script.

### Lỗi 4: Gắn `required` cho trường không thể sửa

```html
<!-- Tổ hợp không phù hợp: trường chỉ đọc không tham gia kiểm tra required -->
<input name="approvedCode" value="" readonly required>
```

**Sửa:** xác định quy tắc bắt buộc ở phía máy chủ; không trông chờ trình duyệt yêu cầu người dùng điền một trường mà họ không thể sửa.

### Lỗi 5: Chỉ dùng CSS để khóa trường

```html
<input class="khoa-bang-css" name="voucher" value="WINTER">
```

```css
.khoa-bang-css {
  pointer-events: none;
  opacity: 0.5;
}
```

**Sai kỳ vọng:** trường vẫn có thể tham gia gửi dữ liệu và có thể còn đường tương tác bằng bàn phím. **Sửa:** dùng thuộc tính HTML `disabled` hoặc `readonly` theo mục đích.

### Lỗi 6: Dùng `aria-disabled` như `disabled`

```html
<!-- Vẫn có thể hoạt động nếu không có mã ngăn chặn -->
<button type="submit" aria-disabled="true">Gửi</button>
```

**Sửa:** dùng `disabled` cho nút gốc khi thật sự cần khóa, hoặc triển khai một mẫu ARIA có đầy đủ logic ngăn kích hoạt và kiểm thử nếu cần giữ tiêu điểm.

### Lỗi 7: Coi mã chỉ đọc là mã không thể bị giả

```html
<input name="price" value="100000" readonly>
```

Nếu máy chủ lấy `price` từ form mà không kiểm tra, người gửi có thể sửa request thành `price=1`. **Sửa:** giá, quyền và dữ liệu có tác động quan trọng phải được tính hoặc xác minh ở máy chủ.

### Lỗi 8: Dùng tooltip của nút disabled làm lời giải thích duy nhất

Người dùng bàn phím thường không thể đặt tiêu điểm vào nút disabled. **Sửa:** đặt văn bản giải thích hoặc thông báo trạng thái cạnh nút và đảm bảo nó có thể đọc bằng công nghệ hỗ trợ.

### Lỗi 9: Không kiểm tra `fieldset disabled`

```html
<fieldset disabled>
  <legend>Thông tin thanh toán</legend>
  <input name="account" value="A1">
</fieldset>
```

Dù `input` không có thuộc tính `disabled` riêng, nó vẫn bị khóa bởi fieldset. **Sửa:** kiểm tra trạng thái kế thừa và dùng `matches(":disabled")` khi cần.

### Lỗi 10: Tưởng `form.reset()` tự mở khóa điều khiển

Reset thường khôi phục giá trị mặc định chứ không có nghĩa xóa thuộc tính `disabled` hoặc `readonly`. Nếu ứng dụng đã đổi trạng thái qua script, cần thiết kế logic khôi phục riêng.

### Lỗi 11: Ẩn dữ liệu cần gửi trong một select disabled mà không có phương án thay thế

```html
<select name="plan" disabled>
  <option value="basic" selected>Cơ bản</option>
</select>
```

Không có `plan` trong FormData. **Sửa:** nếu máy chủ cần nhận một mã rõ ràng, dùng giải pháp hidden input có kiểm tra hoặc để máy chủ suy ra mã từ ngữ cảnh đáng tin cậy.

## 22. Bài thực hành: sửa biểu mẫu đăng ký khóa học

**Bối cảnh:** Một website khóa học có các trường sau:

| Trường | Giá trị ban đầu | Quy tắc |
| --- | --- | --- |
| Mã khóa học | `HTML-101` | Người học được xem/sao chép, **không tự sửa**; **phải gửi**. |
| Email liên hệ | `hocvien@example.org` | Người học có thể chỉnh sửa; **phải gửi**. |
| Mã ưu đãi | `WINTER` | **Chưa được phép nhập**; **không gửi** khi chưa mở. |
| Hình thức học | `online` | Đang khóa để xem; máy chủ **vẫn cần xác định** hình thức đăng ký. |
| Nút gửi | “Gửi đăng ký” | Phải hoạt động bằng HTML gốc khi điều kiện đăng ký đã mở. |

Mã ban đầu cố tình có lỗi:

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <label for="course">Mã khóa học</label>
  <input id="course" name="courseId"
         value="HTML-101" disabled>

  <label for="email">Email liên hệ</label>
  <input id="email" name="email"
         type="email" value="hocvien@example.org" required>

  <label for="promo">Mã ưu đãi</label>
  <input id="promo" name="promoCode"
         value="WINTER" readonly>

  <label for="format">Hình thức học</label>
  <select id="format" name="format" disabled>
    <option value="online" selected>Trực tuyến</option>
    <option value="onsite">Trực tiếp</option>
  </select>

  <button type="submit">Gửi đăng ký</button>
</form>
```

**Yêu cầu:**

1. Chỉnh `courseId` từ `disabled` sang cơ chế phù hợp để **giữ khả năng xem và gửi**.
2. Đổi `promoCode` sang cơ chế phù hợp để **không cho nhập và không gửi**.
3. Giải thích vì sao `select readonly` không phải giải pháp cho `format`.
4. Chọn cách truyền đạt và gửi `format=online` khi người dùng không được thay đổi lựa chọn. Có thể dùng văn bản hiển thị và `input type="hidden"`.
5. Viết mã JavaScript kiểm tra các cặp tên–giá trị bằng `new FormData(form)` mà **không gửi request**.
6. Dự đoán dữ liệu POST ở trạng thái ban đầu.
7. Nêu ít nhất ba điều máy chủ phải kiểm tra, dù giao diện có các trường bị khóa.
8. Nếu sau này chương trình ưu đãi mở, giải thích cách bật lại trường mã ưu đãi và hậu quả với dữ liệu gửi.
9. Kiểm tra thao tác bàn phím, nhãn và nội dung giải thích trạng thái khóa.
10. Đề xuất cách giữ trang có chức năng khi JavaScript không hoạt động.

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu</summary>

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <div>
    <label for="course">Mã khóa học (chỉ đọc)</label>
    <input id="course"
           name="courseId"
           value="HTML-101"
           readonly>
  </div>

  <div>
    <label for="email">Email liên hệ</label>
    <input id="email"
           name="email"
           type="email"
           value="hocvien@example.org"
           autocomplete="email"
           required>
  </div>

  <div>
    <label for="promo">Mã ưu đãi (chưa mở)</label>
    <input id="promo"
           name="promoCode"
           value="WINTER"
           disabled>
    <p>Chương trình ưu đãi chưa áp dụng cho khóa học này.</p>
  </div>

  <div>
    <p>Hình thức học: <strong>Trực tuyến</strong></p>
    <input type="hidden" name="format" value="online">
  </div>

  <button type="submit">Gửi đăng ký</button>
</form>
```

**Kiểm tra bằng Console:**

```js
const form = document.querySelector("#dang-ky");

const data = new FormData(form);
console.log([...data.entries()]);
```

**Kết quả dự kiến:**

```text
[
  ["courseId", "HTML-101"],
  ["email", "hocvien@example.org"],
  ["format", "online"]
]
```

Với mã hóa POST mặc định, body có thể tương đương:

```text
courseId=HTML-101&email=hocvien%40example.org&format=online
```

Không có `promoCode` vì trường đang disabled. `courseId` vẫn được gửi vì readonly. Giá trị `format` lấy từ hidden input, không phải từ một select disabled.

**Khi muốn mở chương trình ưu đãi**, có thể bỏ `disabled` khỏi trường promo trong HTML mới, hoặc thay đổi bằng `promo.disabled = false` nếu dùng JavaScript. Lúc đó `promoCode=WINTER` sẽ có mặt trong dữ liệu gửi nếu người dùng không thay đổi giá trị. Phải cân nhắc liệu giá trị có sẵn `WINTER` có đúng mục đích và còn hiệu lực không.

**Máy chủ phải kiểm tra:** khóa học tồn tại và còn cho đăng ký; người dùng có quyền chọn khóa học; email hợp lệ; hình thức học `online` có được áp dụng không; mã ưu đãi (nếu được gửi) có hợp lệ và được phép không; tránh yêu cầu trùng và bảo vệ CSRF khi thích hợp. Giá trị hidden và readonly vẫn có thể bị sửa ngoài giao diện.

**Khi JavaScript không hoạt động**, biểu mẫu gốc vẫn gửi được vì dùng `<form method="post">` và `<button type="submit">`. Trường promo vốn chưa mở nên không cần script để khóa. Nếu website muốn có phiên bản cho phép mở ưu đãi, máy chủ có thể render một trang biểu mẫu mới với trạng thái phù hợp thay vì bắt buộc phải có mã JavaScript.

</details>

## 23. Danh sách kiểm tra khi triển khai

- [ ] Đã xác định trường chỉ đọc hay thực sự không khả dụng?
- [ ] Trường cần gửi có `name` và không bị `disabled`?
- [ ] `readonly` chỉ được dùng trên các loại input phù hợp hoặc `textarea`?
- [ ] Không đặt `readonly` cho `select`, checkbox, radio hoặc nút?
- [ ] Với fieldset disabled, đã tính cả các điều khiển con và ngoại lệ legend đầu tiên?
- [ ] Đã kiểm tra trường readonly có thể lấy tiêu điểm và đọc/sao chép khi thích hợp?
- [ ] Nút hoặc trường disabled có lời giải thích rõ ràng bên ngoài, không chỉ dựa vào màu sắc hay tooltip?
- [ ] Đã kiểm tra `FormData` trước và sau khi đổi trạng thái?
- [ ] Trên GET, dữ liệu readonly có vô tình đưa thông tin nhạy cảm lên URL không?
- [ ] Trên POST, trường disabled có bị thiếu khỏi body mà máy chủ đang yêu cầu không?
- [ ] Không dùng `required` để mong trình duyệt buộc nhập trường đã readonly/disabled?
- [ ] Không dùng `aria-disabled` hoặc CSS `pointer-events` như thể chúng là `disabled`?
- [ ] Với select khóa nhưng cần gửi, đã có một giải pháp dữ liệu nhất quán và được máy chủ kiểm tra?
- [ ] Khi dùng JavaScript bật/tắt, đã kiểm tra tình huống không có JavaScript?
- [ ] Khi reset, đã kiểm tra trạng thái khóa cần được đồng bộ riêng không?
- [ ] Máy chủ kiểm tra quyền, dữ liệu và quy tắc nghiệp vụ, không tin tuyệt đối vào readonly/disabled/hidden?
- [ ] Đã thử bằng bàn phím, DevTools và các tình huống mạng chậm hoặc request lỗi?

## 24. Ghi nhớ

- **`readonly` = chỉ đọc**, thường vẫn nhận tiêu điểm và **giá trị vẫn được gửi** nếu trường đủ điều kiện.
- **`disabled` = vô hiệu hóa**, không cho tương tác thông thường, **không tham gia constraint validation và không được gửi** theo cơ chế form.
- Cả hai là **boolean attribute**: `readonly="false"` và `disabled="false"` vẫn mang nghĩa bật.
- `readonly` chỉ phù hợp với một số `input` và `textarea`; `select`, checkbox, radio, file và button **không có `readonly` theo cơ chế đó**.
- `disabled` có thể áp dụng cho `input`, `select`, `textarea`, `button`, `option`, `optgroup` và `fieldset`; fieldset có ngoại lệ với điều khiển trong legend đầu tiên.
- **GET/POST không đổi quy tắc loại trường**: readonly vẫn gửi, disabled không gửi; khác nhau ở cách dữ liệu được truyền và ý nghĩa yêu cầu.
- Dùng `FormData` để kiểm tra giá trị gửi, `:disabled` để kiểm tra trạng thái vô hiệu hóa và `willValidate` để hiểu việc tham gia constraint validation.
- Nếu cần một giá trị ổn định của `select` bị khóa, cân nhắc văn bản hiển thị cộng hidden input, nhưng **không coi hidden hay readonly là bảo mật**.
- Thiết kế nhãn, lời giải thích và điều hướng bàn phím rõ ràng; HTML gốc cần hữu ích khi CSS hoặc JavaScript không hoạt động.
- **Máy chủ là nơi quyết định dữ liệu nào được phép chấp nhận**, kể cả khi giao diện đã khóa trường.

**Tài liệu tham khảo:** [HTML Living Standard – Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#enabling-and-disabling-form-controls-the-disabled-attribute), [HTML Living Standard – Input](https://html.spec.whatwg.org/multipage/input.html#the-readonly-attribute), [MDN – readonly](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/readonly), [MDN – disabled](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled), [MDN – FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData), [MDN – textarea](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/textarea), [WCAG 2.2](https://www.w3.org/TR/WCAG22/).
