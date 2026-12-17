# UTF-8, mã ký tự và tránh lỗi hiển thị văn bản

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **ký tự Unicode**, **mã điểm Unicode**, **byte UTF-8** và một ký tự người dùng nhìn thấy.
2. Khai báo `<meta charset="utf-8">` đúng vị trí, lưu tệp bằng UTF-8 thật và đồng bộ mã hóa với HTTP `Content-Type`.
3. Nhận diện **mojibake**, ký tự thay thế `�`, vấn đề phông chữ thiếu glyph và lỗi dữ liệu đã hỏng trước khi đến trình duyệt.
4. Giải thích khác biệt giữa `charset`, `lang`, `dir`, HTML character references, Unicode normalization và HTML escaping.
5. Bảo toàn tiếng Việt, emoji và các ngôn ngữ khác qua form, query string, JSON/API, database và hệ thống lưu trữ.
6. Kiểm tra ký tự và byte bằng DevTools, `document.characterSet`, `TextEncoder`, `TextDecoder`.
7. Xây dựng trang HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn đọc được khi CSS/JavaScript hoặc tài nguyên bên ngoài tải chậm hoặc gặp lỗi.

Bài thuộc chương **Ngôn ngữ và quốc tế hóa** của module **WEB_HTML**. Phạm vi của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện và hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên. Với văn bản, các mục tiêu đó chỉ trọn vẹn khi thông tin **được lưu, truyền, giải mã và hiển thị đúng ký tự**.

## 1. Tình huống: vì sao tiếng Việt bỗng thành ký tự lạ?

Người soạn nội dung viết:

~~~text
Học HTML bằng tiếng Việt.
Chào mừng đến với khóa học!
~~~

Trên một môi trường khác, trang có thể hiển thị gần như:

~~~text
Há»c HTML báº±ng tiáº¿ng Viá»‡t.
~~~

Hoặc:

~~~text
Ti�ng Vi�t
~~~

Hoặc ký tự tiếng Việt, Ả Rập hay emoji biến thành các ô vuông trong khi chữ ASCII vẫn bình thường.

**Đây không nhất thiết là cùng một lỗi.** Chuỗi biến thành `Ã¡` thường gợi ý giải mã sai; ký tự thay thế `�` có thể phản ánh dữ liệu không hợp lệ; ô vuông có thể do phông chữ không đủ glyph.

| Hiện tượng | Khả năng cần kiểm tra | Dữ kiện xác nhận |
| --- | --- | --- |
| `Ã¡`, `áº…`, `Viá»‡t` | Byte UTF-8 bị diễn giải qua bảng mã khác, hoặc dữ liệu từng bị chuyển mã sai. | Byte nguồn, header, nội dung DOM và dữ liệu trước render. |
| `�` | Bộ giải mã đã thay một chuỗi byte không hợp lệ; hoặc U+FFFD đã nằm sẵn trong dữ liệu. | Byte gốc và từng bước nhập/xuất dữ liệu. |
| Ô vuông hay glyph trống | Font thiếu glyph hoặc lỗi font fallback. | DOM có đúng mã điểm không, font nào thực sự được dùng. |
| Chữ vẫn đúng nhưng dấu câu/đoạn RTL sắp xếp lạ | Chiều chữ/bidirectional text. | `dir`, ngữ cảnh ngôn ngữ, thuật toán bidi. |
| Hai chuỗi nhìn giống nhau nhưng tìm kiếm/so sánh khác | Dạng Unicode normalization khác nhau. | Chuỗi mã điểm, NFC/NFD. |

Bài này hướng dẫn kiểm tra theo **đường đi của dữ liệu**, không phải sửa bằng cách đổi phông hoặc thêm thẻ meta một cách thử-và-sai.

## 2. Unicode và UTF-8: hai khái niệm cần tách bạch

**Unicode** là hệ thống mã điểm dùng để biểu diễn ký tự và thành phần văn bản. **UTF-8** là một cách mã hóa những mã điểm Unicode thành các **byte** để lưu tệp hoặc truyền qua mạng.

Ví dụ với chữ `á` dạng dựng sẵn:

~~~text
Chữ nhìn thấy:          á
Mã điểm Unicode:        U+00E1
Byte UTF-8 (hex):       C3 A1
Số byte UTF-8:          2
~~~

Ở chiều ngược lại:

~~~text
Bytes C3 A1 --giải mã UTF-8--> U+00E1 --> á
~~~

Nếu hai byte `C3 A1` được diễn giải như các ký tự thuộc Windows-1252, kết quả có thể xuất hiện thành `Ã¡`. Các byte đã bị **đọc bằng sai quy tắc**.

### Bảng ví dụ chính xác

| Văn bản | Mã điểm Unicode | Byte UTF-8 (hex) | Dung lượng |
| --- | --- | --- | ---: |
| `A` | `U+0041` | `41` | 1 byte |
| `á` | `U+00E1` | `C3 A1` | 2 byte |
| `ộ` | `U+1ED9` | `E1 BB 99` | 3 byte |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 byte |

UTF-8 có **độ dài biến đổi**: một mã điểm Unicode hợp lệ được mã hóa bằng 1 đến 4 byte. Nhiều ký tự ASCII dùng 1 byte; nhiều ký tự có dấu dùng 2 hoặc 3 byte; một số emoji dùng 4 byte.

**Quan trọng:** số byte, số mã điểm và số “chữ” nhìn thấy **không luôn bằng nhau**. Unicode cho phép chữ kèm dấu kết hợp hoặc emoji gồm nhiều mã điểm.

### Tại sao UTF-8 hữu ích?

- Biểu diễn được toàn bộ tập mã điểm Unicode, không chỉ các ký tự Latin cơ bản.
- Tương thích ở mức byte với ASCII đối với các ký tự ASCII.
- Phù hợp với HTML, JSON và phần lớn hệ thống web hiện đại.
- Có thể lưu nội dung tiếng Việt, tiếng Anh, tiếng Ả Rập, tiếng Nhật và emoji trong cùng một tài liệu.

Nhưng UTF-8 **không tự chỉ định** ngôn ngữ, chiều văn bản, phông chữ, việc kiểm tra dữ liệu hoặc tính an toàn của chuỗi HTML.

## 3. Trình duyệt biến byte HTML thành văn bản như thế nào?

Một tài liệu đi qua những bước khái quát:

~~~text
Tác giả viết nội dung Unicode
            |
            v
Trình soạn thảo lưu file thành byte UTF-8
            |
            v
Web server gửi body và HTTP headers
            |
            v
Trình duyệt xác định mã hóa tài liệu
            |
            v
Giải mã byte thành ký tự
            |
            v
HTML parser tạo DOM
            |
            v
CSS + font + layout vẽ nội dung
~~~

Nếu byte được giải mã sai **trước khi tạo DOM**, DOM có thể chứa ký tự đã biến dạng. Khi đó CSS không thể tự sửa dữ liệu.

