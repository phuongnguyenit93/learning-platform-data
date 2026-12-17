# HTML parser so với XML parser và lý do không trộn giả định

Bạn có thể từng thấy một trang HTML **vẫn hiển thị** dù thiếu thẻ đóng, nhưng một tệp XML chỉ thiếu một dấu `>` đã không thể được xử lý như dự kiến. Điều đó không có nghĩa trình duyệt “đoán mò”, cũng không có nghĩa XML là “HTML nghiêm ngặt hơn”. **HTML và XML là hai cú pháp với những thuật toán phân tích khác nhau**; cùng một chuỗi ký tự có thể tạo **hai cây DOM khác nhau**, hoặc một bên tạo được DOM trong khi bên kia báo lỗi.

Hãy bắt đầu bằng hai chuỗi:

```html
<!-- Khi phân tích là text/html -->
<p>Đoạn đầu
<p>Đoạn sau
```

```xml
<!-- Khi phân tích là XML -->
<p>Đoạn đầu
<p>Đoạn sau
```

Trong HTML, thẻ `<p>` thứ hai khiến đoạn trước kết thúc theo quy tắc xây dựng cây của HTML; hai đoạn thường trở thành **hai phần tử `p` cùng cấp**. Trong XML, chuỗi này **không well-formed** vì không có các thẻ đóng cân xứng.

Một khác biệt còn nguy hiểm hơn:

```html
<!-- HTML: dấu / không tự đóng div -->
<div/>Nội dung
```

```xml
<!-- XML: dấu / thực sự đóng phần tử rỗng -->
<div/>Nội dung
```

Trong ngữ cảnh một tài liệu HTML, dấu `/` trên **`div` không phải void element** bị bỏ qua theo quy tắc HTML, nên “Nội dung” có thể là con của `div`. Trong XML, `<div/>` là phần tử rỗng; nếu chuỗi chỉ có hai thành phần cấp gốc như trên và không được bọc trong một phần tử gốc khác, tài liệu XML còn **không well-formed** vì có văn bản ngoài phần tử gốc.

**Thông điệp của bài:** không lấy các quy tắc XML áp lên `text/html`, và cũng không kỳ vọng XML parser tự sửa markup theo HTML parser.

Bài thuộc chương **Phân tích tài liệu** của mô-đun **WEB_HTML**. Ngoài cú pháp, chúng ta sẽ xem cách trình duyệt phân tích, tạo DOM, tải tài nguyên, tác động tới cấu trúc ngữ nghĩa và khả năng tiếp cận, cũng như cách viết trang vững vàng khi mạng hoặc JavaScript gặp sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **parser**, **validator**, **serializer** và **sanitizer**; hiểu chúng không thay thế nhau.
2. Giải thích tại sao **MIME type** `text/html`, `application/xhtml+xml` hoặc `application/xml` có thể quyết định thuật toán phân tích.
3. Mô tả tổng quan hai giai đoạn của HTML parser: **tokenization** và **tree construction**.
4. Hiểu **well-formedness** của XML: một root, thẻ lồng khớp, tên đúng hoa/thường, thuộc tính có nháy và ký tự đặc biệt được escape.
5. Giải thích HTML **void elements**, thẻ kết thúc tùy chọn và vì sao `<div/>` không tương đương `<div></div>` trong HTML.
6. Phân biệt **cơ chế khôi phục lỗi xác định của HTML** với **lỗi well-formedness của XML**.
7. Dự đoán các thay đổi DOM điển hình quanh `p`, `li`, `table`/`tbody` và nội dung đặt sai chỗ trong bảng.
8. So sánh cách xử lý **character references**, comment, CDATA, DOCTYPE và namespace trong HTML/XML.
9. Biết khi nào dùng `DOMParser(..., "text/html")` và khi nào dùng `application/xml`.
10. Hiểu vì sao `innerHTML` là HTML fragment parsing có **ngữ cảnh**, không phải một XML parser.
11. Kiểm tra DOM bằng DevTools/Console và không nhầm **View Source** với cây DOM sau khi parser làm việc.
12. Xây dựng cấu trúc HTML đúng ngữ nghĩa, giảm sự phụ thuộc vào cơ chế sửa lỗi và giữ nội dung cốt lõi khi tải chậm/lỗi.

## 2. Bốn khái niệm khác nhau: parser, validator, serializer, sanitizer

Các từ thường bị dùng lẫn:

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Parser** | Chuỗi markup này được **biến thành cấu trúc nào**? | HTML parser tạo `Document`/DOM; XML parser đọc tài liệu well-formed. |
| **Validator/conformance checker** | Tài liệu có **tuân thủ quy tắc** tương ứng không? | HTML checker báo `div` lồng sai, ID trùng; XML Schema validator kiểm tra schema nếu có. |
| **Serializer** | Từ cây node, xuất ra **chuỗi markup nào**? | `outerHTML`, `XMLSerializer`. |
| **Sanitizer** | Markup từ nguồn không tin cậy có an toàn để sử dụng ở ngữ cảnh này không? | Bộ lọc được thiết kế để loại nội dung thực thi/thuộc tính nguy hiểm theo chính sách. |

Một trang HTML có thể **được parser chấp nhận và dựng DOM** nhưng vẫn chứa lỗi cú pháp/ngữ nghĩa mà conformance checker sẽ báo. Ngược lại, một XML document **well-formed** chưa chắc hợp lệ theo một schema hoặc phù hợp với mục đích nghiệp vụ.

### Hai sự phân biệt quan trọng

**HTML sửa cấu trúc khi phân tích không có nghĩa nội dung đã được “sửa cho đúng ý tác giả”.** Parser tuân thủ thuật toán, không thể biết tác giả muốn một đoạn văn, menu hay hàng bảng thực sự.

**HTML parser không phải sanitizer.** Một đoạn HTML nguy hiểm vẫn có thể được parser xử lý thành DOM, thậm chí cấu trúc nó bị tái sắp xếp. Không đưa HTML không tin cậy vào trang hoạt động chỉ vì “đã parse được”.

## 3. Cách trình duyệt đi từ byte tới DOM

Khi điều hướng tới một tài liệu web, có thể hình dung:

```text
HTTP response hoặc tệp
        |
        v
Xác định media type và giải mã byte thành ký tự
        |
        +-- text/html --------------------------+
        |                                       |
        |                               HTML tokenizer
        |                                       |
        |                               HTML tree builder
        |                                       |
        |                                       v
        |                                  Document DOM
        |
        +-- application/xhtml+xml / application/xml
                                                |
                                           XML parser
                                                |
                                         Kiểm tra well-formed
                                                |
                                    +-----------+-----------+
                                    |                       |
                               Hợp lệ cú pháp          Có lỗi XML
                                    |                       |
                                    v                       v
                                 XML DOM             Lỗi/phản hồi lỗi
```

Mô hình này là tổng quan, không mô tả tất cả bước chuẩn như xử lý mã hóa, script hoặc bộ đệm đầu vào. Trong thực tế, HTML parser có thể **dựng DOM dần theo dữ liệu nhận được**; một số script thực thi trong lúc phân tích có thể tác động tới tài liệu.

### DOM là giao diện dữ liệu chung, nhưng nguồn tạo cây khác

Cả HTML parser và XML parser đều có thể tạo các đối tượng DOM như `Document`, `Element`, `Text` và `Comment`. **Dùng chung DOM API không có nghĩa chúng áp dụng cùng quy tắc xây dựng cây**.

```js
const html = new DOMParser().parseFromString(
  "<p>Xin chào</p>",
  "text/html"
);

const xml = new DOMParser().parseFromString(
  "<root><p>Xin chào</p></root>",
  "application/xml"
);

console.log(html.contentType); // text/html
console.log(xml.contentType);  // application/xml
```

Ngay từ đầu, môi trường đã chỉ ra hai kiểu phân tích khác nhau.

## 4. MIME type quyết định parser: không chỉ là đuôi tệp

Đối với tài liệu từ web server, **`Content-Type` HTTP** là yếu tố quan trọng chỉ ra cách trình duyệt xử lý tài nguyên.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

Bên nhận tài liệu kiểu `text/html` sử dụng **HTML parsing algorithm**.

```http
HTTP/1.1 200 OK
Content-Type: application/xhtml+xml; charset=utf-8
```

Với `application/xhtml+xml`, trình duyệt xử lý theo **XML syntax/parsing** trong ngữ cảnh XHTML.

### Bảng gợi nhớ

| Media type | Cơ chế phân tích điển hình trong trình duyệt |
| --- | --- |
| `text/html` | HTML parser |
| `application/xhtml+xml` | XML parser cho tài liệu HTML trong cú pháp XML |
| `application/xml` | XML parser |
| `text/xml` | XML parser |
| `image/svg+xml` | XML parser cho tài liệu SVG độc lập |
| `application/json` | JSON parser/hiển thị tương ứng, **không** tự là HTML/XML parser |

Đuôi `.html` hoặc `.xhtml` **không tự chứng minh** cách một response HTTP sẽ được phân tích nếu header media type lại chỉ ra kiểu khác. Khi mở tệp cục bộ, trình duyệt/hệ điều hành có thể suy đoán kiểu từ đuôi tệp; đó là câu chuyện khác với **response có media type rõ**.

### Đừng trông cậy vào content sniffing để “cứu” server cấu hình sai

Nếu muốn tài liệu HTML, cấu hình `text/html` và UTF-8 đúng. Nếu thật sự muốn XHTML/XML, cấu hình kiểu XML phù hợp, tạo tài liệu XML well-formed và thử trên môi trường mục tiêu.

Một `<!doctype html>` bên trong tài liệu **không phải công tắc chuyển từ XML parser sang HTML parser**. Parser được lựa chọn trước khi nội dung được xử lý theo cú pháp tương ứng.

## 5. HTML parser có hai phần lớn: tokenization và tree construction

Trong HTML Standard, có thể xem parser gồm:

1. **Tokenization**: nhận chuỗi ký tự, sinh những token như start tag, end tag, character, comment, DOCTYPE.
2. **Tree construction**: nhận token theo thứ tự, quyết định phần tử nào được tạo, thêm ở đâu, khi nào tự đóng, khi nào bỏ qua hoặc xử lý sai cấu trúc.

