# Giá trị mặc định, trạng thái hiện tại và dữ liệu người dùng đã chỉnh sửa

**Chương:** Thiết kế dữ liệu nhập  
**Học phần:** WEB_HTML

Một trang chỉnh sửa hồ sơ hiển thị sẵn tên **Nguyễn An**. Người dùng sửa thành **Nguyễn Bình**, bật hoặc tắt nhận thông báo, thay đổi lựa chọn khóa học rồi nhấn **Lưu** hoặc **Khôi phục**. Tại thời điểm đó, đâu là dữ liệu ban đầu, đâu là trạng thái đang được hiển thị, và điều gì thực sự được gửi đến máy chủ?

Để xây dựng biểu mẫu đúng, cần phân biệt **ba khái niệm liên quan nhưng không đồng nhất**:

1. **Giá trị mặc định (default):** thông tin được dùng để khởi tạo hoặc khôi phục điều khiển, thường xuất phát từ thuộc tính/nội dung trong HTML.
2. **Trạng thái hiện tại (current state):** giá trị, tình trạng đánh dấu hoặc lựa chọn mà phần tử biểu mẫu **đang có trong DOM**. Đây thường là dữ liệu dùng để gửi biểu mẫu.
3. **Dữ liệu người dùng đã chỉnh sửa (user-edited data):** thay đổi phát sinh từ tương tác của người dùng. Không thể xác định chắc chắn nguồn gốc thay đổi chỉ bằng cách so sánh hai chuỗi hoặc đọc một thuộc tính HTML.

Ví dụ:

```html
<label for="ten">Họ tên</label>
<input
  id="ten"
  name="hoTen"
  value="Nguyễn An"
>
```

Ban đầu, giá trị mặc định và giá trị hiện tại đều là `Nguyễn An`. Nếu người dùng thay chữ thành `Nguyễn Bình` thì **giá trị hiện tại** đổi, nhưng nội dung thuộc tính `value` trong HTML **không tự biến thành** `Nguyễn Bình`. Nếu họ xóa rồi gõ lại `Nguyễn An`, hai giá trị lại bằng nhau mặc dù đã có tương tác chỉnh sửa.

Bài học thuộc WEB_HTML: thiết kế tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc biểu mẫu rõ ràng, hiểu cách trình duyệt phân tích tài liệu thành DOM và sử dụng dữ liệu ở thời điểm gửi. Ta sẽ ưu tiên các điều khiển HTML gốc để biểu mẫu vẫn có chức năng khi JavaScript hoặc tài nguyên giao diện tải chậm hay gặp lỗi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **HTML attribute** (thuộc tính trong mã nguồn) với **DOM property** (thuộc tính trên đối tượng JavaScript) khi làm việc với form.
- Giải thích `value`/`defaultValue` trên `<input>` và `<textarea>`.
- Phân biệt `checked`/`defaultChecked` trên checkbox và radio.
- Phân biệt `selected`/`defaultSelected` của `<option>` với `select.value` và `selectedOptions`.
- Dự đoán `form.reset()` sẽ khôi phục điều gì, kể cả khi giá trị mặc định đã được thay đổi bằng script.
- Giải thích vì sao **“giá trị hiện tại khác mặc định”** không đồng nghĩa **“chắc chắn người dùng đã sửa”**.
- Thu thập các giá trị hiện tại bằng `FormData`, theo dõi sự kiện `input`/`change` và thiết kế trạng thái **có thay đổi chưa lưu**.
- Kiểm thử DOM, khả năng tiếp cận, ràng buộc dữ liệu và đường sử dụng không phụ thuộc JavaScript.

## 1. Ba lớp dữ liệu của một biểu mẫu

Giả sử máy chủ trả về một trang với:

```html
<form action="/ho-so/cap-nhat" method="post">
  <label for="ten">Họ tên</label>
  <input id="ten" name="hoTen" value="Nguyễn An">

  <button type="submit">Lưu</button>
  <button type="reset">Khôi phục</button>
</form>
```

Để hiểu hành vi khi gõ hoặc nhấn nút, hãy theo dõi ba lớp:

```text
Dữ liệu được đưa vào HTML
  input value="Nguyễn An"
             |
             v
Giá trị mặc định trong DOM
  input.defaultValue = "Nguyễn An"
             |
             v
Giá trị hiện tại ban đầu
  input.value = "Nguyễn An"
             |
       Người dùng gõ
             |
             v
Giá trị hiện tại sau chỉnh sửa
  input.value = "Nguyễn Bình"
             |
       Gửi biểu mẫu
             |
             v
Dữ liệu có tên hoTen = "Nguyễn Bình"
```

`form.reset()` thông thường đưa giá trị hiện tại về **mặc định đang được khai báo tại thời điểm reset**, chứ không tự tìm lại bản ghi gần nhất từ máy chủ.

### 1.1. Bảng so sánh

| Câu hỏi | Giá trị mặc định | Trạng thái hiện tại | Lịch sử chỉnh sửa |
| --- | --- | --- | --- |
| Mô tả gì? | Điểm khởi đầu hoặc điểm khôi phục của điều khiển | Điều khiển đang giữ gì | Tương tác/thay đổi đã diễn ra như thế nào |
| Có thể đọc bằng gì? | `defaultValue`, `defaultChecked`, `defaultSelected` tùy loại | `value`, `checked`, `selected`, `selectedOptions` | Theo dõi sự kiện và trạng thái ứng dụng; không có một API duy nhất cho mọi trường hợp |
| Người dùng gõ làm đổi? | Thường không | Có | Có thể ghi nhận một tương tác |
| Script có thể làm đổi? | Có | Có | Có thể tạo thay đổi **không xuất phát từ người dùng** |
| `form.reset()` ảnh hưởng? | Không tự đưa mặc định về giá trị máy chủ cũ | Thường khôi phục theo mặc định hiện hành | Không tự xóa mọi cờ “đã chỉnh sửa” do ứng dụng tự lưu |

**Quan trọng:** “Mặc định” trong DOM không nhất thiết luôn là dữ liệu đầu tiên có trong mã nguồn. JavaScript có thể thay đổi `defaultValue` hoặc các thuộc tính tương ứng. Vì vậy, nếu nghiệp vụ cần **so sánh với bản đã lưu cuối cùng**, ứng dụng có thể phải lưu một **bản dữ liệu chuẩn (baseline)** riêng.

### 1.2. Attribute và property không phải một

Hai cách đọc dưới đây có thể cho kết quả khác nhau:

```js
const ten = document.querySelector("#ten");

console.log(ten.getAttribute("value"));
console.log(ten.value);
```

- `getAttribute("value")` đọc **thuộc tính nội dung** trên phần tử.
- `ten.value` đọc **giá trị hiện tại** của điều khiển.

Khi người dùng chỉnh sửa input, trình duyệt cập nhật trạng thái điều khiển mà không nhất thiết sửa chuỗi thuộc tính trong DOM. Vì vậy, không thể dựa vào `getAttribute("value")` để biết người dùng đang nhìn thấy chữ gì trong ô.

## 2. `<input>` văn bản: `value` và `defaultValue`

Xét input văn bản:

```html
<label for="thanh-pho">Thành phố</label>
<input
  id="thanh-pho"
  name="thanhPho"
  type="text"
  value="Đà Nẵng"
>
```

Khi trang mới khởi tạo theo giá trị nguồn:

```js
const o = document.querySelector("#thanh-pho");

console.log(o.getAttribute("value")); // "Đà Nẵng"
console.log(o.defaultValue);          // "Đà Nẵng"
console.log(o.value);                 // "Đà Nẵng"
```

`defaultValue` phản ánh **thuộc tính HTML `value`** đối với input văn bản. Trong khi đó `value` là trạng thái hiện tại.

### 2.1. Sau khi người dùng nhập giá trị mới

Giả sử người dùng thay bằng `Huế`:

```js
console.log(o.getAttribute("value")); // "Đà Nẵng"
console.log(o.defaultValue);          // "Đà Nẵng"
console.log(o.value);                 // "Huế"
```

Trình duyệt đang hiển thị giá trị hiện tại `Huế`, nhưng giá trị mặc định vẫn là `Đà Nẵng`.

Từ đây, có thể phân biệt:

```js
const khacMacDinh = o.value !== o.defaultValue;

console.log(khacMacDinh); // true trong tình huống này
```

Biểu thức trên trả lời câu hỏi **“giá trị hiện tại có khác mặc định không?”**, chứ **không chứng minh** người dùng là tác nhân thay đổi.

### 2.2. Thay đổi bằng JavaScript

```js
o.value = "Hà Nội";
```

Dòng này đổi **giá trị hiện tại**, dù không ai gõ phím. Sau đó:

```js
console.log(o.value);        // "Hà Nội"
console.log(o.defaultValue); // "Đà Nẵng"
```

Một thuật toán so sánh đơn giản cũng thấy khác nhau, nhưng không thể kết luận “người dùng đã chỉnh sửa”.

Khi script tự gán `.value`, trình duyệt **không tự phát sự kiện `input` hoặc `change`** như một tương tác nhập thực tế. Nếu có thành phần khác cần đồng bộ trạng thái, ứng dụng phải thiết kế việc thông báo/cập nhật phù hợp.

### 2.3. Thay đổi mặc định

```js
o.defaultValue = "Hải Phòng";
```

Đây là thao tác cập nhật **giá trị mặc định**, tương ứng cập nhật thuộc tính `value` trong DOM.

Nếu input đã có trạng thái giá trị “dirty” do người dùng hoặc script chỉnh sửa, thay đổi `defaultValue` **không tự ghi đè giá trị hiện tại**:

```text
Trước:
  defaultValue = "Đà Nẵng"
  value        = "Hà Nội"

Đổi:
  defaultValue = "Hải Phòng"

Sau:
  defaultValue = "Hải Phòng"
  value        = "Hà Nội"
```

Tuy nhiên, khi điều khiển **chưa bị đánh dấu dirty**, thay đổi thuộc tính `value`/`defaultValue` có thể đồng thời cập nhật giá trị hiện tại. Điều này phụ thuộc trạng thái nội bộ của điều khiển, không phải quy tắc “attribute và property lúc nào cũng tách rời”.

### 2.4. `form.reset()` quay về mặc định **hiện hành**

Khi `defaultValue` đã được đổi thành `Hải Phòng`, gọi:

```js
document.querySelector("form").reset();
```

sẽ khôi phục giá trị hiện tại của ô văn bản về `Hải Phòng`, không nhất thiết về `Đà Nẵng` của HTML ban đầu.

**Quy tắc thực hành:** Dùng `value` khi cần đọc/đặt trạng thái đang dùng; dùng `defaultValue` khi chủ ý thay đổi điểm khôi phục. Đừng thay đổi mặc định chỉ để cập nhật giao diện tạm thời.

## 3. Cờ dirty trong HTML: có nhưng không phải API công khai

HTML dùng một **dirty value flag** cho `<input>` và `<textarea>` để quản lý mối quan hệ giữa giá trị mặc định và giá trị hiện tại.

Hiểu khái quát:

1. Khi phần tử được tạo, cờ dirty ban đầu thường là `false`.
2. Khi người dùng làm thay đổi giá trị, cờ có thể trở thành `true`.
3. Việc gán `.value` bằng JavaScript cũng có thể đặt cờ dirty thành `true`.
4. Sau khi cờ dirty là `true`, thay đổi giá trị mặc định không còn tự đồng bộ giá trị hiện tại theo cách ban đầu.
5. Thuật toán reset khôi phục quan hệ với mặc định và đặt lại cờ tương ứng.

### 3.1. Dirty value flag khác “đã sửa trong sản phẩm”

Hãy tưởng tượng hai tình huống:

**Tình huống A — Script sửa trước người dùng:**

```js
o.value = "Huế";
```

Cờ dirty nội bộ của input có thể được đặt, nhưng người dùng **chưa hề gõ**.

**Tình huống B — Người dùng sửa rồi hoàn tác thủ công:**

```text
Mặc định: "Đà Nẵng"
Người dùng sửa: "Huế"
Người dùng sửa lại: "Đà Nẵng"
```

Lúc cuối, `value === defaultValue`, nhưng người dùng **đã thao tác chỉnh sửa**. Cờ dirty nội bộ có thể vẫn mang trạng thái từng được cập nhật.

Do đó, không có quan hệ một-một giữa:

```text
“Khác mặc định” ↔ “Người dùng từng sửa” ↔ “Có thay đổi chưa lưu”
```

Ba khái niệm này phục vụ **những câu hỏi khác nhau**.

### 3.2. Có thể đọc trực tiếp dirty value flag bằng JavaScript không?

Không có một DOM property công khai tiêu chuẩn kiểu `input.dirtyValueFlag` để ứng dụng đọc trực tiếp cờ nội bộ đó. Nếu muốn biết “có thay đổi chưa lưu so với bản đã lưu gần nhất không?”, hãy thiết kế trạng thái ứng dụng và so sánh dữ liệu phù hợp.

Nếu muốn biết người dùng từng thao tác nhập, có thể ghi nhận `input` hoặc `change`, nhưng điều này vẫn không thay thế cơ chế lưu baseline và kiểm tra các nguồn cập nhật khác.

## 4. `<textarea>`: mặc định là **nội dung bên trong thẻ**

Khác với `<input>`, `<textarea>` lấy giá trị khởi tạo từ **văn bản nằm giữa thẻ mở và thẻ đóng**.

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghiChu">Đã hoàn thành phần HTML cơ bản.</textarea>
```

Trong JavaScript:

```js
const ghiChu = document.querySelector("#ghi-chu");

console.log(ghiChu.defaultValue);
// "Đã hoàn thành phần HTML cơ bản."

console.log(ghiChu.value);
// "Đã hoàn thành phần HTML cơ bản."
```

### 4.1. Không đặt mặc định của textarea bằng `value` attribute

```html
<!-- Sai kỳ vọng: value không phải cách đặt giá trị khởi tạo cho textarea -->
<textarea name="ghiChu" value="Xin chào"></textarea>
```

Cách phù hợp:

```html
<textarea name="ghiChu">Xin chào</textarea>
```

Nếu cần ô trống ban đầu:

```html
<textarea name="ghiChu"></textarea>
```

### 4.2. Sau khi người dùng gõ

Nếu người dùng viết lại thành `Cần luyện tập bảng dữ liệu.`:

```js
console.log(ghiChu.value);
// "Cần luyện tập bảng dữ liệu."

console.log(ghiChu.defaultValue);
// "Đã hoàn thành phần HTML cơ bản."
```

`ghiChu.textContent` thường phản ánh **nội dung con trong DOM** (liên quan giá trị mặc định), không phải văn bản người dùng vừa nhập vào vùng điều khiển.

Vì vậy:

```js
const noiDungDangNhap = ghiChu.value;
```

là cách đọc trạng thái hiện tại phù hợp. Đừng lấy `textContent` để xác định nội dung ghi chú người dùng đang chỉnh sửa.

### 4.3. Cập nhật mặc định và reset

```js
ghiChu.defaultValue = "Bản ghi chú đã lưu mới.";
ghiChu.value = "Văn bản đang sửa.";

ghiChu.form.reset();

console.log(ghiChu.value);
// "Bản ghi chú đã lưu mới."
```

`form.reset()` lấy điểm khôi phục mới từ `defaultValue`. Nó không tự liên hệ máy chủ để lấy lại bản dữ liệu trước đó.

### 4.4. Cẩn thận với khoảng trắng

Viết:

```html
<textarea name="noiDung">
  Dòng đầu
  Dòng hai
</textarea>
```

có thể đưa khoảng trắng thụt đầu dòng và ký tự xuống dòng vào dữ liệu mặc định. Trình phân tích HTML có quy tắc xử lý xuống dòng đầu tiên trong `<textarea>`, nên không nên suy đoán giá trị chỉ từ hình thức căn lề mã nguồn.

Nếu cần kiểm tra chính xác:

```js
const o = document.querySelector("textarea");
console.log(JSON.stringify(o.defaultValue));
```

Dùng `JSON.stringify()` giúp nhìn thấy những ký tự xuống dòng hoặc khoảng trắng khi thử nghiệm.

## 5. Checkbox: `checked` khác `defaultChecked`

Một checkbox có **hai mặt trạng thái** cần phân biệt với giá trị `value` của nó:

```html
<label>
  <input
    id="nhan-tin"
    name="nhanTin"
    type="checkbox"
    value="co"
    checked
  >
  Nhận thông báo bài học
</label>
```

Trong ví dụ này:

- `checked` **trong HTML** là một thuộc tính Boolean: có mặt nghĩa là **mặc định được chọn**.
- `.defaultChecked` phản ánh trạng thái mặc định của thuộc tính `checked`.
- `.checked` là trạng thái **hiện tại** được chọn hay không.
- `.value` là chuỗi **được gửi nếu checkbox đang được chọn**, ở đây là `co`.

### 5.1. Quan sát trước và sau tương tác

Khi khởi tạo:

```js
const nhanTin = document.querySelector("#nhan-tin");

console.log(nhanTin.defaultChecked); // true
console.log(nhanTin.checked);        // true
console.log(nhanTin.value);          // "co"
```

Sau khi người dùng **bỏ chọn**:

```js
console.log(nhanTin.defaultChecked); // true
console.log(nhanTin.checked);        // false
console.log(nhanTin.value);          // "co"
```

Giá trị `.value` vẫn là `co`; nó **không chuyển thành `false`** khi người dùng bỏ chọn. Điều thay đổi là `.checked`.

### 5.2. Dữ liệu gửi khi checkbox không được chọn

Với form HTML thông thường:

```html
<form action="/cai-dat" method="post">
  <label>
    <input type="checkbox" name="nhanTin" value="co" checked>
    Nhận tin
  </label>

  <button type="submit">Lưu</button>
</form>
```

- Khi được chọn, cặp `nhanTin=co` thường có trong dữ liệu gửi.
- Khi **không được chọn**, thường **không có trường `nhanTin`** trong dữ liệu gửi.

Không mặc định cho rằng trình duyệt gửi `nhanTin=false` hoặc `nhanTin=0` khi bỏ chọn. Máy chủ phải có quy ước diễn giải trường vắng mặt khi xử lý cập nhật.

### 5.3. Boolean attribute: giá trị chữ không quyết định true/false

```html
<input type="checkbox" checked="false">
```

Cách viết này vẫn có **thuộc tính `checked` hiện diện**, nên trạng thái mặc định là **được chọn**. Để bỏ mặc định, hãy **bỏ hẳn thuộc tính**:

```html
<input type="checkbox">
```

Tương tự, `checked=""` và chỉ `checked` đều là các cách thể hiện thuộc tính Boolean có mặt.

### 5.4. Thay đổi mặc định khác với thay đổi hiện tại

```js
nhanTin.checked = false;
// Đặt trạng thái hiện tại thành không được chọn.

