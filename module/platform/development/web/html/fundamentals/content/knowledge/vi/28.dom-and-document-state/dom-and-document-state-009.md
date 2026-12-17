# Theo dõi DOM động để giữ ngữ nghĩa, focus và dữ liệu nhập khi thay HTML fragment

Trong chương **DOM và trạng thái tài liệu** của **WEB_HTML**, nội dung không nhất thiết đứng yên sau lần tải đầu. Một trang có thể thay kết quả tìm kiếm, thêm hàng vào bảng, trả thông báo lỗi cho biểu mẫu hoặc nạp lại một phần nội dung mà **không tải lại toàn bộ tài liệu**. Những cập nhật này giúp giao diện phản hồi nhanh, nhưng cũng dễ làm mất **ngữ nghĩa HTML**, **vị trí focus** và **dữ liệu người dùng đang nhập**.

Ví dụ, ứng dụng thay toàn bộ `innerHTML` của một vùng chỉ để sửa dòng trạng thái. Ô nhập có thể trông giống hệt trước, nhưng nó đã bị thay bằng **một Node mới**: giá trị người dùng vừa gõ, con trỏ và focus có thể biến mất. Nút mới có cùng `id` cũng không tự có event listener của nút cũ. Nếu heading hoặc mô tả dùng làm đích của `aria-labelledby` và `aria-describedby` bị xóa, người dùng công nghệ hỗ trợ có thể mất thông tin cần thiết.

Bài học này giới thiệu cách thiết kế và **theo dõi thay đổi DOM có chủ đích**. Bạn sẽ học khi nào nên cập nhật một nút đang tồn tại, khi nào có thể thay HTML fragment, cách dùng `DocumentFragment`, `MutationObserver`, `document.activeElement` và các sự kiện biểu mẫu, đồng thời kiểm tra kết quả bằng bàn phím, Accessibility Tree và khi JavaScript tải chậm hoặc gặp lỗi. Mục tiêu là giữ tài liệu HTML **đúng ngữ nghĩa, dễ tiếp cận và có phương án dự phòng hữu ích**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML nguồn**, cây DOM hiện hành và **danh tính của một đối tượng Node**.
2. Giải thích vì sao thay `innerHTML`, `outerHTML` hoặc các nút con có thể làm mất state dù markup mới trông giống hệt.
3. Chọn **ranh giới cập nhật nhỏ nhất** để giữ form, input, heading và vùng thông báo ổn định.
4. Tạo nội dung mới bằng `createElement()`, `textContent`, `DocumentFragment` và `replaceChildren()`.
5. Bảo toàn ngữ nghĩa của danh sách, bảng, liên kết, nút, nhãn form và các tham chiếu ARIA.
6. Theo dõi focus bằng `document.activeElement`, `focusin`, và chọn chính sách focus phù hợp khi cập nhật thụ động hoặc chuyển màn hình.
7. Phân biệt **thuộc tính HTML ban đầu** với **trạng thái form hiện hành** như `input.value`, `checked` và `select.value`.
8. Biết khả năng và giới hạn của `FormData` khi cần lưu/khôi phục dữ liệu.
9. Dùng `MutationObserver` để giám sát thêm/xóa nút và đổi thuộc tính, không nhầm với các sự kiện `input` hoặc focus.
10. Giữ live region ổn định, xử lý kết quả mạng đến sai thứ tự và không đưa dữ liệu không tin cậy vào HTML tùy tiện.
11. Chạy một ví dụ hoàn chỉnh và ghi lại kết quả kiểm thử bằng bàn phím, DevTools và trường hợp không có JavaScript.

## 2. DOM động, HTML fragment và danh tính nút

Một *HTML fragment* là một đoạn markup hoặc nhóm nút được dùng để thay/cập nhật một phần của tài liệu. Giả sử trang có form tìm kiếm và danh sách kết quả:

```html
<main>
  <h1>Tra cứu bài học HTML</h1>

  <form id="search-form">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" name="q">
    <button type="submit">Tìm bài học</button>
  </form>

  <p id="search-status" role="status"></p>

  <section aria-labelledby="results-heading">
    <h2 id="results-heading">Kết quả</h2>
    <ul id="results">
      <li><a href="/html">HTML cơ bản</a></li>
    </ul>
  </section>
</main>
```

Nếu dữ liệu kết quả đổi, ứng dụng chỉ cần thay các mục `li` bên trong `ul#results`. **Không có lý do mặc định để thay form, input hoặc heading.**

### 2.1. Một nút mới không kế thừa trạng thái của nút cũ

```js
const host = document.createElement("div");
host.innerHTML = '<input id="test" value="Giá trị gốc">';

const oldInput = host.querySelector("input");
oldInput.value = "Người dùng đã sửa";

host.innerHTML = '<input id="test" value="Giá trị gốc">';

const newInput = host.querySelector("input");
console.log(oldInput === newInput); // false
console.log(newInput.value);        // "Giá trị gốc"
```

Hai input có cùng `id`, cùng dạng HTML, nhưng **không phải cùng đối tượng DOM**. Chỉ `id` giống nhau không đủ để bảo toàn dữ liệu.

Những gì có thể mất khi nút đang sử dụng bị thay:

| Trạng thái hoặc liên kết | Rủi ro sau khi thay Node |
|---|---|
| Focus bàn phím | Phần tử đang focus bị tháo khỏi DOM, focus có thể mất. |
| Giá trị input và textarea | Giá trị hiện hành không còn nếu markup mới chứa giá trị cũ. |
| Checkbox/radio/select | Lựa chọn có thể trở về mặc định. |
| Caret/selection | Vị trí con trỏ và vùng chọn có thể mất. |
| Event listener gắn trực tiếp | Nút mới không tự nhận listener của nút cũ. |
| Scroll của vùng con | Vị trí cuộn có thể trở về đầu khi scroll container bị thay. |
| Quan hệ nhãn và ARIA | ID bị xóa, trùng hoặc đổi khiến tham chiếu hỏng. |
| Nội dung đang được đọc | Công nghệ hỗ trợ có thể mất ngữ cảnh sau thay cấu trúc lớn. |

**Không phải mọi lần thay một node đều gây ra mọi lỗi**. Kết quả tùy vùng bị thay, trạng thái focus, browser và framework. Điều cần nhớ là **việc giữ hình thức giống nhau không bảo đảm giữ danh tính hay state**.

### 2.2. Cách cập nhật quyết định phạm vi tác động

| API | Tác dụng chính | Điều cần lưu ý |
|---|---|---|
| `textContent` | Đổi text của nút/vùng. | Đổi toàn `element.textContent` cũng có thể thay các nút con; hãy chọn đúng phạm vi. |
| `setAttribute()` | Đổi thuộc tính của phần tử hiện có. | Đồng bộ ARIA/HTML state có ý nghĩa, không thay thế quản lý form properties. |
| `append()` | Thêm hoặc chuyển các nút vào vùng. | Node có sẵn thường được **di chuyển**, không clone. |
| `replaceChildren()` | Thay danh sách con của một container. | Container vẫn là Node cũ; những con bị thay là Node khác. |
| `innerHTML = ...` | Parse HTML string rồi thay các con. | Rủi ro mất state và XSS nếu input không tin cậy. |
| `outerHTML = ...` | Thay chính element bằng markup parse. | Có thể xóa cả landmark hoặc listener gắn vào wrapper. |
| `replaceWith()` | Thay một node bằng node khác. | Listener/focus/state của node cũ không tự chuyển. |

**Nguyên tắc:** cập nhật *ít nút nhất có thể*, đặc biệt không thay điều khiển người dùng đang sử dụng.

## 3. Ranh giới cập nhật: giữ form, heading và live region ổn định

Ví dụ trang cập nhật phần kết quả sau khi người dùng nhập email:

```html
<form id="register" action="/dang-ky" method="post">
  <label for="email">Email liên hệ</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi đăng ký</button>
</form>

<p id="status" role="status"></p>

<section aria-labelledby="result-heading">
  <h2 id="result-heading">Thông tin phản hồi</h2>
  <div id="result-content"></div>
</section>
```

Nếu chỉ có phản hồi thay đổi:

```js
const status = document.getElementById("status");
const content = document.getElementById("result-content");

const paragraph = document.createElement("p");
paragraph.textContent = "Đã có thông tin mới về đăng ký.";

content.replaceChildren(paragraph);
status.textContent = "Đã cập nhật thông tin phản hồi.";
```

