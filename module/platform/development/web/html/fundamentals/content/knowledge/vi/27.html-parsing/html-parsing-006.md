# Character reference, raw text và các trạng thái phân tích đặc biệt

> **Chương:** Phân tích tài liệu  
> **Trọng tâm:** Hiểu cách HTML parser chuyển **byte → ký tự → token → DOM**, đặc biệt khi gặp **character reference** (tham chiếu ký tự), nội dung **RCDATA**, **RAWTEXT**, **script data**, **PLAINTEXT** và các trạng thái/token đặc biệt. Cùng một chuỗi ký tự như `&amp;`, `&lt;` hoặc `</script>` có thể cho kết quả **khác nhau theo ngữ cảnh phân tích**. Hiểu quy tắc này giúp viết HTML có ngữ nghĩa, hiển thị ví dụ mã nguồn đúng và tránh lỗi DOM hoặc rủi ro bảo mật do nhầm lẫn giữa “văn bản” và “markup”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả quan hệ giữa **mã hóa ký tự**, **tokenization** và **tree construction** trong HTML parser.
2. Giải thích character reference đặt tên (`&amp;`, `&lt;`, `&quot;`, `&nbsp;`) và dạng số thập phân/thập lục phân (`&#60;`, `&#x3C;`).
3. Dự đoán vì sao `&lt;strong&gt;` cho ra **chữ** `<strong>` chứ không tạo phần tử `strong`.
4. Phân biệt **Data**, **RCDATA**, **RAWTEXT**, **Script data**, **PLAINTEXT** và một số cơ chế có điều kiện như `noscript` hoặc CDATA.
5. Nêu các phần tử tiêu biểu: `title` và `textarea` dùng RCDATA; `style` dùng RAWTEXT; `script` dùng cơ chế script data riêng.
6. Giải thích vì sao `&amp;` trong văn bản thông thường được giải mã, nhưng trong `<script>` hoặc `<style>` lại không được HTML parser giải mã thành ký tự `&`.
7. Hiểu **appropriate end tag**: chuỗi kết thúc đúng tên phần tử có thể chấm dứt một vùng raw-text/RCDATA/script ngay cả khi tác giả định viết nó như một phần chuỗi JavaScript hoặc CSS.
8. Dùng `textContent`, `value` và HTML escaping theo **đúng ngữ cảnh**, tránh đưa dữ liệu không tin cậy vào script/style và tránh nhầm với `innerHTML`.
9. Kiểm tra sự khác nhau giữa **View Source**, **DOM trong DevTools**, `textContent`, `innerHTML` và hành vi hiển thị.
10. Viết một trang mẫu đọc được khi CSS hoặc JavaScript lỗi, có ví dụ mã nguồn được escape chính xác và bài thử kiểm tra parser bằng Console.

## 1. Vì sao “dấu nhỏ hơn” hoặc dấu `&` có thể làm thay đổi cả trang?

Xét hai đoạn:

~~~html
<p>Học phần tử <strong>strong</strong>.</p>
<p>Viết mã &lt;strong&gt; để minh họa.</p>
~~~

Ở dòng thứ nhất, chuỗi `<strong>` là **thẻ mở** và `</strong>` là **thẻ đóng**. Trình duyệt tạo phần tử `strong` thật trong DOM.

Ở dòng thứ hai, `&lt;` và `&gt;` là **character references**. Sau bước phân tích, nội dung người dùng nhìn thấy là **“Viết mã <strong> để minh họa.”**, nhưng `<strong>` trong câu này **chỉ là ký tự văn bản**. HTML parser không lấy ký tự `<` vừa giải mã rồi chạy lại toàn bộ tokenizer như thể nó vừa gặp một thẻ trong mã nguồn.

Điều này nghe đơn giản, nhưng quyết định cách xử lý:

- Ví dụ mã HTML trong bài học.
- Thuộc tính `href` chứa nhiều tham số truy vấn.
- Tên học viên có dấu `&` hoặc dấu ngoặc kép.
- Textarea cho phép viết HTML dưới dạng văn bản.
- Script JSON nhúng trong trang.
- CSS nằm trong `<style>`.
- Chuỗi có `</script>` bên trong JavaScript.

**Câu hỏi trung tâm:** ký tự này được tokenizer nhìn thấy ở **trạng thái nào**?

## 2. HTML parser có hai công đoạn chính cần phân biệt

Một cách nhìn thực dụng:

~~~text
Byte của tài liệu HTML
        │
        ▼
Giải mã ký tự (encoding, ví dụ UTF-8)
        │
        ▼
Chuỗi ký tự Unicode đầu vào của parser
        │
        ▼
Tokenizer (máy trạng thái)
  ├─ Data
  ├─ Tag open / Tag name / Attribute value
  ├─ Character reference
  ├─ RCDATA
  ├─ RAWTEXT
  ├─ Script data và các trạng thái con
  ├─ PLAINTEXT
  └─ Comment, DOCTYPE, ...
        │
        ▼
Các token: Start tag / End tag / Character / Comment / DOCTYPE / EOF
        │
        ▼
Tree construction (các insertion modes)
        │
        ▼
DOM Document với element, text, comment, ...
~~~

Đây là **mô hình học tập giản lược**, không phải sơ đồ toàn bộ thuật toán của HTML Living Standard. Trình phân tích HTML là thuật toán gia tăng và có sự phối hợp qua lại giữa tokenizer và tree builder. Một số thẻ và insertion mode khiến trạng thái tokenizer thay đổi.

### 2.1. Giải mã ký tự diễn ra trước việc hiểu ký tự đó là markup

Trong tài liệu UTF-8:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ phân tích HTML</title>
  </head>
  <body>
    <p>Tiếng Việt: ă, â, đ, ê, ô, ơ, ư.</p>
  </body>
</html>
~~~

`charset="utf-8"` liên quan tới cách trình duyệt hiểu **byte thành ký tự**. Nó **không** tự biến `&lt;` thành phần tử HTML, và cũng **không thay thế** bước xử lý character references.

### 2.2. Tokenizer đọc ký tự theo **trạng thái**

Ví dụ cùng chuỗi:

~~~text
&amp;
~~~

- Nếu tokenizer đang ở **Data state**, chuỗi này thường được nhận thành character reference và phát ra ký tự `&`.
- Nếu đang ở **RCDATA state**, chuỗi này cũng được nhận thành ký tự `&`.
- Nếu đang ở **RAWTEXT** hoặc **Script data**, chuỗi đó thường được đưa vào nội dung văn bản **nguyên dạng `&amp;`**, không được giải mã theo quy tắc character reference của HTML.

Không thể kết luận chính xác chỉ bằng cách nhìn chuỗi ký tự; phải biết **vị trí và trạng thái phân tích**.

### 2.3. Tokenization khác tree construction

Ví dụ:

~~~html
<p>Đoạn thứ nhất
<p>Đoạn thứ hai
~~~

Tokenizer phát ra các start-tag token `p` và text. Nhưng tree builder có quy tắc xử lý thẻ `p` mới khi một `p` trước đang mở: nó có thể **tự đóng đoạn trước** trong DOM dù mã nguồn thiếu `</p>`.

Vì vậy:

- **Tokenizer** trả lời “đọc dãy ký tự thành token nào?”.
- **Tree builder** trả lời “dựa trên token và ngữ cảnh, tạo/cập nhật DOM ra sao?”.

Bài này tập trung vào các **trạng thái tokenizer** và những trường hợp parser đặc biệt; không được nhầm chúng với các **insertion modes** của tree builder như “in body”, “in head”, “in table”.

## 3. Character reference là gì?

**Character reference** là cú pháp cho phép viết một hoặc nhiều ký tự Unicode thông qua mã đại diện trong mã nguồn HTML, thường bắt đầu bằng dấu `&`.

Hai nhóm lớn:

1. **Named character reference** — dùng tên, ví dụ `&lt;`, `&amp;`, `&nbsp;`.
2. **Numeric character reference** — dùng giá trị Unicode dạng thập phân hoặc thập lục phân, ví dụ `&#60;`, `&#x3C;`.

Ví dụ:

~~~html
<p>Điều kiện: 2 &lt; 5 và 9 &gt; 4.</p>
<p>Tên nhóm: HTML &amp; CSS.</p>
<p>Học viên nói: &quot;Tôi đã hoàn thành!&quot;</p>
~~~

Giao diện hiển thị:

~~~text
Điều kiện: 2 < 5 và 9 > 4.
Tên nhóm: HTML & CSS.
Học viên nói: "Tôi đã hoàn thành!"
~~~

### 3.1. Các reference phổ biến

| Cú pháp **trong source HTML** | Ký tự sau khi được giải mã | Mục đích hay gặp |
| --- | --- | --- |
| `&amp;` | `&` | Viết dấu ampersand trong text hoặc attribute. |
| `&lt;` | `<` | Viết dấu nhỏ hơn mà không mở thẻ. |
| `&gt;` | `>` | Viết dấu lớn hơn rõ ràng trong ví dụ mã. |
| `&quot;` | `"` | Viết dấu ngoặc kép; đặc biệt hữu ích trong giá trị thuộc tính dùng `"`. |
| `&apos;` | `'` | Viết dấu nháy đơn; có hỗ trợ trong HTML hiện đại. |
| `&nbsp;` | Khoảng trắng không ngắt dòng (U+00A0) | Giữ hai cụm không bị tách dòng khi có chủ đích. |
| `&copy;` | © | Ký hiệu bản quyền. |
| `&mdash;` | — | Gạch ngang dài. |

**Chú ý về bảng:** cột đầu là cách viết trong mã nguồn. Trong chính tệp Markdown bài học, chúng được biểu diễn bằng dấu backtick để người học nhìn rõ cú pháp. Khi bạn sao chép vào HTML thật, dùng một dấu `&` đầu tiên như ví dụ.

### 3.2. Không phải mọi từ sau `&` đều là tên hợp lệ

HTML có một danh sách **named character references được định nghĩa trước**. Không có quy tắc “viết `&ten-tuy-y;` là tạo được thực thể mới” trong tài liệu `text/html`.

Ví dụ:

~~~html
<p>&lt; là một ký tự đặc biệt.</p>
<p>&khong-co-ten-nay; không phải tên được định nghĩa.</p>
~~~

Trong trường hợp thứ hai, parser **không tự tạo ký tự mới** từ tên không tồn tại. Hành vi lỗi và giữ lại chuỗi ký tự tuân theo thuật toán HTML; nên sửa dữ liệu/markup thay vì dựa vào một reference không được định nghĩa.

### 3.3. Tên reference phân biệt hoa/thường

Tên reference được tra theo danh sách tên chính xác. Không nên giả định đổi chữ hoa/thường tùy ý cũng có tác dụng.

~~~html
<p>&copy; dùng một tên được định nghĩa.</p>
~~~

Một số tên tồn tại dưới **nhiều biến thể viết hoa** do lý do lịch sử, nhưng điều đó không đồng nghĩa mọi biến thể đều hợp lệ.

### 3.4. Dấu chấm phẩy: nên luôn viết đủ

~~~html
<!-- Rõ ràng, nên dùng. -->
<p>HTML &amp; CSS.</p>

<!-- Một số tên lịch sử có thể được chấp nhận khi thiếu dấu ;,
     nhưng không nên dựa vào ngoại lệ này. -->
<p>HTML &amp CSS.</p>
~~~

HTML parser hỗ trợ một số **legacy named references** thiếu dấu chấm phẩy để tương thích với tài liệu cũ. Nhưng quy tắc khác nhau giữa **văn bản** và **giá trị thuộc tính**, có thể gây kết quả bất ngờ. Khi tác giả viết HTML mới, **luôn kết thúc reference bằng dấu `;`**.

### 3.5. Không dùng character reference để che một dấu `&` không chủ đích

Trong văn bản bình thường:

~~~html
<p>HTML &amp; CSS là hai công nghệ liên quan.</p>
~~~

Trong URL ở HTML source:

~~~html
<a href="/tim-kiem?q=html&amp;lang=vi">Tìm kiếm bài học</a>
~~~

Ở giá trị thuộc tính `href`, `&amp;` được HTML parser giải mã thành dấu `&` thực. DOM nhận được URL có hai tham số `q=html` và `lang=vi`. Đây là khác biệt giữa **cú pháp HTML source** và **giá trị DOM sau parsing**.

## 4. Numeric character references: thập phân và thập lục phân

Numeric references dùng mã Unicode:

~~~html
<p>Dấu nhỏ hơn: &#60; hoặc &#x3C;.</p>
<p>Dấu lớn hơn: &#62; hoặc &#x3E;.</p>
<p>Ký tự ©: &#169; hoặc &#xA9;.</p>
<p>Biểu tượng: &#x1F600;.</p>
~~~

Sau parsing:

~~~text
Dấu nhỏ hơn: < hoặc <.
Dấu lớn hơn: > hoặc >.
Ký tự ©: © hoặc ©.
Biểu tượng: 😀.
~~~

### 4.1. Cú pháp cơ bản

| Dạng | Cấu trúc | Ví dụ |
| --- | --- | --- |
| Thập phân | `&#<số-thập-phân>;` | `&#60;` |
| Thập lục phân | `&#x<số-hex>;` hoặc `&#X<số-hex>;` | `&#x3C;` |

Đoạn trên dùng cách trình bày có dấu ngoặc nhọn trong mô tả `<số-thập-phân>` để chỉ vị trí thay thế; không phải cú pháp HTML thật. Ví dụ hợp lệ là `&#60;` và `&#x3C;`.

