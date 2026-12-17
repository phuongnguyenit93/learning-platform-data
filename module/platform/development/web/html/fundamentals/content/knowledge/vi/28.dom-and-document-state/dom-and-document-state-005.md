# Giá trị hiện tại của input, checked và selected sau tương tác

Người dùng mở một biểu mẫu đăng ký. Ban đầu, trường **Họ tên** có sẵn “Nguyễn An”, ô **Nhận bản tin** được đánh dấu, và danh sách **Gói học** chọn “Cơ bản”. Sau đó họ sửa tên thành “Nguyễn Bình”, bỏ chọn bản tin và đổi sang gói “Nâng cao”.

Khi kiểm tra **View Page Source**, bạn vẫn thấy:

```html
<input name="full_name" value="Nguyễn An">
<input name="newsletter" type="checkbox" checked>
<option value="basic" selected>Cơ bản</option>
```

Vậy dữ liệu biểu mẫu đang có là dữ liệu nào: những giá trị trong **thuộc tính HTML gốc** hay những giá trị **người dùng vừa chọn**?

Câu trả lời là: **DOM có các thuộc tính JavaScript (*properties*) phản ánh trạng thái hiện tại**, và trạng thái ấy có thể khác thuộc tính (*attributes*) được viết trong HTML. Để đọc tên đang nhập, kiểm tra checkbox hoặc lấy lựa chọn của danh sách, bạn cần dùng đúng API như `input.value`, `input.checked`, `option.selected` hoặc `select.selectedOptions`.

Bài thuộc chương **DOM và trạng thái tài liệu** của học phần **WEB_HTML**. Nội dung gắn với việc viết biểu mẫu đúng ngữ nghĩa, dễ tiếp cận và hoạt động ổn định khi trình duyệt phân tích tài liệu, tạo DOM, người dùng tương tác, trình duyệt khôi phục dữ liệu hoặc JavaScript/tài nguyên gặp lỗi.

> **Nguyên tắc:** Thuộc tính HTML thường mô tả **giá trị khai báo/mặc định**; DOM property phù hợp mô tả **giá trị hiện tại**. Với form, đừng suy dữ liệu người dùng vừa nhập bằng cách đọc mã nguồn hoặc chỉ dùng `getAttribute()`.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt giá trị trong **HTML source**, **DOM attribute**, **DOM property** và **dữ liệu thực sự được gửi**.
2. Sử dụng `input.value`, `input.defaultValue`, `getAttribute("value")` đúng mục đích.
3. Giải thích sự khác nhau giữa `checkbox.checked` với `checkbox.defaultChecked` và thuộc tính boolean `checked`.
4. Xử lý nhóm radio có cùng `name`, nhận biết radio đang chọn và giá trị được gửi.
5. Phân biệt `option.selected`, `option.defaultSelected`, `select.value`, `select.selectedIndex` và `select.selectedOptions`.
6. Đọc và cập nhật `textarea.value`, các loại `input` chuyên biệt và dữ liệu của `select multiple`.
7. Hiểu vì sao `form.reset()` đưa các điều khiển về trạng thái mặc định thay vì nhất thiết “xóa trắng” form.
8. Đọc dữ liệu hiện tại bằng `FormData`, hiểu vai trò của `name`, `disabled` và các control chưa được chọn.
9. Phân biệt sự kiện `input`, `change` và thao tác đổi property trực tiếp bằng JavaScript.
10. Tạo biểu mẫu có nhãn, trạng thái lỗi rõ ràng, nền tảng gửi dữ liệu bằng HTML và phần nâng cao bằng JavaScript.
11. Kiểm tra những biến đổi thực tế bằng DevTools, bàn phím, trình đọc màn hình và thử khi JavaScript không hoạt động.

## 2. Bốn lớp dữ liệu cần tách biệt

Hãy xét một trường tên:

```html
<label for="person">Họ tên</label>
<input
  id="person"
  name="full_name"
  type="text"
  value="Nguyễn An">
```

Người dùng đổi nội dung ô thành “Nguyễn Bình”, nhưng chưa gửi biểu mẫu.

| Lớp | Câu hỏi | Giá trị điển hình sau tương tác |
| --- | --- | --- |
| **HTML source** | Máy chủ/tệp ban đầu viết gì? | `value="Nguyễn An"` |
| **DOM attribute** | Thuộc tính `value` của phần tử hiện có là gì? | `"Nguyễn An"` nếu chưa ai chỉnh attribute |
| **DOM property hiện tại** | Ô nhập thực sự đang giữ nội dung gì? | `"Nguyễn Bình"` |
| **Giá trị gửi biểu mẫu** | Khi gửi đúng form, dữ liệu nào được dùng? | `full_name=Nguyễn Bình` |

Mô hình thời gian:

```text
HTML nguồn
  value="Nguyễn An"
        │
        ▼
Parser tạo input
  attribute value = "Nguyễn An"
  current value   = "Nguyễn An"
        │
        │ Người dùng gõ "Nguyễn Bình"
        ▼
DOM sau tương tác
  attribute value = "Nguyễn An"
  current value   = "Nguyễn Bình"
        │
        │ Form được gửi hợp lệ
        ▼
Dữ liệu biểu mẫu
  full_name = "Nguyễn Bình"
```

**Điều quan trọng:** `getAttribute("value")` không tự cập nhật theo từng ký tự người dùng gõ. `input.value` mới là API để lấy nội dung hiện tại của trường văn bản.

### 2.1. DOM là một mô hình sống

HTML parser tạo ra cây DOM ban đầu từ tài liệu. Sau đó:

- Người dùng nhập, tích chọn, bỏ chọn.
- JavaScript đặt giá trị qua property.
- Script có thể thay đổi HTML attribute.
- Trình duyệt có thể khôi phục một số trạng thái sau khi quay lại trang.
- Form có thể được reset, gửi hoặc render lại với dữ liệu từ máy chủ.

Vì vậy, **DOM tại thời điểm kiểm tra** không nhất thiết giống source. Và **các property trạng thái** cũng không nhất thiết giống những attribute hiện được hiển thị trong Elements.

### 2.2. Không phải mọi property đều “đọc trực tiếp từ attribute”

Một số property **reflect** attribute tương ứng; một số khác là **trạng thái hiện tại tách biệt**. Với input văn bản, `defaultValue` phản ánh `value` attribute, còn `value` là giá trị hiện hành chịu ảnh hưởng của cờ nội bộ. Với checkbox, `defaultChecked` phản ánh attribute `checked`, còn `checked` mô tả hiện trạng đánh dấu.

Đừng cố học một quy tắc duy nhất “mọi property luôn bằng attribute”. Hãy học đúng cặp API của từng loại control.

## 3. Ví dụ đầu tiên: đọc trạng thái sau khi người dùng nhập

HTML:

```html
<form>
  <label for="display-name">Tên hiển thị</label>
  <input
    id="display-name"
    name="display_name"
    type="text"
    value="Minh">

  <button type="button" id="inspect-name">
    Xem giá trị hiện tại
  </button>

  <output id="name-result">Chưa kiểm tra.</output>
</form>
```

JavaScript:

```js
const input = document.querySelector("#display-name");
const inspectButton = document.querySelector("#inspect-name");
const result = document.querySelector("#name-result");

if (input && inspectButton && result) {
  inspectButton.addEventListener("click", () => {
    result.textContent =
      "Hiện tại: " + input.value +
      " | Mặc định: " + input.defaultValue;
  });
}
```

Nếu người dùng đổi `Minh` thành `Mai`, thông báo có thể là:

```text
Hiện tại: Mai | Mặc định: Minh
```

Nếu chưa thay đổi gì, cả hai có thể giống nhau.

**Chú ý progressive enhancement:** nút `type="button"` này chỉ hữu ích khi script hoạt động. Trong sản phẩm thực, nên ẩn nút nâng cao ban đầu rồi chỉ bật sau khi gắn listener, hoặc giữ thông tin nền tảng không phụ thuộc vào chức năng kiểm tra thử nghiệm.

## 4. `input.value`, `defaultValue` và `getAttribute("value")`

Đây là nhóm cần nắm chắc trước khi học các điều khiển khác.

```html
<input id="city" type="text" name="city" value="Hà Nội">
```

Sau khi người dùng sửa thành “Đà Nẵng”, kiểm tra:

```js
const city = document.querySelector("#city");

if (city) {
  console.log(city.value);
  console.log(city.defaultValue);
  console.log(city.getAttribute("value"));
}
```

Kết quả điển hình:

```text
Đà Nẵng
Hà Nội
Hà Nội
```

### 4.1. Vai trò từng API

| API | Ý nghĩa thường dùng | Kiểu giá trị |
| --- | --- | --- |
| `input.value` | **Giá trị hiện tại**, hữu ích khi đọc dữ liệu vừa nhập | String |
| `input.defaultValue` | Giá trị mặc định, phản ánh content attribute `value` đối với những loại input phù hợp | String |
| `input.getAttribute("value")` | Giá trị của **DOM attribute**, hoặc `null` nếu không có | String hoặc null |
| `input.setAttribute("value", "...")` | Đặt attribute `value`, ảnh hưởng đến mặc định và đôi khi giá trị hiện tại tùy trạng thái | Không trả về dữ liệu input |
| `input.value = "..."` | Đặt **giá trị hiện tại** qua property | Phép gán |

Khi dùng để nhập văn bản, `input.value` là thông tin cần đọc cho thao tác người dùng, chứ không phải `input.innerHTML` hay `input.textContent`.

### 4.2. Thay property không nhất thiết đổi attribute

```js
const city = document.querySelector("#city");

if (city) {
  city.value = "Huế";

  console.log(city.value); // "Huế"
  console.log(city.getAttribute("value")); // Có thể vẫn là "Hà Nội"
}
```

Điều này giải thích vì sao DevTools cho phép bạn nhìn thấy `value="Hà Nội"` trong phần markup của phần tử, trong khi ô nhập trên trang hiện “Huế”.

### 4.3. Đổi attribute có luôn ghi đè giá trị đang nhập không?

**Không.** Với input văn bản, HTML dùng cơ chế nội bộ thường được mô tả bằng **dirty value flag**.

- Khi điều khiển chưa có thay đổi đối với giá trị hiện tại theo các quy tắc liên quan, thay attribute `value` có thể làm giá trị hiện tại đồng bộ.
- Sau khi giá trị đã bị sửa qua người dùng hoặc property, thay attribute `value` thường **không ghi đè ngay** giá trị hiện tại của trường.
- Khi reset, giá trị có thể trở về mặc định mới.

Ví dụ minh họa chạy trên một input còn nguyên từ HTML:

```html
<input id="nickname" value="An">
```

```js
const nickname = document.querySelector("#nickname");

if (nickname) {
  nickname.value = "Bình";
  nickname.setAttribute("value", "Chi");

  console.log(nickname.value); // "Bình" trong trường hợp này
  console.log(nickname.defaultValue); // "Chi"
}
```