```text
"<p>A</p><p>B</p>"
          |
       Tokenizer
          |
          v
StartTag(p), Char(A), EndTag(p),
StartTag(p), Char(B), EndTag(p)
          |
      Tree builder
          |
          v
body
├── p
│   └── "A"
└── p
    └── "B"
```

**Điều cốt lõi:** chỉ biết chuỗi tag mở/đóng là chưa đủ để dự đoán cây DOM. *Tree builder* còn duy trì trạng thái, các phần tử đang mở và các **insertion modes** theo ngữ cảnh, ví dụ đang ở vùng `head`, `body`, `table` hoặc `select`.

### Cùng token, vị trí khác nhau có thể sinh cây khác

```html
<table>
  <tr>
    <td>Ô dữ liệu</td>
  </tr>
</table>
```

Parser HTML thường thêm `tbody` vào DOM dù nguồn không có chuỗi `<tbody>`. Điều này không do CSS hoặc JavaScript “tự tạo”; nó đến từ thuật toán xây dựng cây cho bảng.

## 6. HTML parser sửa lỗi bằng quy tắc, không phải đoán ý tác giả

HTML Standard định nghĩa cả cách xử lý nhiều tình huống **parse error**. Trình duyệt thường tiếp tục dựng DOM theo quy tắc tương thích.

Ví dụ:

```html
<ul>
  <li>Bài 1
  <li>Bài 2
</ul>
```

DOM điển hình tương đương về cấu trúc:

```html
<ul>
  <li>Bài 1</li>
  <li>Bài 2</li>
</ul>
```

Ở đây, việc thiếu `</li>` là **một cách viết có thể được cho phép** trong những điều kiện cụ thể của cú pháp HTML, không phải cứ thấy thẻ đóng bị lược là chắc chắn lỗi. HTML có quy định **optional end tags** cho một số phần tử.

Ngược lại:

```html
<div/>Nội dung
```

Dấu `/` ở cuối start tag của `div` là **parse error** trong HTML; parser tiếp tục và coi nó như thẻ mở bình thường. Đây là trường hợp **có lỗi** nhưng vẫn dựng DOM.

**Đừng nhầm hai loại hiện tượng:**

- Lược thẻ kết thúc **hợp lệ theo quy tắc HTML**.
- Markup **có parse error** và được xử lý bằng thuật toán khôi phục.

Cả hai có thể tạo ra DOM hữu dụng, nhưng không cùng mức độ tuân thủ cú pháp.

## 7. XML ưu tiên tính *well-formed*: cấu trúc phải chính xác

XML yêu cầu tài liệu well-formed. Những quy tắc nổi bật:

- Một tài liệu XML có **một document element** (phần tử gốc).
- Mỗi phần tử có **start tag và end tag khớp**, hoặc **empty-element tag** `<item/>`.
- Các phần tử phải **lồng đúng**, không được cắt chéo thẻ.
- Tên phần tử và thuộc tính **phân biệt hoa/thường**.
- Giá trị thuộc tính **phải đặt trong dấu nháy**.
- Tên thuộc tính không được trùng nhau trên cùng một start tag theo quy tắc XML.
- Ký tự `<` và ký hiệu `&` ở nơi có ý nghĩa đặc biệt phải được escape phù hợp.
- Các tên entity phải được định nghĩa hoặc thuộc nhóm có sẵn của XML.
- Những điều kiện trong XML 1.0 khác (ký tự hợp lệ, comment, processing instruction...) cũng phải được tuân thủ.

Ví dụ XML well-formed:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<lessons>
  <lesson id="html-01">
    <title>Phân tích HTML &amp; XML</title>
    <status>ready</status>
  </lesson>
</lessons>
```

Ví dụ không well-formed:

```xml
<lessons>
  <lesson id="html-01">
    <title>Phân tích HTML</lesson>
  </title>
</lessons>
```

Thẻ `</lesson>` xuất hiện khi `title` vẫn đang mở; việc lồng sai khiến XML parser không thể trả một cây nội dung bình thường theo yêu cầu well-formed.

### Well-formed khác valid theo schema

```xml
<lessons>
  <lesson>Xin chào</lesson>
</lessons>
```

Đoạn trên có thể **well-formed** dù ứng dụng của bạn yêu cầu mỗi `lesson` có thuộc tính `id`. Để kiểm tra yêu cầu như thế, cần **schema hoặc quy tắc nghiệp vụ** riêng. Không hiểu nhầm “XML parse thành công” là “dữ liệu chắc chắn hợp lệ”.

## 8. Bảng đối chiếu nhanh HTML và XML

| Tiêu chí | HTML trong `text/html` | XML / XHTML trong kiểu XML |
| --- | --- | --- |
| Cú pháp phân tích | Thuật toán HTML riêng | XML well-formedness và namespace |
| Lỗi cấu trúc | Có các quy tắc xử lý/khôi phục xác định | Lỗi well-formed có thể làm việc phân tích thất bại |
| Thẻ kết thúc | Có một số thẻ kết thúc tùy chọn | Phải đóng hoặc dùng `/>` |
| `<br>` | Void element hợp lệ | `<br>` một mình chưa hoàn chỉnh nếu không có `</br>` |
| `<div/>` | **Không** tự đóng `div` | Tạo phần tử `div` rỗng |
| Tên phần tử | HTML elements được chuẩn hóa theo ASCII case-insensitive | Tên phân biệt chữ hoa/thường |
| Thuộc tính | Có thể không nháy khi đúng điều kiện; boolean attribute | Giá trị luôn phải có nháy |
| Character reference | Danh sách named references HTML rất rộng | Chỉ một số entity có sẵn; phần khác cần được khai báo |
| Cây bảng | Có thể tự tạo `tbody`, di chuyển node sai chỗ | Không tự tạo `tbody` theo quy tắc HTML |
| Namespace | HTML parser đặt HTML/SVG/MathML vào namespace tương ứng theo ngữ cảnh | Phải dùng namespace declarations thích hợp |
| DOCTYPE | `<!doctype html>` liên quan chế độ render của HTML | DOCTYPE có ý nghĩa DTD/entity trong XML; không chuyển parser |
| CDATA | Không dùng CDATA như XML trong HTML thường | Hỗ trợ CDATA section đúng cú pháp XML |
| API | DOM và HTML serialization | DOM và XML serialization |
| Validation | HTML conformance checker | Well-formedness, thêm DTD/XSD hoặc quy tắc ứng dụng nếu cần |
| Nội dung nhúng | HTML parser xử lý SVG/MathML theo foreign-content rules | Tuân theo cú pháp XML và namespace rõ ràng |

Bảng nói về **chế độ phân tích**, không có nghĩa mọi HTML document đều sai XML hoặc mọi XML document đều phù hợp HTML. Có những chuỗi markup thỏa cả hai tập yêu cầu, nhưng **không nên coi đó là bảo đảm cho mọi đầu vào và mọi ngữ cảnh**.

## 9. Tên tag và thuộc tính: hoa/thường không giống nhau

Trong cú pháp HTML:

```html
<DIV CLASS="box">
  <P>Xin chào</P>
</DIV>
```

HTML parser xử lý những tên phần tử HTML và thuộc tính theo quy tắc chuẩn hóa tên tương ứng. Kết quả trong DOM HTML thường có `localName` là chữ thường, dù `tagName` có thể hiển thị in hoa theo API.

```js
const el = document.querySelector("div");

console.log(el.localName); // "div"
console.log(el.tagName);   // "DIV" với HTML element trong HTML document
```

Với XML:

```xml
<Root>
  <Item key="one"/>
  <item key="two"/>
</Root>
```

`Item` và `item` là hai tên **khác nhau**, và `key` khác `Key`. Không tự chuyển chữ hoa thành chữ thường rồi coi cấu trúc XML giữ nguyên.

### Đừng mở rộng quy tắc hoa/thường sai phạm vi

Câu “HTML không phân biệt hoa thường” là **quá rộng**. Nhiều **giá trị** thuộc tính có ý nghĩa phân biệt hoa/thường theo quy định riêng: ID, đường dẫn, dữ liệu người dùng hoặc phần của API. Ngay cả trong `text/html`, nội dung SVG nhúng còn có quy tắc tên thuộc tính như `viewBox`.

Quy tắc thực hành tốt: viết tên phần tử/thuộc tính HTML bằng **chữ thường** nhất quán; đừng dựa vào việc parser sẽ chuẩn hóa mọi chuỗi dữ liệu.

## 10. Thẻ đóng tùy chọn trong HTML không tồn tại theo cách ấy ở XML

HTML cho phép lược một số thẻ kết thúc trong hoàn cảnh xác định. Ví dụ:

```html
<ul>
  <li>HTML
  <li>CSS
  <li>JavaScript
</ul>
```

HTML parser có thể xây cây như:

```text
ul
├── li: "HTML"
├── li: "CSS"
└── li: "JavaScript"
```

Nhưng nếu đưa nguyên đoạn đó vào XML parser:

```xml
<ul>
  <li>HTML
  <li>CSS
  <li>JavaScript
</ul>
```

XML **không** có quy tắc tự suy ra `</li>` tương tự; các thẻ lồng/đóng không cân xứng làm tài liệu lỗi well-formedness.

### `p` cũng có thể được kết thúc ngầm

```html
<p>Đoạn thứ nhất
<p>Đoạn thứ hai
```

Trong ngữ cảnh HTML body, `<p>` tiếp theo khiến `p` hiện tại kết thúc. Tuy nhiên, **không nên viết mã nguồn theo cách cố tình lược thẻ trong bài hướng dẫn căn bản** khi có thể viết rõ:

```html
<p>Đoạn thứ nhất</p>
<p>Đoạn thứ hai</p>
```

Lợi ích của việc viết tường minh: dễ rà soát, dễ chỉnh sửa, ít nguy cơ khi copy snippet sang môi trường XML/XHTML hoặc khi cấu trúc được tái sử dụng.

## 11. Một phần tử gốc: XML bắt buộc, HTML parser có thể tự tạo cấu trúc

Giả sử chỉ đưa cho `DOMParser` một mảnh HTML:

```js
const parser = new DOMParser();

const doc = parser.parseFromString(
  "<h1>Học HTML</h1><p>Đoạn mở đầu</p>",
  "text/html"
);