### 4.2. Unicode code point, không phải tên thẻ

`&#60;` tương ứng code point **U+003C**, chính là ký tự `<`. Nhưng khi reference được giải mã trong **Data state**, ký tự đó được **phát ra như một character token**, không quay lại tokenizer để thành dấu mở tag.

Ví dụ:

~~~html
<p>&#60;button&#62;Nhấn&#60;/button&#62;</p>
~~~

Giao diện sẽ hiển thị chuỗi:

~~~text
<button>Nhấn</button>
~~~

**Không có nút bấm thật** được sinh ra từ chuỗi reference ấy.

### 4.3. Dấu chấm phẩy vẫn nên có

Một số reference số thiếu dấu `;` có thể được parser xử lý để tương thích, nhưng có thể gây **parse error** hoặc rủi ro nhầm ranh giới số. Ví dụ với dãy chữ/số phía sau, rất khó đọc chính xác nơi reference dừng.

Hãy viết:

~~~html
<p>&#169; 2026.</p>
<p>&#x3C;div&#x3E;</p>
~~~

không viết cố ý thiếu dấu kết thúc.

### 4.4. Một số mã số không hợp lệ được phục hồi theo quy tắc parser

HTML parser không cho phép mọi giá trị số biến thành một Unicode scalar value hợp lệ. Chẳng hạn:

- U+0000 (NUL).
- Những giá trị thuộc vùng surrogate U+D800..U+DFFF.
- Giá trị lớn hơn U+10FFFF.

Ở các trường hợp không hợp lệ nhất định, parser thay bằng ký tự thay thế **U+FFFD**; một số mã control có quy tắc tương thích lịch sử riêng. Đó là **cơ chế phục hồi parse error**, không phải cách mã hóa dữ liệu nên chủ động dùng.

**Trong sản phẩm:** lưu chuỗi Unicode hợp lệ và escape theo ngữ cảnh, không phát sinh những numeric references sai rồi trông chờ trình duyệt tự xử lý ổn.

## 5. Data state: bối cảnh thông thường trong nội dung HTML

Khi parser đang đọc phần nội dung thông thường của `<body>`, tokenizer chủ yếu ở **Data state**.

Hai ký tự đáng chú ý:

- `<` có thể bắt đầu **markup** như start tag, end tag, comment.
- `&` có thể bắt đầu **character reference**.

Ví dụ:

~~~html
<main>
  <h1>Ví dụ về text</h1>
  <p>Tổng: 3 &lt; 7 và HTML &amp; CSS.</p>
  <p>Đoạn <strong>quan trọng</strong> có phần tử strong thật.</p>
</main>
~~~

### 5.1. Data state nhận reference rồi phát ký tự text

~~~html
<p id="vi-du-data">&lt;strong&gt;Xin chào&lt;/strong&gt;</p>
~~~

Sau parsing, `p` có **text node** với giá trị:

~~~text
<strong>Xin chào</strong>
~~~

Nó **không** có hậu duệ `strong`:

~~~js
const p = document.getElementById("vi-du-data");

console.log(p.textContent);
// "<strong>Xin chào</strong>"

console.log(p.querySelector("strong"));
// null
~~~

### 5.2. Reference không được giải mã đệ quy

~~~html
<p id="hai-lop">&amp;lt;button&amp;gt;</p>
~~~

Sau một lần parsing, `textContent` là:

~~~text
&lt;button&gt;
~~~

Không trở thành ký tự `<button>` và càng không thành button element. Muốn tạo **chữ** `<button>` trong giao diện, dùng:

~~~html
<p>&lt;button&gt;</p>
~~~

Một lần giải mã reference là một bước trong tokenization, không phải một hàm lặp tới khi chuỗi không còn dấu `&`.

### 5.3. `<code>` và `<pre>` vẫn cần escape HTML

Đây là lỗi rất thường gặp trong bài viết lập trình:

~~~html
<!-- Sai ý định: strong trở thành một element trong code. -->
<code><strong>Xin chào</strong></code>
~~~

Nếu cần **hiển thị mã thẻ**:

~~~html
<code>&lt;strong&gt;Xin chào&lt;/strong&gt;</code>
~~~

Hoặc:

~~~html
<pre><code>&lt;ul&gt;
  &lt;li&gt;Bài 1&lt;/li&gt;
&lt;/ul&gt;</code></pre>
~~~

**Điểm then chốt:** `<code>` và `<pre>` có ngữ nghĩa trình bày mã/định dạng sẵn, nhưng **không chuyển tokenizer sang RAWTEXT state**. Dấu `<` trong mã nguồn HTML vẫn có thể được hiểu là markup nếu bạn không escape.

### 5.4. Literal `&` khi không có reference

Không phải mọi dấu `&` đều bắt đầu một reference hợp lệ, nhưng để HTML mới **dễ đọc, dễ kiểm tra và không vô tình khớp reference**, hãy viết `&amp;` cho dấu `&` có nghĩa văn bản.

Đặc biệt với URL hoặc dữ liệu chứa nhiều dấu `&`, sử dụng escaping đúng ngữ cảnh trong mã nguồn là lựa chọn bền vững.

## 6. Character references trong **giá trị thuộc tính**

Tokenizer có những trạng thái riêng cho:

- Attribute value (double-quoted).
- Attribute value (single-quoted).
- Attribute value (unquoted).

Character references có thể được nhận trong **giá trị**, nhưng chi tiết khác Data state ở một số tình huống lịch sử.

### 6.1. Dấu nháy trong giá trị thuộc tính

~~~html
<p title="Câu nói: &quot;Học HTML&quot;">Di chuột để xem.</p>
~~~

Trong HTML source, `&quot;` không đóng attribute sớm; nó được tokenizer xử lý thành ký tự `"` **trong giá trị**. DOM có:

~~~js
const p = document.querySelector("p[title]");
console.log(p.getAttribute("title"));
// 'Câu nói: "Học HTML"'
~~~

Đừng nhầm ký tự dấu nháy **sinh ra từ character reference** với một dấu nháy **xuất hiện trực tiếp trong source** và được tokenizer dùng để kết thúc giá trị thuộc tính.

### 6.2. URL có nhiều tham số

~~~html
<a href="/tim?q=html&amp;sort=recent&amp;lang=vi">
  Tìm bài HTML mới
</a>
~~~

HTML parser giải mã `&amp;` trong giá trị thuộc tính. Khi đọc:

~~~js
const link = document.querySelector("a[href^='/tim']");
console.log(link.getAttribute("href"));
// "/tim?q=html&sort=recent&lang=vi"
~~~

`getAttribute()` trả về **giá trị thuộc tính sau HTML parsing**, không phải từng byte mã nguồn.

### 6.3. Vì sao không nên bỏ dấu `;` trong attribute?

Một số named references cũ có thể không cần dấu `;` trong text state. Nhưng trong giá trị thuộc tính, nếu tên thiếu dấu `;` và **ký tự kế tiếp là chữ ASCII, chữ số ASCII hoặc dấu `=`**, parser có quy tắc đặc biệt để **không diễn giải** một số chuỗi đó như named reference.

Điều này nhằm giảm việc vô tình phá URL hoặc nội dung cũ. Nhưng kết quả khó dự đoán khi chỉ đọc lướt source.

**Ví dụ nguyên tắc:** thay vì dựa vào `&copy` thiếu dấu chấm phẩy rồi ghép tiếp `=abc`, hãy viết đầy đủ `&copy;` nếu thật sự muốn ký tự ©, hoặc `&amp;copy=abc` nếu muốn văn bản `&copy=abc`. Không dùng ngoại lệ của parser như cách tối ưu ký tự.

### 6.4. Escaping đúng không chỉ là thay mỗi dấu `<`

Trong **text node**, dấu `<` và `&` là hai ký tự quan trọng cần escape đúng mục đích.

Trong **quoted attribute**, còn cần xử lý **dấu nháy đang dùng làm delimiter**:

~~~html
<!-- Đúng khi văn bản title cần dấu ngoặc kép. -->
<p title="Tên bài: &quot;HTML cơ bản&quot;">Bài học</p>
~~~

Với dữ liệu không tin cậy được render phía server, hãy dùng **escaping theo HTML attribute context**, không tự ghép chuỗi HTML bằng cách thay vài ký tự thủ công rồi bỏ qua phần còn lại.

### 6.5. Không đặt HTML markup vào một attribute rồi mong nó được parse thành con

~~~html
<p title="&lt;strong&gt;Quan trọng&lt;/strong&gt;">Bài học</p>
~~~

Giá trị `title` trở thành chuỗi `<strong>Quan trọng</strong>`, **không tạo phần tử strong**. Attribute chứa dữ liệu thuộc tính, không phải một document con được HTML parser phân tích lại như markup.

## 7. RCDATA: văn bản có giải mã character references

**RCDATA** viết tắt của *replaceable character data*. Trong HTML parsing, những phần tử tiêu biểu sử dụng chế độ này là:

- `<title>`.
- `<textarea>`.

Trong RCDATA:

1. **Character references vẫn được xử lý.**
2. Các chuỗi trông như thẻ mở, ví dụ `<b>`, thường được phát ra như **text**.
3. Một **appropriate end tag** — end tag đúng với phần tử RCDATA đang mở — có thể kết thúc chế độ này.
4. Sau khi kết thúc, parser tiếp tục xử lý các token theo ngữ cảnh bên ngoài.

### 7.1. `<title>`: entity được giải mã, markup thông thường không thành node

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>HTML &amp; CSS: &lt;title&gt; là gì?</title>
  </head>
  <body>
    <h1>Ví dụ title</h1>
  </body>
</html>
~~~

Giá trị tiêu đề của trang sau parsing là:

~~~text
HTML & CSS: <title> là gì?
~~~

Bạn có thể kiểm tra:

~~~js
console.log(document.title);
// "HTML & CSS: <title> là gì?"
~~~

Chuỗi `&amp;` chuyển thành `&`, và `&lt;title&gt;` chuyển thành chữ `<title>`, **không tạo phần tử title lồng nhau**.

### 7.2. `<textarea>`: dữ liệu ban đầu là text, không tạo HTML con

~~~html
<label for="ma-html">Nhập mã HTML để thử</label>
<textarea id="ma-html" rows="5" cols="35">
&lt;h1&gt;Xin chào&lt;/h1&gt;
&amp; là ký tự ampersand.
</textarea>
~~~

Nội dung ban đầu của textarea:

~~~text
<h1>Xin chào</h1>
& là ký tự ampersand.
~~~

Textarea là **điều khiển nhập văn bản**, không tự render các thẻ `h1` mà người dùng gõ vào. Khi lấy dữ liệu để hiển thị như code:

~~~js
const textarea = document.getElementById("ma-html");
console.log(textarea.value);
~~~

`textarea.value` là **giá trị hiện tại** của điều khiển, có thể đã khác nội dung ban đầu nếu người dùng nhập sửa. Với ví dụ nội dung mã nguồn, đây thường là API cần đọc; đừng suy rằng `textarea.innerHTML` phản ánh mọi chỉnh sửa người dùng đã thực hiện.

### 7.3. Một chuỗi `<b>` trong textarea không tạo phần tử bold

~~~html
<textarea id="vi-du-rcdata"><b>Không phải chữ đậm HTML</b></textarea>
~~~

Khi được parse trong RCDATA, chuỗi `<b>... </b>` trong ví dụ là **văn bản ban đầu của textarea**, không phải element `b`. Trong Console:

~~~js
const t = document.getElementById("vi-du-rcdata");
console.log(t.value);
// "<b>Không phải chữ đậm HTML</b>"
~~~

**Nhưng lưu ý:** nếu chuỗi trùng chính **end tag phù hợp của textarea**, parser có thể đóng nó, dẫn tới lỗi khi nhúng dữ liệu tùy ý.

### 7.4. `</textarea>` thật có thể kết thúc RCDATA

~~~html
<textarea id="sai-rcdata">Mã mẫu: </textarea> và phần tiếp theo</textarea>
~~~

HTML parser nhìn thấy `</textarea>` đầu tiên phù hợp và **đóng textarea**. Phần “và phần tiếp theo” không còn thuộc giá trị ban đầu của textarea; `</textarea>` cuối là một end tag khác, có thể bị bỏ qua/phục hồi theo tree builder.

Muốn hiển thị **chuỗi ký tự** `</textarea>` trong nội dung ban đầu:

~~~html
<textarea id="dung-rcdata">Mã mẫu: &lt;/textarea&gt;</textarea>
~~~

Character reference `&lt;` sinh ra ký tự `<` như text, nên **không tái khởi động bộ nhận diện end tag**.

### 7.5. Dòng mới đầu tiên trong `textarea` có quy tắc riêng

HTML parser có quy tắc đặc biệt bỏ qua **một ký tự xuống dòng LF đầu tiên** ngay sau start tag `<textarea>` trong ngữ cảnh thông thường, tương tự `<pre>` trong một số trường hợp.

~~~html
<textarea id="xuong-dong">
Dong 1
Dong 2</textarea>
~~~

Khi đọc giá trị ban đầu, ký tự xuống dòng đầu tiên ngay sau `>` có thể đã được bỏ qua theo thuật toán parser. **Đừng dựa vào số lần xuống dòng nhìn từ View Source** để tính chính xác chuỗi mà người dùng nhận được. Nếu cần giá trị cụ thể, đặt nội dung rõ và kiểm tra `textarea.defaultValue`/`textarea.value` sau parsing.