Những nút **không bị thay** gồm form, input email, button submit, heading và vùng status.

### 3.1. Khi nào thay rộng là hợp lý?

Có thể cần thay toàn bộ một vùng khi người dùng **đổi bước trong wizard**, **chuyển route** hoặc **mở một màn hình hoàn toàn khác**. Khi đó phải xem đây là **chuyển ngữ cảnh**, không phải cập nhật thụ động.

Checklist khi thay màn hình:

- Cấu trúc mới có heading và landmark hợp lý.
- Các trường cần giữ dữ liệu được bảo toàn bằng state được quản lý.
- Focus chuyển đến điểm bắt đầu mới theo thiết kế.
- Nếu là điều hướng SPA, URL/lịch sử và `document.title` được đồng bộ.
- Người dùng không nhận một thông báo “Đã hoàn thành” nếu server chưa xác nhận.

**Đừng tự chuyển focus lên đầu trang mỗi khi một danh sách nhỏ thay đổi.** Thay đổi dữ liệu thụ động và điều hướng sang màn hình mới cần chính sách khác nhau.

### 3.2. Cập nhật thông báo lỗi mà không remount input

```html
<label for="contact-email">Email liên hệ</label>
<input id="contact-email"
       name="email"
       type="email"
       aria-describedby="email-hint">
<p id="email-hint">Nhập địa chỉ có thể nhận phản hồi.</p>
```
```js
const input = document.getElementById("contact-email");
const hint = document.getElementById("email-hint");

// Khi quy tắc kiểm tra xác định email sai:
input.setAttribute("aria-invalid", "true");
hint.textContent =
  "Email chưa hợp lệ. Hãy kiểm tra và nhập lại.";
```

Input cũ còn nguyên. Lỗi bằng chữ vẫn được nối với ô bằng `aria-describedby`. Nếu dùng validation bằng JavaScript, cần cập nhật lại trạng thái `aria-invalid` và thông điệp khi người dùng sửa xong.

## 4. Dựng fragment đúng ngữ nghĩa bằng DOM API

`DocumentFragment` là vùng chứa tạm các nút. Khi dùng `replaceChildren(fragment)`, **những nút con trong fragment** được chuyển vào vùng đích; DocumentFragment không tạo thêm wrapper vào DOM hiển thị.

```html
<section aria-labelledby="lesson-heading">
  <h2 id="lesson-heading">Bài học được đề xuất</h2>
  <ul id="lesson-list"></ul>
</section>
```
```js
const items = [
  { title: "HTML ngữ nghĩa", href: "/bai-hoc/semantic-html" },
  { title: "Biểu mẫu HTML", href: "/bai-hoc/forms" }
];

const list = document.getElementById("lesson-list");
const fragment = document.createDocumentFragment();

for (const item of items) {
  const li = document.createElement("li");
  const a = document.createElement("a");

  a.href = item.href;
  a.textContent = item.title;

  li.append(a);
  fragment.append(li);
}

list.replaceChildren(fragment);
```

DOM mới có cấu trúc:

```text
section
├── h2#lesson-heading
└── ul#lesson-list
    ├── li
    │   └── a
    └── li
        └── a
```

Các liên kết vẫn là `a[href]`, dùng được bằng Tab và Enter. Danh sách vẫn có `ul`/`li`; heading không bị xóa. Các URL là minh họa và cần tồn tại trong website thực.

### 4.1. Có thể dùng `<template>` để tạo cấu trúc cố định

```html
<template id="item-template">
  <li><a href="#"></a></li>
</template>

<ul id="items"></ul>
```
```js
const template = document.getElementById("item-template");
const destination = document.getElementById("items");
const fragment = document.createDocumentFragment();

for (const item of [
  { title: "Cấu trúc tài liệu", url: "/html/structure" },
  { title: "Biểu mẫu", url: "/html/forms" }
]) {
  const clone = template.content.cloneNode(true);
  const link = clone.querySelector("a");
  link.href = item.url;
  link.textContent = item.title;
  fragment.append(clone);
}

destination.replaceChildren(fragment);
```

Đây là **template tĩnh tin cậy**, còn văn bản được đưa vào bằng `textContent`. Việc dùng `cloneNode(true)` không đồng nghĩa các listener từng được gắn vào một bản khác sẽ được copy.

### 4.2. Giữ các phần tử chứa ID quan trọng

Cấu trúc có thể phụ thuộc vào quan hệ:

| Quan hệ | Ví dụ | Lỗi khi fragment thay |
|---|---|---|
| Label → input | `for="email"` ↔ `id="email"` | Nhãn không trỏ được tới điều khiển. |
| Heading đặt tên vùng | `aria-labelledby="results-title"` | Vùng bị mất tên vì heading không còn. |
| Mô tả trường | `aria-describedby="email-help"` | Input không còn mô tả/lỗi phù hợp. |
| Điều khiển vùng | `aria-controls="panel-1"` | Vùng đích thay đổi hoặc ID không còn. |
| Liên kết fragment | `href="#details"` → `id="details"` | Không còn đích điều hướng trong trang. |
| Tiêu đề bảng | `th[scope]`, `headers`/`id` | Quan hệ hàng/cột có thể sai. |

Nên giữ ID ổn định khi cùng một nội dung/điều khiển vẫn tồn tại, đồng thời bảo đảm **ID duy nhất** trong tài liệu. Đừng thêm một fragment có `id="email"` vào trang đã có `id="email"` mà chưa xử lý xung đột.

### 4.3. Ngữ nghĩa không phải hiệu ứng CSS

- Danh sách bài học → dùng `ul`/`li`.
- Dữ liệu theo hàng/cột → dùng `table` với `caption` và tiêu đề phù hợp.
- Điều hướng → dùng `a[href]`.
- Hành động → dùng `button`.
- Form → dùng `label`, `input`, `select`, `textarea`.
- Vùng có nội dung chính hoặc phần độc lập → dùng heading/landmark phù hợp.

Đừng thay fragment bằng những `div` trông đúng nhờ CSS nhưng làm mất cấu trúc mà công nghệ hỗ trợ cần.

## 5. Focus và chính sách sau cập nhật

### 5.1. Quan sát phần tử đang focus

```js
console.log(document.activeElement);
console.log(document.activeElement?.id);
```

Trong tài liệu thông thường, `document.activeElement` cho biết phần tử đang focus ở cấp tài liệu. Với Shadow DOM, nó có thể chỉ vào **shadow host**, cần xét `host.shadowRoot.activeElement` khi shadow root truy cập được.

```js
const region = document.getElementById("results-region");

region.addEventListener("focusin", event => {
  console.log("Focus đi vào:", event.target);
});

region.addEventListener("focusout", event => {
  console.log("Focus rời khỏi:", event.target);
});
```

`focusin` và `focusout` nổi bọt trong DOM thông thường, nên listener ở ancestor ổn định có thể theo dõi cả những con mới được tạo. **Không coi focusout là bằng chứng người dùng tự rời trường**: có thể chính ứng dụng xóa nút đang focus.

### 5.2. Quy tắc cho cập nhật thụ động

Nếu người dùng vừa bấm “Lọc kết quả”:

- Giữ input và nút submit.
- Chỉ thay danh sách kết quả.
- Giữ focus trên nút hoặc điều khiển mà người dùng đang dùng.
- Thông báo số lượng qua vùng `role="status"` ổn định.
- Cho người dùng Tab tới các kết quả mới khi muốn.

**Không tự focus heading mỗi lần một từ khóa đổi**, vì điều đó buộc người dùng phải quay lại input liên tục.

### 5.3. Quy tắc cho chuyển màn hình

Nếu người dùng chuyển từ “Bước 1” sang “Bước 2”, ứng dụng có thể cần focus đến heading mới:

```html
<main id="main">
  <h1 id="step-heading" tabindex="-1">Bước 2: Chọn khóa học</h1>
  <p>Vui lòng chọn khóa học phù hợp.</p>
</main>
```
```js
// Chỉ chạy sau khi đã cập nhật màn hình sang bước 2:
const heading = document.getElementById("step-heading");
heading?.focus();
```