console.log(doc.documentElement.localName); // "html"
console.log(doc.body.children.length);       // 2
```

HTML parser có quy tắc tạo `html`, `head` và `body` cho **document** ngay cả khi nguồn không khai báo đủ các thẻ đó.

Với XML:

```js
const xml = parser.parseFromString(
  "<h1>Học HTML</h1><p>Đoạn mở đầu</p>",
  "application/xml"
);
```

Chuỗi có **hai phần tử gốc**, nên không phải XML document well-formed. XML parser không tự thêm phần tử `root` để sửa cấu trúc.

XML hợp lệ về cú pháp phải có wrapper:

```xml
<document>
  <h1>Học HTML</h1>
  <p>Đoạn mở đầu</p>
</document>
```

**Nhưng lưu ý:** phần tử `<document>` trong XML không tự biến nội dung thành một trang HTML có giao diện tương ứng. Muốn là XHTML, tài liệu phải dùng namespace HTML và các quy tắc liên quan.

## 12. Void elements trong HTML và phần tử rỗng trong XML

HTML có tập **void elements** theo định nghĩa chuẩn; những phần tử này không chứa nội dung con theo cú pháp HTML.

Các tên thường gặp:

```text
area, base, br, col, embed, hr, img, input,
link, meta, param, source, track, wbr
```

Ví dụ HTML chuẩn:

```html
<img src="/assets/html.png" alt="Biểu tượng HTML" width="48" height="48">
<br>
<input type="email" name="email">
```

Trong HTML:

- Không viết `</img>`, `</input>` hay `</br>` để “đóng” void element.
- Một dấu `/` tùy chọn có thể xuất hiện ở cuối start tag của void element, nhưng **không phải cơ chế tự đóng tổng quát**.
- Không chèn nội dung text/child vào giữa start/end của void elements.

Trong XML:

```xml
<root>
  <img src="html.png" alt="HTML"/>
  <br/>
  <input type="email"/>
</root>
```

Các phần tử rỗng có thể được biểu diễn bằng `/>` **bất kể tên phần tử**; đó là cú pháp XML, không dựa trên danh sách void HTML.

### Một khác biệt quan trọng

XML cho phép:

```xml
<root>
  <div/>
  <custom-node/>
</root>
```

vì cả hai là empty-element tags. Trong HTML, `<div/>` và `<custom-node/>` **không tự đóng như XML**. Tên custom element cũng không làm quy tắc self-closing HTML biến thành XML.

## 13. Dấu `/>`: trường hợp rất dễ gây lỗi DOM

Hãy so sánh:

```html
<!-- text/html -->
<div id="box"/>Nội dung
<p>Đoạn tiếp</p>
```

HTML parser xử lý `<div id="box"/>` như thẻ mở `div`; dấu `/` trên non-void HTML element không có tác dụng đóng. Trong ngữ cảnh này, DOM có thể tương đương:

```html
<div id="box">
  Nội dung
  <p>Đoạn tiếp</p>
</div>
```

Kết quả làm CSS selector, `closest()`, cấu trúc heading và các vùng landmark chịu ảnh hưởng; **điều bạn nhìn thấy trong Sources chưa chắc là cây DOM bạn mong muốn**.

Trong XML:

```xml
<root>
  <div id="box"/>Nội dung
  <p>Đoạn tiếp</p>
</root>
```

`div` rỗng, còn “Nội dung” và `p` là các node cùng cấp dưới `root`.

### Cách viết không mơ hồ

```html
<!-- HTML text/html -->
<div id="box"></div>
<p>Đoạn tiếp</p>
```

```xml
<!-- XML -->
<root>
  <div id="box"></div>
  <p>Đoạn tiếp</p>
</root>
```

### Trường hợp nguy hiểm: `<script/>`

```html
<!-- Sai trong text/html: script không phải void element -->
<script src="/app.js" />
<p>Chào bạn</p>
```

Dấu `/` không đóng `script` theo quy tắc HTML. Parser có thể tiếp tục đọc nội dung phía sau dưới quy tắc raw-text của `script` cho đến khi gặp `</script>` hoặc EOF, khiến nội dung trang **không trở thành các element mong đợi**.

Luôn viết:

```html
<script src="/app.js"></script>
```

### Bẫy thuộc tính không có nháy và dấu gạch chéo

```html
<!-- Nguy hiểm: dấu / có thể trở thành một phần của src -->
<img src=/assets/logo.svg/>
```

Ở cú pháp này, `/` cuối có thể được coi như ký tự của **giá trị thuộc tính `src`**, làm URL thành `/assets/logo.svg/` thay vì `/assets/logo.svg`.

Hãy viết:

```html
<img src="/assets/logo.svg" alt="Logo">
```

Quy tắc an toàn: **luôn đặt nháy cho giá trị thuộc tính**, ngay cả khi HTML cho phép một số giá trị không có nháy.

## 14. Thuộc tính boolean và thuộc tính không nháy

HTML cho phép biểu diễn một số boolean attributes bằng **sự hiện diện của thuộc tính**, ví dụ:

```html
<input id="agree" type="checkbox" checked>
<input id="email" type="email" required>
<button type="button" disabled>Đang xử lý</button>
```

Trong HTML, `checked="false"` vẫn có thể có nghĩa **checked** vì sự hiện diện của boolean attribute được xét theo quy tắc của từng thuộc tính. Không tự diễn giải chuỗi `"false"` như giá trị boolean false.

XML yêu cầu mọi thuộc tính có **giá trị đặt trong nháy**:

```xml
<root>
  <input checked="checked"/>
</root>
```

Trong XHTML đúng namespace và ngữ nghĩa HTML, thuộc tính boolean còn phải tuân thủ **quy tắc XHTML/HTML áp dụng cho phần tử**, không được suy rằng XML tự chuyển chuỗi `"false"` thành boolean false.

### Giá trị thuộc tính XML phải đặt nháy

```html
<!-- HTML: cú pháp không nháy có thể hợp lệ -->
<input type=text required>
```

```xml
<!-- XML: cú pháp tương ứng là lỗi -->
<input type=text required>
```

Sửa XML:

```xml
<input type="text" required="required"/>
```

### Không cố viết một cú pháp “lai” rồi hy vọng cả hai xử lý như nhau

```html
<input type="text" required="required" />
```

Chuỗi trên có thể được HTML parser chấp nhận với void element, nhưng chỉ khi nằm trong ngữ cảnh XML well-formed có root phù hợp và namespace đúng thì nó mới là một phần của tài liệu XHTML như mong muốn. **Một dòng hợp lệ ở mức ký tự chưa đủ để đảm bảo toàn bộ tài liệu vận hành cùng cách**.

## 15. Character references và ký tự đặc biệt

Hai cú pháp đều sử dụng **character references**, nhưng danh sách named entities không giống nhau.

### Các tên có sẵn ở XML

XML định nghĩa sẵn năm entity:

| Dạng viết | Ký tự đại diện |
| --- | --- |
| `&amp;` | `&` |
| `&lt;` | `<` |
| `&gt;` | `>` |
| `&quot;` | `"` |
| `&apos;` | `'` |

Ví dụ XML:

```xml
<item title="HTML &amp; XML">
  3 &lt; 5 là đúng.
</item>
```

HTML còn có **bộ named character references rất lớn** như `&nbsp;`, `&copy;`, `&euro;`. Điều này không có nghĩa XML tự hiểu tất cả.

```html
<!-- text/html: &nbsp; được HTML tokenizer nhận diện -->
<p>A&nbsp;B</p>
```

```xml
<!-- XML không khai báo nbsp: lỗi entity không xác định -->
<root><p>A&nbsp;B</p></root>
```

Trong XML, nếu thực sự cần ký tự NBSP, có thể dùng ký tự Unicode trực tiếp hoặc character reference số:

```xml
<root><p>A&#160;B</p></root>
```

### Escape `&` và `<` theo ngữ cảnh

```html
<p>Công ty A &amp; B</p>
<p>Điều kiện: x &lt; 10</p>
```

Cách viết trên rõ ràng và tương thích tốt ở cả hai hệ cú pháp trong nội dung văn bản thông thường.

**Đừng giả định mọi dấu ampersand thô trong HTML đều bị xử lý như XML**. HTML tokenizer có quy tắc character reference riêng theo trạng thái và ngữ cảnh. Để giảm lỗi, hãy escape `&` có ý nghĩa văn bản thành `&amp;`.

### Reference số cũng có giới hạn

`&#x1F600;` là ví dụ character reference số cho một code point Unicode. Nhưng cả HTML lẫn XML đều có các quy tắc về ký tự hợp lệ và điều kiện lỗi riêng; không được nghĩ rằng mọi số Unicode bất kỳ đều luôn hợp lệ trong XML.

## 16. Nội dung script/style và CDATA: không trộn quy tắc

Trong `text/html`, nội dung `script` và `style` được tokenizer xử lý bằng những trạng thái đặc biệt; nó **không được phân tích như các thẻ HTML bình thường**.

```html
<script>
  const isSmaller = 2 < 3;
  console.log(isSmaller);
</script>
```

Dấu `<` trong JavaScript không tự biến phần còn lại thành một thẻ `3`. Đây là hệ quả của quy tắc tokenization dành cho nội dung `script`.

Nếu dùng một tài liệu XHTML/XML, cùng chuỗi script có dấu `<` không được escape sẽ **vi phạm cú pháp XML**. Trong XML, có thể cần dùng external script hoặc CDATA phù hợp, tùy loại tài liệu và môi trường.

### CDATA có ý nghĩa thật trong XML

```xml
<root>
  <script><![CDATA[
    const isSmaller = 2 < 3;
  ]]></script>
</root>
```

Ở đây, XML parser xử lý `<![CDATA[ ... ]]>` như một CDATA section, không coi dấu `<` bên trong là bắt đầu tag.

**Nhưng đừng đem mẹo này áp vào mọi vị trí của `text/html`.** Một `<![CDATA[ ... ]]>` đặt bừa trong HTML bình thường **không có ý nghĩa là CDATA XML**. HTML có những quy tắc khác, đặc biệt khi parser chuyển sang xử lý nội dung SVG/MathML.

### `textarea` và `title` lại có cơ chế riêng

`<textarea>` và `<title>` trong HTML dùng trạng thái liên quan đến **RCDATA**: character references được xử lý, còn cách nhận thẻ kết thúc khác với `script`.