### 7.6. RCDATA không có nghĩa mọi ký tự đều an toàn để ghép thẳng

Ví dụ backend đưa một chuỗi người dùng nhập vào HTML:

~~~text
Xin chào </textarea><script>...mã không tin cậy...</script>
~~~

Nếu ghép nguyên chuỗi vào giữa `<textarea>...</textarea>`, end tag có thể thoát khỏi vùng RCDATA rồi được phân tích như markup của phần còn lại. **Không bao giờ coi textarea là một “kho cách ly HTML”**.

Cần escape đúng ngữ cảnh khi render phía server hoặc tạo phần tử bằng DOM API rồi gán `value`:

~~~js
const input = document.querySelector("textarea");
input.value = giaTriNguoiDung;
~~~

Việc gán `value` qua DOM API không yêu cầu bạn tự ghép một đoạn HTML source. Nó khác căn bản với việc nối chuỗi không tin cậy vào `innerHTML` hoặc template HTML của server.

## 8. RAWTEXT: văn bản không giải mã character reference

**RAWTEXT state** dành cho những phần tử mà nội dung được tokenizer đọc như raw text, ngoại trừ end tag phù hợp có thể kết thúc vùng đó.

Trong HTML hiện đại, phần tử tiêu biểu thường gặp là `<style>`. Một số phần tử ít dùng hoặc đã lỗi thời như `<xmp>`, `<iframe>`, `<noembed>`, `<noframes>` cũng liên quan tới RAWTEXT theo ngữ cảnh phân tích HTML.

**Không khuyến khích dùng phần tử lỗi thời** chỉ để “khỏi cần escape”. Dùng `<pre><code>` với escaping đúng ngữ cảnh cho ví dụ mã nguồn.

### 8.1. Ví dụ quan trọng: `<style>` không giải mã `&amp;`

~~~html
<style>
  .mau::before {
    content: "&amp;";
  }
</style>

<p class="mau"> là ký tự mẫu.</p>
~~~

Trong **HTML tokenizer**, chuỗi `&amp;` trong `style` được giữ nguyên, không biến thành `&`. Sau đó, CSS parser đọc chuỗi CSS mà HTML đã giữ nguyên.

Vì vậy, nội dung CSS:

~~~css
content: "&amp;";
~~~

đặt chuỗi gồm các ký tự `&amp;` (tùy cách hiển thị giá trị của CSS), **không tạo kết quả như thể HTML parser đã decode reference**. Nếu muốn CSS content là dấu `&`, trong ngữ cảnh này có thể viết trực tiếp:

~~~html
<style>
  .mau::before {
    content: "&";
  }
</style>
~~~

**Đừng lấy quy tắc escaping cho văn bản HTML rồi áp dụng máy móc vào CSS trong `<style>`.** CSS có ngữ pháp, escape và bối cảnh bảo mật riêng.

### 8.2. `<b>` trong CSS không phải element con

~~~html
<style>
  /* <b>Chỉ là nội dung comment CSS, không tạo element b.</b> */
  body { line-height: 1.6; }
</style>
~~~

Các chuỗi `<b>` và `</b>` được tokenizer đọc như raw text, CSS parser sau đó xử lý chúng như một phần comment CSS.

### 8.3. Nhưng `</style>` có thể kết thúc RAWTEXT

~~~html
<style>
  /* Chuỗi sau đây có thể đóng style: </style> */
  body { color: black; }
</style>
~~~

Với HTML parser, `</style>` khớp end tag phù hợp và có thể đóng vùng RAWTEXT **ngay cả khi tác giả tưởng chuỗi đó chỉ nằm trong CSS comment**. Phần sau có thể được parser xem như HTML thông thường, dẫn tới DOM và CSS bị hỏng.

Cách an toàn hơn: **không đặt chuỗi end tag thô vào inline style**. Khi cần một ví dụ ký tự trong tài liệu học, đặt ví dụ đó **ngoài** `style` và escape trong Data state:

~~~html
<p>Một thẻ đóng CSS là <code>&lt;/style&gt;</code>.</p>
~~~

### 8.4. Không coi `&lt;/style&gt;` là cách thoát khỏi raw text

Trong RAWTEXT, `&lt;` **không được HTML parser giải mã**, nên viết:

~~~html
<style>
  /* &lt;/style&gt; */
</style>
~~~

sẽ giữ nguyên văn bản `&lt;/style&gt;` trong nội dung CSS, chứ không tạo chuỗi literal `</style>` qua character reference. Đây là ví dụ hữu ích cho việc phân biệt **HTML escaping** và **escape trong ngôn ngữ lồng**.

Nếu đang đặt dữ liệu động vào CSS, đừng chọn cách thay `<` thành `&lt;` rồi coi là đủ an toàn; cần giải pháp theo **CSS syntax và HTML parser context** phù hợp, thường là **tránh ghép dữ liệu không tin cậy vào inline CSS**.

### 8.5. RAWTEXT vẫn có ranh giới start/end tag

Nội dung raw text không bị phân tích như markup thông thường **cho tới khi** tokenizer nhận ra **appropriate end tag**. Đến khi vùng đóng, parser trở lại trạng thái khác theo ngữ cảnh và ký tự tiếp theo có thể được phân tích thành các tag thật.

Chính ranh giới này khiến ký tự `<` và chuỗi có dạng end tag đặc biệt quan trọng đối với bảo mật HTML được tạo từ dữ liệu.

## 9. Script data: tương tự raw text ở nhiều điểm nhưng có **state machine riêng**

Nội dung bên trong phần tử `<script>` được tokenizer xử lý bằng **Script data state** cùng nhiều trạng thái con dành cho tương thích lịch sử; nó **không đơn giản là một trường hợp RAWTEXT y hệt `style`**.

Điểm cơ bản cần nhớ:

- HTML character references trong phần nội dung script **không được HTML parser giải mã** như Data/RCDATA.
- Dấu `<` không có nghĩa mọi “thẻ mở” bên trong đều tạo element con.
- Chuỗi `</script>` phù hợp có thể **kết thúc phần tử script**.
- Các mẫu cũ như `<!--` và những dãy liên quan tới `<script` có thể đưa tokenizer vào **script data escaped/double-escaped states**; đó là lý do quy tắc chính xác phức tạp hơn một tìm kiếm chuỗi đơn giản.

### 9.1. HTML parser không giải mã `&amp;` trong mã JavaScript

~~~html
<script>
  const vanBan = "&amp;";
  console.log(vanBan);
</script>
~~~

Ở đây chuỗi JavaScript `"&amp;"` giữ đúng các ký tự `&`, `a`, `m`, `p`, `;`. Không tự biến thành một dấu `&` vì HTML parser **không xử lý named references trong Script data**.

Nếu mục tiêu là giá trị JavaScript có một dấu ampersand:

~~~html
<script>
  const vanBan = "&";
  console.log(vanBan);
</script>
~~~

**Điểm mấu chốt:** trong `<script>`, HTML escaping cho Data state không thể dùng như một phép biến đổi tương đương.

### 9.2. `<div>` bên trong một chuỗi JavaScript thường không trở thành HTML element

~~~html
<script>
  const mau = "<div class='mau'>Ví dụ</div>";
  console.log(mau);
</script>
~~~

HTML parser không tự tạo một `div` hiển thị từ đoạn string JavaScript ở trong script data. Tuy nhiên, việc tạo DOM bằng JavaScript sau đó (ví dụ dùng `innerHTML`) là **một bước khác** và có thể phân tích chuỗi thành HTML nếu ứng dụng chủ động làm như vậy.

### 9.3. Cạm bẫy quan trọng nhất: `</script>` trong chuỗi JS

~~~html
<script>
  const nguyHiem = "</script>";
  console.log(nguyHiem);
</script>
~~~

**Không thể phân tích đoạn trên theo giả định “parser hiểu cú pháp chuỗi JavaScript trước”.** HTML tokenizer hoạt động trước bộ phân tích JavaScript. Chuỗi `</script>` trong nguồn có thể được nhận là **end tag phù hợp**, chấm dứt phần tử script ngay giữa chuỗi JS. Phần còn lại không còn được xử lý như tác giả tưởng, gây lỗi script hoặc cấu trúc HTML không mong muốn.

Cách viết một chuỗi JS literal thể hiện end tag mà **không chứa trực tiếp dãy ký tự đóng script trong HTML source**:

~~~html
<script>
  const anToanHon = "<\/script>";
  console.log(anToanHon); // In ra chuỗi </script> sau khi JS xử lý.
</script>
~~~

Trong HTML source, các ký tự sau dấu `<` là dấu gạch chéo ngược `\` rồi dấu `/`, nên chúng **không tạo thành dãy mở end tag `</script`** đối với HTML tokenizer. Khi JavaScript phân tích string, escape `\/` trở thành dấu `/`.

**Đây chỉ là ví dụ mã nguồn tĩnh do tác giả kiểm soát, không phải bộ lọc bảo mật cho đầu vào tùy ý.** Khi đưa dữ liệu không tin cậy vào JS inline, phải có cơ chế serialization và escaping theo script context, không chỉ một phép thay thế chuỗi tùy hứng.

### 9.4. Dùng JavaScript Unicode escape cho ký tự `<`

Một cách khác trong chuỗi JS:

~~~html
<script>
  const dauDong = "\u003C/script>";
  console.log(dauDong); // "</script>"
</script>
~~~

Trong HTML source, không có ký tự literal `<` ở vị trí đó; ký tự được tạo từ **JS Unicode escape** khi mã được thực thi. Nếu cần xuất dữ liệu tĩnh do hệ thống kiểm soát vào inline script, escaping các ký tự có ý nghĩa với HTML parser như `<` thành chuỗi escape phù hợp là **một phần** của chiến lược an toàn.

**Không** thay `<` thành `&lt;` trong script rồi mong nó trở lại `<`: HTML parser không giải mã character references trong script data.

### 9.5. Vì sao comment JS không bảo vệ khỏi end tag?

~~~html
<script>
  // Đừng đặt literal </script> vào comment như thế này.
  const n = 1;
</script>
~~~

Tokenizer HTML không “nhìn” comment `//` bằng cách hiểu ngữ pháp JavaScript trước. Nếu gặp end tag phù hợp, nó có thể đóng script. Dùng comment JS, template literal hoặc string quote **không phải lá chắn** trước cách HTML parser nhận end tag.

### 9.6. Script data có nhiều trạng thái escape đặc biệt

Các trạng thái như:

- Script data.
- Script data less-than sign / end tag open / end tag name.
- Script data escaped.
- Script data double escaped.

tồn tại chủ yếu để phục hồi/tương thích với nội dung HTML và JavaScript cũ, ví dụ các dấu `<!--` và mẫu trông như `<script` trong script text.

Điểm dành cho người học nền tảng không phải ghi nhớ từng bước tokenizer mà là:

1. **Không** giả định parser chỉ tìm chuỗi `</script>` theo cách quá đơn giản trong mọi trạng thái.
2. **Không** đặt HTML hay dữ liệu tùy ý trực tiếp vào JS inline.
3. Ưu tiên JavaScript trong tệp bên ngoài hoặc dữ liệu được truyền qua API/DOM theo ngữ cảnh được kiểm soát.
4. Khi cần tạo inline script từ server, sử dụng serializer/escaping được thiết kế cho **HTML script text context** và kiểm thử với các dãy ký tự đặc biệt.

### 9.7. `<script type="application/json">` vẫn dùng script-data parsing

Ví dụ nhúng dữ liệu JSON không thực thi như JavaScript:

~~~html
<script id="du-lieu-ban-dau" type="application/json">
{"tenBai":"HTML & CSS","soBai":3}
</script>
~~~

Mục đích của `type="application/json"` là để trình duyệt **không chạy text này như JavaScript**. Nhưng khi HTML parser đọc nội dung phần tử `script`, nó vẫn xử lý với cơ chế **script data**, nghĩa là:

- `&amp;` **không** tự chuyển thành dấu `&`.
- Dãy `</script>` literal có thể kết thúc phần tử.
- Bản thân script JSON **không tự trở thành dữ liệu an toàn** nếu ghép từ đầu vào không tin cậy.

Để đọc JSON:

~~~js
const node = document.getElementById("du-lieu-ban-dau");
const data = JSON.parse(node.textContent);

console.log(data.tenBai); // "HTML & CSS"
~~~

Khi cần đưa một chuỗi có dãy `</script>` vào JSON inline, có thể biểu diễn ký tự `<` bằng JSON Unicode escape hợp lệ:

~~~html
<script id="du-lieu-escape" type="application/json">
{"noiDung":"\u003C/script> là ký tự văn bản trong dữ liệu JSON"}
</script>
~~~

Sau `JSON.parse()`, `noiDung` có giá trị chứa chuỗi `</script>`, nhưng HTML source **không chứa** end tag mở bằng literal `<` ở vị trí dữ liệu đó.

**Đừng dùng HTML entities `&quot;` hoặc `&lt;` để serialize JSON ở script data**: chúng không được HTML tokenizer giải mã thành ký tự như trong Data state, làm thay đổi nội dung hoặc khiến JSON sai cú pháp.

### 9.8. Vấn đề an toàn dữ liệu không dừng ở HTML parser

Dù JSON được parse an toàn thành một đối tượng, dùng dữ liệu đó để ghi DOM cũng phải đúng ngữ cảnh:

~~~js
const label = document.createElement("p");
label.textContent = data.tenBai; // Văn bản.
document.querySelector("main").append(label);
~~~

