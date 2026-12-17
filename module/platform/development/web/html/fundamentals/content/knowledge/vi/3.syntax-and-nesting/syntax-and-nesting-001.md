# Tên thẻ, thuộc tính và quy tắc phân biệt chữ hoa chữ thường theo ngữ cảnh

> **Chương:** Cú pháp và lồng phần tử  
> **Phạm vi:** Cú pháp tên thẻ và thuộc tính trong HTML, cách trình duyệt phân tích chúng, và lý do một số tên hoặc giá trị có thể viết khác chữ hoa/chữ thường trong khi những tên hoặc giá trị khác phải khớp chính xác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thẻ HTML**, **phần tử**, **thuộc tính**, **tên thuộc tính** và **giá trị thuộc tính**.
2. Viết thẻ mở, thẻ đóng và thuộc tính đúng cú pháp; nhận biết phần tử không có thẻ đóng.
3. Giải thích quy tắc không phân biệt chữ hoa/chữ thường kiểu ASCII đối với **tên thẻ và tên thuộc tính của phần tử HTML trong tài liệu HTML**.
4. Xác định giá trị nào phải khớp chữ hoa/chữ thường, giá trị nào được quy định không phân biệt chữ hoa/chữ thường, thay vì áp dụng một quy tắc cho tất cả.
5. Nhận biết sự khác biệt khi mã nằm trong tài liệu HTML, XHTML/XML, vùng SVG, bộ chọn CSS hoặc JavaScript.
6. Phát hiện lỗi thực tế liên quan đến `id`, `class`, thuộc tính boolean, tên `data-*` và cách đóng hoặc lồng phần tử.

## 1. Thẻ, phần tử và thuộc tính là ba khái niệm liên quan nhưng khác nhau

Xét đoạn mã:

~~~html
<a href="/khoa-hoc/html" class="lien-ket-noi-bat">Học HTML cơ bản</a>
~~~

| Thành phần | Trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Thẻ mở | `<a href="/khoa-hoc/html" class="lien-ket-noi-bat">` | Bắt đầu phần tử và khai báo các thuộc tính. |
| Tên thẻ | `a` | Cho biết đây là phần tử liên kết HTML. |
| Tên thuộc tính | `href`, `class` | Xác định loại thông tin được bổ sung cho phần tử. |
| Giá trị thuộc tính | `/khoa-hoc/html`, `lien-ket-noi-bat` | Cung cấp giá trị tương ứng cho từng thuộc tính. |
| Nội dung | `Học HTML cơ bản` | Văn bản nằm trong phần tử. |
| Thẻ đóng | `</a>` | Kết thúc phần tử. |

**Thẻ** là ký hiệu trong mã nguồn (ví dụ `<a>`, `</a>`); **phần tử** là đơn vị cấu trúc được tạo từ thẻ, nội dung và các nút con liên quan. Khi trình duyệt phân tích mã HTML, phần tử được biểu diễn bằng một nút trong **DOM (Document Object Model)**.

Các thành phần trong một thẻ mở được ngăn bằng khoảng trắng phù hợp. So sánh:

~~~html
<!-- Đúng: có tên thẻ img và thuộc tính src -->
<img src="/images/logo.png" alt="Logo khóa học">

<!-- Sai ý định: imgsrc bị hiểu là một tên thẻ khác -->
<imgsrc="/images/logo.png">
~~~

Trong dòng thứ hai, không có phần tử `<img>`. Trình duyệt có thể xử lý văn bản đánh dấu sai theo cách sửa lỗi của bộ phân tích, nhưng kết quả không phải một hình ảnh hợp lệ như mong muốn.

### Tên thẻ biểu thị vai trò, không phải kiểu trang trí

Ví dụ `<h2>` là tiêu đề cấp hai, `<p>` là đoạn văn, `<a>` là liên kết, `<button>` là nút và `<form>` là biểu mẫu. Nếu tự đặt tên không thuộc HTML chuẩn như `<big-title>` mà không định nghĩa thành phần tùy chỉnh phù hợp, trình duyệt không tự hiểu nó có ngữ nghĩa của `<h1>` hay `<h2>`.

Vì vậy, để xây dựng trang có cấu trúc và dễ tiếp cận, hãy chọn **phần tử HTML đúng chức năng** trước khi viết CSS.

## 2. Cú pháp cơ bản của tên thẻ và thuộc tính

Một thẻ mở thường có dạng:

~~~text
<tên-thẻ tên-thuộc-tính="giá trị" tên-thuộc-tính-khác="giá trị khác">
~~~

Một thẻ đóng thường có dạng:

~~~text
</tên-thẻ>
~~~

