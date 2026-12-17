# Thuộc tính HTML và property của đối tượng DOM

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **thuộc tính HTML** (*content attribute*) nằm trong phần tử và **property của đối tượng DOM** (*IDL attribute / JavaScript property*) mà trình duyệt cung cấp.
- Giải thích cách trình duyệt phân tích HTML thành **Document Object Model (DOM)**, gắn các content attribute ban đầu và tạo **trạng thái đang hoạt động** của điều khiển biểu mẫu.
- Dùng `getAttribute()`, `hasAttribute()`, `setAttribute()`, `removeAttribute()`, `toggleAttribute()` một cách an toàn; hiểu khác biệt giữa **thiếu thuộc tính** và **thuộc tính có chuỗi rỗng**.
- Nhận biết thuộc tính DOM **phản chiếu** (*reflect*) content attribute như `id`, `className`, `htmlFor`, `disabled`, `href`; phân biệt giá trị gốc và giá trị đã được chuẩn hóa/chuyển kiểu.
- Giải thích các trường hợp **không phản chiếu một-một**, đặc biệt `input.value` so với `input.defaultValue`, `input.checked` so với `input.defaultChecked`, trạng thái `selected` của option và dữ liệu `textarea`.
- Dùng `classList`, `dataset` và `style` khi phù hợp; không nhầm chuỗi `"false"` trong `data-*` với boolean `false`.
- Đọc dữ liệu biểu mẫu **đang được người dùng chỉnh sửa** bằng các property và `FormData` thay vì dựa vào thuộc tính khởi tạo.
- Hiểu vì sao **View Source**, **Elements/DOM**, **giá trị nhập thực**, **computed style** và **Accessibility Tree** có thể cung cấp những góc nhìn khác nhau của cùng một trang.
- Thiết kế HTML ngữ nghĩa có nhãn, biểu mẫu và liên kết vẫn sử dụng được khi JavaScript hoặc CSS tải chậm/bị lỗi; chỉ dùng DOM scripting để **tăng cường lũy tiến**.
- Nhận diện lỗi phổ biến về boolean attribute, URL tương đối, DOM state, sự kiện `input`/`change`, thay `innerHTML` không an toàn và thay DOM làm mất dữ liệu/focus.

Bài thuộc chương **DOM và trạng thái tài liệu** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện; đồng thời hiểu cách browser phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Bài này tập trung vào câu hỏi: **khi nhìn thấy một thuộc tính trong HTML, bạn đã biết chắc trạng thái thật của phần tử trong trình duyệt chưa?**

> **Ý chính:** *Content attribute* thường là dữ liệu khai báo ban đầu trong markup; *DOM property* là giao diện lập trình tới đối tượng đang sống trong trình duyệt. Một số property **phản chiếu** content attribute; một số property giữ **trạng thái hiện tại riêng**, đặc biệt ở form. Đừng dùng hai khái niệm thay thế cho nhau.

## 1. HTML trong nguồn và đối tượng DOM đang sống

Xét trang HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ thuộc tính</title>
  </head>
  <body>
    <main>
      <h1 id="page-title" class="heading">Đăng ký</h1>

      <form action="/dang-ky" method="post">
        <label for="full-name">Họ và tên</label>
        <input
          id="full-name"
          name="full_name"
          type="text"
          value="Lê An"
          required>

        <button type="submit">Gửi đăng ký</button>
      </form>
    </main>
  </body>
</html>
~~~

Khi trình duyệt nhận HTML, nó phân tích và tạo một cây DOM:

~~~text
Document
└── html[lang="vi"]
    ├── head
    │   ├── meta[charset="utf-8"]
    │   └── title
    └── body
        └── main
            ├── h1#page-title.heading
            └── form
                ├── label[for="full-name"]
                ├── input#full-name
                └── button[type="submit"]
~~~

Bên trong DOM, `<input>` không chỉ là chuỗi `<input ...>`. Nó là một đối tượng `HTMLInputElement` có cả:

- **Các content attribute** trong danh sách thuộc tính của element: `id`, `name`, `type`, `value`, `required`.
- **Các property được chuẩn hóa và cung cấp bởi DOM API**: `id`, `name`, `type`, `value`, `defaultValue`, `required`, `validity`, `form`, `labels`, `files`, v.v.
- **Trạng thái có thể thay đổi trong khi người dùng thao tác**: nội dung trường nhập hiện tại, trạng thái focus, tình trạng valid/invalid, selection và các giá trị không nhất thiết được ghi trở lại content attribute.
- **Các hành vi/phương thức**: `focus()`, `checkValidity()`, `setCustomValidity()`, `setAttribute()`, `getAttribute()`, v.v.

### 1.1. Hai cách đọc cùng một phần tử

~~~js
const input = document.getElementById("full-name");

console.log(input.getAttribute("value")); // "Lê An"
console.log(input.value);                 // "Lê An" ban đầu
~~~

Ở thời điểm ngay sau khi HTML đã được parser xử lý và trước khi người dùng sửa, cả hai có thể giống nhau. Nhưng đó **không phải bằng chứng hai API là một**.

Sau khi người dùng gõ “Lê Bình”:

~~~js
const input = document.getElementById("full-name");

console.log(input.getAttribute("value")); // thường vẫn "Lê An"
console.log(input.value);                 // "Lê Bình"
~~~

Content attribute `value` thường đại diện cho **giá trị mặc định**, còn property `value` đại diện cho **giá trị hiện tại** của input kiểu văn bản. Chi tiết này là nguyên nhân của nhiều lỗi khi lấy dữ liệu form.

### 1.2. HTML source không phải ảnh chụp trạng thái sống

Có ít nhất bốn góc nhìn:

| Góc nhìn | Nó cho thấy gì? | Có phản ánh mọi thao tác của người dùng không? |
| --- | --- | --- |
| **View Page Source** | Phản hồi HTML nguồn ban đầu đã tải. | Không; JS/thao tác sau đó thường không sửa response gốc. |
| **DevTools → Elements** | Cây DOM và content attribute **hiện tại**. | Một số thuộc tính sẽ đổi; **trạng thái property riêng** có thể không xuất hiện trong markup. |
| **Console: `element.value`/`checked`** | Trạng thái hiện tại của input/checkbox. | Thường là cách đúng để đọc trạng thái sống của control. |
| **Accessibility Tree** | Role, name, description, value, state theo mô hình truy cập. | Dùng để kiểm tra người dùng công nghệ hỗ trợ nhận thông tin gì. |

**Không suy luận** “Elements chưa đổi `value="Lê An"` nên dữ liệu người dùng nhập sẽ là Lê An”. Khi submit, trình duyệt dùng **trạng thái hiện tại** và thuật toán tạo form data, không chỉ sao chép chuỗi thuộc tính nguồn.

## 2. Content attribute: chuỗi trong markup và API thao tác

Một content attribute nằm trên phần tử HTML:

~~~html
<a id="lesson-link" href="/bai-hoc" title="Mở bài học">
  Đọc bài HTML
</a>
~~~

### 2.1. Đọc bằng `getAttribute()` và kiểm tra có mặt bằng `hasAttribute()`

~~~js
const link = document.getElementById("lesson-link");

console.log(link.getAttribute("href"));  // "/bai-hoc"
console.log(link.getAttribute("title")); // "Mở bài học"
console.log(link.hasAttribute("href"));  // true

console.log(link.getAttribute("target")); // null, nếu không khai báo
console.log(link.hasAttribute("target")); // false
~~~

`getAttribute()` trả **chuỗi** khi thuộc tính tồn tại, hoặc `null` khi không có thuộc tính. Không phải mọi thuộc tính vắng mặt đều được biến thành chuỗi rỗng.

Phân biệt:

~~~html
<button id="btn-a" type="button" title="">Nút A</button>
<button id="btn-b" type="button">Nút B</button>
~~~

~~~js
const a = document.getElementById("btn-a");
const b = document.getElementById("btn-b");

console.log(a.getAttribute("title")); // ""
console.log(b.getAttribute("title")); // null

console.log(a.hasAttribute("title")); // true
console.log(b.hasAttribute("title")); // false
~~~

**Chuỗi rỗng khác vắng mặt.** Khi cần kiểm tra sự hiện diện của boolean attribute, `hasAttribute()` phù hợp hơn so sánh với một chuỗi giả định.

### 2.2. Ghi, xóa và đảo sự hiện diện

~~~js
const link = document.getElementById("lesson-link");

link.setAttribute("title", "Mở nội dung HTML");
console.log(link.getAttribute("title")); // "Mở nội dung HTML"

link.removeAttribute("title");
console.log(link.hasAttribute("title")); // false
~~~

`setAttribute(name, value)` **đặt content attribute**. Với phần tử HTML trong tài liệu HTML, tên thuộc tính ASCII thường được chuẩn hóa chữ thường theo quy tắc của DOM. Điều này **không có nghĩa** tên và namespace thuộc tính của SVG/XML tuân theo cùng quy tắc về chữ hoa/chữ thường.

`toggleAttribute()` là một cách đổi **sự hiện diện**:

~~~js
const button = document.getElementById("btn-a");

button.toggleAttribute("disabled");       // bật/tắt sự có mặt
button.toggleAttribute("disabled", true); // bảo đảm có thuộc tính
button.toggleAttribute("disabled", false);// bảo đảm bỏ thuộc tính
~~~

Tránh thao tác `toggleAttribute("disabled")` trong logic nghiệp vụ khi bạn không biết trạng thái trước đó; nếu một điều kiện là “đang gửi”, hãy dùng `button.disabled = isSubmitting` để đặt trạng thái **rõ ràng**.

### 2.3. Thuộc tính không phải một tập biến JavaScript độc lập

~~~html
<div id="article-card" data-order="12" data-featured="false">
  Bài học
</div>
~~~

Tất cả content attribute đọc bằng `getAttribute()` là **chuỗi**:

~~~js
const card = document.getElementById("article-card");

console.log(card.getAttribute("data-order"));    // "12"
console.log(card.getAttribute("data-featured")); // "false"
~~~

Không vì giá trị nhìn giống số/boolean mà `getAttribute()` tự trả number hoặc boolean. Nếu cần số, hãy parse và **kiểm tra hợp lệ** trước khi dùng; nếu cần boolean, hãy định nghĩa quy tắc biểu diễn rõ.

## 3. DOM property và cơ chế reflection

Một **DOM property** là thành viên của đối tượng JavaScript đại diện cho phần tử. Trong tài liệu chuẩn, nhiều property có tên là **IDL attribute**, được khai báo bằng Web IDL.

**Reflection** là cơ chế một property đọc/ghi một content attribute tương ứng, nhưng **cách phản chiếu có thể biến đổi giá trị** tùy loại dữ liệu.

### 3.1. Các ví dụ phản chiếu gần như trực tiếp

~~~html
<p id="topic" title="Mẹo HTML">Nội dung</p>
~~~

~~~js
const p = document.getElementById("topic");

console.log(p.id);                     // "topic"
console.log(p.getAttribute("id"));     // "topic"

p.id = "new-topic";

