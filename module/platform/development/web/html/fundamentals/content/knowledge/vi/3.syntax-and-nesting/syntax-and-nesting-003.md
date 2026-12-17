# Phần tử rỗng và cách viết không gây hiểu nhầm với cú pháp XML

Trong HTML, có những phần tử được khai báo bằng **một thẻ mở duy nhất** và không có nội dung con trong cú pháp HTML, ví dụ `<img>`, `<br>`, `<input>`. Chúng được gọi là **phần tử rỗng** (*void elements*). Dễ nhầm chúng với cách viết “tự đóng” `<tag />` của XML/XHTML, nhưng hai cơ chế **không giống nhau**. Sự nhầm lẫn có thể dẫn đến đường dẫn ảnh bị sai, phần tử bị lồng ngoài ý muốn hoặc trình duyệt tạo DOM khác với cấu trúc tác giả dự định.

Bài học nằm trong chương **Cú pháp và lồng phần tử** của mô-đun **WEB_HTML**. Chủ đề được đặt trong mục tiêu rộng hơn: viết HTML đúng ngữ nghĩa, dễ tiếp cận, để trình duyệt phân tích thành DOM chính xác và nội dung vẫn dùng được khi CSS, JavaScript hoặc ảnh tải chậm hay gặp lỗi.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của *void element* trong cú pháp `text/html` và liệt kê những phần tử rỗng thông dụng.
- Phân biệt **phần tử rỗng** với **phần tử có nội dung đang để trống**; biết trường hợp nào cần thẻ đóng.
- Viết `img`, `br`, `hr`, `input`, `meta`, `link`, `source`, `wbr` và các phần tử khác mà không thêm thẻ kết thúc giả.
- Giải thích dấu `/` trước `>` trong HTML và sự khác biệt khi phân tích tài liệu XML/XHTML.
- Nhận biết lỗi `<div />`, `<script />` và `src=.../>`; dự đoán ảnh hưởng đến cây DOM.
- Viết mã nguồn dễ đọc và truy cập được, đặc biệt cho ảnh, ô nhập liệu, xuống dòng và tài nguyên thay thế.
- Sử dụng Developer Tools và các bài tập để kiểm tra HTML nguồn, DOM sau phân tích và trường hợp không tải tài nguyên.

## 2. Phần tử rỗng (void element) là gì?

Trong cú pháp HTML, **phần tử rỗng là phần tử có mô hình nội dung không cho phép nội dung con trong mã HTML và không có thẻ đóng**. Ví dụ:

~~~html
<p>
  Tài liệu có một hình minh họa:
  <img src="hinh/so-do.png" alt="Sơ đồ ba bước đăng ký">
</p>

<p>Dòng thứ nhất<br>Dòng thứ hai</p>

<hr>

<label for="ho-ten">Họ tên</label>
<input id="ho-ten" name="hoTen" type="text">
~~~

Các phần tử `img`, `br`, `hr` và `input` là phần tử rỗng. Ngược lại, `p` và `label` chứa nội dung nên có thẻ đóng trong ví dụ. `hr` không phải thẻ “vẽ đường kẻ bất kỳ”: nó thể hiện **ngắt chủ đề** giữa các đoạn nội dung.

**Đừng hiểu “rỗng” là luôn vô nghĩa.** Một `img` có thể truyền tải thông tin quan trọng qua ảnh và `alt`; một `input` có thể là điều khiển chính của biểu mẫu; `meta` mô tả siêu dữ liệu; `source` giúp trình duyệt chọn tài nguyên phù hợp. Chúng không chứa các nút HTML con, nhưng vẫn có **ngữ nghĩa, thuộc tính và hành vi**.

### 2.1. Danh sách các phần tử rỗng của HTML

| Phần tử | Vai trò điển hình | Vị trí/bối cảnh thường gặp |
| --- | --- | --- |
| `area` | Xác định vùng có thể nhấp trong bản đồ ảnh. | Bên trong `map`. |
| `base` | Thiết lập URL cơ sở/đích mặc định cho các liên kết tương đối. | Trong `head`; cần cân nhắc tác động toàn trang. |
| `br` | Ngắt dòng có ý nghĩa trong văn bản. | Trong địa chỉ, thơ hoặc các dòng cần giữ riêng. |
| `col` | Khai báo đặc điểm của cột bảng. | Trong `colgroup`. |
| `embed` | Nhúng nội dung/tài nguyên bên ngoài. | Trong `body` khi có nhu cầu nhúng phù hợp. |
| `hr` | Biểu thị chuyển chủ đề giữa các phần nội dung. | Giữa các đoạn/phần có ngữ cảnh. |
| `img` | Nhúng hình ảnh. | Trong nội dung, thường có `src` và `alt`. |
| `input` | Tạo điều khiển nhập liệu. | Trong biểu mẫu hoặc vùng tương tác phù hợp. |
| `link` | Liên kết tài liệu với tài nguyên/quan hệ bên ngoài, ví dụ CSS. | Thường trong `head`. |
| `meta` | Khai báo siêu dữ liệu, charset, viewport và các giá trị khác. | Trong `head`. |
| `param` | Khai báo tham số cho `object` trong mã cũ. | Phần tử *legacy*; không khuyến khích dùng cho nội dung mới. |
| `source` | Đưa nguồn ứng viên cho `picture`, `audio` hoặc `video`. | Con của phần tử media phù hợp. |
| `track` | Khai báo phụ đề, chương hoặc bản mô tả theo thời gian cho media. | Trong `audio`/`video`. |
| `wbr` | Đề xuất vị trí có thể ngắt một từ/chuỗi dài. | Bên trong văn bản dòng. |

**Tổng cộng: 14 tên phần tử** trong danh sách void của HTML. Nên nhận diện cả những tên ít dùng như `area`, `col` và `embed`, nhưng bài tập thực tế chủ yếu xoay quanh `img`, `input`, `meta`, `link`, `br`, `hr`, `source` và `wbr`.

