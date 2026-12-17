# `template` và nội dung chưa được đưa vào cây hiển thị

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM, dựng cây phục vụ hiển thị và tải tài nguyên. Khi hiểu những bước này, chúng ta có thể thiết kế trang **vẫn hữu ích khi JavaScript hoặc tài nguyên mạng tải chậm hay gặp lỗi**.

Ở chương **Template và cấu trúc tái sử dụng**, phần tử `<template>` là một cơ chế đặc biệt: nó giữ một **mẫu HTML đã được trình duyệt phân tích**, nhưng nội dung mẫu **chưa trở thành những phần tử đang được trình bày trong tài liệu chính**. JavaScript có thể lấy mẫu, tạo bản sao, điền dữ liệu rồi gắn bản sao vào trang. Điều này khác với việc đặt sẵn một `<div style="display:none">` rồi hiện nó bằng CSS.

Ý tưởng quan trọng nhất của bài: **HTML đã được phân tích không đồng nghĩa nội dung đó đang nằm trong cây DOM chính, đang hiển thị hoặc đã kích hoạt toàn bộ hành vi/tài nguyên của nó**. Ngược lại, nội dung giữ trong `template` cũng **không phải bí mật**: mã HTML và cấu trúc mẫu vẫn có thể được kiểm tra từ phía trình duyệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `<template>` trong trang HTML và lý do nó phù hợp để tái sử dụng cấu trúc.
2. Phân biệt **phần tử `template` ở tài liệu**, **`template.content` chứa `DocumentFragment`**, **DOM chính** và **cây hiển thị**.
3. Dự đoán điều gì xuất hiện trên màn hình khi trang chứa `template` nhưng chưa có JavaScript chèn nội dung.
4. Dùng `document.querySelector()`, `HTMLTemplateElement.content`, `cloneNode(true)` hoặc `document.importNode()` để tạo bản sao có thể dùng.
5. Phân biệt **clone** với **di chuyển node** và hiểu vì sao một `DocumentFragment` thường bị rút hết các node con sau khi chèn vào đích.
6. Điền dữ liệu bằng `textContent` và thuộc tính DOM an toàn thay vì ghép chuỗi HTML không tin cậy.
7. Nhận biết giới hạn về script, sự kiện, hình ảnh/iframe, form, liên kết, focus và ID trùng khi nội dung mẫu được đưa vào tài liệu.
8. Dùng `template` để **tăng cường trải nghiệm**, không để thông tin thiết yếu biến mất khi JavaScript không hoạt động.
9. Tạo một trang HTML hoàn chỉnh có danh sách nội dung gốc, thẻ mẫu và JavaScript bổ sung phần tử, kèm quy trình kiểm thử.

## 2. Bắt đầu từ một ví dụ rất nhỏ

Xem trang sau:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ template</title>
  </head>
  <body>
    <h1>Danh sách bài học</h1>

    <template id="lesson-template">
      <article class="lesson">
        <h2>Bài học sẽ được thêm sau</h2>
        <p>Đây là cấu trúc mẫu.</p>
      </article>
    </template>
  </body>
</html>
```

Nếu chỉ mở trang này trong trình duyệt hiện đại, bạn sẽ thấy tiêu đề **“Danh sách bài học”**. Bạn **không thấy** thẻ `article`, tiêu đề `h2` và đoạn văn đang nằm bên trong `template`.

Tuy nhiên, điều đó **không có nghĩa phần tử mẫu là văn bản bị bỏ qua**. Trình duyệt đã phân tích cấu trúc của nó thành các node ở một vùng lưu trữ riêng; JavaScript có thể truy cập các node ấy qua thuộc tính `content`.

Đây là một quan sát có thể kiểm chứng ngay:

```js
const template = document.querySelector("#lesson-template");

console.log(template instanceof HTMLTemplateElement); // true
console.log(template.content instanceof DocumentFragment); // true
console.log(template.content.querySelector("h2").textContent);
// "Bài học sẽ được thêm sau"

console.log(document.querySelector(".lesson"));
// null, nếu không có thẻ .lesson nào khác trong DOM chính.
```

Vậy `template` không đơn thuần là một đoạn string chờ phân tích lần nữa; **nội dung của nó đã ở dạng node**, nhưng chưa được lắp vào vị trí hiển thị trong trang.

## 3. Mô hình tư duy: phân tích HTML, DOM chính và cây hiển thị

Để tránh nhầm lẫn, hãy phân biệt các tầng sau:

| Khái niệm | Ý nghĩa đối với `template` |
| --- | --- |
| **Nguồn HTML** | Chuỗi markup được tải hoặc tạo ra, trong đó có thẻ `<template>` và nội dung của nó. |
| **DOM của tài liệu chính** | Chứa **phần tử `template`** như một node trong trang. Nội dung mẫu không được lồng như các node con thông thường của nó trong cây này. |
| **`template.content`** | Một `DocumentFragment` riêng chứa các node mẫu đã được phân tích. |
| **Cây phục vụ hiển thị** | Chỉ những node đang tham gia trình bày trong trang theo quy tắc của trình duyệt/CSS; nội dung mẫu chưa được hiển thị. |
| **Bản sao được chèn** | Các node được lấy từ mẫu, đặt vào DOM chính, có thể tham gia layout, paint, focus, form và việc tải tài nguyên. |

Một sơ đồ khái niệm:

```mermaid
flowchart TD
  A["HTML có template"] --> B["Trình duyệt phân tích"]
  B --> C["DOM chính có phần tử template"]
  B --> D["template.content là DocumentFragment riêng"]
  D --> E["JavaScript clone/import nội dung"]
  E --> F["Điền dữ liệu an toàn"]
  F --> G["Chèn node vào DOM chính"]
  G --> H["Node có thể tham gia hiển thị và tương tác"]
```

Điểm cần nhớ: **DOM và cây hiển thị không phải là một**. Chẳng hạn, một node có mặt trong DOM nhưng bị CSS `display:none` có thể không tạo hộp hiển thị. Với `template` còn có thêm khác biệt: **nội dung của mẫu không thuộc cấu trúc con thông thường của phần tử `template` trong DOM chính**.

### 3.1. Vì sao `document.querySelector()` không tìm thấy nội dung?

```html
<template id="card-template">
  <section class="sample-card">
    <h2>Thẻ mẫu</h2>
  </section>
</template>
```

```js
const template = document.querySelector("#card-template");

console.log(document.querySelector(".sample-card")); // null
console.log(template.querySelector(".sample-card")); // null

console.log(template.content.querySelector(".sample-card"));
// <section class="sample-card">...</section>
```

Hai truy vấn đầu đi qua cây thông thường của tài liệu hoặc con thông thường của `template`, **không tự xuyên vào `DocumentFragment` của mẫu**. Muốn xem nội dung chưa được chèn, hãy **truy vấn `template.content`**.

Nếu về sau bạn chèn một bản sao `.sample-card` vào tài liệu, lúc ấy `document.querySelector(".sample-card")` mới có thể tìm thấy phần tử được chèn.

### 3.2. Phân biệt với cách ẩn bằng CSS

```html
<div id="hidden-by-css" style="display: none">
  <p class="message">Tôi là nội dung trong DOM chính.</p>
</div>

<template id="not-instantiated">
  <p class="message">Tôi đang nằm trong nội dung mẫu.</p>
</template>
```

Với `div` ẩn bằng CSS, `document.querySelector("#hidden-by-css .message")` **có thể tìm thấy node** vì nó nằm trong DOM chính. Với `template`, cần `document.querySelector("#not-instantiated").content.querySelector(".message")`.

Không nên xem hai cơ chế là tương đương chỉ vì ban đầu đều không có chữ hiển thị trên trang.

## 4. `<template>` giữ loại nội dung gì?

Một mẫu có thể chứa nhiều node HTML: đoạn văn, liên kết, danh sách, bảng, ảnh, biểu mẫu hoặc cấu trúc thẻ dùng lặp lại.

```html
<template id="product-template">
  <li class="product">
    <h3 class="product-name"></h3>
    <p class="product-description"></p>
    <a class="product-link" href="/san-pham">
      Xem thông tin sản phẩm
    </a>
  </li>