nhanTin.defaultChecked = false;
// Thay đổi trạng thái được chọn mặc định.
```

Tùy trạng thái nội bộ, thay đổi mặc định có thể hoặc không làm thay đổi trạng thái hiện tại ngay tức thì. Nếu cần đặt cả hai theo một bản dữ liệu mới, hãy **cập nhật tường minh** theo thiết kế:

```js
nhanTin.defaultChecked = true;
nhanTin.checked = true;
```

Khi reset, trình duyệt thường khôi phục `.checked` theo `defaultChecked` mới.

### 5.5. Trạng thái không xác định (`indeterminate`)

Checkbox còn có một trạng thái hiển thị đặc biệt bằng JavaScript:

```js
nhanTin.indeterminate = true;
```

Trạng thái này thường được dùng trong giao diện có mục cha “Chọn tất cả” và các mục con đang được chọn một phần. Nó là **trạng thái hiển thị**, không thay thế `.checked` và không tự biến dữ liệu gửi thành một giá trị thứ ba.

Khi xử lý gửi và reset, hãy kiểm tra trạng thái này riêng nếu ứng dụng có dùng; tránh hiểu `indeterminate` là một giá trị mặc định thứ ba trong HTML.

## 6. Radio: lựa chọn hiện tại trong một **nhóm**

Một nhóm radio thường dùng **cùng `name`** để người dùng chọn một phương án:

```html
<fieldset>
  <legend>Cấp độ học</legend>

  <label>
    <input type="radio" name="capDo" value="co-ban" checked>
    Cơ bản
  </label>

  <label>
    <input type="radio" name="capDo" value="nang-cao">
    Nâng cao
  </label>
</fieldset>
```

Ở đây `checked` trong HTML đặt mặc định **Cơ bản**. Khi người dùng chọn “Nâng cao”:

```text
Radio Cơ bản:
  defaultChecked = true
  checked        = false

Radio Nâng cao:
  defaultChecked = false
  checked        = true
```

Nếu nhóm được cấu hình đúng, lựa chọn một radio sẽ bỏ chọn radio khác trong cùng nhóm liên quan.

### 6.1. Giá trị của radio khác checkedness

```js
const cacRadio = [
  ...document.querySelectorAll('input[name="capDo"]')
];

console.log(cacRadio.map((o) => ({
  value: o.value,
  defaultChecked: o.defaultChecked,
  checked: o.checked
})));
```

`value` của mỗi radio là mã (`co-ban`, `nang-cao`), còn `.checked` chỉ ra **radio nào hiện được chọn**.

Khi gửi form, radio được chọn cung cấp giá trị tương ứng; radio không được chọn không cung cấp cặp tên–giá trị thông thường.

### 6.2. Reset nhóm radio

Sau khi chọn “Nâng cao” rồi reset form, nhóm quay về mặc định “Cơ bản” trong ví dụ.

Đừng đánh dấu `checked` trên nhiều radio cùng một nhóm để mô tả “nhiều mặc định”: radio được thiết kế cho **lựa chọn đơn** trong nhóm. Nếu người dùng cần chọn nhiều mục, hãy dùng các checkbox với tên/giá trị tương ứng.

### 6.3. `fieldset` và `legend` giúp đặt tên nhóm

`<fieldset>` tổ chức các radio có liên quan; `<legend>` cung cấp câu hỏi chung. Việc mỗi lựa chọn có `<label>` và nhóm có `<legend>` giúp người dùng công nghệ hỗ trợ hiểu **“đang chọn cái gì trong nhóm nào?”**.

Không chỉ trình bày hai radio cạnh nhau mà bỏ mất nội dung câu hỏi; hình thức trực quan không thay thế tên truy cập và cấu trúc biểu mẫu.

## 7. `<select>` và `<option>`: `selected`, `defaultSelected`, `selectedOptions`

Khác input văn bản, `<select>` có **các `<option>`**; trạng thái hiện tại của lựa chọn được lưu ở các option.

```html
<label for="khoa-hoc">Khóa học</label>
<select id="khoa-hoc" name="khoaHoc">
  <option value="html">HTML</option>
  <option value="css" selected>CSS</option>
  <option value="js">JavaScript</option>
</select>
```

Ban đầu, option `CSS` được chọn vì có thuộc tính `selected`.

### 7.1. Phân biệt bốn cách quan sát

```js
const khoaHoc = document.querySelector("#khoa-hoc");
const optionCSS = khoaHoc.options[1];

console.log(khoaHoc.value);          // "css"
console.log(optionCSS.defaultSelected); // true
console.log(optionCSS.selected);        // true
console.log(khoaHoc.selectedIndex);     // 1
```

- `selected` trong HTML là **thuộc tính Boolean**, thể hiện lựa chọn mặc định của option.
- `.defaultSelected` phản ánh thuộc tính `selected`.
- `.selected` cho biết trạng thái **đang được chọn** của option.
- `select.value` lấy giá trị của option đang được chọn (đối với select đơn, thường là option hiện hành).
- `select.selectedIndex` là chỉ số option được chọn đầu tiên, hoặc `-1` nếu không có lựa chọn phù hợp.
- `select.selectedOptions` trả về các option đang được chọn, rất hữu ích với **multiple select**.

### 7.2. Người dùng đổi lựa chọn

Nếu người dùng chuyển sang `JavaScript`:

```js
console.log(khoaHoc.value);         // "js"
console.log(optionCSS.selected);    // false
console.log(optionCSS.defaultSelected); // true
```

HTML mặc định vẫn là CSS; trạng thái hiện tại là JavaScript.

**Đừng dùng**:

```js
khoaHoc.getAttribute("value");
```

để tìm giá trị đang chọn. `<select>` không dùng một thuộc tính HTML `value` trên chính nó như `<input>` văn bản. Hãy đọc `khoaHoc.value` hoặc `selectedOptions`.

### 7.3. Không có `selected` tường minh thì sao?

Với một `<select>` một lựa chọn theo cách dùng thông thường, trình duyệt có thể chọn option đầu tiên theo thuật toán mặc định khi không có `selected` nào. Ví dụ:

```html
<select name="ngonNgu">
  <option value="vi">Tiếng Việt</option>
  <option value="en">Tiếng Anh</option>
</select>
```

Không nên dựa vào một “mặc định ngầm” trong biểu mẫu quan trọng nếu ứng dụng cần biết người dùng đã **chủ ý lựa chọn**. Có thể thêm phương án rỗng và `required`:

```html
<select id="ngon-ngu" name="ngonNgu" required>
  <option value="">-- Hãy chọn ngôn ngữ --</option>
  <option value="vi">Tiếng Việt</option>
  <option value="en">Tiếng Anh</option>
</select>
```

Sau đó máy chủ vẫn cần kiểm tra giá trị hợp lệ. `required` không thay thế xác thực phía máy chủ.

### 7.4. Multiple select và nhiều giá trị

```html
<label for="chu-de">Các chủ đề quan tâm</label>
<select id="chu-de" name="chuDe" multiple size="4">
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="forms" selected>Biểu mẫu</option>
  <option value="media">Đa phương tiện</option>
</select>
```

Đọc tất cả lựa chọn hiện tại:

```js
const chuDe = document.querySelector("#chu-de");

const daChon = [...chuDe.selectedOptions]
  .map((opt) => opt.value);

console.log(daChon); // ["html", "forms"] lúc ban đầu
```

Một biểu mẫu có thể gửi **nhiều cặp cùng `name="chuDe"`**. `select.value` không thay thế việc đọc tất cả lựa chọn khi `multiple` được bật.

### 7.5. Thay đổi mặc định của option

```js
const optionJS = khoaHoc.options[2];

optionJS.defaultSelected = true;
```

Lệnh trên thay đổi mặc định của option tương ứng. Nó không đồng nghĩa với một lời cam kết rằng `khoaHoc.value` **ngay lúc đó** chắc chắn chuyển thành `js`, vì trạng thái hiện tại và trạng thái mặc định có quy tắc xử lý riêng.

Nếu muốn **đặt lựa chọn đang hiển thị**:

```js
khoaHoc.value = "js";
```

Nếu muốn cập nhật **mặc định để reset về JS** trong một select đơn, hãy thiết kế các `defaultSelected` sao cho chỉ một option là mặc định, rồi kiểm tra reset:

```js
[...khoaHoc.options].forEach((opt) => {
  opt.defaultSelected = opt.value === "js";
});

khoaHoc.form.reset();
```

Lúc đó lựa chọn sau reset của ví dụ là JavaScript.

## 8. Tổng hợp: giá trị mặc định và hiện tại theo từng loại

| Điều khiển | Nguồn giá trị/trạng thái mặc định | Trạng thái hiện tại | Điều đáng lưu ý |
| --- | --- | --- | --- |
| `<input type="text">` | `value` trong HTML / `.defaultValue` | `.value` | Gõ vào input không tự cập nhật `value` attribute |
| `<textarea>` | Văn bản trong thẻ / `.defaultValue` | `.value` | Không dùng `value="..."` trên textarea để đặt mặc định |
| `<input type="checkbox">` | Sự có mặt của `checked` / `.defaultChecked` | `.checked` | `.value` thường giữ nguyên dù checkbox bỏ chọn |
| `<input type="radio">` | `checked` trong một nhóm / `.defaultChecked` từng radio | `.checked` từng radio | Một nhóm chọn một phương án; gửi giá trị của radio được chọn |
| `<select>` một lựa chọn | `selected` trên `<option>` / `.defaultSelected` | `.value`, `selectedIndex`, `.selected` | Mặc định nằm ở option, không nằm trong attribute `value` của select |
| `<select multiple>` | `selected` trên nhiều option | `.selectedOptions` | Có thể gửi nhiều giá trị cùng tên |
| `<input type="file">` | Không có đường dẫn file mặc định tùy ý trong HTML | `.files` do người dùng chọn | Không được gán một đường dẫn file bất kỳ bằng `.value` |

**Lưu ý:** Bảng mô tả các loại điều khiển thường dùng. Các kiểu input chuyên biệt (`date`, `number`, `color`, v.v.) còn có quy tắc chuẩn hóa/kiểm tra giá trị. Không suy rằng chuỗi gõ chưa hoàn chỉnh luôn bằng chính xác `input.value` trong mọi trạng thái UI.

## 9. `form.reset()` thực sự làm gì?

Nút HTML gốc:

```html
<button type="reset">Khôi phục</button>
```

hoặc DOM API:

```js
document.querySelector("form").reset();
```

kích hoạt **thuật toán reset** của các điều khiển thuộc form.

### 9.1. Bảng dự đoán

Giả sử HTML ban đầu chứa:

```html
<form id="bieu-mau">
  <input id="ten" name="ten" value="An">

  <textarea id="ghi-chu" name="ghiChu">Ghi chú cũ</textarea>

  <label>
    <input id="nhan-tin" type="checkbox" name="nhanTin" checked>
    Nhận tin
  </label>

  <select id="cap-do" name="capDo">
    <option value="co-ban" selected>Cơ bản</option>
    <option value="nang-cao">Nâng cao</option>
  </select>

  <button type="reset">Khôi phục</button>