Một số phần tử cũ, không chuẩn hoặc ít gặp có cú pháp đặc biệt trong tài liệu lịch sử. Đừng tự mở rộng danh sách void dựa vào cảm giác rằng “thẻ này không có chữ bên trong”.

### 2.2. “Đang rỗng” không phải “phần tử rỗng”

~~~html
<!-- Không có nội dung ngay lúc này, nhưng vẫn là phần tử thường -->
<div></div>
<p></p>
<span></span>
<button type="button"></button>
<script></script>

<!-- Phần tử rỗng: không có thẻ đóng -->
<br>
<img src="hinh/icon.svg" alt="">
<input type="checkbox" name="nhanTin">
~~~

`div`, `p`, `span`, `button` và `script` **không trở thành void** chỉ vì đang không chứa chữ hoặc nút con. Chúng có mô hình nội dung và quy tắc thẻ đóng riêng; trong mã dễ bảo trì, nên dùng thẻ đóng tường minh cho các phần tử đó khi phù hợp.

`<textarea></textarea>`, `<select></select>` và `<picture></picture>` cũng không phải void dù có thể đang để trống. Đặc biệt, `script` phải được kết thúc đúng bằng `</script>` trong tài liệu HTML khi dùng một thẻ `script` thông thường.

### 2.3. Cần phân biệt với khai báo và chú thích

~~~html
<!doctype html>
<!-- Đây là chú thích của tài liệu. -->
<meta charset="utf-8">
~~~

`<!doctype html>` là **khai báo doctype**, không phải một phần tử HTML. `<!-- ... -->` là **chú thích**, không phải phần tử. Việc chúng không có cặp thẻ mở/đóng như `<p>...</p>` không làm chúng thành void elements.

## 3. Cách viết đúng trong tài liệu text/html

### 3.1. Thẻ rỗng không có thẻ đóng

~~~html
<!-- Nên dùng trong cú pháp HTML -->
<img src="anh/hoa.jpg" alt="Bông hoa trắng">
<br>
<hr>
<input type="email" id="email" name="email">
<meta charset="utf-8">
<link rel="stylesheet" href="giao-dien.css">
~~~

Không viết:

~~~html
<!-- Sai cú pháp/không phù hợp trong HTML -->
<img src="anh/hoa.jpg" alt="Bông hoa trắng"></img>
<br></br>
<input type="email" name="email"></input>
~~~

Một số trình duyệt có quy tắc khôi phục đặc biệt khi gặp thẻ đóng không hợp lệ. Chẳng hạn `</br>` có thể bị xử lý theo quy tắc tương đương một thẻ `br` mới, dẫn đến nhiều ngắt dòng hơn bạn tưởng. **Không dựa vào hành vi sửa lỗi của trình duyệt để viết HTML.**

### 3.2. Có được viết dấu gạch chéo cuối thẻ không?

Bạn có thể gặp kiểu:

~~~html
<img src="anh/hoa.jpg" alt="Bông hoa trắng" />
<br />
<hr />
<input type="text" name="tuKhoa" />
~~~

Trong tài liệu được phân tích theo **cú pháp HTML (`text/html`)**, dấu `/` ở cuối thẻ mở của **void element** được chấp nhận về mặt cú pháp nhưng **không mang ý nghĩa tự đóng như XML**; phần tử vốn đã không có thẻ đóng. Hai cách viết:

~~~html
<br>
<br />
~~~

đều là hai **thẻ `br` độc lập**. Dấu `/` không làm ngắt dòng “an toàn hơn” hoặc tạo thêm tính năng nào. Trong tài liệu HTML hiện đại, **có thể chọn cách không thêm dấu `/`** để tránh nhầm quy tắc HTML với XML. Nếu dự án có quy ước khác, điều quan trọng là đội ngũ hiểu đúng cơ chế và luôn dùng dấu nháy cho thuộc tính có giá trị.

Đừng hiểu rằng mọi thẻ trong HTML đều có thể thêm `/` để đóng ngay: điều này **sai** với `div`, `p`, `script`, `textarea`, `button` và các phần tử không rỗng.

### 3.3. Bẫy nguy hiểm: dấu / có thể dính vào giá trị không đặt trong ngoặc

~~~html
<!-- Dễ gây lỗi vì giá trị src không được đặt trong dấu nháy -->
<img src=anh/logo.svg/>

<!-- Tốt hơn, rõ ràng -->
<img src="anh/logo.svg">

<!-- Nếu giữ kiểu có slash, vẫn nên dùng dấu nháy -->
<img src="anh/logo.svg" />
~~~

Trong ví dụ đầu, vì giá trị `src` **không được bao bằng dấu nháy**, ký tự `/` trước `>` có thể trở thành **một phần của giá trị thuộc tính**, khiến URL thực tế là `anh/logo.svg/` thay vì `anh/logo.svg`. Trình duyệt có thể yêu cầu sai đường dẫn và ảnh không hiển thị.

Quy tắc thực tế:

- Đặt giá trị URL trong `"..."`, đặc biệt khi bạn dùng đường dẫn, tham số truy vấn hoặc ký tự đặc biệt.
- Kiểm tra URL thực tế trong Developer Tools, không chỉ nhìn chuỗi nguồn.
- Trong `text/html`, nếu không cần phong cách XML, **bỏ hẳn dấu `/` cuối thẻ rỗng** là lựa chọn dễ hiểu.

### 3.4. Thuộc tính vẫn có giá trị và phải viết đúng

`void` chỉ nói về **mô hình nội dung**. Thuộc tính của thẻ rỗng vẫn có ngữ nghĩa:

~~~html
<img
  src="hinh/thanh-vien.jpg"
  alt="Một nhóm bạn đang đọc sách quanh bàn"
  width="640"
  height="420"
>

<label for="nhan-thong-bao">
  <input id="nhan-thong-bao" type="checkbox" name="nhanThongBao">
  Nhận thông báo học tập
