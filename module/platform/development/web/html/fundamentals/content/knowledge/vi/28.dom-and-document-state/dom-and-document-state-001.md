# Document, Element, Text, Comment và quan hệ cha con

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tệp HTML nguồn**, **Document Object Model (DOM)** và cách trang được trình duyệt trình bày.
- Nhận diện bốn loại nút quan trọng: **`Document`, `Element`, `Text`, `Comment`**; phân biệt chúng qua `nodeType`, thuộc tính và hành vi.
- Đọc một cây DOM, xác định **nút cha**, **nút con**, **nút anh em**, tổ tiên và hậu duệ của một nút.
- Hiểu vì sao xuống dòng và khoảng trắng trong HTML có thể tạo **Text node**, trong khi `Element.children` chỉ chứa các phần tử con.
- Sử dụng `parentNode`, `parentElement`, `childNodes`, `children`, `firstChild`, `firstElementChild`, `nextSibling`, `nextElementSibling` và `closest()` đúng mục đích.
- Truy cập các phần tử bằng `getElementById()`, `querySelector()`, `querySelectorAll()` mà không nhầm kết quả truy vấn với một bản sao độc lập của DOM.
- Tạo, cập nhật, di chuyển, thêm và xóa nút bằng các API DOM, không dựng HTML từ chuỗi không đáng tin khi không cần.
- Hiểu trình duyệt có thể **tự hoàn thiện hoặc sửa cấu trúc cây** trong quá trình phân tích HTML; phân biệt phần tử hiện có với phần tử đang tải dở.
- Giải thích ảnh hưởng của thứ tự DOM, ngữ nghĩa HTML và việc thay thế nút tới bàn phím, focus, tên truy cập và khả năng dùng trang khi JavaScript không chạy.
- Kiểm thử bằng DevTools, Console và ví dụ HTML hoàn chỉnh; giải thích được những lỗi thường gặp khi đếm nút, tìm cha/con hay xử lý nội dung người dùng nhập.

## 1. Tại sao cần hiểu cây DOM?

Khi người dùng mở một trang giới thiệu phòng cho thuê, trình duyệt nhận nội dung HTML và xây dựng một mô hình có thể được chương trình đọc, tìm kiếm hoặc thay đổi.

Ví dụ một phần nội dung:

```html
<main>
  <h1>Danh sách phòng</h1>
  <article>
    <h2>Phòng P201</h2>
    <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
  </article>
</main>
```

Từ đó, trình duyệt có thể xây dựng các nút có quan hệ lồng nhau. JavaScript có thể tìm `h2`, đọc nội dung của nó hoặc thêm một `article` mới. Công nghệ hỗ trợ cũng có thể khai thác ngữ nghĩa `main`, `h1`, `article` và `h2` để giúp người dùng điều hướng.

Nhưng một số câu hỏi không thể trả lời chính xác chỉ bằng cách nhìn trang:

- `main` là con của nút nào?
- `h2` nằm trong `article` hay là anh em của nó?
- Dòng chữ “Phòng P201” thuộc một phần tử hay là một nút văn bản riêng?
- Dấu xuống dòng giữa hai thẻ có tính là một nút không?
- Một đoạn chú thích HTML có còn nằm trong cây DOM?
- Khi JavaScript thay đổi nội dung, **mã nguồn đã tải** và **DOM hiện tại** có còn giống nhau không?

Đó là lý do cần học cấu trúc cây và các loại nút.

**Ý chính:** DOM không chỉ là tập hợp các thẻ HTML. DOM là **một cây đối tượng** có nút tài liệu, nút phần tử, nút văn bản, nút chú thích và các loại nút khác, liên kết với nhau theo những quan hệ xác định.

## 2. Từ HTML tới DOM: trình duyệt thực hiện những gì?

Trong một tài liệu HTML thông thường, luồng khái niệm là:

```text
Máy chủ hoặc tệp cục bộ
          │
          ▼
     Các byte HTML
          │  Giải mã ký tự (ví dụ UTF-8)
          ▼
     Bộ phân tích HTML
          │  Xử lý thẻ, văn bản, chú thích và quy tắc HTML
          ▼
         DOM
          │
          ├── JavaScript có thể đọc và thay đổi các nút
          │
          ├── CSS cùng những trạng thái khác ảnh hưởng trình bày
          │
          └── Ngữ nghĩa có thể đóng góp vào cây trợ năng
          │
          ▼
  Giao diện người dùng có thể nhìn và thao tác
```

Phân biệt ba lớp:

| Lớp | Nó chứa gì? | Điều cần nhớ |
| --- | --- | --- |
| **HTML nguồn** | Văn bản gửi từ server hoặc đọc từ tệp. | Là đầu vào của bộ phân tích, không phải luôn là bản chụp chính xác của DOM cuối cùng. |
| **DOM** | Các đối tượng nút và quan hệ cha–con trong bộ nhớ. | Có thể được bộ phân tích tự hoàn thiện và JavaScript thay đổi sau đó. |
| **Giao diện được trình bày** | Kết quả từ DOM, CSS, layout, trạng thái hiển thị và môi trường trình duyệt. | Nội dung có trong DOM chưa chắc đang thấy hoặc có thể nhận focus. |

`document` là đối tượng mà JavaScript trong trang thường dùng làm điểm bắt đầu để tiếp cận DOM hiện tại. Nó không phải chuỗi HTML thô.

```js
console.log(document);
console.log(document.documentElement);
console.log(document.body);
```

Trong một trang HTML đã có cấu trúc thông thường, `document.documentElement` là phần tử `html`, còn `document.body` là phần tử `body`.

**Đừng suy luận rằng mọi nội dung của trang đã được tạo xong ở bất kỳ thời điểm nào script chạy.** Khi bộ phân tích còn xử lý HTML, một số phần tử nằm phía sau script trong mã nguồn có thể chưa xuất hiện.

## 3. Cây DOM và bốn loại nút trung tâm

Xét tài liệu ngắn:

```html
<!doctype html>
<html lang="vi">
  <head>
    <title>Phòng P201</title>
  </head>
  <body>
    <!-- Thông tin phòng minh họa -->
    <main>
      <h1>Phòng P201</h1>
      <p>Giá thuê: <strong>5.000.000 đồng</strong>/tháng.</p>
    </main>
  </body>
</html>
```

Một **sơ đồ giản lược** của DOM:

```text
Document
├── DocumentType: html
└── Element: html
    ├── Element: head
    │   └── Element: title
    │       └── Text: "Phòng P201"
    └── Element: body
        ├── Comment: " Thông tin phòng minh họa "
        └── Element: main
            ├── Element: h1
            │   └── Text: "Phòng P201"
            └── Element: p
                ├── Text: "Giá thuê: "
                ├── Element: strong
                │   └── Text: "5.000.000 đồng"
                └── Text: "/tháng."
```

**Sơ đồ đã cố ý lược bỏ các Text node chỉ chứa khoảng trắng/xuống dòng** để dễ nhìn. Trong DOM thực, cách xuống dòng/thụt lề của ví dụ có thể tạo thêm nhiều Text node. Đừng dùng sơ đồ giản lược để kết luận rằng `body.childNodes.length` chắc chắn bằng 2.

Các loại nút:

| Loại nút | Đại diện cho | Giá trị `nodeType` | Ví dụ |
| --- | --- | ---: | --- |
| **Document** | Toàn bộ tài liệu DOM của trang. | `9` | `document` |
| **Element** | Một phần tử trong cây. | `1` | `<main>`, `<p>`, `<strong>` |
| **Text** | Nội dung ký tự trong tài liệu. | `3` | `Phòng P201`, `Giá thuê: ` |
| **Comment** | Nội dung chú thích HTML. | `8` | `<!-- Thông tin phòng minh họa -->` |

Ngoài bốn loại chính, ví dụ còn có **DocumentType**, loại nút `10`, được tạo từ `<!doctype html>`. Điều này cho thấy mọi nút trong DOM không nhất thiết thuộc một trong bốn loại đang học.

Trong JavaScript, các hằng tương ứng có sẵn:

```js
console.log(Node.ELEMENT_NODE);  // 1
console.log(Node.TEXT_NODE);     // 3
console.log(Node.COMMENT_NODE);  // 8
console.log(Node.DOCUMENT_NODE); // 9

console.log(document.nodeType === Node.DOCUMENT_NODE);
```

Các hằng trên giúp mã tự giải thích hơn so với việc dùng những con số “bí ẩn” mà không ghi chú.

### Nút là đối tượng, còn thẻ HTML là cú pháp nguồn

Một thẻ mở `<p>` trong HTML nguồn là **ký hiệu cú pháp**. Bộ phân tích dùng nó để tạo một đối tượng `Element`. Phần chữ trong `p` là **Text node**, không phải thuộc tính `value` của thẻ `p`.

Ví dụ:

```html
<p id="loi-chao">Xin chào</p>
```

Cách nghĩ đúng:

```text
Element: p (id = "loi-chao")
└── Text: "Xin chào"
```

Thuộc tính `id` là thông tin của **Element**, không phải một nút con xuất hiện trong `p.childNodes`.

## 4. `Document`: điểm gốc truy cập cây

Đối tượng `Document` đại diện cho tài liệu và cung cấp các cách tìm, tạo và quan sát nút.