`tabindex="-1"` cho phép focus theo chương trình nhưng không thêm heading vào thứ tự Tab thông thường. Nếu đây là client-side navigation, còn cần đồng bộ URL, tiêu đề document và khả năng dùng Back/Forward theo thiết kế.

### 5.4. Khôi phục focus khi bắt buộc thay vùng chứa nó

Ví dụ **đồng bộ**, có khóa ID ổn định:

```js
const panel = document.getElementById("panel");
const activeBefore = document.activeElement;
const wasInside = panel.contains(activeBefore);
const focusedId = wasInside ? activeBefore.id : "";

// newFragment là DocumentFragment đã được tạo từ nguồn phù hợp.
panel.replaceChildren(newFragment);

if (wasInside && focusedId) {
  const replacement = document.getElementById(focusedId);

  if (replacement && panel.contains(replacement)) {
    replacement.focus({ preventScroll: true });
  }
}
```

Đây là **mẫu ý tưởng**, không phải giải pháp focus đầy đủ. Nó giả định `newFragment` đã tồn tại, ID duy nhất, phần tử mới **cùng vai trò và ý nghĩa**, và thay thế **không có thời gian chờ bất đồng bộ**. Nếu đang chờ mạng, người dùng có thể đã Tab đi nơi khác: không được cưỡng ép focus về một vị trí cũ.

Ngoài ra, khôi phục focus **không tự khôi phục caret, selection, giá trị form hoặc scroll**. Ưu tiên cao nhất vẫn là **không thay nút đang focus khi không cần**.

### 5.5. Giữ dấu focus nhìn rõ

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Một trang có thể giữ focus về mặt DOM nhưng người dùng không biết vị trí nếu CSS xóa outline. Kiểm tra ở màn hình hẹp, mức zoom cao và khi có header cố định.

## 6. Giá trị form hiện hành khác thuộc tính trong HTML

### 6.1. `input.value` và `defaultValue`

```html
<label for="full-name">Họ và tên</label>
<input id="full-name" name="fullName" value="Nguyễn An">
```
```js
const input = document.getElementById("full-name");
input.value = "Nguyễn Bình";

console.log(input.value);                 // "Nguyễn Bình"
console.log(input.defaultValue);          // "Nguyễn An"
console.log(input.getAttribute("value")); // "Nguyễn An"
```

Với input văn bản, `value` property phản ánh giá trị hiện hành; thuộc tính HTML ban đầu và `defaultValue` phản ánh giá trị mặc định. Nếu dùng markup cũ để dựng lại input, dữ liệu “Nguyễn Bình” có thể bị mất.

### 6.2. Checkbox, radio và select

```html
<input id="newsletter" type="checkbox" name="newsletter" checked>
<label for="newsletter">Nhận bản tin</label>

<label for="course">Khóa học</label>
<select id="course" name="course">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
</select>
```
```js
const checkbox = document.getElementById("newsletter");
const course = document.getElementById("course");

checkbox.checked = false;
course.value = "css";

console.log(checkbox.checked);        // false
console.log(checkbox.defaultChecked); // true
console.log(course.value);            // "css"
```

Trạng thái chọn là `checked`/`select.value`/`selectedOptions`, không nhất thiết giống thuộc tính `checked` hoặc `selected` trong markup ban đầu.

### 6.3. Textarea và caret

```html
<label for="note">Ghi chú</label>
<textarea id="note" name="note">Nội dung ban đầu</textarea>
```
```js
const note = document.getElementById("note");

note.value = "Đang viết ghi chú\nDòng thứ hai";

console.log(note.value);
console.log(note.selectionStart);
console.log(note.selectionEnd);
console.log(note.selectionDirection);
```

Khi `textarea` đang nhận focus, người dùng không chỉ cần giữ text mà còn cần **vị trí đang sửa**. `selectionStart`, `selectionEnd` và `setSelectionRange()` có thể hữu ích trong tình huống phải thay, nhưng chỉ áp dụng đúng loại điều khiển có hỗ trợ. Không dùng `setSelectionRange()` trên mọi input như checkbox, date hoặc number.

### 6.4. Ưu tiên giữ nguyên input thay vì snapshot vô cớ

Nếu yêu cầu chỉ đổi hướng dẫn dưới ô:

```js
document.getElementById("note-help").textContent =
  "Hãy nêu một ví dụ cụ thể về vấn đề gặp phải.";
```

Khi đó không cần lưu state, không cần restore caret và không cần gắn focus lại. **Không đụng tới nút đang được sử dụng** thường là giải pháp đơn giản và đáng tin cậy nhất.

## 7. Khi bắt buộc dựng lại form: quản lý dữ liệu có chọn lọc

### 7.1. `FormData` chỉ mô tả dữ liệu tham gia gửi form

```html
<form id="preferences">
  <label for="display-name">Tên hiển thị</label>
  <input id="display-name" name="displayName">

  <input id="news" name="newsletter" type="checkbox" value="yes">
  <label for="news">Nhận bản tin</label>
</form>
```
```js
const form = document.getElementById("preferences");
const data = new FormData(form);

console.log(data.get("displayName"));
console.log(data.has("newsletter"));
```

`FormData` có giới hạn quan trọng:

- Checkbox **không chọn** thường không tạo entry.
- Control `disabled` thông thường không có trong dữ liệu gửi.
- Nhiều control cùng `name` có thể tạo **nhiều giá trị**; cần `getAll()` khi phù hợp.
- FormData **không lưu focus, caret, selection, scroll hoặc trạng thái chi tiết của mọi widget**.
- File input có thể tạo giá trị `File`, nhưng **không được khôi phục đường dẫn tệp vào input mới một cách tùy tiện**.

FormData là công cụ cho **dữ liệu form**, không phải bản sao toàn bộ trạng thái giao diện.

### 7.2. Snapshot trạng thái không nhạy cảm

```js
const nameInput = document.getElementById("display-name");
const newsInput = document.getElementById("news");

const snapshot = {
  displayName: nameInput.value,
  newsletter: newsInput.checked
};

// Giả định form mới đã được render và có cùng ID:
const newName = document.getElementById("display-name");
const newNews = document.getElementById("news");

newName.value = snapshot.displayName;
newNews.checked = snapshot.newsletter;
```

Đây chỉ là ví dụ về **hai property hiện hành**. Nếu form mới được render bất đồng bộ, phải lấy reference mới **sau khi render**; nếu ID bị đổi hoặc trùng, kết quả có thể sai. Đoạn mã không khôi phục focus/caret.

### 7.3. Phục hồi selection của textarea khi thật sự cần

```js
const oldNote = document.getElementById("note");

const snapshot = {
  value: oldNote.value,
  start: oldNote.selectionStart,
  end: oldNote.selectionEnd,
  direction: oldNote.selectionDirection
};

// Sau khi textarea mới đã được tạo:
const newNote = document.getElementById("note");

if (newNote instanceof HTMLTextAreaElement) {
  newNote.value = snapshot.value;
  newNote.setSelectionRange(
    snapshot.start,
    snapshot.end,
    snapshot.direction || "none"
  );
}
```

Thao tác này **không tự chuyển focus** tới textarea mới. Hãy kết hợp chính sách focus dựa trên ngữ cảnh, thay vì luôn gọi `focus()` bất kể người dùng đang làm gì.

### 7.4. Không lưu dữ liệu nhạy cảm chỉ để “giữ form”

- Không ghi mật khẩu, mã xác thực hoặc dữ liệu thanh toán vào Console.
- Không lưu dữ liệu nhạy cảm vào `localStorage` một cách tùy tiện.
- Tránh thay file input khi người dùng đã chọn tệp.
- Nếu form nhiều bước cần sống qua reload, thiết kế lưu trạng thái an toàn theo yêu cầu hệ thống và server.
- Khi mạng lỗi, ưu tiên giữ thông tin không nhạy cảm **trong các điều khiển hiện có** để người dùng sửa hoặc thử lại.

## 8. Thông báo thay đổi cho công nghệ hỗ trợ

### 8.1. Vùng `role="status"` giữ ổn định

```html
<form id="filter-form">
  <label for="query">Từ khóa</label>
  <input id="query" name="q">
  <button type="submit">Lọc</button>
</form>

<p id="filter-status" role="status"></p>

<section aria-labelledby="filter-results-heading">
  <h2 id="filter-results-heading">Kết quả</h2>
  <ul id="filter-results"></ul>
</section>
```
```js
const status = document.getElementById("filter-status");

// Sau khi danh sách kết quả đã thực sự được cập nhật:
status.textContent = "Đã tìm thấy 4 bài học phù hợp.";
```