</label>
~~~

Ảnh dùng `alt` phù hợp ngữ cảnh; checkbox có nhãn mô tả bằng `label`. Không cần (và không được trong cú pháp HTML) bọc chữ của nhãn vào một thẻ đóng `</input>`. Chữ hiển thị nằm trong `label`, **không phải bên trong `input`**.

## 4. Vì sao không được tự đóng một phần tử bình thường?

### 4.1. div /> không tương đương div></div

~~~html
<!-- Sai: div không phải void element -->
<div class="khung" />

<p>Nội dung theo sau.</p>
~~~

Với tài liệu `text/html`, bộ phân tích HTML **không dùng dấu `/` trên một phần tử HTML không rỗng thông thường để đóng nó**. Dấu tự đóng có thể bị bỏ qua; `div` vẫn được mở, vì vậy đoạn `p` sau nó có thể trở thành phần tử con của `div` cho đến khi có thẻ kết thúc tương ứng hoặc quy tắc sửa cây khác can thiệp.

Viết đúng:

~~~html
<div class="khung"></div>

<p>Nội dung theo sau.</p>
~~~

Hoặc, nếu đoạn văn phải thực sự nằm trong vùng chứa:

~~~html
<div class="khung">
  <p>Nội dung nằm trong vùng chứa.</p>
</div>
~~~

Trong hai trường hợp đúng, thẻ đóng `</div>` nói rõ điểm kết thúc vùng chứa, giúp người đọc mã nguồn và trình duyệt hiểu cùng một cấu trúc.

### 4.2. Script tự đóng đặc biệt dễ gây lỗi

~~~html
<!-- Sai trong text/html: không dùng cú pháp tự đóng cho script -->
<script src="app.js" />

<main>
  <h1>Trang chủ</h1>
</main>
~~~

`script` **không phải void element**, ngay cả khi phần tử chỉ có thuộc tính `src` và không có đoạn mã inline. Trong HTML, trình phân tích có thể tiếp tục coi nội dung sau thẻ mở là văn bản thuộc `script` cho đến khi gặp `</script>` thích hợp. Kết quả là `main` hoặc tiêu đề tiếp theo có thể không trở thành DOM như tác giả tưởng.

Viết đúng:

~~~html
<script src="app.js"></script>
<main>
  <h1>Trang chủ</h1>
</main>
~~~

`app.js` ở đây là tên tệp minh họa, chỉ tải được nếu tệp đó tồn tại và đường dẫn đúng. Viết thẻ đóng đúng không thay thế cho việc kiểm tra URL script hoặc xử lý lỗi tải tài nguyên.

### 4.3. Các ví dụ khác không được tự đóng trong HTML

~~~html
<!-- Sai mục đích: đều không phải void -->
<textarea name="ghiChu" />
<button type="button" />
<iframe src="trang-nhung.html" />
<video src="video.mp4" />
<custom-card />

<!-- Cách viết rõ ràng theo cặp thẻ -->
<textarea name="ghiChu"></textarea>
<button type="button">Gửi</button>
<iframe src="trang-nhung.html" title="Tài liệu được nhúng"></iframe>
<video src="video.mp4" controls></video>
<custom-card></custom-card>
~~~

Một số thẻ trên có quy tắc phân tích nội dung đặc biệt, nên hậu quả của `/>` có thể khác nhau theo từng phần tử. Điểm chung là: **không coi chúng là thẻ tự đóng hợp lệ theo cú pháp HTML**.

Nếu chỉ muốn vùng chứa trống, viết cặp thẻ đầy đủ. Nếu muốn một phần tử nội dung thay thế trong khi media tải lỗi, dùng nội dung fallback **trong phần tử có cặp thẻ** ở vị trí cho phép, không dùng dấu `/` để thay.

### 4.4. Khi nội dung phía sau bị “nuốt”

Một dấu `/>` sai có thể làm DOM lệch so với mong đợi. Ví dụ script không đóng đúng có thể khiến trình duyệt xử lý chuỗi `<main>` như nội dung văn bản của `script` thay vì tạo phần tử `main`. Một `<div/>` lại có thể tạo vùng chứa bao trùm các phần tử phía sau. Đây là hai kiểu lỗi khác nhau nhưng đều xuất phát từ giả định sai rằng dấu `/` có chức năng đóng thẻ bình thường.

**Cách chẩn đoán:** kiểm tra **View Source** để xem mã đã viết, kiểm tra **Elements** để xem DOM thực tế, sau đó sửa thẻ nguồn. Không nên “sửa tạm” bằng CSS khi cấu trúc HTML đã sai.

## 5. HTML khác XML/XHTML ở điểm nào?

### 5.1. XML có cú pháp thẻ tự đóng thực sự

Trong XML, một phần tử không có nội dung có thể được viết bằng **thẻ tự đóng**:

~~~xml
<item />
~~~

Cách trên có ý nghĩa tương đương cặp:

~~~xml
<item></item>
~~~

XML yêu cầu tài liệu **well-formed**: các thẻ phải lồng đúng, tên thẻ phân biệt chữ hoa/chữ thường, giá trị thuộc tính phải được đặt trong dấu nháy, và phần tử phải được kết thúc thích hợp. HTML có quy tắc phân tích và phục hồi lỗi riêng; **đừng chuyển suy luận từ XML sang HTML chỉ bằng hình thức `/>`**.

### 5.2. XHTML là HTML viết theo cú pháp XML

Trong một tài liệu XHTML được phục vụ và phân tích theo XML, ví dụ với media type `application/xhtml+xml`, cấu trúc phải tuân theo XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
  <head>
    <title>Ví dụ XHTML</title>
  </head>
  <body>
    <p>Dòng đầu<br />Dòng sau</p>
    <img src="anh/logo.png" alt="Biểu tượng minh họa" />
  </body>
</html>
~~~

