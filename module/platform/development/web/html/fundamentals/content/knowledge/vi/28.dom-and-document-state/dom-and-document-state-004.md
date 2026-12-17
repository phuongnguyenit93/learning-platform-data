# Thuộc tính boolean, trạng thái mặc định và trạng thái hiện tại

Trong chương **DOM và trạng thái tài liệu** của học phần **WEB_HTML**, chúng ta tìm hiểu một khác biệt rất dễ bị bỏ qua: **HTML nguồn mô tả cấu hình ban đầu**, trong khi **DOM có thể chứa trạng thái đang thay đổi** khi người dùng nhập, chọn, bỏ chọn hoặc khi JavaScript cập nhật giao diện.

Ví dụ, một checkbox có thể được viết trong HTML với thuộc tính `checked` nhưng hiện đang **bỏ chọn** sau khi người dùng bấm vào nó. Một ô nhập ban đầu có `value="Lan"` nhưng trên màn hình lại chứa “Mai”. Một `option selected` trong mã nguồn có thể không còn là lựa chọn hiện tại. Nếu chỉ đọc thuộc tính HTML để suy luận trạng thái đang hiển thị, chương trình dễ gửi nhầm dữ liệu, hiển thị sai thông báo và không đồng bộ với công nghệ hỗ trợ.

Chủ đề này kết nối trực tiếp với mục tiêu **WEB_HTML**: dùng cấu trúc và thuộc tính đúng ngữ nghĩa, xây dựng biểu mẫu dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu rồi tạo DOM, và giữ chức năng cốt lõi hoạt động được khi CSS hoặc JavaScript tải chậm hay lỗi.

Sau bài học, bạn có thể:

- Nhận diện **thuộc tính boolean** đúng quy tắc, biết vì sao `required="false"` vẫn là **bật** yêu cầu bắt buộc.
- Phân biệt **HTML content attribute**, **DOM property/IDL attribute**, **trạng thái mặc định** và **trạng thái hiện tại**.
- Sử dụng `hasAttribute()`, `getAttribute()`, `setAttribute()`, `removeAttribute()` và `toggleAttribute()` phù hợp.
- Phân biệt `checked` / `defaultChecked`, `value` / `defaultValue`, `selected` / `defaultSelected` và `select.value` / `selectedIndex`.
- Giải thích vì sao CSS selector `[checked]` có thể không phản ánh checkbox đang chọn, còn `:checked` phản ánh trạng thái lựa chọn hiện tại.
- Dùng `form.reset()` đúng mục đích và nhận ra những trạng thái **nó không tự khôi phục**, chẳng hạn class CSS, trạng thái ARIA tùy chỉnh và nội dung bổ sung do script tạo.
- Kiểm tra trường hợp `fieldset disabled`, `required`, `hidden`, `inert`, `aria-checked` và một số thuộc tính dễ bị gọi nhầm là boolean.
- Xây dựng ví dụ biểu mẫu HTML có giá trị mặc định, thao tác thay đổi, nút đặt lại và lớp quan sát bằng JavaScript **không làm mất chức năng native**.

## 1. Bốn lớp thông tin: nguồn HTML, thuộc tính DOM, property và trạng thái

Hãy nhìn vào một ô nhập:

```html
<label for="ten">Tên người học</label>
<input id="ten" name="ten" type="text" value="Lan">
```

Ngay sau khi trang được phân tích, người dùng thấy **Lan**. Sau đó họ xóa chữ và nhập **Mai**. Khi ấy có thể quan sát:

```js
const input = document.querySelector("#ten");

console.log(input.getAttribute("value")); // "Lan"
console.log(input.defaultValue);          // "Lan"
console.log(input.value);                 // "Mai" sau khi người dùng nhập
```

Để hiểu kết quả, hãy phân biệt:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **HTML nguồn** | Chuỗi markup được máy chủ gửi hoặc tác giả viết. | `value="Lan"` trong tệp HTML. |
| **Content attribute trong DOM** | Thuộc tính nằm trên phần tử DOM, có thể đọc qua `getAttribute()`. | `getAttribute("value")` trả `"Lan"`. |
| **DOM property/IDL attribute** | Giao diện JavaScript của phần tử; có property phản ánh thuộc tính, có property mô tả trạng thái riêng. | `input.defaultValue` và `input.value`. |
| **Trạng thái hiện tại** | Giá trị, lựa chọn hay khả năng tương tác đang có ở thời điểm quan sát. | `input.value === "Mai"`. |

**DOM không phải bản sao bất biến của mã nguồn.** Trình duyệt phân tích HTML thành cây phần tử, có thể thêm nút cấu trúc thiếu theo thuật toán HTML; JavaScript còn có thể sửa content attribute và DOM property. Người dùng cũng có thể thay đổi trạng thái điều khiển mà **không sửa content attribute**.

Không phải mọi property đều phản ánh một content attribute theo cùng cách. Những property như `input.checked` hoặc `input.value` trên các loại input thường biểu diễn **trạng thái hiện tại**, trong khi `input.defaultChecked` và `input.defaultValue` liên quan đến **cấu hình mặc định**.

### Ví dụ tương tự với checkbox

```html
<label>
  <input id="nhan-tin" type="checkbox"
         name="nhan-tin" checked>
  Nhận bản tin
</label>
```

Sau khi người dùng **bỏ chọn**:

```js
const box = document.querySelector("#nhan-tin");

console.log(box.hasAttribute("checked")); // true
console.log(box.defaultChecked);          // true
console.log(box.checked);                 // false
```

Không có mâu thuẫn: mặc định là **được chọn**, còn **hiện tại** người dùng đã bỏ chọn.

## 2. Thuộc tính boolean trong HTML: chỉ cần xuất hiện là bật

**Boolean content attribute** là thuộc tính HTML có quy tắc: **có mặt nghĩa là bật**, **không có nghĩa là tắt**. Tác giả có thể viết dạng rút gọn, dạng chuỗi rỗng hoặc dạng trùng tên thuộc tính.

Ví dụ với `required`:

```html
<!-- Ba cách dưới đây đều BẬT required -->
<input name="a" required>
<input name="b" required="">
<input name="c" required="required">
```

Ngược lại:

```html
<!-- Không có required: trường không bắt buộc chỉ vì thuộc tính này -->
<input name="d">
```

### Cạm bẫy: `"false"` không tắt boolean attribute

```html
<!-- VẪN required: có mặt thuộc tính -->
<input name="email" required="false">

<!-- VẪN disabled: có mặt thuộc tính -->
<button disabled="false">Lưu</button>

<!-- VẪN multiple: có mặt thuộc tính -->
<input type="file" name="teps" multiple="false">
```

Trong cú pháp HTML, các giá trị như `"false"`, `"0"`, `"no"` **không phải cách tắt** một boolean attribute. Những dạng này cũng không phải cách viết hợp lệ được khuyến nghị cho giá trị boolean; quy tắc phân tích vẫn coi thuộc tính có mặt là bật.

**Cách tắt đúng:** bỏ thuộc tính khỏi markup, hoặc xóa nó khỏi DOM.

```html
<!-- Không required, không disabled, không multiple -->
<input name="email">
<button type="button">Lưu</button>
<input type="file" name="teps">
```

### Một số boolean attributes thường gặp

| Thuộc tính | Ngữ cảnh thường gặp | Khi xuất hiện, nó có ý nghĩa gì? |
| --- | --- | --- |
| `disabled` | `button`, `input`, `select`, `textarea`, `fieldset`... | Vô hiệu hóa điều khiển hoặc ảnh hưởng nhóm theo quy tắc của phần tử. |
| `required` | Nhiều loại `input`, `select`, `textarea` | Ràng buộc giá trị bắt buộc ở điều khiển áp dụng. |
| `checked` | Checkbox, radio | Cấu hình **mặc định** được chọn. |
| `selected` | `option` | Cấu hình **mặc định** được chọn trong danh sách. |
| `multiple` | `input type="file"`, `input type="email"` trong ngữ cảnh hỗ trợ; `select` | Cho phép nhiều giá trị theo quy tắc điều khiển. |
| `readonly` | Một số loại input văn bản và `textarea` | Chỉ đọc, không giống vô hiệu hóa. |
| `autofocus` | Các phần tử hỗ trợ | Yêu cầu trình duyệt cân nhắc đặt focus ban đầu. |
| `open` | `details`, `dialog` | Phần tử ở trạng thái mở theo quy tắc riêng. |
| `novalidate` | `form` | Bỏ qua kiểm tra constraint validation khi gửi form theo cơ chế phù hợp. |
| `formnovalidate` | Nút gửi phù hợp | Bỏ qua kiểm tra khi dùng nút gửi đó. |
| `inert` | Phần tử HTML | Đánh dấu vùng không tương tác theo cơ chế inert. |
| `controls`, `loop`, `autoplay` | `audio`, `video` theo phạm vi hỗ trợ | Yêu cầu hiển thị điều khiển/phát lặp/tự phát theo chính sách môi trường. |

**Quan trọng:** thuộc tính boolean không có nghĩa rằng nó luôn tạo tác động trong mọi ngữ cảnh. Ví dụ `required` không ràng buộc mọi loại `input`; `readonly` không biến checkbox thành “chỉ đọc” theo cách của ô văn bản. `autoplay` có thể bị chính sách trình duyệt chặn dù thuộc tính tồn tại.

