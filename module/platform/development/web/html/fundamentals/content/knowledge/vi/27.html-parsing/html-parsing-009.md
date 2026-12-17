# Dùng công cụ kiểm tra DOM để xác minh cấu trúc thực tế

**Chương:** Phân tích tài liệu  
**Học phần:** WEB_HTML

Bạn mở một tệp HTML và thấy dòng sau:

```html
<table>
  <tr>
    <td>HTML</td>
  </tr>
</table>
```

Nhưng trong tab **Elements** của DevTools, cấu trúc lại trông như thế này:

```html
<table>
  <tbody>
    <tr>
      <td>HTML</td>
    </tr>
  </tbody>
</table>
```

Một lập trình viên khác thấy đoạn mã nguồn:

```html
<p>
  Giới thiệu
  <div class="hop">Nội dung nổi bật</div>
  Tiếp tục
</p>
```

rồi ngạc nhiên vì công cụ kiểm tra DOM cho biết `<div>` **không hề nằm trong `<p>`**. Đây không nhất thiết là trình duyệt “làm sai”. HTML parser có những thuật toán xử lý cú pháp, tự đóng phần tử, chèn phần tử ngầm định và phục hồi lỗi để xây dựng **cây DOM thực tế**.

Khi học HTML, không đủ chỉ đọc mã nguồn rồi suy rằng DOM có đúng cấu trúc thụt lề như tệp. Bạn cần biết cách **quan sát bằng chứng**: so sánh HTML được gửi tới trình duyệt, DOM mà parser tạo ra, các thay đổi do JavaScript thực hiện và cách trang được thể hiện cho người dùng.

Bài này thuộc chương **Phân tích tài liệu** của WEB_HTML. Mục tiêu là xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận, và hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc gặp lỗi. Chúng ta sẽ dùng **DevTools**, **Console**, **Network** và một trang thực hành tự chứa để xác minh thay vì đoán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML nguồn**, **DOM đang hoạt động**, **cây accessibility** và **giao diện đã được CSS bố trí**.
2. Mở và dùng tab **Elements/Inspector** để quan sát cấu trúc, thứ tự cha–con, thuộc tính, text node và các phần tử đã bị thay đổi.
3. Dùng **View Source** và **Network Response** để đối chiếu HTML ban đầu với DOM sau khi parser/JavaScript xử lý.
4. Nhận ra các biến đổi thường gặp của HTML parser: phần tử `html/head/body` ngầm định, `<tbody>` được chèn, `<li>` tự đóng, `<p>` tự kết thúc khi gặp phần tử khối không hợp lệ, và việc sắp xếp lại nội dung sai vị trí trong bảng.
5. Dùng `querySelector()`, `querySelectorAll()`, `children`, `childNodes`, `parentElement`, `closest()`, `matches()`, `outerHTML` và `getAttribute()` để kiểm chứng giả thuyết.
6. Phân biệt `NodeList` tĩnh với `HTMLCollection` sống khi DOM bị cập nhật.
7. Hiểu vì sao DOM có thể thay đổi sau `DOMContentLoaded` hoặc khi script, framework và thao tác người dùng chạy.
8. Quan sát `<template>`, Shadow DOM, `<iframe>` và giới hạn phạm vi tìm kiếm.
9. Kiểm tra nội dung bị ẩn, trạng thái focus và **cây accessibility** mà không nhầm chúng với việc node có hay không trong DOM.
10. Xây dựng một quy trình chẩn đoán lỗi cấu trúc và các tình huống CSS/JavaScript/tài nguyên tải chậm, có thể lặp lại và ghi nhận kết quả.

---

## 1. DOM là kết quả của quá trình phân tích và thao tác, không phải bản sao văn bản

**DOM** là viết tắt của *Document Object Model*. Nó mô hình hóa tài liệu thành những đối tượng có quan hệ cha–con, anh em và thuộc tính, để trình duyệt và script có thể truy cập hoặc sửa đổi.

Ví dụ mã nguồn:

```html
<main>
  <h1>Học HTML</h1>
  <p>Nội dung đầu tiên.</p>
</main>
```

Sau khi parser xử lý, chúng ta có thể hình dung:

```text
Document
└── html
    ├── head
    └── body
        └── main
            ├── h1
            │   └── "Học HTML"
            └── p
                └── "Nội dung đầu tiên."
```

Sơ đồ đơn giản này bỏ qua các text node chứa khoảng trắng để dễ nhìn. Trong DOM thực tế, **khoảng trắng và xuống dòng giữa các thẻ có thể trở thành text node**.

### 1.1. Bốn lớp cần phân biệt

| Lớp | Câu hỏi | Nơi quan sát phù hợp |
| --- | --- | --- |
| **HTML phản hồi/nguồn** | Máy chủ hoặc tệp đã cung cấp những ký tự HTML nào? | Network → Response, View Source |
| **DOM thực tế** | Browser parser và script đã tạo các node/quan hệ nào? | Elements/Inspector, Console |
| **Cây accessibility** | Công nghệ hỗ trợ nhận biết tên, vai trò và trạng thái nào? | Accessibility pane, trình đọc màn hình |
| **Trình bày/layout** | Phần tử có hiển thị, kích thước và vị trí ra sao? | Trang hiển thị, Styles, Computed, Layout |

Không nên dùng kết quả của một lớp để thay thế kết luận của lớp khác.

Ví dụ:

```html
<p hidden>Ghi chú chưa hiển thị</p>
```

Đoạn `<p>` **vẫn có trong DOM**, dù có thể không xuất hiện trên màn hình và thường không nằm trong cây accessibility đang được trình bày. `document.querySelector("p")` vẫn tìm thấy nó.

### 1.2. DOM không giống “mỗi dòng HTML là một node”

Một dòng HTML có thể chứa nhiều phần tử; một phần tử có thể trải dài nhiều dòng. Text node cũng có thể chứa nhiều ký tự, kể cả khoảng trắng.

```html
<div>
  Xin chào
  <strong>HTML</strong>
</div>
```

Cây DOM đơn giản:

```text
div
├── #text: "\n  Xin chào\n  "
├── strong
│   └── #text: "HTML"
└── #text: "\n"
```

Vì vậy, `div.childNodes.length` có thể lớn hơn `div.children.length`.

### 1.3. DOM là cấu trúc có thể thay đổi

Nếu script chạy:

```js
const p = document.createElement("p");
p.textContent = "Được thêm sau khi tải.";
document.body.append(p);
```

cây DOM đang hoạt động có thêm `<p>` mà **mã HTML được máy chủ gửi ban đầu không hề chứa**.

Kết luận quan trọng:

> Khi muốn biết trình duyệt đang thực sự làm việc với cấu trúc nào, hãy kiểm tra **DOM tại đúng thời điểm** thay vì chỉ đọc HTML nguồn.

---

## 2. Chuẩn bị công cụ kiểm tra

Phần lớn trình duyệt desktop hiện đại có **Developer Tools**. Tên tab và vị trí các công cụ có thể hơi khác nhau giữa Chrome, Edge, Firefox và Safari.

### 2.1. Mở DevTools

Thông thường:

- Nhấp chuột phải lên nội dung muốn kiểm tra → **Inspect / Kiểm tra**.
- Hoặc mở DevTools từ menu công cụ phát triển của trình duyệt.
- Trong nhiều trình duyệt trên Windows/Linux, phím `F12` hoặc `Ctrl+Shift+I` có thể mở DevTools.
- Trong nhiều trình duyệt trên macOS, thường có phím tắt tương ứng qua `Cmd+Option+I` sau khi tính năng developer được bật.

Không nhất thiết mọi thiết bị di động hoặc trình duyệt nhúng đều có DevTools giống desktop. Nếu sản phẩm chạy trong webview, có thể cần công cụ remote debugging tương ứng.

### 2.2. Những bảng chính của bài

| Công cụ | Dùng khi nào? |
| --- | --- |
| **Elements / Inspector** | Xem cây DOM hiện tại, thứ tự phần tử, attribute, text node, shadow root. |
| **Console** | Chạy lệnh JavaScript đọc DOM và kiểm tra kết quả cụ thể. |
| **Network** | Xem tài liệu HTML thực tế đã tải, request/response và lỗi tài nguyên. |
| **Sources / Debugger** | Tìm script tạo/sửa DOM, đặt breakpoint khi cần. |
| **Accessibility** | Kiểm tra accessible name, role, state, cấu trúc phục vụ công nghệ hỗ trợ. |
| **Styles / Computed** | Phân biệt lỗi DOM với lỗi CSS làm phần tử trông như biến mất. |

### 2.3. Cách chọn đúng phần tử

Nếu muốn kiểm tra nút “Gửi”:

1. Mở trang.
2. Nhấp chuột phải vào **nút Gửi** → Inspect.
3. Trong Elements, quan sát phần tử được chọn.
4. Mở rộng các node cha nếu cần.
5. Ghi lại tên thẻ, `id`, `class`, `name`, `type`, vị trí trong form.
6. So sánh với HTML mà bạn nghĩ mình đã viết.

Đừng giả định vị trí thụt lề trên màn hình DevTools tương ứng một-một với mã nguồn chưa được parse.

### 2.4. `$0` trong Console

Nhiều DevTools cung cấp biến tiện ích **`$0`** để truy cập phần tử đang được chọn trong Elements:

```js
console.log($0);
console.dir($0);
console.log($0.outerHTML);
```

`$0` là **tiện ích riêng của DevTools**, không phải một API chuẩn để đưa vào JavaScript sản phẩm. Ở một số công cụ nó có thể không được hỗ trợ.

Một cách độc lập với tiện ích DevTools là dùng ID:

```js
const nutGui = document.querySelector("#nut-gui");
console.log(nutGui);
```

### 2.5. Cẩn thận khi chạy code lạ trong Console

Console có quyền thao tác với trang đang mở. **Không dán lệnh từ nguồn không tin cậy**; mã có thể đọc dữ liệu của trang, sửa giao diện hoặc gửi thông tin ra ngoài. Những ví dụ trong bài chỉ dùng để kiểm tra trang thực hành; khi kiểm tra hệ thống thật, tránh sao chép dữ liệu cá nhân và thông tin đăng nhập vào log.

---

## 3. HTML parser tự tạo một số phần tử ngầm định

Không phải thẻ nào thấy trong DOM cũng phải xuất hiện nguyên văn ở mã HTML đầu vào.

### 3.1. `html`, `head`, `body` có thể được suy ra

Một tài liệu HTML tối giản:

```html
<!doctype html>
<title>Trang tối giản</title>
<h1>Xin chào</h1>
<p>Bài học đầu tiên.</p>
```

Trình duyệt có thể tạo các phần tử cấu trúc cần thiết:

```html
<html>
  <head>
    <title>Trang tối giản</title>
  </head>
  <body>
    <h1>Xin chào</h1>
    <p>Bài học đầu tiên.</p>
  </body>
</html>
```

Đây là **hình minh họa cấu trúc DOM**, không phải một bản sao từng ký tự của response. Serializer có thể biểu diễn khoảng trắng và thuộc tính khác nhau.

Kiểm tra:

```js
console.log(document.documentElement.tagName); // "HTML"
console.log(document.head.tagName);            // "HEAD"
console.log(document.body.tagName);            // "BODY"
```