`role="status"` có ngữ nghĩa **live region lịch sự (polite)** trong những môi trường hỗ trợ. Trình đọc màn hình có thể thông báo thay đổi mà không cướp focus. **Nên tạo vùng status từ trước**, sau đó thay text, thay vì tạo và xóa chính live region ngay trong một lượt cập nhật.

Không phải mọi trình đọc màn hình đều công bố y hệt nhau. Cần kiểm thử trên môi trường mục tiêu.

### 8.2. Phân biệt cập nhật thường và lỗi quan trọng

| Thay đổi | Thiết kế thường phù hợp |
|---|---|
| Có 4 kết quả tìm kiếm | `role="status"`; giữ focus trên form hoặc nút Lọc. |
| Đang tải dữ liệu | Trạng thái chữ dễ hiểu; có thể dùng `aria-busy` trên vùng đang cập nhật khi phù hợp. |
| Đã lưu nháp | Status sau **xác nhận phù hợp**, không báo thành công ngay khi click. |
| Form trả lỗi | Lỗi bằng chữ nối đúng input; có thể dùng `role="alert"` hoặc tóm tắt lỗi có focus theo thiết kế. |
| Chuyển sang màn hình mới | Cập nhật heading, title/URL và focus theo chính sách điều hướng. |

Không đặt `role="alert"` lên **toàn bộ danh sách** khiến mọi item bị đọc lại khi kết quả thay. Không tự focus vào live region sau mỗi lần một chữ được nhập.

### 8.3. `aria-busy` không thay thông báo trạng thái

```html
<section id="result-region" aria-busy="false"
         aria-labelledby="result-heading">
  <h2 id="result-heading">Kết quả</h2>
  <ul id="result-items"></ul>
</section>
```
```js
const region = document.getElementById("result-region");

region.setAttribute("aria-busy", "true");

// Cập nhật các mục của vùng bằng DOM API...
region.setAttribute("aria-busy", "false");
```

Khi cập nhật bất đồng bộ, cần bảo đảm `aria-busy` trở về `false` trong **cả nhánh thành công và nhánh lỗi**. Thuộc tính này không tự tạo spinner, không khóa submit, không lưu dữ liệu và không xác nhận công việc đã được server thực hiện.

## 9. Theo dõi DOM với `MutationObserver`

`MutationObserver` quan sát một số thay đổi **đã xảy ra** trong cây DOM: nút con được thêm/xóa, thuộc tính đổi, hoặc dữ liệu ký tự thay đổi nếu đăng ký tùy chọn thích hợp.

### 9.1. Quan sát nút con được thêm/xóa

```js
const region = document.getElementById("result-region");

const observer = new MutationObserver(records => {
  for (const record of records) {
    if (record.type !== "childList") continue;

    console.log("Nơi đổi:", record.target);
    console.log("Thêm:", record.addedNodes.length);
    console.log("Xóa:", record.removedNodes.length);
  }
});

observer.observe(region, {
  childList: true,
  subtree: true
});

// Khi không cần quan sát nữa:
// observer.disconnect();
```

- `childList` quan sát thêm/xóa nút con.
- `subtree: true` mở rộng đến các hậu duệ.
- Callback được xử lý **bất đồng bộ theo cơ chế microtask** sau các mutation đã xảy ra; không phải một chốt chặn “trước khi xóa”.
- `disconnect()` dừng observer khi component/hệ thống không cần nữa.

### 9.2. Quan sát thuộc tính liên quan ngữ nghĩa

```js
const form = document.getElementById("register");

const observer = new MutationObserver(records => {
  for (const record of records) {
    console.log(
      "Thuộc tính đổi:",
      record.attributeName,
      "trên",
      record.target
    );
  }
});

observer.observe(form, {
  attributes: true,
  subtree: true,
  attributeFilter: [
    "aria-invalid",
    "aria-describedby",
    "hidden",
    "disabled"
  ]
});
```

Observer có thể phát hiện khi mã ứng dụng đổi `aria-invalid` hoặc `hidden`. Nhưng **nó không theo dõi mọi giá trị giao diện**.

### 9.3. Không nhầm mutation với input hoặc focus

| Điều xảy ra | Observer có đủ không? | Nên dùng gì? |
|---|---|---|
| Thêm/xóa Node | Có, khi `childList` đúng phạm vi. | `MutationObserver`. |
| Đổi `aria-invalid` | Có, với `attributes`. | `MutationObserver`. |
| Text node đổi | Có thể, với `characterData` hoặc `childList` tùy thao tác. | Observer với options phù hợp. |
| Người dùng gõ vào input | **Không đủ**. | Sự kiện `input` hoặc `change`. |
| Script gán `input.value` | **Không nhất thiết tạo mutation hay input event**. | Đồng bộ state ngay trong mã gán giá trị. |
| Focus di chuyển | **Không đủ**. | `focusin`, `focusout`, `document.activeElement`. |
| Selection/caret đổi | **Không đủ**. | API selection thích hợp; tránh thay control đang nhập. |
| Nội dung Shadow DOM | Không tự đi xuyên mọi shadow root. | Quan sát đúng shadow root có thể truy cập hoặc API của component. |
| Tên truy cập đã đúng | Không thể kết luận. | Accessibility Tree và kiểm thử công nghệ hỗ trợ. |

### 9.4. Không dùng observer như bộ “tự sửa” mọi lỗi

Nếu callback cứ thêm nút vào vùng đang quan sát, nó có thể tạo ra **mutation mới** liên tục. Hãy dùng observer cho quan sát/chẩn đoán, hoặc có logic điều kiện dừng rõ ràng nếu thật sự phải sửa trong callback.

Tránh quan sát **toàn bộ document** với mọi loại mutation ở production khi chỉ quan tâm một list nhỏ. Phạm vi quá rộng có thể gây chi phí xử lý lớn và log khó đọc.


## 10. Event delegation giúp nút mới vẫn có hành vi

Khi đặt `addEventListener()` trực tiếp lên một nút, listener thuộc về **chính đối tượng nút ấy**. Nó không tự chuyển sang nút mới có cùng `id` hoặc class.

### 10.1. Listener trên nút cũ

```js
const button = document.getElementById("load-more");

button.addEventListener("click", () => {
  console.log("Xem thêm");
});

// Một mã khác tạo button mới và thay button cũ:
const replacement = document.createElement("button");
replacement.type = "button";
replacement.id = "load-more";
replacement.textContent = "Xem thêm";
button.replaceWith(replacement);
```

Nút mới **không có listener của nút cũ**. Không phải lỗi do `id` sai, mà do hai nút là **hai đối tượng khác nhau**.

### 10.2. Đặt listener ở vùng cha ổn định

```html
<div id="actions">
  <button type="button" data-action="load-more">
    Xem thêm bài học
  </button>
</div>
```
```js
const actions = document.getElementById("actions");

actions.addEventListener("click", event => {
  if (!(event.target instanceof Element)) return;

  const button = event.target.closest(
    'button[data-action="load-more"]'
  );

  if (!button || !actions.contains(button)) return;

  console.log("Xử lý yêu cầu nạp thêm bài học");
});
```

Vì listener nằm trên `#actions`, nó có thể nhận `click` nổi bọt từ các nút mới trong vùng đó. Đây là **event delegation**.

Đặt listener ở ancestor **sống lâu hơn các nút được thay** là một cách giảm số lần gắn event sau mỗi render. Tuy nhiên:

- Event delegation **không lưu focus, giá trị nhập hoặc selection**.
- Chỉ các event phù hợp cơ chế nổi bọt/delegation mới áp dụng đơn giản như ví dụ.
- Nếu một vùng `#actions` cũng bị thay, listener gắn vào nó vẫn mất cùng nút cũ.
- Dùng `<button>` native thay vì `div` giả nút: người dùng có thể kích hoạt button bằng các phím phù hợp mà không cần tự viết Enter/Space.

## 11. Cập nhật bất đồng bộ: kết quả cũ không được ghi đè kết quả mới

Khi một fragment được trả về từ mạng, ứng dụng có thêm rủi ro: **phản hồi đến sai thứ tự**.

