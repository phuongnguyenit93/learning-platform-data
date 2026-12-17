# Phân biệt văn bản cần hiển thị với markup được phép phân tích

Một nền tảng học tập hiển thị nhận xét của người học. Người dùng nhập nội dung:

```text
Tôi muốn học <strong>HTML</strong> trước khi học CSS.
```

Có ít nhất **hai cách hiểu hoàn toàn khác nhau**:

- **Văn bản cần hiển thị:** người dùng muốn nhìn thấy chính các ký tự `<`, `strong`, `>`. Trình duyệt cần hiển thị nguyên chuỗi, **không tạo thẻ `strong`**.
- **Markup được phép phân tích:** sản phẩm có chức năng soạn nội dung định dạng, cho phép đoạn `<strong>HTML</strong>` thật sự trở thành phần tử HTML dùng để nhấn mạnh. Khi đó ứng dụng cần **định nghĩa một tập HTML được phép**, kiểm tra và loại bỏ những cấu trúc nguy hiểm trước khi đưa vào DOM sống.

Sự khác biệt không nằm ở việc chuỗi “có vẻ giống HTML” hay không. Nó nằm ở **hợp đồng dữ liệu, mức độ tin cậy của nguồn và API nhận dữ liệu**.

So sánh:

```js
const value = "Tôi muốn học <strong>HTML</strong> trước CSS.";
const target = document.querySelector("#ket-qua");

// Cách 1: hiển thị như văn bản.
target.textContent = value;

// Cách 2: yêu cầu HTML parser phân tích chuỗi.
// KHÔNG làm vậy với đầu vào không tin cậy!
target.innerHTML = value;
```

Với `textContent`, phần `<strong>` xuất hiện như chữ. Với `innerHTML`, HTML parser tạo một phần tử `strong` trong DOM. Nếu đầu vào đến từ người dùng, URL, API, tệp nhập, dữ liệu lưu trữ hoặc dịch vụ thứ ba, việc sử dụng `innerHTML` mà không có chính sách an toàn có thể mở đường cho **cross-site scripting (XSS)** và các hành vi ngoài ý muốn.

**Nguyên tắc trung tâm:**

> Nếu nghiệp vụ chỉ cần **văn bản**, sử dụng API xử lý văn bản. Chỉ dùng API **phân tích HTML** khi nghiệp vụ thực sự cho phép markup và đã thiết lập ranh giới an toàn phù hợp.

Bài học thuộc chương **Ranh giới bảo mật**, mô-đun **WEB_HTML**. Mục tiêu rộng hơn của mô-đun là xây tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách parser tạo DOM và cách nội dung tiếp tục sử dụng được khi CSS, JavaScript, ảnh hoặc kết nối mạng gặp lỗi. Tên phần tử, nhãn form, đường dẫn và nội dung cốt lõi vẫn cần đúng ngay cả khi tính năng rich text được bổ sung.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **plain text**, **HTML source**, **DOM node**, **HTML đã được làm sạch** và **văn bản được trình bày trên màn hình**.
2. Xác định nguồn dữ liệu đáng tin cậy đến mức nào và nơi nào là **ranh giới giữa dữ liệu với cú pháp có thể thực thi**.
3. Dùng `textContent`, `createTextNode()`, `createElement()` và `append()` để hiển thị dữ liệu như văn bản.
4. Hiểu vì sao `innerHTML`, `outerHTML`, `insertAdjacentHTML()` và `document.write()` là những **HTML-parsing sinks** cần kiểm soát.
5. Không nhầm HTML parser với **validator** hoặc **sanitizer**.
6. Chọn đúng cách xử lý cho nội dung trong **HTML text**, **HTML attribute**, **URL**, **CSS** và **JavaScript**.
7. Biết vì sao gọi `setAttribute()` hoặc gán `href` từ dữ liệu tùy ý không tự động an toàn trong mọi ngữ cảnh.
8. Thiết kế rich text với **allowlist**, sanitizer và quy trình kiểm tra URL phù hợp.
9. Nhận biết vai trò và giới hạn của **HTML Sanitizer API**, **Trusted Types**, **CSP** và thư viện làm sạch được bảo trì.
10. Hiểu rằng `DOMParser`, `template` và document tách biệt **không tự làm dữ liệu an toàn** để chèn vào trang hoạt động.
11. Giữ form, heading, link và nội dung có ngữ nghĩa khi JavaScript lỗi; không để phòng chống XSS phá hỏng khả năng tiếp cận.
12. Tự sửa một màn hình bình luận đang dùng HTML-parsing sink sai và kiểm thử các chuỗi chứa ký tự đặc biệt.
13. Giải thích các lỗi phổ biến như **double encoding**, xử lý regex, nhầm escaping với sanitization và tái đưa dữ liệu đã làm sạch vào ngữ cảnh khác.

## 2. Ba loại nội dung thường gặp trong ứng dụng HTML

Đừng đánh đồng mọi chuỗi có dấu ngoặc nhọn với một đối tượng HTML.

| Dữ liệu | Ví dụ | Mục đích đúng |
| --- | --- | --- |
| **Văn bản thuần** | `Học <strong>HTML</strong>` | Hiển thị ký tự nguyên văn; không tạo tag |
| **Markup cố định do ứng dụng kiểm soát** | `<p><strong>Xin chào</strong></p>` trong template đã kiểm soát | Trình duyệt phân tích như HTML có ngữ nghĩa |
| **Rich HTML từ nguồn không tin cậy** | Nội dung CMS hoặc trình soạn bài của người dùng | Chỉ phân tích/render sau khi kiểm soát và làm sạch theo chính sách |

Trong ứng dụng thực, còn có **Markdown**, **JSON**, **XML**, **SVG**, **URL**, **CSS** và những định dạng khác. Mỗi định dạng có quy tắc parser riêng.

Ví dụ Markdown:

```text
**HTML** là nền tảng.
```

Bản thân chuỗi Markdown không phải HTML. Nếu ứng dụng chuyển nó thành:

```html
<p><strong>HTML</strong> là nền tảng.</p>
```

thì **đầu ra HTML của bộ chuyển đổi vẫn cần được coi là nội dung có nguồn gốc từ người dùng**, trừ khi quy trình chuyển đổi và sanitization bảo đảm chính sách được duy trì.

### Khi nào cần phân tích markup?

Một ứng dụng có thể thật sự cần cho phép:

- `<strong>`, `<em>` để nhấn mạnh.
- `<p>`, `<ul>`, `<ol>`, `<li>` để trình bày.
- `<a href="...">` với đường dẫn được kiểm tra.
- `<code>`, `<pre>` cho ví dụ lập trình.
- Một tập thẻ `<h2>`–`<h4>` khi có quy tắc cấp heading rõ ràng.

Nhưng **cho phép một số tag** không đồng nghĩa cho phép mọi attribute, mọi URL, iframe, script, style, sự kiện hoặc nội dung nhúng.

## 3. Ranh giới tin cậy: nguồn, xử lý, đích sử dụng

Hãy hình dung một luồng dữ liệu:

```text
Nguồn: form / query URL / API / CMS / dữ liệu lưu trữ
                  |
                  v
     Kiểu dữ liệu + kiểm tra nghiệp vụ
                  |
                  v
       Đã quyết định là text hay HTML?
            /                    \
          TEXT                  RICH HTML
           |                       |
           v                       v
  textContent/DOM text      Sanitization theo policy
           |                       |
           |                 TrustedHTML nếu cần
           |                       |
           v                       v
      Text node             HTML parsing sink
            \                    /
             \                  /
                     DOM
                      |
             Render + accessibility
```

Điểm quan trọng nhất là **đích sử dụng** (*sink*). Một chuỗi được lưu trong cơ sở dữ liệu không tự trở thành “trusted HTML” chỉ vì server đã lưu nó một lần.

Một tên hiển thị có thể đi qua:

```text
Form nhập tên
   → server nhận và lưu
   → API trả JSON
   → JavaScript nhận chuỗi
   → giao diện hiển thị tên
```

Ở bước cuối, tên **vẫn là dữ liệu**, không được biến thành HTML bằng `innerHTML`. Đây là ví dụ của **stored XSS risk** khi dữ liệu không tin cậy được đọc lại rồi đưa vào sink phân tích HTML.

### “Nguồn nội bộ” vẫn có thể mang dữ liệu không tin cậy

Một API cùng origin có thể trả bình luận người dùng. Một CMS do nhân viên chỉnh sửa có thể chứa nội dung bị copy từ nguồn ngoài. Một biến môi trường, bản dịch, đường dẫn hoặc kết quả tìm kiếm có thể chứa ký tự đặc biệt. Phân loại theo **nội dung và quyền kiểm soát**, không chỉ theo tên máy chủ.

## 4. HTML parser không phải bộ lọc an toàn

Khi trình duyệt nhận `text/html`, HTML parser chuyển markup thành DOM theo thuật toán xác định. Nó biết thẻ nào là void, khi nào phải tự đóng `p`, khi nào chèn `tbody` và xử lý cú pháp sai.

**Nhưng HTML parser không biết sản phẩm cho phép người dùng tạo nút, ảnh, form hay script hay không.**

```html
<!-- Một chuỗi HTML hợp lệ về cú pháp không mặc nhiên an toàn -->
<p>Nội dung bài học</p>
<a href="https://example.org">Tài liệu tham khảo</a>
```

Một HTML fragment có thể được parser chấp nhận nhưng chứa thuộc tính sự kiện, URL có cơ chế không mong muốn, form giả mạo hoặc yếu tố giao diện gây nhầm lẫn. **Parse thành công không chứng minh tính an toàn, hợp lệ nghiệp vụ hay khả năng tiếp cận.**

Phân biệt:

| Công cụ/quá trình | Làm gì? | Không tự bảo đảm |
| --- | --- | --- |
| HTML parser | Chuyển chuỗi HTML thành node DOM | Không lọc XSS |
| Conformance checker | Báo lỗi chuẩn HTML | Không chứng minh an toàn |
| Server-side validation | Kiểm tra quy tắc dữ liệu/nghiệp vụ | Không tự escape mọi output |
| HTML sanitizer | Loại bỏ/điều chỉnh HTML không được phép theo policy | Không thay thế mọi kiểm tra URL/ngữ cảnh sau xử lý |
| Contextual encoding | Biểu diễn dữ liệu an toàn trong **ngữ cảnh xuất cụ thể** | Không tự biến rich HTML thành tập thẻ được phép |
| CSP/Trusted Types | Thiết lập lớp phòng vệ và kiểm soát sink | Không tự nhận biết mọi chính sách nội dung của ứng dụng |

Không có một bước duy nhất thay cho tất cả các lớp trên.

## 5. `textContent`: lựa chọn mặc định cho văn bản