Không lấy quy tắc của `script` áp cho `textarea`. Khi tạo markup bằng chuỗi từ dữ liệu không tin cậy, phải escape đúng **theo vị trí**, không đơn giản thay một vài dấu và cho rằng đủ.

## 17. Comments và processing instructions khác nhau

Comment HTML thông thường:

```html
<!-- Phần điều hướng chính -->
<nav aria-label="Chính">
  <a href="/">Trang chủ</a>
</nav>
```

Comment XML cũng dùng dạng `<!-- ... -->`, nhưng các điều kiện well-formedness của XML rất chặt. Ví dụ, chuỗi `--` không được xuất hiện tùy ý bên trong nội dung comment XML.

```xml
<!-- Đúng -->
<root>
  <!-- Chú giải -->
  <item/>
</root>
```

```xml
<!-- Sai: nội dung comment chứa chuỗi hai dấu gạch nối -->
<root><!-- a--b --><item/></root>
```

XML còn có **processing instructions**:

```xml
<?xml-stylesheet type="text/xsl" href="style.xsl"?>
<root><item/></root>
```

Cú pháp `<?...?>` có ý nghĩa theo XML. Trong `text/html`, một chuỗi tương tự **không tự là XML processing instruction**; HTML parser xử lý theo quy tắc token riêng của nó.

**Không viết cả một hệ thống template trên giả định rằng HTML comment/PI sẽ được xử lý y hệt XML.**

## 18. DOCTYPE, quirks mode và XML DTD không phải một

Đối với HTML hiện đại:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Bài học</title>
</head>
<body>
  <main><h1>HTML</h1></main>
</body>
</html>
```

`<!doctype html>` là khai báo DOCTYPE ngắn gọn giúp trình duyệt dùng **no-quirks mode** cho tài liệu HTML thông thường. Nó **không yêu cầu trình duyệt tải một XML DTD** để quyết định cách dựng cây HTML.

Trong XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE lessons [
  <!ELEMENT lessons (lesson*)>
  <!ELEMENT lesson (#PCDATA)>
]>
<lessons>
  <lesson>HTML</lesson>
</lessons>
```

Một DOCTYPE XML có thể chứa hoặc tham chiếu **DTD**, định nghĩa element/entity và quy tắc xác thực. Khả năng xử lý DTD/validation tùy loại XML parser và cấu hình.

### Không đánh đồng quirks với chọn parser

- `text/html`: HTML parser; DOCTYPE có thể ảnh hưởng `document.compatMode` và chế độ tương thích trình bày.
- `application/xhtml+xml`: XML parser; không bật HTML parser chỉ vì viết `<!DOCTYPE html>`.

```js
console.log(document.compatMode);
// Thường "CSS1Compat" trong standards/no-quirks mode.
```

`document.compatMode` **không nói trực tiếp parser nào đang dùng**. Để biết media type tài liệu hiện tại, có thể xem `document.contentType` và HTTP response.

## 19. Encoding: HTML meta và XML declaration phục vụ ngữ cảnh khác nhau

HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tiếng Việt</title>
</head>
<body>
  <p>Khả năng tiếp cận</p>
</body>
</html>
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<root>
  <title>Tiếng Việt</title>
</root>
```

Trong HTTP, `Content-Type` và thông tin charset cũng có thể liên quan đến giải mã theo từng loại tài liệu. XML có quy tắc xác định encoding riêng, gồm BOM và XML declaration tùy trường hợp. **Không chuyển một dòng `<?xml ...?>` vào `text/html` rồi mong nó hoạt động như chỉ thị encoding XML.**

### Không lẫn mã hóa với parser

Dù cả HTML và XML cùng dùng UTF-8, **cùng chuỗi byte sau giải mã vẫn có thể tạo cây khác** vì thuật toán parsing khác nhau.

Cách thiết kế thực tế:

1. Lưu tệp ở UTF-8.
2. Server gửi media type đúng.
3. HTML có `<meta charset="utf-8">` đầu `head`.
4. XML/XHTML dùng khai báo XML/transport metadata phù hợp.
5. Kiểm tra trong DevTools Network và DOM, không chỉ nhìn văn bản hiển thị.

## 20. Bảng: HTML tự tạo `tbody`, XML không làm vậy

Xem nguồn HTML:

```html
<table id="scores">
  <tr>
    <td>A</td>
    <td>10</td>
  </tr>
</table>
```

HTML tree builder thường tạo DOM tương đương:

```text
table#scores
└── tbody   ← được chèn ngầm
    └── tr
        ├── td "A"
        └── td "10"
```

Bạn có thể thấy `tbody` trong **Elements panel** dù không có trong **View Source**.

Trong XML:

```xml
<root>
  <table id="scores">
    <tr><td>A</td><td>10</td></tr>
  </table>
</root>
```

XML parser không tự chèn `tbody` để sửa cấu trúc theo HTML. Cây XML sẽ có `table` với `tr` trực tiếp.

### Ảnh hưởng tới selector và script

```js
const table = document.querySelector("#scores");

// Nếu tài liệu là text/html:
console.log(table.tBodies.length); // Thường 1
console.log(table.querySelector("tbody tr") !== null); // true
```

Nếu bạn lấy DOM từ XML parser và chỉ nhìn `querySelector("tbody tr")`, kết quả có thể không khớp vì **không có `tbody`**. Không viết code DOM dựa trên giả định “nguồn HTML có đúng bao nhiêu node” mà chưa biết parser nào đã dựng cây.

### Bảng HTML nên có ngữ nghĩa rõ

Dù parser có khả năng thêm `tbody`, một bảng dữ liệu chất lượng nên viết:

```html
<table>
  <caption>Kết quả bài kiểm tra</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">A</th>
      <td>10</td>
    </tr>
  </tbody>
</table>
```

Parser thêm `tbody` không tự thêm đúng `caption`, `th` hay `scope` cho bạn. **Khả năng tiếp cận vẫn là trách nhiệm của tác giả.**

## 21. Foster parenting: nội dung sai vị trí trong bảng có thể bị chuyển đi

HTML có những quy tắc tree construction đặc biệt khi nội dung xuất hiện ở vị trí không được phép trong bảng. Một cơ chế thường được nhắc tới là **foster parenting**.

Ví dụ cố tình viết sai:

```html
<div id="wrapper">
  <table id="bad-table">
    Nội dung không thuộc ô
    <tr><td>A</td></tr>
  </table>
</div>
```

Trong `text/html`, đoạn văn bản “Nội dung không thuộc ô” có thể được HTML parser đặt **bên ngoài và trước `table`** theo quy tắc xử lý nội dung sai vị trí của bảng, thay vì giữ nó dưới `table` như tác giả viết trong nguồn.

Sơ đồ ý niệm:

```text
div#wrapper
├── "Nội dung không thuộc ô"
└── table#bad-table
    └── tbody
        └── tr
            └── td "A"
```

### Vì sao phải biết?

Một bộ script tìm văn bản bằng `table.textContent` có thể không nhận được chuỗi tác giả tưởng nằm trong bảng. CSS và thứ tự đọc cũng khác nguồn.

**Sửa đúng:** đặt nội dung mô tả thành `caption` hoặc một `p` bên ngoài bảng tùy ý nghĩa.

```html
<p>Nội dung không thuộc ô: danh sách điểm của lớp.</p>
<table>
  <caption>Điểm thực hành</caption>
  <tbody>
    <tr><td>A</td></tr>
  </tbody>
</table>
```

Đừng dựa vào parser “kéo văn bản ra ngoài bảng” để dựng bố cục cho bạn.

## 22. Định dạng lồng sai và *adoption agency algorithm*

Các thẻ định dạng như `b`, `i`, `em`, `strong` có những tình huống được HTML parser xử lý đặc biệt nếu lồng sai.

Ví dụ cố tình sai:

```html
<p>
  <b>Quan trọng
    <i>Đoạn nhấn mạnh</b>
  vẫn còn chữ nghiêng</i>
</p>
```

Đây là các thẻ **đan chéo**: `b` đóng trước `i` dù `i` được mở bên trong nó.

HTML parser có thuật toán xử lý các phần tử định dạng, bao gồm **adoption agency algorithm**, có thể **sắp xếp/tạo lại những phần tử trong DOM** để ứng xử nhất quán. Kết quả DOM không nhất thiết giữ quan hệ lồng như vẻ ngoài của chuỗi nguồn.

XML parser không có cơ chế chữa thẻ đan chéo đó: nó sẽ báo lỗi well-formedness.

### Viết đúng thay vì dựa vào thuật toán sửa

```html
<p>
  <strong>Quan trọng
    <em>Đoạn nhấn mạnh</em>
  </strong>
  <em>Vẫn còn chữ nhấn mạnh.</em>
</p>
```

Lồng rõ ràng giúp DOM, thứ tự đọc và kiểu trình bày dễ dự đoán.

**Lưu ý:** không cần học thuộc toàn bộ adoption agency algorithm để viết HTML căn bản. Chỉ cần biết **parser có cơ chế sửa riêng**, và việc này không phải “cú pháp XML lỏng lẻo”.

## 23. HTML tích hợp SVG/MathML không biến cả trang thành XML

HTML parser có cơ chế **foreign content** để xử lý SVG và MathML nhúng trực tiếp.

Ví dụ `text/html`:

```html
<main>
  <h1>Vòng tròn minh họa</h1>

  <svg width="100" height="100" viewBox="0 0 100 100"
       role="img" aria-label="Hình tròn minh họa">
    <circle cx="50" cy="50" r="40" fill="royalblue"/>
  </svg>
</main>
```

Trong ngữ cảnh `<svg>`, phần tử `circle` là phần tử **SVG namespace** và `/>` có ý nghĩa self-closing phù hợp với quy tắc foreign content. Điều đó **không làm `<div/>` bên ngoài SVG tự đóng**.

```js
const svg = document.querySelector("svg");
const circle = document.querySelector("circle");

console.log(svg.namespaceURI);
// "http://www.w3.org/2000/svg"

console.log(circle.namespaceURI);
// "http://www.w3.org/2000/svg"
```

Trong XML/XHTML, namespace thường cần được **khai báo rõ ràng**:

```xml
<html xmlns="http://www.w3.org/1999/xhtml">
  <body>
    <svg xmlns="http://www.w3.org/2000/svg"
         width="100" height="100" viewBox="0 0 100 100">
      <circle cx="50" cy="50" r="40"/>
    </svg>
  </body>
