# min, max, step và dữ liệu dạng số hoặc thời gian

Khi người dùng đăng ký một buổi học, trang có thể cần thu thập **số người tham gia**, **ngày tổ chức**, **giờ bắt đầu**, **tháng dự kiến** hoặc **mức ưu tiên**. Những trường này trông khác nhau nhưng cùng đặt ra câu hỏi: **giá trị nào được phép nhập và cách thể hiện ràng buộc đó bằng HTML?**

Ba thuộc tính `min`, `max` và `step` cung cấp một phần câu trả lời cho các điều khiển phù hợp:

- `min` quy định **giá trị tối thiểu** hoặc mốc bắt đầu.
- `max` quy định **giá trị tối đa** hoặc mốc kết thúc.
- `step` quy định **khoảng cách giữa các giá trị hợp lệ**, với ý nghĩa đơn vị phụ thuộc loại input.

Nhưng cách viết `step="1"` không đồng nhất giữa các loại điều khiển: với `number` nó có thể là **1 đơn vị số**, với `date` là **1 ngày**, với `time` và `datetime-local` là **1 giây** khi ghi tường minh, còn với `month` là **1 tháng**. Ngoài ra, một giá trị nằm trong khoảng `min`–`max` vẫn có thể **không hợp lệ vì lệch bước**.

Bài này thuộc chương **Thiết kế dữ liệu nhập** của module **WEB_HTML**. Mục tiêu là tạo biểu mẫu đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích HTML thành DOM và kiểm tra dữ liệu, đồng thời giữ biểu mẫu sử dụng được khi CSS, JavaScript hoặc nguồn tải ngoài gặp lỗi. **Giới hạn ở trình duyệt hỗ trợ trải nghiệm nhập liệu, không thay thế kiểm tra trên máy chủ.**

Sau bài này, bạn có thể:

1. Chọn `number`, `range`, `date`, `time`, `datetime-local`, `month` hoặc `week` theo bản chất dữ liệu.
2. Viết `min`/`max` đúng **định dạng** và hiểu đơn vị của `step` trên từng loại.
3. Tính các giá trị hợp lệ theo **step base**, phát hiện trường hợp `stepMismatch`.
4. Phân biệt ngày lịch, giờ trong ngày, ngày giờ địa phương và thời điểm có múi giờ.
5. Kiểm tra `ValidityState`, đọc `value`/`valueAsNumber` mà không nhầm chuỗi rỗng với số 0.
6. Cung cấp nhãn, gợi ý, thông báo lỗi và phương án nhập liệu dễ tiếp cận.
7. Thiết kế biểu mẫu có HTML gốc dùng được khi JavaScript không chạy và dữ liệu được xác thực lại ở máy chủ.

## 1. Đừng nhầm dữ liệu có chữ số với giá trị số

Trước khi chọn input, hãy phân biệt **số để tính toán** và **chuỗi định danh**.

| Dữ liệu | Loại thường phù hợp | Lý do |
| --- | --- | --- |
| Số lượng học viên: 1–30 | `type="number"` | Là số nguyên, có phép so sánh/tính toán. |
| Mức hài lòng 0–10 | `type="range"` hoặc `number` | Là thang điểm; chọn theo độ chính xác cần thiết. |
| Ngày bắt đầu khóa học | `type="date"` | Là ngày trên lịch, không cần nhập một thời điểm kèm giờ. |
| Giờ bắt đầu buổi học | `type="time"` | Là giờ trong ngày. |
| Lịch hẹn ngày và giờ địa phương | `type="datetime-local"` | Kết hợp ngày và giờ, **không mang thông tin múi giờ**. |
| Tháng dự kiến triển khai | `type="month"` | Quan tâm cả tháng, không yêu cầu một ngày cụ thể. |
| Tuần bắt đầu theo lịch ISO | `type="week"` | Quan tâm một tuần trong năm. |
| Số điện thoại, mã bưu chính, mã đơn | `type="tel"` hoặc `type="text"` | Là chuỗi định danh; có thể có số 0 đầu, dấu +, dấu nối hay chữ. |

Ví dụ mã học viên `00127` **không phải** đại lượng 127 để cộng hay tăng bước:

~~~html
<!-- Không nên dùng number cho mã định danh -->
<label for="student-code-bad">Mã học viên</label>
<input id="student-code-bad" name="student_code" type="number">

<!-- Phù hợp hơn nếu hệ thống thật yêu cầu đúng năm chữ số -->
<label for="student-code">Mã học viên (5 chữ số)</label>
<input id="student-code"
       name="student_code"
       type="text"
       inputmode="numeric"
       pattern="[0-9]{5}"
       maxlength="5">
~~~

`inputmode="numeric"` chỉ **gợi ý kiểu bàn phím**, không làm đầu vào tự trở thành số. `pattern` giúp trình duyệt kiểm tra chuỗi theo mẫu nhưng không thay kiểm tra phía máy chủ. Quy tắc năm chữ số chỉ là **giả định của ví dụ**, không áp dụng cho mọi mã thực tế.

## 2. Những input nào dùng được `min`, `max` và `step`?

Các thuộc tính này có ý nghĩa với **những input phù hợp**, đặc biệt:

| `type` | Dữ liệu đại diện | `min` / `max` cần viết | `step` biểu thị |
| --- | --- | --- | --- |
| `number` | Giá trị số | Chuỗi số hợp lệ, ví dụ `0`, `1.5` | Bước theo **đơn vị số**. |
| `range` | Vị trí trên thang số | Chuỗi số hợp lệ | Bước theo **đơn vị số**. |
| `date` | Một ngày lịch | `YYYY-MM-DD` | Bước theo **ngày**. |
| `time` | Giờ trong ngày | `HH:mm` hoặc có giây khi cần | Bước tính theo **giây**. |
| `datetime-local` | Ngày + giờ địa phương | `YYYY-MM-DDTHH:mm` | Bước tính theo **giây**. |
| `month` | Một tháng trong năm | `YYYY-MM` | Bước theo **tháng**. |
| `week` | Một tuần lịch ISO | `YYYY-Www` | Bước theo **tuần**. |

Giá trị mặc định của `step` khi không khai báo cũng phụ thuộc loại:

| `type` | `step` mặc định | Ý nghĩa |
| --- | --- | --- |
| `number` | `1` | Mỗi một đơn vị số. |
| `range` | `1` | Mỗi một đơn vị thang số. |
| `date` | `1` | Mỗi một ngày. |
| `time` | `60` | Mỗi 60 giây = một phút. |
| `datetime-local` | `60` | Mỗi 60 giây = một phút. |
| `month` | `1` | Mỗi một tháng. |
| `week` | `1` | Mỗi một tuần. |

Ví dụ `step="15"`:

- Trong `number`: bước **15 đơn vị**.
- Trong `date`: bước **15 ngày**.
- Trong `time`: bước **15 giây**, **không phải 15 phút**.
- Trong `datetime-local`: bước **15 giây**.
- Trong `month`: bước **15 tháng**.
- Trong `week`: bước **15 tuần**.

**Nhớ kỹ:** để chọn các mốc **15 phút** ở `time` hoặc `datetime-local`, viết `step="900"` vì 15 × 60 = **900 giây**.

### Không gắn `min`/`max` cho mọi loại input

~~~html
<!-- min/max không phải công cụ hạn chế độ dài của text -->
<input type="text" min="2" max="10">

<!-- Nếu giới hạn độ dài ký tự, dùng minlength/maxlength khi phù hợp -->
<input type="text" minlength="2" maxlength="10">
~~~

`minlength`/`maxlength` áp dụng cho độ dài chuỗi của các loại đầu vào được hỗ trợ; chúng **không** kiểm tra một số có nằm trong khoảng 2–10. Ngược lại, `min`/`max` cho `number` không phải giới hạn số lượng ký tự.

## 3. Số chính xác với `type="number"`

Ví dụ biểu mẫu đăng ký số người:

~~~html
<form action="/dang-ky" method="post">
  <label for="attendees">Số người tham gia (1 đến 30)</label>
  <input id="attendees"
         name="attendees"
         type="number"
         min="1"
         max="30"
         step="1"
         required>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Ở đây `min="1"` và `max="30"` chỉ cho **phạm vi hợp lệ**; `step="1"` cùng mốc `min` xác định các giá trị nguyên **1, 2, …, 30**. `required` yêu cầu người dùng điền số khi trình duyệt thực hiện kiểm tra ràng buộc gốc.