```js
console.log(document.nodeType);            // 9
console.log(document.documentElement);     // <html> trong tài liệu HTML
console.log(document.head);                // <head> nếu hiện có
console.log(document.body);                // <body> nếu hiện có
console.log(document.doctype);             // <!doctype html> nếu có
```

Quan hệ quan trọng:

```text
Document
    │
    └── Element: html  ← document.documentElement
             │
             ├── Element: head ← document.head
             │
             └── Element: body ← document.body
```

**Document không phải chính phần tử `html`.**

```js
const html = document.documentElement;

console.log(html.parentNode === document); // true trong trang HTML thông thường
console.log(html.parentElement);           // null
console.log(document.parentNode);          // null trong tài liệu độc lập
```

Giải thích:

- `html.parentNode` là nút `Document`.
- `html.parentElement` là `null` vì cha của `html` **không phải Element**.
- `document.parentNode` là `null` vì `Document` là nút gốc trong cây của nó.

Đừng nhầm `document.documentElement` với **phần tử đầu tiên bên trong `body`**. Cái đầu là `html`, còn phần tử đầu tiên trong body có thể là header, main, script hoặc một phần tử khác tùy tài liệu.

### Đối tượng `Document` tạo các loại nút

```js
const div = document.createElement('div');          // Element
const text = document.createTextNode('Xin chào');   // Text
const note = document.createComment('ghi chú');     // Comment

console.log(div.nodeType);  // 1
console.log(text.nodeType); // 3
console.log(note.nodeType); // 8
```

Ở thời điểm vừa tạo, các nút này thường **chưa nằm trong trang**. Chúng có thể tồn tại trong bộ nhớ mà không có một nút cha trong cây hiện tại.

```js
console.log(div.parentNode); // null trước khi được chèn
console.log(div.isConnected); // false khi chưa kết nối tới document
```

`ownerDocument` cho biết một nút thuộc **tài liệu nào**, không đồng nghĩa nút đó đang được gắn vào cây hiển thị:

```js
console.log(div.ownerDocument === document); // true
console.log(div.isConnected);                 // false
```

Điểm này hữu ích khi tạo nội dung trước, kiểm tra dữ liệu, rồi mới gắn nội dung vào vị trí phù hợp.

## 5. `Element`: phần tử và quan hệ lồng nhau

`Element` đại diện cho các phần tử HTML, ví dụ `main`, `article`, `h2`, `p` và `a`.

```html
<article id="phong-p201" class="the-phong">
  <h2>Phòng P201</h2>
  <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
  <a href="/phong/P201">Xem chi tiết phòng P201</a>
</article>
```

Ví dụ truy vấn:

```js
const card = document.getElementById('phong-p201');

console.log(card.tagName);         // "ARTICLE" với HTML element trong tài liệu HTML
console.log(card.id);              // "phong-p201"
console.log(card.className);       // "the-phong"
console.log(card.getAttribute('id')); // "phong-p201"
```

**Thuộc tính và nút con là hai loại thông tin khác nhau.**

```text
Element: article
  attributes:
    id="phong-p201"
    class="the-phong"

  child Elements:
    h2
    p
    a

  child Text nodes:
    có thể có Text chứa xuống dòng và khoảng trắng
    xen giữa các phần tử do cách viết HTML
```

`card.attributes` là một tập thuộc tính; nó **không** tương đương `card.childNodes`. Trong mô hình DOM hiện đại, đối tượng thuộc tính (`Attr`) không phải một nút con của phần tử theo quan hệ parent/child mà chúng ta đang duyệt.

### Quan hệ DOM không nhất thiết trùng bố cục CSS

Nếu CSS sắp các thẻ phòng thành lưới, đó là cách trình bày. `article` vẫn là nút con của phần tử chứa danh sách trong DOM. CSS không biến một phần tử thành cha của phần tử khác chỉ vì nó nằm phía trên hoặc bao phủ trên màn hình.

Hãy chọn cấu trúc HTML theo **ý nghĩa nội dung và thứ tự đọc**, rồi mới dùng CSS để trang trí.

## 6. `Text`: văn bản là nút thật, kể cả khoảng trắng

Xem ví dụ một dòng:

```html
<p id="vi-du-text">Giá: <strong>5 triệu</strong> đồng.</p>
```

Sơ đồ:

```text
Element p
├── Text "Giá: "
├── Element strong
│   └── Text "5 triệu"
└── Text " đồng."
```

Khi dùng `p.textContent`, ta thấy văn bản của toàn bộ phần tử và hậu duệ:

```js
const p = document.getElementById('vi-du-text');

console.log(p.textContent);
// "Giá: 5 triệu đồng."
```

Nhưng `p.firstChild` là **Text node** mang phần `"Giá: "`, không phải `strong`.

```js
console.log(p.firstChild.nodeType === Node.TEXT_NODE); // true
console.log(p.firstElementChild.tagName);             // "STRONG"
```

`Text` có thuộc tính như `data` và `nodeValue`:

```js
const firstText = p.firstChild;

console.log(firstText.data);       // "Giá: "
console.log(firstText.nodeValue);  // "Giá: "
```

### Khoảng trắng giữa hai thẻ có thể tạo Text node

Ví dụ:

```html
<ul id="ds-phong">
  <li>Phòng P201</li>
  <li>Phòng P202</li>
</ul>
```

Các ký tự xuống dòng và thụt lề giữa `ul` và `li` là **dữ liệu văn bản trong HTML nguồn**. Bộ phân tích thường tạo các Text node chứa khoảng trắng đó:

```text
Element ul
├── Text "\n  "
├── Element li
├── Text "\n  "
├── Element li
└── Text "\n"
```

Sơ đồ này mô tả cách phân tích thông thường của đoạn mã trên; nó không phải cam kết mọi tài liệu hoặc mọi cách sinh HTML đều có chính xác cùng số nút trắng.

Vì vậy:

```js
const ul = document.getElementById('ds-phong');

console.log(ul.firstElementChild.tagName); // "LI"
console.log(ul.children.length);           // 2
// ul.childNodes có thể nhiều hơn 2 vì có Text node khoảng trắng.
```

**Lỗi thường gặp:** dùng `firstChild` rồi gọi `.tagName` hoặc `.classList` mà không kiểm tra loại nút. Nếu `firstChild` là Text node, các API riêng của Element không tồn tại trên nó.

### `Text` không tự động tương đương một “dòng” thị giác

CSS có thể gộp khoảng trắng khi trình bày, ngắt dòng văn bản ở nhiều vị trí hoặc ẩn nội dung. Nhưng sự tồn tại và giá trị của Text node trong DOM không được xác định chỉ bằng hình dạng văn bản trên màn hình.

Ví dụ `"5   triệu"` có thể được hiển thị với khoảng trắng gộp lại trong một số chế độ CSS, trong khi chuỗi `textContent` vẫn chứa ký tự gốc.

### Tham chiếu ký tự HTML trở thành ký tự văn bản

```html
<p id="ky-tu">Giá &amp; chi phí khác</p>
```

Trong Text node, đoạn `&amp;` từ HTML nguồn đã được diễn giải thành ký tự `&`.

```js
console.log(document.getElementById('ky-tu').textContent);
// "Giá & chi phí khác"
```

DOM không phải một bản sao nguyên văn của từng ký tự cú pháp HTML nguồn.

## 7. `Comment`: có trong DOM nhưng không phải thông tin hiển thị

Một chú thích HTML:

```html
<section id="thong-tin-phong">
  <!-- Ghi chú nội bộ về cách trình bày, không chứa bí mật -->
  <h2>Thông tin phòng</h2>
  <p>Vui lòng kiểm tra điều khoản trước khi đặt cọc.</p>
</section>
```

Chú thích tạo nút loại `Comment`:

```js
const section = document.getElementById('thong-tin-phong');

for (const node of section.childNodes) {
  if (node.nodeType === Node.COMMENT_NODE) {
    console.log(node.data);
  }
}
```

Các đặc điểm:

- Comment **có thể tồn tại trong DOM** và được xem trong DevTools hoặc bằng API.
- Comment **không được trình bày như một đoạn văn thông thường** trên trang.
- Comment có thể xen giữa các Element và Text trong `childNodes`.
- `children` **không** liệt kê Comment, vì nó chỉ trả về Element con.

### Comment không phải nơi lưu bí mật

**Không đặt mật khẩu, token riêng tư, khóa API hoặc dữ liệu cá nhân nhạy cảm trong `<!-- ... -->`.** Nội dung comment vẫn nằm trong tài liệu người dùng tải xuống và có thể bị đọc qua nguồn trang/DevTools. Comment không phải cơ chế phân quyền hoặc bảo mật.

Nếu cần mô tả điều khoản thuê hoặc hướng dẫn bắt buộc, hãy đặt trong **văn bản HTML thực**, không giấu chúng trong Comment với hy vọng một script sẽ chuyển thành nội dung hiển thị về sau.

### Dùng `createComment()` khi thật sự cần

```js
const note = document.createComment('Điểm mốc cho nội dung tạo động');
const host = document.getElementById('thong-tin-phong');

host.append(note);
```

Đoạn mã tạo một Comment node và chèn nó vào cuối `section`. Nó **không tạo văn bản mà người dùng nhìn thấy**. Việc có thể tạo Comment bằng JavaScript không có nghĩa đây là cách thích hợp để đưa thông tin nghiệp vụ đến người dùng.

## 8. Quan hệ cha, con, anh em và hậu duệ