Trong tài liệu XML, `<br />` và `<img ... />` **thực sự tự đóng**. Nhưng cũng có thể viết cặp thẻ rỗng theo cú pháp XML trong những điều kiện hợp lệ. Điểm khác biệt là **bộ phân tích XML**, không phải vì nhìn thấy chuỗi `xmlns` hoặc vì tên tệp có đuôi `.xhtml` mà tự động xác định cách tài liệu được xử lý.

**Bộ phân tích được chọn theo cách tài liệu được phục vụ/xử lý (đặc biệt media type), không phải theo thói quen gõ dấu `/`.** Một tệp có `<!doctype html>`, được phục vụ dưới dạng `text/html`, vẫn tuân theo quy tắc phân tích HTML dù bạn viết nhiều thẻ `<img />`.

### 5.3. Bảng so sánh cách viết

| Vấn đề | HTML (`text/html`) | XML/XHTML |
| --- | --- | --- |
| Thẻ tự đóng `<item />` cho phần tử tùy ý | Không đóng phần tử HTML bình thường như `div`. | Đóng phần tử ngay theo cú pháp XML. |
| `<br>` | Đúng, vì `br` là void. | Không phải XML well-formed nếu không có phần kết thúc. |
| `<br />` | Được chấp nhận; dấu `/` không có vai trò đóng thêm. | Hợp lệ, thực sự tự đóng. |
| `<div />` | Không được hiểu là `<div></div>`. | Hợp lệ về mặt cú pháp XML đối với phần tử rỗng (khi tên/namespace đúng). |
| `<script src="x.js" />` | Không dùng trong HTML; `script` cần thẻ đóng. | Cú pháp XML có thể tự đóng một phần tử rỗng khi phù hợp với mô hình/ứng dụng. |
| Tên thẻ HTML có chữ hoa | Bộ phân tích HTML thường xử lý tên phần tử HTML không phân biệt chữ hoa ASCII. | XML phân biệt chữ hoa/chữ thường. |
| HTML sai lồng thẻ | Trình duyệt có cơ chế sửa lỗi theo quy tắc HTML. | XML yêu cầu well-formed và lỗi có thể khiến quá trình phân tích dừng. |

**Thực hành trong mô-đun WEB_HTML:** khi viết website thông thường phục vụ dưới dạng `text/html`, dùng quy tắc HTML cho phần tử rỗng và cặp thẻ rõ ràng cho phần tử khác. Nếu dự án thực sự dùng XHTML/XML, hãy tuân thủ toàn bộ quy tắc XML, không chỉ sao chép dấu `/`.

## 6. Ngoại lệ cần biết: SVG và MathML trong tài liệu HTML

HTML có thể chứa **nội dung ngoại ngữ cú pháp** (*foreign content*) như SVG và MathML. Khi phân tích trong vùng SVG/MathML, dấu `/>` có thể mang **ý nghĩa tự đóng thật** đối với những phần tử thích hợp.

### 6.1. Ví dụ SVG hợp lệ trong HTML

~~~html
<svg viewBox="0 0 120 60" role="img" aria-labelledby="mo-ta-bieu-tuong">
  <title id="mo-ta-bieu-tuong">Biểu tượng hình tròn màu xanh</title>
  <circle cx="30" cy="30" r="18" fill="blue" />
</svg>
~~~

`circle` là **phần tử SVG**, không phải HTML void element. Trong vùng SVG, cú pháp `<circle ... />` có ý nghĩa tự đóng phù hợp. Phần tử `svg` vẫn có thẻ đóng vì nó chứa `title` và `circle`. `title` trong SVG cung cấp tên cho đồ họa qua quan hệ `aria-labelledby` ở ví dụ.

Không suy ra rằng vì `<circle />` hoạt động, `<div />` ở ngoài `svg` cũng tự đóng. Chúng được xử lý theo **ngữ cảnh phân tích khác nhau**.

### 6.2. Ví dụ MathML

~~~html
<math xmlns="http://www.w3.org/1998/Math/MathML">
  <mi>x</mi>
  <mo>=</mo>
  <mn>2</mn>
</math>
~~~

MathML dùng cấu trúc phần tử riêng. Trong vùng foreign content phù hợp, quy tắc phân tích và dấu tự đóng khác với phần tử HTML bình thường. Không cần cố biến mọi phần tử MathML thành thẻ `/>`; nội dung toán học trong ví dụ được viết với cặp thẻ để thể hiện rõ các ký hiệu.

**Nhớ:** tên `svg` và `math` không thuộc danh sách 14 HTML void elements.

## 7. Lồng phần tử và DOM khi gặp phần tử rỗng

### 7.1. Một img đứng giữa đoạn văn

~~~html
<p>
  Đây là nhãn minh họa
  <img src="hinh/dau-sao.png" alt="Ngôi sao">
  và đây là phần chữ tiếp theo.
</p>
~~~

`img` không mở một vùng chứa cho phần chữ “và đây là phần chữ tiếp theo”. Đoạn chữ tiếp tục thuộc `p`. Để nhấn mạnh nội dung liên quan đến hình, có thể dùng `figure` và `figcaption` ở một vị trí thích hợp khác; `figure` **không phải void**.

~~~html
<figure>
  <img src="hinh/ban-do.png" alt="Sơ đồ ba khu vực của tòa nhà">
  <figcaption>Hình minh họa sơ đồ bố trí khu vực.</figcaption>
</figure>
~~~

Chú thích **không** nằm trong `img` mà là phần tử anh em được nhóm bên trong `figure`.

### 7.2. source rỗng, picture không rỗng

~~~html
<picture>
  <source srcset="hinh/phong-doc.webp" type="image/webp">
  <img src="hinh/phong-doc.jpg" alt="Không gian phòng đọc">
</picture>
~~~