Trình duyệt không nên bất ngờ phá nội dung người dùng đang chỉnh chỉ vì một script cập nhật attribute mặc định.

### 4.4. Nếu muốn đổi ngay giá trị đang thấy

Gán property:

```js
input.value = "Nội dung mới";
```

Nếu muốn thay **cả trạng thái hiện tại lẫn mặc định** cho một input văn bản, có thể đặt:

```js
input.defaultValue = "Nội dung mới";
input.value = "Nội dung mới";
```

Đó là hai quyết định riêng. Hãy kiểm tra sản phẩm có thật sự muốn xóa phần đang nhập dở hay không trước khi thay current value.

## 5. Vì sao cần hiểu “dirty value flag”?

*Dirty value flag* là chi tiết xử lý nội bộ của HTML dùng để phân biệt điều khiển còn theo mặc định với điều khiển đã có giá trị hiện tại độc lập.

Bạn **không có một property chuẩn tên `input.dirtyValueFlag`** để đọc trực tiếp. Hãy suy luận thông qua hành vi đã được định nghĩa.

### 5.1. Một thí nghiệm quan sát

```html
<input id="sample" name="sample" value="A">
```

```js
const sample = document.querySelector("#sample");

if (sample) {
  // Bước 1: thay thuộc tính khi chưa sửa current value.
  sample.setAttribute("value", "B");
  console.log(sample.value); // Thông thường: "B"

  // Bước 2: sửa current value.
  sample.value = "C";

  // Bước 3: thay mặc định.
  sample.setAttribute("value", "D");

  console.log(sample.value); // "C"
  console.log(sample.defaultValue); // "D"
}
```

Với loại input văn bản bình thường, thí nghiệm cho thấy thay đổi attribute sau khi giá trị bị đánh dấu dirty không tự ghi đè current value.

### 5.2. Reset khôi phục mối quan hệ như thế nào?

Nếu input thuộc một form:

```html
<form id="demo-form">
  <input name="code" value="A">
  <button type="reset">Đặt lại</button>
</form>
```

`form.reset()` hoặc kích hoạt nút reset làm điều khiển quay về trạng thái mặc định theo quy tắc của từng loại. Với text input, đó thường là `defaultValue` hiện hành.

### 5.3. Không dùng cờ nội bộ như API nghiệp vụ

HTML định nghĩa quy tắc dirty flag để trình duyệt vận hành nhất quán. Ứng dụng không nên viết logic nghiệp vụ kiểu “chỉ khi dirty flag = true” vì không có property công khai chung cho nó.

Nếu cần nhận biết biểu mẫu đã đổi so với giá trị ban đầu, ứng dụng có thể **lưu bản dữ liệu gốc** và so sánh, hoặc xử lý sự kiện phù hợp. So sánh phải tính đến checkbox, radio, select multiple, kiểu dữ liệu và các quy tắc normalize.

## 6. Trường nhập văn bản: `input` và `textarea` khác nhau ở mặc định

### 6.1. `input type="text"`

```html
<label for="title">Tiêu đề</label>
<input
  id="title"
  name="title"
  type="text"
  value="Bài học đầu tiên">
```

Giá trị khai báo của `input` thường nằm trong attribute `value`. Sau khi sửa:

```js
const title = document.querySelector("#title");

if (title) {
  console.log("Hiện tại:", title.value);
  console.log("Mặc định:", title.defaultValue);
}
```

### 6.2. `textarea` lấy mặc định từ nội dung giữa hai thẻ

```html
<label for="note">Ghi chú</label>
<textarea id="note" name="note">Ghi chú ban đầu.</textarea>
```

Với textarea:

- `textarea.defaultValue` phản ánh nội dung mặc định dạng văn bản.
- `textarea.value` là nội dung hiện tại.
- Văn bản ban đầu nằm **giữa `<textarea>` và `</textarea>`**, không dùng attribute `value` như text input.

```js
const note = document.querySelector("#note");

if (note) {
  console.log(note.value);
  console.log(note.defaultValue);
  console.log(note.textContent);
}
```

Nếu người dùng sửa textarea, `value` thay đổi nhưng `textContent` thường vẫn phản ánh nội dung mặc định ban đầu, không trở thành nhật ký theo từng ký tự gõ.

### 6.3. Sai lầm: lấy `textarea.innerHTML` làm dữ liệu hiện tại

Không nên:

```js
const currentNote = document.querySelector("#note")?.innerHTML;
```

`innerHTML` biểu diễn markup trong DOM, không phải API để lấy chuỗi mà người dùng đang sửa trong textarea.

Đúng:

```js
const currentNote = document.querySelector("#note")?.value ?? "";
```

### 6.4. Nhập text và ký tự xuống dòng

Textarea có thể chứa nhiều dòng. Khi truyền dữ liệu qua các cơ chế khác nhau, ký tự xuống dòng có những quy tắc chuẩn hóa nhất định. Đừng suy rằng chuỗi được serialize vào form luôn giống từng byte với tệp HTML ban đầu.

Nếu cần đếm ký tự hoặc giới hạn độ dài, xác định rõ quy tắc ứng dụng, sử dụng HTML `maxlength` khi phù hợp và kiểm tra lại ở máy chủ.

## 7. Checkbox: `checked` khác `value`

Đây là một trong những chỗ dễ nhầm nhất.

```html
<label>
  <input
    id="newsletter"
    type="checkbox"
    name="newsletter"
    value="yes"
    checked>
  Nhận bản tin
</label>
```

Có ba thông tin khác nhau:

| Thành phần | Ý nghĩa |
| --- | --- |
| `checkbox.checked` | **Hiện tại có đang đánh dấu không?** Boolean |
| `checkbox.defaultChecked` | Trạng thái mặc định được phản ánh từ attribute `checked` | Boolean |
| `checkbox.value` | **Chuỗi giá trị gửi đi khi được chọn**, ví dụ `"yes"` | String |

Sau khi người dùng **bỏ chọn**:

```js
const newsletter = document.querySelector("#newsletter");

if (newsletter) {
  console.log(newsletter.checked); // false
  console.log(newsletter.defaultChecked); // true
  console.log(newsletter.value); // "yes"
  console.log(newsletter.hasAttribute("checked")); // true
}
```

**Rút ra:** `checkbox.value === "yes"` không có nghĩa checkbox đang được tích. Muốn kiểm tra chọn/bỏ, đọc `checkbox.checked`.

### 7.1. `checked` là boolean attribute

Trong HTML:

```html
<input type="checkbox" checked>
<input type="checkbox" checked="">
<input type="checkbox" checked="false">
```

Cả ba đều có **attribute checked xuất hiện**. Trong HTML, chuỗi `"false"` không làm nó thành không chọn.

Muốn ban đầu không chọn, **bỏ attribute**:

```html
<input type="checkbox">
```

JavaScript để đổi trạng thái hiện tại:

```js
checkbox.checked = false;
```

### 7.2. `value` mặc định của checkbox

```html
<input type="checkbox" name="accept">
```

Khi checkbox này được chọn và gửi, giá trị mặc định của nó thường là chuỗi **`"on"`** nếu không cung cấp attribute `value`. Khi không chọn, nó thường **không tạo cặp `name=value`** trong dữ liệu form.

Vì vậy, nếu server cần chuỗi giá trị rõ ràng, nên khai báo:

```html
<input type="checkbox" name="accept" value="yes">
```

Tuy nhiên, máy chủ không được xem sự có mặt của `accept=yes` là bằng chứng người dùng đã chấp thuận một điều khoản nào đó mà không kiểm tra đầy đủ bối cảnh và yêu cầu nghiệp vụ.

### 7.3. Đổi checked hiện tại và đổi mặc định

```js
const checkbox = document.querySelector("#newsletter");

if (checkbox) {
  checkbox.checked = false;        // Trạng thái hiện tại
  checkbox.defaultChecked = true;  // Trạng thái mặc định
}
```

Hai thao tác có vai trò riêng. Khi người dùng tương tác hoặc script gán `checked`, HTML dùng một cơ chế **dirty checkedness flag** liên quan đến cách thay attribute `checked` còn được đồng bộ với current state hay không.

Trong ứng dụng thường ngày, bạn không cần truy cập cờ nội bộ ấy. Cần nhớ: **`checked` property là lựa chọn hiện tại**.

## 8. Nhóm radio: một `name`, một lựa chọn

Radio dùng khi người dùng cần chọn **một phương án trong một nhóm**.

```html
<fieldset>
  <legend>Gói học</legend>

  <label>
    <input type="radio" name="plan" value="basic" checked>
    Cơ bản
  </label>

  <label>
    <input type="radio" name="plan" value="advanced">
    Nâng cao
  </label>

  <label>
    <input type="radio" name="plan" value="expert">
    Chuyên sâu
  </label>
</fieldset>
```

Các radio được nhóm theo quy tắc của HTML, trong trường hợp phổ biến là **cùng tên `name` và cùng form owner**. Khi chọn một radio, trình duyệt cập nhật checkedness để chỉ một lựa chọn trong nhóm tương ứng được chọn.

### 8.1. Đọc radio đang chọn

```js
const selectedPlan = document.querySelector(
  'input[name="plan"]:checked'
);

console.log(selectedPlan?.value ?? "Chưa chọn");
```

Trong ví dụ, ban đầu kết quả là `"basic"`. Nếu người dùng chọn Nâng cao, kết quả thành `"advanced"`.

### 8.2. Đừng đọc radio đầu tiên của nhóm rồi coi là đáp án

Sai:

```js
const plan = document.querySelector('input[name="plan"]');
console.log(plan?.value);
```

Đoạn này chỉ lấy **radio đầu tiên**, không kiểm tra radio nào đang được đánh dấu.

Đúng trong ngữ cảnh nhóm đã xác định:

```js
const plan = document.querySelector(
  'input[name="plan"]:checked'
);
console.log(plan?.value);
```

Với trang chứa nhiều form có radio cùng tên, hãy **giới hạn truy vấn vào form cụ thể** để tránh lấy nhầm nhóm.

### 8.3. Chọn bằng JavaScript

```js
const advanced = document.querySelector(
  'input[name="plan"][value="advanced"]'
);

if (advanced) {
  advanced.checked = true;
}
```

Trong một nhóm radio phù hợp, việc chọn một radio sẽ làm các radio còn lại trong nhóm không còn checked theo quy tắc tương ứng.

### 8.4. `defaultChecked` cho từng radio

Attribute `checked` quyết định trạng thái khai báo ban đầu:

```html
<input type="radio" name="plan" value="basic" checked>
<input type="radio" name="plan" value="advanced">
```

Sau khi người dùng đổi gói, `defaultChecked` của radio Cơ bản có thể vẫn là `true`, còn `checked` hiện tại của nó là `false`.

**Đừng** đặt nhiều attribute `checked` trong cùng nhóm rồi dựa vào trình duyệt tự xử lý để đoán cái nào là mặc định. Hãy khai báo một phương án rõ ràng.

