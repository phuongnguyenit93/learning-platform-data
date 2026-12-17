# Phân biệt HTML và XHTML qua MIME type, namespace và cách xử lý lỗi XML

Một tệp chứa `<html>`, `<head>` và `<body>` có thể được trình duyệt phân tích theo **quy tắc HTML** hoặc **quy tắc XML**, tùy cách máy chủ gửi tài liệu. Hai cách phân tích có thể tạo DOM khác nhau hoặc cho kết quả hoàn toàn khác nhau khi mã đánh dấu có lỗi. Vì vậy, chỉ nhìn phần mở rộng `.html`/`.xhtml`, thẻ `<!doctype html>` hay dấu `/>` không đủ để xác định tài liệu đang được xử lý như HTML hay XHTML.

Trong mô-đun **WEB_HTML**, chương **Tương thích HTML** đặt vấn đề này trong bối cảnh viết trang đúng ngữ nghĩa, dễ tiếp cận và đủ bền vững khi tài nguyên tải chậm hoặc lỗi. Bài học tập trung vào ba yếu tố gắn với nhau: **MIME type chọn bộ phân tích**, **namespace xác định phần tử thuộc từ vựng nào**, và **XML yêu cầu tài liệu hợp khuôn dạng (well-formed) nghiêm ngặt hơn HTML**.

Sau bài này, người học có thể xem `Content-Type` để dự đoán bộ phân tích, nhận biết namespace của phần tử DOM, chỉ ra lỗi XML có thể làm cả tài liệu không được hiển thị và sửa một mẫu HTML thành XHTML hợp lệ khi thực sự cần.

## 1. HTML và XHTML giống nhau ở đâu, khác nhau ở đâu?

**HTML** là ngôn ngữ đánh dấu tạo cấu trúc cho tài liệu web. Khi được phục vụ dưới MIME type `text/html`, trình duyệt dùng **HTML parser**. Bộ phân tích này có những quy tắc chuyên biệt để xử lý cách viết quen thuộc của HTML và khôi phục từ nhiều lỗi cú pháp, nhằm tạo ra DOM.

**XHTML** là cách biểu diễn từ vựng HTML bằng **cú pháp XML**. Khi được phục vụ dưới MIME type `application/xhtml+xml`, trình duyệt dùng **XML parser**: tài liệu phải tuân theo quy tắc XML và các phần tử HTML cần được đặt trong **HTML namespace**. Cấu trúc, ý nghĩa của các thẻ HTML và cách dùng chúng cho người đọc vẫn tương đồng, nhưng quy tắc đọc byte và cú pháp không giống nhau.

| Tiêu chí | HTML qua `text/html` | XHTML qua `application/xhtml+xml` |
| --- | --- | --- |
| Bộ phân tích | HTML parser | XML parser |
| Mức chịu lỗi cú pháp | Có cơ chế xử lý lỗi và tự sửa cấu trúc theo thuật toán HTML | Lỗi không well-formed thường là lỗi nghiêm trọng, khiến việc phân tích XML thất bại |
| Kết thúc phần tử | Một số phần tử là *void elements* không có thẻ đóng, như `<br>`, `<img>`, `<input>` | Mọi phần tử phải có kết thúc hợp lệ, ví dụ `<br />`, `<input ... />` |
| Thuộc tính Boolean | Có thể dùng `checked`, `disabled` không có giá trị tường minh | Phải có dấu `=` và giá trị đặt trong dấu nháy, ví dụ `checked="checked"` |
| Phân biệt hoa/thường trong cú pháp | Bộ phân tích HTML xử lý tên thẻ và thuộc tính HTML theo quy tắc không phân biệt hoa/thường ASCII | XML phân biệt hoa/thường; tên phần tử/thuộc tính phải viết chính xác |
| Dấu `&` và character references | Theo quy tắc HTML, có nhiều named character references | Theo XML, chỉ có một số thực thể định sẵn khi không khai báo thêm; dấu `&` tự do là lỗi |
| Namespace HTML | HTML parser tự đặt phần tử HTML vào HTML namespace | Phải khai báo namespace đúng trong tài liệu XML |
| Khả năng khôi phục khi thiếu thẻ đóng | Nhiều trường hợp parser tự chèn/kết thúc phần tử | Thẻ mở và đóng phải lồng ghép, khớp tên chính xác |

