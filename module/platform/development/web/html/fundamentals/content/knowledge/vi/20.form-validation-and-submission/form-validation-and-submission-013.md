# Kiểm thử bàn phím qua các bước biểu mẫu, lỗi xác thực và quay lại bước trước mà không mất dữ liệu hợp lệ

**Chương:** Xác thực và gửi biểu mẫu  
**Học phần:** WEB_HTML

Một biểu mẫu đăng ký gồm ba bước: **Thông tin người học → Lựa chọn khóa học → Kiểm tra và gửi**. Người dùng đang ở bước 2, đã nhập một ghi chú hợp lệ, nhưng muốn quay lại sửa email ở bước 1. Khi nhấn **Quay lại**, liệu email và ghi chú đã nhập có còn nguyên? Nếu họ để trống một trường bắt buộc rồi nhấn **Tiếp tục** bằng bàn phím, thông báo lỗi có xuất hiện ở nơi dễ tìm, và focus có đến đúng trường cần sửa không?

Đây không chỉ là vấn đề trang trí nút “Tiếp” và “Quay lại”. Một biểu mẫu nhiều bước cần kết hợp **HTML ngữ nghĩa, ràng buộc dữ liệu, điều hướng focus, quản lý trạng thái và cách gửi phù hợp**. Kiểm thử chỉ bằng chuột có thể bỏ qua các lỗi nghiêm trọng mà người dùng bàn phím hoặc trình đọc màn hình sẽ gặp.

Bài học thuộc WEB_HTML: thiết kế biểu mẫu và cấu trúc trang đúng ngữ nghĩa, dễ tiếp cận; hiểu DOM và việc trình duyệt xử lý các điều khiển, xác thực và gửi dữ liệu. Biểu mẫu cũng cần duy trì đường sử dụng tối thiểu khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay thất bại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế **một kịch bản kiểm thử chỉ dùng bàn phím** cho biểu mẫu nhiều bước.
2. Phân biệt **chuyển bước**, **gửi biểu mẫu**, **quay lại bước trước** và **khôi phục giá trị mặc định**.
3. Sử dụng `<form>`, `<label>`, `<fieldset>`, `<legend>`, `<button>` và các ràng buộc như `required`, `type`, `minlength` đúng ngữ nghĩa.
4. Phát hiện lỗi xác thực, đưa focus đến trường không hợp lệ, thông báo bằng văn bản và tránh bẫy bàn phím.
5. Giải thích vì sao **ẩn một bước không đồng nghĩa xóa giá trị** và vì sao `disabled` ảnh hưởng đến kiểm tra hợp lệ **và dữ liệu được gửi**.
6. Giữ dữ liệu hợp lệ khi người dùng chuyển tới/lùi giữa các bước, kể cả trường hợp có lỗi ở một bước khác.
7. Phân biệt trạng thái giữ trong **một trang có JavaScript** với việc lưu dữ liệu khi **chuyển sang tài liệu/trang khác**.
8. Triển khai và kiểm tra một ví dụ HTML hoàn chỉnh có ba bước và phương án dùng được khi JavaScript không chạy.

## 1. Xác định đúng hành vi mong đợi

Ta dùng một tình huống giả định:

- **Bước 1 — Thông tin người học:** Họ tên và email, cả hai bắt buộc.
- **Bước 2 — Lựa chọn khóa học:** Khóa học bắt buộc, ghi chú tùy chọn.
- **Bước 3 — Xem lại và gửi:** Tóm tắt dữ liệu đã nhập, nút Quay lại và nút Gửi.

Người học dùng hoàn toàn bàn phím để thực hiện:

```text
Bước 1                     Bước 2                       Bước 3
Họ tên  [________]          Khóa học [________]          Xem lại dữ liệu
Email   [________]          Ghi chú  [________]          Họ tên: ...
          [Tiếp tục]          [Quay lại] [Tiếp tục]         [Quay lại] [Gửi]
               |                     |                        |
      Kiểm tra bước 1        Kiểm tra bước 2             Kiểm tra toàn bộ
               |                     |                        |
        Hợp lệ mới đi tiếp     Hợp lệ mới đi tiếp          Gửi form
```

**Tiêu chí thành công:**

- Dùng `Tab` và `Shift+Tab` có thể đi đến các điều khiển cần thiết.
- Có thể kích hoạt nút bằng bàn phím và thấy focus sau chuyển bước.
- Không thể bỏ qua yêu cầu nhập hợp lệ chỉ bằng cách nhấn Tiếp tục.
- Nếu có lỗi, người dùng **biết lỗi ở đâu, vì sao lỗi và cách sửa**.
- Quay lại một bước không tự làm rỗng những giá trị đã nhập hợp lệ.
- Sau khi sửa email ở bước 1, quay về bước 2 vẫn thấy khóa học và ghi chú đã chọn.
- Khi Gửi, máy chủ nhận **đủ dữ liệu của các bước**, không chỉ bước đang hiển thị.
- Nếu JavaScript bị tắt, biểu mẫu vẫn có thể cung cấp một đường nhập và gửi cơ bản.

### 1.1. Phân biệt bốn thao tác

| Thao tác | Mục đích | Có xóa giá trị đã nhập không? | Có gửi lên máy chủ không? |
| --- | --- | --- | --- |
| **Tiếp tục** | Sang bước kế nếu bước hiện tại hợp lệ | **Không** | Thường không, trong wizard một trang |
| **Quay lại** | Xem/chỉnh sửa bước trước | **Không** | Thường không, trong wizard một trang |
| **Khôi phục** (`type="reset"`) | Reset form về các giá trị mặc định trong DOM | **Có thể** | Không |
| **Gửi** (`type="submit"`) | Kết thúc quy trình và gửi dữ liệu | Không phải mục đích của thao tác | Có, nếu không bị chặn hoặc hủy gửi |

**Quay lại không phải Reset.** Dùng nhầm `<button type="reset">Quay lại</button>` là lỗi có thể khiến người dùng mất các thay đổi vừa nhập.

### 1.2. Kiểm thử hành vi thay vì chỉ nhìn giao diện

Một nút Tiếp tục có thể trông đúng với chuột nhưng không có hành vi bàn phím:

```html
<!-- Không nên: span không có hành vi nút gốc -->
<span onclick="chuyenBuoc()">Tiếp tục</span>
```

Thay bằng nút thật:

```html
<button type="button">Tiếp tục</button>
```

Đối với điều hướng nội bộ trong cùng một trang, `type="button"` ngăn việc vô tình gửi form. Ở bước cuối, dùng nút gửi thực:

```html
<button type="submit">Gửi đăng ký</button>
```

Không bắt người dùng phải có chuột, không thay nút bằng một phần tử không tương tác chỉ vì dễ tạo kiểu CSS.

## 2. Cấu trúc HTML có ý nghĩa trước khi thêm logic nhiều bước

Đây là nền tảng giúp người dùng hiểu một trường thuộc câu hỏi nào:

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Thông tin người học</legend>

    <label for="ho-ten">Họ tên</label>
    <input
      id="ho-ten"
      name="hoTen"
      type="text"
      autocomplete="name"
      required
    >

    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </fieldset>

  <button type="submit">Gửi</button>
</form>
```

Giải thích:

- `<form>` đại diện một quá trình gửi dữ liệu.
- `<fieldset>` nhóm các trường có cùng nhiệm vụ.
- `<legend>` đặt tên nhóm, hữu ích cho công nghệ hỗ trợ.
- `<label for>` liên kết với `id` của input; nhấn nhãn cũng có thể giúp focus vào điều khiển thích hợp.
- `name` là tên dữ liệu khi gửi, **không** được thay bằng `id`.
- `required` yêu cầu có giá trị; `type="email"` kiểm tra cú pháp email cơ bản theo cơ chế HTML.
- `autocomplete` là gợi ý mục đích trường cho tính năng tự điền, không phải công cụ lưu dữ liệu nhiều bước.

### 2.1. Tiêu đề bước giúp định hướng

Trong wizard có nhiều vùng nội dung, nên có một tiêu đề xác định bước đang hiển thị:

```html
<section aria-labelledby="buoc-mot">
  <h2 id="buoc-mot" tabindex="-1">
    Bước 1: Thông tin người học
  </h2>
  ...
</section>
```

`tabindex="-1"` cho phép script **đưa focus đến heading** khi chuyển bước, nhưng không thêm heading thành một điểm dừng `Tab` thông thường.

Đừng dùng `<h4>` chỉ vì muốn chữ nhỏ nếu cấu trúc hợp lý là `<h2>`; cấp heading là cấu trúc tài liệu, còn kích thước chữ nên do CSS quyết định.

### 2.2. Thông báo tiến độ có văn bản

```html
<p id="tien-do" aria-live="polite">
  Bước 1 trong 3: Thông tin người học
</p>
```

Nếu script cập nhật văn bản sau khi chuyển bước, vùng `aria-live="polite"` có thể giúp công nghệ hỗ trợ nhận biết tiến độ. Đừng chỉ đổi màu một chấm tròn hoặc một thanh tiến độ mà không có tên bước đọc được.

Tuy nhiên, không nên tạo quá nhiều vùng live cùng báo một nội dung. Trong thực tế, việc đưa focus đến heading bước mới thường là một tín hiệu định hướng quan trọng; thông báo tiến độ đóng vai trò bổ sung.

### 2.3. Trình tự DOM phải có ý nghĩa

Một thứ tự hợp lý:

```text
Heading của bước
  → Đoạn hướng dẫn
  → Nhãn và điều khiển 1
  → Nhãn và điều khiển 2
  → Thông báo lỗi liên quan
  → Quay lại (nếu có)
  → Tiếp tục hoặc Gửi