console.log(p.getAttribute("id"));     // "new-topic"

p.setAttribute("title", "Ghi chú");
console.log(p.title);                  // "Ghi chú"
~~~

Các property `id`, `title` thông thường phản chiếu content attribute cùng tên. Thay từ property có thể cập nhật attribute; thay từ attribute có thể làm getter property phản ánh giá trị mới.

**Nhưng không áp dụng kết luận này cho tất cả property**: `input.value` là phản ví dụ quan trọng, sẽ phân tích ở mục 5.

### 3.2. Một số tên property khác tên content attribute

| HTML content attribute | DOM property | Ví dụ |
| --- | --- | --- |
| `class` | `element.className` | `<div class="card">` → `div.className` là chuỗi `"card"` trên HTML element. |
| `for` của `<label>` | `label.htmlFor` | `<label for="email">` → `label.htmlFor === "email"`. |
| `tabindex` | `element.tabIndex` | Giá trị được chuyển/chuẩn hóa theo quy tắc, không đơn thuần là chuỗi. |
| `readonly` của input | `input.readOnly` | Boolean property; chữ hoa `O` trong tên JS. |
| `maxlength` của input | `input.maxLength` | Số nguyên, phản chiếu thuộc tính chuỗi theo quy tắc. |
| `accept-charset` của form | `form.acceptCharset` | Tên JS dạng camelCase. |
| `data-user-id` | `element.dataset.userId` | Thông qua `DOMStringMap`; giá trị vẫn là chuỗi. |

Đừng suy tên property bằng cách bỏ dấu gạch nối một cách máy móc; mỗi DOM interface định nghĩa API của nó.

### 3.3. Property có thể trả kiểu khác content attribute

~~~html
<label for="quantity">Số lượng</label>
<input id="quantity" type="number" min="1" max="20" value="5">

<label for="short-code">Mã ngắn</label>
<input id="short-code" type="text" maxlength="6">
~~~

~~~js
const quantity = document.getElementById("quantity");
const shortCode = document.getElementById("short-code");

console.log(quantity.getAttribute("min")); // "1" (string)
console.log(quantity.min);                 // "1" (string)

console.log(shortCode.getAttribute("maxlength")); // "6" (string)
console.log(shortCode.maxLength);           // 6 (number)
console.log(quantity.value);               // "5" (string)
console.log(quantity.valueAsNumber);       // 5 (number)
~~~

**Không giả định** `input.type="number"` khiến `input.value` trả number. `value` vẫn là **chuỗi**; `valueAsNumber` mới truy cập số theo API phù hợp (có thể là `NaN` nếu không thể chuyển).

Đồng thời **không suy mọi property có tên gợi ý số đều trả number**: `input.min` và `input.max` là string property, còn `input.maxLength` là number. Hãy kiểm tra DOM interface và yêu cầu chuyển kiểu cụ thể.

### 3.4. Property kiểu enum có thể chuẩn hóa/fallback

~~~html
<input id="kind" type="khong-ton-tai">
~~~

~~~js
const kind = document.getElementById("kind");

console.log(kind.getAttribute("type")); // "khong-ton-tai"
console.log(kind.type);                 // thường "text" theo quy tắc type
~~~

`getAttribute("type")` trả chuỗi khai báo **nguyên trạng**; `input.type` trả trạng thái input type chuẩn hóa/fallback theo HTML Standard. Nếu parser gặp giá trị type không hỗ trợ, browser có quy tắc **invalid value default**; vì vậy hai API có thể khác nhau **dù người dùng chưa chạm vào trang**.

### 3.5. URL property có thể trả URL tuyệt đối

~~~html
<a id="read-more" href="/tai-lieu/html">Đọc HTML</a>
~~~

~~~js
const a = document.getElementById("read-more");

console.log(a.getAttribute("href")); // "/tai-lieu/html"
console.log(a.href);                 // ví dụ "https://example.org/tai-lieu/html"
~~~

`a.href` có thể **resolve thành URL tuyệt đối** dựa trên *document base URL*. `getAttribute("href")` giữ chuỗi của attribute. Để so sánh URL hoặc điều hướng, bạn có thể muốn giá trị đã resolve; để kiểm tra tác giả thực sự ghi gì trong markup, đọc attribute.

**Giả định trong ví dụ:** trang đang ở origin `https://example.org` và không có `<base>` thay đổi URL base. Trong trang thật, `<base href>` và URL hiện tại ảnh hưởng tới kết quả. Property `src` của ảnh cũng có những quy tắc URL tương tự.

## 4. Boolean content attribute: sự hiện diện quan trọng hơn chuỗi

Một số content attribute HTML là **boolean attribute**. Với các thuộc tính này, **có mặt là bật** và **vắng mặt là tắt**. Giá trị chuỗi như `"false"` không biến boolean attribute thành false.

### 4.1. Ví dụ sai dễ mắc

~~~html
<input id="code-field" name="code" disabled="false">
~~~

Người học có thể nghĩ input “không bị vô hiệu hóa” vì chuỗi là `false`. Thực tế `disabled` có mặt, vì vậy input **bị disabled**.

~~~js
const field = document.getElementById("code-field");

console.log(field.hasAttribute("disabled")); // true
console.log(field.disabled);                 // true
console.log(field.getAttribute("disabled")); // "false"
~~~

Sửa theo HTML:

~~~html
<!-- Không có disabled: input không bị disabled bởi thuộc tính này -->
<input id="code-enabled" name="code">
~~~

Hoặc JS:

~~~js
const field = document.getElementById("code-field");
field.disabled = false;

console.log(field.hasAttribute("disabled")); // false
~~~

### 4.2. Một số boolean attribute thường gặp

| Thuộc tính | Phần tử điển hình | Tác dụng khi **có mặt** |
| --- | --- | --- |
| `disabled` | `input`, `button`, `select` | Vô hiệu hóa theo quy tắc HTML, thường không gửi trong form. |
| `required` | Form control thích hợp | Bắt buộc có giá trị/lựa chọn theo constraint validation. |
| `checked` | Checkbox, radio | **Giá trị chọn mặc định** trong markup; trạng thái hiện tại được xử lý riêng. |
| `selected` | `option` | **Lựa chọn mặc định** cho option; trạng thái hiện tại được xử lý riêng. |
| `multiple` | `select`, file input | Cho phép nhiều lựa chọn. |
| `readonly` | Một số loại `input`, `textarea` | Không cho người dùng sửa giá trị theo tương tác thông thường. |
| `autofocus` | Phần tử thích hợp | Yêu cầu trình duyệt xử lý focus tự động theo điều kiện. |
| `open` | `details`, trong ngữ cảnh phù hợp khác | Biểu thị trạng thái mở theo API/element tương ứng. |

**Ngoại lệ cần tránh suy rộng:** một số attribute trông giống boolean nhưng có **giá trị liệt kê** hoặc quy tắc phức tạp (ví dụ `hidden` có trạng thái `until-found`, `contenteditable` nhận các giá trị chuỗi). Không được suy rằng **mọi attribute có tên dạng trạng thái** đều là boolean HTML.

### 4.3. Cách viết boolean attribute đúng

~~~html
<input id="email" type="email" required>
<input id="name" type="text" required="">
<input id="code" type="text" required="required">
~~~

Ba cách trên đều có **`required` hiện diện**, nên đều bật. Tránh `required="false"` vì nó vẫn bật theo quy tắc của boolean attribute.

Trong JavaScript, ưu tiên:

~~~js
const email = document.getElementById("email");

email.required = true;  // thêm required
email.required = false; // xóa required

email.toggleAttribute("required", true);  // thêm
email.toggleAttribute("required", false); // xóa
~~~

### 4.4. `aria-*` không giống boolean HTML

~~~html
<button id="menu-toggle" type="button" aria-expanded="false">
  Mở danh sách tùy chọn
</button>
~~~

`aria-expanded="false"` là **giá trị trạng thái ARIA hợp lệ**, không phải một boolean content attribute HTML kiểu “chỉ cần có mặt là true”. Tên thuộc tính `aria-expanded` có giá trị chuỗi `"true"`/`"false"` (hoặc các giá trị phù hợp khác theo đặc tả). Nếu bạn viết `aria-expanded="false"`, công nghệ hỗ trợ có thể hiểu là **đang thu gọn**, không phải “đang mở”.

Nếu ứng dụng có nút khai báo native như `<details>` hay `popover`, hãy ưu tiên ngữ nghĩa/trạng thái native khi phù hợp, không thêm ARIA trùng lặp hoặc thiếu cập nhật.

### 4.5. Đừng lấy content attribute để quyết định disabled theo ngữ cảnh nhóm

Ví dụ:

~~~html
<fieldset disabled>
  <legend>Thông tin liên hệ</legend>

  <label for="phone">Điện thoại</label>
  <input id="phone" name="phone">
</fieldset>
~~~

`input` **có thể bị disabled do kế thừa từ fieldset**, dù `input.hasAttribute("disabled")` là `false`. Đây là một lý do để dùng **trạng thái hiệu lực** như `input.matches(":disabled")` khi mục tiêu là kiểm tra trải nghiệm/khả năng gửi form.

**Lưu ý:** các điều khiển trong phần `<legend>` đầu tiên có quy tắc ngoại lệ. Không được giải thích `:disabled` như bản sao hoàn toàn của `hasAttribute("disabled")`.

## 5. `value` và `checked`: giá trị hiện tại khác giá trị mặc định

Đây là phần quan trọng nhất khi xây dựng biểu mẫu.

### 5.1. Input text: `getAttribute("value")`, `value` và `defaultValue`

~~~html
<label for="display-name">Tên hiển thị</label>
<input
  id="display-name"
  name="display_name"
  type="text"
  value="Lê An">
~~~

Ban đầu:

~~~js
const input = document.getElementById("display-name");

console.log(input.getAttribute("value")); // "Lê An"
console.log(input.defaultValue);          // "Lê An"
console.log(input.value);                 // "Lê An"
~~~

Sau khi người dùng sửa thành “Lê Bình”, hoặc code đặt:

~~~js
input.value = "Lê Bình";

console.log(input.getAttribute("value")); // "Lê An"
console.log(input.defaultValue);          // "Lê An"
console.log(input.value);                 // "Lê Bình"
~~~

Mô hình khái niệm:

~~~text
Content attribute value="Lê An"
           │
           ├── input.defaultValue  → "Lê An"
           │
           └── (lúc khởi tạo)
                    │
                    ▼
              input.value        → "Lê An"
                    │
                    │ Người dùng hoặc script sửa
                    ▼
              input.value        → "Lê Bình"
           │
           └── content attribute vẫn "Lê An"
~~~

HTML Standard định nghĩa một **dirty value flag** cho input. Khi giá trị hiện tại bị sửa qua tương tác hoặc property, flag có thể khiến việc đổi content attribute `value` **không tự ghi đè** giá trị hiện tại. Bởi vậy bạn không nên dùng `setAttribute("value", ...)` để điều khiển nội dung đang gõ trong một input **đã bị người dùng chỉnh sửa**.

### 5.2. `defaultValue` có phản chiếu attribute không?