Một bảng phân biệt trách nhiệm:

| Lớp | Trách nhiệm | Không tự giải quyết |
| --- | --- | --- |
| Byte/file và UTF-8 | Lưu và truyền mã điểm Unicode bằng byte. | Ngôn ngữ hoặc chiều chữ. |
| HTTP charset và meta charset | Cung cấp thông tin chọn cách giải mã HTML. | Dữ liệu từng bị hỏng ở database. |
| HTML parser/DOM | Dựng cấu trúc phần tử và nội dung ký tự. | Lựa chọn font có glyph đầy đủ. |
| CSS/font | Vẽ glyph, bố trí nội dung. | Biến `Ã¡` trở lại `á` một cách đáng tin. |
| `lang`, `dir` | Ngôn ngữ và chiều cơ sở của văn bản. | Mã hóa/giải mã byte. |
| Backend/API/database | Nhập, kiểm tra, lưu, xuất và truyền chuỗi nhất quán. | Tự được sửa chỉ bằng meta của trang HTML. |

## 4. Khai báo `<meta charset="utf-8">` đúng cách

Một trang HTML cơ bản:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML bằng tiếng Việt</title>
</head>
<body>
  <main>
    <h1>Chào mừng bạn!</h1>
    <p>Đây là văn bản tiếng Việt có dấu: á, ộ, Đ.</p>
    <p lang="ar" dir="rtl">مرحبا بكم</p>
  </main>
</body>
</html>
~~~

### Quy tắc

1. Đặt khai báo charset **bên trong `<head>`**, tốt nhất ngay sau thẻ mở `<head>`.
2. Một khai báo encoding bằng meta cần xuất hiện trọn vẹn trong **1.024 byte đầu** của tài liệu HTML theo yêu cầu HTML, nên đừng đặt sau khối script/comment dài.
3. Tệp HTML thực sự phải **được lưu thành UTF-8**.
4. Nếu server khai báo HTTP charset, thông tin đó phải **phù hợp với byte thực**.
5. Tránh nhiều khai báo charset mâu thuẫn.

Chỉ thêm:

~~~html
<meta charset="utf-8">
~~~

vào một tệp vốn đã được lưu bằng mã hóa khác **không thực hiện chuyển mã file**. Cần đọc file đúng mã gốc rồi lưu lại ở UTF-8 sau khi xác nhận dữ liệu.

### Mã hóa file nguồn cần được kiểm tra riêng

Một trình soạn thảo có thể mở tệp bằng bộ giải mã được chọn và lưu bằng encoding khác. Phải phân biệt:

- **Mở với encoding X:** giải mã byte hiện có thành ký tự.
- **Lưu theo UTF-8:** mã hóa ký tự hiện có thành byte UTF-8.

Nếu đang thấy chữ đã hỏng trong trình soạn thảo, **đừng vội lưu ghi đè**. Có thể bạn đã giải mã sai bản gốc nhưng chưa làm mất dữ liệu trên đĩa; ghi đè lúc đó sẽ khiến việc phục hồi khó hơn.

## 5. HTTP `Content-Type` và mã hóa thực phải nhất quán

Một HTTP response HTML phù hợp:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
~~~

Ngược lại, nếu body thật là UTF-8 nhưng server gửi:

~~~http
Content-Type: text/html; charset=windows-1252
~~~

thì trình duyệt có thể giải mã sai, dù HTML bên trong chứa thẻ meta UTF-8. Trong cơ chế xác định encoding HTML, **charset do HTTP cung cấp thường được ưu tiên hơn khai báo meta**; byte order mark có quy tắc nhận diện riêng. Do đó, không dựa vào meta để sửa một header xung đột.

| Vị trí | Cần kiểm tra |
| --- | --- |
| Tệp HTML/đầu ra của template | Byte thực là UTF-8. |
| Response HTTP | `Content-Type` không khai báo mã hóa mâu thuẫn. |
| Head của HTML | `<meta charset="utf-8">` xuất hiện sớm. |
| Trang sau khi trình duyệt parse | `document.characterSet` và ký tự trong DOM. |

### BOM UTF-8

Một tệp UTF-8 có thể bắt đầu bằng BOM:

~~~text
EF BB BF
~~~

BOM không bắt buộc với HTML. Trình duyệt có cơ chế nhận diện BOM, nhưng không nên dùng nó làm giải pháp chữa xung đột giữa server và tài liệu. Thông thường, hãy ưu tiên **UTF-8 nhất quán**, meta sớm và HTTP header đúng.

### Cẩn thận với nội dung server render động

Ứng dụng có thể tạo HTML từ chuỗi trong bộ nhớ. Server **phải mã hóa chuỗi thành UTF-8 khi gửi response**; chỉ đặt header `charset=utf-8` không khiến body viết bằng mã hóa sai tự đúng lại.

Nếu có proxy hoặc CDN, cũng cần đảm bảo không có tầng nào ghi đè response header gây mâu thuẫn với nội dung.

## 6. Ba nhóm lỗi hiển thị hay bị gọi chung là “lỗi font”

### 6.1. Mojibake: giải mã sai

Ví dụ:

~~~text
Ký tự dự định:       á
Bytes UTF-8:         C3 A1
Hiển thị sai kiểu:   Ã¡
~~~

Đối với tiếng Việt, có thể gặp các đoạn giống:

~~~text
Tiáº¿ng Viá»‡t
~~~

Đây thường là tín hiệu về dữ liệu bị đọc theo sai mã hóa, nhưng không chứng minh **chính trình duyệt hiện tại** đang chọn encoding sai. Dữ liệu có thể đã hỏng trong database hoặc một bước chuyển mã trước đó, rồi được gửi bằng UTF-8 hoàn toàn hợp lệ.

### 6.2. Replacement character `�`

`�` là **Unicode Replacement Character**, mã điểm `U+FFFD`. Bộ giải mã có thể thay một chuỗi byte không hợp lệ bằng ký tự này.

Ví dụ:

~~~text
Ti�ng Vi�t
~~~

Nếu một quy trình cũ đã lưu U+FFFD vào database, thêm thẻ meta mới **không thể suy ra chính xác ký tự gốc**. Cần bản gốc chưa hỏng hoặc một quy trình khôi phục có kiểm chứng.

### 6.3. Thiếu glyph trong phông chữ

Giả sử DOM chứa đúng:

~~~text
Tiếng Việt, العربية, 日本語, 😀
~~~

nhưng font hiện dùng thiếu một số glyph. Trình duyệt có thể dùng font fallback hoặc hiển thị ô vuông cho ký tự chưa được vẽ được.

Kiểm tra `textContent` của phần tử trong DevTools:

- **DOM sai:** truy tìm nguồn/encoding trước.
- **DOM đúng, chữ hiển thị thành ô vuông:** kiểm tra font, stylesheet và font fallback.

