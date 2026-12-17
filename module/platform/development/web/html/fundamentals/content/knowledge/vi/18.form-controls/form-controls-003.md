# number, range và lựa chọn cho giá trị số

Trong biểu mẫu HTML, không phải mọi dữ liệu được viết bằng chữ số đều nên nhập bằng cùng một điều khiển. Số lượng người tham gia, số điểm đánh giá, khoảng ngân sách và số giờ học là **giá trị số có thể tính toán hoặc so sánh**. Trong khi đó, số điện thoại, mã bưu chính hoặc mã học viên chỉ **trông giống số** nhưng thực chất là định danh, không dùng để cộng trừ.

Ngay cả khi dữ liệu thực sự là số, cách người dùng chọn giá trị cũng khác nhau:

- Cần nhập **một giá trị chính xác**, ví dụ “số lượng từ 1 đến 20” → cân nhắc `<input type="number">`.
- Cần ước lượng **mức độ trong một khoảng**, ví dụ “mức ưu tiên từ 0 đến 10” → cân nhắc `<input type="range">`.
- Chỉ có **vài giá trị hợp lệ được xác định trước**, ví dụ “số buổi học: 4, 8 hoặc 12” → `<select>` hoặc nhóm radio có thể rõ ràng hơn cả hai loại input trên.

Bài này thuộc chương **Điều khiển biểu mẫu** của module **WEB_HTML**. Mục tiêu là dùng HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu thành DOM, kiểm tra ràng buộc nhập liệu và gửi dữ liệu; đồng thời giữ biểu mẫu có thể dùng được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi.

Sau bài học, bạn có thể:

1. Chọn giữa number, range, select và radio dựa trên **bản chất dữ liệu và độ chính xác cần thiết**.
2. Dùng `label`, `name`, `value`, `min`, `max`, `step` và `required` đúng ngữ cảnh.
3. Giải thích các trạng thái hợp lệ/không hợp lệ, đặc biệt `stepMismatch` và khoảng giá trị.
4. Đọc giá trị từ DOM dưới dạng chuỗi hoặc số bằng `value` và `valueAsNumber`; xử lý giá trị trống, không hợp lệ.
5. Hiển thị giá trị thanh trượt có kiểm soát bằng `output` mà không biến JavaScript thành điều kiện để gửi biểu mẫu.
6. Kiểm tra thao tác bàn phím, nhãn cho công nghệ hỗ trợ và cách xử lý đúng phía máy chủ.

## 1. Chọn điều khiển theo câu hỏi người dùng đang trả lời

Đừng bắt đầu từ câu hỏi “Loại input nào vẽ đẹp hơn?”. Hãy xác định **giá trị có phải số để tính toán không**, **có bao nhiêu lựa chọn** và **cần chính xác đến mức nào**.

| Dữ liệu cần thu thập | Điều khiển thường phù hợp | Lý do |
| --- | --- | --- |
| Số người tham gia, từ 1 đến 20 | `input type="number"` | Có thể cần giá trị nguyên bất kỳ trong khoảng; người dùng biết số cụ thể. |
| Mức ưu tiên 0–10, thiên về ước lượng | `input type="range"` | Chọn nhanh vị trí trong một khoảng; biết tương đối là đủ. |
| Số buổi học chỉ được chọn 4, 8 hoặc 12 | `select` hoặc nhóm `input type="radio"` | Chỉ có ba lựa chọn, không cần để người dùng gõ số bất kỳ. |
| Điểm cần nhập chính xác đến 0,5 | `input type="number" step="0.5"` | Cần biết con số cụ thể; bước hợp lệ rõ ràng. |
| Số điện thoại | `input type="tel"` | Là chuỗi định danh, có thể có dấu + hoặc số 0 đầu; không phải đại lượng số. |
| Mã bưu chính, mã đơn, mã học viên | `input type="text"` | Có thể chứa số 0 đầu, chữ, dấu nối và không nên bị chuẩn hóa như số. |
| Chọn một tỷ lệ có đúng bốn mức 25%, 50%, 75%, 100% | Radio hoặc `select` | Các lựa chọn rời rạc và tên mức cần đọc rõ. |

**Cốt lõi:** `type="number"` không đồng nghĩa “chỉ cho nhập ký tự số”. Nó mang ý nghĩa **giá trị số**. Nếu dữ liệu chỉ là chuỗi ký tự gồm các chữ số, hãy cân nhắc `type="text"` cùng `inputmode`/`pattern` phù hợp với yêu cầu thực tế, thay vì làm mất dấu `0` ở đầu hoặc gây khó khi người dùng nhập mã.

### Ví dụ sai mục đích

~~~html
<!-- Không nên dùng number cho mã bưu chính -->
<label for="postal-code">Mã bưu chính</label>
<input id="postal-code" name="postal_code" type="number">
~~~

Phương án tốt hơn khi cần đúng năm chữ số:

~~~html
<label for="postal-code">Mã bưu chính (5 chữ số)</label>
<input
  id="postal-code"
  name="postal_code"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{5}"
  maxlength="5"
  autocomplete="postal-code">
~~~

Đây là **ví dụ quy tắc riêng của một hệ thống yêu cầu năm chữ số**, không phải khẳng định mã bưu chính ở mọi quốc gia có năm chữ số. `inputmode="numeric"` là gợi ý bàn phím nhập liệu, không tự biến dữ liệu thành số và không tự kiểm tra định dạng; `pattern` chỉ hỗ trợ ràng buộc ở phía trình duyệt.

## 2. `<input type="number">`: nhập giá trị số chính xác

Một biểu mẫu đăng ký có thể yêu cầu số người tham gia:

~~~html
<form action="/dang-ky" method="post">
  <label for="participants">Số người tham gia (1 đến 20)</label>
  <input
    id="participants"
    name="participants"
    type="number"
    min="1"
    max="20"
    step="1"
    required>
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Ý nghĩa từng phần:

- `type="number"` cho biết dữ liệu cần nhập là **một giá trị số**; trình duyệt có thể cung cấp nút tăng/giảm hoặc bàn phím phù hợp, nhưng giao diện không giống nhau ở mọi môi trường.
- `label for="participants"` liên kết đến `id="participants"`, giúp ô nhập có **tên dễ tiếp cận**. Nhãn cũng giải thích miền giá trị bằng văn bản.
- `name="participants"` là **tên trường gửi đến máy chủ**; `id` chỉ nhận diện phần tử trong tài liệu và để liên kết với nhãn.
- `min="1"` và `max="20"` xác định **giới hạn hợp lệ**.
- `step="1"` yêu cầu giá trị đi theo các bước nguyên phù hợp với mốc kiểm tra.
- `required` yêu cầu người dùng cung cấp giá trị trước khi gửi bằng cơ chế kiểm tra ràng buộc gốc, khi trình duyệt có hỗ trợ.

Ví dụ người dùng nhập `3` rồi bấm nút, biểu mẫu `POST` mặc định mã hóa dữ liệu theo `application/x-www-form-urlencoded` và gửi yêu cầu có nội dung tương tự:

~~~text
POST /dang-ky
Content-Type: application/x-www-form-urlencoded

participants=3
~~~