Có, với input text thông thường:

~~~js
const input = document.getElementById("display-name");

input.defaultValue = "Lê Chi";
console.log(input.getAttribute("value")); // "Lê Chi"
~~~

Nhưng nếu giá trị hiện tại đã “dirty”, `input.value` có thể vẫn là “Lê Bình” cho đến khi reset hoặc có thao tác cập nhật phù hợp. **Đổi mặc định** khác với **đổi giá trị đang nhập**.

### 5.3. Checkbox: `checked` và `defaultChecked`

~~~html
<label>
  <input
    id="notify"
    type="checkbox"
    name="notify"
    value="yes"
    checked>
  Nhận thông báo
</label>
~~~

Ban đầu:

~~~js
const checkbox = document.getElementById("notify");

console.log(checkbox.hasAttribute("checked")); // true
console.log(checkbox.defaultChecked);          // true
console.log(checkbox.checked);                 // true
~~~

Người dùng bỏ chọn (hoặc JS cập nhật):

~~~js
checkbox.checked = false;

console.log(checkbox.hasAttribute("checked")); // true
console.log(checkbox.defaultChecked);          // true
console.log(checkbox.checked);                 // false
~~~

**Đừng dùng `hasAttribute("checked")` để đọc checkbox hiện có được chọn không.** Content attribute `checked` biểu diễn **trạng thái mặc định**, còn property `checked` biểu diễn **trạng thái hiện tại**.

HTML Standard gọi cơ chế theo dõi việc thay đổi trạng thái này là **dirty checkedness flag**. Khi cờ này đã bật do tương tác hoặc đặt property, thay đổi content attribute `checked` có thể chỉ đổi mặc định mà không ép trạng thái `checked` hiện tại về giá trị mới. Điều này tương tự **dirty value flag** đối với các input lưu giá trị văn bản.

### 5.4. `indeterminate` là trạng thái khác nữa

~~~html
<label>
  <input id="select-all" type="checkbox">
  Chọn tất cả mục
</label>
~~~

~~~js
const box = document.getElementById("select-all");

box.indeterminate = true;

console.log(box.indeterminate); // true
console.log(box.checked);       // false, nếu chưa đặt checked
~~~

`indeterminate` là **property** mô tả biểu diễn trạng thái “chưa xác định một phần”, không có content attribute HTML `indeterminate` tương ứng. Nó **không thay đổi cách FormData quyết định có gửi giá trị checkbox hay không**; việc gửi dựa vào `checked`.

Nếu xây một nhóm chọn nhiều mục, state “một phần đã chọn” cần được tính từ các checkbox con và cập nhật rõ ràng. Chỉ tô giao diện gạch ngang mà không đồng bộ hành vi chọn tất cả sẽ gây khó hiểu.

### 5.5. `<option>`: `selected` hiện tại và `defaultSelected`

~~~html
<label for="format">Định dạng</label>
<select id="format" name="format">
  <option value="html" selected>HTML</option>
  <option value="pdf">PDF</option>
</select>
~~~

~~~js
const select = document.getElementById("format");
const first = select.options[0];

console.log(select.value);                // "html"
console.log(first.defaultSelected);       // true
console.log(first.selected);              // true
~~~

Sau khi người dùng chọn PDF:

~~~js
console.log(select.value);                // "pdf"
console.log(first.defaultSelected);       // vẫn true
console.log(first.selected);              // false
console.log(select.options[1].selected);  // true
~~~

Tương tự checkbox, content attribute `selected` chủ yếu khai báo **mặc định**, còn property `selected`/`select.value` phản ánh lựa chọn hiện tại. Khi cần kiểm tra lựa chọn thật, hãy dùng property/`FormData`, không chỉ tìm `[selected]` trong DOM.

### 5.6. `<textarea>` không dùng content attribute `value` giống input

~~~html
<label for="note">Ghi chú</label>
<textarea id="note" name="note">Nội dung ban đầu</textarea>
~~~

Đối với `textarea`, văn bản bên trong thẻ là **nội dung mặc định**, không phải `value="..."` content attribute như input text:

~~~js
const note = document.getElementById("note");

console.log(note.defaultValue);      // "Nội dung ban đầu"
console.log(note.value);             // "Nội dung ban đầu" trước khi sửa
console.log(note.getAttribute("value")); // null, nếu không có attr lạ
~~~

Sau khi người dùng sửa hoặc JS đặt:

~~~js
note.value = "Nội dung mới";

console.log(note.value);        // "Nội dung mới"
console.log(note.defaultValue); // vẫn "Nội dung ban đầu"
~~~

**Không lấy `textarea.textContent` để đọc chắc chắn nội dung người dùng vừa gõ.** Khi lấy dữ liệu, dùng `textarea.value`; khi cần đặt mặc định, hiểu `defaultValue` và nội dung text của textarea.

### 5.7. `form.reset()` đưa control về giá trị mặc định

~~~html
<form id="demo-form">
  <label for="demo-name">Tên</label>
  <input id="demo-name" name="name" value="Lê An">

  <label>
    <input id="demo-opt" type="checkbox" name="opt" checked>
    Nhận thông báo
  </label>

  <button type="reset">Đặt lại</button>
</form>
~~~

~~~js
const form = document.getElementById("demo-form");
const nameField = document.getElementById("demo-name");
const opt = document.getElementById("demo-opt");

nameField.value = "Lê Bình";
opt.checked = false;

form.reset();

console.log(nameField.value); // "Lê An"
console.log(opt.checked);     // true
~~~

Reset dùng **mặc định hiện có** (theo property/attribute mặc định và thuật toán của từng control), không phải một bản backup do JavaScript tự lưu. Nếu script đã thay `defaultValue` hoặc `defaultChecked`, giá trị sau reset có thể khác nguồn HTML ban đầu.

**Cẩn trọng về trải nghiệm:** một nút reset cạnh nút submit dễ khiến người dùng vô tình xóa dữ liệu. Chỉ thêm khi nó thực sự hữu ích, đặt nhãn rõ và cân nhắc cách khôi phục.

## 6. Phân biệt trạng thái DOM với dữ liệu thực sự gửi trong form

Content attributes giúp khai báo form, nhưng dữ liệu gửi theo thuật toán HTML dựa trên **trạng thái hiện tại** và những điều khiển đủ điều kiện.

### 6.1. Ví dụ một biểu mẫu đang được sửa

~~~html
<form id="signup" action="/dang-ky" method="post">
  <label for="signup-name">Họ tên</label>
  <input
    id="signup-name"
    name="full_name"
    value="Lê An">

  <label>
    <input
      id="signup-news"
      type="checkbox"
      name="newsletter"
      value="yes"
      checked>
    Nhận tin
  </label>

  <label for="signup-code">Mã (tạm khóa)</label>
  <input
    id="signup-code"
    name="code"
    value="ABC"
    disabled>

  <button type="submit">Gửi</button>
</form>
~~~

Sau khi người dùng đổi họ tên thành “Lê Bình” và bỏ chọn “Nhận tin”, các property sẽ phản ánh:

~~~js
const form = document.getElementById("signup");

const data = new FormData(form);

console.log(data.get("full_name")); // "Lê Bình"
console.log(data.has("newsletter")); // false
console.log(data.has("code"));       // false
~~~

Đây là **kết quả dự kiến sau những thao tác người dùng đã nêu**, không phải khi vừa tải trang. Vì checkbox bị bỏ chọn, nó không có cặp tên/giá trị trong dữ liệu gửi; vì input mã bị disabled, nó không gửi. Content attribute `value="Lê An"` trong DOM **không khiến form gửi tên cũ**.

### 6.2. `readonly` không giống `disabled`

~~~html
<label for="reference">Mã tham chiếu</label>
<input
  id="reference"
  name="reference"
  value="REF-204"
  readonly>

<label for="disabled-reference">Mã tạm khóa</label>
<input
  id="disabled-reference"
  name="disabled_reference"
  value="REF-205"
  disabled>
~~~

- Input `readonly` ở loại hỗ trợ vẫn **có thể được gửi** và thường có thể nhận focus.
- Input `disabled` thường không nhận thao tác và **không được gửi**.
- Cả hai **không phải biện pháp bảo mật** để chứng minh người dùng có quyền hoặc giá trị trong request là đúng; server phải xác thực.

### 6.3. `name` quan trọng hơn `id` khi gửi

~~~html
<input id="email-field" type="email">
~~~

Input trên có `id` để gắn label, nhưng **không có `name`**, nên nó không được gửi như một cặp tên/giá trị thông thường.

Đúng:

~~~html
<label for="email-field-fixed">Email</label>
<input
  id="email-field-fixed"
  name="email"
  type="email">
~~~

Tên truy cập `<label>`, ID DOM và tên field `name` là **ba khía cạnh khác nhau**; hãy thiết kế đúng cả ba.

### 6.4. Checkbox không có `value` thì khi checked gửi gì?

~~~html
<label>
  <input type="checkbox" name="agree">
  Tôi đồng ý với điều khoản
</label>
~~~

Theo HTML Standard, giá trị mặc định của checkbox được dùng khi form gửi và checkbox được chọn là chuỗi `"on"` nếu không khai báo `value`. Khi không checked, cặp tên/giá trị thường **vắng mặt**.

Vì vậy:

~~~js
const box = document.querySelector('[name="agree"]');

console.log(box.value);   // "on"
console.log(box.checked); // trạng thái hiện tại: true hoặc false
~~~

Backend phải phân biệt **vắng mặt** và **có giá trị**, thay vì nghĩ chuỗi `"false"` tự được gửi khi bỏ chọn.

### 6.5. Chương trình đọc `FormData` không thay kiểm tra server

`new FormData(form)` tiện để kiểm tra dữ liệu hiện tại, nhưng client có thể sửa mọi request. Server vẫn phải xác nhận loại, giá trị, quyền và ràng buộc nghiệp vụ. `required`/`min`/`max` cũng không thay kiểm tra backend.

Đồng thời, `FormData(form)` không luôn kèm cặp tên/giá trị của nút submit nếu không chỉ định submitter; dữ liệu nút bấm được đưa vào theo thuật toán và ngữ cảnh tương ứng.

## 7. `class`, `style` và `data-*`: ba nhóm thường dùng khi thao tác DOM

### 7.1. `className` và `classList`

~~~html
<section id="lesson-card" class="card featured">
  <h2>Bài học</h2>
</section>
~~~

~~~js
const card = document.getElementById("lesson-card");

console.log(card.getAttribute("class")); // "card featured"
console.log(card.className);             // "card featured"
console.log(card.classList.contains("featured")); // true

card.classList.add("active");
card.classList.remove("featured");
card.classList.toggle("compact");

console.log(card.getAttribute("class"));
// Phản ánh danh sách class sau thay đổi
~~~

`className` trên phần tử HTML là **chuỗi**, phản chiếu content attribute `class`; `classList` cung cấp `DOMTokenList` để thêm/bớt từng token, giúp tránh thao tác chuỗi thủ công dễ tạo class trùng hoặc khoảng trắng sai.