Không nên lấy việc font tải 404 làm bằng chứng rằng tệp HTML mất UTF-8. Font và mã hóa byte là **hai lớp độc lập**.

## 7. Quy trình chẩn đoán từ file đến màn hình

### Bước 1 — Xác nhận file gốc

Mở file trong editor đáng tin cậy, xem chế độ encoding đang được dùng. Thử những chữ Unicode đại diện như `á`, `ộ`, `Đ`, `😀`. Nếu phải chuyển mã từ một mã cũ, **giữ bản sao**, mở theo mã cũ đúng rồi chuyển sang UTF-8; không ghi đè bản gốc đang bị hiển thị sai.

### Bước 2 — Xem byte khi cần

Một công cụ hex hoặc chương trình chẩn đoán có thể cho biết byte chính xác. Ví dụ chữ `á` dạng dựng sẵn có bytes:

~~~text
C3 A1
~~~

Nếu số byte khác, có thể tệp dùng mã hóa khác **hoặc** chữ được biểu diễn dưới dạng nhiều mã điểm tương đương. Cần kiểm tra cả chuỗi mã điểm, không đoán chỉ từ hình dạng.

### Bước 3 — Xem HTTP headers trong DevTools

Mở **Network → request HTML → Headers** và kiểm tra `Content-Type`. Nếu lỗi chỉ xuất hiện ở dữ liệu API, xem **request/response của API**, không chỉ HTML.

### Bước 4 — Xem mã hóa của tài liệu hiện tại

Trong Console:

~~~js
console.log(document.characterSet);
// Thường là "UTF-8" khi tài liệu được nhận diện đúng.
~~~

**Hạn chế:** `document.characterSet` chỉ cho biết trình duyệt dùng encoding nào cho tài liệu; nó không chứng minh chuỗi từ server/database đã đúng trước đó.

### Bước 5 — So sánh DOM và chữ nhìn thấy

Ví dụ HTML:

~~~html
<p id="encoding-sample">Tiếng Việt: á, ộ, Đ, 😀.</p>
~~~

Console:

~~~js
const sample = document.getElementById("encoding-sample");
console.log(sample.textContent);
console.log(Array.from(sample.textContent, (character) => {
  return "U+" + character.codePointAt(0)
    .toString(16).toUpperCase().padStart(4, "0");
}));
~~~

Nếu mã điểm trong DOM đúng nhưng màn hình không đúng, tập trung vào **phông chữ và cách trình bày**. Nếu DOM đã chứa ký tự lạ, kiểm tra lại **nguồn và bước giải mã**.

### Bước 6 — So sánh tĩnh và động

| HTML tĩnh | Dữ liệu từ API | Hướng điều tra |
| --- | --- | --- |
| Đúng | Đúng | Xem font/glyph nếu vẫn có biểu hiện không vẽ được. |
| Sai | Đúng | Xem encoding HTML, header và template server. |
| Đúng | Sai | Xem API, JSON, driver database, lịch sử nhập/xuất dữ liệu. |
| Sai | Sai | Khoanh từng tầng; không kết luận một nguyên nhân duy nhất. |

## 8. `lang` và `dir` không thay thế `charset`

Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ đa ngôn ngữ</title>
</head>
<body>
  <p>Xin chào!</p>
  <p lang="en">Hello!</p>
  <p lang="ar" dir="rtl">مرحبا بكم</p>
</body>
</html>
~~~

| Khai báo | Vai trò | Điều nó không làm |
| --- | --- | --- |
| `charset="utf-8"` | Cho biết cách giải mã byte HTML. | Không xác định ngôn ngữ hoặc chiều chữ. |
| `lang="vi"` | Mô tả ngôn ngữ nội dung. | Không chuyển file thành UTF-8. |
| `dir="rtl"` | Đặt chiều văn bản cơ sở phù hợp RTL. | Không khôi phục ký tự bị hỏng. |

`lang` có ích cho cách đọc của công nghệ hỗ trợ và xử lý theo ngôn ngữ. `dir` có ích cho văn bản viết từ phải sang trái. UTF-8 lưu được cả tiếng Việt và Ả Rập nhưng không tự quyết định ngôn ngữ/chiều văn bản.

**Không đảo ngược chuỗi Unicode để sửa RTL.** Với nội dung hai chiều, dùng cơ chế HTML và Unicode Bidi theo ngữ cảnh.

## 9. HTML character references và HTML escaping là vấn đề khác

HTML hỗ trợ character references:

~~~html
<p>Học HTML &amp; CSS.</p>
<p>Ký hiệu so sánh: 3 &lt; 5.</p>
<p>Chữ á: &#225; hoặc &#xE1;.</p>
<p>Emoji: &#x1F600;.</p>
~~~

| Cú pháp HTML | Ký tự được tạo | Mục đích |
| --- | --- | --- |
| `&amp;` | `&` | Viết dấu & trong nội dung. |
| `&lt;` | `<` | Viết dấu nhỏ hơn mà không mở thẻ. |
| `&gt;` | `>` | Viết dấu lớn hơn khi cần. |
| `&quot;` | `"` | Dấu nháy kép theo ngữ cảnh. |
| `&#225;` / `&#xE1;` | `á` | Hai cách tham chiếu U+00E1. |

Khi file và response đều dùng UTF-8 đúng, **không cần biến tất cả tiếng Việt thành tham chiếu số**. HTML source dễ đọc hơn nếu viết trực tiếp:

~~~html
<p>Chúng ta học HTML bằng tiếng Việt.</p>
~~~

### HTML escaping phục vụ một mục tiêu khác

Một chuỗi người dùng có dấu `<`, `>`, `&` hay dấu nháy cần được escape/encode **theo ngữ cảnh HTML** trước khi tạo markup, để tránh bị diễn giải thành mã HTML ngoài ý muốn.

Ví dụ:

~~~html
<p>Chuỗi nhập: &lt;script&gt;.</p>
~~~

Trong JavaScript, khi hiển thị chuỗi từ người dùng:

~~~js
const output = document.getElementById("output");
output.textContent = "Người học nhập: " + userProvidedText;
~~~

`textContent` giữ nội dung là văn bản; nối chuỗi người dùng chưa tin cậy vào `innerHTML` có nguy cơ làm nó bị diễn giải thành HTML và gây XSS.

**Nhớ phân biệt:**

~~~text
Mã hóa UTF-8:  byte <-> ký tự Unicode
HTML escaping: ký tự nội dung <-> cú pháp HTML
~~~

Giải mã UTF-8 đúng không tự ngăn XSS; HTML escaping không tự sửa byte đã giải mã sai.

## 10. Unicode normalization: chữ nhìn giống nhưng chuỗi có thể khác

Chữ `é` có thể được biểu diễn theo hai cách:

- **Dạng dựng sẵn:** mã điểm `U+00E9`.
- **Dạng kết hợp:** `e` (`U+0065`) + dấu sắc kết hợp `U+0301`.