Một cây DOM dùng quan hệ **cha–con trực tiếp**. Nút nằm trong một nút khác có thể là **hậu duệ** dù không phải con trực tiếp.

Xét cấu trúc đơn giản:

```html
<main id="noi-dung">
  <section id="danh-sach">
    <h2>Phòng nổi bật</h2>
    <article id="p201">
      <h3>Phòng P201</h3>
      <p>Giá minh họa: 5 triệu đồng/tháng.</p>
    </article>
    <article id="p202">
      <h3>Phòng P202</h3>
      <p>Giá minh họa: 6 triệu đồng/tháng.</p>
    </article>
  </section>
</main>
```

Sơ đồ **chỉ hiện Element**:

```text
main#noi-dung
└── section#danh-sach
    ├── h2
    ├── article#p201
    │   ├── h3
    │   └── p
    └── article#p202
        ├── h3
        └── p
```

Từ sơ đồ:

- `section#danh-sach` là **cha trực tiếp** của `h2`, `article#p201` và `article#p202`.
- Hai `article` là **anh em** (*siblings*), vì cùng có một cha.
- `main#noi-dung` là **tổ tiên** (*ancestor*) của `h3` bên trong phòng P201, nhưng **không phải cha trực tiếp** của `h3`.
- `h3` phòng P201 là **hậu duệ** (*descendant*) của `section#danh-sach`.
- `h3` phòng P201 và `h3` phòng P202 **không** là anh em trực tiếp: chúng có hai cha `article` khác nhau.
- Text bên trong từng `h3` là **con trực tiếp của `h3`**.

Trong cây DOM, mỗi nút thông thường có nhiều nhất **một cha** tại một thời điểm. Khi di chuyển nút sang nơi khác, cha của nó thay đổi; nút không cùng lúc có hai cha trong hai vị trí của một cây.

### Bảng API quan hệ

| API | Trả về gì? | Có tính Text/Comment không? |
| --- | --- | --- |
| `node.parentNode` | Nút cha, có thể là Document/Element/loại container khác, hoặc `null`. | Có thể trả về cha không phải Element. |
| `node.parentElement` | **Element** cha, hoặc `null`. | Không trả về Document. |
| `node.childNodes` | `NodeList` gồm **tất cả loại nút con trực tiếp**. | **Có** Text/Comment. |
| `element.children` | `HTMLCollection` gồm **các Element con trực tiếp**. | **Không**. |
| `node.firstChild` / `lastChild` | Nút con đầu/cuối, có thể là Text/Comment. | **Có**. |
| `element.firstElementChild` / `lastElementChild` | Phần tử con đầu/cuối. | **Không**. |
| `node.nextSibling` / `previousSibling` | Nút anh em kế tiếp/trước đó, mọi loại nút. | **Có**. |
| `element.nextElementSibling` / `previousElementSibling` | **Element** anh em kế tiếp/trước đó. | **Không**. |
| `element.childElementCount` | Số Element con trực tiếp. | **Không**. |
| `element.closest(selector)` | Element phù hợp gần nhất trong chính nó hoặc chuỗi **tổ tiên Element**. | Không trả về Text/Comment; không tìm trong hậu duệ. |

`firstElementChild` chỉ có trên những đối tượng phù hợp như `Element`/`Document`, còn `firstChild` là API của `Node`. Hãy chọn theo loại đối tượng và loại kết quả mong muốn.

## 9. Duyệt cha–con bằng JavaScript

Dựa trên HTML ở mục 8:

```js
const card201 = document.getElementById('p201');
const card202 = document.getElementById('p202');
const listSection = document.getElementById('danh-sach');

console.log(card201.parentElement === listSection); // true
console.log(card201.parentNode === listSection);    // true

console.log(card201.nextElementSibling === card202); // true
console.log(card202.previousElementSibling === card201); // true

console.log(listSection.firstElementChild.tagName); // "H2"
console.log(listSection.children.length);           // 3
console.log(listSection.childElementCount);         // 3
```

Giải thích:

- `parentElement` phù hợp vì cha là một `section`, tức Element.
- `nextElementSibling` bỏ qua Text node xuống dòng giữa hai `article`.
- `children.length` là 3 vì `section` có đúng ba Element con: `h2`, `article#p201` và `article#p202`.
- `childNodes.length` có thể lớn hơn 3 tùy khoảng trắng trong HTML.

### Tìm tổ tiên theo bộ chọn

Khi có một nút liên kết nằm trong thẻ phòng:

```html
<article class="the-phong" data-room-id="P201">
  <h2>Phòng P201</h2>
  <p><a class="xem-chi-tiet" href="/phong/P201">Xem phòng P201</a></p>
</article>
```

Có thể tìm `article` chứa liên kết:

```js
const link = document.querySelector('.xem-chi-tiet');
const article = link.closest('article.the-phong');

console.log(article.dataset.roomId); // "P201"
```

`closest()` **không tìm xuống dưới** như `querySelector()`. Nó kiểm tra chính Element đó rồi đi dần lên chuỗi các Element tổ tiên.

### Kiểm tra quan hệ hậu duệ

```js
const main = document.getElementById('noi-dung');
const card = document.getElementById('p201');

console.log(main.contains(card)); // true
console.log(card.contains(main)); // false
```

`contains()` kiểm tra quan hệ chứa trong cây. Hãy lưu ý một nút thường được xem là **chứa chính nó** theo API này; nếu muốn kiểm tra **hậu duệ thực sự** mà không cho phép trùng nút, kiểm tra bổ sung `main !== card`.

### Trường hợp có thể trả `null`

```js
const maybeCard = document.getElementById('khong-ton-tai');

console.log(maybeCard); // null
```

Nếu ngay sau đó viết `maybeCard.parentElement`, script sẽ lỗi vì `null` không có thuộc tính đó. Khi mã phải làm việc với phần tử có thể chưa xuất hiện, hãy kiểm tra trước:

```js
const maybeCard = document.getElementById('khong-ton-tai');

if (maybeCard) {
  console.log(maybeCard.parentElement);
}
```

Đừng sửa lỗi bằng cách tự thêm `id` giả chỉ để selector trả về thứ gì đó. Hãy xác định phần tử có nên tồn tại, đang ở thời điểm tải nào và selector có đúng không.

## 10. `childNodes` và `children`: chọn đúng khi đếm

Cùng một HTML có thể cho hai kết quả rất khác nếu ta đếm tất cả nút hay chỉ các phần tử.

```html
<div id="hop">
  Chào bạn,
  <strong>người thuê phòng</strong>
  <!-- ghi chú về bố cục -->
  <span>!</span>
</div>
```

Đoạn này chứa:

- Một Text node có chữ `Chào bạn,` cùng khoảng trắng.
- Một Element `strong` có Text node riêng bên trong.
- Một Comment node.
- Một Element `span` có Text node `!` bên trong.
- Những Text node chứa xuống dòng/khoảng trắng ở giữa các phần tử.

```js
const box = document.getElementById('hop');

console.log(box.children.length);          // 2: strong và span
console.log(box.childElementCount);        // 2

for (const node of box.childNodes) {
  console.log(node.nodeType, node.nodeName, node.nodeValue);
}
```

Trong vòng lặp, bạn sẽ thấy cả nút văn bản lẫn chú thích và phần tử. `nodeValue` của `Element` thường là `null`, còn của `Text` và `Comment` là nội dung ký tự của chúng.

### Khi muốn lấy danh sách thẻ phòng

Đúng:

```js
const danhSach = document.getElementById('ds-phong');

for (const li of danhSach.children) {
  console.log(li.textContent.trim());
}
```

Rủi ro:

```js
// Có thể gặp cả Text node khoảng trắng.
for (const item of danhSach.childNodes) {
  console.log(item.classList);
}
```

`classList` là API của Element, không phải của Text. Nếu cần duyệt mọi nút vì xử lý văn bản/chú thích, hãy kiểm tra `nodeType` trước khi sử dụng API loại nút cụ thể.

### Vòng lặp dùng `nodeType`

```js
for (const node of danhSach.childNodes) {
  switch (node.nodeType) {
    case Node.ELEMENT_NODE:
      console.log('Element:', node.tagName);
      break;

    case Node.TEXT_NODE:
      if (node.textContent.trim()) {
        console.log('Text:', node.textContent);
      }
      break;

    case Node.COMMENT_NODE:
      console.log('Comment:', node.data);
      break;

    default:
      console.log('Loại khác:', node.nodeType);
  }
}
```

Việc bỏ qua Text chỉ chứa khoảng trắng trong ví dụ là **lựa chọn khi in log**, không có nghĩa những nút đó không tồn tại trong DOM.

## 11. Tìm phần tử: từ `Document` tới `Element`

Một số API phổ biến:

| API | Nơi gọi | Tìm gì? |
| --- | --- | --- |
| `document.getElementById(id)` | Document | Element có ID tương ứng, hoặc `null`. |
| `document.querySelector(selector)` | Document | Element đầu tiên phù hợp CSS selector, hoặc `null`. |
| `element.querySelector(selector)` | Element | Element hậu duệ đầu tiên phù hợp selector trong phạm vi truy vấn. |
| `document.querySelectorAll(selector)` | Document | `NodeList` tĩnh gồm các Element phù hợp tại thời điểm gọi. |
| `element.querySelectorAll(selector)` | Element | `NodeList` tĩnh gồm các Element hậu duệ phù hợp tại thời điểm gọi. |