## 3. Không phải mọi thuộc tính nhìn giống cờ đều là boolean

Một số thuộc tính nhận **các giá trị có nghĩa riêng**, nên không áp dụng quy tắc “có mặt là true” như `disabled`.

| Thuộc tính | Ví dụ | Nhóm ý nghĩa |
| --- | --- | --- |
| `contenteditable` | `contenteditable="false"` | Thuộc tính **enumerated**: giá trị chuỗi quyết định trạng thái chỉnh sửa. |
| `draggable` | `draggable="false"` | Thuộc tính enumerated. |
| `spellcheck` | `spellcheck="false"` | Thuộc tính enumerated. |
| `translate` | `translate="no"` | Thuộc tính enumerated. |
| `hidden` | `hidden`, `hidden="until-found"` | Thuộc tính **enumerated** với chế độ ẩn thông thường và hidden-until-found; đừng coi mọi cách viết là cùng một boolean đơn giản. |
| `aria-expanded` | `aria-expanded="false"` | Trạng thái ARIA biểu diễn bằng chuỗi có giá trị chuẩn. |
| `aria-checked` | `aria-checked="true"` | Trạng thái ARIA, không phải boolean content attribute HTML. |
| `aria-disabled` | `aria-disabled="true"` | Trạng thái công bố cho công nghệ hỗ trợ; không tự chặn tương tác. |
| `type` | `type="checkbox"` | Chọn loại điều khiển, không phải cờ bật/tắt. |

Ví dụ:

```html
<!-- Không đồng nghĩa "có contenteditable là được sửa" -->
<p contenteditable="false">Không được chỉnh sửa ở đây.</p>

<!-- aria-expanded="false" có nghĩa trạng thái ĐÓNG -->
<button type="button" aria-expanded="false">
  Xem nội dung bổ sung
</button>
```

**Không lấy quy tắc boolean HTML áp dụng cho `aria-*`.** Một phần tử có `aria-expanded="false"` đang công bố trạng thái đóng, không phải trạng thái mở chỉ vì thuộc tính xuất hiện.

### Về `hidden` và `inert`

`inert` là boolean attribute: muốn bật thường chỉ cần `inert`, muốn tắt thì bỏ. `hidden` có mô hình giá trị đặc biệt; `hidden="until-found"` cho phép nội dung được khám phá theo một số cơ chế tìm kiếm/điều hướng của trình duyệt khi được hỗ trợ. Không dùng `hidden="false"` để diễn đạt “hiện ra”: giá trị đó **không phải cách tắt trạng thái ẩn**.

Nếu chỉ cần hiển thị một vùng:

```js
const panel = document.querySelector("#bang-thong-tin");
panel.removeAttribute("hidden");
```

hoặc thiết kế tính năng mặc định bằng HTML native như `details/summary`. Với script, luôn đồng bộ hiển thị thật và trạng thái ARIA nếu có.

## 4. Đọc boolean attribute bằng JavaScript

Giả sử:

```html
<button id="nut-gui" type="submit" disabled>
  Gửi yêu cầu
</button>
```

Đọc qua các API khác nhau:

```js
const button = document.querySelector("#nut-gui");

console.log(button.hasAttribute("disabled"));  // true
console.log(button.getAttribute("disabled"));  // "" (dạng markup trên)
console.log(button.disabled);                 // true
```

Khác biệt:

- `hasAttribute("disabled")` trả về boolean cho biết **content attribute có mặt không**.
- `getAttribute("disabled")` trả về **chuỗi giá trị thuộc tính** hoặc `null` khi không có. Với dạng `disabled` viết không có giá trị, chuỗi nhận được thường là `""`.
- `button.disabled` là **DOM property phản ánh boolean content attribute**, nên có kiểu boolean `true` hoặc `false`.

### Cạm bẫy của `Boolean(getAttribute())`

```js
// Sai cách để kiểm tra sự có mặt của boolean attribute:
console.log(Boolean(button.getAttribute("disabled"))); // false với ""
```

Chuỗi rỗng `""` được ép kiểu thành `false` trong JavaScript, nhưng thuộc tính `disabled` **đang có mặt**, nên điều khiển vẫn disabled. Hãy dùng:

```js
console.log(button.hasAttribute("disabled")); // true
console.log(button.disabled);                // true
```

Khi chỉ cần kiểm tra sự tồn tại của một thuộc tính, `hasAttribute()` là lựa chọn dễ đọc nhất.

### Trường hợp `disabled="false"`

```html
<button id="nut-khoa" disabled="false">Nút bị khóa</button>
```

```js
const locked = document.querySelector("#nut-khoa");

console.log(locked.getAttribute("disabled")); // "false"
console.log(locked.hasAttribute("disabled")); // true
console.log(locked.disabled);                // true
```

Chuỗi `"false"` **không vô hiệu hóa trạng thái disabled**. Nó là văn bản của content attribute, không phải giá trị boolean đã phân tích thành false.

## 5. Bật/tắt boolean attribute bằng DOM API

Giả sử một nút chỉ được kích hoạt khi người dùng hoàn thành điều kiện phù hợp:

```html
<button id="tiep-tuc" type="button" disabled>
  Tiếp tục
</button>
```

Có ba cách phổ biến để thay đổi trạng thái:

### Cách 1: Gán property phản ánh thuộc tính

```js
const button = document.querySelector("#tiep-tuc");

button.disabled = false; // Xóa content attribute disabled.
button.disabled = true;  // Thêm content attribute disabled.
```

Với `disabled`, property này **phản ánh** content attribute tương ứng. Việc gán `false` không giống với `setAttribute("disabled", "false")`.

### Cách 2: Thêm hoặc xóa content attribute

```js
button.setAttribute("disabled", "");
button.removeAttribute("disabled");
```

`setAttribute("disabled", "")` bật disabled; `removeAttribute("disabled")` tắt disabled khi không có cơ chế vô hiệu hóa khác từ ngữ cảnh.

### Cách 3: `toggleAttribute()`

```js
// Bật disabled:
button.toggleAttribute("disabled", true);

// Tắt disabled:
button.toggleAttribute("disabled", false);

// Đảo trạng thái có mặt/không có mặt:
button.toggleAttribute("disabled");
```

Đối số thứ hai, nếu có, là boolean trong **JavaScript** để yêu cầu thêm hoặc xóa thuộc tính. Nó không có nghĩa `disabled="false"` trong HTML sẽ được hiểu là false.

### Cần phân biệt tác động từ phần tử cha

Nếu một input nằm trong `fieldset disabled`, xóa `disabled` **trên input** có thể chưa làm nó tương tác được, vì trạng thái disabled được thừa hưởng từ fieldset theo quy tắc riêng. Nội dung này sẽ được phân tích ở phần 13.

## 6. `checked`: mặc định có chọn khác với hiện tại có chọn

Đây là ví dụ trung tâm của bài học.

```html
<label>
  <input id="dang-ky-nhan-tin"
         type="checkbox"
         name="dang-ky-nhan-tin"
         value="co"
         checked>
  Nhận bản tin học tập
</label>
```

Lúc ban đầu:

```js
const checkbox = document.querySelector("#dang-ky-nhan-tin");

console.log(checkbox.hasAttribute("checked")); // true
console.log(checkbox.defaultChecked);          // true
console.log(checkbox.checked);                 // true
```

Sau khi người dùng bỏ chọn:

```js
console.log(checkbox.hasAttribute("checked")); // true
console.log(checkbox.defaultChecked);          // true
console.log(checkbox.checked);                 // false
```

| API/thuộc tính | Dùng để biết | Ví dụ sau khi bỏ chọn |
| --- | --- | --- |
| `hasAttribute("checked")` | Content attribute có mặt không? | `true` |
| `getAttribute("checked")` | Chuỗi của content attribute, không phải trạng thái hiện tại. | `""` |
| `defaultChecked` | Cấu hình checked mặc định từ thuộc tính. | `true` |
| `checked` | Trạng thái **đang được chọn**. | `false` |

**Quy tắc sử dụng:** nếu cần biết checkbox đang được chọn để hiển thị trạng thái hoặc quyết định dữ liệu gửi, đọc `checkbox.checked`. Đừng chỉ dựa vào `hasAttribute("checked")`.

### Vì sao có sự tách biệt này?

Trình duyệt quản lý trạng thái lựa chọn **có thể thay đổi** khi người dùng tương tác. Đối với checkbox và radio, đặc tả có khái niệm **dirty checkedness flag**: sau khi checkedness đã bị tác động theo những cách nhất định, các thay đổi đến thuộc tính mặc định không nhất thiết phải ghi đè lựa chọn hiện tại nữa.

Bạn **không đọc trực tiếp cờ nội bộ này** bằng một property công khai; hãy hiểu nó như một mô hình giải thích:

- Content attribute `checked` biểu thị cấu hình mặc định.
- `defaultChecked` phản ánh cấu hình mặc định đó.
- `checked` phản ánh checkedness hiện tại.
- Khi người dùng thay đổi lựa chọn, hai trạng thái có thể khác nhau.