**Nên viết HTML rõ ràng** với `<!doctype html>`, `<html lang>`, `<head>`, `<body>` trong tài liệu học hoặc sản phẩm, dù parser có thể suy ra nhiều cấu trúc. Việc viết rõ cải thiện khả năng đọc mã, quốc tế hóa và bảo trì.

### 3.2. `<tbody>` được parser chèn khi cần

Nguồn HTML:

```html
<table id="bang-demo">
  <tr>
    <th>Bài</th>
    <th>Trạng thái</th>
  </tr>
  <tr>
    <td>HTML</td>
    <td>Đã học</td>
  </tr>
</table>
```

DOM sau HTML parsing thường có:

```html
<table id="bang-demo">
  <tbody>
    <tr>
      <th>Bài</th>
      <th>Trạng thái</th>
    </tr>
    <tr>
      <td>HTML</td>
      <td>Đã học</td>
    </tr>
  </tbody>
</table>
```

Điều này quan trọng cho selector:

```js
document.querySelectorAll("#bang-demo > tr").length;
// 0 khi parser đã tạo tbody nằm giữa table và tr

document.querySelectorAll("#bang-demo > tbody > tr").length;
// 2 trong ví dụ
```

Đây là lý do một selector `table > tr` có thể không hoạt động khi chạy trên HTML được parser phân tích.

**Giải pháp:** Viết `<thead>`, `<tbody>`, `<tfoot>` rõ ràng khi phù hợp, và kiểm tra cây DOM thực tế thay vì dựa vào quan hệ cha–con tưởng tượng.

### 3.3. `<li>` có thể tự đóng theo quy tắc parser

Nguồn:

```html
<ul id="chu-de">
  <li>HTML
  <li>CSS
  <li>JavaScript
</ul>
```

Trong cú pháp HTML, một số end tag có thể được bỏ qua trong những điều kiện hợp lệ. Parser tạo **ba `<li>` anh em**, không phải ba phần tử lồng nhau chỉ vì thiếu `</li>`:

```text
ul#chu-de
├── li → "HTML"
├── li → "CSS"
└── li → "JavaScript"
```

Kiểm tra:

```js
document.querySelectorAll("#chu-de > li").length;
// 3
```

**Không phải mọi thẻ đóng đều tùy ý bỏ được.** Khi dạy và bảo trì, viết các thẻ đóng rõ ràng thường dễ kiểm soát hơn, đặc biệt khi có lồng nhiều thành phần.

### 3.4. `<p>` không chứa tùy ý một `<div>`

Một ví dụ HTML sai cấu trúc:

```html
<p id="mo-ta">
  Giới thiệu
  <div id="hop">Nội dung nổi bật</div>
  Tiếp tục
</p>
```

Nhiều người tưởng `<div>` là con của `<p>`. Nhưng parser HTML sẽ **kết thúc phần tử `<p>`** khi gặp cấu trúc không hợp lệ như `<div>` trong ngữ cảnh này.

Một biểu diễn đơn giản, bỏ qua whitespace:

```text
p#mo-ta → "Giới thiệu"
div#hop → "Nội dung nổi bật"
#text   → "Tiếp tục"
p       → có thể là phần tử p rỗng do end tag cuối
```

Để xác minh:

```js
const moTa = document.querySelector("#mo-ta");
const hop = document.querySelector("#hop");

console.log(moTa.contains(hop)); // false
console.log(hop.parentElement === moTa); // false
```

**Sửa bằng cấu trúc hợp lệ**, không cố dùng CSS để “đẩy” `<div>` về trong `<p>`:

```html
<section id="mo-ta">
  <p>Giới thiệu</p>
  <div id="hop">Nội dung nổi bật</div>
  <p>Tiếp tục</p>
</section>
```

Trong bản sửa, section là vùng chứa cả ba phần tử.

### 3.5. Nội dung không phù hợp bên trong bảng có thể bị chuyển vị trí

Ví dụ không nên viết:

```html
<table id="bang-sai">
  <div id="thong-bao">Đang tải dữ liệu</div>
  <tr><td>HTML</td></tr>
</table>
```

Một `<div>` tùy ý không phải con trực tiếp hợp lệ của `<table>` theo cấu trúc bảng. HTML parser có cơ chế xử lý lỗi, trong đó có quy tắc thường gọi là **foster parenting**, có thể đưa phần tử không hợp lệ **ra vị trí khác bên ngoài bảng**.

Khi dùng DevTools, bạn có thể thấy `#thong-bao` đứng **trước hoặc ngoài table** thay vì trong bảng.

Đừng xây sản phẩm dựa vào hành vi sửa lỗi của parser. Nếu muốn thông báo tải dữ liệu, đặt riêng:

```html
<p id="thong-bao" role="status">Đang tải dữ liệu.</p>

<table id="bang-du-lieu">
  <caption>Danh sách bài học</caption>
  <tbody>
    <tr><td>HTML</td></tr>
  </tbody>
</table>
```

### 3.6. Parser sửa lỗi không đồng nghĩa HTML hợp lệ

Một trang “trông vẫn chạy” **không chứng minh** cấu trúc HTML ban đầu đúng. HTML parser được thiết kế để phục hồi nhiều lỗi cú pháp và xây DOM có thể xử lý.

Do đó, hãy tách:

- **Kiểm tra conformance:** mã nguồn có hợp lệ theo HTML hay không.
- **Quan sát DOM:** trình duyệt thực sự đã tạo cấu trúc nào.
- **Kiểm thử giao diện:** cấu trúc đó có dùng tốt bằng chuột, bàn phím và công nghệ hỗ trợ hay không.

Cả ba đều cần thiết trong những tình huống quan trọng.

---

## 4. Quy trình so sánh mã nguồn với DOM

Một phép kiểm có ích phải phân biệt **trước parsing**, **sau parsing** và **sau JavaScript**.

### 4.1. Bước 1 — Nhìn vào response HTML

Nếu trang được tải qua HTTP/HTTPS:

1. Mở DevTools → Network.
2. Reload trang để thu thập request.
3. Chọn request của **Document** chính.
4. Xem tab **Response** hoặc thông tin tương ứng.
5. Tìm đoạn HTML chứa phần tử cần kiểm tra.

Nếu trang là tệp `file://`, cách xem Response có thể khác hoặc không hiển thị giống một request HTTP. Khi đó hãy dùng chức năng **View Page Source** hoặc mở tệp nguồn bằng trình soạn thảo.

Nguồn HTML cho biết **dữ liệu đầu vào** chứ chưa nói chính xác parser đã tạo DOM ra sao.

### 4.2. Bước 2 — Mở Elements

Trong Elements/Inspector, tìm phần tử theo ID hoặc dùng chức năng tìm kiếm trong cây DOM.

Ví dụ mã nguồn có:

```html
<table id="bang-demo">
  <tr><td>HTML</td></tr>
</table>
```

Elements có thể hiển thị:

```text
table#bang-demo
└── tbody
    └── tr
        └── td
```

Đây là dữ kiện về **cây đang hoạt động**.

### 4.3. Bước 3 — Xác nhận bằng Console

```js
const bang = document.querySelector("#bang-demo");

console.log(bang?.firstElementChild?.tagName);
// "TBODY" nếu ví dụ đã được parser chèn tbody

console.log(bang?.querySelector("tbody") !== null);
// true
```

Không nên kết luận chỉ từ việc một thẻ trông thụt vào trong View Source.

### 4.4. Bước 4 — Tạm tắt JavaScript và tải lại

Nếu DevTools cho phép tắt JavaScript:

1. Tắt JavaScript.
2. **Reload trang**; chỉ tắt JS sau khi trang đã chạy không hoàn tác các thay đổi DOM cũ.
3. Kiểm tra Elements một lần nữa.
4. So sánh những node có/không.
5. Bật lại JavaScript và reload để trở về trạng thái bình thường.

Nếu `<tbody>` vẫn tồn tại khi JS bị tắt, khả năng cao đó là kết quả của **HTML parsing**. Nếu một button “Thêm bài” chỉ xuất hiện khi script chạy, đó là **nội dung được tạo bởi JavaScript**.

### 4.5. Bước 5 — Ghi lại quan sát

Một bảng ghi kết quả tối thiểu:

| Hiện tượng | HTML nguồn | DOM có JS | DOM không JS | Nhận xét |
| --- | --- | --- | --- | --- |
| `tbody` trong bảng | Không viết | Có | Có | Parser chèn. |
| Nút nâng cao do script tạo | Không viết | Có | Không | JS thêm. |
| Heading chính | Có | Có | Có | Nội dung HTML gốc. |
| Link đến bài học | Có | Có | Có | Hành vi native. |

Chỉ sau khi có bằng chứng như vậy mới nên sửa selector, markup hoặc logic script.

---

## 5. Elements/Inspector: đọc đúng cây DOM

### 5.1. Tên thẻ và thuộc tính

Nếu Elements hiển thị:

```html
<button id="nut-gui" type="submit" disabled>
  Gửi
</button>
```

hãy đặt những câu hỏi cụ thể:

- Đây có thật là `<button>` hay một `<div>` được CSS làm giống nút?
- `id` có bị trùng với phần tử khác không?
- `type="submit"` có đúng chức năng và vị trí trong form không?
- `disabled` có đang tồn tại trong DOM không?
- Phần tử này thuộc form nào, có bị parser sắp xếp ra ngoài form do mã không hợp lệ không?

### 5.2. Mở các node cha

Khi một input không được gửi lên server, có thể do:

- Không có thuộc tính `name`.
- Đang `disabled`.
- Nằm ngoài form mong đợi.
- Được tạo nhưng chưa gắn vào document.
- Có `form` attribute trỏ tới một form khác.
- Script tự chặn submit.

Dùng Elements để kiểm tra **quan hệ thực** giữa input và form; Console có thể kiểm tra thêm:

```js
const input = document.querySelector("#email");

console.log(input?.name);
console.log(input?.disabled);
console.log(input?.form);
```

`input.form` giúp xác định form owner, không nên chỉ dựa vào input có thụt vào dưới `<form>` hay không vì HTML còn hỗ trợ liên kết bằng thuộc tính `form`.

### 5.3. Node bị ẩn vẫn có thể nằm trong DOM

```html
<section id="thong-tin" hidden>
  <h2>Thông tin bổ sung</h2>
</section>
```

Console:

```js
const section = document.querySelector("#thong-tin");

console.log(section !== null); // true
console.log(section.hidden);   // true
```

**Có trong DOM** và **đang hiển thị** là hai mệnh đề khác nhau.

### 5.4. Tab Styles và Computed chỉ giải thích CSS

Nếu một phần tử có trong DOM nhưng không thấy trên màn hình, kiểm tra:

- Thuộc tính HTML `hidden`.
- CSS `display: none`.
- CSS `visibility: hidden`.
- Vùng cha đang bị ẩn.
- Kích thước và overflow.
- Vị trí/layer che khuất.
- Điều kiện media query.

`getComputedStyle(element)` cho biết style tính toán được, không thay đổi câu trả lời về **cây DOM**.

```js
const el = document.querySelector("#thong-tin");

console.log(getComputedStyle(el).display);
```

Kết quả CSS không chứng minh element bị loại khỏi DOM.

### 5.5. Thử sửa DOM trong DevTools không sửa tệp nguồn

Nhiều DevTools cho phép:

- Sửa văn bản trực tiếp.
- Đổi attribute.
- “Edit as HTML”.
- Xóa một node.
- Kéo thả sắp xếp node.