Một tài liệu **HTML được viết theo phong cách XML** như `<br />` chưa chắc là XHTML. Ngược lại, tài liệu XHTML không phải một hệ thống thẻ “mới”: các phần tử như `<main>`, `<h1>`, `<p>`, `<a>` vẫn mang ý nghĩa HTML khi ở đúng namespace.

## 2. MIME type quyết định bộ phân tích của tài liệu

MIME type (media type) mô tả loại nội dung trong phản hồi HTTP. Trình duyệt thường dựa vào header **`Content-Type` của tài liệu được trả về** để chọn cách xử lý.

### Trường hợp A: phục vụ dưới dạng HTML

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Trang HTML</title></head>
  <body><p>Xin chào!</p></body>
</html>
~~~

Đây là phản hồi minh họa; khi nhận `text/html`, trình duyệt dùng bộ phân tích HTML. Phần `<meta charset="utf-8">` giúp khai báo bộ mã ngay trong tài liệu; cấu hình UTF-8 của nội dung và HTTP nên nhất quán.

### Trường hợp B: phục vụ dưới dạng XHTML

~~~http
HTTP/1.1 200 OK
Content-Type: application/xhtml+xml; charset=utf-8

<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="vi" xml:lang="vi">
  <head>
    <title>Trang XHTML</title>
  </head>
  <body>
    <p>Xin chào!</p>
  </body>
</html>
~~~

Trong trường hợp này, trình duyệt dùng XML parser. Khai báo XML ở đầu là tùy chọn đối với nhiều tài liệu XML UTF-8, nhưng nếu có thì phải viết đúng vị trí và mã hóa phải nhất quán với byte thực tế và thông tin truyền tải. `xmlns` xác định namespace HTML, còn `xml:lang` là thuộc tính ngôn ngữ có namespace XML; `lang` cũng được nêu để thể hiện ngôn ngữ theo cách quen thuộc của HTML.

**Cần phân biệt:**

- **`text/html` và `application/xhtml+xml` là hai media type khác nhau.** Chuyển phần mở rộng từ `.html` sang `.xhtml` không tự thay đổi header do máy chủ gửi.
- `<!doctype html>` không tự quyết định bộ phân tích. HTML doctype trong HTML giúp trình duyệt dùng chế độ tiêu chuẩn; trong XML, khai báo doctype được XML parser xử lý theo quy tắc XML.
- Một đoạn mã có `<html xmlns="...">` nhưng gửi với `text/html` **vẫn được phân tích như HTML**.
- Với `application/xhtml+xml`, nội dung chỉ là XML well-formed nhưng **thiếu HTML namespace** sẽ không được coi là các phần tử HTML đúng nghĩa, dù tên thẻ có thể giống hệt.
- `Content-Type: text/plain` thường làm trình duyệt hiển thị nội dung như văn bản, thay vì dựng trang HTML. Đừng đoán MIME type chỉ từ nội dung nhìn thấy trong tệp.
- Một số server có thể chọn phiên bản phản hồi dựa trên header yêu cầu `Accept`, nhưng chính **`Content-Type` thực tế của response** mới là điều cần kiểm tra.

Đối với ứng dụng web thông thường, `text/html` là lựa chọn phổ biến. Chỉ dùng `application/xhtml+xml` khi có lý do rõ ràng cần XML và đã kiểm soát được tính well-formedness của toàn bộ nội dung được tạo ra.

## 3. HTML parser sửa nhiều lỗi; XML parser yêu cầu well-formed

Xem đoạn mã sau:

~~~html
<p>Học <strong>HTML</p>
<p>Tiếp tục bài học.</p>
~~~

Thẻ `<strong>` chưa được đóng đúng chỗ. Với `text/html`, HTML parser vẫn tạo DOM theo thuật toán xử lý lỗi đã được định nghĩa; việc tự đóng/chèn phần tử có thể giúp trang tiếp tục hiển thị, nhưng **cây DOM thực tế có thể khác điều tác giả định viết**.

Với `application/xhtml+xml`, cách lồng ghép này vi phạm XML: `<strong>` phải được đóng bằng `</strong>` trước `</p>`. Bộ phân tích XML thường báo lỗi và ngừng tạo tài liệu nội dung bình thường; trình duyệt có thể hiển thị trang thông báo lỗi phân tích thay vì giao diện mong muốn.

Sửa thành:

~~~html
<p>Học <strong>HTML</strong></p>
<p>Tiếp tục bài học.</p>
~~~

Ví dụ khác: ký tự `&` trong văn bản.