</template>
```

Ở trạng thái chưa chèn:

- `li`, `h3`, `p` và `a` đã được phân tích thành các node trong `template.content`.
- Chưa có thẻ sản phẩm nào được tạo ra **trong danh sách đang hiển thị** chỉ từ việc khai báo mẫu.
- Thuộc tính `href` là một phần của dữ liệu mẫu; không tự làm người dùng điều hướng.
- Các class giúp script tìm đúng vị trí cần điền dữ liệu khi tạo bản sao.

Một quy tắc thiết kế hữu ích: **mỗi template nên mô tả một đơn vị cấu trúc có ý nghĩa**, ví dụ một hàng bảng, một thẻ bài học hoặc một thông báo. Đừng biến một template thành bản sao của cả tài liệu nếu chỉ cần lặp một mục nhỏ.

### 4.1. Nội dung mẫu có được trình duyệt “bỏ qua cú pháp” không?

Không. Trình duyệt **vẫn phân tích markup HTML** trong `template`. Điều đó có hai hệ quả:

1. Các thẻ phải được lồng đúng; HTML viết sai vẫn có thể được parser sửa cấu trúc theo những quy tắc của nó.
2. Khi lấy nội dung mẫu ra, ta làm việc với **node thực**, chứ không phải chuỗi giữ nguyên từng byte của nguồn HTML.

```html
<template id="quote-template">
  <blockquote>
    <p>Nội dung ví dụ.</p>
    <footer>— Tác giả minh họa</footer>
  </blockquote>
</template>
```

Nhờ được phân tích từ đầu, ta có thể sử dụng `querySelector()`, `cloneNode()` và những API DOM khác trên các phần tử trong mẫu.

## 5. Từ mẫu tới giao diện: sao chép và chèn vào DOM chính

Để hiển thị, chúng ta thường:

1. Tìm phần tử `template`.
2. Tạo **bản sao** nội dung mẫu.
3. Cập nhật chữ, đường liên kết hoặc thuộc tính trên bản sao.
4. Chèn bản sao vào vùng đích của trang.

Ví dụ:

```html
<h1>Thông báo</h1>
<div id="messages"></div>

<template id="message-template">
  <p class="message-text"></p>
</template>

<script>
  const template = document.querySelector("#message-template");
  const destination = document.querySelector("#messages");

  const fragment = template.content.cloneNode(true);
  fragment.querySelector(".message-text").textContent =
    "Đã tải nội dung bổ sung.";

  destination.append(fragment);
</script>
```

Khi script chạy, trang có thêm đoạn:

```html
<p class="message-text">Đã tải nội dung bổ sung.</p>
```

**Chú ý:** Đoạn `p` đã được đưa vào DOM chính; `template` ban đầu **vẫn giữ nguyên**, sẵn sàng dùng tiếp.

### 5.1. Vì sao cần `cloneNode(true)`?

`cloneNode(true)` sao chép **sâu**, gồm node được gọi và toàn bộ các node con. Với `template.content` là `DocumentFragment`, bản sao cũng chứa toàn bộ cấu trúc mẫu.

```js
const template = document.querySelector("#message-template");
const copy = template.content.cloneNode(true);

console.log(copy instanceof DocumentFragment); // true
console.log(copy.querySelector(".message-text") !== null); // true
```

Nếu bạn dùng `cloneNode(false)` trên `DocumentFragment`, bản sao **không mang các node con**, vì vậy không có nội dung để điền. Khi cần lặp một cấu trúc có nhiều phần tử, thường dùng sao chép sâu.

### 5.2. Vì sao không chèn `template.content` gốc mỗi lần?

```js
const template = document.querySelector("#message-template");
const destination = document.querySelector("#messages");

// Phản ví dụ cho nhu cầu tái sử dụng nhiều lần:
destination.append(template.content);
```

Chèn một `DocumentFragment` thường **di chuyển các node con** của nó vào đích; bản thân fragment không trở thành một wrapper trong DOM. Sau thao tác, fragment có thể **trống**. Nếu lấy chính `template.content` gốc để chèn, bạn đã **lấy nội dung khỏi mẫu**, không còn cấu trúc cũ để nhân bản trong những lần sau.

Với nhu cầu tái sử dụng, nên sao chép:

```js
const template = document.querySelector("#message-template");
const destination = document.querySelector("#messages");

const first = template.content.cloneNode(true);
first.querySelector(".message-text").textContent = "Thông báo thứ nhất";
destination.append(first);

const second = template.content.cloneNode(true);
second.querySelector(".message-text").textContent = "Thông báo thứ hai";
destination.append(second);
```

Kết quả là **hai đoạn văn độc lập** trong `#messages`, còn nội dung mẫu không bị rút ra.

### 5.3. `DocumentFragment` được “tiêu thụ” khi chèn

```js
const fragment = document.querySelector("#message-template")
  .content.cloneNode(true);

console.log(fragment.childNodes.length > 0); // true
document.querySelector("#messages").append(fragment);
console.log(fragment.childNodes.length); // 0
```

Không nên hiểu dòng thứ hai là trình duyệt làm mất nội dung. Các node đã được **chuyển từ fragment sang đích**. Sau khi chèn, truy vấn chúng từ container đích hoặc giữ tham chiếu tới node trước khi chèn nếu cần.

## 6. `document.importNode()` và các tài liệu khác nhau

Ngoài `cloneNode(true)`, bạn có thể gặp mẫu:

```js
const template = document.querySelector("#product-template");
const fragment = document.importNode(template.content, true);
```

`document.importNode(node, true)` tạo bản sao node để dùng với **tài liệu đích**. Nó đặc biệt có ý nghĩa khi các node có nguồn gốc từ một document khác. Nhiều ví dụ `template` dùng `document.importNode(template.content, true)`; trong các trường hợp thông thường cùng tài liệu, `template.content.cloneNode(true)` cũng là lựa chọn thực tế.

| API | Kết quả | Dùng khi |
| --- | --- | --- |
| `template.content.cloneNode(true)` | Sao chép sâu `DocumentFragment` và các con. | Dùng lặp cấu trúc mẫu trong trang thông thường. |
| `document.importNode(template.content, true)` | Sao chép và nhập các node cho tài liệu đích. | Muốn rõ tài liệu đích, nhất là khi làm việc giữa các document. |
| `target.append(fragment)` | Chèn các node con của fragment vào đích. | Khi bản sao đã được điền dữ liệu. |
| `target.append(template.content)` | **Di chuyển** node khỏi fragment gốc vào đích. | Chỉ khi có chủ đích tiêu thụ mẫu, thường không phù hợp để tái sử dụng. |

Không cần gọi cả `cloneNode(true)` **và** `importNode()` cho cùng một bản sao nếu không có nhu cầu cụ thể. Chọn một cách nhất quán, kiểm tra đúng tài liệu và vùng đích.

## 7. Điền dữ liệu vào mẫu: chữ và thuộc tính

Một lợi ích lớn của `template` là **tách cấu trúc khỏi dữ liệu**. Cấu trúc được viết bằng HTML, còn dữ liệu được đưa vào những vị trí có ý nghĩa bằng API DOM.

```html
<ul id="books"></ul>

<template id="book-template">
  <li>
    <strong class="book-title"></strong>
    <p class="book-description"></p>
  </li>
</template>
```

```js
const bookTemplate = document.querySelector("#book-template");
const books = document.querySelector("#books");

function addBook(book) {
  const fragment = bookTemplate.content.cloneNode(true);
  fragment.querySelector(".book-title").textContent = book.title;
  fragment.querySelector(".book-description").textContent =
    book.description;
  books.append(fragment);
}

addBook({
  title: "HTML ngữ nghĩa",
  description: "Cách tổ chức nội dung bằng các phần tử đúng mục đích."
});

addBook({
  title: "Biểu mẫu HTML",
  description: "Nhãn, điều khiển và việc gửi dữ liệu."
});
```

**Giá trị của `textContent`:** nếu tiêu đề chứa ký tự như `<`, `>` hoặc chuỗi trông giống HTML, API sẽ đặt chúng thành **văn bản**, không phân tích như markup mới. Đây là hành vi phù hợp khi hiển thị dữ liệu nhập từ người dùng hoặc từ nguồn không hoàn toàn tin cậy.

### 7.1. Vì sao không ghép dữ liệu không tin cậy vào `innerHTML`?

Phản ví dụ:

```js
// KHÔNG NÊN nếu book.title đến từ nguồn không tin cậy.
fragment.querySelector(".book-title").innerHTML = book.title;
```

`innerHTML` phân tích chuỗi thành markup. Nếu dữ liệu có HTML không mong muốn, ứng dụng có thể tạo node, thuộc tính hay hành vi nguy hiểm, dẫn đến lỗ hổng **HTML injection/XSS**. Dùng `textContent` để hiển thị chữ; khi thật sự cần chấp nhận HTML từ nguồn không tin cậy, phải có **quy trình kiểm soát và làm sạch HTML** phù hợp.

`template` **không tự chống XSS** cho những chuỗi mà bạn gán vào `innerHTML` sau này.

### 7.2. Gán URL phải có quy tắc tin cậy