Không đổi thành:

~~~js
// Không an toàn nếu data.tenBai là chuỗi không tin cậy.
label.innerHTML = data.tenBai;
~~~

Character reference là cơ chế **cú pháp HTML**, không tự động ngăn XSS khi tác giả dùng sink phân tích markup hoặc chèn script không an toàn.

## 10. Bảng so sánh: Data, RCDATA, RAWTEXT, Script data và PLAINTEXT

| Trạng thái | Bối cảnh tiêu biểu | Nhận `&amp;` thành `&`? | `<b>` trong text có tạo element `b` không? | Có end tag phù hợp kết thúc chế độ? |
| --- | --- | --- | --- | --- |
| **Data** | Nội dung văn bản HTML thông thường, `p`, `div`, `code`, `pre` | **Có** | **Có**, khi mã nguồn chứa tag thật | Các tag được parse như markup thông thường |
| **RCDATA** | `title`, `textarea` | **Có** | **Không**, thường là text | **Có**, đúng `</title>` hay `</textarea>` |
| **RAWTEXT** | `style`, một số phần tử đặc biệt/obsolete | **Không** | **Không**, thường là text | **Có**, ví dụ `</style>` |
| **Script data** | `script`, kể cả type không thực thi như JSON | **Không** | **Không** như element HTML | **Có**, với thuật toán nhận end tag và các trạng thái con đặc biệt |
| **PLAINTEXT** | `plaintext` lỗi thời | **Không** | **Không** | **Không có end tag thông thường để quay lại parse markup trước EOF** |

**Chú ý:** bảng là cách mô tả cho **HTML parser khi phân tích mã nguồn `text/html`**, không phải cho XML parser hoặc cho mọi thao tác DOM API. Một element được tạo bởi script và gán `textContent` không nhất thiết trải qua cùng luồng tokenization như source HTML.

### 10.1. Chỉ cần nhớ hai nhóm lớn lúc đầu

**Nhóm có xử lý character references:**

- Nội dung HTML thông thường ở Data state.
- `title`, `textarea` trong RCDATA.
- Attribute values theo quy tắc riêng.

**Nhóm không xử lý character references như HTML text:**

- `style` trong RAWTEXT.
- `script` trong Script data.
- `plaintext` trong PLAINTEXT.
- HTML comments theo cơ chế comment riêng.

Ngoài ra, CDATA trong ngữ cảnh foreign content, `noscript` và các cơ chế parser đặc biệt cần xem theo **ngữ cảnh cụ thể**, không gộp vào một nhóm chung.

### 10.2. Một sơ đồ quyết định đơn giản

~~~text
Bạn đang viết chuỗi &lt; trong HTML source?
  |
  +-- Trong text HTML thông thường? ----- Có giải mã thành '<' text
  |
  +-- Trong attribute value? ------------ Có xử lý reference theo ngữ cảnh attr
  |
  +-- Trong <title>/<textarea>? --------- Có giải mã, không parse thẻ mở thường
  |
  +-- Trong <style>? -------------------- Không giải mã theo HTML entities
  |
  +-- Trong <script>? ------------------- Không giải mã theo HTML entities
  |
  +-- Trong <plaintext>? ---------------- Không giải mã và không có close tag thường
  |
  +-- Trong comment HTML? --------------- Không phân tích entity như text
~~~

Sơ đồ này chỉ giúp nhận diện luồng. Muốn quyết định chuỗi `<` có thể tạo **end tag** hay không, phải xem thêm từng trạng thái và tên tag phù hợp.

## 11. PLAINTEXT: trạng thái lỗi thời **không dùng** để hiển thị ví dụ mã

Phần tử `<plaintext>` là cơ chế cũ của HTML. Khi HTML parser vào **PLAINTEXT state**, phần còn lại của dòng ký tự HTML được xem như **văn bản** cho tới hết đầu vào, thay vì được phân tích thành markup thông thường.

Ví dụ nghiên cứu (không dùng trong sản phẩm):

~~~html
<h1>Trước plaintext</h1>
<plaintext>
<p>Tôi là chuỗi văn bản chứ không thành paragraph.</p>
</plaintext>
<footer>Footer sẽ không được parse như phần tử footer thông thường.</footer>
~~~

Những điểm cần hiểu:

1. `<plaintext>` không phải cách hợp lệ, hiện đại để đặt code mẫu.
2. Parser không đóng nó bằng một `</plaintext>` thông thường để quay lại Data state trước EOF.
3. Các tag nằm sau trong source có thể bị coi là **văn bản**, nên cấu trúc trang bị phá vỡ.
4. Character references như `&lt;` không được giải mã theo kiểu Data/RCDATA.

**Không xây trang HTML mới dựa trên `<plaintext>`.** Dùng:

~~~html
<pre><code>&lt;p&gt;Xin chào&lt;/p&gt;</code></pre>
~~~

để hiển thị ví dụ, hoặc dùng `textContent` khi nội dung mã được tải bằng JavaScript.

### 11.1. `<xmp>` cũng là một lựa chọn lỗi thời

Một số trang cũ dùng:

~~~html
<xmp>
  <div>Chữ nhìn như HTML</div>
</xmp>
~~~

`xmp` có hành vi liên quan tới raw text trong parser, nhưng **không conforming** cho nội dung HTML hiện đại. Đừng nhầm việc trình duyệt cố gắng hỗ trợ trang cũ với một khuyến nghị tác giả nên tiếp tục dùng.

### 11.2. Vì sao HTML có những trạng thái “lạ” như vậy?

HTML được sử dụng từ trước khi các ứng dụng web hiện đại xuất hiện. Trình duyệt phải phân tích được **rất nhiều tài liệu cũ và cả markup có lỗi**. Các trạng thái riêng phục vụ:

- Khả năng tương thích với nội dung lịch sử.
- Cách xử lý nội dung của script/style.
- Nội dung của các phần tử có ngữ nghĩa đặc biệt.
- Phục hồi lỗi và duy trì cấu trúc DOM hữu dụng.

**Tồn tại trong thuật toán parser không đồng nghĩa là API/element nên dùng cho dự án mới.**

## 12. HTML comments, `DOCTYPE` và CDATA: các vùng không phải Data text thông thường

### 12.1. Comments dùng trạng thái riêng

~~~html
<!--
  Ví dụ code: <strong>Không thành element hiển thị</strong>.
  Chuỗi &amp; ở đây không được parse thành một ký tự & theo cách Data state.
-->
<p>Đây mới là nội dung hiển thị.</p>
~~~

Trong HTML comment:

- Các ký tự trông giống tag thường là nội dung comment.
- Character references không được xử lý như Data text.
- Ký hiệu đóng comment và một số dãy đặc biệt được tokenizer xử lý theo **comment states**.
- Comment không hiển thị như nội dung văn bản của trang.

**Không dùng comments để lưu dữ liệu bí mật.** Người dùng vẫn có thể xem mã nguồn hoặc DOM; comment chỉ thay đổi cách parser biểu diễn nội dung, không tạo tính bảo mật.

### 12.2. `DOCTYPE` là loại token riêng

~~~html
<!doctype html>
~~~

Đây là cú pháp khai báo loại tài liệu của HTML hiện đại, có vai trò quan trọng trong lựa chọn chế độ render. Không phải một đoạn text, và cũng không phải một phần tử DOM bình thường có thẻ đóng.

Vì vậy không thể giải thích mọi dãy ký tự bắt đầu bằng `<!` bằng quy tắc chung của Data state; tokenizer có những trạng thái liên quan tới markup declarations, comments và DOCTYPE.

### 12.3. `<![CDATA[...]]>` không phải “escape toàn bộ HTML” trong tài liệu HTML thường

Một hiểu nhầm từ XML:

~~~html
<div>
  <![CDATA[ <strong>Không phải HTML thật?</strong> ]]>
</div>
~~~

Trong **HTML namespace** của tài liệu được parse bằng HTML parser, `<![CDATA[` không hoạt động như một CDATA section của XML. Tokenizer có thể xử lý cú pháp đó như **bogus comment** và phục hồi theo quy tắc HTML.

**Không dùng `<![CDATA[...]]>` để hiển thị mã HTML trong `<div>`.** Thay bằng:

~~~html
<div>
  <code>&lt;strong&gt;Đây là chữ mô tả code&lt;/strong&gt;</code>
</div>
~~~

### 12.4. CDATA có thể được hỗ trợ trong **foreign content**

Trong một tài liệu `text/html`, nội dung thuộc **SVG hoặc MathML namespace** được xử lý theo quy tắc *foreign content* của HTML parser. Trong một số vị trí phù hợp, `<![CDATA[...]]>` được xử lý như một đoạn nội dung ký tự thay vì bogus comment.

Ví dụ nghiên cứu:

~~~html
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 120 35" role="img"
     aria-label="Ví dụ chữ trong SVG">
  <text x="5" y="23"><![CDATA[A < B & C]]></text>
</svg>
~~~

Tại đây chuỗi trong CDATA thuộc ngữ cảnh SVG foreign content. Điều đó **không** biến CDATA thành cách viết mã học tập nên sử dụng trong `<p>`, `<code>` hoặc `<pre>` của HTML namespace.

**Phạm vi của bài:** mô tả HTML parser cho `text/html`. Nếu trang được phục vụ và phân tích **như XHTML/XML**, các quy tắc parser, CDATA, entity và xử lý lỗi có thể khác. Không suy từ một môi trường sang môi trường kia.

### 12.5. `<template>` inert nhưng không phải RAWTEXT

Một template thông thường:

~~~html
<template id="mau">
  <p>HTML &amp; CSS</p>
  <button type="button">Bấm thử</button>
</template>
~~~

Nội dung được parser phân tích thành **các nút HTML** trong `template.content`, không phải một chuỗi RAWTEXT duy nhất:

~~~js
const template = document.getElementById("mau");
const p = template.content.querySelector("p");

console.log(p.textContent); // "HTML & CSS"
~~~

Template content **inert cho tới khi được kích hoạt**, nhưng **inert ≠ raw text**. Cách tree builder giữ nội dung mẫu trong một `DocumentFragment` khác với việc tokenizer xử lý nguyên dãy ký tự không phân tích tag.

## 13. `<noscript>`: việc phân tích có thể phụ thuộc trạng thái scripting

`<noscript>` là một phần tử đặc biệt vì HTML parser có thể xử lý nội dung của nó **khác nhau khi scripting được bật hoặc tắt**, và còn phụ thuộc việc phần tử xuất hiện trong `head` hay `body`.

Ví dụ thường gặp:

~~~html
<main>
  <h1>Bài học HTML</h1>
  <p>Đọc hướng dẫn ngay từ HTML.</p>

  <noscript>
    <p>
      JavaScript không khả dụng.
      Bạn vẫn có thể dùng liên kết và biểu mẫu HTML cơ bản.
    </p>
  </noscript>
</main>
~~~

### 13.1. Tại sao không gộp `noscript` vào một quy tắc RAWTEXT đơn giản?

Trong ngữ cảnh `body`:

- Khi scripting **được bật** theo cờ của parser, nội dung `noscript` có cơ chế được xử lý như **raw text** và thường không hiển thị.
- Khi scripting **bị tắt**, parser có thể xử lý nội dung bên trong như **markup HTML bình thường**, để đoạn `p` xuất hiện.

Trong `head`, thuật toán sử dụng quy tắc và insertion mode riêng phù hợp với vị trí này. Vì vậy, không đúng khi khẳng định “`noscript` **luôn** dùng cùng một tokenizer state trong mọi trường hợp”.

### 13.2. JavaScript chạy lỗi không giống scripting-disabled

Một điều cần phân biệt:

1. Người dùng tắt JavaScript hoặc trình duyệt parse tài liệu với **scripting flag disabled**.
2. Trình duyệt hỗ trợ scripting, nhưng một tệp `app.js` tải lỗi hoặc code ném exception sau khi trang đã được parse.

Trong trường hợp thứ hai, `noscript` **không nhất thiết hiển thị** vì parser đã coi scripting là bật. Do đó, `<noscript>` không phải cơ chế duy nhất bảo đảm trang vẫn hữu ích khi JavaScript lỗi giữa chừng.

**Tốt hơn:** tiêu đề, liên kết, biểu mẫu quan trọng phải có ngay trong HTML. Chỉ dùng script để tăng cường chức năng.

### 13.3. Không dùng `noscript` thay một fallback HTML thực sự

Ví dụ không bền vững:

~~~html
<main id="app"></main>
<script src="/app.js"></script>
<noscript>Vui lòng bật JavaScript.</noscript>
~~~

Nếu script tải nhưng lỗi khi thực thi, người dùng có thể chỉ thấy một vùng trống. Cách bền vững hơn:

~~~html
<main>
  <h1>Học HTML</h1>
  <p>Đọc bài học, sau đó mở phần thực hành.</p>
  <a href="/thuc-hanh">Mở phần thực hành</a>
</main>
<script src="/app.js" defer></script>
~~~

Phần cốt lõi không phụ thuộc vào việc script có tạo nội dung thành công hay không.

## 14. “Appropriate end tag” và ranh giới giữa văn bản với markup

Trong RCDATA, RAWTEXT và Script data, tokenizer không coi mọi chuỗi `<...>` là tag HTML thật. Một **end tag có tên phù hợp** có thể kết thúc vùng đang đọc.

### 14.1. Ví dụ với `textarea`

~~~html
<textarea id="test-close">
  <b>Không thành element.</b>
  </div> vẫn chỉ là text.