~~~html
<p>HTML & CSS</p>
~~~

Trong HTML, chuỗi này thường vẫn được hiển thị như tác giả mong muốn, dù dùng `&amp;` sẽ rõ nghĩa và phù hợp hơn. Trong XML, dấu `&` bắt đầu một entity reference; nếu không tạo thành tham chiếu hợp lệ thì là **lỗi cú pháp XML**. Viết được cho cả HTML và XHTML:

~~~html
<p>HTML &amp; CSS</p>
~~~

### Tính well-formed tối thiểu trong XHTML

Một tài liệu XML cần thỏa những nguyên tắc sau:

1. Có đúng **một phần tử gốc** chứa toàn bộ tài liệu.
2. Mỗi phần tử có thẻ kết thúc phù hợp hoặc tự đóng bằng `/>`.
3. Các thẻ lồng đúng thứ tự, ví dụ `<p><em>Chữ</em></p>`.
4. Mọi giá trị thuộc tính đều có dấu nháy kép hoặc nháy đơn.
5. Tên thẻ và tên thuộc tính phân biệt hoa/thường.
6. Ký tự `&` và `<` trong văn bản/thuộc tính phải được biểu diễn hợp lệ.
7. Không có hai thuộc tính trùng tên trong cùng phần tử XML; tên thuộc namespace phải nhất quán.

Ví dụ sai trong XML:

~~~html
<input type=checkbox checked>
<br>
<p>Xin <em>chào</p></em>
~~~

Sửa trong XHTML:

~~~xml
<input type="checkbox" checked="checked" />
<br />
<p>Xin <em>chào</em></p>
~~~

Độ nghiêm ngặt này giúp tài liệu XML có cây cú pháp rõ ràng, nhưng cũng làm một lỗi nhỏ từ nội dung động, template hoặc dữ liệu người dùng có thể khiến **cả tài liệu XHTML không được trình duyệt trình bày như dự kiến**. Ngược lại, HTML chịu lỗi tốt hơn nhưng việc parser sửa lỗi vẫn có thể ảnh hưởng đến DOM, CSS, JavaScript và công cụ hỗ trợ.

## 4. Dấu `/>` không có cùng ý nghĩa ở hai cách phân tích

Ở XHTML/XML, `/>` kết thúc ngay phần tử. Trong HTML, các phần tử *void* như `br`, `img`, `meta`, `input` vốn không có phần nội dung, nên cách viết `<br>` hoặc `<br />` thường đều được HTML parser chấp nhận.

Nhưng `<div />` khác biệt rõ:

~~~html
<div class="ghi-chu" />
<p>Đoạn tiếp theo</p>
~~~

- **Nếu là HTML qua `text/html`:** dấu `/` trên thẻ `div` (không phải void element) không làm đóng `div`. Phần tử `<p>` tiếp theo có thể được đặt bên trong `div` cho đến khi parser gặp thẻ đóng phù hợp hoặc kết thúc tài liệu.
- **Nếu là XML qua `application/xhtml+xml`:** `<div class="ghi-chu" />` là phần tử rỗng đã đóng. `<p>` tiếp theo là phần tử anh em, nếu toàn bộ tài liệu vẫn well-formed.

Để tạo cấu trúc giống nhau trong cả hai cách phân tích:

~~~html
<div class="ghi-chu"></div>
<p>Đoạn tiếp theo</p>
~~~

Đừng dựa vào công cụ định dạng mã nguồn tự thêm dấu `/` rồi cho rằng cấu trúc HTML sẽ giống XHTML. Với `<script>` và `<textarea>`, khác biệt còn dễ gây vấn đề hơn vì cách parser xử lý nội dung bên trong các phần tử này khác nhau.

### Thuộc tính Boolean

HTML cho phép:

~~~html
<input type="checkbox" name="agree" checked>
~~~

Trong HTML, `checked` được hiểu là thuộc tính Boolean xuất hiện trên phần tử; giá trị chuỗi `checked="false"` **vẫn được tính là có mặt**, không phải trạng thái false.

XHTML yêu cầu cú pháp XML đầy đủ:

~~~xml
<input type="checkbox" name="agree" checked="checked" />
~~~

Khi muốn bỏ đánh dấu, **bỏ hẳn thuộc tính** khỏi HTML/XHTML nguồn hoặc cập nhật trạng thái DOM theo đúng API. Không chuyển thành `checked="false"` với kỳ vọng browser sẽ hiểu là bỏ chọn.