Tên thẻ cho biết loại phần tử. Thuộc tính bổ sung thông tin như đích liên kết, mã định danh, ngôn ngữ, nhãn hoặc trạng thái điều khiển.

Ví dụ:

~~~html
<html lang="vi">
<a href="/bai-hoc/1" title="Mở bài học đầu tiên">Xem bài học</a>
<input id="ho-ten" name="hoTen" type="text" required>
~~~

- `lang` là thuộc tính toàn cục, có thể áp dụng cho nhiều phần tử; ở đây giá trị `vi` chỉ ngôn ngữ tiếng Việt.
- `href` là địa chỉ đích của liên kết `<a>`.
- `id` định danh một phần tử trong tài liệu; `name` định danh trường khi dữ liệu biểu mẫu được gửi.
- `type` quy định loại điều khiển `<input>`.
- `required` là **thuộc tính boolean**: chỉ cần có mặt là bật điều kiện bắt buộc nhập.

Không phải mọi thuộc tính đều hợp lệ hoặc có ý nghĩa trên mọi phần tử. Chẳng hạn, `href` có ý nghĩa đối với phần tử `<a>` tạo liên kết, nhưng gắn `href` vào `<p>` không làm đoạn văn trở thành liên kết. Cú pháp được trình duyệt chấp nhận chưa bảo đảm cách sử dụng tuân thủ ngữ nghĩa và mô hình nội dung HTML.

### 2.1. Dấu nháy và dấu bằng

Trong cú pháp HTML, giá trị thuộc tính có thể dùng dấu nháy kép, dấu nháy đơn hoặc đôi khi không dùng dấu nháy:

~~~html
<input type="email">
<input type='email'>
<input type=email>
~~~

Cả ba cách đều hợp lệ với giá trị đơn giản `email` trong tài liệu `text/html`. Tuy nhiên, **nên thống nhất dùng dấu nháy kép**, vì dễ đọc, dễ bảo trì và không gặp vấn đề khi giá trị có khoảng trắng:

~~~html
<!-- Đúng -->
<button aria-label="Đóng cửa sổ">×</button>

<!-- Sai ý định: không thể để giá trị chứa khoảng trắng mà thiếu dấu nháy -->
<button aria-label=Đóng cửa sổ>×</button>
~~~

Ở dòng sai, trình duyệt không coi cả cụm `Đóng cửa sổ` là một giá trị thuộc tính duy nhất.

Giá trị **không đặt trong dấu nháy** không được chứa khoảng trắng ASCII, dấu `"`, `'`, dấu backtick, `=`, `<` hoặc `>`, và không được rỗng. Không cần ghi nhớ toàn bộ danh sách nếu bạn luôn dùng dấu nháy nhất quán.

Khoảng trắng quanh dấu `=` có thể được trình phân tích HTML chấp nhận, nhưng nên viết gọn `name="value"` để giảm nhầm lẫn.

### 2.2. Ký tự cần mã hóa trong nội dung và thuộc tính

Khi muốn hiển thị ký tự có vai trò đặc biệt trong HTML, hãy dùng **tham chiếu ký tự** thích hợp:

~~~html
<p>Điều kiện: 3 &lt; 5 và 7 &gt; 2.</p>
<p>Tên chủ đề: HTML &amp; CSS.</p>
<a href="/tim-kiem?q=html&amp;lang=vi">Tìm bài học HTML</a>
<p title="Cô ấy nói &quot;Xin chào&quot;">Ví dụ có dấu nháy.</p>
~~~

`&lt;` biểu thị `<`, `&amp;` biểu thị `&`, `&gt;` biểu thị `>` và `&quot;` biểu thị `"`. Khi viết URL chứa nhiều tham số trực tiếp vào thuộc tính HTML, dùng `&amp;` giữa các tham số để tránh dấu `&` bị hiểu thành mở đầu một tham chiếu ký tự.

### 2.3. Thẻ đóng, phần tử rỗng và quy tắc lồng

Thông thường, một phần tử có nội dung cần thẻ đóng:

~~~html
<section>
  <h2>Thông báo</h2>
  <p>Buổi học bắt đầu lúc 08:30.</p>
</section>
~~~

Các phần tử như `<img>`, `<input>`, `<br>`, `<meta>`, `<link>` là **void elements** trong HTML: chúng không có nội dung con và không dùng thẻ đóng. Trong HTML, `<img src="a.png" alt="Mẫu">` là cách viết thông dụng.

Một số phần tử có thể bỏ thẻ đóng trong các điều kiện được chuẩn cho phép (ví dụ `<li>` trong một số ngữ cảnh), nhưng khi mới học, nên ghi thẻ đóng rõ ràng để người đọc nhận ra ranh giới phần tử.