```text
Người dùng tìm "HTML" ---- Request A (chậm) ----------+
                                                        |
Người dùng tìm "form" -- Request B (nhanh) -- hiển thị B |
                                                        |
                                  Request A đến muộn ---+
                                  và vô tình ghi đè B
```

Nếu response A ghi đè B, list hiển thị **không còn khớp từ khóa đang nhập** và live region có thể thông báo số lượng sai. Cần có cơ chế kiểm tra tính mới của phản hồi trước khi thay DOM.

### 11.1. Dùng mã thế hệ request

```js
let latestRequest = 0;

async function loadResults(query) {
  const requestId = ++latestRequest;
  const status = document.getElementById("status");
  const list = document.getElementById("result-items");

  status.textContent = "Đang tải bài học...";

  try {
    const response = await fetch(
      "/api/lessons?q=" + encodeURIComponent(query)
    );

    if (!response.ok) {
      throw new Error("Không nhận được phản hồi thành công.");
    }

    const items = await response.json();

    // Có request mới hơn: không thay giao diện bằng dữ liệu cũ.
    if (requestId !== latestRequest) return;

    const fragment = document.createDocumentFragment();

    for (const item of items) {
      const li = document.createElement("li");
      li.textContent = item.title;
      fragment.append(li);
    }

    list.replaceChildren(fragment);
    status.textContent =
      "Đã tìm thấy " + items.length + " bài học.";
  } catch (error) {
    if (requestId !== latestRequest) return;

    status.textContent =
      "Không tải được kết quả. Vui lòng thử lại.";
  }
}
```

Ví dụ giả định server trả về JSON là một mảng các object có trường `title`. Endpoint `/api/lessons` **chỉ minh họa**, không phải một dịch vụ có sẵn. Trong ứng dụng thật cần kiểm tra cấu trúc phản hồi, xây dựng link an toàn và có thể dùng `AbortController` để hủy yêu cầu cũ khi phù hợp.

**Điểm chính:** dù là request mới nhất, ứng dụng vẫn nên giữ form/ô từ khóa ở ngoài vùng thay. Nếu một thao tác cập nhật **không phải điều hướng sang màn hình mới**, không tự cưỡng ép focus đến danh sách sau mỗi lần tải.

### 11.2. Trạng thái đang tải và lỗi

Một cập nhật bất đồng bộ cần có cả các trạng thái:

1. **Đang tải**: người dùng biết thao tác đã được tiếp nhận.
2. **Thành công**: dữ liệu mới đã được cập nhật; thông báo đúng số lượng/điều kiện.
3. **Không có kết quả**: vẫn có văn bản rõ ràng, không chỉ một vùng rỗng.
4. **Lỗi mạng hoặc HTTP**: giữ dữ liệu đầu vào, nêu cách thử lại.
5. **Response đến muộn**: không ghi đè truy vấn mới.

Nếu đã dùng `aria-busy="true"`, phải đưa về `false` khi trạng thái cập nhật của **request hiện hành** kết thúc, kể cả lỗi. Đừng để một request cũ tắt `aria-busy` của request mới.

### 11.3. POST có hậu quả khác GET

Với tìm kiếm GET, thử lại thường ít rủi ro hơn. Với POST tạo đăng ký/đơn hàng, **mất phản hồi không chứng minh server chưa xử lý**. Không tự gửi lại vô hạn hoặc báo “chưa lưu” chắc chắn nếu request có thể đã đến server. Cần thiết kế trạng thái xác minh và chống thao tác trùng theo nghiệp vụ.

Không làm mất các trường form đã nhập chỉ vì một request bị timeout.

## 12. An toàn khi tạo fragment từ dữ liệu động

Một cách viết rất nhanh nhưng nguy hiểm:

```js
// Không chèn nội dung do người dùng hoặc nguồn không tin cậy như vậy:
results.innerHTML = "<li>" + userInput + "</li>";
```

`innerHTML` yêu cầu trình duyệt **phân tích chuỗi như HTML**, nên ký tự `<`/`>` và các thuộc tính sự kiện có thể trở thành markup hoặc hành vi không mong muốn. Đây là rủi ro **cross-site scripting (XSS)**.

### 12.1. Văn bản thì dùng `textContent`

```js
const li = document.createElement("li");
li.textContent = userInput;
results.replaceChildren(li);
```

Với `textContent`, văn bản được hiển thị như **văn bản**, không phải HTML. Cách này cũng giúp lập trình viên quyết định rõ `li`, `a`, `button` hoặc `p` nào cần có trong kết quả.

### 12.2. Nếu phải dùng HTML fragment thật từ server

Một số hệ thống render một mảnh HTML ở server rồi truyền cho client. Khi đó:

- Cần có **nguồn đáng tin cậy** và pipeline làm sạch/encode nội dung đúng ngữ cảnh.
- Có thể cân nhắc **Trusted Types**, CSP và các kỹ thuật bảo vệ XSS thích hợp cho hệ thống.
- **DOMParser không phải sanitizer**; việc parse vào tài liệu riêng không tự làm nội dung không tin cậy trở nên an toàn khi chuyển vào DOM sống.
- Phải kiểm tra **content model và ngữ nghĩa HTML sau parse**: bảng, form, heading, link, ID và ARIA.
- Không dùng `outerHTML` như cách backup mọi trạng thái: nó không lưu đầy đủ listener, focus, selection hoặc dữ liệu người dùng đã sửa.

Bảo mật HTML là một chủ đề rộng riêng; trong bài này, nguyên tắc tối thiểu là **không hy sinh an toàn để cập nhật fragment nhanh hơn**.

## 13. Ví dụ hoàn chỉnh: lọc bài học mà vẫn giữ ô nhập và focus

Ví dụ sau là một file `.html` **chạy độc lập trong trình duyệt hỗ trợ DOM API hiện đại**. Trang có ba bài học và các liên kết fragment dẫn tới phần nội dung dưới trang.

JavaScript chỉ thêm tính năng **lọc danh sách cục bộ**:

- **Không có JavaScript:** danh sách đầy đủ và các liên kết vẫn hiển thị; form lọc không hiện vì chưa có hành vi.
- **Có JavaScript:** form xuất hiện khi listener đã gắn.
- Người dùng nhập từ khóa rồi nhấn Lọc; chỉ **các `li` trong `ul`** được thay.
- Form, input, nút Lọc, heading và `role="status"` vẫn là **Node cũ**.
- Status thông báo số kết quả, không tự cướp focus.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lọc bài học HTML với DOM ổn định</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      color: #182338;
      background: #fff;
      margin: 0;
    }

    main {
      max-width: 44rem;
      margin-inline: auto;
      padding: 1rem;
    }

    form, section {
      margin-block: 1rem;
    }

    label {
      display: block;
      margin-block-end: 0.4rem;
    }

    input, button {
      font: inherit;
      padding: 0.6rem;
      max-width: 100%;
    }

    li {
      margin-block: 0.5rem;
    }

    a:focus-visible,
    input:focus-visible,
    button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Danh sách bài học HTML</h1>

    <p>
      Khi JavaScript chưa tải, danh sách bài học và
      các liên kết đến phần giải thích vẫn hoạt động.
    </p>

    <!-- Chỉ mở form khi tính năng JS sẵn sàng -->
    <form id="filter-form" hidden>
      <label for="keyword">Từ khóa bài học</label>
      <input id="keyword"
             name="keyword"
             type="search"
             autocomplete="off">
      <button type="submit">Lọc bài học</button>
    </form>

    <!-- Live region tồn tại sẵn, không bị thay -->
    <p id="status" role="status"></p>

    <section aria-labelledby="results-heading">
      <h2 id="results-heading">Các bài học phù hợp</h2>

      <!-- Giữ ul, chỉ thay các li -->
      <ul id="results-list">
        <li><a href="#lesson-structure">Cấu trúc tài liệu</a></li>
        <li><a href="#lesson-forms">Biểu mẫu HTML</a></li>
        <li><a href="#lesson-tables">Bảng dữ liệu</a></li>
      </ul>
    </section>

    <section id="lesson-structure">
      <h2>Cấu trúc tài liệu</h2>
      <p>
        Tìm hiểu doctype, html, head, body và main.
      </p>
    </section>

    <section id="lesson-forms">
      <h2>Biểu mẫu HTML</h2>
      <p>
        Tìm hiểu label, input, select và button.
      </p>
    </section>

    <section id="lesson-tables">
      <h2>Bảng dữ liệu</h2>
      <p>
        Tìm hiểu caption, th, thead và tbody.
      </p>
    </section>
  </main>

  <script>
    const lessons = [
      {
        title: "Cấu trúc tài liệu",
        href: "#lesson-structure"
      },
      {
        title: "Biểu mẫu HTML",
        href: "#lesson-forms"
      },
      {
        title: "Bảng dữ liệu",
        href: "#lesson-tables"
      }
    ];

    const form = document.getElementById("filter-form");
    const keyword = document.getElementById("keyword");
    const list = document.getElementById("results-list");
    const status = document.getElementById("status");

    function renderResults(query) {
      const normalized = query.trim().toLocaleLowerCase("vi");

      const matching = lessons.filter(lesson =>
        lesson.title.toLocaleLowerCase("vi").includes(normalized)
      );

      const fragment = document.createDocumentFragment();

      if (matching.length === 0) {
        const empty = document.createElement("li");
        empty.textContent = "Không tìm thấy bài học phù hợp.";
        fragment.append(empty);
      }

      for (const lesson of matching) {
        const li = document.createElement("li");
        const link = document.createElement("a");

        link.href = lesson.href;
        link.textContent = lesson.title;
        li.append(link);
        fragment.append(li);
      }

      // Thay các mục của list, không thay input hoặc button.
      list.replaceChildren(fragment);

      // Thay chữ của live region ổn định.
      status.textContent =
        "Đã tìm thấy " + matching.length + " bài học.";
    }

    form.addEventListener("submit", event => {
      event.preventDefault();
      renderResults(keyword.value);
    });

    // Listener đã sẵn sàng, mới cho form xuất hiện.
    form.hidden = false;
  </script>