</html>
```

Ở đây, `xmlns` thay đổi namespace mặc định của `svg` và hậu duệ tương ứng. XML parser sử dụng namespace declaration, không suy ra namespace SVG chỉ nhờ thấy chuỗi ký tự `<svg>` ở mọi tài liệu.

### Tên thuộc tính SVG cần đúng hoa/thường

SVG có thuộc tính như `viewBox`; đừng suy ra mọi thuộc tính đều có thể viết hoa/thường tùy ý trong XML. HTML parser có quy tắc điều chỉnh một số tên khi xử lý SVG nhúng; XML thì phân biệt chữ hoa/thường theo cách khác.

### MathML tương tự về namespace, khác về nội dung

```html
<math>
  <mrow>
    <mi>x</mi>
    <mo>+</mo>
    <mn>1</mn>
  </mrow>
</math>
```

Phần tử dưới `math` được xử lý theo ngữ cảnh MathML trong HTML parser. Đừng coi mỗi `mi` như một thẻ HTML thông thường chỉ vì nó xuất hiện cùng trang.

## 24. XHTML là HTML viết theo cú pháp XML, không chỉ là “HTML có dấu /”

Một tài liệu XHTML cơ bản có thể viết:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      lang="vi"
      xml:lang="vi">
  <head>
    <meta charset="utf-8"/>
    <title>Bài học XHTML</title>
  </head>
  <body>
    <main>
      <h1>Học XHTML</h1>
      <p>Mọi phần tử được đóng đúng.</p>
      <img src="/assets/html.png" alt="Biểu tượng HTML"/>
    </main>
  </body>
</html>
```

Nếu tài liệu này được phục vụ với `application/xhtml+xml`, nó được xử lý theo cú pháp XML và namespace HTML.

### Điều kiện không được quên

1. Một root element.
2. Đóng mọi phần tử hoặc dùng empty-element syntax khi phù hợp.
3. Thuộc tính luôn có dấu nháy.
4. Ký tự `&`, `<` được escape khi cần.
5. Namespace HTML `http://www.w3.org/1999/xhtml` được khai báo.
6. MIME type XML phù hợp.
7. Nội dung script/style phải tương thích XML.
8. Tệp phải **well-formed** từ đầu đến cuối.

Không phải cứ viết:

```html
<img src="/img.png" />
<br />
```

thì trang `text/html` đã “chuyển sang XHTML”. Khi MIME type vẫn là `text/html`, trình duyệt vẫn dùng HTML parser.

## 25. XML parsing error không giống HTML parse error

Một XML document cố tình lỗi:

```xml
<root>
  <item>Chưa đóng</root>
```

Không well-formed vì `item` chưa được đóng trước `root`.

Khi trình duyệt nhận XML lỗi trực tiếp, nó có thể hiển thị thông báo phân tích không thành công thay vì trang nội dung mong muốn. Khi dùng `DOMParser` với MIME type XML, trình duyệt thường trả một tài liệu chứa thông tin `parsererror`.

```js
const parser = new DOMParser();

const xml = parser.parseFromString(
  "<root><item>Chưa đóng</root>",
  "application/xml"
);

const errors = xml.getElementsByTagName("parsererror");

console.log("Có node báo lỗi:", errors.length > 0);
```

**Cẩn thận khi sản xuất:** cách biểu diễn `parsererror` và namespace của nó **không thống nhất tuyệt đối giữa mọi engine**. Nếu tài liệu đầu vào có thể tự chứa phần tử tên `parsererror` hợp lệ, phép tìm kiếm đơn giản này còn có thể gây nhầm lẫn. Hãy dùng API/chiến lược kiểm tra có khả năng phân biệt lỗi theo môi trường, hoặc parser được thiết kế rõ cho pipeline xác thực của ứng dụng.

### `DOMParser` thường không throw chỉ vì XML không well-formed

Trong trình duyệt, `DOMParser.parseFromString()` với XML thường **trả error document**, thay vì nhất thiết ném exception cho mọi lỗi cú pháp. `TypeError` vẫn có thể xảy ra với **MIME type không được hỗ trợ** hoặc ràng buộc Trusted Types tùy môi trường.

Đừng viết:

```js
// Sai kỳ vọng nếu chỉ chờ throw cho mọi lỗi XML.
try {
  const xml = new DOMParser().parseFromString(
    "<root><x></root>",
    "application/xml"
  );
  console.log("XML đã hợp lệ!");
} catch (error) {
  console.log("XML không hợp lệ");
}
```

Kết quả có thể đã là **tài liệu chứa lỗi**, và nhánh `catch` không chạy.

## 26. So sánh trực tiếp bằng `DOMParser` và hai MIME type

Ví dụ kiểm tra một chuỗi được chọn để **hợp lệ ở XML và parse được ở HTML**, rồi quan sát cây DOM:

```js
const parser = new DOMParser();

const markup =
  '<root><div id="x"/>Chữ sau div</root>';

const asHTML = parser.parseFromString(markup, "text/html");
const asXML = parser.parseFromString(markup, "application/xml");

console.log("HTML contentType:", asHTML.contentType);
console.log("XML contentType:", asXML.contentType);

const htmlDiv = asHTML.querySelector("#x");
const xmlDiv = asXML.querySelector("#x");

console.log("HTML div text:", htmlDiv?.textContent);
console.log("XML div text:", xmlDiv?.textContent);

// HTML div có thể bao chứa "Chữ sau div" vì slash bị bỏ qua.
// XML div là phần tử rỗng; chữ là sibling của nó trong root.
```

Đây là thử nghiệm quan trọng nhất:

- **Cùng chuỗi markup**.
- **Hai MIME type khác nhau**.
- **Hai kiểu DOM khác nhau**.
- Không cần CSS hoặc thư viện để tạo sự khác biệt.

### Một ví dụ nguồn tạo HTML DOM nhưng XML báo lỗi

```js
const source = "<p>Đầu<p>Sau";

const htmlDoc = parser.parseFromString(source, "text/html");
const xmlDoc = parser.parseFromString(source, "application/xml");

console.log(htmlDoc.querySelectorAll("p").length); // Thường 2
console.log(xmlDoc.contentType); // application/xml

// xmlDoc chứa thông tin lỗi XML thay vì cây nội dung bình thường.
```

### Thử nghiệm có thể chạy trực tiếp trong Console

Đoạn code cần chạy trên trình duyệt có `DOMParser`; không gửi dữ liệu ra server. Nếu thử XML lỗi, hãy ghi nhận thông báo lỗi hiển thị theo engine nhưng không dựa vào một thông điệp lỗi cố định để định nghĩa chuẩn.

## 27. HTML fragment parsing khác document parsing

Cách đưa markup vào DOM cũng quan trọng:

```js
const host = document.createElement("div");
host.innerHTML = "<p>A</p><p>B</p>";

console.log(host.children.length); // 2
```

`innerHTML` trên một phần tử trong HTML document sử dụng **fragment parsing** theo **ngữ cảnh của phần tử**; nó không đơn giản chạy cùng một thuật toán như parse một document đầy đủ rồi copy `body`.

Ví dụ:

```js
const table = document.createElement("table");
table.innerHTML = "<tr><td>A</td></tr>";

console.log(table.tBodies.length); // Thường 1
```

Ngữ cảnh `table` có quy tắc khác với ngữ cảnh `div`. Đoạn `<tr>` có thể được tổ chức vào `tbody` khi parser xử lý fragment cho bảng.

### `innerHTML` không phải XML parser

```js
const box = document.createElement("div");

box.innerHTML = "<span/>Nội dung";
console.log(box.innerHTML);
```

Trong HTML `div`, `<span/>` không tự đóng; phần văn bản có thể là nội dung bên trong `span`.

Với một **XML Document**, việc đặt `innerHTML` trên phần tử XML có thể đi theo quy tắc XML fragment/serialization tương ứng. Đừng lấy behavior của `innerHTML` trên HTML element rồi khái quát cho mọi phần tử có cùng tên ở mọi document.

### Thận trọng với `insertAdjacentHTML()` và `Range.createContextualFragment()`

Đây cũng là các API xử lý **chuỗi markup theo ngữ cảnh**. Không coi chúng là “đưa nguyên chuỗi vào DOM mà không phân tích”, cũng không xem chúng là công cụ an toàn hóa dữ liệu đầu vào.

## 28. View Source, Elements và serialization không phải một

Có ba lớp thường bị trộn:

1. **Source HTML** mà server gửi.
2. **DOM hiện tại** sau parser và những thay đổi từ script.
3. **Chuỗi serialization** được tạo lại từ DOM.

Ví dụ nguồn:

```html
<table>
  <tr><td>A</td></tr>
</table>
```

Elements panel có thể hiển thị:

```html
<table>
  <tbody>
    <tr><td>A</td></tr>
  </tbody>
</table>
```

`table.outerHTML` cũng có thể chứa `tbody` được tạo trong DOM, dù source không chứa.

```js
const table = document.querySelector("table");
console.log(table.outerHTML);
```

### `outerHTML` không phải bản sao nguồn đầu vào

Serialization có thể chuẩn hóa cách viết thuộc tính, quote, thẻ kết thúc hoặc cấu trúc. Thêm nữa, JavaScript có thể đã sửa DOM.

Nếu bạn cần **truy hồi đúng chuỗi nguồn nguyên bản**, đừng nghĩ `outerHTML` là một API phục hồi hoàn hảo. Phải lưu nguồn riêng khi nghiệp vụ cần, trong phạm vi bảo mật và dữ liệu cho phép.

### `XMLSerializer` có quy tắc xuất XML

```js
const serializer = new XMLSerializer();

const xml = new DOMParser().parseFromString(
  '<root><item id="a"/></root>',
  "application/xml"
);

console.log(serializer.serializeToString(xml));
```

Kết quả là markup theo XML serialization. Tránh nhầm XML serialization với HTML serialization của `innerHTML`/`outerHTML`: cùng cây có thể cho chuỗi khác nhau, nhất là quanh **void/non-void và namespace**.

Đừng dùng `XMLSerializer` như một “bộ chuyển HTML sang XHTML đúng nghiệp vụ” tự động; còn phải xét namespace, tính hợp lệ của cấu trúc và các quy tắc ứng dụng.