`source` và `img` đều là void elements; `picture` không phải. Các `source` đưa những nguồn ứng viên cho trình duyệt; phần tử `img` vẫn cần thiết để cung cấp hình, văn bản thay thế và phần hiển thị của hình trong mô hình `picture`. Khi một nguồn `source` lỗi, không tự giả định trình duyệt chắc chắn thử các nguồn khác như một hệ thống retry: **lựa chọn nguồn** và **khôi phục lỗi mạng** là những cơ chế khác nhau.

### 7.3. col rỗng, colgroup không rỗng

~~~html
<table>
  <caption>Số lượt đăng ký (dữ liệu minh họa)</caption>
  <colgroup>
    <col>
    <col>
  </colgroup>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Lượt đăng ký</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Sáng</th><td>12</td></tr>
    <tr><th scope="row">Chiều</th><td>9</td></tr>
  </tbody>
</table>
~~~

`col` là void, còn `colgroup` có cặp thẻ. Tương tự, `area` là void nhưng `map` không phải; `track` là void nhưng `video` vẫn có thẻ đóng.

### 7.4. void element không phải vùng chứa

Không viết nội dung “ở trong” `input` hoặc `img`:

~~~html
<!-- Không hợp lệ: img không có nội dung con trong HTML -->
<img src="hinh/so-do.png">Sơ đồ ba bước</img>

<!-- Đúng: alt và chú thích đặt ở vị trí phù hợp -->
<figure>
  <img src="hinh/so-do.png" alt="Sơ đồ ba bước đăng ký">
  <figcaption>Quy trình đăng ký gồm ba bước.</figcaption>
</figure>
~~~

Dù JavaScript DOM API có thể thao tác cây theo những cách không tương ứng với cú pháp HTML hợp lệ, không dùng khả năng sửa DOM đó để biện minh cho nội dung con của một void element trong mã HTML. Các thao tác tuần tự hóa/đọc lại HTML cũng có thể tạo khác biệt không mong muốn.

## 8. Ý nghĩa, trợ năng và khả năng sử dụng khi tài nguyên lỗi

Viết đúng cú pháp là **điều kiện cần**, chưa đủ để tạo một trang dễ tiếp cận. Những phần tử rỗng thường mang thông tin đặc biệt quan trọng:

### 8.1. img phải có văn bản thay thế phù hợp

~~~html
<!-- Hình mang thông tin -->
<img
  src="hinh/phong-hoc.jpg"
  alt="Phòng học có hai dãy bàn và lối đi chính giữa"
  width="800"
  height="480"
>

<!-- Hình chỉ trang trí -->
<img src="hinh/hoa-van.svg" alt="">
~~~

`alt` của ảnh thông tin cần truyền đạt điều thiết yếu theo ngữ cảnh. Ảnh thuần trang trí dùng `alt=""`. Nếu ảnh chỉ là một phần trang trí nằm cạnh chữ liên kết đã đầy đủ, tránh lặp tên không cần thiết.

**Nếu URL ảnh lỗi**, `alt` không phải cam kết rằng mọi trình duyệt sẽ luôn hiển thị câu chữ này trên màn hình theo cùng kiểu. Vì thế số liệu, hướng dẫn hoặc nội dung ra quyết định quan trọng nên còn nằm trong văn bản HTML gần ảnh.

### 8.2. input cần có nhãn

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa cần tìm</label>
  <input id="tu-khoa" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

`input` không có thẻ đóng; `label` có cặp thẻ và liên hệ với ô nhập qua `for`/`id`. `button` cũng **không phải void**, vì nó chứa chữ “Tìm kiếm”.

Đường dẫn `/tim-kiem` chỉ hoạt động nếu website triển khai nơi xử lý tìm kiếm. Một biểu mẫu có HTML đúng vẫn cần backend hoặc tuyến hợp lệ để hoàn thành nhiệm vụ. Khi có xử lý `GET` thật, biểu mẫu có thể hoạt động mà không cần JavaScript.

### 8.3. br không thay thế p, hr không thay thế border CSS

~~~html
<!-- br phù hợp khi cần tách hai dòng của một địa chỉ -->
<address>
  Thư viện cộng đồng<br>
  Đường số 1, Khu A
</address>

<!-- p phù hợp với các đoạn văn mang ý riêng -->
<p>Thư viện mở cửa lúc 8 giờ.</p>
<p>Người tham dự đăng ký tại quầy.</p>
~~~

Dùng nhiều `<br><br><br>` để tạo khoảng cách giữa các đoạn là sai mục đích. Khoảng cách trình bày nên dùng CSS; các ý đoạn riêng dùng `p`. `hr` diễn đạt ngắt chủ đề, không nên dùng chỉ vì muốn có một đường kẻ trang trí. Nếu cần đường viền, dùng CSS `border`.

### 8.4. wbr là cơ hội ngắt dòng, không bảo đảm sẽ xuống dòng

~~~html
<p>
  Mã tài liệu:
  html<wbr>-fundamentals<wbr>-reference<wbr>-2026
</p>
~~~

`wbr` chỉ gợi ý trình duyệt **có thể ngắt dòng tại vị trí đó khi cần**, không chèn dấu xuống dòng chắc chắn như `br`. Nếu đây là chuỗi có ý nghĩa định danh, không sửa các ký tự thực tế của mã chỉ để đạt bố cục.

### 8.5. meta và link hỗ trợ trải nghiệm tải, nhưng không phải nội dung thân trang

~~~html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" href="styles.css">
</head>
~~~

`meta` và `link` là void elements trong `head`. CSS bên ngoài có thể tải lỗi mà các tiêu đề, đoạn văn, danh sách và liên kết trong `body` vẫn có thể đọc được nếu được viết có cấu trúc. Không đặt nội dung quan trọng chỉ vào CSS hoặc script rồi xem `meta`/`link` là phương án thay thế.

## 9. Ví dụ hoàn chỉnh: một trang HTML tự chứa, dùng đúng các kiểu phần tử