**Không** coi `<div />` là cách đóng `<div>` trong tài liệu `text/html`. Dấu `/` ngay trước `>` không làm phần tử HTML thông thường thành phần tử tự đóng; trình phân tích HTML vẫn có thể xem `<div />` như thẻ mở `<div>`. Cú pháp tự đóng có ý nghĩa khác trong XML/XHTML và được áp dụng cho nội dung ngoại lai như SVG theo quy tắc tương ứng.

Đúng cú pháp thẻ còn phải đi cùng **lồng phần tử hợp lệ**. Ví dụ:

~~~html
<!-- Phù hợp: mục danh sách thuộc danh sách; nhãn gắn với ô nhập -->
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>

<label for="email">Email</label>
<input id="email" name="email" type="email">
~~~

Không lồng phần tử tương tác vào nhau một cách tùy tiện, ví dụ không đặt `<button>` bên trong `<button>`, hoặc `<a href="...">` vào trong một `<a href="...">` khác. Một số cách lồng sai còn khiến trình duyệt tự đóng hoặc di chuyển phần tử khi tạo DOM, làm cấu trúc thực tế khác mã nguồn.

## 3. Tên thẻ HTML có phân biệt chữ hoa, chữ thường không?

**Trong tài liệu được phân tích theo cú pháp HTML (thông thường được phục vụ với kiểu nội dung `text/html`), tên thẻ của phần tử HTML không phân biệt chữ hoa/chữ thường ASCII.**

Ví dụ, những cách viết sau đều được trình phân tích HTML hiểu là phần tử tiêu đề cấp một:

~~~html
<h1>Giới thiệu</h1>
<H1>Giới thiệu</H1>
<H1>Giới thiệu</h1>
~~~

Trình phân tích HTML chuẩn hóa tên phần tử HTML trong DOM về dạng chữ thường ở phần `localName`. Tuy vậy, **cách viết nên dùng trong mã nguồn là chữ thường**:

~~~html
<main>
  <h1>Khóa học HTML</h1>
  <p>Học cách đánh dấu nội dung.</p>
</main>
~~~

Chữ thường giúp tài liệu thống nhất, dễ dò lỗi và phù hợp cách viết thông dụng. Việc trình duyệt chấp nhận `<MAIN>` không phải lý do để trộn `<MAIN>`, `<Main>` và `<main>` trong cùng dự án.

Quy tắc này chỉ áp dụng cho **tên thẻ trong ngữ cảnh đã nêu**. Nó không có nghĩa mọi chuỗi xuất hiện trong mã HTML đều không phân biệt chữ hoa/chữ thường.

### 3.1. Cách viết trong mã nguồn và tên được nhìn thấy trong DOM

Xét:

~~~html
<SECTION id="GioiThieu">
  <H2>Giới thiệu</H2>
</SECTION>
~~~

Khi trang được phân tích như HTML, nó tạo phần tử `section` chứa phần tử `h2`. Trong JavaScript:

~~~js
const section = document.getElementById("GioiThieu");

console.log(section.localName);          // "section"
console.log(section.tagName);            // Thường là "SECTION" trong tài liệu HTML
console.log(section.querySelector("h2")); // Phần tử <h2> bên trong
~~~

`tagName` của phần tử HTML trong tài liệu HTML thường được trả về ở dạng chữ hoa theo quy tắc DOM; điều đó **không** có nghĩa bạn nên viết tên thẻ bằng chữ hoa. `localName` phản ánh tên cục bộ của phần tử trong namespace HTML.

## 4. Tên thuộc tính HTML có phân biệt chữ hoa, chữ thường không?

Với **phần tử HTML trong tài liệu HTML**, tên thuộc tính HTML cũng không phân biệt chữ hoa/chữ thường ASCII.

~~~html
<a HREF="/bai-hoc" TITLE="Mở bài học">Vào bài học</a>
<a href="/bai-hoc" title="Mở bài học">Vào bài học</a>
~~~

Hai thẻ trên có cùng ý nghĩa về các thuộc tính `href` và `title`. Trình phân tích HTML chuẩn hóa tên thuộc tính tương ứng về chữ thường. Truy cập thuộc tính trên phần tử HTML trong tài liệu HTML bằng DOM cũng xử lý tên thuộc tính không phân biệt chữ hoa/chữ thường ASCII:

~~~html
<a id="tai-lieu" HREF="/tai-lieu">Tài liệu</a>
<script>
  const lienKet = document.getElementById("tai-lieu");
  console.log(lienKet.getAttribute("href")); // "/tai-lieu"
  console.log(lienKet.getAttribute("HREF")); // "/tai-lieu"
</script>
~~~

**Quy tắc viết nên dùng:** dùng tên thuộc tính chữ thường, ví dụ `href`, `src`, `alt`, `class`, `id`, `aria-label` và `data-course-id`.