### Gán `checked` và `defaultChecked` không giống nhau

```js
const box = document.querySelector("#dang-ky-nhan-tin");

box.checked = false;
// Đổi trạng thái hiện tại; không nhất thiết xóa thuộc tính checked.

box.defaultChecked = false;
// Đổi cấu hình mặc định, phản ánh bằng việc xóa thuộc tính checked.
```

Khi thay `defaultChecked` trên điều khiển đã bị người dùng/script chỉnh checkedness, trạng thái hiện tại có thể giữ nguyên cho tới khi đặt lại. Đừng giả định gán `defaultChecked` lúc nào cũng là một cách “ép ô đang chọn” đổi ngay.

### Với radio button

```html
<fieldset>
  <legend>Hình thức học</legend>

  <label>
    <input id="tu-hoc"
           type="radio"
           name="hinh-thuc"
           value="tu-hoc"
           checked>
    Tự học
  </label>

  <label>
    <input id="co-huong-dan"
           type="radio"
           name="hinh-thuc"
           value="co-huong-dan">
    Có hướng dẫn
  </label>
</fieldset>
```

Sau khi người dùng chọn **Có hướng dẫn**:

```js
console.log(document.querySelector("#tu-hoc").checked);         // false
console.log(document.querySelector("#tu-hoc").defaultChecked);  // true

console.log(document.querySelector("#co-huong-dan").checked);   // true
console.log(document.querySelector("#co-huong-dan").defaultChecked); // false
```

Radio cùng `name` trong một nhóm theo quy tắc HTML được quản lý để lựa chọn phù hợp không chồng chéo. **Không viết lại cơ chế nhóm bằng class CSS hoặc một thuộc tính ARIA đơn lẻ** nếu form native đã đáp ứng yêu cầu.

## 7. CSS `[checked]` khác `:checked`

Hai selector này trông giống nhau nhưng có nghĩa khác:

```css
/* Kiểm tra content attribute đang CÓ MẶT */
input[checked] {
  outline: 2px dashed orange;
}

/* Kiểm tra TRẠNG THÁI checked hiện tại */
input:checked {
  outline: 2px solid green;
}
```

Sau khi người dùng bỏ chọn checkbox có `checked` trong HTML:

- `input[checked]` **vẫn khớp** vì content attribute vẫn tồn tại.
- `input:checked` **không còn khớp** vì checkedness hiện tại là false.

Trong DevTools:

```js
const box = document.querySelector("#dang-ky-nhan-tin");

console.log(box.matches("[checked]")); // true nếu mặc định có checked
console.log(box.matches(":checked"));  // false nếu vừa bỏ chọn
```

Khi cần style trạng thái đang chọn của checkbox, radio hoặc tùy chọn theo hỗ trợ selector, hãy ưu tiên pseudo-class trạng thái như `:checked`.

### `:disabled` cũng không luôn tương đương `[disabled]`

Trong phần về `fieldset disabled`, một input có thể **đang disabled về mặt tương tác** dù không có content attribute `disabled` riêng. Khi ấy:

```css
input:disabled {
  opacity: 0.6;
}
```

phản ánh trạng thái disabled theo cơ chế áp dụng hơn là chỉ hỏi input có `[disabled]` hay không. Với các selector phản ánh trạng thái, nên kiểm tra trên DOM thật và các trình duyệt mục tiêu.

## 8. `value` và `defaultValue` của input văn bản

Với một input có thể nhập văn bản:

```html
<label for="ten-nguoi-hoc">Tên người học</label>
<input id="ten-nguoi-hoc"
       type="text"
       name="ten"
       value="Lan">
```

Trạng thái ban đầu:

```js
const nameInput = document.querySelector("#ten-nguoi-hoc");

console.log(nameInput.value);                  // "Lan"
console.log(nameInput.defaultValue);           // "Lan"
console.log(nameInput.getAttribute("value"));  // "Lan"
```

Người dùng sửa thành **Mai**:

```js
console.log(nameInput.value);                  // "Mai"
console.log(nameInput.defaultValue);           // "Lan"
console.log(nameInput.getAttribute("value"));  // "Lan"
```

| Thuộc tính/property | Thể hiện |
| --- | --- |
| `getAttribute("value")` | Chuỗi content attribute `value`, nếu có. |
| `defaultValue` | Cấu hình giá trị mặc định liên quan tới content attribute `value`. |
| `value` | Giá trị hiện tại của input văn bản. |

### Gán property hiện tại không sửa mặc định

```js
nameInput.value = "Bình";

console.log(nameInput.value);        // "Bình"
console.log(nameInput.defaultValue); // "Lan"
```

Việc gán `value` làm thay đổi giá trị hiện tại; nó không tự cập nhật content attribute `value` dùng làm mặc định.

### Gán mặc định có luôn thay nội dung đang nhập?

Không. Trình duyệt có cơ chế **dirty value flag** cho những trường hợp phù hợp. Khi người dùng hoặc script đã chỉnh giá trị hiện tại, cập nhật content attribute `value` hoặc `defaultValue` **không nhất thiết thay thế giá trị hiện tại**.

```js
nameInput.defaultValue = "Hà";

console.log(nameInput.defaultValue); // "Hà"
// nameInput.value có thể vẫn là "Bình" nếu giá trị đã dirty.
```

Khi đó, sau một lần **reset biểu mẫu** hợp lệ, giá trị hiện tại thường quay về **mặc định mới** là “Hà”. Hãy phân biệt mục tiêu của chương trình: **đổi gợi ý/mặc định** hay **ép thay giá trị người dùng đang nhập**. Không vô tình ghi đè công sức người dùng.

### `input type="checkbox"` cũng có `value` nhưng nghĩa khác

```html
<label>
  <input type="checkbox" name="nhan-tin" value="co">
  Nhận tin
</label>
```

Ở đây `value="co"` là giá trị **được gửi khi checkbox được chọn** theo quy tắc biểu mẫu. Nó không thay cho checkedness:

```js
const box = document.querySelector('input[name="nhan-tin"]');
console.log(box.value);   // "co"
console.log(box.checked); // false nếu chưa chọn
```

Nếu checkbox không được chọn, nó thường **không đóng góp mục dữ liệu** vào biểu mẫu theo cơ chế gửi form; không phải gửi `nhan-tin=false` chỉ vì checkedness false.

Nếu không khai báo `value`, giá trị gửi mặc định thường là `"on"` cho checkbox/radio được chọn. Đừng suy luận giá trị gửi từ thuộc tính `checked`.

## 9. `textarea`: mặc định là nội dung bên trong, không phải `value` content attribute

Một `textarea` khác với input văn bản ở cách khai báo mặc định:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu"
          name="ghi-chu"
          rows="4">Bản nháp ban đầu</textarea>
```

Trình duyệt dùng nội dung văn bản ban đầu trong phần tử để xác lập giá trị mặc định, không dùng `value="..."` trong thẻ mở.

```js
const note = document.querySelector("#ghi-chu");

console.log(note.defaultValue); // "Bản nháp ban đầu"
console.log(note.value);        // "Bản nháp ban đầu" ban đầu
```

Sau khi người dùng nhập **“Đã bổ sung nội dung”**:

```js
console.log(note.value);        // "Đã bổ sung nội dung"
console.log(note.defaultValue); // "Bản nháp ban đầu"
```

Nếu viết:

```html
<!-- Không dùng value content attribute để tạo giá trị mặc định textarea -->
<textarea name="ghi-chu" value="Nội dung A"></textarea>
```

thì không có nghĩa textarea sẽ hiển thị “Nội dung A” theo cách `input type="text"` sử dụng `value`. Hãy đặt nội dung ban đầu **giữa thẻ mở và thẻ đóng** hoặc dùng property mặc định tương ứng.

### Nội dung textarea là text, không phải nơi render HTML

```html
<textarea name="mo-ta">&lt;strong&gt;Văn bản&lt;/strong&gt;</textarea>
```

Người dùng nhìn thấy chuỗi ký tự mô tả markup, chứ không có một thành phần `strong` in đậm tương ứng. Nếu muốn lưu nội dung do người dùng nhập và hiển thị lại trên trang, hãy mã hóa đúng ngữ cảnh và không đưa dữ liệu không tin cậy vào `innerHTML` tùy tiện.

## 10. `option selected`: cấu hình chọn mặc định không đồng nghĩa lựa chọn hiện tại

Một menu chọn đơn:

```html
<label for="cap-do">Cấp độ</label>
<select id="cap-do" name="cap-do">
  <option value="co-ban" selected>Cơ bản</option>
  <option value="trung-cap">Trung cấp</option>
  <option value="nang-cao">Nâng cao</option>
</select>
```

Lúc đầu, `Cơ bản` được chọn. Sau đó người dùng chọn `Nâng cao`.

```js
const select = document.querySelector("#cap-do");
const options = select.options;

console.log(select.value);           // "nang-cao"
console.log(select.selectedIndex);   // 2

console.log(options[0].defaultSelected); // true
console.log(options[0].selected);        // false

