# Phân biệt parse tài liệu đầy đủ với parse HTML fragment

Giả sử bạn đang xây dựng trang học **WEB_HTML**. Khi trình duyệt mở `/bai-hoc/html`, nó nhận một tài liệu HTML có `<!doctype html>`, `<html>`, `<head>` và `<body>`. Nhưng khi người dùng bấm nút “Xem ví dụ”, JavaScript có thể chỉ chèn đoạn `<p>Đây là ví dụ</p>` vào một vùng có sẵn.

Cả hai đều cần **phân tích cú pháp HTML** (*HTML parsing*), nhưng không phải cùng một kiểu:

- **Parse tài liệu đầy đủ** (*document parsing*) tạo hoặc xây dựng **một `Document`**, với các bước xử lý cấu trúc tài liệu, chế độ phân tích, `head`, `body` và những quy tắc tương ứng.
- **Parse HTML fragment** (*fragment parsing*) phân tích **một mảnh HTML trong một ngữ cảnh đã biết**, thường để tạo các nút rồi chèn vào một phần tử hiện có. Kết quả không phải một trang tài liệu độc lập mới chỉ vì chuỗi có thẻ HTML.

Điểm khác biệt này giải thích nhiều hiện tượng tưởng như lạ: `<tr>` được trình duyệt xử lý đúng khi chèn vào `<table>` nhưng có thể không tạo hàng bảng khi chèn vào `<div>`; `<strong>` có thể trở thành chữ literal khi đặt trong `<textarea>`; hoặc parse chuỗi `<p>` thành tài liệu vẫn tạo ra `<html>`, `<head>` và `<body>`.

Bài thuộc chương **Phân tích tài liệu** của module **WEB_HTML**, hướng tới xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận và hiểu cách trình duyệt tạo DOM, tải tài nguyên để trang vẫn hữu ích khi kết nối chậm hoặc có lỗi. Chúng ta sẽ dùng ví dụ HTML, JavaScript và bài thực hành với kết quả có thể kiểm tra trong DevTools.

Sau bài học, bạn có thể:

1. Giải thích đầu vào, ngữ cảnh và đầu ra của document parsing và fragment parsing.
2. Phân biệt việc tải trang thật với `DOMParser.parseFromString()` và với thao tác `innerHTML`.
3. Dự đoán ảnh hưởng của ngữ cảnh `table`, `select`, `textarea` đến HTML fragment.
4. Nhận ra trình phân tích HTML có thể tự đóng thẻ, bổ sung phần tử hoặc sửa cấu trúc DOM.
5. Chọn giữa `innerHTML`, `insertAdjacentHTML()`, `Range.createContextualFragment()`, `<template>` và các API DOM.
6. Không nhầm parse HTML thành việc **thực thi JavaScript** hoặc **xác thực dữ liệu an toàn**.
7. Thiết kế nội dung và tương tác vẫn có HTML nền khi JavaScript hoặc tài nguyên bị lỗi.

## 1. “Parse” trong HTML nghĩa là gì?

**Parse** là quá trình trình duyệt diễn giải một chuỗi ký tự theo quy tắc ngôn ngữ HTML để xây dựng cấu trúc dữ liệu, thường là **các nút DOM**. HTML parser không đơn thuần tìm từng cặp dấu `<...>` rồi biến thành đối tượng độc lập; nó có những quy tắc về:

- Phân tích thẻ bắt đầu, thẻ kết thúc, thuộc tính, văn bản và tham chiếu ký tự.
- Trạng thái tokenizer, chẳng hạn xử lý nội dung thông thường, RCDATA hay raw text.
- **Chế độ chèn** (*insertion modes*) theo ngữ cảnh như `head`, `body`, `table`, `select`.
- Các trường hợp thẻ đóng bị lược, thẻ sai vị trí hoặc markup không chuẩn.
- Cơ chế tạo cây, tự thêm phần tử cần thiết và sắp xếp lại một số nút.

Ví dụ:

```html
<p>Một đoạn văn
<p>Đoạn văn tiếp theo
```

HTML parser có thể hiểu hai thẻ `<p>` bắt đầu hai đoạn văn khác nhau vì quy tắc của HTML cho phép lược thẻ đóng trong tình huống đó.

Do vậy, **chuỗi HTML nguồn** và **cây DOM cuối cùng** có thể khác nhau về những thẻ được trình duyệt thêm vào hoặc tự đóng.

Sơ đồ:

```text
Chuỗi HTML
    |
    v
Tokenizer: nhận diện token và trạng thái chữ
    |
    v
Tree builder: chọn chế độ chèn phù hợp
    |
    v
Các nút DOM và quan hệ cha – con thực tế
```

Cùng một đoạn chuỗi có thể đi qua tree builder với **ngữ cảnh khởi đầu khác nhau**, tạo kết quả DOM khác nhau. Đây là trọng tâm của bài học.

## 2. Bảng so sánh nhanh hai kiểu parsing

| Tiêu chí | Parse tài liệu đầy đủ | Parse HTML fragment |
| --- | --- | --- |
| Mục tiêu | Xây dựng một tài liệu HTML. | Xây các nút HTML trong **ngữ cảnh** đã chọn. |
| Đối tượng trung tâm | `Document`. | Một **context element** hoặc ngữ cảnh parsing tương đương. |
| Có cấu trúc `html/head/body`? | Trình phân tích tạo cấu trúc tài liệu thích hợp, kể cả khi nguồn thiếu thẻ. | Không tự biến mỗi mảnh thành một `Document` có `head`/`body` độc lập. |
| Có cần doctype? | Nên khai báo `<!doctype html>` cho trang chuẩn; doctype ảnh hưởng chế độ tương thích. | Không cần doctype để chèn đoạn văn/nút con vào phần tử. |
| Ngữ cảnh khởi đầu | Quy trình parse tài liệu và các insertion mode của nó. | Dựa vào phần tử ngữ cảnh, chẳng hạn `div`, `table`, `select` hoặc `textarea`. |
| Ví dụ API | Trình duyệt tải trang; `DOMParser.parseFromString(html, "text/html")`. | Gán `element.innerHTML`; `insertAdjacentHTML()`; `Range.createContextualFragment()`. |
| Kết quả API | `DOMParser` trả một `Document` riêng. | `innerHTML` thay nút con; `Range` trả `DocumentFragment`; cơ chế API quyết định kết quả cụ thể. |
| Tác dụng lên trang hiện tại | Điều hướng tải trang có lifecycle tài liệu; `DOMParser` chỉ tạo document riêng. | Chèn/thay nút trong DOM đang tồn tại khi gọi API lên phần tử sống. |
| Script và tài nguyên | Phụ thuộc cách parse (điều hướng khác `DOMParser`). | Phụ thuộc API và thời điểm nút được đưa vào tài liệu sống. |
| An toàn | Không tự bảo vệ dữ liệu sai/độc hại. | Chèn chuỗi HTML không tin cậy vẫn có nguy cơ HTML injection/XSS. |

**Lưu ý quan trọng:** “Document parsing” và “fragment parsing” là **hai thuật toán/ngữ cảnh phân tích**. Còn việc tải mạng, chạy script và đưa kết quả lên màn hình là các hành vi **của cơ chế gọi parser**, không thể suy chỉ từ chữ “parse”.

## 3. Parse tài liệu đầy đủ khi trình duyệt điều hướng tới một trang

Khi người dùng mở một URL trả về `text/html`, luồng khái niệm gồm:

```text
Người dùng truy cập URL
        |
        v
Trình duyệt nhận phản hồi HTML
        |
        v
Giải mã byte thành ký tự theo quy tắc mã hóa
        |
        v
HTML document parser đọc luồng dữ liệu
        |
        v
Tạo/cập nhật Document và các nút HTML
        |
        +---- Phát hiện tài nguyên cần tải
        +---- Xử lý script theo quy tắc loại script
        +---- Xây dựng DOM, cập nhật hiển thị
        |
        v
Trang có thể tương tác và tiếp tục tải tài nguyên
```

Một tài liệu đầy đủ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học HTML</title>
  <link rel="stylesheet" href="/css/bai-hoc.css">
</head>
<body>
  <main>
    <h1>Phân tích tài liệu HTML</h1>
    <p>Nội dung đầu tiên của bài học.</p>
  </main>
  <script src="/js/bai-hoc.js" defer></script>