### 4.1. Không viết trùng một thuộc tính bằng cách đổi kiểu chữ

~~~html
<!-- Sai: href và HREF là cùng một tên thuộc tính trong cú pháp HTML -->
<a href="/bai-1" HREF="/bai-2">Xem bài</a>
~~~

Việc lặp thuộc tính như vậy không hợp lệ. Trình phân tích HTML có cơ chế xử lý thuộc tính trùng, nhưng bạn không nên dựa vào kết quả sửa lỗi để xác định URL nào sẽ được dùng. Hãy ghi **mỗi thuộc tính một lần**.

### 4.2. Tên thuộc tính đúng chưa chắc giá trị đúng

Ví dụ sau vẫn tạo một ô nhập email, vì tên thuộc tính `TYPE` được nhận diện là `type`:

~~~html
<input TYPE="email" NAME="email">
~~~

Nhưng đây là hai vấn đề **riêng**:

1. Trình duyệt có nhận ra **tên thuộc tính** `TYPE` là `type` không?
2. Giá trị `email` có hợp lệ đối với thuộc tính `type` của `<input>` không?

Muốn biết một **giá trị thuộc tính** có phân biệt chữ hoa/chữ thường không, phải đọc quy tắc của **chính thuộc tính ấy**.

## 5. Giá trị thuộc tính: phải xét từng trường hợp

Đây là nguồn nhầm lẫn phổ biến: người mới học thấy `HREF` và `href` tương đương, rồi tưởng rằng `id="Header"` và `id="header"` cũng tương đương. **Không đúng.**

| Loại giá trị | Ví dụ | Quy tắc cần nhớ |
| --- | --- | --- |
| Mã định danh `id` | `id="NoiDung"` | Giá trị phân biệt chữ hoa/chữ thường; phải tham chiếu đúng chuỗi. |
| Tên lớp trong `class` | `class="ThongBao"` | Tên lớp phân biệt chữ hoa/chữ thường; `ThongBao` và `thongbao` là hai token khác nhau. |
| Giá trị tùy ý của `data-*` | `data-code="A01"` | Chuỗi lưu trong thuộc tính không tự động đổi hoa/thường. |
| Tên trường `name` | `name="emailLienHe"` | Giữ đúng chữ hoa/chữ thường theo hợp đồng dữ liệu với phía nhận. |
| Giá trị liệt kê chuẩn hóa không phân biệt hoa/thường ASCII | `type="EMAIL"` của `<input>`, `method="POST"` của `<form>` | Những giá trị cụ thể này được chuẩn HTML quy định so khớp không phân biệt hoa/thường ASCII; nên viết chữ thường. |
| Thẻ ngôn ngữ | `lang="vi-VN"` | Thẻ ngôn ngữ tuân theo BCP 47, so khớp ngôn ngữ không phân biệt chữ hoa/chữ thường; nên dùng kiểu viết thông dụng. |
| Đường dẫn và địa chỉ | `href="/KhoaHoc"` | Không tự ý đổi kiểu chữ của URL: việc phân biệt hoa/thường tùy thành phần URL và hệ thống đích. |
| Giá trị ARIA | `aria-label="Tìm kiếm"`, `aria-expanded="false"` | Có loại là nhãn văn bản, có loại là token trạng thái; phải theo đặc tả riêng. |

### 5.1. `id` và liên kết đến một vị trí trong trang

~~~html
<h2 id="CauHoi">Câu hỏi thường gặp</h2>

<!-- Khớp chính xác -->
<a href="#CauHoi">Đến phần câu hỏi</a>

<!-- Khác chữ hoa/thường: không nên mong đợi sẽ trỏ đúng đích trên -->
<a href="#cauhoi">Đến phần câu hỏi</a>
~~~

Trong JavaScript:

~~~js
document.getElementById("CauHoi"); // Tìm phần tử có id này
document.getElementById("cauhoi"); // Không tìm thấy nếu không có id tương ứng
~~~

Không được dùng cùng một giá trị `id` cho nhiều phần tử trong cùng tài liệu. Dù một số API có thể trả về một phần tử khi gặp `id` trùng, cấu trúc đó không phù hợp yêu cầu định danh duy nhất và có thể gây lỗi điều hướng, nhãn hoặc CSS.

### 5.2. `class` và bộ chọn CSS

~~~html
<p class="CanhBao">Không đóng tab khi đang gửi biểu mẫu.</p>
~~~

~~~css
/* Khớp tên lớp */
.CanhBao {
  font-weight: bold;
}

/* Không khớp cùng lớp ở trên */
.canhbao {
  text-decoration: underline;
}
~~~