Điều khiển có thể cho người dùng **tạm nhập** số ngoài khoảng, ví dụ `31`, rồi đánh dấu không hợp lệ khi kiểm tra. Không nên khẳng định trình duyệt luôn chặn phím gõ hoặc tự sửa về `30`. Các nút tăng/giảm và bàn phím di động cũng có thể khác nhau theo môi trường.

### Ví dụ cho số âm và thập phân

~~~html
<label for="temperature">Nhiệt độ (°C, từ -10 đến 40, mỗi 0,5 độ)</label>
<input id="temperature"
       name="temperature"
       type="number"
       min="-10"
       max="40"
       step="0.5">
~~~

Các giá trị `-1.5`, `0`, `23.5` hoặc `40` phù hợp với khoảng và bước. `23.25` nằm trong khoảng nhưng **không khớp bước 0,5**. Nếu không viết `step`, số thập phân không phải lúc nào cũng hợp lệ vì bước mặc định của `number` là `1`.

### Kiểu number không phải bộ lọc ký tự tuyệt đối

Trình duyệt có thể cho nhập ký hiệu số âm, dấu thập phân hoặc những trạng thái nhập tạm thời chưa hợp lệ; cách hiển thị và nhận dấu phẩy/chấm thay đổi theo ngôn ngữ, thiết bị và browser. Điều quan trọng là **giá trị sau khi được phân tích**, trạng thái hợp lệ và dữ liệu gửi đi, không phải hình dạng nút tăng/giảm.

## 4. Quy tắc step base: nằm trong khoảng vẫn có thể sai bước

`step` được kiểm tra trên cơ sở một **mốc bắt đầu** (*step base*). Với `number`, nếu có `min` hợp lệ thì `min` thường là mốc; nếu không có `min`, thuộc tính HTML `value` ban đầu có thể làm mốc; nếu không có cả hai, mốc thường là **0**.

Một cách tính khi có `min`:

~~~text
giá trị hợp lệ = min + k × step
k là số nguyên; đồng thời giá trị phải nằm trong phạm vi cho phép
~~~

Ví dụ:

~~~html
<input type="number" name="level"
       min="1" max="9" step="2">
~~~

| Giá trị | Hợp lệ? | Giải thích |
| --- | --- | --- |
| `1` | Có | 1 + 0 × 2. |
| `3` | Có | 1 + 1 × 2. |
| `4` | Không | Nằm trong khoảng nhưng lệch bước. |
| `7` | Có | 1 + 3 × 2. |
| `9` | Có | 1 + 4 × 2. |
| `11` | Không | Vượt `max`. |

Mốc `min="1"` khiến dãy là **1, 3, 5, 7, 9**, không phải 0, 2, 4, 6, 8.

### `value` ban đầu có thể làm mốc khi không có `min`

~~~html
<label for="odd-start">Giá trị tăng theo bước hai</label>
<input id="odd-start"
       name="odd_start"
       type="number"
       value="1"
       step="2">
~~~

Ở ví dụ không có `min`, thuộc tính `value="1"` ban đầu có thể làm step base, nên các mốc như **1, 3, 5** phù hợp. Nhưng nếu người dùng đang nhập giá trị hiện tại `4`, điều đó không tự thay đổi step base thành 4. Đừng nhầm **thuộc tính HTML ban đầu** với **thuộc tính DOM `input.value` hiện tại**.

### `step="any"`

~~~html
<label for="measurement">Giá trị đo (0 đến 10)</label>
<input id="measurement"
       name="measurement"
       type="number"
       min="0"
       max="10"
       step="any">
~~~

`step="any"` bỏ kiểm tra **khớp bước rời rạc**, cho phép những số thập phân khác nhau như `3.14` hoặc `3.14159` nếu vẫn thỏa `min`/`max` và cú pháp số. Nó **không** có nghĩa “nhận mọi chuỗi” và không bỏ giới hạn khoảng. Khi điều khiển có nút tăng/giảm, hành vi tăng bước với `any` có thể khác và không nên coi là một bước số cụ thể.

### Bước phải dương và có ý nghĩa

~~~html
<!-- Nên dùng bước dương -->
<input type="number" min="0" max="5" step="0.5">

<!-- Đừng dùng bước 0 hoặc âm -->
<input type="number" min="0" max="5" step="0">
<input type="number" min="0" max="5" step="-1">
~~~

Một `step` số không hợp lệ như 0 hoặc âm không tạo quy tắc bước bạn mong muốn; trình duyệt dùng quy tắc mặc định áp dụng. Hãy kiểm tra cấu hình thay vì tin rằng “bước 0” có nghĩa không thể thay đổi giá trị.

### Sai số số thực

Tính toán số thập phân trong JavaScript có thể chịu sai số biểu diễn nhị phân. Khi máy chủ kiểm tra giá trị như `0.1`, `0.2`, `0.3`, không nên chỉ dựa vào phép trừ/nhân với số thực máy một cách thiếu kiểm soát. Với yêu cầu tiền tệ, dùng mô hình số nguyên theo đơn vị nhỏ nhất hoặc số thập phân chính xác theo quy tắc nghiệp vụ.

## 5. `range`: một thang số nhưng cũng có `min`, `max`, `step`

`type="range"` thường hiển thị thanh trượt; phù hợp khi người dùng chọn **mức tương đối** thay vì nhập một con số rất chính xác.

~~~html
<label for="difficulty">Mức khó mong muốn (0 đến 10)</label>
<input id="difficulty"
       name="difficulty"
       type="range"
       min="0"
       max="10"
       step="1"
       value="5">
<p>0 = rất dễ; 5 = vừa phải; 10 = rất khó.</p>
~~~

Điểm khác với `number`:

- Range thường **luôn có một giá trị số**, ngay cả khi không khai báo `value`. Mặc định thông thường của `range` là khoảng **0–100** và bước **1**.
- Trình duyệt thường giới hạn giá trị thanh trượt trong khoảng và chuẩn hóa giá trị theo các mốc phù hợp.
- `required` thường không có ý nghĩa với range: điều khiển đã có giá trị mặc định, nên không chứng minh người dùng đã chủ động lựa chọn.
- Nếu cần người dùng nhập **chính xác 375** trong một dải dài hoặc chọn số thập phân nhỏ, một ô `number` hoặc `select` có thể thích hợp hơn.

Nếu dải chỉ có ba phương án với ý nghĩa “Thấp”, “Trung bình”, “Cao”, radio hoặc select có thể truyền đạt tên lựa chọn rõ ràng hơn slider.

### Hiển thị giá trị hiện tại bằng `output`

~~~html
<form action="/muc-do" method="get">
  <label for="priority">Mức ưu tiên (0 đến 10)</label>
  <input id="priority"
         name="priority"
         type="range"
         min="0"
         max="10"
         value="5"
         step="1"
         aria-describedby="priority-hint">
  <p id="priority-hint">0 = thấp nhất; 10 = cao nhất.</p>
  <output id="priority-value" for="priority"></output>
  <button type="submit">Gửi mức ưu tiên</button>
</form>
~~~

~~~javascript
const slider = document.querySelector("#priority");
const output = document.querySelector("#priority-value");

if (slider && output) {
  function showValue() {
    output.textContent = "Mức đang chọn: " + slider.value + "/10";
  }

  slider.addEventListener("input", showValue);
  showValue();
}
~~~

`output` không tự đồng bộ chỉ vì có `for`: JavaScript cập nhật văn bản trong ví dụ. Khi JS không chạy, slider và nút gửi vẫn sử dụng được nhờ HTML gốc, còn vùng output có thể để rỗng để không hiển thị **con số cũ**. Nếu người dùng bắt buộc phải thấy **chính xác giá trị hiện tại** mà không cần JS, hãy chọn phương án nhập số hoặc danh sách lựa chọn có nhãn hiển thị.

## 6. `date`: giới hạn theo ngày lịch

`type="date"` biểu diễn **một ngày lịch**, không hàm ý giờ hay múi giờ của thời điểm.

~~~html
<label for="start-date">Ngày bắt đầu (01/03–31/03/2028)</label>
<input id="start-date"
       name="start_date"
       type="date"
       min="2028-03-01"
       max="2028-03-31"
       step="1"
       required>