</body>
</html>
```

### 13.1. Kiểm tra danh tính input

Mở Console và chạy:

```js
const before = document.getElementById("keyword");

// Người dùng gõ "biểu" rồi nhấn nút Lọc.
// Chạy tiếp sau khi danh sách được cập nhật:
const after = document.getElementById("keyword");

console.log(before === after); // true
console.log(after.value);      // "biểu" nếu người dùng nhập từ này
```

Input là cùng Node, vì đoạn JS chỉ thay nội dung bên trong `ul#results-list`. Không cần lưu rồi khôi phục `value` hay selection.

### 13.2. Chính sách focus của demo

Sau khi người dùng kích hoạt nút **Lọc bài học**, focus có thể tiếp tục trên nút. Vùng `role="status"` thông báo số kết quả theo mức hỗ trợ của công nghệ hỗ trợ; tiếp đó người dùng có thể nhấn Tab để đi tới link kết quả.

Không có thao tác tự focus heading kết quả, vì đây là **cập nhật một danh sách**, không phải chuyển sang một màn hình khác.

### 13.3. Vì sao form bị ẩn khi chưa có JavaScript?

Form lọc là một tính năng client-only của bài thực hành. Nếu script không chạy, **ba liên kết và ba vùng nội dung vẫn có sẵn**, còn form không hiện để tránh hứa hẹn chức năng lọc chưa hoạt động.

Trong ứng dụng thực muốn **tìm kiếm hoạt động cả khi không có JavaScript**, nên dùng form GET có `action` hợp lệ, và server xử lý truy vấn rồi trả HTML kết quả. Ví dụ trên **không xây dựng backend**; nó minh họa cách giữ DOM khi chỉ bổ sung tính năng lọc cục bộ.

### 13.4. Giới hạn của phương pháp

Các `li` và `a` được tạo lại mỗi lần lọc. Nếu một hệ thống cập nhật **tự động khi người dùng đang focus vào link kết quả**, link ấy có thể bị thay và mất focus. Demo chỉ thay list sau hành động submit từ form bên ngoài list. Với cập nhật tự động, cần giữ node đang focus/hoãn cập nhật hoặc có chính sách phục hồi phù hợp.

## 14. Kiểm tra trong Developer Tools và bằng bàn phím

### 14.1. Quan sát vùng cập nhật bằng Elements

Với demo mục 13:

1. Mở trang, chọn `input#keyword`, `ul#results-list` trong **Elements**.
2. Nhập “biểu”.
3. Nhấn **Lọc bài học**.
4. Quan sát chỉ còn liên kết “Biểu mẫu HTML”.
5. Kiểm tra input vẫn chứa “biểu”.
6. So sánh reference `before === after`.
7. Kiểm tra các `li` đã được tạo mới, còn `ul`/heading/status vẫn hiện diện.

Đừng chỉ kiểm tra ảnh chụp: hai cây DOM khác nhau có thể **trông giống hệt nhau**.

### 14.2. Kiểm tra keyboard-only

1. Tải lại trang và không dùng chuột.
2. Dùng `Tab` vào input rồi gõ một từ khóa.
3. Tab tới nút Lọc, nhấn `Enter` hoặc `Space`.
4. Kiểm tra focus vẫn nhìn thấy rõ, không quay bất ngờ về đầu tài liệu.
5. Tab sang link kết quả và nhấn Enter để tới section tương ứng.
6. Dùng `Shift+Tab` trở lại.
7. Thử không có kết quả, quan sát trạng thái và nội dung thông báo.
8. Lặp lại ở viewport hẹp hoặc mức zoom cao để tìm lỗi focus bị che.

### 14.3. Accessibility Tree và trình đọc màn hình

Kiểm tra:

- `input#keyword` có tên đến từ `label` không?
- Nút Lọc có role button và tên rõ nghĩa không?
- `section` kết quả được đặt tên bởi `h2` đúng không?
- Danh sách còn semantics list/listitem/link không?
- `p#status` còn role status khi nội dung đổi không?
- Người dùng trình đọc màn hình có nhận được thông báo số kết quả khi phù hợp không?

Một công cụ kiểm tra tự động **không thay thế** thử trên trình đọc màn hình thật và bàn phím.

### 14.4. Kiểm tra observer và input event

Đặt observer lên `ul#results-list` với `childList: true`. Sau khi nhấn Lọc, bạn nên thấy thông tin về nút được thêm/xóa.

Ngược lại, khi người dùng gõ trong `input#keyword`, sự kiện `input` phản ánh việc nhập nhưng **đó không nhất thiết là mutation của attribute `value`**. Đừng kết luận từ observer không báo gì rằng dữ liệu người dùng chưa thay đổi.

### 14.5. Tắt JavaScript và thử mạng chậm

- Tắt JavaScript và tải lại demo: danh sách tĩnh và các link fragment vẫn dùng được.
- Nếu ứng dụng thực có API, mô phỏng request chậm và lỗi HTTP; giữ dữ liệu nhập, thông báo trạng thái phù hợp.
- Không khẳng định đã lưu hoặc đã gửi server chỉ vì giao diện cập nhật xong.
- Nếu form POST bị gián đoạn, cần phân biệt **chưa nhận phản hồi** với **server chắc chắn chưa xử lý**.

## 15. Ma trận kiểm thử tối thiểu

| Mã | Tình huống | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| D01 | Thay list, giữ input | Gõ từ khóa rồi lọc | Input giữ giá trị và là Node cũ. |
| D02 | Focus trên nút | Tab rồi nhấn Lọc | Focus vẫn nhìn thấy, không nhảy về đầu trang. |
| D03 | Kết quả mới | Kiểm tra ul và li trong Elements | Ul ổn định, li có thể là Node mới. |
| D04 | Không kết quả | Lọc chuỗi không khớp | Có thông báo và dòng kết quả trống rõ nghĩa. |
| D05 | Status | Dùng công nghệ hỗ trợ | Thông báo số lượng phù hợp với môi trường hỗ trợ. |
| D06 | Label/ARIA | Xem Accessibility Tree | Tên input, section và role status đúng. |
| D07 | Dữ liệu email | Thay riêng dòng lỗi | Giá trị và focus không bị mất. |
| D08 | Checkbox/select | Chọn rồi cập nhật vùng khác | Lựa chọn vẫn giữ nếu control không bị thay. |
| D09 | Link trong vùng thay | Tự làm mới khi link focus | Không làm mất focus hoặc có giải pháp phục hồi rõ. |
| D10 | Listener | Thay button con | Delegation/listener mới hoạt động. |
| D11 | MutationObserver | Thêm/xóa li | Ghi nhận thay đổi theo options. |
| D12 | Input property | Người dùng gõ | Dùng input event, không chỉ observer. |
| D13 | Response lệch thứ tự | A chậm, B nhanh | A không ghi đè B khi đến muộn. |
| D14 | Mạng lỗi | Chặn request | Input giữ dữ liệu; có hướng thử lại. |
| D15 | Dữ liệu chứa HTML | Render text có ký tự đặc biệt | Không bị parse thành thẻ không tin cậy. |
| D16 | Không JS | Tải lại demo | Danh sách và link tĩnh vẫn dùng được. |
| D17 | Zoom/viewport hẹp | Tab và đọc kết quả | Không cắt text/focus hoặc che điều khiển. |
| D18 | Chuyển route | Thay màn hình thực sự | Heading/title/URL/focus được quản lý phù hợp. |