Hai dạng có thể trông giống nhau nhưng số mã điểm và byte khác nhau:

~~~js
const precomposed = "\u00E9";
const decomposed = "e\u0301";

console.log(precomposed === decomposed); // false
console.log(new TextEncoder().encode(precomposed).length); // 2
console.log(new TextEncoder().encode(decomposed).length);  // 3
console.log(
  precomposed.normalize("NFC") === decomposed.normalize("NFC")
); // true
~~~

`NFC` chuẩn hóa theo dạng kết hợp chuẩn tắc ưu tiên ký tự dựng sẵn khi có thể; `NFD` phân rã chuẩn tắc thành thành phần.

### Có nên normalize mọi chuỗi?

Không. Tùy yêu cầu:

- Với chỉ mục tìm kiếm hoặc khóa so sánh, có thể cần chính sách chuẩn hóa nhất quán.
- Với văn bản gốc do người dùng cung cấp, đôi khi cần giữ nguyên dạng để xuất lại hoặc kiểm toán.
- Với mật khẩu, chữ ký số, token, hash hoặc dữ liệu được định nghĩa theo byte, **không tự ý normalize** nếu giao thức không quy định.
- Normalization không thay thế xử lý ngôn ngữ, xác thực, phân quyền hoặc việc đếm “chữ” theo cách người dùng cảm nhận.

Nếu hai giá trị trông giống nhưng so sánh sai, hãy **kiểm tra mã điểm** trước khi quyết định thay đổi dữ liệu đã lưu.

## 11. Một chữ nhìn thấy không phải lúc nào cũng là một đơn vị chuỗi

JavaScript biểu diễn chuỗi ở mức API bằng những **đơn vị mã UTF-16**. Vì vậy độ dài `String.length` không phải số byte UTF-8:

~~~js
console.log("A".length);  // 1
console.log("á".length);  // 1: dạng dựng sẵn
console.log("😀".length); // 2: hai code units UTF-16
~~~

Tuy nhiên, UTF-8 của emoji `😀` gồm **4 byte**, còn mã điểm Unicode của nó là một giá trị `U+1F600`.

| Cách đo | Ý nghĩa | API |
| --- | --- | --- |
| Đơn vị mã UTF-16 | Đơn vị trong JavaScript string. | `text.length` |
| Mã điểm Unicode | Số mã điểm, phân biệt với cặp surrogate của UTF-16. | `Array.from(text).length` |
| Byte UTF-8 | Số byte cần để mã hóa chuỗi ở UTF-8. | `new TextEncoder().encode(text).length` |
| Grapheme cluster | Nhóm ký tự được người dùng cảm nhận như một đơn vị nhìn thấy. | `Intl.Segmenter` khi hỗ trợ. |

### Ví dụ chữ có dấu kết hợp

~~~js
const text = "e\u0301"; // e + dấu sắc kết hợp

console.log(text.length);                         // 2 UTF-16 units
console.log(Array.from(text).length);             // 2 code points
console.log(new TextEncoder().encode(text).length); // 3 UTF-8 bytes

if (typeof Intl.Segmenter === "function") {
  const segmenter = new Intl.Segmenter("vi", {
    granularity: "grapheme"
  });
  console.log(Array.from(segmenter.segment(text)).length);
  // 1 grapheme cluster
}
~~~

Một emoji có nhiều thành phần nối nhau cũng có thể được người dùng nhìn như một biểu tượng duy nhất dù chứa nhiều mã điểm. Vì thế, khi giới hạn “20 ký tự” trong UX, ứng dụng cần định nghĩa rõ **ký tự theo cách nào**, còn khi server giới hạn số byte phải tính theo **byte thật của dữ liệu gửi**.

### Chỗ dễ gặp lỗi

Nếu hệ thống giới hạn tên tệp, nội dung tin nhắn hoặc kích thước cột theo **byte UTF-8**, không được lấy `text.length` rồi coi là byte. Nếu cắt chuỗi bằng chỉ số UTF-16 mà không chú ý ranh giới ký tự, có thể tách đôi các chuỗi surrogate hoặc cụm grapheme và gây lỗi hiển thị.

## 12. Biểu mẫu HTML và URL encoding

Ví dụ một form tìm kiếm tiếng Việt:

~~~html
<form action="/search" method="get">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" name="q" type="search" value="á">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Nếu giá trị gửi là `á`, byte UTF-8 của nó là:

~~~text
C3 A1
~~~

Khi biểu diễn thành một cặp query parameter theo cách mã hóa form URL-encoded, kết quả có thể là:

~~~text
q=%C3%A1
~~~

`%C3%A1` là cách viết **percent-encoding các byte**, không phải một bảng mã Unicode mới.

### Quan sát bằng JavaScript

~~~js
const params = new URLSearchParams({ q: "á" });

console.log(params.toString()); // q=%C3%A1
console.log(params.get("q"));   // á
~~~

| Khái niệm | Ví dụ | Tác dụng |
| --- | --- | --- |
| Nội dung Unicode | `á` | Chữ người dùng nhập. |
| Byte UTF-8 | `C3 A1` | Dạng byte mã hóa chữ đó. |
| Percent encoding | `%C3%A1` | Cách thể hiện byte trong URL. |
| Form parameter | `q=%C3%A1` | Cặp tên–giá trị đã mã hóa trong request. |

Trong form URL encoding, dấu cách có thể được biểu diễn bằng `+` và những ký tự khác có dạng percent-encoded theo quy tắc áp dụng. Đừng tự suy ra byte gửi từ cách chuỗi hiển thị trong ô nhập.

### GET và POST khác nhau ở đâu?

- `method="get"` thường đưa các cặp tên–giá trị đã mã hóa vào query string của URL.
- `method="post"` đưa dữ liệu gửi vào body theo kiểu mã hóa được chỉ định.
- `application/x-www-form-urlencoded` có quy tắc mã hóa cặp tên–giá trị.
- `multipart/form-data` phù hợp với tệp; dữ liệu tệp là byte theo định dạng của nó, **không được tự coi mọi byte là văn bản UTF-8**.
- Backend phải parse request đúng định dạng và kiểm tra dữ liệu nhận được.

HTML hiện đại sử dụng UTF-8 cho các biểu mẫu. Có thể gặp:

~~~html
<form method="get" action="/search" accept-charset="UTF-8">
  <label for="q2">Từ khóa</label>
  <input id="q2" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
~~~

Theo mô hình HTML hiện đại, `accept-charset` dùng giá trị UTF-8; không dùng nó để ép một bảng mã cũ tùy ý hoặc bù cho server giải mã sai. Với trang đã dùng UTF-8 nhất quán, thuộc tính đó thường **không cần khai báo thêm**.

**Lưu ý:** URL `/search` trong các ví dụ là đường dẫn minh họa. Để truy vấn hoạt động thật, server cần có endpoint và bộ xử lý đúng.