</body>
</html>
```

Ở đây:

- `<!doctype html>` giúp chọn chế độ standards cho tài liệu thông thường.
- `<html lang="vi">` cung cấp phần tử gốc và ngôn ngữ chính.
- `<head>` chứa metadata, tiêu đề, liên kết stylesheet và thông tin khác.
- `<body>` chứa nội dung chính để trình duyệt trình bày.
- Trình duyệt có thể phát hiện CSS, script, ảnh và các tài nguyên khác khi phân tích/tải trang.
- Việc tải và thực thi script phụ thuộc thuộc tính như `defer`/`async`, vị trí và thuật toán của trình duyệt.

**Không nên đồng nhất** mọi giai đoạn phân tích cú pháp, xây dựng CSSOM, layout và vẽ màn hình thành một bước duy nhất. HTML parser tạo DOM, nhưng trình duyệt còn những quy trình độc lập liên quan tới tải tài nguyên và hiển thị.

## 4. Document parser có thể tự thêm `html`, `head` và `body`

Đây là nguồn hiểu nhầm phổ biến. Tệp HTML không nhất thiết phải chứa mọi thẻ mở/đóng của `html`, `head` và `body` theo nghĩa văn bản mới có các nút đó trong DOM.

Ví dụ nguồn rất ngắn:

```html
<!doctype html>
<title>Ví dụ ngắn</title>
<h1>Chào mừng</h1>
<p>Đây là nội dung trang.</p>
```

Khi được parse như **một tài liệu HTML**, DOM về mặt cấu trúc có thể tương đương:

```text
#document
├── <!doctype html>
└── html
    ├── head
    │   └── title
    │       └── "Ví dụ ngắn"
    └── body
        ├── h1
        │   └── "Chào mừng"
        └── p
            └── "Đây là nội dung trang."
```

HTML parser tạo cấu trúc tài liệu phù hợp dựa trên quy tắc tree construction, kể cả khi nguồn có những thẻ đóng/mở bị lược hợp lệ.

Một tài liệu HTML nên vẫn **viết tường minh** `<!doctype html>`, `<html lang>`, `<head>` và `<body>` khi soạn học liệu để dễ bảo trì. Khả năng parser tự thêm nút không có nghĩa nên cố ý viết markup mơ hồ.

### Doctype không giống phần tử `html`

`<!doctype html>` tạo một nút `DocumentType`, không phải thẻ `<html>`. Nếu chuỗi không có doctype, parser **không nhất thiết tự tạo một doctype thay bạn**, dù vẫn có thể tạo phần tử `html`, `head` và `body`.

Khi phân tích tài liệu đầy đủ, doctype còn liên quan tới **quirks mode/standards mode**. Trong một fragment được chèn vào trang hiện có, bạn không chọn lại chế độ tương thích của cả tài liệu chỉ bằng cách đặt một chuỗi doctype trong fragment.

## 5. Parse một tài liệu HTML từ chuỗi bằng `DOMParser`

Không cần điều hướng trang mới để thử document parsing. API `DOMParser` có thể parse chuỗi HTML và trả về **một `Document` riêng**.

Ví dụ Console:

```javascript
const parser = new DOMParser();

const parsed = parser.parseFromString(
  "<title>Ví dụ</title><h1>Xin chào</h1><p>Học HTML</p>",
  "text/html"
);

console.log(parsed.nodeType);
// 9: DOCUMENT_NODE

console.log(parsed.documentElement.tagName);
// "HTML"

console.log(parsed.head.querySelector("title").textContent);
// "Ví dụ"

console.log(parsed.body.querySelector("h1").textContent);
// "Xin chào"
```

Dù đầu vào **không có thẻ `html`, `head` hay `body`**, kết quả `parsed` vẫn là một **HTML Document** thích hợp.

Điểm cần nhớ:

- `parseFromString(..., "text/html")` không sửa trực tiếp `document` của trang hiện tại.
- `parsed` là một đối tượng `Document` mới được tạo từ chuỗi.
- Có thể truy vấn `parsed.head`, `parsed.body` và các nút khác mà không cần chèn chúng vào DOM hiện tại.
- Phần tử trong `parsed` có `ownerDocument` là document mới, không phải document của trang gốc.
- Nếu chỉ đọc dữ liệu, có thể xử lý trong document tách biệt; nếu muốn hiển thị ở trang hiện tại, cần lựa chọn và đưa nút thích hợp sang DOM hiện tại.

### Không nhầm `DOMParser` với tải URL

`DOMParser.parseFromString()` nhận **chuỗi đã có trong JavaScript**, không phải URL để tải trang. Ví dụ:

```javascript
new DOMParser().parseFromString(
  "https://example.org/bai-hoc",
  "text/html"
);
```

Điều này parse chính chuỗi URL thành **văn bản HTML**, không gửi request để lấy nội dung ở địa chỉ đó.

Để lấy dữ liệu qua mạng, một ứng dụng cần cơ chế tải phù hợp như `fetch()` và xử lý nội dung theo chính sách bảo mật. Bản thân việc parse chuỗi không phải thao tác đọc tài nguyên từ URL được ghi trong đối số.

## 6. So sánh `DOMParser` và parse khi điều hướng thật

Hai tình huống đều dùng **HTML document parsing** nhưng **môi trường xử lý** khác nhau:

| Tình huống | Đầu vào | Kết quả | Script và vòng đời |
| --- | --- | --- | --- |
| Người dùng điều hướng đến URL trả HTML | Luồng byte HTML sau giải mã. | Document của trang/browsing context đang được tạo. | Có quy trình tải tài nguyên, thực thi script và sự kiện vòng đời trang. |
| `DOMParser.parseFromString(html, "text/html")` | Chuỗi JavaScript đã có. | Document HTML tách biệt. | Các script trong nội dung parse không thực thi trong quá trình parse; không tương đương mở trang. |

Ví dụ:

```javascript
const source = '<p id="vi-du">Đoạn từ chuỗi</p>';
const parsed = new DOMParser().parseFromString(source, "text/html");

document.querySelector("#vi-du");
// null, nếu trang hiện tại chưa có phần tử này.

parsed.querySelector("#vi-du");
// <p id="vi-du">Đoạn từ chuỗi</p>
```

Một ngộ nhận cần tránh là “DOMParser an toàn vì script không chạy khi parse”. Tài liệu mà nó tạo được mô tả như **inert để parse**, nhưng điều đó **không biến chuỗi HTML không tin cậy thành nội dung đã được làm sạch**. Một số tài nguyên được tham chiếu trong nội dung có thể vẫn phát sinh việc tải, và khi đưa nút vào tài liệu sống thì các hành vi nguy hiểm khác có thể xuất hiện.

Với HTML không đáng tin cậy, hãy dùng cách xử lý an toàn thích hợp trước khi chèn vào trang. **Không dùng DOMParser như bộ lọc XSS.**

## 7. Parse HTML fragment là gì?

**HTML fragment parsing** phân tích một chuỗi như **nội dung của một ngữ cảnh HTML đã có**, chứ không như một trang độc lập mới.

Ví dụ trang đang tồn tại:

```html
<main>
  <h1>Bài tập HTML</h1>
  <div id="ket-qua"></div>
</main>
```

JavaScript:

```javascript
const target = document.querySelector("#ket-qua");

target.innerHTML =
  "<p>Đã hoàn thành <strong>bài tập</strong>.</p>";
```

Sau thao tác, DOM tương ứng trong `#ket-qua` có thể là:

```html
<div id="ket-qua">
  <p>Đã hoàn thành <strong>bài tập</strong>.</p>
</div>
```

Điều quan trọng:

1. Context element ở đây là **`div#ket-qua`**.
2. Chuỗi được parse thành các nút phù hợp để đặt vào ngữ cảnh đó.
3. `innerHTML` thay thế nội dung con trước đây của target.
4. Không tạo một trang HTML độc lập mới có `Document` thứ hai.
5. `<main>` và `<h1>` của trang gốc vẫn thuộc cùng document.

Tên “fragment” nói về **thuật toán/ngữ cảnh phân tích một mảnh HTML**. Nó không có nghĩa API nào dùng fragment parsing cũng **trả về đối tượng `DocumentFragment`**.

## 8. API thao tác fragment và kết quả không giống nhau

Những API thông dụng:

| API | Nhận gì? | Điều nó làm/trả về |
| --- | --- | --- |
| `element.innerHTML = html` | Chuỗi HTML. | Parse mảnh HTML trong ngữ cảnh phần tử, **thay thế** các nút con. |
| `element.insertAdjacentHTML(position, html)` | Vị trí và chuỗi HTML. | Parse và **chèn** các nút gần phần tử theo vị trí chỉ định, không thay tất cả con theo mặc định. |
| `range.createContextualFragment(html)` | Chuỗi HTML, dựa trên ngữ cảnh của `Range`. | Trả về một **`DocumentFragment`** chứa các nút đã parse. |
| `template.innerHTML = html` | Chuỗi HTML. | Parse nội dung theo ngữ cảnh template; nội dung nằm trong `template.content`. |
| `new DOMParser().parseFromString(html, "text/html")` | Chuỗi HTML và MIME. | Parse như **tài liệu đầy đủ** và trả `Document`, không phải fragment. |

Ngoài ra:

- `document.createDocumentFragment()` tạo một **fragment rỗng**, **không parse** chuỗi HTML.
- `document.createElement("p")` tạo một phần tử bằng DOM API, cũng **không parse** chuỗi HTML.
- `document.createTextNode("<strong>Xin chào</strong>")` tạo **text node**, không tạo thẻ `<strong>`.

Như vậy, “`DocumentFragment`” (một **kiểu nút DOM**) và “fragment parsing” (một **thuật toán parse**) là hai khái niệm **liên quan nhưng không đồng nhất**.