Những thay đổi này thường chỉ áp dụng **tạm thời trong tab hiện tại**. Reload có thể đưa DOM trở lại kết quả của HTML nguồn và script.

Không nhầm **thử nghiệm tại chỗ** với việc đã sửa tệp `.html` hoặc ứng dụng trên server.

---

## 6. Console: chọn chính xác phần tử cần kiểm chứng

### 6.1. `getElementById`

```js
const tieuDe = document.getElementById("tieu-de");

console.log(tieuDe);
```

Dùng khi đã biết ID. Nếu không có node tương ứng, kết quả là `null`.

### 6.2. `querySelector`

```js
const tieuDe = document.querySelector("main h1");
```

Trả về **phần tử đầu tiên** phù hợp với CSS selector trong phạm vi tìm kiếm, hoặc `null`.

### 6.3. `querySelectorAll`

```js
const links = document.querySelectorAll("nav a[href]");

console.log(links.length);
```

Trả về một **NodeList tĩnh** chứa các phần tử phù hợp tại thời điểm gọi.

Bạn có thể lặp:

```js
for (const link of links) {
  console.log(link.textContent.trim(), link.href);
}
```

### 6.4. Chú ý selector cha–con và hậu duệ

```html
<main id="noi-dung">
  <section>
    <h2>Mục A</h2>
  </section>
</main>
```

Hai selector khác nhau:

```js
document.querySelectorAll("#noi-dung > h2").length;
// 0: h2 không phải con trực tiếp của main

document.querySelectorAll("#noi-dung h2").length;
// 1: h2 là hậu duệ của main
```

Dấu `>` yêu cầu **quan hệ cha–con trực tiếp**. Khoảng trắng biểu thị **quan hệ hậu duệ**.

Không nên “sửa” selector tùy tiện trước khi xác minh vị trí node bằng Elements.

### 6.5. Giới hạn vùng tìm kiếm

```html
<section id="a">
  <h2>Phần A</h2>
</section>

<section id="b">
  <h2>Phần B</h2>
</section>
```

Thay vì:

```js
document.querySelector("h2");
```

có thể chọn đúng vùng:

```js
const sectionB = document.querySelector("#b");
const headingB = sectionB.querySelector("h2");

console.log(headingB.textContent);
```

Phạm vi rõ ràng tránh nhầm khi một trang có nhiều phần tử cùng loại.

### 6.6. Dùng `closest()` để tìm tổ tiên

```html
<article class="bai-hoc">
  <section>
    <button type="button" id="nut-mo">Mở</button>
  </section>
</article>
```

```js
const nut = document.querySelector("#nut-mo");
const baiHoc = nut.closest("article.bai-hoc");

console.log(baiHoc?.tagName); // "ARTICLE"
```

`closest()` tìm phần tử **chính nó hoặc tổ tiên gần nhất** phù hợp selector, không tìm theo nội dung văn bản.

### 6.7. Dùng `matches()` để xác nhận selector

```js
const nut = document.querySelector("#nut-mo");

console.log(nut.matches('button[type="button"]'));
// true
```

Công cụ này hữu ích khi có selector phức tạp mà bạn muốn biết nó có áp dụng cho một node đang chọn không.

### 6.8. `contains()` kiểm tra quan hệ trong DOM

```js
const main = document.querySelector("main");
const nut = document.querySelector("#nut-mo");

console.log(main.contains(nut));
```

Kết quả phản ánh quan hệ chứa node trong cây, không phụ thuộc việc node có cùng một vị trí hiển thị do CSS hay không.

---

## 7. `children`, `childNodes` và text node

Một trong những lỗi kiểm tra DOM phổ biến là **đếm nhầm node**.

### 7.1. Ví dụ có khoảng trắng

```html
<ul id="danh-sach">
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

Có thể kiểm tra:

```js
const ul = document.querySelector("#danh-sach");

console.log(ul.children.length);
console.log(ul.childNodes.length);
```

- `children` chỉ gồm **các child element**.
- `childNodes` gồm **tất cả child node**: element, text, comment, v.v.

Nếu mã nguồn có xuống dòng/indentation, `childNodes.length` có thể lớn hơn 2, vì khoảng trắng giữa các `<li>` được biểu diễn thành text node.

### 7.2. Duyệt từng loại node

```js
const ul = document.querySelector("#danh-sach");

for (const node of ul.childNodes) {
  console.log({
    type: node.nodeType,
    name: node.nodeName,
    value: node.nodeValue
  });
}
```

Các giá trị `nodeType` thường gặp:

| Giá trị | Loại node |
| --- | --- |
| `1` | `ELEMENT_NODE` |
| `3` | `TEXT_NODE` |
| `8` | `COMMENT_NODE` |
| `9` | `DOCUMENT_NODE` |
| `11` | `DOCUMENT_FRAGMENT_NODE` |

Có thể dùng hằng để tránh ghi số:

```js
if (node.nodeType === Node.TEXT_NODE) {
  console.log("Văn bản:", node.textContent);
}
```

### 7.3. `firstChild` khác `firstElementChild`

```js
const ul = document.querySelector("#danh-sach");

console.log(ul.firstChild);
console.log(ul.firstElementChild);
```

Nếu có whitespace trước `<li>` đầu tiên:

- `firstChild` có thể là text node.
- `firstElementChild` là `<li>`.

Đây là lý do code muốn đi tới **phần tử con** nên cân nhắc dùng API có chữ `Element` thay vì `firstChild`.

### 7.4. `textContent` không phải HTML markup

```js
const li = document.querySelector("#danh-sach li");

console.log(li.textContent); // "HTML"
console.log(li.outerHTML);   // "<li>HTML</li>"
```

`textContent` là văn bản của node và hậu duệ; `outerHTML` là biểu diễn chuỗi HTML được **serialize** của phần tử và cây con trong phạm vi tương ứng.

Nếu một phần tử có các con ẩn bằng CSS, `textContent` vẫn có thể gồm văn bản của chúng. Nó không tương đương “văn bản mà người dùng nhìn thấy”.

### 7.5. `innerText` cần hiểu thêm về render

`innerText` phụ thuộc nhiều hơn vào cách nội dung được trình bày và quy tắc layout, trong khi `textContent` đọc văn bản node không xét CSS theo cùng cách.

Khi chỉ muốn kiểm tra **nội dung DOM**, ưu tiên `textContent`. Khi muốn phân tích **văn bản được trình bày**, cần xét thêm `innerText`, CSS và công nghệ hỗ trợ, nhưng không coi một API duy nhất là bằng chứng đầy đủ về trải nghiệm người dùng.

---

## 8. `outerHTML`, `innerHTML` và việc serialize DOM

### 8.1. Xem cấu trúc sau parsing

```js
const bang = document.querySelector("#bang-demo");

console.log(bang.outerHTML);
```

Nếu parser đã chèn `<tbody>`, `outerHTML` có thể chứa `<tbody>` ngay cả khi mã HTML nguồn không viết nó.

**Điều quan trọng:** `outerHTML` không nhất thiết tái tạo **chính xác mọi ký tự** của nguồn: parser và serializer có những quy tắc biểu diễn riêng về attribute, ký tự đặc biệt, khoảng trắng và phần tử ngầm định.

### 8.2. `innerHTML` chỉ gồm nội dung bên trong

```js
const box = document.querySelector("#box");

console.log(box.innerHTML);
console.log(box.outerHTML);
```

- `innerHTML`: markup của **các con**.
- `outerHTML`: markup của **chính phần tử và các con**.

Đừng dùng `outerHTML` như bản sao bất biến của response HTML.

### 8.3. `innerHTML` là công cụ thay DOM, không chỉ là công cụ đọc

Khi viết:

```js
box.innerHTML = "<p>Văn bản mới</p>";
```

các node con cũ có thể bị loại khỏi box và thay bằng node được parse từ chuỗi.

Hệ quả có thể gồm:

- Mất node mà người dùng đang focus.
- Mất nội dung input đang nhập.
- Mất event handler đã gắn trực tiếp lên node bị thay thế.
- Làm test trước/sau trả kết quả khác.
- Gây rủi ro bảo mật nếu chuỗi chứa HTML không tin cậy.

Nếu chỉ cần chèn văn bản người dùng, dùng:

```js
box.textContent = userProvidedText;
```

Đây là lựa chọn an toàn hơn so với biến văn bản chưa tin cậy thành HTML có thể được parser diễn giải.

### 8.4. `insertAdjacentHTML()` cũng parse chuỗi trong ngữ cảnh cụ thể

```js
box.insertAdjacentHTML("beforeend", "<p>Đoạn thêm</p>");
```

DOM được cập nhật, nhưng việc parse **fragment** có thể chịu quy tắc khác với parse một tài liệu HTML đầy đủ. Không suy rằng mọi chuỗi HTML bất kỳ, ở mọi vị trí chèn, sẽ sinh cùng cấu trúc.

### 8.5. “Cùng chuỗi HTML” chưa chắc “cùng DOM”

Kết quả phụ thuộc vào:

- Tài liệu được parse ở chế độ HTML hay XML.
- Vị trí/ngữ cảnh chèn.
- Phần tử cha, nhất là `<table>`, `<select>`, `<template>`.
- Tình trạng parser tại thời điểm gặp token.
- JavaScript có thay đổi DOM sau đó không.
- Shadow DOM có tham gia không.

Với các lỗi cấu trúc khó, hãy xây **một ví dụ tối thiểu có thể tái tạo** thay vì chỉ xem ảnh chụp đoạn mã nguồn.

---

## 9. NodeList tĩnh và HTMLCollection sống

DOM có thể thay đổi. Không phải mọi danh sách node được API trả về đều có cùng hành vi khi thay đổi xảy ra.

### 9.1. `querySelectorAll()` tạo NodeList tĩnh

```html
<ul id="bai-hoc">
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

```js
const ul = document.querySelector("#bai-hoc");
const danhSachBanDau = ul.querySelectorAll("li");

console.log(danhSachBanDau.length); // 2

const li = document.createElement("li");
li.textContent = "JavaScript";
ul.append(li);

console.log(danhSachBanDau.length); // vẫn là 2
console.log(ul.querySelectorAll("li").length); // 3
```

`danhSachBanDau` là danh sách **tĩnh** phản ánh các kết quả khi được lấy.

### 9.2. `children` là HTMLCollection sống

```js
const ul = document.querySelector("#bai-hoc");
const cacCon = ul.children;

console.log(cacCon.length);
```

Nếu bạn thêm hoặc bớt child element, `cacCon.length` sẽ phản ánh thay đổi vì đây là **HTMLCollection sống**.

### 9.3. `childNodes` là NodeList sống

`childNodes` cũng là một danh sách node **sống**, dù tên loại là NodeList:

```js
const ul = document.querySelector("#bai-hoc");
const tatCaNode = ul.childNodes;
```

Khi script thêm text node hoặc element, collection này cũng thay đổi.

**Đừng học nhầm quy tắc “mọi NodeList đều tĩnh”.** `querySelectorAll()` trả NodeList tĩnh, còn `childNodes` là NodeList sống.

### 9.4. Vì sao khác biệt này quan trọng?

Một script lặp và xóa phần tử ngay trong HTMLCollection sống có thể khiến các chỉ số liên tiếp dịch chuyển:

```js
const children = ul.children;
```

Nếu muốn xử lý một **ảnh chụp danh sách** ổn định, có thể tạo array:

```js
const snapshot = [...ul.children];
```

Sau đó lặp `snapshot` khi cần. Tùy tác vụ, một danh sách sống cũng hữu ích; vấn đề là phải biết mình đang dùng loại nào.

---

## 10. Thời điểm DOM được tạo và bị thay đổi

### 10.1. Không phải lúc nào `document.body` cũng có sẵn

Nếu script chạy trong `<head>` **trước khi parser tạo body**:

```html
<head>
  <script>
    console.log(document.body);
  </script>
</head>
```

kết quả có thể là `null`. Đây là vấn đề **thời điểm**, không chứng minh tài liệu sẽ không có body.

### 10.2. Sự kiện `DOMContentLoaded`

Một mẫu quen thuộc:

```js
document.addEventListener("DOMContentLoaded", () => {
  const main = document.querySelector("main");

  console.log("DOM đã được parse:", main);
});
```

`DOMContentLoaded` được phát khi HTML đã được phân tích xong và các script `defer`/module liên quan được thực thi theo quy tắc, nhưng **không cần đợi tất cả ảnh và tài nguyên phụ tải xong**.

Nếu code chỉ cần biết cấu trúc HTML đã được parser tạo, đây thường là một mốc hữu ích.

### 10.3. `load` là mốc khác

```js
window.addEventListener("load", () => {
  console.log("Sự kiện load đã phát.");
});
```

`load` thường xảy ra sau khi tài liệu và các tài nguyên phụ cần thiết đã tải theo quy tắc của trình duyệt. Tài nguyên tải lười (*lazy loaded*) có những ngoại lệ.

**Không cần chờ `load` chỉ để tìm một `<h1>` đã có trong DOM.**

### 10.4. `defer`, `async` và script module

Bảng khái quát:

| Cách dùng script | Liên quan thứ tự parsing |
| --- | --- |
| `<script>` cổ điển không async/defer | Có thể chặn HTML parsing khi gặp trong luồng. |
| `<script defer src="...">` | Tải không chặn parser như script đồng bộ; thực thi sau parsing và trước `DOMContentLoaded` theo quy tắc. |
| `<script async src="...">` | Thực thi khi sẵn sàng; thứ tự và thời điểm có thể thay đổi. |
| `<script type="module" src="...">` | Module script thường có hành vi xử lý trì hoãn tương tự về mặt parsing; còn phụ thuộc module graph và các thuộc tính khác. |
| Script được chèn động | Có thể chạy vào thời điểm riêng của ứng dụng. |

Vì vậy, một node có trong HTML nguồn nhưng chưa thấy khi script đồng bộ chạy quá sớm không nhất thiết là lỗi selector.

### 10.5. `document.readyState`

```js
console.log(document.readyState);
```

Các giá trị thường gặp:

- `"loading"`: tài liệu còn đang được tải/phân tích.
- `"interactive"`: parser đã hoàn thành, tài liệu có thể tương tác theo trạng thái tương ứng.
- `"complete"`: quá trình tải tài liệu và các tài nguyên phụ theo quy tắc đã hoàn tất.

Nếu bạn phát hiện `DOMContentLoaded` có thể đã xảy ra trước khi script được nạp, hãy kiểm tra `readyState` hoặc đặt script đúng vị trí để không bỏ lỡ mốc:

```js
function batDau() {
  const main = document.querySelector("main");
  console.log(main);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", batDau, { once: true });
} else {
  batDau();
}
```

### 10.6. DOM thay đổi sau khi trang “xong tải”

Ngay cả sau `load`, script có thể:

- Nhận phản hồi API rồi chèn danh sách.
- Cập nhật bộ lọc.
- Mở/đóng dialog.
- Thêm lazy content.
- Hydrate một giao diện đã SSR.
- Gỡ một thông báo lỗi.
- Thêm kết quả khi người dùng nhấn nút.

Do đó, kiểm tra DOM phải ghi lại **thời điểm và thao tác đã thực hiện**.

---

## 11. Quan sát DOM thay đổi theo thời gian

### 11.1. Ghi snapshot trước/sau một thao tác

```js
const danhSach = document.querySelector("#bai-hoc");

const truoc = danhSach.outerHTML;

// Người dùng thao tác, hoặc script cập nhật DOM.

const sau = danhSach.outerHTML;

console.log({ truoc, sau });
```

Đây là phương pháp chẩn đoán đơn giản, nhưng không phù hợp để log dữ liệu cá nhân nhạy cảm của ứng dụng thật.

### 11.2. `MutationObserver`

Khi cần biết **node nào đã bị thêm/xóa hoặc attribute nào đổi**, có thể dùng `MutationObserver`.

```js
const vung = document.querySelector("#bai-hoc");

const observer = new MutationObserver((records) => {
  for (const record of records) {
    console.log({
      type: record.type,
      target: record.target,
      added: [...record.addedNodes],
      removed: [...record.removedNodes]
    });
  }
});

observer.observe(vung, {
  childList: true,
  subtree: true,
  attributes: true
});
```

Khi không cần quan sát nữa:

```js
observer.disconnect();
```

**Giới hạn:** `MutationObserver` cho biết **DOM mutations**, không phải mọi thay đổi CSS hoặc mọi cập nhật trạng thái nội bộ JavaScript. Chẳng hạn, đổi một biến JS không phản ánh vào DOM thì observer không tự phát hiện.

### 11.3. Break on DOM changes trong DevTools

Nhiều DevTools có chức năng đặt breakpoint ở một phần tử, chẳng hạn:

- Subtree modifications.
- Attribute modifications.
- Node removal.

Nếu một phần tử biến mất không rõ nguyên nhân, có thể dùng breakpoint để dừng tại code thay đổi DOM. Tên menu và khả năng cụ thể khác nhau giữa các công cụ.

Đây là bước hữu ích sau khi đã xác định **vùng DOM đang bị sửa**, tránh đặt breakpoint tràn lan trên toàn document khiến việc gỡ lỗi rối.

### 11.4. Cẩn thận với Console log của đối tượng sống

```js
console.log(document.querySelector("#bai-hoc"));
```

Trong một số DevTools, khi bạn mở rộng object sau đó, nội dung hiển thị có thể phản ánh **trạng thái mới hơn** của object thay vì đúng mọi giá trị ở lúc log.

Để lưu một snapshot văn bản khi cần, dùng:

```js
const snapshot = document.querySelector("#bai-hoc").outerHTML;

console.log(snapshot);
```

Không dùng điều này để thay bản ghi của HTML response; nó vẫn là bản serialize **DOM tại thời điểm lấy snapshot**.

---

## 12. `<template>`, Shadow DOM và iframe: vì sao selector có thể “không thấy”?

### 12.1. Nội dung bên trong `<template>`

```html
<template id="mau-the">
  <article class="the">
    <h2>Tiêu đề mẫu</h2>
  </article>
</template>
```

Nội dung mẫu thông thường được chứa trong `DocumentFragment` riêng và **không phải các node con hoạt động trực tiếp trong cây document** như một section bình thường.

Kiểm tra:

```js
const mau = document.querySelector("#mau-the");

console.log(document.querySelector("#mau-the h2"));
// null trong trường hợp template thông thường

console.log(mau.content.querySelector("h2"));
// <h2>Tiêu đề mẫu</h2>
```

`template.content` là đường đúng để truy cập các node bên trong template.

Một trang có thể dùng JavaScript clone nội dung đó về sau:

```js
const banSao = mau.content.cloneNode(true);
document.body.append(banSao);
```

Khi đó cây document có thêm node mới.

### 12.2. Shadow DOM

```html
<div id="host">
  <template shadowrootmode="open">
    <p class="noi-bo">Văn bản shadow.</p>
  </template>
</div>
```

Trong trình duyệt hỗ trợ Declarative Shadow DOM qua đường parsing này:

```js
const host = document.querySelector("#host");

console.log(document.querySelector(".noi-bo"));
// null: querySelector từ document không đi xuyên shadow boundary

console.log(host.shadowRoot?.querySelector(".noi-bo"));
// phần tử nội bộ khi shadow root tồn tại ở mode open
```

DevTools Elements có thể hiển thị một nút đặc biệt như `#shadow-root (open)`.

Nếu root có mode `closed`, `host.shadowRoot` có thể là `null` dù root tồn tại; điều đó không tự chứng minh thiếu hỗ trợ Shadow DOM.

### 12.3. Light DOM và slot

Trong Shadow DOM, một node light DOM có thể được **phân phối qua `<slot>`** nhưng vẫn là con DOM thông thường của host.

Vì vậy, không nên kết luận node “đã di chuyển” vào shadow root chỉ vì nó xuất hiện ở một vị trí bố cục khác.

Bạn có thể quan sát:

```js
const host = document.querySelector("#host");
console.log(host.children);
```

hoặc xem các slot bằng `assignedElements()` nếu root mở và thành phần có slot.

### 12.4. Nội dung trong `<iframe>`

```html
<iframe
  id="tai-lieu"
  title="Tài liệu minh họa"
  src="/tai-lieu.html"
></iframe>
```

Nội dung `src` nằm trong **document của iframe**, không là hậu duệ DOM thông thường của element `<iframe>` trong document cha.

Do đó:

```js
document.querySelector("iframe h1");
```

không phải cách tìm heading ở document bên trong iframe.

Với iframe **cùng origin** và đã tải:

```js
const frame = document.querySelector("#tai-lieu");

console.log(
  frame.contentDocument?.querySelector("h1")
);
```

Với iframe **khác origin**, trình duyệt có các hạn chế truy cập do **same-origin policy**; không được cố vượt qua bằng selector. Khi gỡ lỗi, có thể dùng chức năng chọn frame/context của DevTools phù hợp.

### 12.5. Chọn đúng tài liệu trong Console

DevTools đôi khi cho phép chọn context thực thi (top frame hoặc iframe). Nếu bạn đang ở context sai, `document.querySelector()` có thể trả `null` dù phần tử có thật **trong một document khác**.

Kiểm tra URL của document hiện tại và frame đang chọn trước khi kết luận markup thiếu.

---

## 13. DOM, CSS và accessibility: ba kết luận khác nhau

Một trang có thể có DOM đúng nhưng người dùng vẫn gặp lỗi.

### 13.1. Phần tử tồn tại nhưng bị ẩn

```html
<button id="nut-xoa" type="button" hidden>
  Xóa
</button>
```

```js
const nut = document.querySelector("#nut-xoa");

console.log(nut !== null); // true
console.log(nut.hidden);   // true
```

DOM có node nhưng giao diện không hiển thị nó theo cách thông thường.

### 13.2. Phần tử hiển thị nhưng ngữ nghĩa sai

```html
<div class="nut-gia" onclick="moHuongDan()">
  Mở hướng dẫn
</div>
```

CSS có thể biến nó thành hình nút. Nhưng nó vẫn là `<div>`, không tự có hành vi button native.

Với chức năng kích hoạt, nên dùng:

```html
<button type="button">Mở hướng dẫn</button>
```

Khi kiểm tra, dùng **Elements** để xác nhận phần tử thực, **Accessibility** để xác nhận vai trò/tên, và **bàn phím** để xác nhận hành vi.

### 13.3. DOM có heading không có nghĩa dàn ý đúng

```html
<h1>Bài học</h1>
<h4>Phần đầu</h4>
```

Hai heading đều tồn tại trong DOM. Nhưng việc nhảy cấp từ h1 tới h4 có thể không phản ánh cấu trúc nội dung hợp lý.