### 8.5. Radio chưa được chọn có được gửi không?

Nếu nhóm không có radio nào được chọn, thường không có cặp `plan=...` trong dữ liệu form. Đừng mặc định nó gửi chuỗi rỗng.

Nếu người dùng **bắt buộc chọn** một phương án, dùng `required` đúng cách và luôn xác thực ở máy chủ; cần nêu rõ yêu cầu qua `legend` hoặc văn bản hỗ trợ.

## 9. `select` và `option`: `selected` có hai tầng trạng thái

Một select một lựa chọn:

```html
<label for="region">Khu vực</label>
<select id="region" name="region">
  <option value="north" selected>Miền Bắc</option>
  <option value="central">Miền Trung</option>
  <option value="south">Miền Nam</option>
</select>
```

Người dùng chọn **Miền Nam**.

### 9.1. Các property quan trọng

| API | Ý nghĩa |
| --- | --- |
| `select.value` | Giá trị của option đang chọn theo quy tắc single-select, hoặc chuỗi rỗng nếu không có lựa chọn phù hợp |
| `select.selectedIndex` | Chỉ số option được chọn đầu tiên trong danh sách `options`, bắt đầu từ 0; có thể là `-1` |
| `select.selectedOptions` | Tập hợp các option đang được chọn |
| `option.selected` | Trạng thái **đang chọn hiện tại** của một option |
| `option.defaultSelected` | Trạng thái mặc định phản ánh attribute `selected` |
| `option.value` | Chuỗi giá trị của option, dùng khi gửi form |
| `option.text` | Văn bản hiển thị của option theo API tương ứng |

Sau tương tác:

```js
const region = document.querySelector("#region");

if (region) {
  console.log(region.value); // "south"
  console.log(region.selectedIndex); // 2
  console.log(
    [...region.selectedOptions].map((option) => option.value)
  ); // ["south"]

  const north = region.options[0];
  console.log(north.selected); // false
  console.log(north.defaultSelected); // true
}
```

### 9.2. Attribute `selected` giống `checked` về vai trò mặc định

```html
<option value="north" selected>Miền Bắc</option>
```

Attribute `selected` thường xác định **lựa chọn mặc định**, không nhất thiết thay đổi khi người dùng chọn một option khác. `option.selected` mới phản ánh trạng thái hiện tại.

Do đó, đọc:

```js
option.hasAttribute("selected")
```

không phải cách đáng tin để biết option đang được chọn sau tương tác.

### 9.3. `select.value` lấy từ option.value

```html
<select name="language" id="language">
  <option value="vi">Tiếng Việt</option>
  <option value="en" selected>English</option>
</select>
```

Kết quả:

```js
const language = document.querySelector("#language");
console.log(language?.value); // "en"
```

Đừng nhầm **chữ người dùng nhìn thấy** là `"English"` với **giá trị nghiệp vụ** `"en"`.

Nếu option không có attribute `value`, trình duyệt dùng giá trị suy ra từ văn bản của option theo quy tắc HTML. Với hệ thống gửi dữ liệu có mã xác định, nên **khai báo `value` rõ ràng**.

### 9.4. Single-select không phải lúc nào cũng có một option được chọn

Trình duyệt có các quy tắc chọn mặc định khi không có `selected` và có thể tự chọn một option trong danh sách phù hợp. Tuy nhiên, trong một số trạng thái như sau khi script đặt giá trị không khớp, `selectedIndex` có thể là `-1`.

```js
const region = document.querySelector("#region");

if (region) {
  region.value = "unknown";
  console.log(region.selectedIndex); // Có thể là -1
}
```

Vì vậy, đừng viết logic mặc định “`select.selectedIndex` luôn ≥ 0”.

### 9.5. Select có placeholder và required

```html
<label for="city">Thành phố</label>
<select id="city" name="city" required>
  <option value="">-- Chọn thành phố --</option>
  <option value="hcm">TP. Hồ Chí Minh</option>
  <option value="hn">Hà Nội</option>
</select>
```

Với mẫu phổ biến này, option đầu là lựa chọn hướng dẫn có giá trị rỗng; người dùng cần chọn một giá trị hợp lệ để vượt qua kiểm tra `required`.

**Lưu ý:** hành vi placeholder label option của select có các điều kiện cụ thể về cấu trúc/select size/multiple. Đừng suy từ ví dụ này rằng mọi option `value=""` trong mọi select đều là placeholder theo tiêu chuẩn. Máy chủ vẫn phải kiểm tra giá trị hợp lệ.

## 10. `select multiple`: không thể chỉ đọc một `value`

Một danh sách cho chọn nhiều giá trị:

```html
<label for="topics">Chủ đề quan tâm</label>
<select id="topics" name="topic" multiple size="4">
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="a11y" selected>Accessibility</option>
  <option value="js">JavaScript</option>
</select>
```

Ở trạng thái đầu, hai option được chọn: `html` và `a11y`.

### 10.1. Cách đọc toàn bộ giá trị

```js
const topics = document.querySelector("#topics");

if (topics) {
  const selectedValues = [...topics.selectedOptions]
    .map((option) => option.value);

  console.log(selectedValues); // ["html", "a11y"]
}
```

`select.value` của một select nhiều lựa chọn **không trả về toàn bộ mảng**; nó phản ánh giá trị option được chọn đầu tiên theo quy tắc tương ứng.

### 10.2. Cách đọc từ `options`

```js
const selectedValues = [...topics.options]
  .filter((option) => option.selected)
  .map((option) => option.value);
```

Đây là cách thay thế khi cần kiểm tra từng option.

### 10.3. FormData có thể chứa nhiều cặp cùng tên

Khi select có `name="topic"` và nhiều option được chọn, dữ liệu form có thể gồm:

```text
topic=html
topic=a11y
```

Đây không phải lỗi trùng tên: với multi-select và nhóm checkbox, một tên có thể có **nhiều giá trị**.

```js
const formData = new FormData(form);
console.log(formData.getAll("topic"));
```

`getAll()` phù hợp hơn `get()` khi cần lấy tất cả giá trị của một tên.

### 10.4. Hướng dẫn thao tác nhiều lựa chọn

Multi-select gốc có thể đòi hỏi tổ hợp phím/kiểu thao tác khác nhau theo hệ điều hành. Với sản phẩm dành cho nhiều đối tượng, hãy cân nhắc dùng **nhóm checkbox có `fieldset`/`legend`** khi thao tác lựa chọn nhiều bằng select gây khó hiểu.

Không chỉ chọn thành phần vì nó trông gọn; **khả năng sử dụng bằng bàn phím và công nghệ hỗ trợ** mới là tiêu chí quan trọng.

## 11. Đặt giá trị bằng JavaScript: property hiện tại và giá trị mặc định

### 11.1. Input văn bản

```js
nameInput.value = "Giá trị mới";
nameInput.defaultValue = "Mặc định mới";
```

Hành vi của hai phép gán không đồng nghĩa nhau.

### 11.2. Checkbox

```js
checkbox.checked = true;         // Trạng thái hiện tại
checkbox.defaultChecked = false; // Mặc định khi reset
```

### 11.3. Radio

```js
advancedRadio.checked = true;
```

Phép gán có thể làm radio khác trong cùng nhóm không còn checked.

### 11.4. Select

```js
select.value = "central";
```

hoặc:

```js
select.selectedIndex = 1;
```

hoặc với một option cụ thể:

```js
option.selected = true;
```

Hãy dùng cách phù hợp với mục tiêu. Nếu giá trị từ máy chủ là mã ổn định, đặt `select.value` theo mã thường dễ hiểu hơn một chỉ số phụ thuộc thứ tự option.

### 11.5. Mặc định của option

```js
option.defaultSelected = true;
```

Đây là thay đổi giá trị mặc định tương ứng với attribute `selected`, không đồng nghĩa “đặt mọi trạng thái hiện tại thành đúng” trong mọi tình huống đã có tương tác.

### 11.6. Không quên trạng thái trong form động

Nếu ứng dụng thay toàn bộ `innerHTML` của một form để cập nhật giao diện, các nút input cũ có thể bị thay bởi các phần tử mới, khiến **giá trị người dùng vừa nhập mất** nếu chưa được lưu.

Nếu chỉ cần cập nhật một thông báo, hãy sửa chính nút thông báo bằng `textContent` thay vì dựng lại toàn bộ form.

## 12. Các loại input khác: `value` không phải lúc nào cũng giống chữ hiển thị

### 12.1. `type="number"`

```html
<label for="quantity">Số lượng</label>
<input
  id="quantity"
  name="quantity"
  type="number"
  min="1"
  max="20"
  value="3">
```

JavaScript:

```js
const quantity = document.querySelector("#quantity");

if (quantity) {
  console.log(quantity.value); // Chuỗi, ví dụ "3"
  console.log(quantity.valueAsNumber); // Số, ví dụ 3
}
```

`value` là **chuỗi**, ngay cả với `type="number"`. `valueAsNumber` cho số khi chuyển được; với ô trống hoặc không thể biểu diễn phù hợp, có thể nhận `NaN`.

```js
if (quantity && Number.isFinite(quantity.valueAsNumber)) {
  console.log("Số hợp lệ:", quantity.valueAsNumber);
} else {
  console.log("Chưa có số có thể dùng.");
}
```

Đừng nhầm `Number("") === 0` với “người dùng đã nhập 0”. Khi trường trống, cần kiểm tra rõ.

### 12.2. `type="range"`

```html
<label for="level">Mức độ</label>
<input
  id="level"
  name="level"
  type="range"
  min="0"
  max="100"
  value="40">
<output id="level-text">40</output>
```

Khi người dùng kéo, `range.value` là chuỗi hiện tại; `range.valueAsNumber` cho số phù hợp.

```js
const level = document.querySelector("#level");
const levelText = document.querySelector("#level-text");

if (level && levelText) {
  level.addEventListener("input", () => {
    levelText.value = level.value;
  });
}
```

Nếu script không chạy, input range vẫn là điều khiển HTML gốc, nhưng dòng số `output` sẽ không theo sát thay đổi; sản phẩm cần quyết định liệu phần số bên cạnh có phải chức năng cốt lõi hay không.

### 12.3. `type="date"`

```html
<label for="start">Ngày bắt đầu</label>
<input id="start" name="start" type="date">
```

Dù giao diện date picker hiển thị theo ngôn ngữ/hệ điều hành, `input.value` khi có ngày hợp lệ thường có dạng ngày chuẩn như `"2027-03-15"`.

Không nên dùng chuỗi hiển thị của date picker để suy ra `value` theo một cách tự chế. Có thể sử dụng `valueAsDate` hoặc `valueAsNumber` cho những trường hợp và loại input phù hợp, rồi kiểm tra giá trị rỗng/không hợp lệ và quy tắc múi giờ.

**Lưu ý:** `valueAsDate` không nên được hiểu mặc định là “một ngày địa phương ở múi giờ của người dùng” khi chuyển sang `Date` JavaScript. Cách chuyển ngày–thời gian cần được thiết kế cẩn thận để tránh lệch ngày.