## 9. `innerHTML`: fragment parsing rồi thay toàn bộ con

Ví dụ đầy đủ:

```html
<section id="thong-bao">
  <p>Thông báo cũ.</p>
</section>

<script>
  const region = document.querySelector("#thong-bao");

  region.innerHTML =
    "<p>Thông báo <strong>mới</strong>.</p>";
</script>
```

Kết quả:

```html
<section id="thong-bao">
  <p>Thông báo <strong>mới</strong>.</p>
</section>
```

Khác với việc thêm một phần tử:

```javascript
const p = document.createElement("p");
p.textContent = "Thông báo mới.";
region.append(p);
```

`append()` **thêm** nút có sẵn, không parse chuỗi thành thẻ; còn gán `innerHTML` parse chuỗi rồi **thay các con**.

### Thay con có thể làm mất trạng thái và listener

Nếu trước đó `region` có button, input hoặc phần tử đang được focus, việc thay bằng `innerHTML` có thể loại bỏ các nút cũ khỏi DOM:

- Event listener gắn trực tiếp vào nút cũ không tự chuyển sang nút mới.
- Giá trị input và trạng thái chọn đang nằm trên những nút cũ có thể bị mất.
- Focus có thể mất ngữ cảnh nếu phần tử đang focus bị thay.
- Các đối tượng JavaScript còn giữ tham chiếu nút cũ vẫn tham chiếu **nút đã bị gỡ**, không phải nút mới có cùng ID.

Vì vậy, dùng `innerHTML` cho **nội dung HTML tin cậy, có chủ đích thay đổi**; với cập nhật văn bản đơn giản hoặc tương tác có trạng thái, thường nên dùng `textContent` hoặc thao tác DOM rõ ràng.

## 10. `insertAdjacentHTML()`: chèn vào vị trí thay vì thay toàn bộ

Ví dụ:

```html
<ul id="cac-bai">
  <li>Giới thiệu</li>
</ul>

<script>
  const list = document.querySelector("#cac-bai");

  list.insertAdjacentHTML(
    "beforeend",
    "<li>Phân tích tài liệu</li>"
  );
</script>
```

Kết quả:

```html
<ul id="cac-bai">
  <li>Giới thiệu</li>
  <li>Phân tích tài liệu</li>
</ul>
```

Các vị trí phổ biến:

| Giá trị | Ý nghĩa tương đối với phần tử đích |
| --- | --- |
| `beforebegin` | Ngay trước phần tử đích. |
| `afterbegin` | Đầu các nút con của đích. |
| `beforeend` | Cuối các nút con của đích. |
| `afterend` | Ngay sau phần tử đích. |

**Ngữ cảnh parse phụ thuộc vị trí và phần tử liên quan**, không phải chuỗi HTML luôn được parse như một document độc lập.

Nếu đang thêm một mục `<li>` vào `<ul>`, `"beforeend"` là ngữ cảnh có ý nghĩa. Nếu chèn markup bảng phức tạp vào sai vị trí, tree builder vẫn áp dụng quy tắc xử lý HTML theo ngữ cảnh tương ứng; kết quả không nhất thiết như văn bản bạn tưởng tượng.

**An toàn:** `insertAdjacentHTML()` là một điểm chèn HTML. Không truyền dữ liệu người dùng chưa được xử lý an toàn vào đây; nó không tự sanitize chỉ vì không dùng `innerHTML`.

## 11. `Range.createContextualFragment()`: lấy `DocumentFragment` thật

Nếu muốn **parse trước, kiểm tra các nút rồi mới đưa vào DOM**, có thể dùng `Range.createContextualFragment()`.

Ví dụ:

```html
<section id="vung-vi-du"></section>

<script>
  const container = document.querySelector("#vung-vi-du");

  const range = document.createRange();
  range.selectNodeContents(container);

  const fragment = range.createContextualFragment(
    "<p>Ví dụ <strong>ngữ nghĩa</strong>.</p>"
  );

  console.log(fragment.nodeType);
  // 11: DOCUMENT_FRAGMENT_NODE

  console.log(fragment.firstElementChild.tagName);
  // "P"

  container.replaceChildren(fragment);
</script>
```

Các bước:

1. Tạo `Range` và thiết lập phạm vi trong container.
2. Parser dùng ngữ cảnh của range để tạo các nút vào `DocumentFragment`.
3. Bạn có thể đọc, kiểm tra hoặc chỉnh những nút đó khi chưa chèn.
4. `replaceChildren(fragment)` thay các nút con trong container bằng **những con của fragment**.
5. Sau khi chèn, `fragment` thường không còn chứa các nút vừa được chuyển đi.

Điểm quan trọng: **`Range.createContextualFragment()` thực sự trả `DocumentFragment`**, còn `element.innerHTML = html` là thao tác gán thuộc tính và không trả fragment chứa kết quả parse.

Đây vẫn là **HTML parser**, không phải bộ lọc bảo mật. Nếu chuỗi đến từ nguồn không tin cậy, cần chính sách sanitize/kiểm soát thích hợp trước khi chèn vào document sống.

## 12. `<template>`: một vùng chứa fragment inert để tái sử dụng

`<template>` là phần tử HTML dùng để lưu một **khuôn DOM chưa hiển thị trực tiếp**.

Ví dụ:

```html
<template id="mau-the">
  <article class="lesson-card">
    <h2>Bài học mới</h2>
    <p>Nội dung mẫu.</p>
  </article>
</template>

<div id="danh-sach-bai"></div>

<script>
  const template = document.querySelector("#mau-the");
  const target = document.querySelector("#danh-sach-bai");

  const clone = template.content.cloneNode(true);
  target.append(clone);
</script>
```

Ở đây:

- Trình duyệt phân tích nội dung trong `<template>` theo quy tắc thích hợp.
- `template.content` là `DocumentFragment` chứa cấu trúc mẫu.
- Khi template còn ở trạng thái khuôn, nội dung của nó không xuất hiện như các phần tử trang thông thường.
- `cloneNode(true)` **sao chép cây DOM đã parse**, không phải parse lại chuỗi HTML.
- `append(clone)` đưa các nút của bản sao vào DOM để hiển thị.

Bạn cũng có thể gán `template.innerHTML` từ một chuỗi HTML **tin cậy** khi cần. Nhưng không nên nói “template là bộ sanitize”: HTML trong template vẫn cần kiểm soát trước khi được sao chép/chèn vào tài liệu hoạt động.

### Khác nhau giữa parsing và cloning

```text
Chuỗi HTML --parse--> Các nút trong template.content
                               |
                               +--cloneNode(true)--> Bản sao DOM
                               |
                               +--cloneNode(true)--> Bản sao DOM khác
```

Lần clone không phải một lần tokenizer/tree builder parse lại chuỗi nguồn. Khi muốn tái sử dụng cấu trúc nhiều lần, template giúp tách giai đoạn **parse** khỏi giai đoạn **nhân bản**.

## 13. Context element làm fragment parsing khác document parsing

Một nguyên tắc quan trọng nhất của bài:

> **Khi parse HTML fragment, ngữ cảnh của phần tử nhận nội dung ảnh hưởng cách tokenizer và tree builder hiểu chuỗi.**

Cùng là chuỗi `"<tr><td>A</td></tr>"`:

- Khi được parse như nội dung của `<table>`, nó có thể tạo **hàng bảng và ô dữ liệu**, có thể có `<tbody>` ngầm.
- Khi được parse như nội dung của `<div>`, `<tr>`/`<td>` không được xử lý như hàng/ô bảng hợp lệ cùng cách; có thể bị bỏ qua hoặc cây được sửa khác kỳ vọng.
- Khi được parse như một tài liệu HTML đầy đủ **không có `<table>`**, những thẻ bảng lạc ngữ cảnh cũng không tự tạo bảng hợp lệ theo ý tác giả.

Các ví dụ tiếp theo cho thấy vì sao cần **đặt HTML vào đúng phần tử/ngữ cảnh** thay vì tin rằng parser sẽ sửa mọi đoạn không hợp lệ như mong muốn.

## 14. Ví dụ bảng: `<tr>` bên trong `<table>`

HTML có sẵn:

```html
<table id="bang-diem">
  <caption>Kết quả bài tập</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
</table>
```

JavaScript thêm hàng:

```javascript
const table = document.querySelector("#bang-diem");

table.insertAdjacentHTML(
  "beforeend",
  "<tr><td>HTML</td><td>9</td></tr>"
);
```

HTML parser làm việc trong ngữ cảnh bảng; khi cần, các thuật toán tạo cây có thể bổ sung một `<tbody>` và đưa `<tr>` vào phần thân bảng.

Một cách viết **tường minh hơn về cấu trúc** để tránh dựa vào quy tắc sửa cây:

```html
<table id="bang-diem">
  <caption>Kết quả bài tập</caption>
  <thead>
    <tr><th scope="col">Bài</th><th scope="col">Điểm</th></tr>
  </thead>
  <tbody id="noi-dung-diem"></tbody>
</table>
```

Sau đó:

```javascript
document.querySelector("#noi-dung-diem")
  .insertAdjacentHTML(
    "beforeend",
    "<tr><td>HTML</td><td>9</td></tr>"
  );
```

Vì `<tbody>` là **ngữ cảnh hợp lệ** cho `<tr>`, việc bổ sung hàng có nghĩa rõ ràng hơn.

### Đọc DOM thay vì đoán từ mã nguồn

```javascript
const tbody = document.querySelector("#noi-dung-diem");

tbody.rows.length;
// Số hàng thực tế trong tbody.

tbody.rows[0]?.cells[0]?.textContent;
// "HTML" nếu hàng vừa được chèn như ví dụ.
```

Nếu không có `<tbody>` trong mã nguồn nhưng parser tạo nó, đọc `table.tBodies` hoặc DevTools để xác định **DOM thực**, không dựa vào việc nguồn ban đầu có viết thẻ hay không.

## 15. Ví dụ sai ngữ cảnh: `<tr>` không phải con có nghĩa của `<div>`

Xét:

```html
<div id="vung-chua"></div>

<script>
  document.querySelector("#vung-chua").innerHTML =
    "<tr><td>HTML</td><td>9</td></tr>";
</script>
```

Đây **không phải** cách tạo bảng dữ liệu. Fragment parser trong ngữ cảnh `div` không có cấu trúc bảng phù hợp để diễn giải hàng và ô theo mong đợi.

Không nên suy rằng DOM cuối cùng sẽ có:

```html
<div id="vung-chua">
  <tr><td>HTML</td><td>9</td></tr>
</div>
```

Một số token thẻ bảng ở ngữ cảnh không hợp lệ có thể bị bỏ qua; văn bản như “HTML” và “9” có thể được giữ trong hình thức khác. **Hãy kiểm tra DOM thực tế trên trình duyệt mục tiêu**, thay vì dựa trên chuỗi.

Cách đúng nếu mục đích là bảng:

```html
<div id="vung-chua">
  <table>
    <tbody id="hang-moi"></tbody>
  </table>
</div>
```

```javascript
document.querySelector("#hang-moi").innerHTML =
  "<tr><td>HTML</td><td>9</td></tr>";
```

Nếu chỉ muốn hiển thị hai giá trị văn bản trong `<div>`, nên dùng một danh sách, đoạn văn hoặc phần tử khác đúng **ngữ nghĩa nội dung**, chứ không cố dùng `<tr>` ngoài bảng.

## 16. `<select>` và `<option>`: ngữ cảnh biểu mẫu ảnh hưởng cấu trúc

`<select>` là một ngữ cảnh đặc biệt của HTML parser.

Ví dụ:

```html
<label for="khoa-hoc">Khóa học</label>
<select id="khoa-hoc" name="khoa-hoc"></select>

<script>
  const select = document.querySelector("#khoa-hoc");

  select.innerHTML =
    '<option value="html">HTML<option value="css">CSS';

  console.log(select.options.length);
  // 2

  console.log(select.options[0].text);
  // "HTML"
</script>
```

Dù chuỗi **không có `</option>` tường minh**, parser biết cách xử lý các option kế tiếp trong ngữ cảnh `select` để tạo cấu trúc lựa chọn phù hợp.

Điều này **không có nghĩa bỏ thẻ đóng tùy tiện là phong cách nên học**. Khi viết học liệu hoặc ứng dụng, mã rõ ràng hơn là:

```html
<select id="khoa-hoc-ro-rang" name="khoa-hoc">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
</select>
```

### Cách tạo option không cần parse chuỗi

Nếu tên khóa học đến từ dữ liệu bên ngoài, ưu tiên DOM API:

```javascript
const select = document.querySelector("#khoa-hoc");

const option = document.createElement("option");
option.value = "html";
option.textContent = "HTML cơ bản";

select.append(option);
```

`textContent` không coi tên khóa học là HTML. Đây là lựa chọn an toàn và dễ kiểm soát khi dữ liệu chỉ là văn bản.

## 17. `<textarea>`: markup có thể trở thành văn bản literal

HTML parser không xử lý nội dung bên trong mọi phần tử như các thẻ thông thường. Với `<textarea>`, tokenizer hoạt động theo chế độ **RCDATA** thích hợp khi parse nội dung trong ngữ cảnh đó.

Ví dụ so sánh:

```html
<div id="xem-truoc"></div>
<textarea id="ma-nguon"></textarea>
```

```javascript
const div = document.querySelector("#xem-truoc");
const textarea = document.querySelector("#ma-nguon");

div.innerHTML = "<strong>Ví dụ</strong>";
textarea.innerHTML = "<strong>Ví dụ</strong>";

console.log(div.firstElementChild?.tagName);
// "STRONG"

console.log(textarea.textContent);
// "<strong>Ví dụ</strong>"

console.log(textarea.querySelector("strong"));
// null
```

Trong `div`, `<strong>` được phân tích thành một **phần tử HTML**. Trong `textarea`, những ký tự đó được hiểu là **văn bản**, không phải phần tử `strong`.

**Bài học:** Fragment parsing không phải “mọi chuỗi có dấu góc đều trở thành thẻ HTML”. Tokenizer dùng trạng thái phù hợp với **context element**.

Nếu muốn người học xem **mã HTML dạng chữ**, có thể dùng `<pre><code>` và escape ký tự khi viết nguồn HTML, hoặc dùng `textContent`:

```javascript
document.querySelector("#xem-truoc").textContent =
  "<strong>Đây là mã nguồn, không phải chữ đậm</strong>";
```

Cách này tránh việc trình duyệt vô tình diễn giải chuỗi như markup thật.

## 18. `<script>`, `<style>` và trạng thái tokenizer

Ngữ cảnh parse cũng quan trọng với những phần tử có cách xử lý nội dung đặc biệt:

- `<script>` dùng quy tắc **script data**.
- `<style>` dùng cơ chế **raw text**.
- `<textarea>` và `<title>` có những quy tắc **RCDATA** liên quan.
- Trong những ngữ cảnh này, chuỗi có `<strong>` không đơn giản luôn tạo thành phần tử `strong`.

Ví dụ khi viết CSS trong tài liệu:

```html
<style>
  .notice::before {
    content: "<strong> không phải thẻ HTML trong CSS";
  }
</style>
```

Phần `<strong>` trong chuỗi CSS ở trên không trở thành một phần tử DOM bên trong `<style>`. Nó là ký tự của nội dung stylesheet theo ngữ cảnh.

Đừng dùng ví dụ này để kết luận mọi chuỗi đặt trong script/style đều an toàn. Nội dung trong các phần tử ấy có quy tắc kết thúc và quy tắc ngôn ngữ riêng; khi nhúng dữ liệu không tin cậy cần bảo đảm không thể phá vỡ cấu trúc HTML hoặc chèn mã ngoài ý định.

Ngoài ra, **parse markup chứa `<script>`** và **thực thi nội dung script** là hai vấn đề khác nhau. Việc `innerHTML` không chạy script được chèn bằng cách gán đó không biến `innerHTML` thành API an toàn cho dữ liệu không tin cậy.

## 19. `<p>`, `<div>` và khả năng tự sửa cây DOM

Một ví dụ dễ quan sát trong document parsing:

```html
<p id="gioi-thieu">
  Nội dung mở đầu
  <div>Khối nội dung riêng</div>
  Nội dung sau khối
</p>
```

Một `<div>` là nội dung khối không được lồng trong `<p>` theo mô hình nội dung HTML. Khi parser gặp `<div>`, nó có thể **tự đóng `<p>`** và tạo cấu trúc DOM khác với mức thụt dòng của nguồn.

Đừng kỳ vọng `<div>` vẫn là một con DOM của đoạn `<p>` trong kết quả parsing theo HTML.

Ví dụ viết đúng ngữ nghĩa:

```html
<p id="gioi-thieu">Nội dung mở đầu.</p>

<div>
  <p>Khối nội dung riêng.</p>
</div>

<p>Nội dung sau khối.</p>
```

Quy tắc tree construction có thể giúp trang vẫn hiện nội dung khi nguồn HTML không hợp lệ, nhưng **khả năng tự sửa không phải lý do bỏ kiểm tra chất lượng HTML**.

### Đừng nhầm “tự sửa” với “tự đoán ý tác giả”

Parser tuân thủ một thuật toán xác định. Nó không biết người viết muốn một bảng, một đoạn văn hay một thẻ bao cụ thể. Nếu đầu vào sai ngữ cảnh, **DOM được tạo có thể khác hoàn toàn ý định** dù trình duyệt không báo lỗi như một trình biên dịch nghiêm ngặt.

## 20. Document parsing và fragment parsing đều có thể sửa markup lỗi

Một số người nghĩ document parser tự sửa còn fragment parser “giữ nguyên chuỗi vì chỉ là mảnh”. Điều đó không đúng.

Cả hai đều sử dụng những quy tắc của HTML parser để hiểu markup, bao gồm tự đóng thẻ hoặc điều chỉnh cây theo ngữ cảnh. Khác nhau ở **điểm bắt đầu, context element và insertion mode**, không phải một bên có thuật toán và bên kia không.