**Lưu ý phạm vi:** một số phần tử ngoài HTML, như SVG, có `className` với API không hoàn toàn giống chuỗi HTML element; không áp dụng máy móc ví dụ này cho mọi namespace.

### 7.2. `style` là một đối tượng CSSStyleDeclaration

~~~html
<p id="preview" style="font-weight: 600;">Xem trước</p>
~~~

~~~js
const preview = document.getElementById("preview");

console.log(preview.getAttribute("style")); // "font-weight: 600;"
console.log(preview.style.fontWeight);      // "600"

preview.style.color = "rebeccapurple";

console.log(preview.getAttribute("style"));
// Thuộc tính inline style đã được cập nhật
~~~

`element.style` **không phải chuỗi trực tiếp**: nó là đối tượng `CSSStyleDeclaration` để đọc/ghi **inline CSS declarations**. Nếu cần đọc giá trị **đã tính từ tất cả stylesheet**, dùng `getComputedStyle(element)` khi phù hợp.

Ví dụ:

~~~js
console.log(preview.style.display);
// "" nếu không đặt display trong inline style

console.log(getComputedStyle(preview).display);
// "block" hoặc giá trị tính được tùy CSS thực tế
~~~

Đừng dùng `element.style.display === "none"` như cách duy nhất để xác định phần tử bị ẩn; CSS ngoài, `hidden`, layout và tổ tiên cũng có thể ảnh hưởng trạng thái hiển thị.

### 7.3. `dataset` phản chiếu các `data-*` dạng chuỗi

~~~html
<article
  id="learning-unit"
  data-lesson-id="204"
  data-completed="false"
  data-language="vi">
  Bài học HTML
</article>
~~~

~~~js
const unit = document.getElementById("learning-unit");

console.log(unit.dataset.lessonId);  // "204"
console.log(unit.dataset.completed); // "false"
console.log(unit.dataset.language);  // "vi"

unit.dataset.completed = "true";
console.log(unit.getAttribute("data-completed")); // "true"

unit.dataset.lessonId = 205;
console.log(unit.dataset.lessonId); // "205": vẫn là chuỗi

delete unit.dataset.language;
console.log(unit.hasAttribute("data-language")); // false
~~~

Chuyển tên `data-lesson-id` sang `dataset.lessonId` dùng quy tắc **dash-case → camelCase**. `dataset` là đối tượng `DOMStringMap`; giá trị là **chuỗi**, kể cả khi code đặt number, boolean, `null`.

### 7.4. Bẫy chuỗi `"false"`

~~~html
<div id="flag" data-enabled="false"></div>
~~~

~~~js
const flag = document.getElementById("flag");

console.log(Boolean(flag.dataset.enabled)); // true!
console.log(flag.dataset.enabled === "true"); // false
~~~

`"false"` là **chuỗi không rỗng**, nên `Boolean("false") === true`. Muốn dữ liệu boolean, hãy quy ước rõ:

~~~js
const isEnabled = flag.dataset.enabled === "true";
~~~

Nếu bạn đang quản lý trạng thái **điều khiển thực** (ví dụ checkbox, disabled, aria-expanded), hãy dùng property/thuộc tính ngữ nghĩa thích hợp thay vì giấu toàn bộ trạng thái vào `data-*`.

### 7.5. `data-*` không phải kho bảo mật

Giá trị trong `data-*` có thể bị người dùng xem/sửa bằng DevTools và được gửi cùng HTML. **Không đặt mật khẩu, token bí mật hoặc dữ liệu cá nhân nhạy cảm** chỉ vì tưởng dataset là bộ nhớ riêng của JavaScript.

Trình duyệt hoặc server vẫn phải xác thực dữ liệu, không lấy `dataset.role="admin"` làm bằng chứng quyền người dùng.

## 8. Không phải mọi DOM property đều là một content attribute

Nếu chỉ nhớ “property luôn phản chiếu attribute”, bạn sẽ đọc sai trạng thái trang. Một đối tượng DOM có nhiều property mô tả **quan hệ**, **trạng thái**, **kích thước**, **cấu trúc** hoặc **khả năng tương tác** chứ không có content attribute tương ứng.

### 8.1. Bảng so sánh các nhóm

| Nhóm | Ví dụ | Quan hệ với HTML attribute |
| --- | --- | --- |
| **Phản chiếu gần trực tiếp** | `element.id`, `element.title`, `input.required` | Đọc/ghi attribute tương ứng, với quy tắc chuyển kiểu. |
| **Phản chiếu có đổi tên** | `element.className`, `label.htmlFor`, `input.readOnly` | Cùng dữ liệu nhưng tên JS khác. |
| **Phản chiếu có chuẩn hóa** | `anchor.href`, `input.type`, `element.tabIndex` | Có thể trả URL tuyệt đối, fallback enum hoặc số đã chuyển. |
| **Giá trị mặc định** | `input.defaultValue`, `checkbox.defaultChecked`, `option.defaultSelected` | Phản chiếu các content attribute xác định mặc định. |
| **Trạng thái hiện tại** | `input.value`, `checkbox.checked`, `option.selected`, `select.value` | Có thể khác attribute ban đầu do tương tác/logic DOM. |
| **Trạng thái riêng của API** | `input.indeterminate`, `document.activeElement`, `input.validity` | Không có content attribute một-một tương ứng. |
| **Đối tượng trợ giúp** | `element.classList`, `element.dataset`, `element.style` | API đối tượng giúp thao tác một nhóm attribute. |
| **Quan hệ DOM** | `element.parentElement`, `element.children`, `input.form`, `input.labels` | Phản ánh cấu trúc và quan hệ tại thời điểm đọc. |
| **Giá trị đã tính** | `getComputedStyle(element)`, `element.getBoundingClientRect()` | Không phải bản sao của một attribute. |

Dùng **property đúng mục đích** thay vì cố tìm mọi thứ bằng `getAttribute()`.

### 8.2. Ví dụ `input.labels` và `input.form`

~~~html
<form id="profile-form" action="/ho-so" method="post">
  <label for="profile-email">Email hồ sơ</label>
  <input
    id="profile-email"
    name="email"
    type="email">
  <button type="submit">Cập nhật</button>
</form>
~~~

~~~js
const email = document.getElementById("profile-email");

console.log(email.labels?.length); // 1
console.log(email.form?.id);       // "profile-form"
~~~

`labels` và `form` phản ánh các **mối quan hệ của DOM**. Đừng tìm content attribute `labels="..."` hoặc `form="profile-form"` để suy rằng chúng **luôn có cùng giá trị**: input có thể có form owner do cấu trúc DOM và một label liên kết qua `for`/`id`. Thuộc tính `form` riêng cũng có quy tắc HTML khi dùng; property `input.form` trả về đối tượng form owner thực, không chỉ chuỗi ID.

### 8.3. `document.activeElement`, `:focus` và `getAttribute("autofocus")`

~~~html
<label for="user-search">Tìm kiếm</label>
<input id="user-search" name="q" type="search">
~~~

~~~js
const input = document.getElementById("user-search");

input.focus();

console.log(document.activeElement === input); // thường true
console.log(input.matches(":focus"));          // thường true
console.log(input.hasAttribute("autofocus"));   // false nếu chưa khai báo
~~~

Property `document.activeElement` cho biết focus **hiện tại**, còn content attribute `autofocus` là một yêu cầu về việc focus theo điều kiện ở thời điểm thích hợp. Hai khái niệm hoàn toàn khác nhau. Người dùng có thể focus một input bằng Tab hoặc click mà input **không có** `autofocus`.

Khi có Shadow DOM, `document.activeElement` có thể là shadow host; muốn tìm phần tử sâu hơn cần xem `shadowRoot.activeElement` trong phạm vi phù hợp.

### 8.4. Giá trị thực trong CSS không chỉ đến từ `style` attribute

~~~html
<p id="summary" class="highlight">Tóm tắt</p>
~~~

~~~css
.highlight {
  color: darkgreen;
}
~~~

~~~js
const summary = document.getElementById("summary");

console.log(summary.getAttribute("style")); // null
console.log(summary.style.color);           // ""
console.log(getComputedStyle(summary).color);
// Màu đã tính từ CSS, có thể ở dạng rgb(...)
~~~

Trình duyệt kết hợp CSS từ nhiều nguồn và quy tắc cascade. Vì vậy **computed style** và **inline style attribute** có thể khác nhau. Không dùng `getAttribute("style")` để quyết định màu thật hay khả năng nhìn thấy focus.

## 9. DOM thay đổi theo thời gian: đồng bộ attribute, property và sự kiện

### 9.1. Thay đổi do code đặt property

~~~html
<label for="nickname">Biệt danh</label>
<input id="nickname" name="nickname" value="An">

<p id="nickname-status"></p>
~~~

~~~js
const nickname = document.getElementById("nickname");
const status = document.getElementById("nickname-status");

nickname.value = "Bình";
status.textContent = "Giá trị hiện tại: " + nickname.value;
~~~

Khi đặt `nickname.value`, trình duyệt cập nhật **giá trị hiện tại**. Content attribute `value` có thể vẫn là `"An"`.

### 9.2. Sự kiện `input`/`change` phản ánh tương tác, nhưng không tự chạy khi script đặt property

~~~js
const nickname = document.getElementById("nickname");

nickname.addEventListener("input", () => {
  console.log("Người dùng đang sửa:", nickname.value);
});

nickname.addEventListener("change", () => {
  console.log("Giá trị được xác nhận/thay đổi:", nickname.value);
});

nickname.value = "Mai";
~~~

Dòng cuối **thường không tự phát sự kiện `input` hay `change`**. Sự kiện đến từ các thao tác/ngữ cảnh được đặc tả. Nếu code đổi giá trị, ứng dụng cần tự cập nhật những phần UI phụ thuộc vào nó hoặc phát sự kiện có chủ ý khi có lý do và hiểu hậu quả.

Đừng dựa vào `addEventListener("input", ...)` như một máy giám sát mọi phép gán property từ JavaScript.

### 9.3. `MutationObserver` theo dõi **DOM mutation**, không phải mọi trạng thái sống của input

~~~html
<label for="watch-value">Giá trị</label>
<input id="watch-value" name="value" value="Ban đầu">
~~~

~~~js
const input = document.getElementById("watch-value");

const observer = new MutationObserver((changes) => {
  for (const change of changes) {
    console.log(
      "Attribute thay đổi:",
      change.attributeName
    );
  }
});

observer.observe(input, {
  attributes: true,
  attributeFilter: ["value", "disabled"]
});

input.setAttribute("value", "Mặc định mới");
// Observer có thể thấy mutation của content attribute "value".

input.value = "Đang nhập";
// Đây là thay đổi current value property;
// thường KHÔNG phát sinh attribute mutation "value".
~~~

`MutationObserver` hữu ích khi framework hoặc mã khác **sửa DOM attribute**, nhưng nó **không thay thế lắng nghe `input`/`change`** để nhận tương tác người dùng. Callback observer được lên lịch theo cơ chế microtask; đừng dự đoán nó chạy ngay trong cùng dòng sau `setAttribute()`.