## 13. JSON, API và database có thể làm sai nội dung dù HTML đúng

Một ứng dụng có thể hiển thị nội dung tĩnh chính xác, nhưng dữ liệu lấy từ API lại sai.

Ví dụ HTML:

~~~html
<h1>Học tiếng Việt</h1>
<p id="course-title">Đang tải thông tin khóa học…</p>
~~~

JavaScript:

~~~js
const response = await fetch("/api/course");
const course = await response.json();
document.getElementById("course-title").textContent = course.title;
~~~

Nếu `course.title` vốn là `"Tiáº¿ng Viá»‡t"` do một lần import hoặc xử lý database sai, trang sẽ hiển thị chuỗi sai ấy **dù meta charset và HTTP response HTML đều đúng**.

### Đường đi dữ liệu

~~~text
Người dùng nhập "Học tiếng Việt"
           |
           v
Browser xây request theo định dạng form/API
           |
           v
Backend parse dữ liệu thành chuỗi
           |
           v
Driver / connection / database
           |
           v
Ứng dụng đọc và serialize JSON
           |
           v
Browser parse JSON thành JS string
           |
           v
textContent -> DOM -> font -> màn hình
~~~

### API JSON

Một response JSON thường có header:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

và body UTF-8:

~~~json
{
  "title": "Học HTML bằng tiếng Việt",
  "description": "Xây dựng trang web có ngữ nghĩa."
}
~~~

JSON trao đổi giữa hệ thống hiện đại sử dụng UTF-8. Không cần biến mọi chữ có dấu thành chuỗi `\uXXXX` chỉ để bảo vệ encoding; cả dạng escape hợp lệ và ký tự trực tiếp đều biểu diễn dữ liệu Unicode theo cú pháp JSON.

**Nhưng:** JSON parse đúng không chứng minh giá trị chuỗi không hỏng từ trước. Cần kiểm tra giá trị ở đầu nguồn, sau database, sau serialization và tại DOM.

### Database và kết nối

Đối với dữ liệu đa ngôn ngữ, cần kiểm tra:

1. Charset/collation của database, table và column khi hệ quản trị có cấu hình tương ứng.
2. Charset của **kết nối** từ ứng dụng/driver/ORM.
3. Các bước nhập CSV, sao chép, migration và xuất dữ liệu.
4. Cách API đọc và ghi Unicode, không tự chuyển đổi sang bảng mã hẹp.
5. Khả năng lưu các mã điểm ngoài ASCII/Latin, gồm emoji.

Trong MySQL, `utf8mb4` là một lựa chọn để lưu đầy đủ mã điểm Unicode, bao gồm các ký tự dùng 4 byte UTF-8. Đừng mặc định tên `utf8` trong mọi phiên bản/cấu hình MySQL có cùng ý nghĩa với `utf8mb4`; hãy kiểm tra môi trường thực tế.

### Không tự chuyển mã dữ liệu đã hỏng hàng loạt

Nếu database đã lưu `Tiáº¿ng Viá»‡t` thì response HTML UTF-8 hiện tại chỉ hiển thị **đúng chuỗi sai đó**.

Trước khi sửa dữ liệu lưu:

- Giữ bản sao chưa chỉnh.
- Xác định bước nào gây hỏng, và có chuyển mã một lần hay nhiều lần.
- Kiểm tra có U+FFFD hoặc dấu `?` đã thay mất thông tin hay không.
- Đối chiếu byte nguồn nếu còn.
- Thử thuật toán phục hồi trên dữ liệu mẫu, không áp dụng bừa cho toàn hệ thống.

Không có một lệnh chuyển mã chung bảo đảm phục hồi chính xác mọi trường hợp.

## 14. Font và glyph: bước cuối của việc hiển thị

Khi DOM đã có ký tự đúng, trình duyệt còn phải tìm glyph và sắp chữ. CSS mẫu:

~~~css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}
~~~

Quy tắc này chọn họ font và cho phép fallback, nhưng **không thay đổi byte HTML**.

### Nếu chữ biến thành ô vuông

1. Đọc `element.textContent` để xem giá trị DOM.
2. Nếu DOM đúng, xem **Computed styles** và font thực sự được trình duyệt sử dụng.
3. Thử tạm font hệ thống hoặc một font có glyph cho ngôn ngữ mục tiêu.
4. Kiểm tra request font trong **Network** có bị 404, lỗi CORS hoặc tải chậm không.
5. Thử chuỗi tương tự trên thiết bị khác với font có sẵn.
6. Với ngôn ngữ RTL, kiểm tra thêm `lang`/`dir` và cách bố trí dấu câu.

**Cần phân biệt:** font web tải lỗi có thể đổi kiểu chữ hoặc khiến ký tự thiếu glyph, nhưng nó không tự biến một mã điểm `á` trong DOM thành hai ký tự `Ã¡`.

### Khi cần hỗ trợ nhiều ngôn ngữ

~~~html
<p lang="vi">Chào mừng bạn.</p>
<p lang="en">Welcome!</p>
<p lang="ar" dir="rtl">مرحبا بكم</p>
~~~

UTF-8 giữ được tất cả mã điểm, `lang` mô tả ngôn ngữ, `dir` mô tả chiều cơ sở và font giúp vẽ glyph. Mỗi lớp phải làm đúng công việc của nó.

## 15. Quan sát byte bằng `TextEncoder` và `TextDecoder`

### 15.1. Mã hóa một chuỗi JavaScript thành UTF-8

~~~js
const encoder = new TextEncoder();
const bytes = encoder.encode("á");

console.log([...bytes]); // [195, 161]

const hex = [...bytes]
  .map((byte) => byte.toString(16).toUpperCase().padStart(2, "0"))
  .join(" ");

console.log(hex); // C3 A1
~~~

### 15.2. So sánh nhiều chuỗi

~~~js
const samples = ["A", "á", "ộ", "😀", "e\u0301"];

console.table(samples.map((text) => ({
  text,
  utf16Units: text.length,
  codePoints: Array.from(text).length,
  utf8Bytes: new TextEncoder().encode(text).length
})));
~~~

### 15.3. Giải mã byte bằng UTF-8

~~~js
const decoder = new TextDecoder("utf-8");
const bytes = new Uint8Array([0xC3, 0xA1]);

console.log(decoder.decode(bytes)); // á
~~~

### 15.4. Phát hiện byte không hợp lệ

~~~js
const invalid = new Uint8Array([0xC3, 0x28]);

console.log(new TextDecoder("utf-8").decode(invalid));
// Có ký tự thay thế ở nơi không giải mã được.

try {
  const strict = new TextDecoder("utf-8", { fatal: true });
  console.log(strict.decode(invalid));
} catch (error) {
  console.log("Không phải dữ liệu UTF-8 hợp lệ.");
}
~~~