~~~

Giải thích:

- `min="2028-03-01"` là ngày sớm nhất.
- `max="2028-03-31"` là ngày muộn nhất.
- `step="1"` là bước **một ngày**, không phải một giây.
- `required` yêu cầu có ngày hợp lệ khi dùng kiểm tra gốc.
- Giá trị biểu mẫu theo cú pháp **`YYYY-MM-DD`**, dù giao diện có thể hiển thị “01/03/2028”, “Mar 1, 2028” hoặc kiểu khác theo locale.

### Chọn cách ngày thay vì từng ngày

~~~html
<label for="every-third-day">Chọn một ngày theo chu kỳ ba ngày</label>
<input id="every-third-day"
       name="cycle_date"
       type="date"
       min="2028-03-01"
       max="2028-03-10"
       step="3">
~~~

Các mốc hợp lệ theo bước ở ví dụ là:

| Mốc | Ngày | Hợp lệ? |
| --- | --- | --- |
| `min + 0×3 ngày` | `2028-03-01` | Có |
| `min + 1×3 ngày` | `2028-03-04` | Có |
| `min + 2×3 ngày` | `2028-03-07` | Có |
| `min + 3×3 ngày` | `2028-03-10` | Có |
| Ngoài dãy | `2028-03-05` | Không khớp bước |

Đây là các ngày **cách nhau ba ngày lịch**. Không nên hiểu `step="3"` là ngày thứ ba của tuần, ngày thứ ba hàng tháng hoặc mỗi ba giờ.

### Date picker không được hỗ trợ giống nhau ở mọi môi trường

Một số trình duyệt cung cấp lịch chọn ngày; một số môi trường có thể hiển thị ô nhập khác hoặc cách thao tác khác. Hãy có **nhãn, lời hướng dẫn định dạng khi cần, lỗi dễ hiểu và xử lý phía máy chủ**; không thiết kế quy trình chỉ thao tác được bằng chuột trên popup lịch.

Khi CSS/JS gặp lỗi, một input date được hỗ trợ vẫn dùng cơ chế gốc; nếu browser không hỗ trợ loại điều khiển chuyên biệt, có thể suy giảm thành điều khiển văn bản. Khi đó phía máy chủ phải kiểm tra **định dạng và ngày hợp lệ**.

## 7. `time`: `step` được tính bằng giây

`type="time"` biểu diễn **giờ trong ngày**, thường có định dạng giá trị `HH:mm`, hoặc `HH:mm:ss` khi cần giây. Nó **không chứa ngày hay múi giờ**.

~~~html
<label for="session-time">Giờ bắt đầu (09:00–17:00, mỗi 15 phút)</label>
<input id="session-time"
       name="session_time"
       type="time"
       min="09:00"
       max="17:00"
       step="900"
       required>
~~~

**Vì sao `step="900"`?** Với time, mỗi đơn vị step là **một giây**:

~~~text
15 phút × 60 giây/phút = 900 giây
~~~

Nếu mốc `min` là `09:00`, các giờ hợp lệ lần lượt:

~~~text
09:00, 09:15, 09:30, 09:45, 10:00, ... , 17:00
~~~

`09:10` nằm trong giờ làm việc nhưng **lệch bước**. `17:15` vừa vượt `max` vừa không được chấp nhận theo phạm vi.

### Một số bước thông dụng

| Bước mong muốn | Thuộc tính `step` ở time/datetime-local |
| --- | --- |
| 1 phút | `step="60"` |
| 5 phút | `step="300"` |
| 10 phút | `step="600"` |
| 15 phút | `step="900"` |
| 30 phút | `step="1800"` |
| 1 giờ | `step="3600"` |
| 30 giây | `step="30"` |

Mặc định của `time` là `60` giây (một phút) khi không có `step`, nên thường không cho chọn các mốc giây lẻ theo ràng buộc mặc định. Nếu thực sự cần giây, đặt `step` phù hợp, ví dụ `step="1"` để cho chọn từng giây.

### Giờ qua nửa đêm

Một khung trực ca có thể chạy từ **22:00 đến 06:00** hôm sau. Giá trị `time` chỉ chứa giờ trong ngày, không chứa “hôm sau”. HTML cho phép biểu diễn **phạm vi time chạy qua nửa đêm** khi `min` lớn hơn `max` trong kiểu dữ liệu này; tuy nhiên, hỗ trợ và giao diện có thể khác theo trình duyệt.

~~~html
<label for="night-shift">Giờ bắt đầu ca đêm</label>
<input id="night-shift" name="night_shift"
       type="time" min="22:00" max="06:00">
~~~

Nếu việc gán **ngày cụ thể** rất quan trọng, đừng chỉ dùng `time`. Hãy thu thập ngày bên cạnh, hoặc dùng `datetime-local` kết hợp giải thích và múi giờ rõ ràng, rồi kiểm tra phạm vi ca ở phía máy chủ. Đặc biệt không giả định mọi browser sẽ diễn giải giới hạn xuyên nửa đêm cùng một cách mà không kiểm thử.

## 8. `datetime-local`: ngày và giờ, nhưng không có múi giờ

`datetime-local` phù hợp khi người dùng nhập **ngày và giờ theo lịch địa phương** của một địa điểm hoặc ngữ cảnh cụ thể.

~~~html
<label for="appointment">Lịch hẹn theo giờ địa phương của cơ sở</label>
<input id="appointment"
       name="appointment"
       type="datetime-local"
       min="2028-03-01T09:00"
       max="2028-03-31T17:00"
       step="900"
       required>
<p>Giờ hiển thị theo múi giờ của cơ sở; xác nhận múi giờ khi đặt lịch.</p>
~~~

Những giá trị gửi hợp lệ có dạng:

~~~text
2028-03-01T09:00
2028-03-01T09:15
2028-03-01T09:30
~~~

Ký tự `T` phân tách phần ngày và giờ trong chuỗi tiêu chuẩn được dùng cho `value`; trình duyệt có thể chuẩn hóa cách viết chuỗi, trong khi phần hiển thị tuân theo locale.

**Quan trọng:** `datetime-local` **không bao gồm thông tin UTC offset hoặc tên múi giờ**. Giá trị `2028-03-01T09:00` chỉ nói “9 giờ sáng ngày 1/3/2028” theo lịch địa phương, **chưa đủ để xác định một thời điểm duy nhất trên toàn cầu**.

Nếu lịch hẹn diễn ra ở một địa điểm cố định, ứng dụng cần biết múi giờ của địa điểm; nếu người dùng ở nhiều múi giờ, cần xác định họ đang nhập theo múi giờ nào. Máy chủ phải lưu/diễn giải giá trị theo quy tắc đã công bố, thay vì tự đoán từ chuỗi.

### `min`/`max` của datetime-local không phải giờ làm việc lặp hằng ngày

Đây là lỗi thiết kế dễ mắc:

~~~html
<input type="datetime-local"
       min="2028-03-01T09:00"
       max="2028-03-31T17:00">
~~~

Hai thuộc tính trên tạo **một khoảng liên tục từ đầu tháng đến cuối tháng**, không giới hạn mọi ngày chỉ được chọn **09:00–17:00**. Vì vậy, `2028-03-15T22:00` vẫn nằm trong khoảng và có thể hợp lệ về min/max, dù vượt giờ làm việc dự kiến.

Nếu nghiệp vụ chỉ nhận lịch từ 09:00 đến 17:00 **mỗi ngày làm việc** và không nhận cuối tuần, cần kiểm tra logic riêng ở máy chủ (và có thể bổ sung phản hồi giao diện), ví dụ tách date/time, kiểm tra ngày trong tuần và các ngày nghỉ. Không thể mô tả trọn quy tắc giờ làm việc lặp mỗi ngày chỉ bằng một cặp `min`/`max` của datetime-local.

### Giờ mùa hè và thời điểm địa phương không tồn tại

Tại những múi giờ có chuyển **giờ mùa hè** (DST), một số thời điểm địa phương có thể **không tồn tại** hoặc **xuất hiện hai lần**. `datetime-local` vẫn cho phép biểu diễn tổ hợp ngày và giờ không có múi giờ cụ thể. Để lập lịch thực, phía máy chủ phải xác định timezone, xử lý trường hợp DST mơ hồ/không tồn tại và báo lỗi hoặc yêu cầu chọn lại theo quy tắc nghiệp vụ.

