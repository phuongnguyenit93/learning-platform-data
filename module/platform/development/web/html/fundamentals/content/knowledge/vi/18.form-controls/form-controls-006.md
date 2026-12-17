# `select`, `option`, `optgroup` và lựa chọn một hoặc nhiều giá trị

Trong chương **Điều khiển biểu mẫu** của **WEB_HTML**, nhiều biểu mẫu yêu cầu người dùng chọn từ một tập giá trị đã xác định: khóa học muốn tham gia, địa điểm nhận hàng, phương thức liên hệ hoặc một số chủ đề quan tâm. HTML cung cấp `<select>` làm điều khiển lựa chọn, `<option>` biểu diễn từng giá trị và `<optgroup>` giúp nhóm những lựa chọn có liên quan.

Chọn đúng cấu trúc không chỉ tạo ra một danh sách thả xuống: nó giúp trình duyệt xây dựng DOM, cung cấp **tên và trạng thái điều khiển cho công nghệ hỗ trợ**, tạo dữ liệu gửi lên máy chủ và giữ chức năng cốt lõi khi CSS hoặc JavaScript không sẵn sàng. Bài này tập trung vào cách **chọn một hoặc nhiều giá trị**, cách biểu mẫu gửi các lựa chọn đó và cách kiểm tra chính xác trong trình duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết điều khiển `<select>` có `<label>`, `name` và các phần tử `<option>` mang giá trị có ý nghĩa.
- Dùng `<optgroup label="...">` để nhóm lựa chọn theo danh mục mà không biến tên nhóm thành một lựa chọn riêng.
- Phân biệt chọn **một giá trị** với chọn **nhiều giá trị** bằng `multiple`, hiểu tác dụng của `size`.
- Sử dụng đúng `selected`, `required`, `disabled` và `value`.
- Giải thích dữ liệu được gửi đi bằng GET/POST, đặc biệt khi `multiple` tạo **nhiều cặp tên–giá trị có cùng tên**.
- Đọc trạng thái lựa chọn qua `select.value`, `selectedOptions`, `options` và `FormData`.
- Kiểm tra bàn phím, khả năng tiếp cận, xác thực đầu vào và trải nghiệm khi JavaScript hoặc mạng gặp lỗi.

## 2. Ba phần tử làm ba việc khác nhau

| Phần tử | Vai trò | Điều cần nhớ |
|---|---|---|
| `<select>` | Tạo **điều khiển** chọn một hoặc nhiều mục. | Thường có `id` để gắn nhãn, `name` để gửi dữ liệu. |
| `<option>` | Biểu diễn **một lựa chọn có thể chọn** và giá trị tương ứng. | Giá trị gửi đi thường lấy từ `value`, không nhất thiết trùng chữ hiển thị. |
| `<optgroup>` | Nhóm các option dưới một **nhãn danh mục**. | Không phải một lựa chọn; `label` của nhóm không được gửi như giá trị. |

Một ví dụ ngắn:

```html
<label for="chu-de">Chủ đề muốn học</label>
<select id="chu-de" name="topic">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="javascript">JavaScript</option>
</select>
```

Phân tích:

1. `<label for="chu-de">` liên kết với `id="chu-de"` để người dùng biết đây là điều khiển gì.
2. `name="topic"` là **khóa gửi dữ liệu** khi form được submit, không phải tên hiển thị của điều khiển.
3. Mỗi `<option>` có một mã giá trị và một văn bản cho người đọc. Ví dụ chọn “JavaScript” sẽ cung cấp `javascript` dưới khóa `topic`.
4. Nếu không đặt `multiple`, điều khiển thường cho phép **một mục được chọn tại một thời điểm**.

Trong ví dụ trên chưa có thuộc tính `selected`. Đối với một `<select>` thông thường có các option hợp lệ, trình duyệt thường khởi tạo lựa chọn đầu tiên, tức “HTML”. Nếu muốn tránh việc người dùng gửi một giá trị mặc định mà chưa thực sự lựa chọn, hãy thêm **lời nhắc có giá trị rỗng** và `required` như ở phần tiếp theo.

## 3. Chọn một giá trị: `<select>` thông thường

### 3.1. Nhãn, giá trị và lựa chọn ban đầu

Ví dụ biểu mẫu chọn một hình thức học:

```html
<form action="/dang-ky" method="get">
  <label for="hinh-thuc">Hình thức học</label>
  <select id="hinh-thuc" name="mode" required>
    <option value="" selected>-- Chọn một hình thức --</option>
    <option value="online">Trực tuyến</option>
    <option value="onsite">Trực tiếp</option>
    <option value="hybrid">Kết hợp</option>
  </select>
  <button type="submit">Xem lớp phù hợp</button>
</form>
```

Điều này minh họa ba thuộc tính quan trọng:

- `required`: người dùng phải cung cấp một **giá trị hợp lệ không rỗng** trước khi gửi trong trường hợp này.
- `<option value="" selected>`: mục lời nhắc được chọn ban đầu nhưng có giá trị rỗng. Với cấu hình select một lựa chọn, kích thước hiển thị mặc định và option lời nhắc nằm ở đầu, điều khiển `required` sẽ coi trạng thái này là chưa hoàn thành.
- `<option value="online">Trực tuyến</option>`: văn bản giúp người dùng hiểu lựa chọn, còn giá trị `online` phù hợp để server xử lý.

Nếu người dùng chọn **Trực tuyến**, yêu cầu GET sẽ có tham số gần như `?mode=online`. Đường dẫn `/dang-ky` chỉ là ví dụ; máy chủ phải cung cấp trang xử lý thích hợp.