```html
<template id="lesson-link-template">
  <li>
    <a class="lesson-link">Mở bài học</a>
  </li>
</template>
```

```js
const template = document.querySelector("#lesson-link-template");
const fragment = template.content.cloneNode(true);

const link = fragment.querySelector(".lesson-link");
link.textContent = "Học HTML cơ bản";
link.href = "/bai-hoc/html-co-ban"; // Đường dẫn nội bộ do ứng dụng quy định.

document.querySelector("#books").append(fragment);
```

Đừng nhận một chuỗi URL bất kỳ rồi gán trực tiếp vào `href` mà không kiểm tra. Tùy ngữ cảnh, những scheme như `javascript:` hoặc đường dẫn không mong muốn có thể gây vấn đề bảo mật/điều hướng. Với dữ liệu URL do người dùng cung cấp, cần xác định rõ **scheme, origin hoặc đường dẫn nào được phép**, và không dùng template như một cách che việc thiếu kiểm tra đó.

### 7.3. Đừng lặp `id` của mẫu một cách vô ý

```html
<!-- Phản ví dụ khi clone thành nhiều bản trong cùng tài liệu. -->
<template id="field-template">
  <label for="item-name">Tên mục</label>
  <input id="item-name" name="item_name">
</template>
```

Nếu clone ba lần rồi chèn cả ba bản, sẽ có **ba phần tử input cùng `id="item-name"`** trong DOM chính. ID phải duy nhất trong tài liệu; liên kết `label[for]` có thể không còn trỏ đúng ô và các truy vấn theo ID có thể nhận sai phần tử.

Giải pháp: tạo ID riêng cho **mỗi bản sao** và cập nhật cả những thuộc tính tham chiếu:

```js
const template = document.querySelector("#field-template");
const container = document.querySelector("#fields");

for (let index = 1; index <= 3; index++) {
  const fragment = template.content.cloneNode(true);
  const input = fragment.querySelector("input");
  const label = fragment.querySelector("label");

  const id = 'item-name-' + index;
  input.id = id;
  label.htmlFor = id;

  container.append(fragment);
}
```

Nếu ứng dụng cũng dùng `aria-describedby`, `aria-labelledby` hoặc `aria-controls`, phải cập nhật **cả ID lẫn tham chiếu liên quan** khi nhân bản. Không chỉ sửa `input.id` rồi bỏ sót nhãn/hướng dẫn.

## 8. “Chưa hoạt động” có nghĩa gì với script và tài nguyên?

Nội dung của `template` được gọi là **inert** trong ngữ cảnh thông thường: trình duyệt phân tích markup, nhưng **không trình bày và kích hoạt nó như những phần tử đang kết nối với tài liệu chính**.

Tuy nhiên, chữ “inert” không nên bị hiểu thành “tất cả nội dung bên trong được mã hóa, hoàn toàn không truy cập được và chắc chắn không có bất kỳ hoạt động nào trong mọi trình duyệt”. Cần phân biệt từng khía cạnh.

| Thành phần trong template | Trước khi chèn vào DOM chính | Sau khi chèn bản sao vào DOM chính |
| --- | --- | --- |
| Văn bản/heading | Được phân tích thành node nhưng không xuất hiện như nội dung trang. | Có thể hiển thị và tham gia cấu trúc ngữ nghĩa. |
| `<a href>` | Có node liên kết trong mẫu nhưng chưa thể kích hoạt như link của trang đang đọc. | Có thể focus, kích hoạt và điều hướng khi có `href` hợp lệ. |
| `<button>` | Không phải nút tương tác đang hiện trong trang. | Có thể dùng bàn phím/chuột theo hành vi nút. |
| `<input>` | Chưa là trường đang tham gia form hiển thị của tài liệu. | Có thể tham gia form/constraint validation khi được kết nối đúng cấu trúc. |
| `<img src>` | Thông thường không được xử lý tải như ảnh đang hiển thị chỉ vì có mặt trong mẫu. | Việc tải ảnh có thể bắt đầu theo quy tắc tải của trình duyệt. |
| `<iframe src>` | Không trở thành một frame đang tương tác trong giao diện chỉ vì nằm trong mẫu. | Có thể tạo ngữ cảnh duyệt con và tải tài liệu nhúng. |
| `<script>` | Không chạy như script của tài liệu chính trong lúc mẫu đang inert. | Hành vi khi node được đưa vào tài liệu phụ thuộc cách tạo/chèn và quy tắc script; không dùng template làm cơ chế kiểm soát thực thi. |

Với ảnh, iframe, script và tài nguyên khác, **đừng cam kết tuyệt đối về thời điểm tải/chạy chỉ bằng cách nhìn HTML**. Trình duyệt có cơ chế preload, lazy loading, cache, chính sách mạng và hành vi riêng cho từng loại phần tử. Khi chi phí mạng, quyền riêng tư hoặc thứ tự thực thi quan trọng, hãy xác minh bằng **DevTools → Network/Performance/Console** trên môi trường mục tiêu.

### 8.1. Đừng dùng template như công cụ bảo mật hay cách ly code không tin cậy

```html
<!-- Không an toàn chỉ vì nằm trong template. -->
<template id="configuration-template">
  <p>API secret giả định: super-secret-key</p>
</template>
```

Giá trị này vẫn có mặt trong HTML/DOM mà phía người dùng có thể kiểm tra. Một người có quyền đọc tài liệu có thể xem nội dung mẫu qua DevTools hoặc `template.content`. **Không đặt mật khẩu, khóa bí mật, token nội bộ hoặc thông tin bị cấm truy cập vào template.**

Nếu cần giấu dữ liệu tới khi có quyền, máy chủ phải **không trả dữ liệu đó** trong response cho người không được phép. Đợi JavaScript “mở khóa” phần `template` không tạo ra một ranh giới bảo mật.

### 8.2. Không đặt script vào template với giả định nó là module loader

```html
<!-- Tránh dùng mẫu này để tự quản lý thời điểm chạy script. -->
<template id="widget-with-script">
  <div class="widget">Nội dung widget</div>
  <script>
    // Không xây dựng kiến trúc trên giả định đoạn này
    // luôn chạy hoặc luôn không chạy ở mọi kiểu chèn.
  </script>
</template>
```

Nên giữ logic ở **module/script có quản lý rõ** và dùng `template` chỉ để lưu **markup cấu trúc**. Khi tạo bản sao, code ngoài template sẽ gắn dữ liệu và xử lý sự kiện cần thiết. Cách này dễ kiểm thử, dễ theo dõi lỗi và tránh phụ thuộc các chi tiết thực thi script khi di chuyển node.

### 8.3. Nội dung trong template không tự trở thành fallback khi JavaScript lỗi

Nếu trang chỉ có:

```html
<template id="important-message">
  <p>Thông báo quan trọng: lịch học đã thay đổi.</p>
</template>
```

thì khi JavaScript không chèn mẫu, người dùng **không thấy thông báo**. `template` không tương tự nội dung fallback được tự hiển thị; mục tiêu của nó là **giữ mẫu chưa được kích hoạt trong giao diện**.

Muốn thông báo quan trọng xuất hiện ngay, viết nó thành HTML bình thường:

```html
<section aria-labelledby="announcement-title">
  <h2 id="announcement-title">Thông báo quan trọng</h2>
  <p>Lịch học đã thay đổi. Kiểm tra giờ học mới trước khi tham gia.</p>
</section>
```

Sau đó, nếu cần thêm thẻ thông báo tùy biến, có thể dùng `template` cho phần **bổ sung**, không phải lối duy nhất để đọc thông tin thiết yếu.

## 9. Clone markup không đồng nghĩa clone mọi trạng thái và event listener

Khi nhân bản một phần tử bằng `cloneNode(true)` hoặc nội dung mẫu, các node và thuộc tính được sao chép. Nhưng những listener được gắn bằng `addEventListener()` lên **một node có sẵn** không tự trở thành listener của bản sao chỉ vì bạn clone node đó.

Ví dụ:

```html
<ul id="actions"></ul>

<template id="action-template">
  <li>
    <button type="button" class="more-info">
      Xem thông tin bổ sung
    </button>
  </li>
</template>
```

```js
const template = document.querySelector("#action-template");
const list = document.querySelector("#actions");

function addAction(label) {
  const fragment = template.content.cloneNode(true);
  const button = fragment.querySelector(".more-info");

  button.textContent = label;
  button.addEventListener("click", () => {
    // Minh họa thao tác nội bộ; sản phẩm thật cần hành vi có nghĩa.
    console.log("Đã kích hoạt:", label);
  });

  list.append(fragment);
}

addAction("Xem hướng dẫn cài đặt");
addAction("Xem hướng dẫn đăng ký");
```