Ví dụ:

```html
<main>
  <section id="phong-noi-bat">
    <h2>Phòng nổi bật</h2>
    <article class="the-phong"><h3>Phòng P201</h3></article>
    <article class="the-phong"><h3>Phòng P202</h3></article>
  </section>
</main>
```

```js
const section = document.getElementById('phong-noi-bat');
const firstCard = section.querySelector('.the-phong');
const allCards = section.querySelectorAll('.the-phong');

console.log(firstCard.querySelector('h3').textContent); // "Phòng P201"
console.log(allCards.length); // 2 khi chỉ có hai thẻ phòng
```

`querySelectorAll()` trả về **danh sách các tham chiếu tới Element**, không sao chép những Element đó. Nếu bạn thay `allCards[0].textContent`, DOM thật đổi. Tuy nhiên, danh sách `allCards` tự nó là **tĩnh**: thêm một Element mới sau đó không tự làm `allCards.length` tăng.

### Truy vấn là thao tác tìm, không phải tạo phần tử

```js
const missing = document.querySelector('#phong-khong-co');

console.log(missing); // null
```

Truy vấn không sinh ra nút mới. Khi cần tạo nút, dùng `document.createElement()` hoặc một phương thức tạo nút khác.

### ID nên duy nhất

`getElementById()` giả định bạn muốn định danh một phần tử cụ thể. Nếu lặp lại cùng `id` trên nhiều thẻ phòng, việc tìm nút dễ sai và các quan hệ `label for`, `aria-labelledby` hoặc fragment URL cũng có thể bị ảnh hưởng.

Một danh sách nhiều phòng nên dùng `class="the-phong"` cho các thẻ cùng loại; sử dụng ID riêng khi cần mục tiêu định vị duy nhất.

## 12. Tạo một nút `Element` và một nút `Text`

Giả sử ứng dụng muốn hiển thị thêm thẻ phòng sau khi nhận dữ liệu hợp lệ.

Một cách xây dựng trực tiếp:

```js
const article = document.createElement('article');
article.className = 'the-phong';

const heading = document.createElement('h2');
heading.textContent = 'Phòng P203';

const price = document.createElement('p');
price.textContent = 'Giá tham khảo: 6.500.000 đồng/tháng.';

article.append(heading, price);

// Đến đây article có con nhưng vẫn có thể chưa nằm trong trang.
console.log(article.parentNode); // null
```

Cây con vừa tạo:

```text
article.the-phong
├── h2
│   └── Text "Phòng P203"
└── p
    └── Text "Giá tham khảo: 6.500.000 đồng/tháng."
```

Khi có phần tử chứa:

```html
<div id="danh-sach-phong"></div>
```

Ta gắn vào cây DOM:

```js
const container = document.getElementById('danh-sach-phong');

container.append(article);

console.log(article.parentNode === container); // true
console.log(article.isConnected);               // true nếu container trong document
```

`append()` có thể nhận **Node** hoặc chuỗi văn bản. `appendChild()` là API khác: nó nhận **một Node**, chèn node đó ở cuối danh sách con và trả về Node vừa chèn. Cả hai đều thay đổi cấu trúc cây.

```js
const message = document.createTextNode('Đây là nút văn bản.');

const p = document.createElement('p');
p.appendChild(message);

console.log(p.firstChild === message); // true
```

### Dùng `createTextNode()` khi cần kiểm soát chính xác

```js
const span = document.createElement('span');
span.append(document.createTextNode('Giá tham khảo: '));

const strong = document.createElement('strong');
strong.textContent = '5.000.000 đồng';

span.append(strong, document.createTextNode('/tháng'));
```

Kết quả có Text node trước và sau `strong`, giống cách phân tích HTML có văn bản bao quanh thẻ nội tuyến.

Đây là một ví dụ hữu ích để hiểu quan hệ **Text là con của Element**, không phải Element bị biến thành văn bản.

## 13. Thêm, di chuyển, thay và xóa nút: điều gì xảy ra với cha?

Một nút không thể có hai vị trí trong cùng một cây tại cùng một thời điểm.

Giả sử có hai vùng:

```html
<div id="danh-sach-a"></div>
<div id="danh-sach-b"></div>
```

```js
const a = document.getElementById('danh-sach-a');
const b = document.getElementById('danh-sach-b');

const card = document.createElement('article');
card.textContent = 'Phòng P201';

a.append(card);
console.log(card.parentElement === a); // true

b.append(card);
console.log(card.parentElement === b); // true
console.log(a.children.length);        // 0
```

Chèn **cùng một Node** vào `b` sẽ **di chuyển** nó khỏi `a`; không tạo một bản sao. Nếu cần nhân bản cấu trúc, có `cloneNode()`:

```js
const copy = card.cloneNode(true); // true: sao chép cả hậu duệ
a.append(copy);

console.log(copy !== card); // true
```

Nhưng sao chép DOM **không tự sao chép mọi trạng thái JavaScript hay listener đã gắn bằng `addEventListener()`**. Đồng thời, nếu phần tử gốc có `id`, clone có thể tạo **ID trùng** khi đưa vào cùng tài liệu. Cần quản lý ID, dữ liệu và hành vi cho nút mới.

### Xóa nút

```js
const card = document.getElementById('p201');

if (card) {
  card.remove();
}
```

Sau `remove()`, nút không còn ở vị trí trước đó, nhưng nếu biến JavaScript vẫn tham chiếu tới nó, đối tượng đó chưa đột nhiên biến thành `null`.

```js
const card = document.getElementById('p201');

if (card) {
  card.remove();

  console.log(card.parentNode); // null khi đã tách khỏi cây
  console.log(card.isConnected); // false trong ngữ cảnh này
}
```

Khi xóa một phần tử đang chứa focus, phải nghĩ đến **vị trí focus tiếp theo**. Đừng xóa đột ngột nút đang được người dùng bàn phím thao tác mà không có đường phục hồi rõ ràng.

### Đặt một nút vào vị trí cụ thể

Một số phương thức:

```js
const list = document.getElementById('ds-phong');
const first = list.firstElementChild;

const newItem = document.createElement('li');
newItem.textContent = 'Phòng P200';

list.insertBefore(newItem, first); // chèn trước phần tử đầu
```

`insertBefore()` nhận nút cần chèn và nút làm điểm tham chiếu. Phương thức hoạt động trên quan hệ **con trực tiếp** của phần tử chứa; không thể truyền một nút ở cây con khác làm điểm tham chiếu không thuộc cha này.

Một nguyên tắc hữu ích: khi cập nhật DOM, hãy xác định chính xác **nút cha**, **vị trí chèn**, **thứ tự đọc** và **hành vi focus** trước khi viết code.

## 14. `textContent`, `innerHTML` và `value` không giống nhau

Ba thuộc tính thường bị nhầm khi cập nhật nội dung.

### `textContent`: nội dung văn bản của một nút

```html
<p id="thong-bao">Chưa có thông báo.</p>
```

```js
const message = document.getElementById('thong-bao');
message.textContent = 'Phòng P201 đang được cập nhật.';
```

Khi đặt `textContent` lên một Element, các nút con hiện tại của nó bị thay bằng nội dung văn bản mới (nếu chuỗi không rỗng). Điều này **khác** với việc sửa chỉ một Text node cụ thể.

Ví dụ:

```html
<p id="gia">Giá: <strong>5.000.000 đồng</strong>/tháng</p>
```

```js
const p = document.getElementById('gia');

p.textContent = 'Giá đã cập nhật';
```

Sau thao tác, `strong` cũ không còn là nút con của `p`. Nếu muốn giữ markup `strong`, nên giữ tham chiếu tới `strong` và đổi riêng nội dung của nó:

```js
const priceText = p.querySelector('strong');

if (priceText) {
  priceText.textContent = '5.500.000 đồng';
}
```

### `innerHTML`: phân tích chuỗi thành cấu trúc HTML

```js
const message = document.getElementById('thong-bao');

// Không nên ghép dữ liệu không đáng tin vào HTML.
const userInput = '<img src=x onerror=alert(1)>';
message.innerHTML = userInput;
```

`innerHTML` phân tích nội dung như HTML và có thể tạo các phần tử mới, không chỉ hiển thị chuỗi ký tự. Dùng chuỗi do người dùng/nguồn ngoài cung cấp trực tiếp có thể mở ra nguy cơ **cross-site scripting (XSS)**.

Nếu mục đích là hiển thị văn bản người dùng nhập:

```js
const message = document.getElementById('thong-bao');
const userInput = '<p>Nội dung do người dùng nhập</p>';

message.textContent = userInput;
// Trên trang sẽ hiện các dấu < và > như văn bản,
// không tạo một phần tử p mới.
```

Không nên dùng `innerHTML` để giải quyết một thao tác chỉ cần thay Text node.

### `value`: giá trị của điều khiển nhập

```html
<label for="tim-phong">Từ khóa tìm phòng</label>
<input id="tim-phong" name="q" type="search" value="quận 3">
```

```js
const input = document.getElementById('tim-phong');

console.log(input.value); // giá trị nhập hiện tại
```

`input.value` là trạng thái của điều khiển biểu mẫu. `input.textContent` không phải cách đọc nội dung người dùng đang gõ vào một input. Đối với `textarea`, thuộc tính `value` cũng biểu diễn giá trị đang nhập; nội dung văn bản ban đầu và trạng thái hiện tại có thể khác nhau.

