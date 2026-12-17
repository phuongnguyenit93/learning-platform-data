# aria-describedby và phân biệt tên với mô tả bổ sung

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **tên truy cập** (*accessible name*) và **mô tả truy cập** (*accessible description*) của một phần tử HTML, kể cả khi chúng được công bố cùng lúc bởi trình đọc màn hình.
- Giải thích vai trò của `<label>`, `aria-labelledby`, `aria-label`, văn bản của nút/liên kết và `aria-describedby` trong mô hình khả năng tiếp cận.
- Dùng `aria-describedby` để nối một điều khiển với **một hoặc nhiều đoạn hướng dẫn** có `id`, không dùng mô tả làm tên thay thế.
- Hiểu cách trình duyệt tính mô tả thành **chuỗi văn bản phẳng**, thứ tự của nhiều tham chiếu, nội dung ẩn và những giới hạn khi tham chiếu qua ranh giới Shadow DOM.
- Viết form email, mật khẩu, mã hồ sơ, chọn tệp và nhóm lựa chọn có nhãn rõ, mô tả có ích, thứ tự đọc phù hợp và hoạt động khi không có JavaScript.
- Biết khi nào dùng `aria-description`, `aria-details`, `aria-errormessage`, `aria-invalid` hoặc `aria-live` thay vì lạm dụng `aria-describedby`.
- Tổ chức phản hồi khi backend phát hiện lỗi: **giữ nhãn**, nêu rõ lỗi, liên kết trường–thông báo, giữ dữ liệu hợp lệ và không chỉ dựa vào màu.
- Kiểm tra trong DevTools **Accessibility Tree/Computed name & description**, kết hợp thử Tab, công nghệ hỗ trợ, CSS/JS bị chặn và tình huống lỗi.
- Phát hiện các sai sót thường gặp như `id` trùng/thiếu, gắn mô tả nhầm thành tên, mô tả lặp lại nhãn, đưa danh sách liên kết dài vào mô tả, và chỉ dùng `placeholder`.

Bài nằm trong chương **ARIA trong HTML** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML có ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML thành DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Bài này tập trung vào **mối quan hệ có thể được chương trình nhận diện** giữa điều khiển và nội dung hướng dẫn, trong khi văn bản quan trọng vẫn có mặt trong HTML cho tất cả người dùng.

> **Nguyên tắc cốt lõi:** Tên cho biết “đây là gì?”; mô tả trả lời “cần biết thêm điều gì để dùng đúng?”. Có `aria-describedby` **không đồng nghĩa** phần tử đã có tên truy cập.

## 1. Một điều khiển có những thông tin nào?

Xét trường email sau:

~~~html
<label for="contact-email">Email liên hệ</label>
<p id="email-help">
  Nhập địa chỉ bạn đang sử dụng để nhận phản hồi.
</p>
<input
  id="contact-email"
  name="email"
  type="email"
  autocomplete="email"
  aria-describedby="email-help"
  required>
~~~

Trong trình duyệt và công nghệ hỗ trợ phù hợp, thông tin có thể được mô hình hóa:

| Thuộc tính khả năng tiếp cận | Giá trị kỳ vọng | Đến từ đâu? |
| --- | --- | --- |
| Vai trò (*role*) | Trường nhập email / textbox tùy API nền tảng | `<input type="email">` native. |
| **Tên (*name*)** | “Email liên hệ” | `<label for="contact-email">`. |
| **Mô tả (*description*)** | “Nhập địa chỉ bạn đang sử dụng để nhận phản hồi.” | `aria-describedby="email-help"` trỏ đến đoạn văn `id="email-help"`. |
| Trạng thái | Bắt buộc | `required`. |
| Giá trị hiện tại | Chuỗi người dùng nhập, nếu có | Giá trị trong DOM của input. |

Trình đọc màn hình **có thể** thông báo tên, vai trò, trạng thái và mô tả khi focus đến input. Thứ tự, lời diễn đạt, độ dài được đọc và việc mô tả tự phát ra có thể khác tùy **trình duyệt, hệ điều hành, phần mềm hỗ trợ và thiết lập người dùng**. Không hứa một chuỗi lời nói cố định trên mọi thiết bị.

### Vì sao tách tên và mô tả?

Tên cần **ngắn gọn và nhận diện được**. Mô tả bổ sung cho biết ràng buộc hoặc bối cảnh sử dụng, có thể dài hơn nhưng nên tránh rườm rà.

| Trường hợp | Tên tốt | Mô tả phù hợp |
| --- | --- | --- |
| Email | “Email nhận biên nhận” | “Chúng tôi gửi kết quả đăng ký đến địa chỉ này.” |
| Mật khẩu mới | “Mật khẩu mới” | “Ít nhất 12 ký tự; không dùng lại mật khẩu cũ.” |
| Ngày hết hạn | “Ngày hết hạn” | “Định dạng tháng/năm, ví dụ 08/2028.” |
| Tệp đính kèm | “Tài liệu minh chứng” | “Chỉ PDF; tối đa 5 MiB; không đặt mật khẩu cho tệp.” |
| Mã hồ sơ | “Mã hồ sơ” | “Mã được cấp trong email xác nhận.” |
| Nút xóa | “Xóa bản nháp” | “Bạn có thể khôi phục từ thùng rác trong 30 ngày.” |

Nếu đặt toàn bộ hướng dẫn vào **tên**, người dùng sẽ nghe một tên quá dài mỗi lần di chuyển giữa các điều khiển. Nếu chỉ có **mô tả** mà không có tên, người dùng khó biết điều khiển là gì.

## 2. `<label>`, `aria-labelledby`, `aria-label` và `aria-describedby`

### 2.1. Cùng một giao diện nhưng chức năng khác nhau

| Cơ chế | Tạo gì? | Ví dụ | Nguyên tắc sử dụng |
| --- | --- | --- | --- |
| `<label for="id">` | Tên cho **điều khiển biểu mẫu native** tương ứng. | `<label for="age">Tuổi</label>` | **Ưu tiên** vì có tên hiển thị và quan hệ native. |
| Văn bản trong `<button>` | Tên cho nút từ nội dung. | `<button>Gửi hồ sơ</button>` | Ưu tiên tên có ý nghĩa. |
| Văn bản trong `<a>` có href | Tên cho liên kết từ nội dung. | `<a href="/help">Trợ giúp</a>` | Tên phản ánh đích hoặc hành động. |
| `aria-labelledby="id"` | Tạo **accessible name** từ phần tử được tham chiếu. | `aria-labelledby="title-id"` | Dùng khi cần đặt tên từ văn bản có sẵn. |
| `aria-label="..."` | Cung cấp **accessible name dạng chuỗi**. | `aria-label="Đóng cửa sổ"` | Dùng khi không có tên hiển thị phù hợp và role cho phép. |
| `aria-describedby="id"` | Tạo **accessible description** từ nội dung được tham chiếu. | `aria-describedby="email-hint"` | Dùng cho hướng dẫn/bối cảnh bổ sung, **không thay tên**. |

Dùng HTML native trước, bổ sung ARIA khi cần. Một thẻ `<label>` thực giúp tăng vùng nhấp và liên kết tên tới input; `aria-describedby` **không thay thế** hành vi của label.

### 2.2. Ví dụ đúng: tên ngắn, mô tả riêng

~~~html
<label for="year">Năm sinh</label>
<p id="year-help">Nhập bốn chữ số, ví dụ 1998.</p>

<input
  id="year"
  name="birth_year"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{4}"
  aria-describedby="year-help">
~~~

Kết quả mong muốn:

~~~text
Role:        textbox
Name:        Năm sinh
Description: Nhập bốn chữ số, ví dụ 1998.
~~~

`pattern` là ràng buộc HTML native cho định dạng; `aria-describedby` chỉ giải thích quy tắc. ARIA **không tạo validation** và không tự bảo đảm server sẽ chấp nhận giá trị.

### 2.3. Sai: chỉ có mô tả, không có tên

~~~html
<p id="email-format">Dùng địa chỉ bạn đang nhận thư.</p>
<input type="email" name="email" aria-describedby="email-format">
~~~

Trường có mô tả nhưng **thiếu label nhìn thấy và tên truy cập đáng tin cậy**. Người dùng có thể nghe “trường chỉnh sửa, dùng địa chỉ bạn đang nhận thư” mà không có tên “Email” rõ ràng. Sửa:

~~~html
<label for="email-fixed">Email</label>
<p id="email-format-fixed">Dùng địa chỉ bạn đang nhận thư.</p>
<input
  id="email-fixed"
  name="email"
  type="email"
  aria-describedby="email-format-fixed">
~~~

### 2.4. Sai: nhét cả tên và hướng dẫn vào `aria-labelledby`

~~~html
<label id="label-expire" for="expire-bad">Ngày hết hạn</label>
<p id="expire-hint-bad">Định dạng MM/YYYY.</p>
<input
  id="expire-bad"
  type="text"
  aria-labelledby="label-expire expire-hint-bad">
~~~

Khi đó **tên** có thể trở thành “Ngày hết hạn Định dạng MM/YYYY”, thay vì giữ hướng dẫn ở **mô tả**. Đôi lúc đặt yêu cầu trong tên là chủ đích, nhưng thông thường nên giữ phân vai:

~~~html
<label for="expire-good">Ngày hết hạn</label>
<p id="expire-hint-good">Định dạng MM/YYYY, ví dụ 08/2028.</p>
<input
  id="expire-good"
  name="expiry"
  type="text"
  aria-describedby="expire-hint-good">
~~~

Không cần thêm `aria-labelledby` nếu label native đã đặt đúng tên.

### 2.5. Cơ chế ưu tiên khi có nhiều nguồn tên

Theo mô hình Accessible Name and Description Computation và quy tắc theo role/HTML, `aria-labelledby` có độ ưu tiên cao trong việc xác định **tên**; `aria-label` cũng có thể ghi đè tên từ label hay nội dung native trong các trường hợp role cho phép. Ví dụ:

~~~html
<label for="mismatch">Email nhận kết quả</label>
<input
  id="mismatch"
  type="email"
  aria-label="Địa chỉ liên hệ khác">
~~~

Người nhìn màn hình thấy “Email nhận kết quả”, còn tên được công bố có thể thành “Địa chỉ liên hệ khác”. Đây là lỗi thiết kế, đặc biệt với người điều khiển bằng giọng nói vì lệnh gọi dựa trên nhãn hiển thị có thể không khớp accessible name.

**Không thêm `aria-label`/`aria-labelledby` tùy tiện lên một input đã có `<label>` tốt.** Nếu cần đặt tên truy cập riêng, tên đó nên **chứa văn bản nhãn hiển thị** theo nguyên tắc “Label in Name” của WCAG 2.5.3 trong phạm vi áp dụng.

### 2.6. So sánh theo nhiệm vụ

~~~html
<!-- Tên bằng nội dung nút; mô tả bằng aria-describedby -->
<button type="button" aria-describedby="delete-note">
  Xóa bản nháp
</button>
<p id="delete-note">
  Bản nháp được giữ trong thùng rác 30 ngày trước khi xóa hẳn.
</p>

<!-- Tên bằng aria-labelledby; mô tả là chi tiết khác -->
<h2 id="section-title">Bộ lọc kết quả</h2>
<p id="section-info">
  Chỉ áp dụng cho danh sách khóa học đang hiển thị.
</p>
<section aria-labelledby="section-title"
         aria-describedby="section-info">
  <p>Nội dung bộ lọc xuất hiện ở đây.</p>
</section>
~~~

`aria-labelledby` và `aria-describedby` tham chiếu các phần tử có `id`; **chúng tạo hai phần khác nhau của biểu diễn truy cập**. Với `<section>` được đặt tên, trình duyệt có thể phơi bày một vùng (*region*) tùy quy tắc HTML-AAM và nền tảng, nhưng không cần thêm `role="region"` chỉ để mô tả.

## 3. Cú pháp của `aria-describedby`: một hay nhiều ID

### 3.1. Một ID

~~~html
<label for="student-code">Mã học viên</label>
<p id="student-code-help">Mã gồm sáu chữ số.</p>
<input
  id="student-code"
  name="student_code"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  aria-describedby="student-code-help">
~~~

Giá trị `aria-describedby="student-code-help"` **không phải nội dung mô tả**; nó là **tham chiếu tới ID**. Trình duyệt tìm phần tử có ID tương ứng và tính nội dung thành description.

### 3.2. Nhiều ID phân cách bằng dấu cách

~~~html
<label for="account-password">Mật khẩu</label>
<p id="password-length">Dùng tối thiểu 12 ký tự.</p>
<p id="password-reuse">Không dùng lại mật khẩu cũ.</p>
<input
  id="account-password"
  name="password"
  type="password"
  autocomplete="new-password"
  minlength="12"
  aria-describedby="password-length password-reuse">
~~~

Hai ID phân cách bằng **khoảng trắng**; đây là **danh sách IDREF**, không phải chuỗi các mô tả tự ngăn bằng dấu phẩy. Kết quả description kỳ vọng là văn bản từ hai phần tử, **nối lại theo thứ tự tham chiếu**, thường cách nhau bằng một khoảng trắng:

~~~text
Name: Mật khẩu
Description: Dùng tối thiểu 12 ký tự. Không dùng lại mật khẩu cũ.
~~~

Để công bố dễ hiểu, mỗi đoạn mô tả nên là một câu trọn vẹn; thêm dấu chấm câu trong HTML, không dựa vào khoảng trắng hoặc dấu ngắt của trình đọc màn hình.

### 3.3. Thứ tự ID quyết định thứ tự nội dung mô tả

~~~html
<input aria-describedby="rule-2 rule-1">
<p id="rule-1">Quy tắc đầu tiên.</p>
<p id="rule-2">Quy tắc thứ hai.</p>
~~~

Ví dụ này thiếu label vì chỉ dùng để minh họa **thứ tự ID**; đừng sao chép nguyên làm một control sản xuất. Mô tả kỳ vọng được tính theo thứ tự `rule-2` rồi `rule-1`, **không nhất thiết theo vị trí hai đoạn trong HTML**.

Trong form thật, hãy đặt hướng dẫn theo trình tự người dùng cần nghe: yêu cầu quan trọng trước, hướng dẫn bổ sung sau.

### 3.4. ID sai, thiếu và trùng

~~~html
<label for="wrong-id-field">Số điện thoại</label>
<p id="phone-hint">Ví dụ: 0912345678.</p>
<input
  id="wrong-id-field"
  name="phone"
  type="tel"
  aria-describedby="phone-help">
~~~

Đoạn này dùng `aria-describedby="phone-help"` nhưng phần tử mô tả mang `id="phone-hint"`, nên **không có mô tả được tham chiếu đúng**. Sửa để hai giá trị khớp.

Nếu hai phần tử có cùng ID, việc giải quyết tham chiếu trở nên mơ hồ và có thể lấy nội dung không mong muốn. **Mỗi ID phải duy nhất trong cây phù hợp.** Không dựa vào việc “trình duyệt đã tìm được đoạn đầu tiên nên vẫn dùng được”.

### 3.5. Tham chiếu trong cùng cây DOM

~~~html
<div id="local-card">
  <template shadowrootmode="open">
    <label for="local-input">Từ khóa</label>
    <p id="local-instruction">Nhập ít nhất hai chữ.</p>
    <input
      id="local-input"
      type="search"
      aria-describedby="local-instruction">
  </template>
</div>
~~~

Nếu browser hỗ trợ Declarative Shadow DOM, label, description và input trong ví dụ nằm **cùng shadow tree**, nên các IDREF hoạt động đúng phạm vi.

Sai ở chiều ngược lại:

~~~html
<p id="outside-help">Nhập ít nhất hai chữ.</p>

<div>
  <template shadowrootmode="open">
    <input type="search" aria-describedby="outside-help">
  </template>
</div>
~~~

`outside-help` nằm ở **light DOM**, còn input ở shadow tree. Một tham chiếu ID chuỗi thông thường **không tự đi xuyên ranh giới Shadow DOM**; không giả định accessible description sẽ được lấy từ đoạn ngoài.

Khi làm Web Components, ưu tiên đặt nội dung mô tả trong cùng cây với điều khiển. Các API tham chiếu phần tử ARIA dạng reflected property hoặc `ElementInternals` có thể phục vụ thiết kế nâng cao trong môi trường hỗ trợ, nhưng không có nghĩa chuỗi `aria-describedby` mặc định vượt mọi cây.

## 4. Nội dung được tính thành mô tả như thế nào?

### 4.1. Mô tả là **text alternative**, không phải vùng HTML được đọc nguyên dạng

~~~html
<label for="file-input">Tệp đính kèm</label>
<ul id="file-hints">
  <li>Chỉ PDF hoặc PNG.</li>
  <li>Tối đa 5 MiB mỗi tệp.</li>
  <li>Không gửi thông tin mật không cần thiết.</li>
</ul>
<input
  id="file-input"
  name="attachment"
  type="file"
  accept=".pdf,application/pdf,.png,image/png"
  aria-describedby="file-hints">
~~~

`aria-describedby` tạo **chuỗi văn bản mô tả** từ nội dung `<ul>`, ví dụ các mục nối với nhau. Mối quan hệ này **không buộc công nghệ hỗ trợ bảo toàn ngữ nghĩa danh sách**, số lượng mục hoặc cấu trúc link bên trong khi nó công bố description.

Do đó:

- Một danh sách ngắn, đơn giản có thể được tham chiếu.
- Một bảng dài, danh sách liên kết tương tác hoặc tài liệu nhiều mục **không phù hợp** để nhét toàn bộ vào accessible description.
- Nếu người dùng phải duyệt từng mục/nhấn liên kết, nên để nội dung dài **trong luồng đọc thông thường** hoặc cân nhắc `aria-details` khi cần quan hệ nội dung cấu trúc phức tạp.

### 4.2. Mô tả có thể lấy từ phần tử ẩn

~~~html
<button type="button" aria-describedby="trash-hidden-hint">
  Xóa bản nháp
</button>
<p id="trash-hidden-hint" hidden>
  Bản nháp còn trong thùng rác 30 ngày.
</p>
~~~

Theo thuật toán Accessible Name and Description Computation, **nội dung được tham chiếu tường minh bằng `aria-describedby` có thể tham gia mô tả ngay cả khi phần tử đó ẩn**. Vì vậy đoạn trên có thể tạo description cho nút dù `<p>` không xuất hiện trên màn hình.

**Nhưng không nên giấu hướng dẫn thiết yếu chỉ cho người dùng công nghệ hỗ trợ.** Người nhìn màn hình, người dùng bàn phím, người có khó khăn nhận thức cũng cần hiểu hậu quả của “Xóa”. Nếu thông tin quan trọng, **hiển thị văn bản cho mọi người** hoặc cung cấp đường mở hướng dẫn rõ ràng.

Ngoài ra, việc nội dung bị ẩn vẫn tham gia **khi nó là đích tham chiếu** không có nghĩa mọi phần tử ẩn đều tự được trình đọc màn hình phát ra trong thứ tự duyệt thông thường.

### 4.3. Dòng văn bản quá dài không có cấu trúc

Sai về trải nghiệm:

~~~html
<label for="notes-bad">Ghi chú</label>
<div id="notes-manual">
  <h2>Chính sách chi tiết</h2>
  <p>Điều khoản 1 ...</p>
  <p>Điều khoản 2 ...</p>
  <a href="/chinh-sach">Xem phụ lục</a>
</div>
<textarea
  id="notes-bad"
  name="notes"
  aria-describedby="notes-manual"></textarea>
~~~