```

CSS có thể thay đổi vị trí hình ảnh, nhưng **thứ tự focus** nên theo trình tự đọc và nhiệm vụ của người dùng. Không dùng các `tabindex` dương như `tabindex="5"` hoặc `tabindex="10"` để “điều khiển” thứ tự Tab; nó dễ tạo thứ tự khó dự đoán.

## 3. Kế hoạch kiểm thử bàn phím

### 3.1. Những phím cần kiểm tra

| Phím/thao tác | Mục đích kiểm tra |
| --- | --- |
| `Tab` | Đi đến điều khiển focus tiếp theo theo thứ tự tự nhiên. |
| `Shift+Tab` | Di chuyển ngược đến điều khiển trước. |
| `Enter` | Kích hoạt nút phù hợp; có thể kích hoạt gửi form khi đang ở một số trường. |
| `Space` | Kích hoạt nút hoặc thay đổi checkbox tùy điều khiển đang focus. |
| Mũi tên | Thay đổi radio/select theo hành vi của trình duyệt/thiết bị. |
| `Escape` | Đóng một số giao diện tạm thời nếu có; không tự được bảo đảm là “quay lại bước”. |
| Phím điều hướng trình đọc màn hình | Duyệt heading, label, form control và thông báo lỗi. |

Các phím có thể thay đổi theo loại điều khiển và nền tảng. Đừng viết logic chỉ hỗ trợ một phím trong một trình duyệt rồi kết luận wizard đã tiếp cận tốt.

### 3.2. Ma trận kiểm thử tối thiểu

| Mã | Thao tác | Kết quả cần đạt |
| --- | --- | --- |
| KB-01 | Tab qua bước 1 | Focus theo thứ tự hợp lý: tên → email → Tiếp tục. |
| KB-02 | Để trống tên và nhấn Tiếp tục | Vẫn ở bước 1; lỗi được thông báo, focus đến trường sai. |
| KB-03 | Nhập tên nhưng email sai cú pháp | Không sang bước 2; chỉ rõ email cần sửa. |
| KB-04 | Điền bước 1 hợp lệ bằng bàn phím | Sang bước 2; heading bước 2 có thể nhận focus. |
| KB-05 | Để trống khóa học rồi nhấn Tiếp tục | Vẫn bước 2; yêu cầu chọn khóa học được chỉ ra. |
| KB-06 | Nhập ghi chú hợp lệ rồi nhấn Quay lại | Trở về bước 1; tên/email vẫn giữ nguyên. |
| KB-07 | Sửa email, quay lại bước 2 | Lựa chọn khóa học và ghi chú trước đó vẫn còn. |
| KB-08 | Đi đến trang xem lại và nhấn Quay lại | Quay về bước 2, không xóa các giá trị hợp lệ. |
| KB-09 | Tab/Shift+Tab tại mỗi bước | Không focus vào điều khiển thuộc bước đang ẩn. |
| KB-10 | Nhấn Gửi ở bước cuối | Các trường của **mọi bước** được gửi đủ, không chỉ bước cuối. |
| KB-11 | Tắt JavaScript, tải lại | Vẫn có thể nhập và gửi form theo phương án HTML gốc. |
| KB-12 | Thử zoom, màn hình nhỏ, lỗi mạng | Thông báo và điều khiển còn đọc, dùng được; không mất dữ liệu một cách bất ngờ. |

Bạn có thể bổ sung các mã lỗi hệ thống, radio, tệp đính kèm, xác thực bất đồng bộ hoặc trang xác nhận tùy ứng dụng. Tuy nhiên, bộ kiểm thử trên đã bao phủ những lỗi phổ biến nhất của việc chuyển bước, focus và giữ trạng thái.

## 4. Xác thực ở đâu và khi nào?

### 4.1. Ràng buộc HTML gốc

HTML hỗ trợ các ràng buộc như:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  required
>
```

```html
<label for="ma">Mã học viên</label>
<input
  id="ma"
  name="ma"
  minlength="3"
  maxlength="20"
  required
>
```

```html
<label for="so-buoi">Số buổi</label>
<input
  id="so-buoi"
  name="soBuoi"
  type="number"
  min="1"
  max="30"
  step="1"
  required
>
```

Các điều kiện này thuộc **constraint validation** của trình duyệt. Chúng giúp phát hiện một số lỗi trước khi gửi, nhưng **không thay thế xác thực ở máy chủ**.

### 4.2. `checkValidity()` và `reportValidity()`

Với một điều khiển:

```js
const email = document.querySelector("#email");

console.log(email.checkValidity());
```

- `checkValidity()` trả về kết quả hợp lệ tại thời điểm kiểm tra; khi không hợp lệ, cơ chế sự kiện `invalid` liên quan có thể được kích hoạt.
- `reportValidity()` cũng kiểm tra và **yêu cầu trình duyệt trình bày lỗi xác thực**, khi cần, theo UI của môi trường hiện tại.

Ví dụ:

```js
if (!email.checkValidity()) {
  email.focus();
  email.reportValidity();
}
```

Không dựa hoàn toàn vào hình thức bong bóng lỗi của trình duyệt vì thông điệp, vị trí và cách công bố có thể khác theo trình duyệt, ngôn ngữ và công nghệ hỗ trợ.

### 4.3. Không xác thực toàn bộ form quá sớm

Trong wizard, bước 1 chỉ hiển thị tên/email, còn bước 2 có khóa học bắt buộc. Nếu gọi:

```js
form.reportValidity();
```

ngay khi người dùng đang ở bước 1 và các trường bước 2 **đang ẩn nhưng vẫn được tham gia xác thực**, trình duyệt có thể báo trường bắt buộc ở bước mà người dùng chưa nhìn thấy, hoặc gặp vấn đề đưa focus tới điều khiển đang bị ẩn.

Quy tắc hữu ích:

1. Khi bấm **Tiếp tục**, kiểm tra **bước hiện tại**.
2. Nếu lỗi, giữ người dùng ở bước đó và đưa họ tới trường cần sửa.
3. Chỉ khi hợp lệ mới chuyển tới bước tiếp.
4. Khi bấm **Gửi**, kiểm tra lại dữ liệu của toàn bộ bước liên quan, rồi chỉ gửi khi hợp lệ.
5. Không để trường không hợp lệ ở một bước ẩn trở thành lỗi mà người dùng **không thể nhìn hoặc focus đến**.

### 4.4. `invalid` không phải sự kiện `input` hay `change`

- `input` thường gắn với sự thay đổi giá trị trong quá trình người dùng nhập.
- `change` thường gắn với lúc giá trị được cam kết theo hành vi của từng loại điều khiển.
- `invalid` gắn với việc phát hiện điều khiển không hợp lệ trong các tình huống xác thực.

Đừng dùng `invalid` như cách duy nhất để xác định người dùng từng chỉnh sửa. Đừng hiển thị lỗi quá sớm khi người dùng mới bắt đầu nhập mà chưa có cơ hội hoàn thành trường.

## 5. Thiết kế thông báo lỗi có thể sử dụng bằng bàn phím

Một biểu mẫu có lỗi không chỉ cần **chữ đỏ**. Người dùng phải hiểu:

- Bước nào đang lỗi.
- Trường nào có vấn đề.
- Vì sao giá trị hiện tại không được chấp nhận.
- Cần làm gì để sửa.
- Focus đang ở đâu sau thao tác.

Ví dụ một trường email:

```html
<label for="email">Email</label>
<p id="email-goi-y">Nhập địa chỉ email theo dạng ten@example.org.</p>

<input
  id="email"
  name="email"
  type="email"
  required
  aria-describedby="email-goi-y email-loi"
>

<p id="email-loi" hidden>
  Vui lòng nhập một địa chỉ email hợp lệ.
</p>
```

Khi phát hiện lỗi, script có thể:

```js
const email = document.querySelector("#email");
const thongBao = document.querySelector("#email-loi");

thongBao.hidden = false;
email.setAttribute("aria-invalid", "true");
email.focus();
```

Khi người dùng đã sửa xong và giá trị hợp lệ, cập nhật trạng thái lỗi:

```js
if (email.checkValidity()) {
  email.removeAttribute("aria-invalid");
  thongBao.hidden = true;
}
```

`aria-invalid="true"` báo trạng thái lỗi cho công nghệ hỗ trợ, nhưng **không tự chạy thuật toán xác thực**. Phần tử `<p>` cung cấp văn bản lỗi, còn `aria-describedby` liên kết thông tin đó với ô nhập. Cần kiểm tra thực tế xem nội dung lỗi có được công bố dễ hiểu hay không.

### 5.1. Tóm tắt lỗi ở đầu bước

Một bước có thể có nhiều lỗi. Có thể thêm vùng thông báo:

```html
<p id="loi-buoc-1" role="alert" hidden>
  Bước 1 còn trường chưa hợp lệ. Hãy kiểm tra các trường được đánh dấu.
</p>
```

Khi lỗi xuất hiện, bỏ `hidden` để người dùng nhìn thấy và để công nghệ hỗ trợ có cơ hội nhận biết. Sau đó đưa focus đến **ô không hợp lệ đầu tiên**. Nếu tạo một **danh sách liên kết lỗi**, mỗi liên kết nên trỏ tới `id` thật của trường, không chỉ mô tả chung.

Đừng di chuyển focus liên tục giữa lỗi tổng và ô nhập: việc đó có thể khiến người dùng mất vị trí. Hãy lựa chọn chiến lược nhất quán và kiểm thử.

### 5.2. Lỗi phải được sửa tại chỗ

Một lỗi thường gặp:

```js
alert("Biểu mẫu có lỗi");
```

Thông báo chung có thể được nhận biết nhưng không cho biết trường nào sai, và hộp thoại có thể gây gián đoạn. Hãy ưu tiên hiển thị lỗi ngay gần trường, nêu vấn đề cụ thể và focus phù hợp.

### 5.3. Không chỉ dùng màu

```css
[aria-invalid="true"] {
  border: 2px solid #b00020;
}
```

Có thể sử dụng màu để bổ sung, nhưng thông báo vẫn cần **văn bản** và cấu trúc phù hợp. Người dùng chế độ tương phản cao, người không phân biệt được màu hoặc người dùng trình đọc màn hình không nên bị phụ thuộc vào viền đỏ.

## 6. Ẩn bước, vô hiệu hóa điều khiển và dữ liệu được gửi