Trong tài liệu HTML, **bộ chọn theo tên phần tử** trong CSS thường không phân biệt chữ hoa/chữ thường ASCII, ví dụ `P` và `p` cùng chỉ phần tử `<p>`. Tuy nhiên, **bộ chọn lớp và ID** phải khớp giá trị tương ứng, bao gồm chữ hoa/chữ thường.

Tương tự, JavaScript phân biệt chuỗi:

~~~js
document.querySelector(".CanhBao"); // Khớp phần tử ở ví dụ trên
document.querySelector(".canhbao"); // Không khớp phần tử đó
~~~

### 5.3. Giá trị có danh sách lựa chọn cố định

Một số thuộc tính nhận các từ khóa liệt kê được HTML định nghĩa không phân biệt chữ hoa/chữ thường ASCII:

~~~html
<!-- type=email và TYPE=EMAIL được hiểu tương đương ở đây -->
<input type="EMAIL" name="email">

<!-- method=POST và method=post được hiểu tương đương ở đây -->
<form method="POST" action="/dang-ky">
  <button type="submit">Gửi</button>
</form>
~~~

Nên viết `type="email"` và `method="post"` để thống nhất với phong cách HTML thông dụng. Quy tắc này **không** cho phép tự động thay đổi các giá trị `id`, `class`, URL hoặc dữ liệu tự đặt.

### 5.4. Thuộc tính boolean: sự hiện diện mới quyết định trạng thái

Với các thuộc tính boolean HTML như `disabled`, `required`, `checked` (trong ngữ cảnh thích hợp), việc thuộc tính **có xuất hiện hay không** mới xác định trạng thái:

~~~html
<!-- Đều ở trạng thái disabled -->
<button disabled>Không thể bấm</button>
<button disabled="">Không thể bấm</button>
<button disabled="disabled">Không thể bấm</button>

<!-- Vẫn bị disabled: "false" không tắt thuộc tính boolean -->
<button disabled="false">Vẫn không thể bấm</button>

<!-- Không bị disabled -->
<button>Có thể bấm</button>
~~~

Khi cần bật/tắt bằng JavaScript, thao tác với thuộc tính DOM dạng boolean:

~~~js
const nut = document.querySelector("button");
nut.disabled = true;  // Tắt khả năng tương tác
nut.disabled = false; // Cho phép tương tác trở lại
~~~

Đừng nhầm boolean HTML với những thuộc tính có giá trị chuỗi như `aria-expanded="false"`: từ `false` ở đây là **giá trị trạng thái** của ARIA, không phải một thuộc tính boolean HTML có mặt hay vắng mặt.

### 5.5. Thuộc tính `data-*` và tên trong JavaScript

Các thuộc tính `data-*` lưu dữ liệu tùy chỉnh gắn với một phần tử:

~~~html
<article id="bai-01" data-course-id="HTML-01" data-level="beginner">
  <h2>Bài học số 1</h2>
</article>
~~~

~~~js
const bai = document.getElementById("bai-01");

console.log(bai.getAttribute("data-course-id")); // "HTML-01"
console.log(bai.dataset.courseId);                // "HTML-01"
console.log(bai.dataset.level);                   // "beginner"
~~~

Trong cú pháp HTML, tên thuộc tính được chuẩn hóa chữ thường; với tên `data-course-id`, API `dataset` ánh xạ thành thuộc tính JavaScript `courseId` theo quy tắc chuyển dấu gạch ngang sang camelCase. **Tên truy cập trong JavaScript có phân biệt chữ hoa/chữ thường**: `dataset.courseId` và `dataset.courseid` là hai tên khác nhau.

Giá trị `"HTML-01"` không bị chuyển thành `"html-01"` chỉ vì tên thuộc tính không phân biệt chữ hoa/chữ thường.

## 6. Ngữ cảnh quyết định quy tắc: HTML, XHTML/XML, SVG, CSS và JavaScript

Câu “HTML không phân biệt hoa thường” chỉ đúng khi nói rõ **đang xét tên gì và mã được phân tích theo cú pháp nào**.