Nếu mô tả kéo dài thành nhiều đoạn và chứa liên kết, nó có thể bị **gộp thành chuỗi phẳng**. Người dùng khó nhảy từng phần hoặc mở liên kết từ bản công bố description.

Giải pháp tốt hơn:

~~~html
<label for="notes-good">Ghi chú bổ sung</label>
<p id="notes-summary">
  Không nhập mật khẩu hoặc dữ liệu bí mật.
  Đọc chính sách chi tiết ở liên kết phía dưới.
</p>
<textarea
  id="notes-good"
  name="notes"
  aria-describedby="notes-summary"></textarea>

<p>
  <a href="/chinh-sach">
    Đọc chính sách xử lý thông tin
  </a>
</p>
~~~

Khi nội dung phức tạp cần một quan hệ lập trình đến tài liệu chi tiết, có thể nghiên cứu `aria-details` (mục 8); nó **không thay thế** một link hoạt động, ngữ nghĩa tài liệu và các hướng dẫn hiển thị.

### 4.4. Không tái sử dụng cùng văn bản làm cả tên và mô tả nếu không cần

~~~html
<label id="city-label" for="city-repeat">Thành phố</label>
<input
  id="city-repeat"
  name="city"
  aria-describedby="city-label">
~~~

Nhãn “Thành phố” được dùng lại làm description, có thể khiến người dùng nghe lặp: “Thành phố, ô nhập, Thành phố”. Nếu không có thông tin bổ sung, **bỏ `aria-describedby`**:

~~~html
<label for="city">Thành phố</label>
<input id="city" name="city">
~~~

ARIA không phải một bảng điểm trong đó “càng nhiều thuộc tính càng tốt”. **Không đặt mô tả nếu nó không làm rõ nhiệm vụ.**

## 5. `placeholder`, `title` và thông báo trực quan không phải nhãn đầy đủ

### 5.1. Placeholder chỉ là ví dụ bên trong trường

~~~html
<!-- Thiếu nhãn hiển thị -->
<input
  type="email"
  name="email"
  placeholder="ten@example.org"
  aria-describedby="email-only-hint">

<p id="email-only-hint">Sử dụng email đang hoạt động.</p>
~~~

Dù `placeholder` có thể trở thành nguồn tên dự phòng trong một số phép ánh xạ và môi trường, nó biến mất khi người dùng nhập, thường có độ tương phản thấp và không thay thế một nhãn hiển thị bền vững. **Sửa** bằng cách thêm `<label>`:

~~~html
<label for="signup-email">Email đăng ký</label>
<p id="signup-email-help">
  Ví dụ: ten@example.org. Dùng hộp thư bạn có thể mở.
</p>
<input
  id="signup-email"
  name="email"
  type="email"
  autocomplete="email"
  aria-describedby="signup-email-help"
  required>
~~~

### 5.2. `title` không phải mô tả đáng tin cậy cho mọi tương tác

~~~html
<input
  id="account-id"
  name="account_id"
  title="Mã gồm 8 chữ số.">
~~~

`title` có thể được trình duyệt sử dụng như tên/mô tả tùy ngữ cảnh và quy tắc ưu tiên; tooltip dựa trên hover thường khó dùng trên màn hình cảm ứng và cho người dùng bàn phím. Không chỉ dùng `title` để truyền tải một yêu cầu quan trọng.

Tốt hơn:

~~~html
<label for="account-id-good">Mã tài khoản</label>
<p id="account-id-hint">Mã gồm 8 chữ số.</p>
<input
  id="account-id-good"
  name="account_id"
  inputmode="numeric"
  pattern="[0-9]{8}"
  aria-describedby="account-id-hint"
  required>
~~~

### 5.3. Text gần input nhưng không tham chiếu

~~~html
<label for="tax-code">Mã thuế</label>
<p>Nhập 10 chữ số, không có khoảng trắng.</p>
<input id="tax-code" name="tax_code">
~~~

Văn bản **đọc được bằng mắt** và trong luồng nội dung, nhưng khi người dùng dùng chế độ di chuyển qua từng form control, công nghệ hỗ trợ **không luôn tự gắn đoạn này làm description**. Giữ văn bản hiển thị và thêm mối quan hệ:

~~~html
<label for="tax-code-fixed">Mã thuế</label>
<p id="tax-code-hint">Nhập 10 chữ số, không có khoảng trắng.</p>
<input
  id="tax-code-fixed"
  name="tax_code"
  inputmode="numeric"
  aria-describedby="tax-code-hint">
~~~

### 5.4. Không dùng `aria-describedby` để thay chữ hiển thị

Một giao diện chỉ chứa icon “?” và `aria-describedby` trỏ đến văn bản ẩn không chắc giúp người dùng đang nhìn màn hình biết phải nhập gì. Nội dung cốt lõi cần **được trình bày trong HTML có thể nhìn thấy**, chẳng hạn nhãn, hướng dẫn và vùng lỗi.

Sơ đồ quan hệ đúng:

~~~text
               ┌─────────────────────────┐
               │ <label> Email           │
               └──────────┬──────────────┘
                          │ for + id
                          ▼
                 <input id="email">
                          │ aria-describedby
                          ▼
          <p id="help">Nhập email nhận kết quả.</p>

Tên truy cập = "Email"
Mô tả truy cập = "Nhập email nhận kết quả."
~~~

Tên và mô tả đều xuất phát từ **HTML thật**, không phải hai thuộc tính để che nội dung khỏi người dùng nhìn thấy trang.

## 6. Hướng dẫn nhiều loại trường trong biểu mẫu

### 6.1. Mật khẩu: quy tắc trước khi nhập

~~~html
<label for="new-password">Mật khẩu mới</label>
<p id="password-rules">
  Ít nhất 12 ký tự; nên dùng cụm từ khó đoán
  và không sử dụng lại mật khẩu cũ.
</p>
<input
  id="new-password"
  name="new_password"
  type="password"
  autocomplete="new-password"
  minlength="12"
  aria-describedby="password-rules"
  required>
~~~

Ở đây mô tả là **hướng dẫn**, còn `minlength="12"` cung cấp một ràng buộc native. Các khuyến nghị về bảo mật là quy tắc minh họa, không áp dụng một chính sách mật khẩu cho mọi hệ thống.

Nếu backend có thêm điều kiện, cần công bố đầy đủ, tránh để người dùng chỉ phát hiện sau khi gửi. Kiểm tra phía server vẫn bắt buộc ngay cả khi HTML có constraint validation.

### 6.2. Tệp tải lên: loại và dung lượng

~~~html
<form action="/nop-minh-chung" method="post"
      enctype="multipart/form-data">

  <label for="document-file">Tài liệu minh chứng (bắt buộc)</label>
  <p id="file-requirements">
    Chọn một tệp PDF, không quá 5 MiB.
  </p>
  <input
    id="document-file"
    name="document"
    type="file"
    accept=".pdf,application/pdf"
    aria-describedby="file-requirements"
    required>

  <button type="submit">Nộp tài liệu</button>
</form>
~~~

`aria-describedby` giúp công nghệ hỗ trợ tìm thông tin về định dạng/dung lượng nhưng **không chặn file lớn**, và `accept` chỉ gợi ý bộ chọn. Backend phải kiểm tra byte, định dạng thực và quyền gửi. Route là ví dụ, chưa có logic tự lưu tệp.

### 6.3. Nhóm radio: `<fieldset>` và `<legend>`

~~~html
<fieldset aria-describedby="delivery-help">
  <legend>Hình thức nhận tài liệu</legend>

  <p id="delivery-help">
    Nếu chọn nhận bản in, hệ thống cần địa chỉ giao hàng.
  </p>

  <label>
    <input
      type="radio"
      name="delivery"
      value="email"
      checked>
    Nhận qua email
  </label>

  <label>
    <input
      type="radio"
      name="delivery"
      value="print">
    Nhận bản in
  </label>
</fieldset>
~~~

`<legend>` đặt **tên nhóm**, các label đặt **tên lựa chọn**, và `aria-describedby` trên `<fieldset>` đặt **mô tả nhóm** khi môi trường hỗ trợ. Không cần lặp lại cùng đoạn hướng dẫn trên mọi radio nếu hướng dẫn chỉ áp dụng chung cho nhóm.

Khi một hướng dẫn rất quan trọng cho một radio cụ thể, có thể gắn mô tả trực tiếp vào radio đó, nhưng nên kiểm tra thực tế vì thông báo lặp ở nhiều điều khiển có thể gây mệt mỏi.

### 6.4. Button và link cũng có thể có mô tả

~~~html
<button
  type="button"
  aria-describedby="archive-explanation">
  Lưu trữ hồ sơ
</button>
<p id="archive-explanation">
  Hồ sơ sẽ được chuyển khỏi danh sách đang hoạt động
  nhưng vẫn có thể mở lại.
</p>
~~~

Mô tả ở đây giải thích **hậu quả của hành động**, trong khi tên nút là lệnh ngắn. Tuy nhiên, không dùng mô tả dài để giấu điều kiện gây hậu quả nghiêm trọng: với một hành động không thể đảo ngược, có thể cần thiết kế xác nhận phù hợp và nội dung cảnh báo hiển thị.

### 6.5. Mô tả trong bảng dữ liệu

~~~html
<table>
  <caption>Danh sách hồ sơ đang xử lý</caption>
  <thead>
    <tr>
      <th scope="col">Mã</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HS-204</th>
      <td>
        <span aria-describedby="pending-hint">Chờ bổ sung</span>
      </td>
    </tr>
  </tbody>
</table>

<p id="pending-hint">
  Cần nộp thêm tài liệu trước khi xét duyệt.
</p>
~~~

ARIA mô tả có thể bổ sung ngữ cảnh cho một nội dung có nghĩa, nhưng **không thay** các quan hệ bảng native như `<caption>`, `scope` và cấu trúc hàng/cột. Với văn bản quan trọng, vẫn hiển thị bên ngoài thay vì chỉ là một chuỗi do công nghệ hỗ trợ công bố.