## 29. Parsing và tải tài nguyên: HTML có thể tạo DOM dần

HTML parser không phải lúc nào đợi nhận xong toàn bộ response mới bắt đầu tạo nội dung.

Với tài liệu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML</title>
  <link rel="stylesheet" href="/style.css">
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Học HTML parser</h1>
    <p>Nội dung chính đã có trong HTML.</p>
    <a href="/bai-hoc">Đi tới bài học</a>
  </main>
</body>
</html>
```

Nhiều trường hợp, trình duyệt có thể dựng DOM theo dòng dữ liệu nhận, tải CSS/JS theo lịch trình riêng và kết xuất khi điều kiện thích hợp. `defer` trên external classic script giúp **không chặn HTML parser theo cách script đồng bộ thông thường**, đồng thời script sẽ chạy sau khi tài liệu được phân tích xong (trước `DOMContentLoaded`, theo quy tắc tương ứng).

### Script đồng bộ có thể ảnh hưởng lúc phân tích

```html
<script src="/legacy.js"></script>
<p>Nội dung sau script</p>
```

Một external classic script không có `async`/`defer` thường có thể **chặn việc phân tích** trong lúc tải/thực thi ở vị trí tương ứng. Đừng cho rằng toàn bộ DOM đã có khi script đặt trong `head` bắt đầu chạy.

### Nền tảng tăng cường dần

- `a href` vẫn có thể điều hướng dù JavaScript không chạy.
- `form action` với `method` và `name` có thể gửi dữ liệu theo hành vi gốc nếu endpoint được triển khai.
- `label`, `nav`, `main`, `h1` được đưa vào cấu trúc ngữ nghĩa ngay từ HTML.
- `img alt` cung cấp phương án thông tin khi ảnh không tải được.
- CSS dùng để trình bày, không nên là nguồn duy nhất xác định cấu trúc.
- Không dùng script để “vá” một DOM sai lồng thẻ nếu có thể sửa HTML nguồn.

Dùng HTML parser đúng cách giúp trang hữu dụng khi tài nguyên khác tải chậm, nhưng **không có nghĩa mọi nội dung trở nên dễ tiếp cận chỉ vì parser chấp nhận markup**.

## 30. Parser khác nhau ảnh hưởng ngữ nghĩa và accessibility như thế nào?

Cây khả năng tiếp cận được trình duyệt suy ra từ **DOM, vai trò HTML, trạng thái hiển thị, ARIA và những dữ kiện khác**. Nếu parser tạo cây DOM khác ý tác giả, quan hệ ngữ nghĩa có thể thay đổi.

### Ví dụ phần tử bị lồng sai

```html
<!-- Cố tình sai: div không tự đóng trong text/html -->
<main>
  <div class="note"/>
  <h1>Tiêu đề bài học</h1>
  <p>Nội dung chính.</p>
</main>
```

Nếu tác giả tưởng `div` chỉ là phần tử rỗng và `h1` là sibling, DOM có thể khác: `h1` và `p` bị đặt **trong `div.note`**.

Điều này có thể ảnh hưởng CSS, cách lấy phần tử bằng JavaScript và cách người dùng hiểu cấu trúc nội dung. Không nhất thiết làm mất role heading của `h1`, nhưng **có thể làm thay đổi quan hệ nhóm hoặc vùng** trong một giao diện phức tạp.

Sửa:

```html
<main>
  <div class="note"></div>
  <h1>Tiêu đề bài học</h1>
  <p>Nội dung chính.</p>
</main>
```

### Ví dụ bảng dữ liệu

```html
<table>
  <caption>Kết quả</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>10</td>
    </tr>
  </tbody>
</table>
```

Parser không thể tự suy ra **caption**, **heading scope** hoặc **alt text** cho dữ liệu. Hãy dùng phần tử đúng ngữ nghĩa từ đầu.

### Lỗi HTML có thể tạo “bề ngoài ổn” nhưng a11y kém

Một trang có thể trông tạm ổn, nhưng chứa:

- Link không có `href`.
- Nút giả bằng `div`.
- Ô nhập không có `label`.
- Heading dùng theo kích thước CSS, không theo cấp nội dung.
- Bảng chỉ dùng `td` và thiếu tiêu đề.
- Script sửa DOM chậm khiến nội dung chính không xuất hiện khi JS lỗi.

Đây không nhất thiết là **parse errors**, nhưng vẫn là vấn đề **ngữ nghĩa và khả năng tiếp cận**. Không được coi “không thấy parsererror” là tiêu chuẩn chất lượng.

## 31. An toàn: HTML parser không phải bộ lọc XSS, XML cũng không mặc nhiên an toàn

Một lỗi có thể gây nguy hiểm khi ứng dụng dùng API phân tích chuỗi markup từ người dùng.

```js
const markup = userInput; // Dữ liệu không tin cậy.

// Không an toàn chỉ vì browser có thể parse markup.
container.innerHTML = markup;
```

Dữ liệu HTML không tin cậy có thể chứa các thành phần/thuộc tính nguy hiểm. **Việc sửa cấu trúc của HTML parser không phải kiểm tra an toàn**.

### `DOMParser` không tự làm markup an toàn để đưa vào trang

```js
const parser = new DOMParser();
const isolated = parser.parseFromString(
  someUntrustedMarkup,
  "text/html"
);
```

Document được tạo **tách khỏi trang chính** và các script của tài liệu HTML đó bị đánh dấu không thực thi khi đang parse. Nhưng **chuyển nội dung không tin cậy vào DOM sống** có thể tạo rủi ro XSS; một số tài nguyên còn có thể bị yêu cầu tải trong tài liệu được parse.

Khi cần chấp nhận rich HTML của người dùng:

- Ưu tiên API **sanitization** tin cậy và chính sách cho phép phần tử/thuộc tính rõ ràng.
- Xem xét Trusted Types/CSP khi môi trường hỗ trợ.
- Không dùng regex đơn giản để xóa chuỗi `<script>` rồi coi kết quả an toàn.
- Hiểu các **namespace** và cơ chế parser repair khi áp dụng chính sách.
- Nếu chỉ cần hiển thị văn bản, dùng `textContent` thay vì `innerHTML`.

```js
const output = document.querySelector("#safe-output");
output.textContent = userInput;
```

### XML có rủi ro của XML theo môi trường

Ở các parser XML phía máy chủ, việc cho phép **DTD/external entities** không kiểm soát có thể tạo rủi ro như đọc tài nguyên ngoài hoặc các biến thể tấn công **XXE**. Cấu hình an toàn phụ thuộc thư viện và runtime: không khẳng định trình duyệt DOMParser luôn xử lý external entity giống parser phía server.

**Kết luận:** đừng chọn HTML hay XML parser dựa trên suy nghĩ “parser X tự làm dữ liệu sạch”. An toàn cần một lớp kiểm soát riêng theo bối cảnh sử dụng.

## 32. Khi nào dùng HTML parser, khi nào dùng XML parser?

Một bảng quyết định:

| Công việc | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Hiển thị trang web HTML5 thông thường | `text/html` | Cú pháp HTML và quy tắc trình duyệt chuẩn |
| Đọc HTML từ trang hoặc fragment | HTML parser/HTML fragment parser | Hiểu quy tắc void, optional tags, bảng |
| Phân tích XHTML thực sự | XML parser với `application/xhtml+xml` | Cú pháp XML và namespace HTML |
| Đọc tài liệu XML dữ liệu | XML parser | Cấu trúc XML well-formed và namespace |
| Đọc tệp SVG độc lập | XML parser với `image/svg+xml` | SVG document theo XML |
| Nhúng SVG/MathML trực tiếp trong HTML | HTML parser có foreign-content rules | Trình duyệt xử lý nội dung nhúng đúng ngữ cảnh |
| Trích xuất nội dung từ HTML người dùng nhập | HTML parser + quy trình an toàn hóa phù hợp | XML parser không phải cách đọc HTML không well-formed |
| Kiểm tra HTML có đúng chuẩn không | HTML conformance checker | Parser hiển thị được không đồng nghĩa HTML đúng |
| Kiểm tra XML có đúng schema không | XML parser + schema validator phù hợp | Well-formed chưa đủ |
| Chuyển HTML thành XML | Công cụ chuyển đổi có hiểu cả hai cú pháp | Không chỉ thay `>` thành `/>` |
| Hiển thị chuỗi văn bản người dùng | `textContent`/escaping | Không cần parse markup |

### Quy trình chọn hợp lý

```text
Dữ liệu đầu vào là gì?
      |
      +-- Trang HTML / HTML fragment
      |       |
      |       v
      |   HTML parser, xác minh DOM
      |
      +-- XML / XHTML được định nghĩa rõ
      |       |
      |       v
      |   XML parser, kiểm tra well-formed + schema nếu cần
      |
      +-- Văn bản thuần từ người dùng
              |
              v
          Không parse markup;
          hiển thị bằng textContent/escaping
```

**Không dùng extension của tệp hoặc vài ký tự `<tag>` làm tiêu chí duy nhất để đoán parser.** Hãy dựa vào hợp đồng dữ liệu, media type và yêu cầu nghiệp vụ.

## 33. Hai tài liệu hoàn chỉnh: HTML và XHTML cho cùng một nội dung

### Bản HTML gửi dưới `text/html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhật ký học HTML</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <header>
    <h1>Nhật ký học HTML</h1>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/bai-hoc">Bài học</a>
  </nav>

  <main>
    <h2>Bài mới</h2>
    <p>Tìm hiểu HTML parser và XML parser.</p>

    <form action="/tim-kiem" method="get">
      <label for="q">Từ khóa</label>
      <input id="q" name="q" type="search" required>
      <button type="submit">Tìm</button>
    </form>

    <table>
      <caption>Tiến độ</caption>
      <thead>
        <tr>
          <th scope="col">Chủ đề</th>
          <th scope="col">Trạng thái</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Phân tích HTML</th>
          <td>Đang học</td>
        </tr>
      </tbody>
    </table>
  </main>