</form>
```

Người dùng sửa bốn trường:

| Trường | Mặc định | Hiện tại sau sửa | Sau reset |
| --- | --- | --- | --- |
| Tên | `An` | `Bình` | `An` |
| Ghi chú | `Ghi chú cũ` | `Ghi chú mới` | `Ghi chú cũ` |
| Nhận tin | Có chọn | Bỏ chọn | Có chọn |
| Cấp độ | Cơ bản | Nâng cao | Cơ bản |

### 9.2. Reset **không phải** hoàn tác trên máy chủ

Nút reset:

- **Không gửi** yêu cầu cập nhật dữ liệu về máy chủ.
- **Không xóa** dữ liệu mà máy chủ đã lưu.
- **Không tự lấy** bản ghi mới nhất từ một API.
- **Không tự xóa** các biến JavaScript riêng như `daChinhSua`, `banDaLuu` hoặc trạng thái của một thư viện UI.
- **Không bảo đảm** xóa các thông báo lỗi được ứng dụng tự vẽ ngoài control.

Nếu sản phẩm có nút “Hủy thay đổi”, cần quyết định rõ nó chỉ reset theo **mặc định trong DOM** hay **khôi phục bản đã lưu gần nhất** theo dữ liệu ứng dụng. Hai việc có thể trùng nhau, nhưng không luôn như vậy.

### 9.3. Reset về mặc định đã thay đổi bằng script

```js
const form = document.querySelector("#bieu-mau");
const ten = form.querySelector("#ten");

ten.defaultValue = "Tên mới từ máy chủ";
ten.value = "Tên đang sửa";

form.reset();

console.log(ten.value);
// "Tên mới từ máy chủ"
```

Thao tác `defaultValue = ...` đã thay đổi **điểm khôi phục**. Vì vậy reset không nhất thiết khôi phục chuỗi `An` vốn có trong HTML ban đầu.

### 9.4. Sự kiện `reset` xảy ra vào thời điểm nào?

Có thể lắng nghe:

```js
form.addEventListener("reset", () => {
  console.log("Người dùng hoặc mã đã yêu cầu reset.");
});
```

Sự kiện `reset` được phát **trước khi thuật toán đặt lại các điều khiển hoàn tất** và có thể bị hủy. Vì vậy, nếu muốn **đọc trạng thái sau reset**, không nên chắc chắn rằng đọc `.value` ngay trong handler sẽ luôn là trạng thái mới.

Một cách thực hành với trình duyệt hiện đại:

```js
form.addEventListener("reset", () => {
  queueMicrotask(() => {
    console.log("Giá trị sau reset:", ten.value);
  });
});
```

Microtask chạy sau khi thao tác reset đồng bộ kết thúc trong tình huống thông thường. Nếu ứng dụng đang có cơ chế quản lý trạng thái phức tạp, cần kiểm tra cả việc reset bị `preventDefault()` hoặc bị script khác can thiệp.

### 9.5. Tệp đính kèm và reset

Với:

```html
<input id="tai-lieu" type="file" name="taiLieu">
```

Người dùng chọn một tệp; trạng thái hiện tại nằm trong `input.files` (một `FileList`). Khi reset form, danh sách tệp được chọn bị xóa theo cơ chế điều khiển file.

Vì lý do an toàn, không thể đặt một đường dẫn file tùy ý làm giá trị input file bằng HTML hoặc gán `.value = "C:\\..."` để tự chọn tệp trên máy người dùng. Thông thường chỉ có thể xóa lựa chọn file bằng cách đặt giá trị rỗng hoặc reset, không dùng nó như input văn bản.

## 10. FormData: dữ liệu được gửi là **trạng thái hiện tại**

HTML form không gửi mọi thuộc tính ở trong mã nguồn. Nó tạo tập dữ liệu từ các điều khiển phù hợp, dựa trên **giá trị/trạng thái hiện tại** và những quy tắc của từng loại điều khiển.

```html
<form id="ho-so" action="/ho-so/cap-nhat" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="hoTen" value="Nguyễn An">

  <label>
    <input
      id="nhan-tin"
      type="checkbox"
      name="nhanTin"
      value="co"
      checked
    >
    Nhận thông báo
  </label>

  <button type="submit">Lưu</button>
</form>
```

Giả sử người dùng sửa tên thành `Nguyễn Bình` và **bỏ chọn** nhận tin. Sau đó:

```js
const form = document.querySelector("#ho-so");
const duLieu = new FormData(form);

console.log(duLieu.get("hoTen"));  // "Nguyễn Bình"
console.log(duLieu.has("nhanTin")); // false
```

Đó là trạng thái sẽ được đưa vào tập dữ liệu biểu mẫu tại **thời điểm đọc**. Việc `nhanTin` từng có thuộc tính `checked` trong HTML không buộc nó phải xuất hiện trong `FormData`.

### 10.1. Những quy tắc quyết định giá trị gửi

- Điều khiển cần có `name` phù hợp để đóng góp dữ liệu có tên.
- Checkbox/radio **không được chọn** thường không được gửi.
- Điều khiển `disabled` không được gửi như các trường đang hoạt động.
- Điều khiển `readonly` (ở những kiểu hỗ trợ) **vẫn có thể được gửi**.
- `<select multiple>` có thể tạo nhiều cặp cùng tên.
- Các nút submit được kích hoạt có thể đóng góp `name`/`value` của chính chúng.
- Với file input, giá trị được gửi là tệp hiện đã chọn theo định dạng gửi phù hợp, không phải giá trị `value` mặc định từ HTML.

### 10.2. Đọc nhiều giá trị có cùng tên

```js
const data = new FormData(form);

console.log(data.get("chuDe"));     // Một giá trị đầu tiên, nếu có
console.log(data.getAll("chuDe"));  // Tất cả giá trị cùng tên
```

Với checkbox hoặc multiple select, `getAll()` thường quan trọng hơn `get()`. Đừng giả định có thể lấy mọi lựa chọn bằng một chuỗi duy nhất.

### 10.3. FormData không tự cập nhật mãi mãi

```js
const banChup = new FormData(form);
```

Đoạn này tạo tập dữ liệu ở **thời điểm thực thi**. Nếu người dùng tiếp tục thay ô nhập sau đó, `banChup` **không phải** một đối tượng luôn tự đồng bộ với DOM. Muốn lấy trạng thái mới, tạo `new FormData(form)` lần nữa.

Vì vậy, “trạng thái người dùng đang nhập” và “dữ liệu đã chuẩn bị để gửi” có thể khác nhau nếu ứng dụng chụp dữ liệu quá sớm.

### 10.4. Nút submit và tham số submitter

`new FormData(form)` có thể không chứa cặp tên–giá trị của nút submit cụ thể, vì lúc tạo snapshot theo cách này không có submitter được xác định.

Khi môi trường hỗ trợ:

```js
const nutLuu = form.querySelector('button[type="submit"]');
const data = new FormData(form, nutLuu);
```

có thể gồm dữ liệu của nút submit được chọn nếu nút ấy có `name`. Đừng lẫn thông tin submitter với các giá trị mặc định của điều khiển.

## 11. “Đã chỉnh sửa” có thể mang nhiều nghĩa

Một tính năng “Có thay đổi chưa lưu” cần trả lời chính xác câu hỏi nghiệp vụ. Ít nhất có ba cách hiểu.

### 11.1. Giá trị hiện tại **khác giá trị mặc định trong DOM**

```js
const khacMacDinh = input.value !== input.defaultValue;
```

Ưu điểm: đơn giản cho một ô văn bản.

Giới hạn:

- Script có thể tự thay `.value`.
- Người dùng từng sửa rồi nhập lại mặc định: kết quả `false`.
- Mặc định có thể bị cập nhật sau khi lấy dữ liệu mới.
- Checkbox cần so `.checked` với `.defaultChecked`, không so `.value`.
- Select cần so **tập lựa chọn hiện tại** với **tập mặc định** của option.
- Chuẩn hóa giá trị ở input số, ngày, email có thể ảnh hưởng cách so sánh chuỗi.

Vì vậy, đây là phép đo **khác biệt trạng thái**, không phải lịch sử con người đã tương tác.

### 11.2. Người dùng **từng thao tác thay đổi**

Có thể đánh dấu khi nhận sự kiện `input`:

```js
const form = document.querySelector("#ho-so");
const truongDaTuongTac = new Set();