### 12.4. `type="color"`

```html
<label for="accent">Màu nhấn</label>
<input
  id="accent"
  name="accent"
  type="color"
  value="#224488">
```

`value` biểu diễn giá trị màu theo dạng được input hỗ trợ, không phải tên tiếng Việt của màu. Không dùng color picker làm phương tiện **duy nhất** để truyền tải tình trạng “đúng/sai” trong form.

### 12.5. `type="file"` là ngoại lệ quan trọng

```html
<label for="attachment">Tệp đính kèm</label>
<input
  id="attachment"
  name="attachment"
  type="file">
```

Với file input:

- `input.files` chứa `FileList` với tệp được người dùng chọn.
- `input.value` không phải đường dẫn thật có thể tin cậy; một số trình duyệt dùng chuỗi giả như `C:\fakepath\...` nhằm bảo vệ riêng tư.
- Script **không thể gán tùy ý một đường dẫn không rỗng** vào `fileInput.value` để chọn tệp trên máy người dùng.
- Có thể gán chuỗi rỗng trong những tình huống phù hợp để xóa lựa chọn.

Đọc thông tin tệp được chọn:

```js
const fileInput = document.querySelector("#attachment");

if (fileInput) {
  const file = fileInput.files?.[0];

  if (file) {
    console.log("Tên:", file.name);
    console.log("Kích thước:", file.size);
    console.log("Kiểu:", file.type);
  } else {
    console.log("Chưa chọn tệp.");
  }
}
```

Nếu form gửi tệp tới máy chủ, cần `enctype="multipart/form-data"` và endpoint phù hợp. Máy chủ phải kiểm tra quyền, giới hạn dung lượng và loại/nội dung tệp, không tin chỉ vào `accept` hoặc tên file từ client.

### 12.6. `type="hidden"` là dữ liệu, không phải bảo vệ quyền

```html
<input type="hidden" name="step" value="2">
```

Hidden input vẫn có thể tham gia dữ liệu form. Người dùng có thể sửa DOM hoặc tự gửi HTTP request, vì vậy **giá trị hidden không phải nguồn đáng tin** cho quyền truy cập hay giá cả.

## 13. Sự kiện `input` và `change`: đọc đúng lúc

Một trường có thể đổi trạng thái vì người dùng, vì script hoặc vì thao tác reset. Không phải mọi thay đổi đều tự phát cùng một sự kiện.

### 13.1. `input`: phản ứng khi người dùng đang chỉnh

```html
<label for="search">Từ khóa</label>
<input id="search" name="q" type="search">

<p id="search-preview">Chưa có từ khóa.</p>
```

```js
const search = document.querySelector("#search");
const preview = document.querySelector("#search-preview");

if (search && preview) {
  search.addEventListener("input", () => {
    preview.textContent =
      search.value === ""
        ? "Chưa có từ khóa."
        : "Đang nhập: " + search.value;
  });
}
```

Với text input, sự kiện `input` thường phát khi nội dung được thay đổi bởi thao tác người dùng, giúp cập nhật phản hồi gần thời gian thực.

### 13.2. `change`: phản ứng khi thay đổi được xác nhận theo loại control

```js
const region = document.querySelector("#region");

if (region) {
  region.addEventListener("change", () => {
    console.log("Khu vực được chọn:", region.value);
  });
}
```

`change` có hành vi theo từng loại điều khiển:

- Với select, thường gắn với việc chọn một phương án.
- Với checkbox/radio, liên quan đến việc trạng thái chọn được thay đổi theo quy tắc của chúng.
- Với text input, thường xảy ra khi sự thay đổi được **commit**, chẳng hạn sau khi rời trường, không nhất thiết mỗi ký tự gõ.

### 13.3. Gán property bằng script có tự phát `input` không?

**Không tự động.** Ví dụ:

```js
const field = document.querySelector("#search");

if (field) {
  field.value = "HTML";
}
```

Phép gán trực tiếp `field.value = "HTML"` thông thường **không tự phát sự kiện `input` hay `change`**.

Nếu ứng dụng tự đồng bộ giao diện sau khi đổi giá trị bằng script, hãy **gọi hàm cập nhật chung**; không nên dựa vào một sự kiện người dùng giả định sẽ tự xảy ra.

```js
function renderPreview(field, preview) {
  preview.textContent = "Giá trị: " + field.value;
}

field.value = "DOM";
renderPreview(field, preview);
```

Nếu thật sự cần phát sự kiện tùy chọn để tích hợp các thành phần, có thể dùng `dispatchEvent` một cách có chủ ý; cần hiểu đó là sự kiện tạo bởi script, không tương đương mọi thao tác người dùng thật.

### 13.4. Checkbox và radio: đọc `checked` trong handler

```js
newsletter.addEventListener("change", () => {
  console.log("Đang chọn:", newsletter.checked);
});
```

Đừng sử dụng `newsletter.value` thay cho trạng thái lựa chọn. `value` là chuỗi gửi khi được chọn.

### 13.5. Tránh cập nhật quá dày gây khó cho công nghệ hỗ trợ

Nếu mỗi phím gõ đều thay đổi một vùng `role="alert"` hoặc `aria-live="assertive"`, trình đọc màn hình có thể liên tục bị ngắt. Với phản hồi không khẩn cấp như số ký tự, dùng văn bản hiển thị và mức công bố phù hợp; với lỗi quan trọng, cung cấp thông báo rõ khi cần thay vì phát cảnh báo liên tục.

## 14. `form.reset()`: quay về mặc định, không nhất thiết xóa trắng

Form:

```html
<form id="settings">
  <label for="nickname">Biệt danh</label>
  <input id="nickname" name="nickname" value="An">

  <label>
    <input id="mailing" type="checkbox"
           name="mailing" value="yes" checked>
    Nhận thông báo
  </label>

  <label for="language">Ngôn ngữ</label>
  <select id="language" name="language">
    <option value="vi" selected>Tiếng Việt</option>
    <option value="en">English</option>
  </select>

  <button type="reset">Đặt lại</button>
</form>
```

Người dùng đổi tên thành “Bình”, bỏ checkbox và chọn English. Khi kích hoạt nút reset, trình duyệt thực hiện thuật toán đặt lại trạng thái các control phù hợp.

Kết quả thường trở về:

- `nickname.value === "An"`.
- `mailing.checked === true`.
- `language.value === "vi"`.

### 14.1. Reset khác “clear form”

`reset()` **không có nghĩa** tất cả giá trị trở thành `""` hoặc checkbox thành false. Nó thường trả giá trị về các **mặc định** đã khai báo.

Nếu mặc định thay đổi qua `defaultValue`, `defaultChecked` hoặc `defaultSelected`, reset có thể sử dụng các mặc định **đã cập nhật**.

### 14.2. Reset khác reload trang

Reset là thao tác đối với trạng thái form đang có. Reload có thể nhận HTML mới từ máy chủ hoặc được trình duyệt khôi phục một phần trạng thái nhập tùy bối cảnh.

Không thiết kế nghiệp vụ dựa trên suy luận rằng reload luôn giống reset.

### 14.3. `reset` event và thứ tự đọc

`reset` là sự kiện liên quan đến hành động reset form, có thể được xử lý hoặc hủy theo cơ chế tương ứng. Một callback `reset` được gọi ở thời điểm yêu cầu reset; bạn **không nên giả định** đọc `input.value` ngay trong callback luôn là dữ liệu **sau khi thuật toán reset đã hoàn tất**.

Nếu cần cập nhật một giao diện phản ánh dữ liệu sau reset, hãy tổ chức mã theo thời điểm đúng, ví dụ gọi hàm cập nhật trong một tác vụ sau khi xử lý reset mặc định hoặc chủ động quản lý thao tác reset có kiểm tra.

### 14.4. Reset không khôi phục mọi thứ tùy ý

Thao tác reset không đồng nghĩa quay lại toàn bộ DOM/HTML source ban đầu. Các thay đổi như thêm/xóa option, đổi `disabled` hoặc thay cấu trúc form bằng JavaScript có thể không tự bị đảo ngược chỉ vì gọi `form.reset()`.

**Không dùng reset làm chức năng Undo cho mọi hành động của ứng dụng**.

## 15. `FormData`: dữ liệu hiện tại sẽ được tạo thành các cặp tên–giá trị ra sao?

Lúc người dùng gửi biểu mẫu, trình duyệt không duyệt HTML source để lấy attribute `checked`/`selected` mặc định. Nó xây dữ liệu theo **trạng thái hiện tại** và các quy tắc về điều khiển đủ điều kiện tham gia.

HTML:

```html
<form id="registration" action="/dang-ky" method="post">
  <label for="full-name">Họ tên</label>
  <input
    id="full-name"
    name="full_name"
    value="Nguyễn An">

  <label>
    <input
      type="checkbox"
      name="newsletter"
      value="yes"
      checked>
    Nhận bản tin
  </label>

  <fieldset>
    <legend>Gói học</legend>
    <label>
      <input type="radio" name="plan" value="basic" checked>
      Cơ bản
    </label>
    <label>
      <input type="radio" name="plan" value="advanced">
      Nâng cao
    </label>
  </fieldset>

  <button type="submit">Đăng ký</button>
</form>
```

JavaScript để xem **ảnh chụp dữ liệu hiện tại** mà không gửi:

```js
const form = document.querySelector("#registration");

if (form) {
  const data = new FormData(form);

  console.log(data.get("full_name"));
  console.log(data.get("newsletter"));
  console.log(data.get("plan"));
}
```

Nếu người dùng sửa tên thành “Nguyễn Bình”, bỏ checkbox và chọn Nâng cao, kết quả có thể là:

```text
Nguyễn Bình
null
advanced
```

### 15.1. Những quy tắc quan trọng

| Điều khiển | Khi nào có dữ liệu trong form? | Cách đọc ví dụ |
| --- | --- | --- |
| Input text có `name` và không bị loại theo quy tắc form | Dùng current value, có thể là chuỗi rỗng | `data.get("full_name")` |
| Checkbox | Chỉ khi được checked | `data.get("newsletter")` hoặc `null` |
| Radio group | Radio đang checked đóng góp giá trị | `data.get("plan")` |
| Select single | Option được chọn phù hợp | `data.get("region")` |
| Select multiple | Một cặp cho mỗi option được chọn phù hợp | `data.getAll("topic")` |
| Textarea | Current value | `data.get("note")` |
| Input file | File theo cơ chế upload/form data | `data.get("attachment")` |
| Control `disabled` | Thông thường không tham gia dữ liệu form | Không có entry tương ứng |

Đây là mô tả phổ biến cho các control gốc. Quy tắc HTML về **successful controls** và việc tạo entry list có những chi tiết chuyên biệt, chẳng hạn submitter và loại nút.

### 15.2. Không có `name`, không có entry tương ứng

```html
<input id="unamed" value="Có giá trị nhìn thấy">
```