Đây là **kế hoạch kiểm thử**; không thể ghi “đạt” cho mọi môi trường khi chưa thực thi. Kết quả cần nêu **trình duyệt, hệ điều hành, bước thực hiện, điều quan sát và kết luận**.

## 16. Lỗi phổ biến và cách sửa

| Lỗi | Vì sao có vấn đề? | Cách khắc phục |
|---|---|---|
| Thay toàn `main.innerHTML` vì một dòng. | Form, focus, listener và landmark bị dựng lại. | Chỉ thay vùng thực sự đổi. |
| Nghĩ ID giống nhau nghĩa là Node cũ. | State/listener không tự chuyển. | So sánh Node và giữ vùng ổn định. |
| Lưu dữ liệu từ attribute `value`. | Có thể chỉ là giá trị mặc định. | Đọc `input.value` hiện hành. |
| Lưu checkbox bằng attribute `checked`. | Không phản ánh đúng lựa chọn hiện hành. | Dùng `input.checked`. |
| Xem FormData là snapshot mọi state. | Không có focus, selection và một số control. | Quản lý state theo loại điều khiển. |
| Thay file input đang chọn tệp. | Không thể khôi phục tùy tiện bằng path. | Giữ control khi có thể. |
| Lưu mật khẩu/token ở localStorage cho tiện. | Rủi ro bảo mật dữ liệu nhạy cảm. | Thiết kế bảo vệ và lưu trữ đúng nghiệp vụ. |
| Thay nút đang focus do poll nền. | Người dùng mất vị trí thao tác. | Giữ nút/hoãn thay hoặc phục hồi đúng chính sách. |
| Tự focus input cũ sau request. | Người dùng có thể đã chuyển sang nơi khác. | Kiểm tra focus tại thời điểm cập nhật. |
| Không thông báo khi kết quả đổi. | Người dùng công nghệ hỗ trợ thiếu thông tin. | Giữ vùng status ổn định và đổi text. |
| Mỗi lần thay kết quả đều focus heading. | Cướp focus và ngắt việc nhập liệu. | Phân biệt cập nhật thụ động với chuyển route. |
| Dùng alert cho mọi lần gõ. | Thông báo dồn dập gây khó nghe. | Dùng status polite hoặc chỉ báo quan trọng có kiểm soát. |
| Thay luôn live region cùng text. | Công bố có thể thiếu ổn định. | Giữ live region đã tồn tại trước cập nhật. |
| Xóa ID của mô tả trường. | `aria-describedby` không còn đích. | Giữ ID/quan hệ nhất quán. |
| Hai fragment chứa cùng một ID. | Label/ARIA/querySelector có thể chỉ sai nút. | Duy trì ID duy nhất. |
| Dùng div giả button trong kết quả mới. | Thiếu ngữ nghĩa và keyboard native. | Render button thật. |
| Observer được dùng thay input event. | Property `value` đổi không luôn là DOM mutation. | Nghe `input` và đồng bộ state. |
| Observer tự sửa vô điều kiện. | Có thể gây vòng lặp mutation. | Thu hẹp phạm vi và có điều kiện dừng. |
| Listener trực tiếp trên nút đã thay. | Nút mới không phản hồi. | Event delegation hoặc gắn listener mới. |
| Request cũ ghi đè mới. | Giao diện lệch truy vấn hiện tại. | Mã thế hệ/hủy request khi phù hợp. |
| Dùng innerHTML với dữ liệu không tin cậy. | XSS và lỗi cấu trúc markup. | Dùng textContent và DOM API. |
| Báo “Đã gửi” ngay khi client thay DOM. | Có thể sai nếu server chưa xác nhận. | Chờ phản hồi đáng tin cậy. |
| Không kiểm tra khi JavaScript tắt. | Tác vụ quan trọng có thể biến mất. | HTML nền hữu ích và fallback phù hợp. |

## 17. Bài tập thực hành

### Bài 1 — Tìm nguyên nhân mất giá trị nhập

Cho HTML:

```html
<div id="app">
  <form id="profile">
    <label for="name">Họ tên</label>
    <input id="name" name="name" value="Nguyễn An">
  </form>
  <p id="status">Chưa lưu</p>
</div>
```

Người dùng đã sửa tên thành **“Nguyễn Bình”** và đang focus ô. Ứng dụng chạy:

```js
const app = document.getElementById("app");

app.innerHTML =
  '<form id="profile">' +
  '<label for="name">Họ tên</label>' +
  '<input id="name" name="name" value="Nguyễn An">' +
  '</form><p id="status">Đã cập nhật</p>';
```

Yêu cầu:

1. Dự đoán giá trị hiển thị và focus sau cập nhật.
2. Giải thích vì sao input mới không phải input cũ dù ID giống nhau.
3. Viết cách cập nhật đúng một dòng `p#status`.
4. Dùng `oldInput === newInput` để kiểm tra.

### Bài 2 — Tạo danh sách bằng `DocumentFragment`

Viết hàm `renderLessons(items)` để cập nhật `ul#lessons`; mỗi item có `title` và `href`.

Yêu cầu:

- Dùng `DocumentFragment`, `li`, `a`.
- Gán title bằng `textContent`.
- Dùng `replaceChildren()` để thay con của ul.
- Giữ heading/form/status bên ngoài vùng thay.
- Nếu không có item, hiện “Không có bài học”.

### Bài 3 — Focus trong danh sách tự cập nhật

Một người dùng đang focus nút “Xem chi tiết” trong list, rồi dữ liệu mới tự động đến.

Hãy đề xuất **hai phương án**:

1. Giữ nút đang focus hoặc hoãn cập nhật list.
2. Nếu buộc thay, có khóa định danh ổn định, kiểm tra người dùng còn ở vị trí đó không và chỉ khôi phục focus khi phù hợp.

Giải thích vì sao luôn `focus()` về nút cũ sau một request có thể gây lỗi.

### Bài 4 — Khôi phục form có nhiều kiểu điều khiển

Form có: input tên, checkbox, select, textarea và file input.

1. Nêu property hiện hành cần đọc cho bốn kiểu đầu.
2. Phân biệt FormData với snapshot focus/caret.
3. Nêu API phục hồi selection của textarea khi thật sự cần.
4. Giải thích vì sao không thể tự gán path cho file input.
5. Đề xuất giải pháp ít rủi ro nhất khi chỉ có thông báo lỗi đổi.

### Bài 5 — Theo dõi mutation, focus và input

Tạo vùng `div#container` có input và nút:

1. Dùng `MutationObserver` cho `childList`.
2. Dùng `focusin` theo dõi focus.
3. Dùng `input` theo dõi người dùng nhập.
4. Thêm một `p` bằng API DOM.
5. Dùng JS gán `input.value` và giải thích có tự phát `input` event hay attribute mutation không.
6. Dừng observer bằng `disconnect()`.

### Bài 6 — Thông báo kết quả và lỗi biểu mẫu

Tạo form email có label và nút. Mô tả cách xử lý:

- Lọc kết quả: giữ focus, dùng `role="status"` báo số lượng.
- Submit lỗi: giữ giá trị, gắn `aria-invalid="true"`, `aria-describedby` tới lỗi bằng chữ; tóm tắt lỗi khi cần.
- Đổi màn hình: cập nhật heading/title và chuyển focus có chủ đích.

Giải thích tại sao các trường hợp cần **chính sách focus khác nhau**.