Đường dẫn `/dang-ky` là **địa chỉ minh họa**: muốn xử lý thật, máy chủ phải có tuyến tương ứng. Với hành động thay đổi dữ liệu như đăng ký, `POST` cùng xác thực, kiểm tra dữ liệu và cơ chế bảo vệ phù hợp thường thích hợp hơn GET. Phần trên minh họa cách giá trị được gắn với `name` khi gửi biểu mẫu; nó không mô tả toàn bộ các HTTP header mà trình duyệt thực tế gửi.

### `min` và `max` không phải bộ lọc ký tự

Với `min="1" max="20"`, người dùng có thể tạm nhập giá trị ngoài phạm vi như `21` trong một số trình duyệt; trường sẽ được coi là **không hợp lệ** khi kiểm tra. Không nên khẳng định HTML luôn tự cắt, tự chỉnh hoặc ngăn gõ giá trị sai ngay khi nhập.

Một ví dụ độc lập:

~~~html
<label for="temperature">Nhiệt độ (°C, từ -20 đến 50)</label>
<input id="temperature"
       name="temperature"
       type="number"
       min="-20"
       max="50"
       step="0.5">
~~~

Giá trị âm và thập phân là hoàn toàn hợp lý với `number` khi chúng là số thực có ý nghĩa. Tuy nhiên, cách trình duyệt hiển thị dấu thập phân, chấp nhận dấu phẩy hay chấm trong giao diện có thể khác theo ngôn ngữ và môi trường.

## 3. `min`, `max` và `step` phối hợp ra sao?

`min`/`max` đặt **miền giá trị**; `step` đặt **khoảng cách giữa các mốc hợp lệ**. Với `type="number"`, `step` mặc định là `1` nếu không được khai báo.

~~~html
<label for="rating">Điểm đánh giá (0 đến 5, bước 0,5)</label>
<input id="rating"
       name="rating"
       type="number"
       min="0"
       max="5"
       step="0.5"
       value="3.5">
~~~

Các giá trị như `0`, `0.5`, `1`, `1.5`, …, `5` phù hợp với khoảng và bước trên. Giá trị `3.2` nằm trong khoảng nhưng **không khớp bước**.

### Mốc của bước không phải lúc nào cũng là 0

Với:

~~~html
<input type="number" name="items" min="1" max="9" step="2">
~~~

Các giá trị hợp lệ theo bước là **1, 3, 5, 7, 9**. `2` không hợp lệ mặc dù nằm giữa `min` và `max`. Công thức đơn giản khi có `min`:

~~~text
giá trị hợp lệ = min + k × step
k là số nguyên, giá trị phải nằm trong miền min..max
~~~

Với:

~~~html
<input type="number" name="level" min="0.5" max="4.5" step="1">
~~~

Các mốc hợp lệ là **0.5, 1.5, 2.5, 3.5, 4.5**, không phải 1, 2, 3, 4. Khi có `min`, mốc này cũng là **cơ sở bước** (*step base*). Nếu không có `min`, HTML có thể lấy thuộc tính `value` ban đầu làm step base khi có; nếu cũng không có, mốc thường là 0 đối với `number`. Vì vậy, đừng chỉ kiểm tra `step` mà bỏ qua mốc.

### Muốn nhận giá trị thập phân tùy ý?

~~~html
<label for="measurement">Số đo (từ 0 đến 10)</label>
<input id="measurement"
       type="number"
       name="measurement"
       min="0"
       max="10"
       step="any">
~~~

`step="any"` bỏ ràng buộc **các bước rời rạc**, nên những giá trị số thập phân như `3.1415` có thể hợp lệ nếu trong phạm vi. Nó **không bỏ `min` và `max`**, cũng không cho phép một chuỗi không phải số trở thành hợp lệ.

Nếu nghiệp vụ chỉ chấp nhận đến hai chữ số thập phân, `step="0.01"` có thể mô tả bước đó, nhưng máy chủ vẫn phải xác định cách kiểm tra/làm tròn. Không mặc định độ chính xác của số thực nhị phân trong JavaScript phù hợp mọi bài toán tiền tệ hoặc đo lường có yêu cầu chính xác cao.

### Bảng tự kiểm tra

Với `<input type="number" min="1" max="9" step="2" required>`:

| Giá trị nhập | Kết quả dự kiến | Lý do |
| --- | --- | --- |
| Trống | Không hợp lệ khi bắt buộc nhập. | Vi phạm `required`. |
| `1` | Hợp lệ. | Ở mốc bắt đầu. |
| `3` | Hợp lệ. | `1 + 1 × 2`. |
| `4` | Không hợp lệ. | Trong khoảng nhưng sai bước. |
| `9` | Hợp lệ. | Mốc cuối trong khoảng. |
| `11` | Không hợp lệ. | Lớn hơn `max`. |
| Chuỗi không phải số | Không phải giá trị số hợp lệ. | Trình duyệt có thể từ chối ký tự hoặc đánh dấu `badInput` tùy thao tác/thiết bị. |

Đây là kết quả **kiểm tra ràng buộc HTML**, không phải bảo đảm an toàn dữ liệu ở máy chủ.

## 4. `required`, `value` và các trạng thái hợp lệ

`value` là giá trị ban đầu (mặc định) của điều khiển trong mã HTML. `required` yêu cầu trường có giá trị khi gửi biểu mẫu theo cơ chế kiểm tra ràng buộc gốc.

~~~html
<label for="quantity">Số phần tài liệu</label>
<input id="quantity"
       name="quantity"
       type="number"
       min="1"
       max="10"
       step="1"
       value="2"
       required>
~~~

Người dùng thấy giá trị ban đầu `2` nhưng **vẫn có thể thay đổi** nếu điều khiển không bị khóa. Khi người dùng sửa, thuộc tính HTML `value` ban đầu và thuộc tính DOM `input.value` hiện tại cần được phân biệt.

### Những trạng thái kiểm tra thường gặp

Trình duyệt có API kiểm tra ràng buộc `ValidityState`, với một số trạng thái hữu ích:

| Trạng thái | Khi có thể xuất hiện |
| --- | --- |
| `valueMissing` | Trường `required` nhưng chưa có giá trị. |
| `rangeUnderflow` | Giá trị số nhỏ hơn `min`. |
| `rangeOverflow` | Giá trị số lớn hơn `max`. |
| `stepMismatch` | Giá trị số không phù hợp `step` và step base. |
| `badInput` | Giao diện đang có đầu vào không thể chuyển thành giá trị số hợp lệ trong một số trường hợp. |
| `customError` | Script đã đặt thông báo lỗi bằng `setCustomValidity()`. |
| `valid` | Không có ràng buộc áp dụng nào bị vi phạm. |

Ví dụ đọc trạng thái:

~~~javascript
const quantity = document.querySelector("#quantity");

if (quantity) {
  console.log(quantity.validity.valueMissing);
  console.log(quantity.validity.rangeUnderflow);
  console.log(quantity.validity.rangeOverflow);
  console.log(quantity.validity.stepMismatch);
  console.log(quantity.validity.badInput);
  console.log(quantity.checkValidity());
}
~~~

`checkValidity()` cho biết tính hợp lệ theo các ràng buộc trình duyệt đang áp dụng; `reportValidity()` có thể yêu cầu trình duyệt hiển thị thông báo cho người dùng. Nội dung thông báo và kiểu giao diện khác nhau tùy môi trường.