## 7. Khi có lỗi: mô tả hướng dẫn, mô tả lỗi và trạng thái không giống nhau

Trong một biểu mẫu, **hướng dẫn trước khi nhập** và **thông báo lỗi sau khi kiểm tra** phục vụ hai mục đích khác nhau:

- Hướng dẫn nói **phải nhập gì, theo định dạng nào**.
- Thông báo lỗi nói **giá trị nào không được chấp nhận và sửa thế nào**.
- Trạng thái không hợp lệ thông báo rằng **trường đang có lỗi**.

Các thuộc tính liên quan:

| Thuộc tính | Mục đích | Có tự kiểm tra dữ liệu không? |
| --- | --- | --- |
| `aria-describedby` | Liên kết một hoặc nhiều hướng dẫn/mô tả với control. | Không. |
| `aria-invalid="true"` | Công bố trạng thái nhập không hợp lệ. | Không; tác giả/backend xác định lỗi. |
| `aria-errormessage` | Liên kết đến nội dung thông báo lỗi khi control đang không hợp lệ. | Không; cần có lỗi thực và nội dung lỗi. |
| `required` | Ràng buộc HTML native và có thể được công bố như trạng thái bắt buộc. | Có thể tham gia constraint validation của trình duyệt. |
| `pattern`/`minlength`/`type="email"` | Quy tắc HTML native phù hợp với từng loại input. | Trình duyệt kiểm tra trong những tình huống áp dụng. |
| `aria-live` hoặc `role="alert"` | Hỗ trợ công bố **nội dung thay đổi động**. | Không tự sinh thông báo hay sửa dữ liệu. |

### 7.1. Phản hồi lỗi do máy chủ render, không cần JavaScript

Giả sử server nhận email `sai-dia-chi` và trả lại một trang biểu mẫu với lỗi. HTML phản hồi có thể là:

~~~html
<main>
  <h1>Kiểm tra lại đăng ký</h1>

  <section aria-labelledby="errors-title">
    <h2 id="errors-title">Có một thông tin cần sửa</h2>
    <p>
      <a href="#email-retry">
        Email: địa chỉ chưa đúng định dạng.
      </a>
    </p>
  </section>

  <form action="/dang-ky" method="post" novalidate>
    <label for="email-retry">Email nhận kết quả</label>

    <p id="email-requirements">
      Hãy nhập địa chỉ bạn có thể nhận thư,
      ví dụ ten@example.org.
    </p>

    <p id="email-error">
      Email chưa đúng định dạng. Hãy bổ sung phần tên,
      dấu @ và tên miền.
    </p>

    <input
      id="email-retry"
      name="email"
      type="email"
      value="sai-dia-chi"
      autocomplete="email"
      required
      aria-invalid="true"
      aria-describedby="email-requirements email-error">

    <button type="submit">Kiểm tra lại</button>
  </form>
</main>
~~~

Đây là **một phản hồi HTML minh họa**: route `POST /dang-ky` phải có backend. Máy chủ phải escape dữ liệu thực khi đưa vào `value="..."`. Thuộc tính `novalidate` trong ví dụ giúp biểu mẫu **được gửi lại cho server** kể cả khi dữ liệu còn sai để minh họa kiểm tra và phản hồi máy chủ; ứng dụng thật có thể **bỏ `novalidate`** nếu muốn dùng constraint validation native trước, nhưng **không được bỏ kiểm tra server**.

**Quan trọng về công bố trùng lặp:** ví dụ trên dùng **chỉ `aria-describedby`** để liên kết cả hướng dẫn lẫn lỗi, bên cạnh `aria-invalid="true"`. Hãy chọn **một chiến lược nhất quán, kiểm thử được**, thay vì gắn một lỗi vào nhiều cơ chế khiến một số tổ hợp công nghệ hỗ trợ công bố lặp:

- Cách tương thích đơn giản: khi lỗi, dùng `aria-describedby="email-requirements email-error"` cùng `aria-invalid="true"`; có thể không cần `aria-errormessage`.
- Cách tách quan hệ lỗi: giữ `aria-describedby="email-requirements"`, thêm `aria-errormessage="email-error"` và `aria-invalid="true"`; kiểm thử trình duyệt/trình đọc màn hình mục tiêu, vì mức hỗ trợ `aria-errormessage` khác nhau.

Trong mọi trường hợp, **văn bản lỗi phải hiển thị và dễ đọc** trên trang, không chỉ có trạng thái ARIA.

### 7.2. Bản sửa gọn, tránh thông báo lỗi lặp

Nếu chọn chiến lược `aria-describedby` tương thích rộng:

~~~html
<label for="phone-retry">Số điện thoại</label>
<p id="phone-hint">
  Nhập số bạn có thể nhận cuộc gọi.
</p>
<p id="phone-error">
  Số điện thoại thiếu chữ số. Hãy kiểm tra và nhập lại.
</p>

<input
  id="phone-retry"
  name="phone"
  type="tel"
  value="09123"
  aria-invalid="true"
  aria-describedby="phone-hint phone-error">
~~~

Khi server xác định trường hợp lệ ở lần gửi sau, nên **bỏ thông báo lỗi và `aria-invalid="true"`**, đồng thời cập nhật `aria-describedby` để chỉ còn ID hướng dẫn:

~~~html
<label for="phone-valid">Số điện thoại</label>
<p id="phone-valid-hint">Nhập số bạn có thể nhận cuộc gọi.</p>
<input
  id="phone-valid"
  name="phone"
  type="tel"
  value="0912345678"
  aria-describedby="phone-valid-hint">
~~~

Không giữ một `aria-describedby` trỏ đến lỗi cũ đã bị xóa khỏi trang, cũng không để `aria-invalid="true"` khi server đã chấp nhận dữ liệu.

### 7.3. `aria-errormessage` cần lỗi thực

Trong mô hình WAI-ARIA, `aria-errormessage` chỉ nên được sử dụng để nhận diện lỗi khi trường đang ở trạng thái `aria-invalid="true"`; phần tử lỗi cần được hiển thị khi có lỗi. Đừng đặt một thông báo lỗi cố định trên mọi field ngay từ đầu:

~~~html
<!-- Không tốt: chưa có lỗi nhưng đã khai báo trạng thái lỗi -->
<input
  id="new-account"
  aria-invalid="true"
  aria-errormessage="account-error">
<p id="account-error">Trường này không hợp lệ.</p>
~~~

Tốt hơn: ban đầu chỉ có label và hướng dẫn; khi validation thất bại, render trạng thái lỗi và nội dung đúng với giá trị người dùng đã nhập.

### 7.4. Không lạm dụng role alert

Một thông báo server-rendered **đã nằm trong HTML khi tải trang** không bảo đảm được công bố như một thay đổi động chỉ vì có `role="alert"`. Với phản hồi reload, dùng:

- Tiêu đề trang rõ “Có lỗi cần sửa”.
- Vùng tổng hợp lỗi ở gần đầu nội dung.
- Liên kết tới các trường cần sửa.
- Lỗi bằng văn bản cạnh từng control.
- `aria-describedby` hoặc `aria-errormessage` liên kết lỗi.

Khi lỗi xuất hiện **sau tương tác không tải lại trang** bằng JavaScript, có thể đặt vùng `aria-live="polite"` hoặc `role="alert"` đúng ngữ cảnh và cập nhật nội dung. Tuy nhiên, tránh phát cùng một lỗi qua **nhiều cơ chế cùng lúc** khiến người dùng nghe lặp.

### 7.5. Đừng để `aria-describedby` thay validation

~~~html
<label for="min-amount">Số lượng</label>
<p id="amount-hint">Chọn từ 1 đến 20.</p>
<input
  id="min-amount"
  name="amount"
  type="number"
  min="1"
  max="20"
  aria-describedby="amount-hint">
~~~

Hướng dẫn nói giới hạn; `min`/`max` hỗ trợ ràng buộc native; server vẫn phải xác nhận yêu cầu thực. ARIA **không làm các số ngoài khoảng trở thành không thể nhập** và không bảo vệ backend khỏi request bị sửa.

## 8. Khi nào dùng `aria-description` và `aria-details`?

`aria-describedby` là cách phổ biến để tạo mô tả từ **nội dung đã có trong DOM**. Nhưng ARIA còn có các cơ chế khác với mục đích gần nhau.

### 8.1. `aria-description`: cung cấp chuỗi mô tả trực tiếp

~~~html
<button
  type="button"
  aria-description="Bản nháp có thể khôi phục trong 30 ngày.">
  Chuyển vào thùng rác
</button>
~~~

`aria-description` chứa **văn bản mô tả trực tiếp**, không phải danh sách ID. Nó phù hợp khi không có phần tử mô tả riêng để tham chiếu và khi sử dụng có hỗ trợ. Tuy nhiên:

- Nó **không tạo tên**; tên nút ở đây vẫn là “Chuyển vào thùng rác”.
- Văn bản trong thuộc tính **không tự xuất hiện** trên màn hình.
- `aria-describedby` thường nên được ưu tiên khi đã có văn bản hiển thị trong DOM.
- Mức hỗ trợ của `aria-description` ở các môi trường cũ có thể khác nhau; kiểm tra browser và công nghệ hỗ trợ mục tiêu.
- Khi cả `aria-describedby` và `aria-description` đều cung cấp mô tả, **`aria-describedby` có độ ưu tiên cao hơn** trong thuật toán tính accessible description.

Ví dụ ưu tiên văn bản hiển thị:

~~~html
<button type="button" aria-describedby="restore-window">
  Chuyển vào thùng rác
</button>
<p id="restore-window">
  Bạn có thể khôi phục bản nháp trong 30 ngày.
</p>
~~~

### 8.2. `aria-details`: liên kết tới nội dung chi tiết có cấu trúc

Với một mô tả dài chứa bảng, tiêu đề, danh sách hoặc liên kết, **không nên** ép tất cả thành một chuỗi description.