Ví dụ đơn giản:

```html
<p id="loi-chao"></p>
```

```js
const userName = "Mai <HTML> & CSS";
const target = document.querySelector("#loi-chao");

target.textContent = userName;
```

Người dùng nhìn thấy các ký tự:

```text
Mai <HTML> & CSS
```

DOM bên trong `p` chứa một **text node**, không có phần tử `HTML` được tạo từ chuỗi.

`textContent` không gọi HTML parser trên giá trị đưa vào. Đây là lựa chọn phù hợp cho:

- Tên người học, tên bài, đoạn bình luận plain text.
- Thông báo trạng thái và lỗi từ API.
- Kết quả tìm kiếm và dữ liệu bảng.
- URL muốn **hiển thị như chữ**.
- Đoạn ví dụ code cần hiển thị nguyên văn trong `code` hoặc `pre`.
- Văn bản của nút, heading, link đã được tạo bằng DOM API.

### Khi có xuống dòng

`textContent` giữ ký tự xuống dòng trong text node, nhưng cách hiển thị phụ thuộc CSS và quy tắc khoảng trắng. Nếu cần giữ dòng khi hiển thị bình luận plain text:

```html
<p id="comment" class="comment-text"></p>
```

```css
.comment-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
```

```js
document.querySelector("#comment").textContent =
  "Dòng một\nDòng hai <không phải tag>";
```

**Không đổi sang `innerHTML` + `<br>` bằng phép thay chuỗi** chỉ để hỗ trợ newline; `white-space: pre-wrap` có thể giải quyết yêu cầu trình bày mà không mở ranh giới HTML.

## 6. `createTextNode()`, `append()` và `replaceChildren()`

Ngoài `textContent`, DOM API còn cho phép tạo node rõ ràng.

```js
const output = document.querySelector("#output");
const message = "Bài <mới> đã xuất bản.";

const text = document.createTextNode(message);
output.replaceChildren(text);
```

Khi cần kết hợp một đoạn **markup cố định** với dữ liệu text:

```js
const line = document.createElement("p");
const strong = document.createElement("strong");

strong.textContent = "Trạng thái: ";
line.append(strong);
line.append(document.createTextNode("Đã nhận <bản thảo>"));
document.querySelector("#output").replaceChildren(line);
```

Kết quả DOM:

```html
<p>
  <strong>Trạng thái: </strong>
  Đã nhận &lt;bản thảo&gt;
</p>
```

Lưu ý đoạn HTML ở trên là **serialization để giải thích**, không nhất thiết là chuỗi byte chính xác mà từng trình duyệt sẽ ghi lại. Ý nghĩa chính: phần text đến từ dữ liệu không bị phân tích thành tag.

### Có thể dùng `append()` trực tiếp với chuỗi

```js
const item = document.createElement("li");
item.append("Bài mới: ", userProvidedTitle);
list.append(item);
```

Khi `append()` nhận **string**, nó tạo text node tương ứng. Đây là hướng an toàn khi tạo danh sách từ dữ liệu.

**Ngoại lệ ngữ cảnh:** đừng hiểu “`textContent` luôn an toàn ở mọi phần tử”. Nếu bạn chủ động tạo một **`script` element** rồi đặt nội dung JavaScript vào nó, đó vẫn là nơi thực thi script. Tương tự, nội dung của `style` được diễn giải như CSS. Hãy dùng text APIs cho **đối tượng hiển thị văn bản** thông thường, không phải để xây mã thực thi.

## 7. `innerText` và `textContent` có giống nhau không?

Cả hai có thể được dùng để gán text, nhưng cách **đọc** và một số hành vi không giống nhau.

```html
<div id="sample">
  Xin chào
  <span hidden>Đoạn bị ẩn</span>
  <strong>HTML</strong>
</div>
```

```js
const box = document.querySelector("#sample");

console.log(box.textContent);
console.log(box.innerText);
```

`textContent` phản ánh nội dung các text node hậu duệ (ngoại trừ những khác biệt của một số node type). `innerText` phản ánh **văn bản được trình bày** theo quy tắc render, có thể tính đến CSS và phát sinh công việc layout.

**Khi cần đặt dữ liệu plain text**, ưu tiên `textContent` vì rõ ý định, ít phụ thuộc layout và dễ kiểm tra. `innerText` không phải bộ lọc rich HTML, cũng không thay yêu cầu kiểm tra URL/attribute.

### Không dùng `innerText` để “khử độc” HTML rồi lại parse

```js
// Không phải quy trình sanitization đáng tin cậy:
const rendered = someNode.innerText;
anotherNode.innerHTML = rendered;
```

Chuỗi text sau đó **lại bị đưa qua HTML parser**. Nếu nội dung còn chứa ký tự có ý nghĩa markup, ranh giới đã bị mở lại. Hãy chuyển thẳng sang `textContent` ở đích khi mục tiêu vẫn là văn bản.

## 8. Giá trị form: `value` không phải markup

Người dùng nhập vào `input` hoặc `textarea`; đọc và gán thông qua `value`:

```html
<form action="/nhan-xet" method="post">
  <label for="comment-text">Nội dung nhận xét</label>
  <textarea id="comment-text"
            name="comment"
            rows="5"
            required></textarea>
  <button type="submit">Gửi nhận xét</button>
</form>
```

```js
const input = document.querySelector("#comment-text");
const preview = document.querySelector("#preview");

preview.textContent = input.value;
```

`value` là dữ liệu văn bản của control, không trực tiếp tạo DOM HTML từ chuỗi. Nhưng sau khi đọc `value`, ứng dụng vẫn có thể gây lỗi nếu đưa nó vào `innerHTML`.

Một input có `type="email"` hoặc `pattern` **không làm nội dung trở thành trusted HTML**. Constraint validation giúp kiểm tra định dạng/điều kiện form, không phải sanitization.

### Form gửi dữ liệu thật vẫn cần server

- `name` xác định khóa dữ liệu khi gửi.
- `method="post"` giúp đưa nội dung vào body thay vì URL, phù hợp với dữ liệu nhận xét.
- `action` cần endpoint thực tế.
- Server phải kiểm tra quyền, giới hạn độ dài và bảo vệ CSRF khi áp dụng.
- Khi **render lại nhận xét từ cơ sở dữ liệu**, vẫn phải dùng contextual encoding/text sink phù hợp.

## 9. `innerHTML` là ranh giới phân tích HTML

Gán:

```js
const input = "<em>Bài học mới</em>";

const element = document.querySelector("#preview");
element.innerHTML = input;
```

sẽ yêu cầu trình duyệt **phân tích chuỗi như HTML fragment** rồi thay các node con của element. Vì vậy, `<em>` trở thành markup thực.

Đối với markup được tác giả ứng dụng tạo và kiểm soát hoàn toàn, điều này có thể là một công cụ hợp lệ. Nhưng với dữ liệu người dùng, đây là một **injection sink**.

### Cùng chuỗi, hai kết quả

```html
<div id="as-text"></div>
<div id="as-html"></div>
```

```js
const sample = "<strong>HTML</strong> & CSS";

document.querySelector("#as-text").textContent = sample;
document.querySelector("#as-html").innerHTML = sample;
```

Dự đoán:

| Đích | Kết quả DOM | Điều nhìn thấy |
| --- | --- | --- |
| `textContent` | Một text node chứa chuỗi gốc | `<strong>HTML</strong> & CSS` |
| `innerHTML` | Phần tử `strong` và text node khác | “HTML” được nhấn mạnh, rồi “ & CSS” |

Dấu `&` không được escape đúng là chi tiết cú pháp riêng cần sửa trong HTML nguồn; ví dụ đang cho thấy sự **khác biệt trong cách diễn giải chuỗi**, không khuyến khích đưa HTML tự do vào production.

### Nguy cơ XSS không chỉ nằm trong thẻ `script`

Các script element được đưa vào bằng `innerHTML` thường không tự thực thi ngay theo cách script trong HTML nguồn. **Điều đó không biến `innerHTML` thành an toàn.** Markup vẫn có thể tạo các thành phần, attribute hoặc URL gây hành vi không mong muốn, gồm event handler và nội dung nhúng.

**Không thử chuỗi XSS lên dữ liệu hoặc trang production.** Khi kiểm thử, dùng môi trường được phép và các chuỗi kiểm thử vô hại để xác định xem markup có được tạo thành node hay không.

## 10. Những HTML-parsing sinks cần nhận diện

Các API thường gặp:

| API | Vai trò | Lưu ý |
| --- | --- | --- |
| `element.innerHTML = html` | Phân tích HTML fragment và thay nội dung con | Cần kiểm soát input |
| `element.outerHTML = html` | Thay chính element bằng markup được parse | Có thể thay cấu trúc DOM |
| `element.insertAdjacentHTML(position, html)` | Chèn HTML gần node theo vị trí | Không tự sanitize |
| `document.write(html)` | Ghi markup vào luồng tài liệu | Nguy hiểm, dễ phá document/parser |
| `DOMParser.parseFromString(html, "text/html")` | Tạo Document từ chuỗi HTML | Không tự sanitize |
| `Document.parseHTMLUnsafe(html)` | Parse HTML, có thể không sanitize | Tránh với đầu vào không tin cậy khi không có xử lý |
| `element.setHTMLUnsafe(html)` | Parse/inject HTML; sanitizer tùy tham số | Tên “Unsafe” có ý nghĩa cảnh báo |
| `iframe.srcdoc = html` | Đặt nội dung tài liệu HTML nhúng | Tạo ranh giới tài liệu riêng với chính sách bảo mật cần thiết |
| `element.insertAdjacentText(position, text)` | Chèn **text** | Thích hợp cho nội dung plain text |
| `element.textContent = text` | Gán **text** cho đối tượng hiển thị | Ưu tiên cho plain text |

Các phương thức HTML Sanitizer API **an toàn** như `element.setHTML()` hoặc `Document.parseHTML()` được bàn riêng sau; chúng có ngữ nghĩa làm sạch mặc định và **không cùng nhóm rủi ro** với các biến thể có hậu tố Unsafe.

Không nhất thiết phải ghi nhớ mọi API. Hãy hỏi: **“Phương thức này đang tạo text node hay gọi HTML parser trên chuỗi?”**

## 11. `insertAdjacentHTML` và `insertAdjacentText`

Hai API có tên gần nhau nhưng ranh giới khác:

```html
<ul id="lessons"></ul>
```

```js
const lessons = document.querySelector("#lessons");
const untrusted = "<li>Đây là chữ, không phải thẻ</li>";

// Chèn text đúng yêu cầu plain text.
lessons.insertAdjacentText("beforeend", untrusted);
```

Đoạn trên tạo text node trực tiếp trong `ul`, nhưng **text node dưới `ul` không có cấu trúc danh sách đúng**. Nếu mục tiêu là thêm một mục, nên tạo `li` rồi đặt text:

```js
const li = document.createElement("li");
li.textContent = untrusted;
lessons.append(li);
```

Không làm:

```js
// Không an toàn nếu nội dung từ người dùng:
lessons.insertAdjacentHTML(
  "beforeend",
  "<li>" + untrusted + "</li>"
);
```

Đoạn cuối tạo HTML fragment bằng phép nối chuỗi. Nếu `untrusted` là nội dung không được phép trở thành markup, việc cho parser diễn giải lại là sai ranh giới.

## 12. Hiển thị ví dụ HTML trong `<pre><code>`

Người học cần thấy **mã HTML**, không phải nhìn trình duyệt render thẻ mã.

Để nhúng tĩnh ngay trong source HTML, escape ký tự đặc biệt:

```html
<pre><code>&lt;button type="button"&gt;Lưu&lt;/button&gt;</code></pre>
```

Khi sử dụng dữ liệu từ API để hiển thị đoạn mã:

```html
<pre><code id="code-sample"></code></pre>
```

```js
const snippet = '<button type="button">Lưu</button>';

document.querySelector("#code-sample").textContent = snippet;
```

**Không cần tự chạy hàm escape HTML** trước khi gán `textContent`. Nếu biến đổi thành `&lt;button&gt;` rồi gán `textContent`, giao diện sẽ hiển thị **chuỗi ký tự entity** thay vì đoạn code bạn định cho người học xem.

Ngược lại, khi xuất bản đoạn code **trực tiếp trong HTML source**, bạn phải escape vì HTML parser đọc tài liệu nguồn. Cùng một mục tiêu hiển thị, nhưng **hai đường đi và hai ngữ cảnh xử lý** khác nhau.

## 13. HTML text context và attribute context khác nhau

Một template server có thể xuất giá trị vào **văn bản**:

```html
<p>Xin chào, [TÊN_HỌC_VIÊN]</p>
```

Hoặc vào **giá trị thuộc tính**:

```html
<input value="[TÊN_HỌC_VIÊN]">
```

Trong cả hai trường hợp, dữ liệu người dùng phải được **encode theo ngữ cảnh HTML cụ thể** khi tạo chuỗi HTML source. Không nhất thiết có cùng chính sách escaping cho mọi vị trí, và không thể dùng bộ lọc “thay dấu `<`” duy nhất để bảo đảm đúng tất cả.

### Khi tạo DOM bằng JavaScript, tránh nối chuỗi attribute

Thay vì:

```js
const name = userProfile.displayName;

// Nguy cơ tạo markup sai hoặc mở ranh giới HTML:
container.innerHTML = '<input value="' + name + '">';
```

hãy tạo element và gán value:

```js
const input = document.createElement("input");
input.type = "text";
input.value = userProfile.displayName;
container.replaceChildren(input);
```

Gán `input.value` không đòi hỏi bạn tự escape dấu nháy để xây chuỗi HTML. Tuy vậy, **điều kiện bảo mật/validation của dữ liệu vẫn phải được áp dụng** khi dùng nó ở server hoặc ngữ cảnh khác.

### Attribute có giá trị thật cần đặt nháy trong HTML source

```html
<input type="text" value="HTML &amp; CSS">
```

HTML cho phép một số giá trị attribute không nháy trong điều kiện nhất định, nhưng **đặt nháy nhất quán** làm mã dễ kiểm tra, đặc biệt khi template có dữ liệu biến động. Không lấy việc đặt nháy làm lý do bỏ contextual encoding.

## 14. Bảng ngữ cảnh xuất dữ liệu: đừng dùng một hàm cho tất cả

| Đích xuất | Ví dụ | Cách tiếp cận an toàn hơn |
| --- | --- | --- |
| Văn bản trong DOM | `<p>...` | `textContent`, `createTextNode` |
| Thuộc tính thường | `title`, `alt` | DOM property/`setAttribute` cho **thuộc tính cho phép**, không nối chuỗi HTML |
| Input value | `input.value` | Gán property `value` |
| URL điều hướng | `a.href` | Parse URL, giới hạn protocol/origin/path theo nghiệp vụ |
| URL media | `img.src` | Giới hạn nguồn và loại URL; kiểm tra tải |
| HTML rich text | `innerHTML` | Sanitizer theo policy + sink được kiểm soát; cân nhắc safe HTML APIs |
| Nội dung JS | `script` / inline event handler | **Không** chèn dữ liệu tùy ý như code; đưa qua JSON/data và API text |
| Nội dung CSS | `style` / `cssText` | Không chèn CSS tùy ý; dùng tập giá trị có giới hạn hoặc CSS classes |
| HTML trong iframe | `iframe.srcdoc` | Chỉ dùng khi thật sự cần, sanitization + sandbox/origin policy |
| Truy vấn DOM selector | `querySelector` | Không coi dữ liệu bất kỳ là selector có cấu trúc; dùng `CSS.escape` khi ghép định danh vào selector |

**Một giá trị “đã escape cho HTML text” không tự động an toàn khi chuyển sang `href`, `style` hoặc một chuỗi JavaScript.** Đây là một trong những lỗi ranh giới phổ biến nhất.

### Vì sao contextual encoding quan trọng?

Ký tự có ý nghĩa đặc biệt khác nhau trong từng ngữ cảnh. Trong HTML text, `<` và `&` cần xử lý thích hợp; trong attribute đặt nháy còn có dấu nháy; trong URL cần kiểm tra **scheme và chính sách điều hướng**, không chỉ thay ký tự. Trong JavaScript string, escape HTML không giải quyết toàn bộ cú pháp JavaScript.

**Ưu tiên API nhận dữ liệu đúng kiểu hơn tự chế nhiều lớp escaping.**

## 15. `setAttribute()` không tự bảo đảm mọi attribute đều an toàn

Đây là một trường hợp đặc biệt dễ gây hiểu nhầm.

Thao tác:

```js
const link = document.createElement("a");

link.textContent = "Tài liệu";
link.setAttribute("title", userProvidedTitle);
```

không yêu cầu HTML parser phân tích `userProvidedTitle` thành tag. Với một **thuộc tính văn bản thông thường** như `title`, cách này phù hợp.

Nhưng không suy ra rằng mọi `setAttribute(name, value)` đều an toàn.

Ví dụ cần tránh:

```js
const link = document.createElement("a");
link.textContent = "Xem thêm";

// URL chưa được kiểm tra:
link.setAttribute("href", untrustedUrl);
```

`href` có **ngữ nghĩa điều hướng**. Một chuỗi URL có scheme không mong muốn không được làm an toàn chỉ vì nó đi qua DOM API thay vì HTML parser.

Tương tự, **không** cho người dùng tự chọn tên attribute:

```js
// Rủi ro: tên thuộc tính do người dùng quyết định.
element.setAttribute(userProvidedAttributeName, userProvidedValue);
```

Hãy dùng **allowlist thuộc tính** phù hợp với cấu trúc bạn muốn cho phép. Không cho đầu vào được tự do tạo thuộc tính sự kiện như `onclick` hoặc `onerror`, thuộc tính `srcdoc`, style không kiểm soát, hoặc những giá trị có thể kích hoạt hành vi.

## 16. Link: văn bản an toàn chưa đủ, URL cũng phải được kiểm tra

Giả sử nguồn dữ liệu gồm tiêu đề và đường dẫn:

```json
{
  "title": "Bài HTML cơ bản",
  "url": "/tai-lieu/html-co-ban"
}
```

Đích là một link. Cần kiểm tra **hai trường theo hai quy tắc khác nhau**:

- `title` → text node.
- `url` → URL đủ điều kiện theo chính sách.

Ví dụ một chính sách nghiêm ngặt: chỉ cho phép các trang tài liệu **cùng origin và nằm dưới `/tai-lieu/`**.

```js
function safeLessonUrl(rawUrl) {
  if (typeof rawUrl !== "string") return null;

  try {
    const url = new URL(rawUrl, location.origin);

    if (url.protocol !== "https:" &&
        url.protocol !== "http:") {
      return null;
    }

    if (url.origin !== location.origin) {
      return null;
    }

    if (!url.pathname.startsWith("/tai-lieu/")) {
      return null;
    }

    return url.href;
  } catch {
    return null;
  }
}

function renderLessonLink(data, container) {
  const safeUrl = safeLessonUrl(data.url);

  if (!safeUrl) {
    container.textContent = data.title;
    return;
  }

  const link = document.createElement("a");
  link.href = safeUrl;
  link.textContent = data.title;
  container.replaceChildren(link);
}
```

**Giới hạn ví dụ:** chính sách trên chỉ là mẫu định hướng và **không giải quyết mọi dạng canonicalization hoặc kiểm tra path nghiệp vụ**. Server vẫn phải xác thực quyền truy cập tài liệu, kiểm tra route thực tế và tránh open redirect. Nếu ứng dụng cho phép link ngoài, phải xây quy tắc phù hợp hơn về scheme, origin và mức tin cậy.

### Không kiểm tra URL chỉ bằng cách xem nó có chứa “https” hay không

```js
// Không đủ:
const ok = rawUrl.includes("https");
```

Dấu `https` có thể xuất hiện ở bất kỳ vị trí nào trong chuỗi. Hãy parse URL bằng `new URL()` rồi kiểm tra `protocol`, `origin` và điều kiện nghiệp vụ trên cấu trúc đã parse.

### Không dùng regex đơn giản làm kiểm tra scheme duy nhất

URL có dạng tương đối, khoảng trắng, encoding và nhiều tình huống chuẩn hóa. Kiểm tra bằng parser URL phù hợp và **allowlist mục đích sử dụng** thường bền vững hơn so khớp chuỗi ban đầu.

## 17. Link ngoài và ảnh từ nguồn ngoài

Nếu cho phép người dùng liên kết tới tài liệu bên ngoài, một chính sách có thể cho `https:` và có kiểm tra danh mục domain theo nghiệp vụ.

```js
function safeExternalHttpUrl(raw) {
  try {
    const url = new URL(raw);
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}
```

Sau đó:

```js
const safe = safeExternalHttpUrl(userProvidedUrl);

if (safe) {
  const link = document.createElement("a");
  link.href = safe;
  link.textContent = userProvidedText;

  link.target = "_blank";
  link.rel = "noopener noreferrer";

  container.replaceChildren(link);
}
```

Đây là **chính sách chỉ cho HTTPS tuyệt đối** trong ví dụ, không có nghĩa mọi sản phẩm phải cấm HTTP hoặc mọi link ngoài luôn được mở tab mới. Nếu dùng `target="_blank"`, xét `rel="noopener"` và nhu cầu thông báo người dùng rằng link mở tab mới. Nhiều trình duyệt hiện đại đã có cơ chế noopener mặc định trong tình huống đó, nhưng khai báo rõ giúp mục đích dễ kiểm tra.