form.addEventListener("input", (event) => {
  if (event.target.name) {
    truongDaTuongTac.add(event.target.name);
  }
});
```

Nhưng đây vẫn chỉ là **cờ ứng dụng** cho các sự kiện đã quan sát được. Nó có thể khác sự thật “người dùng đã chỉnh sửa” trong các trường hợp:

- JavaScript tự đặt `.value` mà không phát `input`.
- Giao diện/browser tự điền dữ liệu theo cơ chế riêng.
- Người dùng thao tác rồi trở về giá trị cũ.
- Ứng dụng có script hoặc thành phần khác phát sự kiện nhân tạo.
- Ứng dụng thay cả phần tử điều khiển bằng DOM mới.

Đừng dùng cờ tương tác như bằng chứng bảo mật hoặc bằng chứng bất biến về nguồn gốc dữ liệu.

### 11.3. Có **thay đổi chưa lưu so với bản ghi đã lưu gần nhất**

Đây thường là mục tiêu quan trọng nhất của một trang **Chỉnh sửa hồ sơ**.

Cách thiết kế phù hợp:

1. Nhận một bản dữ liệu có thẩm quyền từ máy chủ (**baseline**).
2. Hiển thị bản ấy trong form.
3. Khi người dùng sửa, tạo một **snapshot hiện tại** từ các giá trị cần lưu.
4. So sánh snapshot hiện tại với baseline theo **quy tắc nghiệp vụ**.
5. Chỉ sau khi máy chủ xác nhận lưu thành công, cập nhật baseline theo dữ liệu đã được chấp nhận.
6. Khi người dùng chọn “Hủy”, phục hồi trạng thái theo baseline, không mặc định chỉ gọi `form.reset()` nếu DOM default đã không còn khớp baseline.

### 11.4. Ví dụ baseline đơn giản

Với form hai trường văn bản và một checkbox:

```js
const banDaLuu = {
  hoTen: "Nguyễn An",
  ghiChu: "Đã học HTML.",
  nhanTin: true
};

function docTrangThai() {
  return {
    hoTen: document.querySelector("#ten").value,
    ghiChu: document.querySelector("#ghi-chu").value,
    nhanTin: document.querySelector("#nhan-tin").checked
  };
}

function coThayDoiChuaLuu() {
  const hienTai = docTrangThai();

  return (
    hienTai.hoTen !== banDaLuu.hoTen ||
    hienTai.ghiChu !== banDaLuu.ghiChu ||
    hienTai.nhanTin !== banDaLuu.nhanTin
  );
}
```

Ví dụ chỉ minh họa cách so sánh **ba trường đã biết**, không phải thuật toán tổng quát cho mọi form. Nếu có nhiều giá trị cùng tên, file, ngày giờ hoặc định dạng có thể chuẩn hóa, cần so sánh theo đặc trưng của dữ liệu.

### 11.5. Không ghi “đã lưu” trước khi máy chủ xác nhận

Giả sử người dùng nhấn **Lưu**, nhưng mạng lỗi. Trạng thái hiện tại có thể vẫn khác bản được lưu trên máy chủ. Nếu lập tức cập nhật baseline trước khi nhận phản hồi thành công, ứng dụng có thể báo sai rằng không còn thay đổi chưa lưu.

Với form HTML gốc, trang trả về sau POST có thể chứa dữ liệu đã được máy chủ xác nhận. Với ứng dụng JavaScript, hãy xử lý kết quả của request, xác thực phản hồi và chỉ cập nhật trạng thái “đã lưu” đúng lúc.

## 12. Sự kiện `input`, `change` và nguồn gốc thay đổi

### 12.1. `input`: giá trị thay đổi trong quá trình tương tác

```js
const ten = document.querySelector("#ten");

ten.addEventListener("input", () => {
  console.log("Đang có thay đổi:", ten.value);
});
```

Với input văn bản, `input` thường phát khi người dùng gõ, dán hoặc thay đổi nội dung theo cách được hỗ trợ. Nó hữu ích để hiển thị bản xem trước ngay khi nhập.

### 12.2. `change`: thay đổi được xác nhận

```js
ten.addEventListener("change", () => {
  console.log("Giá trị đã được xác nhận:", ten.value);
});
```

Với input văn bản, `change` thường xảy ra sau khi người dùng thay đổi rồi rời ô nhập (hoặc cam kết thay đổi theo cách tương ứng). Với checkbox, radio hoặc select, thời điểm phát `change` thường gắn với lúc trạng thái lựa chọn được thay đổi/xác nhận.

**Không đồng nhất** `input` và `change`: chúng có thời điểm và ý nghĩa tương tác khác nhau theo loại điều khiển.

### 12.3. Script gán property không tự phát sự kiện người dùng

```js
ten.value = "Giá trị từ API";
```

Lệnh này không tự kích hoạt `input` hoặc `change` như thể người dùng vừa gõ. Nếu một ứng dụng cần cập nhật bản xem trước, nên gọi hàm cập nhật trạng thái riêng:

```js
function capNhatXemTruoc() {
  console.log("Tên hiện tại:", ten.value);
}

ten.addEventListener("input", capNhatXemTruoc);

ten.value = "Giá trị từ API";
capNhatXemTruoc();
```

Có thể tự phát sự kiện bằng `dispatchEvent`, nhưng sự kiện đó là do code tạo, không chứng minh có tương tác người dùng. Không dùng việc “đã nhận một sự kiện” để quyết định quyền truy cập, xác thực hoặc chấp thuận pháp lý.

### 12.4. `focus` không có nghĩa là đã chỉnh sửa

Khi một trường được focus, người dùng có thể chỉ đọc mà không đổi gì. Do đó, một cờ **“đã ghé thăm” (touched)** và một cờ **“giá trị đã thay đổi”** là hai ý khác nhau.

Ví dụ khi thiết kế lỗi validation:

- “Chưa nhập” có thể là do chưa tương tác.
- “Đã focus rồi rời” không đồng nghĩa nội dung khác mặc định.
- “Khác mặc định” không chắc là do người dùng.
- “Giá trị không hợp lệ” là trạng thái ràng buộc, không nhất thiết là một cờ chỉnh sửa.

Tách các ý này giúp hiển thị thông báo lỗi đúng thời điểm và dễ hiểu hơn.

## 13. Lưu ý về kiểu dữ liệu, ràng buộc và bảo mật

### 13.1. Không phải mọi input là văn bản tự do

```html
<label for="so-buoi">Số buổi học</label>
<input
  id="so-buoi"
  name="soBuoi"
  type="number"
  min="1"
  max="20"
  step="1"
  value="5"
>
```

`input.value` là **chuỗi**; trong những trạng thái có giá trị số hợp lệ có thể dùng `valueAsNumber`:

```js
const soBuoi = document.querySelector("#so-buoi");

console.log(soBuoi.value);         // "5" ban đầu
console.log(soBuoi.valueAsNumber); // 5 ban đầu
```

Một thao tác nhập chưa hoàn chỉnh hoặc không hợp lệ có thể được trình duyệt biểu diễn khác với chuỗi ký tự đang nhìn thấy trên UI. Vì vậy, **đừng giả định** `.value` luôn là bản sao nguyên văn của từng phím người dùng vừa nhấn trong trường `number`.

Các ràng buộc `min`, `max`, `step`, `required`, `pattern` hoặc `type` xác định tính hợp lệ của giá trị, **không xác định** người dùng có từng chỉnh sửa hay chưa.

### 13.2. `placeholder` không phải mặc định

```html
<input
  name="hoTen"
  placeholder="Ví dụ: Nguyễn An"