Control không có `name` thích hợp thường **không tạo một entry tên–giá trị** khi form được gửi. `id` không tự thay thế `name`.

### 15.3. `disabled` và `readonly` khác nhau

```html
<input name="code" value="ABC" readonly>
<input name="internal" value="DEF" disabled>
```

- `readonly` trên loại input hỗ trợ vẫn để giá trị có thể **tham gia dữ liệu form**.
- `disabled` thường loại điều khiển khỏi tương tác và dữ liệu form.

Không coi `readonly`/`disabled` là bảo mật. Máy chủ vẫn xác minh các giá trị và quyền.

### 15.4. Submitter có thể ảnh hưởng dữ liệu

Một form có hai nút:

```html
<button type="submit" name="action" value="draft">
  Lưu nháp
</button>

<button type="submit" name="action" value="publish">
  Xuất bản
</button>
```

Nút được sử dụng để gửi (*submitter*) có thể đóng góp một entry riêng. `new FormData(form)` không tự tương đương việc nhấn một nút submit cụ thể; khi cần mô phỏng theo submitter và môi trường hỗ trợ, có thể sử dụng constructor tương ứng với submitter.

```js
const data = new FormData(form, publishButton);
```

Cần kiểm tra API và ngữ cảnh thật. Đừng suy rằng mọi nút submit đều được thêm vào mỗi lần gửi.

### 15.5. `FormData` là ảnh chụp tại thời điểm tạo

```js
const data = new FormData(form);
input.value = "Giá trị mới";
```

Đối tượng `data` đã được tạo trước đó **không tự cập nhật mọi entry** mỗi khi input thay đổi. Muốn đọc trạng thái mới từ form, tạo một `FormData` mới hoặc quản lý cấu trúc dữ liệu ứng dụng có chủ đích.

## 16. Đừng nhầm giá trị DOM với dữ liệu server đã chấp nhận

Một input có `value` đúng định dạng không có nghĩa máy chủ đã lưu giá trị ấy.

Quy trình cần phân biệt:

```text
Người dùng sửa form
       │
       ▼
DOM current state
       │
       ▼
Kiểm tra HTML/JS trên client
       │
       ▼
Tạo entry list và gửi yêu cầu
       │
       ▼
Máy chủ kiểm tra quyền, dữ liệu, nghiệp vụ
       │
   ┌───┴────┐
   │        │
 Hợp lệ   Có lỗi
   │        │
   ▼        ▼
 Lưu      Trả lỗi, giữ dữ liệu
   │        │
   └───┬────┘
       ▼
Phản hồi rõ ràng cho người dùng
```

### 16.1. `required` và `type` giúp kiểm tra sớm, không thay máy chủ

```html
<label for="contact-email">Email liên hệ</label>
<input
  id="contact-email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

Trình duyệt có thể kiểm tra ràng buộc trước khi gửi, nhưng:

- Dữ liệu client có thể bị sửa ngoài giao diện.
- JavaScript và validation phía trình duyệt có thể bị bỏ qua.
- Hệ thống thật có các quy tắc nghiệp vụ không nằm trong HTML.

**Máy chủ phải tự kiểm tra**.

### 16.2. Phản hồi lỗi nên giữ current value của người dùng

Nếu người dùng gửi form nhưng máy chủ trả lỗi, ví dụ tên hợp lệ nhưng email trùng, trang phản hồi nên giữ lại dữ liệu phù hợp để người dùng không phải nhập từ đầu.

HTML được render từ máy chủ có thể dùng **giá trị đã gửi và được escape an toàn** làm giá trị mặc định cho lần render mới.

Ví dụ:

```html
<label for="full-name-again">Họ tên</label>
<input
  id="full-name-again"
  name="full_name"
  value="Nguyễn Bình">
```

Đây là **một tài liệu HTML mới** với default value mới, không có nghĩa attribute của tài liệu cũ đã tự thay đổi khi người dùng gõ.

### 16.3. Không khôi phục mọi dữ liệu nhạy cảm

Không nên render lại mật khẩu bằng `value` sau lỗi; file input không thể được khôi phục bằng một đường dẫn do máy chủ chèn. Dữ liệu nhạy cảm cần chính sách xử lý phù hợp.

### 16.4. Escape dữ liệu khi đưa vào HTML

Không nối chuỗi người dùng trực tiếp vào:

```html
<input value="DỮ LIỆU KHÔNG TIN CẬY">
```

bằng cách ghép chuỗi thô. Máy chủ cần HTML-escape giá trị thuộc tính theo ngữ cảnh; script client khi tạo element có thể gán property hoặc dùng `textContent` cho chữ thay vì `innerHTML` với chuỗi không đáng tin cậy.

## 17. Trình duyệt có thể khôi phục trạng thái khi quay lại trang

Một tình huống khác biệt giữa source và current state là **khôi phục trạng thái**.

Ví dụ:

1. Người dùng mở form với tên mặc định “An”.
2. Họ nhập “Bình” nhưng chưa gửi.
3. Họ chuyển sang trang khác.
4. Họ bấm Back.

Tùy trình duyệt, lịch sử duyệt, cache, cấu hình autocomplete, điều kiện điều hướng và chính sách bảo mật, một số trường có thể được **giữ/khôi phục** dữ liệu trước đó.

### 17.1. Điều này ảnh hưởng gì?

Không thể mặc định rằng:

```js
input.value === input.defaultValue
```

luôn đúng ngay sau mỗi lần người dùng nhìn thấy trang.

Có trường hợp nội dung được trình duyệt phục hồi; cũng có trường hợp trang được tải mới và dùng mặc định từ HTML server.

### 17.2. `autocomplete` không phải nút bật/tắt duy nhất mọi cơ chế khôi phục

`autocomplete` hướng dẫn trình duyệt về khả năng hoàn thành dữ liệu và một số hành vi liên quan, nhưng không bảo đảm mọi trình duyệt đều khôi phục hoặc không khôi phục chính xác theo cùng một cách.

Đừng dùng `autocomplete="off"` như một lời hứa rằng mọi giá trị sẽ luôn bị xóa khi người dùng điều hướng.

### 17.3. Sự kiện `pageshow` và bfcache

Một trang có thể được khôi phục từ **back/forward cache (bfcache)**. Khi đó DOM và trạng thái JavaScript có thể được giữ thay vì tạo mới hoàn toàn.

```js
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    console.log("Trang có thể vừa được khôi phục từ bfcache.");
  }
});
```

Không nên coi `pageshow` và `DOMContentLoaded` là cùng một thứ: lịch sử điều hướng và khôi phục có những đường đi khác nhau.

### 17.4. Thiết kế chức năng dựa trên current state, không suy theo source

Khi cần hiển thị tóm tắt trước khi gửi, hãy lấy giá trị hiện tại khi người dùng mở tóm tắt. Tránh dùng dữ liệu đã đọc quá sớm rồi cho rằng nó vẫn khớp current state khi người dùng quay lại từ lịch sử.

## 18. Form với nội dung tạo động: gán `value` an toàn

Một trang có thể tải danh sách vùng miền từ API rồi thêm option vào select.

### 18.1. Tạo option bằng DOM API

```js
const region = document.querySelector("#region");

if (region) {
  const option = document.createElement("option");
  option.value = "island";
  option.textContent = "Khu vực đảo";

  region.append(option);
}
```

Ở đây:

- `option.value` là giá trị nghiệp vụ.
- `option.textContent` là nhãn nhìn thấy.
- `append` đưa option vào DOM.

Không tự động xem option vừa thêm là lựa chọn của người dùng; nếu cần đặt mặc định hay current selection, làm việc đó có chủ đích.

### 18.2. Đừng xóa lựa chọn khi thay toàn bộ danh sách

Ví dụ rủi ro:

```js
select.innerHTML = "<option value='a'>A</option>";
```

Nếu người dùng đã chọn `b`, bạn vừa thay toàn bộ option và làm mất lựa chọn cũ.

Khi cập nhật danh sách từ mạng:

1. Đọc current value hoặc danh sách selected values.
2. Xác nhận dữ liệu mới có những lựa chọn ấy không.
3. Thay danh sách bằng DOM API an toàn.
4. Khôi phục lựa chọn còn hợp lệ.
5. Nếu lựa chọn cũ không còn hợp lệ, thông báo rõ cho người dùng.
6. Không âm thầm gửi một lựa chọn khác mà người dùng chưa chấp nhận.

### 18.3. Nhiều option cùng `value`

Nếu hai option có cùng `value`, dữ liệu gửi có thể không đủ để phân biệt ý định. Với các lựa chọn mang ý nghĩa nghiệp vụ, nên dùng **mã ổn định, duy nhất trong nhóm**, trừ khi hệ thống thực sự chủ ý cho nhiều option cùng mã.

### 18.4. Khi API lỗi

Nếu danh sách cần API mà không tải được, không hiển thị một select rỗng kèm nút Gửi vẫn hoạt động như thể không có vấn đề. Cân nhắc:

- Render các lựa chọn cơ bản từ máy chủ trong HTML ban đầu.
- Hiển thị trạng thái “Chưa tải được danh sách”.
- Có đường retry phù hợp.
- Ngăn thao tác gửi dữ liệu không hợp lệ khi nghiệp vụ yêu cầu lựa chọn.
- Giữ dữ liệu các trường khác để tránh mất công người dùng.

## 19. Khả năng tiếp cận: trạng thái hiện tại phải được diễn đạt đúng

HTML form có nhiều ngữ nghĩa gốc giúp công nghệ hỗ trợ nhận biết điều khiển, tên và trạng thái.

### 19.1. Dùng `label` thật

```html
<label for="student-name">Họ tên</label>
<input
  id="student-name"
  name="full_name"
  type="text"
  value="Nguyễn An">
```

`label` cung cấp tên rõ ràng. Không dùng placeholder làm nhãn duy nhất, vì nó không phải mô tả ổn định khi người dùng nhập.

### 19.2. Nhóm checkbox và radio bằng `fieldset`/`legend`

```html
<fieldset>
  <legend>Hình thức nhận tài liệu</legend>

  <label>
    <input type="checkbox" name="format" value="pdf" checked>
    PDF
  </label>

  <label>
    <input type="checkbox" name="format" value="html">
    Trang HTML
  </label>