**Lưu ý:** nếu một lựa chọn **rỗng** mang ý nghĩa nghiệp vụ thực sự, đừng sử dụng nó làm giá trị của câu trả lời hợp lệ trong một select bắt buộc có lời nhắc rỗng. Hãy chọn mã cụ thể như `none` cho “Không có” hoặc “Chưa xác định” nếu đó là câu trả lời được phép gửi.

### 3.2. Thuộc tính `selected` biểu thị trạng thái mặc định

```html
<label for="ngon-ngu">Ngôn ngữ giao diện</label>
<select id="ngon-ngu" name="locale">
  <option value="vi" selected>Tiếng Việt</option>
  <option value="en">English</option>
  <option value="ja">日本語</option>
</select>
```

Thuộc tính `selected` trong HTML đặt **trạng thái chọn mặc định** của option. Nếu người dùng chuyển sang English, giá trị hiện tại của điều khiển đổi thành `en`; việc đó không nhất thiết xóa thuộc tính `selected` trong mã nguồn ban đầu.

Không nên gắn `selected` cho nhiều option trong một select **không có `multiple`** rồi kỳ vọng người dùng có thể chọn nhiều mục. Chọn nhiều phải được khai báo trên **select**, không phải bằng cách đánh dấu nhiều option.

### 3.3. Vì sao `value` và chữ hiển thị có thể khác?

```html
<option value="html-foundations">Nền tảng HTML</option>
```

`value="html-foundations"` là mã ổn định cho ứng dụng, còn “Nền tảng HTML” là nội dung hiển thị có thể dịch sang ngôn ngữ khác. Nếu `value` bị bỏ qua, giá trị của option thông thường được suy ra từ văn bản của option theo quy tắc HTML. Trong hệ thống thật, nên khai báo `value` tường minh khi server cần mã xác định, tránh phụ thuộc vào câu chữ của giao diện.

## 4. `<optgroup>`: nhóm lựa chọn theo chủ đề

Khi danh sách dài và có phân loại rõ ràng, `<optgroup>` giúp người dùng tìm mục đúng nhóm:

```html
<label for="khoa-hoc">Khóa học muốn đăng ký</label>
<select id="khoa-hoc" name="course" required>
  <option value="" selected>-- Chọn khóa học --</option>
  <optgroup label="Phát triển giao diện">
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </optgroup>
  <optgroup label="Lập trình">
    <option value="javascript">JavaScript</option>
    <option value="python">Python</option>
  </optgroup>
</select>
```

Ở đây:

- “Phát triển giao diện” và “Lập trình” là **nhãn nhóm**, không phải option có thể chọn.
- Người dùng chọn “CSS” thì biểu mẫu gửi giá trị `course=css`, **không gửi** tên nhóm “Phát triển giao diện”.
- `label` trên `<optgroup>` cung cấp tên cho nhóm; nó khác với `<label for="khoa-hoc">`, vốn là tên của **toàn bộ điều khiển select**.
- `<optgroup>` chỉ dùng để nhóm các option trong select; **không tạo nhóm optgroup lồng nhau**.

### 4.1. Vô hiệu hóa cả một nhóm

```html
<label for="chuong-trinh">Chương trình đang mở đăng ký</label>
<select id="chuong-trinh" name="program">
  <optgroup label="Đang tuyển sinh">
    <option value="web-html">HTML cơ bản</option>
    <option value="web-css">CSS cơ bản</option>
  </optgroup>
  <optgroup label="Chưa mở đăng ký" disabled>
    <option value="web-advanced">Web nâng cao</option>
    <option value="web-performance">Hiệu năng web</option>
  </optgroup>
</select>
```

`disabled` trên optgroup làm các option thuộc nhóm đó **không khả dụng để lựa chọn**. Điều này giúp thể hiện trạng thái “chưa mở” nhưng không thay thế lời giải thích bằng chữ. Trong ví dụ, nhãn “Chưa mở đăng ký” truyền đạt ý nghĩa của trạng thái, thay vì chỉ làm các mục có màu xám.

Nếu một khóa học chỉ tạm thời hết chỗ, cân nhắc thêm thông tin thời điểm mở lại hoặc một liên kết riêng để tìm hiểu. Đừng dùng select như nơi duy nhất truyền đạt nội dung quan trọng mà người dùng không thể truy cập.

### 4.2. Khi nào không cần `<optgroup>`?

Ba lựa chọn đơn giản “Nhỏ”, “Vừa”, “Lớn” thường không cần phân nhóm. Quá nhiều nhóm, mỗi nhóm chỉ có một mục, có thể làm giao diện dài hơn mà không giúp tìm kiếm. Với danh sách hàng trăm lựa chọn hoặc cấu trúc phân cấp sâu, hãy cân nhắc giao diện tìm kiếm hoặc bộ điều khiển thích hợp, thay vì ép một select dài xử lý mọi nhiệm vụ.

## 5. Chọn nhiều giá trị bằng `multiple`

Thông thường, `<select>` cho phép chọn **một** option. Khi khai báo `multiple`, người dùng có thể chọn **nhiều option trong cùng điều khiển**:

```html
<form action="/so-thich" method="get">
  <label for="chu-de-yeu-thich">Chủ đề quan tâm (chọn một hoặc nhiều)</label>
  <select
    id="chu-de-yeu-thich"
    name="topics"
    multiple
    size="5"
    required>
    <optgroup label="Giao diện">
      <option value="html">HTML</option>
      <option value="css">CSS</option>
    </optgroup>
    <optgroup label="Lập trình">
      <option value="javascript">JavaScript</option>
      <option value="python">Python</option>
      <option value="java">Java</option>
    </optgroup>
  </select>
  <p id="huong-dan-chon">
    Có thể chọn nhiều mục. Cách chọn nhiều phụ thuộc hệ điều hành,
    trình duyệt và thiết bị; nếu dùng bàn phím hoặc cảm ứng,
    hãy kiểm tra thao tác được hỗ trợ.
  </p>
  <button type="submit">Lưu chủ đề</button>
</form>
```