Đừng dùng observer để đồng bộ hai chiều một cách vô hạn: nếu callback thay attribute rồi callback lại quan sát chính thay đổi đó, bạn có thể tạo vòng lặp khó kiểm soát.

### 9.4. `outerHTML` và markup được serialize không phải ảnh của toàn bộ DOM state

~~~html
<label for="edit">Tên</label>
<input id="edit" name="name" value="An">
~~~

Sau khi người dùng nhập `"Bình"`:

~~~js
const input = document.getElementById("edit");

console.log(input.value);      // "Bình"
console.log(input.outerHTML);  // có thể vẫn chứa value="An"
~~~

`outerHTML` serialize **cấu trúc/attribute DOM** của element, không bảo đảm mang theo mọi trạng thái runtime như giá trị người dùng vừa nhập, scroll, focus, selection hoặc những handler không thể biểu diễn bằng HTML.

Khi cần lưu dữ liệu form, đọc property/`FormData`; **không dùng `outerHTML` làm bản sao tin cậy của trạng thái tương tác**.

### 9.5. Khi server render lại HTML

Giả sử server trả:

~~~html
<input name="email" value="an@example.org">
~~~

Khi người dùng chỉnh thành `"binh@example.org"`, một đoạn JS hydration thiếu cẩn trọng có thể **thay node input** bằng markup mới. Khi đó trạng thái nhập/focus có thể bị mất.

Thiết kế bền vững:

- Không thay toàn bộ subtree đang được người dùng tương tác nếu không cần.
- Nếu phải thay, lưu và khôi phục giá trị hiện tại, focus và lựa chọn theo nhu cầu.
- Ưu tiên cập nhật từng property/attribute đúng mục đích.
- Đừng ghi đè giá trị người dùng vừa nhập bằng giá trị mặc định cũ của server.
- Khi không có JavaScript, form HTML có `action` và backend vẫn phải hoạt động.

## 10. ARIA, tên truy cập và DOM property: tránh giả định sai

Thuộc tính HTML và ARIA có ảnh hưởng đến **Accessibility Tree**, nhưng không phải mọi thay đổi ở DOM đều tự giúp người dùng công nghệ hỗ trợ.

### 10.1. `id`/`htmlFor` liên kết nhãn native

~~~html
<label id="email-label" for="email-field">Email nhận tin</label>
<input id="email-field" name="email" type="email">
~~~

~~~js
const label = document.getElementById("email-label");
const input = document.getElementById("email-field");

console.log(label.htmlFor); // "email-field"
console.log(input.id);      // "email-field"
~~~

Nếu script đổi `input.id = "new-email"` mà không sửa `label.htmlFor`, quan hệ label–input sẽ **không còn khớp**:

~~~js
input.id = "new-email";
label.htmlFor = "new-email";
~~~

Trong giao diện thật, bạn nên duy trì ID ổn định; đổi ID động có thể làm hỏng cả `aria-describedby`, `aria-labelledby` và các anchor/selector liên quan.

### 10.2. `aria-describedby` là mô tả, không phải tên

~~~html
<label for="birth-year">Năm sinh</label>
<p id="birth-year-help">Nhập bốn chữ số, ví dụ 1998.</p>
<input
  id="birth-year"
  name="birth_year"
  inputmode="numeric"
  aria-describedby="birth-year-help">
~~~

Tên truy cập kỳ vọng: **“Năm sinh”** từ label. Mô tả truy cập kỳ vọng: **“Nhập bốn chữ số, ví dụ 1998.”** từ `aria-describedby`. Property `input.value` cho biết nội dung hiện tại, không cho biết tên/mô tả đã được tính đúng hay chưa.

**Kiểm tra bằng Accessibility Inspector**, không chỉ xem `getAttribute("aria-describedby")` có chuỗi khác rỗng. Nếu ID mô tả bị xóa hoặc ở một Shadow DOM khác, chuỗi ID có mặt vẫn không bảo đảm mối quan hệ đúng.

### 10.3. `aria-expanded="false"` không giống `disabled="false"`

~~~html
<button
  id="options-trigger"
  type="button"
  aria-expanded="false"
  aria-controls="options-panel">
  Hiện tùy chọn
</button>

<div id="options-panel" hidden>
  <p>Thông tin mở rộng.</p>
</div>
~~~

- `aria-expanded="false"` là trạng thái ARIA biểu thị **đang thu gọn**; chuỗi `"false"` là giá trị có ý nghĩa.
- `disabled="false"` là boolean HTML **vẫn bật disabled**.
- `aria-expanded` **không tự mở/đóng** panel; nếu xây tương tác bằng JS, phải cập nhật trạng thái và nội dung hiển thị đồng bộ.
- Nếu chỉ cần nội dung có thể mở rộng **không JavaScript**, ưu tiên `<details>`/`<summary>` hoặc một cơ chế khai báo native phù hợp thay vì tạo nút ARIA mà không có hành vi.

### 10.4. Cách dùng native `<details>` khi có thể

~~~html
<details id="extra-info">
  <summary>Thông tin thêm về biểu mẫu</summary>
  <p>Nhập email bạn thường xuyên sử dụng.</p>
</details>
~~~

~~~js
const detail = document.getElementById("extra-info");

console.log(detail.open); // true hoặc false tùy người dùng
detail.open = true;        // mở bằng property, thêm trạng thái open
~~~

Với `<details>`, trình duyệt cung cấp hành vi đóng/mở gốc và ngữ nghĩa có thể tiếp cận. Không cần tự viết JS chỉ để đảo `aria-expanded` cho một vùng nội dung cơ bản.

### 10.5. Không chỉ kiểm tra markup để kết luận khả năng tiếp cận

Khi phân tích form hoặc component, nên quan sát:

1. **Content attributes**: `for`/`id`, `aria-describedby`, `required`, `disabled`.
2. **DOM properties**: `input.value`, `input.checked`, `input.labels`, `input.form`.
3. **Accessibility Tree**: role, name, description, checked/required/invalid state được tính.
4. **Thao tác bàn phím**: Tab, Shift+Tab, Enter/Space, trạng thái focus hiển thị.
5. **Server response**: form submit có được xử lý không và lỗi có hiển thị bằng lời rõ ràng?

**ARIA không thay thế HTML native và không tự tạo tính năng nghiệp vụ.** Một nút có `aria-expanded="true"` nhưng panel còn ẩn là giao diện thiếu nhất quán.

## 11. Ví dụ hoàn chỉnh: theo dõi trạng thái hiện tại mà không phá form HTML gốc

Mục tiêu ví dụ:

- Có **HTML đầy đủ** với nhãn, hướng dẫn và nút submit native.
- Giao diện đầu vẫn đọc và gửi được khi JS không tải.
- Có một đoạn JavaScript **tùy chọn** hiển thị tên và trạng thái nhận tin trong lúc người dùng thay đổi.
- Script dùng **`value` và `checked`**, không đọc `getAttribute("value")` hay `hasAttribute("checked")` để suy ra trạng thái hiện tại.
- Nút reset minh họa khác biệt giữa state hiện tại và default.
- Không đưa dữ liệu người dùng vào `innerHTML`.
- Không hứa dữ liệu đã được server lưu chỉ vì preview đã cập nhật.