</fieldset>
```

Nhóm này có thể chọn **nhiều định dạng**. Với radio, dùng cùng `name` để mô tả **một lựa chọn**.

### 19.3. Trạng thái checkbox/radio/select có thể được công bố tự nhiên

Khi dùng đúng phần tử HTML:

- Checkbox có trạng thái được chọn hoặc không.
- Radio công bố quan hệ nhóm và tình trạng chọn theo hệ thống hỗ trợ.
- Select có lựa chọn hiện tại và danh sách option.

Không cần tự thêm `aria-checked` cho checkbox HTML gốc chỉ để lặp trạng thái đã có. Trạng thái ARIA tự tạo có thể bị lệch với `checked` hiện tại nếu script không đồng bộ đúng.

### 19.4. Lỗi cần gắn với trường

```html
<label for="work-email">Email công việc</label>
<input
  id="work-email"
  name="email"
  type="email"
  value="khong-dung"
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email chưa đúng định dạng. Ví dụ: an@example.org.
</p>
```

Khi người dùng sửa đúng và ứng dụng xác minh lại, cần cập nhật `aria-invalid`, thông báo lỗi và mô tả liên quan.

### 19.5. Không chỉ dùng màu cho trạng thái

Một checkbox chưa chọn hoặc select thiếu lựa chọn phải được diễn đạt bằng **chữ và ngữ nghĩa**, không chỉ viền đỏ. Người dùng trình đọc màn hình và người có khó khăn phân biệt màu cần biết **cần sửa điều gì**.

## 20. Ví dụ hoàn chỉnh: xem current state mà không chặn gửi form gốc

Tình huống: trang đăng ký tài liệu cho phép người dùng nhập họ tên, nhận bản tin, chọn gói học, chủ đề và ghi chú.

Mục tiêu:

- HTML có `action`, `method`, `name`, `label`, `fieldset`/`legend` để form **có nền tảng gửi dữ liệu** mà không cần JavaScript.
- JavaScript bổ sung nút **Xem dữ liệu hiện tại** và hiển thị tóm tắt.
- Nút xem trước bị ẩn khi script chưa hoạt động.
- Không dùng `getAttribute("checked")` hoặc `option.hasAttribute("selected")` để lấy lựa chọn hiện tại.
- Không gửi dữ liệu nhạy cảm vào log.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký nhận tài liệu | WEB_HTML</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 44rem;
      margin: 0 auto;
      padding: 1rem;
      line-height: 1.5;
    }

    label, fieldset, select, textarea {
      margin-block: 0.6rem;
    }

    input[type="text"], textarea, select {
      max-width: 100%;
    }

    .field-label {
      display: block;
      font-weight: 700;
    }

    button {
      font: inherit;
      padding: 0.5rem 0.8rem;
    }

    :focus-visible {
      outline: 3px solid #0753bf;
      outline-offset: 3px;
    }
  </style>
</head>

<body>
  <main>
    <h1>Đăng ký nhận tài liệu</h1>

    <p>
      Bạn có thể sửa các giá trị trước khi gửi.
      Nút xem trước chỉ là tiện ích bổ sung.
    </p>

    <form id="learning-form" action="/dang-ky" method="post">
      <div>
        <label class="field-label" for="full-name">
          Họ tên
        </label>

        <input
          id="full-name"
          name="full_name"
          type="text"
          value="Nguyễn An"
          autocomplete="name"
          required>
      </div>

      <fieldset>
        <legend>Gói học</legend>

        <label>
          <input
            type="radio"
            name="plan"
            value="basic"
            checked>
          Cơ bản
        </label>

        <label>
          <input
            type="radio"
            name="plan"
            value="advanced">
          Nâng cao
        </label>
      </fieldset>

      <div>
        <label class="field-label" for="region">
          Khu vực
        </label>

        <select id="region" name="region" required>
          <option value="north" selected>Miền Bắc</option>
          <option value="central">Miền Trung</option>
          <option value="south">Miền Nam</option>
        </select>
      </div>

      <fieldset>
        <legend>Định dạng tài liệu</legend>

        <label>
          <input
            type="checkbox"
            name="format"
            value="pdf"
            checked>
          PDF
        </label>

        <label>
          <input
            type="checkbox"
            name="format"
            value="html">
          HTML
        </label>
      </fieldset>

      <div>
        <label>
          <input
            id="newsletter"
            type="checkbox"
            name="newsletter"
            value="yes">
          Nhận bản tin định kỳ
        </label>
      </div>

      <div>
        <label class="field-label" for="note">
          Ghi chú
        </label>

        <textarea id="note" name="note" rows="3">Không có ghi chú.</textarea>
      </div>

      <p>
        <button type="button" id="preview-button" hidden>
          Xem dữ liệu hiện tại
        </button>
        <button type="reset">Đặt lại giá trị mặc định</button>
        <button type="submit">Gửi đăng ký</button>
      </p>
    </form>

    <section aria-labelledby="preview-heading">
      <h2 id="preview-heading">Tóm tắt trước khi gửi</h2>
      <p id="preview-text">
        Hãy kiểm tra dữ liệu trên biểu mẫu trước khi gửi.
      </p>
    </section>
  </main>

  <script>
    const form = document.querySelector("#learning-form");
    const previewButton = document.querySelector("#preview-button");
    const preview = document.querySelector("#preview-text");

    if (form && previewButton && preview) {
      previewButton.addEventListener("click", () => {
        const data = new FormData(form);

        const name = String(data.get("full_name") ?? "");
        const plan = String(data.get("plan") ?? "Chưa chọn");
        const region = String(data.get("region") ?? "Chưa chọn");
        const formats = data.getAll("format").map(String);
        const newsletter = data.has("newsletter");

        preview.textContent =
          "Tên: " + name +
          "; Gói: " + plan +
          "; Khu vực: " + region +
          "; Định dạng: " +
          (formats.join(", ") || "Chưa chọn") +
          "; Bản tin: " + (newsletter ? "Có" : "Không") + ".";

        // Ghi chú không được đưa vào đoạn xem trước nếu
        // sản phẩm chưa xác định quy tắc riêng tư phù hợp.
      });

      // Nút nâng cao chỉ có mặt khi đã gắn được handler.
      previewButton.hidden = false;
    }
  </script>
</body>
</html>
```

### 20.1. Khi người dùng đổi dữ liệu

Nếu họ sửa Họ tên, chọn Nâng cao, Miền Nam, bỏ PDF, chọn HTML, tích Bản tin, rồi bấm xem trước, `FormData(form)` được tạo **tại thời điểm nhấn nút**. Kết quả phản ánh current state, không phải source ban đầu.

Ví dụ tóm tắt:

```text
Tên: Nguyễn Bình; Gói: advanced; Khu vực: south;
Định dạng: html; Bản tin: Có.
```

Trong giao diện thực, có thể ánh xạ mã `advanced`, `south` sang nhãn hiển thị dễ hiểu nếu cần; ví dụ đang nhấn mạnh **giá trị gửi** của form.

### 20.2. Khi JavaScript bị tắt

- Nút **Xem dữ liệu hiện tại** vẫn mang `hidden` nên không trở thành nút vô dụng.
- Các trường, nhãn, lựa chọn và nút submit vẫn có mặt.
- Form vẫn có `action="/dang-ky"` và `method="post"`.
- Nút reset vẫn là chức năng HTML gốc.

**Giới hạn:** website thật cần triển khai endpoint `/dang-ky` và kiểm tra server; tệp HTML độc lập không tự đăng ký được.

### 20.3. Khi CSS không tải

Form vẫn có thứ tự hợp lý trong DOM; `label`, `fieldset`, `legend` và phần tử form gốc còn ngữ nghĩa và thao tác cơ bản. Không nên dùng CSS làm cách duy nhất để giải thích trường nào bắt buộc.

### 20.4. Tại sao nút xem trước không xử lý sự kiện `submit`?

Vì đây là chức năng **xem trước tùy chọn**, không nên chặn việc gửi form gốc. Nếu gọi `event.preventDefault()` trong listener submit chỉ để minh họa, người dùng không thể hoàn tất tác vụ khi JavaScript có lỗi hoặc mã không triển khai bước gửi thay thế đúng cách.

### 20.5. Form reset và nội dung xem trước

Sau khi reset, đoạn xem trước có thể vẫn chứa tóm tắt lần nhấn nút trước nếu không có mã cập nhật nó. Đây là một ví dụ về việc **các phần UI bổ sung cần được đồng bộ** với current state.

Một cải tiến là luôn tạo `FormData` mới khi người dùng nhấn “Xem dữ liệu hiện tại”, như ví dụ đã làm; hoặc xử lý `reset` và cập nhật tóm tắt **sau khi reset thực sự hoàn tất**. Đừng kết luận một bản tóm tắt đã hiển thị là dữ liệu đang có ở thời điểm bất kỳ.

## 21. Kiểm tra thực tế bằng DevTools

### 21.1. So sánh attribute và property

Mở Console trên trang có:

```html
<input id="demo" value="Ban đầu">
```

Chạy:

```js
const demo = document.querySelector("#demo");

console.table({
  current: demo?.value,
  default: demo?.defaultValue,
  attribute: demo?.getAttribute("value")
});
```

Đổi chữ trong ô nhập, chạy lại và quan sát.

### 21.2. So sánh checkbox

```js
const box = document.querySelector('input[type="checkbox"]');

if (box) {
  console.table({
    checked: box.checked,
    defaultChecked: box.defaultChecked,
    hasCheckedAttribute: box.hasAttribute("checked"),
    submissionValue: box.value
  });
}
```

Tích/bỏ chọn rồi chạy lại để nhìn thấy `checked` và `value` thực hiện **hai nhiệm vụ khác nhau**.

### 21.3. So sánh option được chọn

```js
const select = document.querySelector("select");

if (select) {
  console.log("Current value:", select.value);
  console.log("Selected index:", select.selectedIndex);

  console.table(
    [...select.options].map((option, index) => ({
      index,
      value: option.value,
      selected: option.selected,
      defaultSelected: option.defaultSelected
    }))
  );
}
```

Chọn option khác rồi kiểm tra `selected` thay đổi trong khi `defaultSelected` có thể giữ nguyên.

### 21.4. FormData và nhiều giá trị

```js
const form = document.querySelector("form");

if (form) {
  const data = new FormData(form);

  for (const [name, value] of data.entries()) {
    // Chỉ làm trong môi trường dữ liệu thử nghiệm.
    console.log(name, value);
  }
}
```

**Không ghi thông tin cá nhân, mật khẩu, tệp hoặc dữ liệu sản xuất vào log** chỉ để kiểm thử. Với form thật, nên dùng môi trường thử và dữ liệu giả.

### 21.5. Elements không phải kết luận cuối

DevTools Elements chủ yếu trình bày nút DOM và attribute. Trạng thái property như `checked` và `value` có thể không được thể hiện bằng việc thay chữ của attribute trong markup.

Hãy dùng Console để đọc **property hiện tại**, và kiểm tra panel **Properties** khi môi trường hỗ trợ. Đừng kết luận giá trị không đổi chỉ vì View Source vẫn như ban đầu.

### 21.6. Kiểm tra bàn phím và trình đọc màn hình

1. Tab đến trường văn bản, sửa bằng bàn phím.
2. Dùng Space để đổi checkbox.
3. Dùng phím điều hướng tương ứng để đổi radio/select.
4. Kiểm tra tên và trạng thái được công bố.
5. Reset rồi xác minh các control về mặc định.
6. Gửi dữ liệu thử và kiểm tra máy chủ nhận đúng các lựa chọn.
7. Thử khi JS/CSS không tải.
8. Kiểm tra focus và thông báo lỗi khi form gửi không thành công.