| Mục tiêu | API thường phù hợp |
| --- | --- |
| Đọc văn bản của Element và hậu duệ | `element.textContent` |
| Hiển thị một chuỗi không tin cậy như văn bản | `element.textContent = ...` |
| Đọc giá trị hiện tại trong ô nhập | `input.value` |
| Tạo cấu trúc Element mới | `document.createElement()` + `append()` |
| Tạo một Text node riêng | `document.createTextNode()` |
| Chèn HTML được kiểm soát và xử lý theo chính sách an toàn | Chỉ cân nhắc `innerHTML` khi thật sự cần và có chiến lược phòng XSS phù hợp. |

## 15. DOM có thể khác với mã HTML được viết ban đầu

Không phải mọi cây DOM đều được xây dựng bằng cách chuyển mỗi thẻ mở/đóng trong nguồn thành một nút theo đúng vị trí người viết tưởng tượng.

Bộ phân tích HTML có những quy tắc **tự hoàn thiện và sửa cấu trúc** để tạo cây hợp lệ hơn từ một số chuỗi thẻ.

### Ví dụ bộ phân tích tạo phần tử ngầm định

Tài liệu ngắn:

```html
<!doctype html>
<title>Ví dụ</title>
<p>Xin chào</p>
```

Trong ngữ cảnh HTML, trình duyệt có thể tạo cấu trúc `html`, `head` và `body` dù nguồn không viết tường minh các thẻ mở tương ứng.

Điều này không có nghĩa bạn nên cố ý bỏ cấu trúc HTML để “trình duyệt tự đoán”: một tài liệu rõ ràng, có `<!doctype html>`, `html lang`, `head` và `body` dễ bảo trì và kiểm tra hơn.

### Ví dụ `tbody` có thể được chèn tự động

```html
<table id="bang-chi-phi">
  <tr>
    <td>Tiền thuê</td>
    <td>5.000.000 đồng</td>
  </tr>
</table>
```

Trong HTML được phân tích bình thường, trình duyệt có thể tạo phần tử `tbody` ngầm định:

```text
table#bang-chi-phi
└── tbody
    └── tr
        ├── td
        └── td
```

Vì vậy, không nên giả định `table.firstElementChild` là `tr`. Khi muốn tạo bảng dữ liệu rõ ràng, viết `thead`/`tbody` và `th`/`caption` thích hợp theo ngữ nghĩa.

### Ví dụ thẻ đóng ngầm định

```html
<p>Đoạn thứ nhất
<p>Đoạn thứ hai
```

Bộ phân tích HTML có quy tắc tự đóng một số phần tử trong các tình huống nhất định; kết quả thường là **hai Element `p` riêng**, không phải phần tử `p` thứ hai lồng trong phần tử đầu tiên.

Để tránh cách hiểu mơ hồ, hãy viết đầy đủ:

```html
<p>Đoạn thứ nhất</p>
<p>Đoạn thứ hai</p>
```

### Chú ý với nội dung bảng sai vị trí

Nội dung bị đặt sai trong cấu trúc bảng có thể chịu quy tắc xử lý riêng của parser, khiến DOM được xây dựng ở vị trí khác mong đợi. Không nên suy luận chỉ từ cách thụt lề mã nguồn; hãy kiểm tra cây DOM trong DevTools.

**Kết luận:** `View Page Source` cho biết mã HTML tải về; `Elements` trong DevTools cho biết **DOM hiện tại** mà trình duyệt đã xây dựng và có thể đã được JavaScript chỉnh sửa. Hai thứ có thể khác nhau.

## 16. DOM được xây dựng theo thời gian

Khi HTML đang được tải và phân tích, DOM có thể còn chưa chứa những phần tử nằm sau vị trí script đang chạy.

Ví dụ dễ lỗi:

```html
<head>
  <script>
    // Khi script này chạy, body có thể chưa được phân tích.
    const button = document.getElementById('nut-loc');
    console.log(button); // có thể là null
  </script>
</head>

<body>
  <button id="nut-loc" type="button">Lọc phòng</button>
</body>
```

Một cách đơn giản là đặt script **sau những phần tử nó cần**:

```html
<body>
  <button id="nut-loc" type="button">Lọc phòng</button>

  <script>
    const button = document.getElementById('nut-loc');
    if (button) {
      console.log('Đã tìm thấy nút lọc.');
    }
  </script>
</body>
```

Một cách khác khi dùng script bên ngoài:

```html
<head>
  <script src="/js/bo-loc.js" defer></script>
</head>
```

`defer` trên **script cổ điển bên ngoài** cho phép script chạy sau khi bộ phân tích đã xử lý tài liệu, thay vì chặn việc xây dựng DOM ở vị trí khai báo. Script module có các quy tắc xử lý riêng, thường trì hoãn tương tự theo mặc định. Dùng đúng dạng script và kiểm thử thời điểm chạy trong ứng dụng thật.

### `DOMContentLoaded` và trạng thái tài liệu

Một số khái niệm:

| Khái niệm | Nghĩa gần đúng trong quy trình |
| --- | --- |
| `document.readyState === "loading"` | Tài liệu đang được phân tích. |
| `"interactive"` | Phần HTML đã được phân tích xong; một số script trì hoãn/module có thể còn đang xử lý. |
| `"complete"` | Tài liệu và các tài nguyên có liên quan tới quá trình tải trang đã đạt trạng thái hoàn tất theo trình duyệt. |
| `DOMContentLoaded` | Sự kiện khi tài liệu đã được phân tích và các script trì hoãn/module thích hợp đã hoàn tất; **không đợi tất cả ảnh tải xong**. |
| `load` của trang | Sự kiện tải trang theo quy tắc tải tài nguyên tương ứng, thường muộn hơn `DOMContentLoaded`. |

Ví dụ dùng được cả khi script chạy sớm và khi DOM đã sẵn sàng:

```js
function khoiTao() {
  const main = document.querySelector('main');

  if (!main) return;

  console.log('Đã có main trong DOM:', main);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', khoiTao);
} else {
  khoiTao();
}
```

Đoạn mã trên chọn thời điểm chạy khi **cấu trúc DOM cần thiết** đã sẵn sàng; nó không đảm bảo mọi ảnh, API hay dữ liệu bất đồng bộ khác đều đã tải.

### Khi script lỗi, HTML vẫn cần đọc được

Cấu trúc DOM không nên phụ thuộc hoàn toàn vào JavaScript mới có thông tin thiết yếu về giá, cọc hoặc đường đăng ký xem phòng. Một giải pháp HTML-first có `main`, heading, link và form thật giúp người dùng vẫn thực hiện phần cơ bản khi script bị chặn hoặc mạng chậm.

## 17. Danh sách nút: “live” và “static” ảnh hưởng thế nào?

Hai API trông giống danh sách nhưng có hành vi cập nhật khác nhau:

- `element.childNodes` là `NodeList` **live**: phản ánh thay đổi nút con hiện tại.
- `element.children` là `HTMLCollection` **live**: phản ánh thay đổi Element con hiện tại.
- `querySelectorAll()` trả về `NodeList` **static**: giữ tập tham chiếu được tìm thấy **tại thời điểm truy vấn**.

Ví dụ:

```html
<ul id="ds-test">
  <li>Phòng P201</li>
  <li>Phòng P202</li>
</ul>
```

```js
const list = document.getElementById('ds-test');

const allChildNodes = list.childNodes;
const childElements = list.children;
const queriedItems = list.querySelectorAll('li');

console.log(childElements.length); // 2
console.log(queriedItems.length);   // 2

const li = document.createElement('li');
li.textContent = 'Phòng P203';
list.append(li);

console.log(childElements.length); // 3: live
console.log(queriedItems.length);   // 2: static
console.log(list.querySelectorAll('li').length); // 3
```

`queriedItems` vẫn tham chiếu tới các Element cũ; nó không tự nhận thêm Element P203.

### Cẩn thận khi vừa duyệt vừa xóa từ tập live

Ví dụ dễ bỏ sót:

```js
const list = document.getElementById('ds-test');

// Không nên xóa bằng vòng for tăng chỉ số trên tập live
// mà không xem xét việc các chỉ số dịch chuyển.
for (let i = 0; i < list.children.length; i++) {
  list.children[i].remove();
}
```

Sau mỗi lần xóa, `children.length` và các chỉ số thay đổi. Một số phần tử có thể bị bỏ lại.

Nếu thực sự cần xóa toàn bộ Element con:

```js
while (list.firstElementChild) {
  list.firstElementChild.remove();
}
```

Hoặc khi mục đích là thay toàn bộ nội dung container bằng một danh sách mới, cân nhắc `replaceChildren()`, nhưng phải quản lý **sự tồn tại của focus, listener và nội dung quan trọng** trước khi xóa.

## 18. Một Document có thể chứa thêm cấu trúc đặc biệt

Trong bài này, cây DOM được trình bày dưới dạng `Document → html → head/body → các nút con`. Đó là mô hình cơ bản rất hữu ích, nhưng không phải mọi tình huống DOM đều chỉ có vài loại nút.

Ví dụ khác:

- `DocumentType` từ `<!doctype html>` có `nodeType === 10`.
- `DocumentFragment` là loại nút `11`, cho phép chuẩn bị một nhóm nút trước khi chèn.
- Nội dung của `template` nằm trong một `DocumentFragment` riêng qua thuộc tính `content`, không xuất hiện như các Element con trực tiếp theo cách một `div` bình thường hoạt động.
- Một số thành phần giao diện sử dụng **shadow DOM** tạo quan hệ cây và cơ chế phân phối nội dung bổ sung. Việc “cha” theo một API không phải lúc nào cũng là phần tử bao ngoài trong hình nhìn của component.

Các cấu trúc này nằm ngoài mục tiêu chính; người mới học trước hết cần chắc bốn loại `Document`, `Element`, `Text`, `Comment` cùng quan hệ trực tiếp.

### Ví dụ DocumentFragment

```js
const fragment = document.createDocumentFragment();

const a = document.createElement('li');
a.textContent = 'Phòng P201';

const b = document.createElement('li');
b.textContent = 'Phòng P202';

fragment.append(a, b);

const list = document.getElementById('ds-test');
list.append(fragment);
```

Khi chèn một `DocumentFragment`, các nút con của fragment được chuyển vào container; bản thân fragment không trở thành một wrapper Element nhìn thấy trong trang.

Đừng nhầm `DocumentFragment` với một `Document` mới hoàn chỉnh có `html`, `head`, `body`. Chúng có vai trò khác nhau.

## 19. DOM và khả năng tiếp cận: quan hệ cây mang ý nghĩa

Cây DOM tạo nền cho cấu trúc ngữ nghĩa của trang, nhưng không đồng nghĩa tuyệt đối với **cây trợ năng** mà trình duyệt cung cấp cho công nghệ hỗ trợ. CSS, trạng thái ẩn, vai trò và thuộc tính tiếp cận có thể ảnh hưởng các phần tử được công bố.

Ví dụ:

```html
<main>
  <h1>Phòng P201</h1>
  <section aria-labelledby="chi-phi">
    <h2 id="chi-phi">Chi phí thuê</h2>
    <p>Giá thuê: 5.000.000 đồng/tháng.</p>
  </section>
</main>
```

Quan hệ DOM rõ ràng giúp:

- Nhận biết `main` là vùng nội dung chính.
- Người dùng điều hướng theo `h1` và `h2`.
- `section` tham chiếu heading bằng `aria-labelledby` để có tên khi phù hợp.
- Đọc văn bản theo thứ tự có nghĩa khi CSS bị tắt hoặc chế độ đọc đơn giản được sử dụng.

Ngược lại, ví dụ sau có thể tồn tại trong DOM nhưng không hiển thị:

```html
<div hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
</div>
```

**Có Text node không bảo đảm người dùng đọc được Text đó**. Thuộc tính `hidden` thông thường loại nội dung khỏi trình bày và thường khỏi cây tiếp cận. Không giấu thông tin bắt buộc rồi chỉ dựa vào một script có thể lỗi để mở.

### Thay DOM có thể làm mất focus

Giả sử một nút “Xem chi tiết” đang được focus:

```html
<div id="vung-ket-qua">
  <button type="button" id="xem-chi-tiet">Xem chi tiết</button>
</div>
```

Nếu script đặt:

```js
document.getElementById('vung-ket-qua').textContent =
  'Nội dung mới đã tải.';
```

Thao tác sẽ xóa nút button cũ khỏi vùng. Focus có thể bị ảnh hưởng và người dùng bàn phím không còn điểm để tiếp tục theo cách họ mong đợi.

Giải pháp cần dựa vào mục đích tương tác:

- Nếu chỉ thay văn bản trạng thái, cập nhật **một `p`/`output` dành cho trạng thái**, không thay toàn bộ vùng chứa nút.
- Nếu thực sự điều hướng sang một màn hình mới, cần tiêu đề màn hình và chiến lược focus phù hợp.
- Nếu xóa một mục do người dùng chủ động, cân nhắc chuyển focus tới mục kế tiếp, nút thêm hoặc vùng trạng thái có thể nhận focus theo thiết kế.
- Đừng lạm dụng `role="alert"` cho mọi cập nhật nhỏ; thông báo động nên vừa đủ và có ý nghĩa.

### Đừng tin phần tử Comment để cung cấp thông tin tiếp cận

Một Comment không được đọc như nội dung bình thường. Nếu thông tin quan trọng cần người dùng biết, hãy dùng phần tử văn bản có nghĩa, nhãn, hướng dẫn và trạng thái thật.

### DOM order và CSS order

CSS có thể sắp phần tử theo hàng, cột hoặc thứ tự thị giác khác nhau. Thứ tự đọc/Tab thường gắn với thứ tự DOM và loại phần tử có thể focus. Đừng vì muốn bố cục đẹp mà đảo vị trí DOM đến mức người dùng bàn phím nghe thông tin khác thứ tự nhìn thấy.

## 20. Ví dụ hoàn chỉnh: nhìn cây DOM và thêm một thẻ phòng bằng API

Trang dưới đây có sẵn hai thẻ phòng, giá minh họa và các liên kết chi tiết có `href` thật. Một nút bổ sung được JavaScript kích hoạt để thêm **phòng P203 giả định**, dùng `createElement()` và `textContent` thay vì ghép `innerHTML`.

Khi JavaScript tắt, hai thẻ phòng ban đầu vẫn có thể đọc được; nút thêm phòng không xuất hiện vì **không có trình xử lý**. Các URL `/phong/P201`, `/phong/P202`, `/phong/P203` chỉ là đường dẫn minh họa; cần endpoint thật khi triển khai.