Đừng nhầm `datetime-local` với giá trị timestamp UTC; cũng đừng tùy ý thêm `Z` hoặc `+07:00` vào `value` của điều khiển này.

## 9. `month` và `week`: chọn cả một khoảng lịch

Khi dữ liệu chỉ cần **tháng** hoặc **tuần**, đừng ép người dùng chọn một ngày ngẫu nhiên rồi tự hiểu rằng đó là tên tháng/tuần.

### `type="month"`

~~~html
<label for="launch-month">Tháng dự kiến khai giảng</label>
<input id="launch-month"
       name="launch_month"
       type="month"
       min="2028-01"
       max="2028-12"
       step="2"
       required>
~~~

Với mốc `min="2028-01"` và `step="2"` tháng, các giá trị theo bước là:

~~~text
2028-01, 2028-03, 2028-05, 2028-07, 2028-09, 2028-11
~~~

`2028-02` nằm trong khoảng nhưng **không khớp bước**. `step="2"` ở month là **hai tháng**, không phải hai ngày hoặc hai năm.

### `type="week"`

~~~html
<label for="teaching-week">Tuần bắt đầu chương trình</label>
<input id="teaching-week"
       name="teaching_week"
       type="week"
       min="2028-W10"
       max="2028-W20"
       step="2">
~~~

Các mốc theo bước là **2028-W10, W12, W14, W16, W18, W20**. Chuỗi `YYYY-Www` dùng **năm tuần theo ISO** và số tuần hai chữ số.

**Tuần ISO không hoàn toàn trùng với năm lịch dương:** tuần đầu của năm có thể bắt đầu cuối tháng 12 năm trước, và tuần cuối có thể kéo sang đầu tháng 1 năm sau. Không dùng `2028-01-01` làm giá trị `week`; đó là định dạng `date`, không phải một tuần ISO.

Giao diện chọn month/week có thể không được hỗ trợ đồng nhất trên mọi trình duyệt. Phía máy chủ phải kiểm tra dữ liệu, kể cả việc **một năm ISO có 52 hay 53 tuần hợp lệ**.

### Step base của week có quy tắc đặc biệt

Về mặt mô hình chuẩn, bước của `week` tính theo tuần trên một mốc quy chiếu gắn với **tuần ISO đầu tiên quanh mốc Unix epoch**, khác cách lấy mốc mặc định số 0 đơn giản của `number`. Khi bạn chỉ định `min` hợp lệ như `2028-W10`, cách dễ hiểu nhất để tính các mốc hợp lệ là **bắt đầu từ `min` rồi cộng `step` tuần**. Đừng cố tự suy ra số tuần hợp lệ bằng phép tính modulo trên số tuần trong năm mà bỏ qua tuần chuyển năm.

## 10. Thuộc tính đúng nhưng dữ liệu vẫn có thể không hợp lệ

Cú pháp `min`/`max` phải **phù hợp với `type` của input**:

~~~html
<!-- Đúng: date dùng YYYY-MM-DD -->
<input type="date" min="2028-03-01" max="2028-03-31">

<!-- Đúng: month dùng YYYY-MM -->
<input type="month" min="2028-01" max="2028-12">

<!-- Đúng: time dùng HH:mm -->
<input type="time" min="09:00" max="17:00">

<!-- Đúng: datetime-local chứa cả ngày và giờ -->
<input type="datetime-local"
       min="2028-03-01T09:00"
       max="2028-03-31T17:00">

<!-- Sai kỳ vọng: date không nhận giá trị min dạng dd/mm/yyyy -->
<input type="date" min="01/03/2028">
~~~

Nếu viết `min` sai định dạng, ràng buộc tối thiểu **có thể không được áp dụng như tác giả mong muốn**. Cần kiểm tra bằng DevTools và trên các trình duyệt mục tiêu; không mặc định rằng trình duyệt sẽ luôn hiển thị lỗi rõ cho tác giả.

### Cấu hình giới hạn có tính nhất quán

- Với số và ngày thông thường, chọn khoảng `min ≤ max` theo quy tắc nghiệp vụ.
- Đặt `step` dương hoặc `any` khi muốn bỏ ràng buộc bước.
- Đừng để `value` mặc định nằm ngoài phạm vi hoặc lệch bước.
- Khi dùng nhiều trường, nhớ ràng buộc liên quan giữa các trường (ví dụ **ngày kết thúc không trước ngày bắt đầu**) không được một cặp min/max tĩnh tự giải quyết hoàn toàn.
- Thời gian trong ngày có trường hợp **qua nửa đêm** riêng như đã nêu, đừng gộp tất cả type thành cùng một quy tắc khoảng đơn giản.

Ví dụ:

~~~html
<label for="check-in">Ngày bắt đầu</label>
<input id="check-in" name="check_in" type="date"
       min="2028-03-01" required>

<label for="check-out">Ngày kết thúc</label>
<input id="check-out" name="check_out" type="date"
       min="2028-03-01" required>
~~~

HTML này **chưa kiểm tra** `check_out ≥ check_in` khi người dùng thay đổi ngày bắt đầu. Có thể dùng JavaScript để cập nhật min của ngày kết thúc, nhưng máy chủ **vẫn phải kiểm tra lại mối quan hệ** khi nhận request.

## 11. Constraint validation: nhận diện lỗi ngay trong trình duyệt

Trình duyệt hỗ trợ **Constraint Validation API** để xác định một input có đáp ứng ràng buộc HTML hay không.

| Trạng thái trong `input.validity` | Ý nghĩa thường gặp |
| --- | --- |
| `valueMissing` | Trường bắt buộc nhưng chưa có giá trị. |
| `rangeUnderflow` | Giá trị dưới `min`. |
| `rangeOverflow` | Giá trị vượt `max`. |
| `stepMismatch` | Giá trị không nằm trên dãy mốc theo `step`. |
| `badInput` | Người dùng nhập ở trạng thái không chuyển được thành giá trị hợp lệ trong một số UI. |
| `customError` | Script đã đặt lỗi tùy chỉnh bằng `setCustomValidity()`. |
| `valid` | Không có ràng buộc đang áp dụng nào bị vi phạm. |

Ví dụ:

~~~html
<label for="lab-number">Số lượng (1–9, số lẻ)</label>
<input id="lab-number" type="number"
       name="quantity" min="1" max="9" step="2" required>
~~~

~~~javascript
const input = document.querySelector("#lab-number");

if (input) {
  console.log("Giá trị:", input.value);
  console.log("Bỏ trống:", input.validity.valueMissing);
  console.log("Dưới min:", input.validity.rangeUnderflow);
  console.log("Trên max:", input.validity.rangeOverflow);
  console.log("Lệch bước:", input.validity.stepMismatch);
  console.log("Đầu vào sai:", input.validity.badInput);
  console.log("Hợp lệ:", input.checkValidity());
}
~~~

Nếu người dùng nhập `4` vào ví dụ trên, `stepMismatch` sẽ là `true` vì các mốc hợp lệ là **1, 3, 5, 7, 9**. Nếu để trống, `valueMissing` là `true` do `required`.

### `checkValidity()` và `reportValidity()`

- `checkValidity()` kiểm tra và trả về Boolean theo ràng buộc áp dụng.
- `reportValidity()` cũng kiểm tra và yêu cầu trình duyệt hiển thị phản hồi lỗi cho người dùng khi thích hợp.
- Sự kiện `invalid` có thể được dùng để phản ứng khi kiểm tra thất bại; tránh biến lỗi thành thông báo chỉ có màu mà không có chữ.
- `form novalidate` hoặc thuộc tính `formnovalidate` trên nút gửi phù hợp có thể thay đổi hành vi kiểm tra mặc định khi submit, **không làm dữ liệu thành hợp lệ**.

Đối với người dùng, có thể cần thêm văn bản lỗi rõ gần trường. Không nên đặt `aria-invalid="true"` từ lúc tải trang khi chưa kiểm tra hoặc chưa có lỗi thực sự.

## 12. Đọc giá trị từ DOM: `value`, `valueAsNumber` và `valueAsDate`