</textarea>
~~~

Vì `div` không phải tên end tag phù hợp cho vùng `textarea`, chuỗi `</div>` thường được giữ như text. Chỉ đến `</textarea>` phù hợp mới kết thúc vùng.

### 14.2. Ví dụ với `style`

~~~html
<style>
  /* <div> chỉ là một chuỗi trong comment CSS. */
  .the { padding: 1rem; }
</style>
~~~

`<div>` không tạo phần tử HTML trong RAWTEXT. Khi gặp `</style>` phù hợp, tokenizer kết thúc đoạn CSS và parser tiếp tục sau phần tử `style`.

### 14.3. Tên end tag phải phù hợp; tên dài hơn không tự kết thúc

Trong các trạng thái liên quan, parser sử dụng thuật toán để kiểm tra tên end tag có **khớp đúng phần tử hiện hành** hay không, theo các quy tắc HTML đối với tên thẻ.

Ví dụ trong script data, `</scripture>` không phải thẻ đóng `script`, dù có tiền tố chữ “script”:

~~~html
<script>
  const vanBan = "</scripture>";
  console.log(vanBan);
</script>
~~~

Trong ngữ cảnh cơ bản, chuỗi `</scripture>` không khớp tên `script`; nó được xử lý như text của script. Không nên viết ứng dụng dựa trên phép so khớp tiền tố thô.

### 14.4. Ký tự sau tên tag cũng quan trọng

Việc nhận diện appropriate end tag có các điều kiện về ký tự tiếp theo sau tên end tag, chẳng hạn dấu `>`, khoảng trắng thuộc loại được cho phép hoặc dấu `/` trong những trạng thái phù hợp.

Vì vậy, cách diễn giải “parser cứ thấy đoạn nào **bắt đầu** bằng `</script` là đóng script ngay” **không phải mô tả đầy đủ của thuật toán**.

Đối với tác giả HTML, nguyên tắc bền vững vẫn là:

- Không đưa **end tag literal phù hợp** vào dữ liệu của `textarea`, `style` hay `script`.
- Escape hoặc serialize theo **đúng ngữ cảnh**.
- Không cố tự thiết kế bộ lọc bằng regex đơn giản để “lọc mọi thẻ đóng”.

### 14.5. HTML tag names không phân biệt hoa/thường trong HTML namespace

Trong ngữ cảnh HTML của tài liệu `text/html`, parser xử lý tên thẻ ASCII theo quy tắc không phân biệt hoa/thường. Vì vậy, không thể dùng `</SCRIPT>` như một cách tránh đóng `<script>` nếu tên và cú pháp khác vẫn phù hợp.

**Nhưng** tên character references là danh sách tên chính xác và có thể phân biệt hoa/thường. Đừng lẫn hai quy tắc:

| Đối tượng | Quy tắc |
| --- | --- |
| Tên HTML tag | Thường được HTML parser chuẩn hóa không phân biệt ASCII case. |
| Tên named character reference | Tra theo danh sách tên cụ thể, có phân biệt chữ hoa/thường. |
| Giá trị attribute `lang` | Có quy tắc BCP 47/đối sánh ngôn ngữ riêng, không phải tên tag. |
| JavaScript string | Theo cú pháp JS, phân biệt giá trị ký tự cụ thể. |

### 14.6. HTML parsing và parser của ngôn ngữ lồng nhau không đồng bộ “hiểu biết”

Giả sử tác giả viết:

~~~html
<script>
  const vanBan = "</script>";
</script>
~~~

HTML parser **không biết** hai dấu ngoặc kép có đang tạo một string JS hợp lệ hay không ở thời điểm nó phải quyết định end tag.

Tương tự:

~~~html
<style>
  /* </style> */
</style>
~~~

HTML parser **không cần** hiểu quy tắc comment `/*...*/` của CSS trước khi kết thúc phần tử style.

Tính phân tầng của các parser này giải thích nhiều lỗi “nhìn source tưởng đúng” nhưng DOM sau parsing khác.

## 15. DOM API và nguồn HTML: cùng một nội dung có thể được tạo bằng **hai con đường khác nhau**

Hai thao tác sau không giống nhau:

~~~js
const p = document.createElement("p");

// Con đường 1: tạo text node từ chuỗi.
p.textContent = "<strong>Xin chào</strong>";
~~~

và:

~~~js
const p = document.createElement("p");

// Con đường 2: yêu cầu browser parse chuỗi như HTML fragment.
p.innerHTML = "<strong>Xin chào</strong>";
~~~

### 15.1. `textContent` tạo nội dung văn bản

Nếu bạn gán:

~~~js
const p1 = document.createElement("p");
p1.textContent = "<strong>Xin chào</strong>";
document.body.append(p1);
~~~

người dùng thấy chữ:

~~~text
<strong>Xin chào</strong>
~~~

Trong DOM của `p1` không có phần tử `strong`. Ký tự `<` nằm trong một **text node do DOM API tạo**, không được parse lại thành markup.

### 15.2. `innerHTML` gọi một quá trình HTML fragment parsing

Nếu:

~~~js
const p2 = document.createElement("p");
p2.innerHTML = "<strong>Xin chào</strong>";
document.body.append(p2);
~~~

trình duyệt phân tích chuỗi thành **HTML fragment**, tạo một node `strong` thật.

Điều này cần cho những API có chủ đích nhận markup, nhưng **không an toàn nếu chuỗi đến từ người dùng mà chưa được xử lý đúng**.

### 15.3. `innerHTML` không phải View Source

Giả sử nguồn:

~~~html
<p id="p-entity">2 &lt; 5 &amp; 8 &gt; 3.</p>
~~~

Khi đọc:

~~~js
const p = document.getElementById("p-entity");

console.log(p.textContent);
// "2 < 5 & 8 > 3."

console.log(p.innerHTML);
// Có thể được serialize thành chuỗi dùng &lt;, &amp;, &gt;.
~~~

`innerHTML` là **serialization của DOM con** theo quy tắc serializer, không phải bản sao byte-for-byte của mã nguồn ban đầu. Trình duyệt có thể chuẩn hóa thẻ, entity, chữ hoa/thường hoặc cách biểu diễn giá trị.

### 15.4. Hai lớp parser ở `iframe srcdoc`

Một ví dụ nâng cao nhưng dễ thấy:

~~~html
<iframe
  title="Ví dụ tài liệu lồng"
  sandbox
  srcdoc="&lt;p&gt;Xin chào &amp;amp; HTML&lt;/p&gt;">
</iframe>
~~~

Ở **lớp HTML source bên ngoài**:

1. Parser đọc giá trị thuộc tính `srcdoc`.
2. `&lt;` thành `<`, `&gt;` thành `>`, `&amp;` thành `&`.
3. Giá trị `srcdoc` sau một lần decode là chuỗi HTML:

~~~html
<p>Xin chào &amp; HTML</p>
~~~

Ở **lớp tài liệu nhúng**, trình duyệt phân tích chuỗi `srcdoc` như **một tài liệu HTML riêng**. Khi ấy `&amp;` bên trong trở thành dấu `&` ở text node của `p`, và `<p>` trở thành phần tử.

Đây là **hai lần parsing ở hai tài liệu/ngữ cảnh khác nhau**, không phải character references bị giải mã đệ quy trong cùng một bước tokenizer.

**Giới hạn:** ví dụ `iframe` cần được kiểm thử với yêu cầu sandbox, chính sách bảo mật và khả năng hỗ trợ của trình duyệt. Không dùng `srcdoc` như nơi nhúng HTML không tin cậy tùy ý nếu chưa có chính sách cô lập, kiểm soát script/URL và xử lý dữ liệu phù hợp.

### 15.5. Lỗi thường gặp khi nối nhiều chuỗi HTML

~~~js
const tenNguoiDung = "An < Bình";

// Không nên: chuỗi dữ liệu bị xem là HTML markup.
container.innerHTML = "<p>" + tenNguoiDung + "</p>";
~~~

Thay:

~~~js
const p = document.createElement("p");
p.textContent = tenNguoiDung;
container.append(p);
~~~

Đối với HTML tạo phía máy chủ, sử dụng **escaping theo đúng ngữ cảnh xuất ra** hoặc hệ thống template hỗ trợ auto-escaping đáng tin cậy. Không có một phép `replaceAll("<", "&lt;")` duy nhất đủ đúng cho **text, attribute, URL, CSS, JS và JSON** cùng lúc.

### 15.6. Script/style không phải nơi giữ dữ liệu không tin cậy theo nghĩa “nguyên văn là an toàn”

Chỉ vì `script` hoặc `style` không xử lý `&amp;` giống Data không có nghĩa:

- Dữ liệu chèn vào đó không thể làm hỏng HTML.
- Có thể đặt chuỗi chứa `</script>` hoặc `</style>` tùy ý.
- Mọi ký tự đều được coi là text vô hại sau khi trình duyệt chạy JavaScript/CSS.

Hãy phân biệt **bảo vệ ranh giới HTML tokenizer** với **bảo vệ cú pháp và hành vi ngôn ngữ nhúng**. Khi có đầu vào không tin cậy, tránh inline-script/style nếu có giải pháp đơn giản hơn; dùng DOM API, API dữ liệu và chính sách bảo mật phù hợp.

## 16. Ví dụ hoàn chỉnh: quan sát HTML source, DOM và các trạng thái parser

Ví dụ dưới đây **chạy độc lập trong một tệp HTML**: không cần thư viện ngoài, không gọi API mạng và không cần máy chủ.

Nó có hai lớp:

1. **HTML nền tảng**: tiêu đề, văn bản minh họa và textarea luôn có sẵn, ngay cả khi JavaScript không chạy.
2. **JavaScript tăng cường**: khi bấm nút, đọc `textContent`, `defaultValue` và một số thuộc tính DOM để in ra kết quả so sánh.