Ở đây listener được gắn vào **button của từng bản sao**, sau khi clone. Khi người dùng nhấn nút, callback tương ứng hoạt động. Đừng gắn listener một lần lên button **bên trong template.content** rồi giả định mọi bản sao tự có listener đó.

### 9.1. Event delegation: một lựa chọn khi có nhiều bản sao

Nếu có hàng trăm mục, bạn có thể đặt một listener trên container của danh sách rồi xác định nút nào nhận thao tác:

```js
const list = document.querySelector("#actions");

list.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;

  const button = target.closest("button.more-info");
  if (!button || !list.contains(button)) return;

  console.log("Người dùng kích hoạt:", button.textContent.trim());
});
```

Đây là **event delegation**: listener gắn vào phần tử cha ổn định, còn thao tác có thể xuất phát từ một nút được chèn sau đó. Với hành vi đơn giản, một `<a href>` hoặc một disclosure `<details>` có thể còn phù hợp hơn việc viết JavaScript mới.

### 9.2. Đừng chuyển sự kiện thành thuộc tính HTML chứa code

```html
<!-- Phản ví dụ: không nên sao chép handler inline qua mẫu. -->
<template id="unsafe-handler-template">
  <button onclick="doSomething()">Thực hiện</button>
</template>
```

Hành vi dựa vào handler inline khó quản lý, có thể không hoạt động theo chính sách Content Security Policy và làm trộn markup với code. Ưu tiên **nút có ngữ nghĩa** cộng `addEventListener()` ở một vị trí JavaScript rõ ràng; đối với điều hướng, dùng `<a href>` không cần script.

## 10. Biểu mẫu bên trong template: lúc nào có thể gửi dữ liệu?

Đây là ví dụ giúp phân biệt **có node trong mẫu** và **tham gia biểu mẫu thực tế**.

```html
<form id="registration" action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <div id="optional-fields"></div>
  <button type="submit">Gửi đăng ký</button>
</form>

<template id="extra-field-template">
  <p>
    <label for="note-example">Ghi chú (tùy chọn)</label>
    <input id="note-example" name="note" type="text">
  </p>
</template>
```

Trước khi JavaScript chèn nội dung mẫu vào `#optional-fields`:

- Trường `email` là điều khiển trong form.
- Trường `note` đang **chỉ nằm trong `template.content`**, chưa phải một điều khiển đã được kết nối vào form của tài liệu chính.
- Việc gửi form gốc **không tạo entry `note` từ mẫu chưa chèn**.

Khi chèn một bản sao:

```js
const template = document.querySelector("#extra-field-template");
const target = document.querySelector("#optional-fields");

const fragment = template.content.cloneNode(true);
target.append(fragment);
```

Lúc đó, `input[name="note"]` đã là một phần của form, có thể tham gia dữ liệu gửi theo các quy tắc thông thường về `name`, `disabled`, trạng thái giá trị và quan hệ form.

### 10.1. Đừng vô tình nhân bản ID trong form

Nếu ví dụ trên được chèn nhiều lần, `id="note-example"` sẽ bị trùng và các `label for="note-example"` có thể trỏ nhầm. Với nhiều ô cùng loại, hãy sinh ID duy nhất và cập nhật nhãn của từng bản sao.

Nếu hai input có cùng `name="note"`, trình duyệt có thể gửi **hai entry cùng tên**; backend phải được thiết kế để hiểu hoặc từ chối tình huống này. `template` không tự giải quyết việc tên form trùng nhau.

### 10.2. Trường `required` được tạo sau cần được kiểm thử

Giả sử bản sao có:

```html
<input name="extra_email" type="email" required>
```

Sau khi được chèn vào form, trường này có thể tham gia **constraint validation**. Nếu không được nhập, trình duyệt có thể ngăn gửi. Nhưng nếu JavaScript không chạy và trường không được tạo, trình duyệt **không tự biết nghiệp vụ đòi hỏi trường bổ sung đó**.

Nếu thông tin là **bắt buộc**, không nên chỉ để nó xuất hiện thông qua JavaScript mà không có đường xử lý khác. Có thể:

1. Render điều khiển bắt buộc thành HTML gốc ngay từ server.
2. Cung cấp biểu mẫu HTML cơ bản có đủ trường cần thiết.
3. Để JavaScript chỉ tăng cường bố cục và gợi ý, không độc quyền các bước bắt buộc.
4. Xác thực mọi điều kiện bắt buộc ở server, vì client có thể bỏ qua kiểm tra HTML.

### 10.3. `template` không phải cách ẩn câu trả lời hoặc token

Một input `type="hidden"` đặt trong `template` cũng không trở thành bí mật. Khi có mặt trong response, giá trị vẫn có thể được đọc qua nguồn HTML hoặc `template.content`. Với những thông tin cần bảo mật, hãy để máy chủ quyết định quyền và nội dung trước khi trả về.

## 11. Khả năng tiếp cận sau khi chèn mẫu

Nội dung chưa được gắn vào DOM chính không thể hoạt động như những điều khiển đang hiển thị. **Sau khi chèn**, các node có thể tham gia cấu trúc trang, tên truy cập, thứ tự focus và tương tác. Vì vậy, mẫu phải sử dụng **HTML có ngữ nghĩa ngay từ đầu**.

### 11.1. Dùng cấu trúc phù hợp với ngữ cảnh đích

```html
<ul id="lessons"></ul>

<template id="lesson-item-template">
  <li>
    <h3 class="lesson-title"></h3>
    <p class="lesson-summary"></p>
    <a class="lesson-link" href="/bai-hoc">
      Đọc bài học
    </a>
  </li>
</template>
```

Khi được chèn vào `ul`, `li` là đơn vị danh sách đúng ngữ nghĩa. Nếu dùng `<div>` cho mọi thứ, người dùng công nghệ hỗ trợ có thể mất mối quan hệ danh sách và các heading không rõ cấp.

Mẫu chỉ giúp **tái sử dụng markup**; nó không tự suy đoán nên dùng `li`, `tr`, `article` hay `section` cho đúng chức năng.

### 11.2. Đừng chỉ dùng icon mà thiếu tên liên kết/nút

```html
<!-- Phản ví dụ: nút chỉ chứa biểu tượng không có tên rõ. -->
<template id="icon-only">
  <button type="button">★</button>
</template>
```

Nếu biểu tượng là một hành động, cần tên có nghĩa, ví dụ:

```html
<template id="favorite-template">
  <button type="button" class="favorite">
    Đánh dấu bài học yêu thích
  </button>
</template>
```

Khi trạng thái yêu thích đổi, cần cập nhật tên/trạng thái truy cập theo thiết kế. Không cho rằng chỉ vì nút bắt nguồn từ `template` thì đã có hành vi dễ tiếp cận.

### 11.3. Đừng tự ý chuyển focus mỗi lần thêm card

Một danh sách được thêm nội dung khi trang tải thường **không cần** chuyển focus đến node mới. Di chuyển focus bất ngờ có thể ngắt dòng đọc và khiến người đang nhập liệu mất vị trí.

Nếu người dùng **chủ động** kích hoạt “Thêm mục” hoặc mở một giao diện mới, có thể cần quản lý focus theo kết quả và ngữ cảnh. Đánh giá tình huống thực tế thay vì luôn gọi `element.focus()` sau `append()`.

### 11.4. Trạng thái cập nhật động

Nếu người dùng nhấn nút để tải thêm nội dung và không có thay đổi focus, một vùng thông báo trạng thái ngắn có thể hữu ích:

```html
<button type="button" id="load-more">Hiển thị thêm bài học</button>
<p id="load-status" role="status"></p>
```

Sau khi chèn các mục, script có thể đặt `status.textContent = "Đã thêm 3 bài học."`. Nhưng chỉ nên dùng live region khi cần thông báo **một thay đổi có ý nghĩa**; đừng làm trình đọc màn hình đọc lại toàn bộ nội dung danh sách sau mỗi cập nhật.

## 12. `<template>` và Web Components: quan hệ nhưng không đồng nhất

Chương này mang tên **Template và cấu trúc tái sử dụng**. `template` thường xuất hiện khi làm **Web Components**, nhưng bản thân nó **không định nghĩa một custom element**, **không tạo Shadow DOM** và **không biến mọi thẻ HTML thành component**.