### 6.1. Ẩn không đồng nghĩa xóa

Giả sử một phần của wizard:

```html
<section id="buoc-1">
  <label for="ten">Tên</label>
  <input id="ten" name="ten" value="Nguyễn An">
</section>
```

Khi script đặt:

```js
document.querySelector("#buoc-1").hidden = true;
```

nó **không tự xóa** giá trị hiện tại của input. Tên mà người dùng vừa nhập vẫn tồn tại trong DOM, trừ khi ứng dụng xóa, thay phần tử, reset hoặc tải tài liệu mới.

Đây là lý do một wizard **trong cùng một trang** có thể đi tới/lùi mà không mất dữ liệu, nếu nó giữ nguyên các điều khiển thay vì liên tục tạo lại từ giá trị mặc định.

### 6.2. Điều khiển đang ẩn có thể vẫn bị kiểm tra

Một input `required` ở bước ẩn có thể vẫn tham gia constraint validation nếu nó không bị loại khỏi quá trình xác thực. Đừng cho rằng `hidden` trên section là cách tự động loại bỏ mọi kiểm tra.

Nếu dùng `hidden` và cứ để một input chưa hợp lệ trong bước ẩn, trình duyệt có thể gặp tình huống không thể đưa focus tới input đó trong lúc cố báo lỗi. Điều này đặc biệt dễ xảy ra nếu bấm nút submit ở bước cuối.

### 6.3. `disabled` giúp loại khỏi xác thực nhưng cũng loại khỏi dữ liệu gửi

```html
<fieldset disabled>
  <legend>Thông tin bước khác</legend>
  <input name="ma" value="A01" required>
</fieldset>
```

Các điều khiển bị vô hiệu hóa theo cơ chế `fieldset[disabled]` thông thường không tham gia xác thực ràng buộc và **không được đưa vào `FormData`**. Quy tắc có ngoại lệ liên quan các phần tử nằm trong `<legend>` đầu tiên của fieldset; ví dụ bài học đặt các điều khiển bên dưới legend để tránh nhầm lẫn.

Do đó:

- **Trong lúc chuyển bước:** có thể disable những fieldset không hoạt động để tránh xác thực sai bước.
- **Ngay trước khi gửi dữ liệu cuối cùng:** phải bảo đảm **tất cả các điều khiển cần gửi đều được kích hoạt lại**.

Đây là một lỗi phổ biến: wizard nhìn thấy đủ dữ liệu khi người dùng quay lại, nhưng request cuối chỉ có dữ liệu của bước cuối vì các fieldset trước vẫn bị `disabled`.

### 6.4. Không dùng `type="hidden"` để “ẩn cả bước”

```html
<input type="hidden" name="khoaHoc" value="html">
```

`type="hidden"` là **một điều khiển lưu giá trị không nhìn thấy**, không phải cơ chế chuyển một nhóm điều khiển nhập thành bước khác. Trường hidden không được dùng để nhờ trình duyệt xác thực nội dung người dùng giống một trường đang nhìn thấy, và giá trị của nó **không phải dữ liệu đáng tin cậy chỉ vì người dùng không nhìn thấy**.

Nếu ứng dụng nhiều trang cần lưu giá trị bước trước ở trường hidden, máy chủ vẫn phải kiểm tra dữ liệu và không tin rằng giá trị hidden không thể bị thay đổi.

## 7. Quay lại bước trước mà không mất dữ liệu

### 7.1. Quy tắc trong wizard một trang

Khi chuyển bước, **giữ nguyên phần tử input đang chứa dữ liệu**.

```js
function chuyenSangBuocMoi(buocMoi) {
  // Ẩn/hiện các bước đang tồn tại.
  // Không tự thay input.value bằng defaultValue.
  // Không tự form.reset().
  // Không xóa toàn bộ nội dung DOM của bước cũ.
}
```

Quay lại bước trước **không cần xác thực bước hiện tại**. Người dùng phải có quyền quay lại để sửa hoặc tham khảo dữ liệu, kể cả khi họ đang nhập dở ghi chú của bước 2.

### 7.2. Nút Quay lại phải có `type="button"`

```html
<button type="button">Quay lại</button>
```

Không dùng:

```html
<!-- Sai: xóa thay đổi hiện tại -->
<button type="reset">Quay lại</button>
```

Và không viết:

```html
<!-- Có thể gửi form ngoài ý muốn vì button mặc định là submit -->
<button>Quay lại</button>
```

Trong một `<form>`, nếu không khai báo `type`, nút `<button>` thường có hành vi submit. Hãy luôn ghi rõ `type="button"` cho thao tác nội bộ không nhằm gửi form.

### 7.3. Khi quay lại, focus nên đi đâu?

Khi người dùng nhấn Quay lại từ bước 2, một chiến lược dễ hiểu là:

1. Hiển thị bước 1.
2. Cập nhật thông tin tiến độ.
3. Focus heading “Bước 1: Thông tin người học”.
4. Cho người dùng tiếp tục `Tab` đến các điều khiển của bước đó.

Không cố focus vào phần tử thuộc bước vừa bị ẩn. Không để focus “mất hút” sau khi phần tử chứa nút Quay lại không còn hiển thị.

### 7.4. Khi quay về, những giá trị nào cần giữ?

Hãy kiểm tra riêng cho từng kiểu điều khiển:

| Loại dữ liệu | Trạng thái phải giữ |
| --- | --- |
| Input văn bản/email | `.value` hiện tại, kể cả chuỗi đang nhập dở nếu cho phép quay lại |
| Textarea | `.value`, kể cả xuống dòng |
| Checkbox | `.checked` của mỗi ô |
| Radio | Radio hiện được chọn trong nhóm |
| Select | `.value` hoặc tập `selectedOptions` của multiple select |
| File input | File đã chọn nếu vẫn cùng tài liệu và điều khiển chưa bị thay thế; có giới hạn bảo mật riêng |
| Trạng thái ứng dụng | Dữ liệu đã lưu trong state/baseline, nếu có |

Nếu dùng một framework liên tục tháo rồi tạo mới các bước, cần bảo đảm state được đồng bộ **trước khi unmount**; nếu không, việc quay lại có thể tạo lại input ở giá trị mặc định và làm mất phần người dùng vừa nhập.

## 8. Ví dụ HTML hoàn chỉnh: wizard ba bước có phương án không JavaScript

Ví dụ dưới đây có thể lưu thành `wizard-ban-phim.html` rồi mở bằng trình duyệt. Nó có:

- Ba bước trong **cùng một `<form>`**.
- Hai bước nhập liệu bằng `<fieldset>`.
- Nút **Tiếp tục** và **Quay lại** với `type="button"`.
- Nút **Gửi dữ liệu minh họa** với `type="submit"`.
- Kiểm tra từng bước bằng `checkValidity()` và `reportValidity()`.
- Thông báo lỗi nhìn thấy được, focus trường sai và focus heading sau chuyển bước.
- Giữ input trong DOM khi ẩn bước, không gọi reset khi quay lại.
- Kích hoạt lại tất cả fieldset trước khi gửi để dữ liệu mọi bước đều được đưa vào yêu cầu.
- Nếu **không có JavaScript**, cả hai nhóm input và nút Gửi vẫn hiển thị; trình duyệt dùng xác thực gốc và gửi biểu mẫu thông thường.