</body>
</html>
```

Bản HTML có:

- DOCTYPE HTML ngắn.
- `meta charset` và `lang`.
- Liên kết/nút/form với ngữ nghĩa.
- `input`/`link` theo cú pháp void của HTML (không cần `/>`).
- `table` có cấu trúc tường minh, không dựa vào parser tự thêm `tbody`.
- Nội dung chính có ngay trong nguồn; nếu JS bị tắt, trang vẫn đọc được và form GET có thể gửi tới endpoint nếu server triển khai.

### Bản XHTML gửi dưới `application/xhtml+xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      lang="vi"
      xml:lang="vi">
  <head>
    <title>Nhật ký học HTML</title>
    <meta charset="utf-8"/>
    <link rel="stylesheet" href="/style.css"/>
  </head>
  <body>
    <header>
      <h1>Nhật ký học HTML</h1>
    </header>

    <nav aria-label="Điều hướng chính">
      <a href="/bai-hoc">Bài học</a>
    </nav>

    <main>
      <h2>Bài mới</h2>
      <p>Tìm hiểu HTML parser và XML parser.</p>

      <form action="/tim-kiem" method="get">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search" required="required"/>
        <button type="submit">Tìm</button>
      </form>

      <table>
        <caption>Tiến độ</caption>
        <thead>
          <tr>
            <th scope="col">Chủ đề</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Phân tích HTML</th>
            <td>Đang học</td>
          </tr>
        </tbody>
      </table>
    </main>
  </body>
</html>
```

**Chú ý:**

- XHTML có XML declaration và namespace HTML.
- Void-like elements được viết theo empty-element syntax.
- Boolean attribute `required` được viết có giá trị hợp lệ.
- Tất cả thẻ đều đóng theo XML.
- Server phải gửi đúng XML media type.
- Không đưa HTML không well-formed vào XHTML rồi trông chờ parser sửa lỗi.

Các đường dẫn `/style.css`, `/bai-hoc` và `/tim-kiem` chỉ để minh họa. Nội dung HTML có khả năng tiếp cận hơn khi sử dụng đúng heading, nav, label và table; việc chọn XHTML **không tự làm trang dễ tiếp cận hơn**.

## 34. Những lỗi thường gặp và cách sửa

### Lỗi 1: Coi HTML là XML có chế độ “lỏng”

HTML có tokenizer/tree builder và quy tắc parse error **riêng**, không phải XML parser được phép bỏ qua lỗi.

**Sửa:** đọc HTML Standard khi xử lý `text/html`; đọc XML spec khi xử lý cú pháp XML.

### Lỗi 2: Tưởng `<div/>` đóng `div`

```html
<div/>Text
```

**Sửa trong HTML:**

```html
<div></div>Text
```

### Lỗi 3: Tưởng `<script/>` an toàn trong HTML

```html
<script src="/app.js"/>
<main>Nội dung</main>
```

**Sửa:** `<script src="/app.js"></script>` để bảo đảm vùng phía sau không bị parser tiêu thụ sai.

### Lỗi 4: Cho XML parser đọc HTML thiếu thẻ đóng

```html
<p>A<p>B
```

XML parser không tự suy ra hai `</p>`. **Sửa:** dùng HTML parser nếu đầu vào là HTML; hoặc tạo XML well-formed nếu hợp đồng đầu vào là XML.

### Lỗi 5: Dùng cú pháp thuộc tính HTML trong XML

```html
<input required>
```

XML yêu cầu giá trị có nháy. **Sửa:** `<input required="required"/>` trong ngữ cảnh XHTML thích hợp.

### Lỗi 6: Dùng `&nbsp;` trong XML mà không khai báo

```xml
<root>A&nbsp;B</root>
```

**Sửa:** dùng Unicode NBSP trực tiếp hoặc `&#160;`, hoặc entity được khai báo hợp lệ khi cần.

### Lỗi 7: Bỏ qua namespace trong XHTML

```xml
<html><body><p>Văn bản</p></body></html>
```

XML trên có thể well-formed, nhưng các phần tử **không nằm trong namespace HTML**. **Sửa:** khai báo `xmlns="http://www.w3.org/1999/xhtml"`.

### Lỗi 8: Coi `xmlns` trên `text/html` là công tắc chuyển parser

```html
<html xmlns="http://www.w3.org/1999/xhtml">
```

HTML parser vẫn xử lý theo `text/html`. `xmlns` không làm toàn bộ trang trở thành XML.

### Lỗi 9: Dùng regex để tự “sửa HTML” thành XML

Một biểu thức thay thế để đóng các tag thường không xử lý được void elements, raw text, thẻ lồng, comment, entity, SVG, table và các trạng thái tokenizer. **Sửa:** dùng công cụ phân tích/chuyển đổi hiểu cú pháp đích, xác minh cây và dữ liệu.

### Lỗi 10: Dùng `outerHTML` làm bản sao tuyệt đối của source

DOM có thể đã thêm `tbody` hoặc sửa lồng. **Sửa:** nếu cần source nguyên bản, lưu/đọc source riêng; nếu cần cấu trúc hiện tại, dùng DOM/serialization.

### Lỗi 11: Coi không có lỗi XML là hợp lệ theo nghiệp vụ

Một XML well-formed có thể thiếu trường ID, sai mã đơn vị hoặc chứa dữ liệu không được phép. **Sửa:** thêm schema validation và kiểm tra nghiệp vụ thích hợp.

### Lỗi 12: Nghĩ parse HTML không có exception là an toàn XSS

**Sửa:** escape text; với rich HTML từ nguồn không tin cậy, dùng sanitizer và chính sách phù hợp, không dựa vào parser repair.

### Lỗi 13: Định nghĩa media type sai trên server

File viết như XHTML nhưng trả `text/html` khiến trình duyệt **xử lý bằng HTML parser**. **Sửa:** cấu hình `Content-Type` phù hợp, thử Network/response thực tế.

### Lỗi 14: Chỉ nhìn giao diện mà không kiểm tra DOM

Trang có thể vẫn hiển thị nhưng `main`/`nav`/`form` lồng sai, hoặc script không tìm thấy node theo selector dự kiến. **Sửa:** đối chiếu View Source, Elements, DOM và Accessibility panel.

### Lỗi 15: Tưởng SVG nhúng làm các tag còn lại hoạt động như XML

`<circle/>` trong SVG có quy tắc foreign content, nhưng `<div/>` bên ngoài **không tự đóng**. **Sửa:** hiểu namespace và ngữ cảnh của parser.

### Lỗi 16: Cố bắt toàn bộ HTML5 phải well-formed XML

Một số cú pháp hợp lệ của HTML, như thẻ kết thúc tùy chọn hoặc boolean attributes, **không trực tiếp well-formed XML**. **Sửa:** chọn mục tiêu cú pháp rõ ràng, không thêm các ràng buộc XML nếu ứng dụng chỉ tạo `text/html`.

### Lỗi 17: Tin rằng DOMParser XML luôn throw

`DOMParser` trên trình duyệt thường trả tài liệu lỗi có `parsererror`. **Sửa:** kiểm tra kết quả theo API và môi trường, không chỉ dựa vào `catch`.

### Lỗi 18: Cho rằng HTML parser “sửa” luôn ngữ nghĩa

Parser không tự thêm label cho input, alt cho ảnh hoặc th cho bảng. **Sửa:** viết semantic HTML ngay từ nguồn và kiểm thử khả năng tiếp cận.

## 35. Bài thực hành: hai parser, một chuỗi nguồn

**Bối cảnh:** một nền tảng học tập cần hiển thị bài HTML trong trình duyệt và nhận thêm dữ liệu XML từ hệ thống khác. Một lập trình viên dùng chung “bộ đọc markup” cho cả hai, dẫn đến DOM không như mong đợi.

Cho các chuỗi mẫu:

**Mẫu A — Thẻ không tự đóng trong HTML:**

```html
<div id="box"/>Nội dung
<p>Đoạn sau</p>
```

**Mẫu B — Bảng thiếu `tbody` trong nguồn:**

```html
<table id="points">
  <tr><td>10</td></tr>
</table>
```

**Mẫu C — HTML có thẻ `li` lược đóng:**

```html
<ul>
  <li>HTML
  <li>XML
</ul>
```

**Mẫu D — XML có entity không định nghĩa:**

```xml
<root>
  <title>HTML&nbsp;và XML</title>
</root>
```

**Mẫu E — XHTML tối giản sai namespace:**

```xml
<html>
  <body><p>Xin chào</p></body>
</html>
```

### Yêu cầu

1. Với A: dự đoán DOM khi parse `text/html`. Sau đó bọc A trong `<root> ... </root>` và dự đoán cấu trúc khi parse `application/xml`.
2. Với B: khi dùng HTML parser, phần tử nào có thể được sinh thêm trong DOM? XML parser có tự làm vậy không?
3. Với C: HTML parser tạo bao nhiêu `li`? XML parser có nhận nguyên văn chuỗi là well-formed không?
4. Với D: giải thích vì sao XML parser báo lỗi; sửa bằng một character reference hợp lệ.
5. Với E: tài liệu có well-formed XML không? Vì sao chưa phải XHTML đúng namespace?
6. Viết đoạn JavaScript dùng `DOMParser` để thử A và C ở hai MIME type.
7. Giải thích tại sao một parser nhận được markup **không chứng minh** trang đúng ngữ nghĩa hoặc an toàn XSS.
8. Viết một form HTML đơn giản có label, input, nút submit và không phụ thuộc JS, rồi nêu quy tắc viết tương ứng nếu chuyển sang XHTML.
9. Nêu ít nhất ba bước kiểm tra trong DevTools để phân biệt source với DOM.
10. Viết hai lý do không thể dùng `outerHTML` làm bản sao tuyệt đối của source.
11. Nếu server trả một tài liệu XHTML dưới `text/html`, parser nào sẽ xử lý và vì sao?
12. Nêu một tình huống XML well-formed nhưng **không hợp lệ nghiệp vụ**.

<details>
<summary>Đáp án và giải thích để tự đối chiếu</summary>

### Câu 1 — Mẫu A

Khi parse `text/html`:

```text
body
└── div#box
    ├── "Nội dung"
    └── p "Đoạn sau"
```

Dấu `/` không đóng `div`. Trong XML, với wrapper:

```xml
<root>
  <div id="box"/>Nội dung
  <p>Đoạn sau</p>
</root>
```

`div` là phần tử rỗng, còn văn bản và `p` là các node tiếp theo dưới `root`.

### Câu 2 — Mẫu B