### `img.src` cũng là URL cần được đánh giá

Một URL ảnh có thể tạo request tới server bên thứ ba, kéo theo rủi ro theo dõi, rò rỉ thông tin yêu cầu hoặc nội dung không phù hợp. **Không cho rằng `img` an toàn mọi mặt chỉ vì nó không thực thi HTML.**

Nếu ứng dụng cho phép ảnh do người dùng cung cấp, cần xem xét:

- Scheme/nguồn được phép.
- Chính sách upload/proxy và xử lý tệp trên server.
- Kích thước, định dạng và an toàn nội dung.
- `referrerpolicy`/CSP khi thích hợp.
- `alt` do người dùng hoặc tác giả cung cấp theo ngữ cảnh.
- Phương án hiển thị khi ảnh tải chậm/lỗi.

## 18. Không xây JavaScript hoặc CSS bằng dữ liệu text tùy ý

Một số API không gọi HTML parser nhưng vẫn có thể tạo ra **cú pháp thực thi hoặc ảnh hưởng nhạy cảm**.

### JavaScript

Không dùng dữ liệu người dùng để tạo chuỗi thực thi:

```js
// Không dùng dữ liệu người dùng làm code:
const code = "showMessage(" + userInput + ")";
// Tránh eval(code), new Function(code), hoặc script text động.
```

Thay vào đó, xử lý dữ liệu như dữ liệu:

```js
function showMessage(value) {
  document.querySelector("#message").textContent = value;
}

showMessage(userInput);
```

Đừng đặt user data vào inline event attribute như `onclick="..."`. Dùng `addEventListener` với callback **do ứng dụng viết**, rồi truyền dữ liệu qua biến hoặc event.

### CSS

Không tạo toàn bộ CSS từ chuỗi tự do của người dùng:

```js
// Không nên làm với giá trị tùy ý:
element.style.cssText = userProvidedCss;
```

Nếu giao diện cho chọn màu, nên có **allowlist/tập giá trị rõ**:

```js
const allowedThemes = new Set([
  "theme-light",
  "theme-dark",
  "theme-high-contrast"
]);

if (allowedThemes.has(userPreference)) {
  element.classList.add(userPreference);
}
```

Ngay cả khi một giá trị CSS không dẫn tới JavaScript execution trong browser hiện đại, nó vẫn có thể thay đổi bố cục, che thông tin, tải tài nguyên hoặc gây nhầm lẫn. **Ranh giới bảo mật rộng hơn chỉ kiểm soát thẻ `script`.**

## 19. Escaping ở server: để template engine làm đúng ngữ cảnh

Một trang HTML được server render có thể hiển thị tên người dùng.

**Không nên** tạo HTML bằng nối chuỗi không kiểm soát:

```js
// Ví dụ tư duy, không dùng làm template an toàn:
const html = "<p>Xin chào " + userName + "</p>";
```

Hướng phù hợp hơn:

- Dùng template engine/framework có **autoescaping cho HTML text/attribute** trong ngữ cảnh được hỗ trợ.
- Không dùng các tính năng “raw/unescaped HTML” cho giá trị không tin cậy.
- Khi cần đưa dữ liệu sang JavaScript, dùng cơ chế **JSON serialization an toàn cho vị trí nhúng**, không nối vào mã script.
- Khi có rich HTML được phép, áp dụng sanitizer theo policy trước khi đi vào **raw HTML slot**.
- Kiểm tra cả **server-side** và **client-side rendering**, vì cùng dữ liệu có thể đi qua hai sink khác nhau.

### Dữ liệu lưu trong database chưa phải “đã an toàn”

Một CMS có thể lưu một bài rich text đã được sanitization tại thời điểm nhập. Nhưng chính sách có thể thay đổi, dữ liệu có thể được nhập từ đường khác hoặc được dùng trong một ngữ cảnh khác. Khi phát ra HTML, phải bảo đảm **quy trình và ngữ cảnh xuất vẫn phù hợp**.

Không biến một cờ Boolean `isSanitized: true` trong database thành lời cam kết vĩnh viễn rằng dữ liệu dùng được trong mọi script, attribute, URL hoặc iframe.

## 20. HTML escaping khác với sanitization

Hai thao tác giải quyết **hai yêu cầu khác nhau**.

**Escaping/encoding** cho HTML text:

```text
Đầu vào:     <strong>HTML</strong>
Biểu diễn:   &lt;strong&gt;HTML&lt;/strong&gt;
Hiển thị:    <strong>HTML</strong>
```

Ở đây người dùng **nhìn thấy dấu tag như chữ**. HTML parser của tài liệu nguồn không tạo `strong` từ văn bản đã escape.

**Sanitization** của rich HTML:

```text
Đầu vào rich HTML:
  <p>Học <strong>HTML</strong>.</p>

Sau khi chính sách cho phép p, strong:
  <p>Học <strong>HTML</strong>.</p>

Hiển thị:
  Một đoạn văn, chữ HTML được nhấn mạnh.
```

Sanitization có thể giữ một số markup hợp lệ và **loại markup/attribute không được phép**. Không thể đạt yêu cầu “cho phép chữ đậm” bằng cách escape **toàn bộ** HTML thành văn bản, nhưng cũng không thể đạt an toàn bằng cách bỏ qua sanitization và chỉ “kiểm tra có tag `p`”.

### Quy tắc chọn

- **Muốn hiện ký tự?** Text sink hoặc encoding đúng ngữ cảnh.
- **Muốn hiện rich HTML?** Sanitization theo policy + API phân tích phù hợp.
- **Muốn URL có thể nhấp?** URL parser + chính sách scheme/origin + text node cho nhãn.
- **Muốn dữ liệu để xử lý?** JSON/data representation, validation, không biến thành code.

## 21. Tại sao tự escape bằng vài phép replace dễ sai?

Một cách tự viết:

```js
function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
```

Hàm này có thể minh họa **HTML entity encoding** ở một số ngữ cảnh, nhưng không nên được coi là bộ mã hóa vạn năng.

Những câu hỏi còn lại:

- Bạn đang đặt chuỗi vào **HTML text** hay **attribute có nháy**?
- Bạn có đang đặt chuỗi vào **JavaScript trong `script`** không?
- Đây có phải **URL** cần kiểm tra scheme?
- Chuỗi sẽ được **encode một lần hay nhiều lần**?
- Bạn có cần **rich HTML** được phép hay chỉ text?
- Bạn có đang lấy nội dung đã escape rồi lại đưa vào `innerHTML` ở bước sau?

### Double encoding làm nội dung hiển thị sai

```text
Đầu vào:          <p>
Escape một lần:   &lt;p&gt;
Escape lần nữa:   &amp;lt;p&amp;gt;
```

Nếu xuất vào HTML source, lần encode thứ hai có thể khiến người dùng nhìn thấy literal `&lt;p&gt;` thay vì `<p>`.

**Không giải quyết bằng cách giải mã lại rồi đưa vào `innerHTML` không kiểm soát.** Phân loại dữ liệu, chọn đúng output sink và cho template engine/DOM API đảm nhiệm escaping ở đúng lúc.

### Lưu text gốc, encode khi xuất

Với dữ liệu plain text, thường nên lưu giá trị gốc trong database theo quy tắc validation, rồi **encode theo ngữ cảnh đầu ra**. Đừng biến dữ liệu gốc thành chuỗi HTML entity mãi mãi nếu ứng dụng còn cần dùng nó ở email, JSON, app di động hoặc những định dạng khác.

## 22. Rich text cần một chính sách cho phép rõ ràng

Giả sử nền tảng học tập cho phép giảng viên nhấn mạnh, tạo danh sách và liên kết tài liệu trong phần mô tả khóa học. Hãy **định nghĩa tập tính năng**, thay vì bắt đầu bằng “cho toàn bộ HTML rồi tìm cách chặn `script`”.

Một chính sách minh họa:

| Thành phần | Quyết định | Lý do |
| --- | --- | --- |
| `p`, `br` | Cho phép | Cấu trúc đoạn văn cơ bản |
| `strong`, `em` | Cho phép | Nhấn mạnh ngữ nghĩa |
| `ul`, `ol`, `li` | Cho phép | Danh sách |
| `code`, `pre` | Cho phép | Trình bày mã |
| `a` | Cho phép có điều kiện | Kiểm tra `href` và thuộc tính đi kèm |
| `h2`–`h4` | Có thể cho phép có điều kiện | Kiểm soát cấu trúc heading trên trang |
| `img` | Tùy nghiệp vụ | Kiểm tra nguồn, văn bản thay thế, kích thước |
| `iframe`, `object`, `embed` | Mặc định không cho phép | Nội dung nhúng và hành vi phức tạp |
| `script` | Không cho phép | Mã thực thi không thuộc quyền người soạn |
| `style` và thuộc tính `style` | Mặc định không cho phép | Có thể can thiệp UI và tải tài nguyên |
| Thuộc tính `on*` | Không cho phép | Event handlers có thể chạy mã |
| URL có scheme không được duyệt | Không cho phép | Tránh điều hướng/hành vi ngoài chính sách |
| Form elements `form`, `input`, `button` | Mặc định không cho phép trong rich text bình luận | Tránh giả mạo UI hoặc gửi dữ liệu ngoài dự kiến |

Đây là **chính sách ví dụ**, không phải một sanitizer hoàn chỉnh. Nếu sản phẩm cần cho phép ảnh, video hoặc bảng, phải thiết kế thêm điều kiện về nguồn, kích thước, accessibility và cách vận hành.

### Allowlist thẻ không thay thế allowlist thuộc tính

Ngay cả khi `<a>` được phép, chưa chắc mọi thuộc tính trên nó được phép.

```html
<a href="/tai-lieu/html">Tài liệu nội bộ</a>
<a href="https://docs.example.org">Tài liệu ngoài</a>
```

Một policy có thể chỉ cho `href`, `title` và một tập `rel` thích hợp trên `a`, nhưng loại thuộc tính sự kiện, kiểu trình bày không kiểm soát và các attribute không có nhu cầu.

**Không lấy tên tag hợp lệ làm bằng chứng mọi attribute bên trong tag đó hợp lệ.**

## 23. Sanitization phải dựa trên parser và ngữ cảnh thật

Một HTML sanitizer phù hợp thường cần:

1. **Phân tích HTML** theo quy tắc chuẩn, không chỉ tìm chuỗi bằng regex.
2. Duyệt hoặc biến đổi **node/attribute** theo chính sách cho phép.
3. Kiểm tra những **URL** còn lại trong `href`, `src` hoặc thuộc tính liên quan.
4. Loại bỏ khả năng chạy mã, nội dung nhúng và những đối tượng nguy hiểm theo policy.
5. Xuất/đưa kết quả vào đúng sink dự kiến.
6. Không thực hiện các bước sửa chuỗi sau sanitization khiến markup nguy hiểm được tái tạo.
7. Có bộ kiểm thử hồi quy cho các ngữ cảnh thực tế.
8. Cập nhật theo phiên bản sanitizer, browser và các loại nội dung ứng dụng cho phép.

### Tại sao regex thường không đủ?

HTML có nhiều dạng tên phần tử/attribute, character references, thuộc tính có/không có nháy, parser repair khi lồng sai và nội dung SVG/MathML theo namespace. Các phần tử `script`, `style`, `textarea` còn có trạng thái tokenizer đặc biệt.

Một phép “xóa tất cả chuỗi `<script>`” **không xử lý các đường thực thi và hành vi khác**. Không tự viết HTML sanitizer từ những phép thay thế chuỗi đơn giản rồi dùng để bảo vệ nội dung người dùng.

### Sanitization cũng liên quan khả năng tiếp cận

Nếu policy cho phép hình ảnh, hãy giữ/kiểm soát `alt` khi phù hợp. Nếu cho phép bảng, cần `caption`, `th`, `scope`; nếu cho phép heading, tránh phá vỡ cấu trúc cấp tiêu đề tổng thể. Rich text sanitizer vừa an toàn vừa đủ dùng phải phản ánh **hợp đồng nội dung** của ứng dụng.

## 24. HTML Sanitizer API: các phương thức an toàn mới

Các nền tảng web hiện đại có **HTML Sanitizer API**. Nhóm phương thức an toàn có khả năng nhận HTML và loại bỏ những cấu trúc **XSS-unsafe** theo baseline sanitization.

Ví dụ:

```js
const target = document.querySelector("#rich-content");
const userRichHtml = "<p>Học <strong>HTML</strong> hôm nay.</p>";

if (typeof target.setHTML === "function") {
  target.setHTML(userRichHtml);
} else {
  // Fallback an toàn nhưng không giữ markup:
  target.textContent = userRichHtml;
}
```

Với trình duyệt hỗ trợ, `Element.setHTML()` áp dụng sanitization an toàn trước khi thay nội dung. Ở fallback trên, dữ liệu được hiển thị như **văn bản**, không bị đưa qua `innerHTML`.

### Phân biệt safe và unsafe APIs

- `Element.setHTML()`: **safe method**, có mức lọc XSS-unsafe bắt buộc.
- `Document.parseHTML()`: tạo Document từ HTML sau khi áp dụng sanitization an toàn.
- `Element.setHTMLUnsafe()` và `Document.parseHTMLUnsafe()`: có thể phân tích HTML **không được làm sạch** nếu không truyền sanitizer phù hợp.
- Một số safe methods hỗ trợ cấu hình sanitizer để **thu hẹp tập markup được phép**, nhưng không cho phép bỏ baseline XSS-safe.

**Không viết `setHTMLUnsafe(input)` chỉ vì tên giống `setHTML(input)`.** Suffix `Unsafe` mang ý nghĩa thật.

### Giới hạn hỗ trợ

API tương đối mới; mức hỗ trợ có thể khác giữa trình duyệt, phiên bản, WebView và runtime. Hãy kiểm tra tương thích ở **thiết bị mục tiêu**. Nếu không hỗ trợ, chọn fallback plain text hoặc một thư viện sanitizer được bảo trì và kiểm chứng. **Không tự động fallback từ safe method sang `innerHTML` không được bảo vệ.**

## 25. Thư viện sanitizer được kiểm chứng và giới hạn tích hợp

**DOMPurify** là một thư viện sanitization thường được sử dụng trong ứng dụng web. Ví dụ dưới đây giả định thư viện đã được tải **từ nguồn đáng tin**, với cấu hình phù hợp cho ứng dụng:

```js
function renderAllowedRichHtml(container, richHtml) {
  if (!window.DOMPurify) {
    container.textContent = richHtml;
    return;
  }

  const cleaned = DOMPurify.sanitize(richHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em",
      "ul", "ol", "li", "code", "pre"
    ],
    ALLOWED_ATTR: []
  });

  // Chỉ dùng nếu cấu hình sanitizer được kiểm chứng
  // và CSP không yêu cầu TrustedHTML tại sink này.
  container.innerHTML = cleaned;
}
```

Mẫu này cố ý **không cho phép liên kết** để không lẫn thêm chính sách URL. Nếu CSP thực thi Trusted Types mà không có default policy, gán chuỗi `cleaned` vào `innerHTML` có thể bị chặn; xem phần tiếp theo.

### Không ghép tiếp chuỗi thô sau sanitization

```js
const clean = DOMPurify.sanitize(userRichHtml);

// Sai: mở lại ranh giới HTML cho dữ liệu chưa được xử lý.
container.innerHTML = clean + userProvidedFooter;
```

`userProvidedFooter` chưa được kiểm soát, nên rủi ro vẫn còn. Tương tự, không dùng chuỗi HTML đã sanitized vào `style`, `script` hoặc `iframe srcdoc` rồi cho rằng nó an toàn cho mọi context.

Nếu trường dữ liệu chỉ là nhận xét plain text, **không cần một HTML sanitizer phức tạp**; dùng `textContent` sẽ đúng ý nghĩa hơn.

## 26. Trusted Types và Content Security Policy (CSP)

**Trusted Types** giúp ứng dụng kiểm soát **những nơi nhận chuỗi để phân tích như code/HTML** (*injection sinks*). Với những API được thực thi chính sách, ứng dụng có thể yêu cầu đối tượng `TrustedHTML` được tạo qua **policy** đã đăng ký.

Ví dụ giả định DOMPurify đã tích hợp, ứng dụng chạy trong trình duyệt hỗ trợ:

```js
const policy = trustedTypes.createPolicy(
  "course-rich-html",
  {
    createHTML: (input) => DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li"],
      ALLOWED_ATTR: []
    })
  }
);

const safeMarkup = policy.createHTML(userRichHtml);
document.querySelector("#rich-content").innerHTML = safeMarkup;
```

`policy.createHTML()` gọi sanitizer rồi trả `TrustedHTML`. Nhưng **TrustedHTML không chứng nhận rằng sanitizer hoặc policy được viết đúng**. Nếu policy trả nguyên markup nguy hiểm thì đối tượng TrustedHTML vẫn có thể mang nội dung không phù hợp.

### Một header CSP minh họa

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types course-rich-html
```

- `require-trusted-types-for 'script'` yêu cầu Trusted Types tại những sink thuộc phạm vi enforcement khi được hỗ trợ.
- `trusted-types course-rich-html` giới hạn tên policy được tạo.
- `script-src 'self'` góp phần giới hạn nguồn script, không thay sanitization.
- `object-src 'none'` giảm khả năng dùng một số phần tử nhúng.
- `base-uri 'self'` hạn chế đích của `base` theo chính sách.

**Header chỉ là ví dụ học tập**, không phải CSP triển khai được nguyên xi cho mọi ứng dụng có CDN, font, kết nối API hoặc các loại resource khác. Cần xây CSP theo hạ tầng thật và thử bằng Report-Only/kiểm tra tương thích.

### Trusted Types không phải HTML Sanitizer API

| Cơ chế | Trọng tâm |
| --- | --- |
| `Element.setHTML()` / `Document.parseHTML()` | Phân tích HTML có baseline sanitization an toàn |
| Trusted Types | Quản trị giá trị đi vào injection sinks qua policy/enforcement |
| CSP | Giới hạn nguồn/thực thi và bổ sung lớp phòng vệ |
| DOMPurify/sanitizer phù hợp | Triển khai policy lọc/giữ markup |
| `textContent` | Không phân tích chuỗi thành HTML từ đầu |

Các công cụ này **bổ sung nhau**, nhưng không nên làm phức tạp một ứng dụng chỉ cần hiển thị văn bản.

## 27. `DOMParser` không phải sanitizer

Có người nghĩ: “Tôi parse HTML vào document tách biệt rồi lấy node mang vào trang, chắc đã an toàn.”

```js
const parser = new DOMParser();
const isolated = parser.parseFromString(
  userProvidedHtml,
  "text/html"
);
```

Document này được xử lý trong ngữ cảnh tách biệt, và script trong HTML được parse không chạy như script trong trang chính ở giai đoạn đó. Nhưng **nội dung không tự được sanitize**.

- Markup vẫn có thể thành node với attribute và URL nguy hiểm.
- Một số tài nguyên có thể tạo request tùy môi trường.
- Khi chuyển node/serialization vào DOM sống, hành vi khác có thể được kích hoạt.
- Parser repair có thể làm DOM khác source.
- Trusted Types enforcement có thể áp dụng cho `parseFromString()` trong môi trường hỗ trợ.

**Phân tích để đọc cấu trúc** khác **cho phép hiển thị vào trang hoạt động**. Với XML parser cũng vậy: kiểm tra well-formedness không thay ranh giới bảo mật.

## 28. `<template>` không biến dữ liệu thành trusted HTML

`template` giữ một DOM fragment chưa render như nội dung sống, hữu ích để **clone cấu trúc cố định do ứng dụng kiểm soát**:

```html
<template id="lesson-item">
  <li>
    <strong class="lesson-title"></strong>
    <span class="lesson-summary"></span>
  </li>
</template>

<ul id="lesson-list"></ul>
```

```js
const template = document.querySelector("#lesson-item");
const list = document.querySelector("#lesson-list");

function addLesson(title, summary) {
  const fragment = template.content.cloneNode(true);

  fragment.querySelector(".lesson-title").textContent = title;
  fragment.querySelector(".lesson-summary").textContent = summary;

  list.append(fragment);
}

addLesson("Bài <HTML>", "Học cách dùng <label> đúng.");
```

Markup `li`/`strong`/`span` là **cấu trúc cố định**. Dữ liệu bài học đi vào **text nodes**. Không cần `innerHTML`.

Nhưng:

```js
// Template không phải sanitizer.
template.innerHTML = userProvidedHtml;
```

Dù phần tử chưa được render, khi node được clone/append vào DOM, nội dung không tin cậy có thể trở thành nguy cơ. **“Inert” không đồng nghĩa “an toàn ở mọi nơi”.** Nếu muốn trang vẫn hữu ích khi JS lỗi, nội dung quan trọng cần HTML fallback hoặc server-rendered, vì template không tự tạo danh sách cho người dùng.

## 29. SVG, MathML và namespace cũng thuộc bề mặt phân tích

HTML parser xử lý **foreign content** như SVG và MathML theo những quy tắc namespace riêng.

```html
<svg viewBox="0 0 24 24"
     width="24" height="24"
     aria-hidden="true">
  <circle cx="12" cy="12" r="8"
          fill="none" stroke="currentColor"/>