**Giả định:** `POST /dang-ky/nhan-tin` là URL minh họa; ứng dụng thật phải có backend, xác thực dữ liệu và trả thông báo thành công/lỗi tương ứng.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận tin HTML</title>

    <style>
      body {
        max-width: 48rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }

      label {
        display: block;
        font-weight: 600;
        margin-block-start: 1rem;
      }

      input,
      button {
        font: inherit;
      }

      input:focus-visible,
      button:focus-visible,
      a:focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }

      fieldset {
        margin-block: 1rem;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Đăng ký nhận bản tin học HTML</h1>

      <p>
        Biểu mẫu có thể gửi bằng HTML, ngay cả khi
        phần xem trước bằng JavaScript không hoạt động.
      </p>

      <form
        id="newsletter-form"
        action="/dang-ky/nhan-tin"
        method="post">

        <label for="subscriber-name">
          Họ tên (bắt buộc)
        </label>
        <p id="subscriber-name-help">
          Tên sẽ hiển thị trong phần thông tin đăng ký.
        </p>
        <input
          id="subscriber-name"
          name="full_name"
          type="text"
          value="Lê An"
          autocomplete="name"
          aria-describedby="subscriber-name-help"
          required>

        <fieldset>
          <legend>Tùy chọn đăng ký</legend>

          <label>
            <input
              id="subscriber-news"
              name="receive_news"
              type="checkbox"
              value="yes"
              checked>
            Nhận tin qua email
          </label>
        </fieldset>

        <button type="submit">Gửi đăng ký</button>
        <button type="reset">Đặt lại dữ liệu</button>
      </form>

      <section aria-labelledby="preview-title">
        <h2 id="preview-title">
          Xem trước thông tin hiện tại
        </h2>

        <p id="preview-text">
          Bản xem trước sẽ được cập nhật nếu
          JavaScript hoạt động. Dữ liệu thực được gửi
          khi bạn nhấn “Gửi đăng ký”.
        </p>
      </section>

      <p>
        <a href="/huong-dan/dang-ky">
          Đọc hướng dẫn đăng ký
        </a>
      </p>
    </main>

    <script>
      const form = document.getElementById("newsletter-form");
      const nameInput = document.getElementById("subscriber-name");
      const newsInput = document.getElementById("subscriber-news");
      const preview = document.getElementById("preview-text");

      function updatePreview() {
        const name = nameInput.value.trim();
        const choice = newsInput.checked
          ? "có nhận bản tin"
          : "không nhận bản tin";

        preview.textContent =
          "Họ tên hiện tại: " +
          (name || "chưa nhập") +
          "; lựa chọn hiện tại: " + choice + ".";
      }

      nameInput.addEventListener("input", updatePreview);
      newsInput.addEventListener("change", updatePreview);

      // Sự kiện reset chạy trong lúc form đang xử lý reset;
      // đợi một microtask để đọc trạng thái sau reset.
      form.addEventListener("reset", () => {
        queueMicrotask(updatePreview);
      });

      updatePreview();
    </script>
  </body>
</html>
~~~

### 11.1. Kết quả minh họa

Ban đầu:

~~~text
getAttribute("value") = "Lê An"
nameInput.defaultValue = "Lê An"
nameInput.value = "Lê An"

newsInput.hasAttribute("checked") = true
newsInput.defaultChecked = true
newsInput.checked = true
~~~

Sau khi người dùng đổi tên thành “Lê Bình” và bỏ chọn tin:

~~~text
getAttribute("value") = "Lê An"
nameInput.defaultValue = "Lê An"
nameInput.value = "Lê Bình"

newsInput.hasAttribute("checked") = true
newsInput.defaultChecked = true
newsInput.checked = false
~~~

Nút reset trả state hiện tại về mặc định; preview có thể được cập nhật lại. Tuy nhiên, dữ liệu **chỉ thực sự được server nhận/xử lý** khi request submit thành công. Preview **không phải xác nhận đã lưu**.

### 11.2. Vì sao script không nên tự gửi form?

Trong ví dụ, nút `type="submit"` làm browser gửi form qua `action`/`method`. JS chỉ tăng cường phần hiển thị. Nếu JS bị chặn, người dùng vẫn:

- Đọc được tiêu đề, mô tả, label và trạng thái mặc định.
- Sửa họ tên, chọn hoặc bỏ chọn checkbox.
- Gửi request POST qua form native nếu backend tồn tại.
- Đặt lại dữ liệu qua nút native.

Nếu script tự gọi `preventDefault()` rồi chỉ dùng `fetch()`, cần xây đầy đủ cả xử lý lỗi mạng, xác thực và fallback. Chỉ chọn cách đó khi có nhu cầu thực, không phải để minh họa content attribute vs property.

### 11.3. Về việc đặt nút reset

Nút reset ở đây phục vụ **mục tiêu học tập**. Trong biểu mẫu dài có dữ liệu khó nhập lại, nút “Đặt lại” có thể gây mất thông tin ngoài ý muốn; cân nhắc bỏ nó trong sản phẩm hoặc cung cấp cách hoàn tác. Một bản demo có thể đúng kỹ thuật nhưng không phải là quyết định UX tối ưu cho mọi hệ thống.

### 11.4. Về khả năng tương thích

`queueMicrotask()` được dùng để đợi đến sau khi thao tác reset đồng bộ hoàn tất trong cùng luồng xử lý sự kiện; nếu cần hỗ trợ các môi trường cũ hơn, có thể dùng cách tổ chức xử lý khác sau reset. Đây là **lớp tăng cường**, không ảnh hưởng khả năng submit của HTML gốc.

**Không phụ thuộc HTML script inline** nếu dự án dùng CSP nghiêm ngặt: khi triển khai thực tế, chuyển JS sang tệp riêng được cho phép theo Content Security Policy. Phần chức năng gốc vẫn tồn tại dù JS không chạy.

## 12. Bảo mật và dữ liệu không tin cậy trong DOM scripting

### 12.1. `textContent` khác `innerHTML`

Giả sử người dùng nhập:

~~~text
<strong>Xin chào</strong>
~~~

Nếu bạn chỉ cần **hiển thị nguyên văn** giá trị nhập:

~~~js
const safeText = document.getElementById("subscriber-name").value;
document.getElementById("preview-text").textContent = safeText;
~~~

`textContent` đặt **text node**, không phân tích chuỗi thành các phần tử HTML mới.

Không dùng dữ liệu không tin cậy với:

~~~js
// Không an toàn nếu dữ liệu chưa được xử lý đúng ngữ cảnh.
document.getElementById("preview-text").innerHTML = safeText;
~~~

`innerHTML` phân tích chuỗi như markup; dữ liệu không tin cậy có thể gây XSS hoặc tạo DOM ngoài dự kiến. Nếu cần tạo cấu trúc, dùng `createElement()`, `textContent`, `append()` hoặc cơ chế templating an toàn phù hợp.

### 12.2. `setAttribute()` không tự biến mọi giá trị thành an toàn

Ví dụ:

~~~js
const link = document.getElementById("read-more");

link.setAttribute("href", userSuppliedUrl);
~~~

Với URL do người dùng cung cấp, chỉ gọi `setAttribute()` **không thay thế việc kiểm tra scheme, origin và đích**. Một URL có scheme nguy hiểm hoặc đích bên ngoài có thể gây rủi ro điều hướng/phishing/XSS tùy ngữ cảnh.

Nếu một ứng dụng chỉ cho phép liên kết HTTP(S) đến domain nhất định, hãy:

1. Parse URL bằng `new URL(value, document.baseURI)`.
2. Kiểm tra `protocol` thuộc tập cho phép.
3. Kiểm tra domain/origin theo chính sách thật.
4. Chỉ sau đó đặt `href` hoặc từ chối rõ ràng.

Không đặt trực tiếp giá trị không tin cậy vào thuộc tính event handler hoặc mã script. CSP có ích nhưng không thay thế encoding/validation đúng ngữ cảnh.

### 12.3. DOM không phải nguồn xác thực quyền

Dù `input.readOnly === true` hoặc `input.disabled === true`, người dùng vẫn có thể sửa HTML/property và gửi request tùy ý. Server **không tin** các ràng buộc của form client để quyết định quyền.

Tương tự:

~~~html
<div data-is-admin="false"></div>
~~~

`dataset.isAdmin` chỉ là dữ liệu ở DOM, **không phải quyền tài khoản được chứng thực**. Quyền thực phải được kiểm tra ở backend theo phiên/người dùng và chính sách.

### 12.4. Đừng lưu dữ liệu bí mật trong DOM chỉ để JS đọc

HTML source, DOM attribute, `dataset`, hidden input và nhiều property đều có thể được kiểm tra từ máy người dùng. Đừng đặt mật khẩu, mã bí mật hoặc dữ liệu nội bộ không được phép hiển thị vào DOM; tránh log dữ liệu nhạy cảm trong Console hoặc analytics.

## 13. HTML parser, DOMContentLoaded và thời điểm đọc property

Nếu mã chạy **trước khi phần tử được parser tạo**, `document.getElementById()` có thể trả `null`.

### 13.1. Trường hợp script chạy quá sớm

~~~html
<head>
  <script>
    const field = document.getElementById("late-input");
    console.log(field); // thường null ở thời điểm này
  </script>
</head>

<body>
  <label for="late-input">Mã</label>
  <input id="late-input" name="code">
</body>
~~~

Parser gặp inline classic script trong head trước khi tạo body/input. Không phải vì ID “không tồn tại trong source”, mà vì **DOM đang được xây dựng tăng dần**.

### 13.2. Dùng `defer` nếu code cần toàn bộ DOM

~~~html
<head>
  <meta charset="utf-8">
  <script defer src="/assets/form-enhancement.js"></script>
</head>
<body>
  <main>
    <label for="code">Mã</label>
    <input id="code" name="code">
  </main>
</body>
~~~

Classic script ngoài với `defer` thường chạy **sau khi parsing tài liệu hoàn tất** và trước `DOMContentLoaded` theo quy tắc của HTML. Nếu JS chỉ là tăng cường, đây là một cách tránh parser-blocking script ngay trước nội dung cốt lõi.

### 13.3. `DOMContentLoaded` và script chạy muộn

~~~js
function enhance() {
  const field = document.getElementById("code");
  if (field) {
    console.log("Giá trị hiện tại:", field.value);
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", enhance, {
    once: true
  });
} else {
  enhance();
}
~~~

Mẫu này giúp script tải muộn không bỏ lỡ sự kiện DCL. Nhưng **không tự bảo đảm** toàn bộ hình ảnh, font, dữ liệu từ fetch hoặc nghiệp vụ backend đã xong. Những thứ ấy có vòng đời khác.

### 13.4. HTML đầu có ích kể cả JS tải chậm

Khi script tăng cường chưa có, browser vẫn có thể hiển thị heading, label, link, form native và trạng thái mặc định từ markup. Bởi vậy:

- **Không để body chỉ chứa `<div id="app"></div>`** nếu nội dung chính có thể được thể hiện bằng HTML từ server.
- Dùng `<label>` thật và `name` đúng cho input trước khi thêm JS.
- Không yêu cầu JS chạy mới tạo nút submit cho một form thông thường.
- Khi CSS không tải, thông tin bắt buộc vẫn nằm trong text và cấu trúc HTML.
- Khi backend trả lỗi validation, render lại dữ liệu văn bản được escape đúng ngữ cảnh, không chỉ trông chờ JS khôi phục.

Đây là kết nối giữa chủ đề attribute/property và mục tiêu **tài liệu vẫn hoạt động khi tài nguyên chậm hoặc lỗi** của WEB_HTML.

## 14. Kiểm thử bằng DevTools: không chỉ nhìn Attributes

### 14.1. Bảng kiểm thao tác

1. Mở ví dụ mục 11 trong browser.
2. Trong **Elements**, chọn input họ tên; xem `value="Lê An"`.
3. Trong **Console**, đọc `getAttribute("value")`, `defaultValue` và `value`.
4. Nhập “Lê Bình”, đọc lại ba giá trị; kiểm tra cái nào đổi.
5. Bỏ chọn checkbox, đọc `hasAttribute("checked")`, `defaultChecked`, `checked`.
6. Quan sát CSS `:checked`/trạng thái thực, không chỉ attribute.
7. Gọi `new FormData(form)`, xem dữ liệu được gửi theo state hiện tại.
8. Nhấn reset, kiểm tra các giá trị về mặc định và phần xem trước cập nhật.
9. Tắt JavaScript rồi tải lại trang: form có còn hoạt động với điều khiển native?
10. Tắt CSS rồi tải lại: tiêu đề, label, hướng dẫn và trạng thái focus có còn rõ?
11. Trong **Network**, gửi form tới backend kiểm thử; phân biệt request được gửi và server đã xử lý.
12. Trong **Accessibility Inspector**, kiểm tra label, role, required, checked/invalid của control thật.

### 14.2. Bảng so sánh cần ghi nhận

| Quan sát | Trước tương tác | Sau tương tác | Sau reset |
| --- | --- | --- | --- |
| `nameInput.getAttribute("value")` | `"Lê An"` | Thường `"Lê An"` | `"Lê An"` |
| `nameInput.defaultValue` | `"Lê An"` | `"Lê An"` | `"Lê An"` |
| `nameInput.value` | `"Lê An"` | `"Lê Bình"` | `"Lê An"` |
| `newsInput.hasAttribute("checked")` | `true` | `true` | `true` |
| `newsInput.defaultChecked` | `true` | `true` | `true` |
| `newsInput.checked` | `true` | `false` | `true` |
| `FormData(form).get("full_name")` | `"Lê An"` | `"Lê Bình"` | `"Lê An"` |
| `FormData(form).has("receive_news")` | `true` | `false` | `true` |

Đây là kỳ vọng cho ví dụ **nếu người dùng đổi tên rồi bỏ chọn checkbox** và không có code khác can thiệp. Ghi lại kết quả thật nếu browser/autofill/extension làm trạng thái khác.

### 14.3. Khi một phép kiểm tra trả kết quả lạ