**Giới hạn demo:** Form dùng `method="get" action=""` để thử dữ liệu trên URL hiện tại. Không nhập thông tin thật hoặc thông tin nhạy cảm. Demo không có máy chủ lưu đăng ký; trong sản phẩm cần dùng endpoint phù hợp (thường POST qua HTTPS) và bảo vệ dữ liệu.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm thử biểu mẫu ba bước bằng bàn phím</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 48rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
    }

    fieldset {
      margin: 1rem 0;
      padding: 1rem;
    }

    label {
      display: block;
      margin-top: 1rem;
    }

    input, select, textarea, button {
      font: inherit;
    }

    input, select, textarea {
      box-sizing: border-box;
      width: 100%;
      max-width: 30rem;
      padding: 0.55rem;
    }

    textarea {
      min-height: 6rem;
    }

    button {
      margin: 0.5rem 0.5rem 0.5rem 0;
      padding: 0.55rem 0.9rem;
    }

    button:focus-visible,
    input:focus-visible,
    select:focus-visible,
    textarea:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    [aria-invalid="true"] {
      border: 2px solid #b00020;
    }

    .loi {
      border-inline-start: 4px solid #b00020;
      padding-inline-start: 0.75rem;
    }

    [hidden] {
      display: none !important;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký thử khóa học HTML</h1>

    <p>
      Dùng dữ liệu giả để thử thao tác Tab, Shift+Tab,
      Enter, Tiếp tục, Quay lại và Gửi.
    </p>

    <p id="tien-do" aria-live="polite">
      Nếu JavaScript không hoạt động, mọi bước đều hiển thị.
    </p>

    <form id="form-dang-ky" action="" method="get">
      <section data-step="0" aria-labelledby="ten-buoc-1">
        <h2 id="ten-buoc-1" tabindex="-1">
          Bước 1: Thông tin người học
        </h2>

        <p class="loi" data-error role="alert" hidden>
          Hãy kiểm tra các trường ở bước này.
        </p>

        <fieldset>
          <legend>Thông tin liên hệ</legend>

          <label for="ho-ten">Họ tên *</label>
          <input
            id="ho-ten"
            name="hoTen"
            type="text"
            autocomplete="name"
            minlength="2"
            required
          >

          <label for="email">Email *</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            required
          >
        </fieldset>

        <button type="button" data-next hidden>
          Tiếp tục đến bước 2
        </button>
      </section>

      <section data-step="1" aria-labelledby="ten-buoc-2">
        <h2 id="ten-buoc-2" tabindex="-1">
          Bước 2: Lựa chọn khóa học
        </h2>

        <p class="loi" data-error role="alert" hidden>
          Hãy kiểm tra các trường ở bước này.
        </p>

        <fieldset>
          <legend>Nội dung đăng ký</legend>

          <label for="khoa-hoc">Khóa học *</label>
          <select id="khoa-hoc" name="khoaHoc" required>
            <option value="">-- Chọn khóa học --</option>
            <option value="html">HTML căn bản</option>
            <option value="forms">Biểu mẫu HTML</option>
            <option value="accessibility">
              HTML dễ tiếp cận
            </option>
          </select>

          <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
          <textarea
            id="ghi-chu"
            name="ghiChu"
            rows="4"
            maxlength="200"
          ></textarea>
        </fieldset>

        <button type="button" data-back hidden>
          Quay lại bước 1
        </button>

        <button type="button" data-next hidden>
          Tiếp tục đến bước 3
        </button>
      </section>

      <section data-step="2" aria-labelledby="ten-buoc-3">
        <h2 id="ten-buoc-3" tabindex="-1">
          Bước 3: Xem lại và gửi
        </h2>

        <p>
          Kiểm tra lại các trường trước khi gửi.
          Nếu cần sửa, dùng nút Quay lại.
        </p>

        <dl>
          <dt>Họ tên</dt>
          <dd id="xem-ho-ten">Xem ở bước 1.</dd>

          <dt>Email</dt>
          <dd id="xem-email">Xem ở bước 1.</dd>

          <dt>Khóa học</dt>
          <dd id="xem-khoa-hoc">Xem ở bước 2.</dd>

          <dt>Ghi chú</dt>
          <dd id="xem-ghi-chu">Xem ở bước 2.</dd>
        </dl>

        <button type="button" data-back hidden>
          Quay lại bước 2
        </button>

        <button type="submit">
          Gửi dữ liệu minh họa
        </button>
      </section>

      <p>
        <button type="reset">Khôi phục toàn bộ giá trị</button>
      </p>
    </form>

    <p>
      Đây là ví dụ GET không lưu vào máy chủ.
      Sau khi gửi, có thể xem các tham số trên thanh địa chỉ.
    </p>
  </main>

  <script>
    const form = document.querySelector("#form-dang-ky");
    const steps = [...form.querySelectorAll("[data-step]")];
    const fieldsets = steps.map((s) => s.querySelector("fieldset"));
    const progress = document.querySelector("#tien-do");

    let currentStep = 0;

    const ten = document.querySelector("#ho-ten");
    const email = document.querySelector("#email");
    const khoaHoc = document.querySelector("#khoa-hoc");
    const ghiChu = document.querySelector("#ghi-chu");

    function firstInvalid(index) {
      const controls = [
        ...steps[index].querySelectorAll("input, select, textarea")
      ];

      return controls.find(
        (control) => control.willValidate &&
          !control.checkValidity()
      );
    }

    function clearError(index) {
      const notice = steps[index].querySelector("[data-error]");

      if (notice) {
        notice.hidden = true;
      }
    }

    function showError(index, control) {
      const notice = steps[index].querySelector("[data-error]");

      if (notice) {
        notice.textContent =
          "Bước này còn dữ liệu chưa hợp lệ. " +
          "Hãy sửa trường đang được focus.";
        notice.hidden = false;
      }

      if (control) {
        control.setAttribute("aria-invalid", "true");
        control.focus();
        control.reportValidity();
      }
    }

    function updateReview() {
      document.querySelector("#xem-ho-ten").textContent =
        ten.value || "(chưa nhập)";

      document.querySelector("#xem-email").textContent =
        email.value || "(chưa nhập)";

      document.querySelector("#xem-khoa-hoc").textContent =
        khoaHoc.selectedOptions[0]?.textContent.trim() ||
        "(chưa chọn)";

      document.querySelector("#xem-ghi-chu").textContent =
        ghiChu.value.trim() || "(không có)";
    }

    function showStep(index, focusHeading = true) {
      currentStep = index;

      steps.forEach((step, stepIndex) => {
        const active = stepIndex === index;
        step.hidden = !active;

        const fieldset = fieldsets[stepIndex];

        if (fieldset) {
          fieldset.disabled = !active;
        }
      });

      const names = [
        "Thông tin người học",
        "Lựa chọn khóa học",
        "Xem lại và gửi"
      ];

      progress.textContent =
        "Bước " + (index + 1) + " trong 3: " + names[index];

      if (index === 2) {
        updateReview();
      }

      if (focusHeading) {
        steps[index].querySelector("h2").focus();
      }
    }

    function validateCurrentStep() {
      const invalid = firstInvalid(currentStep);

      if (invalid) {
        showError(currentStep, invalid);
        return false;
      }

      clearError(currentStep);
      return true;
    }

    form.addEventListener("input", (event) => {
      const control = event.target;

      if (control.matches("input, textarea, select") &&
          control.checkValidity()) {
        control.removeAttribute("aria-invalid");

        if (!firstInvalid(currentStep)) {
          clearError(currentStep);
        }
      }
    });

    form.addEventListener("change", (event) => {
      const control = event.target;

      if (control.matches("input, textarea, select") &&
          control.checkValidity()) {
        control.removeAttribute("aria-invalid");

        if (!firstInvalid(currentStep)) {
          clearError(currentStep);
        }
      }
    });

    form.querySelectorAll("[data-next]").forEach((button) => {
      button.hidden = false;

      button.addEventListener("click", () => {
        if (validateCurrentStep()) {
          showStep(currentStep + 1);
        }
      });
    });

    form.querySelectorAll("[data-back]").forEach((button) => {
      button.hidden = false;

      button.addEventListener("click", () => {
        showStep(currentStep - 1);
      });
    });

    form.addEventListener("submit", (event) => {
      if (currentStep < 2) {
        event.preventDefault();

        if (validateCurrentStep()) {
          showStep(currentStep + 1);
        }

        return;
      }

      // Các bước trước đang disabled trong chế độ wizard.
      // Bật lại để kiểm tra và gửi đủ dữ liệu mọi bước.
      fieldsets.forEach((fieldset) => {
        if (fieldset) {
          fieldset.disabled = false;
        }
      });

      for (let index = 0; index < 2; index++) {
        const invalid = firstInvalid(index);

        if (invalid) {
          event.preventDefault();
          showStep(index);
          showError(index, invalid);
          return;
        }
      }

      // Tất cả hợp lệ: trình duyệt gửi GET gốc.
      // Các fieldset đã bật, nên dữ liệu không bị bỏ sót.
    });

    form.addEventListener("reset", () => {
      queueMicrotask(() => {
        for (const control of form.elements) {
          control.removeAttribute("aria-invalid");
        }

        clearError(0);
        clearError(1);
        showStep(0);
      });
    });

    // Chỉ khi script hoạt động mới bật giao diện từng bước.
    // Không có script: toàn bộ form vẫn nhìn thấy và gửi được.
    form.noValidate = true;
    showStep(0, false);
  </script>
</body>
</html>
```

### 8.1. Vì sao các nút Tiếp tục/Quay lại ban đầu có `hidden`?

Các nút này chỉ thực hiện chuyển bước qua JavaScript. Nếu script không chạy, nút `type="button"` không có chức năng chuyển bước. Vì vậy trong HTML nguồn, các nút chuyển bước được **ẩn**, còn tất cả section và nút Gửi được **hiển thị**.

Sau khi script đăng ký event handler, nó mới bỏ `hidden` trên các nút điều hướng và chuyển sang chế độ wizard. Đây là một ví dụ của **progressive enhancement**: không để nút “Tiếp tục” không hoạt động chặn đường gửi dữ liệu khi JS lỗi.

### 8.2. Vì sao dùng `form.noValidate = true` khi wizard được bật?

Khi wizard hoạt động, các bước không hiện tại có thể bị `disabled`, và việc xác thực nguyên form ở một thời điểm không phù hợp sẽ tạo trải nghiệm khó đoán. Script chủ động kiểm tra **bước hiện tại khi bấm Tiếp tục** và kiểm tra **toàn bộ dữ liệu khi Gửi**.

`form.noValidate = true` chỉ tắt **chặn gửi tự động** theo quy trình native cho form trong chế độ JS. Nó **không xóa** thuộc tính `required`, `type="email"` hoặc các quy tắc `checkValidity()`/`reportValidity()`.

Nếu script không chạy, lệnh đặt `noValidate` không thực hiện; khi đó trình duyệt vẫn sử dụng constraint validation gốc trên các bước đang hiển thị.

### 8.3. Vì sao `fieldset.disabled` được bật/tắt?

Khi bước 1 đang hiện:

```text
fieldset bước 1 → enabled
fieldset bước 2 → disabled
```

Điều đó tránh để các trường bắt buộc ở bước 2, đang ẩn, cản việc kiểm tra/gửi của bước 1. Giá trị trong các điều khiển không bị xóa chỉ vì fieldset trở thành disabled.

Nhưng **disabled nghĩa là không gửi dữ liệu**. Vì vậy khi người dùng nhấn **Gửi** ở bước 3, script bật lại fieldset của **cả hai bước**, kiểm tra tất cả trường rồi mới cho trình duyệt tiếp tục gửi yêu cầu.

### 8.4. Vì sao Quay lại không gọi `reset()`?

Hàm `showStep(currentStep - 1)` chỉ đổi bước hiển thị, trạng thái enabled và focus heading. Nó **không** gán lại `.value`, `.checked` hoặc gọi `form.reset()`.

Vì vậy dữ liệu người dùng nhập ở bước 1 và bước 2 vẫn nằm trong DOM. Khi quay trở lại, các điều khiển hiện ra với giá trị hiện tại.

### 8.5. Nếu người dùng nhấn Enter trước bước cuối?

Với một số input, `Enter` có thể kích hoạt hành vi submit ngầm. Trong chế độ wizard, listener `submit` kiểm tra:

```js
if (currentStep < 2) {
  event.preventDefault();

  if (validateCurrentStep()) {
    showStep(currentStep + 1);
  }

  return;
}
```

Nhờ đó việc thử gửi khi đang ở bước 1 hoặc 2 **không bỏ qua các bước và không điều hướng ra khỏi trang**. Chỉ tới bước cuối, sau khi kiểm tra tất cả dữ liệu, form mới được gửi.

### 8.6. Vì sao phần xem lại dùng `.textContent`?

```js
document.querySelector("#xem-ho-ten").textContent = ten.value;
```

Đây là dữ liệu văn bản người dùng đã nhập. Dùng `.textContent` giúp đưa nó vào vùng xem lại **như văn bản**, không diễn giải những ký tự như `<` hoặc `>` thành cấu trúc HTML.

Không ghép thẳng chuỗi người dùng vào `innerHTML` chỉ để hiển thị phần xem lại. Việc đó có thể tạo rủi ro nội dung không tin cậy khi ứng dụng phức tạp hơn.

### 8.7. Giới hạn của ví dụ cần biết

Ví dụ dùng một trang, không tự lưu sang máy chủ. Một số điểm cần phân biệt:

- Mọi giá trị được giữ **trong bộ nhớ/DOM của trang hiện tại**; tải lại trang có thể làm mất dữ liệu đã sửa.
- Đường dẫn `action=""` với GET chỉ để quan sát query, không lưu vào cơ sở dữ liệu.
- `form.noValidate=true` yêu cầu code kiểm tra thủ công đầy đủ; không được bỏ qua kiểm tra ở bước cuối.
- Cách công bố lỗi native có thể khác tùy trình duyệt. Bản sản phẩm nên bổ sung lỗi **cụ thể theo từng trường** và kiểm thử với công nghệ hỗ trợ.
- Đoạn mã không có xác thực bất đồng bộ từ máy chủ. Với dữ liệu thật, máy chủ vẫn phải xác minh tất cả trường, kể cả những trường đã qua kiểm tra HTML.

## 9. Hướng dẫn kiểm thử thao tác bàn phím trên ví dụ

### 9.1. KB-01 — Tab qua bước 1

1. Mở `wizard-ban-phim.html`.
2. Không dùng chuột, nhấn `Tab` đến ô **Họ tên**.
3. Nhấn `Tab` tiếp để đến **Email**.
4. Nhấn `Tab` tiếp để đến **Tiếp tục đến bước 2**.
5. Nhấn `Shift+Tab` để quay về email.

**Kỳ vọng:** Không gặp điều khiển ở bước 2 hoặc 3 khi wizard đang bật. Dấu focus phải dễ nhận biết và thứ tự tiến/lùi có logic.

### 9.2. KB-02 — Để trống trường bắt buộc

1. Để trống Họ tên và Email.
2. Focus nút **Tiếp tục**, nhấn `Enter` hoặc `Space`.
3. Quan sát thông báo lỗi và vị trí focus.

**Kỳ vọng:** Vẫn ở **bước 1**. Trường không hợp lệ đầu tiên nhận focus; có thông điệp rõ rằng dữ liệu chưa hợp lệ.

### 9.3. KB-03 — Email sai cú pháp

1. Nhập `Nguyễn An` vào Họ tên.
2. Nhập `khong-phai-email` vào Email.
3. Nhấn Tiếp tục bằng bàn phím.

**Kỳ vọng:** Không chuyển bước; focus tới Email và trình duyệt báo lỗi kiểu dữ liệu.

### 9.4. KB-04 — Sang bước 2 và kiểm tra focus

1. Thay email bằng một giá trị minh họa hợp lệ, ví dụ `an@example.org`.
2. Nhấn Tiếp tục.
3. Quan sát heading **Bước 2: Lựa chọn khóa học**.
4. Nhấn `Tab` để đến điều khiển khóa học.

**Kỳ vọng:** Focus chuyển tới heading bước 2 rồi có thể đi tới select. Người dùng không bị đẩy về đầu tài liệu hoặc đến một điều khiển thuộc bước đã ẩn.

### 9.5. KB-05 — Lỗi bắt buộc ở bước 2

1. Để select ở `-- Chọn khóa học --`.
2. Nhấn Tiếp tục.
3. Quan sát vị trí focus.

**Kỳ vọng:** Bước 2 vẫn hiển thị; select chưa chọn được báo là không hợp lệ. Những giá trị đã nhập hợp lệ ở bước 1 không thay đổi.

### 9.6. KB-06 — Quay lại không mất dữ liệu

1. Chọn **Biểu mẫu HTML**.
2. Nhập ghi chú `Muốn luyện kiểm tra form.`.
3. Nhấn **Quay lại bước 1**.
4. Kiểm tra Họ tên và Email vẫn đúng.
5. Sửa Email thành `an-moi@example.org`.
6. Nhấn Tiếp tục và kiểm tra bước 2.

**Kỳ vọng:** Khóa học vẫn là **Biểu mẫu HTML**, ghi chú vẫn là `Muốn luyện kiểm tra form.`. Không có trường nào bị reset do thao tác Quay lại.

### 9.7. KB-07 — Xem lại rồi quay trở lại bước 2

1. Từ bước 2 hợp lệ, nhấn Tiếp tục.
2. Đọc tóm tắt ở bước 3.
3. Nhấn **Quay lại bước 2**.
4. Thay ghi chú.
5. Nhấn Tiếp tục.

**Kỳ vọng:** Tóm tắt ở bước 3 được cập nhật bằng dữ liệu hiện tại, không lấy lại giá trị từ lần xem trước cũ.

### 9.8. KB-08 — Gửi đủ dữ liệu

1. Hoàn thành cả hai bước bằng dữ liệu giả.
2. Sang bước 3.
3. Nhấn nút Gửi.
4. Quan sát URL sau điều hướng.

**Kỳ vọng:** Query có các tên trường `hoTen`, `email`, `khoaHoc`, `ghiChu` theo dữ liệu hiện tại. Nếu chỉ có các giá trị ở bước 3 (vốn không có input), hãy kiểm tra xem các fieldset bước trước có bị `disabled` khi gửi hay không.

### 9.9. KB-09 — Không JavaScript

1. Vô hiệu hóa JavaScript bằng công cụ trình duyệt.
2. Tải lại trang ví dụ.
3. Dùng `Tab` để đi qua cả bước 1, bước 2 và nút Gửi.
4. Để trống một trường bắt buộc, thử gửi.
5. Điền đủ trường, thử gửi lại bằng dữ liệu giả.

**Kỳ vọng:** Cả hai bước nhập đều hiển thị; các nút Tiếp tục/Quay lại phụ thuộc JS không hiển thị; form dùng kiểm tra ràng buộc HTML gốc và có đường gửi GET. Đây không phải trải nghiệm nhiều bước đầy đủ, nhưng chức năng **nhập, xác thực cơ bản và gửi** vẫn hiện diện.

## 10. Vấn đề focus trong wizard

### 10.1. Focus có thể bị mất khi ẩn phần tử

Giả sử người dùng nhấn một nút ở bước 1, sau đó script đặt `hidden=true` lên toàn bộ bước 1. Nút đang có focus lúc đó bị ẩn, nên việc tiếp tục nhấn `Tab` có thể cho kết quả khó đoán.

Cách thiết kế ở ví dụ là:

1. Hiển thị bước mới.
2. Đảm bảo heading bước mới không bị ẩn.
3. Đưa focus đến heading bước mới bằng `.focus()`.
4. Để người dùng tiếp tục Tab theo thứ tự DOM.

### 10.2. Không đặt focus vào điều khiển đang ẩn hoặc disabled

Sai về ý định:

```js
document.querySelector("#buoc-2").hidden = true;
document.querySelector("#input-buoc-2").focus();
```

Nếu phần tử chưa được hiển thị hoặc đang bị disable, lệnh `.focus()` có thể không tạo được trạng thái focus hữu ích. Trong trường hợp có lỗi ở một bước cũ, hãy **hiện và enable bước đó trước**, rồi focus input lỗi.

### 10.3. Heading hay trường đầu tiên?

Cả hai đều có lý do:

- Khi **chuyển bước hợp lệ**, focus heading giúp người dùng biết đang ở phần nào.
- Khi **xác thực thất bại**, focus trường không hợp lệ đầu tiên giúp sửa lỗi ngay.

Không nhất thiết dùng một chiến lược cho cả hai tình huống. Quan trọng là người dùng có thể nhận biết ngữ cảnh và không phải tìm lại vị trí bằng nhiều lần Tab.

### 10.4. Thông báo lỗi và trạng thái `aria-invalid`

Khi một trường sai, script có thể đặt:

```js
control.setAttribute("aria-invalid", "true");
```

Sau khi giá trị được sửa hợp lệ:

```js
control.removeAttribute("aria-invalid");
```

Trạng thái ARIA không thay thế `required`/`type`/`pattern` và không thay logic kiểm tra. Nếu lỗi đến từ máy chủ, ứng dụng cần mô tả rõ và liên kết thông báo với trường tương ứng.

## 11. Wizard nhiều trang: dữ liệu không tự giữ khi điều hướng HTTP

Ví dụ mục 8 dùng **cùng một tài liệu**: các input còn trong DOM nên không mất giá trị khi ẩn/hiện.

Nếu bước 1 ở `/dang-ky/buoc-1`, bước 2 ở `/dang-ky/buoc-2`, thì khi chuyển trang, các DOM cũ **không còn là cùng một trạng thái đang sống**. Muốn quay lại bước trước mà không mất dữ liệu, hệ thống phải có cơ chế giữ bản nháp.

### 11.1. Các phương án lưu trạng thái

| Cách | Đặc điểm | Lưu ý |
| --- | --- | --- |
| **Lưu ở máy chủ** gắn với phiên/bản nháp | Dữ liệu sống qua nhiều request và khi người dùng mở lại bước | Cần xác thực, phân quyền, thời hạn lưu, xử lý dữ liệu nhạy cảm |
| **Gửi lại trường từ bước trước** | Có thể gửi các giá trị đã nhập qua form tiếp theo | Trường hidden phía client **có thể bị sửa**; máy chủ luôn xác minh |
| **State của ứng dụng ở client** | Thuận tiện cho SPA khi các component đổi bước | Có thể mất khi refresh/unmount; cần thiết kế lưu/khôi phục |
| **`sessionStorage`** | Có thể lưu bản nháp trong phiên tab tùy điều kiện | Không phù hợp để tùy tiện giữ thông tin nhạy cảm; cần xử lý bảo mật và vòng đời |
| **`localStorage`** | Có thể tồn tại qua lần mở trang | Rủi ro riêng tư/bảo mật cao hơn; không mặc định lưu dữ liệu biểu mẫu nhạy cảm |
| **Browser back/bfcache** | Có thể giữ trạng thái trang trong một số lần điều hướng | **Không bảo đảm** cho mọi trình duyệt, cấu hình, vòng đời hoặc trường hợp mạng |

Trong một hệ thống nhiều bước thật, nên có **một hợp đồng rõ ràng** về bản nháp: lưu ở đâu, khi nào lưu, ai được xem, thời điểm hết hạn và cách khôi phục.

### 11.2. Ví dụ luồng server-rendered không phụ thuộc JavaScript

Một quy trình có thể là:

```text
GET /dang-ky/buoc-1
  → Máy chủ dựng form bước 1 với dữ liệu bản nháp nếu có

POST /dang-ky/buoc-1
  → Xác thực dữ liệu bước 1
  → Nếu sai: trả trang bước 1, giữ các giá trị hợp lệ
  → Nếu đúng: lưu vào bản nháp phía máy chủ
  → Chuyển sang GET /dang-ky/buoc-2

GET /dang-ky/buoc-2
  → Máy chủ dựng form bước 2 với lựa chọn đã lưu

POST /dang-ky/buoc-2
  → Xác thực dữ liệu bước 2
  → Lưu bản nháp đã được chấp nhận
  → Chuyển tới bước xem lại

POST /dang-ky/hoan-tat
  → Xác thực lại toàn bộ bản nháp ở phía máy chủ
  → Hoàn tất đăng ký nếu hợp lệ
```

Trong luồng này, nút Quay lại có thể là **liên kết thực** tới bước trước:

```html
<a href="/dang-ky/buoc-1">Quay lại bước 1</a>
```

Khi trang bước 1 được mở, máy chủ **điền lại dữ liệu từ bản nháp**. Nếu quay lại mà máy chủ dựng form rỗng, lỗi thuộc về cơ chế lưu/khôi phục dữ liệu, không thể sửa chỉ bằng cách thêm `tabindex`.

### 11.3. Lỗi xác thực phải giữ dữ liệu hợp lệ

Giả sử người dùng gửi bước 1:

```text
Họ tên: Nguyễn An       (hợp lệ)
Email: an-khong-hop-le  (không hợp lệ)
```

Phản hồi nên hiển thị lại:

- Họ tên **Nguyễn An**, không xóa.
- Email người dùng vừa nhập **an-khong-hop-le** để họ có thể sửa, trừ khi có lý do bảo mật cụ thể.
- Thông báo rõ email không đúng định dạng.
- Focus vào lỗi hoặc tóm tắt lỗi theo chiến lược đã chọn.

Nếu cứ trả về một form rỗng sau mỗi lỗi, người dùng phải nhập lại dữ liệu hợp lệ và có thể bỏ cuộc.

**An toàn khi render:** Giá trị trả về từ request phải được **escape đúng ngữ cảnh HTML** khi máy chủ điền lại vào `value`, `<textarea>` hoặc các thuộc tính khác. Không chèn chuỗi người dùng vào HTML thô làm hỏng cú pháp hoặc tạo nguy cơ chèn mã.

### 11.4. Không dùng lịch sử trình duyệt như kho lưu bản nháp chính

Nút Back của trình duyệt có thể khôi phục trạng thái nhờ cache hoặc bfcache, nhưng hành vi phụ thuộc nhiều yếu tố. Với biểu mẫu quan trọng, không được dựa **duy nhất** vào nút Back và kỳ vọng dữ liệu chắc chắn tồn tại.

Đường quay lại do sản phẩm cung cấp nên có thể khôi phục dữ liệu từ **một nguồn trạng thái có chủ đích**.

## 12. Kiểm tra phía máy chủ và lỗi bất đồng bộ

### 12.1. Constraint validation chỉ là một lớp

`required`, `type="email"`, `minlength`, `pattern` hoặc `checkValidity()` giúp phát hiện lỗi cơ bản trong trình duyệt. Nhưng chúng có thể bị bỏ qua khi người gửi tạo request HTTP ngoài giao diện.

Máy chủ phải kiểm tra lại:

- Dữ liệu có thuộc đúng người dùng/phiên không?
- Email có đúng cú pháp theo yêu cầu nghiệp vụ không?
- Mã khóa học có tồn tại và người dùng có quyền đăng ký không?
- Độ dài/loại dữ liệu có trong giới hạn không?
- Bản nháp có còn phù hợp với dữ liệu mới nhất không?
- Có CSRF và các rủi ro khác cần bảo vệ không?

### 12.2. Lỗi từ máy chủ có thể xuất hiện muộn

Ví dụ bước 2 cho chọn khóa học `html`, nhưng sau khi gửi máy chủ cho biết khóa học đã ngừng nhận đăng ký. Lỗi này không được giải quyết chỉ bằng `required` vì đầu vào **có giá trị**, nhưng giá trị đó không còn hợp lệ theo dữ liệu nghiệp vụ.

Giao diện nên:

1. Giữ các trường hợp lệ khác.
2. Hiển thị rõ **lý do** khóa học không còn chọn được.
3. Đưa người dùng về bước có trường cần sửa.
4. Cung cấp danh sách lựa chọn mới hoặc hướng xử lý khác.
5. Không âm thầm đổi khóa học người dùng đã chọn mà không giải thích.

### 12.3. Lỗi mạng không đồng nghĩa với dữ liệu sai

Nếu yêu cầu gửi thất bại do mất kết nối:

- Đừng tự xóa toàn bộ form.
- Đừng coi đó là lỗi nhập email hoặc khóa học.
- Thông báo rõ rằng **chưa xác nhận gửi thành công**.
- Cung cấp cách thử lại phù hợp với khả năng hệ thống.
- Tránh tạo các lần đăng ký trùng nếu người dùng nhấn Gửi nhiều lần; backend cần xử lý tính lặp theo nghiệp vụ.

Nếu thiết kế cần lưu bản nháp qua mất mạng hoặc refresh, phải quyết định cơ chế lưu một cách rõ ràng. Một wizard chỉ giữ trong DOM không bảo đảm dữ liệu còn sau khi trang bị đóng.

### 12.4. Đừng báo thành công trước phản hồi thật

Một ứng dụng có JavaScript có thể hiển thị spinner và vô hiệu hóa nút Gửi trong lúc request đang chạy. Nhưng trạng thái **“Đã gửi thành công”** chỉ nên xuất hiện khi máy chủ xác nhận kết quả thực sự phù hợp.

Nếu request lỗi, khôi phục khả năng sửa/điều hướng, giữ các trường hợp lệ và cho phép thử lại.

## 13. Kiểm thử bằng DevTools và công cụ hỗ trợ

### 13.1. Kiểm tra focus thực tế

Trong Console, có thể xem phần tử đang focus ở **tài liệu hiện tại**:

```js
console.log(document.activeElement);
```

Sau khi chuyển bước hợp lệ, kỳ vọng `document.activeElement` là heading bước mới trong ví dụ. Sau khi xác thực thất bại, kỳ vọng là điều khiển không hợp lệ đầu tiên.

Không coi việc trang đã cuộn tới vùng mới là bằng chứng focus đã chuyển. **Vị trí cuộn và focus là hai trạng thái khác nhau**.

### 13.2. Kiểm tra trạng thái disabled

```js
const fieldsets = [
  ...document.querySelectorAll("#form-dang-ky fieldset")
];

console.table(fieldsets.map((fieldset, i) => ({
  step: i + 1,
  disabled: fieldset.disabled
})));
```

Ở bước 1, fieldset bước 1 nên enabled và fieldset bước 2 disabled. Ở bước 3, trước khi bấm Gửi, cả hai đang disabled trong cách triển khai demo. Trước khi thực sự gửi, listener **bật lại cả hai**.

### 13.3. Kiểm tra FormData đúng thời điểm

Một điều dễ mắc:

```js
const form = document.querySelector("#form-dang-ky");
console.log([...new FormData(form)]);
```

Khi đang ở bước 3 của wizard, các fieldset trước có thể đang disabled, nên snapshot này **không đầy đủ**. Đó không phải dữ liệu gửi cuối cùng trong demo, vì submit handler bật fieldset lại trước khi trình duyệt xây dựng dữ liệu.

Để kiểm tra request **thật**, nên xem tab **Network** và payload sau khi gửi. Nếu tự viết test gọi `FormData` ngoài luồng submit, hãy nhớ phải tạo trạng thái kiểm thử tương ứng với thời điểm trước khi gửi.

### 13.4. Quan sát các ràng buộc

```js
const email = document.querySelector("#email");

console.log({
  value: email.value,
  required: email.required,
  valid: email.checkValidity(),
  valueMissing: email.validity.valueMissing,
  typeMismatch: email.validity.typeMismatch
});
```

Các cờ trên thuộc API xác thực của trình duyệt. `validity.typeMismatch` có thể giúp nhận biết email sai cú pháp; `valueMissing` thể hiện trường bắt buộc đang rỗng.

### 13.5. Kiểm thử Accessibility Tree và trình đọc màn hình

Trong công cụ hỗ trợ, hãy kiểm tra:

- Tên nhãn của mỗi input.
- Tên nhóm của `<fieldset>` từ `<legend>`.
- Heading ở mỗi bước có thể được nhận biết trong cấu trúc heading.
- Thông báo lỗi có văn bản, không chỉ viền màu.
- Focus sau chuyển bước và khi lỗi đúng theo chiến lược thiết kế.
- Nút Quay lại có tên và hành vi rõ ràng.
- Những điều khiển của bước ẩn **không xuất hiện như điểm đến bàn phím** khi wizard bật.
- Trên màn hình nhỏ hoặc zoom lớn, các nút và thông báo không bị che/cắt.

Cách công bố thông báo và phím tắt có thể khác theo tổ hợp trình duyệt, trình đọc màn hình và hệ điều hành. Hãy kiểm thử với môi trường thực sự cần hỗ trợ.

## 14. Một bộ tiêu chí chấp nhận có thể áp dụng cho dự án

Tách rõ **trạng thái đầu vào**, **thao tác**, **kết quả** giúp cả người lập trình và người kiểm thử thống nhất.

### 14.1. Dữ liệu kiểm thử giả định

| Trường | Giá trị hợp lệ dùng trong test | Giá trị lỗi dùng trong test |
| --- | --- | --- |
| Họ tên | `Nguyễn An` | Rỗng |
| Email | `an@example.org` | `khong-co-at` |
| Khóa học | `forms` | Chuỗi rỗng của option hướng dẫn |
| Ghi chú | `Muốn học form.` | Chuỗi vượt giới hạn nếu ứng dụng kiểm tra độ dài |

Các giá trị chỉ dùng để thực hành, không đại diện dữ liệu cá nhân thật.

### 14.2. Acceptance criteria theo dạng Given–When–Then

**AC-01 — Bước 1 có lỗi**

> **Given** Họ tên đang rỗng.  
> **When** Người dùng focus nút Tiếp tục và nhấn Enter.  
> **Then** Bước 1 vẫn hiển thị, lỗi có văn bản, focus đến Họ tên và không có yêu cầu đăng ký được gửi.

**AC-02 — Email sai**

> **Given** Họ tên hợp lệ nhưng email sai cú pháp.  
> **When** Người dùng nhấn Tiếp tục.  
> **Then** Lỗi email được thông báo và những giá trị hợp lệ khác vẫn giữ nguyên.

**AC-03 — Quay lại giữ dữ liệu**

> **Given** Bước 1 và 2 đã có giá trị hợp lệ, ghi chú đã nhập.  
> **When** Người dùng từ bước 2 quay lại bước 1, chỉnh email rồi đến lại bước 2.  
> **Then** Khóa học và ghi chú cũ vẫn còn, email được cập nhật và không có thao tác reset ngầm.

**AC-04 — Xem lại và gửi**

> **Given** Tất cả trường bắt buộc hợp lệ.  
> **When** Người dùng đi đến bước 3 và gửi.  
> **Then** Dữ liệu cuối gồm đầy đủ trường từ mọi bước và được đưa đến endpoint đúng mục đích.

**AC-05 — Không JavaScript**

> **Given** JavaScript bị tắt.  
> **When** Người dùng mở lại trang HTML.  
> **Then** Các trường cần nhập và nút Gửi vẫn có thể được tiếp cận bằng bàn phím; các nút chuyển bước phụ thuộc JS không chặn thao tác.

**AC-06 — Lỗi máy chủ**

> **Given** Dữ liệu phía client hợp lệ nhưng máy chủ từ chối một khóa học.  
> **When** Người dùng nhận phản hồi lỗi.  
> **Then** Lỗi được gắn với bước cần sửa và dữ liệu hợp lệ ở các bước còn lại không bị xóa.

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng `<button type="reset">Quay lại</button>` | Mất dữ liệu đang nhập. | Dùng `type="button"` cho điều hướng nội bộ. |
| Bỏ `type` khỏi nút Quay lại | Có thể vô tình submit form. | Đặt `type="button"` tường minh. |
| Chỉ thử bằng chuột | Bỏ sót lỗi Tab, Enter và focus. | Chạy kịch bản chỉ dùng bàn phím. |
| Dùng `<span onclick>` làm nút | Không có hành vi bàn phím gốc. | Dùng `<button>`. |
| Chuyển bước mà không chuyển focus | Người dùng không biết đang ở đâu. | Focus heading mới hoặc chiến lược rõ ràng. |
| Khi lỗi chỉ đổi viền đỏ | Khó tiếp cận và không biết cách sửa. | Hiển thị lỗi bằng văn bản, liên kết đúng trường. |
| Chặn sang bước mới nhưng không focus trường lỗi | Người dùng phải tự đi tìm vấn đề. | Focus điều khiển sai đầu tiên. |
| Coi `hidden` là xóa giá trị | Thiết kế trạng thái sai. | Nhớ DOM giữ giá trị khi chỉ ẩn/hiện. |
| Dùng `disabled` cho bước ẩn nhưng quên bật lại khi gửi | Request thiếu dữ liệu từ bước trước. | Enable tất cả trường cần gửi trước khi tạo payload. |
| Gọi `form.reportValidity()` khi có bước ẩn chưa hợp lệ | Focus lỗi có thể ở vùng không hiển thị. | Xác thực đúng bước; khi Gửi hãy hiện bước sai trước. |
| Tạo lại DOM bước cũ bằng giá trị mặc định | Quay lại làm mất thay đổi chưa lưu. | Giữ DOM hoặc lưu state đã chỉnh sửa đúng cách. |
| Dùng `form.reset()` sau khi Tiếp tục | Xóa thay đổi hợp lệ của người dùng. | Chỉ reset khi có yêu cầu khôi phục rõ ràng. |
| Tin nút Back của trình duyệt luôn giữ dữ liệu | Có thể mất do reload/cache không đảm bảo. | Lưu bản nháp và khôi phục có chủ đích. |
| Chỉ kiểm tra `required` ở client | Máy chủ có thể nhận dữ liệu không hợp lệ. | Xác thực lại ở server. |
| Không giữ giá trị sau lỗi server | Người dùng nhập lại từ đầu. | Trả form có dữ liệu hợp lệ và lỗi cụ thể. |
| Dùng GET để gửi dữ liệu nhạy cảm | Giá trị xuất hiện trong URL và log. | Dùng POST qua HTTPS, chính sách phù hợp. |
| Dùng CSS ẩn lỗi nhưng không cập nhật ARIA | Trạng thái lỗi không rõ với công nghệ hỗ trợ. | Có thông báo text và `aria-invalid` phù hợp. |
| Cho rằng `aria-invalid` tự xác thực | Không ngăn gửi giá trị sai. | Dùng ràng buộc HTML, logic và server validation. |
| Vô hiệu hóa tất cả trường rồi đọc FormData | Không thu được dữ liệu như mong muốn. | Hiểu `disabled` loại trường khỏi payload. |
| Báo “thành công” ngay khi nhấn Gửi | Có thể sai khi mạng/backend lỗi. | Chỉ xác nhận sau phản hồi thành công thật. |

## 16. Bài tập thực hành

Hãy làm các bài sau **trước khi đọc đáp án**. Các dữ liệu và URL đều là giả định để học HTML.

### Bài 1 — Chọn `type` phù hợp

Bạn có ba nút trong một `<form>`:

- “Tiếp tục đến bước 2”.
- “Quay lại bước 1”.
- “Gửi đăng ký”.

Hãy chọn `type` đúng cho từng nút và giải thích vì sao không được dùng `type="reset"` cho Quay lại.

### Bài 2 — Sửa lỗi ngữ nghĩa

Đoạn sau có các vấn đề về label, loại nút và lỗi xác thực:

```html
<form action="/dang-ky" method="post">
  <div>Email</div>
  <input id="email" required>

  <span onclick="nextStep()">Tiếp</span>
  <button type="reset">Quay lại</button>
</form>
```

Hãy viết lại thành các điều khiển HTML có ngữ nghĩa. Không cần triển khai toàn bộ `nextStep()`, nhưng phải cho biết code sẽ kiểm tra hợp lệ và điều khiển focus như thế nào.

### Bài 3 — Lỗi ở bước ẩn

Một wizard có input email bắt buộc ở bước 1 và select khóa học bắt buộc ở bước 2. Lập trình viên ẩn bước 2 bằng `hidden` nhưng để mọi input enabled, sau đó gọi `form.reportValidity()` ngay khi người dùng nhấn Tiếp tục ở bước 1.

Hãy nêu nguy cơ và đưa ra chiến lược xác thực đúng thời điểm.

### Bài 4 — Giữ ghi chú khi quay lại

Người dùng:

1. Nhập tên `Nguyễn An` và email `an@example.org` ở bước 1.
2. Chọn khóa học `forms` ở bước 2.
3. Nhập ghi chú `Cần ví dụ thực tế.`.
4. Nhấn Quay lại bước 1.
5. Sửa email thành `an-moi@example.org`.
6. Quay lại bước 2.

Hãy mô tả trạng thái được mong đợi của cả bốn trường và nêu hai hành vi script **không được làm** khi chuyển bước.

### Bài 5 — Fieldset disabled và FormData

Cho:

```html
<form id="f">
  <fieldset id="nhom-1" disabled>
    <legend>Bước 1</legend>
    <input name="hoTen" value="An">
  </fieldset>

  <fieldset id="nhom-2" disabled>
    <legend>Bước 2</legend>
    <input name="khoaHoc" value="html">
  </fieldset>
</form>
```

Trả lời:

1. `new FormData(f)` có chứa `hoTen` và `khoaHoc` không?
2. Nếu muốn gửi đủ hai trường, cần làm gì trước khi tạo payload?
3. Vì sao chỉ `hidden` một section không đồng nghĩa với `disabled`?

### Bài 6 — Kịch bản bàn phím

Hãy viết ít nhất **sáu bước kiểm thử** bằng Tab/Shift+Tab/Enter, bao phủ:

- Focus ở bước mới.
- Trường bắt buộc để trống.
- Email sai cú pháp.
- Quay lại bước trước.
- Giá trị hợp lệ được giữ.
- Tóm tắt bước cuối được cập nhật.

Nêu kết quả mong đợi cho từng thao tác.

### Bài 7 — Wizard nhiều trang và lỗi server

Thiết kế có ba URL riêng: `/dang-ky/buoc-1`, `/dang-ky/buoc-2`, `/dang-ky/xem-lai`.

Người dùng nhập xong bước 1, chuyển bước 2, rồi quay lại bước 1. Hãy đề xuất cách khôi phục dữ liệu mà **không phụ thuộc vào Back/bfcache**. Nếu máy chủ phát hiện email sai, trang lỗi cần giữ lại và hiển thị những gì?

### Bài 8 — Thiết kế một form không JavaScript

Viết một `<form>` ngắn có các trường Họ tên, Email, Khóa học; có `action`, `method`, label và nút gửi thật. Mô tả cách bạn có thể nâng cấp thành wizard khi JS chạy, **mà không làm đường gửi native biến mất khi JS bị tắt**.

---

## 17. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<button type="button">Tiếp tục đến bước 2</button>
<button type="button">Quay lại bước 1</button>
<button type="submit">Gửi đăng ký</button>
```

Tiếp tục/Quay lại là điều hướng nội bộ; Gửi mới là hành động submit. `type="reset"` khôi phục các điều khiển về mặc định, có thể làm mất những dữ liệu chưa lưu.

### Đáp án bài 2

Một phiên bản có ngữ nghĩa:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    required
  >

  <button type="button" id="tiep">Tiếp tục</button>
  <button type="button" id="quay-lai">Quay lại</button>
  <button type="submit">Gửi</button>
</form>
```

Ở chế độ wizard, handler của Tiếp tục kiểm tra input email bằng `checkValidity()`, thông báo lỗi nếu sai và focus email; nếu hợp lệ mới hiển thị bước sau và focus heading của bước mới. Nút Quay lại chỉ điều hướng, không gọi reset. Đây là mẫu cấu trúc; trong trang thực, các nút điều hướng cần event handler và chỉ hiển thị khi có cơ chế chuyển bước hoạt động.

### Đáp án bài 3

Nguy cơ: `form.reportValidity()` kiểm tra cả bước 2 chưa được người dùng điền và có thể cố focus trường đang ẩn, khiến lỗi khó sử dụng.

Cách xử lý: xác thực **chỉ các control của bước hiện tại** khi bấm Tiếp tục; không cho đi tiếp nếu sai. Nếu dùng `fieldset disabled` cho bước ẩn, nhớ kích hoạt lại **tất cả control cần gửi** trước khi kiểm tra cuối và gửi. Khi có lỗi tại bước trước trong lượt kiểm tra cuối, **hiển thị bước đó trước khi focus trường lỗi**.

### Đáp án bài 4

Trạng thái mong đợi:

```text
Họ tên:   Nguyễn An
Email:    an-moi@example.org
Khóa học: forms
Ghi chú:  Cần ví dụ thực tế.
```

Hai điều script không được làm khi Quay lại:

1. Không gọi `form.reset()` hoặc gán `value` về mặc định.
2. Không xóa/thay thế phần tử điều khiển mà không lưu và khôi phục lại trạng thái hiện tại.

### Đáp án bài 5

1. Các trường trong hai fieldset disabled **không có** trong `new FormData(f)` ở tình huống đã cho.
2. Enable các fieldset (hoặc các control theo cấu trúc đã thiết kế) rồi tạo snapshot `FormData` hoặc cho trình duyệt gửi. Đồng thời xác thực lại các trường cần thiết.
3. `hidden` liên quan hiển thị/phơi bày UI; `disabled` liên quan khả năng tương tác, xác thực và đưa trường vào dữ liệu gửi. Hai cơ chế có vai trò khác nhau.

Ví dụ:

```js
const f = document.querySelector("#f");
f.querySelector("#nhom-1").disabled = false;
f.querySelector("#nhom-2").disabled = false;

console.log([...new FormData(f)]);
// [["hoTen", "An"], ["khoaHoc", "html"]]
```

### Đáp án bài 6

Một kịch bản sáu bước:

1. **Tab** đến Họ tên, Email, Tiếp tục: thứ tự hợp lý, không nhảy vào bước ẩn.
2. Để trống Họ tên rồi **Enter** ở Tiếp tục: vẫn bước 1, focus Họ tên, có lỗi.
3. Nhập tên hợp lệ, email sai rồi Tiếp tục: vẫn bước 1, focus Email, có lỗi.
4. Sửa email hợp lệ, Tiếp tục: hiển thị bước 2, focus heading bước 2.
5. Chọn khóa học và nhập ghi chú, nhấn Quay lại: bước 1 hiện, mọi giá trị vẫn còn.
6. Sửa email rồi tiến tới bước 3: tóm tắt phản ánh email mới, khóa học và ghi chú trước đó không bị mất.

Có thể bổ sung `Shift+Tab` từ nút Tiếp tục về trường trước; đây là một kiểm tra quan trọng về thứ tự đi ngược.

### Đáp án bài 7

Một giải pháp không phụ thuộc bfcache:

1. Sau khi POST bước 1 hợp lệ, máy chủ ghi dữ liệu vào **bản nháp có định danh/phiên và phân quyền**.
2. Khi GET bước 2, dựng form theo dữ liệu đã lưu.
3. Link “Quay lại bước 1” mở bước 1, máy chủ đọc bản nháp và điền lại.
4. Nếu email sai, máy chủ dựng lại bước 1 với **tên hợp lệ vẫn giữ nguyên**, giá trị email đã gửi để sửa nếu an toàn, và thông báo lỗi rõ ràng.
5. Khi hoàn tất, server xác thực lại toàn bộ bản nháp và kết thúc quy trình theo nghiệp vụ.

Không để giá trị hidden hoặc state client trở thành nguồn sự thật duy nhất cho phân quyền hay trạng thái đã xác minh.

### Đáp án bài 8

Ví dụ HTML gốc:

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Thông tin đăng ký</legend>

    <label for="ho-ten">Họ tên</label>
    <input id="ho-ten" name="hoTen" required>

    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      required
    >

    <label for="khoa-hoc">Khóa học</label>
    <select id="khoa-hoc" name="khoaHoc" required>
      <option value="">-- Chọn --</option>
      <option value="html">HTML căn bản</option>
      <option value="forms">Biểu mẫu HTML</option>
    </select>
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Khi JavaScript chạy, có thể chia nội dung thành các bước, tạo nút Tiếp tục/Quay lại, quản lý focus và kiểm tra từng bước. Khi script không chạy, **toàn bộ trường và nút Gửi vẫn hiện hữu**. Máy chủ cần hỗ trợ POST và xử lý xác thực, trả lỗi có ý nghĩa; HTML chỉ cung cấp cấu trúc và cơ chế gửi phía trình duyệt.

## 18. Checklist kiểm thử trước khi phát hành

Trước khi coi một biểu mẫu nhiều bước là hoàn thành, hãy xác nhận:

1. **Người dùng có thể làm mọi thao tác bằng bàn phím không?** Kiểm tra Tab, Shift+Tab, Enter, Space và phím phù hợp cho select/radio.
2. **Thứ tự focus có logic không?** Không đi vào bước ẩn, không rơi vào vùng focus vô hình.
3. **Khi chuyển bước, người dùng biết đang ở đâu không?** Có heading bước và focus phù hợp.
4. **Mỗi trường có label và nhóm có legend khi cần không?** Không chỉ dùng placeholder.
5. **Lỗi có dễ phát hiện và sửa không?** Có văn bản, trạng thái lỗi rõ, focus tới trường cần sửa.
6. **Có tránh xác thực trường ở bước chưa tới không?** Không báo lỗi không thể tiếp cận ở bước ẩn.
7. **Quay lại có giữ nguyên dữ liệu hợp lệ không?** Không reset, không làm mất state khi unmount hoặc đổi trang.
8. **Điều khiển `disabled` có bị bỏ sót khi gửi không?** Kích hoạt lại trước khi kiểm tra cuối/tạo payload.
9. **Tóm tắt bước cuối có cập nhật sau khi sửa dữ liệu không?** Không hiển thị snapshot cũ.
10. **Có thử submit ngầm bằng Enter chưa?** Không bỏ qua kiểm tra hoặc gửi sớm.
11. **Không JavaScript thì sao?** Có đường nhập, xác thực cơ bản và gửi native hoặc luồng server-rendered.
12. **Máy chủ có kiểm tra lại dữ liệu không?** Không dựa vào ràng buộc client làm bảo mật.
13. **Lỗi server/mạng có làm mất dữ liệu không?** Giữ các trường hợp lệ và có hướng sửa/thử lại.
14. **Trên điện thoại, khi phóng to hoặc tương phản cao, giao diện còn dùng được không?** Không che nút, lỗi hoặc focus.
15. **Đã thử với trình đọc màn hình mục tiêu chưa?** Kiểm tra heading, legend, lỗi, trạng thái bước và điều hướng focus.

## 19. Tài liệu đọc thêm

- [MDN – Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation): ràng buộc HTML, xác thực và cách trình bày lỗi.
- [MDN – Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): API kiểm tra hợp lệ và hành vi form.
- [MDN – `<fieldset>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/fieldset): nhóm trường và tác động của `disabled`.
- [MDN – `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): phân biệt `button`, `submit` và `reset`.
- [WHATWG HTML Living Standard – Forms](https://html.spec.whatwg.org/multipage/forms.html): mô hình biểu mẫu, xác thực và gửi dữ liệu.
- [WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn, nhóm và thông báo lỗi dễ tiếp cận.

Các tài liệu tham khảo hỗ trợ xác minh chi tiết triển khai. Cách trình duyệt hiển thị lỗi native và cách trình đọc màn hình công bố lỗi cần được kiểm tra trên môi trường mục tiêu.

**Ghi nhớ cốt lõi:** Một biểu mẫu nhiều bước đạt yêu cầu không chỉ vì các nút Tiếp tục và Quay lại có thể nhấp. Người dùng phải **đi được bằng bàn phím**, **biết mình đang ở bước nào**, **tìm và sửa được lỗi**, **quay lại mà không mất dữ liệu hợp lệ**, và **gửi đủ dữ liệu của mọi bước**. Kết hợp HTML ngữ nghĩa, xác thực đúng thời điểm, quản lý focus và trạng thái rõ ràng giúp luồng biểu mẫu đáng tin cậy ngay cả khi tài nguyên giao diện tải chậm hoặc gặp lỗi.