`novalidate` trên `form` có thể tắt bước kiểm tra ràng buộc tương tác mặc định khi gửi biểu mẫu; nó **không làm dữ liệu tự trở nên hợp lệ**. Người phát triển có thể gửi request trực tiếp, sửa DOM hoặc bỏ qua giao diện kiểm tra; vì vậy **máy chủ luôn phải kiểm tra lại**.

## 5. `<input type="range">`: chọn mức tương đối trong một khoảng

`type="range"` thường được hiển thị như một **thanh trượt** (*slider*). Nó thích hợp khi người dùng cảm nhận giá trị trên một dải và **không bắt buộc gõ đúng số**.

~~~html
<label for="priority">Mức ưu tiên (0 đến 10)</label>
<input
  id="priority"
  name="priority"
  type="range"
  min="0"
  max="10"
  step="1"
  value="5">
<p>0 = thấp nhất; 10 = cao nhất.</p>
~~~

Các thành phần:

- `label` cung cấp tên “Mức ưu tiên” cho điều khiển.
- `min` và `max` đặt hai đầu thang đo, `step` đặt các nấc.
- `value="5"` cung cấp **giá trị mặc định**.
- Dòng mô tả giải thích ý nghĩa của hai đầu; không buộc người dùng suy đoán từ thanh màu.
- Khi người dùng gửi biểu mẫu chứa điều khiển có `name="priority"`, giá trị số hiện tại được gửi dưới dạng **chuỗi ký tự biểu diễn số**.

### Khác với `number` ở hành vi nhập liệu

| Đặc điểm | `type="number"` | `type="range"` |
| --- | --- | --- |
| Ý định thường gặp | Nhập một số chính xác. | Chọn vị trí/mức độ tương đối. |
| Giao diện | Ô nhập có thể có nút tăng/giảm. | Thường là thanh trượt. |
| Để trống | Có thể trống nếu không `required`. | Thông thường luôn có một giá trị số, kể cả khi không khai báo `value`. |
| Sai `min`/`max` do gõ | Có thể tạo trạng thái không hợp lệ. | Người dùng thường không thể kéo ra ngoài miền; trình duyệt chuẩn hóa giá trị. |
| Chính xác khi chọn nhanh | Phù hợp với một giá trị cụ thể. | Không lý tưởng nếu thang dài hoặc cần nhập số thập phân chính xác. |
| `required` | Hữu ích nếu cần bắt buộc nhập. | Thường không có ý nghĩa: range đã có giá trị. |
| Cách dùng thuận tiện | Số lượng, điểm số, số đo. | Cường độ, ưu tiên, mức điều chỉnh. |

Nếu không chỉ định `min`/`max` cho range, các giá trị mặc định thường là **0** và **100**; nếu không chỉ định `step`, mặc định là **1**. Khi không có `value`, trình duyệt chọn một giá trị mặc định phù hợp trong khoảng, thường ở giữa và căn theo các mốc; đừng dựa vào giả định “range sẽ trống cho đến khi người dùng kéo”.

### Chọn thang đo có nhãn rõ nghĩa

Với một thanh chọn mức khó từ 1 đến 5:

~~~html
<label for="difficulty">Độ khó mong muốn (1 đến 5)</label>
<input
  id="difficulty"
  name="difficulty"
  type="range"
  min="1"
  max="5"
  step="1"
  value="3"
  aria-describedby="difficulty-hint">
<p id="difficulty-hint">1 = rất dễ; 3 = trung bình; 5 = rất khó.</p>
~~~

`aria-describedby` liên kết nội dung mô tả có ID với điều khiển để cung cấp **ngữ cảnh bổ sung** cho công nghệ hỗ trợ. `label` vẫn là **tên**, còn đoạn `p` diễn giải **ý nghĩa của thang**.

Trình duyệt và công nghệ hỗ trợ thường có thể công bố tên, giá trị hiện tại, min/max của range, nhưng cách đọc và phím tắt cụ thể cần được thử trên thiết bị mục tiêu. Các phím mũi tên thường thay đổi giá trị theo nấc; một số môi trường hỗ trợ Home/End hoặc Page Up/Page Down. **Không giả định bộ phím hoàn toàn giống nhau ở mọi browser**.

## 6. Hiển thị giá trị của thanh trượt bằng `output`

Một thanh trượt có thể khó đọc số hiện tại bằng mắt. `<output>` là phần tử HTML có ngữ nghĩa biểu diễn **kết quả của một phép tính hoặc thao tác**, phù hợp để hiển thị giá trị liên quan.

~~~html
<form action="/ket-qua" method="get">
  <label for="energy">Mức năng lượng (0 đến 10)</label>
  <input id="energy"
         name="energy"
         type="range"
         min="0"
         max="10"
         step="1"
         value="5">
  <p>Giá trị mặc định: 5. Số 0 là thấp nhất, 10 là cao nhất.</p>
  <output id="energy-output" for="energy" aria-live="off"></output>
  <button type="submit">Gửi mức đã chọn</button>
</form>
~~~

~~~javascript
const slider = document.querySelector("#energy");
const output = document.querySelector("#energy-output");

if (slider && output) {
  function updateOutput() {
    output.textContent = "Mức đang chọn: " + slider.value + "/10";
  }

  slider.addEventListener("input", updateOutput);
  updateOutput();
}
~~~

Giải thích:

- `output for="energy"` biểu thị kết quả liên quan đến phần tử có ID `energy`. Nó **không tự cập nhật chữ** khi thanh trượt đổi; mã JavaScript thực hiện việc đó.
- `slider.value` là **chuỗi**, dù đây là range.
- Sự kiện `input` thường phát ra trong khi người dùng điều chỉnh; `change` thường được dùng khi giá trị đã được xác nhận/thay đổi hoàn tất theo cơ chế điều khiển. Tần suất và thời điểm sự kiện phụ thuộc trình duyệt.
- `aria-live="off"` ở ví dụ nhằm tránh tự động đọc liên tục một vùng đầu ra mỗi lần kéo một nấc. Bản thân thanh trượt đã có giá trị có thể được công nghệ hỗ trợ thông báo. Hãy kiểm thử thực tế trước khi thêm cơ chế live region.
- Khi JavaScript **không chạy**, thanh `range` và nút gửi **vẫn hoạt động**; dòng mô tả giá trị mặc định không tự biến thành giá trị hiện tại. `output` rỗng tránh hiển thị một số cũ sau khi người dùng kéo.
- `output` được liên kết với `form` nhưng **không phải trường dữ liệu được gửi** như `input name="energy"`; máy chủ nhận giá trị từ input có `name`.

Nếu ứng dụng yêu cầu người dùng **đọc chính xác con số bằng mắt trước khi gửi** mà không phụ thuộc JavaScript, cân nhắc dùng `number` hoặc danh sách lựa chọn có giá trị hiển thị trực tiếp thay vì chỉ dùng range.

### Tại sao không cập nhật `aria-valuetext` cho mọi nấc?

`aria-valuetext` có thể hữu ích khi một con số đại diện cho **nhãn có ý nghĩa đặc biệt** (ví dụ 1 = “Rất thấp”, 2 = “Thấp”…). Nhưng khi thông tin vốn là một giá trị số đơn giản, thường không cần thêm. Nếu dùng nhãn bằng ARIA, phải giữ nó **đồng bộ với giá trị thực**, tránh công nghệ hỗ trợ nghe “Rất thấp” trong lúc thanh đã chuyển sang mức 5.