| Hiện tượng | Nguyên nhân có thể | Hướng tìm lỗi |
| --- | --- | --- |
| `getAttribute("value")` khác `input.value` | Input đã bị sửa; dirty value flag. | Dùng `value` để đọc current state, `defaultValue` để đọc default. |
| Checkbox nhìn bỏ chọn nhưng `hasAttribute("checked")` là true | Attribute lưu mặc định. | Dùng `checked` hiện tại. |
| `disabled="false"` nhưng input bị khóa | Boolean attribute dựa trên sự hiện diện. | Bỏ thuộc tính hoặc đặt `disabled=false`. |
| `dataset.enabled` là `"false"` nhưng `if (dataset.enabled)` chạy | Chuỗi không rỗng có truthy. | So sánh `=== "true"` hoặc parse theo quy ước. |
| `a.href` khác chuỗi `href` trong HTML | URL được resolve/normalize. | Xem `getAttribute("href")`, `document.baseURI`. |
| `getAttribute("style")` là null nhưng phần tử có màu | CSS rule ngoài/inline khác hoặc kế thừa. | Dùng Computed Style. |
| `MutationObserver` không thấy người dùng gõ | Current value property không đổi attribute. | Lắng nghe `input`/`change`. |
| `outerHTML` giữ giá trị cũ | Serialization không chứa mọi runtime state. | Đọc `FormData`/property. |
| `:disabled` đúng nhưng `hasAttribute("disabled")` false | Control nằm trong disabled fieldset hoặc quy tắc khác. | Xem tổ tiên và HTML disabledness. |
| Script báo `null` khi tìm phần tử | Script chạy trước HTML parser tạo node. | `defer`/DOMContentLoaded, kiểm tra ID. |
| Field có chữ gần đó nhưng Accessibility Tree không có tên | Label/ID hoặc ARIA bị sai. | Dùng `<label for>` đúng, kiểm tra computed name. |
| Form không gửi trường dù input nhìn thấy | Thiếu `name`, disabled, không thuộc form, checkbox bỏ chọn. | `new FormData(form)`, DOM/form owner, Network. |

## 15. Các lỗi phổ biến cần tránh

**Lỗi 1 — Coi mọi property là bản sao của content attribute.** Một số property phản chiếu; số khác mô tả trạng thái riêng hoặc quan hệ DOM.

**Lỗi 2 — Dùng `getAttribute("value")` để lấy nội dung người dùng đang nhập.** Đó thường là mặc định; dùng `input.value`.

**Lỗi 3 — Dùng `hasAttribute("checked")` để biết checkbox đang được chọn.** Dùng `checkbox.checked`, vì attribute biểu diễn mặc định.

**Lỗi 4 — Viết `disabled="false"` hoặc `required="false"`.** Boolean attribute vẫn bật khi có mặt; dùng property boolean hoặc xóa attribute.

**Lỗi 5 — Nghĩ `aria-expanded="false"` cũng là boolean HTML dựa vào sự có mặt.** ARIA dùng chuỗi giá trị trạng thái, không cùng cú pháp bool attribute.

**Lỗi 6 — Coi `input.value` của `type="number"` luôn là number.** Nó là string; dùng `valueAsNumber` khi phù hợp và xử lý `NaN`.

**Lỗi 7 — Giả định `anchor.href` giữ nguyên URL tương đối.** Property có thể trả URL tuyệt đối; `getAttribute("href")` trả chuỗi attribute.

**Lỗi 8 — Đặt `className` bằng nối chuỗi thủ công để thêm class.** Dễ tạo trùng/sai khoảng trắng; dùng `classList.add/remove/toggle`.

**Lỗi 9 — Dùng `if (dataset.enabled)` với `data-enabled="false"`.** Chuỗi `"false"` là truthy; chuyển kiểu rõ ràng.

**Lỗi 10 — Nghĩ `element.style` là computed style.** Nó chủ yếu mô tả inline declarations; dùng `getComputedStyle()` khi cần giá trị tính được.

**Lỗi 11 — Dùng `MutationObserver` để nghe mọi lần người dùng gõ.** Gõ chữ thay current value, không nhất thiết tạo attribute mutation. Dùng `input` event.

**Lỗi 12 — Nghĩ gán property `.value` tự phát `input` hoặc `change`.** Gán bằng JS không tự thực hiện cùng chuỗi sự kiện tương tác người dùng; đồng bộ UI có chủ ý.

**Lỗi 13 — Dùng `outerHTML` để lưu trạng thái form đang thao tác.** Markup serialize có thể thiếu current value/checked/focus. Dùng FormData/property.

**Lỗi 14 — Nghĩ đổi thuộc tính `checked` sau khi người dùng bỏ chọn chắc chắn đổi current checked.** Dirty checkedness có thể khiến default và current tách nhau; đặt `.checked` nếu cần state hiện tại.

**Lỗi 15 — Dùng `textarea.getAttribute("value")` để lấy nội dung người dùng gõ.** Textarea có giá trị hiện tại qua `.value` và mặc định từ text content/`defaultValue`.

**Lỗi 16 — Gắn nhãn bằng `id` nhưng quên `name`.** ID giúp liên kết label/DOM, `name` cần cho form submission.

**Lỗi 17 — Dùng `disabled` làm kiểm tra quyền.** Người dùng sửa request được; backend phải xác thực.

**Lỗi 18 — Đưa dữ liệu không tin cậy vào `innerHTML`.** Có thể tạo HTML ngoài dự kiến/XSS; dùng `textContent`/DOM API an toàn.

**Lỗi 19 — Đặt URL chưa kiểm tra bằng `setAttribute("href", ...)`.** Cần xác thực scheme/origin và mục đích.

**Lỗi 20 — Nhìn `View Source` thấy `value` cũ rồi cho rằng JavaScript không hoạt động.** View Source không phải ảnh chụp current DOM state; dùng Console/property/Elements đúng mục tiêu.

**Lỗi 21 — Dùng `aria-label` khác với label hiển thị chỉ để “bổ sung ARIA”.** Có thể làm tên truy cập lệch; ưu tiên HTML native và kiểm tra Accessibility Tree.

**Lỗi 22 — Cho nút chỉ tăng cường JS làm đường gửi biểu mẫu duy nhất.** Khi JS lỗi, người dùng không thao tác được; giữ form/nút submit native.

**Lỗi 23 — Tự sửa ID một phần tử mà bỏ qua `for`, `aria-describedby` và anchor liên quan.** Các quan hệ IDREF có thể bị phá vỡ.

**Lỗi 24 — Xóa và tạo lại toàn bộ form khi hydration.** Có thể mất giá trị đang nhập/focus; cập nhật có kiểm soát và giữ trạng thái người dùng.

## 16. Bài thực hành

### Bài 1 — Đọc attribute và property

Cho:

~~~html
<label for="alias">Bí danh</label>
<input id="alias" name="alias" value="An">
~~~

Sau khi parser tạo input, JS chạy:

~~~js
const alias = document.getElementById("alias");
alias.value = "Bình";
~~~

Hãy dự đoán:

1. `alias.getAttribute("value")`.
2. `alias.defaultValue`.
3. `alias.value`.
4. Nếu gọi `alias.defaultValue = "Chi"`, attribute và current value có nhất thiết cùng thành `"Chi"` không?
5. Khi có form chứa input và được gửi, giá trị nào thường được dùng?

### Bài 2 — Boolean attribute

Cho:

~~~html
<input id="b1" disabled="false">
<input id="b2" required="">
<input id="b3" type="checkbox" checked="false">
~~~

Hãy nêu:

- `b1.disabled`, `b2.required`, `b3.defaultChecked`.
- `b3.checked` ở trạng thái ngay sau parser và chưa có tương tác.
- Cách sửa HTML để b1 enabled và b3 mặc định **không chọn**.
- Vì sao cách viết `"false"` không tắt các thuộc tính này?

### Bài 3 — Checkbox sau thao tác người dùng

~~~html
<label>
  <input id="updates" type="checkbox" name="updates" checked>
  Nhận cập nhật
</label>
~~~

Người dùng **bỏ chọn** checkbox. Dự đoán:

1. `updates.hasAttribute("checked")`.
2. `updates.defaultChecked`.
3. `updates.checked`.
4. `updates.matches(":checked")`.
5. `new FormData(form).has("updates")` nếu checkbox thuộc form.
6. Kết quả khi gọi `form.reset()`.

### Bài 4 — URL tương đối và href property

Trên trang ở `https://example.org/khoa-hoc/html`, không có thẻ `<base>`:

~~~html
<a id="guide" href="../huong-dan">Hướng dẫn</a>
~~~

Hãy cho biết:

- `getAttribute("href")` trả gì?
- `a.href` được resolve thành URL nào?
- Nếu trang có `<base href="https://cdn.example.org/docs/">`, kết quả resolve có thể thay đổi thế nào?
- Vì sao cần phân biệt hai API khi kiểm thử liên kết?

### Bài 5 — Dataset và chuyển kiểu

~~~html
<article
  id="unit"
  data-progress="75"
  data-completed="false">
  Bài học
</article>
~~~

Viết JS:

1. Đọc progress như **number** và kiểm tra nằm trong 0–100.
2. Đọc completed như **boolean** theo quy ước `"true"`/`"false"`.
3. Cập nhật `data-completed="true"` bằng dataset.
4. Xóa `data-progress` bằng dataset.
5. Giải thích vì sao `Boolean(unit.dataset.completed)` là sai với chuỗi `"false"`.

### Bài 6 — Style và class

Cho:

~~~html
<p id="banner" class="notice">Thông báo</p>
~~~

~~~css
.notice {
  color: darkred;
}
~~~

Hãy giải thích:

- `banner.getAttribute("style")` có thể trả gì?
- `banner.style.color` có thể trả gì?
- `getComputedStyle(banner).color` có thể trả gì?
- Thêm class `active` rồi bỏ class `notice` bằng `classList`.
- Vì sao việc xóa `notice` có thể làm màu computed thay đổi mà inline style vẫn rỗng?

### Bài 7 — FormData không giống markup

Cho:

~~~html
<form id="quiz">
  <label for="full">Họ tên</label>
  <input id="full" name="full" value="An">

  <label>
    <input id="choice" type="checkbox" name="choice" value="yes" checked>
    Chọn
  </label>

  <input id="blocked" name="blocked" value="A" disabled>

  <button type="submit">Gửi</button>
</form>
~~~

Người dùng sửa `full.value = "Bình"` và `choice.checked = false`. Hãy dự đoán các kết quả:

~~~js
const data = new FormData(document.getElementById("quiz"));

data.get("full");
data.has("choice");
data.has("blocked");
~~~

Vì sao đọc `getAttribute("value")` hoặc `hasAttribute("checked")` để quyết định request thực tế là sai?

### Bài 8 — Sự kiện và MutationObserver

Một input có:

~~~html
<input id="watch" value="A">
~~~

Ứng dụng lắng nghe:

~~~js
watch.addEventListener("input", () => {
  console.log("input event", watch.value);
});
~~~

Sau đó chạy:

~~~js
watch.value = "B";
watch.setAttribute("value", "C");
~~~

Hãy giải thích:

1. Có chắc sự kiện `input` tự chạy từ hai dòng trên không?
2. Nếu input đã dirty, current value cuối có thể là gì?
3. Content attribute/default value cuối là gì?
4. `MutationObserver({attributes:true})` có thể quan sát thao tác nào?
5. Khi cần cập nhật phần hiển thị, nên tổ chức hàm đồng bộ thế nào?

### Bài 9 — Nhãn, ARIA và trạng thái DOM

Cho:

~~~html
<label for="city-old">Thành phố</label>
<p id="city-hint">Nhập địa phương đang cư trú.</p>
<input
  id="city-old"
  name="city"
  aria-describedby="city-hint">
~~~