`input.value` là **chuỗi ký tự** theo định dạng giá trị của loại input, ngay cả khi người dùng nhìn thấy một widget lịch hay thanh trượt.

~~~javascript
const dateInput = document.querySelector('input[type="date"]');
const timeInput = document.querySelector('input[type="time"]');
const numberInput = document.querySelector('input[type="number"]');

if (dateInput) console.log(dateInput.value);     // Ví dụ "2028-03-01"
if (timeInput) console.log(timeInput.value);     // Ví dụ "09:15"
if (numberInput) console.log(numberInput.value); // Ví dụ "5"
~~~

`valueAsNumber` cố gắng trả giá trị số tương ứng theo **quy tắc riêng của loại input**. Nếu giá trị trống hoặc không thể chuyển thành số, thường nhận `NaN`. **Không được nhầm** số trả về từ `date`/`time` với lượng người hoặc giá tiền:

- `number`: số tương ứng với giá trị nhập.
- `range`: giá trị số trên thang.
- `date` và một số loại thời gian: đại diện số theo quy ước thời gian tương ứng của HTML, thường quy chiếu mili giây cho các kiểu thích hợp.
- `datetime-local`: có cách ánh xạ thời gian **không mang múi giờ**; không nên coi phép đọc số là một dấu thời gian UTC mang ngữ nghĩa lịch hẹn toàn cầu.

### Đọc number an toàn

~~~javascript
const attendees = document.querySelector("#attendees");

if (attendees) {
  const amount = attendees.valueAsNumber;

  if (
    attendees.value === "" ||
    !Number.isFinite(amount) ||
    !attendees.checkValidity()
  ) {
    console.log("Chưa có số hợp lệ.");
  } else {
    console.log("Số người:", amount);
  }
}
~~~

**Vì sao phải kiểm tra trống?** `Number("")` trong JavaScript bằng **0**, nhưng người dùng không nhập gì **không tương đương** với việc nhập số không. `valueAsNumber` giúp giảm nhầm lẫn này, nhưng vẫn phải kiểm tra phạm vi, bước và quy tắc nghiệp vụ.

### `valueAsDate` không phải công cụ dùng chung cho mọi datetime

Một số loại input như `date`, `time`, `month`, `week` có thể cung cấp `valueAsDate` theo quy tắc DOM, nhưng **`datetime-local` không hỗ trợ `valueAsDate` theo cách tương tự**, vì nó chứa ngày giờ địa phương không gắn múi giờ. Với dữ liệu lịch hẹn, cách bền vững là đọc chuỗi `value`, biết rõ định dạng và **xử lý múi giờ ở tầng nghiệp vụ/máy chủ**.

Đặc biệt, không nên lấy một `value` của date rồi tùy tiện tạo `new Date(value)` và hiển thị bằng hàm đọc ngày địa phương mà không hiểu quy tắc UTC/múi giờ của JavaScript. Cách đó có thể tạo ra **lệch một ngày** trên thiết bị ở một số múi giờ. Một **ngày lịch** và một **thời điểm tuyệt đối** là hai kiểu dữ liệu khác nhau.

## 13. Dữ liệu ngày giờ và bài toán múi giờ

Hãy phân biệt ba yêu cầu:

1. **Ngày sinh:** chỉ có ngày/tháng/năm; lưu dưới dạng ngày lịch, không buộc chuyển sang một thời điểm UTC.
2. **Giờ mở cửa hằng ngày:** chỉ có giờ/phút theo một địa điểm; dùng `time`, kèm múi giờ của địa điểm trong ngữ cảnh nghiệp vụ khi cần.
3. **Lịch hẹn trực tuyến quốc tế:** cần biết **ngày + giờ + múi giờ/UTC offset** để xác định một thời điểm; `datetime-local` một mình chưa đủ.

Ví dụ biểu mẫu hẹn học theo giờ của cơ sở:

~~~html
<fieldset>
  <legend>Thời gian hẹn học</legend>

  <label for="meeting-local">Ngày và giờ tại cơ sở</label>
  <input id="meeting-local"
         name="meeting_local"
         type="datetime-local"
         min="2028-03-01T00:00"
         max="2028-03-31T23:59"
         step="900"
         required>

  <p>
    Thời gian được hiểu theo múi giờ của cơ sở;
    hệ thống phải ghi rõ múi giờ chính thức trước khi xác nhận lịch.
  </p>
</fieldset>
~~~

Nếu cơ sở ở múi giờ cố định, máy chủ biết timezone tương ứng và phải diễn giải theo quy tắc của múi giờ đó. Không nên ngầm dùng múi giờ của trình duyệt người gửi, vì người học có thể đăng ký từ nơi khác.

### Những lỗi dễ gây sai giờ

| Cách nghĩ sai | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| “`datetime-local` đã có timezone.” | Chuỗi không mang thông tin múi giờ. | Ghi rõ timezone trong giao diện và xử lý ở máy chủ. |
| “`date` là một timestamp lúc 0 giờ UTC.” | Ngày lịch không phải một thời điểm nghiệp vụ. | Lưu và xử lý như ngày lịch khi mục đích chỉ là ngày. |
| “Đã có `min`/`max` cho cả tháng nên mọi buổi đều trong giờ làm việc.” | Khoảng datetime-local không lặp điều kiện theo từng ngày. | Kiểm tra riêng ngày trong tuần, giờ làm việc, ngày nghỉ. |
| “Mọi phút trong ngày đều tồn tại duy nhất.” | DST có thể làm một số giờ biến mất hoặc lặp lại. | Dùng timezone và quy tắc xử lý DST có thông báo rõ. |
| “Giờ hiển thị và giờ gửi luôn giống định dạng.” | UI có thể theo locale, chuỗi gửi là dạng chuẩn riêng. | Kiểm tra `value` và logic máy chủ, không đọc chữ hiển thị để phân tích. |

## 14. Thiết kế lỗi dễ hiểu và khả năng tiếp cận

Một input có `min`/`max`/`step` đúng vẫn có thể khó sử dụng nếu người dùng **không biết giới hạn trước khi nhập**.

~~~html
<label for="session-length">Thời lượng học (phút)</label>
<input id="session-length"
       name="duration_minutes"
       type="number"
       min="15"
       max="120"
       step="15"
       required
       aria-describedby="length-hint">
<p id="length-hint">
  Chọn từ 15 đến 120 phút theo các mức 15, 30, 45 phút...
</p>
~~~

Đây là ví dụ chọn **thời lượng được tính bằng số phút** nên `type="number"` có thể hợp lý. Nó khác với `type="time"`, vốn biểu diễn **giờ trong ngày** như `09:00` chứ không trực tiếp là “90 phút thời lượng”.

### Viết gợi ý về định dạng và bước theo nghĩa người dùng

Thay vì chỉ ghi “Bước 900”, hãy ghi “Chọn mỗi **15 phút**”. Thay vì chỉ ghi “min=1”, hãy ghi “Từ **1 đến 30 người**”. Với input date hoặc month, nêu **ngày sớm nhất/muộn nhất** hoặc **tháng áp dụng** khi người dùng cần biết trước khi tương tác.

### Không thay `label` bằng `placeholder`

~~~html
<!-- Tránh: placeholder dễ biến mất khi nhập -->
<input type="number" placeholder="Số người">

<!-- Tốt hơn: label luôn còn trong HTML -->
<label for="people-a11y">Số người tham gia (1–30)</label>
<input id="people-a11y"
       name="people"
       type="number"
       min="1"
       max="30">
~~~

`label` tạo tên rõ ràng và hỗ trợ việc kích hoạt điều khiển. Với nhóm thông tin liên quan, `fieldset`/`legend` giúp đặt tên chung.

### Lỗi sau khi máy chủ từ chối

Nếu dữ liệu sai, gửi phản hồi chứa **tên trường, thông điệp cụ thể và cách sửa**. Ví dụ giá trị `37` ở số người:

~~~html
<label for="people-error">Số người tham gia (1–30)</label>
<input id="people-error"
       name="people"
       type="number"
       min="1"
       max="30"
       step="1"
       value="37"
       aria-invalid="true"
       aria-describedby="people-error-text">
<p id="people-error-text">
  Số người phải là số nguyên từ 1 đến 30.
</p>
~~~