## 5. Namespace: tên thẻ giống nhau chưa chắc cùng loại phần tử

**Namespace** giúp phân biệt các từ vựng XML có thể dùng tên trùng nhau, chẳng hạn HTML, SVG và MathML. Các URI phổ biến:

| Từ vựng | Namespace URI |
| --- | --- |
| HTML / XHTML | `http://www.w3.org/1999/xhtml` |
| SVG | `http://www.w3.org/2000/svg` |
| MathML | `http://www.w3.org/1998/Math/MathML` |

Trong tài liệu `text/html`, HTML parser tự đặt các phần tử HTML thông thường vào **HTML namespace** ngay cả khi bạn không viết thuộc tính `xmlns` trên phần tử `<html>`.

Trong tài liệu XHTML là XML, cần khai báo namespace mặc định ở phần tử gốc:

~~~xml
<html xmlns="http://www.w3.org/1999/xhtml" lang="vi">
  <head>
    <title>Tài liệu XHTML</title>
  </head>
  <body>
    <main>
      <h1>Chào mừng</h1>
      <p>Nội dung thuộc HTML namespace.</p>
    </main>
  </body>
</html>
~~~

`xmlns="http://www.w3.org/1999/xhtml"` khiến các **phần tử không có prefix** bên trong mặc định thuộc namespace HTML, trừ khi được khai báo chuyển sang namespace khác. Nếu thiếu `xmlns`, XML parser vẫn có thể tạo một XML document well-formed, nhưng các nút `<html>`, `<body>`, `<p>` đó **không có namespace HTML** và không thể giả định trình duyệt xử lý chúng như phần tử HTML thực sự.

Một điểm tinh tế: **default namespace áp dụng cho tên phần tử, không tự áp dụng cho các tên thuộc tính không prefix trong XML**. Các thuộc tính HTML như `id`, `class`, `href` vẫn là thuộc tính không namespace. Không cần gắn prefix cho mọi thuộc tính.

### Kiểm tra namespace trong DOM

Trên trang được trình duyệt mở đúng, dùng Console:

~~~js
console.log(document.contentType);
console.log(document.documentElement.namespaceURI);
console.log(document.querySelector("p")?.namespaceURI);
~~~

Ví dụ kết quả với trang HTML chuẩn:

~~~text
text/html
http://www.w3.org/1999/xhtml
http://www.w3.org/1999/xhtml
~~~

Với XHTML được phục vụ đúng, `document.contentType` thường là `application/xhtml+xml`, nhưng `namespaceURI` của phần tử HTML vẫn là `http://www.w3.org/1999/xhtml`. Điều này minh họa sự khác nhau giữa **kiểu tài liệu được phân tích** và **namespace của phần tử**: hai cách phân tích có thể tạo các phần tử cùng namespace.

Nếu XML document thiếu khai báo `xmlns`, `document.documentElement.namespaceURI` có thể là `null`, dù tên phần tử gốc vẫn là `html`.

### Tạo phần tử động trong XHTML

Với tài liệu HTML thông thường:

~~~js
const paragraph = document.createElement("p");
paragraph.textContent = "Một đoạn văn mới";
document.body.append(paragraph);
~~~

Trong HTML document, `createElement("p")` tạo phần tử HTML phù hợp. Khi làm việc với **XML/XHTML document**, nên chỉ rõ namespace để bảo đảm phần tử thuộc đúng từ vựng:

~~~js
const XHTML_NS = "http://www.w3.org/1999/xhtml";
const paragraph = document.createElementNS(XHTML_NS, "p");
paragraph.textContent = "Một đoạn văn mới";
document.body.append(paragraph);
~~~

Tạo phần tử XML bằng `createElement("p")` mà không gắn namespace phù hợp có thể cho nút khác loại với phần tử XHTML mong muốn. Đây là lỗi dễ bỏ sót khi dùng cùng mã JavaScript tạo DOM cho cả tài liệu HTML và XML.

## 6. Trộn HTML, SVG và MathML: cần xác định đúng namespace

HTML hiện đại có thể chứa SVG hoặc MathML trực tiếp. Với `text/html`, HTML parser có quy tắc chuyển namespace khi gặp `<svg>` hoặc `<math>` ở ngữ cảnh thích hợp.

Ví dụ trong HTML:

~~~html
<main>
  <h1>Biểu tượng minh họa</h1>
  <svg viewBox="0 0 100 100" role="img" aria-label="Hình tròn">
    <circle cx="50" cy="50" r="40"></circle>
  </svg>
</main>
~~~

Trong XHTML/XML, bộ phân tích **không tự chuyển namespace theo tên `svg`**. Cần khai báo namespace SVG ngay trên phần tử SVG:

~~~xml
<main xmlns="http://www.w3.org/1999/xhtml">
  <h1>Biểu tượng minh họa</h1>
  <svg xmlns="http://www.w3.org/2000/svg"
       viewBox="0 0 100 100"
       role="img"
       aria-label="Hình tròn">
    <circle cx="50" cy="50" r="40" />
  </svg>
</main>
~~~

Trong XML, namespace mặc định đổi sang SVG bên trong phần tử `svg`, do đó `circle` thuộc SVG namespace. Khi quay lại sau `</svg>`, các phần tử anh em tiếp theo của `svg` dưới `main` tiếp tục dùng HTML namespace.

Điều tương tự áp dụng cho MathML: khi dùng trong tài liệu XHTML/XML, phần tử MathML phải thuộc namespace `http://www.w3.org/1998/Math/MathML`. Việc gõ đúng tên thẻ nhưng thiếu namespace có thể khiến phần tử không được xử lý như mong đợi.

## 7. Character references trong HTML và XML

Cú pháp dấu `&` là một khác biệt quan trọng khi chuyển từ HTML sang XHTML.

Trong HTML, bộ phân tích hỗ trợ nhiều named character references như `&nbsp;`, `&copy;`, `&euro;`. Trong XML, nếu không có định nghĩa DTD bổ sung, các thực thể được định sẵn chủ yếu là `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;`.

| Nội dung muốn hiển thị | Có thể viết trong HTML | Cách dùng an toàn trong XHTML/XML không cần DTD |
| --- | --- | --- |
| `A & B` | `A &amp; B` | `A &amp; B` |
| Dấu nhỏ hơn `<` | `&lt;` | `&lt;` |
| Dấu nháy kép `"` | `&quot;` | `&quot;` |
| Khoảng trắng không ngắt dòng | `&nbsp;` | `&#160;` hoặc trực tiếp ký tự Unicode U+00A0 |
| Ký hiệu bản quyền `©` | `&copy;` | `&#169;` hoặc trực tiếp `©` khi tài liệu dùng UTF-8 |

Ví dụ:

~~~html
<p>Giá: 50&nbsp;000 ₫</p>
~~~

Đoạn trên hợp lệ theo cách phân tích HTML. Trong XHTML/XML **không có DTD khai báo `nbsp`**, `&nbsp;` là thực thể không được định nghĩa và gây lỗi XML. Thay bằng:

~~~xml
<p>Giá: 50&#160;000 ₫</p>
~~~

Đừng sửa bằng cách bỏ dấu `&` hoặc chuyển toàn bộ văn bản sang ASCII. Với UTF-8, tiếng Việt, ký tự toán học và hầu hết ký tự Unicode có thể ghi trực tiếp, miễn tệp và header khai báo đúng mã hóa.

## 8. Hai tài liệu hoàn chỉnh có nội dung tương đương

### Trang HTML thông thường

Tài liệu sau dùng cú pháp HTML và được phục vụ với `Content-Type: text/html; charset=utf-8`:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thông báo thư viện</title>
</head>
<body>
  <main>
    <h1>Thông báo thư viện</h1>
    <p>Buổi học HTML &amp; CSS bắt đầu lúc 09:00.</p>
    <form action="/dang-ky" method="get">
      <label for="name">Tên người tham gia</label>
      <input id="name" name="name" type="text" required>
      <label>
        <input type="checkbox" name="reminder" value="yes" checked>
        Nhắc lịch qua email
      </label>
      <button type="submit">Xem đăng ký</button>
    </form>
  </main>
</body>
</html>
~~~

Chú ý phần tử `meta` và `input` là void elements, không có thẻ đóng. `required`, `checked` là thuộc tính Boolean HTML. Ví dụ chỉ minh họa cấu trúc biểu mẫu; trên ứng dụng thật, endpoint phải được kiểm tra và phương thức gửi chọn theo hành vi (GET phù hợp đọc thông tin, không dùng để thực hiện thao tác làm thay đổi trạng thái đăng ký).

### Trang XHTML bằng cú pháp XML