HTML parser thường chèn `tbody` quanh `tr`. XML parser giữ `tr` trực tiếp dưới `table` vì không áp dụng thuật toán table tree construction của HTML.

### Câu 3 — Mẫu C

HTML parser tạo **hai `li` cùng cấp**. XML parser thấy thẻ `li` không được đóng cân xứng trước `</ul>`; tài liệu không well-formed.

### Câu 4 — Mẫu D

`&nbsp;` là HTML named character reference, không thuộc năm entity XML có sẵn. Sửa:

```xml
<root>
  <title>HTML&#160;và XML</title>
</root>
```

### Câu 5 — Mẫu E

`<html><body><p>...` có thể **well-formed XML** vì thẻ lồng và đóng đúng, nhưng các phần tử không có namespace XHTML. Cần đặt `xmlns="http://www.w3.org/1999/xhtml"` trên `html` và gửi với MIME type XML phù hợp.

### Câu 6 — Thử bằng JavaScript

```js
const parser = new DOMParser();

const a =
  '<div id="box"/>Nội dung<p>Đoạn sau</p>';
const aHTML = parser.parseFromString(a, "text/html");
const aXML = parser.parseFromString(
  "<root>" + a + "</root>",
  "application/xml"
);

console.log(aHTML.querySelector("#box")?.textContent);
console.log(aXML.querySelector("#box")?.textContent);
// HTML: có thể chứa "Nội dungĐoạn sau"
// XML: chuỗi rỗng.

const c = "<ul><li>HTML<li>XML</ul>";
const cHTML = parser.parseFromString(c, "text/html");
const cXML = parser.parseFromString(c, "application/xml");

console.log(cHTML.querySelectorAll("li").length); // 2
// cXML: XML lỗi; quan sát parsererror theo engine.
```

### Câu 7 — Chất lượng và XSS

Parser HTML vẫn có thể tạo DOM từ cấu trúc không tuân thủ chuẩn; nó không thêm nhãn a11y theo ý tác giả, không chứng minh dữ liệu đúng nghiệp vụ và không loại tự động markup nguy hiểm. XML well-formed cũng không tự bảo vệ khỏi đầu vào độc hại.

### Câu 8 — Form HTML gốc

```html
<form action="/bai-tap/tim" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>
  <button type="submit">Tìm</button>
</form>
```

Nếu chuyển thành XHTML, tài liệu còn cần root/namespace/XML MIME và các phần tử rỗng/boolean attributes phải hợp cú pháp XML:

```xml
<form action="/bai-tap/tim" method="get"
      xmlns="http://www.w3.org/1999/xhtml">
  <label for="q">Từ khóa</label>
  <input id="q" name="q"
         type="search" required="required"/>
  <button type="submit">Tìm</button>
</form>
```

Đây chỉ là **đoạn element**; để thành XHTML document hoàn chỉnh, cần cấu trúc tài liệu có root và các phần bắt buộc đúng. Endpoint `/bai-tap/tim` vẫn phải được máy chủ triển khai.

### Câu 9 — DevTools

1. Mở **View Source** và ghi cấu trúc gốc.
2. Mở **Elements** và kiểm tra DOM sau parsing; nhìn `tbody`, vị trí `div`/`p`.
3. Dùng Console với `children`, `parentElement`, `outerHTML` hoặc `querySelectorAll`.
4. Kiểm tra **Network → Response Headers** để xác nhận `Content-Type`.
5. Nếu cần, kiểm tra Accessibility panel để xem cấu trúc parser tạo có tương ứng ngữ nghĩa mong muốn không.

### Câu 10 — `outerHTML`

Parser có thể đã **chèn node** như `tbody` hoặc **đổi cấu trúc lồng thẻ**. Script cũng có thể sửa DOM sau khi tải, và serialization có thể chuẩn hóa cách viết markup.

### Câu 11 — MIME type

`text/html` khiến trình duyệt dùng **HTML parser** dù tác giả viết nhiều dấu `/>` như XHTML. Namespace declaration trong chuỗi nguồn không tự đổi parser.

### Câu 12 — Validity

`<user><age>abc</age></user>` có thể XML well-formed nhưng sai quy tắc ứng dụng nếu `age` bắt buộc là số. Tương tự, mã học viên trống có thể không được hệ thống cho phép.

</details>

## 36. Danh sách kiểm tra khi thiết kế và kiểm thử parser

- [ ] Đã xác định đầu vào là HTML, XHTML, XML hay văn bản thuần?
- [ ] Server gửi **`Content-Type` chính xác**, không chỉ dựa vào extension?
- [ ] Với HTML, đã dùng cú pháp và conformance rules của `text/html`?
- [ ] Với XML/XHTML, toàn bộ tài liệu **well-formed**?
- [ ] Đã phân biệt parser với validator và sanitizer?
- [ ] Không gọi HTML parser là XML parser “dễ dãi”?
- [ ] Không dùng `<div/>`, `<script/>` hoặc `<span/>` như self-closing HTML?
- [ ] Void elements được viết đúng; không dùng end tag sai cho `img`/`input`?
- [ ] Giá trị thuộc tính được đặt nháy rõ ràng?
- [ ] Boolean attributes không dùng `"false"` như cách tắt trạng thái?
- [ ] Character references được escape đúng ở từng ngữ cảnh?
- [ ] Không giả định `&nbsp;` có sẵn trong XML?
- [ ] Đã hiểu thẻ kết thúc tùy chọn và trường hợp parser tự đóng `p`/`li`?
- [ ] Bảng có `thead`/`tbody` tường minh khi thích hợp?
- [ ] Nội dung văn bản không bị đặt sai chỗ trong bảng, tránh foster parenting?
- [ ] Thẻ định dạng `b`/`i`/`em`/`strong` được lồng đúng?
- [ ] Với SVG/MathML, namespace và tên thuộc tính đã được kiểm tra?
- [ ] XHTML có namespace HTML và MIME type XML phù hợp?
- [ ] Không dùng `<![CDATA[...]]>` như mẹo XML trong HTML thường?
- [ ] DOCTYPE và encoding được khai báo phù hợp loại tài liệu?
- [ ] Không nhầm `<!doctype html>` với XML DTD?
- [ ] Đã so sánh **View Source** với **Elements/DOM** ở những vùng có nguy cơ?
- [ ] Với `DOMParser` XML, đã kiểm tra lỗi mà không chỉ trông chờ exception?
- [ ] Với `innerHTML`, đã xét đúng ngữ cảnh fragment parsing?
- [ ] Không dùng `outerHTML` làm bản sao byte-for-byte của nguồn?
- [ ] Đã kiểm thử CSS/JS/đường dẫn khi tài nguyên tải chậm hoặc lỗi?
- [ ] Nội dung chính có semantic HTML và truy cập được khi không có JS?
- [ ] Không cho rằng parser tự tạo label, heading đúng cấp hay table headers?
- [ ] HTML không tin cậy được escape/sanitize theo mục đích trước khi đưa vào DOM sống?
- [ ] XML server parser được cấu hình kiểm soát DTD/external entity khi cần?
- [ ] Đã kiểm tra parser và validator trên các môi trường mục tiêu?

## 37. Ghi nhớ

- **`text/html` dùng HTML parser** với tokenization và tree construction riêng; các lỗi/cách lược thẻ được xử lý bằng thuật toán chuẩn, không phải XML parser bỏ qua lỗi.
- **XML parser yêu cầu well-formedness**: root rõ, thẻ lồng đúng, tên đúng hoa/thường, thuộc tính có nháy và ký tự/entity hợp lệ.
- **MIME type quyết định cách đọc tài liệu**: `application/xhtml+xml` không được xử lý như `text/html` chỉ vì cả hai có thẻ `html`.
- **`<div/>` và `<script/>` không tự đóng trong HTML**; `/>` chỉ có ý nghĩa đóng khi đúng ngữ cảnh void/foreign content và trong XML.
- HTML có thể **tự chèn `tbody`, tự đóng `p`/`li` theo quy tắc và di chuyển nội dung sai vị trí trong bảng**. Vì thế, source và DOM có thể khác.
- **XML không có bộ quy tắc sửa lỗi HTML**; một document well-formed cũng chưa chắc hợp lệ theo schema/logic ứng dụng.
- **Character references, CDATA, comment, namespace và DOCTYPE** không được trộn giả định giữa hai cú pháp.
- `DOMParser(..., "text/html")` và `DOMParser(..., "application/xml")` có thể xử lý cùng một chuỗi thành kết quả khác. `innerHTML` trên HTML dùng fragment parsing theo ngữ cảnh.
- **Parser không tự làm markup an toàn**, không tự thêm đầy đủ ngữ nghĩa hoặc khả năng tiếp cận. Kiểm thử DOM, a11y, hành vi bàn phím và xử lý dữ liệu đầu vào riêng.
- **Viết semantic HTML rõ ràng** với thẻ đóng hợp lý, nhãn form, heading, bảng dữ liệu và đường tương tác gốc giúp trang bền vững khi mạng, CSS hoặc JavaScript gặp lỗi.

**Tài liệu tham khảo:**

- [WHATWG HTML Living Standard – Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenizer, tree construction, insertion modes, parse errors, foster parenting và foreign content.
- [WHATWG HTML Living Standard – The XML syntax](https://html.spec.whatwg.org/multipage/xhtml.html): cách biểu diễn tài liệu HTML bằng XML syntax và namespace.
- [WHATWG HTML Living Standard – DOM parsing and serialization](https://html.spec.whatwg.org/multipage/dynamic-markup-insertion.html): `DOMParser`, fragment parsing và serialization.
- [WHATWG – HTML vs XHTML FAQ](https://github.com/whatwg/html/blob/main/FAQ.md): MIME type, namespace và lý do không xem HTML như XML.
- [W3C – XML 1.0 (Fifth Edition)](https://www.w3.org/TR/xml/): well-formedness, case, entity, thuộc tính và empty-element syntax.
- [W3C – Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/): namespace declarations và tên đủ điều kiện.
- [MDN – DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString): lựa chọn MIME type, XML parsererror và lưu ý an toàn.
- [MDN – Void element](https://developer.mozilla.org/en-US/docs/Glossary/Void_element): danh sách void và khác biệt của dấu `/`.
- [MDN – HTML: A good basis for accessibility](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML): HTML ngữ nghĩa là nền tảng trợ năng.