>
```

`placeholder` là **văn bản gợi ý**, không phải giá trị của trường:

```js
console.log(input.value); // thường là "" nếu chưa nhập
```

Không dùng placeholder thay cho `<label>`, và không coi placeholder như dữ liệu được gửi. Khi muốn gợi ý dạng danh sách, có thể dùng `<datalist>` trong trường hợp phù hợp; cũng không nên nhầm các gợi ý đó với giá trị đang được chọn.

### 13.3. `disabled` và `readonly` có ảnh hưởng khác nhau

```html
<input name="maHeThong" value="A-001" readonly>
<input name="ghiChuNoiBo" value="Không gửi" disabled>
```

- `readonly` (trên kiểu điều khiển có hỗ trợ) ngăn người dùng sửa trực tiếp nhưng **giá trị vẫn có thể được gửi**.
- `disabled` làm điều khiển không tương tác theo cách thông thường và **không được gửi** như một trường đang hoạt động.

Không dùng `disabled` để giữ một giá trị cần gửi mà quên rằng nó sẽ vắng mặt trong `FormData`. Ngược lại, không xem `readonly` là biện pháp bảo mật: người gửi vẫn có thể tạo yêu cầu HTTP thay đổi giá trị.

### 13.4. Giá trị mặc định trong HTML không được chứa bí mật

Không đưa token bí mật, mật khẩu, API key hoặc dữ liệu nhạy cảm không cần thiết vào `value="..."` chỉ vì muốn “điền sẵn”. HTML nguồn có thể được người dùng đọc, công cụ trình duyệt quan sát và hệ thống ghi log.

Dù có `required`, `readonly`, `pattern` hay `min/max`, máy chủ **vẫn phải xác minh** dữ liệu nhận được. Không tin rằng yêu cầu gửi luôn xuất phát từ giao diện đang hiển thị.

### 13.5. Tránh tự lưu dữ liệu riêng tư khi người dùng không mong đợi

Một chức năng tự lưu khi gõ có thể hữu ích, nhưng với dữ liệu nhạy cảm cần cân nhắc đồng ý, quyền riêng tư, thời điểm lưu, phản hồi trạng thái và cách khôi phục. Bản thân `input.value` chỉ là trạng thái giao diện; đừng tự đồng nhất nó với “bản đã được lưu an toàn”.

## 14. Ví dụ hoàn chỉnh: quan sát mặc định, hiện tại và reset

Lưu toàn bộ nội dung dưới đây thành `trang-thai-form.html` rồi mở trong trình duyệt.

Ví dụ dùng:

- Một input văn bản có `value` mặc định.
- Một `<textarea>` có nội dung mặc định.
- Một checkbox được chọn mặc định.
- Một `<select>` có một option `selected`.
- Nút gửi **GET** về URL của chính trang hiện tại, chỉ để quan sát dữ liệu trong query.
- Nút **Khôi phục** dùng hành vi reset gốc.
- JavaScript **bổ sung** bảng đọc trạng thái; nếu script không chạy, người dùng vẫn có thể nhập, reset và gửi form.

**Không nhập dữ liệu nhạy cảm:** GET đặt các giá trị trong URL, có thể xuất hiện trong lịch sử trình duyệt. Ví dụ chỉ phục vụ học cơ chế form.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát trạng thái dữ liệu biểu mẫu</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 50rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      line-height: 1.5;
    }

    label {
      display: block;
      margin-top: 1rem;
    }

    input, textarea, select, button {
      font: inherit;
    }

    input[type="text"], textarea, select {
      box-sizing: border-box;
      display: block;
      width: min(100%, 35rem);
      padding: 0.5rem;
    }

    textarea {
      min-height: 6rem;
    }

    fieldset {
      margin: 1rem 0;
    }

    fieldset label {
      margin-top: 0.3rem;
    }

    button {
      margin-right: 0.5rem;
      padding: 0.5rem 0.8rem;
    }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: 1rem;
      border: 1px solid #777;
    }
  </style>
</head>
<body>
  <main>
    <h1>Trạng thái của một biểu mẫu</h1>

    <p>
      Hãy sửa các trường, quan sát dữ liệu hiện tại,
      rồi nhấn Khôi phục. Bạn cũng có thể thử gửi GET
      với dữ liệu giả và xem query trên thanh địa chỉ.
    </p>

    <form id="form-demo" action="" method="get">
      <label for="ten">Họ tên</label>
      <input
        id="ten"
        name="hoTen"
        type="text"
        value="Nguyễn An"
        required
      >

      <label for="ghi-chu">Ghi chú</label>
      <textarea id="ghi-chu" name="ghiChu" rows="3">Đã học HTML cơ bản.</textarea>

      <fieldset>
        <legend>Tùy chọn thông báo</legend>
        <label>
          <input
            id="nhan-tin"
            name="nhanTin"
            type="checkbox"
            value="co"
            checked
          >
          Nhận thông báo bài học
        </label>
      </fieldset>

      <label for="cap-do">Cấp độ</label>
      <select id="cap-do" name="capDo">
        <option value="co-ban" selected>Cơ bản</option>
        <option value="nang-cao">Nâng cao</option>
      </select>

      <p>
        <button type="submit">Xem dữ liệu trong URL</button>
        <button type="reset">Khôi phục mặc định</button>
      </p>
    </form>

    <section aria-labelledby="tieu-de-quan-sat">
      <h2 id="tieu-de-quan-sat">Thông tin từ DOM</h2>
      <p>
        Phần này được JavaScript bổ sung để học cách so sánh.
        Nó không phải thông báo kết quả lưu máy chủ.
      </p>
      <pre id="trang-thai" tabindex="0">Khi JavaScript chưa chạy, bạn vẫn có thể dùng form ở trên.</pre>
    </section>
  </main>

  <script>
    const form = document.querySelector("#form-demo");
    const ten = document.querySelector("#ten");
    const ghiChu = document.querySelector("#ghi-chu");
    const nhanTin = document.querySelector("#nhan-tin");
    const capDo = document.querySelector("#cap-do");
    const bangTrangThai = document.querySelector("#trang-thai");

    function docLuaChonMacDinh(select) {
      return [...select.options]
        .filter((option) => option.defaultSelected)
        .map((option) => option.value);
    }

    function hienThiTrangThai() {
      const hienTai = new FormData(form);
      const capDoMacDinh = docLuaChonMacDinh(capDo);

      const cacDong = [
        "INPUT HỌ TÊN",
        "  defaultValue: " + JSON.stringify(ten.defaultValue),
        "  value:        " + JSON.stringify(ten.value),
        "  khác mặc định: " + (ten.value !== ten.defaultValue),
        "",
        "TEXTAREA GHI CHÚ",
        "  defaultValue: " + JSON.stringify(ghiChu.defaultValue),
        "  value:        " + JSON.stringify(ghiChu.value),
        "  khác mặc định: " + (ghiChu.value !== ghiChu.defaultValue),
        "",
        "CHECKBOX NHẬN TIN",
        "  defaultChecked: " + nhanTin.defaultChecked,
        "  checked:        " + nhanTin.checked,
        "  khác mặc định:  " +
          (nhanTin.checked !== nhanTin.defaultChecked),
        "",
        "SELECT CẤP ĐỘ",
        "  option mặc định: " + JSON.stringify(capDoMacDinh),
        "  giá trị hiện tại: " + JSON.stringify(capDo.value),
        "",
        "FORMDATA HIỆN TẠI",
        ...[...hienTai.entries()].map(
          ([tenTruong, giaTri]) =>
            "  " + tenTruong + " = " + JSON.stringify(giaTri)
        )
      ];

      bangTrangThai.textContent = cacDong.join("\n");
    }

    form.addEventListener("input", hienThiTrangThai);
    form.addEventListener("change", hienThiTrangThai);

    form.addEventListener("reset", () => {
      // Reset event xảy ra trước bước khôi phục trạng thái.
      queueMicrotask(hienThiTrangThai);
    });

    hienThiTrangThai();
  </script>
</body>
</html>
```

### 14.1. Trạng thái khi vừa mở trang

Theo HTML trong ví dụ:

| Trường | Mặc định | Hiện tại ban đầu |
| --- | --- | --- |
| Họ tên | `Nguyễn An` | `Nguyễn An` |
| Ghi chú | `Đã học HTML cơ bản.` | `Đã học HTML cơ bản.` |
| Nhận tin | `true` | `true` |
| Cấp độ | `co-ban` | `co-ban` |

Nếu trình duyệt khôi phục dữ liệu từ phiên làm việc trước, giao diện hiện tại có thể khác giá trị HTML ban đầu. Khi kiểm thử trạng thái khởi tạo chính xác, hãy tải lại ở điều kiện kiểm thử sạch và quan sát DOM thay vì luôn suy từ mã nguồn.

### 14.2. Thử thay đổi cả bốn trường

Đặt:

```text
Họ tên   = Nguyễn Bình
Ghi chú  = Cần luyện biểu mẫu.
Nhận tin = bỏ chọn
Cấp độ   = Nâng cao
```

Khi JavaScript hoạt động, khung thông tin cập nhật theo sự kiện `input` hoặc `change`. Lúc này:

```text
ten.value        = "Nguyễn Bình"
ten.defaultValue = "Nguyễn An"

ghiChu.value        = "Cần luyện biểu mẫu."
ghiChu.defaultValue = "Đã học HTML cơ bản."

nhanTin.checked        = false
nhanTin.defaultChecked = true

capDo.value = "nang-cao"
```

`FormData` hiện tại **không có** cặp `nhanTin=co` vì checkbox bị bỏ chọn.

### 14.3. Thử nút Khôi phục

Nhấn **Khôi phục mặc định**:

- Họ tên trở về `Nguyễn An`.
- Ghi chú trở về `Đã học HTML cơ bản.`.
- Checkbox lại được chọn.
- Cấp độ trở về `Cơ bản`.

Đây là reset cục bộ dựa trên mặc định trong DOM. Nút reset **không gửi dữ liệu** và không tự kết nối máy chủ.

### 14.4. Thử nút gửi GET

Nhấn **Xem dữ liệu trong URL** sẽ gửi các giá trị hiện tại bằng GET đến URL hiện tại; query có thể chứa các tham số dạng:

```text
?hoTen=Nguy%E1%BB%85n+An&ghiChu=%C4%90%C3%A3+h%E1%BB%8Dc+HTML+c%C6%A1+b%E1%BA%A3n.&nhanTin=co&capDo=co-ban
```

Đây là cách minh họa quá trình gửi; mã hóa ký tự và URL cụ thể sẽ phụ thuộc giá trị thực. Không nhập dữ liệu cá nhân nhạy cảm vào bản thử GET. **Trang demo không có backend lưu hồ sơ** và sẽ không tự báo “đã lưu thành công”.

### 14.5. Nếu JavaScript không chạy

Người dùng vẫn có thể:

1. Đọc các nhãn và giá trị được điền sẵn.
2. Sửa input, textarea, checkbox và select.
3. Nhấn **Khôi phục mặc định** bằng HTML gốc.
4. Gửi GET về tài liệu hiện tại.

Phần hiển thị chi tiết từ DOM không cập nhật khi script lỗi, nhưng **chức năng nhập, reset và gửi** không bị khóa. Đây là một cách áp dụng *progressive enhancement* phù hợp với nền tảng HTML.

## 15. Kiểm tra trạng thái bằng DevTools

### 15.1. Kiểm tra input văn bản

Mở trang ở mục 14, nhập tên khác rồi chạy:

```js
const ten = document.querySelector("#ten");

console.table({
  attributeValue: ten.getAttribute("value"),
  defaultValue: ten.defaultValue,
  currentValue: ten.value
});
```

Bạn sẽ nhìn thấy khác biệt giữa attribute, default và trạng thái hiện tại.