</svg>
```

SVG **cố định do tác giả viết** có thể rất phù hợp cho biểu tượng. Điều đó không có nghĩa cho phép **SVG tùy ý từ người dùng** đi thẳng vào `innerHTML`.

Một sanitizer cần hiểu namespace, thuộc tính và những đường tải tài nguyên hoặc hành vi phức tạp. Không nên chỉ “cấm script, còn lại cho phép”.

Nếu nghiệp vụ cần người học tải hình minh họa, ứng dụng có thể xử lý upload ảnh bằng backend, kiểm tra định dạng/nguồn và chỉ hiển thị thông qua `img` có `alt`. Điều đó giảm bề mặt cho phép inline SVG, nhưng **không tự loại bỏ mọi rủi ro file upload**.

## 30. `iframe srcdoc` là tài liệu HTML nhúng, không phải text container

`iframe` có thể nhận HTML qua `srcdoc`:

```html
<iframe
  title="Bản xem trước nội dung"
  sandbox
  srcdoc="<p>Ví dụ nội dung tĩnh.</p>">
</iframe>
```

`srcdoc` **được phân tích thành tài liệu HTML riêng**. Nếu đưa dữ liệu người dùng vào nó mà không có policy, bạn tạo một ranh giới phức tạp hơn plain text.

### Sandbox không phải sanitizer

`iframe sandbox` không có token bổ sung có nhiều hạn chế với script, form và origin. Nhưng:

- Thêm quyền có thể giảm cách ly.
- Cần đặc biệt cẩn trọng khi cùng cho `allow-scripts` và `allow-same-origin` trên nội dung cùng origin.
- Nội dung vẫn có thể chứa UI giả mạo hoặc lời hướng dẫn sai lệch.
- Không phải mọi chính sách nội dung được diễn đạt đủ bằng sandbox.

Nếu chỉ cần xem trước **văn bản**, dùng `pre` hoặc `p` với `textContent`. `iframe.src` trỏ đến một URL cần điều hướng/tải, còn `iframe.srcdoc` chứa markup; **hai ngữ cảnh phải được kiểm tra khác nhau**.

## 31. Từ Markdown/CMS tới HTML: nơi dễ mất ranh giới

Một bài học có Markdown:

```text
# Học HTML

Xin xem **bài thực hành** ở phần tiếp theo.
```

Một quy trình render thường là:

```text
Markdown từ người dùng/CMS
            |
            v
  Markdown parser / renderer
            |
            v
       HTML markup string
            |
            v
  Sanitization theo rich-content policy
            |
            v
  Safe HTML API / TrustedHTML policy
            |
            v
        DOM hiển thị
```

Nhiều Markdown parser cho phép **raw HTML** trong Markdown hoặc tạo link/ảnh từ dữ liệu. “Đây là Markdown chứ không phải HTML” **không giảm rủi ro nếu cuối cùng đầu ra là HTML chưa được làm sạch**.

### Hai chiến lược sản phẩm

**Plain text/Markdown hiển thị nguyên văn:** lưu chuỗi, đưa qua `textContent`. Những dấu `**` hay `<p>` vẫn là chữ.

**Rich text có giới hạn:** định nghĩa các tính năng Markdown, chuyển đổi thành HTML, sanitize đầu ra theo tag/attribute/URL policy, render bằng API phù hợp và kiểm thử Unicode, link, ảnh, code.

Đừng trộn hai chiến lược trong một trường dữ liệu không có hợp đồng rõ ràng. Chuỗi chứa `<p>` không được tự “nâng cấp” thành markup vì nhìn giống HTML.

## 32. Hiển thị ví dụ HTML trong bài học WEB_HTML

Đối với tài liệu dạy lập trình, chuỗi mã HTML cần được nhìn thấy **như dữ liệu văn bản**:

```html
<figure>
  <figcaption>Ví dụ khai báo form HTML</figcaption>
  <pre><code id="example-html"></code></pre>
</figure>
```

```js
const example =
  '<form action="/tim-kiem" method="get">' +
    '<label for="q">Từ khóa</label>' +
    '<input id="q" name="q">' +
    '<button type="submit">Tìm</button>' +
  '</form>';

document.querySelector("#example-html").textContent = example;
```

Ở đây, người học cần thấy `<form>`/`<label>`/`<input>` như ký tự, **không phải một form mới** trong trang.

Nếu dùng `innerHTML`, parser có thể tạo thêm một form thật, khiến thứ tự focus và công nghệ hỗ trợ hiểu sai cấu trúc.

`pre`/`code` giúp nêu ngữ nghĩa đoạn mã. Có thể bổ sung nút “Sao chép mã” nhưng **nội dung code phải hiện sẵn** khi JS hoặc Clipboard API không chạy.

## 33. Rich text an toàn vẫn phải dễ tiếp cận

Một sanitizer không nên chỉ được đánh giá bằng “không thực thi script”. Nó còn phải giữ cấu trúc thông tin và không tạo tương tác giả.

### Heading và landmark

```html
<section aria-labelledby="article-title">
  <h2 id="article-title">Bài học DOM</h2>
  <div class="rich-content">
    <h3>Ví dụ thứ nhất</h3>
    <p>Nội dung hướng dẫn.</p>
  </div>
</section>
```

Nếu cho phép người viết rich text tạo heading, nên giới hạn cấp phù hợp. Không cho nội dung bình luận tùy ý tạo `main`, `nav`, `h1` hoặc `form` làm vỡ ngữ nghĩa trang.

### Link, ảnh và bảng

- Link cần tên dễ hiểu, `href` được kiểm tra và thao tác được bằng bàn phím.
- Ảnh mang thông tin cần `alt` phù hợp.
- Bảng dữ liệu cần cấu trúc `table`, `caption`, `th` và quan hệ tiêu đề khi cần.
- Không tự loại hết thuộc tính hỗ trợ accessibility nhưng vẫn cho toàn bộ tương tác phức tạp.
- Không cho phép rich text tự tạo giao diện giả mạo nút lưu, thanh đăng nhập hoặc thông báo hệ thống.

**Bảo mật và accessibility phải cùng bảo vệ ý nghĩa của nội dung**, không phải đánh đổi một trong hai.

## 34. Progressive enhancement: HTML cốt lõi phải hoạt động khi JS lỗi

Một trang bình luận có thể cung cấp form HTML gốc:

```html
<form action="/nhan-xet" method="post">
  <label for="comment">Nhận xét</label>
  <textarea id="comment"
            name="comment"
            rows="5"
            required></textarea>
  <button type="submit">Gửi nhận xét</button>
</form>
```

Nếu JavaScript không tải, người dùng vẫn có thể gửi form **nếu server thực sự triển khai endpoint**. Khi script chạy, ứng dụng có thể bổ sung xem trước plain text hoặc đếm ký tự.

**Không đưa HTML không an toàn trực tiếp vào source server-rendered rồi hy vọng frontend sanitize sau khi trang đã parse.** Mã nguy hiểm có thể được diễn giải trước khi đoạn JS “sửa” chạy.

Khi CSS hoặc ảnh tải lỗi:

- Heading, label và link vẫn cần đúng ngữ nghĩa.
- Văn bản quan trọng không được thể hiện chỉ bằng màu.
- Ảnh mang thông tin cần `alt`.
- Nội dung nên có thứ tự DOM hợp lý và focus nhìn thấy được khi CSS có mặt.

## 35. Ví dụ hoàn chỉnh: nhận xét và bản xem trước an toàn

Mẫu này phân biệt rõ:

1. Nội dung nhận xét là **plain text**.
2. HTML ban đầu có form POST, nhãn và điều hướng.
3. JavaScript chỉ tạo **bản xem trước bằng `textContent`**.
4. Server xử lý quyền, kiểm tra dữ liệu và lưu kết quả.
5. Nếu JS lỗi, form vẫn gửi được.

### Tệp HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhận xét bài học HTML</title>

  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #17212b;
      background: #fff;
    }

    label {
      display: block;
      font-weight: 600;
      margin: 0.8rem 0 0.4rem;
    }

    textarea {
      font: inherit;
      width: 100%;
      box-sizing: border-box;
      min-height: 8rem;
      padding: 0.6rem;
    }

    button {
      font: inherit;
      margin-top: 0.8rem;
      padding: 0.5rem 0.8rem;
    }

    a:focus-visible,
    textarea:focus-visible,
    button:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 3px;
    }

    .plain-text {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #888;
      padding: 1rem;
      min-height: 3rem;
    }
  </style>

  <script defer src="/assets/js/comment-preview.js"></script>
</head>
<body>
  <header>
    <p>Thư viện WEB_HTML</p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/tai-lieu">Tài liệu</a>
  </nav>

  <main>
    <h1>Nhận xét bài học</h1>
    <p>
      Nhận xét được hiển thị như văn bản.
      Bạn có thể nhập các ký tự &lt; và &gt;.
      Chúng không tự biến thành thẻ HTML.
    </p>

    <form action="/nhan-xet" method="post">
      <label for="comment">Nội dung nhận xét</label>
      <textarea id="comment"
                name="comment"
                rows="6"
                maxlength="5000"
                aria-describedby="comment-help"
                required></textarea>

      <p id="comment-help">
        Tối đa 5.000 đơn vị độ dài theo giới hạn biểu mẫu.
        Đoạn mã HTML được giữ như văn bản.
      </p>

      <button type="submit">Gửi nhận xét</button>

      <button type="button"
              id="preview-button"
              hidden>
        Xem trước dưới dạng văn bản
      </button>
    </form>

    <section aria-labelledby="preview-title">
      <h2 id="preview-title">Bản xem trước</h2>
      <p id="preview-output"
         class="plain-text"
         role="status">
        Chưa có nội dung xem trước.
      </p>
    </section>

    <details>
      <summary>Vì sao không hiển thị HTML trực tiếp?</summary>
      <p>
        Nhận xét là văn bản do người dùng nhập,
        không phải markup ứng dụng cho phép.
      </p>
    </details>
  </main>

  <footer>
    <p>Form và liên kết vẫn có ý nghĩa khi JavaScript lỗi.</p>
  </footer>
</body>
</html>
```

### Tệp `/assets/js/comment-preview.js`

```js
const comment = document.querySelector("#comment");
const previewButton = document.querySelector("#preview-button");
const previewOutput = document.querySelector("#preview-output");

if (comment && previewButton && previewOutput) {
  previewButton.hidden = false;

  previewButton.addEventListener("click", () => {
    previewOutput.textContent =
      comment.value || "Bạn chưa nhập nội dung nhận xét.";
  });
}
```

Khi người dùng nhập:

```text
Đề nghị giải thích <button> và <label> thêm.
```