DevTools giúp quan sát; người viết vẫn phải đánh giá **ngữ nghĩa học thuật và tổ chức nội dung**.

### 13.4. Mối quan hệ label–input

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

Console:

```js
const input = document.querySelector("#email");

console.log(input.labels);
```

`input.labels` là một cách kiểm tra liên kết label đối với những control hỗ trợ thuộc tính này. Tuy nhiên, để đánh giá đầy đủ, hãy kiểm tra **accessible name** trong Accessibility pane và thử công nghệ hỗ trợ.

### 13.5. `aria-hidden` không xóa node

```html
<p id="ghi-chu" aria-hidden="true">
  Nội dung ẩn khỏi công nghệ hỗ trợ.
</p>
```

`document.querySelector("#ghi-chu")` vẫn tìm được node. `aria-hidden` điều chỉnh thông tin accessibility, không phải lệnh xóa node DOM hoặc tự động ngăn mọi tương tác focus.

Không dùng `aria-hidden="true"` cho control đang cần nhận focus.

### 13.6. Focus là trạng thái, không phải vị trí hiển thị

```js
console.log(document.activeElement);
```

Nếu control nằm trong shadow root, `document.activeElement` có thể trả host; cần kiểm tra `host.shadowRoot.activeElement` khi root mở.

Khi một modal `<dialog>` được mở bằng `showModal()`, cấu trúc DOM không tự “di chuyển” theo CSS: trình duyệt còn áp dụng các cơ chế top layer, inert và focus riêng. Không lấy thứ tự phần tử trong Elements làm bằng chứng duy nhất về thứ tự focus của modal.

---

## 14. Trang HTML thực hành tự chứa: theo dõi parser và script

Lưu mã dưới đây thành `kiem-tra-dom.html`, mở bằng trình duyệt, rồi dùng DevTools để quan sát.

Trang cố ý có **hai chỗ HTML cho phép parser thêm/điều chỉnh cấu trúc**:

1. `<table>` chứa `<tr>` trực tiếp, không viết `<tbody>`.
2. `<ul>` có các `<li>` bỏ end tag được phép trong ngữ cảnh này.

Nội dung còn có một nút được **JavaScript tạo sau `DOMContentLoaded`**. Nếu tắt JavaScript và reload, các bài học cùng bảng vẫn hiển thị, chỉ thiếu hành vi bổ sung “Thêm bài”.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành kiểm tra DOM</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 48rem;
      line-height: 1.5;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    button {
      font: inherit;
      padding: 0.5rem 0.75rem;
    }

    a:focus-visible,
    button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    table {
      border-collapse: collapse;
      width: 100%;
    }

    td, th {
      border: 1px solid #777;
      padding: 0.5rem;
      text-align: left;
    }
  </style>
</head>
<body>
  <header>
    <h1>Kiểm tra cấu trúc DOM thực tế</h1>

    <nav aria-label="Điều hướng thực hành">
      <a href="#danh-sach">Danh sách</a>
      <a href="#bang-ket-qua">Bảng kết quả</a>
    </nav>
  </header>

  <main>
    <section id="danh-sach">
      <h2>Bài học</h2>

      <ul id="ds-bai-hoc">
        <li>HTML
        <li>CSS
      </ul>

      <div id="vung-nut"></div>

      <p id="trang-thai" role="status">
        Danh sách ban đầu có hai mục.
      </p>

      <noscript>
        <p>
          JavaScript đang tắt. Bạn vẫn đọc được
          các bài học HTML và CSS.
        </p>
      </noscript>
    </section>

    <section id="bang-ket-qua">
      <h2>Bảng kết quả</h2>

      <table id="bang-bai-hoc">
        <caption>Hai bài học ban đầu</caption>
        <tr>
          <th scope="col">Bài học</th>
          <th scope="col">Trạng thái</th>
        </tr>
        <tr>
          <td>HTML</td>
          <td>Có sẵn</td>
        </tr>
        <tr>
          <td>CSS</td>
          <td>Có sẵn</td>
        </tr>
      </table>
    </section>
  </main>

  <footer>
    <p>Thí nghiệm không gửi dữ liệu lên máy chủ.</p>
  </footer>

  <script>
    document.addEventListener("DOMContentLoaded", () => {
      const danhSach = document.querySelector("#ds-bai-hoc");
      const vungNut = document.querySelector("#vung-nut");
      const trangThai = document.querySelector("#trang-thai");

      const nutThem = document.createElement("button");
      nutThem.id = "nut-them";
      nutThem.type = "button";
      nutThem.textContent = "Thêm bài JavaScript";

      nutThem.addEventListener("click", () => {
        const daCo = danhSach.querySelector(
          'li[data-loai="javascript"]'
        );

        if (!daCo) {
          const li = document.createElement("li");
          li.dataset.loai = "javascript";
          li.textContent = "JavaScript";
          danhSach.append(li);

          trangThai.textContent =
            "Đã thêm bài JavaScript vào danh sách.";
        }
      });

      vungNut.append(nutThem);
    });
  </script>
</body>
</html>
```

### 14.1. Tại sao dùng HTML như vậy?

- Heading và link là HTML native, vẫn đọc/điều hướng được khi script lỗi.
- Bảng và danh sách hiển thị mà không phụ thuộc JS.
- Việc không viết `tbody` là **thí nghiệm có chủ đích** để thấy parser tạo nó.
- Việc bỏ `</li>` cho phép quan sát parser đóng các mục danh sách theo quy tắc.
- Nút bổ sung được tạo bằng JS sau `DOMContentLoaded`, giúp phân biệt markup gốc với DOM động.

Trong sản phẩm thật, có thể ưu tiên viết cả `<tbody>` và các end tag `<li>` rõ ràng để tài liệu dễ đọc và ít gây nhầm.

### 14.2. Dự đoán DOM của bảng

Dù tệp nguồn không chứa `<tbody>`, chạy:

```js
const bang = document.querySelector("#bang-bai-hoc");

console.log(bang.querySelector("tbody") !== null);
console.log(bang.querySelectorAll(":scope > tbody > tr").length);
```

Trong trình duyệt phân tích HTML theo cơ chế chuẩn với ví dụ này, kỳ vọng:

```text
true
3
```

Vì bảng có ba hàng `<tr>`: một hàng tiêu đề và hai hàng dữ liệu. Parser đặt chúng dưới phần tử `<tbody>` ngầm định.

### 14.3. Dự đoán DOM của danh sách

```js
const ds = document.querySelector("#ds-bai-hoc");

console.log(ds.querySelectorAll(":scope > li").length);
```

Trước khi nhấn nút “Thêm bài JavaScript”, kỳ vọng:

```text
2
```

Sau khi nhấn nút một lần:

```text
3
```

Nút không cho thêm trùng vì handler kiểm tra một `<li data-loai="javascript">` trước khi thêm.

### 14.4. Nút chỉ có sau khi JavaScript chạy

Kiểm tra:

```js
console.log(document.querySelector("#nut-them"));
```

Khi JavaScript được thực thi bình thường và `DOMContentLoaded` đã xảy ra, nó trả về `<button id="nut-them">`.

Nếu tắt JavaScript **rồi reload**, kết quả là:

```js
null
```

nhưng đoạn code kiểm tra này chỉ chạy trong Console nếu công cụ vẫn cho phép đánh giá JavaScript thủ công. Để kiểm thử no-JS, điều quan trọng là **quan sát trang và cây Elements sau reload**, không phải dựa vào việc bạn vẫn gõ được lệnh Console trong chế độ gỡ lỗi.

### 14.5. So sánh source và DOM

Trong View Source:

```html
<div id="vung-nut"></div>
```

không có button con. Trong Elements sau khi script chạy:

```html
<div id="vung-nut">
  <button id="nut-them" type="button">
    Thêm bài JavaScript
  </button>
</div>
```

Button do script thêm; sự khác biệt này **không phải parser tự chèn button**.

### 14.6. Bài thực hành dùng bàn phím

1. Dùng `Tab` tới các link trong nav.
2. Nhấn `Enter` để điều hướng tới phần trong trang.
3. Tiếp tục `Tab` tới nút “Thêm bài JavaScript”.
4. Nhấn `Enter` hoặc `Space` để kích hoạt.
5. Kiểm tra danh sách có thêm mục JavaScript.
6. Mở Elements và xác nhận node mới xuất hiện.
7. Tắt JS và reload: nội dung HTML/CSS vẫn có, nút tăng cường không xuất hiện.

Không cần một sự kiện `onclick` trên `<div>` để làm nút; ví dụ dùng `<button>` native để giữ hành vi bàn phím.

---

## 15. Kịch bản chẩn đoán lỗi DOM thường gặp

### 15.1. “Tại sao selector `table > tr` trả về 0?”

**Triệu chứng:**

```js
document.querySelectorAll("table > tr").length;
// 0
```

**Kiểm tra:**

```js
document.querySelector("table")?.outerHTML;
```

**Nguyên nhân có thể:** HTML parser chèn `<tbody>`.

**Sửa:**

```js
document.querySelectorAll("table > tbody > tr");
```

hoặc thiết kế selector có chủ đích theo bảng thực tế, và viết `<tbody>` rõ trong source.

### 15.2. “Tại sao `div` không nằm trong `p`?”

**Triệu chứng:**

```js
document.querySelector("#mo-ta").contains(
  document.querySelector("#hop")
);
// false
```

**Nguyên nhân có thể:** `<div>` được đặt trong `<p>` không hợp lệ; parser tự kết thúc `p`.

**Sửa:** Đặt chúng là những phần tử con của một `<section>` hoặc `<div>` phù hợp, với mỗi đoạn văn dùng `<p>` riêng.

### 15.3. “Tại sao `querySelector()` trả về null?”

Một số khả năng:

- Selector sai cú pháp hoặc sai ID.
- Script chạy **trước** khi parser tạo node.
- Node chỉ được thêm **sau khi có dữ liệu**.
- Node nằm trong `<template>.content`.
- Node nằm trong shadow root.
- Node nằm trong iframe.
- Node đã bị script xóa.
- Bạn đang kiểm tra frame/document khác.
- DOM bị parser sửa cấu trúc nên selector cha–con không còn khớp.
- Element có `id` khác với giá trị bạn nghĩ.

Cách chẩn đoán:

1. Kiểm tra nguồn và Elements.
2. Xác minh `document.readyState`.
3. Dùng selector đơn giản hơn để tìm node.
4. Kiểm tra context/frame/template/shadow root.
5. Nếu node xuất hiện muộn, dùng breakpoint hoặc `MutationObserver`.

### 15.4. “Tại sao `querySelector()` lấy nhầm phần tử?”

Có thể có **ID trùng**:

```html
<p id="ket-qua">Kết quả đầu</p>
<p id="ket-qua">Kết quả thứ hai</p>
```

DOM **không tự đổi ID thứ hai** để làm cho nó duy nhất.

Kiểm tra:

```js
document.querySelectorAll('[id="ket-qua"]').length;
// 2
```

`getElementById("ket-qua")` và `querySelector("#ket-qua")` sẽ không tự trả cả hai; một API chọn một phần tử đầu tiên phù hợp trong phạm vi của nó.

**Sửa:** Đặt ID duy nhất. Điều này cũng quan trọng cho `label[for]`, `aria-labelledby`, fragment links và logic JavaScript.

### 15.5. “Tại sao nút không ở trong form?”

Xác minh:

```js
const nut = document.querySelector("#nut-gui");