Nếu dải chỉ gồm vài tên gọi rời rạc như “Thấp”, “Trung bình”, “Cao”, radio hoặc `select` thường là lựa chọn rõ nghĩa và ít phải bảo trì hơn.

## 7. `<select>`: chọn một giá trị số trong tập cố định

Giả sử khóa học chỉ bán gói **4, 8 hoặc 12 buổi**. Một ô number có thể khiến người dùng nghĩ được nhập 6 hoặc 10 buổi, rồi bị từ chối sau. `select` cho biết ngay những phương án hợp lệ:

~~~html
<label for="sessions">Số buổi học</label>
<select id="sessions" name="sessions" required>
  <option value="" disabled selected>Chọn số buổi</option>
  <option value="4">4 buổi</option>
  <option value="8">8 buổi</option>
  <option value="12">12 buổi</option>
</select>
~~~

Ở đây:

- Mỗi `option value` là **chuỗi đại diện số** mà biểu mẫu sẽ gửi, chẳng hạn `sessions=8`.
- Chữ “8 buổi” là **nhãn hiển thị cho người dùng**, rõ hơn chỉ viết “8”.
- `option value=""` làm lựa chọn khởi đầu chưa có giá trị; với `required`, người dùng cần chọn một lựa chọn hợp lệ.
- `disabled selected` ở option gợi ý người dùng phải chọn mục khác. Trong ứng dụng cần cho phép bỏ chọn trở lại, có thể dùng lựa chọn placeholder không `disabled` nhưng vẫn `value=""`.
- `select` cung cấp cơ chế bàn phím và tương tác gốc; không cần viết script để dựng menu mở/đóng thông thường.

Máy chủ **không nên tin** rằng giá trị gửi đến chắc chắn thuộc `{"4", "8", "12"}`. Dữ liệu có thể bị sửa qua DevTools hoặc gửi request thủ công; phải kiểm tra tập lựa chọn cho phép ở phía máy chủ.

### Tên lựa chọn có thể giàu thông tin hơn con số

~~~html
<label for="support-level">Gói hỗ trợ</label>
<select id="support-level" name="support_level">
  <option value="1">Mức 1 — Tự học</option>
  <option value="2">Mức 2 — Có phản hồi theo tuần</option>
  <option value="3">Mức 3 — Có buổi hướng dẫn riêng</option>
</select>
~~~

`1`, `2`, `3` là **mã số** để xử lý, nhưng người dùng cần biết ý nghĩa của mỗi mã. Nếu giá trị là **mã định danh** chứ không phải lượng cần tính toán, việc dùng select với nhãn rõ nghĩa vẫn hợp lý; không nhất thiết đưa mã đó vào `input type=number`.

## 8. Radio: vài lựa chọn số cần nhìn thấy cùng lúc

Khi có hai đến năm lựa chọn ngắn, nhóm radio có thể giúp người dùng **so sánh các phương án** mà không mở danh sách.

~~~html
<fieldset>
  <legend>Số buổi học mong muốn</legend>

  <label>
    <input type="radio" name="sessions" value="4" required>
    4 buổi
  </label>

  <label>
    <input type="radio" name="sessions" value="8">
    8 buổi
  </label>

  <label>
    <input type="radio" name="sessions" value="12">
    12 buổi
  </label>
</fieldset>
~~~

Điểm quan trọng:

- Các radio có cùng `name="sessions"` tạo **một nhóm chọn duy nhất** trong cùng phạm vi biểu mẫu.
- `fieldset` và `legend` đặt **tên nhóm**; mỗi `label` đặt **tên của lựa chọn**.
- `required` trên một radio thuộc nhóm có thể khiến nhóm yêu cầu chọn ít nhất một phương án; trong dự án thật có thể khai báo nhất quán để dễ đọc mã.
- `value="4"` là dữ liệu gửi đi; chữ “4 buổi” mô tả ý nghĩa cho người đọc.
- Khi chọn radio khác trong cùng nhóm, radio trước được bỏ chọn theo hành vi gốc.

Nếu muốn có giá trị mặc định, dùng `checked` có chủ đích:

~~~html
<label><input type="radio" name="sessions" value="4"> 4 buổi</label>
<label><input type="radio" name="sessions" value="8" checked> 8 buổi</label>
<label><input type="radio" name="sessions" value="12"> 12 buổi</label>
~~~

`checked` cũng là thuộc tính Boolean: `checked="false"` **vẫn bật**. Để không chọn sẵn, bỏ `checked`; đừng tạo lựa chọn mặc định khiến người dùng vô tình đồng ý với một quyết định có tác động quan trọng.

### Nên chọn radio hay select?

| Tiêu chí | Radio | Select |
| --- | --- | --- |
| Số lựa chọn ít | Dễ nhìn tất cả lựa chọn cùng lúc. | Gọn, nhưng phải mở để so sánh. |
| Nhiều lựa chọn | Có thể làm biểu mẫu dài. | Thường tiết kiệm không gian hơn. |
| Lựa chọn có mô tả dài | Có thể trình bày mô tả ngay cạnh từng radio. | Option khó trình bày nhiều dòng hoặc thông tin phức tạp nhất quán. |
| Bàn phím và công nghệ hỗ trợ | Có cơ chế gốc với nhóm và nhãn phù hợp. | Có cơ chế gốc; cách mở/chuyển lựa chọn có thể khác theo thiết bị. |
| Giá trị gửi đi | Chuỗi từ radio đã chọn. | Chuỗi từ option đã chọn. |

Đừng xây một “select giả” bằng các `div` chỉ có `onclick` khi `select` gốc đã đáp ứng yêu cầu.

## 9. `<datalist>`: gợi ý các giá trị số, không phải khóa lựa chọn

Nếu vẫn muốn người dùng nhập số tùy ý, nhưng có vài mốc thường dùng, `datalist` có thể cung cấp **gợi ý** cho một input trong các trình duyệt có hỗ trợ.

~~~html
<label for="hours">Số giờ tự học mỗi tuần (0 đến 40)</label>
<input id="hours"
       name="hours"
       type="number"
       min="0"
       max="40"
       step="1"
       list="hour-suggestions">

<datalist id="hour-suggestions">
  <option value="5"></option>
  <option value="10"></option>
  <option value="20"></option>
</datalist>
~~~

Khác với `select`:

- `datalist` **không bắt buộc** người dùng chỉ chọn `5`, `10` hoặc `20`.
- Người dùng vẫn có thể nhập `12`, nếu `min`/`max`/`step` cho phép.
- Giao diện gợi ý, phím điều khiển và mức hỗ trợ với `type="number"` khác nhau giữa trình duyệt.
- Nếu ứng dụng chỉ chấp nhận các giá trị cố định, hãy dùng `select`/radio và kiểm tra phía máy chủ thay vì coi datalist là một whitelist.

### Các mốc đánh dấu trên range

~~~html
<label for="progress">Mức tiến độ (0 đến 100)</label>
<input type="range"
       id="progress"
       name="progress"
       min="0"
       max="100"
       step="25"
       value="50"
       list="progress-steps">

<datalist id="progress-steps">
  <option value="0" label="0%"></option>
  <option value="25" label="25%"></option>
  <option value="50" label="50%"></option>
  <option value="75" label="75%"></option>
  <option value="100" label="100%"></option>