### Bài 7 — Kết quả mạng đến sai thứ tự

Người dùng tìm “HTML” rồi “form”. Response cho “form” đến trước “HTML”.

1. Vẽ thứ tự hai request.
2. Dùng bộ đếm để biết request hiện hành.
3. Không cho response cũ ghi đè list.
4. Giữ dữ liệu input nếu request mới thất bại.
5. Không cưỡng ép focus sau response thụ động.

### Bài 8 — Chèn dữ liệu không tin cậy

Đoạn mã:

```js
results.innerHTML = "<p>" + responseFromUser + "</p>";
```

Yêu cầu:

1. Chỉ ra rủi ro chèn markup/JavaScript không tin cậy.
2. Sửa bằng `createElement("p")` và `textContent`.
3. Giải thích vì sao DOMParser không mặc nhiên sanitize.
4. Nêu hai kiểm tra accessibility cần làm sau thay fragment.
5. Nêu vì sao `outerHTML` không phải bản sao form state.

### Bài 9 — Lập báo cáo kiểm thử

Dùng demo mục 13 để lập ma trận có **ít nhất 10 kịch bản**. Mỗi dòng gồm: **môi trường, bước, mong đợi, thực tế, kết luận**. Bắt buộc có: value sau lọc, focus, list semantics, live region, không kết quả, tắt JS, zoom cao, mutation, listener nút mới, kết quả request cũ và dữ liệu có ký tự `<`/`>`. Nếu chưa có backend cho request, ghi **chưa kiểm chứng** thay vì coi là đạt.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Input mới được tạo khi gán `innerHTML`. Dữ liệu “Nguyễn Bình” có thể mất, giá trị trở về “Nguyễn An”, focus có thể không còn trên input. Cách sửa:

```js
document.getElementById("status").textContent = "Đã cập nhật";
```

**Bài 2:** Mẫu triển khai:

```js
function renderLessons(items) {
  const list = document.getElementById("lessons");
  const fragment = document.createDocumentFragment();

  if (items.length === 0) {
    const empty = document.createElement("li");
    empty.textContent = "Không có bài học";
    fragment.append(empty);
  }

  for (const item of items) {
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = item.href;
    link.textContent = item.title;
    li.append(link);
    fragment.append(li);
  }

  list.replaceChildren(fragment);
}
```

**Bài 3:** Ưu tiên **giữ nút focus** và thay các phần khác. Nếu phải thay, lấy khóa ổn định và kiểm tra tình trạng focus gần lúc áp dụng response; không tự nhảy về vị trí cũ khi người dùng đã chuyển tác vụ.

**Bài 4:** Property: `input.value`, `checkbox.checked`, `select.value`, `textarea.value`. FormData không lưu caret; textarea có `selectionStart`/`selectionEnd` và `setSelectionRange()`. Không tự khôi phục file path; tốt nhất **giữ control cũ** khi chỉ thông báo lỗi đổi.

**Bài 5:** Observer nhận record với việc thêm `p`. `focusin` cho biết focus di chuyển, `input` cho biết nhập liệu do người dùng; gán `input.value` bằng JS **không tự phát input event** và không nhất thiết tạo attribute mutation. Mã gán value phải đồng bộ state nếu cần.

**Bài 6:** Live status ổn định cho kết quả; form lỗi có mô tả gắn trường và có thể focus tóm tắt lỗi khi submit. Chuyển màn hình mới có thể cần focus heading cùng title/URL. Không dùng một handler focus cho mọi thay đổi DOM.

**Bài 7:** Tăng `latestRequest` mỗi lần gửi; chỉ response trùng mã hiện hành được thay list/status. Giữ input ngoài vùng thay; lỗi mạng không xóa dữ liệu.

**Bài 8:**

```js
const p = document.createElement("p");
p.textContent = responseFromUser;
results.replaceChildren(p);
```

DOMParser không tự là sanitizer. Cần kiểm tra HTML semantics và ID/ARIA/focus. `outerHTML` không lưu listener, focus hay giá trị nhập hiện hành một cách đầy đủ.

**Bài 9:** Không có kết luận “đạt” dùng chung cho mọi trình duyệt. Ghi dữ liệu quan sát và đánh dấu những phần chưa có backend/trình đọc màn hình là **chưa kiểm chứng**.

</details>

## 18. Checklist trước khi bàn giao fragment động

- [ ] Chỉ thay **vùng nhỏ nhất**; giữ form, input, heading và status ổn định khi có thể.
- [ ] Nút đang focus và điều khiển đang nhập không bị thay bởi cập nhật thụ động.
- [ ] Nếu phải thay, có chính sách focus và dữ liệu nhập, không cướp focus sau response muộn.
- [ ] Dùng **DOM properties hiện hành** để đọc value, checked, selected khi cần; không chỉ dùng HTML attribute mặc định.
- [ ] Không lưu dữ liệu nhạy cảm vào log/storage không phù hợp, tránh remount file input.
- [ ] Các nút mới giữ đúng ngữ nghĩa HTML: list, table, heading, link, button, form.
- [ ] ID duy nhất; `for`, `aria-labelledby`, `aria-describedby` vẫn trỏ đúng.
- [ ] Có vùng `role="status"` ổn định và thông báo phù hợp, không gây spam.
- [ ] `aria-busy` không bị kẹt `true` khi request lỗi.
- [ ] `MutationObserver` chỉ giám sát phạm vi cần thiết, không thay `input`/`focusin`.
- [ ] Listener trên nút mới còn hoạt động bằng bàn phím; dùng delegation hoặc gắn lại khi cần.
- [ ] Response cũ không ghi đè dữ liệu mới; có thông báo lỗi mạng và hướng thử lại.
- [ ] Không đưa HTML không tin cậy vào `innerHTML`; văn bản động dùng `textContent`.
- [ ] Focus nhìn thấy ở màn hình hẹp/zoom cao và không bị che.
- [ ] Đã kiểm tra Accessibility Tree và thử trình đọc màn hình nếu có.
- [ ] Khi JavaScript hoặc tài nguyên tải chậm, **nội dung và điều hướng thiết yếu vẫn hữu ích**.
- [ ] Có bước tái hiện và quan sát thực tế, không chỉ screenshot trông đúng.

## 19. Ghi nhớ và tài liệu tham khảo

- **Thay fragment có thể thay Node thật**, không chỉ thay hình ảnh hiển thị. Cùng markup hoặc ID không bảo đảm giữ value, focus, listener và selection.
- **Giữ node đang được sử dụng** là chiến lược ưu tiên. Nếu chỉ có lỗi hoặc kết quả đổi, cập nhật đúng phần đó.
- `DocumentFragment` và `replaceChildren()` giúp cập nhật cấu trúc, nhưng không tự bảo toàn state của các nút con bị xóa.
- Giá trị form hiện hành nằm trong property như `input.value`, `checked`, `select.value`. `FormData` không phải snapshot toàn bộ trạng thái UI.
- **Cập nhật dữ liệu thụ động** nên giữ focus; **chuyển màn hình** có thể cần đặt focus tới heading/main và đồng bộ title/URL.
- `MutationObserver` theo dõi mutation cấu trúc/thuộc tính, **không thay** input/focus events và không tự xác nhận accessibility.
- Vùng status ổn định giúp truyền đạt kết quả mà không cướp focus. Lỗi form phải có text, tên và mô tả liên kết với trường.
- Nếu dữ liệu đến từ mạng, kiểm tra tính mới của response và giữ form khi lỗi; không đồng nhất cập nhật client với server đã lưu.
- Văn bản không tin cậy cần `textContent` hoặc cách xử lý an toàn phù hợp, không được chèn như HTML.
- Kiểm thử bằng **bàn phím, DevTools, Accessibility Tree, mạng chậm và trạng thái không có JavaScript**.

Tài liệu tham khảo:

- [DOM Standard — Nodes and mutations](https://dom.spec.whatwg.org/)
- [HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [MDN — DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment)
- [MDN — Element.replaceChildren()](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceChildren)
- [MDN — MutationObserver](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver)
- [MDN — Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement)
- [MDN — HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [MDN — Element: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)
- [MDN — HTMLInputElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value)
- [MDN — ARIA: status role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role)
- [W3C WAI — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
- [MDN — Cross-site scripting (XSS)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/XSS)