Ví dụ:

```javascript
const host = document.createElement("div");

host.innerHTML = "<p>A<p>B";

console.log(host.children.length);
// 2

console.log(host.children[0].tagName);
// "P"

console.log(host.children[1].tagName);
// "P"
```

Một chuỗi không có `</p>` tường minh vẫn có thể trở thành hai phần tử `p` vì parser áp dụng quy tắc đóng đoạn.

Trong tài liệu đầy đủ:

```javascript
const doc = new DOMParser().parseFromString(
  "<p>A<p>B",
  "text/html"
);

console.log(doc.body.children.length);
// 2

console.log(doc.body.children[0].tagName);
// "P"
```

**Kết quả hai đoạn văn giống nhau** ở ví dụ đơn giản này không xóa đi khác biệt bản chất: `doc` là một **Document**, còn `host.innerHTML` đã **thay nội dung con** của một element.

## 21. So sánh trực tiếp cùng chuỗi `<p>`

Chuỗi:

```text
<p>Học HTML</p>
```

### A. Parse thành document

```javascript
const source = "<p>Học HTML</p>";

const doc = new DOMParser().parseFromString(
  source,
  "text/html"
);

console.log(doc.nodeType);             // 9
console.log(doc.documentElement.tagName); // "HTML"
console.log(doc.body.firstElementChild.tagName); // "P"
```

DOM khái niệm:

```text
Document
└── html
    ├── head
    └── body
        └── p
            └── "Học HTML"
```

### B. Parse thành nội dung của một `div`

```javascript
const host = document.createElement("div");
host.innerHTML = source;

console.log(host.nodeType);            // 1
console.log(host.firstElementChild.tagName); // "P"
console.log(host.querySelector("html"));     // null
```

DOM khái niệm:

```text
div (host)
└── p
    └── "Học HTML"
```

### C. Parse thành `DocumentFragment` qua `Range`

```javascript
const range = document.createRange();
range.selectNodeContents(host);

const fragment = range.createContextualFragment(source);

console.log(fragment.nodeType);          // 11
console.log(fragment.firstElementChild.tagName); // "P"
```

DOM khái niệm:

```text
DocumentFragment
└── p
    └── "Học HTML"
```

Ba đoạn có thể cùng tạo ra phần tử `p`, nhưng **đầu ra, vòng đời và cách gắn với trang hiện tại khác nhau**.

## 22. `document.createElement()` không phải fragment parser

Ví dụ:

```javascript
const p = document.createElement("p");
p.textContent = "Học HTML";

document.body.append(p);
```

Các bước:

1. `createElement("p")` tạo **một phần tử p**.
2. `textContent = "Học HTML"` tạo/thay nội dung văn bản.
3. `append(p)` chuyển nút vào DOM hiện tại.

Không có chuỗi `"<p>Học HTML</p>"` nào được đưa vào HTML tokenizer trong ví dụ này. Do đó, các quy tắc sửa thẻ khi parse chuỗi HTML **không áp dụng theo cùng cách** cho việc tự tạo nút qua DOM API.

Bạn có thể tạo một cây DOM **không phù hợp về mặt ngữ nghĩa** bằng API DOM:

```javascript
const p = document.createElement("p");
const div = document.createElement("div");

p.append(div);
```

DOM API vẫn có thể tạo quan hệ như vậy vì việc tạo/chèn nút không đồng nghĩa chạy lại toàn bộ HTML tree builder để tự đóng `p` như khi parse chuỗi.

**Đừng lấy kết quả thao tác DOM bằng API rồi suy ngược rằng parser HTML cũng tạo đúng cây đó từ cùng hình thức markup.**

## 23. Khi nào doctype và metadata có tác dụng?

Trong tài liệu đầy đủ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm tra parsing</title>
</head>
<body>
  <p>Nội dung.</p>
</body>
</html>
```

- Doctype liên quan tới chế độ tương thích.
- `<html lang>` mô tả ngôn ngữ tài liệu.
- `<meta charset>` và các metadata khác tham gia diễn giải tài liệu theo các quy tắc tương ứng.
- `<title>` cung cấp tiêu đề tài liệu trong ngữ cảnh đầy đủ.

Trong một **fragment chèn vào `div`**, không nên cố đưa cả doctype, `<html>`, `<head>` và `<body>` rồi tin rằng trình duyệt “khởi tạo lại trang”:

```javascript
const target = document.querySelector("#ket-qua");

target.innerHTML =
  "<!doctype html><html><head><title>Trang khác</title></head>" +
  "<body><p>Nội dung mới</p></body></html>";
```

Các token đặc biệt được xử lý theo quy tắc fragment, **không tạo một navigation mới hoặc Document đầy đủ độc lập bên trong div**. Kết quả có thể không có cấu trúc như chuỗi nguồn.

**Cách đúng:** Nếu cần thay cả trang hoặc xem một tài liệu HTML khác, hãy dùng điều hướng thật, một khung tài liệu được thiết kế phù hợp hoặc một `Document` riêng tùy mục đích. Nếu chỉ cần nội dung mới của `#ket-qua`, đưa **markup nội dung phù hợp** vào phần tử đó.

## 24. Vòng đời trang: document parser và fragment parser không giống nhau

Khi tải một trang HTML thật, trình duyệt quản lý:

- Tải response HTML theo mạng.
- Parse luồng theo thời gian và có thể xây dựng DOM dần.
- Tải script, stylesheet, ảnh và những tài nguyên tham chiếu theo quy tắc trình duyệt.
- Những giai đoạn trong `document.readyState` như `loading`, `interactive` và `complete`.
- Các sự kiện như `DOMContentLoaded` và `load` theo điều kiện cụ thể.

Ví dụ:

```html
<script>
  document.addEventListener("DOMContentLoaded", () => {
    console.log("DOM ban đầu đã được phân tích.");
  });
</script>
```

**Không suy rằng gán `innerHTML` sẽ làm `DOMContentLoaded` chạy lại.** DOM đã có thể được cập nhật nhiều lần sau khi tài liệu tải xong, nhưng sự kiện vòng đời của lần tải trang ban đầu không được lặp lại chỉ vì bạn thêm một đoạn HTML.

Tương tự, gọi:

```javascript
new DOMParser().parseFromString(
  "<p>Ví dụ</p>",
  "text/html"
);
```

không điều hướng trang hiện tại sang một URL mới và không mở một chu trình tải trang độc lập theo đúng nghĩa navigation của trình duyệt.

### HTML parser không đồng nghĩa DOM luôn ổn định

Ngay cả sau khi parse tài liệu xong, JavaScript có thể tiếp tục sửa DOM. Vì thế:

- `view-source` hiển thị mã HTML nguồn được phục vụ, không phải luôn là DOM sau mọi cập nhật.
- DevTools Elements thường cho thấy **cây DOM hiện tại**.
- Thao tác tạo fragment có thể tạo thêm, xóa hoặc thay các nút mà không thay đổi source của phản hồi ban đầu.

## 25. Tài nguyên được tải khi nào? Không phụ thuộc riêng chữ “parse”

Một điểm quan trọng đối với module WEB_HTML là trang vẫn dùng được khi tải chậm hoặc lỗi.

Trong navigation thật:

```html
<img src="/images/so-do-dom.png" alt="Sơ đồ DOM và các nút">
```

Trình duyệt có thể bắt đầu tải ảnh khi phát hiện phần tử/tài nguyên, tùy điều kiện tải. Nội dung `alt` vẫn cần thiết để cung cấp thông tin nếu ảnh không tải hoặc người dùng không nhìn thấy.

Trong một fragment:

```javascript
const target = document.querySelector("#hinh-minh-hoa");

target.innerHTML =
  '<img src="/images/so-do-dom.png" alt="Sơ đồ DOM và các nút">';
```

Khi phần tử ảnh xuất hiện trong document sống, nó **có thể phát sinh việc tải tài nguyên**, mặc dù nó đến từ fragment parsing. Vì vậy, không thể khẳng định “fragment parse chỉ thay DOM, tuyệt đối không tải mạng”.

Với `DOMParser.parseFromString("...", "text/html")`, document được tạo **không hoạt động như một trang điều hướng bình thường**; script không chạy trong quá trình parse, nhưng một số tài nguyên tham chiếu vẫn có thể được tải tùy cơ chế và trình duyệt. Không dùng “inert document” như đồng nghĩa “không có side effect tài nguyên nào”.

**Quy tắc thực hành:** Khi nội dung có `src`, `href` hoặc cơ chế tài nguyên khác, hãy xem xét **thời điểm chèn vào DOM sống** và **chính sách tải của trình duyệt**, không suy đơn giản từ loại parser.

## 26. `<script>` trong `innerHTML` và vấn đề hiểu nhầm về bảo mật

Trong trình duyệt hiện đại, các phần tử `<script>` được chèn **bằng gán `innerHTML`** thông thường **không tự thực thi script chỉ vì được parse và chèn theo cơ chế đó**.

Ví dụ:

```javascript
const target = document.querySelector("#vung-thu");

target.innerHTML =
  '<p>Ví dụ</p><script>console.log("chay?")</script>';
```

Không nên trông chờ lệnh `console.log` trong script được chèn theo `innerHTML` sẽ chạy như script trong tài liệu tải bình thường.

**Nhưng điều này không làm `innerHTML` an toàn với HTML không đáng tin cậy.** Một chuỗi có thể chứa:

- Thuộc tính xử lý sự kiện trên phần tử.
- URL hoặc cơ chế điều hướng nguy hiểm.
- Những phần tử/tài nguyên có tác dụng sau khi được chèn.
- Markup làm thay đổi cấu trúc DOM, ID, label hoặc các đích truy vấn.

Chẳng hạn, nếu ứng dụng đưa dữ liệu người dùng vào nội dung HTML bằng cách nối chuỗi, người dùng có thể khiến đoạn được parse chứa **thẻ hoặc thuộc tính ngoài dự định**.

### Cách an toàn khi chỉ muốn hiển thị văn bản

```html
<div id="loi-chao"></div>
```

```javascript
const userText = "<img src=x onerror=...>";
const region = document.querySelector("#loi-chao");

region.textContent = userText;
```

`textContent` hiển thị văn bản người dùng nhập dưới dạng **text**, không parse chuỗi thành `<img>` có thuộc tính HTML. Dòng ví dụ cố ý chỉ là một chuỗi mô tả, không phải mã tấn công thực thi.

Khi **thật sự cần HTML** từ nguồn không tin cậy, hãy dùng chiến lược làm sạch/kiểm soát HTML đúng ngữ cảnh, giới hạn những thẻ/thuộc tính được phép và cân nhắc cơ chế như Trusted Types/CSP ở môi trường hỗ trợ. Đừng coi `DOMParser`, `<template>`, `Range` hay `insertAdjacentHTML()` là bộ sanitizer.

## 27. Những ranh giới an toàn khác: dữ liệu và cấu trúc

Một trang học có thể nhận tên bài từ API:

```javascript
const lesson = {
  title: '<strong>HTML căn bản</strong>',
  description: 'Luyện tập phần tử và thuộc tính.'
};
```

Nếu đây là **dữ liệu văn bản**, nên tạo DOM:

```javascript
const article = document.createElement("article");
const h2 = document.createElement("h2");
const p = document.createElement("p");

h2.textContent = lesson.title;
p.textContent = lesson.description;

article.append(h2, p);
document.querySelector("#danh-sach")?.append(article);
```

Kết quả heading hiển thị chữ literal `<strong>HTML căn bản</strong>`, không biến thành chữ đậm. Đây là đúng nếu backend cung cấp **text**, không phải markup.

Nếu ứng dụng có trường dữ liệu **được phép chứa một tập con HTML** như `<em>` và `<strong>`, yêu cầu đó phải được xác định rõ và xử lý bằng một giải pháp sanitize đủ tin cậy trước khi parse/chèn. Không cho phép `<script>` chỉ vì parser có thể không chạy script đó qua một API cụ thể.

Tóm lại:

| Loại dữ liệu | Lựa chọn phù hợp |
| --- | --- |
| Văn bản thuần từ người dùng/API | `textContent`, `createTextNode()`. |
| Các nút với cấu trúc đã biết | `createElement()`, `append()`, `replaceChildren()`. |
| Khuôn HTML cố định và tin cậy | `<template>` + `content.cloneNode(true)`. |
| Mảnh HTML tin cậy cần chèn theo ngữ cảnh | `innerHTML` hoặc `insertAdjacentHTML()` với hiểu biết về replacement/position. |
| HTML không tin cậy phải render | Chiến lược sanitize/Trusted Types phù hợp, kiểm chứng trước khi chèn. |
| Một tài liệu HTML cần phân tích độc lập | `DOMParser.parseFromString(..., "text/html")`; vẫn phải xét an toàn khi sử dụng kết quả. |

## 28. Fragment parsing trong `<template>` và nội dung chưa hoạt động

Một người mới dễ nhầm hai điều:

1. **Nội dung đã được parse thành DOM**.
2. **Nội dung đã được chèn/hiển thị trong trang sống**.

Với:

```html
<template id="mau-thong-bao">
  <p>Xin chào <strong>người học</strong>.</p>
</template>
```

Trình duyệt đã phân tích markup trong template để tạo cấu trúc bên trong `template.content`, nhưng **đoạn văn không hiển thị trực tiếp** chỉ vì tồn tại trong template.

```javascript
const template = document.querySelector("#mau-thong-bao");

template.content.querySelector("strong")?.textContent;
// "người học"

document.querySelector("#mau-thong-bao strong");
// Thông thường không tìm thấy strong như hậu duệ DOM trực tiếp
// của phần tử template theo cách chọn này.
```

Khi clone/chèn:

```javascript
const clone = template.content.cloneNode(true);
document.querySelector("#vung-thong-bao").append(clone);
```

lúc đó nội dung mới tham gia cây DOM của vị trí đích.

**Cảnh báo:** “Chưa hoạt động” ở đây liên quan đến đặc tính nội dung khuôn và thời điểm chèn. Nó không có nghĩa tài liệu chứa chuỗi HTML độc hại đã được làm sạch hoặc mọi nút sẽ vĩnh viễn inert sau khi clone.

## 29. Ngữ nghĩa và khả năng tiếp cận sau khi chèn fragment

Fragment parsing chỉ **tạo nút DOM**. Nó không tự quyết định rằng nội dung của bạn có đúng ngữ nghĩa, nhãn hay quan hệ truy cập.

Ví dụ kém:

```javascript
const target = document.querySelector("#form-fields");

target.innerHTML =
  '<input type="email" placeholder="Email">';
```

Nút input đã được tạo, nhưng chỉ có placeholder. Một form dễ tiếp cận nên có label rõ ràng:

```javascript
target.innerHTML =
  '<label for="email-dk">Email (bắt buộc)</label>' +
  '<input id="email-dk" name="email" type="email" required>';
```

Đây chỉ là minh họa dùng **chuỗi HTML cố định, tin cậy**. Với dữ liệu từ người dùng, vẫn cần chiến lược an toàn.

Các rủi ro khi chèn lặp nhiều fragment:

- Hai input có cùng `id="email-dk"` dẫn đến **ID trùng**.
- `label[for]`, `aria-describedby` hoặc `aria-controls` có thể trỏ sai đối tượng.
- Phần tử đang focus bị thay khiến người dùng bàn phím mất vị trí.
- Nội dung bảng/lists/heading bị chèn ở vị trí không phù hợp với ngữ nghĩa trang.
- Trình đọc màn hình không chắc tự công bố một đoạn mới chỉ vì DOM vừa được thay.

Khi có cập nhật động quan trọng, cần thiết kế thông báo và focus phù hợp; có thể dùng `role="status"`/`aria-live` đúng thời điểm nếu cần, không gắn bừa lên mọi vùng.

## 30. Không nên dùng fragment parsing để xây toàn bộ “trang con” tùy tiện

Một mảnh HTML có thể rất dài, nhưng **nó vẫn được parse trong một ngữ cảnh**.

Ví dụ không nên:

```javascript
document.querySelector("#noi-dung").innerHTML =
  '<!doctype html><html lang="vi">' +
  '<head><title>Bài khác</title></head>' +
  '<body><main><h1>Bài khác</h1></main></body></html>';
```

Nếu mục tiêu là **thay phần thân nội dung** trong một trang đang mở, hãy dùng cấu trúc phù hợp như:

```javascript
document.querySelector("#noi-dung").innerHTML =
  '<article><h2>Bài khác</h2><p>Nội dung bài khác.</p></article>';
```

Nếu mục tiêu là điều hướng đến **tài liệu mới đầy đủ**, dùng liên kết thật:

```html
<a href="/bai-hoc/tiep-theo">
  Đọc bài tiếp theo
</a>
```

Điều hướng mang theo các khía cạnh như URL, lịch sử, metadata tài liệu và lifecycle. Một fragment đơn giản được chèn vào `div` **không tự tạo các khả năng tương đương của một trang độc lập**.

Với ứng dụng điều hướng một trang (*SPA*), quản lý URL, focus, title, trạng thái tải và nội dung là trách nhiệm bổ sung của ứng dụng; fragment parsing chỉ là một cơ chế tạo các nút giao diện.

## 31. Kiểm tra bằng DevTools và JavaScript

Để thấy sự khác biệt, có thể chạy đoạn sau trong Console của trang thử nghiệm:

```javascript
const html = '<p>Xin chào <strong>HTML</strong></p>';

// A. Document parsing:
const full = new DOMParser().parseFromString(
  html,
  "text/html"
);

// B. Fragment parsing vào div:
const div = document.createElement("div");
div.innerHTML = html;

// C. Fragment parsing qua Range:
const range = document.createRange();
range.selectNodeContents(div);
const frag = range.createContextualFragment(html);

console.table({
  fullNodeType: full.nodeType,
  divNodeType: div.nodeType,
  fragNodeType: frag.nodeType,
  fullRoot: full.documentElement.tagName,
  divFirst: div.firstElementChild.tagName,
  fragFirst: frag.firstElementChild.tagName
});
```