Chế độ `fatal: true` có thể hữu ích nếu quy trình cần **từ chối byte UTF-8 không hợp lệ**. Nó không phải công cụ kiểm tra tính an toàn của tệp nhị phân, không thay thế validation và không thể tìm lại ký tự đã bị thay mất từ trước.

## 16. Ví dụ HTML hoàn chỉnh: quan sát ký tự và byte UTF-8

Lưu tài liệu dưới đây thành một file HTML **thực sự mã hóa UTF-8**. HTML cung cấp nội dung tiếng Việt, tiếng Anh, Ả Rập và một liên kết hướng dẫn ngay từ đầu. JavaScript chỉ bổ sung chức năng quan sát byte.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành UTF-8, mã điểm Unicode và lỗi chữ trong HTML.">
  <title>Thực hành UTF-8 trong HTML</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    label { display: block; margin-block: 1rem 0.25rem; }
    textarea {
      box-sizing: border-box;
      width: 100%;
      min-height: 6rem;
      font: inherit;
    }
    button { font: inherit; margin-block: 0.75rem; }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #888;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <header>
    <p>Thực hành module WEB_HTML</p>
  </header>

  <main>
    <h1>Kiểm tra UTF-8 và Unicode</h1>

    <p id="static-example">
      Tiếng Việt: á, ộ, Đ.
      English: Hello.
      Emoji: 😀.
    </p>
    <p><a href="#notes-title">Đến phần ghi nhớ</a></p>
    <p lang="ar" dir="rtl">العربية: مرحبا بكم</p>

    <section aria-labelledby="test-title">
      <h2 id="test-title">Kiểm tra một chuỗi</h2>
      <p id="input-help">
        Nhập tiếng Việt, tiếng Anh, emoji hoặc văn bản khác.
        Bản demo chỉ xử lý tại trình duyệt, không gửi dữ liệu.
      </p>

      <label for="text-input">Chuỗi cần kiểm tra</label>
      <textarea
        id="text-input"
        dir="auto"
        aria-describedby="input-help">á, ộ, 😀</textarea>

      <button type="button" id="inspect">
        Xem các byte UTF-8
      </button>

      <h3>Kết quả</h3>
      <pre id="output">
Chưa chạy kiểm tra. Nội dung chính vẫn đọc được khi JavaScript không chạy.
      </pre>
    </section>

    <section aria-labelledby="notes-title">
      <h2 id="notes-title">Điều cần ghi nhớ</h2>
      <ul>
        <li>Unicode xác định mã điểm ký tự.</li>
        <li>UTF-8 mã hóa mã điểm thành byte.</li>
        <li>Font vẽ glyph; lang và dir có vai trò riêng.</li>
      </ul>
    </section>
  </main>

  <script>
    const input = document.getElementById("text-input");
    const button = document.getElementById("inspect");
    const output = document.getElementById("output");
    const encoder = new TextEncoder();

    function hexBytes(text) {
      return [...encoder.encode(text)]
        .map((byte) => byte.toString(16)
          .toUpperCase().padStart(2, "0"))
        .join(" ");
    }

    function showCodePoints(text) {
      return Array.from(text, (character) => {
        return "U+" + character.codePointAt(0)
          .toString(16).toUpperCase().padStart(4, "0");
      }).join(" ");
    }

    button.addEventListener("click", () => {
      const text = input.value;
      const lines = [
        "document.characterSet: " + document.characterSet,
        "Đơn vị UTF-16: " + text.length,
        "Mã điểm Unicode: " + Array.from(text).length,
        "Byte UTF-8: " + encoder.encode(text).length,
        "Chuỗi mã điểm: " + showCodePoints(text),
        "Chuỗi byte hex: " + hexBytes(text),
        "Đã ở dạng NFC? " + (text.normalize("NFC") === text)
      ];
      output.textContent = lines.join("\n");
    });
  </script>
</body>
</html>
~~~

### Hướng dẫn chạy

1. Lưu tệp dưới dạng UTF-8 và mở trong trình duyệt hiện đại.
2. Xác nhận chữ `á`, `ộ`, `Đ` và `😀` hiển thị bình thường.
3. Mở DevTools, chạy `document.characterSet` để xem trình duyệt đang dùng mã hóa nào.
4. Nhập riêng `á`, bấm nút kiểm tra; số byte phải là **2**, các byte hex `C3 A1`.
5. Nhập riêng `😀`; số đơn vị UTF-16 là **2**, số mã điểm là **1**, số byte UTF-8 là **4**.
6. Thử `e` cộng dấu sắc kết hợp và đối chiếu `NFC` với bản dựng sẵn.
7. Tắt JavaScript rồi reload: các đoạn tiếng Việt và danh sách vẫn đọc được.
8. Tắt CSS: nội dung, heading, nhãn và nút vẫn ở thứ tự DOM có nghĩa.
9. Nếu phục vụ qua HTTP, xem Network → Headers để xác nhận charset không mâu thuẫn với file.

**Giới hạn ví dụ:** Trang này chỉ chẩn đoán nội dung ở phía client, không sửa byte hỏng và không gửi dữ liệu tới server. Việc hỗ trợ ký tự trên màn hình còn phụ thuộc font/glyph của môi trường thử nghiệm.

## 17. Những lỗi thường gặp và cách xử lý

