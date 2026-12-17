# DOM tree, thứ tự tài liệu và cách nội dung văn bản được biểu diễn

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Mô tả cách trình duyệt phân tích tài liệu HTML và tạo **DOM tree** với các nút `Document`, `Element`, `Text`, `Comment`, `DocumentType`.
2. Vẽ quan hệ **cha–con–anh em** của các phần tử và phân biệt **thuộc tính HTML** với những nút con của phần tử.
3. Giải thích tại sao **mã HTML nguồn**, **DOM hiện tại**, **thứ tự trình bày bằng CSS** và **cây trợ năng** có thể khác nhau.
4. Quan sát chính xác các text node, khoảng trắng, ký tự được giải mã từ HTML character references và sự khác biệt giữa `childNodes` với `children`.
5. Phân biệt `textContent`, `innerText`, `innerHTML`, `nodeValue` và tình huống sử dụng an toàn của từng API.
6. Duyệt hoặc sửa DOM bằng `querySelector`, `TreeWalker`, `createTextNode`, `append`, `replaceChildren` mà không làm mất ngữ nghĩa HTML.
7. Nhận diện tác động của thứ tự DOM đến việc đọc nội dung, điều hướng bằng bàn phím và khả năng tiếp cận.
8. Kiểm thử trang bằng DevTools/Console và thiết kế HTML vẫn hữu ích khi JavaScript hoặc CSS tải chậm, bị chặn hay gặp lỗi.

Đây là bài trong chương **DOM và trạng thái tài liệu** của module **WEB_HTML**. Mục tiêu chung của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên. Trong bài này, DOM chính là cầu nối giữa **mã HTML được gửi đến trình duyệt**, **nội dung thực tế của trang** và **những thay đổi do JavaScript thực hiện**.

## 1. HTML source không phải là DOM tree

Giả sử một trang giới thiệu khóa học có đoạn HTML:

~~~html
<main>
  <h1>Học HTML</h1>
  <p>Hiểu <strong>DOM</strong> để viết trang đúng ngữ nghĩa.</p>
  <a href="/lessons/dom-intro">Đọc bài đầu tiên</a>
</main>
~~~

Trình duyệt không đơn giản vẽ trực tiếp các dấu `<` và `>`. Nó **phân tích HTML**, nhận diện token, áp dụng quy tắc xây cây và tạo những đối tượng trong **Document Object Model (DOM)**.

Sơ đồ đã rút gọn của phần tử `main`:

~~~text
main (Element)
├── h1 (Element)
│   └── "Học HTML" (Text)
├── p (Element)
│   ├── "Hiểu " (Text)
│   ├── strong (Element)
│   │   └── "DOM" (Text)
│   └── " để viết trang đúng ngữ nghĩa." (Text)
└── a (Element, href="/lessons/dom-intro")
    └── "Đọc bài đầu tiên" (Text)
~~~

Sơ đồ trên **bỏ qua các text node khoảng trắng dùng để thụt lề** cho dễ đọc. Trong DOM thật, dấu xuống dòng và dấu cách giữa các phần tử cũng có thể tạo ra `Text` node. Ta sẽ kiểm tra chúng ở phần sau.

### Từ tài liệu đến phần tử

Trong một trang HTML đầy đủ:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML</title>
</head>
<body>
  <main>
    <h1>Học HTML</h1>
  </main>
</body>
</html>
~~~

DOM có một **Document node** chứa các nút ở cấp tài liệu, gồm khai báo doctype dưới dạng `DocumentType` và phần tử gốc `html`. Phần tử `html` có các nhánh `head`, `body` theo cấu trúc tài liệu.

~~~text
Document
├── DocumentType: html
└── html (document.documentElement)
    ├── head (document.head)
    │   ├── meta
    │   └── title
    │       └── Text: "Học HTML"
    └── body (document.body)
        └── main
            └── h1
                └── Text: "Học HTML"
~~~

Đây là mô hình **cấu trúc logic**; các text node khoảng trắng và comment không được vẽ vào sơ đồ để tránh rối.

**Điểm dễ nhầm:** `document` **không phải** chính phần tử `<html>`. `document` là một đối tượng `Document`; còn `document.documentElement` tham chiếu tới phần tử gốc `html` của tài liệu HTML.

## 2. Những loại node thường gặp trong DOM

DOM là một **cây nút**, chứ không chỉ là danh sách thẻ HTML.

| Loại node | `nodeType` | Ví dụ | Điều cần biết |
| --- | ---: | --- | --- |
| `Document` | `9` | `document` | Đại diện cho tài liệu đang được duyệt. |
| `DocumentType` | `10` | `<!doctype html>` | Khai báo kiểu tài liệu trong cây. |
| `Element` | `1` | `<p>`, `<a>`, `<main>` | Có tên thẻ và thuộc tính; có thể chứa các node con. |
| `Text` | `3` | Chữ `DOM` trong `<strong>DOM</strong>` | Lưu dữ liệu ký tự của nội dung văn bản. |
| `Comment` | `8` | `<!-- giải thích -->` | Có trong DOM nhưng thường không hiển thị như văn bản trang. |
| `DocumentFragment` | `11` | `document.createDocumentFragment()` | Vùng chứa node dùng để xây/cập nhật DOM. |

Những loại khác như ProcessingInstruction tồn tại trong DOM ở ngữ cảnh phù hợp, nhưng với HTML thông thường, sáu loại trong bảng là điểm xuất phát hữu ích.

### Quan sát chính xác loại node

~~~html
<p id="sample">Xin <strong>chào</strong>!</p>
~~~

~~~js
const p = document.getElementById("sample");
console.log(p.nodeType);                 // 1: Element
console.log(p.firstChild.nodeType);      // 3: Text
console.log(p.firstElementChild.nodeType); // 1: Element
console.log(p.firstChild.nodeValue);     // "Xin "
~~~

Ở đây:

- `p` là `Element`.
- `"Xin "` là một `Text` node.
- `strong` cũng là `Element`.
- `"chào"` bên trong `strong` là một text node khác.
- `"!"` sau `strong` lại là một text node.

Vì thế, **một câu nhìn thấy như một dòng văn bản có thể nằm trong nhiều text node**.

### Thuộc tính không phải là các node con bình thường

~~~html
<a id="lesson-link" href="/lessons/dom">Mở bài học</a>
~~~

Trong cây node con của `a`, nội dung `"Mở bài học"` là một `Text` node. Còn `id` và `href` là **thuộc tính** của element; chúng không xuất hiện như các phần tử con của `a.childNodes`.

~~~js
const link = document.getElementById("lesson-link");

console.log(link.getAttribute("href"));  // "/lessons/dom"
console.log(link.childNodes.length);     // 1 nếu markup đúng như một dòng trên
console.log(link.childNodes[0].nodeType); // 3: Text
~~~

DOM có giao diện `Attr` cho thuộc tính, nhưng đừng vẽ `href` thành node con nằm dưới `a` như text hoặc element.

## 3. Quan hệ cha, con và anh em trong cây

Xét đoạn không có khoảng trắng giữa các thẻ:

~~~html
<div id="tree"><h2>Tiêu đề</h2><p>Đoạn A</p><p>Đoạn B</p></div>
~~~

Sơ đồ:

~~~text
div#tree
├── h2
│   └── Text("Tiêu đề")
├── p
│   └── Text("Đoạn A")
└── p
    └── Text("Đoạn B")
~~~

Các quan hệ quan trọng:

| API | Ý nghĩa với `div#tree` |
| --- | --- |
| `parentNode` | Node cha của phần tử, nếu có. |
| `parentElement` | Phần tử cha, nếu node cha là Element. |
| `firstChild` / `lastChild` | Node đầu/cuối, **có thể là Text hoặc Comment**. |
| `firstElementChild` / `lastElementChild` | Phần tử con đầu/cuối. |
| `childNodes` | Tất cả node con trực tiếp, kể cả text/comment. |
| `children` | Chỉ các Element con trực tiếp. |
| `nextSibling` / `previousSibling` | Node anh em liền kề, kể cả text/comment. |
| `nextElementSibling` / `previousElementSibling` | Phần tử anh em liền kề. |

Ví dụ:

~~~js
const tree = document.getElementById("tree");
const first = tree.firstElementChild;
const second = first.nextElementSibling;

console.log(first.tagName);            // "H2"
console.log(second.tagName);           // "P"
console.log(second.textContent);       // "Đoạn A"
console.log(tree.children.length);     // 3
console.log(tree.childNodes.length);   // 3 trong markup liền nhau trên
~~~

**Cảnh báo:** Nếu bạn xuống dòng/thụt lề trong markup, `childNodes.length` có thể lớn hơn 3 vì chứa thêm text node khoảng trắng. `children.length` vẫn bằng 3 nếu số phần tử con không đổi.

## 4. Khoảng trắng trong HTML cũng có thể là Text node

Hai đoạn có thể trông tương tự:

~~~html
<ul id="compact"><li>A</li><li>B</li></ul>
~~~

~~~html
<ul id="indented">
  <li>A</li>
  <li>B</li>
</ul>
~~~

Ở đoạn thứ hai, các dấu xuống dòng và khoảng trắng thụt lề có thể tạo thành **Text node** ở giữa `ul` và `li`.

### Tự quan sát

~~~js
const compact = document.getElementById("compact");
const indented = document.getElementById("indented");

console.log("compact children:", compact.children.length);     // 2
console.log("compact childNodes:", compact.childNodes.length); // 2
console.log("indented children:", indented.children.length);   // 2
console.log("indented childNodes:", indented.childNodes.length);
// Thường nhiều hơn 2 vì có text nodes chứa xuống dòng/khoảng trắng.
~~~