Trong đoạn trên:

- `multiple` là thuộc tính Boolean: **có mặt** nghĩa là bật chọn nhiều; không dùng `multiple="false"` để tắt, vì thuộc tính vẫn hiện diện.
- `size="5"` yêu cầu hiển thị khoảng **năm dòng lựa chọn** trong giao diện dạng danh sách; nó **không giới hạn** số mục được chọn là năm.
- `required` trên select multiple yêu cầu **ít nhất một giá trị phù hợp** được chọn, không có nghĩa phải chọn mọi mục.
- `name="topics"` là tên chung cho các giá trị được gửi khi chọn nhiều.

**Cải thiện accessibility:** trong biểu mẫu thực, nên liên kết lời hướng dẫn với select để công nghệ hỗ trợ có thể nhận được khi focus:

```html
<label for="chu-de-nang-cao">Chủ đề quan tâm (chọn nhiều nếu muốn)</label>
<select
  id="chu-de-nang-cao"
  name="topics"
  multiple
  size="4"
  aria-describedby="meo-chon-nhieu">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="javascript">JavaScript</option>
  <option value="accessibility">Khả năng tiếp cận</option>
</select>
<p id="meo-chon-nhieu">
  Trên máy tính, có thể cần giữ Ctrl/Command hoặc Shift khi chọn;
  cách thao tác thay đổi theo thiết bị và trình duyệt.
</p>
```

Không nên mặc định mọi người dùng đều biết cách giữ Ctrl/Command khi chọn nhiều. Với danh sách ít mục và yêu cầu tương tác thường xuyên trên di động, **một nhóm checkbox** có thể dễ sử dụng hơn; nhóm checkbox cũng cần được đặt tên bằng `<fieldset>`/`<legend>`.

### 5.1. `size` không đồng nghĩa `multiple`

```html
<!-- Hiện nhiều dòng nhưng chỉ chọn một giá trị -->
<select name="level" size="3">
  <option value="basic">Cơ bản</option>
  <option value="intermediate">Trung cấp</option>
  <option value="advanced">Nâng cao</option>
</select>
```

Đây vẫn là **select chọn một giá trị** vì không có `multiple`. Thuộc tính `size` chỉ tác động đến số dòng hiển thị trong giao diện truyền thống của select, còn `multiple` mới thay đổi số lượng lựa chọn có thể cùng được chọn.

## 6. Dữ liệu được gửi khi có một hoặc nhiều lựa chọn

Với biểu mẫu GET, trình duyệt tạo các cặp **tên–giá trị** từ các điều khiển đủ điều kiện và đưa chúng vào URL truy vấn. Với POST, các cặp đó được đưa vào phần nội dung yêu cầu theo kiểu mã hóa của form.

### 6.1. Chọn một: một cặp tên–giá trị

```html
<form action="/loc-khoa-hoc" method="get">
  <label for="trinh-do">Trình độ</label>
  <select id="trinh-do" name="level">
    <option value="basic">Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </select>
  <button type="submit">Lọc khóa học</button>
</form>
```

Nếu chọn “Nâng cao”, URL truy vấn có thể là:

```text
/loc-khoa-hoc?level=advanced
```

Ứng dụng server sử dụng `level=advanced` để chọn kết quả. Nếu URL `/loc-khoa-hoc` không tồn tại trên server, HTML không tự xử lý lọc.

### 6.2. Chọn nhiều: nhiều cặp trùng tên

```html
<form action="/loc-bai-hoc" method="get">
  <label for="chu-de-loc">Lọc theo chủ đề (chọn nhiều)</label>
  <select id="chu-de-loc" name="topics" multiple size="3">
    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
    <option value="javascript" selected>JavaScript</option>
  </select>
  <button type="submit">Áp dụng bộ lọc</button>
</form>
```

Nếu HTML và JavaScript đang được chọn, truy vấn tương ứng có thể là:

```text
/loc-bai-hoc?topics=html&topics=javascript
```

HTML có thể gửi **nhiều cặp có cùng `name`**. Không bắt buộc đặt tên `topics[]` để trình duyệt gửi nhiều giá trị; một số hệ thống server dùng dấu ngoặc vuông theo **quy ước xử lý riêng**, nhưng đó không phải yêu cầu của phần tử select trong HTML. Khi thiết kế API, hãy thống nhất cách parser của server nhận và kiểm tra danh sách giá trị.

Nếu select multiple **không có option nào được chọn**, thông thường không có cặp `topics=...` tương ứng trong dữ liệu gửi. Điều này khác với gửi `topics=""`; ứng dụng server nên phân biệt rõ tùy quy tắc nghiệp vụ.

### 6.3. Điều khiển bị vô hiệu hóa có được gửi không?

Các điều khiển `disabled` thông thường **không tham gia gửi dữ liệu**:

```html
<label for="dia-diem">Địa điểm</label>
<select id="dia-diem" name="location" disabled>
  <option value="hcm" selected>TP. Hồ Chí Minh</option>
</select>
```

`name="location"` hiện diện nhưng select này bị disabled, nên dữ liệu `location=hcm` không được gửi cùng form. Cần phân biệt:

- `disabled` trên **select**: vô hiệu hóa toàn bộ điều khiển và loại nó khỏi dữ liệu form.
- `disabled` trên **option**: mục đó không khả dụng để người dùng chọn và không đóng góp một giá trị gửi hợp lệ.
- `disabled` trên **optgroup**: các option trong nhóm bị vô hiệu hóa.

Nếu muốn hiển thị một giá trị không cho chỉnh sửa **nhưng vẫn cần gửi** lên server, không được dựa vào `disabled`. Có thể hiển thị văn bản cùng một trường hidden trong những trường hợp phù hợp, nhưng dữ liệu hidden **có thể bị sửa bởi phía client**; server phải xác thực giá trị thay vì tin tưởng trường ẩn.

### 6.4. Kiểm tra bằng `FormData`

Không cần gửi request thật để xem form sẽ có các cặp tên–giá trị nào:

```js
const form = document.querySelector("form");
const data = new FormData(form);

console.log("Giá trị topics đầu tiên:", data.get("topics"));
console.log("Tất cả topics:", data.getAll("topics"));
console.log("Các cặp gửi đi:", [...data.entries()]);
```

`get("topics")` chỉ lấy **giá trị đầu tiên** (hoặc `null` nếu không có), còn `getAll("topics")` trả **tất cả giá trị** của khóa cùng tên. Với ví dụ hai chủ đề được chọn, `getAll("topics")` sẽ cho `["html", "javascript"]`.

Ví dụ này giả định form trên trang thực sự chứa select tên `topics`. Với nhiều form, hãy chọn form bằng `id` thay vì `document.querySelector("form")` chung chung.

## 7. Trạng thái `selected` và cách đọc DOM

Có sự khác biệt giữa **giá trị mặc định trong HTML** và **trạng thái lựa chọn hiện tại** sau khi người dùng tương tác.

```html
<label for="cap-do">Cấp độ</label>
<select id="cap-do" name="level">
  <option value="beginner" selected>Cơ bản</option>
  <option value="intermediate">Trung cấp</option>
  <option value="expert">Chuyên sâu</option>
</select>
```

Trong Console:

```js
const select = document.getElementById("cap-do");

console.log("Giá trị hiện tại:", select.value);
console.log("Chỉ số option đầu đang chọn:", select.selectedIndex);
console.log("Số option:", select.options.length);
console.log(
  "Các giá trị được chọn:",
  [...select.selectedOptions].map(option => option.value)
);
```

Ở trạng thái ban đầu, `select.value` là `beginner`, `selectedIndex` thường là `0` và danh sách `selectedOptions` chứa option đầu. Nếu người dùng chọn “Chuyên sâu”, `select.value` đổi thành `expert`.

### 7.1. Phân biệt các thuộc tính

| API/thuộc tính | Ý nghĩa |
|---|---|
| `select.value` | Giá trị của **option đầu tiên đang chọn**, hữu ích với select một lựa chọn; không đủ để lấy mọi giá trị khi multiple. |
| `select.selectedIndex` | Chỉ số của option đầu tiên đang được chọn trong danh sách các option; `-1` nếu không có option nào được chọn. |
| `select.options` | Bộ sưu tập tất cả option thuộc select, kể cả option nằm trong optgroup. |
| `select.selectedOptions` | Bộ sưu tập các option **đang được chọn**. |
| `option.selected` | Trạng thái được chọn **hiện tại** của một option. |
| `option.defaultSelected` | Trạng thái mặc định phản ánh thuộc tính HTML `selected`. |

Ví dụ xác định sự khác nhau:

```js
const options = [...document.querySelector("#cap-do").options];

console.table(options.map(option => ({
  text: option.text,
  value: option.value,
  selectedNow: option.selected,
  selectedByDefault: option.defaultSelected
})));
```

Sau khi người dùng đổi lựa chọn, `selectedNow` có thể khác `selectedByDefault`. Điều này **không phải lỗi**; một thuộc tính cho biết hiện tại, thuộc tính kia cho biết mặc định ban đầu theo markup.

### 7.2. Khôi phục biểu mẫu bằng reset

```html
<form id="form-cap-do" action="/luu-cap-do" method="get">
  <label for="do-kho">Độ khó</label>
  <select id="do-kho" name="difficulty">
    <option value="easy" selected>Dễ</option>
    <option value="normal">Trung bình</option>
    <option value="hard">Khó</option>
  </select>
  <button type="reset">Đặt lại lựa chọn</button>
  <button type="submit">Lưu</button>
</form>
```

Nút reset đưa điều khiển về **trạng thái mặc định được khai báo**, ví dụ “Dễ”. Nó không xóa dữ liệu đã lưu ở server và không phải chức năng hoàn tác các lần gửi yêu cầu trước đó. Nên dùng reset khi người dùng thực sự cần đặt lại cả form; tránh đặt nút cạnh nút submit nếu dễ khiến họ mất dữ liệu vừa nhập.

### 7.3. Theo dõi thay đổi

```js
const select = document.getElementById("cap-do");

select.addEventListener("change", () => {
  console.log("Giá trị hiện tại:", select.value);
  console.log(
    "Tất cả lựa chọn:",
    [...select.selectedOptions].map(option => option.value)
  );
});
```

Với select multiple, sự kiện `change` có thể phản ánh thay đổi danh sách đang chọn. Thời điểm phát sự kiện và thao tác bàn phím chi tiết phụ thuộc trình duyệt/giao diện. Không nên giả định sự kiện này sẽ phát khi ứng dụng thay đổi `option.selected` **bằng mã JavaScript**: khi thay đổi bằng mã, bạn có thể cần cập nhật giao diện phụ thuộc một cách chủ động.

## 8. Khả năng tiếp cận: không chỉ nhìn thấy một danh sách

### 8.1. Select cần nhãn có thể truy cập