## 22. Những sai lầm thường gặp

**“`getAttribute("value")` luôn trả giá trị người dùng vừa gõ.”** Sai. Nó đọc DOM attribute, không phải current value của input.

**“`input.value` là một con số nếu type=number.”** Sai. `value` là chuỗi; `valueAsNumber` mới cung cấp giá trị số khi thích hợp.

**“Checkbox có `value="yes"` nghĩa là đã tích.”** Sai. Đọc `checked`.

**“`checked="false"` nghĩa là checkbox không chọn.”** Sai. Boolean attribute hiện diện vẫn thể hiện mặc định được checked.

**“`defaultChecked` cập nhật sau mỗi lần click.”** Sai. Nó phản ánh mặc định, không phải trạng thái đang chọn.

**“Radio đầu tiên của nhóm chính là radio được chọn.”** Sai. Cần truy vấn `:checked` hoặc lặp qua `checked`.

**“Mọi radio cùng `name` trên cả trang là một nhóm duy nhất.”** Chưa đủ chính xác. Form owner và các quy tắc nhóm cũng quan trọng.

**“`option.hasAttribute("selected")` cho biết option hiện tại.”** Sai sau khi người dùng đổi lựa chọn. Đọc `option.selected` hoặc `select.value`.

**“`select.value` của multiple là mảng.”** Sai. Để lấy mọi lựa chọn, dùng `selectedOptions` hoặc `FormData.getAll()`.

**“`selectedIndex` không bao giờ là -1.”** Sai. Có thể không có option đang được chọn.

**“`textarea.textContent` cập nhật từng ký tự người dùng nhập.”** Sai. Đọc `textarea.value`.

**“`form.reset()` xóa trắng mọi trường.”** Sai. Reset về mặc định theo quy tắc loại control.

**“Gán `input.value = "x"` sẽ phát event `input`.”** Không tự động. Script cần đồng bộ giao diện hoặc phát sự kiện có chủ đích.

**“Nút checkbox chưa tích sẽ gửi `name=false`.”** Sai. Nó thường không tạo entry tên–giá trị.

**“Control không có `name` vẫn gửi vì có `id`.”** Sai. `id` không thay thế `name` cho dữ liệu biểu mẫu.

**“`disabled` giống `readonly` về dữ liệu gửi.”** Sai. Disabled control thường không tham gia form data.

**“Đối tượng `FormData` cũ tự cập nhật khi người dùng tiếp tục sửa.”** Sai. Tạo snapshot mới khi cần dữ liệu hiện tại.

**“Hidden input là dữ liệu an toàn vì người dùng không nhìn thấy.”** Sai. Client hoàn toàn có thể bị sửa.

**“File input có thể được tự động điền bằng đường dẫn thật từ JavaScript.”** Sai trong mô hình bảo mật web thông thường.

**“Dữ liệu đã điền sẽ luôn mất khi quay lại trang.”** Không chắc; trình duyệt có thể phục hồi trạng thái trong những điều kiện nhất định.

**“Chỉ cần client validation thì server được phép tin dữ liệu.”** Sai. Server phải kiểm tra dữ liệu và quyền.

**“Trang đã có HTML hợp lệ thì JS lỗi sẽ không ảnh hưởng gì.”** Chỉ đúng nếu đường chức năng thiết yếu đã được cung cấp từ HTML và máy chủ. UI phụ thuộc script vẫn có thể lỗi.

## 23. Bài tập thực hành

### Bài 1: Attribute khác property

Cho:

```html
<input id="course" name="course" value="HTML">
```

Người dùng đổi nội dung thành “CSS”. Hãy dự đoán:

1. `course.value`.
2. `course.defaultValue`.
3. `course.getAttribute("value")`.
4. Giá trị được gửi nếu trường nằm trong form hợp lệ và không bị loại khỏi entry list.

### Bài 2: Dirty value và cập nhật mặc định

```html
<input id="code" value="A">
```

Script:

```js
code.value = "B";
code.setAttribute("value", "C");
```

Trong trường hợp text input thông thường, `code.value` và `code.defaultValue` sau hai dòng là gì? Nếu đặt trong form rồi reset, giá trị nào thường trở lại?

### Bài 3: Checkbox có `value` nhưng bỏ chọn

```html
<input
  id="subscribe"
  name="subscribe"
  type="checkbox"
  value="yes"
  checked>
```

Người dùng bỏ chọn. Hãy phân tích `checked`, `defaultChecked`, `value`, `hasAttribute("checked")` và entry FormData tương ứng.

### Bài 4: Nhóm radio

Viết ba radio gói học có `name="plan"`, các `value` lần lượt `basic`, `plus`, `pro`, mặc định chọn `basic`. Viết JavaScript đọc giá trị radio đang checked sau khi người dùng chọn `pro`. Tại sao không đọc radio đầu tiên?

### Bài 5: Select single

```html
<select id="city" name="city">
  <option value="hn" selected>Hà Nội</option>
  <option value="hcm">TP. Hồ Chí Minh</option>
</select>
```

Người dùng đổi sang TP. Hồ Chí Minh. Dự đoán `select.value`, `selectedIndex`, `options[0].selected` và `options[0].defaultSelected`.

### Bài 6: Select multiple

Tạo một select cho ba chủ đề `html`, `css`, `a11y`, cho phép chọn nhiều, mặc định chọn `html` và `a11y`. Viết JavaScript lấy **mảng tất cả value hiện tại**. Nếu có `name="topic"`, dùng FormData để lấy tất cả.

### Bài 7: Textarea

```html
<textarea id="note" name="note">Ghi chú cũ</textarea>
```

Người dùng gõ “Ghi chú mới”. Hãy giải thích sự khác nhau giữa `note.value`, `note.defaultValue` và `note.textContent`. API nào dùng để gửi form?

### Bài 8: Number input rỗng

```html
<input id="qty" type="number" min="1">
```

Khi trường còn rỗng, `qty.value` và `qty.valueAsNumber` thường là gì? Vì sao không nên tự dùng `Number(qty.value)` rồi coi kết quả 0 là số người dùng nhập?

### Bài 9: Reset không phải clear

Form có:

- Text input mặc định `"An"`.
- Checkbox có attribute `checked`.
- Select mặc định chọn `"vi"`.

Sau khi người dùng đổi hết, họ nhấn Reset. Trạng thái cuối thường là gì? Nếu script đã đổi `input.defaultValue` thành `"Bình"`, reset sẽ dùng mặc định nào?

### Bài 10: `input`, `change` và script

Một trang cập nhật tóm tắt khi trường text phát `input`. Script khác chạy `field.value = "DOM"`, nhưng tóm tắt không đổi. Vì sao? Nêu hai cách đồng bộ có chủ đích.

### Bài 11: FormData và control bị loại

Cho:

```html
<form id="f">
  <input name="a" value="1">
  <input name="b" value="2" disabled>
  <input name="c" value="3" readonly>
  <input id="d" value="4">

  <label>
    <input type="checkbox" name="agree" value="yes">
    Đồng ý
  </label>
</form>
```

Khi checkbox chưa chọn, `new FormData(f)` chứa những cặp tên–giá trị nào? Giải thích vai trò của `disabled`, `readonly`, `name` và `checked`.

### Bài 12: File input

Viết HTML có `input type="file"` để tải tệp và form gửi POST với mã hóa thích hợp. Viết JS đọc tên và kích thước tệp đầu tiên đã chọn. Giải thích vì sao không được tùy tiện gán đường dẫn tệp thật vào `input.value`.

### Bài 13: Lỗi sau khi gửi form

Người dùng nhập tên “Minh”, chọn gói “pro” và gửi. Máy chủ trả lỗi email. Nếu trang lỗi render lại mặc định cũ “An/basic”, điều gì bất tiện? Hãy nêu cách render lại current values đã gửi (trừ dữ liệu nhạy cảm), nhãn và thông báo lỗi.

### Bài 14: Form nhiều checkbox

Có ba checkbox cùng `name="format"`, hai checkbox được chọn. Nếu đọc `FormData.get("format")`, vì sao không có đủ thông tin? Viết cách dùng `getAll("format")` và xử lý trường hợp không chọn ô nào.

### Bài 15: Trình duyệt khôi phục form

Một người dùng gõ dữ liệu, đi tới trang khác rồi bấm Back. View Source vẫn là default cũ nhưng input đang hiện chữ vừa gõ. Hãy giải thích vì sao và cách kiểm tra; không giả định trình duyệt luôn khôi phục hoặc luôn làm mới.

### Bài 16: Thiết kế progressive enhancement

Một trang chỉ sinh toàn bộ form từ JavaScript. Khi bundle bị lỗi mạng, trang còn mỗi dòng “Đang tải...”. Hãy đề xuất ít nhất năm cải tiến để form có thể đọc và gửi bằng HTML khi script lỗi; tính năng xem trước hiện current state chỉ là bổ sung.

## 24. Đáp án tham khảo

### Đáp án bài 1

Sau khi người dùng đổi text input từ HTML sang CSS:

- `course.value` thường là `"CSS"`.
- `course.defaultValue` thường là `"HTML"`.
- `course.getAttribute("value")` thường là `"HTML"`.
- Dữ liệu gửi có `course=CSS` nếu trường có `name="course"` và thuộc một form được gửi hợp lệ.

### Đáp án bài 2

```text
code.value        → "B"
code.defaultValue → "C"
```

Gán `value` làm current value độc lập; `setAttribute("value", "C")` thay mặc định nhưng thường không ghi đè current value đã bị sửa. Khi reset form, current value thường về `"C"` theo mặc định lúc ấy.

### Đáp án bài 3

- `subscribe.checked`: `false`.
- `subscribe.defaultChecked`: `true`.
- `subscribe.value`: `"yes"`.
- `subscribe.hasAttribute("checked")`: `true`.
- Entry `subscribe`: thường **không có** trong dữ liệu form khi checkbox không chọn.

Đó là lý do không thể suy trạng thái checked từ `value` hay attribute mặc định.

### Đáp án bài 4

```html
<fieldset>
  <legend>Gói học</legend>

  <label>
    <input type="radio" name="plan" value="basic" checked>
    Cơ bản
  </label>

  <label>
    <input type="radio" name="plan" value="plus">
    Plus
  </label>

  <label>
    <input type="radio" name="plan" value="pro">
    Pro
  </label>
</fieldset>
```

```js
const chosen = document.querySelector('input[name="plan"]:checked');
console.log(chosen?.value ?? "Chưa chọn");
```

Sau khi chọn Pro, kết quả là `"pro"`. Radio đầu tiên chỉ có `value="basic"`, không còn là lựa chọn hiện tại.

### Đáp án bài 5

Sau khi chọn TP. Hồ Chí Minh:

- `city.value` là `"hcm"`.
- `city.selectedIndex` là `1`.
- `city.options[0].selected` là `false`.
- `city.options[0].defaultSelected` là `true` vì attribute `selected` ban đầu vẫn có.