console.log(nut?.closest("form"));
console.log(nut?.form);
```

Không nên chỉ dựa vào thụt lề của HTML nguồn. Trong HTML, nút có thể có form owner nhờ thuộc tính `form`, hoặc parser đã thay đổi vị trí node nếu markup có lồng không hợp lệ.

Kiểm tra cả **quan hệ DOM** và **form owner**.

### 15.6. “Tại sao một phần tử đã biến mất sau khi tải xong?”

Kiểm tra:

- JavaScript có gọi `.remove()`, `replaceChildren()`, `innerHTML` hay render framework không.
- Một API request lỗi có làm ứng dụng xóa placeholder không.
- Component hydration có thay thế nội dung SSR không.
- Một phần tử chuyển sang `hidden`/`display:none` hay thực sự bị gỡ khỏi DOM.

Có thể đặt breakpoint trên **Node removal** hoặc dùng `MutationObserver`.

### 15.7. “Tại sao mã HTML hợp lệ nhưng trang vẫn khác dự kiến?”

Một HTML validator không đánh giá đầy đủ:

- Lỗi CSS/khả năng hiển thị.
- Lỗi JavaScript động.
- Nội dung tải muộn.
- URL ảnh bị lỗi.
- Widget có role ARIA nhưng không hoạt động bằng bàn phím.
- Tương tác giữa shadow tree và light DOM.

Hãy kiểm tra từng lớp: **source → DOM → style/accessibility → hành vi**.

---

## 16. Khi tài nguyên tải chậm hoặc gặp lỗi

Một mục tiêu của WEB_HTML là trang **vẫn đọc và sử dụng được** khi điều kiện mạng không lý tưởng.

### 16.1. Tắt JavaScript rồi tải lại

Dùng chức năng Disable JavaScript của DevTools (nếu có) và reload.

Kiểm tra:

- Heading và đoạn văn có xuất hiện không?
- Link `<a href>` hoạt động bằng Enter không?
- Bảng, danh sách và nhãn biểu mẫu có đọc được không?
- Những chức năng phụ thuộc JavaScript có được thay bằng phương án HTML gốc hoặc ẩn đúng cách không?
- Có nút trông hoạt động nhưng không làm gì không?

**Không chỉ tắt JS sau khi trang đã chạy** rồi kết luận giao diện không phụ thuộc JS. Phải reload để tái tạo trạng thái từ đầu.

### 16.2. Throttle mạng

Trong Network, một số DevTools cho phép mô phỏng kết nối chậm.

Quan sát:

1. Khi HTML vừa bắt đầu tới, phần nội dung nào đã xuất hiện?
2. Khi CSS chưa tải, văn bản có thể đọc được không?
3. Khi ảnh tải muộn, có `alt` phù hợp và kích thước ổn định không?
4. Khi JS bundle tải muộn, nút/link HTML native có dùng được không?
5. Khi API dữ liệu lỗi, có thông báo trạng thái bằng văn bản không?

Việc thấy DOM sớm không đồng nghĩa trang đã **sử dụng được**; cần kiểm tra chức năng và ngữ nghĩa thật.

### 16.3. Chặn một tài nguyên thử nghiệm

Nếu DevTools hỗ trợ **Request Blocking**, có thể chặn một stylesheet hoặc script trong môi trường thử.

Ghi lại:

- HTML ban đầu còn không.
- Những node nào chỉ được script tạo.
- CSS có làm ẩn nhầm nội dung cốt lõi không.
- Có thông báo lỗi/tải dữ liệu rõ không.
- Các control cần JS có được vô hiệu hóa hoặc thay bằng fallback hợp lý không.

Chỉ thử trên môi trường mà bạn được phép kiểm tra, không thay đổi dữ liệu thật ngoài ý muốn.

### 16.4. Ảnh lỗi không làm mất văn bản quan trọng

```html
<img
  src="/assets/so-do-dom.png"
  alt="Sơ đồ thể hiện Document, html, head, body và main"
  width="640"
  height="360"
>
```

Nếu file ảnh lỗi, `alt` giúp cung cấp mô tả thay thế. Nhưng nếu toàn bộ quy trình thực hành chỉ tồn tại **trong ảnh**, người học có thể mất hướng dẫn cần thiết. Hãy có thêm văn bản giải thích trong HTML.

### 16.5. Trình duyệt vẫn sửa cấu trúc HTML khi script bị tắt

Việc parser chèn `tbody`, tự đóng `p` hoặc xử lý `li` không phải do JavaScript. Do đó, khi **tắt script rồi reload**, DOM vẫn có thể khác HTML nguồn ở các điểm parser tự xử lý.

Đây là phép thử rất hữu ích để tách **hành vi parser** khỏi **hành vi ứng dụng**.

---

## 17. Khi kiểm tra ứng dụng SSR hoặc SPA

Trong một ứng dụng lớn, trang có thể nhận HTML do server render, rồi JavaScript **hydrate** hoặc tạo lại giao diện.

### 17.1. SSR: nguồn đã có nội dung

```html
<main>
  <h1>Danh sách bài học</h1>
  <ul id="bai-hoc">
    <li>HTML</li>
    <li>CSS</li>
  </ul>
</main>
```

Nếu server gửi sẵn nội dung, trang có cơ hội hiển thị thông tin trước khi script hoàn tất. Sau đó client có thể gắn event handler hoặc cập nhật dữ liệu.

**Cần kiểm tra:** quá trình hydrate có giữ nội dung và focus hiện tại không, hay vô tình thay đổi toàn bộ node?

### 17.2. SPA: nguồn có thể chỉ là khung

```html
<div id="app"></div>
<script src="/app.js" defer></script>
```

Trong ứng dụng phụ thuộc JS hoàn toàn, source chưa có nội dung bài học. Elements sau khi script chạy có thể chứa hàng trăm node mới.

Điều này không phải tự thân là lỗi, nhưng khi script thất bại, nội dung trong khung có thể **trống**. Hãy đánh giá yêu cầu SEO, accessibility, trải nghiệm mạng chậm và khả năng dự phòng.

### 17.3. Hydration mismatch

Nếu HTML server và cấu trúc client mong đợi khác nhau, framework có thể cảnh báo hoặc thay thế node.

Những nguyên nhân có thể gồm:

- HTML lồng không hợp lệ làm parser sửa DOM.
- Giá trị dữ liệu thay đổi giữa server/client.
- Sinh ID không nhất quán.
- Thời gian hoặc dữ liệu ngẫu nhiên khác nhau.
- Mã client chèn node vào vị trí khác với nguồn.

Một đoạn HTML sai như `<div>` trong `<p>` có thể là **nguyên nhân gốc** của sự khác biệt cấu trúc, dù framework phát hiện lỗi ở bước hydrate. Hãy so sánh source và DOM **trước khi kết luận framework có lỗi**.

### 17.4. Ghi bằng chứng theo giai đoạn

| Giai đoạn | Kiểm tra |
| --- | --- |
| Response server | Các thẻ/ngữ nghĩa có được gửi đầy đủ không? |
| Sau parser, trước thay đổi ứng dụng | Cấu trúc có `tbody`, `p`, `li` như dự đoán không? |
| Sau hydration | Node nào bị thêm/xóa/thay thế? |
| Sau tương tác | State, focus và kết quả hiển thị có đúng không? |
| JS bị chặn | Nội dung tối thiểu còn dùng được không? |

Không phải DevTools nào cũng cho dừng chính xác ở “sau parser, trước hydration” bằng một nút bấm. Có thể dùng breakpoint, thử tắt JS hoặc xây phiên bản tái tạo tối thiểu để tách giai đoạn.

---

## 18. Kiểm tra HTML hợp lệ và đối chiếu chuẩn

### 18.1. Validator giúp phát hiện markup không hợp lệ

Một công cụ kiểm tra HTML conformance, chẳng hạn **Nu Html Checker** của W3C, có thể phát hiện:

- Phần tử lồng không đúng chỗ.
- Thuộc tính không hợp lệ.
- ID trùng.
- Thiếu thuộc tính bắt buộc trong một số trường hợp.
- Cấu trúc danh sách/bảng/biểu mẫu sai quy tắc.

Đây là phép kiểm **mã nguồn/markup**, không thay thế việc xem cây DOM đang hoạt động sau JavaScript.

### 18.2. Chuẩn HTML giải thích vì sao DOM khác nguồn

WHATWG HTML Living Standard mô tả:

- Tokenization: chuyển ký tự nguồn thành token.
- Tree construction: xây cây DOM.
- Insertion modes: parser xử lý khác nhau theo ngữ cảnh như head, body, table.
- Error recovery: quy tắc xử lý những đoạn HTML không hợp lệ.

Những khái niệm này giải thích vì sao một `<tbody>` có thể xuất hiện hoặc một `<p>` kết thúc sớm.

Không cần học thuộc toàn bộ thuật toán tree construction ở mức nhập môn. Nhưng khi DOM khác dự đoán, hãy đặt câu hỏi:

> “Có quy tắc parser nào đã thay đổi quan hệ node trước khi JavaScript chạy không?”

### 18.3. Kết hợp validator và DevTools

Một quy trình thực tế:

1. Lấy HTML nguồn **đúng phiên bản** cần kiểm tra.
2. Chạy validator để tìm lỗi cấu trúc.
3. Mở trang trên trình duyệt.
4. Dùng Elements để xem DOM parser tạo.
5. Dùng Console kiểm tra quan hệ cụ thể.
6. Tắt JavaScript và reload để tách hành vi parser.
7. Kiểm tra accessibility và bàn phím cho chức năng liên quan.
8. Sửa mã nguồn và kiểm thử lại.

Đừng sửa qua “Edit as HTML” trong DevTools rồi quên cập nhật mã sản phẩm.

---

## 19. Ma trận kiểm thử thực hành

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| DOM-01 | Mở tệp thực hành | Heading, link, bảng và danh sách xuất hiện. |
| DOM-02 | So sánh View Source với Elements của bảng | Nguồn thiếu `tbody`; DOM có `tbody`. |
| DOM-03 | Chạy `#bang-bai-hoc > tr` | Không tìm hàng trực tiếp nếu parser tạo `tbody`. |
| DOM-04 | Chạy `#bang-bai-hoc > tbody > tr` | Tìm ba hàng bảng. |
| DOM-05 | Đếm các `<li>` trước khi nhấn nút | Có hai mục. |
| DOM-06 | Nhấn nút “Thêm bài JavaScript” | Có thêm một `<li>` và thông báo kết quả. |
| DOM-07 | Nhấn nút thêm lần nữa | Không xuất hiện mục JavaScript trùng trong ví dụ. |
| DOM-08 | So source với DOM của `#vung-nut` | Nút được thêm bằng script, không nằm trong source. |
| DOM-09 | Tắt JS rồi reload | Bảng và danh sách ban đầu vẫn đọc được; nút bổ sung không xuất hiện. |
| DOM-10 | Kiểm tra `children` và `childNodes` | Nhận biết text node do khoảng trắng. |
| DOM-11 | Dùng `querySelectorAll` trước/sau thêm item | NodeList cũ giữ snapshot; truy vấn mới tăng số mục. |
| DOM-12 | Kiểm tra một node `hidden` | Node vẫn tồn tại trong DOM, dù bị ẩn. |
| DOM-13 | Kiểm tra `template.content` | Nội dung template thường không tìm trực tiếp qua document selector. |
| DOM-14 | Kiểm tra input và form owner | `input.form` phản ánh form liên kết thực tế. |
| DOM-15 | Dùng Tab/Enter với nav và nút | Tương tác cơ bản bằng bàn phím thành công. |
| DOM-16 | Kiểm tra Accessibility pane | Heading, link, button và trạng thái có ngữ nghĩa hợp lý. |
| DOM-17 | Chặn một script hoặc mô phỏng mạng chậm | Nội dung cơ bản không biến mất chỉ vì tài nguyên tăng cường lỗi. |
| DOM-18 | Reload sau sửa DevTools | Thay đổi thử nghiệm không được coi là chỉnh sửa nguồn vĩnh viễn. |