Tài liệu tương đương này cần phục vụ với `Content-Type: application/xhtml+xml; charset=utf-8`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      lang="vi"
      xml:lang="vi">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport"
          content="width=device-width, initial-scale=1" />
    <title>Thông báo thư viện</title>
  </head>
  <body>
    <main>
      <h1>Thông báo thư viện</h1>
      <p>Buổi học HTML &amp; CSS bắt đầu lúc 09:00.</p>
      <form action="/dang-ky" method="get">
        <label for="name">Tên người tham gia</label>
        <input id="name" name="name" type="text" required="required" />
        <label>
          <input type="checkbox" name="reminder"
                 value="yes" checked="checked" />
          Nhắc lịch qua email
        </label>
        <button type="submit">Xem đăng ký</button>
      </form>
    </main>
  </body>
</html>
~~~

Điểm khác biệt cần quan sát:

- XHTML có `xmlns="http://www.w3.org/1999/xhtml"` để đặt đúng HTML namespace.
- Mọi thẻ đều có kết thúc: `<meta ... />`, `<input ... />`, hoặc cặp mở/đóng hoàn chỉnh.
- Mọi thuộc tính đều có giá trị trong dấu nháy; Boolean được viết `required="required"`, `checked="checked"`.
- Dấu `&` trong văn bản được escape thành `&amp;`.
- Tên phần tử/thuộc tính tuân thủ chính xác chữ thường của từ vựng HTML.
- Khai báo XML là tùy chọn trong bối cảnh thích hợp, nhưng giúp người đọc nhận ra đây là tài liệu dự định xử lý theo XML. **Nó không tự đổi bộ phân tích nếu server gửi sai `Content-Type`.**

Khi cả hai tài liệu được phục vụ đúng, người dùng có thể thấy giao diện rất giống nhau. Khác biệt cốt lõi nằm ở **cách parser nhận diện cú pháp, namespace và phản ứng với lỗi**, không phải màu sắc hoặc ý nghĩa của câu “Thông báo thư viện”.

## 9. Kiểm tra thực tế qua DevTools và HTTP response

Khi một trang “có vẻ là XHTML” nhưng trình duyệt xử lý như HTML, hoặc ngược lại, cần kiểm tra request/response thực tế trước khi sửa markup.

### Kiểm tra trên Network

1. Mở DevTools, chọn **Network**, rồi tải lại trang để ghi request của tài liệu.
2. Chọn request tài liệu chính (thường ở nhóm **Doc/Document**).
3. Trong **Headers**, đọc `Content-Type` thuộc **Response Headers**; phân biệt với `Accept` trong Request Headers.
4. Ghi nhận `text/html` hay `application/xhtml+xml`. Kiểm tra cả `charset` và byte/tệp nguồn khi gặp lỗi ký tự.
5. Trong **Response**, xem nội dung HTML/XML mà server gửi. Nếu trình duyệt báo lỗi XML, tìm dòng/cột lỗi và kiểm tra `&`, thẻ chưa đóng, dấu nháy hoặc thực thể không định nghĩa.
6. Trong **Elements**, đối chiếu cấu trúc DOM thực tế với cấu trúc nguồn. Với HTML, parser có thể đã tự sửa thẻ; với XHTML lỗi nặng, tài liệu có thể không tạo DOM nội dung thông thường.
7. Kiểm tra trên bản tải chậm hoặc khi một tài nguyên không đến: lỗi ảnh/CSS không nên làm mất toàn bộ thông tin chính; còn lỗi well-formed của XHTML có thể ngăn hiển thị tài liệu từ đầu.

Nếu có quyền sử dụng công cụ dòng lệnh, có thể kiểm tra response header:

~~~bash
curl -I https://example.org/trang.xhtml
~~~

Lệnh trên gửi request HEAD để xem header; **cần xác minh thêm GET thực tế**, vì một số server có cách xử lý HEAD khác GET hoặc có tầng trung gian thay đổi phản hồi. Trong DevTools Network, luôn dựa vào response của chính lần tải trang mà bạn đang kiểm tra. Đường dẫn `example.org` chỉ là ví dụ.

### Kiểm tra bằng Console

Trên trang được mở thành công:

~~~js
console.log("MIME:", document.contentType);
console.log("Namespace gốc:", document.documentElement.namespaceURI);
console.log("Phần tử gốc:", document.documentElement.localName);
~~~

Ví dụ đối chiếu mong đợi:

| Trường hợp | `document.contentType` | `document.documentElement.namespaceURI` |
| --- | --- | --- |
| HTML phục vụ đúng | `text/html` | `http://www.w3.org/1999/xhtml` |
| XHTML phục vụ đúng và có `xmlns` | `application/xhtml+xml` | `http://www.w3.org/1999/xhtml` |
| XML phục vụ dạng XHTML nhưng thiếu `xmlns` | Thường vẫn là `application/xhtml+xml` | Có thể là `null`; đây không phải các phần tử trong HTML namespace |

Một trường hợp cần tránh: nếu tài liệu XML lỗi đến mức trình duyệt hiển thị thông báo phân tích, Console có thể phản ánh **tài liệu lỗi do trình duyệt tạo ra**, không phải trang XHTML dự định tải. Luôn đối chiếu với Network/Response.

## 10. Dùng `DOMParser` để minh họa khác biệt

Có thể kiểm tra bộ phân tích trực tiếp trong Console bằng một mẫu **cố ý lỗi**:

~~~js
const markup = `
<html xmlns="http://www.w3.org/1999/xhtml">
  <head><title>Ví dụ</title></head>
  <body><p>HTML & CSS</p></body>
</html>`;

const htmlDocument = new DOMParser()
  .parseFromString(markup, "text/html");

const xmlDocument = new DOMParser()
  .parseFromString(markup, "application/xhtml+xml");

console.log("HTML:", htmlDocument.querySelector("p")?.textContent);
console.log("XML parser error:",
  xmlDocument.querySelector("parsererror") !== null);
~~~

Trong HTML, bộ phân tích có thể chấp nhận dấu `&` dạng văn bản và vẫn tạo đoạn `<p>`. Trong XML, `&` chưa escape là lỗi well-formed; trình duyệt thường tạo tài liệu báo lỗi có phần tử `parsererror`. **Cấu trúc và namespace của trang báo lỗi XML là đặc thù trình duyệt**, vì vậy phép tìm `parsererror` chỉ là minh họa, không thay thế kiểm chứng bằng công cụ phân tích/validator thích hợp.

Sửa `HTML & CSS` thành `HTML &amp; CSS` rồi chạy lại để thấy XML parser có thể đọc thành công.

Lưu ý về an toàn: khi parse chuỗi không tin cậy bằng `text/html`, tài liệu được tạo ra không tự động trở thành HTML an toàn để gắn vào trang thật. Nếu đưa nội dung do người dùng nhập vào DOM đang hiển thị, vẫn cần escape hoặc sanitize theo ngữ cảnh. **XHTML không phải cơ chế phòng tránh XSS.**

## 11. Khi nào chọn HTML, khi nào cân nhắc XHTML?

**Chọn HTML (`text/html`)** cho phần lớn website và ứng dụng thông thường nếu không có yêu cầu đặc biệt:

- Tương thích rộng với web hiện đại, hệ thống sinh nội dung và công cụ.
- Tolerant parsing giúp trình duyệt thường vẫn dựng được phần trang khi HTML có lỗi, hữu ích cho trải nghiệm chịu lỗi.
- Phù hợp với ngữ nghĩa HTML, biểu mẫu, liên kết, CSS và JavaScript trong các ứng dụng phổ biến.

**Cân nhắc XHTML (`application/xhtml+xml`)** khi cần xử lý tài liệu như XML, chẳng hạn một quy trình công cụ dựa trên XML parser, namespace hoặc tích hợp dữ liệu theo quy tắc well-formed nghiêm ngặt:

- Có khả năng kiểm soát đầu ra của template và mọi nội dung động để bảo đảm hợp lệ XML.
- Máy chủ gửi đúng MIME type và charset; hạ tầng/công cụ nhận biết XHTML.
- Có kiểm tra well-formedness trước khi phân phối để một lỗi `&` hay thẻ đóng không làm gián đoạn trang cho người dùng.
- Đã thử tương thích CSS/JavaScript, namespace, khả năng tiếp cận và hành vi lỗi trên các trình duyệt mục tiêu.

Dù dùng cách nào, **validator có ý nghĩa riêng**. HTML parser sửa lỗi không có nghĩa markup đạt chuẩn hoặc bố cục sẽ luôn đúng. XHTML well-formed cũng không tự bảo đảm cấu trúc ngữ nghĩa tốt, nhãn biểu mẫu đầy đủ, liên kết an toàn hoặc trải nghiệm dễ tiếp cận.