và nhấn xem trước, vùng `p#preview-output` hiển thị nguyên chuỗi. **Không tạo button mới, không tạo label mới** từ nội dung nhận xét.

### Vì sao nút xem trước có `hidden` ban đầu?

Nếu JS lỗi, nút preview không có hành vi; một nút không làm gì sẽ gây hiểu nhầm. `hidden` giúp ẩn điều khiển khi tính năng chưa được khởi tạo. Khi script đã gắn listener, nó mới cho nút xuất hiện.

`hidden` không được dùng cho nút submit chính; form POST vẫn phải dùng được.

### Giới hạn của ví dụ

`maxlength="5000"` được đo theo đơn vị độ dài HTML/UTF-16 code units, **không phải luôn là 5.000 ký tự người dùng nhìn thấy**. Cần kiểm thử Unicode và khớp quy tắc server. Đường dẫn `/nhan-xet` chỉ minh họa, server phải triển khai thật. Nút xem trước không xác nhận bình luận đã được lưu.

## 36. Kiểm thử: dữ liệu phải giữ đúng ý nghĩa đầu ra

Dùng **chuỗi vô hại** để kiểm tra trường plain text không vô tình thành markup:

| Dữ liệu thử | Kỳ vọng |
| --- | --- |
| `<strong>HTML</strong>` | Hiện dấu tag nguyên văn; không tạo strong |
| `A & B` | Giữ dấu `&` |
| `1 < 2 và 3 > 2` | Giữ toán tử so sánh |
| `"Trích dẫn" & 'nháy đơn'` | Giữ dấu nháy |
| `<button>Không phải nút</button>` | Không tạo button tương tác |
| `&lt;h1&gt;` | Hiện chính chuỗi entity nếu nó là text gốc |
| `Nguyễn Thị Mai` | Giữ Unicode |
| Chuỗi có newline | Giữ nội dung, hiển thị dòng bằng CSS phù hợp |
| Chuỗi rỗng | Thông báo trống có ý nghĩa |
| Chuỗi dài | Không phá bố cục; giới hạn theo nhu cầu |

Một kiểm tra trong Console:

```js
const target = document.querySelector("#preview-output");

target.textContent = "<strong>Chỉ là chữ</strong>";

console.assert(
  target.querySelector("strong") === null,
  "Không được tạo strong từ plain text"
);

console.assert(
  target.textContent.includes("<strong>"),
  "Phải giữ nguyên chuỗi đầu vào"
);
```

### DevTools và kiểm thử khả năng tiếp cận

1. Mở **Elements** để quan sát node con thực tế.
2. So `textContent` và `innerHTML` trong môi trường test.
3. Tìm xem có button, input hoặc form lạ được tạo hay không.
4. Kiểm tra **Console** có cảnh báo CSP/Trusted Types.
5. Với rich text, thử các tag được cho phép và không được cho phép theo policy trong môi trường có quyền thử nghiệm.
6. Thử CSS/JS lỗi, Network throttling và tắt cache.
7. Duyệt bằng Tab, trình đọc màn hình nếu có: tên điều khiển, thứ tự heading, link.
8. Kiểm tra cả **server-rendered và client-rendered** output; một luồng hiển thị có thể an toàn trong khi luồng còn lại không.

## 37. Những sai lầm thường gặp và cách sửa

### Lỗi 1: Gán bình luận vào `innerHTML`

```js
preview.innerHTML = textarea.value;
```

**Sửa:** `preview.textContent = textarea.value;` khi mục đích là plain text.

### Lỗi 2: Tin dữ liệu database tự trở thành trusted HTML

**Sửa:** xác định nguồn gốc và ngữ cảnh lúc xuất; lưu trữ không làm dữ liệu thành code đáng tin.

### Lỗi 3: Xóa chuỗi `<script>` bằng regex

**Sửa:** dùng text sink hoặc HTML sanitizer được kiểm chứng theo allowlist. HTML parser có nhiều cú pháp/namespace/attribute phức tạp.

### Lỗi 4: Escape trước `textContent`

```js
preview.textContent = "&lt;button&gt;";
```

**Sửa:** chuyển text gốc vào `textContent`, không encode thành entity trước.

### Lỗi 5: Escape HTML rồi dùng chuỗi như URL

**Sửa:** `new URL()` và kiểm tra scheme/origin/path theo policy riêng.

### Lỗi 6: Nghĩ `setAttribute()` an toàn với mọi attribute

**Sửa:** chỉ dùng các attribute được ứng dụng chọn; kiểm tra ngữ nghĩa của `href`, `srcdoc`, `on*` và những ngữ cảnh đặc biệt.

### Lỗi 7: Tin `DOMParser` hoặc `template` là sanitizer

**Sửa:** hiểu chúng là cơ chế parsing/chứa fragment, không phải công cụ lọc markup nguy hiểm.

### Lỗi 8: Nhầm `setHTMLUnsafe()` với `setHTML()`

**Sửa:** dùng safe API khi hỗ trợ, không bỏ sanitizer khi dùng các biến thể Unsafe.

### Lỗi 9: Trusted Types policy trả nguyên input

**Sửa:** policy phải thực hiện sanitization/validation đúng, được review và kiểm thử.

### Lỗi 10: Có CSP nên bỏ mọi phòng vệ ở sink

**Sửa:** CSP là defense in depth; chọn đúng sink và policy vẫn là nền tảng.

### Lỗi 11: Đoán cho phép HTML vì chuỗi chứa `<strong>`

**Sửa:** dựa vào nghiệp vụ của trường dữ liệu, không dựa vào hình dạng chuỗi.

### Lỗi 12: Xóa toàn bộ dấu `<` hoặc `>` trong tên/bình luận

**Sửa:** giữ chuỗi gốc, hiển thị bằng text API. Dữ liệu mã HTML trong bài học cần các ký tự đó.

### Lỗi 13: Tạo JavaScript từ input

**Sửa:** dùng callback cố định và dữ liệu riêng; không nối chuỗi thành script/inline handler.

### Lỗi 14: Cho link bất kỳ chỉ vì có tiền tố `https`

**Sửa:** parse URL, kiểm tra protocol/origin/path và quyền truy cập server.

### Lỗi 15: Chỉ sanitize lúc xem trước

**Sửa:** áp dụng pipeline cho mọi đường render, gồm kết quả đã lưu và server-side HTML.

### Lỗi 16: Sanitize rồi ghép tiếp dữ liệu thô

**Sửa:** không nối phần chưa kiểm soát vào chuỗi sắp đi qua HTML parser.

### Lỗi 17: Raw HTML trong Markdown được render thẳng

**Sửa:** định nghĩa policy, tắt raw HTML khi phù hợp hoặc sanitize HTML output.

### Lỗi 18: Rich text làm hỏng heading/link/form

**Sửa:** giới hạn tag/attribute tương tác và kiểm thử semantics/a11y.

### Lỗi 19: Dùng `iframe srcdoc` như text container

**Sửa:** với plain text, chọn `pre`/`p` và `textContent`.

### Lỗi 20: Xem parser chấp nhận là đủ an toàn

**Sửa:** phân biệt parser, validator, sanitizer, authorization và output encoding.

### Lỗi 21: Đặt text không tin cậy vào `script.textContent`/`style.textContent`

**Sửa:** hiểu **ngữ cảnh phần tử**; text API ở nơi thực thi/diễn giải code không làm dữ liệu tự trở thành lời hiển thị.

### Lỗi 22: Chỉ thử browser mới nhất

**Sửa:** feature-detect safe HTML APIs và Trusted Types, có fallback an toàn trên môi trường mục tiêu.

### Lỗi 23: Không thử Unicode, dấu &, nháy và chuỗi giống tag

**Sửa:** xây bảng test chứa các ví dụ lành tính, đối chiếu text lẫn DOM tree.

### Lỗi 24: Dùng `innerHTML` chỉ để xuống dòng

**Sửa:** `white-space: pre-wrap` cho plain text hoặc tạo node `br` do ứng dụng kiểm soát.

### Lỗi 25: Xử lý hoàn toàn ở client rồi bỏ qua server

**Sửa:** backend vẫn kiểm tra quyền, giới hạn dữ liệu, CSRF, bảo vệ riêng tư và escaping khi render response.

## 38. Bài thực hành: sửa trang kết quả học tập có nguy cơ injection

**Bối cảnh:** API trả bốn trường:

- `title`: tiêu đề bài học, **plain text**.
- `summary`: mô tả, **plain text**, có thể chứa ví dụ HTML.
- `url`: đường dẫn bài học, được phép **cùng origin, dưới `/tai-lieu/`**.
- `teacherNote`: **rich HTML** với chính sách chỉ cho `p`, `strong`, `em`, `ul` và `li`.

Mã ban đầu cố tình sai:

```html
<div id="result"></div>
```

```js
function showLesson(data) {
  document.querySelector("#result").innerHTML =
    "<h2>" + data.title + "</h2>" +
    "<p>" + data.summary + "</p>" +
    '<a href="' + data.url + '">Đọc bài học</a>' +
    "<div>" + data.teacherNote + "</div>";
}
```

### Yêu cầu

1. Phân loại bốn trường theo ngữ cảnh đầu ra.
2. Giải thích tại sao `title` chứa `<strong>` vẫn phải hiển thị như text.
3. Tạo `h2`/`p` bằng DOM API; gán dữ liệu qua `textContent`.
4. Tạo link `a` có URL được kiểm tra theo contract.
5. Nếu URL không hợp lệ, hiện thông báo bằng text, không tạo link nguy hiểm.
6. Nêu hai cách hỗ trợ rich HTML: safe HTML API với allowlist tùy chỉnh hoặc sanitizer được review.
7. Giải thích tại sao `DOMParser` đơn thuần không thay sanitizer.
8. Giải thích tại sao `setAttribute("href", rawUrl)` chưa đủ.
9. Giữ heading `h1`/`main` và các link HTML gốc khi JS lỗi.
10. Thử plain text với `<strong>Xin chào</strong>`, `A & B` và `&lt;h1&gt;`.
11. So DOM tree khi dùng text sink và HTML sink.
12. Phân biệt HTML encoding với sanitization.
13. Giải thích vai trò và giới hạn CSP/Trusted Types.
14. Đề xuất fallback khi `Element.setHTML()` chưa được hỗ trợ.
15. Kể ba rủi ro ngoài XSS của rich HTML không kiểm soát.

<details>
<summary>Đáp án gợi ý — mở sau khi tự làm</summary>

| Trường | Loại dữ liệu | Xử lý |
| --- | --- | --- |
| `title` | Plain text | `h2.textContent` |
| `summary` | Plain text | `p.textContent` |
| `url` | URL theo contract | Parse URL, kiểm tra protocol/origin/path |
| `teacherNote` | Rich HTML được phép có giới hạn | Sanitizer theo allowlist trước khi render |