Ví dụ sau mô phỏng trang giới thiệu một buổi sinh hoạt thư viện. Nó dùng các void elements `meta`, `img`, `br`, `hr`, `input` và `wbr`, đồng thời dùng cặp thẻ rõ ràng cho `html`, `head`, `body`, `style`, `nav`, `main`, `section`, `label`, `button` và `svg`. Không cần file CSS/JS bên ngoài.

Ảnh ví dụ dùng một **data URL SVG đơn giản** để có thể chạy độc lập, không cần tải tệp ảnh từ mạng. Nội dung thông tin chính vẫn tồn tại trong các đoạn văn và danh sách nếu hình không hiển thị.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Ví dụ phần tử rỗng, cú pháp HTML và phần tử SVG."
    >
    <title>Thư viện minh họa - Phần tử rỗng trong HTML</title>
    <style>
      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      img {
        max-width: 100%;
        height: auto;
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện cộng đồng</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#gioi-thieu">Giới thiệu</a></li>
          <li><a href="#lien-he">Liên hệ</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Buổi đọc sách dành cho người mới</h1>

      <section id="gioi-thieu" aria-labelledby="tieu-de-gioi-thieu">
        <h2 id="tieu-de-gioi-thieu">Giới thiệu chương trình</h2>
        <p>
          Buổi gặp bắt đầu lúc 9 giờ sáng thứ Bảy.
          Tham gia miễn phí, đăng ký tại quầy hướng dẫn.
        </p>

        <figure>
          <img
            src="data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20width='160'%20height='72'%3E%3Crect%20width='160'%20height='72'%20fill='%23dbeafe'/%3E%3Ccircle%20cx='35'%20cy='36'%20r='16'%20fill='%232563eb'/%3E%3C/svg%3E"
            alt="Hình minh họa nền xanh nhạt với một hình tròn xanh đậm"
            width="160"
            height="72"
          >
          <figcaption>Hình minh họa buổi đọc sách.</figcaption>
        </figure>

        <p>
          Mã hoạt động:
          html<wbr>-reading<wbr>-club<wbr>-intro
        </p>

        <details>
          <summary>Thông tin cho người tham dự</summary>
          <p>Mang theo một cuốn sách bạn muốn giới thiệu.</p>
        </details>
      </section>

      <hr>

      <section id="lien-he" aria-labelledby="tieu-de-lien-he">
        <h2 id="tieu-de-lien-he">Liên hệ</h2>
        <address>
          Thư viện cộng đồng<br>
          Khu sinh hoạt A
        </address>

        <p>Đánh dấu lựa chọn tham gia:</p>
        <label for="tham-gia">
          <input id="tham-gia" type="checkbox" name="thamGia">
          Tôi quan tâm đến chương trình.
        </label>

        <p>Biểu tượng SVG minh họa độc lập:</p>
        <svg
          viewBox="0 0 120 60"
          width="120"
          height="60"
          role="img"
          aria-labelledby="mo-ta-svg"
        >
          <title id="mo-ta-svg">Biểu tượng hình tròn xanh</title>
          <circle cx="30" cy="30" r="18" fill="blue" />
        </svg>
      </section>
    </main>

    <footer>
      <p>Trang ví dụ phục vụ học HTML, không nhận đăng ký thực tế.</p>
    </footer>
  </body>
</html>
~~~

**Những điều nên quan sát:**

1. `img` và `input` không có `</img>` hoặc `</input>`; chữ mô tả nằm ở `alt`, `figcaption` hoặc `label`, không phải nội dung con của chúng.
2. `br` ngắt hai dòng địa chỉ; `wbr` chỉ cho phép ngắt mã dài khi màn hình hẹp; `hr` đánh dấu thay đổi chủ đề.
3. `svg` có cặp thẻ, còn `circle` có dấu tự đóng `/>` **vì thuộc ngữ cảnh SVG**, không phải do nó là một HTML void element.
4. `style` có cặp thẻ đầy đủ. Nếu mã CSS bị bỏ qua, HTML vẫn thể hiện được tiêu đề, thông tin tham gia và các mục điều hướng.
5. `details` và `summary` cung cấp một tương tác mở/đóng bằng khả năng gốc của HTML; không cần JavaScript.
6. `input type="checkbox"` ở đây chỉ biểu thị lựa chọn trong trang, **không gửi đăng ký**. Không nên trình bày nó như biểu mẫu đã lưu dữ liệu khi chưa có cơ chế xử lý.

### Tự kiểm tra trong trình duyệt

- Lưu tệp là `index.html` với mã UTF-8 và mở trong trình duyệt.
- Xem **View Source** để xác nhận không có thẻ đóng cho `img`, `input`, `br`, `hr`, `meta` hoặc `wbr`.
- Mở **Developer Tools → Elements** để kiểm tra cấu trúc `figure > img + figcaption` và `label > input`.
- Thử thu hẹp cửa sổ để quan sát vị trí có thể xuống dòng ở mã hoạt động.
- Dùng Tab/Enter hoặc Space để kiểm tra các liên kết, checkbox và `details`.
- Thử vô hiệu hóa CSS: tiêu đề, văn bản, danh sách, phần tử biểu mẫu và liên kết vẫn cần dễ hiểu.
- Kiểm tra ảnh minh họa có `alt`; nếu không hiển thị, các thông tin quan trọng vẫn nằm trong HTML.

## 10. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao gây vấn đề? | Cách viết/giải pháp |
| --- | --- | --- |
| Viết `<img></img>` hoặc `<input></input>`. | HTML void elements không có thẻ đóng. | Chỉ viết thẻ mở có thuộc tính phù hợp. |
| Viết `<div />` với ý định tạo vùng chứa rỗng. | HTML parser không coi slash là kết thúc `div`. | Viết `<div></div>`. |
| Viết `<script src="app.js" />`. | `script` không phải void; nội dung phía sau có thể bị phân tích sai. | Dùng `<script src="app.js"></script>`. |
| Dùng `<img src=logo.svg/>`. | Slash có thể bị gộp vào giá trị `src` không được trích dẫn. | Dùng `<img src="logo.svg">`. |
| Dùng `<br><br>` để tạo khoảng cách giữa đoạn. | Sai ngữ nghĩa; khoảng cách không phải ngắt dòng nội dung. | Tách đoạn bằng `p`, tạo khoảng cách bằng CSS. |
| Dùng `hr` chỉ để vẽ đường trang trí. | Đánh dấu chuyển chủ đề không có thật. | Dùng CSS border khi chỉ cần trang trí. |
| Đặt chữ nhãn bên trong `input`. | `input` không chứa nội dung con. | Dùng `label` có liên kết `for`/`id` hoặc bọc `input`. |
| Dùng `img` mà thiếu văn bản thay thế cần thiết. | Người không xem được ảnh có thể mất thông tin. | Cung cấp `alt` phù hợp; nội dung quan trọng nên có chữ HTML. |
| Dùng `<picture />` hoặc `<video />`. | Chúng không phải HTML void elements. | Viết cặp thẻ và nội dung phù hợp. |
| Suy rằng mọi `<svg>` là một thẻ rỗng vì có thể dùng `<circle />`. | SVG là foreign content; quy tắc khác HTML. | Đóng `svg` khi có nội dung, phân biệt các ngữ cảnh. |
| Nhầm `<!doctype html>` với void element. | Doctype là khai báo, không phải phần tử. | Tìm hiểu riêng khai báo tài liệu và phần tử HTML. |
| Chỉ nhìn giao diện mà không xem DOM sau lỗi cú pháp. | Trình duyệt có thể tự sửa thẻ nên lỗi bị che giấu. | Đối chiếu nguồn với Elements và sửa từ HTML gốc. |
| Ghi nguồn HTML theo kiểu XML nhưng phục vụ `text/html`. | Bộ phân tích không dựa vào phong cách dấu `/`. | Viết theo quy tắc HTML; chỉ áp dụng XML khi thật sự dùng trình phân tích XML. |
| Tin rằng thẻ đóng sai không có tác động vì trình duyệt vẫn vẽ trang. | Hành vi sửa lỗi có thể tạo DOM và khả năng truy cập khác mong đợi. | Kiểm tra cấu trúc đúng, không phụ thuộc phục hồi lỗi. |

## 11. Bài tập thực hành

### Bài A — Phân loại phần tử

Cho các tên phần tử sau: `img`, `div`, `br`, `button`, `source`, `picture`, `meta`, `link`, `textarea`, `input`, `svg`, `hr`, `wbr`, `script`, `track`, `colgroup`, `col`.

Hãy chia thành hai nhóm:

1. **HTML void elements**: không có nội dung con trong cú pháp HTML và không viết thẻ đóng.
2. **Phần tử khác**: cần xem mô hình nội dung riêng và không dùng `/>` để coi là tự đóng theo kiểu HTML.

Giải thích vì sao `svg` không thuộc nhóm void nhưng `circle` trong ví dụ SVG có thể viết `/>`.

### Bài B — Sửa HTML viết theo thói quen XML

Đoạn sau được phục vụ dưới dạng `text/html`:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8" />
    <title>Ví dụ</title>
    <script src="app.js" />
  </head>
  <body>
    <div class="khung" />
    <img src=anh/logo.svg/>
    <p>Chào mừng!</p>
  </body>
</html>
~~~

Hãy:

1. Sửa các thẻ `script` và `div` thành cặp thẻ rõ ràng.
2. Sửa `src` của `img` để dấu slash không bị gộp vào URL; thêm `alt` phù hợp với ngữ cảnh một logo minh họa.
3. Quyết định có giữ `/>` sau `meta` hay không và giải thích lựa chọn.
4. Nêu hậu quả có thể xảy ra nếu trình duyệt phân tích bản gốc mà không có `</script>`.
5. Giải thích vì sao mã đã sửa vẫn cần kiểm tra việc tệp `app.js` và ảnh có tồn tại hay không.

### Bài C — Chọn đúng ngữ nghĩa thay vì chỉ vẽ trang

Bạn cần hiển thị:

- Hai đoạn giới thiệu khác nhau, có khoảng cách giữa hai đoạn.
- Địa chỉ gồm hai dòng bắt buộc giữ riêng.
- Một ảnh phòng học có thông tin về bố cục bàn ghế.
- Một checkbox “Nhận thông báo” có nhãn hoạt động được bằng chuột và bàn phím.
- Một ranh giới **chuyển sang chủ đề mới** giữa giới thiệu và phần hướng dẫn.

Chọn và viết các phần tử `p`, `br`, `img`, `label`, `input` và `hr` sao cho đúng chức năng. Những phần tử nào không có thẻ đóng?

### Bài D — Phân tích kết quả của trình duyệt

Với HTML:

~~~html
<section>
  <div class="hop" />
  <p>Đoạn A</p>
</section>
~~~

1. Tác giả có lẽ muốn cấu trúc thế nào?
2. `<div class="hop" />` có tự đóng trong `text/html` không?
3. Trước khi bộ phân tích gặp `</section>`, đoạn `p` có thể nằm trong vùng `div` hay không? Vì sao?
4. Sửa mã thành hai cấu trúc khác nhau: (a) `div` rỗng đứng trước `p` và (b) `p` nằm bên trong `div`.
5. Dùng View Source và Elements để quan sát điểm khác biệt giữa mã gốc và DOM.

### Bài E — Suy luận URL và lỗi ảnh

Giả sử trang ở `https://example.test/bai-hoc/index.html` và nguồn ảnh là:

~~~html
<img src=hinh/logo.svg/>
~~~

1. Giá trị `src` có khả năng được phân tích thành chuỗi nào?
2. URL tuyệt đối tương ứng của giá trị sai đó là gì, nếu URL cơ sở là trang trên?
3. Viết lại thẻ ảnh với URL tương đối đúng và `alt="Biểu tượng của bài học"`.
4. Nếu ảnh vẫn không hiển thị sau khi sửa cú pháp, bạn nên kiểm tra gì ngoài việc xem HTML?
5. Phân biệt hậu quả của URL ảnh lỗi và lỗi thiếu thẻ đóng `</script>` đối với nội dung chính.

### Gợi ý tự đối chiếu

**Bài A:** Nhóm void gồm `img`, `br`, `source`, `meta`, `link`, `input`, `hr`, `wbr`, `track` và `col`. Nhóm còn lại gồm `div`, `button`, `picture`, `textarea`, `svg`, `script` và `colgroup`. `svg` là vùng nội dung SVG có mô hình phân tích foreign content; `circle` trong vùng đó có thể tự đóng theo quy tắc riêng, không phải vì nó là HTML void element.

**Bài B — Một cách sửa:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ</title>
    <script src="app.js"></script>
  </head>
  <body>
    <div class="khung"></div>
    <img src="anh/logo.svg" alt="Logo minh họa">
    <p>Chào mừng!</p>
  </body>
</html>
~~~

Có thể giữ `<meta charset="utf-8" />` nếu nhóm tuân theo quy ước đó, vì `meta` là void trong HTML; bài chọn cách bỏ slash để tránh nhầm XML. Nếu thiếu `</script>`, vùng mã phía sau có thể bị trình phân tích coi như nội dung `script`. Việc sửa thẻ không khẳng định tệp `app.js` hoặc ảnh thật sự tồn tại.

**Bài C — Một cấu trúc phù hợp:**

~~~html
<section>
  <h2>Giới thiệu</h2>
  <p>Đây là buổi học HTML dành cho người mới.</p>
  <p>Người học có thể thực hành trực tiếp trên trình duyệt.</p>

  <address>Phòng học A<br>Tầng 2, khu thư viện</address>

  <img
    src="hinh/phong-hoc.jpg"
    alt="Phòng học có hai dãy bàn và lối đi ở giữa"
    width="800"
    height="480"
  >

  <label for="nhan-tin">
    <input id="nhan-tin" name="nhanTin" type="checkbox">
    Nhận thông báo
  </label>

  <hr>

  <h2>Hướng dẫn</h2>
  <p>Chuẩn bị trình soạn thảo và trình duyệt.</p>
</section>
~~~

`br`, `img`, `input` và `hr` là void. Các đoạn `p`, `address`, `label` và `section` vẫn có thẻ đóng.

**Bài D:** `div` **không tự đóng**, nên bộ phân tích HTML có thể đặt `p` vào `div` trước khi gặp cấu trúc kết thúc `section`. Hai ý định rõ ràng là:

~~~html
<!-- (a) div rỗng, p đứng sau -->
<section>
  <div class="hop"></div>
  <p>Đoạn A</p>
</section>

<!-- (b) p thuộc div -->
<section>
  <div class="hop">
    <p>Đoạn A</p>
  </div>
</section>
~~~

**Bài E:** `src` có thể mang giá trị `hinh/logo.svg/` vì dấu `/` không được tách khỏi một giá trị chưa đặt trong dấu nháy. Với URL cơ sở `https://example.test/bai-hoc/index.html`, URL sai có thể thành `https://example.test/bai-hoc/hinh/logo.svg/`. Sửa:

~~~html
<img src="hinh/logo.svg" alt="Biểu tượng của bài học">
~~~

Nếu vẫn lỗi, kiểm tra Request URL, mã trạng thái, đường dẫn và tên tệp phân biệt hoa/thường, dữ liệu ảnh, chính sách chặn và CSS. Ảnh lỗi thường làm ảnh không hiển thị nhưng **không tự xóa mọi tiêu đề hay đoạn văn của trang**; script bị thiếu thẻ đóng có thể làm cả phần sau bị phân tích sai, ảnh hưởng nghiêm trọng đến DOM.

## 12. Danh sách tự kiểm tra

- [ ] Tôi đã nhận diện 14 HTML void elements và không tự thêm tên phần tử khác vì thấy chúng “đang trống”.
- [ ] Trong `text/html`, phần tử rỗng không có thẻ đóng; phần tử thường dùng thẻ đóng phù hợp.
- [ ] Tôi không dùng `<div />`, `<script />` hay `<textarea />` với ý định tạo phần tử rỗng.
- [ ] Tôi biết dấu `/` cuối void element là tùy chọn trong HTML, **không phải cơ chế XML tự đóng**.
- [ ] Tôi đặt URL và giá trị thuộc tính trong dấu nháy để tránh lỗi `src=.../>`.
- [ ] Tôi phân biệt cú pháp HTML với tài liệu được phân tích theo XML/XHTML.
- [ ] Tôi hiểu SVG/MathML nằm trong ngữ cảnh foreign content; `<circle />` không chứng minh `<div />` hợp lệ.
- [ ] `img` có `alt` phù hợp; `input` có nhãn; `br`, `hr` và `wbr` được dùng theo ngữ nghĩa.
- [ ] Tôi không đặt nội dung con vào `img`, `input`, `meta`, `source` hoặc phần tử rỗng khác.
- [ ] Tôi kiểm tra View Source và Elements khi DOM khác ý định; không dựa vào trình duyệt tự sửa lỗi HTML.
- [ ] Nội dung chính của trang vẫn hiểu được khi ảnh, CSS hay JavaScript không tải.

**Ghi nhớ:** **void element trong HTML** là phần tử có mô hình nội dung rỗng và **không có thẻ đóng**. Dấu `/` trong `<br />` hoặc `<img ... />` không biến HTML thành XML; ngược lại, `<div />` và `<script />` không đóng phần tử trong `text/html`. Khi biết rõ ngữ cảnh phân tích, viết thuộc tính an toàn và kiểm tra cây DOM thực tế, bạn sẽ tránh được nhiều lỗi lồng phần tử khó phát hiện và xây dựng tài liệu dễ sử dụng hơn.