`aria-invalid="true"` thích hợp **khi trường đã bị xác nhận là sai**, không nên gắn vĩnh viễn cho tất cả trường. Đừng chỉ dùng màu đỏ hoặc biểu tượng “!” mà không có lời giải thích. Trình đọc màn hình có thể cần liên kết thông báo bằng `aria-describedby` và cách điều hướng tới trường lỗi phù hợp với ứng dụng.

### Bàn phím và trình đọc màn hình

- Với number/range, thử Tab và phím mũi tên; hỗ trợ và hành vi cụ thể khác theo trình duyệt.
- Với date/time, có thể có popup lịch hoặc các phần nhập theo từng phần; đừng giả định mọi browser có cùng phím tắt.
- Kiểm tra tên điều khiển, giá trị hiện tại và các ràng buộc được công bố thông qua bảng Accessibility hoặc công nghệ hỗ trợ.
- Giữ dấu focus dễ nhận biết; tránh CSS ẩn các bộ điều khiển gốc chỉ để trang trông giống ảnh thiết kế.
- Nếu thanh trượt chỉ hiển thị màu hoặc độ dài, cần có nhãn và lời giải thích về thang; màu sắc không nên là nguồn thông tin duy nhất.

## 15. Máy chủ phải xác thực lại tất cả giá trị

**HTML constraint validation không phải cơ chế an ninh.** Người dùng có thể sửa DOM, tắt JS, gửi request trực tiếp hoặc dùng trình duyệt không hỗ trợ kiểu input mong muốn.

Một quy trình máy chủ có thể:

1. Xác định trường nào **bắt buộc** và trường nào tùy chọn.
2. Kiểm tra giá trị là **chuỗi đúng định dạng** đối với `date`, `time`, `month`, `week`, `datetime-local` và cú pháp số đối với `number`.
3. Phân tích đúng kiểu: không coi “2028-02-31” là ngày lịch hợp lệ, không coi “25:80” là giờ hợp lệ.
4. Kiểm tra **min/max** theo miền dữ liệu đúng, không so sánh tùy tiện bằng chuỗi với mọi kiểu.
5. Kiểm tra bước và **mốc bước** với quy tắc nghiệp vụ, xử lý chính xác số thập phân nếu cần.
6. Kiểm tra các quy tắc liên trường: ngày kết thúc sau ngày bắt đầu, giờ trong giờ làm việc, ngày có lịch trống, quy tắc DST/timezone.
7. Trả lỗi rõ và giữ lại dữ liệu hợp lệ để người dùng sửa, thay vì làm mất mọi giá trị đã nhập.

### Ví dụ máy chủ kiểm tra một giờ hẹn

~~~text
Giả định:
- Chỉ nhận 09:00 đến 17:00 cùng ngày tại cơ sở.
- Các mốc hẹn cách nhau 15 phút.
- Dữ liệu gửi dưới dạng HH:mm.

Các bước:
1. Phải có giá trị session_time.
2. Phân tích đúng cú pháp HH:mm và miền giờ/phút.
3. Chuyển sang tổng số phút từ 00:00 để kiểm tra.
4. Yêu cầu 540 <= totalMinutes <= 1020.
5. Yêu cầu (totalMinutes - 540) chia hết cho 15.
6. Nếu ghép với một ngày cụ thể, kiểm tra cả ngày, lịch trống và múi giờ.
~~~

Ví dụ `09:15` → 9×60 + 15 = **555 phút**, chênh với mốc 09:00 là **15 phút**, nên hợp lệ. `09:10` → **550 phút**, chênh **10 phút**, không hợp lệ theo bước 15 phút.

**Không dùng `new Date()` một cách mơ hồ cho mọi trường hợp.** Một ngày lịch, một giờ trong ngày và một thời điểm có múi giờ cần được mô hình hóa theo đúng ý nghĩa nghiệp vụ.

## 16. Một trang HTML hoàn chỉnh không phụ thuộc JavaScript