| Lỗi hoặc nhận định | Vì sao chưa đúng? | Cách xử lý |
| --- | --- | --- |
| “Có `<meta charset="utf-8">` là file đã dùng UTF-8.” | Meta chỉ khai báo, không chuyển đổi byte đã lưu. | Kiểm tra encoding thật của file và lưu đúng UTF-8. |
| Đặt charset meta sau nhiều KB nội dung | Có thể không được phát hiện sớm theo quy tắc HTML. | Đặt ngay đầu head, trong 1.024 byte đầu. |
| Body UTF-8 nhưng header nói Windows-1252 | Trình duyệt có thể giải mã body theo mã hóa không phù hợp. | Sửa cấu hình server/proxy và byte đầu ra. |
| Thấy chuỗi `Ã¡` rồi chỉ thay font | Nhiều trường hợp là mojibake, dữ liệu/giải mã sai. | So sánh byte nguồn, HTTP header và giá trị DOM. |
| Thấy `�` rồi chỉ sửa CSS | U+FFFD có thể biểu thị nội dung đã bị mất khi decode. | Truy tìm nguồn, bản sao chưa hỏng và thời điểm thay thế. |
| Thấy ô vuông rồi đổi `charset` | Có thể DOM đúng nhưng font không có glyph. | Kiểm tra font, CSS và fallback font. |
| Đổi `lang="vi"` để chữa dấu | `lang` mô tả ngôn ngữ, không mã hóa byte. | Dùng UTF-8 đúng; đặt lang cho mục tiêu ngôn ngữ. |
| Đổi `dir="rtl"` để chữa chuỗi bị sai | `dir` chỉ giúp bố trí chiều văn bản. | Phân biệt lỗi bidirectional text và lỗi encoding. |
| Mã hóa toàn bộ tiếng Việt thành `&#...;` | Không cần nếu UTF-8 nhất quán, làm source khó sửa. | Viết Unicode trực tiếp, escape cú pháp HTML đúng ngữ cảnh. |
| Coi `text.length` là số byte UTF-8 | JavaScript đếm UTF-16 code units. | Dùng `TextEncoder` khi cần số byte. |
| Coi `Array.from(text).length` là số chữ nhìn thấy | Một grapheme cluster có thể gồm nhiều mã điểm. | Cân nhắc `Intl.Segmenter` khi cần đếm grapheme. |
| Hai chuỗi nhìn giống nhưng so sánh khác, coi là lỗi font | Có thể là NFC/NFD khác nhau. | Xem mã điểm và chính sách normalization. |
| Normalize mọi mật khẩu hoặc token | Có thể thay đổi dữ liệu cần giữ chính xác. | Chỉ normalize khi giao thức/thiết kế quy định. |
| Sửa meta HTML để chữa API trả chuỗi sai | Dữ liệu API đã hỏng từ trước không được meta HTML sửa. | Kiểm tra API, serialization, database và import. |
| Chèn dữ liệu người dùng bằng `innerHTML` không escape | Có nguy cơ chèn HTML/script ngoài ý muốn. | Dùng `textContent` hoặc escape đúng ngữ cảnh. |
| Chỉ test tiếng Anh không dấu | ASCII có thể đúng ngay cả khi Unicode sai. | Test tiếng Việt có dấu, emoji, dấu kết hợp, RTL. |
| Tin rằng HTTP header đúng là đủ | Body có thể chứa chuỗi đã hỏng hoặc được ghi bằng byte khác. | Đối chiếu header với dữ liệu và byte thực. |
| Sửa trực tiếp dữ liệu sản xuất bằng một quy tắc decode đoán mò | Có thể gây hỏng thêm những bản ghi vốn đúng. | Sao lưu, tìm nguồn lỗi, thử trên mẫu và xác minh từng trường hợp. |
| Trang không có nội dung khi JavaScript lỗi | Encoding đúng không thể tạo nội dung vốn thiếu trong HTML. | HTML-first: nội dung và link chính có sẵn, JS chỉ tăng cường. |

## 18. Bài tập thực hành

### Bài 1: Unicode và byte

Cho:

~~~text
A    → 41
á    → C3 A1
ộ    → E1 BB 99
😀   → F0 9F 98 80
~~~

**Yêu cầu:** Giải thích sự khác nhau giữa **mã điểm Unicode** và **byte UTF-8**. Vì sao không thể tính dung lượng chuỗi bằng cách lấy số ký tự nhìn thấy nhân với một số byte cố định?

### Bài 2: Xác định lỗi cấu hình HTML

File HTML lưu bằng UTF-8 nhưng có:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <title>Tiếng Việt</title>
  <!-- Phía trước meta có nhiều script và comment dài -->
  <meta charset="utf-8">
</head>
~~~

HTTP response:

~~~http
Content-Type: text/html; charset=windows-1252
~~~

**Yêu cầu:** Nêu hai điều cần sửa để trình duyệt nhận đúng mã hóa và giải thích tại sao chỉ sửa thẻ meta chưa đủ.

### Bài 3: Phân biệt lỗi font với lỗi giải mã

Trong trường hợp A, Console trả `element.textContent === "Ã¡"` trong khi dữ liệu dự kiến là `"á"`.

Trong trường hợp B, Console trả `element.textContent === "á"` nhưng màn hình hiển thị ô vuông.

**Yêu cầu:** Mỗi trường hợp nên ưu tiên kiểm tra tầng nào? Vì sao?

### Bài 4: Normalization

~~~js
const a = "\u00E9";
const b = "e\u0301";
~~~

**Yêu cầu:** Dự đoán:

1. `a === b`.
2. `new TextEncoder().encode(a).length`.
3. `new TextEncoder().encode(b).length`.
4. `a.normalize("NFC") === b.normalize("NFC")`.

Giải thích một tình huống không nên normalize dữ liệu tùy ý.

### Bài 5: Sửa một trang không khai báo encoding

Cho:

~~~html
<!doctype html>
<html>
<head>
  <title>Chào mừng</title>
</head>
<body>
  <h1>Học HTML bằng tiếng Việt</h1>
</body>
</html>
~~~

**Yêu cầu:** Thêm `lang` và `charset` đúng chỗ. Nêu ít nhất hai bước bên ngoài source HTML mà người triển khai vẫn phải làm.

### Bài 6: HTML references khác UTF-8 thế nào?

~~~html
<p>HTML &amp; CSS</p>
<p>&#225; và á</p>
<p>3 &lt; 5</p>
~~~

**Yêu cầu:** Các đoạn trên hiển thị gì? Vì sao `&#225;` và `á` có thể tạo cùng mã điểm trong DOM, nhưng khai báo charset vẫn cần đúng?

### Bài 7: Form và URL

Một trường tìm kiếm có `name="q"`. Người dùng nhập đúng một chữ `á`.

**Yêu cầu:** Với UTF-8 và form URL encoding, dự đoán query parameter. Phân biệt nội dung Unicode, byte UTF-8 và phần trăm trong URL.

### Bài 8: API chỉ hỏng dữ liệu động

Trang HTML tĩnh hiển thị `Tiếng Việt` đúng, nhưng chuỗi tiêu đề lấy từ API lại là `Tiáº¿ng Viá»‡t`.

**Yêu cầu:** Đề xuất ít nhất năm bước kiểm tra theo thứ tự hợp lý để xác định lỗi, từ HTTP response của API đến database và mã render DOM. Có nên sửa charset meta của trang ngay không?

### Bài 9: Đếm emoji

~~~js
const emoji = "😀";
~~~

**Yêu cầu:** Dự đoán `emoji.length`, `Array.from(emoji).length` và `new TextEncoder().encode(emoji).length`. Cho biết mỗi số đo điều gì.

### Bài 10: Trang vẫn có thể đọc khi script lỗi

Một trang có font tự tải từ mạng và JavaScript dựng toàn bộ nội dung bài học. HTML ban đầu chỉ có:

~~~html
<main>
  <p>Đang tải...</p>
</main>
~~~

**Yêu cầu:** Viết HTML thay thế chứa **tiêu đề**, **mô tả khóa học** và **liên kết đến bài học** bằng phần tử native. Thêm charset/lang đúng và giải thích vì sao chỉ có UTF-8 vẫn chưa bảo đảm khả năng dùng khi JavaScript không chạy.

## 19. Tự đối chiếu bài tập