### 15.2. Kiểm tra textarea

```js
const ghiChu = document.querySelector("#ghi-chu");

console.table({
  textContent: ghiChu.textContent,
  defaultValue: ghiChu.defaultValue,
  currentValue: ghiChu.value
});
```

Sau khi người dùng gõ, `ghiChu.value` là dữ liệu mới; `defaultValue` và nội dung con thường vẫn mô tả mặc định của textarea.

### 15.3. Kiểm tra checkbox

```js
const nhanTin = document.querySelector("#nhan-tin");

console.table({
  checkedAttributePresent: nhanTin.hasAttribute("checked"),
  defaultChecked: nhanTin.defaultChecked,
  currentChecked: nhanTin.checked,
  value: nhanTin.value
});
```

Sau khi bỏ chọn, bạn sẽ thấy `currentChecked` là `false`, còn `value` vẫn là `co`.

### 15.4. Kiểm tra select và option

```js
const capDo = document.querySelector("#cap-do");

console.table(
  [...capDo.options].map((opt) => ({
    value: opt.value,
    selectedAttribute: opt.hasAttribute("selected"),
    defaultSelected: opt.defaultSelected,
    selected: opt.selected
  }))
);
```

Sau khi đổi sang **Nâng cao**, option `co-ban` vẫn có thuộc tính `selected` mặc định, nhưng trạng thái hiện tại của nó không còn được chọn.

### 15.5. Kiểm tra dữ liệu gửi hiện tại

```js
const form = document.querySelector("#form-demo");

console.table(
  [...new FormData(form)].map(([name, value]) => ({
    name,
    value
  }))
);
```

Đây là tập dữ liệu form **tại thời điểm gọi**. Nếu tiếp tục chỉnh sửa rồi gọi lại, kết quả sẽ thay đổi.

### 15.6. Kiểm tra việc cập nhật mặc định

Trong Console:

```js
const form = document.querySelector("#form-demo");
const ten = document.querySelector("#ten");

ten.value = "Tên đang sửa";
ten.defaultValue = "Tên mặc định mới";

console.log(ten.value);        // "Tên đang sửa"
console.log(ten.defaultValue); // "Tên mặc định mới"

form.reset();

console.log(ten.value);        // "Tên mặc định mới"
```

Kết quả cho thấy thay `defaultValue` là thay **mốc reset**, không chỉ đổi chữ đang hiển thị. Thử nghiệm này cũng làm thay đổi mặc định của trang demo trong phiên hiện tại; tải lại trang theo điều kiện kiểm thử sạch nếu muốn trở về ví dụ ban đầu.

## 16. Những lỗi thường gặp

| Nhầm lẫn | Hệ quả | Cách hiểu hoặc sửa |
| --- | --- | --- |
| Coi `getAttribute("value")` là dữ liệu người dùng đang nhập | Đọc giá trị cũ sau khi người dùng sửa. | Dùng `.value` cho trạng thái hiện tại của input văn bản. |
| Nghĩ `.value = ...` sẽ cập nhật HTML attribute | Mặc định và hiện tại có thể không đồng bộ. | Dùng `.defaultValue` khi chủ ý đổi mặc định. |
| Nghĩ `defaultValue` luôn là bản đầu tiên từ máy chủ | Sai khi script đã đổi mặc định. | Lưu baseline riêng nếu cần so với bản đã lưu. |
| Viết `<textarea value="...">` | Không đặt mặc định theo đúng mô hình textarea. | Đặt nội dung giữa hai thẻ `<textarea>`. |
| Dùng `.textContent` của textarea để đọc nội dung đang gõ | Có thể lấy nội dung mặc định, không phải hiện tại. | Dùng `.value`. |
| Cho rằng checkbox bỏ chọn có `.value === "false"` | Sai: value có thể vẫn `"co"` hoặc `"on"`. | Dùng `.checked` để biết đang chọn hay không. |
| Viết `checked="false"` để bỏ mặc định | Boolean attribute có mặt vẫn là true. | Bỏ thuộc tính `checked`. |
| Coi radio là checkbox có thể chọn nhiều | Dữ liệu nhóm có thể không đúng ý định. | Dùng cùng `name` cho một nhóm radio lựa chọn đơn. |
| Đọc `select.getAttribute("value")` | Không phản ánh option đang chọn. | Dùng `select.value` hoặc `selectedOptions`. |
| Chỉ so `select.value` cho multiple select | Có thể bỏ sót những mục còn lại. | Đọc tập `selectedOptions`. |
| Coi `form.reset()` là nút hủy cập nhật máy chủ | Dữ liệu phía máy chủ không tự thay đổi. | Xác định rõ khôi phục UI hay khôi phục bản đã lưu. |
| Coi `reset()` khôi phục HTML gốc bất kể script | Mặc định có thể đã thay đổi. | Kiểm tra `defaultValue`/`defaultChecked`/`defaultSelected` hiện hành. |
| Chỉ so `.value !== .defaultValue` để tuyên bố “người dùng sửa” | Script cũng có thể đổi, người dùng có thể sửa rồi hoàn tác. | Phân biệt chênh lệch trạng thái, lịch sử tương tác và thay đổi chưa lưu. |
| Tưởng script gán `.value` tự phát `input` | UI phụ thuộc sự kiện không cập nhật. | Gọi hàm đồng bộ trạng thái hoặc thiết kế sự kiện rõ ràng. |
| Coi focus là chỉnh sửa | Báo “có thay đổi” chỉ vì người dùng click vào ô. | Tách touched khỏi changed. |
| Tin rằng `disabled` vẫn được gửi | Thiếu trường trong FormData/request. | Cân nhắc readonly trên kiểu hỗ trợ hoặc hợp đồng dữ liệu khác. |
| Coi placeholder là dữ liệu mặc định | Form gửi chuỗi rỗng dù nhìn thấy chữ gợi ý. | Dùng `value`/nội dung textarea nếu thực sự muốn mặc định. |
| Cho rằng form có `required` nên máy chủ không cần kiểm tra | Yêu cầu có thể được tạo ngoài UI. | Luôn xác minh giá trị và quyền tại máy chủ. |
| Cho rằng `FileList` có thể được điền bằng đường dẫn file tùy ý | Sai về cơ chế bảo vệ dữ liệu người dùng. | Để người dùng chọn file; reset để xóa lựa chọn. |

## 17. Bài thực hành

Các bài dưới đây sử dụng dữ liệu giả định. Hãy trả lời trước rồi đối chiếu ở phần sau.

### Bài 1 — Đọc input mặc định và hiện tại

Cho HTML:

```html
<input id="ten" name="hoTen" value="An">
```

Giả sử người dùng gõ `Bình`. Hãy cho biết:

1. `getAttribute("value")` trả về gì?
2. `defaultValue` trả về gì?
3. `value` trả về gì?
4. Nếu người dùng gõ lại `An`, phép so `value !== defaultValue` còn chứng minh họ đã từng sửa không?

### Bài 2 — Phân biệt textarea và input

Hãy sửa đoạn:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghiChu" value="Đã học HTML"></textarea>
```

để `Đã học HTML` thực sự là mặc định. Viết JavaScript đọc giá trị hiện tại và giá trị mặc định sau khi người dùng nhập `Sắp học CSS`.

### Bài 3 — Checkbox: trạng thái gửi dữ liệu

```html
<label>
  <input
    id="dong-y"
    type="checkbox"
    name="dongY"
    value="co"
    checked
  >
  Đồng ý
</label>
```

Trả lời:

1. Khi mới tải, `.checked` và `.defaultChecked` là gì?
2. Khi người dùng bỏ chọn, hai giá trị đó là gì?
3. `.value` có đổi thành `"false"` không?
4. Nếu bỏ chọn, `new FormData(form).has("dongY")` thường là true hay false?
5. `checked="false"` có làm checkbox không được chọn mặc định không?

### Bài 4 — Dự đoán reset sau khi sửa mặc định

```html
<form id="f">
  <input id="ma" name="ma" value="A">
  <button type="reset">Khôi phục</button>
</form>
```

Chạy:

```js
const f = document.querySelector("#f");
const ma = document.querySelector("#ma");

ma.value = "B";
ma.defaultValue = "C";
f.reset();
```

Sau cùng, `ma.value` và `ma.defaultValue` là gì? Vì sao nút reset không đưa giá trị về `A`?

### Bài 5 — Radio và select

Một form có:

```html
<fieldset>
  <legend>Cấp độ</legend>
  <label>
    <input type="radio" name="capDo" value="co-ban" checked>
    Cơ bản
  </label>
  <label>
    <input type="radio" name="capDo" value="nang-cao">
    Nâng cao
  </label>
</fieldset>

<label for="ngon-ngu">Ngôn ngữ</label>
<select id="ngon-ngu" name="ngonNgu">
  <option value="vi" selected>Tiếng Việt</option>
  <option value="en">Tiếng Anh</option>
</select>
```

Người dùng chọn radio **Nâng cao** và option **Tiếng Anh**. Hãy mô tả trạng thái mặc định và hiện tại cho cả radio và option; dự đoán trạng thái sau reset.

### Bài 6 — FormData và dữ liệu thực gửi

Trong một form:

```html
<input name="ten" value="An">
<input type="checkbox" name="nhanTin" value="co" checked>
<input name="maNoiBo" value="X01" disabled>
<select name="capDo">
  <option value="co-ban">Cơ bản</option>
  <option value="nang-cao" selected>Nâng cao</option>