console.log(options[2].defaultSelected); // false
console.log(options[2].selected);        // true
```

| Thuộc tính/property | Dùng để biết |
| --- | --- |
| `option.hasAttribute("selected")` | Content attribute `selected` có mặt không? |
| `option.defaultSelected` | Tùy chọn có được đánh dấu chọn **mặc định** không? |
| `option.selected` | Tùy chọn có **đang được chọn** không? |
| `select.value` | Giá trị hiện tại của lựa chọn tương ứng theo quy tắc điều khiển. |
| `select.selectedIndex` | Chỉ số tùy chọn đầu tiên hiện được chọn; thường `-1` khi không có lựa chọn. |
| `select.selectedOptions` | Bộ sưu tập các option hiện được chọn, hữu ích với `multiple`. |

### `selected="false"` vẫn là có selected

```html
<!-- Không phải cách tắt selected -->
<option value="a" selected="false">A</option>
```

`selected` là **boolean content attribute**, nên việc nó xuất hiện vẫn đánh dấu lựa chọn **mặc định** của option.

### Chọn nhiều giá trị

```html
<label for="chu-de">Chủ đề quan tâm</label>
<select id="chu-de" name="chu-de" multiple size="4">
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="a11y" selected>Khả năng tiếp cận</option>
  <option value="dom">DOM</option>
</select>
```

Với `multiple`, người dùng có thể thay đổi nhiều lựa chọn; dùng `selectedOptions` để quan sát danh sách đang chọn:

```js
const multi = document.querySelector("#chu-de");
const values = Array.from(multi.selectedOptions)
  .map((option) => option.value);

console.log(values); // Danh sách giá trị đang được chọn
```

Không chỉ đọc thuộc tính `selected` trong HTML nguồn để suy ra những mục mà người dùng vừa chọn.

## 11. `form.reset()`: khôi phục mặc định của điều khiển, không khôi phục mọi thứ

Biểu mẫu HTML có cơ chế **reset** native:

```html
<form id="mau-thu" action="/luu" method="post">
  <label>
    Tên
    <input type="text" name="ten" value="Lan">
  </label>

  <label>
    <input type="checkbox" name="nhan-tin" checked>
    Nhận bản tin
  </label>

  <button type="reset">Khôi phục giá trị ban đầu</button>
  <button type="submit">Gửi</button>
</form>
```

Sau khi người dùng sửa tên thành **Mai** và bỏ chọn checkbox, bấm **Khôi phục giá trị ban đầu** có thể đưa tên về **Lan** và checkbox về **được chọn**.

Khi cần thực hiện cùng thao tác bằng JavaScript:

```js
document.querySelector("#mau-thu").reset();
```

### Reset khôi phục những gì?

| Thành phần | Trước khi tương tác | Sau khi tương tác | Khi reset (trường hợp đơn giản) |
| --- | --- | --- | --- |
| Text input `value="Lan"` | `value = "Lan"` | `value = "Mai"` | `value = "Lan"` |
| Checkbox `checked` | `checked = true` | `checked = false` | `checked = true` |
| Radio có một lựa chọn mặc định | Mục ban đầu được chọn | Chọn mục khác | Quay lại cấu hình mặc định |
| Select có `option selected` | Giá trị mặc định | Chọn giá trị khác | Phục hồi trạng thái lựa chọn mặc định theo thuật toán của select |
| Textarea có nội dung ban đầu | Nội dung gốc | Người dùng nhập nội dung khác | Phục hồi giá trị mặc định |
| File input | Không có file đã chọn | Người dùng chọn file | Xóa lựa chọn file theo reset native |

**Reset không xóa hoặc khôi phục mọi trạng thái ứng dụng.** Ví dụ:

- Không tự bỏ class `is-open` hoặc `error` mà script thêm cho một phần tử bất kỳ.
- Không tự khôi phục mọi `aria-expanded`, `aria-selected` hoặc `aria-invalid` do JavaScript quản lý.
- Không tự đóng một `details` đã mở chỉ vì `details` nằm trong form.
- Không tự hoàn tác yêu cầu mạng đã gửi hoặc dữ liệu đã lưu trên máy chủ.
- Không tự khôi phục mọi thay đổi DOM phức tạp, danh sách được tạo động hoặc dữ liệu tải từ API.
- Không làm `disabled` biến mất nếu thuộc tính ấy là cấu hình hiện tại của điều khiển.

### Sự kiện `reset` và thời điểm đọc giá trị

Sự kiện `reset` được phát trong quy trình đặt lại biểu mẫu; handler `reset` thông thường chạy **trước khi thao tác reset mặc định đã hoàn thành**. Nếu đọc giá trị **ngay trong handler**, bạn có thể vẫn thấy giá trị cũ.

Ví dụ lớp quan sát có thể làm:

```js
const form = document.querySelector("#mau-thu");

form.addEventListener("reset", (event) => {
  console.log("Người dùng yêu cầu reset.");
  // Có thể event.preventDefault() nếu thực sự muốn hủy reset.
});
```

Trong một ví dụ hiển thị trạng thái sau reset, mã có thể lên lịch cập nhật ở **lượt tác vụ tiếp theo**:

```js
form.addEventListener("reset", () => {
  setTimeout(() => {
    console.log(new FormData(form).get("ten"));
  }, 0);
});
```

Không cần viết script như vậy để **reset thật**: `button type="reset"` đã có cơ chế native. Phần script chỉ để đọc và cập nhật giao diện bổ sung sau khi trình duyệt xử lý thao tác.

### Có nên đặt nút Reset cạnh nút Submit?

Không phải mọi form đều cần nút Reset. Nó có thể làm người dùng **mất phần dữ liệu đã nhập** nếu bấm nhầm. Với form dài hoặc chứa nội dung khó khôi phục, hãy cân nhắc có cần nút này không và đặt tên rõ nghĩa. Nếu có nút, **“Khôi phục giá trị ban đầu”** có thể mô tả tác dụng chính xác hơn “Xóa” (vì reset không nhất thiết cho ra ô trống).

## 12. Trạng thái hiện tại được gửi trong form

Khi trình duyệt dựng danh sách dữ liệu biểu mẫu để gửi, nó dùng **trạng thái hiện tại thích hợp** của các điều khiển thành công (*successful controls*) theo thuật toán HTML, không đơn giản sao chép mọi content attribute ban đầu.

Ví dụ:

```html
<form id="mau-dang-ky" action="/dang-ky" method="post">
  <label for="ten-dang-ky">Tên</label>
  <input id="ten-dang-ky"
         name="ten"
         value="Lan">

  <label>
    <input id="chon-nhan-tin"
           type="checkbox"
           name="nhan-tin"
           value="co"
           checked>
    Nhận tin
  </label>

  <button type="submit">Đăng ký</button>
</form>
```

Giả sử người dùng đổi tên thành **Mai** và **bỏ chọn** checkbox:

```js
const form = document.querySelector("#mau-dang-ky");
const data = new FormData(form);

console.log(data.get("ten"));          // "Mai"
console.log(data.has("nhan-tin"));     // false
```

Ở đây:

- Trường tên gửi **giá trị hiện tại** “Mai”, không phải mặc định “Lan”.
- Checkbox đã bỏ chọn **không tạo mục `nhan-tin`** trong lần dựng dữ liệu thông thường, dù trong nguồn có `checked`.
- Nếu checkbox được chọn, mục `nhan-tin=co` sẽ được đưa vào danh sách dữ liệu (giả sử điều khiển còn đủ điều kiện).

**Không coi `FormData` là bằng chứng dữ liệu đã được máy chủ lưu.** Nó chỉ mô tả dữ liệu được xây dựng ở trình duyệt tại thời điểm tạo đối tượng. Việc gửi thật còn phụ thuộc phương thức, mạng, endpoint, xác minh phía máy chủ và phản hồi.

### Vì sao `name` quan trọng?

Một input có `id` để nối với label nhưng thiếu `name` thường không đóng góp mục có tên trong dữ liệu form:

```html
<label for="email">Email</label>
<input id="email" type="email">
```

Thêm `name="email"` để gửi giá trị:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

`id` định danh phần tử và kết nối nhãn; `name` đặt tên dữ liệu gửi. Sự phân biệt này độc lập với thuộc tính boolean và trạng thái.

## 13. `disabled`: property trên chính phần tử khác trạng thái bị vô hiệu hóa hiệu dụng

Xét trường hợp **fieldset disabled**:

```html
<form>
  <fieldset id="nhom-tam-khoa" disabled>
    <legend>Thông tin bổ sung</legend>

    <label for="ghi-chu-khoa">Ghi chú</label>
    <input id="ghi-chu-khoa"
           name="ghi-chu"
           value="Nội dung cũ">
  </fieldset>
</form>
```

Trong DOM:

```js
const fieldset = document.querySelector("#nhom-tam-khoa");
const input = document.querySelector("#ghi-chu-khoa");