| Khái niệm | Vai trò |
| --- | --- |
| `<template>` thông thường | Giữ một mẫu HTML chưa được đưa vào DOM chính để có thể tái sử dụng. |
| `DocumentFragment` | Container node nhẹ, có thể chứa và di chuyển các node con. |
| Custom Elements | Cho phép định nghĩa những phần tử tùy chỉnh với lifecycle và API bằng JavaScript. |
| Shadow DOM | Cung cấp một cây DOM riêng gắn với một host, với các quy tắc đóng gói và phân phối nội dung. |
| `<slot>` | Điểm phân phối nội dung trong một shadow tree, không tự có ý nghĩa phân phối chỉ vì nằm trong template thông thường. |

Một ví dụ khái niệm về việc dùng template để tạo phần nhìn của một custom element:

```html
<template id="badge-template">
  <span class="badge">Nội dung mặc định</span>
</template>
```

```js
class CourseBadge extends HTMLElement {
  connectedCallback() {
    // Chỉ chèn một lần, tránh nhân đôi khi bị gắn lại.
    if (this.shadowRoot) return;

    const shadow = this.attachShadow({ mode: "open" });
    const template = document.querySelector("#badge-template");
    const fragment = template.content.cloneNode(true);

    fragment.querySelector(".badge").textContent =
      this.getAttribute("label") || "Bài học";

    shadow.append(fragment);
  }
}

customElements.define("course-badge", CourseBadge);
```

```html
<course-badge label="HTML ngữ nghĩa"></course-badge>
```

Mục đích ví dụ là **thấy vị trí sử dụng của `template`**: nội dung mẫu được clone rồi đưa vào một `ShadowRoot` khi custom element kết nối. Đây không phải bài hướng dẫn đầy đủ để xây custom element sản xuất. Cần còn xem lifecycle, cập nhật thuộc tính, CSS, slot, fallback, hỗ trợ trình duyệt và khả năng tiếp cận.

**Điểm liên quan tới bài:** trước khi custom element tạo bản sao, các node của `template.content` vẫn chỉ là **mẫu**, chưa là phần nội dung đang được trình bày. Nếu thiếu JavaScript định nghĩa custom element, phần tử tùy chỉnh nói trên có thể không hiển thị nội dung của mẫu, vì vậy cần có **phương án HTML thực** khi đó là thông tin thiết yếu.

### 12.1. Ngoại lệ cần nhận biết: declarative Shadow DOM

Bạn có thể thấy cú pháp nâng cao:

```html
<div class="host">
  <template shadowrootmode="open">
    <p>Nội dung Shadow DOM khai báo.</p>
  </template>
</div>
```

Khi parser của trình duyệt hỗ trợ **Declarative Shadow DOM**, `<template shadowrootmode="open">` có **hành vi đặc biệt** để tạo shadow root, khác với một template thông thường được dùng làm mẫu để clone. Đừng áp dụng máy móc mọi nhận xét “nội dung luôn nằm mãi trong `template.content`” cho trường hợp parser xử lý cú pháp `shadowrootmode`.

Ở bài này, các ví dụ chính dùng **`<template>` thông thường không có `shadowrootmode`**. Declarative Shadow DOM là chủ đề riêng, cần xem kỹ môi trường hỗ trợ và cách parser nhận đầu vào.

## 13. Progressive enhancement: giữ thông tin thiết yếu ngoài template

Mục tiêu của mô-đun WEB_HTML không phải là “mọi giao diện đều không cần JavaScript”, mà là **một trang không trở nên vô dụng chỉ vì tài nguyên chưa đến kịp hoặc một script bị lỗi**.

Với `template`, nguyên tắc dễ thực hiện là:

- **Nội dung cốt lõi** được máy chủ trả về dưới dạng HTML đã hiển thị, hoặc có cách đọc/thực hiện tương đương không phụ thuộc JavaScript.
- `template` dùng cho **phần lặp, phần mở rộng hoặc trạng thái được tạo có chủ đích bằng script**.
- Nếu JavaScript không chạy, người dùng vẫn thấy tiêu đề, mô tả, thông tin quan trọng và những đường đi thiết yếu.
- Nếu tạo nội dung bổ sung bằng API, script phải xử lý tình huống thiếu dữ liệu, thiếu template hoặc thiếu vùng đích mà không phá vỡ phần HTML đã có.

### 13.1. Mẫu dễ lỗi: chỉ có template, không có nội dung thực

```html
<main>
  <h1>Hướng dẫn đăng ký</h1>
  <div id="instructions"></div>
</main>

<template id="instructions-template">
  <ol>
    <li>Mở trang đăng ký.</li>
    <li>Điền thông tin được yêu cầu.</li>
    <li>Kiểm tra và gửi.</li>
  </ol>
</template>
```

Nếu script dự kiến chèn mẫu vào `#instructions` bị chặn hoặc tải lỗi, người dùng chỉ thấy tiêu đề và **không thấy hướng dẫn**. Nếu đây là con đường duy nhất để hiểu cách đăng ký, thiết kế không bền vững.

### 13.2. Mẫu phù hợp hơn: HTML cốt lõi luôn hiện

```html
<main>
  <h1>Hướng dẫn đăng ký</h1>
  <ol>
    <li>Mở <a href="/dang-ky">trang đăng ký</a>.</li>
    <li>Điền thông tin được yêu cầu.</li>
    <li>Kiểm tra và gửi biểu mẫu.</li>
  </ol>

  <h2>Ví dụ thao tác bổ sung</h2>
  <div id="extra-examples"></div>

  <template id="example-template">
    <article class="example">
      <h3 class="example-title"></h3>
      <p class="example-description"></p>
    </article>
  </template>
</main>
```

Với cấu trúc này, script có thể tạo các ví dụ mở rộng, còn **hướng dẫn đăng ký chính đã có ngay trong HTML**. Khi JavaScript không chạy, khu vực ví dụ chỉ trống, nhưng người dùng vẫn hoàn thành tác vụ.

### 13.3. `<noscript>` có đủ không?

```html
<noscript>
  <p>
    Không có JavaScript. Bạn vẫn có thể
    <a href="/huong-dan">đọc hướng dẫn đầy đủ</a>.
  </p>
</noscript>
```

`noscript` có thể cung cấp thông điệp phù hợp khi scripting bị tắt hoặc không khả dụng theo chế độ xử lý của trình duyệt. Nhưng nó **không phải giải pháp cho mọi lỗi script**: nếu JavaScript được bật nhưng một file bị lỗi mạng hoặc ném exception, nội dung `noscript` có thể **không xuất hiện**.

Vì vậy, vẫn nên để thông tin thiết yếu và các liên kết hỗ trợ **trong HTML bình thường**, thay vì chỉ đặt chúng trong `noscript`.

## 14. Ví dụ hoàn chỉnh: danh sách bài học có template bổ sung

Giả định trang giới thiệu học liệu HTML có **hai bài cốt lõi** được đưa trực tiếp vào HTML và **hai bài mở rộng** được chèn qua một nút tăng cường. Các đường dẫn chỉ dùng để minh họa; máy chủ thật cần có route tương ứng.

Mục tiêu:

1. Người dùng thấy hai bài học cốt lõi ngay khi tải trang.
2. Khi JavaScript chạy, nút “Hiển thị bài học bổ sung” xuất hiện.
3. Khi nhấn nút, script clone cùng một mẫu hai lần, điền dữ liệu bằng `textContent` và chèn vào danh sách.
4. Người dùng vẫn có liên kết đến **trang học liệu đầy đủ** ngay cả khi script bị lỗi.
5. Mỗi thẻ được tạo có heading và liên kết rõ nghĩa; không có `id` trùng.