```html
<label for="khu-vuc">Khu vực học tập</label>
<select id="khu-vuc" name="region">
  <option value="north">Miền Bắc</option>
  <option value="central">Miền Trung</option>
  <option value="south">Miền Nam</option>
</select>
```

Đừng chỉ viết:

```html
<!-- Không tốt: không có nhãn bên ngoài -->
<select name="region">
  <option value="">Chọn khu vực</option>
  <option value="south">Miền Nam</option>
</select>
```

Văn bản option “Chọn khu vực” không phải nhãn ổn định của điều khiển. Khi người dùng chọn “Miền Nam”, lời nhắc biến mất khỏi phần được hiển thị; công nghệ hỗ trợ cũng không thể dựa vào option thay cho tên truy cập đúng nghĩa. Hãy thêm `<label>` phù hợp.

### 8.2. `<optgroup>` giúp phân nhóm, không thay tên điều khiển

```html
<label for="nghe-nghiep">Lĩnh vực nghề nghiệp</label>
<select id="nghe-nghiep" name="career">
  <optgroup label="Công nghệ">
    <option value="dev">Lập trình</option>
    <option value="design">Thiết kế giao diện</option>
  </optgroup>
  <optgroup label="Giáo dục">
    <option value="teacher">Giảng dạy</option>
    <option value="trainer">Đào tạo doanh nghiệp</option>
  </optgroup>
</select>
```

Tên điều khiển là **“Lĩnh vực nghề nghiệp”**, các tên nhóm là “Công nghệ” và “Giáo dục”, từng option có nhãn riêng. Công nghệ hỗ trợ có thể công bố tên nhóm và lựa chọn theo cách khác nhau tùy môi trường, nhưng việc dùng đúng HTML giúp cung cấp cấu trúc cần thiết.

### 8.3. Hỗ trợ bàn phím và thiết bị cảm ứng

Native select đã được trình duyệt tích hợp nhiều thao tác bàn phím:

- `Tab` thường giúp đi đến điều khiển trong thứ tự focus.
- Các phím mũi tên, `Home`/`End`, `Enter` hoặc `Space` có thể giúp chọn hoặc mở danh sách, **tùy hệ điều hành và giao diện trình duyệt**.
- Với `multiple`, trên một số môi trường máy tính có thể dùng `Ctrl`/`Command` và `Shift` để chọn nhiều hoặc một khoảng; cách tương tác trên di động có thể khác hoàn toàn.
- Không ngăn hành vi bàn phím mặc định chỉ để tạo hiệu ứng hình thức; một `<select>` thật thường đáng tin cậy hơn việc tự viết lại bằng `<div>` và hàng loạt handler.

Đối với người dùng cần chọn ba mục rõ ràng, một danh sách checkbox đôi khi dễ hiểu hơn multi-select vì các lựa chọn luôn hiển thị và không cần nhớ phím tổ hợp. Dùng đúng điều khiển cho **số lượng lựa chọn, không gian và thiết bị của người dùng**.

### 8.4. Hướng dẫn và lỗi riêng

```html
<label for="nganh">Ngành học</label>
<select
  id="nganh"
  name="major"
  required
  aria-describedby="goi-y-nganh">
  <option value="">-- Chọn ngành --</option>
  <option value="web">Phát triển web</option>
  <option value="data">Dữ liệu</option>
</select>
<p id="goi-y-nganh">Chọn một ngành để xem chương trình tương ứng.</p>
```

`aria-describedby` nối lời hướng dẫn với điều khiển. Đây là **mô tả bổ sung**, không thay cho tên “Ngành học” từ label.

Nếu server hoặc client phát hiện lỗi, nên hiển thị thông báo bằng chữ, ví dụ “Hãy chọn một ngành học”, và liên kết thông báo đó với điều khiển. Với lỗi đã xác định, `aria-invalid="true"` có thể bổ sung trạng thái, nhưng không nên để người dùng chỉ thấy viền đỏ mà không có lời giải thích.

## 9. Kiểm tra dữ liệu và trạng thái trong Developer Tools

### 9.1. Quan sát DOM

Mở Developer Tools → **Elements**, tìm select được gắn `id` và kiểm tra:

1. Có `<label for="...">` khớp với `id` không?
2. Mỗi option có `value` ổn định, dễ hiểu với server không?
3. Có nhóm `<optgroup label="...">` nào thiếu tên hoặc được đặt sai cấp không?
4. `multiple`, `size`, `required` và `disabled` đang được dùng theo đúng ý định không?
5. Giá trị đang chọn trong giao diện có đúng với trạng thái `selected` **hiện tại** trong DOM không?

### 9.2. Đọc toàn bộ lựa chọn

Giả sử select có `id="chu-de-loc"` như ví dụ ở mục 6:

```js
const select = document.querySelector("#chu-de-loc");

console.table([...select.options].map((option, index) => ({
  index,
  nhan: option.text,
  giaTri: option.value,
  dangChon: option.selected,
  macDinh: option.defaultSelected,
  voHieu: option.disabled
})));

console.log(
  "Các giá trị đang chọn:",
  [...select.selectedOptions].map(option => option.value)
);
```

Với ví dụ HTML và JavaScript được chọn ban đầu, kết quả kỳ vọng của danh sách đã chọn là `["html", "javascript"]`. Nếu người dùng thao tác khác, hãy đọc lại dữ liệu thay vì giữ nguyên kết luận ban đầu.

### 9.3. Kiểm tra dữ liệu submit bằng FormData

```js
const form = document.querySelector("form");
const data = new FormData(form);

for (const [key, value] of data.entries()) {
  console.log(key, value);
}
```