**Không coi khoảng trắng là rác vô nghĩa để xóa hàng loạt.** Trong một số nội dung như `<pre>`, đoạn mã hoặc văn bản cần khoảng cách, khoảng trắng có thể mang ý nghĩa. Ngay cả trong đoạn văn thường, khoảng trắng giữa các từ vẫn cần được giữ hợp lý.

### CSS có thể gộp khoảng trắng hiển thị mà không xóa DOM

~~~html
<p id="spacing">Một    hai
ba</p>
~~~

Trong cách trình bày HTML/CSS thông thường, nhiều khoảng trắng có thể **thu gọn khi hiển thị**. Nhưng:

~~~js
console.log(document.getElementById("spacing").textContent);
~~~

vẫn phản ánh dữ liệu ký tự của text node, gồm các khoảng trắng/xuống dòng đã được parser đưa vào DOM.

Khi áp dụng CSS `white-space: pre` hoặc dùng phần tử `<pre>` phù hợp, những khoảng trắng có thể được **trình bày khác** mà không cần thay đổi `textContent`.

### Ví dụ `<pre>`

~~~html
<pre>Hàng 1
    Hàng 2 thụt lề</pre>
~~~

Nội dung có những khoảng trắng chủ ý. Đừng dùng thao tác `trim()` lên mọi text node nếu yêu cầu là bảo toàn cách trình bày của tài liệu hay đoạn mã.

## 5. `childNodes` khác `children` và danh sách live khác static

Khi thao tác DOM, hai sự phân biệt thường đi cùng nhau.

### 5.1. Những node nào được liệt kê?

~~~html
<div id="list">
  <!-- Ghi chú của tác giả -->
  <p>HTML</p>
  <p>DOM</p>
</div>
~~~

~~~js
const list = document.getElementById("list");

console.log(list.children.length); // 2 Element (hai p)
console.log(list.childNodes.length);
// Bao gồm comment và những text node khoảng trắng.
~~~

`children` trả về một `HTMLCollection` các **Element con**, còn `childNodes` trả về một `NodeList` chứa **mọi loại node con trực tiếp**.

### 5.2. Collection live có thể thay đổi sau khi DOM thay đổi

~~~js
const list = document.getElementById("list");

const liveElements = list.children;
const liveNodes = list.childNodes;
const snapshot = list.querySelectorAll("p");

console.log(liveElements.length); // 2
console.log(snapshot.length);     // 2

const newParagraph = document.createElement("p");
newParagraph.textContent = "Trợ năng";
list.append(newParagraph);

console.log(liveElements.length); // 3: HTMLCollection live
console.log(snapshot.length);     // 2: querySelectorAll static
~~~

Điều này hữu ích khi:

- Cần đọc **trạng thái hiện tại** của tập con: `children`, `childNodes` có thể phù hợp.
- Cần một **ảnh chụp tập kết quả** không đổi khi tiếp tục thao tác DOM: `querySelectorAll()` thường phù hợp.
- Cần lặp qua collection live đồng thời thêm/xóa node: phải cẩn thận vì số phần tử và chỉ số có thể thay đổi trong vòng lặp.

Nếu muốn snapshot của collection live:

~~~js
const stableList = Array.from(list.children);
~~~

Đây là một **mảng tại thời điểm tạo**, không phải collection live.

## 6. Thứ tự tài liệu là gì?

**Thứ tự tài liệu (document order)** thường chỉ thứ tự các node xuất hiện khi duyệt cây DOM theo kiểu **depth-first, preorder**: thăm node cha trước các node con, từ trái sang phải theo thứ tự các con.

Ví dụ:

~~~html
<main id="order-example">
  <h1>Trang học tập</h1>
  <section>
    <h2>Bài 1</h2>
    <p>Giới thiệu HTML.</p>
  </section>
  <section>
    <h2>Bài 2</h2>
    <p>Giới thiệu DOM.</p>
  </section>
</main>
~~~

Nếu xét **chỉ các Element**, thứ tự duyệt là:

~~~text
main
  h1
  section (thứ nhất)
    h2
    p
  section (thứ hai)
    h2
    p
~~~

Nếu xét cả `Text` node, những nút văn bản bên trong heading, paragraph và những nút khoảng trắng cũng được duyệt theo vị trí tương ứng.

### Tại sao thứ tự DOM lại quan trọng?

- Người dùng trình đọc màn hình thường tiếp cận nội dung theo cấu trúc và thứ tự logic của tài liệu, tùy chế độ và công cụ.
- Người dùng bàn phím thường chuyển qua các điều khiển theo thứ tự focus của trình duyệt; trong trường hợp phổ biến không có `tabindex` dương, **thứ tự DOM ảnh hưởng lớn** đến thứ tự Tab.
- Công cụ tìm kiếm, trích xuất nội dung và các chương trình dùng DOM sẽ nhìn thấy cấu trúc này.
- Các API như `firstElementChild`, `nextElementSibling` và các phép duyệt cây dựa vào vị trí thật của node.

Vì vậy, thứ tự DOM nên phản ánh **cách người đọc hiểu và thực hiện công việc**, không chỉ phục vụ việc canh cột trên màn hình lớn.

## 7. Thứ tự DOM không đồng nghĩa thứ tự nhìn thấy trên màn hình

CSS có thể sắp xếp nội dung theo cách hiển thị khác thứ tự node.

Ví dụ:

~~~html
<div class="cards">
  <a class="step-one" href="/steps/1">Bước 1: Đọc hướng dẫn</a>
  <a class="step-two" href="/steps/2">Bước 2: Làm bài</a>
</div>
~~~

~~~css
.cards {
  display: flex;
  flex-direction: column;
}

.step-one { order: 2; }
.step-two { order: 1; }
~~~

Khi CSS áp dụng, **Bước 2 có thể xuất hiện phía trên Bước 1**. Tuy nhiên, thứ tự DOM vẫn là:

~~~text
a.step-one
a.step-two
~~~

Các thuộc tính CSS `order`, `flex-direction` hoặc cách bố trí grid **không sắp lại các node DOM**. Thứ tự đọc của công nghệ hỗ trợ và thứ tự bàn phím **không được mặc định là đổi theo đúng thứ tự CSS**.

### Vì sao dễ gây lỗi khả năng tiếp cận?

Người dùng nhìn bằng mắt có thể thấy nút “Tiếp tục” trước nút “Trở lại”, nhưng người dùng Tab có thể đi theo thứ tự khác. Nếu luồng nhiệm vụ phụ thuộc trình tự, sự khác biệt gây nhầm lẫn.

**Cách làm:** Viết HTML theo **trình tự logic**, sau đó dùng CSS để trình bày mà không đảo ngược một cách gây mất ý nghĩa. Nếu giao diện cần một trình tự khác thực sự, cân nhắc thay đổi cấu trúc HTML để thứ tự DOM và thứ tự nhìn thấy có thể thống nhất.

### `tabindex` dương không phải cách vá bố cục bị đảo

~~~html
<!-- Tránh sử dụng tabindex dương để tự viết lại thứ tự Tab -->
<button tabindex="2">Bước 1</button>
<button tabindex="1">Bước 2</button>
~~~

Thứ tự focus có quy tắc riêng; đặt `tabindex` dương để ép trình tự có thể làm thứ tự khó dự đoán khi trang thay đổi. Thông thường nên để các điều khiển native tham gia thứ tự Tab mặc định và chỉnh **DOM order** cho đúng.

## 8. HTML source, DOM và CSSOM/rendered view là các lớp khác nhau

Một số khác biệt cần nhận diện:

| Khái niệm | Chứa gì? | Cách kiểm tra |
| --- | --- | --- |
| **HTML source** | Byte/markup server đã gửi hoặc tệp HTML ban đầu. | View Page Source, response Network. |
| **DOM hiện tại** | Cây node sau parse và sau những thay đổi script. | DevTools Elements, Console. |
| **CSSOM và bố cục** | Quy tắc CSS, style được tính và bố cục hiển thị. | DevTools Styles/Computed/Layout. |
| **Accessibility tree** | Thông tin vai trò, tên, trạng thái và quan hệ trợ năng được suy ra. | DevTools Accessibility và công nghệ hỗ trợ. |

**Không phải một cây duy nhất được sao chép y hệt bốn lần.** Chúng có nhiệm vụ khác nhau và có thể trình bày những mức thông tin khác nhau.

Ví dụ:

~~~html
<p id="message">Chưa kiểm tra.</p>
~~~

Sau khi JavaScript chạy:

~~~js
document.getElementById("message").textContent = "Đã kiểm tra.";
~~~

- **View Page Source** vẫn có thể thấy `Chưa kiểm tra.`
- **DevTools Elements** phản ánh DOM hiện tại với `Đã kiểm tra.`
- Người dùng thường nhìn thấy `Đã kiểm tra.` trên màn hình.

Không nên kết luận JavaScript “sửa file HTML nguồn”. Nó sửa **đối tượng DOM trong tài liệu đang chạy**, trừ khi ứng dụng có quy trình lưu riêng về phía server.

### Trình duyệt có thể tự sửa cấu trúc khi parse HTML

HTML parser áp dụng quy tắc xây cây. Ví dụ:

~~~html
<table>
  <tr><td>A</td></tr>
</table>
~~~

Trong DOM HTML, trình duyệt thường tạo phần tử `tbody` bao quanh `tr` theo quy tắc parser dù source không ghi rõ:

~~~text
table
└── tbody
    └── tr
        └── td
            └── Text("A")
~~~