</datalist>
~~~

Một số trình duyệt có thể hiển thị dấu nấc hoặc nhãn mốc, số khác có thể không. **Không dựa duy nhất vào hình dạng tick của datalist để giải thích thang đo**. Nếu các mốc thật sự có ý nghĩa, hãy đặt lời mô tả bằng văn bản gần điều khiển.

## 10. `value` là chuỗi; `valueAsNumber` là phép đọc số từ DOM

Ngay cả khi input có `type="number"` hoặc `type="range"`, thuộc tính DOM `input.value` vẫn thường là **chuỗi ký tự**. `input.valueAsNumber` cho giá trị số JavaScript nếu có thể chuyển đổi; khi không có giá trị số hợp lệ, nó có thể là `NaN`.

~~~html
<label for="price">Chi phí dự kiến (nghìn đồng)</label>
<input id="price"
       name="price"
       type="number"
       min="0"
       max="1000"
       step="10">
~~~

~~~javascript
const price = document.querySelector("#price");

if (price) {
  console.log(price.value);         // Chuỗi, ví dụ "120"
  console.log(price.valueAsNumber); // Số, ví dụ 120; NaN nếu trống

  const number = price.valueAsNumber;

  if (price.value !== "" && Number.isFinite(number) && price.checkValidity()) {
    console.log("Giá trị hợp lệ:", number);
  } else {
    console.log("Chưa có số hợp lệ theo ràng buộc.");
  }
}
~~~

### Vì sao phải kiểm tra rỗng?

`Number("")` trong JavaScript trả về **0**, nhưng người dùng để trống một ô không nhất thiết muốn chọn số 0. Vì vậy, nếu xử lý bằng `Number(input.value)`, hãy kiểm tra chuỗi rỗng **trước khi chuyển đổi**. `valueAsNumber` giảm nguy cơ hiểu nhầm này vì không có giá trị số sẽ cho `NaN`, nhưng vẫn phải kiểm tra `min`, `max`, `step` và quy tắc nghiệp vụ.

### `select` và radio vẫn gửi giá trị dạng chuỗi

~~~html
<select id="sessions-demo" name="sessions">
  <option value="4">4 buổi</option>
  <option value="8">8 buổi</option>
</select>
~~~

~~~javascript
const sessions = document.querySelector("#sessions-demo");

if (sessions) {
  console.log(sessions.value);         // "4" hoặc "8", dạng chuỗi
  const value = Number(sessions.value); // Chuyển sang số khi cần
  console.log(value);
}
~~~

Nhớ rằng phía máy chủ nhận dữ liệu biểu mẫu theo **chuỗi** và phải tự chuyển/kiểm tra theo kiểu dữ liệu mong đợi. Đừng dùng `parseInt()` hoặc `parseFloat()` một cách thiếu kiểm tra với chuỗi như `"8abc"`, vì chúng có thể đọc được phần đầu rồi bỏ qua phần còn lại.

### Tăng/giảm bằng API

Với input number/range phù hợp, DOM hỗ trợ `stepUp()` và `stepDown()`:

~~~javascript
const quantity = document.querySelector("#participants");

if (quantity) {
  try {
    quantity.stepUp();   // Yêu cầu tăng theo bước được khai báo
    quantity.stepDown(); // Yêu cầu giảm theo bước được khai báo
  } catch (error) {
    console.error("Không thể thay đổi theo bước:", error);
  }
}
~~~

Phương thức có thể thất bại hoặc không phù hợp trong một số cấu hình, chẳng hạn trường sử dụng `step="any"`. Khi chỉ cần thao tác bình thường, ưu tiên điều khiển gốc thay vì thêm nút tăng/giảm riêng.

## 11. Kiểm tra ở trình duyệt khác với kiểm tra trên máy chủ

HTML cung cấp **constraint validation** để người dùng phát hiện lỗi sớm, nhưng không phải rào chắn bảo mật. Máy chủ cần xử lý các trường hợp:

- Giá trị **không được gửi** (khác với gửi số 0).
- Chuỗi không thể chuyển thành số hợp lệ.
- Số nằm ngoài `min`/`max`, không phù hợp `step` hoặc sai đơn vị.
- Giá trị không có trong tập cho phép của `select`/radio.
- Giá trị thập phân có sai số, độ chính xác hoặc quy tắc làm tròn không phù hợp.
- Dữ liệu bị sửa bằng công cụ phát triển, script hoặc request thủ công.

Ví dụ số người tham gia 1–20, nguyên:

~~~text
Quy tắc máy chủ:
1. Trường participants phải hiện diện.
2. Chuyển giá trị sang kiểu số theo cú pháp được chấp nhận.
3. Yêu cầu là số nguyên.
4. Kiểm tra 1 <= participants <= 20.
5. Nếu không đạt, trả lỗi có thông điệp rõ và giữ dữ liệu có thể sửa.
~~~

**Chú ý với số tiền:** `input type="number"` có thể phù hợp cho việc nhập con số, nhưng không quyết định cách lưu trữ và tính toán tiền tệ. Tránh tự tin dùng số thực nhị phân của JavaScript cho mọi phép tính cần độ chính xác tuyệt đối; hãy áp dụng kiểu số thập phân chính xác, đơn vị nhỏ nhất hoặc quy tắc tính phía máy chủ theo yêu cầu nghiệp vụ.

### Trả lỗi theo cách người dùng hiểu

Khi hiển thị lỗi ở trang kết quả do máy chủ trả, cần có **văn bản lỗi gần trường**, ví dụ:

~~~html
<label for="people-server">Số người tham gia (1–20)</label>
<input id="people-server"
       name="participants"
       type="number"
       min="1"
       max="20"
       step="1"
       value="25"
       aria-invalid="true"
       aria-describedby="people-error">
<p id="people-error">Hãy nhập số nguyên từ 1 đến 20.</p>
~~~

`aria-invalid="true"` chỉ nên dùng khi trường **thực sự đang bị đánh dấu lỗi**, không đặt vĩnh viễn lên mọi input. `aria-describedby` gắn lời giải thích với trường. Phải tạo thông báo và giá trị đúng theo dữ liệu thực tế; HTML gốc không tự sinh đoạn `p` này.

## 12. Khả năng tiếp cận của các điều khiển số

Một điều khiển số dễ sử dụng cần đáp ứng nhiều lớp:

1. **Tên:** `label` gắn với `id`, hoặc `fieldset`/`legend` cho nhóm radio.
2. **Giới hạn:** nêu min/max/đơn vị bằng văn bản khi nó quan trọng; không chỉ giấu trong thuộc tính.
3. **Cách nhập:** giữ khả năng dùng bàn phím và điều khiển gốc, đặc biệt với range.
4. **Trạng thái:** lỗi rõ ràng; không chỉ đổi màu viền khi nhập sai.
5. **Khả năng nhìn và tương tác:** dấu focus, kích thước vùng điều khiển, tương phản và phóng to chữ.
6. **Khả năng hiểu số:** viết rõ “phần trăm”, “giờ”, “người” hoặc mức đánh giá; không dùng một con số không bối cảnh.

### Nhãn không thể được thay bằng placeholder

~~~html
<!-- Kém rõ và thiếu nhãn bền vững -->
<input type="number" placeholder="Số người">
~~~