Đây là cách nhanh để phát hiện select thiếu `name`, option có `value` sai, hoặc multi-select được chọn nhiều nhưng ứng dụng chỉ đọc `.value`. `FormData` phản ánh dữ liệu đủ điều kiện của form tại lúc tạo đối tượng, không thay thế kiểm thử endpoint thật của server.

### 9.4. Kiểm tra Accessibility Tree

Trong bảng Accessibility của Developer Tools (nếu trình duyệt hỗ trợ), chọn select và xác nhận:

- **Name:** tên điều khiển lấy từ nhãn, ví dụ “Chủ đề quan tâm (chọn một hoặc nhiều)”.
- **Role:** dạng combobox/listbox tùy select một hoặc nhiều và kiểu hiển thị.
- **State:** tình trạng required/disabled và các lựa chọn đang chọn, tùy cách công nghệ hỗ trợ công bố.
- **Description:** lời hướng dẫn thêm nếu liên kết bằng `aria-describedby`.

Tên của option và optgroup cũng cần rõ ràng. Kết quả công bố có thể khác giữa trình duyệt/trình đọc màn hình; hãy kiểm tra bằng bàn phím và công nghệ hỗ trợ thật khi có điều kiện.

## 10. Ví dụ hoàn chỉnh: chọn khóa học và các chủ đề quan tâm

Ví dụ sau có một select **chọn một khóa học** và một select **chọn nhiều chủ đề**. Mã HTML có nhãn rõ ràng, phần hướng dẫn bằng chữ và nút submit. Khi không có JavaScript, người dùng vẫn có thể chọn và gửi form tới server nếu endpoint được triển khai.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký nội dung học HTML</title>
  <style>
    form { max-width: 38rem; }
    .truong { margin-block: 1rem; }
    label { display: block; margin-bottom: 0.4rem; }
    select { max-width: 100%; padding: 0.4rem; }
    select[multiple] { width: 100%; }
    :focus-visible { outline: 3px solid currentColor; outline-offset: 2px; }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký nội dung học</h1>
    <p>
      Chọn một khóa học chính và những chủ đề bạn quan tâm.
      Thông tin được gửi đi khi chọn nút “Gửi lựa chọn”.
    </p>

    <form action="/dang-ky-noi-dung" method="post">
      <div class="truong">
        <label for="khoa-hoc-chinh">Khóa học chính (bắt buộc)</label>
        <select id="khoa-hoc-chinh" name="course" required>
          <option value="" selected>-- Chọn khóa học --</option>
          <optgroup label="Phát triển web">
            <option value="html">HTML cơ bản</option>
            <option value="css">CSS cơ bản</option>
          </optgroup>
          <optgroup label="Lập trình ứng dụng">
            <option value="js">JavaScript nhập môn</option>
            <option value="py">Python nhập môn</option>
          </optgroup>
        </select>
      </div>

      <div class="truong">
        <label for="chu-de-quan-tam">
          Chủ đề quan tâm (chọn một hoặc nhiều, không bắt buộc)
        </label>
        <select
          id="chu-de-quan-tam"
          name="topics"
          multiple
          size="5"
          aria-describedby="meo-quan-tam">
          <optgroup label="HTML">
            <option value="semantic">Thẻ ngữ nghĩa</option>
            <option value="forms">Biểu mẫu</option>
            <option value="tables">Bảng dữ liệu</option>
          </optgroup>
          <optgroup label="Trải nghiệm">
            <option value="a11y">Khả năng tiếp cận</option>
            <option value="performance">Hiệu năng tải trang</option>
          </optgroup>
        </select>
        <p id="meo-quan-tam">
          Có thể chọn nhiều chủ đề. Cách chọn nhiều thay đổi theo
          thiết bị; trên máy tính, bạn có thể cần dùng Ctrl/Command
          hoặc Shift khi thao tác.
        </p>
      </div>

      <button type="submit">Gửi lựa chọn</button>
    </form>
  </main>