console.log(fieldset.disabled);              // true
console.log(input.disabled);                 // false
console.log(input.hasAttribute("disabled")); // false
console.log(input.matches(":disabled"));     // true
```

Tại sao có thể như vậy? `input.disabled` phản ánh **thuộc tính riêng trên input**, còn `:disabled` có thể phản ánh trạng thái bị disabled **do ngữ cảnh cha**. Theo quy tắc HTML, điều khiển nằm trong `fieldset disabled` thường bị vô hiệu hóa, **trừ những trường hợp đặc biệt liên quan đến phần tử con của `legend` đầu tiên**.

Vì vậy:

- `input.disabled === false` không chứng minh input có thể tương tác nếu nó thuộc fieldset disabled.
- `input.hasAttribute("disabled") === false` không chứng minh input được gửi dữ liệu.
- `input.matches(":disabled")` giúp quan sát trạng thái disabled theo quy tắc CSS, gồm trường hợp thừa hưởng phù hợp.
- `input.willValidate` giúp quan sát việc điều khiển có là đối tượng tham gia constraint validation ở thời điểm đó không; điều khiển disabled thường không tham gia validation.

### Trạng thái disabled và gửi biểu mẫu

Điều khiển disabled thường **không đóng góp mục dữ liệu** khi gửi form. Đừng xóa `disabled` trên một input con rồi tin rằng nó sẽ được gửi nếu `fieldset` cha vẫn disabled.

### `readonly` khác `disabled`

Với input văn bản:

```html
<label for="ma-tham-chieu">Mã tham chiếu</label>
<input id="ma-tham-chieu"
       name="ma-tham-chieu"
       value="HTML-028"
       readonly>
```

Input `readonly` không cho người dùng chỉnh giá trị theo hành vi tương ứng nhưng thường **vẫn có thể nhận focus** và **vẫn được gửi trong form** nếu đủ điều kiện. `disabled` làm điều khiển không tương tác và bị loại khỏi dữ liệu gửi theo quy tắc.

| Thuộc tính | Có thể chỉnh giá trị? | Có thể focus? | Tham gia dữ liệu gửi? |
| --- | --- | --- | --- |
| `readonly` trên text input phù hợp | Không theo thao tác chỉnh văn bản thông thường | Thường có | Thường có nếu đủ điều kiện |
| `disabled` trên input | Không theo hành vi native | Thường không trong Tab tuần tự | Không |

**Đừng coi `readonly` hoặc `disabled` là kiểm soát quyền bảo mật.** Một người có thể tự tạo request HTTP. Backend vẫn phải xác minh giá trị và quyền.

## 14. `required`: khai báo bắt buộc, trạng thái hợp lệ và ngoại lệ

Ví dụ:

```html
<label for="email">Email liên hệ (bắt buộc)</label>
<input id="email"
       name="email"
       type="email"
       required>
```

Trong trường hợp thông thường:

```js
const email = document.querySelector("#email");

console.log(email.required);       // true
console.log(email.matches(":required")); // true
console.log(email.validity.valueMissing); // true nếu đang rỗng
console.log(email.checkValidity());       // false nếu đang rỗng
```

Ở đây có ít nhất ba lớp khác nhau:

1. **Quy tắc:** `required` yêu cầu người dùng cung cấp giá trị trong ngữ cảnh áp dụng.
2. **Dữ liệu hiện tại:** `email.value` đang là chuỗi nào.
3. **Tính hợp lệ hiện tại:** `email.validity` và `checkValidity()` phản ánh kết quả kiểm tra.

**Có `required` không đồng nghĩa trường luôn sai.** Nếu người dùng nhập một email hợp lệ thì trạng thái kiểm tra có thể trở thành hợp lệ. Ngược lại, nếu không có `required`, trường vẫn có thể sai vì định dạng hoặc ràng buộc khác khi người dùng đã nhập.

### Disabled và validation

Khi một điều khiển bị disabled, nó thường **không tham gia constraint validation**, ngay cả khi có `required`. Điều đó không đồng nghĩa dữ liệu sẽ được máy chủ chấp nhận nếu ai đó gửi request thủ công.

### `aria-required="true"` không thay thế `required`

```html
<!-- aria-required chỉ mô tả yêu cầu, không bật native validation -->
<input type="email" name="email" aria-required="true">
```

Khi dùng input native có hỗ trợ, ưu tiên `required` cho ràng buộc HTML. ARIA không tự thêm hành vi chặn gửi. Đồng thời, máy chủ **luôn xác minh lại** dữ liệu.

## 15. `hidden`, `open`, `inert` và trạng thái không thuộc form

Không phải mọi trạng thái DOM đều là “giá trị nhập” và không phải trạng thái nào cũng trở về ban đầu khi người dùng reset form.

### `details open`

```html
<details id="giai-thich">
  <summary>Giải thích thêm</summary>
  <p>Nội dung hướng dẫn về HTML.</p>
</details>
```

Người dùng có thể mở details bằng cơ chế native. Trong DOM:

```js
const details = document.querySelector("#giai-thich");
console.log(details.open); // true nếu đang mở
```

`open` là boolean attribute phản ánh trạng thái mở của details; `details.open = true` hoặc `false` thay đổi theo cơ chế tương ứng. Tuy nhiên, **form.reset() không tự đặt lại `details.open`** như với giá trị của một input chỉ vì details nằm trong form.

### Dialog: có `open` chưa chắc là modal

```html
<dialog id="xac-nhan">
  <p>Bạn muốn tiếp tục?</p>
  <form method="dialog">
    <button value="huy">Hủy</button>
  </form>
</dialog>
```

```js
const dialog = document.querySelector("#xac-nhan");
dialog.showModal(); // Mở MODAL theo cơ chế trình duyệt.

console.log(dialog.open); // true khi đang mở
```

`dialog.open` phản ánh tình trạng mở, **không đủ để kết luận dialog được mở theo cách modal**. `dialog.show()` cũng mở dialog nhưng không modal; đặt `<dialog open>` trong markup không tự làm nền inert. Hãy dùng API mở phù hợp với mô hình tương tác thật.

### `inert`

```html
<section id="vung-khoa" inert>
  <h2>Khu vực tạm thời không tương tác</h2>
  <button type="button">Tác vụ không khả dụng</button>
</section>
```

`inert` là boolean attribute; các phần tử trong vùng inert không nhận tương tác/focus theo cơ chế thông thường. Nhưng **inert không phải biện pháp kiểm soát quyền**. Nếu cần giữ thông tin đọc được trong môi trường không hỗ trợ cơ chế tương ứng, phải thiết kế trạng thái và thông báo phù hợp.

### `hidden` không phải cách thay thế một checkbox

```html
<section id="bo-sung" hidden>
  <h2>Thông tin bổ sung</h2>
  <p>Chỉ hiển thị khi ứng dụng cho phép.</p>
</section>
```

Script có thể dùng `element.hidden = false` trong trường hợp trạng thái hidden thông thường, hoặc `removeAttribute("hidden")` để bỏ thuộc tính. Nhưng nếu mục tiêu chỉ là một phần giải thích mở/đóng không phụ thuộc JS, hãy cân nhắc `details/summary`. Và đừng lẫn **`hidden`** với **`aria-hidden`**: thuộc tính ARIA chủ yếu ảnh hưởng cây truy cập, không tự thay cơ chế hiển thị hoặc focus.

## 16. `aria-*` và class CSS có thể không đồng bộ với trạng thái thật

Giả sử có một nút mở nội dung bổ sung:

```html
<button type="button"
        id="nut-mo"
        aria-expanded="false"
        aria-controls="noi-dung-phu">
  Xem nội dung bổ sung
</button>
<div id="noi-dung-phu" hidden>
  <p>Ví dụ và giải thích.</p>
</div>
```

`aria-expanded="false"` **không** tự đóng panel. `hidden` **không** tự sửa `aria-expanded` khi script thay đổi nội dung. Tác giả phải cập nhật hai biểu diễn từ cùng trạng thái:

```js
const button = document.querySelector("#nut-mo");
const panel = document.querySelector("#noi-dung-phu");

button.addEventListener("click", () => {
  const nextOpen = panel.hidden;
  panel.hidden = !nextOpen;
  button.setAttribute("aria-expanded", String(nextOpen));
});
```

Tương tự, class CSS:

```html
<button type="button" class="dang-chon">
  Chọn bộ lọc