</select>
```

Người dùng đổi tên thành `Bình` và bỏ chọn `nhanTin`. Dự đoán tập tên–giá trị trong `new FormData(form)`. Vì sao không có một số trường dù chúng có mặt trong DOM?

### Bài 7 — Sự kiện và nguồn gốc thay đổi

Có đoạn JavaScript:

```js
const ten = document.querySelector("#ten");
let daNhap = false;

ten.addEventListener("input", () => {
  daNhap = true;
});

ten.value = "Giá trị từ API";
```

Trả lời:

1. Có chắc `daNhap` trở thành `true` ngay sau phép gán không?
2. `ten.value !== ten.defaultValue` có chứng minh người dùng gõ không?
3. Nếu người dùng gõ rồi đưa về giá trị mặc định, cờ `daNhap` và phép so hai giá trị có thể khác nhau thế nào?
4. Nếu mục tiêu là “có thay đổi chưa lưu”, nên so với dữ liệu nào?

### Bài 8 — Thiết kế “Hủy” và “Lưu”

Một màn hình hồ sơ tải dữ liệu đã lưu:

```text
hoTen = "An"
nhanTin = true
capDo = "co-ban"
```

Sau đó JavaScript nhận dữ liệu mới đã xác minh từ máy chủ:

```text
hoTen = "Bình"
nhanTin = false
capDo = "nang-cao"
```

Người dùng tiếp tục sửa thành:

```text
hoTen = "Chi"
nhanTin = true
capDo = "nang-cao"
```

Hãy xác định:

1. Baseline “đã lưu gần nhất” nên là bản nào?
2. “Hủy” nên đưa giao diện về bản nào?
3. Vì sao chỉ nhấn `form.reset()` có thể không đủ?
4. Khi yêu cầu Lưu bị lỗi mạng, có nên đổi trạng thái thành “đã lưu” không?

---

## 18. Đáp án tự đối chiếu

### Đáp án bài 1

1. `getAttribute("value")` vẫn là **`"An"`**.
2. `defaultValue` là **`"An"`**.
3. `value` là **`"Bình"`**.
4. Không. Khi người dùng nhập lại `An`, phép so trở thành `false`, dù người dùng đã tương tác và thay đổi trước đó. Phép so chỉ phản ánh **sự khác biệt của trạng thái hiện tại với mặc định**.

### Đáp án bài 2

HTML phù hợp:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghiChu">Đã học HTML</textarea>
```

Sau khi người dùng nhập `Sắp học CSS`:

```js
const ghiChu = document.querySelector("#ghi-chu");

console.log(ghiChu.defaultValue); // "Đã học HTML"
console.log(ghiChu.value);        // "Sắp học CSS"
```

Không lấy `textContent` để thay `.value` khi cần đọc trạng thái người dùng đang chỉnh sửa.

### Đáp án bài 3

1. Ban đầu: `.checked === true`, `.defaultChecked === true`.
2. Sau khi bỏ chọn: `.checked === false`, `.defaultChecked === true`.
3. Không; `.value` vẫn là **`"co"`**.
4. `new FormData(form).has("dongY")` thường là **`false`** khi không được chọn.
5. Không. `checked="false"` vẫn là thuộc tính Boolean có mặt nên mặc định là **được chọn**. Muốn mặc định bỏ chọn, không ghi thuộc tính `checked`.

### Đáp án bài 4

Sau reset:

```text
ma.value        = "C"
ma.defaultValue = "C"
```

`ma.defaultValue = "C"` đã cập nhật điểm khôi phục, nên reset đưa giá trị hiện tại về **mặc định mới**, không tự tìm lại chuỗi `A` trong mã nguồn ban đầu.

### Đáp án bài 5

**Radio:**

- Cơ bản: `defaultChecked=true`, `checked=false` sau khi người dùng đổi.
- Nâng cao: `defaultChecked=false`, `checked=true` sau khi đổi.
- Reset: quay về Cơ bản, theo mặc định đã khai báo.

**Select:**

- Option Tiếng Việt: `defaultSelected=true`, `selected=false` sau khi đổi.
- Option Tiếng Anh: `defaultSelected=false`, `selected=true` sau khi đổi.
- `select.value` sau khi đổi là `en`, sau reset là `vi`.

### Đáp án bài 6

Tập dữ liệu dự kiến:

```text
ten = "Bình"
capDo = "nang-cao"
```

Không có `nhanTin` vì checkbox đã bị bỏ chọn. Không có `maNoiBo` vì điều khiển `disabled` không được gửi. Trình duyệt sử dụng **trạng thái hiện tại** và quy tắc của từng control, không sao chép mọi thuộc tính vào request.

### Đáp án bài 7

1. **Không.** Lệnh script `ten.value = ...` không tự phát sự kiện `input` như thao tác nhập của người dùng, nên `daNhap` không chắc thay đổi.
2. **Không.** Script cũng có thể làm `value` khác `defaultValue`.
3. Cờ `daNhap` có thể là `true` do đã nhận sự kiện, trong khi `value === defaultValue` sau khi người dùng gõ lại giá trị mặc định.
4. Nên so snapshot hiện tại với **baseline là dữ liệu đã được máy chủ xác nhận lưu**, bằng những phép so phù hợp theo kiểu và ý nghĩa từng trường.

### Đáp án bài 8

1. Baseline mới nên là **`Bình`, `false`, `nang-cao`**, sau khi hệ thống xác nhận đây là bản đã lưu gần nhất.
2. “Hủy” nên khôi phục **`Bình`, `false`, `nang-cao`**.
3. `form.reset()` chỉ dựa vào các giá trị mặc định trong DOM, có thể vẫn phản ánh bản cũ `An`, `true`, `co-ban` nếu ứng dụng chưa cập nhật mặc định. Có thể cập nhật các default tương ứng hoặc phục hồi giao diện trực tiếp từ baseline.
4. **Không.** Nếu lưu thất bại, ứng dụng không nên coi dữ liệu người dùng vừa nhập là bản đã được máy chủ lưu thành công.

## 19. Checklist cho một biểu mẫu có trạng thái rõ ràng

1. **Điều khiển có đúng ngữ nghĩa chưa?** Dùng `<input>`, `<textarea>`, `<select>`, checkbox/radio và label thích hợp.
2. **Đã phân biệt mặc định với hiện tại chưa?** Dùng `defaultValue`, `defaultChecked`, `defaultSelected` và `value`, `checked`, `selected` đúng vai trò.
3. **Có đang đọc sai HTML attribute không?** `getAttribute("value")` không phải nguồn tin cậy cho nội dung người dùng đang nhập sau khi tương tác.
4. **Textarea có mặc định đúng vị trí không?** Đặt văn bản giữa thẻ mở/đóng, không dùng `value` attribute.
5. **Checkbox/radio có bị nhầm `.value` với `.checked` không?** `value` mô tả dữ liệu khi được chọn; `checked` là trạng thái chọn.
6. **Multiple select có được đọc đủ lựa chọn không?** Dùng `selectedOptions` hoặc `FormData.getAll` theo nhu cầu.
7. **Nút reset có đúng ý định sản phẩm không?** Reset theo mặc định DOM; “Hủy” đôi khi cần baseline đã lưu.
8. **Có lưu baseline riêng nếu cần không?** Không dùng một phép so chuỗi để suy lịch sử người dùng.
9. **Có phân biệt sự kiện `input` và `change` không?** Không coi script tự gán `.value` là thao tác người dùng.
10. **Giá trị gửi có được đọc tại đúng thời điểm không?** `new FormData(form)` lấy snapshot của trạng thái hiện tại, không phải một liên kết dữ liệu sống.
11. **Khi CSS/JavaScript lỗi, form còn dùng được không?** Giữ nhãn, điều khiển, nút submit/reset và backend phù hợp trong HTML.
12. **Máy chủ có xác minh mọi dữ liệu không?** Không tin vào mặc định, readonly, ràng buộc HTML hay giá trị từ trình duyệt như một cơ chế bảo mật.
13. **Thông báo “đã lưu” có đúng không?** Chỉ xác nhận khi thao tác phía máy chủ thành công, không chỉ vì input thay đổi hoặc người dùng nhấn nút.
14. **Đã kiểm thử thực tế chưa?** Thử nhập, chọn, bỏ chọn, hoàn tác, reset, tự điền, tải lại trang và quan sát DevTools/FormData.

## 20. Tài liệu đọc thêm

- [WHATWG HTML – Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html): mô hình giá trị, checkedness, dirty flag, liên kết form và thuật toán reset.
- [WHATWG HTML – The `input` element](https://html.spec.whatwg.org/multipage/input.html): `value`, checkedness, ràng buộc giá trị và hành vi từng kiểu input.
- [WHATWG HTML – Form elements](https://html.spec.whatwg.org/multipage/form-elements.html): `<textarea>`, `<select>`, `<option>` và trạng thái lựa chọn.
- [MDN – `HTMLInputElement.defaultValue`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultValue): đọc/đặt giá trị mặc định của input.
- [MDN – `HTMLInputElement.defaultChecked`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultChecked): trạng thái đánh dấu mặc định.
- [MDN – `<select>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select): các lựa chọn, `selected` và dữ liệu form.

**Ghi nhớ cốt lõi:** Giá trị trong HTML là **điểm khởi đầu**, trạng thái DOM hiện tại mới mô tả **điều khiển đang giữ gì**, còn “người dùng đã chỉnh sửa” và “có thay đổi chưa lưu” là **những câu hỏi nghiệp vụ khác nhau**. Phân biệt rõ ba lớp giúp biểu mẫu gửi đúng dữ liệu, khôi phục đúng trạng thái và tránh báo sai rằng thông tin đã được lưu — ngay cả khi trang phải hoạt động trong điều kiện mạng chậm hoặc tài nguyên bổ sung bị lỗi.