### Tài liệu HTML/CSS/JavaScript

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Danh sách phòng — Cây DOM</title>
    <style>
      body {
        max-width: 46rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      .danh-sach-phong {
        padding-inline-start: 1.5rem;
      }

      .the-phong {
        margin-block: 1rem;
        padding: 0.75rem;
        border: 1px solid #91a3ac;
      }

      .the-phong h2 {
        margin-block: 0 0.5rem;
      }

      button {
        font: inherit;
        padding: 0.5rem 0.75rem;
      }

      :focus-visible {
        outline: 3px solid #145b82;
        outline-offset: 3px;
      }
    </style>
  </head>

  <body>
    <header>
      <p>Ví dụ HTML và DOM</p>
    </header>

    <main id="noi-dung-chinh">
      <h1>Danh sách phòng minh họa</h1>

      <p>
        Các thông tin dưới đây chỉ dùng để quan sát DOM,
        không phải giá thuê hoặc tin đăng thực tế.
      </p>

      <section aria-labelledby="tieu-de-danh-sach">
        <h2 id="tieu-de-danh-sach">Các phòng hiện có</h2>

        <ul id="danh-sach-phong" class="danh-sach-phong">
          <li class="the-phong" data-room-id="P201">
            <h3>Phòng P201</h3>
            <p>Giá minh họa: 5.000.000 đồng/tháng.</p>
            <a href="/phong/P201">Xem chi tiết phòng P201</a>
          </li>

          <!-- Ký hiệu đánh dấu nằm trong DOM nhưng không hiển thị -->
          <li class="the-phong" data-room-id="P202">
            <h3>Phòng P202</h3>
            <p>Giá minh họa: 6.000.000 đồng/tháng.</p>
            <a href="/phong/P202">Xem chi tiết phòng P202</a>
          </li>
        </ul>

        <p id="trang-thai-danh-sach" role="status">
          Danh sách ban đầu có hai phòng minh họa.
        </p>

        <button id="them-phong" type="button" hidden>
          Thêm phòng P203 minh họa
        </button>
      </section>
    </main>

    <footer>
      <p>Thông tin dùng cho bài thực hành DOM.</p>
    </footer>

    <script>
      const list = document.getElementById('danh-sach-phong');
      const addButton = document.getElementById('them-phong');
      const status = document.getElementById('trang-thai-danh-sach');

      if (list && addButton && status) {
        function updateCount() {
          // children chỉ chứa các Element li;
          // không đếm Text/Comment do thụt lề HTML.
          status.textContent =
            'Danh sách có ' + list.children.length +
            ' phòng minh họa.';
        }

        addButton.addEventListener('click', () => {
          const li = document.createElement('li');
          li.className = 'the-phong';
          li.dataset.roomId = 'P203';

          const heading = document.createElement('h3');
          heading.textContent = 'Phòng P203';

          const description = document.createElement('p');
          description.textContent =
            'Giá minh họa: 6.500.000 đồng/tháng.';

          const link = document.createElement('a');
          link.href = '/phong/P203';
          link.textContent = 'Xem chi tiết phòng P203';

          li.append(heading, description, link);
          list.append(li);

          updateCount();

          // Chỉ thêm thẻ P203 một lần trong ví dụ.
          addButton.disabled = true;
          addButton.textContent = 'Đã thêm phòng P203';
        });

        // Chỉ hiện nút sau khi event listener đã sẵn sàng.
        addButton.hidden = false;
        updateCount();
      }
    </script>
  </body>
</html>
```

### Xác định các quan hệ trong ví dụ

Khi chưa bấm nút Thêm:

```text
Document
└── html
    ├── head
    └── body
        ├── header
        ├── main#noi-dung-chinh
        │   ├── h1
        │   ├── p
        │   └── section
        │       ├── h2
        │       ├── ul#danh-sach-phong
        │       │   ├── li.the-phong [P201]
        │       │   │   ├── h3
        │       │   │   ├── p
        │       │   │   └── a
        │       │   └── li.the-phong [P202]
        │       │       ├── h3
        │       │       ├── p
        │       │       └── a
        │       ├── p#trang-thai-danh-sach
        │       └── button#them-phong
        └── footer
```

**Sơ đồ lược bỏ Text node, Comment node và script**. Trong DOM thật, Comment nằm trong `ul` giữa hai `li`, các đoạn xuống dòng tạo Text node và `script` nằm trong `body`.

Sau khi bấm nút, một `li.the-phong` mới trở thành **Element con trực tiếp** của `ul#danh-sach-phong`.

### Kiểm tra trong Console

```js
const list = document.getElementById('danh-sach-phong');

console.log(list.children.length);     // 2 trước khi bấm
console.log(list.childElementCount);   // 2 trước khi bấm

const card = list.firstElementChild;

console.log(card.tagName);             // "LI"
console.log(card.parentElement === list); // true
console.log(card.querySelector('h3').textContent.trim());
// "Phòng P201"

console.log(list.childNodes.length);
// Không mặc định bằng 2: có Text/Comment.
```

Sau khi nhấn “Thêm phòng P203 minh họa”:

```js
const cards = document.querySelectorAll(
  '#danh-sach-phong > li.the-phong'
);

console.log(cards.length); // 3 sau khi đã bấm

const third = cards[2];
console.log(third.dataset.roomId); // "P203"
console.log(third.parentElement ===
            document.getElementById('danh-sach-phong')); // true
```

Nút bị vô hiệu hóa sau một lần thêm nhằm tránh thêm trùng cùng ví dụ; không có backend hay dữ liệu phòng thật nào được tạo.

### Điều gì xảy ra khi JavaScript không hoạt động?

- Hai thẻ phòng P201, P202 **đã nằm sẵn trong HTML**, không phải chờ script tạo.
- Các liên kết có `href`, có thể điều hướng khi website có trang đích thực tế.
- Nút thêm P203 mặc định có `hidden` nên không xuất hiện như một nút bất động.
- Trạng thái ban đầu bằng chữ vẫn cho biết có hai phòng minh họa.
- Thứ tự heading, danh sách và nội dung vẫn có ý nghĩa khi CSS không tải.

Đây là một ví dụ **progressive enhancement**: JavaScript chỉ thêm chức năng phụ. Nếu tất cả thông tin quan trọng chỉ do JS tạo ra, người dùng mạng chậm hoặc bị chặn script có thể không đọc được trang.

### Phân biệt tạo nút với tải tài nguyên

Đoạn mã thêm P203 tạo nội dung giả định ngay trong bộ nhớ. Nó **không gọi server**. Nếu ứng dụng thật lấy tin phòng bằng `fetch()`, cần xử lý mạng lỗi, dữ liệu không hợp lệ, phân quyền, tốc độ tải và thông báo phù hợp. DOM cho phép trình bày kết quả; nó không tự xác nhận rằng dữ liệu ngoài đáng tin cậy.

## 21. Kiểm thử: từ nguồn HTML tới cây hiện tại

Hãy thử với tệp ở mục 20.

### Quan sát trong DevTools

1. Mở **View Page Source** để xem HTML ban đầu có hai `li`.
2. Mở **Elements** để xem DOM hiện tại: `html`, `head`, `body`, `main`, `section`, `ul` và các con.
3. Mở **Console** và chạy `document.getElementById('danh-sach-phong').children.length`; kết quả ban đầu là 2.
4. Chạy `document.getElementById('danh-sach-phong').childNodes` rồi mở danh sách; tìm Text node khoảng trắng và Comment nằm giữa các `li`.
5. Nhấn nút thêm P203; kiểm tra trong Elements có `li` mới, và `children.length` thành 3.
6. Thử `firstChild` rồi so với `firstElementChild`; xác định vì sao một giá trị có thể là Text node.
7. Chạy truy vấn trước và sau khi thêm để thấy `querySelectorAll()` tạo một danh sách tĩnh tại thời điểm gọi.
8. Tắt JavaScript, tải lại: vẫn đọc được hai phòng từ HTML gốc; nút JS không xuất hiện.
9. Tắt CSS: thứ tự DOM và nội dung liên kết vẫn được giữ.
10. Chỉ dùng bàn phím Tab để tới liên kết/nút; kiểm tra focus rõ và không bị mất khi nút cập nhật trạng thái.

### Đừng sửa cây trong DevTools rồi coi nguồn đã đổi

DevTools → Elements thường cho phép sửa DOM trực tiếp. Thay `h2` hoặc xóa `li` ở đó có thể thay giao diện hiện tại, nhưng không tự chỉnh tệp HTML ở máy chủ hoặc mã nguồn dự án.

Muốn ghi thay đổi thành tính năng, bạn phải sửa nguồn HTML/JS hoặc dữ liệu phía máy chủ theo quy trình phù hợp.

### Kiểm tra tên và thứ bậc truy cập

Trong ví dụ:

- `main` là vùng nội dung chính.
- `h1` đặt chủ đề trang.
- `h2` đặt tên nhóm danh sách.
- `h3` đặt tên từng phòng.
- Các liên kết có văn bản như “Xem chi tiết phòng P201”, không phải “Xem” không rõ đích.
- Text/Comment chỉ là một phần cây; chúng không thay thế cách đặt tên/nhãn cho các điều khiển.

Nếu công cụ trợ năng có danh sách heading hoặc link, hãy dùng để kiểm tra. Việc có phần tử trong DOM **không tự bảo đảm** tương tác bàn phím hoặc tên truy cập đã đúng.

## 22. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai hoặc gây rủi ro? | Cách sửa |
| --- | --- | --- |
| Coi `document` chính là `<html>`. | Document là nút gốc riêng; `html` là Element con. | Dùng `document.documentElement` khi muốn Element `html`. |
| Coi `<!doctype html>` là Element. | Đó là DocumentType node, không phải thẻ phần tử thông thường. | Phân biệt `nodeType 10` với Element `nodeType 1`. |
| Coi `id`, `class` là nút con. | Thuộc tính thuộc Element, không nằm trong `childNodes`. | Dùng `getAttribute()`, `id`, `classList`. |
| Tin rằng `firstChild` luôn là thẻ đầu tiên. | Có thể là Text node xuống dòng. | Dùng `firstElementChild` khi cần Element. |
| Dùng `childNodes.length` để đếm số thẻ phòng. | Text/Comment có thể bị tính vào. | Dùng `children.length` hoặc selector mục tiêu. |
| Gọi `classList` trên Text node. | Text không có API Element này. | Lọc `nodeType` hoặc chỉ duyệt `children`. |
| Coi `nextSibling` là Element anh em. | Có thể trả về Text/Comment. | Dùng `nextElementSibling`. |
| Nghĩ `parentElement` và `parentNode` luôn giống nhau. | Cha của `html` là Document, không phải Element. | Chọn theo loại cha cần lấy. |
| Dùng `closest()` để tìm xuống con. | `closest()` đi lên chính nút/tổ tiên. | Dùng `querySelector()` để tìm hậu duệ. |
| Không kiểm tra kết quả `querySelector()` có thể là `null`. | Lỗi khi truy cập thuộc tính trên null. | Kiểm tra tồn tại trước khi sử dụng. |
| Tìm nút trước khi bộ phân tích HTML tạo nó. | Selector trả về null dù thẻ có trong nguồn phía sau script. | Đặt script sau phần tử, dùng `defer` hoặc init đúng lúc. |
| Cho rằng `DOMContentLoaded` chờ mọi ảnh tải xong. | Sự kiện này chủ yếu nói về DOM và script liên quan. | Chờ sự kiện/tác vụ phù hợp với tài nguyên cần dùng. |
| Cho rằng `View Page Source` luôn bằng Elements. | Parser có thể bổ sung/sửa cấu trúc và JS có thể thay DOM. | Kiểm tra cả nguồn lẫn DOM hiện tại. |
| Bỏ qua `tbody` được tạo ngầm định. | DOM của table có thể khác cấu trúc nguồn dự đoán. | Viết bảng rõ ngữ nghĩa và kiểm tra cây thực. |
| Dùng `Number` hoặc chuỗi HTML để “tạo” Text node rồi coi là Element. | Text và Element là loại nút khác nhau. | Dùng `createElement()` và `createTextNode()` đúng mục tiêu. |
| Gọi `append` với cùng một nút hai lần và mong có hai bản sao. | Nút được di chuyển, không nhân bản. | Dùng `cloneNode()` có kiểm soát và sửa ID. |
| Sao chép thẻ bằng `cloneNode()` và để nguyên ID. | ID trùng, liên kết nhãn/ARIA có thể sai. | Cấp ID duy nhất, xem lại listener/trạng thái. |
| Xóa Element khi focus vẫn ở trong nó. | Người dùng bàn phím có thể mất vị trí. | Quyết định nơi focus chuyển tới trước khi xóa. |
| Thay `textContent` của container khi chỉ muốn sửa một số. | Xóa toàn bộ các con (kể cả link/nút). | Cập nhật đúng Text/Element mục tiêu. |
| Ghép dữ liệu người dùng vào `innerHTML`. | Có thể phân tích thành HTML độc hại/XSS. | Dùng `textContent`/`createTextNode()` cho văn bản. |
| Coi `Comment` là nơi giấu token hoặc điều khoản. | Vẫn có trong source/DOM, không phải thông tin hiển thị. | Không đưa bí mật vào HTML, nội dung thiết yếu cần hiển thị thật. |
| Tin rằng DOM có chữ nghĩa là nội dung truy cập được. | CSS/`hidden`/ARIA có thể ẩn nội dung. | Kiểm tra hiển thị, focus và công nghệ hỗ trợ. |
| Xóa các phần tử khi duyệt `children` live bằng chỉ số tăng. | Các chỉ số thay đổi, dễ bỏ sót. | Dùng chiến lược duyệt/xóa an toàn. |

## 23. Bài thực hành: nhận diện nút và sửa đoạn mã duyệt sai

### Dữ kiện và đoạn HTML

Một trang thử nghiệm hiển thị **hai phòng giả định**. Đoạn HTML sau được đưa vào một tài liệu HTML bình thường:

```html
<main id="main">
  <h1>Phòng đang xem</h1>

  <ul id="ds">
    <!-- Hai phòng minh họa -->
    <li class="phong" data-id="P201">
      <strong>Phòng P201</strong>
      <span>5.000.000 đồng/tháng</span>
    </li>
    <li class="phong" data-id="P202">
      <strong>Phòng P202</strong>
      <span>6.000.000 đồng/tháng</span>
    </li>
  </ul>

  <p id="trang-thai">Có hai phòng minh họa.</p>
</main>
```

Giả sử một lập trình viên viết:

```js
const ds = document.getElementById('ds');

console.log(ds.childNodes.length === 2);

const first = ds.firstChild;
console.log(first.classList.contains('phong'));

const room202 = document.querySelector('[data-id="P202"]');
console.log(room202.parentElement.id);

const cards = ds.querySelectorAll('.phong');
const newCard = cards[0];
ds.append(newCard);
console.log(ds.children.length);
```

### Yêu cầu

1. Vẽ **cây Element** bắt đầu từ `main#main`; không cần vẽ Text node khoảng trắng, nhưng phải giải thích chúng tồn tại.
2. Xác định loại nút của `document`, `ul#ds`, Text bên trong `strong` và Comment “Hai phòng minh họa”.
3. Phân biệt **cha** của hai `li`, **tổ tiên** của `strong` và **anh em Element** của `li` đầu tiên.
4. Giải thích vì sao `ds.childNodes.length === 2` không phải điều kiện đáng tin để đếm phòng.
5. Sửa cách truy cập phần tử `li` đầu tiên để tránh lỗi `firstChild.classList`.
6. Giải thích giá trị của `room202.parentElement.id` trong HTML trên.
7. Dự đoán điều gì xảy ra khi `ds.append(cards[0])`: có thêm phòng thứ ba không, hay phòng P201 bị chuyển vị trí?
8. Viết một đoạn JS tạo **phòng P203** với tên và giá dạng văn bản, thêm vào cuối `ul#ds` mà không dùng `innerHTML`.
9. Viết một cách cập nhật `p#trang-thai` theo số lượng **Element `li.phong`** hiện tại.
10. Nêu cách mã có thể dùng khi JavaScript bị tắt và những điểm cần kiểm tra về bàn phím/trình đọc màn hình.

### Đáp án gợi ý: cây Element

```text
main#main
├── h1
├── ul#ds
│   ├── li.phong [P201]
│   │   ├── strong
│   │   └── span
│   └── li.phong [P202]
│       ├── strong
│       └── span
└── p#trang-thai
```

- `document` là `Document`, có `nodeType === 9`.
- `ul#ds` là `Element`, có `nodeType === 1`.
- Dòng chữ `"Phòng P201"` bên trong `strong` là `Text`, có `nodeType === 3`.
- Chú thích `<!-- Hai phòng minh họa -->` là `Comment`, có `nodeType === 8`.
- Hai `li` là **con trực tiếp của `ul#ds`** và là **anh em Element**.
- `strong` là con trực tiếp của `li`; `ul` và `main` là **tổ tiên**, không phải cha trực tiếp của `strong`.
- `childNodes` có Text node xuống dòng cùng Comment; `children` chỉ gồm các `li` ở cấp con trực tiếp.
- `room202.parentElement.id` là `"ds"`, vì cha trực tiếp của `li` P202 là `ul#ds`.

### Đáp án gợi ý: duyệt và thêm mới

```js
const ds = document.getElementById('ds');
const status = document.getElementById('trang-thai');

// Chỉ chọn các Element li.phong con trực tiếp.
const currentCards = ds.querySelectorAll(':scope > li.phong');

console.log(currentCards.length); // 2 ở trạng thái ban đầu

const firstCard = ds.firstElementChild;
console.log(firstCard.classList.contains('phong')); // true

// Tạo PHÒNG MỚI, không lấy lại Node P201 cũ.
const li = document.createElement('li');
li.className = 'phong';
li.dataset.id = 'P203';

const name = document.createElement('strong');
name.textContent = 'Phòng P203';

const price = document.createElement('span');
price.textContent = '6.500.000 đồng/tháng';

li.append(name, document.createTextNode(' '), price);
ds.append(li);

// Tìm lại để tính tổng hiện tại.
const total = ds.querySelectorAll(':scope > li.phong').length;
status.textContent =
  'Hiện có ' + total + ' phòng minh họa.';
```

Đoạn mã dùng `:scope` để giới hạn selector vào các `li.phong` con trực tiếp của `ul#ds`. Nếu môi trường mục tiêu không hỗ trợ selector cần dùng, có thể lọc `ds.children` theo `classList.contains('phong')`; không cần biến Comment hoặc Text thành phần tử.

Nếu trước đó đã thực hiện `ds.append(cards[0])`, phần tử P201 **chỉ được chuyển xuống cuối danh sách**: số Element phòng vẫn là 2. Sau khi tạo P203 mới, số lượng là 3.

Ví dụ giá minh họa không phải thông tin có thẩm quyền. Nếu ứng dụng thật nhận giá từ server, phải kiểm tra dữ liệu và làm rõ trạng thái xác nhận; không lấy Text trong DOM làm bằng chứng mức giá hợp lệ cho giao dịch.

### Tự kiểm chứng

1. Lưu HTML vào một tài liệu đầy đủ có `<!doctype html>`, `html lang="vi"` và các phần `head`, `body` hợp lệ.
2. Trong DevTools, mở `ul#ds` và kiểm tra cả **Text**, **Comment** và **Element `li`**.
3. Chạy `ds.children.length` và `ds.childNodes.length`; giải thích vì sao chúng có thể khác.
4. Chạy `ds.firstChild` và `ds.firstElementChild`; xem rõ loại nút trước khi dùng `classList`.
5. Tìm `li` P202 rồi kiểm tra `parentNode`, `parentElement`, `previousElementSibling`.
6. Chạy `ds.append(cards[0])` trên bản thử nghiệm: P201 chuyển vị trí, không xuất hiện bản sao thứ hai.
7. Chạy mã thêm P203: có ba Element phòng, P203 ở cuối và `trang-thai` phản ánh tổng mới.
8. Đảm bảo không có ID bị nhân đôi nếu thử `cloneNode()` trong thí nghiệm riêng.
9. Tắt JavaScript và tải lại: hai phòng ban đầu vẫn có thể đọc được. Nếu thêm liên kết thật, chúng phải có `href` và tên rõ.
10. Thử dùng bàn phím/tab và trình đọc màn hình (nếu có) để xác nhận thứ tự tiêu đề, danh sách và phản hồi động có thể hiểu được.

## Ghi nhớ

- **`Document`, `Element`, `Text` và `Comment` là các loại nút khác nhau** trong một cây DOM, với `nodeType` tương ứng `9`, `1`, `3` và `8`. `DocumentType` và `DocumentFragment` là những loại khác cần nhận diện khi gặp.
- `document` không phải `html`; `document.documentElement` thường trả về Element `html`, còn `document.body` là Element `body` trong tài liệu HTML.
- Quan hệ cha–con của DOM là **quan hệ đối tượng**, không phải vị trí thị giác. `parentNode` có thể trả về Document; `parentElement` chỉ trả về Element hoặc `null`.
- `childNodes`, `firstChild`, `nextSibling` **có thể bao gồm Text/Comment**; `children`, `firstElementChild`, `nextElementSibling` chỉ xét **Element**. Khoảng trắng trong HTML có thể là Text node thật.
- `id` và `class` là **thuộc tính của Element**, không phải các nút con. Đừng đếm thuộc tính bằng `children` hoặc `childNodes`.
- `querySelector()` có thể trả `null`; `querySelectorAll()` trả danh sách tĩnh. `children` và `childNodes` là các tập live nên cần cẩn trọng khi vừa duyệt vừa sửa.
- `createElement()` và `createTextNode()` tạo nút; `append()`/`appendChild()` gắn vào cha; chèn lại cùng Node là **di chuyển**, không phải sao chép.
- `textContent` phù hợp để cập nhật văn bản và an toàn hơn ghép chuỗi không đáng tin vào `innerHTML`. Khi cập nhật một vùng, tránh vô tình xóa link/nút hoặc làm mất focus.
- Trình duyệt có thể **hoàn thiện cấu trúc HTML trong khi parse**; DOM hiện tại có thể khác source và thay đổi theo thời gian. Chọn thời điểm khởi tạo script phù hợp.
- Ngữ nghĩa HTML và DOM có cấu trúc giúp điều hướng, khả năng tiếp cận và tăng cường dần. **Đừng giấu thông tin bắt buộc hoặc làm mất tác vụ chính khi JavaScript hay tài nguyên phụ gặp lỗi.**