Kỳ vọng chính:

| Biểu thức | Kết quả |
| --- | --- |
| `full.nodeType` | `9` (Document). |
| `full.documentElement.tagName` | `"HTML"`. |
| `full.body.firstElementChild.tagName` | `"P"`. |
| `div.nodeType` | `1` (Element). |
| `div.firstElementChild.tagName` | `"P"`. |
| `frag.nodeType` | `11` (DocumentFragment). |
| `frag.firstElementChild.tagName` | `"P"`. |

Với các trường hợp `table`, `select` hoặc `textarea`, hãy tạo ngữ cảnh tương ứng rồi kiểm tra `innerHTML`, `children`, `firstElementChild` và `textContent`.

### Elements khác View Source

- **View Source**: thường cho thấy HTML nguồn của phản hồi.
- **Elements/Inspector**: thường cho thấy **DOM hiện tại** sau parsing và JavaScript.
- **Network**: giúp xem phản hồi thực tế và quá trình tải tài nguyên.
- **Console**: giúp đọc trực tiếp các nút và thuộc tính DOM.

Đừng chỉ dùng `outerHTML` để khẳng định nguồn ban đầu có đúng những thẻ như DOM: trình duyệt có thể đã **bổ sung `tbody`, đóng `p` hoặc sửa cấu trúc**.

## 32. Bảng tổng hợp quyết định chọn API

| Tình huống | Lựa chọn nên cân nhắc | Vì sao |
| --- | --- | --- |
| Hiển thị một câu thông báo thuần văn bản | `element.textContent = text` | Không parse HTML, giữ dữ liệu là text. |
| Tạo input/label từ dữ liệu có cấu trúc | `createElement()`, `setAttribute()`, `append()` | Kiểm soát thuộc tính, quan hệ và giá trị. |
| Chèn đoạn markup **cố định, tin cậy** vào phần tử | `innerHTML` | Ngắn gọn, nhưng thay toàn bộ nút con. |
| Thêm một item vào danh sách đang có | `insertAdjacentHTML("beforeend", html)` với HTML tin cậy hoặc `append()` | Chèn, không thay toàn bộ danh sách. |
| Nhân bản cấu trúc thẻ nhiều lần | `<template>` và `content.cloneNode(true)` | Parse khuôn một lần, clone cây. |
| Cần parse mảnh rồi thao tác trước khi gắn | `Range.createContextualFragment()` | Trả `DocumentFragment`; ngữ cảnh cần được đặt đúng. |
| Cần phân tích một tài liệu HTML tách biệt | `DOMParser.parseFromString(..., "text/html")` | Trả `Document` riêng. |
| Mở trang khác theo URL | `<a href>`/điều hướng | Có navigation và lifecycle tài liệu phù hợp. |
| Nội dung HTML không tin cậy | Chính sách sanitize/Trusted Types và chèn có kiểm soát | Parser không phải bộ lọc bảo mật. |

**Quy tắc ngắn:** Chọn API dựa trên **dữ liệu có phải markup thật không**, bạn cần **Document hay các nút con**, **ngữ cảnh chèn là gì**, và thao tác đó **có thay DOM đang tồn tại hay không**.

## 33. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nghĩ gán `innerHTML` sẽ tạo một `Document` mới. | Nhầm vòng đời và metadata trang. | Nhớ `innerHTML` thay nội dung con bằng fragment parsing. |
| Nghĩ `DOMParser` tự mở URL được truyền vào. | Chỉ parse chuỗi URL như văn bản. | Tải dữ liệu bằng cơ chế mạng riêng nếu cần. |
| Nghĩ mọi fragment parsing đều trả `DocumentFragment`. | Hiểu sai return type của API. | Phân biệt `innerHTML`, `Range` và `template.content`. |
| Chèn `<tr>` trực tiếp vào `<div>`. | DOM không thành hàng bảng hợp lệ. | Dùng `<table>`/`<tbody>` đúng ngữ cảnh. |
| Nghĩ `<tbody>` trong DOM chắc chắn có trong nguồn HTML. | Nhầm parser tự bổ sung với mã tác giả. | So sánh View Source và DOM. |
| Đưa `<strong>` vào `textarea.innerHTML` rồi đòi tạo phần tử. | Bị phân tích thành văn bản trong ngữ cảnh RCDATA. | Dùng `div` cho markup, `textContent` cho mã nguồn. |
| Cố chèn `<!doctype>`/`<html>` vào `div` để tải trang mới. | Không tạo navigation hoặc Document mới. | Điều hướng thật hoặc parse document riêng. |
| Xem `DOMParser` là bộ sanitizer. | Có thể chèn nội dung độc hại trở lại trang. | Sanitize/Trusted Types phù hợp, không tin dữ liệu thô. |
| Nghĩ `innerHTML` an toàn vì script trong chuỗi không chạy. | Event handlers/URL và cơ chế khác vẫn có thể gây rủi ro. | Không chèn HTML không tin cậy. |
| Gán `innerHTML` liên tục trên vùng có input đang nhập. | Mất giá trị, focus và listener trên nút cũ. | Chỉ cập nhật phần cần thay. |
| Dùng `document.createDocumentFragment()` rồi kỳ vọng nó parse chuỗi. | Fragment được tạo rỗng. | Tự tạo nút hoặc dùng parser thích hợp. |
| Nghĩ `cloneNode()` parse HTML thêm một lần. | Sai mô hình chi phí/cấu trúc. | Clone cây đã có; kiểm soát ID và trạng thái. |
| Chèn cùng template có ID cố định nhiều lần. | ID trùng, label/ARIA trỏ sai. | Sinh ID duy nhất cho từng instance. |
| Tin rằng parser tự “sửa thành ý đồ đúng”. | Có thể có DOM khác cấu trúc mong muốn. | Viết HTML hợp lệ và kiểm tra DOM. |
| Nghĩ cập nhật fragment phát sinh lại `DOMContentLoaded`. | Logic khởi tạo chạy sai thời điểm. | Dùng sự kiện/hàm khởi tạo riêng khi thêm nội dung. |
| Tạo toàn bộ nội dung học liệu từ JS sau khi trang mở. | Mất nội dung khi script/mạng lỗi. | Render HTML nền có ý nghĩa, nâng cấp bằng JS. |
| Chỉ kiểm tra HTML source, không xem DOM. | Bỏ qua thẻ tự thêm và cập nhật động. | Kiểm tra bằng Elements, DOM API. |
| Giữ thông báo bằng màu nhưng không có text/label. | Giao diện khó tiếp cận dù parse đúng. | Dùng HTML ngữ nghĩa, nhãn và thông báo rõ ràng. |

## 34. Bài thực hành: document hay fragment?

**Tình huống chung:** Bạn đang xây một trang học HTML có một khu vực ví dụ, một bảng điểm và một form chọn khóa học. Các bài dưới đây là **tình huống độc lập**; mỗi bài chỉ xét đoạn mã cho sẵn, không cộng dồn trạng thái giữa các câu.

**Bài A — Nhận diện thuật toán:** Người dùng điều hướng tới URL trả về một trang có `<!doctype html>`. JavaScript khác gán `div.innerHTML = "<p>Xin chào</p>"`. Trường hợp nào là document parsing, trường hợp nào là fragment parsing?

**Bài B — `DOMParser`:** Dự đoán `nodeType` và những nút `html/head/body` của kết quả:

```javascript
const doc = new DOMParser().parseFromString(
  "<p>Chào HTML</p>",
  "text/html"
);
```

**Bài C — Fragment ở `div`:** Sau khi chạy `div.innerHTML = "<p>A</p>"`, `div` có trở thành `Document` mới không? Nêu giá trị `div.nodeType`.

**Bài D — Ngữ cảnh bảng:** Cho `<table id="bang"></table>`. Khi gán `table.innerHTML = "<tr><td>9</td></tr>"`, vì sao DOM có thể chứa `tbody` dù nguồn không viết? Có nên chèn `<tr>` tương tự vào `<div>` không?

**Bài E — `textarea`:** Cho đoạn:

```javascript
const t = document.createElement("textarea");
t.innerHTML = "<strong>Đậm</strong>";
```

`t.querySelector("strong")` có trả phần tử `strong` không? Giải thích dựa vào parsing context.

**Bài F — API trả fragment:** Viết mã dùng `Range.createContextualFragment()` để parse `"<li>Bài HTML</li>"` trong ngữ cảnh một `<ul>` có sẵn, rồi thêm kết quả vào cuối danh sách.

**Bài G — `template`:** Phân biệt `template.content.cloneNode(true)` với `DOMParser.parseFromString()`: thao tác nào clone DOM đã có, thao tác nào parse chuỗi thành Document?

**Bài H — Tự sửa thẻ:** Nếu chuỗi `"<p>A<p>B"` được gán vào `div.innerHTML`, dự đoán số phần tử `p` trực tiếp. Vì sao không cần parser thất bại chỉ vì thiếu `</p>`?