Vì thế, xem DOM bằng Inspector có thể thấy **node do parser chèn vào**. Khi cần viết markup rõ ràng cho người bảo trì, hãy ghi `<tbody>` tường minh trong những bảng có cấu trúc hàng.

Các cấu trúc HTML lồng sai cũng có thể khiến parser tự đóng/mở phần tử theo thuật toán sửa lỗi. Không nên dùng HTML lồng không hợp lệ rồi dự đoán DOM theo vị trí dấu thẻ trong source.

## 9. Văn bản trong DOM được chia thành Text node như thế nào?

Xét:

~~~html
<p id="text-model">Học <strong>HTML</strong> để hiểu DOM.</p>
~~~

Từ góc nhìn người đọc, đây là **một đoạn văn**; từ góc nhìn DOM, `p` có ba node con trực tiếp:

~~~text
p#text-model
├── Text("Học ")
├── strong
│   └── Text("HTML")
└── Text(" để hiểu DOM.")
~~~

Chữ `HTML` vẫn là **Text node**, nhưng là con của phần tử `strong`. Khi truy vấn riêng những node con trực tiếp của `p`, bạn **không nhận trực tiếp** text node nằm trong `strong`.

### Kiểm tra

~~~js
const paragraph = document.getElementById("text-model");

console.table([...paragraph.childNodes].map((node) => ({
  nodeName: node.nodeName,
  nodeType: node.nodeType,
  nodeValue: node.nodeValue
})));
~~~

Kết quả có dạng:

| `nodeName` | `nodeType` | `nodeValue` |
| --- | ---: | --- |
| `#text` | 3 | `Học ` |
| `STRONG` | 1 | `null` |
| `#text` | 3 | ` để hiểu DOM.` |

Phần tử `strong` có `nodeValue === null` vì `nodeValue` dùng cho những loại node nhất định như Text/Comment; muốn toàn bộ chữ bên trong `strong`, dùng `strong.textContent`.

### HTML character references được phân tích thành ký tự

~~~html
<p id="entities">HTML &amp; CSS, 3 &lt; 5.</p>
~~~

~~~js
console.log(document.getElementById("entities").textContent);
// "HTML & CSS, 3 < 5."
~~~

Trong DOM, các chuỗi tham chiếu như `&amp;` và `&lt;` đã được **HTML parser giải quyết** thành những ký tự tương ứng. `textContent` không trả lại nguyên văn cú pháp entity từ HTML source.

### Lỗi thường gặp

Đừng nghĩ `textContent` “mất ký tự &”. Nó đang cung cấp **giá trị văn bản đã được phân tích**, không phải sao chép chuỗi byte HTML nguồn.

## 10. Phân biệt `textContent`, `innerText` và `innerHTML`

Ba thuộc tính này đều liên quan nội dung nhưng trả lời những câu hỏi **khác nhau**:

| API | Bạn đang lấy/đặt gì? | Có phụ thuộc hiển thị? | Cần lưu ý |
| --- | --- | --- | --- |
| `element.textContent` | Chuỗi ký tự của các text node con theo cây DOM. | **Không** phụ thuộc việc chữ có được CSS hiển thị không. | Có thể bao gồm chữ trong nội dung đang ẩn; không phân tích chuỗi gán như HTML. |
| `element.innerText` | Văn bản theo cách trình duyệt tính nội dung được trình bày. | **Có** liên hệ với layout/CSS và trạng thái hiển thị. | Kết quả có thể gồm xuống dòng theo bố cục; có thể kích hoạt việc tính style/layout. |
| `element.innerHTML` | Chuỗi markup HTML của **các node con**. | Không phải công cụ lấy văn bản hiển thị. | Gán chuỗi HTML chưa tin cậy có thể gây lỗ hổng chèn mã. |

### Ví dụ đối chiếu

~~~html
<div id="content-compare">
  <p>Học <strong>HTML</strong> và DOM.</p>
  <p hidden>Nội dung chưa được công bố.</p>
</div>
~~~

~~~js
const box = document.getElementById("content-compare");

console.log(box.textContent);
// Có cả chữ trong đoạn p có thuộc tính hidden
// và các khoảng trắng/xuống dòng của HTML.

console.log(box.innerText);
// Phụ thuộc kết quả hiển thị/layout;
// thông thường không gồm đoạn đang hidden.

console.log(box.innerHTML);
// Có markup của hai đoạn <p>, gồm <strong> và thuộc tính hidden.
~~~

Nếu yêu cầu là **đọc dữ liệu ký tự từ DOM**, `textContent` thường phù hợp. Nếu yêu cầu là **xem markup**, dùng `innerHTML` để quan sát/serialize với nhận thức rằng đây không phải file nguồn nguyên bản. Nếu cần **nội dung được render**, `innerText` liên quan hơn nhưng không nên xem nó là bản chụp hoàn hảo mà mọi công nghệ hỗ trợ đều đọc đúng theo từng byte.

### 10.1. `textContent` không loại bỏ nội dung đang ẩn

~~~html
<div id="sample-box">
  <p>Có thể đọc trên trang.</p>
  <p hidden>Đang ẩn.</p>
</div>
~~~

~~~js
console.log(document.getElementById("sample-box").textContent);
// Chuỗi có cả "Có thể đọc trên trang." và "Đang ẩn.".
~~~

Nếu mục tiêu là trích xuất nội dung **được hiển thị**, không nên gọi `textContent` rồi cho rằng đã phản ánh chính xác điều người dùng đang nhìn thấy. Ngược lại, nếu cần sao chép dữ liệu văn bản bất kể CSS, việc dùng `innerText` có thể bỏ sót nội dung.

### 10.2. `textContent` không chép lại comment

~~~html
<p id="comment-example">A<!-- ghi chú -->B</p>
~~~

~~~js
const p = document.getElementById("comment-example");
console.log(p.textContent); // "AB"
console.log(p.childNodes.length); // 3: Text, Comment, Text
~~~

Comment vẫn là một node trong DOM nhưng không đóng góp vào giá trị `textContent` của phần tử cha.

### 10.3. `textContent` trên `Document` và trên `Element` khác nhau

~~~js
console.log(document.textContent);             // null
console.log(document.documentElement.textContent);
// Chuỗi từ các text node hậu duệ của phần tử html.
~~~

Với `Document`, `textContent` là `null` theo giao diện DOM. Muốn đọc text từ nội dung trang, thường bắt đầu từ **phần tử phù hợp**, ví dụ `document.querySelector("main")`, không đọc toàn bộ phần tử `html` rồi coi tất cả là chữ người dùng đang thấy. Text trong `style`, `script` hoặc vùng ẩn cũng có thể nằm trong cây con cần xét.

### 10.4. `innerHTML` không phải cách đặt văn bản người dùng

Giả sử người học nhập:

~~~text
<strong>Đây là ví dụ HTML</strong>
~~~

Nếu dùng:

~~~js
output.innerHTML = userProvidedText; // KHÔNG phù hợp với chuỗi chưa tin cậy.
~~~

trình duyệt diễn giải dấu thẻ thành **markup**; nội dung không còn là văn bản nguyên xi. Với dữ liệu chưa tin cậy, các chuỗi HTML phức tạp còn có thể dẫn tới **XSS**.

Đúng hơn khi mục tiêu là hiển thị những ký tự người dùng đã nhập:

~~~js
output.textContent = userProvidedText;
~~~

`textContent` tạo nội dung văn bản, không parse chuỗi ấy thành tag HTML. Nếu thực sự cần render HTML đến từ bên ngoài, cần thiết kế quy trình phân tích/sanitization và chính sách tin cậy riêng; **không dùng `innerHTML` trực tiếp**.

## 11. `nodeValue`, `data` và giá trị của điều khiển form

### 11.1. Dữ liệu của Text node

~~~html
<p id="greeting">Xin chào</p>
~~~

~~~js
const paragraph = document.getElementById("greeting");
const textNode = paragraph.firstChild;

console.log(textNode.nodeType);     // 3: Text
console.log(textNode.nodeValue);    // "Xin chào"
console.log(textNode.data);         // "Xin chào"
console.log(paragraph.nodeValue);   // null: Element
console.log(paragraph.textContent); // "Xin chào"
~~~

`Text` kế thừa các khả năng dữ liệu ký tự nên có `data`; `nodeValue` cũng phản ánh dữ liệu của Text node. Phần tử cha không có `nodeValue` là chuỗi nội dung; dùng `textContent` khi muốn kết hợp text của các node hậu duệ.

### 11.2. Giá trị nhập trên form không nên đọc bằng textContent

~~~html
<label for="full-name">Họ tên</label>
<input id="full-name" name="name" value="An">

<label for="notes">Ghi chú</label>
<textarea id="notes" name="notes">Bản nháp</textarea>
~~~

~~~js
const nameInput = document.getElementById("full-name");
const notes = document.getElementById("notes");

console.log(nameInput.value);   // Giá trị hiện tại của input
console.log(notes.value);       // Giá trị hiện tại của textarea
~~~

Một `<input>` thường không chứa text node con thể hiện giá trị người dùng nhập. Giá trị hiện tại nằm trong **state/property của điều khiển**, không phải trong `textContent` của nó.

Với `<textarea>`, nội dung text trong markup tạo **giá trị ban đầu/mặc định**, nhưng sau khi người dùng sửa ô, `textarea.value` mới phản ánh giá trị nhập hiện tại. Không lấy `textarea.textContent` làm nguồn cuối cùng cho dữ liệu người dùng vừa chỉnh sửa.

### 11.3. Text node có thể chứa Unicode