</button>
```

không tự có nghĩa button đã được nhấn, được chọn hoặc dữ liệu đã thay đổi. Class chỉ hỗ trợ biểu diễn/thiết kế. Khi widget cần trạng thái truy cập được, hãy chọn mẫu HTML/ARIA thích hợp và triển khai hành vi thật.

### Không đưa ARIA “mặc định” và “hiện tại” vào cùng mô hình với checkbox native

Với checkbox native, `checked` content attribute là cấu hình mặc định còn `input.checked` là lựa chọn hiện tại. Trên checkbox này, không nên gắn thêm `aria-checked="false"` trái với trạng thái `checked` thật. ARIA không sửa được lựa chọn của input; nó có thể chỉ làm thông tin công bố cho công nghệ hỗ trợ **mâu thuẫn**.

Với một widget custom có `role="checkbox"`, `aria-checked` mô tả checkedness mà ứng dụng phải cập nhật bằng code. Điều đó khác với HTML boolean attribute `checked` của input native.

## 17. Ví dụ trang HTML hoàn chỉnh: so sánh mặc định và hiện tại

Trang dưới đây có:

- Một ô nhập tên mặc định **Lan**.
- Checkbox **Nhận bản tin** mặc định được chọn.
- Một nhóm radio mặc định chọn **Tự học**.
- Một select mặc định chọn **Cơ bản**.
- Một textarea có nội dung mặc định **Tôi muốn học HTML đúng ngữ nghĩa.**
- Nút **Khôi phục giá trị ban đầu** dùng `type="reset"` native.
- Nút **Gửi đăng ký** dùng `type="submit"`, với endpoint chỉ để minh họa.
- Một bảng trạng thái bổ sung bằng JavaScript để quan sát **default/current**, không thay thế chức năng biểu mẫu gốc.

Lưu toàn bộ thành `index.html` và mở trong trình duyệt. URL `/dang-ky-hoc` là ví dụ: muốn gửi thật, máy chủ phải cung cấp endpoint, xác minh dữ liệu và trả phản hồi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mặc định và trạng thái hiện tại của biểu mẫu</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 56rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    label {
      display: block;
      margin-block: 0.5rem;
    }

    input[type="text"], textarea, select {
      display: block;
      max-width: 100%;
      padding: 0.5rem;
      font: inherit;
    }

    textarea { width: 100%; }

    fieldset {
      margin-block: 1rem;
      border: 1px solid #777;
    }

    button {
      padding: 0.6rem 1rem;
      margin-inline-end: 0.5rem;
      font: inherit;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }

    table {
      border-collapse: collapse;
      width: 100%;
    }

    th, td {
      border: 1px solid #777;
      padding: 0.5rem;
      text-align: left;
      vertical-align: top;
      overflow-wrap: anywhere;
    }
  </style>
</head>
<body>
  <header>
    <h1>Thử nghiệm giá trị mặc định của biểu mẫu</h1>
    <p>
      Hãy đổi giá trị, quan sát trạng thái, rồi bấm
      Khôi phục giá trị ban đầu. Các điều khiển vẫn
      hoạt động nếu JavaScript không tải.
    </p>
  </header>

  <main>
    <form id="mau-hoc" action="/dang-ky-hoc" method="post">
      <label for="ho-ten">Tên người học (bắt buộc)</label>
      <input id="ho-ten"
             type="text"
             name="ho-ten"
             value="Lan"
             required>

      <fieldset>
        <legend>Nhận thông tin</legend>
        <label>
          <input id="nhan-ban-tin"
                 type="checkbox"
                 name="nhan-ban-tin"
                 value="co"
                 checked>
          Nhận bản tin học tập
        </label>
      </fieldset>

      <fieldset>
        <legend>Hình thức học (bắt buộc)</legend>
        <label>
          <input id="tu-hoc" type="radio"
                 name="hinh-thuc"
                 value="tu-hoc"
                 checked required>
          Tự học
        </label>
        <label>
          <input id="co-huong-dan" type="radio"
                 name="hinh-thuc"
                 value="co-huong-dan">
          Có người hướng dẫn
        </label>
      </fieldset>

      <label for="cap-do">Cấp độ</label>
      <select id="cap-do" name="cap-do">
        <option value="co-ban" selected>Cơ bản</option>
        <option value="nang-cao">Nâng cao</option>
      </select>

      <label for="ghi-chu">Ghi chú học tập</label>
      <textarea id="ghi-chu" name="ghi-chu"
                rows="4">Tôi muốn học HTML đúng ngữ nghĩa.</textarea>

      <p>
        <button type="reset">
          Khôi phục giá trị ban đầu
        </button>
        <button type="submit">
          Gửi đăng ký
        </button>
      </p>
    </form>

    <section aria-labelledby="tieu-de-quan-sat">
      <h2 id="tieu-de-quan-sat">Quan sát bằng JavaScript</h2>
      <p>
        Bảng sau là phần bổ sung. Nếu JavaScript không chạy,
        biểu mẫu phía trên vẫn có thể nhập và reset.
      </p>
      <table>
        <caption>Giá trị mặc định và hiện tại</caption>
        <thead>
          <tr>
            <th scope="col">Điều khiển</th>
            <th scope="col">Mặc định</th>
            <th scope="col">Hiện tại</th>
          </tr>
        </thead>
        <tbody id="bang-quan-sat">
          <tr>
            <td colspan="3">
              Chưa bật quan sát JavaScript.
              Hãy dùng điều khiển gốc để thử.
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>

  <script type="module">
    const form = document.querySelector("#mau-hoc");
    const nameInput = document.querySelector("#ho-ten");
    const news = document.querySelector("#nhan-ban-tin");
    const selfStudy = document.querySelector("#tu-hoc");
    const level = document.querySelector("#cap-do");
    const note = document.querySelector("#ghi-chu");
    const tableBody = document.querySelector("#bang-quan-sat");

    function addRow(label, initial, current) {
      const row = document.createElement("tr");
      for (const value of [label, initial, current]) {
        const cell = document.createElement("td");
        cell.textContent = String(value);
        row.append(cell);
      }
      tableBody.append(row);
    }

    function render() {
      tableBody.replaceChildren();
      addRow("Tên người học", nameInput.defaultValue, nameInput.value);
      addRow("Nhận bản tin", news.defaultChecked, news.checked);
      addRow("Tự học", selfStudy.defaultChecked, selfStudy.checked);
      addRow(
        "Cấp độ",
        Array.from(level.options)
          .filter((item) => item.defaultSelected)
          .map((item) => item.value)
          .join(", ") || "(không khai báo)",
        level.value
      );
      addRow("Ghi chú", note.defaultValue, note.value);
    }

    form.addEventListener("input", render);
    form.addEventListener("change", render);
    form.addEventListener("reset", () => {
      // Sự kiện reset chạy trước thao tác reset mặc định.
      setTimeout(render, 0);
    });
    render();
  </script>
</body>
</html>
```

### Dự đoán các bước kiểm tra

1. **Mới mở trang:** bảng cho biết tên `Lan / Lan`, checkbox `true / true`, radio Tự học `true / true`, cấp độ `co-ban / co-ban` và ghi chú có hai cột giống nhau.
2. **Đổi tên thành Mai:** ô tên hiện tại đổi thành `Mai`, còn mặc định vẫn là `Lan`.
3. **Bỏ chọn Nhận bản tin:** mặc định vẫn `true`, hiện tại `false`.
4. **Chọn Có người hướng dẫn:** radio Tự học có mặc định `true` nhưng hiện tại `false`.
5. **Chọn Nâng cao:** select hiện tại là `nang-cao`, còn option được đánh dấu `selected` mặc định vẫn `co-ban`.
6. **Nhập ghi chú mới:** `note.value` khác `note.defaultValue`.
7. **Bấm Khôi phục giá trị ban đầu:** các trạng thái của điều khiển được đặt lại theo cấu hình mặc định; bảng cập nhật sau khi reset native hoàn tất.
8. **Tắt JavaScript và tải lại:** biểu mẫu vẫn có nhãn, điều khiển radio/checkbox/select/textarea và nút reset; bảng quan sát giữ nội dung dự phòng.

### Vì sao mã không dùng `innerHTML` để hiển thị dữ liệu?

Tên và ghi chú trong form là dữ liệu có thể do người dùng nhập. Ví dụ dùng `document.createElement()` và `textContent` để hiển thị dữ liệu **như chữ thuần**, không biến chuỗi nhập thành markup có thể thực thi.

### Đây không phải ứng dụng đã lưu dữ liệu

Nút Gửi chỉ tạo yêu cầu tới URL minh họa; cần máy chủ nhận và kiểm tra. **Không kết luận dữ liệu đã được lưu chỉ vì bảng hiển thị trạng thái hiện tại hoặc vì người dùng bấm Gửi.** Việc xem trạng thái DOM khác với xử lý nghiệp vụ tại server.

## 18. Thử trạng thái qua DevTools và CSS selector

Khi đã mở trang ví dụ, dùng Console:

```js
const box = document.querySelector("#nhan-ban-tin");

({
  attributePresent: box.hasAttribute("checked"),
  attributeValue: box.getAttribute("checked"),
  defaultChecked: box.defaultChecked,
  checked: box.checked,
  selectorAttribute: box.matches("[checked]"),
  selectorCurrentState: box.matches(":checked")
});
```

Bỏ chọn checkbox bằng chuột hoặc bàn phím rồi chạy lại. Hãy tự quan sát những giá trị nào **thay đổi**, những giá trị nào **giữ nguyên**.

### So sánh selected trong select

```js
const select = document.querySelector("#cap-do");
const first = select.options[0];
const second = select.options[1];

console.table([
  {
    value: first.value,
    defaultSelected: first.defaultSelected,
    selected: first.selected
  },
  {
    value: second.value,
    defaultSelected: second.defaultSelected,
    selected: second.selected
  }
]);

console.log(select.value, select.selectedIndex);
```

Chọn Nâng cao và chạy lại. Thuộc tính `selected` nguồn của option Cơ bản có thể **giữ nguyên** trong khi property `selected` hiện tại thay đổi.

### Thay thuộc tính trực tiếp trong Console

```js
const input = document.querySelector("#ho-ten");

input.value = "Mai";
console.log(input.value, input.defaultValue);

input.defaultValue = "Hà";
console.log(input.value, input.defaultValue);

document.querySelector("#mau-hoc").reset();
console.log(input.value, input.defaultValue);
```