Ví dụ trang lên kế hoạch một buổi học, có số người, ngày và giờ bắt đầu, cùng mức ưu tiên. Đây là **dữ liệu và đường dẫn minh họa**; trong ứng dụng thật máy chủ phải triển khai tuyến `/dat-lich` và kiểm tra quy tắc.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đặt lịch học HTML</title>
    <style>
      label, input, button {
        font: inherit;
      }

      .field {
        margin-block: 1rem;
      }

      .field > label {
        display: block;
        margin-bottom: 0.35rem;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đặt lịch học HTML</h1>
      <p>
        Chọn ngày trong tháng 3/2028, giờ bắt đầu từ 09:00
        đến 17:00, theo các mốc 15 phút.
      </p>

      <form action="/dat-lich" method="post">
        <div class="field">
          <label for="booking-people">Số người tham gia (1–30)</label>
          <input id="booking-people"
                 name="participants"
                 type="number"
                 min="1"
                 max="30"
                 step="1"
                 required>
        </div>

        <div class="field">
          <label for="booking-date">Ngày tổ chức</label>
          <input id="booking-date"
                 name="date"
                 type="date"
                 min="2028-03-01"
                 max="2028-03-31"
                 step="1"
                 required>
        </div>

        <div class="field">
          <label for="booking-time">Giờ bắt đầu</label>
          <input id="booking-time"
                 name="time"
                 type="time"
                 min="09:00"
                 max="17:00"
                 step="900"
                 required>
          <p>Giờ được hiểu theo múi giờ của cơ sở tổ chức.</p>
        </div>

        <div class="field">
          <label for="booking-priority">Mức ưu tiên (0–10)</label>
          <input id="booking-priority"
                 name="priority"
                 type="range"
                 min="0"
                 max="10"
                 step="1"
                 value="5"
                 aria-describedby="priority-help">
          <p id="priority-help">0 = thấp nhất; 10 = cao nhất.</p>
        </div>

        <button type="submit">Gửi yêu cầu đặt lịch</button>
      </form>
    </main>
  </body>
</html>
~~~

Những điều vẫn hoạt động khi tài nguyên gặp lỗi:

| Tình huống | Còn gì trong trang? | Điều cần lưu ý |
| --- | --- | --- |
| **CSS không tải** | Tiêu đề, nhãn, các input, lời giải thích và nút gửi vẫn là HTML. | Bố cục thô hơn nhưng không mất thông tin. |
| **JavaScript không chạy** | Trình duyệt vẫn có thể dùng input native và submit form theo `action`/`method`. | Không có tính năng bổ sung từ JS; máy chủ vẫn kiểm tra toàn bộ dữ liệu. |
| **Browser không có picker chuyên biệt** | Trong một số trường hợp điều khiển suy giảm thành dạng nhập văn bản. | Cần hướng dẫn định dạng và xác thực máy chủ. |
| **Mạng chậm** | Khi HTML được nhận, trình duyệt có thể tạo DOM với nhãn và form, không cần script sinh tất cả trường. | Không bảo đảm thao tác gửi thành công khi mạng hoàn toàn ngắt. |
| **Máy chủ trả lỗi** | Có thể trả trang HTML với giá trị đã nhập và thông báo cụ thể. | Không dựa duy nhất vào cảnh báo JS ở client. |

Ví dụ này chưa mô tả đầy đủ việc **tránh chọn ngày nghỉ, giờ đã kín hoặc timezone của cơ sở**. Những quy tắc đó là nghiệp vụ, cần được xử lý phía máy chủ và trình bày rõ cho người dùng.

## 17. Sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng `number` cho mã bưu chính có số 0 đầu. | Giá trị định danh không phải số đo. | Dùng `text`/`tel` và quy tắc chuỗi đúng nghiệp vụ. |
| Viết `min="01/03/2028"` cho `date`. | Sai định dạng chuẩn của giá trị ngày. | Dùng `2028-03-01`. |
| Cho rằng `step="15"` ở `time` là mỗi 15 phút. | Thực tế là 15 giây. | Dùng `step="900"` cho 15 phút. |
| Viết `step="0"` để vô hiệu hóa tăng bước. | Không phải giá trị bước dương hợp lệ. | Chọn bước dương hoặc `any` đúng nhu cầu. |
| `min="1" step="2"` nhưng muốn nhận 2, 4, 6. | Mốc hợp lệ lại là 1, 3, 5… | Chọn `min="2"` hoặc thiết kế lại bước. |
| Nghĩ `min`/`max` luôn ngăn ký tự hoặc số sai khi gõ. | Browser có thể cho nhập rồi đánh dấu lỗi. | Kiểm tra trạng thái validation và phản hồi rõ. |
| Dùng range với `required` để buộc người dùng kéo. | Range có giá trị mặc định. | Dùng lựa chọn có trạng thái chưa chọn nếu cần xác nhận chủ động. |
| Coi `datetime-local` tự có UTC offset. | Không có múi giờ. | Ghi rõ timezone và xử lý ở máy chủ. |
| Dùng một cặp `min`/`max` cho datetime-local để giới hạn giờ làm việc mỗi ngày. | Khoảng áp dụng trên trục ngày giờ liên tục. | Kiểm tra giờ theo từng ngày trong nghiệp vụ. |
| Dùng `valueAsDate` của datetime-local như thể có một thời điểm UTC duy nhất. | Không phù hợp kiểu dữ liệu này. | Đọc chuỗi và xử lý múi giờ rõ ràng. |
| Dùng `new Date("2028-03-01")` rồi đọc ngày bằng timezone địa phương một cách thiếu kiểm soát. | Có thể lệch ngày. | Xử lý ngày lịch như date-only hoặc dùng API thích hợp theo ngữ nghĩa. |
| Tưởng `month` và `week` đều tính `step` bằng ngày. | Month dùng tháng, week dùng tuần. | Đặt bước theo đúng loại input. |
| Tin mọi trình duyệt có bộ chọn ngày/tuần giống nhau. | Hỗ trợ giao diện có khác biệt. | Kiểm thử và có thông báo/định dạng dự phòng. |
| Coi dữ liệu hợp lệ ở browser là đã an toàn. | Người dùng có thể gửi request tùy ý. | Kiểm tra kiểu, khoảng, bước và quan hệ liên trường ở máy chủ. |
| Chỉ hiển thị lỗi bằng màu hoặc chỉ nhắc `min` trong mã nguồn. | Người dùng có thể không hiểu quy tắc. | Đặt nhãn, lời gợi ý và thông báo rõ bằng HTML. |

## 18. Kiểm thử trong Developer Tools và thực tế

### Kiểm tra DOM và thuộc tính

1. Mở **Developer Tools → Elements**, chọn input.
2. Kiểm tra `type`, `name`, `id`, `min`, `max`, `step`, `required` và `value` mặc định.
3. Xác định nhãn `label for` trỏ đến đúng `id`.
4. Với `date`/`time`/`datetime-local`/`month`/`week`, kiểm tra **định dạng giá trị**, không suy từ cách giao diện vẽ lịch.
5. Với `range`, kiểm tra mốc mặc định và liệu người dùng có hiểu thang khi không có JS.

### Kiểm tra bằng Console

~~~javascript
const controls = document.querySelectorAll(
  'input[type="number"], input[type="range"], ' +
  'input[type="date"], input[type="time"], ' +
  'input[type="datetime-local"], input[type="month"], input[type="week"]'
);

console.table(
  [...controls].map((input) => ({
    name: input.name,
    type: input.type,
    value: input.value,
    min: input.min,
    max: input.max,
    step: input.step,
    valid: input.checkValidity(),
    valueMissing: input.validity.valueMissing,
    rangeUnderflow: input.validity.rangeUnderflow,
    rangeOverflow: input.validity.rangeOverflow,
    stepMismatch: input.validity.stepMismatch
  }))
);
~~~

**Giới hạn:** đoạn code chỉ giúp quan sát trạng thái ràng buộc tại thời điểm chạy. Nó **không xác nhận rằng định dạng nghiệp vụ đúng**, không biết timezone của cơ sở và không thay thế thử bằng bàn phím/trình đọc màn hình.

### Thử các ca biên

Với mỗi input:

- Bỏ trống (nếu `required`).
- Nhập đúng `min`, đúng `max`, ngay dưới/ngoài giới hạn.
- Chọn giá trị nằm trong khoảng nhưng **lệch step**.
- Thử giá trị sai định dạng, ví dụ ngày không tồn tại hoặc giờ `25:00`.
- Thử phóng to chữ, màn hình hẹp, Tab và phím mũi tên.
- Tắt JavaScript và CSS; xác minh form vẫn có tên trường, lời giải thích và nút gửi.
- Gửi request sai trực tiếp trong môi trường thử nghiệm để kiểm tra phản hồi máy chủ.

Với input date/time, hãy kiểm tra **sự khác biệt giữa chuỗi `value` và cách UI hiển thị**. Với lịch hẹn quốc tế, thử người dùng ở múi giờ khác với cơ sở và những ngày có chuyển đổi giờ mùa hè nếu áp dụng.

## 19. Bài tập thực hành

### Bài 1 — Phân biệt loại dữ liệu và chọn điều khiển

Hãy chọn input phù hợp và nêu các thuộc tính ràng buộc cần thiết:

1. Số vé từ 1 đến 12, bước 1.
2. Mức ưu tiên 0 đến 10, chọn gần đúng.
3. Ngày nhận hàng từ `2028-04-01` đến `2028-04-30`.
4. Giờ hẹn trong ngày từ 09:00 đến 17:00, mỗi 30 phút.
5. Tháng bắt đầu dự án từ tháng 1 đến tháng 12/2028, chọn mỗi tháng.
6. Mã học viên “00127”.

Giải thích vì sao trường số 6 không nên là `type="number"`.

### Bài 2 — Tính bước số

Với:

~~~html
<input type="number" name="score"
       min="0.5" max="4.5" step="1" required>
~~~

Các giá trị `0.5`, `1`, `1.5`, `2.5`, `4` và `4.5` hợp lệ hay không? Hãy nêu dãy giá trị theo bước. Nếu muốn chấp nhận mọi số thập phân trong khoảng, thay `step` bằng gì?

### Bài 3 — Bước thời gian

Cho:

~~~html
<input type="time" name="lesson_time"
       min="08:30" max="10:00" step="900">
~~~

Hãy liệt kê các mốc thời gian hợp lệ và xác định `08:40`, `08:45`, `09:30`, `10:15` có hợp lệ hay không. Vì sao `step="15"` không đạt cùng mục tiêu?

### Bài 4 — Bước ngày và tháng

Với hai điều khiển:

~~~html
<input type="date" min="2028-03-01" max="2028-03-10" step="3">
<input type="month" min="2028-01" max="2028-12" step="2">
~~~

Hãy nêu ít nhất ba giá trị hợp lệ và một giá trị nằm trong khoảng nhưng không khớp bước của **mỗi** điều khiển. Giải thích đơn vị của `step` trong từng trường hợp.

### Bài 5 — Tránh hiểu nhầm múi giờ

Cho:

~~~html
<input type="datetime-local"
       name="meeting"
       min="2028-03-01T09:00"
       max="2028-03-31T17:00"
       step="1800">
~~~

Hãy trả lời:

1. `step="1800"` tương đương bao nhiêu phút?
2. `2028-03-15T22:00` có nằm trong khoảng `min`/`max` không?
3. `2028-03-15T10:30` có tự mang thông tin múi giờ không?
4. Nếu yêu cầu chỉ đặt lịch 09:00–17:00 **từng ngày**, cần thêm quy tắc gì?

### Bài 6 — Đọc giá trị và kiểm tra lỗi

Cho:

~~~html
<label for="people-lab">Số người (1–20)</label>
<input id="people-lab" type="number"
       min="1" max="20" step="1" required>
~~~

Viết JavaScript kiểm tra: ô trống, không chuyển thành số hữu hạn hoặc không đạt `checkValidity()` thì thông báo “Chưa có số hợp lệ”; ngược lại in ra giá trị số. Nêu lý do không dùng `Number(input.value)` trực tiếp khi ô trống.

### Bài 7 — Sửa biểu mẫu ngày giờ sai

Đoạn mã sau dùng để đặt lịch hẹn trong tháng 3/2028, mỗi 15 phút từ 09:00 đến 17:00, tối đa 30 người:

~~~html
<form action="/dat-lich">
  <input type="number" name="people" min="1" max="30">
  <input type="date" name="date"
         min="01/03/2028" max="31/03/2028">
  <input type="time" name="time"
         min="09:00" max="17:00" step="15">
  <button>Gửi</button>
</form>
~~~

Hãy chỉ ra tối thiểu **năm vấn đề** hoặc điểm cần cải thiện, viết lại bằng HTML có nhãn, phạm vi đúng, bước đúng, `required` khi cần và `method="post"`.

### Bài 8 — Biểu mẫu dùng được khi không có JavaScript

Tạo trang HTML tiếng Việt với:

- `<!doctype html>`, `html lang="vi"`, `head` chứa UTF-8 và `title`.
- `main` và `h1` “Đăng ký buổi học HTML”.
- `form method="post" action="/dang-ky-buoi-hoc"`.
- `number` “Số người”: 1–15, số nguyên, bắt buộc.
- `date` “Ngày học”: từ `2028-05-01` đến `2028-05-31`, bắt buộc.
- `time` “Giờ bắt đầu”: từ 08:00 đến 12:00, mỗi 30 phút, bắt buộc.
- Một đoạn mô tả múi giờ do cơ sở học tập quy định và nút gửi có tên rõ.

Giải thích dữ liệu sẽ được gửi thế nào khi JavaScript không chạy và những ràng buộc nào máy chủ vẫn phải kiểm tra.

### Đáp án tự đối chiếu

**Bài 1:** (1) `number min="1" max="12" step="1"`. (2) `range min="0" max="10" step="1"` với nhãn/mốc rõ nghĩa. (3) `date min="2028-04-01" max="2028-04-30"`. (4) `time min="09:00" max="17:00" step="1800"`. (5) `month min="2028-01" max="2028-12" step="1"`. (6) `text` với mẫu định dạng phù hợp nghiệp vụ: mã “00127” là **định danh**, không phải đại lượng tính toán; dùng `number` có thể làm mất ý nghĩa số 0 đầu.

**Bài 2:** Dãy hợp lệ là **0.5, 1.5, 2.5, 3.5, 4.5**. `0.5`, `1.5`, `2.5`, `4.5` hợp lệ; `1` và `4` sai bước. Nếu chấp nhận mọi số thập phân trong khoảng, dùng `step="any"`; `min` và `max` vẫn áp dụng.

**Bài 3:** `step="900"` là **15 phút**. Các mốc là **08:30, 08:45, 09:00, 09:15, 09:30, 09:45, 10:00**. `08:45` và `09:30` hợp lệ; `08:40` lệch bước; `10:15` vượt max. `step="15"` chỉ là **15 giây**, không phải 15 phút.

**Bài 4:** Date: **2028-03-01, 2028-03-04, 2028-03-07, 2028-03-10** hợp lệ; `2028-03-05` nằm trong khoảng nhưng lệch bước ba ngày. Month: **2028-01, 2028-03, 2028-05, 2028-07, 2028-09, 2028-11** hợp lệ; `2028-02` nằm trong khoảng nhưng lệch bước hai tháng.

**Bài 5:** (1) `1800` giây = **30 phút**. (2) `2028-03-15T22:00` nằm giữa hai mốc đầu–cuối tháng, nên không bị min/max loại bỏ; về bước 30 phút, 22:00 cũng nằm trên một mốc nửa giờ. (3) `datetime-local` **không** chứa timezone/UTC offset. (4) Muốn chỉ nhận giờ làm việc từng ngày, máy chủ phải kiểm tra **giờ trong ngày** và các ràng buộc lịch khác; min/max datetime-local không biểu diễn một quy tắc lặp cho từng ngày.

**Bài 6:**

~~~javascript
const people = document.querySelector("#people-lab");

if (people) {
  const value = people.valueAsNumber;

  if (
    people.value === "" ||
    !Number.isFinite(value) ||
    !people.checkValidity()
  ) {
    console.log("Chưa có số hợp lệ");
  } else {
    console.log("Số người:", value);
  }
}
~~~

`Number("")` trong JavaScript cho **0**, nhưng một ô trống không có nghĩa là người dùng đã chọn 0. `valueAsNumber` cùng kiểm tra trống và constraint validation giúp tránh nhầm lẫn.

**Bài 7:** Những vấn đề gồm: không có `label`; ngày min/max sai định dạng; `step="15"` ở time chỉ 15 giây; thiếu `required`; không khai báo `step="1"` tường minh cho số người; biểu mẫu thay đổi dữ liệu nên thường thích hợp `POST`; không có lời giải thích thời gian theo múi giờ nào; đường dẫn xử lý máy chủ chưa được xác nhận. Một cách sửa:

~~~html
<form action="/dat-lich" method="post">
  <label for="people-fix">Số người tham gia (1–30)</label>
  <input id="people-fix" name="people"
         type="number" min="1" max="30" step="1" required>

  <label for="date-fix">Ngày hẹn trong tháng 3/2028</label>
  <input id="date-fix" name="date"
         type="date" min="2028-03-01" max="2028-03-31" required>

  <label for="time-fix">Giờ hẹn (09:00–17:00, mỗi 15 phút)</label>
  <input id="time-fix" name="time"
         type="time" min="09:00" max="17:00" step="900" required>

  <p>Thời gian được tính theo múi giờ cơ sở tổ chức.</p>
  <button type="submit">Gửi yêu cầu đặt lịch</button>
</form>
~~~

Vì ngày và giờ được nhập **hai trường riêng**, máy chủ phải kết hợp chúng theo timezone đã công bố, kiểm tra lịch trống và mọi quy tắc bổ sung.

**Bài 8:** Một lời giải:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký buổi học HTML</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký buổi học HTML</h1>

      <form method="post" action="/dang-ky-buoi-hoc">
        <label for="participants-lab">Số người (1–15)</label>
        <input id="participants-lab" name="participants"
               type="number" min="1" max="15" step="1" required>

        <label for="date-lab">Ngày học trong tháng 5/2028</label>
        <input id="date-lab" name="date"
               type="date" min="2028-05-01" max="2028-05-31" required>

        <label for="time-lab">Giờ bắt đầu (08:00–12:00, mỗi 30 phút)</label>
        <input id="time-lab" name="time"
               type="time" min="08:00" max="12:00" step="1800" required>

        <p>Thời gian được tính theo múi giờ chính thức của cơ sở tổ chức.</p>
        <button type="submit">Gửi đăng ký buổi học</button>
      </form>
    </main>
  </body>
</html>
~~~

Vì tất cả input có `name` và biểu mẫu có `method`/`action`, trình duyệt có thể gửi dữ liệu dạng chuỗi biểu mẫu qua **POST** ngay cả khi không có JavaScript (với điều kiện máy chủ và mạng hoạt động). Máy chủ phải kiểm tra số người nguyên 1–15, ngày lịch hợp lệ trong tháng 5/2028, giờ 08:00–12:00 theo bước 30 phút, timezone của cơ sở và khả năng tiếp nhận lịch.

## Ghi nhớ

- **`min`, `max` và `step` chỉ có ý nghĩa đối với các input hỗ trợ**; đơn vị của `step` phụ thuộc `type`. Number/range dùng số, date dùng ngày, time/datetime-local dùng giây, month dùng tháng, week dùng tuần.
- `step` được tính từ **step base**; với nhiều loại input, `min` hợp lệ là mốc quan trọng. Giá trị trong khoảng vẫn có thể không hợp lệ vì **`stepMismatch`**.
- Với `time`, **15 phút = `step="900"`**, còn `step="15"` chỉ là 15 giây. `datetime-local` mô tả **ngày và giờ địa phương không kèm timezone**, không tự kiểm tra giờ làm việc lặp hằng ngày.
- Giá trị `date`, `time`, `month`, `week` có **định dạng gửi chuẩn** khác với cách giao diện hiển thị theo locale; đừng nhầm ngày lịch với timestamp tuyệt đối.
- `number` dành cho số cần tính toán, **không** dành cho số điện thoại hoặc mã định danh có số 0 đầu. Range thích hợp với mức tương đối; nếu cần giá trị chính xác nên cân nhắc number/select.
- Dùng `label`, `fieldset`/`legend` khi cần, lời giải thích về đơn vị và phạm vi, thông báo lỗi rõ, kiểm thử bằng bàn phím và công nghệ hỗ trợ.
- **Ràng buộc HTML giúp người dùng nhập đúng sớm, không thay thế xác thực máy chủ.** Giữ form HTML và nội dung chính dùng được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi.