### 14.1. Mã HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bài học HTML — Danh sách học liệu</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        line-height: 1.6;
        max-width: 52rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
      }
      .lesson {
        border: 1px solid #888;
        border-radius: 0.5rem;
        margin-block: 0.75rem;
        padding: 0.75rem 1rem;
      }
      .lesson h3 {
        margin-block: 0 0.4rem;
      }
      a:focus-visible,
      button:focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
      button {
        font: inherit;
        padding: 0.5rem 0.8rem;
      }
    </style>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/hoc-lieu">Tất cả học liệu</a>
      </nav>
    </header>

    <main>
      <h1>Học HTML đúng ngữ nghĩa</h1>
      <p>
        Bắt đầu với hai bài học cốt lõi.
        Bạn cũng có thể mở trang học liệu đầy đủ
        nếu nội dung mở rộng không tải được.
      </p>

      <section aria-labelledby="lessons-heading">
        <h2 id="lessons-heading">Các bài học</h2>

        <!-- Nội dung HTML cốt lõi: luôn đọc được. -->
        <ul id="lesson-list">
          <li class="lesson">
            <h3>HTML và cấu trúc tài liệu</h3>
            <p>Tìm hiểu doctype, head, body và heading.</p>
            <a href="/hoc-lieu/html-structure">
              Đọc bài HTML và cấu trúc tài liệu
            </a>
          </li>
          <li class="lesson">
            <h3>Liên kết và điều hướng</h3>
            <p>Dùng liên kết có tên rõ và đường dẫn đúng.</p>
            <a href="/hoc-lieu/links">
              Đọc bài Liên kết và điều hướng
            </a>
          </li>
        </ul>

        <!-- Chỉ hiện nút khi script đã gắn hành vi. -->
        <button id="show-extra" type="button" hidden>
          Hiển thị 2 bài học bổ sung
        </button>

        <p id="load-status" role="status"></p>

        <p>
          <a href="/hoc-lieu">
            Xem tất cả bài học trong thư viện
          </a>.
        </p>
      </section>
    </main>

    <!-- Mẫu không hiển thị cho tới khi được clone và chèn. -->
    <template id="lesson-template">
      <li class="lesson">
        <h3 class="lesson-title"></h3>
        <p class="lesson-description"></p>
        <a class="lesson-link" href="/hoc-lieu">
          Đọc bài học
        </a>
      </li>
    </template>

    <script>
      const list = document.querySelector("#lesson-list");
      const template = document.querySelector("#lesson-template");
      const showButton = document.querySelector("#show-extra");
      const status = document.querySelector("#load-status");

      // Dữ liệu minh họa do ứng dụng kiểm soát.
      const extraLessons = [
        {
          title: "Biểu mẫu và nhãn",
          description: "Gắn label đúng cho các điều khiển nhập.",
          href: "/hoc-lieu/forms"
        },
        {
          title: "Hình ảnh và văn bản thay thế",
          description: "Viết alt phù hợp và tải ảnh có trách nhiệm.",
          href: "/hoc-lieu/images"
        }
      ];

      showButton.addEventListener("click", () => {
        for (const lesson of extraLessons) {
          const fragment = template.content.cloneNode(true);

          fragment.querySelector(".lesson-title").textContent =
            lesson.title;
          fragment.querySelector(".lesson-description").textContent =
            lesson.description;

          const link = fragment.querySelector(".lesson-link");
          link.textContent = "Đọc bài " + lesson.title;
          link.href = lesson.href;

          list.append(fragment);
        }

        showButton.hidden = true;
        status.textContent = "Đã thêm 2 bài học bổ sung.";
      });

      // Chỉ hiện sau khi đã gắn được listener.
      showButton.hidden = false;
    </script>
  </body>
</html>
```

### 14.2. Phân tích luồng thực thi

```mermaid
flowchart TD
  A["Trình duyệt nhận HTML"] --> B["Hiển thị hai li cốt lõi"]
  A --> C["Phân tích template vào DocumentFragment"]
  C --> D{"JavaScript có chạy?"}
  D -->|Không| E["Nội dung cốt lõi và link /hoc-lieu vẫn có"]
  D -->|Có| F["Hiện nút sau khi gắn click listener"]
  F --> G{"Người dùng nhấn nút?"}
  G -->|Chưa| H["Chưa clone mục bổ sung"]
  G -->|Có| I["Clone template hai lần"]
  I --> J["Điền title, description, href"]
  J --> K["Chèn hai li vào ul"]
  K --> L["Thông báo Đã thêm 2 bài học"]
```

Các điểm cần xác minh:

- Ban đầu `#lesson-list` có **2** phần tử `li.lesson`.
- `template.content` chứa **1** mẫu `li.lesson`, nhưng mẫu này chưa được tính là mục của danh sách hiển thị.
- Nút mở rộng chỉ xuất hiện khi script đã chạy đủ để gắn listener.
- Mỗi lần nhấn nút (trước khi nó bị ẩn), script tạo hai **bản sao độc lập**, không di chuyển fragment gốc.
- Sau khi chèn, `#lesson-list` có **4** mục.
- Nút bị ẩn để tránh người dùng vô tình nhân đôi hai mục trong thao tác thông thường.
- `role="status"` thông báo ngắn về cập nhật cho công nghệ hỗ trợ có hỗ trợ cơ chế này.
- Khi JavaScript không chạy, hai mục cốt lõi và liên kết thư viện **vẫn có**.

### 14.3. Độ tin cậy và giới hạn của ví dụ

Trong ví dụ, `extraLessons` là **dữ liệu tĩnh từ script của ứng dụng**, không phải dữ liệu tải từ API. Nếu chuyển sang API thực, phải xử lý thêm lỗi mạng, dữ liệu rỗng, URL không hợp lệ và quyền truy cập; không hiển thị thông báo “đã tải” khi request thất bại.

Các đường `/hoc-lieu/html-structure`, `/hoc-lieu/links`, `/hoc-lieu/forms` và `/hoc-lieu/images` là **đường minh họa**. HTML không tự tạo trang đích. Khi xây hệ thống thực tế, cần triển khai và kiểm tra route tương ứng.

Mẫu không nhằm thay thế một hệ thống render phức tạp hoặc framework; nó cho thấy **cơ chế gốc** mà nhiều giải pháp UI cũng cần hiểu: xây node, điền dữ liệu, đưa vào tài liệu và giữ trải nghiệm cơ bản hoạt động.

## 15. Kiểm thử bằng DevTools: đâu là mẫu, đâu là node đang hiển thị?

### Bước 1 — Kiểm tra DOM trước khi script thêm dữ liệu

Trong ví dụ hoàn chỉnh, mở **Elements** và quan sát `template#lesson-template`. Nội dung bên trong có thể được DevTools hiển thị theo cách riêng, dù không xuất hiện trên trang.

Kiểm tra trong Console:

```js
const template = document.querySelector("#lesson-template");
const list = document.querySelector("#lesson-list");

console.log(template.content.querySelectorAll("li.lesson").length);
// 1: số mục trong bản mẫu.

console.log(list.querySelectorAll("li.lesson").length);
// 2 trước khi người dùng nhấn nút bổ sung.
```

Đừng nhầm **một mục trong template** với **một mục đã nằm trong ul**. Hai tập node khác nhau.

### Bước 2 — Kích hoạt chèn và kiểm tra lại

Nhấn nút **Hiển thị 2 bài học bổ sung**, sau đó đọc:

```js
console.log(list.querySelectorAll("li.lesson").length);
// 4 sau thao tác thành công.

console.log(template.content.querySelectorAll("li.lesson").length);
// Vẫn 1, vì code clone thay vì di chuyển nội dung gốc.
```

Nếu con số còn lại là 2, kiểm tra Console có exception hay không; nếu là 3, một lần clone/chèn có thể bị thiếu; nếu lớn hơn 4, kiểm tra xem listener có chạy lặp hoặc nút có thể được kích hoạt nhiều lần không.

### Bước 3 — Kiểm tra Network

Nếu bạn thêm ảnh hoặc iframe vào template trong một thử nghiệm riêng:

1. Mở **Network**, bật ghi lại request.
2. Tải trang với mẫu nhưng chưa chèn.
3. Quan sát request của tài nguyên bên trong template.
4. Chèn một bản sao và kiểm tra những request mới.
5. Thử cache, mạng chậm và trạng thái chặn bên thứ ba.

Mục tiêu là **xác nhận thực tế thời điểm tải** trên các trình duyệt mục tiêu, không suy diễn hiệu năng chỉ từ việc nội dung ban đầu chưa hiển thị.

### Bước 4 — Kiểm thử không JavaScript

Trong DevTools hoặc cài đặt trình duyệt thử, tắt JavaScript rồi tải lại:

- Có thấy heading `Học HTML đúng ngữ nghĩa` không?
- Có thấy hai bài học cốt lõi không?
- Liên kết `Xem tất cả bài học trong thư viện` có hoạt động không?
- Nút cần JavaScript có được ẩn đi thay vì hiện một hành động không thể kích hoạt không?

Nếu các thông tin này vẫn dùng được, đó là bằng chứng cụ thể rằng **phần nội dung cốt lõi không phụ thuộc việc instantiate template**.

### Bước 5 — Thử bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab qua các liên kết và nút thực tế. Trước khi chèn, node trong mẫu không nên xuất hiện như những điểm focus vô hình trong trang. Sau khi chèn, các link mới phải có tên rõ, có thể focus và mở bằng Enter.

Nếu ứng dụng dùng live region, quan sát thông báo cập nhật có được công bố phù hợp, không gây đọc lặp hoặc chuyển focus bất ngờ. Kiểm tra trường hợp zoom và màn hình hẹp để các card mới không làm tràn bố cục.

### Bước 6 — Kiểm tra nội dung không tin cậy

Trong môi trường thử nghiệm, thay tiêu đề dữ liệu thành:

```text
<b>Không phải markup</b>
```