### Đáp án bài 6

```html
<label for="topics">Chủ đề</label>
<select id="topics" name="topic" multiple size="3">
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="a11y" selected>Khả năng tiếp cận</option>
</select>
```

```js
const select = document.querySelector("#topics");

const values = select
  ? [...select.selectedOptions].map((o) => o.value)
  : [];

console.log(values); // Ban đầu: ["html", "a11y"]

// Khi select nằm trong form:
const data = new FormData(form);
console.log(data.getAll("topic"));
```

Dùng `getAll` cho tên có thể có nhiều entry.

### Đáp án bài 7

- `note.value`: `"Ghi chú mới"`.
- `note.defaultValue`: `"Ghi chú cũ"`.
- `note.textContent`: thường vẫn là văn bản mặc định `"Ghi chú cũ"`.
- Khi gửi form, dữ liệu hiện tại được lấy từ `value` theo quy tắc của textarea.

### Đáp án bài 8

Khi trống:

- `qty.value` thường là `""`.
- `qty.valueAsNumber` thường là `NaN`.

`Number("")` trả `0` do phép chuyển kiểu JavaScript, nhưng `0` không phải bằng chứng người dùng đã nhập 0. Cần kiểm tra chuỗi rỗng và giá trị số hợp lệ riêng.

### Đáp án bài 9

Sau reset:

- Text input về `"An"` nếu mặc định không đổi.
- Checkbox trở lại checked.
- Select trở lại giá trị `"vi"` theo mặc định.
- Nếu `input.defaultValue` đã được đổi thành `"Bình"`, reset thường lấy `"Bình"` làm mặc định mới.

Reset không đồng nghĩa xóa mọi dữ liệu.

### Đáp án bài 10

Gán property từ script không tự phát `input`. Hai cách:

1. Gọi trực tiếp một hàm cập nhật tóm tắt sau phép gán.
2. Nếu kiến trúc cần sự kiện, phát một sự kiện tạo bởi script bằng `dispatchEvent` có chủ đích và xử lý đúng nó.

Ví dụ nên ưu tiên hàm dùng chung:

```js
function syncPreview() {
  preview.textContent = field.value;
}

field.addEventListener("input", syncPreview);

field.value = "DOM";
syncPreview();
```

### Đáp án bài 11

Dữ liệu thường có:

```text
a=1
c=3
```

- `b` không có do disabled.
- `c` có dù readonly trên input hỗ trợ.
- `d` không có do thiếu name.
- `agree` không có do chưa checked.

Sau khi tích `agree`, dữ liệu sẽ có thêm `agree=yes`.

### Đáp án bài 12

```html
<form
  action="/upload"
  method="post"
  enctype="multipart/form-data">

  <label for="document-file">Tệp tài liệu</label>
  <input
    id="document-file"
    type="file"
    name="document">

  <button type="submit">Tải lên</button>
</form>
```

```js
const input = document.querySelector("#document-file");

const file = input?.files?.[0];

if (file) {
  console.log(file.name, file.size);
}
```

API file bảo vệ người dùng khỏi việc trang web tự chọn tệp bất kỳ trên máy. Máy chủ vẫn phải kiểm tra nội dung, dung lượng, quyền và quy tắc lưu.

### Đáp án bài 13

Nếu người dùng phải nhập lại tên và chọn lại gói, lỗi tăng công sức và dễ dẫn đến bỏ dở. Máy chủ nên render tài liệu lỗi với dữ liệu **hợp lệ, không nhạy cảm** đã gửi thành giá trị mặc định mới trong HTML, escape đúng ngữ cảnh, hiển thị thông báo và liên kết lỗi với trường.

Ví dụ:

```html
<label for="full-name">Họ tên</label>
<input
  id="full-name"
  name="full_name"
  value="Minh">

<fieldset>
  <legend>Gói học</legend>

  <label>
    <input type="radio" name="plan" value="basic">
    Cơ bản
  </label>

  <label>
    <input type="radio" name="plan" value="pro" checked>
    Pro
  </label>
</fieldset>

<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email chưa hợp lệ. Kiểm tra và thử lại.
</p>
```

Ví dụ chỉ minh họa cấu trúc; máy chủ phải kiểm tra lỗi thật và không tự phục hồi mật khẩu hay tệp đã chọn.

### Đáp án bài 14

`get` trả một entry tương ứng đầu tiên, không phải toàn bộ tập giá trị.

```js
const data = new FormData(form);
const formats = data.getAll("format");

if (formats.length === 0) {
  console.log("Chưa chọn định dạng nào.");
} else {
  console.log(formats);
}
```

Nếu checkbox không chọn, không có entry tương ứng. `getAll` trả mảng rỗng nếu không có tên đó.

### Đáp án bài 15

Trình duyệt có thể giữ hoặc khôi phục trạng thái form trong một số đường điều hướng, kể cả bfcache. HTML source vẫn mô tả mặc định, còn `input.value` đang giữ current value sau phục hồi.

Kiểm tra bằng Console:

```js
console.log(input.value);
console.log(input.defaultValue);
console.log(input.getAttribute("value"));
```

Có thể theo dõi `pageshow` và `event.persisted` khi thích hợp, nhưng phải kiểm thử trên trình duyệt cụ thể; không mặc định mọi lần Back đều như nhau.

### Đáp án bài 16

Các cải tiến:

1. Render `form` và các trường quan trọng trong HTML ngay từ máy chủ.
2. Dùng `action`/`method` phù hợp với endpoint thật.
3. Thêm `label`, `fieldset`/`legend` và `name` đúng.
4. Dùng `required`, `type=email` khi thích hợp và xác thực lại ở máy chủ.
5. Để nút submit là HTML gốc, không bắt buộc JavaScript mới gửi được.
6. Chỉ bật nút xem trước sau khi đã gắn handler.
7. Dùng `FormData` khi xem trước để đọc current state tại thời điểm nhấn.
8. Khi máy chủ trả lỗi, giữ các giá trị không nhạy cảm đã nhập.
9. Có thông báo rõ nếu chức năng cập nhật dữ liệu động bị lỗi.
10. Kiểm tra trang khi CSS, JS, mạng hoặc tài nguyên phụ bị chặn.

## 25. Checklist trước khi xuất bản

1. **HTML và DOM:** có phân biệt source, attribute, property và dữ liệu gửi không?
2. **Text input:** có đọc `input.value` thay vì `getAttribute("value")` cho current value?
3. **Default:** có dùng `defaultValue` đúng khi muốn thay mặc định?
4. **Textarea:** có đọc `textarea.value` thay vì `innerHTML`/`textContent` sau khi người dùng nhập?
5. **Checkbox:** có dùng `checked` để biết trạng thái chọn, không suy từ `value`?
6. **Boolean attribute:** có tránh `checked="false"` để biểu diễn không chọn?
7. **Radio:** có đọc `:checked` trong nhóm đúng form/name?
8. **Option:** có phân biệt `selected` với `defaultSelected`?
9. **Select:** có kiểm tra `selectedIndex=-1` và giá trị rỗng khi không chọn?
10. **Multiple:** có dùng `selectedOptions` hoặc `FormData.getAll`?
11. **Number:** có xử lý `valueAsNumber` là NaN và chuỗi rỗng?
12. **Date:** có hiểu chuẩn value khác cách date picker hiển thị?
13. **File:** có dùng `files` và tránh gán đường dẫn tệp tùy ý?
14. **Events:** có phân biệt `input`/`change` và phép gán property bằng script?
15. **Reset:** có hiểu reset về mặc định, không nhất thiết xóa trắng?
16. **FormData:** có tạo snapshot tại thời điểm cần trạng thái mới nhất?
17. **Name:** mọi field phải gửi có `name` phù hợp?
18. **Disabled:** có biết disabled control thường không gửi?
19. **Submitter:** nếu có nhiều nút submit, có xử lý hành động theo nút thật được sử dụng?
20. **Autocomplete:** không giả định một current value luôn bằng mặc định sau điều hướng?
21. **Dynamic DOM:** không làm mất trạng thái nhập khi thay toàn bộ form không cần thiết?
22. **Labels:** các trường có `label`, nhóm có `legend` rõ?
23. **Error:** có `aria-invalid`/`aria-describedby` đúng khi lỗi phát sinh và giữ dữ liệu thích hợp?
24. **Không chỉ màu:** thông báo trạng thái và lỗi có chữ dễ hiểu?
25. **Không log bí mật:** không log FormData thật có mật khẩu/tệp/dữ liệu cá nhân?
26. **Server:** có kiểm tra quyền và dữ liệu ngay tại máy chủ?
27. **No JS:** form vẫn có nội dung và đường gửi HTML gốc?
28. **CSS lỗi:** thứ tự đọc, nhãn và điều khiển còn nhận biết được?
29. **Bàn phím:** Tab, Space, phím mũi tên và các nút gửi/reset có hành vi phù hợp?
30. **Readback:** đã kiểm tra giá trị hiện tại sau tương tác, reset, lỗi mạng và quay lại trang?

## 26. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Input element:** https://html.spec.whatwg.org/multipage/input.html
- **WHATWG HTML Living Standard — Forms, controls and reset:** https://html.spec.whatwg.org/multipage/forms.html
- **WHATWG HTML Living Standard — Form submission:** https://html.spec.whatwg.org/multipage/form-control-infrastructure.html
- **MDN — HTMLInputElement.value:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value
- **MDN — HTMLInputElement.checked:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked
- **MDN — HTMLOptionElement.selected:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/selected
- **MDN — HTMLSelectElement.selectedOptions:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedOptions
- **MDN — HTMLTextAreaElement.value:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value
- **MDN — FormData:** https://developer.mozilla.org/en-US/docs/Web/API/FormData
- **MDN — HTMLFormElement.reset():** https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset
- **MDN — input event:** https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event
- **MDN — change event:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event

Các nguồn trên giúp đối chiếu quy tắc của từng loại control. Trình duyệt có thể có chi tiết khác nhau về phục hồi trạng thái, giao diện picker và hỗ trợ thiết bị; khi triển khai sản phẩm, hãy kiểm tra trên môi trường người dùng thực sự sử dụng.

**Ghi nhớ:** `value`, `checked` và `selected` ở dạng **DOM property** thể hiện trạng thái hiện tại của các điều khiển phù hợp, trong khi `value`/`checked`/`selected` ở **HTML attribute** thường mô tả cấu hình hoặc trạng thái mặc định. `FormData` tạo dữ liệu từ trạng thái đang có tại thời điểm lấy; `reset()` đưa về mặc định thay vì nhất thiết xóa trắng. Đọc đúng property, đồng bộ giao diện theo sự kiện thích hợp, dùng nhãn/ngữ nghĩa HTML và kiểm tra lại trên máy chủ sẽ giúp form phản ánh đúng lựa chọn của người dùng — kể cả khi họ sửa dữ liệu, quay lại trang, gửi gặp lỗi hoặc JavaScript không tải.