Một script đổi `input.id = "city-new"` nhưng không đổi label. Hãy nêu lỗi và sửa. Giải thích vì sao input nhận được focus và có value **không đồng nghĩa** đã có accessible name đúng.

### Bài 10 — Trang HTML chịu lỗi

Viết một trang nhỏ có:

- `<!doctype html>`, `<html lang="vi">`, `<meta charset="utf-8">`.
- `<h1>`, một đoạn mô tả.
- Form GET với `<label>`, `<input name="q">` và `<button type="submit">`.
- Link tới danh mục tài liệu.
- JS tùy chọn đọc `input.value` và hiển thị **số ký tự** bằng `textContent`.
- Không dùng JS để gửi form.
- Khi tắt JS/CSS, nội dung và luồng gửi cốt lõi vẫn dùng được nếu backend có route.

### Bài 11 — Tìm lỗi tổng hợp

Đọc code:

~~~html
<form action="/dang-ky" method="post">
  <input id="name" value="An">
  <input
    id="receive"
    type="checkbox"
    name="receive"
    checked="false">
  <button id="send" disabled="false">Gửi</button>
</form>
~~~

~~~js
const name = document.getElementById("name");
const receive = document.getElementById("receive");
const send = document.getElementById("send");

console.log(name.getAttribute("value"));
console.log(receive.hasAttribute("checked"));
console.log(send.disabled);
~~~

Chỉ ra tối thiểu **sáu** vấn đề khi dùng mã trên trong một form đăng ký thực. Đề xuất HTML đúng và cách đọc state hiện tại.

## 17. Gợi ý tự đối chiếu

<details>
<summary>Mở đáp án tham khảo cho các bài thực hành</summary>

**Bài 1:** Sau `alias.value = "Bình"`, attribute/defaultValue vẫn `"An"` và current value là `"Bình"`. Đặt `defaultValue = "Chi"` cập nhật attribute mặc định, **không nhất thiết ghi đè current value đã dirty**. Form thường dùng current value `"Bình"`.

**Bài 2:** `b1.disabled === true`, `b2.required === true`, `b3.defaultChecked === true`; nếu chưa tương tác, `b3.checked` thường true. Để enabled, **bỏ `disabled`**; để không chọn mặc định, **bỏ `checked`**. Chuỗi `"false"` không đổi quy tắc hiện diện của boolean attribute.

**Bài 3:** Sau bỏ chọn: `hasAttribute("checked") === true`; `defaultChecked === true`; `checked === false`; `matches(":checked") === false`; trong form, `FormData.has("updates") === false`. Khi reset, checked thường quay về true theo mặc định.

**Bài 4:** `getAttribute("href")` trả `"../huong-dan"`. URL resolve là `https://example.org/huong-dan` theo base URL đã nêu. Nếu có `<base href="https://cdn.example.org/docs/">`, cùng chuỗi href có thể resolve thành `https://cdn.example.org/huong-dan`. Với URL gốc ở thư mục `/docs/`, `../huong-dan` đi lên một cấp. Hãy dùng `new URL(value, document.baseURI)` khi cần kiểm tra logic điều hướng.

**Bài 5 — Một lời giải:**

~~~js
const unit = document.getElementById("unit");

const progress = Number(unit.dataset.progress);
const validProgress =
  Number.isFinite(progress) &&
  progress >= 0 &&
  progress <= 100;

const completed = unit.dataset.completed === "true";

unit.dataset.completed = "true";
delete unit.dataset.progress;
~~~

`"false"` vẫn là chuỗi truthy, nên `Boolean("false")` không có nghĩa false.

**Bài 6:** `getAttribute("style")` thường null và `style.color` thường `""` vì không có inline CSS. `getComputedStyle(banner).color` là giá trị màu đã tính từ `.notice` nếu không bị quy tắc khác ghi đè, thường được serialize thành RGB. Cập nhật:

~~~js
const banner = document.getElementById("banner");

banner.classList.add("active");
banner.classList.remove("notice");
~~~

Computed color có thể đổi do cascade, trong khi inline style vẫn không có giá trị.

**Bài 7:** `data.get("full")` trả `"Bình"`; `data.has("choice")` false; `data.has("blocked")` false. FormData thu **trạng thái hiện tại**; checkbox bỏ chọn và input disabled không tạo cặp tên/giá trị.

**Bài 8:** Gán `watch.value` và `setAttribute` không tự bắn `input` event như thao tác gõ. Sau `watch.value = "B"`, giá trị đã dirty, nên `setAttribute("value","C")` thường đổi mặc định/attribute thành `"C"` nhưng current `watch.value` vẫn `"B"`. MutationObserver trên attributes có thể nhận lần `setAttribute`, không phải thay property current value. Tạo một hàm `updatePreview()` và gọi ở cả listener và nơi script thay dữ liệu.

**Bài 9:** Nhãn `for="city-old"` không còn trỏ tới `id="city-new"`. Sửa bằng cách giữ ID cũ hoặc cập nhật `label.htmlFor = "city-new"`, đồng thời rà soát mọi IDREF khác. Kiểm tra accessible name từ label trong Accessibility Inspector.

**Bài 10 — Khung HTML:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tìm tài liệu</title>
  </head>
  <body>
    <main>
      <h1>Tìm tài liệu HTML</h1>
      <p>Nhập từ khóa để tìm một bài học.</p>

      <form action="/tim-kiem" method="get">
        <label for="search-term">Từ khóa</label>
        <input id="search-term" name="q" type="search">
        <button type="submit">Tìm tài liệu</button>
      </form>

      <p>
        <a href="/danh-muc">Xem danh mục đầy đủ</a>
      </p>

      <p id="count" role="status">
        Có thể tìm bằng nút “Tìm tài liệu”
        mà không cần JavaScript.
      </p>
    </main>

    <script>
      const input = document.getElementById("search-term");
      const count = document.getElementById("count");

      function showCount() {
        count.textContent =
          "Số ký tự hiện tại: " + input.value.length;
      }

      input.addEventListener("input", showCount);
      showCount();
    </script>
  </body>
</html>
~~~

Các URL `/tim-kiem` và `/danh-muc` là minh họa, cần có route thật. JS chỉ tăng cường phần đếm ký tự.

**Bài 11 — Những vấn đề cần sửa:**

1. Trường tên thiếu `<label>`.
2. Trường tên thiếu `name` nên không gửi như field.
3. Dùng `getAttribute("value")` để đọc tên hiện tại là sai khi người dùng đã sửa.
4. `checked="false"` vẫn làm checkbox mặc định checked.
5. `hasAttribute("checked")` không phản ánh checkbox đã bỏ chọn.
6. `disabled="false"` vẫn làm nút submit disabled.
7. Nút cần `type="submit"` rõ ràng và không bị vô hiệu hóa ngoài ý muốn.
8. Checkbox cần nhãn nhìn thấy rõ; server phải kiểm tra dữ liệu.
9. Có thể cần hướng dẫn riêng về lựa chọn nhận tin và quyền riêng tư.

Khung sửa:

~~~html
<form action="/dang-ky" method="post">
  <label for="name-good">Họ và tên</label>
  <input
    id="name-good"
    name="full_name"
    value="An"
    required>

  <label>
    <input
      id="receive-good"
      type="checkbox"
      name="receive"
      value="yes">
    Nhận tin
  </label>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

~~~js
const nameField = document.getElementById("name-good");
const receive = document.getElementById("receive-good");

console.log(nameField.value);  // tên đang nhập
console.log(receive.checked);  // trạng thái chọn hiện tại
~~~

</details>

## 18. Ghi nhớ

- **Content attribute** nằm trong markup/attribute map của phần tử, đọc bằng `getAttribute()`; **DOM property** là giao diện JavaScript của đối tượng đang sống.
- `getAttribute()` trả **string hoặc null**, không tự chuyển `"false"` thành boolean hay `"75"` thành number. `hasAttribute()` kiểm tra **sự hiện diện**.
- Nhiều property **reflect** attribute nhưng có thể **đổi tên, chuyển kiểu, chuẩn hóa hoặc fallback**: `className`, `htmlFor`, `disabled`, `href`, `type`...
- Với **boolean HTML attributes**, sự hiện diện là bật: `disabled="false"` vẫn disabled. Đừng áp dụng quy tắc đó cho trạng thái ARIA `aria-expanded="false"`.
- `input.value` là **giá trị hiện tại**, `input.defaultValue` là **mặc định từ attribute `value`**; `checked` là trạng thái chọn hiện tại, `defaultChecked` gắn với attribute `checked`.
- `textarea.value` lấy nội dung đang nhập; `textarea.defaultValue` gắn với text mặc định của textarea. `option.selected` khác `option.defaultSelected`.
- `indeterminate`, `document.activeElement`, `input.validity` và các property khác **không có content attribute một-một**.
- `dataset` ánh xạ `data-*` thành chuỗi; `classList` thao tác token class; `style` quản lý inline CSS, **không phải toàn bộ computed style**.
- `FormData` dùng **trạng thái hiện tại và điều kiện gửi**; checkbox bỏ chọn, input disabled hoặc field thiếu `name` thường không tạo cặp dữ liệu.
- `MutationObserver` quan sát DOM/attribute mutation, **không tự thấy mọi thay đổi current value**; dùng `input`/`change` cho tương tác và đồng bộ giao diện khi script đặt property.
- `outerHTML`, View Source và Elements **không phải bản sao đầy đủ của runtime state**. Dùng Console, FormData và Accessibility Tree để kiểm tra đúng điều cần biết.
- Giữ HTML có ngữ nghĩa, label và form native; JavaScript tăng cường thay vì là điều kiện duy nhất để thao tác. Khi CSS/JS lỗi, người dùng vẫn có đường đọc và gửi cơ bản.
- Đừng tin dữ liệu DOM để xác thực quyền; escape/validate đúng ngữ cảnh, tránh `innerHTML` với dữ liệu không tin cậy và kiểm tra lại trên server.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Common DOM interfaces, reflecting content attributes](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes)
- [WHATWG HTML Living Standard — The input element and dirty value/checkedness flags](https://html.spec.whatwg.org/multipage/input.html#the-input-element)
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [WHATWG DOM Standard — Element attributes](https://dom.spec.whatwg.org/#interface-element)
- [MDN — HTML attribute reference: Content versus IDL attributes](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes)
- [MDN — Element.getAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getAttribute)
- [MDN — Element.hasAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasAttribute)
- [MDN — HTMLElement.dataset](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dataset)
- [MDN — Element.classList](https://developer.mozilla.org/en-US/docs/Web/API/Element/classList)
- [MDN — HTMLElement.style](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/style)
- [MDN — HTMLInputElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value)
- [MDN — HTMLInputElement.defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultValue)
- [MDN — HTMLInputElement.checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked)
- [MDN — HTMLInputElement.defaultChecked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultChecked)
- [MDN — HTMLInputElement.indeterminate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/indeterminate)
- [MDN — HTMLTextAreaElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value)
- [MDN — HTMLSelectElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [MDN — MutationObserver](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver)
- [MDN — Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Form Labels](https://www.w3.org/WAI/tutorials/forms/labels/)