Vì code dùng `textContent`, trang hiển thị **nguyên văn chuỗi**, không sinh thẻ `b` thật. Đây là kết quả đúng khi mục đích chỉ là hiển thị văn bản. Với các link nhận từ nguồn ngoài, vẫn phải có quy tắc kiểm tra URL riêng.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi/ngộ nhận | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ nội dung template đã hiển thị vì đã có trong HTML | Trang có thể rỗng dù View Source thấy nội dung. | Phải clone/chèn, hoặc render nội dung thiết yếu trực tiếp. |
| Dùng `document.querySelector` để tìm node chỉ nằm trong `template.content` | Nhận `null`. | Truy vấn từ `template.content`. |
| Dùng `template.querySelector(".item")` | Không truy cập cây mẫu theo cách mong muốn. | Dùng `template.content.querySelector(".item")`. |
| Dùng `cloneNode(false)` trên fragment | Không có node con để điền dữ liệu. | Dùng `cloneNode(true)`. |
| Chèn trực tiếp `template.content` nhiều lần | Fragment gốc bị rút node, lần sau không có mẫu. | Clone nội dung trước mỗi lần chèn. |
| Nghĩ `append(fragment)` thêm một wrapper `DocumentFragment` | Cấu trúc đích khác suy đoán. | Hiểu các node con được chuyển vào đích, fragment trống. |
| Ghép dữ liệu người dùng vào `innerHTML` | Có nguy cơ HTML injection/XSS. | Dùng `textContent` và API DOM; sanitize nếu thật sự cần HTML. |
| Gán `href` từ nguồn tùy ý | Có thể tạo đường dẫn/scheme nguy hiểm. | Kiểm tra và giới hạn URL trước khi gán. |
| Clone nhiều phần tử có cùng `id` | Nhãn/ARIA/truy vấn ID sai. | Sinh ID duy nhất cho từng bản sao, sửa tham chiếu. |
| Gắn event listener trên mẫu gốc rồi clone | Listener gắn bằng `addEventListener` không tự được sao chép. | Gắn trên bản sao hoặc dùng event delegation. |
| Chỉ render nội dung chính qua JavaScript | Khi JS lỗi, người dùng không có thông tin. | Server-render HTML chính; template chỉ bổ sung. |
| Chỉ dùng `noscript` làm fallback | JS bật nhưng lỗi tải/exception vẫn có thể làm trang trống. | Giữ nội dung quan trọng trong HTML bình thường. |
| Cho rằng template giữ dữ liệu bí mật | Nội dung vẫn nằm ở client. | Không trả bí mật cho người không có quyền. |
| Cho rằng template bảo đảm không tải tài nguyên | Thời điểm tải phụ thuộc tài nguyên/browser/cách chèn. | Kiểm tra Network và thiết kế cơ chế tải/đồng ý riêng. |
| Dùng template như cách chạy hoặc chặn script tùy ý | Hành vi script theo quy tắc thực thi, không phải bảo đảm bảo mật. | Tách logic JS ra ngoài mẫu, quản lý rõ. |
| Đưa input required chỉ vào template | Khi JS không chạy, trường bắt buộc không tồn tại. | Render trường bắt buộc trực tiếp, kiểm tra server. |
| Dùng template rồi quên ngữ nghĩa | Card được tạo thiếu heading/nhãn/link rõ. | Viết mẫu đúng cấu trúc HTML và kiểm thử trợ năng sau khi chèn. |
| Nghĩ `template` tự tạo custom element | Không có định nghĩa, lifecycle hoặc Shadow DOM chỉ từ mẫu. | Phân biệt template với Custom Elements/Shadow DOM. |
| Nghĩ `template shadowrootmode` luôn là mẫu clone thông thường | Parser có thể xử lý declarative shadow root. | Xem đây là trường hợp đặc biệt và đọc tài liệu riêng. |
| Chỉ kiểm tra tệp HTML bằng validator | Không xác minh JS đã chạy và node được chèn đúng. | Kiểm thử DOM, Network, bàn phím, lỗi JS và server. |

## 17. Bài thực hành: tạo thông báo bổ sung từ một template

### 17.1. Bối cảnh và dữ liệu

Trang “Thông báo khóa học HTML” cần hiển thị một thông báo thiết yếu **ngay cả khi JavaScript không chạy**:

> Nội dung cốt lõi: “Hãy kiểm tra lịch học trước khi tham gia.”

Đường hướng dẫn luôn có sẵn: `/huong-dan`.

Khi JavaScript chạy, trang còn muốn tạo hai thông báo bổ sung từ cùng một mẫu:

| Thứ tự | Tiêu đề | Nội dung | Đường dẫn |
| --- | --- | --- | --- |
| 1 | Mạng chậm | Nếu hình ảnh tải chậm, hãy đọc bản chữ. | `/thong-bao/mang-cham` |
| 2 | Kiểm tra HTML | Dùng trình duyệt và DevTools để xem cây DOM. | `/thong-bao/kiem-tra-html` |

Giả định các URL là **dữ liệu minh họa**, sẽ được triển khai trong ứng dụng thật. Không có API hay backend nào cần được tự phát minh cho bài tập.

### 17.2. Markup khởi đầu

```html
<main>
  <h1>Thông báo khóa học HTML</h1>
  <p>Hãy kiểm tra lịch học trước khi tham gia.</p>
  <p><a href="/huong-dan">Mở hướng dẫn khóa học</a></p>

  <h2>Thông báo bổ sung</h2>
  <ul id="notice-list"></ul>

  <template id="notice-template">
    <li class="notice">
      <h3 class="notice-title"></h3>
      <p class="notice-text"></p>
      <a class="notice-link" href="/thong-bao">
        Đọc thông báo
      </a>
    </li>
  </template>
</main>
```

### 17.3. Yêu cầu thực hành

1. Giải thích phần nào của HTML luôn hiển thị khi không có JavaScript và phần nào **chỉ là mẫu**.
2. Viết JavaScript tìm `#notice-template` và `#notice-list`.
3. Với mỗi thông báo trong bảng, tạo một bản sao sâu của `template.content`.
4. Điền `h3.notice-title`, `p.notice-text` bằng `textContent` và `a.notice-link` bằng tên liên kết rõ cùng `href` được quy định.
5. Chèn hai bản sao vào `ul#notice-list`, **không làm rỗng mẫu gốc**.
6. Sau khi chèn, dự đoán kết quả của `document.querySelectorAll("#notice-list li.notice").length` và `template.content.querySelectorAll("li.notice").length`.
7. Giả sử tiêu đề được thay bằng chuỗi `<img src=x onerror=alert(1)>`. Với `textContent`, trình duyệt phải xử lý chuỗi này như thế nào?
8. Nêu điều gì xảy ra với giao diện nếu JavaScript bị tắt hoặc gặp lỗi trước khi chèn.
9. Giải thích tại sao bạn không nên để các thông báo **khẩn cấp** chỉ tồn tại trong template.
10. Nếu cần thêm một nút tương tác trong mẫu, nên gắn listener vào đâu và làm sao tránh tình huống clone không mang listener?

### 17.4. Đáp án JavaScript tham khảo

```js
const noticeTemplate = document.querySelector("#notice-template");
const noticeList = document.querySelector("#notice-list");

const notices = [
  {
    title: "Mạng chậm",
    text: "Nếu hình ảnh tải chậm, hãy đọc bản chữ.",
    href: "/thong-bao/mang-cham"
  },
  {
    title: "Kiểm tra HTML",
    text: "Dùng trình duyệt và DevTools để xem cây DOM.",
    href: "/thong-bao/kiem-tra-html"
  }
];

for (const notice of notices) {
  const fragment = noticeTemplate.content.cloneNode(true);

  fragment.querySelector(".notice-title").textContent =
    notice.title;
  fragment.querySelector(".notice-text").textContent =
    notice.text;

  const link = fragment.querySelector(".notice-link");
  link.textContent = "Đọc thông báo: " + notice.title;
  link.href = notice.href;

  noticeList.append(fragment);
}
```

Với HTML khởi đầu và dữ liệu đúng như đề bài, sau khi script chạy thành công:

```js
console.log(
  document.querySelectorAll("#notice-list li.notice").length
);
// 2: hai node li đã được chèn vào danh sách.

console.log(
  noticeTemplate.content.querySelectorAll("li.notice").length
);
// 1: mẫu vẫn chứa một li vì ta clone, không di chuyển nó.
```

Nếu phần tử `template` hoặc danh sách đích không tồn tại, script trên sẽ báo lỗi khi truy cập thuộc tính. Với sản phẩm thật có cấu trúc thay đổi, hãy bổ sung kiểm tra phần tử tồn tại và xử lý lỗi phù hợp. Trong bài tập, các phần tử được giả định tồn tại như markup đã cho.