**Bài I — An toàn:** Một tên người dùng là chuỗi `"<em>Lan</em>"`. Nếu mục tiêu là hiển thị **đúng văn bản người dùng nhập**, dùng `innerHTML` hay `textContent`? Vì sao?

**Bài J — Vòng đời:** Sau khi trang đã phát `DOMContentLoaded`, ứng dụng gán `section.innerHTML = "<p>Ví dụ</p>"`. `DOMContentLoaded` có tự phát lại không? Cần làm gì nếu các nút mới cần handler?

**Bài K — Ngữ nghĩa:** Bạn tạo ba form field từ cùng template có `id="email"` và `for="email"`. Có vấn đề gì? Đề xuất sửa để label vẫn đúng mục tiêu.

**Bài L — Mạng lỗi:** Trang chỉ có `<div id="lesson"></div>`, sau đó script gọi API rồi chèn toàn bộ nội dung bài. Script hoặc API không tải được. Hãy đề xuất cấu trúc HTML nền và vai trò của fragment parsing trong thiết kế cải tiến.

### Đáp án tự đối chiếu

**Bài A:** Điều hướng tải trang HTML là **document parsing** trong ngữ cảnh navigation. Gán `div.innerHTML` là **fragment parsing**, dùng `div` làm context element và thay các nút con.

**Bài B:** `doc.nodeType === 9` vì là `Document`. `doc.documentElement.tagName` là `"HTML"`; parser tạo `head` và `body` thích hợp, dù chuỗi chỉ chứa `<p>`. `<p>` nằm trong `doc.body`.

**Bài C:** Không. `div` vẫn là `Element` với `nodeType === 1`; những nút mới là con của nó, không tự có Document riêng.

**Bài D:** HTML parser trong ngữ cảnh `table` áp dụng quy tắc tạo cây bảng và có thể bổ sung `tbody`. `<tr>` không thuộc ngữ cảnh trực tiếp hợp lệ của `<div>` để tạo hàng bảng như ý; nên chèn vào `table`/`tbody`, ưu tiên cấu trúc tường minh.

**Bài E:** Không. Trong `textarea`, nội dung `<strong>Đậm</strong>` là văn bản theo RCDATA trong ngữ cảnh fragment; không có nút `strong`. Có thể kiểm tra `t.textContent`.

**Bài F:**

```html
<ul id="cac-muc">
  <li>Giới thiệu</li>
</ul>
```

```javascript
const ul = document.querySelector("#cac-muc");
const range = document.createRange();

range.selectNodeContents(ul);

const fragment = range.createContextualFragment(
  "<li>Bài HTML</li>"
);

ul.append(fragment);
```

`range` được đặt trong `ul`, cung cấp ngữ cảnh phù hợp; kết quả là `DocumentFragment` được thêm vào danh sách.

**Bài G:** `template.content.cloneNode(true)` **clone cây DOM đã parse** bên trong template. `DOMParser.parseFromString(html, "text/html")` **parse chuỗi** thành một `Document` mới. Clone không phải một lần document parsing mới.

**Bài H:** Có **hai phần tử `p`** trực tiếp trong `div`. HTML parser có quy tắc tự đóng đoạn khi gặp thẻ mở `<p>` mới; thiếu `</p>` không làm mọi thao tác parse bị từ chối như một lỗi XML nghiêm ngặt.

**Bài I:** Dùng `textContent`. Chuỗi `"<em>Lan</em>"` là **văn bản** cần hiển thị, không phải markup đáng tin cậy. `innerHTML` sẽ parse và tạo phần tử `em` thay vì hiển thị nguyên văn chuỗi.

**Bài J:** Không. `DOMContentLoaded` là sự kiện liên quan tới vòng đời tải tài liệu ban đầu, không được phát lại chỉ do chèn fragment. Nếu các nút mới cần handler, đăng ký chúng qua hàm khởi tạo sau khi chèn, hoặc dùng chiến lược event delegation thích hợp.

**Bài K:** Ba instance cùng `id="email"` tạo **ID trùng**; các label `for="email"` có thể liên kết sai. Cần tạo ID duy nhất cho từng instance (ví dụ `email-1`, `email-2`, `email-3`) và cập nhật `for` tương ứng. Nếu có `aria-describedby` cũng phải cập nhật các ID liên quan.

**Bài L:** Nên đưa tiêu đề, đoạn nội dung chính và liên kết quan trọng vào HTML nguồn/response của máy chủ:

```html
<main>
  <h1>Phân tích HTML</h1>
  <p>Tài liệu đầy đủ tạo Document, fragment dùng ngữ cảnh có sẵn.</p>
  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>Đọc nội dung cơ bản ngay cả khi script không tải.</p>
  </section>
</main>
```

JavaScript có thể **bổ sung** kết quả ví dụ hoặc tương tác bằng fragment parsing khi mạng sẵn sàng, nhưng không nên là nguồn duy nhất của toàn bộ học liệu.

## 35. Checklist trước khi xuất bản

- Bạn có biết mình đang **parse Document mới** hay **parse fragment trong ngữ cảnh**?
- Khi dùng `DOMParser`, bạn có phân biệt document được parse với `document` hiện tại không?
- Khi dùng `innerHTML`, bạn có hiểu nó **thay nút con** chứ không phải chỉ thêm?
- Khi dùng `insertAdjacentHTML()`, bạn đã chọn đúng vị trí và ngữ cảnh?
- Khi dùng `Range.createContextualFragment()`, bạn đã thiết lập range để có context phù hợp?
- Khi dùng `<template>`, bạn có phân biệt **nội dung template đã parse** với **việc clone/chèn vào DOM sống**?
- Những mảnh `tr`, `td`, `option`, `li` có được đặt trong ngữ cảnh HTML có ý nghĩa?
- Bạn có kiểm tra trình duyệt có tự thêm `tbody`, tự đóng `p` hoặc sửa DOM khác nguồn?
- Bạn có nhớ `textarea` và một số phần tử có trạng thái tokenizer đặc biệt?
- Khi không cần HTML, bạn có ưu tiên `textContent`/DOM API thay vì parse chuỗi?
- Khi chèn HTML từ nguồn không tin cậy, bạn có cơ chế sanitize/Trusted Types phù hợp, không giả định parser tự an toàn?
- Nếu vùng chứa có input, button và focus, việc thay `innerHTML` có làm mất trạng thái/listener không?
- Bạn có tránh tạo ID trùng, label/ARIA trỏ nhầm khi chèn lặp một template?
- Bạn có phân biệt vòng đời `DOMContentLoaded`/`load` với các lần cập nhật DOM sau khi trang tải?
- Khi fragment chứa ảnh/tài nguyên, bạn có xét khả năng bắt đầu tải sau khi chèn vào tài liệu?
- Với học liệu chính, nội dung có thể đọc khi CSS, JavaScript hoặc API không tải không?
- Bạn có kiểm tra **DOM thực tế trong DevTools Elements**, thay vì chỉ nhìn View Source?
- Các phần tử sau parse có đúng ngữ nghĩa HTML và tiếp cận được bằng bàn phím/công nghệ hỗ trợ?

## 36. Tài liệu tham khảo chuẩn

Đây là những tài liệu hữu ích để tra thuật toán hoặc API chi tiết. Bài học có đủ khái niệm cơ bản mà không bắt buộc mở các liên kết.

- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenizer, tree construction, insertion modes, document và fragment parsing.
- [MDN — DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString): parse chuỗi thành Document.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): parse và thay nút con trong ngữ cảnh phần tử.
- [MDN — Element.insertAdjacentHTML()](https://developer.mozilla.org/en-US/docs/Web/API/Element/insertAdjacentHTML): chèn markup theo vị trí.
- [MDN — Range.createContextualFragment()](https://developer.mozilla.org/en-US/docs/Web/API/Range/createContextualFragment): tạo DocumentFragment qua contextual parsing.
- [MDN — HTML template element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): template content và clone.
- [MDN — DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment): kiểu nút fragment trong DOM.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): giới hạn điểm chèn HTML trong những môi trường hỗ trợ.

**Ghi nhớ:** **Parse tài liệu đầy đủ** tạo cấu trúc một `Document` với quy tắc `html/head/body` và vòng đời tùy cơ chế gọi; **parse HTML fragment** tạo nút từ chuỗi trong **ngữ cảnh phần tử hoặc range**, không tự khởi tạo trang mới. Cùng một chuỗi có thể cho DOM khác nhau trong `table`, `div` hoặc `textarea`. `DOMParser` trả Document, `Range.createContextualFragment()` trả DocumentFragment, `innerHTML` thay nút con còn `insertAdjacentHTML()` chèn nút tại vị trí chỉ định. Parser có thể sửa markup nhưng không tự bảo đảm **ngữ nghĩa, khả năng tiếp cận hay an toàn**. Hãy chọn đúng ngữ cảnh, kiểm tra DOM thực và giữ HTML nền hữu ích khi mạng hoặc JavaScript gặp lỗi.