| Ngữ cảnh | Tên thẻ/phần tử | Tên thuộc tính | Điều cần chú ý |
| --- | --- | --- | --- |
| HTML được phân tích như `text/html`, phần tử trong namespace HTML | Không phân biệt hoa/thường ASCII ở cú pháp mã nguồn | Không phân biệt hoa/thường ASCII | Nên viết chữ thường; nhiều giá trị như `id` và `class` vẫn phải khớp chính xác. |
| XHTML được phân tích như XML, thường `application/xhtml+xml` | **Có** phân biệt hoa/thường | **Có** phân biệt hoa/thường | Phải đúng cú pháp XML, đóng thẻ hợp lệ và dùng tên phần tử XHTML đúng namespace. |
| SVG trong tài liệu HTML | Theo tên chuẩn của SVG và quy tắc xử lý nội dung ngoại lai của HTML parser | Có các tên chuẩn dạng mixed-case như `viewBox` | Viết đúng cách viết chuẩn; khi là XML, cách viết hoa/thường có ý nghĩa. |
| Bộ chọn CSS trên tài liệu HTML | Bộ chọn kiểu phần tử HTML không phân biệt hoa/thường ASCII | Bộ chọn phụ thuộc loại và giá trị đang so khớp | `.Card` khác `.card`; `#Menu` khác `#menu`. |
| Mã JavaScript | Tên biến, thuộc tính đối tượng và chuỗi có phân biệt hoa/thường | Ví dụ `dataset.courseId` khác `dataset.courseid` | Không áp quy tắc tên thẻ HTML lên định danh JavaScript. |

### 6.1. Cùng hình thức hiển thị, nhưng kiểu tài liệu khác

Trong tài liệu HTML thông thường:

~~~html
<P CLASS="GhiChu">Văn bản ghi chú.</P>
~~~

Trình phân tích cú pháp HTML hiểu đây là phần tử `p` có thuộc tính `class`. Còn khi một tài liệu được xử lý **thực sự như XML/XHTML**, tên `P` và `p` là hai tên khác nhau; tên `CLASS` và `class` cũng khác nhau. Ví dụ XHTML cần cú pháp XML chặt chẽ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" lang="vi">
  <head>
    <title>Ví dụ XHTML</title>
  </head>
  <body>
    <p class="GhiChu">Văn bản ghi chú.</p>
    <br />
  </body>
</html>
~~~

Đuôi tệp `.html` hay `.xhtml` **không đủ** để quyết định cách phân tích: kiểu nội dung (MIME type) và cách tài liệu được tải mới là yếu tố quan trọng. XML cũng không tự sửa các thẻ đóng sai theo cách trình phân tích HTML thường làm; lỗi cú pháp XML có thể khiến tài liệu không được xử lý như dự kiến.

### 6.2. SVG có tên thuộc tính cần giữ đúng kiểu chữ

SVG là ngôn ngữ đồ họa dạng vector với hệ thống phần tử và thuộc tính riêng. Ví dụ:

~~~html
<svg viewBox="0 0 100 100" role="img" aria-label="Hình vuông minh họa">
  <rect x="10" y="10" width="80" height="80" fill="currentColor"></rect>
</svg>
~~~

Tên chuẩn `viewBox` có chữ `B` viết hoa. Khi SVG được nhúng trong HTML, trình phân tích HTML có quy tắc hiệu chỉnh một số tên phần tử và thuộc tính của nội dung ngoại lai; khi SVG được xử lý như XML/SVG độc lập, **chữ hoa/chữ thường của tên thuộc tính là quan trọng**.

Do đó, hãy dùng tên chuẩn `viewBox` và các tên SVG tương ứng, thay vì đổi hết thành chữ thường theo thói quen viết HTML. Tương tự, không nên suy từ quy tắc của HTML rằng mọi tên trong MathML hoặc các namespace khác đều không phân biệt chữ hoa/chữ thường.

### 6.3. Web Components và tên phần tử tùy chỉnh

Một phần tử tùy chỉnh của Web Components thường có tên chứa dấu gạch ngang, ví dụ:

~~~html
<course-card></course-card>
~~~

Tên **custom element** hợp lệ phải tuân theo quy tắc đặt tên riêng (bao gồm yêu cầu dùng chữ thường ASCII và có dấu gạch ngang). Việc HTML parser có thể chấp nhận cách viết hoa ở mã nguồn không thay đổi quy tắc đăng ký tên custom element trong JavaScript.

Khi gặp một tên thẻ lạ, đừng mặc định nó có ngữ nghĩa như phần tử HTML chuẩn; cần biết nó là thành phần tùy chỉnh nào và đã được định nghĩa hay chưa.

## 7. Tại sao những quy tắc này ảnh hưởng đến khả năng truy cập và độ tin cậy?

Sai kiểu chữ không phải lúc nào cũng làm tài liệu ngừng hiển thị, nhưng có thể khiến **tham chiếu mất liên kết**:

- Nhãn `<label for="Email">` không gắn với ô `<input id="email">` nếu giá trị không khớp đúng chữ hoa/chữ thường. Người dùng có thể mất khả năng nhấp nhãn để tập trung vào ô nhập; quan hệ nhãn–ô nhập cho công nghệ hỗ trợ cũng có thể bị ảnh hưởng.
- Liên kết `href="#LichHoc"` có thể không cuộn đến phần tử `id="lichhoc"`; người đọc khó đến đúng phần nội dung.
- CSS `.ThongBao` không áp dụng cho `class="thongbao"`; người dùng có thể không nhận được kiểu hiển thị hoặc trạng thái quan trọng như mong đợi.
- `disabled="false"` vẫn khóa điều khiển; biểu mẫu có thể không dùng được hoặc giá trị của điều khiển bị vô hiệu hóa không được gửi đi.
- Tên giá trị `data-*` hay khóa JSON bị đổi tùy tiện có thể làm JavaScript và máy chủ hiểu lệch dữ liệu.