</body>
</html>
```

Phân tích:

1. `<select name="course">` không có `multiple`, chỉ chọn một khóa học. `required` ngăn gửi khi lời nhắc giá trị rỗng đang được chọn trong trình duyệt hỗ trợ kiểm tra ràng buộc.
2. `<optgroup>` chia danh sách khóa học theo lĩnh vực, không tạo thêm ô gửi dữ liệu.
3. `<select name="topics" multiple>` có thể gửi 0, 1 hoặc nhiều cặp `topics=...` tùy lựa chọn.
4. Lời hướng dẫn được gắn với multi-select bằng `aria-describedby`, không thay thế nhãn của điều khiển.
5. Giao diện dùng phần tử gốc, nên bàn phím, focus và gửi form có cơ chế do trình duyệt cung cấp; CSS chỉ chỉnh bố cục.
6. Server ở `/dang-ky-noi-dung` phải tiếp nhận POST, kiểm tra mã khóa học và từng mã chủ đề. Người gửi có thể sửa request bên ngoài giao diện, do đó không tin cậy dữ liệu chỉ vì nó đến từ option định nghĩa trong HTML.

Nếu muốn **hiển thị bản xem trước** những lựa chọn bằng JavaScript, hãy thêm như tính năng tăng cường, không chặn chức năng gửi form sẵn có. Bản xem trước cũng không nên ghi đè các giá trị đang chọn ngoài ý muốn.

## 11. Lỗi phổ biến và cách khắc phục

| Lỗi | Vấn đề | Cách khắc phục |
|---|---|---|
| Chỉ có option “Chọn chủ đề” mà không có label cho select | Option không thay thế tên điều khiển ổn định. | Dùng `<label for>` khớp `id`. |
| Dùng `<select name="...">` nhưng thiếu `name` thực tế trong form | Không có khóa để gửi giá trị lên server. | Khai báo `name` có nghĩa. |
| Gắn `selected` cho ba option rồi nghĩ đó là multi-select | Không có `multiple`, giao diện vẫn chỉ cho phép một lựa chọn hiện tại. | Thêm `multiple` cho select nếu bài toán cần nhiều giá trị. |
| Dùng `size="5"` để giới hạn số lựa chọn | `size` là số dòng hiển thị, không phải số giá trị được chọn tối đa. | Thiết kế logic giới hạn riêng nếu nghiệp vụ yêu cầu và kiểm tra server. |
| Chỉ đọc `select.value` của select multiple | Chỉ lấy giá trị đầu trong số các lựa chọn. | Dùng `selectedOptions` hoặc `FormData.getAll()`. |
| Nghĩ rằng mỗi option phải có `name` riêng | Giá trị được gửi bằng `name` của select. | Đặt `name` trên select, `value` trên option. |
| Dùng `<optgroup>` làm một option có thể chọn | Optgroup chỉ tổ chức danh sách. | Thêm option riêng nếu nhóm cũng là câu trả lời hợp lệ. |
| Bỏ `label` trên optgroup | Người dùng không có tên nhóm rõ ràng. | Thêm `label="..."` diễn đạt ý nghĩa nhóm. |
| Lồng `<optgroup>` trong `<optgroup>` | Không đúng cấu trúc danh sách chọn truyền thống của HTML. | Dùng nhóm phẳng hoặc đổi thiết kế điều khiển. |
| `required` nhưng lời nhắc đầu dùng giá trị thật | Form có thể được gửi dù người dùng chưa chủ động chọn. | Dùng option lời nhắc với `value=""` khi phù hợp. |
| Chỉ trông vào màu xám để giải thích option disabled | Người dùng có thể không biết lý do không chọn được. | Gắn tên nhóm và văn bản giải thích trạng thái. |
| Dùng `<div>` để tự dựng select nhưng thiếu tương tác bàn phím | Mất ngữ nghĩa và hành vi native. | Ưu tiên select thật; chỉ xây widget tùy chỉnh khi đã kiểm thử accessibility đầy đủ. |
| Coi `disabled` là thuộc tính `readonly` cho select | Select không có cơ chế `readonly` như input text; disabled không gửi dữ liệu. | Thiết kế hiển thị đọc-only và cách gửi giá trị có xác thực server nếu cần. |
| Tin tưởng hoàn toàn mã `value` do trình duyệt gửi | Client có thể bị sửa hoặc request có thể bị giả mạo. | Server xác thực quyền và mọi giá trị nhận được. |

## 12. Bài tập thực hành

### Bài 1 — Chọn một khóa học

Tạo biểu mẫu GET đến `/tim-khoa-hoc` với một select tên `course`. Các lựa chọn hợp lệ là:

| Chữ hiển thị | Giá trị gửi |
|---|---|
| HTML cơ bản | `html` |
| CSS cơ bản | `css` |
| JavaScript nhập môn | `js` |

Yêu cầu: có nhãn “Khóa học”, lời nhắc “-- Chọn khóa học --”, `required`, nút “Tìm khóa học”. Nếu chọn “CSS cơ bản”, hãy cho biết tham số nào sẽ xuất hiện trên URL.

### Bài 2 — Nhóm lựa chọn

Có một select chọn địa điểm học với hai nhóm:

- **Miền Bắc:** Hà Nội (`hn`), Hải Phòng (`hp`).
- **Miền Nam:** TP. Hồ Chí Minh (`hcm`), Cần Thơ (`ct`).

Hãy viết select có hai `<optgroup>`, mỗi option có mã giá trị. Sau đó giải thích khi người dùng chọn “Cần Thơ”, trình duyệt gửi tên nhóm hay gửi `ct`.

### Bài 3 — Chọn nhiều và xác định dữ liệu

Tạo select multiple tên `skills` với bốn option: HTML (`html`), CSS (`css`), JavaScript (`js`), Accessibility (`a11y`). Mặc định chọn HTML và Accessibility.

Yêu cầu:

1. Dùng `multiple`, `size="4"`, nhãn hiển thị và hướng dẫn chọn nhiều.
2. Viết URL GET giả định nếu giữ nguyên hai lựa chọn mặc định.
3. Viết JavaScript trả về mảng tất cả giá trị đang chọn.
4. Giải thích vì sao `select.value` là chưa đủ với trường hợp này.

### Bài 4 — Gỡ lỗi một biểu mẫu

Xem đoạn mã:

```html
<form action="/dang-ky" method="get">
  <select id="khoa" required>
    <option value="html" selected>-- Chọn khóa học --</option>
    <optgroup>
      <option value="css">CSS</option>
    </optgroup>
  </select>
  <select id="chu-de" name="topics" size="3">
    <option value="html" selected>HTML</option>
    <option value="css" selected>CSS</option>
    <option value="js">JavaScript</option>
  </select>
  <button>Gửi</button>