**Mục tiêu của ví dụ:** quan sát quá trình phân tích cú pháp. Không dùng nó làm một thư viện tự động sanitize dữ liệu hoặc cố gắng tái hiện toàn bộ tokenizer.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>HTML &amp; các trạng thái parser</title>
    <style id="css-rawtext">
      body {
        max-width: 52rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
        font-family: system-ui, sans-serif;
      }
      pre {
        overflow-x: auto;
        border: 1px solid currentColor;
        padding: 0.75rem;
      }
      textarea {
        display: block;
        width: min(100%, 35rem);
        min-height: 7rem;
      }
      .mau-css::before {
        content: "&amp; ";
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Thử parser của HTML</h1>
      <p>
        Trang này minh họa những trạng thái tokenizer khác nhau.
        Các ví dụ HTML đã được viết trong source từ đầu.
      </p>

      <section aria-labelledby="data-heading">
        <h2 id="data-heading">Data state</h2>
        <p id="data-text">
          HTML &amp; CSS: &lt;strong&gt;không thành thẻ&lt;/strong&gt;.
        </p>
        <p id="data-hai-lop">
          &amp;lt;button&amp;gt; chưa giải mã tới ký tự &lt;.
        </p>
        <pre><code>&lt;button type="button"&gt;
  Nhấn thử
&lt;/button&gt;</code></pre>
      </section>

      <section aria-labelledby="rcdata-heading">
        <h2 id="rcdata-heading">RCDATA trong textarea</h2>
        <label for="textarea-example">Mã HTML dạng văn bản</label>
        <textarea id="textarea-example" rows="5" cols="35">&lt;h2&gt;Đây là chữ&lt;/h2&gt;
HTML &amp; CSS
&lt;/textarea&gt; cũng có thể là chữ khi được escape.</textarea>
        <p>
          Trình duyệt hiển thị nội dung trong ô nhập, không render
          phần tử h2 từ chuỗi dữ liệu của textarea.
        </p>
      </section>

      <section aria-labelledby="rawtext-heading">
        <h2 id="rawtext-heading">RAWTEXT trong style</h2>
        <p class="mau-css">
          là kết quả của CSS có chuỗi
          <code>content: "&amp;amp; ";</code>
          trong source style.
        </p>
        <p>
          HTML parser không decode character reference trong
          nội dung style như khi đọc một đoạn văn thường.
        </p>
      </section>

      <section aria-labelledby="test-heading">
        <h2 id="test-heading">Đọc DOM bằng JavaScript</h2>
        <p>
          Bấm nút bên dưới để xem giá trị DOM thực tế.
          Nếu JavaScript không hoạt động, các giải thích bên trên
          vẫn đọc được.
        </p>
        <button id="kiem-tra" type="button">
          Kiểm tra DOM
        </button>
        <p id="trang-thai" role="status"></p>
        <ul id="ket-qua">
          <li>Chưa chạy phần kiểm tra tăng cường.</li>
        </ul>
      </section>
    </main>

    <script id="js-script-data">
      // Chuỗi sau vẫn giữ năm ký tự &, a, m, p, ; từ HTML source.
      const ampTrongScript = "&amp;";

      const nut = document.getElementById("kiem-tra");
      const danhSach = document.getElementById("ket-qua");
      const trangThai = document.getElementById("trang-thai");

      function themKetQua(nhan, giaTri) {
        const li = document.createElement("li");
        const ten = document.createElement("strong");
        ten.textContent = nhan + ": ";

        const code = document.createElement("code");
        code.textContent = String(giaTri);

        li.append(ten, code);
        danhSach.append(li);
      }

      nut.addEventListener("click", () => {
        const data = document.getElementById("data-text");
        const haiLop = document.getElementById("data-hai-lop");
        const textarea = document.getElementById("textarea-example");
        const style = document.getElementById("css-rawtext");

        danhSach.replaceChildren();
        themKetQua("document.title", document.title);
        themKetQua("Data textContent", data.textContent.trim());
        themKetQua("Data hai lớp", haiLop.textContent.trim());
        themKetQua("textarea.defaultValue", textarea.defaultValue);
        themKetQua("textarea.value", textarea.value);
        themKetQua(
          "style chứa literal &amp;",
          style.textContent.includes("&amp;")
        );
        themKetQua("JS string giữ literal", ampTrongScript);

        trangThai.textContent = "Đã đọc các giá trị DOM.";
      });
    </script>
  </body>
</html>
~~~

### 16.1. Kỳ vọng khi đọc `document.title`

Mã nguồn:

~~~html
<title>HTML &amp; các trạng thái parser</title>
~~~

Vì `title` thuộc RCDATA, DOM có giá trị tiêu đề:

~~~text
HTML & các trạng thái parser
~~~

### 16.2. Kỳ vọng khi đọc `Data textContent`

Nguồn:

~~~html
HTML &amp; CSS: &lt;strong&gt;không thành thẻ&lt;/strong&gt;.
~~~

Giá trị:

~~~text
HTML & CSS: <strong>không thành thẻ</strong>.
~~~

Không có phần tử `strong` thật tương ứng trong `#data-text`. Khi dùng Console:

~~~js
console.log(document.querySelector("#data-text strong"));
// null
~~~

### 16.3. Kỳ vọng với “hai lớp” reference

Nguồn:

~~~html
&amp;lt;button&amp;gt;
~~~

Sau parsing thành:

~~~text
&lt;button&gt;
~~~

Điều này chứng minh reference **không bị giải mã hai lần trong một lượt Data tokenization**.

### 16.4. Kỳ vọng với textarea

`textarea.defaultValue` phản ánh nội dung văn bản ban đầu của textarea. `textarea.value` phản ánh giá trị hiện tại và có thể khác nếu bạn đã sửa nội dung trong ô.

Trong RCDATA, `&lt;h2&gt;` trở thành chuỗi `<h2>` trong văn bản. Trình duyệt không tạo heading `h2` thật từ đó.

### 16.5. Kỳ vọng với style và script

Trong source style:

~~~css
content: "&amp; ";
~~~

HTML parser **không** đổi `&amp;` thành một `&` trước khi CSS parser nhận text. JavaScript `style.textContent.includes("&amp;")` trả về `true`.

Trong script:

~~~js
const ampTrongScript = "&amp;";
~~~

JavaScript string thực tế chứa nguyên văn `&amp;`. Không phải một ký tự `&` duy nhất.

### 16.6. Khi CSS không tải

Khung viền, font và dấu `&amp;` tạo bằng CSS có thể biến mất, nhưng các câu giải thích, ví dụ `<pre><code>`, nhãn textarea và nút vẫn là HTML có ngữ nghĩa.

**Không** dùng nội dung CSS `content` làm thông tin **duy nhất** để hiểu bài; trong ví dụ nó chỉ minh họa một loại raw text.

### 16.7. Khi JavaScript không tải

Tiêu đề, ví dụ text, textarea và mô tả kết quả kỳ vọng **có sẵn trong HTML**. Nút “Kiểm tra DOM” không làm việc nếu script lỗi; đây là tính năng tăng cường, không phải cách duy nhất để học nội dung.

Đối với sản phẩm thực tế, nếu hành động không dùng được khi script lỗi, cần cân nhắc ẩn nút cho tới khi handler đã được gắn hoặc cung cấp fallback. Ví dụ học tập cố ý để nút hiển thị để người học kiểm tra trạng thái này; không nên sao chép nguyên quyết định đó vào giao diện nghiệp vụ quan trọng.

### 16.8. Vì sao dùng `textContent` khi in kết quả?

Giá trị đọc từ textarea hoặc một chuỗi được parse có thể chứa dấu `<` và `&`. Nếu ví dụ dùng `innerHTML` để in ra, chính bước hiển thị kết quả có thể **parse lại** chuỗi như HTML, làm người học nhầm “parser ban đầu tạo markup”.

Ví dụ chủ động dùng:

~~~js
code.textContent = String(giaTri);
~~~

để hiển thị **dữ liệu text**. Đây cũng là một nguyên tắc xử lý nội dung không tin cậy.

## 17. Những lỗi thường gặp và cách sửa

### Lỗi 1 — Nghĩ `&lt;` luôn là dấu mở tag

~~~html
<p>&lt;button&gt;Bấm&lt;/button&gt;</p>
~~~

Nội dung của `p` chỉ là **chữ** biểu diễn cú pháp button. Muốn có nút thật, viết phần tử thật:

~~~html
<button type="button">Bấm</button>
~~~

### Lỗi 2 — Nhét thẻ HTML thật vào `<code>` khi muốn hiển thị mã

~~~html
<!-- Sai ý định hiển thị markup: -->
<code><a href="/">Trang chủ</a></code>
~~~

Ở đây trình duyệt tạo một liên kết thật. Nếu chỉ hiển thị **mã nguồn**:

~~~html
<code>&lt;a href="/"&gt;Trang chủ&lt;/a&gt;</code>
~~~

### Lỗi 3 — Quên escape `&` trong URL HTML source

~~~html
<!-- Có thể gây nhầm entity trong source. -->
<a href="/tim?q=html&lang=vi">Tìm bài</a>
~~~

Viết rõ ràng:

~~~html
<a href="/tim?q=html&amp;lang=vi">Tìm bài</a>
~~~

### Lỗi 4 — Tưởng `&amp;` luôn thành `&` bất kể ở đâu

Trong Data/RCDATA, `&amp;` được giải mã. Trong `script`/`style`, cùng chuỗi ký tự không được giải mã bằng cơ chế HTML character reference. Phải xác định **ngữ cảnh tokenizer**.

### Lỗi 5 — Dùng `&lt;` trong `<script>` để biểu diễn ký tự `<`

~~~html
<script>
  const dauMo = "&lt;";
</script>
~~~

String JS có giá trị `"&lt;"` theo những ký tự source, **không phải** dấu nhỏ hơn. Nếu muốn dấu `<`, dùng JS string literal hoặc Unicode escape đúng:

~~~html
<script>
  const dauMo = "\u003C";
</script>
~~~

### Lỗi 6 — Dùng HTML escaping cho CSS trong `<style>`

~~~html
<style>
  .nhan::before { content: "&amp;"; }
</style>
~~~

HTML parser không biến chuỗi CSS đó thành `"&"`. Nếu tác giả muốn CSS hiện một dấu `&`, dùng chuỗi CSS đúng:

~~~html
<style>
  .nhan::before { content: "&"; }
</style>
~~~

### Lỗi 7 — Đặt literal `</textarea>` vào giá trị ban đầu của textarea

~~~html
<textarea>Ví dụ: </textarea> là text</textarea>
~~~

End tag đầu tiên đóng textarea. Để có chuỗi chữ `</textarea>` bên trong, escape dấu mở:

~~~html
<textarea>Ví dụ: &lt;/textarea&gt; là text</textarea>
~~~

### Lỗi 8 — Tưởng comment JavaScript bảo vệ chuỗi `</script>`

~~~html
<script>
  // Chuỗi literal </script> có thể đóng script ở tầng HTML.
</script>
~~~

Không dựa vào cú pháp comment JS hoặc CSS để chặn HTML tokenizer nhận appropriate end tag. Khi cần chữ này trong string JS, dùng cách biểu diễn không chứa **literal end tag trong HTML source**, ví dụ JS Unicode escape.

### Lỗi 9 — Nhúng JSON thô không tin cậy vào `script type="application/json"`

~~~html
<script type="application/json" id="data">
{"text":"Dữ liệu bất kỳ từ người dùng"}
</script>
~~~

Đoạn tĩnh minh họa không có vấn đề tự thân, nhưng nếu giá trị được ghép từ dữ liệu ngoài và chứa chuỗi kết thúc `</script>`, phần tử script có thể bị đóng sớm. Dùng serializer/escaping dành cho script-data JSON hoặc truyền dữ liệu qua API, rồi gán kết quả ra DOM bằng cách phù hợp.

### Lỗi 10 — Dùng `<plaintext>` hoặc `<xmp>` để đỡ escape

Các phần tử lỗi thời không phù hợp cho dự án HTML hiện đại; `plaintext` còn có thể khiến phần còn lại của trang **không được parse như markup**. Dùng `<pre><code>` và escaping.

### Lỗi 11 — Tưởng `<template>` là RAWTEXT

Template thông thường chứa **HTML node được parse** trong `template.content`, nhưng chưa được kích hoạt trong DOM giao diện. `inert` không có nghĩa “toàn bộ nội dung chỉ là text”.

### Lỗi 12 — Dùng CDATA trong HTML namespace như XML

~~~html
<div><![CDATA[<h2>Xin chào</h2>]]></div>
~~~

Đối với HTML parser trong HTML namespace, cú pháp CDATA không hoạt động như ở XML. Để hiển thị mã, dùng:

~~~html
<div><code>&lt;h2&gt;Xin chào&lt;/h2&gt;</code></div>
~~~

### Lỗi 13 — So `innerHTML` với View Source như hai chuỗi phải giống nhau

`innerHTML` thường là **serialization của DOM hiện tại**. Parser đã có thể decode entities, tự đóng thẻ hoặc sửa cấu trúc lỗi; script còn có thể thay DOM. Đừng xem việc chuỗi `innerHTML` khác source là bằng chứng browser “bí mật thêm HTML sai”.

### Lỗi 14 — Đếm byte từ source để đo số ký tự DOM

Một `&lt;` trong source có nhiều ký tự ASCII nhưng có thể thành **một ký tự `<`** sau giải mã; ký tự Unicode tiếng Việt có thể dùng nhiều byte UTF-8. Kích thước byte, độ dài source và độ dài text node không nhất thiết bằng nhau.

### Lỗi 15 — Dùng một hàm escape chung cho text, attribute, JS, CSS và URL

Các vị trí này **khác context tokenizer và parser lồng nhau**. Giải pháp “replace `<` thành `&lt;` ở mọi nơi” có thể hoạt động với text HTML nhưng không giải quyết script/style/URL hay các dấu nháy. Dùng **API DOM an toàn và escaping theo ngữ cảnh xuất ra**.

### Lỗi 16 — Chỉ tin kết quả trình duyệt khi input bị lỗi cú pháp

HTML parser có khả năng phục hồi lỗi, nên nhiều markup sai vẫn được render. Điều đó **không bảo đảm** mọi trình duyệt, công nghệ hỗ trợ hoặc thao tác DOM sau đó sẽ cho trải nghiệm đúng. Viết HTML hợp lệ, kiểm tra DOM thật và kiểm thử trên môi trường mục tiêu.

## 18. Ma trận kiểm thử parser và khả năng chịu lỗi

| Mã | Source/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| PAR-01 | `<p>HTML &amp; CSS</p>` | `textContent` là “HTML & CSS”. |
| PAR-02 | `<p>&lt;h1&gt;</p>` | Text là `<h1>`; không tạo node `h1`. |
| PAR-03 | `<p>&amp;lt;h1&amp;gt;</p>` | Text vẫn có chuỗi `&lt;h1&gt;`, không decode lần hai. |
| PAR-04 | `&#60;` trong Data state | Trở thành ký tự `<` như text, không thành tag. |
| PAR-05 | `&#x3C;` trong Data state | Cùng ký tự `<` dưới dạng hex. |
| PAR-06 | `title` chứa `&amp;` | `document.title` có dấu `&`. |
| PAR-07 | `textarea` chứa `&lt;b&gt;` | Value ban đầu có chuỗi `<b>` dạng text. |
| PAR-08 | `textarea` chứa `<b>` literal | Không tạo element `b` trong textarea. |
| PAR-09 | `textarea` gặp `</textarea>` phù hợp | Vùng RCDATA kết thúc; phần tiếp theo không còn thuộc textarea. |
| PAR-10 | `style` chứa `&amp;` | Text CSS giữ nguyên chuỗi `&amp;`, không HTML decode. |
| PAR-11 | `style` gặp `</style>` | RAWTEXT kết thúc tại end tag phù hợp. |
| PAR-12 | `script` có JS string `"&amp;"` | JS string giữ literal `&amp;`. |
| PAR-13 | `script` có literal `</script>` trong string | Có nguy cơ đóng script sớm theo HTML parser. |
| PAR-14 | JS dùng `"\u003C/script>"` | Source không có literal `</script` tại vị trí đó; JS tạo chuỗi sau khi chạy. |
| PAR-15 | `script type="application/json"` | Không chạy như JS, nhưng parser vẫn xử lý script data. |
| PAR-16 | `<pre><code>&lt;p&gt;...` | Mã HTML được hiển thị như text, không tạo `p` thật. |
| PAR-17 | `<plaintext>` trong trang thử | Phần source sau đó có thể thành văn bản tới EOF; không dùng trong dự án. |
| PAR-18 | `<![CDATA[...]]>` trong HTML namespace | Không trở thành CDATA section XML; có quy tắc bogus comment. |
| PAR-19 | CDATA trong SVG foreign content hợp lệ | Có thể được xử lý như đoạn ký tự ở foreign content. |
| PAR-20 | `<template><p>...` | `p` nằm trong `template.content` như node; không là RAWTEXT. |
| PAR-21 | `href="/tim?a=1&amp;b=2"` | DOM attribute chứa dấu `&`, phục vụ URL với hai tham số. |
| PAR-22 | `title="&quot;Hello&quot;"` | DOM attribute chứa dấu `"`, không đóng thuộc tính sớm. |
| PAR-23 | `p.textContent = "<b>...";` | Tạo text node, không tạo `b`. |
| PAR-24 | `p.innerHTML = "<b>...";` | Parse HTML fragment, tạo node `b`. |
| PAR-25 | CSS bị chặn | Nội dung HTML nền tảng còn đọc được; script/style/parser semantics không đổi hồi tố. |
| PAR-26 | JavaScript bị chặn | Nội dung HTML nền tảng còn có mặt; ví dụ DOM kiểm tra tăng cường không chạy. |
| PAR-27 | `noscript` trong body với scripting disabled | Parser có thể xử lý markup fallback thông thường theo quy tắc. |
| PAR-28 | JavaScript bật nhưng tệp `app.js` lỗi | Không giả định `noscript` tự hiện; cần HTML nền tảng thật. |
| PAR-29 | Chuỗi `</scripture>` trong script | Không phải end tag phù hợp cho `script`. |
| PAR-30 | `iframe srcdoc` có escaped HTML trong attribute | Có parsing attribute ngoài và document nhúng riêng; không phải decode entity đệ quy một lần. |

### 18.1. Quy trình kiểm thử có thể lặp lại

1. Lưu ví dụ trong một tệp HTML dùng mã hóa UTF-8.
2. Mở bằng trình duyệt hỗ trợ HTML hiện đại.
3. Mở DevTools **Elements** để quan sát cây node đã parse.
4. Mở tab **Console** và chạy các đoạn `textContent`/`querySelector()` tương ứng.
5. So sánh với **View Source**, ghi chú các character references đã được giải mã.
6. Kiểm tra có hay không những element thật như `strong` hoặc `button`.
7. Trong một bản sao thử riêng, cố tình đặt literal end tag vào textarea/script/style và quan sát DOM bị đóng ở đâu.
8. Tắt JavaScript rồi tải lại: các ví dụ text có còn hiển thị không?
9. Tắt CSS: trình tự đọc, code sample và tên điều khiển có còn rõ không?
10. Thử bằng bàn phím và trình đọc màn hình khi học cách trình bày code, tránh gắn nội dung thiết yếu chỉ qua CSS.

**An toàn thử nghiệm:** chỉ dùng trang độc lập và dữ liệu không nhạy cảm. Tránh chèn thử những đoạn mã không tin cậy vào hệ thống thật; không cần thực thi mã nguy hiểm để hiểu ranh giới parser.

### 18.2. Console nhanh để phân biệt element và text

~~~js
const p = document.querySelector("#data-text");

console.log("textContent:", p.textContent);
console.log("strong element:", p.querySelector("strong"));
console.log("innerHTML:", p.innerHTML);
~~~

Nếu `textContent` chứa `<strong>` nhưng `querySelector("strong")` là `null`, đây là **chữ mô tả markup**, không phải element thật.

### 18.3. Dùng `outerHTML` để quan sát DOM serialization, không phải source gốc

~~~js
console.log(document.querySelector("#data-text").outerHTML);
~~~

Kết quả có thể là chuỗi HTML được serializer tạo từ DOM. Đây là **bản mô tả DOM hiện hành**, không bảo đảm giống từng dấu cách, dấu nháy hay entity trong tệp nguồn đã tải.

## 19. Bài tập thực hành

### Bài A — Tách ký tự đã giải mã khỏi markup thật

Cho:

~~~html
<main>
  <p id="a-1">&lt;h2&gt;Tiêu đề&lt;/h2&gt;</p>
  <p id="a-2"><h2>Tiêu đề</h2></p>
</main>
~~~

Hãy cho biết:

1. Đoạn nào chứa chữ `<h2>Tiêu đề</h2>`?
2. Đoạn nào tạo một phần tử `h2` thật trong DOM? Cần lưu ý gì về tính hợp lệ và việc parser có thể tự đóng `p`?
3. Vì sao code dùng character references không được tokenizer đọc lại thành một thẻ?
4. Viết hai câu lệnh JavaScript để so sánh `querySelector("h2")` và `textContent` sau parsing.

**Gợi ý:** đừng chỉ dựa vào điều mắt thấy; dùng DevTools **Elements** để kiểm tra DOM thực tế.

### Bài B — Giải mã một lần hay hai lần?

Cho:

~~~html
<p id="b-1">&lt;button&gt;</p>
<p id="b-2">&amp;lt;button&amp;gt;</p>
<p id="b-3">&#60;button&#62;</p>
~~~

Hãy dự đoán `textContent` của từng phần tử:

1. `b-1`.
2. `b-2`.
3. `b-3`.

Trong ba phần tử, có `button` nào là element thật không? Giải thích bằng khái niệm **character tokens**.

### Bài C — Text và attribute có cùng giá trị DOM không?

Cho:

~~~html
<p id="c-text">HTML &amp; CSS</p>
<a id="c-link"
   href="/tim?q=html&amp;lang=vi"
   title="Câu nói: &quot;Học HTML&quot;">
  Tìm bài
</a>
~~~

Hãy dự đoán:

1. `document.getElementById("c-text").textContent`.
2. `document.getElementById("c-link").getAttribute("href")`.
3. `document.getElementById("c-link").getAttribute("title")`.
4. Vì sao dấu `"` giải mã từ `&quot;` không đóng giá trị thuộc tính sớm?
5. Vì sao không nên bỏ dấu chấm phẩy khỏi named references?

### Bài D — So sánh Data, RCDATA và RAWTEXT

Cho các mảnh source:

~~~html
<p id="d-data">&amp;</p>
<textarea id="d-rcdata">&amp;</textarea>
<style id="d-rawtext">.x::before { content: "&amp;"; }</style>
~~~

Hãy cho biết:

1. `d-data.textContent` chứa những ký tự nào?
2. `d-rcdata.defaultValue` chứa những ký tự nào?
3. `d-rawtext.textContent` còn chứa chuỗi `&amp;` literal không?
4. Vì sao kết quả khác nhau dù nguồn có cùng chuỗi `&amp;`?
5. `<code>` hoặc `<pre>` có dùng RAWTEXT state không?

### Bài E — Dự đoán ranh giới của textarea

Cho source:

~~~html
<textarea id="e">Chữ A </textarea> chữ B </textarea>
<p id="e-sau">Đoạn tiếp theo</p>
~~~

Hãy:

1. Xác định end tag nào đóng textarea.
2. Cho biết “chữ B” có nằm trong giá trị ban đầu của textarea không.
3. Viết lại thành một textarea có giá trị gồm chữ:

~~~text
Chữ A </textarea> chữ B
~~~

4. Giải thích tại sao `&lt;/textarea&gt;` trong RCDATA an toàn để hiển thị **chuỗi ký tự** end tag.

### Bài F — Cạm bẫy `</style>` trong CSS comment

Cho:

~~~html
<style>
  /* Thẻ đóng style: </style> */
  body { color: black; }
</style>
~~~

Hãy:

1. Giải thích HTML parser có thể kết thúc phần tử nào, ở đâu.
2. Phân biệt điều đó với quy tắc CSS parser về comment `/* ... */`.
3. Viết một đoạn HTML ngoài phần tử `style` để **mô tả cú pháp `</style>`** mà không khiến style đóng sớm.
4. Nêu vì sao không dùng nội dung CSS không tin cậy ghép thẳng vào inline style.

### Bài G — Cạm bẫy script data

Cho:

~~~html
<script>
  const a = "&amp;";
  const b = "</script>";
</script>
~~~

Hãy:

1. Cho biết chuỗi `a` gồm những ký tự nào nếu được JavaScript thực thi đúng.
2. Giải thích vì sao `b` có thể làm HTML parser đóng script sớm.
3. Viết lại `b` thành một chuỗi JavaScript biểu diễn `</script>` nhưng **source không chứa end tag literal tại chỗ dữ liệu**.
4. Thử một cách dùng `\u003C`.
5. Vì sao gắn `type="application/json"` lên script không làm ranh giới end tag biến mất?

### Bài H — Lỗi “thẻ hiện ra thành chữ” khi dùng `textContent`

Bạn đang có:

~~~js
const p = document.createElement("p");
p.textContent = "<em>Học HTML</em>";
document.querySelector("main").append(p);
~~~

Hãy:

1. Dự đoán người dùng nhìn thấy gì.
2. Giải thích tại sao đoạn mã này **không** tạo node `em`.
3. Nếu mục tiêu là tạo em thật từ **chuỗi tĩnh do tác giả kiểm soát**, viết cách **dùng DOM API** để tạo `em` mà không phân tích một chuỗi không tin cậy.
4. Nếu `"<em>Học HTML</em>"` đến từ người dùng, nên hiển thị như text hay parse như HTML? Vì sao?

### Bài I — `<template>` có phải raw text?

Cho:

~~~html
<template id="mau-i">
  <p>HTML &amp; CSS</p>
  <button type="button">Mở bài</button>
</template>
~~~

Hãy:

1. Cho biết template có tự hiển thị các phần tử con không.
2. `template.content.querySelector("p")` có tồn tại không?
3. Text của `p` trong content sau parsing là gì?
4. Vì sao nói “template inert” **không** đồng nghĩa “template RAWTEXT”?
5. Khi clone/import content vào DOM hoạt động, điều gì thay đổi?

### Bài J — CDATA và XML không đồng nhất với HTML

Cho:

~~~html
<div><![CDATA[<strong>Xin chào</strong>]]></div>
~~~

Hãy:

1. Giải thích vì sao không nên trông đợi nội dung trong CDATA hoạt động như XML.
2. Viết lại bằng `<pre><code>` để hiển thị source có thẻ `strong`.
3. Nêu một ngữ cảnh trong HTML parser có thể xử lý CDATA theo quy tắc khác.
4. Vì sao không tự suy quy tắc XHTML/XML sang trang phục vụ với media type `text/html`?

### Bài K — Phân biệt parsing ở `srcdoc` và HTML bên ngoài

Cho:

~~~html
<iframe
  title="Demo"
  sandbox
  srcdoc="&lt;p&gt;HTML &amp;amp; CSS&lt;/p&gt;">
</iframe>
~~~

Hãy:

1. Viết giá trị `srcdoc` sau khi HTML source bên ngoài được parse.
2. Cho biết document nhúng tạo những element nào từ chuỗi đó.
3. Nội dung text trong paragraph của document nhúng là gì?
4. Có phải HTML parser bên ngoài đã giải mã `&amp;` thành `&` **hai lần trong cùng một lượt** không?
5. Vì sao `sandbox` vẫn quan trọng nếu tài liệu nhúng có thể chứa nội dung không tin cậy?

### Bài L — Kết hợp kiểm thử CSS/JS và DOM

Bạn được giao viết một trang tài liệu trình bày ví dụ:

~~~text
<form action="/dang-ky" method="post">
  <button type="submit">Gửi</button>
</form>
~~~

Và có nút “Xem dữ liệu DOM” dùng JavaScript. Hãy:

1. Viết một cấu trúc HTML chứa heading và code mẫu được escape đúng.
2. Giữ ví dụ code có sẵn khi JavaScript không chạy.
3. Dùng `textContent` khi in ra các chuỗi lấy từ textarea hoặc DOM.
4. Viết hai test case khi CSS bị chặn, hai test case khi JS bị chặn.
5. Giải thích vì sao không dùng `<plaintext>` để đặt code mẫu.

### Bài M — Phân tích lỗi đơn vị dữ liệu

Giả sử tác giả đọc source rồi kết luận:

> “`&lt;` có bốn ký tự, nên giá trị DOM cũng phải có bốn ký tự.”

Hãy phân biệt:

1. Ký tự trong mã nguồn HTML.
2. Byte của tệp UTF-8.
3. Character reference sau parsing.
4. Text node thực tế.

Cho biết khi nào độ dài mã nguồn và độ dài text node có thể khác nhau đáng kể.

### Bài N — Thiết kế một ma trận trạng thái

Tự tạo bảng cho 5 trường hợp: Data, RCDATA, RAWTEXT, Script data, PLAINTEXT.

Với mỗi trường hợp, ghi:

- Một phần tử ví dụ.
- Có giải mã character reference kiểu HTML không?
- Một start tag như `<b>` có thể tạo element không?
- End tag phù hợp có thể kết thúc vùng như thế nào?
- Một rủi ro triển khai nếu dùng sai.

Sau đó đối chiếu với bảng ở mục 10 và ma trận PAR-01 đến PAR-30.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi đã tự thực hành</summary>

**Bài A:** `a-1` chứa chữ `<h2>Tiêu đề</h2>`. Với `a-2`, `<h2>` là tag thật; do quy tắc tree builder, start tag heading có thể khiến `p` đang mở tự đóng, nên cần **xem DOM thực tế** thay vì giả định heading là con hợp lệ của p. Có thể kiểm tra:

~~~js
console.log(document.getElementById("a-1").textContent);
console.log(document.getElementById("a-1").querySelector("h2"));
console.log(document.querySelector("main h2"));
~~~

**Bài B:** `b-1.textContent` là `<button>`. `b-2.textContent` là `&lt;button&gt;`. `b-3.textContent` là `<button>`. Không có nút `button` thật được sinh từ ba chuỗi reference. Sau khi giải mã reference, chúng được phát thành character tokens, không chạy một vòng parse markup mới.

**Bài C:** (1) `HTML & CSS`. (2) `/tim?q=html&lang=vi`. (3) `Câu nói: "Học HTML"`. (4) `&quot;` được nhận khi tokenizer đang ở trạng thái thuộc tính, ký tự giải mã không phải dấu delimiter nguồn. (5) Thiếu dấu `;` có ngoại lệ lịch sử và quy tắc khác nhau theo bối cảnh; không nên dựa vào đó.

**Bài D:** (1) Một dấu `&`. (2) Một dấu `&`. (3) Có, chuỗi `&amp;` vẫn là nội dung RAWTEXT trong `style`. (4) Data/RCDATA xử lý character references, RAWTEXT không. (5) `code`/`pre` **không** dùng RAWTEXT, nên mã nguồn trong chúng phải được escape.

**Bài E:** End tag `</textarea>` **đầu tiên** đóng textarea. “chữ B” ở ngoài nội dung ban đầu. Một cách sửa:

~~~html
<textarea id="e">Chữ A &lt;/textarea&gt; chữ B</textarea>
~~~

Trong RCDATA, ký tự `<` sinh từ `&lt;` không bị đọc lại thành dấu mở một end tag.

**Bài F:** `</style>` trong comment CSS có thể đóng phần tử style ở tầng HTML; CSS parser chưa thể coi toàn bộ dãy là comment bảo vệ ranh giới HTML. Viết mô tả bên ngoài:

~~~html
<p>Thẻ đóng là <code>&lt;/style&gt;</code>.</p>
~~~

Không đưa dữ liệu CSS không tin cậy vào inline style vì nó có thể phá cả ranh giới HTML lẫn cú pháp CSS.

**Bài G:** `a` là chuỗi năm ký tự `&amp;` (`&`, `a`, `m`, `p`, `;`). `b` chứa literal end tag trong HTML source nên có thể khiến tokenizer đóng script sớm. Cách biểu diễn:

~~~html
<script>
  const b = "\u003C/script>";
  // Hoặc: const b = "<\/script>";
</script>
~~~

Khi JS thực thi, `b` có giá trị `</script>`. Script có `type="application/json"` vẫn được HTML tokenizer xử lý trong script data; nếu JSON cần biểu diễn ký tự `<`, dùng JSON Unicode escape phù hợp và serializer đáng tin cậy.

**Bài H:** Đoạn tạo chữ `<em>Học HTML</em>` trong một text node. Muốn tạo phần tử thật mà không parse chuỗi HTML:

~~~js
const p = document.createElement("p");
const em = document.createElement("em");
em.textContent = "Học HTML";
p.append(em);
document.querySelector("main").append(p);
~~~

Với dữ liệu không tin cậy, hiển thị bằng `textContent`, không đưa nguyên chuỗi vào `innerHTML`.

**Bài I:** Template không tự hiển thị nội dung `content`. `template.content.querySelector("p")` tồn tại, `p.textContent` là `HTML & CSS`. Parser đã **tạo node HTML và giải mã entity** trong fragment inert; đó không phải RAWTEXT. Sau khi clone/import và append, các nút có thể tham gia DOM hiển thị.

**Bài J:** Trong HTML namespace của tài liệu `text/html`, CDATA không hoạt động như XML và có thể thành bogus comment. Cách viết code:

~~~html
<pre><code>&lt;strong&gt;Xin chào&lt;/strong&gt;</code></pre>
~~~

Trong SVG/MathML foreign content ở những vị trí phù hợp, HTML parser có xử lý CDATA khác. XML parser là một cơ chế riêng, không thể đánh đồng với HTML parser.

**Bài K:** Giá trị `srcdoc` sau parsing bên ngoài là:

~~~html
<p>HTML &amp; CSS</p>
~~~

Tài liệu nhúng phân tích chuỗi đó thành một phần tử `p`, có text `HTML & CSS`. Đây là **hai tầng parsing riêng** — attribute của HTML bên ngoài rồi tài liệu nhúng — không phải một reference được tự giải mã nhiều lần trong cùng một lượt tokenizer. `sandbox` là một phần cơ chế cô lập iframe; nếu dữ liệu không tin cậy còn cần cấu hình và kiểm thử chính sách bảo mật phù hợp.

**Bài L — Một khung HTML:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ mã biểu mẫu</title>
  </head>
  <body>
    <main>
      <h1>Mã nguồn của một biểu mẫu</h1>
      <pre><code>&lt;form action="/dang-ky" method="post"&gt;
  &lt;button type="submit"&gt;Gửi&lt;/button&gt;
&lt;/form&gt;</code></pre>

      <p>Đoạn trên là mã nguồn để đọc, không phải form hoạt động.</p>
    </main>
  </body>
</html>
~~~

Khi JS bị chặn: heading và code mẫu vẫn hiển thị. Khi CSS bị chặn: đoạn code vẫn đọc được, xuống dòng nhờ `pre`. Nếu có tính năng in dữ liệu DOM thì dùng `textContent`; không dùng `plaintext` vì nó lỗi thời và có thể phá việc parse những thẻ sau.

**Bài M:** `&lt;` trong source là một **chuỗi ký tự source** nhưng được decode thành **một ký tự U+003C** trong text node ở Data/RCDATA. Byte UTF-8 là tầng khác: ký tự Unicode có thể có nhiều byte khi lưu tệp. Độ dài mã nguồn không nhất thiết bằng số ký tự sau parsing; với reference ghép nhiều code point, sự khác nhau còn rõ hơn.

**Bài N:** Dựa vào bảng ở mục 10: Data/RCDATA có character references; RAWTEXT/Script data/PLAINTEXT không; Data parse markup thông thường, RCDATA và RAWTEXT/Script data nhận end tag phù hợp, PLAINTEXT không trở về parsing markup bình thường trước EOF. Ghi rõ phần tử đại diện và rủi ro của từng trạng thái.

</details>

## 20. Câu hỏi tự kiểm tra

1. HTML parser có những bước nào giữa dữ liệu byte và DOM?
2. Tokenizer state và tree-builder insertion mode khác nhau ở điểm gì?
3. Character reference được dùng để giải quyết vấn đề gì trong HTML source?
4. Named reference khác numeric reference ra sao?
5. `&lt;`, `&#60;` và `&#x3C;` có thể cho cùng ký tự nào trong Data state?
6. Vì sao character reference đã decode thành `<` không tự mở một thẻ HTML?
7. `&lt;` giải mã thành gì trong Data state?
8. Vì sao reference không được decode đệ quy trong cùng một lượt?
9. Cần escape những ký tự nào khi viết ví dụ markup bên trong `<code>`?
10. `<pre>` có biến nội dung thành RAWTEXT không?
11. Dấu `&` trong giá trị thuộc tính được tokenizer xử lý theo ngữ cảnh nào?
12. `&quot;` trong giá trị thuộc tính dùng dấu `"` có đóng thuộc tính sớm không?
13. Vì sao luôn nên kết thúc character reference bằng dấu `;`?
14. Hai phần tử tiêu biểu của RCDATA là gì?
15. Khi RCDATA gặp `<b>`, phần tử `b` có được tạo không?
16. Khi RCDATA gặp `</textarea>` phù hợp, điều gì xảy ra?
17. Vì sao `textarea.value` có thể khác nội dung ban đầu?
18. `<style>` có giải mã `&amp;` như Data state không?
19. Vì sao `</style>` bên trong comment CSS có thể làm hỏng HTML?
20. Script data khác RAWTEXT ở điểm nào trong thuật toán HTML parser?
21. Vì sao `</script>` trong string JavaScript có thể đóng script trước khi JavaScript hiểu string?
22. Một cách biểu diễn `</script>` trong JS mà tránh literal end tag trong HTML source là gì?
23. `type="application/json"` có làm HTML tokenizer bắt đầu parse JSON thay vì script data không?
24. Vì sao dùng HTML entities như `&quot;` để encode JSON nhúng trong script là sai ngữ cảnh?
25. `<plaintext>` có khả năng đóng bằng `</plaintext>` để quay lại Data state trước EOF không?
26. CDATA trong HTML namespace có giống CDATA của XML không?
27. Template inert khác một vùng RAWTEXT như thế nào?
28. Scripting-enabled flag có thể thay đổi cách xử lý `noscript` không?
29. Nếu JS tải lỗi nhưng scripting flag bật, `noscript` có chắc xuất hiện không?
30. `textContent` và `innerHTML` khác nhau như thế nào khi nhận một string chứa markup?
31. Vì sao `innerHTML` không phải bản sao tuyệt đối của View Source?
32. Tại sao `iframe srcdoc` có thể trải qua hai tầng HTML parsing?
33. Tại sao giải mã entity hoặc escape HTML không thay thế việc xử lý dữ liệu theo đúng ngữ cảnh?
34. Vì sao cần thử trang cả khi CSS và JavaScript không tải?
35. Những dữ liệu nào nên để sẵn trong HTML nền tảng thay vì chỉ tạo bằng script?

## 21. Ghi nhớ và checklist

**Quy tắc cần nhớ:**

> **HTML parsing là một quá trình dựa trên trạng thái.** Data và RCDATA thường xử lý character references; RAWTEXT, Script data và PLAINTEXT không xử lý chúng như text HTML. Chỉ vì một chuỗi trông giống markup trong View Source **không có nghĩa** DOM sẽ chứa những element tương ứng.

Checklist khi viết và kiểm tra HTML:

- Tệp được lưu/giải mã đúng UTF-8 chưa?
- Có xác định ngữ cảnh đang là Data, attribute value, RCDATA, RAWTEXT hay Script data không?
- Các ví dụ mã HTML trong `<pre><code>` đã escape `<` và `&` đúng chưa?
- Có phân biệt ký tự `<` **được giải mã từ reference** với dấu `<` **literal trong source** không?
- Có nhớ character references không được decode lặp đi lặp lại trong cùng một bước parsing không?
- Numeric references dùng giá trị Unicode hợp lệ và có dấu `;` chưa?
- Các reference đặt tên có đúng tên, đúng chữ hoa/thường và dấu `;` không?
- URL có dấu `&` trong HTML attribute được escape rõ ràng thành `&amp;` chưa?
- Các giá trị attribute được escape theo ngữ cảnh dấu nháy đang dùng chưa?
- Có nhớ `title` và `textarea` thuộc RCDATA, không phải RAWTEXT, không?
- Có tránh đặt literal `</textarea>` trong giá trị ban đầu của textarea chưa?
- Có nhớ `style` giữ nguyên `&amp;` trong raw text theo HTML parser không?
- Có tránh literal `</style>` trong CSS comment/chuỗi nằm trong style không?
- Có nhớ `script` dùng script data với các trạng thái escaped/double-escaped riêng không?
- Có tránh đưa literal `</script>` vào string/comment/dữ liệu của inline script không?
- Nếu nhúng JSON trong script, có serializer/escaping phù hợp với script-data context không?
- Có tránh dùng `<plaintext>`, `<xmp>` hoặc CDATA HTML sai ngữ cảnh để hiển thị mã không?
- Có phân biệt `<template>` inert với RAWTEXT không?
- Có hiểu rằng `noscript` không bảo đảm cứu được trang khi script bật nhưng chạy lỗi không?
- Khi hiển thị dữ liệu ngoài, có dùng `textContent` thay vì `innerHTML` nếu chỉ cần chữ không?
- Có tránh ghép HTML/JS/CSS/URL không tin cậy bằng một phép escape chung không?
- Khi kiểm thử, có so sánh View Source, DOM Elements và `textContent` không?
- Trang còn thông tin chính, liên kết và biểu mẫu khi CSS hoặc JavaScript không hoạt động không?
- Có tránh coi việc trình duyệt “tự sửa markup lỗi” là lý do bỏ kiểm tra tính hợp lệ không?

**Kết luận:** nắm được **character references**, **RAWTEXT**, **RCDATA**, **Script data** và các trạng thái đặc biệt giúp bạn dự đoán DOM thay vì suy luận sai từ mã nguồn. Đây là nền tảng để viết tài liệu HTML đúng ngữ nghĩa, hiển thị mã mẫu rõ ràng, xây ứng dụng an toàn hơn khi có dữ liệu động, và duy trì trang dễ dùng trong những trường hợp mạng chậm hoặc tài nguyên lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [HTML Living Standard — Tokenization](https://html.spec.whatwg.org/multipage/parsing.html#tokenization)
- [HTML Living Standard — Named character references](https://html.spec.whatwg.org/multipage/named-characters.html)
- [HTML Living Standard — Character references](https://html.spec.whatwg.org/multipage/syntax.html#character-references)
- [HTML Living Standard — RAWTEXT elements](https://html.spec.whatwg.org/multipage/syntax.html#raw-text-elements)
- [HTML Living Standard — RCDATA elements](https://html.spec.whatwg.org/multipage/syntax.html#rcdata-elements)
- [HTML Living Standard — The textarea element](https://html.spec.whatwg.org/multipage/form-elements.html#the-textarea-element)
- [MDN — Character reference](https://developer.mozilla.org/en-US/docs/Glossary/Character_reference)
- [MDN — HTML entities](https://developer.mozilla.org/en-US/docs/Glossary/Entity)
- [MDN — HTMLTextAreaElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value)
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML)
- [MDN — Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent)
- [MDN — HTML script element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script)
- [MDN — HTML noscript element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript)
- [MDN — HTML template element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template)
- [MDN — iframe.srcdoc](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/srcdoc)
- [W3C WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/)