Sau khi đặt hiện tại thành “Mai” và mặc định thành “Hà”, reset đưa giá trị hiện tại về mặc định mới “Hà”. Đây là ví dụ cho thấy **reset dùng cấu hình mặc định hiện đang có trong DOM**, không luôn là những byte ban đầu trong file HTML.

### Cẩn thận với việc xem “DOM source” sau tương tác

Tab Elements có thể vẫn hiện `checked` hoặc `value="Lan"` vì đó là **content attribute**. Giá trị đang nhập có thể nằm trong **property của điều khiển**, không được phản ánh bằng sự thay đổi của chuỗi markup trong Elements.

Vì vậy, khi debug giá trị form, hãy kiểm tra `input.value`, `input.checked`, `select.value` hoặc `new FormData(form)` thay vì chỉ nhìn thuộc tính nguồn.

## 19. Các lỗi điển hình và cách khắc phục

| Lỗi | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| `disabled="false"` nhưng tưởng nút bật | Boolean attribute có mặt vẫn bật. | Bỏ `disabled` hoặc gán `button.disabled = false`. |
| `required="0"` nhưng tưởng tùy chọn | `required` vẫn có mặt. | Bỏ hẳn `required` nếu không bắt buộc. |
| `multiple="false"` trên file input | Boolean attribute vẫn bật. | Bỏ `multiple` nếu chỉ chọn một file. |
| `Boolean(getAttribute("checked"))` | Chuỗi rỗng của thuộc tính bị ép thành false. | Dùng `hasAttribute()` hoặc property phù hợp. |
| Dùng `hasAttribute("checked")` để kiểm tra checkbox đang chọn | Chỉ kiểm tra mặc định, không phản ánh thao tác. | Dùng `input.checked` hoặc `:checked`. |
| Dùng selector `[checked]` để tô checkbox hiện được chọn | Selector đọc content attribute. | Dùng `:checked` khi cần trạng thái hiện tại. |
| Dùng `input.getAttribute("value")` để đọc chữ người dùng vừa nhập | Giá trị mặc định có thể không đổi. | Dùng `input.value`. |
| Gán `input.value="..."` rồi nghĩ mặc định đã đổi | Property hiện tại không nhất thiết sửa content attribute. | Chọn `defaultValue` nếu muốn đổi mặc định. |
| Dùng `textarea value="..."` để khai báo nội dung ban đầu | Textarea lấy mặc định từ nội dung giữa hai thẻ. | Đặt văn bản trong textarea hoặc `defaultValue`. |
| Dùng `option.hasAttribute("selected")` để đọc lựa chọn hiện tại | Thuộc tính mô tả mặc định, có thể khác hiện tại. | Dùng `option.selected` / `select.value`. |
| Nghĩ `reset()` luôn làm mọi trường rỗng | Reset phục hồi mặc định, không phải xóa dữ liệu tùy ý. | Kiểm tra `defaultValue` / `defaultChecked` / `defaultSelected`. |
| Nghĩ reset cũng xóa mọi lỗi ARIA/class JS | Reset không tự quản lý toàn bộ trạng thái ứng dụng. | Đồng bộ trạng thái bổ sung trong luồng reset khi cần. |
| Input trong `fieldset disabled` có `input.disabled === false` nên tưởng được dùng | Property phản ánh attr riêng, nhưng có disabled thừa hưởng. | Kiểm tra `:disabled`, fieldset cha và hành vi thực. |
| Gắn `aria-disabled="true"` và nghĩ nút native đã bị khóa | ARIA không tự vô hiệu hóa sự kiện. | Dùng `disabled` native khi phù hợp. |
| Gắn `aria-checked="true"` lên checkbox đang bỏ chọn | ARIA có thể mâu thuẫn trạng thái thật. | Ưu tiên `checked` native, tránh ARIA dư thừa. |
| Cho rằng `dialog.open === true` chứng minh modal | Dialog không modal cũng open. | Xem cách mở `showModal()`/`show()` và thử tương tác nền. |
| Dùng `hidden="false"` để hiện vùng | `hidden` không được tắt bằng chuỗi `"false"`. | Bỏ thuộc tính hoặc dùng cơ chế DOM phù hợp. |
| Coi disabled/readonly client là bảo mật | Request có thể bị tạo thủ công. | Backend kiểm tra quyền và dữ liệu. |

## 20. Kiểm thử khi tài nguyên tải chậm hoặc lỗi

Chủ đề trạng thái DOM rất quan trọng khi trang **không tải mọi thứ cùng lúc**:

1. **HTML đến trước script:** `checked`, `selected` và `value` ban đầu cần có nghĩa với người dùng ngay, không đợi JavaScript dựng lại biểu mẫu.
2. **Người dùng nhập trước khi script chạy:** đừng gọi mã khởi tạo làm mất nội dung người dùng vừa nhập bằng cách gán `input.value = input.defaultValue` một cách vô điều kiện.
3. **CSS không tải:** phần tử native vẫn có nhãn, checkedness và thao tác bàn phím; tránh dựa vào class để diễn đạt duy nhất trường bắt buộc.
4. **JavaScript lỗi:** nút submit/reset native vẫn dùng được nếu form và endpoint được thiết kế đầy đủ; đoạn quan sát hoặc thông báo phụ có thể không hoạt động nhưng không nên làm mất chức năng cốt lõi.
5. **Yêu cầu mạng thất bại:** giá trị hiện tại có thể vẫn còn trong DOM. Không tự gọi reset sau khi bấm Gửi khi chưa có xác nhận thành công.
6. **Trả form sau lỗi máy chủ:** máy chủ phải xuất lại các giá trị được phép giữ theo chính sách, bằng markup được escape đúng, và hiển thị thông báo lỗi. Không sao chép dữ liệu nhạy cảm hoặc cố điền lại file input bằng đường dẫn cũ.
7. **Định dạng khác nhau:** thử checkbox, radio, select, textarea trong các trình duyệt và thiết bị mục tiêu; hành vi giao diện nhìn thấy khác nhau nhưng nguyên tắc default/current vẫn cần rõ.
8. **Trình đọc màn hình:** tên nhãn, thông báo bắt buộc, lỗi và trạng thái checked/selected có được công bố đúng theo điều khiển native không?

### Không nên tự “đồng bộ lại mặc định” sau khi script tải

Mã sau có nguy cơ xóa việc người dùng vừa nhập khi script đến muộn:

```js
// Tránh gọi trong phần khởi tạo một cách vô điều kiện.
for (const input of document.querySelectorAll("input[type=text]")) {
  input.value = input.defaultValue;
}
```

Trình duyệt và HTML native đã khởi tạo giá trị mặc định. Nếu JavaScript chỉ bổ sung chức năng, nó nên **đọc trạng thái hiện tại** và tránh ghi đè trừ khi người dùng hoặc nghiệp vụ yêu cầu rõ.

## 21. Bài tập thực hành

### Bài 1: Boolean attribute có thực sự false?

Cho:

```html
<input id="a" required="false">
<button id="b" disabled="0">Gửi</button>
<input id="c" type="file" multiple="no">
```

Hãy dự đoán `a.required`, `b.disabled` và `c.multiple`. Sửa markup để cả ba tính năng này đều **tắt**.

### Bài 2: `getAttribute()` và `hasAttribute()`

Cho:

```html
<button id="nut" disabled>Lưu</button>
```

Dự đoán kết quả:

```js
const nut = document.querySelector("#nut");
console.log(nut.hasAttribute("disabled"));
console.log(nut.getAttribute("disabled"));
console.log(Boolean(nut.getAttribute("disabled")));
console.log(nut.disabled);
```

Giải thích tại sao không nên dùng `Boolean(getAttribute(...))` để kiểm tra boolean attribute.

### Bài 3: Checkbox mặc định và hiện tại

Cho:

```html
<label>
  <input id="nhan" type="checkbox" checked>
  Nhận bản tin
</label>
```

Người dùng bỏ chọn. Hãy dự đoán:

1. `document.querySelector("#nhan").defaultChecked`.
2. `document.querySelector("#nhan").checked`.
3. `document.querySelector("#nhan").matches("[checked]")`.
4. `document.querySelector("#nhan").matches(":checked")`.

Sau khi form chứa nó được reset, trạng thái hiện tại trở thành gì?

### Bài 4: `value` và `defaultValue`

Input được viết:

```html
<input id="ten" name="ten" value="Lan">
```

Người dùng thay bằng “Mai”. Sau đó script gọi `input.defaultValue = "Hà"`. Hãy giải thích `value`, `defaultValue` và `getAttribute("value")` có thể là gì trước và sau khi reset. Vì sao không nên dùng giá trị nguồn để ghi đè nội dung đang nhập khi JS tải chậm?

### Bài 5: Textarea và select

Cho:

```html
<textarea id="ghi-chu">Mặc định A</textarea>
<select id="loai">
  <option value="a" selected>Loại A</option>
  <option value="b">Loại B</option>
</select>
```

Người dùng sửa textarea thành “Mới” và chọn Loại B. Hãy nêu `textarea.defaultValue` / `textarea.value`, `option[0].defaultSelected` / `option[0].selected` và `select.value`.

### Bài 6: Selector CSS nào phản ánh hiện tại?