</form>
```

Hãy tìm ít nhất **năm điểm cần sửa hoặc làm rõ** liên quan đến label, `name`, required, optgroup, multiple và kiểu nút.

### Bài 5 — Kiểm tra khi không có JavaScript

Tạo trang từ ví dụ hoàn chỉnh mục 10, chạy trên một server có endpoint tương ứng (hoặc một endpoint kiểm tra do bạn kiểm soát). Tắt JavaScript, sử dụng bàn phím để chọn một khóa học và hai chủ đề rồi gửi. Trong DevTools, kiểm tra `FormData` và yêu cầu mạng; thử lại khi không chọn chủ đề nào.

Ghi nhận:

- Tên của select và nhãn optgroup có còn dễ hiểu không?
- Dữ liệu `course` có đúng một giá trị không?
- Dữ liệu `topics` có bao nhiêu giá trị khi chọn hai, khi chọn không có mục?
- Có thể xác nhận lựa chọn và sửa lại trước khi gửi không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:**

```html
<form action="/tim-khoa-hoc" method="get">
  <label for="khoa">Khóa học</label>
  <select id="khoa" name="course" required>
    <option value="" selected>-- Chọn khóa học --</option>
    <option value="html">HTML cơ bản</option>
    <option value="css">CSS cơ bản</option>
    <option value="js">JavaScript nhập môn</option>
  </select>
  <button type="submit">Tìm khóa học</button>
</form>
```

Chọn “CSS cơ bản” tương ứng với `/tim-khoa-hoc?course=css` nếu không có tham số bổ sung.

**Bài 2:**

```html
<label for="dia-diem">Địa điểm học</label>
<select id="dia-diem" name="location">
  <optgroup label="Miền Bắc">
    <option value="hn">Hà Nội</option>
    <option value="hp">Hải Phòng</option>
  </optgroup>
  <optgroup label="Miền Nam">
    <option value="hcm">TP. Hồ Chí Minh</option>
    <option value="ct">Cần Thơ</option>
  </optgroup>
</select>
```

Chọn “Cần Thơ” gửi `location=ct`. Tên nhóm “Miền Nam” chỉ để tổ chức các option, không phải giá trị gửi.

**Bài 3:**

```html
<form action="/tim-kiem" method="get">
  <label for="ky-nang">Kỹ năng (chọn nhiều)</label>
  <select id="ky-nang" name="skills" multiple size="4">
    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
    <option value="js">JavaScript</option>
    <option value="a11y" selected>Accessibility</option>
  </select>
  <p>Trên một số máy tính, giữ Ctrl/Command để chọn thêm mục.</p>
  <button type="submit">Tìm kiếm</button>
</form>
```

URL giả định là `/tim-kiem?skills=html&skills=a11y`. Đọc mảng giá trị:

```js
const select = document.getElementById("ky-nang");
const values = [...select.selectedOptions].map(option => option.value);
console.log(values); // ["html", "a11y"] nếu chưa thay đổi
```

`select.value` chỉ đại diện cho giá trị được chọn đầu tiên, không phải toàn bộ lựa chọn của multi-select.

**Bài 4:** Select đầu thiếu `name` và `<label>`; option lời nhắc có `value="html"` nên `required` không ngăn gửi giá trị này; optgroup thiếu `label`; select thứ hai chưa có `multiple` dù hai option mang `selected`; select thứ hai thiếu label; nút nên ghi `type="submit"` tường minh. Một cách sửa phần chính:

```html
<label for="khoa">Khóa học</label>
<select id="khoa" name="course" required>
  <option value="" selected>-- Chọn khóa học --</option>
  <optgroup label="Phát triển web">
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </optgroup>
</select>

<label for="chu-de">Chủ đề (chọn nhiều)</label>
<select id="chu-de" name="topics" multiple size="3">
  <option value="html" selected>HTML</option>
  <option value="css" selected>CSS</option>
  <option value="js">JavaScript</option>
</select>
<button type="submit">Gửi</button>
```

**Bài 5:** Form có thể submit không cần JavaScript nếu endpoint server hoạt động. Khi chọn hai chủ đề, `FormData.getAll("topics")` trả hai giá trị; khi không chọn chủ đề, trả `[]`. Khi form có `required` trên khóa học chính và lời nhắc rỗng được chọn, trình duyệt hỗ trợ kiểm tra ràng buộc sẽ ngăn gửi cho đến khi có lựa chọn hợp lệ. Server vẫn phải kiểm tra giá trị gửi tới.

</details>

## 13. Ghi nhớ và tài liệu tham khảo

- `<select>` là điều khiển; `<option>` là một giá trị; `<optgroup label="...">` nhóm các giá trị nhưng **không được gửi** như một giá trị.
- `multiple` cho phép chọn nhiều; `size` chỉ điều chỉnh số dòng hiển thị trong giao diện dạng danh sách, không quyết định số lựa chọn tối đa.
- `selected` khai báo mặc định; `option.selected` phản ánh hiện tại. `select.value` không thể thay `selectedOptions` hoặc `FormData.getAll()` khi cần tất cả lựa chọn.
- `name` của select là khóa gửi dữ liệu; một select multiple có thể gửi **nhiều cặp cùng tên**, hoặc không gửi cặp nào nếu không có lựa chọn.
- `required` kiểm tra điều kiện bắt buộc theo cấu hình; `disabled` khiến điều khiển hoặc lựa chọn không khả dụng và ảnh hưởng dữ liệu được gửi.
- Luôn đặt nhãn rõ nghĩa, hướng dẫn thao tác chọn nhiều khi cần, kiểm tra bàn phím và công nghệ hỗ trợ, xác thực dữ liệu trên server. Cấu trúc biểu mẫu nên còn hoạt động khi CSS/JavaScript gặp lỗi.

Tài liệu tham khảo:

- [HTML Standard — The select element](https://html.spec.whatwg.org/multipage/form-elements.html#the-select-element)
- [HTML Standard — The option element](https://html.spec.whatwg.org/multipage/form-elements.html#the-option-element)
- [HTML Standard — The optgroup element](https://html.spec.whatwg.org/multipage/form-elements.html#the-optgroup-element)
- [MDN — `<select>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select)
- [W3C WAI — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/)