### HTML nền

```html
<main>
  <h1>Tài liệu học HTML</h1>

  <section aria-labelledby="result-title">
    <h2 id="result-title">Bài học được chọn</h2>
    <div id="result"></div>
  </section>

  <p><a href="/tai-lieu">Xem danh sách tài liệu</a></p>
</main>
```

### JavaScript DOM-first

```js
function allowedLessonUrl(raw) {
  if (typeof raw !== "string") return null;

  try {
    const url = new URL(raw, location.origin);

    if (url.origin !== location.origin) return null;
    if (url.protocol !== "https:" &&
        url.protocol !== "http:") {
      return null;
    }
    if (!url.pathname.startsWith("/tai-lieu/")) {
      return null;
    }

    return url.href;
  } catch {
    return null;
  }
}

function showLesson(data) {
  const root = document.querySelector("#result");
  if (!root) return;

  const heading = document.createElement("h3");
  heading.textContent = String(data.title ?? "");

  const summary = document.createElement("p");
  summary.textContent = String(data.summary ?? "");

  const navigation = document.createElement("p");
  const destination = allowedLessonUrl(data.url);

  if (destination) {
    const link = document.createElement("a");
    link.href = destination;
    link.textContent = "Đọc bài học";
    navigation.append(link);
  } else {
    navigation.textContent = "Liên kết chưa khả dụng.";
  }

  const noteHeading = document.createElement("h3");
  noteHeading.textContent = "Ghi chú giảng viên";

  const note = document.createElement("div");
  if (typeof note.setHTML === "function") {
    note.setHTML(String(data.teacherNote ?? ""));
  } else {
    note.textContent = String(data.teacherNote ?? "");
  }

  root.replaceChildren(
    heading, summary, navigation, noteHeading, note
  );
}
```

**Giới hạn quan trọng:** `setHTML()` với sanitizer mặc định giúp loại XSS-unsafe markup nhưng **không nhất thiết chỉ cho đúng năm tag của yêu cầu nghiệp vụ**. Để tuân thủ policy cụ thể, cần cấu hình sanitizer giới hạn theo allowlist `p`/`strong`/`em`/`ul`/`li` hoặc dùng thư viện/policy đã review. Ví dụ trên tập trung minh họa ranh giới và fallback an toàn, **không tuyên bố policy rich HTML đã hoàn chỉnh**.

### Thử văn bản

```js
showLesson({
  title: "<strong>Bài HTML</strong>",
  summary: "A & B, xem &lt;h1&gt; như chữ.",
  url: "/tai-lieu/html",
  teacherNote: "<p>Học <em>từng phần</em>.</p>"
});

const heading = document.querySelector("#result h3");

console.assert(
  heading.textContent === "<strong>Bài HTML</strong>"
);
console.assert(heading.querySelector("strong") === null);
```

### Các câu giải thích

- `DOMParser` chỉ phân tích, không tự loại bỏ cấu trúc gây hại.
- `href` có ngữ nghĩa URL nên cần kiểm tra scheme/origin/path.
- HTML encoding dùng để **hiển thị chữ trong source HTML**; sanitization lọc markup nhằm **cho phép một tập HTML được render**.
- CSP là lớp phòng vệ; Trusted Types kiểm soát sink qua policy; **policy vẫn phải đúng**.
- Browser không hỗ trợ `setHTML()` có thể dùng fallback plain text hoặc sanitizer được kiểm chứng.
- Rich HTML không kiểm soát có thể gây **form giả**, **heading/landmark sai**, **link lừa người dùng**, **request theo dõi** hoặc **giao diện bị che**.

</details>

## 39. Bảng kiểm tra trước khi xuất bản

- [ ] Đã xác định nội dung là **plain text hay rich HTML** theo hợp đồng?
- [ ] Không quyết định parse HTML chỉ vì chuỗi có dấu `<`?
- [ ] Đã phân loại nguồn từ form, API, CMS và dữ liệu lưu trữ?
- [ ] Plain text đi qua `textContent` hoặc text node?
- [ ] Không gán comment, tiêu đề bài học, tên người vào `innerHTML`?
- [ ] Không nhầm `innerText` với `textContent`?
- [ ] Dùng `createElement`/`append` cho cấu trúc động do ứng dụng kiểm soát?
- [ ] Không dùng `outerHTML`, `insertAdjacentHTML`, `document.write` với input thô?
- [ ] Không coi `DOMParser` hoặc `template` là sanitizer?
- [ ] Không dùng regex thay HTML sanitizer?
- [ ] Encoding đúng ngữ cảnh HTML text/attribute/URL/JS/CSS?
- [ ] Không double-encode trước khi dùng `textContent`?
- [ ] Không lưu chuỗi HTML entity như text gốc nếu không có yêu cầu?
- [ ] Server render có autoescaping và không bật raw slot cho plain text?
- [ ] URL nguồn ngoài được parse và kiểm tra theo policy?
- [ ] Không tin `setAttribute("href", input)` tự làm URL an toàn?
- [ ] Không cho dữ liệu người dùng tự chọn tên attribute hoặc event handler?
- [ ] Không đưa giá trị tùy ý vào `script`, `style` hoặc inline handler?
- [ ] Rich HTML có allowlist tag theo nhu cầu?
- [ ] Rich HTML có allowlist attribute và URL riêng?
- [ ] Sanitizer được bảo trì, có regression tests?
- [ ] Không nối chuỗi thô sau sanitization rồi đưa vào HTML sink?
- [ ] Phân biệt safe `setHTML()` với `setHTMLUnsafe()`?
- [ ] Feature-detect API mới và có fallback an toàn?
- [ ] Trusted Types policy có làm sạch đúng, không trả input thô?
- [ ] CSP được kiểm thử và không được coi là thay sanitization?
- [ ] Markdown renderer output được xử lý theo rich-content policy?
- [ ] Không cho inline SVG/iframe/form tùy ý khi không cần?
- [ ] Nếu dùng iframe, đã xem xét sandbox/origin và rủi ro nội dung giả mạo?
- [ ] Link có tên rõ và URL hợp lệ?
- [ ] Ảnh trong rich text có nguồn được phép và `alt`?
- [ ] Heading/landmark/thứ tự focus không bị phá sau render?
- [ ] HTML có `lang`, `meta charset`, `main` và heading phù hợp?
- [ ] Form có `label`, `name`, `method` và endpoint thực?
- [ ] JS lỗi, nội dung cốt lõi và điều hướng vẫn hoạt động?
- [ ] CSS/ảnh lỗi, thông tin chính còn hiểu được?
- [ ] Nút nâng cấp chỉ hiện sau khi JS đã khởi tạo thành công?
- [ ] Đã thử `<`, `>`, `&`, dấu nháy, Unicode và newline?
- [ ] Đã kiểm tra DOM tree thật, không chỉ nhìn màn hình?
- [ ] Đã thử CSP/Trusted Types enforcement trong môi trường mục tiêu?
- [ ] Đã kiểm tra cả server-rendered và client-rendered output?
- [ ] Server vẫn kiểm tra quyền, độ dài, CSRF và bảo vệ dữ liệu cá nhân?

## 40. Ghi nhớ

- **Plain text là dữ liệu để hiển thị**, kể cả khi có `<button>`, `<strong>` hoặc dấu `&`.
- **`textContent`, `createTextNode()` và DOM API tạo cấu trúc cố định** là lựa chọn mặc định để đưa văn bản không tin cậy lên màn hình.
- **`innerHTML`, `outerHTML`, `insertAdjacentHTML()` và `document.write()` phân tích chuỗi thành markup**; parser không đồng nghĩa sanitizer.
- **Không có một hàm escape cho mọi ngữ cảnh.** HTML text, attribute, URL, JavaScript, CSS và iframe có ranh giới riêng.
- **`setAttribute` tránh nối HTML** nhưng URL hoặc attribute có hành vi vẫn cần kiểm tra.
- **Rich HTML chỉ được phép khi nghiệp vụ thật sự cần**, với chính sách tag/attribute/URL và sanitizer phù hợp.
- **HTML Sanitizer API safe methods** như `setHTML()` có baseline lọc XSS; phương thức `Unsafe` không tương đương nếu không có sanitizer. Cần kiểm tra hỗ trợ trình duyệt.
- **Trusted Types** giúp kiểm soát injection sinks qua policy; **CSP** là defense in depth. Không cơ chế nào biến policy sai thành đúng.
- **`DOMParser` và `template` có thể tạo nội dung tách biệt/inert**, nhưng không tự biến nội dung thành an toàn khi chuyển vào DOM sống.
- **HTML ngữ nghĩa, accessibility và progressive enhancement** phải đi cùng bảo mật: heading, link, form và nhãn giữ ý nghĩa ngay cả khi JavaScript/CSS lỗi.
- **Kiểm thử DOM thật:** với plain text, chuỗi giống tag không được tạo ra phần tử tương tác mới.

**Tài liệu tham khảo:**

- [WHATWG HTML Living Standard – Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): HTML parser và cách tạo DOM.
- [WHATWG HTML Living Standard – Dynamic markup insertion](https://html.spec.whatwg.org/multipage/dynamic-markup-insertion.html): `innerHTML`, `outerHTML` và markup APIs.
- [MDN – Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): HTML injection sink, cảnh báo XSS.
- [MDN – Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent): cách gán văn bản DOM.
- [MDN – Element.insertAdjacentText()](https://developer.mozilla.org/en-US/docs/Web/API/Element/insertAdjacentText): chèn text.
- [MDN – HTML Sanitizer API](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Sanitizer_API): safe/unsafe methods và baseline.
- [MDN – Element.setHTML()](https://developer.mozilla.org/en-US/docs/Web/API/Element/setHTML): sanitization an toàn.
- [MDN – Document.parseHTML()](https://developer.mozilla.org/en-US/docs/Web/API/Document/parseHTML_static): parse HTML có sanitizer.
- [MDN – Document.parseHTMLUnsafe()](https://developer.mozilla.org/en-US/docs/Web/API/Document/parseHTMLUnsafe_static): giới hạn API Unsafe.
- [MDN – DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString): parse HTML/XML không đồng nghĩa sanitize.
- [MDN – Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): TrustedHTML, policy và injection sinks.
- [MDN – Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): lớp bảo vệ trình duyệt bổ sung.
- [OWASP – Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): encoding, safe sinks và HTML sanitizer.
- [OWASP – DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): ranh giới dữ liệu/DOM.
- [DOMPurify – Repository and usage guidance](https://github.com/cure53/DOMPurify): thư viện sanitization, cần review phiên bản/cấu hình.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn và hành vi form gốc.
- [W3C WAI – Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế cho hình ảnh.