Vì sao `input[checked]` không thích hợp để style checkbox **đang** được chọn sau tương tác? Hãy viết selector đúng và giải thích điểm tương tự giữa `input:disabled` với `input[disabled]` khi input nằm trong `fieldset disabled`.

### Bài 7: Reset có xóa lỗi JavaScript không?

Một form có input `value="Lan"`, checkbox `checked`, `button type="reset"` và một `div class="error" aria-live="polite"` do JavaScript bổ sung. Sau khi người dùng thay đổi giá trị và xuất hiện lỗi, họ bấm Reset.

Hỏi: những giá trị native nào quay về mặc định, trạng thái nào **không tự xóa**, và cần làm gì để thông báo lỗi không còn mâu thuẫn với form?

### Bài 8: Disabled do fieldset

Cho:

```html
<fieldset disabled>
  <legend>Thông tin</legend>
  <input id="ma" name="ma" value="A-01">
</fieldset>
```

Hãy dự đoán `input.disabled`, `input.hasAttribute("disabled")`, `input.matches(":disabled")` và sự tham gia dữ liệu form trong tình huống thông thường. Nêu lý do không dùng hai phép kiểm tra đầu để kết luận điều khiển hoạt động.

### Bài 9: `aria-expanded`, `hidden` và `open`

Một nút có `aria-expanded="true"` nhưng panel điều khiển vẫn có `hidden`. Đây có phải trạng thái nhất quán? Nếu `dialog.open === true`, bạn có thể khẳng định đó là modal không? Viết nguyên tắc sửa và kiểm thử bằng bàn phím.

### Bài 10: Quan sát dữ liệu form

Form có input text `value="Lan"` và checkbox `checked value="co"`. Người dùng nhập “Mai” và bỏ chọn checkbox. Hãy dùng `new FormData(form)` để lấy giá trị đang gửi. So sánh với `getAttribute("value")` và `hasAttribute("checked")`.

### Bài 11: Thiết kế nâng cấp không phá dữ liệu

Hãy viết một biểu mẫu có nhãn, một input text với mặc định, một checkbox mặc định chọn, nút Reset và nút Submit. Giải thích những gì vẫn hoạt động khi JavaScript bị tắt, và đề xuất một đoạn script **chỉ đọc** giá trị hiện tại để hiển thị trạng thái mà không ghi đè dữ liệu người dùng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Cả ba đều bật vì thuộc tính xuất hiện, bất kể chuỗi `"false"`, `"0"`, `"no"`. Bỏ các thuộc tính:

```html
<input id="a">
<button id="b">Gửi</button>
<input id="c" type="file">
```

**Bài 2:** Theo thứ tự: `true`, `""`, `false`, `true`. `getAttribute` trả chuỗi rỗng khi thuộc tính hiện diện không có giá trị; ép boolean của chuỗi rỗng là false, nên phải dùng `hasAttribute` hoặc `disabled` property.

**Bài 3:** Sau bỏ chọn: `defaultChecked=true`, `checked=false`, `matches("[checked]")=true`, `matches(":checked")=false`. Sau reset, `checked` quay về `true` theo cấu hình mặc định.

**Bài 4:** Sau người dùng nhập “Mai”, `value="Mai"`, `defaultValue="Lan"`, `getAttribute("value")="Lan"`. Sau script đổi mặc định thành “Hà” khi trạng thái đã dirty, `value` có thể vẫn “Mai”, còn `defaultValue` và content attribute thành “Hà”. Sau reset, `value` trở về “Hà”. Script đến muộn không nên tự ghi đè nội dung người dùng.

**Bài 5:** Textarea có `defaultValue="Mặc định A"`, `value="Mới"`. Option A có `defaultSelected=true` nhưng `selected=false`; `select.value="b"`.

**Bài 6:** `[checked]` so sự hiện diện của content attribute mặc định, không phải trạng thái tương tác. Dùng `input:checked`. Input trong fieldset disabled có thể khớp `:disabled` mà không có `[disabled]` trên chính nó.

**Bài 7:** Giá trị input và checkedness trở về cấu hình mặc định; class `error`, vùng thông báo và các trạng thái ARIA do JS tạo **không tự biến mất**. Cần tái kiểm tra hoặc dọn trạng thái bổ sung sau reset native và tránh thông báo lỗi cũ.

**Bài 8:** Trong tình huống minh họa, `input.disabled=false`, `hasAttribute("disabled")=false` nhưng `matches(":disabled")=true` do fieldset; input disabled hiệu dụng không gửi dữ liệu thông thường. Ngoại lệ liên quan descendant của `legend` đầu tiên cần được xem khi cấu trúc khác.

**Bài 9:** Không nhất quán: ARIA báo mở nhưng panel hidden. Khi cập nhật, đồng bộ trạng thái hiển thị và `aria-expanded`. `dialog.open=true` không đủ chứng minh modal vì `show()` cũng tạo open; phải xét cách mở và kiểm tra nền/focus.

**Bài 10:** Ví dụ:

```js
const form = document.querySelector("form");
const data = new FormData(form);
console.log(data.get("ten"));      // "Mai"
console.log(data.has("nhan-tin")); // false
```

Điều này đúng khi các điều khiển có `name` như đề mô tả, còn đủ điều kiện và checkbox đã bị bỏ chọn. Content attribute vẫn có thể ghi `value="Lan"` và `checked`.

**Bài 11:** Ví dụ:

```html
<form action="/luu" method="post">
  <label for="ten">Tên</label>
  <input id="ten" name="ten" value="Lan">
  <label>
    <input id="nhan" name="nhan" type="checkbox" checked>
    Nhận tin
  </label>
  <button type="reset">Khôi phục giá trị ban đầu</button>
  <button type="submit">Gửi</button>
</form>
```

HTML native giữ được nhập, chọn, reset và gửi yêu cầu (nếu backend tồn tại) khi không có script. Đoạn quan sát có thể đọc `document.querySelector("#ten").value` và `document.querySelector("#nhan").checked`, rồi gán chúng bằng `textContent` vào vùng trạng thái, **không gán ngược `value` hay `checked` trong quá trình khởi tạo**.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Common microsyntaxes, Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes): cách boolean content attribute biểu diễn bật/tắt.
- [WHATWG HTML Living Standard — Input element](https://html.spec.whatwg.org/multipage/input.html): checkedness, value, default/dirty flags và các loại input.
- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): trường, giá trị, reset, validation và dữ liệu gửi.
- [MDN — HTML attribute reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes): phân biệt các nhóm thuộc tính HTML.
- [MDN — Element.hasAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasAttribute): kiểm tra sự có mặt của content attribute.
- [MDN — Element.toggleAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/toggleAttribute): thêm/xóa thuộc tính theo giá trị boolean JavaScript.
- [MDN — HTMLInputElement.checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked): checkedness hiện tại khác content attribute checked.
- [MDN — HTMLInputElement.defaultChecked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultChecked): trạng thái checked mặc định.
- [MDN — HTMLInputElement.defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultValue): giá trị mặc định của input.
- [MDN — HTMLOptionElement.defaultSelected](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/defaultSelected): lựa chọn mặc định của option.
- [MDN — HTMLFormElement.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset): thuật toán reset và các giới hạn.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, ràng buộc và thông báo lỗi cho biểu mẫu dễ tiếp cận.

## Ghi nhớ

- **Boolean HTML attribute: có mặt là bật, vắng mặt là tắt.** Các chuỗi `"false"`, `"0"` không tắt `disabled`, `required` hoặc `checked`.
- **Không dùng `Boolean(getAttribute(...))` để kiểm tra thuộc tính boolean** vì chuỗi rỗng là falsy. Dùng `hasAttribute()` hoặc property phản ánh thích hợp.
- **Mặc định khác hiện tại:** `defaultChecked` so với `checked`, `defaultValue` so với `value`, `defaultSelected` so với `selected`.
- **CSS `[checked]` phản ánh content attribute, `:checked` phản ánh trạng thái đang chọn.** `:disabled` còn có thể phản ánh disabled do fieldset cha.
- **`form.reset()` phục hồi các giá trị mặc định native**, không tự hoàn tác mọi class, ARIA, trạng thái ứng dụng hay dữ liệu đã lưu trên máy chủ.
- **`hidden` và `aria-*` không phải boolean attribute đơn giản theo cùng quy tắc**; `aria-expanded="false"` thực sự là trạng thái đóng.
- **Dùng giá trị hiện tại** khi hiển thị/kiểm tra dữ liệu người dùng đang nhập và để form gửi theo cơ chế native; máy chủ phải xác minh lại.
- **HTML ngữ nghĩa là nền tảng:** nhãn, input, radio, checkbox, select, textarea, reset và submit hoạt động được trước khi script nâng cấp.

Trong **WEB_HTML**, phân biệt được **content attribute, default state và current state** giúp bạn tránh nhiều lỗi biểu mẫu tưởng như ngẫu nhiên. Một ứng dụng tốt tôn trọng lựa chọn hiện tại của người dùng, dùng thuộc tính mặc định đúng ý nghĩa, chỉ cập nhật giao diện bổ sung từ trạng thái thật và không làm mất nội dung hay chức năng cốt lõi khi CSS, JavaScript hoặc mạng hoạt động không thuận lợi.