### 17.5. Giải thích kết quả và các câu hỏi còn lại

**Câu 1 và 8:** Heading `Thông báo khóa học HTML`, câu nhắc lịch học và liên kết `/huong-dan` là nội dung HTML bình thường, vẫn xuất hiện khi JavaScript không chạy. Hai thông báo mới không có trong DOM chính cho đến khi script chèn. Nếu script lỗi, phần **cốt lõi không bị mất**.

**Câu 5 và 6:** `cloneNode(true)` tạo một bản `DocumentFragment` mới với `li` làm node con. Khi gọi `noticeList.append(fragment)`, `li` được chuyển vào `ul`, còn fragment bản sao trở nên trống. `noticeTemplate.content` gốc vẫn có một `li` mẫu.

**Câu 7:** Với `textContent`, chuỗi `<img src=x onerror=alert(1)>` được hiển thị như **văn bản**, không tạo thẻ `img` và không chạy thuộc tính sự kiện. Đó là kết quả mong muốn khi thông tin đến từ nguồn không tin cậy. Việc dùng `innerHTML` không được kiểm soát có thể tạo ra rủi ro bảo mật.

**Câu 9:** Nội dung khẩn cấp có thể không đến được người dùng nếu script bị chặn, dữ liệu lỗi hoặc tốc độ mạng quá chậm. Hãy render thông báo khẩn cấp trực tiếp từ server trong HTML hoặc có lối truy cập độc lập.

**Câu 10:** Sau khi clone, bạn có thể tìm nút trên bản sao và dùng `addEventListener()` để gắn hành vi, hoặc dùng **event delegation** trên `#notice-list`. Listener gắn bằng `addEventListener()` trên một node khác không được clone tự động. Nên ưu tiên `a[href]` cho hành động điều hướng thay vì tạo nút chỉ để mở URL.

### 17.6. Tự kiểm tra sau khi sửa bài

| Kiểm tra | Kết quả đạt |
| --- | --- |
| Tắt JavaScript | Vẫn đọc được câu nhắc lịch học và mở `/huong-dan`. |
| Chạy JavaScript | Có đúng 2 thông báo bổ sung trong `ul`. |
| Xem DOM | `template.content` vẫn có một mục mẫu; `ul` có hai mục thực. |
| Kiểm tra tên liên kết | Mỗi liên kết cho biết thông báo nào sẽ mở. |
| Dùng bàn phím | Có thể Tab tới liên kết và Enter để mở. |
| Thử chuỗi chứa dấu `<` | Được hiển thị bằng chữ, không biến thành HTML. |
| Xem Network | Không tự kết luận mẫu đã tải mọi tài nguyên; đo request thực tế. |
| Xem Console | Không có lỗi truy cập phần tử `null` hoặc lỗi do chèn nhiều lần. |

## 18. Câu hỏi củng cố

**Câu 1.** Vì sao `document.querySelector(".title")` có thể trả `null` dù View Source có thẻ `<h2 class="title">` trong `template`?

**Đáp án:** Nội dung mẫu nằm trong `template.content`, không phải con thông thường của DOM chính. Dùng `template.content.querySelector(".title")` hoặc chèn bản sao trước.

**Câu 2.** Có thể dùng `<template>` để giấu một API key trong HTML nhưng chỉ cho admin xem bằng JavaScript không?

**Đáp án:** Không. Nội dung template vẫn được gửi tới client và có thể bị đọc. Quyền truy cập và việc có trả bí mật hay không phải được quyết định ở server.

**Câu 3.** Sau khi gọi `container.append(template.content)`, vì sao lần chèn thứ hai có thể không tạo thêm phần tử?

**Đáp án:** Các node con đã bị **di chuyển** khỏi `template.content` vào container lần đầu. Để lặp lại, dùng `cloneNode(true)` hoặc `importNode(..., true)` trước mỗi lần chèn.

**Câu 4.** Một mẫu có `label for="email"` và `input id="email"`. Vì sao nguy hiểm khi nhân bản nhiều lần?

**Đáp án:** Các bản sao tạo ID trùng nhau, khiến label và tham chiếu DOM/ARIA có thể sai. Cần tạo ID riêng cho mỗi bản sao và cập nhật `for` cùng những thuộc tính tham chiếu.

**Câu 5.** Nội dung trong template có tự tải ảnh ngay khi trình duyệt thấy markup không?

**Đáp án:** Không được xem là một ảnh đang hiển thị chỉ vì nằm trong mẫu; thông thường tài nguyên chưa hoạt động như node đang được kết nối. Nhưng **không nên cam kết tuyệt đối thời điểm tải** cho mọi loại tài nguyên và mọi trình duyệt; kiểm tra Network khi điều đó quan trọng.

**Câu 6.** `cloneNode(true)` có tự sao chép listener đã gắn bằng `addEventListener` trên node gốc không?

**Đáp án:** Không. Listener cần được gắn cho bản sao hoặc được quản lý bằng event delegation.

**Câu 7.** Tại sao không nên đặt hướng dẫn hoàn thành biểu mẫu bắt buộc chỉ trong template?

**Đáp án:** Nếu JavaScript không chạy hoặc tạo mẫu thất bại, người dùng sẽ không thấy hướng dẫn. Hãy render nội dung cốt lõi và các trường bắt buộc bằng HTML gốc, đồng thời kiểm tra dữ liệu ở server.

**Câu 8.** `<template shadowrootmode="open">` có luôn giống `<template>` thường không?

**Đáp án:** Không. Khi parser hỗ trợ Declarative Shadow DOM, thuộc tính `shadowrootmode` kích hoạt cách xử lý đặc biệt nhằm tạo shadow root. Phải phân biệt với template thông thường để clone thủ công.

## 19. Tài liệu tra cứu

- [WHATWG HTML Living Standard — The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element): ngữ nghĩa, nội dung template, cách xử lý trong parser.
- [WHATWG HTML Living Standard — Declarative Shadow DOM](https://html.spec.whatwg.org/multipage/scripting.html#declarative-shadow-roots): trường hợp đặc biệt liên quan `shadowrootmode`.
- [MDN — `<template>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): cú pháp, `content` và ví dụ tạo nội dung từ mẫu.
- [MDN — HTMLTemplateElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTemplateElement): giao diện DOM của phần tử template.
- [MDN — DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment): hành vi của container node và chèn vào DOM.
- [MDN — Node.cloneNode()](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode): sao chép sâu/nông, giới hạn khi clone event listener và nguy cơ ID trùng.
- [MDN — Document.importNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode): sao chép node giữa tài liệu.
- [MDN — Element.append()](https://developer.mozilla.org/en-US/docs/Web/API/Element/append): chèn node hoặc chuỗi vào phần tử đích.
- [MDN — Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent): chèn văn bản an toàn và khác biệt với `innerHTML`.
- [MDN — Web Components](https://developer.mozilla.org/en-US/docs/Web/API/Web_components): bối cảnh Custom Elements, Shadow DOM và template.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn và cấu trúc biểu mẫu có thể sử dụng.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và cấu trúc HTML; **không** thay thế kiểm thử DOM, script, tải tài nguyên và khả năng tiếp cận.

## Ghi nhớ

**`<template>` giữ HTML đã được phân tích nhưng chưa được đưa vào cây hiển thị của tài liệu chính.** Phần tử `template` nằm trong DOM chính; những node mẫu nằm trong **`template.content` (một `DocumentFragment` riêng)**. Để tạo nội dung thật trên trang, thường lấy **`template.content.cloneNode(true)`**, điền dữ liệu bằng `textContent` và thuộc tính DOM phù hợp, rồi chèn vào container bằng `append()`. Nếu chèn **trực tiếp fragment gốc**, các node con bị chuyển đi và mẫu có thể trống; nếu clone nhiều lần, phải chú ý **ID và tham chiếu nhãn/ARIA duy nhất**.

Template **không phải kho bí mật**, **không tự tạo custom element hoặc shadow root**, không tự bảo đảm mọi tài nguyên chưa tải và không làm cho trang tự có nội dung fallback khi JavaScript lỗi. Hãy giữ **thông tin và tác vụ thiết yếu ở HTML có thể đọc ngay**, dùng template cho cấu trúc tái sử dụng và phần tăng cường. Cuối cùng, hãy kiểm tra bản sao được chèn bằng DevTools, bàn phím, công nghệ hỗ trợ, Network và các tình huống CSS/JavaScript không hoạt động. Đó là cách kết hợp **tái sử dụng cấu trúc** với **khả năng tiếp cận và độ bền của trang web**.