## 12. Bài tập: dự đoán lỗi khi đổi `Content-Type`

Cho đoạn tài liệu sau:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>Kiểm tra tương thích</title>
</head>
<body>
  <main>
    <h1>Lịch học HTML & CSS</h1>
    <label>
      <input type="checkbox" name="notify" checked />
      Nhận thông báo
    </label>
    <div class="ghi-chu" />
    <p>Đăng ký trước thứ Sáu.</p>
  </main>
</body>
</html>
~~~

**Nhiệm vụ:**

1. Nếu máy chủ gửi `Content-Type: text/html`, tài liệu được đọc bằng parser nào? Dấu `/>` trên `div` có kết thúc `div` không?
2. Nếu máy chủ gửi `Content-Type: application/xhtml+xml`, chỉ ra ít nhất ba điểm cần sửa để tài liệu có thể là XHTML hợp lệ và có HTML namespace.
3. Giải thích vì sao `checked="false"` không phải cách đúng để bỏ đánh dấu checkbox.
4. Viết lại hai dòng chứa `HTML & CSS` và checkbox sao cho hợp lệ trong XHTML.
5. Dùng DevTools kiểm tra `document.contentType` và `document.documentElement.namespaceURI`; mô tả kết quả mong đợi cho hai phiên bản phục vụ đúng.
6. Nếu thêm SVG vào trang, cần làm gì với namespace khi trang được phục vụ theo XML?

### Gợi ý tự đối chiếu

- Với `text/html`, HTML parser hoạt động; `<meta ... />` và `<input ... />` dùng được vì đó là các phần tử void, nhưng `<div class="ghi-chu" />` **không tự đóng** `div`. Đoạn `<p>` phía sau có thể trở thành con của `div`, khác với cấu trúc tác giả dự đoán.
- Với `application/xhtml+xml`, tài liệu thiếu `xmlns="http://www.w3.org/1999/xhtml"` trên gốc; dấu `&` trong `HTML & CSS` chưa escape; thuộc tính `checked` chưa có giá trị; đồng thời nên chọn `<div class="ghi-chu"></div>` để duy trì cấu trúc thống nhất.
- Sửa thành `<h1>Lịch học HTML &amp; CSS</h1>` và `<input type="checkbox" name="notify" checked="checked" />`.
- Boolean `checked` xét **sự hiện diện của thuộc tính**. Muốn bỏ chọn, loại thuộc tính ra khỏi markup hoặc cập nhật `input.checked = false` trong DOM.
- `document.contentType` phản ánh kiểu tài liệu; namespace HTML thường cùng URI cho hai phiên bản đúng. Với SVG trong XHTML/XML, khai báo `xmlns="http://www.w3.org/2000/svg"` trên `<svg>` để các phần tử SVG được gán namespace phù hợp.

Một phiên bản XHTML đã sửa:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="vi">
  <head>
    <meta charset="utf-8" />
    <title>Kiểm tra tương thích</title>
  </head>
  <body>
    <main>
      <h1>Lịch học HTML &amp; CSS</h1>
      <label>
        <input type="checkbox" name="notify" checked="checked" />
        Nhận thông báo
      </label>
      <div class="ghi-chu"></div>
      <p>Đăng ký trước thứ Sáu.</p>
    </main>
  </body>
</html>
~~~

Để kiểm chứng, phục vụ đoạn trên với `application/xhtml+xml; charset=utf-8`, mở trong trình duyệt và kiểm tra `Content-Type`, lỗi XML (nếu có) và DOM namespace. Nếu chỉ lưu tệp rồi nhấp mở trực tiếp từ ổ đĩa, cách trình duyệt chọn MIME type có thể khác server thật; kết quả đó chưa đủ để kết luận cấu hình triển khai đúng.

## Ghi nhớ

**MIME type quyết định cách trình duyệt phân tích tài liệu; namespace quyết định loại phần tử trong DOM; XML well-formedness quyết định XHTML có thể được phân tích thành công hay không.** HTML qua `text/html` thường tự xử lý nhiều lỗi, nhưng có thể tạo DOM khác dự định. XHTML qua `application/xhtml+xml` cần cú pháp XML chính xác, HTML namespace đúng và các thực thể hợp lệ. Trong mọi trường hợp, hãy kiểm tra response thực tế, đọc DOM được tạo ra và xác thực markup trước khi bàn giao, để trang vẫn có cấu trúc đúng và không hỏng khi gặp lỗi nội dung.