~~~html
<p id="unicode-text">Tiếng Việt: á, ộ, Đ; emoji: 😀.</p>
~~~

`Text` node giữ dữ liệu ký tự theo mô hình DOM sau khi trình duyệt giải mã tài liệu. Ở JavaScript, `String.length` đếm **UTF-16 code units**, không phải số ký tự người dùng thấy hay số byte UTF-8.

~~~js
console.log("😀".length);           // 2 UTF-16 code units
console.log(Array.from("😀").length); // 1 Unicode code point
~~~

Nếu cần đếm **byte UTF-8** để kiểm soát dữ liệu gửi server, dùng cách phù hợp như `TextEncoder`; không suy ra từ số lượng Text node hoặc thuộc tính `length` của JavaScript string.

## 12. Sửa DOM: thay văn bản khác với thay cấu trúc

JavaScript có thể cập nhật văn bản trong DOM mà không sửa file HTML nguồn.

### 12.1. Thay một text node trong phần tử

~~~html
<p id="status">Chưa bắt đầu.</p>
~~~

~~~js
const status = document.getElementById("status");
status.textContent = "Đã bắt đầu.";
~~~

Kết quả: phần tử `p` vẫn tồn tại, nhưng các node con của nó được thay bằng nội dung văn bản mới. Nếu trước đó phần tử có các con như `<strong>`, thao tác gán `textContent` cho **phần tử cha** sẽ làm mất những phần tử con ấy.

### 12.2. Khi muốn giữ ngữ nghĩa của phần tử con

~~~html
<p id="lesson-line">
  Trạng thái: <strong id="lesson-state">chưa bắt đầu</strong>.
</p>
~~~

~~~js
document.getElementById("lesson-state").textContent = "đang học";
~~~

Ở đây chỉ cập nhật `strong`. Phần `p` và văn bản xung quanh còn nguyên, nên cấu trúc đã được tác giả chọn vẫn giữ lại.

### 12.3. Tạo node mới an toàn

~~~js
const list = document.getElementById("lesson-list");

const item = document.createElement("li");
item.textContent = "DOM và cấu trúc tài liệu";
list.append(item);
~~~

Đoạn mã trên:

1. Tạo một `Element` tên `li`.
2. Gán nội dung văn bản bằng `textContent`.
3. Thêm li làm con cuối của danh sách.
4. Không parse chuỗi văn bản như HTML.

Với dữ liệu do người dùng cung cấp, dùng `textContent`/`createTextNode` hoặc các phương thức an toàn tương ứng là một cách phù hợp khi cần **hiển thị chữ**, không phải HTML.

### 12.4. Dùng `createTextNode()`

~~~js
const p = document.createElement("p");
const text = document.createTextNode("Ví dụ: <b>không phải thẻ</b>");

p.append(text);
document.querySelector("main").append(p);
~~~

Chuỗi `<b>không phải thẻ</b>` được hiển thị như **văn bản**, chứ không tạo phần tử `b`. Đây là khác biệt với hành động parse một chuỗi qua `innerHTML`.

### 12.5. `append` có thể di chuyển node đã tồn tại

~~~html
<ul id="first-list"><li id="shared-item">Mục A</li></ul>
<ul id="second-list"></ul>
~~~

~~~js
const item = document.getElementById("shared-item");
document.getElementById("second-list").append(item);
~~~

Mục A **được di chuyển** từ danh sách thứ nhất sang danh sách thứ hai. Một node DOM bình thường không thể đồng thời là node con của hai phần tử cha. Nếu cần một bản sao độc lập, hãy xem xét `cloneNode(true)` và các vấn đề liên quan ID/event listener; đừng cho rằng append một node cũ sẽ nhân đôi nó.

### 12.6. `replaceChildren` thay toàn bộ node con

~~~js
const help = document.getElementById("help-text");
help.replaceChildren(
  document.createTextNode("Hướng dẫn đã được cập nhật.")
);
~~~

Việc này **xóa cấu trúc con cũ**. Dùng đúng khi chủ đích là thay hẳn nội dung, không dùng vô ý trên một container đang có nhãn, liên kết hoặc điều khiển quan trọng.

## 13. Nhiều Text node liên tiếp và `Node.normalize()`

Một element có thể chứa hai hay nhiều Text node đứng cạnh nhau, dù nhìn trên màn hình giống một dòng chữ.

~~~js
const p = document.createElement("p");
p.append(document.createTextNode("Chào "));
p.append(document.createTextNode("bạn"));

console.log(p.childNodes.length); // 2 Text nodes
console.log(p.textContent);       // "Chào bạn"
~~~

### Gom các text node liền kề

~~~js
p.normalize();

console.log(p.childNodes.length); // 1 Text node
console.log(p.textContent);       // "Chào bạn"
~~~

`normalize()` gộp các Text node liền kề và loại bỏ những Text node rỗng trong cây con tương ứng. Nó **không thay đổi** thành phần nội dung văn bản nhìn thấy trong ví dụ đơn giản trên.

**Đừng nhầm `Node.normalize()` với `String.prototype.normalize("NFC")`**:

| API | Xử lý gì? |
| --- | --- |
| `node.normalize()` | Cấu trúc **Text node** trong cây DOM. |
| `text.normalize("NFC")` | Dãy **mã điểm Unicode** trong một chuỗi JavaScript. |

Hai API có cùng tên nhưng phục vụ hai mục tiêu khác nhau.

### Tách text node bằng `splitText()`

~~~js
const text = document.createTextNode("Chao ban");
const rest = text.splitText(5);

console.log(text.data); // "Chao "
console.log(rest.data); // "ban"
~~~

`splitText()` dùng vị trí theo **UTF-16 code units** của dữ liệu node. Khi xử lý Unicode phức tạp, không nên cắt bừa tại một chỉ số có thể nằm giữa surrogate pair hoặc grapheme cluster.

## 14. Duyệt văn bản trong một vùng bằng `TreeWalker`

Khi chỉ cần đọc nội dung text, có thể duyệt theo cây thay vì cố chia một chuỗi từ `innerHTML`.

~~~html
<article id="reading">
  <h2>Giới thiệu DOM</h2>
  <p>DOM giúp đọc <strong>cấu trúc</strong> của tài liệu.</p>
</article>
~~~

~~~js
const reading = document.getElementById("reading");

const walker = document.createTreeWalker(
  reading,
  NodeFilter.SHOW_TEXT
);

const result = [];
while (walker.nextNode()) {
  result.push(walker.currentNode.data);
}

console.log(result);
// Bao gồm text của heading, đoạn văn, strong và
// có thể cả khoảng trắng/xuống dòng trong markup.
~~~

`TreeWalker` giúp đi qua cây theo thứ tự tài liệu, với bộ lọc chọn loại node. Khi dùng `NodeFilter.SHOW_TEXT`, bạn nhận **Text node**, kể cả khi chúng nằm sâu trong các phần tử lồng nhau; không chỉ các Text node con trực tiếp.

### Lọc text chỉ có khoảng trắng

~~~js
const meaningfulText = result.filter((text) => text.trim() !== "");
console.log(meaningfulText);
~~~

Cách lọc này phù hợp cho một báo cáo quan sát **văn bản không rỗng** trong ví dụ. Tuy nhiên, không nên dùng nó để **xóa** các khoảng trắng khỏi DOM, vì một số khoảng trắng thực sự cần cho việc trình bày hoặc dữ liệu.

### Khi nào dùng querySelector?

Nếu mục đích là lấy **những phần tử nhất định**, thường đơn giản hơn:

~~~js
const headings = document.querySelectorAll("main h1, main h2, main h3");
for (const heading of headings) {
  console.log(heading.tagName, heading.textContent.trim());
}
~~~

`querySelectorAll` trả về các **Element** khớp selector, còn TreeWalker có thể duyệt những loại node khác nhau theo bộ lọc. Đừng dùng regex trên chuỗi HTML để suy ra cây node.

## 15. Khi nào DOM sẵn sàng để JavaScript truy vấn?

Script có thể chạy khi trình duyệt **chưa phân tích xong** toàn bộ HTML.

Ví dụ dễ lỗi:

~~~html
<head>
  <script>
    const title = document.getElementById("lesson-title");
    console.log(title); // Có thể null vì body chưa được parse.
  </script>
</head>
<body>
  <h1 id="lesson-title">Học DOM</h1>
</body>
~~~

### Cách 1: đặt script ở cuối body khi phù hợp

~~~html
<body>
  <h1 id="lesson-title">Học DOM</h1>

  <script>
    console.log(document.getElementById("lesson-title").textContent);
  </script>
</body>
~~~

Đến lúc script được thực thi theo thứ tự này, phần tử h1 phía trước đã được parser dựng.

### Cách 2: dùng script ngoài với `defer`

~~~html
<head>
  <script src="/js/lesson.js" defer></script>
</head>
~~~

Với **classic external script**, `defer` giúp script chạy sau khi HTML đã được phân tích, theo quy tắc tải script tương ứng. Đây là một lựa chọn phù hợp khi cần truy vấn DOM sau parse.

Các script `type="module"` có hành vi hoãn thực thi theo mặc định trong những tình huống thông thường; script `async` lại có thể thực thi khi tải xong, không tự chờ toàn bộ DOM.

### Cách 3: kiểm tra `document.readyState`

~~~js
function setup() {
  const title = document.getElementById("lesson-title");
  if (!title) return;

  console.log("Sẵn sàng đọc:", title.textContent);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setup, { once: true });
} else {
  setup();
}
~~~

Các trạng thái phổ biến:

| `document.readyState` | Ý nghĩa khái quát |
| --- | --- |
| `loading` | Tài liệu còn đang được phân tích. |
| `interactive` | HTML đã được phân tích; một số script hoãn có thể còn trong giai đoạn thực thi. |
| `complete` | Tài liệu và những tài nguyên theo điều kiện load đã hoàn thành tiến trình tải tương ứng. |

**Đừng nhầm `DOMContentLoaded` với “mọi ảnh/font/API đã sẵn sàng”.** Sự kiện này liên quan tới hoàn tất phân tích HTML và thực thi các script được hoãn phù hợp; không có nghĩa tất cả nội dung động từ API đã tải hoặc mọi hình ảnh đều xong.

### Progressive enhancement

HTML quan trọng nên có sẵn:

~~~html
<main>
  <h1 id="lesson-title">Học cấu trúc DOM</h1>
  <p>Đây là phần nội dung đọc được trước khi script chạy.</p>
  <a href="/lessons/dom">Mở bài đọc</a>
</main>
~~~

Script có thể bổ sung chức năng tra cứu node hoặc minh họa tương tác, nhưng **không cần dựng lại tiêu đề, đoạn mô tả và liên kết thiết yếu** chỉ để trang bắt đầu sử dụng được.

## 16. DOM tree, Shadow DOM, template và cây trợ năng

DOM có những trường hợp nâng cao khiến “thứ tự trong DOM” cần được nói chính xác theo **cây đang xét**.

### 16.1. Nội dung trong `<template>`

~~~html
<template id="card-template">
  <article>
    <h2>Tiêu đề mẫu</h2>
  </article>
</template>
~~~

Nội dung của template nằm trong một `DocumentFragment` tại `template.content` và **không tự hiển thị** như nội dung bình thường của trang.

~~~js
const template = document.getElementById("card-template");
console.log(template.content.nodeType); // 11: DocumentFragment
console.log(template.content.querySelector("h2").textContent);
// "Tiêu đề mẫu"
~~~

Nếu cần đưa mẫu vào giao diện, chương trình phải dùng template theo cơ chế phù hợp, ví dụ clone nội dung rồi chèn vào một container. Không coi việc node có mặt trong `template.content` là bằng chứng người dùng đã nhìn thấy nó.

### 16.2. Shadow DOM và slot

Một Web Component có thể tạo **Shadow DOM** với cây riêng gắn vào host. Ví dụ:

~~~html
<course-card>
  <h2 slot="title">HTML cơ bản</h2>
  <p>Nội dung khóa học.</p>
</course-card>
~~~

Nếu component gắn Shadow DOM chứa:

~~~html
<section>
  <slot name="title"></slot>
  <slot></slot>
</section>
~~~

thì `<slot>` có thể phân phối những con light DOM vào vị trí trình bày trong shadow tree.

Điểm quan trọng:

- `course-card` vẫn có **light DOM** với `h2` và `p`.
- Shadow root chứa cây giao diện riêng của component.
- Slotting ảnh hưởng tới **cây đã được phân phối/phẳng dùng khi hiển thị**, không đồng nghĩa các node light DOM đã bị chuyển hẳn vào shadow root.
- `courseCard.textContent` phản ánh văn bản trong cây light DOM của host theo quy tắc DOM; nó không phải bản mô tả đầy đủ mọi nội dung trong shadow tree.

**Không đồng nhất DOM tree, shadow tree, flattened tree và accessibility tree.** Chúng có quan hệ nhưng không phải một cấu trúc giống nhau từng node.

### 16.3. Accessibility tree không phải bản sao nguyên xi của DOM

Trong DevTools, **Accessibility** có thể thể hiện role, name, level và trạng thái theo ngữ nghĩa HTML/ARIA, đồng thời bỏ qua những node không có ý nghĩa trợ năng độc lập.

Ví dụ:

~~~html
<main>
  <h1>Học DOM</h1>
  <p hidden>Bản nháp chưa công bố.</p>
  <button type="button">Xem chi tiết</button>
</main>
~~~

- DOM có node `p[hidden]` và văn bản của nó.
- `main.textContent` có thể chứa chữ `Bản nháp chưa công bố.`.
- Phần tử `hidden` thường **không được hiển thị và không hiện diện như nội dung bình thường trong accessibility tree**.
- `button` có vai trò nút và cơ chế bàn phím native; một `div` chỉ có CSS giống nút không tự có các tính năng đó.

Mục tiêu không phải biến mọi Text node thành một node riêng trong accessibility tree. Mục tiêu là giữ **ngữ nghĩa, thứ tự đọc, tên điều khiển và trạng thái** đúng với người dùng.

## 17. Ví dụ HTML hoàn chỉnh: quan sát cây và thay đổi nội dung