Vì thế, một quy ước tốt trong dự án là:

1. Viết tên thẻ HTML và tên thuộc tính HTML bằng **chữ thường**.
2. Viết giá trị `id`, `class`, `data-*` và tên trường nhất quán, đồng thời sử dụng đúng chuỗi đó ở mọi nơi tham chiếu.
3. Đặt giá trị thuộc tính trong **dấu nháy kép**.
4. Viết các từ khóa chuẩn ở dạng chữ thường (ví dụ `type="email"`, `method="post"`).
5. Với SVG hoặc XHTML/XML, tuân thủ cú pháp và kiểu chữ **của chính ngữ cảnh ấy**.
6. Kiểm tra cấu trúc DOM thực tế khi nghi ngờ trình phân tích đã tự sửa mã HTML lồng sai.

## 8. Tình huống tổng hợp: một biểu mẫu thông báo khóa học

Đoạn mã sau kết hợp cú pháp thẻ, thuộc tính, ngữ nghĩa và các giá trị cần khớp đúng:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận thông báo</title>
  </head>
  <body>
    <main>
      <h1 id="thong-bao">Nhận thông báo khóa HTML</h1>
      <p>Nhập email để đăng ký nhận lịch học mới.</p>

      <form action="/dang-ky" method="post" data-course-id="HTML-F01">
        <label for="emailLienHe">Email liên hệ</label>
        <input
          id="emailLienHe"
          name="emailLienHe"
          type="email"
          autocomplete="email"
          required>
        <button type="submit">Đăng ký</button>
      </form>

      <p><a href="#thong-bao">Trở lại tiêu đề thông báo</a></p>
    </main>
  </body>
</html>
~~~

Quan sát những mối liên hệ chính:

- `<html lang="vi">` khai báo ngôn ngữ tài liệu; `<title>` đặt tên trang trên thẻ trình duyệt.
- `<label for="emailLienHe">` khớp **chính xác** với `id="emailLienHe"` của ô nhập.
- `name="emailLienHe"` là tên trường gửi đi; máy chủ phải biết tên này nếu muốn nhận dữ liệu.
- `type="email"`, `method="post"` là giá trị từ khóa chuẩn; `required` là boolean HTML.
- `data-course-id="HTML-F01"` lưu mã khóa học; chuỗi `HTML-F01` được giữ nguyên kiểu chữ.
- `href="#thong-bao"` khớp chính xác với `id="thong-bao"` của `<h1>`.
- Nội dung, liên kết và chức năng gửi biểu mẫu HTML vẫn có nền tảng hoạt động khi không có JavaScript, **với điều kiện** máy chủ có xử lý đường dẫn `/dang-ky`.

Bạn có thể bổ sung CSS để trình bày và JavaScript để tăng trải nghiệm. Việc tải CSS hoặc JavaScript chậm không làm mất đi các quan hệ nhãn, liên kết và nội dung chính đã có trong HTML.

## 9. Thực hành: nhận diện và sửa lỗi

**Yêu cầu:** Đọc ba ví dụ dưới đây. Hãy xác định điều gì là lỗi hoặc rủi ro thực sự, điều gì vẫn được phép theo cú pháp HTML, rồi viết lại sao cho rõ ràng và ổn định. Tự giải trước khi mở phần đối chiếu.

### Bài A — Tên thẻ, tên thuộc tính và giá trị lớp

~~~html
<H2 CLASS="TieuDe">Các bài học</H2>
<p class="MoTa">Chọn bài bạn muốn học.</p>
~~~

Giả sử CSS đang có:

~~~css
.tieude { color: navy; }
.MoTa { font-weight: bold; }
~~~

Câu hỏi: `H2` và `CLASS` có làm mã HTML sai không? Quy tắc CSS nào có thể không áp dụng như tác giả mong muốn? Vì sao?

### Bài B — Liên kết, biểu mẫu, boolean

~~~html
<h2 id="LienHe">Liên hệ</h2>
<a HREF="#lienhe">Đến phần liên hệ</a>
<label for="Email">Email</label>
<input id="email" name="email" type="EMAIL" required="false">
~~~

Câu hỏi: có những kiểu chữ nào **không** gây lỗi phân tích tên thuộc tính? Những chuỗi nào lại làm liên kết hoặc nhãn bị sai? `required="false"` khiến trường nhập có bắt buộc không?