### 19.1. Cách ghi kết quả kiểm thử

Với mỗi lỗi, ghi:

- **Trang/URL** và trình duyệt, phiên bản nếu cần.
- **Thời điểm**: ban đầu, sau `DOMContentLoaded`, sau `load`, sau nhấn nút.
- **JS bật/tắt** và trạng thái mạng.
- **HTML nguồn liên quan**.
- **DOM quan sát** trong Elements hoặc `outerHTML`.
- **Selector và kết quả**.
- **Điểm khác dự đoán**.
- **Cách khắc phục** và kết quả kiểm thử lại.

Thay vì ghi “table bị lỗi”, hãy ghi rõ: “HTML Response có `<table><tr>` nhưng DOM có `<tbody>` nên selector `table > tr` không khớp; sửa selector hoặc viết `<tbody>` rõ ràng”.

---

## 20. Những nhầm lẫn và lỗi thường gặp

| Nhầm lẫn | Tại sao gây lỗi | Cách làm đúng |
| --- | --- | --- |
| “View Source là DOM hiện tại” | Source là đầu vào, DOM có thể đã được parser/script thay đổi. | Đối chiếu Source/Response với Elements. |
| “HTML trông giống cây thụt lề là parser sẽ giữ nguyên” | Parser có quy tắc tree construction riêng. | Quan sát cha–con bằng DOM API. |
| “`tbody` không viết nên không có” | Parser có thể chèn `tbody`. | Kiểm tra Elements, dùng selector đúng. |
| “`<div>` nằm trong `<p>` vì viết bên trong” | Parser có thể tự đóng `<p>`. | Sửa HTML lồng đúng quy tắc. |
| “`<li>` thiếu end tag nên các mục lồng nhau” | HTML cho phép bỏ end tag trong ngữ cảnh nhất định. | Kiểm tra actual DOM và viết rõ nếu muốn. |
| “Trình duyệt tự sửa HTML tức là HTML hợp lệ” | Parser phục hồi lỗi không phải validator. | Dùng Nu Html Checker. |
| “`querySelectorAll()` sẽ tự tăng khi thêm node” | Danh sách trả về là NodeList tĩnh. | Truy vấn lại hoặc dùng collection phù hợp. |
| “Mọi NodeList đều tĩnh” | `childNodes` là NodeList sống. | Phân biệt từng API. |
| “`children` gồm cả whitespace” | `children` chỉ là elements. | Dùng `childNodes` khi cần mọi node. |
| “`firstChild` luôn là thẻ đầu tiên” | Có thể là text node. | Dùng `firstElementChild`. |
| “`innerHTML` luôn bằng source” | Đó là serialization của DOM con, có thể đã thay đổi. | Xem Network Response khi cần nguồn. |
| “`display:none` nghĩa là node không còn” | CSS ẩn trình bày, DOM vẫn có node. | Kiểm tra DOM và computed style riêng. |
| “`aria-hidden` xóa phần tử” | Nó điều chỉnh accessibility, không xóa DOM. | Phân biệt ARIA, hidden, inert và DOM. |
| “DOM có button thì click được bằng mọi thiết bị” | Có thể disabled, bị che, không có handler hoặc chức năng JS lỗi. | Kiểm tra bàn phím/hành vi. |
| “Node trong `<template>` nằm trực tiếp dưới document” | Template có `content` riêng. | Truy cập `template.content`. |
| “Selector document tìm xuyên Shadow DOM” | Có shadow boundary. | Truy cập root open rồi query. |
| “Selector document tìm vào iframe” | Iframe có document riêng. | Chọn context đúng, tôn trọng same-origin. |
| “`shadowRoot === null` nghĩa là không có shadow tree” | Có thể là root closed. | Xét mode và cách tạo root. |
| “Script không thấy node nên browser thiếu hỗ trợ” | Script có thể chạy quá sớm. | Kiểm tra timing/readyState. |
| “DOMContentLoaded chờ mọi ảnh tải xong” | Nó liên quan parsing/scripts, không chờ mọi ảnh. | Dùng đúng mốc cần thiết. |
| “Sau load DOM sẽ không đổi nữa” | Script và tương tác vẫn sửa DOM. | Quan sát mutation/tương tác. |
| “Sửa trong Elements là đã sửa file” | Thay đổi chỉ nằm trong phiên làm việc. | Sửa nguồn thực và reload. |
| “ID trùng sẽ được trình duyệt tự đổi” | DOM có thể giữ các ID giống nhau. | Đặt ID duy nhất, kiểm tra bằng selector. |
| “CSS đẹp chứng minh HTML ngữ nghĩa tốt” | CSS không tạo vai trò HTML native. | Kiểm tra Accessibility/keyboard. |
| “Tắt JS không reload là kiểm tra no-JS” | DOM đã được script tạo trước đó vẫn còn. | Tắt JS rồi reload. |
| “Gõ Console là vô hại” | Có thể thay DOM và thao tác dữ liệu thật. | Chỉ dùng snippet tin cậy ở môi trường phù hợp. |

---

## 21. Bài tập thực hành

Hãy làm các bài dưới đây trước khi xem đáp án. Nếu cần chạy mã, hãy tạo một tệp HTML thử nghiệm riêng; không thao tác trên dữ liệu người dùng thật.

### Bài 1 — Phân biệt nguồn và DOM

Nguồn HTML:

```html
<!doctype html>
<title>Bài học</title>
<h1>HTML</h1>
```

Hãy dự đoán những phần tử cấu trúc nào có thể xuất hiện trong DOM dù không viết đầy đủ thẻ mở trong nguồn. Nêu cách kiểm tra bằng Console.

### Bài 2 — `tbody` bị chèn

Nguồn:

```html
<table id="bang">
  <tr><td>A</td></tr>
  <tr><td>B</td></tr>
</table>
```

1. Dự đoán `document.querySelectorAll("#bang > tr").length`.
2. Dự đoán `document.querySelectorAll("#bang > tbody > tr").length`.
3. Viết lại source để không phải dựa vào `tbody` ngầm định.

### Bài 3 — `<p>` bị đóng sớm

Nguồn:

```html
<p id="gioi-thieu">
  Xin chào
  <div id="hop">Một khối</div>
</p>
```

1. `<div>` có phải con DOM của `<p>` không?
2. Viết câu lệnh Console để xác minh.
3. Sửa HTML để bao cả đoạn văn và div trong một vùng có cấu trúc hợp lệ.

### Bài 4 — Đếm node

Nguồn:

```html
<ul id="ds">
  <li>A</li>
  <li>B</li>
</ul>
```

Giải thích vì sao `children.length` và `childNodes.length` có thể khác nhau. Nêu API chọn phần tử con đầu tiên mà không bị ảnh hưởng bởi text node chứa xuống dòng.

### Bài 5 — NodeList tĩnh và HTMLCollection sống

Cho:

```js
const ul = document.querySelector("#ds");
const a = ul.querySelectorAll("li");
const b = ul.children;

const li = document.createElement("li");
li.textContent = "C";
ul.append(li);
```

Trước khi thêm có hai `<li>`. Sau khi thêm:

1. `a.length` là bao nhiêu?
2. `b.length` là bao nhiêu?
3. Làm sao lấy NodeList mới chứa cả ba `<li>`?

### Bài 6 — Thời điểm script chạy

Một trang có:

```html
<head>
  <script>
    console.log(document.querySelector("#noi-dung"));
  </script>
</head>
<body>
  <main id="noi-dung">...</main>
</body>
```

Vì sao Console có thể in `null`? Hãy viết một phiên bản script chỉ truy vấn sau khi DOM đã được parse xong.

### Bài 7 — Template không xuất hiện trong document query

```html
<template id="mau">
  <p class="van-ban">Xin chào</p>
</template>
```

1. Vì sao `document.querySelector(".van-ban")` không tìm thấy phần tử mẫu theo cách thông thường?
2. Dùng API nào để lấy `<p>` bên trong template?
3. Muốn hiển thị bản sao trong body, cần làm gì?

### Bài 8 — Node có DOM nhưng không nhìn thấy

```html
<section id="tro-giup" hidden>
  <h2>Trợ giúp</h2>
</section>
```

Hãy viết ba phép kiểm:

1. Node có tồn tại không?
2. Thuộc tính `hidden` có bật không?
3. Vì sao không nên kết luận từ kết quả `querySelector()` rằng phần tử đang hiển thị?

### Bài 9 — ID trùng

Nguồn:

```html
<p id="ket-qua">Kết quả một</p>
<p id="ket-qua">Kết quả hai</p>
```

1. Trình duyệt có tự đổi ID thứ hai không?
2. Viết lệnh đếm số phần tử có ID trùng.
3. Kể tên hai tính năng có thể bị ảnh hưởng bởi ID không duy nhất.

### Bài 10 — Tìm node trong iframe và Shadow DOM

Giả sử:

- Một heading nằm trong iframe cùng origin.
- Một đoạn `<p>` nằm trong shadow root `open`.

Giải thích vì sao `document.querySelector("iframe h1")` và `document.querySelector(".noi-bo")` từ document cha không tự tìm được hai phần tử. Nêu đúng API/phạm vi cần truy cập.

### Bài 11 — Phân biệt lỗi parser và JS

Trong HTML Response:

```html
<table id="bang">
  <tr><td>HTML</td></tr>
</table>

<div id="vung-nut"></div>
```

Sau khi trang chạy, Elements hiển thị `<tbody>` trong table và một button trong `#vung-nut`.

Hãy nêu một cách kiểm chứng xem `tbody` và button được tạo bởi **parser hay script**, đồng thời giải thích vì sao cần **reload** khi tắt JS.

### Bài 12 — Chọn công cụ phù hợp

Nêu công cụ chính để giải quyết từng câu hỏi:

1. Máy chủ đã trả những ký tự HTML nào?
2. Hiện tại `<div>` có nằm trong `<p>` không?
3. CSS có ẩn nút không?
4. Phần tử có accessible name gì?
5. Script nào xóa node?
6. URL ảnh bị lỗi mạng nào?
7. HTML nguồn có đúng quy tắc lồng phần tử không?

### Bài 13 — Dùng trang thực hành

Với tệp `kiem-tra-dom.html` ở mục 14:

1. Đếm số hàng dưới `#bang-bai-hoc > tbody`.
2. Đếm số `<li>` ban đầu.
3. Nhấn “Thêm bài JavaScript” và đếm lại.
4. Mở View Source và tìm `id="nut-them"`.
5. Giải thích vì sao nội dung `#vung-nut` ở source và Elements khác nhau.
6. Tắt JavaScript rồi reload, kiểm tra thành phần nào vẫn xuất hiện.