~~~html
<label for="income">Thu nhập hằng tháng</label>
<p id="income-short-hint">
  Nhập số tiền trước thuế, tính bằng đồng.
</p>

<input
  id="income"
  name="monthly_income"
  inputmode="numeric"
  aria-describedby="income-short-hint"
  aria-details="income-details">

<section id="income-details">
  <h2>Giải thích cách tính</h2>
  <p>
    Hãy cộng thu nhập từ những nguồn mà biểu mẫu yêu cầu.
  </p>
  <ul>
    <li>Tiền lương trước thuế.</li>
    <li>Khoản phụ cấp thuộc phạm vi khai báo.</li>
  </ul>
  <p>
    <a href="/huong-dan-thu-nhap">
      Đọc hướng dẫn đầy đủ
    </a>
  </p>
</section>
~~~

`aria-describedby` liên kết một **mô tả ngắn dạng text**. `aria-details` tạo quan hệ tới **nội dung chi tiết có cấu trúc** để công nghệ hỗ trợ phù hợp có thể khám phá theo cách khác. Mức hỗ trợ thực tế của `aria-details` không đồng nhất; **liên kết và nội dung chi tiết vẫn phải đọc được trong HTML thông thường**.

**Không coi `aria-details` là giải pháp để che nội dung cần thiết khỏi người nhìn màn hình**. Đặt nội dung ở vị trí dễ tìm, dùng tiêu đề và link đúng nghĩa.

### 8.3. Bảng chọn cơ chế

| Nhu cầu | Nên dùng | Không nên nhầm |
| --- | --- | --- |
| Đặt tên cho input native | `<label>` | Không dùng `aria-describedby` làm tên. |
| Đặt tên từ văn bản khác | `aria-labelledby` nếu phù hợp | Nó tạo **name**, không phải description. |
| Tên không có nội dung hiện hữu | `aria-label` khi thật sự cần | Có thể gây lệch so với nhãn nhìn thấy. |
| Thêm hướng dẫn từ đoạn văn hiển thị | `aria-describedby` | Đầu ra là chuỗi mô tả. |
| Thêm mô tả trực tiếp không có node tham chiếu | `aria-description` | Không tự hiển thị trên màn hình. |
| Liên kết đến nội dung dài có cấu trúc | `aria-details` và nội dung/đường dẫn đọc được | Không thay thế một tài liệu HTML dễ duyệt. |
| Liên kết thông báo lỗi khi invalid | `aria-errormessage` + `aria-invalid` | Không tự sinh lỗi; cần kiểm tra hỗ trợ. |
| Công bố thay đổi động | `aria-live` hoặc `role="alert"` tùy tình huống | Không tự tạo mối quan hệ tên/mô tả. |

## 9. Ví dụ HTML hoàn chỉnh: đăng ký nhận tài liệu với hướng dẫn và mô tả rõ ràng

Mục tiêu của ví dụ:

1. Nội dung nằm trong HTML nguồn, không cần JS để sinh nhãn hay mô tả.
2. Trường tên, email và lựa chọn định dạng có **accessible name** rõ.
3. Hướng dẫn định dạng có `aria-describedby` riêng, không nhét vào tên.
4. Nhóm lựa chọn dùng `<fieldset>`/`<legend>`; trường tải lên tùy chọn có hướng dẫn.
5. Nút submit thật và `<form method="post">` hoạt động nếu có backend.
6. Khi CSS hoặc JavaScript không tải, người dùng vẫn đọc được quy định và gửi form.

**Giả định:** `/dang-ky/tai-lieu` là route minh họa. Backend phải triển khai kiểm tra, quyền xử lý và trang phản hồi; HTML không tự bảo đảm đăng ký đã được lưu.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận tài liệu HTML</title>
    <link rel="stylesheet" href="/assets/forms.css">
  </head>

  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">Bài học HTML</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Đăng ký nhận tài liệu</h1>

      <p>
        Các trường có chữ “bắt buộc” cần được điền.
        Hãy đọc hướng dẫn ngay bên cạnh từng trường.
      </p>

      <form action="/dang-ky/tai-lieu"
            method="post"
            enctype="multipart/form-data">

        <div>
          <label for="student-name">
            Họ và tên (bắt buộc)
          </label>
          <p id="student-name-help">
            Dùng tên bạn muốn hiển thị trên biên nhận.
          </p>
          <input
            id="student-name"
            name="full_name"
            type="text"
            autocomplete="name"
            required
            aria-describedby="student-name-help">
        </div>

        <div>
          <label for="student-email">
            Email nhận tài liệu (bắt buộc)
          </label>
          <p id="student-email-help">
            Nhập hộp thư bạn có thể mở; ví dụ ten@example.org.
          </p>
          <input
            id="student-email"
            name="email"
            type="email"
            autocomplete="email"
            required
            aria-describedby="student-email-help">
        </div>

        <fieldset aria-describedby="format-group-help">
          <legend>Định dạng tài liệu mong muốn</legend>
          <p id="format-group-help">
            HTML đọc trực tuyến; PDF phù hợp tải về và in.
          </p>

          <label>
            <input
              type="radio"
              name="format"
              value="html"
              checked>
            HTML
          </label>

          <label>
            <input
              type="radio"
              name="format"
              value="pdf">
            PDF
          </label>
        </fieldset>

        <div>
          <label for="attachment">
            Tệp ghi chú cá nhân (không bắt buộc)
          </label>
          <p id="attachment-help">
            Chỉ PDF hoặc PNG, một tệp tối đa 5 MiB.
            Không gửi dữ liệu bí mật không cần thiết.
          </p>
          <input
            id="attachment"
            name="attachment"
            type="file"
            accept=".pdf,application/pdf,.png,image/png"
            aria-describedby="attachment-help">
        </div>

        <button type="submit">
          Gửi đăng ký
        </button>
      </form>

      <section aria-labelledby="help-title">
        <h2 id="help-title">Nếu cần trợ giúp</h2>
        <p>
          Bạn có thể
          <a href="/huong-dan/dang-ky">
            đọc hướng dẫn đăng ký
          </a>
          hoặc liên hệ qua kênh hỗ trợ được công bố.
        </p>
      </section>
    </main>

    <footer>
      <p>Ví dụ học ARIA trong HTML.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Tách rõ tên và mô tả ở từng trường

| Điều khiển | Tên truy cập kỳ vọng | Mô tả kỳ vọng |
| --- | --- | --- |
| Họ và tên | “Họ và tên (bắt buộc)” | “Dùng tên bạn muốn hiển thị trên biên nhận.” |
| Email | “Email nhận tài liệu (bắt buộc)” | “Nhập hộp thư bạn có thể mở; ví dụ ten@example.org.” |
| Nhóm định dạng | “Định dạng tài liệu mong muốn” | “HTML đọc trực tuyến; PDF phù hợp tải về và in.” |
| Radio HTML | “HTML” | Không có mô tả riêng; thuộc nhóm có legend. |
| Radio PDF | “PDF” | Không có mô tả riêng; thuộc nhóm có legend. |
| Tệp ghi chú | “Tệp ghi chú cá nhân (không bắt buộc)” | Quy định định dạng, dung lượng và dữ liệu nhạy cảm. |
| Nút gửi | “Gửi đăng ký” | Không cần thêm mô tả nếu bản thân tên đã rõ. |

Thông tin trong bảng là **kỳ vọng thiết kế**, không phải báo cáo đo trực tiếp; mức công bố của nhóm `<fieldset>` có thể khác tùy browser/screen reader. Phải kiểm thử thực.

### 9.2. CSS tăng khả năng đọc mà không thay ngữ nghĩa