### Bài C — Đóng và lồng phần tử

~~~html
<div />
<p>Giới thiệu <strong>HTML</p></strong>
<button>
  <button>Gửi</button>
</button>
~~~

Câu hỏi: vì sao không thể dựa vào việc trang “vẫn hiện chữ” để kết luận DOM đã được dựng đúng? Hãy sửa cấu trúc và chỉ dùng một nút gửi phù hợp.

### Tự đối chiếu

<details>
<summary>Xem hướng xử lý và mã tham khảo sau khi thực hành</summary>

**Bài A:** `H2` và `CLASS` được chấp nhận như `h2` và `class` trong HTML. Vấn đề là tên lớp `TieuDe` không khớp bộ chọn `.tieude`. Có thể sửa mã thành:

~~~html
<h2 class="tieu-de">Các bài học</h2>
<p class="mo-ta">Chọn bài bạn muốn học.</p>
~~~

~~~css
.tieu-de { color: navy; }
.mo-ta { font-weight: bold; }
~~~

**Bài B:** `HREF` và `href` cùng một tên thuộc tính HTML; `type="EMAIL"` vẫn là loại nhập email. Tuy nhiên `#lienhe` không khớp `id="LienHe"`, `for="Email"` không khớp `id="email"`, và `required="false"` vẫn khiến ô nhập bắt buộc. Nếu muốn trường email bắt buộc, sửa thành:

~~~html
<h2 id="lien-he">Liên hệ</h2>
<a href="#lien-he">Đến phần liên hệ</a>
<label for="email">Email</label>
<input id="email" name="email" type="email" required>
~~~

Nếu không muốn bắt buộc, **xóa hẳn** thuộc tính `required`.

**Bài C:** `<div />` không tự đóng như trong XML; thẻ `<strong>` và `<p>` đóng không đúng thứ tự; hai nút `<button>` không được lồng vào nhau. Viết:

~~~html
<div>
  <p>Giới thiệu <strong>HTML</strong></p>
  <button type="button">Gửi</button>
</div>
~~~

Trong ví dụ sửa, `type="button"` tạo nút thao tác thông thường; nếu đây là nút gửi một biểu mẫu thực sự, đặt nó trong `<form>` và dùng `type="submit"`. Mã vẫn cần logic xử lý tương ứng với nhiệm vụ của nút.

</details>

## 10. Câu hỏi tự kiểm tra

1. Trong tài liệu `text/html`, `<MAIN>` và `<main>` có tạo hai loại phần tử HTML khác nhau không?
2. `HREF` và `href` có phải hai thuộc tính độc lập trên cùng một thẻ `<a>` không?
3. Vì sao `class="card"` có thể không được CSS `.Card` chọn?
4. Tại sao `type="EMAIL"` có thể được hiểu đúng, còn `id="Email"` không nhất thiết khớp `for="email"`?
5. Thuộc tính `disabled="false"` có vô hiệu hóa trạng thái `disabled` không?
6. Sự khác biệt cơ bản khi phân tích mã theo `text/html` và `application/xhtml+xml` là gì?
7. Vì sao nên giữ nguyên kiểu chữ chuẩn của thuộc tính SVG `viewBox`?
8. Khi nào `<div />` có ý nghĩa tự đóng và khi nào không?
9. Tên `data-course-id` được truy cập qua `dataset` bằng cách viết nào?
10. Làm thế nào kiểm tra sự khác biệt giữa mã HTML ban đầu và cấu trúc DOM mà trình duyệt thực sự tạo ra?

## 11. Ghi nhớ

**Tên thẻ và tên thuộc tính của phần tử HTML khi được phân tích theo cú pháp HTML không phân biệt chữ hoa/chữ thường ASCII**, nhưng nên viết chữ thường để dễ đọc và thống nhất.

**Giá trị thuộc tính không có một quy tắc chung**: `id`, `class` và các chuỗi dữ liệu phải được dùng đúng như đã khai báo; một số giá trị liệt kê như `type="email"` hoặc `method="post"` lại được chuẩn quy định so khớp không phân biệt chữ hoa/chữ thường ASCII. Thuộc tính boolean có ý nghĩa theo **sự hiện diện**, không theo chuỗi `"true"` hay `"false"`.

Quy tắc còn thay đổi theo **ngữ cảnh phân tích**: HTML, XHTML/XML, SVG, CSS và JavaScript có cách xử lý tên khác nhau. Nắm đúng ranh giới này giúp bạn viết tài liệu HTML dễ tiếp cận hơn, tránh lỗi liên kết, nhãn biểu mẫu và tương tác, đồng thời giúp DOM được tạo ra theo cấu trúc mong muốn.