Lưu toàn bộ ví dụ sau thành `dom-tree-demo.html` mã hóa UTF-8. Nội dung chính là HTML có ngữ nghĩa; JavaScript chỉ thêm chức năng quan sát/cập nhật. Nếu script không chạy, người học vẫn đọc được tiêu đề, đoạn giải thích, danh sách và liên kết.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành cây DOM, thứ tự tài liệu và Text node.">
  <title>Thực hành DOM tree</title>
  <style>
    body {
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    button { font: inherit; margin: 0.25rem; }
    pre {
      border: 1px solid #888;
      padding: 1rem;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#main-content">Đến nội dung chính</a>

  <header>
    <p>Thư viện WEB_HTML</p>
  </header>

  <main id="main-content">
    <h1>DOM tree và thứ tự tài liệu</h1>
    <p>
      Nội dung quan trọng này vẫn xuất hiện trước khi
      JavaScript tải xong.
    </p>

    <section aria-labelledby="phrase-heading">
      <h2 id="phrase-heading">Ví dụ text node</h2>
      <p id="phrase">Học <strong>DOM</strong> mỗi ngày.</p>
      <button id="inspect" type="button">Xem các node con</button>
      <button id="change" type="button">Đổi phần văn bản đầu</button>
    </section>

    <section aria-labelledby="list-heading">
      <h2 id="list-heading">Thứ tự các bước</h2>
      <ol id="lesson-steps">
        <li>Đọc cấu trúc HTML.</li>
        <li>Mở DevTools để xem DOM.</li>
      </ol>
      <button id="add-step" type="button">Thêm bước kiểm tra</button>
    </section>

    <section aria-labelledby="result-heading">
      <h2 id="result-heading">Kết quả quan sát</h2>
      <pre id="inspection-output">Chưa chạy thao tác kiểm tra.</pre>
      <p id="action-status" role="status"></p>
    </section>

    <section aria-labelledby="extra-heading">
      <h2 id="extra-heading">Ghi nhớ</h2>
      <details>
        <summary>Text node khác Element thế nào?</summary>
        <p>
          Text node chứa ký tự; Element cung cấp ngữ nghĩa
          và có thể chứa các node con.
        </p>
      </details>
      <p><a href="#phrase-heading">Quay về ví dụ text node</a></p>
    </section>
  </main>

  <footer>
    <p>Ví dụ không gửi dữ liệu lên server.</p>
  </footer>

  <script>
    const phrase = document.getElementById("phrase");
    const steps = document.getElementById("lesson-steps");
    const output = document.getElementById("inspection-output");
    const status = document.getElementById("action-status");

    function inspect() {
      const children = Array.from(phrase.childNodes);
      const lines = [
        "Tổng số node con: " + children.length,
        "Số Element con: " + phrase.children.length,
        "textContent: " + JSON.stringify(phrase.textContent),
        "Danh sách node con:"
      ];

      children.forEach((node, index) => {
        lines.push(
          index + ": " + node.nodeName +
          ", type=" + node.nodeType +
          ", value=" + JSON.stringify(node.nodeValue)
        );
      });
      output.textContent = lines.join("\n");
    }

    document.getElementById("inspect").addEventListener(
      "click", inspect
    );

    document.getElementById("change").addEventListener("click", () => {
      const first = phrase.firstChild;
      if (first && first.nodeType === Node.TEXT_NODE) {
        first.data = "Tìm hiểu ";
        status.textContent = "Đã đổi Text node đầu; thẻ strong vẫn còn.";
      }
      inspect();
    });

    document.getElementById("add-step").addEventListener("click", () => {
      const item = document.createElement("li");
      item.textContent = "Kiểm tra thứ tự DOM và khả năng tiếp cận.";
      steps.append(item);
      status.textContent = "Đã thêm một li ở cuối danh sách.";
    });
  </script>
</body>
</html>
~~~

### Những gì mẫu minh họa

1. Mã HTML ban đầu đã có nội dung có thể đọc, link có `href` và khối `<details>` hoạt động mà không cần script.
2. Nút **Xem các node con** hiển thị `Text`/`Element` và `nodeValue` của `p#phrase`.
3. Nút **Đổi phần văn bản đầu** chỉ sửa dữ liệu Text node `"Học "`; nó **không xóa `<strong>DOM</strong>`**.
4. Nút **Thêm bước kiểm tra** thêm một phần tử `li` ở cuối DOM order của danh sách.
5. `output.textContent` hiển thị kết quả như **văn bản**, không parse chuỗi thành markup.
6. `role="status"` dành cho phản hồi cập nhật động, còn ngữ nghĩa của heading, danh sách và nút vẫn do HTML native cung cấp.

### Thử trong ba trạng thái

| Trạng thái | Điều mong đợi |
| --- | --- |
| JavaScript và CSS hoạt động | Có thể nhấn nút, cập nhật DOM và xem kết quả; nội dung có kiểu trình bày. |
| JavaScript không hoạt động | Các nút demo không cập nhật nhưng tiêu đề, danh sách, liên kết và details vẫn đọc/dùng được. |
| CSS bị chặn | Nội dung còn theo thứ tự DOM; các heading, danh sách, liên kết và nút giữ ngữ nghĩa HTML. |

Trang là **bài thực hành**, không kết nối backend. Nếu ứng dụng thật cần lưu kết quả sau khi người dùng thêm mục, phải gửi yêu cầu riêng đến server và kiểm tra kết quả, không suy rằng `append()` đã lưu dữ liệu.

## 18. Kiểm tra DOM tree và thứ tự tài liệu bằng DevTools

### 18.1. Phân biệt “View Source” và “Elements”

Trên trang demo ở phần 17:

1. Mở **View Page Source** hoặc xem **Network → Response** của tài liệu HTML.
2. Xác định thẻ `p#phrase` chứa `Học <strong>DOM</strong> mỗi ngày.`.
3. Mở **DevTools → Elements/Inspector**.
4. Tìm `p#phrase`, mở rộng các node con và quan sát text nodes.
5. Bấm **Đổi phần văn bản đầu**.
6. Xem **Elements**: text node đầu đổi thành `Tìm hiểu `.
7. Xem lại **View Source**: nội dung HTML ban đầu vẫn là `Học `.

Kết luận: **HTML source không tự đổi theo DOM khi JavaScript thực hiện cập nhật cục bộ**.

### 18.2. In thông tin các node con

~~~js
const phrase = document.getElementById("phrase");

console.table(Array.from(phrase.childNodes, (node, index) => ({
  index,
  type: node.nodeType,
  name: node.nodeName,
  value: node.nodeValue,
  text: node.textContent
})));
~~~

Đọc kết quả:

- `nodeType === 3` chỉ Text node.
- `nodeType === 1` chỉ Element node.
- `nodeValue` của Element thường là `null`.
- `textContent` của Element có thể chứa văn bản từ các Text node hậu duệ.
- `nodeValue` của Text phản ánh chính dữ liệu node ấy.

### 18.3. Kiểm tra quan hệ cha–con

~~~js
const phrase = document.getElementById("phrase");
const strong = phrase.querySelector("strong");

console.log(strong.parentElement === phrase); // true
console.log(phrase.contains(strong));         // true
console.log(strong.firstChild.nodeType);      // 3
console.log(phrase.children.length);         // 1
~~~

`contains()` kiểm tra quan hệ bao chứa trong cây DOM, còn `parentElement`/`parentNode` giúp đi lên từng cấp.

### 18.4. So sánh thứ tự hai node

Cho:

~~~html
<section id="compare-order">
  <h2 id="first-heading">Bài 1</h2>
  <p id="second-paragraph">Nội dung bài 1.</p>
</section>
~~~

Kiểm tra:

~~~js
const first = document.getElementById("first-heading");
const second = document.getElementById("second-paragraph");

const relation = first.compareDocumentPosition(second);
const secondFollowsFirst = Boolean(
  relation & Node.DOCUMENT_POSITION_FOLLOWING
);

console.log(secondFollowsFirst); // true
~~~

`compareDocumentPosition()` cung cấp một tập cờ quan hệ giữa hai node. Ở đây `DOCUMENT_POSITION_FOLLOWING` có nghĩa node thứ hai nằm **sau** node thứ nhất theo thứ tự tài liệu. Với những node nằm ở cây khác nhau/không kết nối, kết quả còn có cờ khác; đừng dùng một phép so sánh duy nhất để suy ra một thứ tự có nghĩa giữa mọi cây độc lập.

### 18.5. Quan sát một thay đổi DOM bằng MutationObserver

~~~js
const target = document.getElementById("lesson-steps");

const observer = new MutationObserver((records) => {
  for (const record of records) {
    console.log("Kiểu thay đổi:", record.type);
    console.log("Node thêm:", record.addedNodes.length);
    console.log("Node xóa:", record.removedNodes.length);
  }
});

observer.observe(target, { childList: true });
// Sau đó bấm nút "Thêm bước kiểm tra" trên trang demo.

// Khi không cần quan sát nữa:
// observer.disconnect();
~~~

`MutationObserver` hữu ích khi cần biết **DOM đã bị thay đổi** bởi script hoặc một thành phần khác. Callback được hệ thống lên lịch theo cơ chế quan sát mutation, **không phải một lệnh gọi đồng bộ ngay trong từng thao tác append**.

Đừng dùng MutationObserver để lắng nghe mọi thay đổi trên toàn bộ trang nếu mục đích chỉ là một nút cụ thể; nó có thể làm tăng chi phí xử lý và khiến code khó bảo trì. Với một chức năng do mình tự viết, nhiều khi cập nhật thông tin ngay trong handler của chức năng đã đủ.

### 18.6. Kiểm tra thứ tự bàn phím

1. Dùng Tab đi qua liên kết “Đến nội dung chính”, nút **Xem các node con**, **Đổi phần văn bản đầu**, **Thêm bước kiểm tra** và các điều khiển tiếp theo.
2. Ghi lại thứ tự focus thực tế.
3. So sánh với thứ tự các phần tử trong DOM bằng Elements.
4. Tắt stylesheet: kiểm tra thứ tự focus có còn hợp lý và chỉ báo focus có nhìn thấy được không.
5. Tránh tự thêm `tabindex` dương chỉ để bù cho layout không thống nhất.
6. Kiểm tra `<details>` có thể mở/thu gọn bằng bàn phím trong môi trường mục tiêu.

**Lưu ý:** Không phải mọi nút DOM đều là một điểm Tab; Text node, đoạn văn hoặc phần tử bị vô hiệu hóa/ẩn theo cách phù hợp không tham gia focus như một nút native đang hoạt động.

### 18.7. Kiểm tra Accessibility Tree

Trong DevTools của các trình duyệt có phần **Accessibility**:

- Xem vai trò và cấp của heading `h1`, `h2`.
- Xem tên và vai trò của liên kết, button.
- Kiểm tra danh sách `ol`/`li` vẫn mang ngữ nghĩa danh sách.
- Kiểm tra vùng `role="status"` có truyền tải thông báo cập nhật phù hợp không.
- So sánh DOM chứa text node khoảng trắng với accessibility tree, nơi không nhất thiết hiển thị một mục riêng cho từng Text node.

**Không suy luận accessibility tree luôn là bản sao một–một của DOM.** Hãy xác định thông tin và thao tác người dùng thực sự có được.

## 19. Các tình huống dễ gây nhầm lẫn khi đọc hoặc thay đổi DOM

### 19.1. “Có text trong DOM” không có nghĩa đang hiển thị

~~~html
<p id="hidden-note" hidden>Ghi chú chưa công bố.</p>
~~~

~~~js
const note = document.getElementById("hidden-note");
console.log(note.textContent); // "Ghi chú chưa công bố."
~~~

Node còn tồn tại trong DOM, nhưng phần tử `hidden` thường không được trình bày và không đóng góp như nội dung hiển thị bình thường cho công nghệ hỗ trợ.

### 19.2. “Có nội dung trong template” không có nghĩa người dùng đã đọc được

~~~html
<template id="notice-template">
  <p>Thông báo sẽ được dựng sau.</p>
</template>
~~~

Nội dung của `template.content` là một cây node riêng chưa được hiển thị. Nếu script không chạy, người dùng không tự thấy thông báo đó. Với nội dung thiết yếu, hãy đặt thông tin thật **trực tiếp trong HTML ban đầu** hoặc có cơ chế fallback phù hợp.

### 19.3. Thứ tự HTML source có thể bị parser hiệu chỉnh

Ví dụ thiếu cấu trúc bảng phù hợp có thể khiến trình duyệt chèn `tbody`. Những lỗi lồng thẻ như đặt phần tử khối không hợp lệ trong `p` còn có thể khiến parser tự đóng `p` trước vị trí tác giả dự tính. Vì vậy, khi debug:

1. Đọc source để thấy ý định.
2. Đọc Elements để thấy **DOM parser thực sự dựng**.
3. Sửa HTML cho hợp lệ thay vì dựa vào quy tắc sửa lỗi ngầm.

### 19.4. Text node không giống “một từ”

Một Text node có thể chứa cả câu, một dấu cách, nhiều dòng hoặc chuỗi rỗng. Một câu nhìn thấy có thể được chia thành nhiều Text node nếu có tag lồng hoặc do JS tách.

~~~html
<p>Học <em>HTML</em> mỗi ngày.</p>
~~~

Một người đọc thấy một câu; DOM có Text node bên ngoài và bên trong `em`. Vì thế không thể dùng **số Text node** làm số từ hoặc số ký tự người đọc thấy.

### 19.5. `textContent` và giá trị biểu mẫu khác nhau

Người dùng nhập dữ liệu mới vào `<input>`/`<textarea>`; phần mềm cần đọc `value` của điều khiển, không mặc định `textContent` phản ánh state hiện tại.

### 19.6. Sửa DOM không đồng nghĩa server đã lưu

~~~js
document.getElementById("status").textContent = "Đã lưu.";
~~~

Chỉ là một thay đổi **giao diện cục bộ**. Nếu không có yêu cầu lưu tới server và kết quả xác nhận, câu “Đã lưu” có thể không đúng. Khi một thao tác cần persistence, phải xử lý nghiệp vụ riêng và chỉ báo thành công sau khi có bằng chứng thích hợp.

### 19.7. DOM order không bị thay đổi bởi CSS `order`

Các thuộc tính CSS có thể đảo bố cục, nhưng `nextElementSibling` và thứ tự node trong DOM **không được sắp lại**. Dùng thao tác DOM khi thực sự cần thay cấu trúc, chứ không chỉ dựa vào vị trí nhìn thấy.

### 19.8. Thao tác innerHTML có thể làm mất state hoặc handler

Nếu một container có nhiều nút và event listener được gắn vào các node con, việc thay toàn bộ `container.innerHTML` có thể **loại bỏ các node cũ**, khiến những listener gắn trực tiếp trên node cũ không còn áp dụng cho node mới.

Do đó:

- Nếu chỉ đổi nhãn, hãy cập nhật phần tử text phù hợp.
- Nếu thêm một mục, cân nhắc `createElement` và `append`.
- Nếu thay cả cấu trúc, cần tính đến focus, state, listener và an toàn dữ liệu.

### 19.9. DOM mutation có thể ảnh hưởng thứ tự focus

Nếu JS chuyển một nút hoặc liên kết sang vị trí khác, thứ tự DOM thay đổi thật. Khi đó thứ tự focus cũng có thể thay đổi. Cần kiểm tra lại khả năng điều hướng và phục hồi focus phù hợp khi giao diện cập nhật.

## 20. Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao chưa đúng? | Cách làm phù hợp |
| --- | --- | --- |
| Coi `document` và `<html>` là một node. | Document là root đối tượng; html là documentElement. | Dùng `document.documentElement` khi cần element gốc. |
| Coi mọi node trong DOM đều là thẻ HTML. | Có Text, Comment, DocumentType, Fragment… | Quan sát `nodeType` và `nodeName`. |
| Coi `href` và `id` là các phần tử con. | Thuộc tính không phải childNodes bình thường. | Dùng `getAttribute()` hoặc property tương ứng. |
| Dùng `firstChild` và giả định luôn là Element. | Có thể là text/comment. | Dùng `firstElementChild` khi cần Element. |
| Dùng `childNodes.length` làm số phần tử con. | Nó gồm whitespace Text/Comment. | Dùng `children.length` khi chỉ đếm Element. |
| Nghĩ text node khoảng trắng là phần tử vô nghĩa cần xóa. | Khoảng trắng có thể tác động hiển thị/dữ liệu. | Quan sát trước, tránh xóa hàng loạt. |
| Giả định `querySelectorAll` tự cập nhật theo DOM. | Kết quả thường là NodeList **static**. | Query lại hoặc dùng collection live phù hợp. |
| Lặp collection live rồi xóa node mà không tính đổi chỉ số. | Collection thay đổi trong khi lặp. | Tạo snapshot bằng `Array.from()` khi cần. |
| Coi CSS `order` là cách thay thứ tự tài liệu. | DOM order không bị CSS sắp lại. | Sắp HTML theo logic trước. |
| Dùng `tabindex` dương để sửa thứ tự Tab. | Dễ tạo thứ tự focus khó dự đoán. | Chỉnh DOM và để điều khiển native theo mặc định. |
| Coi View Source là DOM đang chạy. | JS và parser có thể làm DOM khác source. | Xem cả Network/Source và Elements. |
| Đọc `document.textContent` và mong nhận toàn trang. | Giá trị của Document là `null`. | Chọn element vùng cần đọc. |
| Coi `element.nodeValue` luôn là chữ bên trong. | `nodeValue` của Element thường là null. | Dùng `textContent` hoặc đọc Text node. |
| Coi `textContent` là văn bản hiển thị. | Nó gồm text ở vùng ẩn và khoảng trắng gốc. | Phân biệt với `innerText`, CSS, accessibility tree. |
| Dùng `innerText` cho mọi dữ liệu chuỗi. | Nó phụ thuộc hiển thị/layout. | Dùng `textContent` khi cần dữ liệu ký tự DOM. |
| Dùng `innerHTML` để hiển thị input người dùng. | Parse markup chưa tin cậy có thể gây XSS. | Dùng `textContent`/`createTextNode`. |
| Gán `p.textContent` rồi ngạc nhiên `strong` biến mất. | Gán textContent thay các node con. | Chỉ cập nhật text của phần tử cần sửa. |
| Dùng `input.textContent` để lấy dữ liệu đang gõ. | Giá trị input nằm ở `value`. | Đọc `input.value`. |
| Dùng `textarea.textContent` làm giá trị hiện tại. | Nội dung text ban đầu khác state đã nhập. | Đọc `textarea.value`. |
| Nghĩ `append(existingNode)` tạo một bản sao. | Node hiện có bị chuyển chỗ. | Dùng `cloneNode` khi thật sự cần sao chép. |
| Nhầm `node.normalize()` với Unicode NFC. | Một bên xử lý Text node, bên kia xử lý chuỗi Unicode. | Chọn API theo đúng mục tiêu. |
| Truy vấn phần tử ở đầu head khi body chưa parse. | DOM mục tiêu có thể chưa tồn tại. | Dùng defer/module hoặc thời điểm DOM sẵn sàng. |
| Coi DOMContentLoaded là mọi ảnh/API đã xong. | Sự kiện không bảo đảm dữ liệu động/tài nguyên ngoài đã sẵn sàng. | Theo dõi trạng thái nguồn dữ liệu riêng. |
| Coi DOM là bản sao một–một của accessibility tree. | Cây trợ năng biểu diễn ngữ nghĩa/khả năng tương tác, có thể lọc node. | Kiểm tra Accessibility/keyboard thực tế. |
| Xây toàn bộ nội dung bằng JS, HTML ban đầu rỗng. | Script lỗi thì trang thiếu thông tin thiết yếu. | Nội dung, heading, link native có sẵn trong HTML. |

## 21. Bài tập thực hành

### Bài 1: Vẽ cây DOM

Cho HTML:

~~~html
<section id="news"><h2>Tin mới</h2><p>Học <strong>HTML</strong>.</p></section>
~~~

**Yêu cầu:** Vẽ cây Element/Text bên trong `section`. Đếm số Element con **trực tiếp** của section và số Text node **trực tiếp** của p. Bỏ qua những text node khoảng trắng ngoài đoạn một dòng.

### Bài 2: `childNodes` hay `children`?

~~~html
<ul id="topics">
  <li>DOM</li>
  <li>HTML</li>
</ul>
~~~

**Yêu cầu:** Dự đoán `topics.children.length`; giải thích vì sao `topics.childNodes.length` thường lớn hơn và vì sao không nên hardcode chỉ số text node khoảng trắng.

### Bài 3: `firstChild` và `firstElementChild`

~~~html
<div id="wrapper">
  <p>Nội dung.</p>
</div>
~~~

**Yêu cầu:** Giải thích vì sao `wrapper.firstChild` có thể là một Text node, còn `wrapper.firstElementChild` là `p`.

### Bài 4: Đọc văn bản từ DOM

~~~html
<p id="sentence">Tìm hiểu <em>DOM</em> nhé.</p>
~~~

**Yêu cầu:** Viết JavaScript lấy toàn bộ nội dung văn bản trong đoạn `p` mà không nhận markup `<em>`. Tại sao `nodeValue` của `p` không cho kết quả tương tự?

### Bài 5: Comment và hidden

~~~html
<div id="notice">A<!-- ghi chú --><span hidden>B</span>C</div>
~~~

**Yêu cầu:** Dự đoán nội dung ký tự của `notice.textContent`. Comment có được cộng vào không? Vì sao điều người dùng nhìn thấy có thể khác?

### Bài 6: CSS đảo vị trí

Cho hai liên kết theo thứ tự source A rồi B; CSS dùng `order` để hiển thị B trên A.

**Yêu cầu:** HTML DOM order có đổi không? Khi kiểm tra bàn phím và trình đọc màn hình, cần lưu ý điều gì? Đề xuất phương án sửa nếu việc đảo thứ tự gây nhầm lẫn.

### Bài 7: Sửa text mà không mất thẻ con

~~~html
<p id="progress">Tiến độ: <strong id="percent">20%</strong>.</p>
~~~

**Yêu cầu:** Viết JS đổi `20%` thành `50%` mà vẫn giữ `strong`. Điều gì xảy ra nếu gán `progress.textContent = "Tiến độ: 50%"`?

### Bài 8: Tạo danh sách an toàn

Một người học nhập chuỗi `"<img src=x>"` như tên chủ đề. Trang cần hiển thị chính xác chuỗi đó trong một mục danh sách, **không tạo ảnh**.

**Yêu cầu:** Viết JavaScript dùng `createElement` và `textContent` để thêm li vào `ul#topics`.

### Bài 9: Phân biệt live và static

~~~js
const host = document.getElementById("host");
const live = host.children;
const fixed = host.querySelectorAll("p");
~~~

Giả sử host có đúng hai phần tử p, sau đó ứng dụng append một p thứ ba.

**Yêu cầu:** Dự đoán `live.length` và `fixed.length` trước/sau append. Nêu cách tạo một mảng snapshot các Element con.

### Bài 10: `Node.normalize()` khác Unicode normalization

Một phần tử `p` có hai Text node liên tiếp:

~~~js
const p = document.createElement("p");
p.append(document.createTextNode("Xin "));
p.append(document.createTextNode("chào"));
~~~

**Yêu cầu:** Dự đoán `p.childNodes.length` trước/sau `p.normalize()` và `p.textContent`. Sau đó giải thích vì sao đây không phải NFC/NFD.

### Bài 11: Source khác DOM

HTML:

~~~html
<table><tr><td>A</td></tr></table>
~~~

**Yêu cầu:** Trình duyệt HTML có thể thêm node nào khi parse? Tại sao một số node trong Elements có thể không xuất hiện tường minh trong View Source?

### Bài 12: Lỗi “Đã lưu” khi mới sửa DOM

Một script chạy:

~~~js
document.getElementById("save-status").textContent = "Đã lưu trên máy chủ.";
~~~

nhưng không gửi request nào.

**Yêu cầu:** Chỉ ra sai lầm về trạng thái tài liệu và đề xuất cách thông báo chính xác hơn.

### Bài 13: Thời điểm chạy script

Một script ở đầu `head` chạy `document.querySelector("#submit")` và nhận `null`, còn nút `#submit` nằm ở gần cuối body.

**Yêu cầu:** Giải thích vì sao có thể xảy ra và đề xuất hai cách đảm bảo script chỉ truy vấn sau khi nút đã được parser dựng.

### Bài 14: Kịch bản không JavaScript

Thiết kế một trang bài học chỉ có:

~~~html
<main id="app"></main>
<script src="/js/render-course.js"></script>
~~~

**Yêu cầu:** Viết lại HTML cơ bản gồm h1, p và liên kết có href để người dùng vẫn đọc và điều hướng khi mã JS chưa tải. Mô tả phần nào có thể được JS tăng cường.

## 22. Tự đối chiếu bài tập

**Bài 1:** Cây:

~~~text
section#news
├── h2
│   └── Text("Tin mới")
└── p
    ├── Text("Học ")
    ├── strong
    │   └── Text("HTML")
    └── Text(".")
~~~

Section có **2 Element con trực tiếp** là h2 và p; p có **2 Text node trực tiếp** là `"Học "` và `"."`, cùng một strong Element con.

**Bài 2:** `children.length` bằng **2** vì có hai li. `childNodes` còn gồm các Text node xuống dòng/thụt lề, nên thường lớn hơn 2. Số/chỗ đặt khoảng trắng phụ thuộc HTML thực; không hardcode chỉ số rồi coi chúng luôn ổn định.

**Bài 3:** Sau thẻ mở `div` có dấu xuống dòng/khoảng trắng; parser có thể tạo Text node trước p. `firstElementChild` bỏ qua Text/Comment và lấy phần tử p.

**Bài 4:**

~~~js
const sentence = document.getElementById("sentence");
console.log(sentence.textContent); // "Tìm hiểu DOM nhé."
~~~

`sentence.nodeValue` là `null` vì sentence là Element; `textContent` kết hợp văn bản từ các Text node hậu duệ.

**Bài 5:** `notice.textContent` là `"ABC"`. Comment không đóng góp vào textContent; chữ B trong span vẫn có trong DOM nhưng do `hidden` nên thường không được hiển thị như văn bản bình thường.

**Bài 6:** CSS `order` không đổi DOM order. Thứ tự Tab và cách duyệt bằng công nghệ hỗ trợ thường tiếp tục liên quan tới cấu trúc logic, không được giả định giống thứ tự CSS. Nên đặt các liên kết trong **thứ tự HTML có nghĩa**; chỉ đổi trình bày nếu không làm luồng thao tác mâu thuẫn.

**Bài 7:**

~~~js
document.getElementById("percent").textContent = "50%";
~~~

Cách này giữ lại strong và đoạn văn xung quanh. Nếu gán `progress.textContent`, các con cũ của p, gồm cả strong, bị thay bằng nội dung text mới.

**Bài 8:**

~~~js
const topics = document.getElementById("topics");
const item = document.createElement("li");
item.textContent = "<img src=x>";
topics.append(item);
~~~

Chuỗi hiển thị như chữ, không được parse thành phần tử img.

**Bài 9:** Trước khi thêm: `live.length` và `fixed.length` đều **2**. Sau khi thêm p thứ ba: `live.length` là **3**, `fixed.length` vẫn **2**. Snapshot:

~~~js
const snapshot = Array.from(host.children);
~~~

**Bài 10:** Trước `normalize()`: **2 Text node**; sau: **1 Text node**. `p.textContent` vẫn `"Xin chào"`. `Node.normalize()` xử lý **cấu trúc node**, còn NFC/NFD xử lý **chuỗi mã điểm Unicode**.

**Bài 11:** HTML parser thường tạo `tbody` để bao quanh tr. DevTools Elements hiển thị **DOM sau parse**, không phải bản sao nguyên xi những token tag đã viết trong source.

**Bài 12:** Cập nhật một Text node trong DOM không chứng minh server đã nhận/lưu dữ liệu. Nếu chỉ sửa giao diện, nên nói “Đã cập nhật bản xem trước” hoặc thông báo chính xác tương tự. Chỉ báo đã lưu sau khi quy trình gửi/lưu có kết quả xác nhận phù hợp.

**Bài 13:** Script có thể chạy trước khi parser gặp nút trong body. Hai phương án: (1) đặt script phù hợp sau phần tử mục tiêu gần cuối body; (2) dùng external classic script với `defer` hoặc cơ chế đợi `DOMContentLoaded` thích hợp. Không cần đợi toàn bộ ảnh tải xong để query một nút đã parse.

**Bài 14 – một phương án:**

~~~html
<main id="app">
  <h1>Học DOM trong HTML</h1>
  <p>
    DOM là cây các node được trình duyệt tạo từ tài liệu
    để biểu diễn cấu trúc và nội dung.
  </p>
  <a href="/lessons/dom-intro">Đọc bài giới thiệu DOM</a>
</main>
<script src="/js/enhance-course.js" defer></script>
~~~

JavaScript có thể bổ sung ví dụ tương tác, tìm kiếm hoặc trạng thái mới. Nhưng h1, p và liên kết đã có ngay trong HTML. Đường dẫn minh họa phải tồn tại trong ứng dụng thật.

## 23. Checklist trước khi xuất bản

- [ ] HTML có `<!doctype html>`, phần tử `html`, cấu trúc `head`/`body` phù hợp.
- [ ] Các tiêu đề, đoạn văn, liên kết, bảng và form dùng phần tử HTML đúng ngữ nghĩa.
- [ ] Hiểu `document` và `document.documentElement` là hai node/đối tượng khác nhau.
- [ ] Không đồng nhất Element với mọi Node; đã phân biệt Text, Comment, DocumentType, Fragment.
- [ ] Thuộc tính của phần tử không bị hiểu nhầm là các node con bình thường.
- [ ] Đã dùng `children`/`firstElementChild` khi yêu cầu thật sự là truy vấn Element.
- [ ] Đã dùng `childNodes`/`firstChild` khi muốn quan sát cả text/comment.
- [ ] Đã kiểm tra text node khoảng trắng do xuống dòng/thụt lề trong source.
- [ ] Không xóa khoảng trắng bừa bãi khỏi nội dung `pre`, văn bản hoặc dữ liệu có ý nghĩa.
- [ ] Biết `querySelectorAll` thường là snapshot static và các collection như `children` là live.
- [ ] Đã kiểm tra thứ tự DOM có ý nghĩa theo trình tự đọc và công việc của người dùng.
- [ ] Không đảo thứ tự nội dung quan trọng chỉ bằng CSS `order` rồi giả định Tab/đọc màn hình tự đổi theo.
- [ ] Không dùng `tabindex` dương để vá DOM order thiếu logic.
- [ ] Đã phân biệt View Source/HTTP response với DOM hiện tại trong Elements.
- [ ] Biết parser có thể tạo thêm node như `tbody` hoặc điều chỉnh cấu trúc HTML sai.
- [ ] Hiểu text node là dữ liệu ký tự, không nhất thiết bằng một từ/một chữ/một dòng.
- [ ] Đã phân biệt `textContent`, `innerText`, `innerHTML`, `nodeValue` theo mục đích.
- [ ] Không dùng `innerHTML` trực tiếp với chuỗi chưa tin cậy.
- [ ] Các điều khiển form được đọc qua state/property phù hợp như `value` thay vì suy từ textContent.
- [ ] Khi đổi văn bản, không vô tình xóa thẻ con có ngữ nghĩa hoặc làm mất event listener/state.
- [ ] Hiểu `append(existingNode)` di chuyển node và `replaceChildren` thay toàn bộ node con.
- [ ] Không nhầm `Node.normalize()` với chuẩn hóa Unicode NFC/NFD.
- [ ] Script truy vấn DOM được chạy sau khi các phần tử đích đã được phân tích.
- [ ] Không coi `DOMContentLoaded` là dấu hiệu mọi ảnh, font và API đã có dữ liệu.
- [ ] Không đồng nhất DOM, Shadow DOM, flattened tree và accessibility tree.
- [ ] Đã kiểm tra bằng DevTools, Console, bàn phím, và công nghệ hỗ trợ khi phù hợp.
- [ ] Nội dung thiết yếu, heading và link có sẵn trong HTML trước khi JS tải xong.
- [ ] Khi CSS/JS/tài nguyên ngoài gặp lỗi, trang vẫn đọc được và còn đường điều hướng có ý nghĩa.
- [ ] Không tuyên bố dữ liệu đã lưu lên server nếu chỉ sửa DOM cục bộ.

**Ghi nhớ:** **HTML source là đầu vào; DOM là cây node mà trình duyệt dựng và ứng dụng có thể thay đổi.** Thứ tự DOM thể hiện cấu trúc logic của tài liệu, còn CSS có thể tạo bố cục nhìn khác. Nội dung văn bản được lưu trong những **Text node**, không nhất thiết trùng ranh giới thẻ, dòng hiển thị hay từng chữ người dùng thấy. Hãy chọn đúng API đọc/sửa DOM và giữ HTML có ngữ nghĩa, để trang WEB_HTML vẫn dễ tiếp cận và dùng được khi tài nguyên tải chậm hoặc gặp lỗi.