~~~html
<!-- Tên điều khiển và phạm vi hiển thị rõ -->
<label for="people-accessible">Số người tham gia (1–20)</label>
<input id="people-accessible"
       type="number"
       name="participants"
       min="1"
       max="20"
       required>
~~~

`placeholder` có thể biến mất khi người dùng nhập và không luôn được công nghệ hỗ trợ công bố như một nhãn. Thậm chí khi trình duyệt hiển thị giá trị mặc định `10`, người dùng vẫn cần biết đó là **10 người**, **10%** hay **10 giờ**.

### Khi không nên dùng range

Tránh range nếu người dùng cần nhập **chính xác 327**, hoặc một số có độ chính xác đến hai chữ số thập phân trong một dải dài. Thanh trượt có thể khó thao tác chính xác trên màn hình cảm ứng hoặc với người vận động hạn chế. Khi nhu cầu chính là con số cụ thể, `number` hoặc một danh sách giá trị rời rạc thường tốt hơn. Nếu sản phẩm vẫn muốn range, hãy cân nhắc cung cấp **cách nhập số tương đương** và đồng bộ có kiểm thử.

### Đừng xóa các nút/điểm nhấn mặc định mà không có thay thế

Một số CSS có thể ẩn nút tăng/giảm của `number` hoặc làm thanh range trông khác hẳn điều khiển thông thường. Điều đó có thể giảm khả năng nhận diện và thao tác. Không chỉ kiểm tra bằng chuột: hãy dùng Tab, phím mũi tên, phóng to trang và, khi có điều kiện, trình đọc màn hình.

## 13. Ví dụ trang hoàn chỉnh có thể gửi khi JavaScript bị lỗi

Một trang tìm gói học phù hợp có ba loại giá trị số:

- **Số người**: cần chính xác 1–20 → `number`.
- **Số buổi**: chỉ có ba gói 4, 8, 12 → `select`.
- **Mức thử thách**: thang cảm nhận 0–10 → `range`.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tìm gói học HTML phù hợp</title>
    <style>
      label, select, input, button {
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
      <h1>Tìm gói học HTML phù hợp</h1>
      <p>Chọn các giá trị để tìm gói học đáp ứng nhu cầu.</p>

      <form action="/goi-hoc" method="get">
        <div class="field">
          <label for="group-size">Số người tham gia (1–20)</label>
          <input id="group-size"
                 name="participants"
                 type="number"
                 min="1"
                 max="20"
                 step="1"
                 required>
        </div>

        <div class="field">
          <label for="lesson-count">Số buổi học</label>
          <select id="lesson-count" name="sessions" required>
            <option value="" disabled selected>Chọn số buổi</option>
            <option value="4">4 buổi</option>
            <option value="8">8 buổi</option>
            <option value="12">12 buổi</option>
          </select>
        </div>

        <div class="field">
          <label for="challenge">Mức thử thách mong muốn (0–10)</label>
          <input id="challenge"
                 name="challenge"
                 type="range"
                 min="0"
                 max="10"
                 step="1"
                 value="5"
                 aria-describedby="challenge-hint">
          <p id="challenge-hint">
            0 = rất nhẹ; 5 = vừa phải; 10 = thử thách cao.
          </p>
        </div>

        <button type="submit">Tìm gói học</button>
      </form>
    </main>
  </body>
</html>
~~~

Các điểm cần thấy:

- Cả ba điều khiển có **`name`**, nên biểu mẫu có thể gửi `participants`, `sessions` và `challenge` mà **không cần JavaScript**.
- Các nhãn dùng `label for`/`id` để công nghệ hỗ trợ biết người dùng đang điều chỉnh gì.
- `range` có giá trị mặc định `5`, nhưng người dùng có thể thay đổi. Tên và mô tả thang cung cấp ý nghĩa ngay cả khi không có con số `output` cập nhật tự động.
- `select` cho thấy ba phương án cụ thể; `required` ngăn gửi lựa chọn placeholder trống theo cơ chế trình duyệt.
- `number` cho phép giá trị cụ thể và có min/max/step; máy chủ phải kiểm tra lại.
- CSS chỉ định dạng; khi stylesheet lỗi, biểu mẫu vẫn có cấu trúc và cơ chế gửi HTML gốc.
- `/goi-hoc` là đường dẫn giả định: để tính năng thực sự hoạt động, máy chủ phải triển khai tuyến nhận các tham số và trả về kết quả phù hợp.

Vì đây là biểu mẫu **tìm/lọc** không thay đổi dữ liệu, `GET` là lựa chọn hợp lý; nếu chức năng chuyển thành tạo đơn đăng ký hoặc xử lý thông tin nhạy cảm, cần thiết kế phương thức, bảo vệ và quyền riêng tư phù hợp.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao gây vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng `type="number"` cho mã bưu chính hoặc số điện thoại. | Có thể làm mất số 0 đầu, không phù hợp chuỗi có dấu +/dấu cách. | Dùng `text`/`tel` và ràng buộc định dạng đúng nghiệp vụ. |
| Nghĩ `min`/`max` luôn ngăn người dùng gõ số ngoài khoảng. | Có thể nhập nhưng trạng thái bị đánh dấu không hợp lệ. | Kiểm tra constraint validation và phản hồi rõ. |
| Dùng `step="1"` rồi mong chấp nhận giá trị `2.5` bất kỳ. | Có thể gặp `stepMismatch`. | Dùng `step` phù hợp hoặc `any` khi thật sự cho phép mọi số thập phân. |
| Đặt `min="1" step="2"` nhưng cho rằng số 2 hợp lệ. | Các mốc là 1, 3, 5… | Xem step base và điều chỉnh min/step theo ý định. |
| Nghĩ `type="number"` chỉ nhận các chữ số 0–9. | Giá trị số có thể âm, thập phân; giao diện nhập thay đổi theo locale. | Phân biệt số đo với chuỗi định danh và kiểm tra dữ liệu thật. |
| Dùng range cho một giá trị cần chính xác đến từng chữ số. | Thanh trượt khó chọn chính xác. | Dùng number hoặc lựa chọn rời rạc. |
| Viết `required` trên range để yêu cầu người dùng phải kéo. | Range có giá trị mặc định; không chứng minh người dùng đã tương tác. | Nếu cần xác nhận chủ động, dùng lựa chọn có trạng thái chưa chọn hoặc bước xác nhận riêng. |
| Chỉ có `placeholder` mà không có `label`. | Mất tên rõ ràng, khó dùng với công nghệ hỗ trợ. | Thêm label tường minh. |
| `select` với ba giá trị nhưng không có `name`. | Trường không được gửi theo cách thông thường. | Đặt `name` cho select. |
| Nghĩ `datalist` giới hạn người dùng ở các option. | Datalist chỉ gợi ý; người dùng có thể nhập giá trị khác. | Dùng select/radio nếu chỉ chấp nhận một tập đóng. |
| Hiển thị số hiện tại của range bằng `output` nhưng quên cập nhật. | Văn bản có thể khác giá trị điều khiển. | Cập nhật bằng JS có kiểm tra; hoặc chọn điều khiển hiển thị số rõ ngay trong HTML. |
| Dùng `Number("")` rồi xem ô trống là 0. | Sai dữ liệu vì người dùng chưa nhập. | Kiểm tra trống trước khi chuyển kiểu. |
| Coi giá trị biểu mẫu là số an toàn vì input có type number. | Request có thể bị sửa; lỗi nghiệp vụ hoặc bảo mật. | Kiểm tra lại kiểu, khoảng, bước và tập lựa chọn ở máy chủ. |
| Ẩn toàn bộ điều khiển gốc và chỉ dùng `div onclick`. | Khó thao tác bằng bàn phím và khi script lỗi. | Giữ điều khiển HTML gốc hoặc xây UI có đầy đủ ngữ nghĩa/trạng thái. |

## 15. Kiểm thử trong trình duyệt và với công nghệ hỗ trợ

### Kiểm tra theo từng loại điều khiển

**Number:**

1. Để trống trường `required`, thử gửi; quan sát thông báo.
2. Nhập số nhỏ hơn `min`, lớn hơn `max` và không khớp `step`.
3. Kiểm tra giá trị thập phân và dấu phân cách trong các môi trường ngôn ngữ khác nhau.
4. Thử phím Tab, mũi tên và nhập bằng bàn phím trên điện thoại.
5. Quan sát trạng thái `validity` bằng Developer Tools khi cần.

**Range:**

1. Kiểm tra giá trị mặc định khi trang mới tải.
2. Dùng bàn phím thay vì kéo bằng chuột; quan sát các mốc min/max/step.
3. Thử một dải dài và đánh giá có cần thao tác nhập chính xác hơn không.
4. Nếu có `output`, kiểm tra cập nhật khi kéo, khi thay đổi từ bàn phím và khi JS tắt.
5. Xác định nhãn và lời mô tả thang có giúp hiểu ý nghĩa “0”, “5”, “10” không.

**Select/radio:**

1. Kiểm tra `name`, `value` và nhãn từng option.
2. Kiểm tra `required` hoặc trạng thái chưa chọn.
3. Thử lựa chọn bằng bàn phím và trình đọc màn hình khi có điều kiện.
4. Gửi request bằng giá trị ngoài tập cho phép trong môi trường kiểm thử để xác nhận máy chủ từ chối.

### Xem các thuộc tính bằng JavaScript

~~~javascript
const allControls = document.querySelectorAll(
  'input[type="number"], input[type="range"], select'
);

for (const control of allControls) {
  console.log({
    tag: control.tagName,
    name: control.name,
    type: control.type,
    value: control.value,
    min: "min" in control ? control.min : undefined,
    max: "max" in control ? control.max : undefined,
    step: "step" in control ? control.step : undefined
  });
}
~~~

Script này chỉ **quan sát DOM và dữ liệu**, không tự đánh giá toàn bộ khả năng tiếp cận. Một bảng Accessibility trong Developer Tools hoặc trình đọc màn hình sẽ cho biết tên và trạng thái được công nghệ hỗ trợ trình bày ra sao.

### Kiểm thử khi CSS hoặc JavaScript gặp lỗi

Hãy mở trang ví dụ và lần lượt chặn stylesheet, vô hiệu hóa JavaScript:

- `label`, `input`, `select` và nút `submit` có còn hiện và thao tác được không?
- Dữ liệu có thể gửi đến tuyến xử lý máy chủ không?
- Các ràng buộc HTML có còn hoạt động trong trình duyệt không?
- Có phần thông tin thiết yếu nào chỉ được tạo ra từ JavaScript hoặc CSS không?
- Với range, nhãn và mô tả thang có đủ hiểu khi giá trị `output` động không xuất hiện không?

Nếu người dùng cần xem **con số hiện tại chính xác** trước khi gửi trong chế độ không JavaScript, một thanh range thuần túy có thể chưa đáp ứng nhu cầu đó. Hãy sửa thiết kế điều khiển, không chỉ thêm chữ “Tốt nhất nên bật JavaScript”.

## 16. Bài tập thực hành

### Bài 1 — Chọn điều khiển hợp lý

Chọn number, range, select/radio hoặc text/tel cho các trường hợp:

1. Số lượng bản in: số nguyên từ 1 đến 100.
2. Mức hài lòng trong khoảng 0–10, chủ yếu dùng để chọn nhanh.
3. Số buổi học chỉ được chọn 4, 8 hoặc 12.
4. Mã bưu chính gồm năm chữ số có thể bắt đầu bằng số 0.
5. Giá trị đo từ 0 đến 10, chấp nhận bước 0,25 và phải nhập chính xác.

Nêu ít nhất một thuộc tính quan trọng cho từng điều khiển.

### Bài 2 — Tính giá trị hợp lệ theo `step`

Cho:

~~~html
<input type="number" name="x" min="1" max="9" step="2" required>
~~~

Hãy xác định những giá trị **1, 2, 3, 4, 9, 10** hợp lệ hay không và lý do. Nếu muốn nhận **2, 4, 6, 8** nhưng không nhận số lẻ, bạn cần đổi `min` và `step` thế nào?

### Bài 3 — Sửa ô nhập số thập phân

Một bài đo nhiệt độ cho phép từ -10 đến 40 °C, theo nấc 0,5. Mã hiện tại:

~~~html
<input type="number" name="temperature" min="-10" max="40">
~~~

Hãy thêm `label`, `id` và thuộc tính cần thiết để `-1.5` và `23.5` là giá trị hợp lệ; giải thích tại sao mặc định `step="1"` không phù hợp.

### Bài 4 — Viết thanh trượt có mô tả và kết quả

Tạo HTML cho mức ưu tiên 0–10, `value="5"`, `step="1"`, có nhãn, đoạn giải thích đầu/thang cuối và `output`. Viết JavaScript cập nhật văn bản trong `output` khi người dùng kéo hoặc dùng bàn phím. Chỉ ra giá trị nào được gửi khi biểu mẫu có `name="priority"`, và điều gì còn hoạt động nếu JS không chạy.

### Bài 5 — Chọn số buổi học từ tập đóng

Viết **hai phiên bản** biểu mẫu cho tập giá trị 4, 8, 12:

- Phiên bản A dùng `select` có `required` và lựa chọn bắt đầu chưa có giá trị.
- Phiên bản B dùng nhóm radio có `fieldset`/`legend`, không chọn sẵn, và yêu cầu phải chọn một.

Giải thích vì sao `datalist` không đủ để đảm bảo tập lựa chọn này.

### Bài 6 — Đọc giá trị DOM và phát hiện lỗi rỗng

Cho:

~~~html
<input id="quantity-lab"
       type="number"
       min="1"
       max="20"
       step="1">
~~~

Viết JavaScript đọc giá trị số một cách an toàn: nếu trường rỗng hoặc không hợp lệ, báo “Chưa có số hợp lệ”; nếu hợp lệ, in ra con số. Vì sao `Number(input.value)` trực tiếp có thể sai khi ô trống?

### Bài 7 — Phát hiện lỗi trong biểu mẫu

~~~html
<form action="/goi-hoc">
  <input type="number" name="postal_code" placeholder="Mã bưu chính">
  <input type="range" name="sessions" min="4" max="12" step="1" required>
  <select>
    <option value="4">4 buổi</option>
    <option value="8">8 buổi</option>
    <option value="12">12 buổi</option>
  </select>
  <button>Tìm gói học</button>
</form>
~~~

Yêu cầu thực là mã bưu chính **có thể bắt đầu bằng 0**, số buổi chỉ có 4/8/12 và cần chọn rõ ràng, không cần một thang mức độ. Hãy chỉ ra ít nhất năm vấn đề và viết lại biểu mẫu bằng các điều khiển thích hợp. Giả định biểu mẫu dùng để **tìm** gói học, nên được phép dùng `GET`.

### Đáp án tự đối chiếu

**Bài 1:**

1. `number` với `min="1" max="100" step="1"`, nhãn “Số bản in”.
2. `range` với `min="0" max="10" step="1"`, nhãn và lời giải thích các mốc.
3. `select` hoặc radio với `value="4"`, `"8"`, `"12"`, kèm tên lựa chọn “4 buổi”…; yêu cầu người dùng chọn nếu cần.
4. `text` với `inputmode="numeric"`, `pattern="[0-9]{5}"` nếu hệ thống thật chỉ chấp nhận năm chữ số; giữ dấu 0 đầu.
5. `number` với `min="0" max="10" step="0.25"`, ví dụ cho phép `3.75`.

**Bài 2:** `1`, `3` và `9` hợp lệ; `2` và `4` sai bước; `10` vượt `max`. Các số phù hợp là `1, 3, 5, 7, 9`. Nếu cần các mốc chẵn `2, 4, 6, 8` trong khoảng đã nêu, dùng `min="2" max="8" step="2"`.

**Bài 3:**

~~~html
<label for="temperature-lab">Nhiệt độ (°C, từ -10 đến 40)</label>
<input id="temperature-lab"
       type="number"
       name="temperature"
       min="-10"
       max="40"
       step="0.5">
~~~

Các giá trị `-1.5` và `23.5` khớp bước 0,5 từ mốc -10. Với bước mặc định 1 từ mốc -10, chỉ những giá trị nguyên theo mốc đó mới phù hợp.

**Bài 4:** Một cách viết:

~~~html
<form action="/ket-qua" method="get">
  <label for="priority-lab">Mức ưu tiên (0–10)</label>
  <input id="priority-lab"
         name="priority"
         type="range"
         min="0"
         max="10"
         step="1"
         value="5">
  <p>0 = thấp; 10 = cao.</p>
  <output id="priority-result" for="priority-lab" aria-live="off"></output>
  <button type="submit">Gửi mức ưu tiên</button>
</form>
~~~

~~~javascript
const priority = document.querySelector("#priority-lab");
const result = document.querySelector("#priority-result");

if (priority && result) {
  const render = () => {
    result.textContent = "Đang chọn: " + priority.value + "/10";
  };
  priority.addEventListener("input", render);
  render();
}
~~~

Giá trị được gửi bởi input có tên `priority`, dưới dạng chuỗi số hiện tại. Khi JS lỗi, thanh trượt và nút gửi vẫn sử dụng được, còn `output` không tự cập nhật; nếu bắt buộc hiển thị con số chính xác khi không có script, hãy dùng number hoặc chọn trực tiếp từ những option có nhãn.

**Bài 5:** Với select:

~~~html
<label for="sessions-lab">Số buổi học</label>
<select id="sessions-lab" name="sessions" required>
  <option value="" disabled selected>Chọn số buổi</option>
  <option value="4">4 buổi</option>
  <option value="8">8 buổi</option>
  <option value="12">12 buổi</option>
</select>
~~~

Với radio:

~~~html
<fieldset>
  <legend>Số buổi học</legend>
  <label><input type="radio" name="sessions" value="4" required> 4 buổi</label>
  <label><input type="radio" name="sessions" value="8"> 8 buổi</label>
  <label><input type="radio" name="sessions" value="12"> 12 buổi</label>
</fieldset>
~~~

`datalist` chỉ cung cấp đề xuất giá trị, không ngăn nhập một giá trị khác. `select`/radio thể hiện tập chọn đóng rõ ràng hơn, nhưng máy chủ vẫn kiểm tra lại `4/8/12`.

**Bài 6:**

~~~javascript
const input = document.querySelector("#quantity-lab");

if (input) {
  const value = input.valueAsNumber;

  if (
    input.value === "" ||
    !Number.isFinite(value) ||
    !input.checkValidity()
  ) {
    console.log("Chưa có số hợp lệ");
  } else {
    console.log("Số lượng:", value);
  }
}
~~~

`Number("")` trả về 0, nên nếu không kiểm tra trống, chương trình có thể hiểu một ô chưa nhập là người dùng đã chọn số 0.

**Bài 7:** Các vấn đề gồm: mã bưu chính không nên là number vì có thể có 0 đầu; thiếu nhãn cho cả hai điều khiển; range không phù hợp với tập ba số buổi cố định; `required` trên range không chứng minh đã chọn; select chưa có `name` nên không được gửi; select không bắt buộc chọn; range có thể gửi những giá trị 5, 6… ngoài tập mong muốn; hai điều khiển cùng mô tả số buổi gây mâu thuẫn. Một cách sửa:

~~~html
<form action="/goi-hoc" method="get">
  <label for="postal-lab">Mã bưu chính (5 chữ số)</label>
  <input id="postal-lab"
         name="postal_code"
         type="text"
         inputmode="numeric"
         pattern="[0-9]{5}"
         maxlength="5"
         required>

  <label for="session-lab">Số buổi học</label>
  <select id="session-lab" name="sessions" required>
    <option value="" disabled selected>Chọn số buổi</option>
    <option value="4">4 buổi</option>
    <option value="8">8 buổi</option>
    <option value="12">12 buổi</option>
  </select>

  <button type="submit">Tìm gói học</button>
</form>
~~~

Định dạng mã bưu chính năm chữ số chỉ là **giả định của bài tập**. Máy chủ vẫn phải kiểm tra dữ liệu và xử lý mọi request không hợp lệ.

## Ghi nhớ

- **`input type="number"`** phù hợp với giá trị số cần nhập chính xác; không dùng nó cho số điện thoại, mã bưu chính hoặc chuỗi định danh chỉ gồm chữ số.
- **`min`, `max`, `step`** cùng quyết định các giá trị hợp lệ. `step` mặc định của number là `1`; `step="any"` bỏ kiểm tra theo bước nhưng vẫn giữ giới hạn và yêu cầu giá trị số.
- **`input type="range"`** phù hợp với chọn mức tương đối. Nó thường có giá trị mặc định và không cần `required`; nếu cần con số chính xác, cân nhắc number hoặc một tập lựa chọn có nhãn.
- **`select` và radio** phù hợp với tập giá trị số cố định. `datalist` chỉ gợi ý, không giới hạn người dùng vào các giá trị đề xuất.
- `label`, `fieldset`/`legend` và lời giải thích đơn vị/thang đo giúp người dùng hiểu điều khiển; `output` hiển thị kết quả nhưng không tự cập nhật hay thay trường dữ liệu gửi đi.
- Giá trị biểu mẫu về cơ bản được truyền dạng **chuỗi**. Kiểm tra rỗng, chuyển kiểu và ràng buộc lại ở máy chủ, không chỉ trông chờ HTML hoặc JavaScript.
- Cung cấp điều khiển gốc và biểu mẫu có `action`/`method` hoạt động; khi CSS hay JavaScript gặp lỗi, người dùng vẫn nên nhập/chọn số và gửi yêu cầu bình thường.