~~~css
body {
  max-width: 72rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

main {
  max-width: 44rem;
}

form > div,
fieldset {
  margin-block: 1rem;
}

label {
  display: block;
  font-weight: 600;
}

input,
button {
  font: inherit;
  max-width: 100%;
}

a:focus-visible,
button:focus-visible,
input:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

fieldset label {
  display: block;
  font-weight: 400;
}
~~~

Khi CSS lỗi, HTML vẫn có label, hướng dẫn, fieldset, legend, nút gửi và liên kết. **Không tạo nội dung hướng dẫn duy nhất bằng CSS `::before` hoặc `::after`** rồi mong `aria-describedby` tự tìm ra văn bản chưa tồn tại trong DOM.

### 9.3. Trình duyệt phân tích HTML và tạo quan hệ thế nào?

Sơ đồ:

~~~text
HTML nguồn được tải
       │
       ▼
Trình duyệt tạo DOM
       │
       ├── <label for="student-email">
       ├── <p id="student-email-help">
       └── <input id="student-email"
                  aria-describedby="student-email-help">
                               │
                               ▼
                Tính role, name, description
                               │
                ┌──────────────┴──────────────┐
                ▼                             ▼
          Name từ label             Description từ p
                │                             │
                └──────────────┬──────────────┘
                               ▼
                     Accessibility Tree
                               │
                               ▼
                API hỗ trợ của hệ điều hành
                               │
                               ▼
                Trình đọc màn hình/AT
~~~

Đây là mô hình khái niệm: chi tiết tree và mapping tùy trình duyệt/OS. Nếu CSS không tải, phần **name/description từ HTML** vẫn có cơ hội được tính. Nếu JavaScript không tải, các quan hệ khai báo vẫn tồn tại và form vẫn gửi theo cơ chế native.

## 10. Công bố thay đổi theo thời gian: khi nào cần JavaScript?

`aria-describedby` liên kết đến một node trong DOM. Nếu node đó đổi văn bản, nội dung **description tính lại có thể thay đổi**. Nhưng **không có nghĩa trình đọc màn hình luôn tự thông báo mọi thay đổi trong một đoạn đã tham chiếu**.

### 10.1. Không dùng mô tả tĩnh để thay live notification

Ví dụ mô tả tĩnh:

~~~html
<label for="username">Tên người dùng</label>
<p id="username-help">
  Chỉ dùng chữ cái, chữ số và dấu gạch dưới.
</p>
<input
  id="username"
  name="username"
  aria-describedby="username-help">
~~~

Nếu ứng dụng kiểm tra tên người dùng qua mạng và nội dung “Tên này đã được dùng” xuất hiện **sau khi focus vẫn ở trường**, chỉ sửa `textContent` trên đoạn mô tả **chưa chắc tạo một thông báo đáng chú ý ngay**.

Có thể cân nhắc một vùng thông báo riêng hoặc live region với mức ưu tiên phù hợp khi cần:

~~~html
<label for="user-handle">Tên người dùng</label>
<p id="user-handle-help">
  Chỉ dùng chữ cái, chữ số và dấu gạch dưới.
</p>
<input
  id="user-handle"
  name="username"
  aria-describedby="user-handle-help">

<p id="check-status" role="status"></p>
~~~

Nếu ứng dụng có JavaScript:

~~~js
const status = document.getElementById("check-status");
const input = document.getElementById("user-handle");

// Ví dụ giả lập kết quả; không có gọi mạng.
function showAvailability(available) {
  status.textContent = available
    ? "Tên này có thể sử dụng."
    : "Tên này đã được dùng. Hãy thử tên khác.";

  if (available) {
    input.removeAttribute("aria-invalid");
  } else {
    input.setAttribute("aria-invalid", "true");
  }
}
~~~

`role="status"` tạo vùng công bố lịch sự (*polite*) khi thông tin đổi, nhưng **không tự gọi hàm**; ví dụ chỉ minh họa thao tác cập nhật, không phải dịch vụ kiểm tra tên thực. Thay đổi liên tục theo từng phím có thể gây nhiều thông báo và khó dùng; cân nhắc kiểm tra khi người dùng dừng nhập hoặc rời trường.

Nếu lỗi là thông báo có thể tồn tại khi quay lại trường, ngoài live region còn nên tạo **quan hệ tĩnh** tới lỗi đã hiển thị (bằng `aria-describedby` hoặc `aria-errormessage` theo chiến lược chọn).

### 10.2. Khi trường được sửa hợp lệ

Nếu đã công bố lỗi, khi server/client xác nhận hợp lệ:

1. Cập nhật nội dung hoặc bỏ vùng lỗi cũ đúng cách.
2. Đặt lại `aria-invalid`.
3. Điều chỉnh `aria-describedby` nếu trước đó có tham chiếu lỗi.
4. Không phá nhãn gốc `<label>`.
5. Không tự thay focus sang vị trí bất ngờ khi người dùng đang gõ.

### 10.3. Không dùng `aria-live` thay `aria-describedby`

| Câu hỏi | `aria-describedby` | `aria-live` / `role="status"` |
| --- | --- | --- |
| Nội dung này mô tả **một control cụ thể**? | Có thể liên kết trực tiếp. | Không tự đặt description cho control. |
| Nội dung vừa đổi và cần thông báo chủ động? | Không bảo đảm tự thông báo. | Có thể hỗ trợ công bố thay đổi. |
| Cần có tên cho control? | Không. | Không. |
| Có tự chạy JS? | Không. | Không. |
| Nội dung không cần đổi? | Rất phù hợp. | Có thể không cần live region. |

**Không thêm live region vào mọi dòng hướng dẫn**. Nội dung tĩnh đã được liên kết bằng `aria-describedby` thường đủ cho mục đích hướng dẫn khi focus; live announcements chỉ cần cho các thay đổi thực sự quan trọng.

## 11. Kiểm tra bằng DevTools và công nghệ hỗ trợ

### 11.1. Bắt đầu từ cấu trúc DOM

Trong Chrome/Firefox/Edge/Safari, mở Developer Tools, chọn input cần kiểm tra. Hãy xem:

1. `<label for>` có trỏ đúng `id` của input?
2. `aria-describedby` có chứa **ID thật của phần tử mô tả**?
3. Có khoảng trắng giữa các ID, không có dấu phẩy?
4. Có ID trùng trong cây không?
5. Phần tử mô tả có chứa văn bản **đúng, cập nhật, không quá dài**?
6. Có bị tham chiếu nhầm qua một Shadow DOM khác không?

### 11.2. Đọc Accessible Name và Description trong Inspector

Tùy trình duyệt, vùng **Accessibility**, **Computed accessibility properties** hoặc Accessibility Tree có thể cung cấp:

~~~text
Role:        textbox
Name:        Email nhận kết quả
Description: Nhập email bạn có thể nhận thư.
Required:    true
Invalid:     false
~~~

Đây là ví dụ kết quả **kỳ vọng**, không phải ảnh chụp một trình duyệt cụ thể. Tên và mô tả do trình duyệt tính ra mới là bằng chứng quan trọng; **nhìn thấy attribute trong Elements chưa chứng minh API truy cập được giá trị mong muốn**.

Nếu mô tả không có:

- Kiểm tra ID tham chiếu, chính tả và thứ tự.
- Kiểm tra element tồn tại trong DOM hiện tại.
- Kiểm tra ranh giới Shadow DOM.
- Kiểm tra việc dùng một nguồn description khác theo thứ tự ưu tiên.
- Kiểm tra trình duyệt/AT thực tế và dữ liệu có bị cập nhật sau khi render không.

### 11.3. Console để chẩn đoán cấu trúc, không phải thay Accessibility Inspector

~~~js
const email = document.getElementById("student-email");

console.log("Label:", Array.from(email?.labels || [])
  .map(label => label.textContent.trim()));

const ids = (email?.getAttribute("aria-describedby") || "")
  .trim().split(/\s+/).filter(Boolean);

const descriptions = ids.map(id => {
  const node = document.getElementById(id);
  return {
    id,
    found: Boolean(node),
    text: node?.textContent.trim() || ""
  };
});

console.table(descriptions);
~~~

Lệnh trên chỉ giúp tìm **các node theo ID trong document thông thường**. Nó **không triển khai chính xác thuật toán accessible description**; ví dụ nó không xử lý đầy đủ text alternative, trạng thái ẩn, phần tử lồng, nội dung thay thế hình ảnh và mọi API phản chiếu ARIA.

Với input trong **open shadow root**, `document.getElementById()` không tự đi vào shadow tree. Cần tìm từ đúng root:

~~~js
const host = document.getElementById("component-host");
const root = host?.shadowRoot;

const field = root?.getElementById("component-input");
const hintId = field?.getAttribute("aria-describedby");

console.log("Description node:",
  hintId ? root.getElementById(hintId) : null);
~~~

Ví dụ này chỉ xử lý **một ID** để đơn giản; trường có nhiều ID cần tách và duyệt tương ứng trong root.

### 11.4. Dùng bàn phím và trình đọc màn hình

Quy trình kiểm thử thực tế:

1. Dùng **Tab** chuyển từ nút/trường trước đến input.
2. Nghe tên control; có phản ánh đúng văn bản label trên màn hình?
3. Nghe/tra cứu mô tả; có hướng dẫn cần thiết không?
4. Đi tới trường tiếp theo rồi quay lại bằng **Shift+Tab**; tên và mô tả còn đúng?
5. Thử nhập dữ liệu và gửi; lỗi có hiển thị bằng văn bản và được liên kết với trường?
6. Với công nghệ hỗ trợ, thử duyệt **danh sách biểu mẫu** hoặc chế độ forms navigation để xem mô tả có dễ truy cập không?
7. Thử ở trình duyệt và tổ hợp AT khác nếu có điều kiện; ghi rõ sự khác biệt thay vì hứa một thông báo cố định.

### 11.5. Kiểm tra CSS/JS bị chặn

- **Không CSS:** label, đoạn hướng dẫn, mô tả lỗi và nút gửi vẫn là nội dung HTML; không dùng màu hoặc pseudo-element làm kênh duy nhất.
- **Không JavaScript:** các quan hệ label/ID/ARIA vẫn tồn tại; biểu mẫu native gửi theo `action`/`method` nếu backend có route phù hợp.
- **Mạng chậm:** nội dung hướng dẫn xuất hiện trong HTML từ đầu; không yêu cầu tải JS mới hiển thị tên/mô tả.
- **Server từ chối:** phản hồi có tiêu đề, giải thích lỗi, giữ giá trị hợp lệ và liên kết lỗi đúng trường.

Một trang không JavaScript nhưng backend chưa triển khai `action` vẫn **có thể gửi HTTP request**, nhưng không tự có chức năng lưu/xác nhận kết quả; đừng nhầm khả năng gửi form với hoàn tất nghiệp vụ.

## 12. Các lỗi thường gặp và cách sửa

### Lỗi 1 — Chỉ có `aria-describedby`, không có tên

Mô tả không phải tên. Thêm `<label>` thật hoặc tên hợp lệ theo vai trò trước khi bổ sung mô tả.

### Lỗi 2 — Gắn hướng dẫn vào `aria-labelledby`

Thông tin hướng dẫn bị gộp thành **name** dài. Giữ `aria-labelledby` cho tên ngắn, `aria-describedby` cho mô tả.

### Lỗi 3 — Dùng `placeholder` thay label

Placeholder có thể biến mất khi nhập; không thay nhãn bền vững. Đặt `<label>` hiển thị.

### Lỗi 4 — Không có phần tử mang ID được tham chiếu

`aria-describedby="hint"` nhưng chỉ có `id="help"` thì quan hệ hỏng. Dùng đúng ID, kiểm tra DOM sau khi render.

### Lỗi 5 — Phân tách ID bằng dấu phẩy

`aria-describedby="rule-a,rule-b"` không phải hai ID. Dùng `aria-describedby="rule-a rule-b"`.

### Lỗi 6 — ID trùng

Các phần tử mô tả dùng cùng ID có thể khiến trình duyệt chọn sai. Giữ ID duy nhất trong cây phù hợp.

### Lỗi 7 — Tham chiếu qua Shadow DOM không đúng cách

Label hoặc `aria-describedby` ở light DOM không tự tìm được ID nằm trong shadow tree. Đặt quan hệ trong cùng cây hoặc thiết kế API component phù hợp.

### Lỗi 8 — Mô tả chỉ có icon hoặc màu

Một dấu “!” đỏ không đủ ý nghĩa. Viết văn bản cụ thể, chỉ rõ giới hạn hay cách sửa.

### Lỗi 9 — Mô tả lặp nguyên văn label

Người dùng có thể nghe lặp “Email, Email” mà không thêm thông tin. Nếu không cần mô tả bổ sung, bỏ thuộc tính.

### Lỗi 10 — Gắn cả một trang dài vào description

Accessible description được làm phẳng thành text; tiêu đề và link có thể mất tính duyệt tương tác. Dùng phần nội dung đọc được, `aria-details`/liên kết khi thích hợp.

### Lỗi 11 — Chỉ hướng dẫn người dùng công nghệ hỗ trợ

Một đoạn `hidden` được tham chiếu vẫn có thể tham gia description, nhưng hướng dẫn thiết yếu nên có **bản hiển thị** cho mọi người.

### Lỗi 12 — Có lỗi server nhưng không đổi `aria-invalid`

`aria-describedby` không tự đánh dấu trường sai. Dùng `aria-invalid="true"` khi thực sự lỗi, đồng thời hiển thị thông báo cụ thể.

### Lỗi 13 — Lỗi được liên kết bằng hai cơ chế, dẫn đến đọc lặp

Nếu dùng cả `aria-describedby` và `aria-errormessage` trỏ đến cùng lỗi, hãy kiểm tra công bố; không gộp thêm `role="alert"` một cách máy móc.

### Lỗi 14 — Lỗi đã sửa nhưng trạng thái vẫn là invalid

Khi dữ liệu hợp lệ trở lại, xóa/điều chỉnh trạng thái và tham chiếu lỗi cũ, giữ lại nhãn và mô tả hướng dẫn.

### Lỗi 15 — Mong `aria-live` tự cập nhật nội dung

ARIA không tạo JS. Vùng live chỉ có ích khi nội dung thực sự thay đổi theo cơ chế trang; không dùng thay label/description.

### Lỗi 16 — Thấy mô tả trong Elements nên coi như đã đạt

Cần kiểm tra **Computed Accessibility Tree**, bàn phím và AT; thuộc tính có trong DOM nhưng ID sai có thể không tạo description.

### Lỗi 17 — Dùng `aria-label` khác hẳn nhãn nhìn thấy

Có thể gây bất nhất với người điều khiển bằng giọng nói. Ưu tiên tên chứa văn bản nhãn hiển thị, theo WCAG Label in Name khi áp dụng.

### Lỗi 18 — Chèn dữ liệu người dùng trực tiếp vào vùng mô tả bằng `innerHTML`

Nếu mô tả nhận dữ liệu không tin cậy, dùng text node/`textContent` hoặc escape đầu ra của server phù hợp để tránh XSS.

## 13. Checklist kiểm thử tên và mô tả trong biểu mẫu

| Câu hỏi cần kiểm tra | Đáp án/tiêu chí mong muốn |
| --- | --- |
| Input có tên truy cập đúng mục đích? | Có, ưu tiên từ label hiển thị/native. |
| Mô tả cung cấp thông tin khác tên? | Có, chỉ những điều cần bổ sung. |
| `aria-describedby` trỏ đúng ID? | Có, không thiếu, không nhầm, không trùng ID. |
| Thứ tự của nhiều ID có hợp lý? | Có, hướng dẫn chính trước, phần phụ sau. |
| Mô tả có quá dài/khó duyệt? | Không; nếu dài dùng nội dung bình thường/`aria-details`. |
| Nội dung quan trọng có nhìn thấy được? | Có, không chỉ ẩn để AT đọc. |
| Nhãn và mô tả có cùng cây DOM phù hợp? | Có; không giả định ID đi qua Shadow DOM. |
| Accessible Name và Description trong Inspector đúng? | Có, đọc được như dự kiến. |
| Thử Tab/Shift+Tab có rõ đang ở trường nào? | Có, focus và nhãn đúng. |
| Khi server báo lỗi, trường có lỗi được đánh dấu đúng? | Có, thông báo cụ thể, không chỉ màu. |
| Có nguy cơ đọc lỗi lặp do nhiều thuộc tính ARIA? | Đã kiểm tra, chọn một chiến lược phù hợp. |
| Khi lỗi được sửa, trạng thái có trở về hợp lệ? | Có, không giữ tham chiếu lỗi cũ. |
| Khi CSS/JS không tải, hướng dẫn còn dùng được? | Có, HTML và backend bảo đảm luồng cốt lõi. |
| Trường tải tệp hoặc dữ liệu nhạy cảm có hướng dẫn rõ? | Có, giới hạn hiển thị và xác thực server. |
| Đã kiểm tra với ít nhất một công nghệ hỗ trợ thực? | Có nếu có môi trường; ghi rõ kết quả và giới hạn. |

### Liên hệ WCAG

| Tiêu chí | Nội dung liên quan | Bằng chứng nên thu thập |
| --- | --- | --- |
| **1.3.1 Info and Relationships (A)** | Quan hệ label/mô tả thể hiện bằng cấu trúc có thể nhận diện. | Quan hệ đúng trong Accessibility Tree. |
| **2.4.6 Headings and Labels (AA)** | Nhãn mô tả chủ đề hoặc mục đích. | Label không mơ hồ hoặc lặp sai. |
| **2.5.3 Label in Name (A)** | Tên truy cập chứa chữ nhãn hiển thị khi áp dụng. | So tên trong Inspector với chữ nhìn thấy. |
| **3.3.1 Error Identification (A)** | Lỗi được mô tả bằng chữ. | Phản hồi backend chỉ rõ trường và lỗi. |
| **3.3.2 Labels or Instructions (A)** | Có nhãn/hướng dẫn khi cần nhập. | Label và hướng dẫn hiển thị, liên kết phù hợp. |
| **4.1.2 Name, Role, Value (A)** | Điều khiển có tên/role/trạng thái đúng. | Kiểm tra Accessibility Tree và thao tác. |

`aria-describedby` có thể hỗ trợ việc đáp ứng các yêu cầu này, nhưng **một thuộc tính không tự chứng minh toàn bộ trang đạt WCAG**. Kết luận phải dựa trên chức năng và trải nghiệm thực.

## 14. Thực hành

### Bài 1 — Tách tên và mô tả

Cho:

~~~html
<label for="code-a">Mã đăng ký</label>
<p id="code-a-help">Gồm 8 chữ số, không có dấu cách.</p>
<input id="code-a" name="code" type="text">
~~~

Hãy thêm đúng thuộc tính cần thiết để input có description từ đoạn hướng dẫn. Nêu accessible name/description kỳ vọng. Không thêm `aria-label` nếu label đã đúng.

### Bài 2 — Phát hiện lỗi dùng `aria-labelledby` thay mô tả

Cho:

~~~html
<label id="email-b-label" for="email-b">Email liên hệ</label>
<p id="email-b-help">Dùng địa chỉ đang nhận thư.</p>
<input
  id="email-b"
  name="email"
  aria-labelledby="email-b-label email-b-help">
~~~

Hãy sửa để name chỉ là “Email liên hệ” và description là hướng dẫn. Vì sao cách cũ làm tên quá dài?

### Bài 3 — Nhiều ID và thứ tự

Cho hai mô tả:

~~~html
<p id="format-c">Nhập dạng DD/MM/YYYY.</p>
<p id="example-c">Ví dụ: 17/12/2026.</p>
~~~

Viết một `<label>` và `<input>` cho “Ngày nộp”, liên kết cả hai đoạn mô tả theo thứ tự quy tắc rồi ví dụ. Giải thích tại sao dùng dấu cách, không dùng dấu phẩy.

### Bài 4 — ID sai và trùng

Đoạn sau có những vấn đề gì?

~~~html
<label for="phone-d">Số điện thoại</label>
<p id="help-d">Không thêm khoảng trắng.</p>
<p id="help-d">Chỉ nhập số.</p>
<input
  id="phone-d"
  name="phone"
  aria-describedby="phone-help">
~~~

Hãy sửa để mỗi mô tả có một ID duy nhất, input tham chiếu được cả hai và không bị lặp vô ích.

### Bài 5 — Sửa lỗi sau khi server kiểm tra

Backend nhận mã bưu chính `12` nhưng yêu cầu **sáu chữ số**. Viết phản hồi HTML có:

1. Label “Mã bưu chính”.
2. Hướng dẫn định dạng sáu chữ số được hiển thị.
3. Lỗi bằng văn bản “Mã chỉ có hai chữ số; cần đủ sáu chữ số”.
4. `aria-invalid="true"` trên input.
5. `aria-describedby` trỏ đến hướng dẫn và lỗi (theo chiến lược mô tả đơn giản).
6. `value="12"` để người dùng nhận ra dữ liệu đã nhập.
7. Nút gửi lại hoạt động không JS khi server có route.

Khi người dùng sửa hợp lệ, server phải thay đổi những gì trong markup?

### Bài 6 — Dữ liệu ẩn và mô tả dài

Một nút “Xóa bản nháp” tham chiếu một `<p hidden>` với lời giải thích 30 ngày. Hãy trả lời:

- Mô tả có thể được tính từ nội dung ẩn không?
- Điều đó có bảo đảm người nhìn màn hình đọc được lời giải thích không?
- Nếu phần mô tả dài tới năm đoạn và có ba liên kết, nên tổ chức HTML ra sao?

### Bài 7 — `aria-description`, `aria-describedby` và `aria-details`

Chọn cơ chế cho từng trường hợp:

1. Một dòng hướng dẫn đã hiển thị bên dưới input.
2. Chuỗi mô tả ngắn không có node hiện hữu, nhưng có lý do hợp lý để không hiển thị.
3. Một vùng hướng dẫn nhiều tiêu đề, bảng và link.
4. Một thông báo lỗi gắn với trường đang invalid.
5. Một thông báo kết quả tìm kiếm xuất hiện động không tải lại trang.

Giải thích vì sao các cơ chế trên không tự thay thế accessible name.

### Bài 8 — Kiểm thử trong DevTools

Dùng ví dụ mục 9:

1. Tìm input email trong Elements.
2. Kiểm tra `<label>` và `aria-describedby`.
3. Đọc name/description/required trong Accessibility Inspector.
4. Dùng Tab tới trường, thử đọc mô tả bằng công nghệ hỗ trợ nếu có.
5. Tắt CSS và JavaScript, tải lại; kiểm tra hướng dẫn vẫn hiển thị.
6. Cố ý tạo lỗi server, xác nhận lỗi được liên kết đúng trường và dữ liệu hợp lệ khác không mất.
7. Ghi rõ trình duyệt và giới hạn thử nghiệm.

### Bài 9 — Bài sửa sai tổng hợp

Cho:

~~~html
<form action="/gui" method="post">
  <p id="name-hint">Nhập tên bạn thường sử dụng.</p>
  <input
    name="name"
    placeholder="Họ tên"
    aria-describedby="missing-hint">

  <label for="email-x">Email</label>
  <input
    id="email-x"
    name="email"
    aria-label="Số điện thoại"
    aria-describedby="email-x">

  <button type="submit" aria-describedby="name-hint">
    Gửi
  </button>
</form>
~~~

Hãy chỉ ra tối thiểu **bốn** vấn đề về tên, mô tả và tham chiếu. Viết form thay thế có nhãn, hướng dẫn riêng và nút gửi đúng nghĩa, giữ action/method.

## 15. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý và lời giải tham khảo</summary>

**Bài 1:**

~~~html
<label for="code-a">Mã đăng ký</label>
<p id="code-a-help">Gồm 8 chữ số, không có dấu cách.</p>
<input
  id="code-a"
  name="code"
  type="text"
  aria-describedby="code-a-help">
~~~

Kỳ vọng name “Mã đăng ký”; description “Gồm 8 chữ số, không có dấu cách.”.

**Bài 2:**

~~~html
<label for="email-b">Email liên hệ</label>
<p id="email-b-help">Dùng địa chỉ đang nhận thư.</p>
<input
  id="email-b"
  name="email"
  type="email"
  aria-describedby="email-b-help">
~~~

Không cần `aria-labelledby` vì label native đã cung cấp tên. Cách cũ đưa cả hướng dẫn vào name.

**Bài 3:**

~~~html
<label for="date-c">Ngày nộp</label>
<p id="format-c">Nhập dạng DD/MM/YYYY.</p>
<p id="example-c">Ví dụ: 17/12/2026.</p>
<input
  id="date-c"
  name="submission_date"
  type="text"
  aria-describedby="format-c example-c">
~~~

Tên “Ngày nộp”; description gồm định dạng trước, ví dụ sau. Hai ID ngăn bằng khoảng trắng.

**Bài 4:** `help-d` trùng, trong khi `phone-help` không tồn tại. Đặt ID `phone-rule-a` và `phone-rule-b` cho hai đoạn; input dùng `aria-describedby="phone-rule-a phone-rule-b"`. Nếu các đoạn cùng truyền một ý, có thể gộp thành một hướng dẫn ngắn.

**Bài 5 — Gợi ý HTML:**

~~~html
<form action="/kiem-tra-ma" method="post">
  <label for="postal-e">Mã bưu chính</label>
  <p id="postal-e-hint">
    Mã gồm sáu chữ số.
  </p>
  <p id="postal-e-error">
    Mã chỉ có hai chữ số; cần đủ sáu chữ số.
  </p>
  <input
    id="postal-e"
    name="postal_code"
    inputmode="numeric"
    pattern="[0-9]{6}"
    value="12"
    aria-invalid="true"
    aria-describedby="postal-e-hint postal-e-error"
    required>
  <button type="submit">Kiểm tra lại</button>
</form>
~~~

Nếu muốn form gửi lên server ngay để minh họa lỗi server, cần cân nhắc constraint validation native có thể chặn giá trị “12”; có thể thêm `novalidate` vào form trong bài thử nghiệm, **không được bỏ validation server**. Khi server xác nhận hợp lệ, xóa lỗi, bỏ `aria-invalid="true"` và tham chiếu lỗi, giữ hướng dẫn.

**Bài 6:** Nội dung ẩn được tham chiếu tường minh có thể tham gia accessible description. Nhưng người nhìn màn hình không thấy nó. Với nội dung dài và link, hiển thị một phần hướng dẫn ngắn cạnh nút, liên kết tới nội dung đầy đủ trong trang hoặc trang riêng; cân nhắc `aria-details` khi cần cấu trúc phức tạp.

**Bài 7:** (1) `aria-describedby`; (2) `aria-description` khi phù hợp và được hỗ trợ; (3) nội dung HTML có cấu trúc, có thể thêm `aria-details`; (4) `aria-invalid` và `aria-describedby` hoặc `aria-errormessage`; (5) `role="status"`/`aria-live` theo mức độ quan trọng. Tất cả các cơ chế ấy **không thay accessible name**.

**Bài 8:** Accessibility Inspector cho name từ label và description từ hướng dẫn; không thể chỉ dựa vào chuỗi thuộc tính trong Elements. Khi không CSS/JS, hướng dẫn vẫn có trong HTML. Với lỗi, cần có thông báo thật và kiểm tra tên/mô tả/trạng thái trong môi trường mục tiêu.

**Bài 9 — Một phương án:**

~~~html
<form action="/gui" method="post">
  <label for="person-name">Họ và tên</label>
  <p id="person-name-hint">Nhập tên bạn thường sử dụng.</p>
  <input
    id="person-name"
    name="name"
    type="text"
    aria-describedby="person-name-hint"
    required>

  <label for="person-email">Email</label>
  <p id="person-email-hint">
    Nhập địa chỉ có thể nhận thư, ví dụ ten@example.org.
  </p>
  <input
    id="person-email"
    name="email"
    type="email"
    aria-describedby="person-email-hint"
    required>

  <button type="submit">Gửi</button>
</form>
~~~

Form cũ thiếu label của trường tên, ID mô tả không tồn tại, input email có tên ARIA mâu thuẫn với chữ “Email”, tham chiếu mô tả trỏ vào chính input và nút gửi bị gắn mô tả không liên quan.

</details>

## Ghi nhớ

- **Accessible name** trả lời “điều khiển này là gì?”; **accessible description** cung cấp thông tin thêm, chẳng hạn định dạng, giới hạn hoặc hậu quả hành động.
- Ưu tiên **`<label>` native** cho input, nội dung văn bản cho nút/liên kết; `aria-labelledby` và `aria-label` là cơ chế đặt **tên**, không phải mô tả.
- `aria-describedby` trỏ tới **một hoặc nhiều ID cách nhau bằng dấu cách**. Trình duyệt tính nội dung các node thành chuỗi description theo thứ tự tham chiếu.
- **Mô tả không thay thế tên**. Không chỉ dùng `placeholder` hoặc `title` để truyền đạt yêu cầu quan trọng.
- Một phần tử **ẩn nhưng được tham chiếu tường minh** vẫn có thể tham gia description; tuy nhiên hướng dẫn quan trọng nên hiển thị cho **mọi người**.
- Với thông báo lỗi, dùng văn bản cụ thể và `aria-invalid="true"`; chọn `aria-describedby` hoặc `aria-errormessage` phù hợp và tránh phát lặp. Khi lỗi được sửa, bỏ trạng thái/tham chiếu lỗi cũ.
- `aria-description` cung cấp chuỗi mô tả trực tiếp; `aria-details` dành cho quan hệ nội dung chi tiết có cấu trúc; `aria-live` phục vụ thay đổi động. Chúng **không tự thay name**.
- Quan hệ IDREF thông thường không tự vượt ranh giới Shadow DOM. Luôn kiểm tra ID đúng phạm vi và mối quan hệ trong cây.
- **Không cần JavaScript** để HTML native có tên, mô tả và form submit, nhưng backend cần xử lý dữ liệu. CSS không nên chứa hướng dẫn duy nhất.
- Chỉ kết luận bài làm tốt sau khi kiểm tra **Accessibility Tree**, bàn phím, công nghệ hỗ trợ, màn hình nhỏ và phản hồi lỗi thật.

## Tài liệu tham khảo

- [W3C WAI-ARIA Authoring Practices — Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/)
- [W3C — Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/)
- [W3C — WAI-ARIA](https://www.w3.org/TR/wai-aria/)
- [W3C — HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/)
- [W3C WAI — Forms Tutorial: Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)
- [W3C WAI — Forms Tutorial: Labels](https://www.w3.org/WAI/tutorials/forms/labels/)
- [W3C WAI — Forms Tutorial: Validation](https://www.w3.org/WAI/tutorials/forms/validation/)
- [MDN — ARIA aria-describedby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-describedby)
- [MDN — ARIA aria-labelledby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-labelledby)
- [MDN — ARIA aria-description](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-description)
- [MDN — ARIA aria-errormessage](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-errormessage)
- [MDN — ARIA aria-details](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-details)
- [MDN — Glossary: Accessible description](https://developer.mozilla.org/en-US/docs/Glossary/Accessible_description)
- [WHATWG HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [W3C WCAG 2.2 — Labels or Instructions (3.3.2)](https://www.w3.org/TR/WCAG22/#labels-or-instructions)
- [W3C WCAG 2.2 — Name, Role, Value (4.1.2)](https://www.w3.org/TR/WCAG22/#name-role-value)
- [W3C WCAG 2.2 — Label in Name (2.5.3)](https://www.w3.org/TR/WCAG22/#label-in-name)