**Bài 1:** Unicode gán mã điểm; UTF-8 mã hóa mã điểm thành 1–4 byte. Với bảng mẫu, `A` dùng 1 byte, `á` 2, `ộ` 3 và `😀` 4. Một grapheme có thể gồm nhiều mã điểm nên số byte càng không nhất thiết bằng số “chữ” nhìn thấy.

**Bài 2:** Đưa `<meta charset="utf-8">` lên đầu head, trong 1.024 byte đầu. Sửa HTTP response thành `Content-Type: text/html; charset=utf-8` và bảo đảm body thật là UTF-8. Header HTTP mâu thuẫn thường có ưu tiên hơn meta trong quá trình xác định encoding.

**Bài 3:** Với A, DOM đã chứa `Ã¡` nên ưu tiên kiểm tra **nguồn/giải mã**, ví dụ byte thực, API, database và header. Với B, DOM có `á` đúng nên kiểm tra **font/glyph và CSS**.

**Bài 4:** `a === b` là `false`; số byte UTF-8 lần lượt **2** và **3**; so sánh sau NFC là `true`. Không tự ý normalize mật khẩu, token hoặc dữ liệu dùng chữ ký/so sánh byte chính xác nếu giao thức không yêu cầu.

**Bài 5 – một phương án:**

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Chào mừng</title>
</head>
<body>
  <main>
    <h1>Học HTML bằng tiếng Việt</h1>
  </main>
</body>
</html>
~~~

Bên ngoài HTML phải lưu tệp thực bằng UTF-8 và kiểm tra HTTP header/body của server hoặc proxy khi phục vụ qua mạng.

**Bài 6:** Nội dung hiển thị là `HTML & CSS`, `á và á`, `3 < 5`. HTML parser biến character references thành các mã điểm Unicode. Tuy nhiên những ký tự Unicode viết trực tiếp trong byte file vẫn cần được giải mã theo đúng bảng mã, và các phần khác của tài liệu vẫn phải được xử lý nhất quán.

**Bài 7:** `á` dạng dựng sẵn có UTF-8 `C3 A1`, percent encoding `%C3%A1`, cặp query là `q=%C3%A1`. Đây là các cách biểu diễn cùng dữ liệu ở các tầng khác nhau.

**Bài 8:** Một lộ trình: (1) xem Network response và header của API, (2) xem dữ liệu JSON trả về đã chứa chuỗi hỏng chưa, (3) xem giá trị server trước serialization, (4) kiểm tra driver/charset kết nối database, (5) đối chiếu bản ghi và lịch sử import, (6) xem code client có tự decode hoặc chèn dữ liệu sai không. Vì HTML tĩnh đúng, không nên bắt đầu bằng cách sửa thẻ meta của trang.

**Bài 9:** Kết quả lần lượt **2**, **1**, **4**: hai đơn vị mã UTF-16 trong JavaScript, một mã điểm Unicode và bốn byte UTF-8.

**Bài 10 – một phương án:**

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Khóa học HTML</title>
</head>
<body>
  <main>
    <h1>Học HTML cơ bản</h1>
    <p>Tìm hiểu cấu trúc tài liệu, liên kết và biểu mẫu HTML.</p>
    <a href="/lessons/html-intro">Bắt đầu bài học</a>
  </main>
</body>
</html>
~~~

Trang vẫn có nội dung và liên kết khi JS không chạy. Khai báo UTF-8 giúp giải mã văn bản đúng, nhưng **không thể tự tạo nội dung mà HTML ban đầu không có**. Đường dẫn `/lessons/html-intro` cần thực sự tồn tại trong ứng dụng.

## 20. Checklist trước khi xuất bản

- [ ] Tệp HTML được **lưu bằng UTF-8 thật**, không chỉ gắn meta.
- [ ] `<meta charset="utf-8">` ở đầu `<head>` và trong **1.024 byte đầu** của tài liệu.
- [ ] HTTP `Content-Type` và byte response không mâu thuẫn mã hóa.
- [ ] Không dựa vào BOM hoặc meta để sửa dữ liệu đã hỏng trong một tầng trước đó.
- [ ] Nội dung chính tiếng Việt có `<html lang="vi">`; các đoạn khác được đánh dấu ngôn ngữ khi phù hợp.
- [ ] `dir` được dùng khi cần chiều cơ sở RTL/LTR, không bị nhầm với mã hóa ký tự.
- [ ] Đã thử văn bản tiếng Việt có dấu, emoji, dấu kết hợp và ít nhất một đoạn đa ngôn ngữ.
- [ ] Khi gặp chuỗi `Ã¡` hoặc `�`, đã kiểm tra byte, header, DOM và nguồn dữ liệu.
- [ ] Khi DOM đúng nhưng màn hình có ô vuông, đã kiểm tra font/glyph thực tế.
- [ ] Không biến toàn bộ văn bản Unicode thành HTML character references không cần thiết.
- [ ] Chuỗi người dùng được escape/encode theo đúng ngữ cảnh HTML; không ghép bừa vào `innerHTML`.
- [ ] Phân biệt **UTF-16 code units**, **Unicode code points**, **grapheme clusters** và **UTF-8 bytes** khi đếm/cắt chuỗi.
- [ ] Nếu dùng NFC/NFD, có chính sách rõ và không tự normalize mật khẩu/token ngoài giao thức.
- [ ] Các biểu mẫu GET/POST và parser backend xử lý Unicode theo đúng định dạng dữ liệu.
- [ ] API JSON, database, driver, thao tác import/export và quy trình lưu trữ không chuyển mã sai.
- [ ] Với hệ quản trị dữ liệu hỗ trợ nhiều charset, đã kiểm tra lưu đủ Unicode, gồm emoji khi cần.
- [ ] Đã kiểm tra header từ server/proxy/CDN, không chỉ file ở máy phát triển.
- [ ] Đã dùng DevTools Network, Console, `document.characterSet` và `TextEncoder` để đối chiếu.
- [ ] Nội dung quan trọng, heading, liên kết và biểu mẫu cơ bản không phụ thuộc hoàn toàn vào CSS/JS.
- [ ] Khi tài nguyên tải chậm hoặc lỗi, người dùng vẫn đọc được nội dung cốt lõi và biết cách tiếp tục.
- [ ] Không nhầm việc trang dùng UTF-8 đúng với việc dữ liệu nhập vào đã được xác thực hoặc an toàn.

**Ghi nhớ:** **Unicode xác định các mã điểm ký tự; UTF-8 xác định cách mã hóa chúng thành byte.** Muốn tiếng Việt hiển thị đúng, hãy kiểm tra cả đường đi từ **file nguồn → HTTP → giải mã → DOM → font**, và từ **form/API → server → database → response**. `<meta charset="utf-8">` là nền tảng quan trọng nhưng không thay thế việc lưu tệp đúng, cấu hình server nhất quán, kiểm tra dữ liệu động và thiết kế HTML có ngữ nghĩa để trang vẫn dùng được khi tài nguyên tải chậm hoặc gặp lỗi.