### Bài 14 — Kiểm tra khi mạng chậm và lỗi

Một trang SSR đã có heading, bảng, link trong Response, nhưng JS tải chậm và sau đó xóa toàn bộ `<main>` để dựng lại giao diện.

1. Người dùng có thể gặp vấn đề gì về nội dung, focus và trạng thái input?
2. Dùng những công cụ nào để chứng minh node bị thay thế?
3. Đề xuất cách thiết kế an toàn hơn.
4. Nếu JS không tải, điều gì nên còn sử dụng được?

---

## 22. Đáp án tự đối chiếu

### Đáp án bài 1

Parser có thể tạo `<html>`, `<head>` và `<body>` dù source rút gọn.

Kiểm tra:

```js
console.log(document.documentElement.tagName);
console.log(document.head.tagName);
console.log(document.body.tagName);
```

Trong tài liệu HTML thông thường, kỳ vọng lần lượt `HTML`, `HEAD`, `BODY`.

### Đáp án bài 2

1. `#bang > tr` thường trả **0**.
2. `#bang > tbody > tr` trả **2** trong ví dụ.
3. Viết rõ:

```html
<table id="bang">
  <tbody>
    <tr><td>A</td></tr>
    <tr><td>B</td></tr>
  </tbody>
</table>
```

Đây là cách làm dễ đọc và ổn định hơn khi viết selector.

### Đáp án bài 3

`<div>` không là con của `<p>` trong DOM do parser kết thúc p trước khối div.

```js
const p = document.querySelector("#gioi-thieu");
const div = document.querySelector("#hop");

console.log(p.contains(div)); // false
```

Sửa:

```html
<section id="gioi-thieu">
  <p>Xin chào</p>
  <div id="hop">Một khối</div>
</section>
```

### Đáp án bài 4

`children` chỉ gồm element children; `childNodes` có thể có thêm text node chứa whitespace. Dùng:

```js
document.querySelector("#ds").firstElementChild;
```

nếu muốn lấy phần tử con đầu tiên.

### Đáp án bài 5

Với hai `<li>` ban đầu:

- `a.length` vẫn **2** vì `querySelectorAll()` trả NodeList tĩnh.
- `b.length` trở thành **3** vì `children` là HTMLCollection sống.
- Lấy kết quả mới:

```js
const moi = ul.querySelectorAll("li");
console.log(moi.length); // 3
```

### Đáp án bài 6

Script trong head chạy trước khi parser tạo `<main>`, nên selector có thể trả `null`.

Sửa:

```js
document.addEventListener("DOMContentLoaded", () => {
  const main = document.querySelector("#noi-dung");
  console.log(main);
});
```

Hoặc dùng script với `defer` đúng cách và vị trí tài nguyên phù hợp.

### Đáp án bài 7

Các node của template thông thường nằm trong `template.content`, là DocumentFragment riêng.

```js
const mau = document.querySelector("#mau");
const p = mau.content.querySelector(".van-ban");
console.log(p);
```

Muốn hiển thị bản sao:

```js
document.body.append(mau.content.cloneNode(true));
```

### Đáp án bài 8

```js
const section = document.querySelector("#tro-giup");

console.log(section !== null); // true
console.log(section.hidden);   // true
console.log(getComputedStyle(section).display);
```

Node có trong DOM không chứng minh được nó đang hiển thị. `hidden`, CSS của node hoặc tổ tiên có thể ngăn hiển thị.

### Đáp án bài 9

Browser không tự sửa ID trùng thành hai ID khác nhau. Kiểm tra:

```js
document.querySelectorAll('[id="ket-qua"]').length;
// 2
```

Ảnh hưởng có thể gồm fragment link `#ket-qua`, `label[for]`, `aria-labelledby`, CSS selector và code chọn bằng ID.

### Đáp án bài 10

Iframe có **document riêng**; với cùng origin:

```js
const frame = document.querySelector("iframe");
const h1 = frame.contentDocument?.querySelector("h1");
```

Nếu khác origin, truy cập DOM bị hạn chế bởi same-origin policy.

Shadow root có **ranh giới truy vấn riêng**:

```js
const host = document.querySelector("#host");
const p = host.shadowRoot?.querySelector(".noi-bo");
```

Chỉ áp dụng khi root `open` và đã tồn tại.

### Đáp án bài 11

Thử **tắt JavaScript rồi reload**:

- Nếu `<tbody>` vẫn có dù source không viết, đó là kết quả parser.
- Nếu button trong `#vung-nut` biến mất khi JS tắt, nó được script tạo hoặc phụ thuộc logic JS.

Cần reload vì việc chỉ tắt JS sau khi script đã chạy **không xóa node mà script đã thêm trước đó**.

### Đáp án bài 12

1. Network → **Response** hoặc View Source.
2. Elements/Inspector và `contains()`/`parentElement` trong Console.
3. Styles/Computed cùng `hidden`.
4. Accessibility pane và kiểm thử trình đọc màn hình.
5. DOM breakpoint, Sources/Debugger hoặc `MutationObserver`.
6. Network, trạng thái request ảnh và URL.
7. HTML validator/conformance checker như Nu Html Checker.

Các công cụ bổ sung cho nhau, không có một tab duy nhất thay thế mọi kiểm tra.

### Đáp án bài 13

Với trang thực hành:

1. Có **3 hàng** dưới `#bang-bai-hoc > tbody`.
2. Có **2 `<li>`** ban đầu.
3. Sau nhấn nút lần đầu, có **3 `<li>`**.
4. Source **không** có `id="nut-them"`, vì nút được tạo trong script bằng DOM API; chuỗi `nut-them` có thể xuất hiện trong **mã JS** nhưng không xuất hiện như một **thẻ button tĩnh** trong HTML nguồn.
5. Elements hiển thị DOM đã được script thay đổi, còn source là tài liệu đầu vào.
6. Khi tắt JS rồi reload, heading, nav, danh sách hai mục và bảng ba hàng vẫn xuất hiện; nút Thêm bài không được tạo.

### Đáp án bài 14

1. Việc xóa toàn bộ main có thể gây **nhấp nháy giao diện**, mất nội dung đã đọc, mất giá trị input, mất focus và khiến trang trống khi JS lỗi.
2. So sánh HTML Response với Elements, dùng DOM breakpoint/MutationObserver, ghi snapshot `outerHTML` trước và sau hydration.
3. Ưu tiên **giữ DOM SSR**, gắn hành vi lên node đã có và chỉ cập nhật vùng cần thiết; tránh replace toàn bộ main không lý do.
4. Khi JS không tải, heading, bảng, liên kết và các chức năng HTML native quan trọng nên vẫn có thể đọc/dùng.

---

## 23. Checklist trước khi kết luận DOM đúng

1. **Đã xác định mục tiêu kiểm tra chưa?** Source, DOM, CSS hay accessibility?
2. **Đã xem HTML Response thực tế chưa?** Không chỉ nhìn mã trong editor có thể đã lỗi thời.
3. **Đã kiểm tra DOM bằng Elements chưa?** Tìm đúng node và quan hệ cha–con.
4. **Có node ngầm định do parser tạo không?** Như `html/head/body`, `tbody` và việc tự đóng phần tử.
5. **Có markup lồng sai không?** Đặc biệt `p`, bảng, form, các phần tử tương tác.
6. **Có ID trùng không?** Kiểm tra trước khi dùng `getElementById`.
7. **Selector có đúng phạm vi không?** `>` khác hậu duệ; iframe/shadow/template có phạm vi riêng.
8. **Có nhầm element với text node không?** Dùng `children`/`childNodes` đúng mục tiêu.
9. **Có nhầm NodeList tĩnh với collection sống không?** Kiểm tra theo API.
10. **Script chạy ở thời điểm nào?** Xem `readyState`, `DOMContentLoaded`, defer/async/module.
11. **DOM có thay đổi sau tải không?** Kiểm tra script/hydration/tương tác.
12. **Một phần tử bị ẩn hay thực sự bị xóa?** Dùng DOM và computed style riêng.
13. **Có tên, vai trò và nhãn đúng không?** Kiểm tra accessibility tree.
14. **Người dùng bàn phím có hoàn thành tác vụ không?** Không chỉ dựa vào DOM có button.
15. **Khi không JS hoặc mạng chậm, nội dung cốt lõi còn không?** Thử reload dưới điều kiện lỗi.
16. **Đã chạy validator nếu nghi mã không hợp lệ chưa?** Browser sửa lỗi không làm source thành hợp lệ.
17. **Đã lưu thay đổi ở mã nguồn thật chưa?** Edit trong DevTools chỉ là thử nghiệm.
18. **Đã kiểm tra lại sau khi sửa chưa?** So source, DOM và hành vi ở cùng môi trường.
19. **Đã ghi bằng chứng có thể tái tạo chưa?** URL, trạng thái JS, hành động, selector và kết quả.
20. **Có tránh log dữ liệu nhạy cảm và lệnh Console không tin cậy không?** Gỡ lỗi an toàn.

## 24. Tài liệu tham khảo

- [MDN – Document Object Model (DOM)](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model): mô hình tài liệu và các API thao tác node.
- [MDN – DOM tree](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model/Using_the_Document_Object_Model): cách duyệt và thao tác cấu trúc tài liệu.
- [MDN – `Document.querySelector()`](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelector): tìm phần tử đầu tiên theo CSS selector.
- [MDN – `Document.querySelectorAll()`](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelectorAll): NodeList tĩnh và các lưu ý về selector.
- [MDN – `Element.children`](https://developer.mozilla.org/en-US/docs/Web/API/Element/children): HTMLCollection sống chỉ gồm child elements.
- [MDN – `Node.childNodes`](https://developer.mozilla.org/en-US/docs/Web/API/Node/childNodes): NodeList sống gồm cả text/comment nodes.
- [MDN – `MutationObserver`](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver): theo dõi thay đổi DOM.
- [MDN – `DOMContentLoaded`](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): thời điểm parser hoàn tất và quan hệ với script.
- [WHATWG HTML Living Standard – Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenization, tree construction, insertion modes và xử lý lỗi.
- [W3C Nu Html Checker](https://validator.w3.org/nu/): kiểm tra conformance của HTML.
- [Chrome DevTools – Inspect and change the DOM](https://developer.chrome.com/docs/devtools/dom/): hướng dẫn quan sát/sửa DOM để thử nghiệm.
- [Firefox Developer Tools – Page Inspector](https://firefox-source-docs.mozilla.org/devtools-user/page_inspector/): công cụ duyệt cấu trúc và thuộc tính HTML.
- [MDN – HTML `<template>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): nội dung template inert và `template.content`.

**Ghi nhớ cốt lõi:** **HTML nguồn là dữ liệu đầu vào, còn DOM là cây thực tế mà trình duyệt đã dựng và có thể tiếp tục thay đổi.** Hãy dùng **Network/View Source** để kiểm tra đầu vào; **Elements/Console** để xem node và quan hệ thật; **Styles/Accessibility** để phân biệt việc hiển thị và ngữ nghĩa; và **thử tắt JavaScript, tải chậm, thao tác bằng bàn phím** để biết trang có còn sử dụng được khi tài nguyên bổ sung không hoạt động. Khi một selector, bảng hoặc biểu mẫu cho kết quả lạ, việc quan sát DOM thực tế thường hiệu quả hơn đoán dựa trên cách thụt lề trong source.
