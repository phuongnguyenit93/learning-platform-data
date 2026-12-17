# Vai trò của HTML trong cấu trúc và ý nghĩa nội dung web

> **Chương:** Nền tảng HTML  
> **Trọng tâm:** HTML mô tả nội dung *là gì*, các phần của nội dung *liên hệ với nhau ra sao*, và trình duyệt cùng các công cụ khác có thể hiểu, sử dụng cấu trúc ấy như thế nào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của HTML trong một trang web, phân biệt vai trò của HTML với CSS và JavaScript.
2. Đọc cấu trúc một tài liệu HTML, nhận biết phần siêu dữ liệu và phần nội dung được hiển thị.
3. Chọn phần tử có ngữ nghĩa phù hợp cho tiêu đề, đoạn văn, điều hướng, bài viết, danh sách, liên kết, dữ liệu dạng bảng và biểu mẫu.
4. Mô tả ở mức nền tảng cách trình duyệt phân tích HTML thành DOM và tải các tài nguyên liên quan.
5. Giải thích vì sao cấu trúc HTML tốt giúp nội dung dễ tiếp cận, dễ bảo trì và vẫn hữu dụng trong một số tình huống CSS, JavaScript hoặc hình ảnh tải chậm hay thất bại.

## 1. HTML đóng vai trò gì trong web?

**HTML (HyperText Markup Language)** là ngôn ngữ đánh dấu dùng để tổ chức nội dung và mô tả ý nghĩa của các thành phần trong một tài liệu web. Nó cho trình duyệt biết đâu là tiêu đề, đoạn văn, danh sách, đường dẫn sang trang khác, dữ liệu dạng bảng hay vùng nhập liệu. Từ *hypertext* nhấn mạnh khả năng liên kết các tài liệu, giúp người dùng di chuyển giữa các nội dung trên web.

Hãy hình dung một trang công bố lịch học:

- **HTML** xác định “Lịch học tuần này” là tiêu đề, danh sách buổi học là dữ liệu có cấu trúc, và “Xem hướng dẫn” là một liên kết.
- **CSS** quy định tiêu đề có màu gì, bảng rộng bao nhiêu, khoảng cách giữa các mục ra sao.
- **JavaScript** có thể bổ sung chức năng lọc lịch theo ngày hoặc cập nhật dữ liệu khi người dùng tương tác.

| Công nghệ | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| HTML | Nội dung này **là gì**, được sắp xếp và liên kết thế nào? | `<h1>`, `<nav>`, `<a>`, `<table>` |
| CSS | Nội dung này **trông như thế nào**? | Màu sắc, bố cục, cỡ chữ, khoảng cách |
| JavaScript | Trang **phản ứng và thay đổi ra sao**? | Mở hộp thoại, kiểm tra điều kiện phức tạp, tải dữ liệu mới |

Đây là cách phân chia trách nhiệm hữu ích, không phải giới hạn tuyệt đối: JavaScript có thể tạo hoặc thay đổi phần tử HTML; CSS cũng có thể ảnh hưởng đến nội dung hiển thị. Tuy vậy, nội dung và hành động quan trọng nên có nền tảng HTML rõ ràng ngay từ đầu.

### HTML không chỉ để “vẽ giao diện”

Hai đoạn mã có thể được CSS làm cho gần như giống hệt nhau:

~~~html
<!-- Chỉ mô tả hình thức bằng tên lớp; chưa thể hiện đây là tiêu đề -->
<div class="tieu-de-lon">Lịch học tuần này</div>

<!-- Thể hiện vai trò tiêu đề cấp cao nhất của nội dung trang -->
<h1>Lịch học tuần này</h1>
~~~

Ở ví dụ thứ nhất, trình duyệt vẫn có thể hiển thị chữ thật lớn. Tuy nhiên, tên lớp `tieu-de-lon` chủ yếu có ý nghĩa với mã CSS hoặc người viết mã. Ở ví dụ thứ hai, `<h1>` biểu thị một tiêu đề trong cấu trúc tài liệu; các công cụ hỗ trợ có thể nhận ra và dùng nó để điều hướng.

**Nguyên tắc:** chọn phần tử theo vai trò của nội dung trước, rồi dùng CSS để quyết định cách trình bày.

## 2. Một phần tử HTML mang thông tin gì?

Một phần tử HTML thường gồm thẻ mở, nội dung và thẻ đóng:

~~~html
<p>Buổi học bắt đầu lúc 09:00.</p>
~~~

Trong đó, `<p>` đánh dấu một đoạn văn. Nhiều phần tử có thể nhận **thuộc tính** để cung cấp thêm thông tin:

~~~html
<a href="/tai-lieu/html-co-ban">Đọc tài liệu HTML cơ bản</a>
<time datetime="2027-01-10">Ngày 10 tháng 1 năm 2027</time>
<img src="/images/phong-hoc.jpg" alt="Học viên ngồi trong phòng thực hành">
~~~

- `href` xác định đích của liên kết; phần chữ “Đọc tài liệu HTML cơ bản” cho người dùng biết sẽ đi đâu.
- `datetime` biểu diễn ngày ở định dạng máy có thể xử lý, trong khi phần chữ hiển thị vẫn tự nhiên với người đọc.
- `src` chỉ vị trí tệp ảnh; `alt` cung cấp nội dung thay thế khi ảnh không xem được và cho công nghệ hỗ trợ.

Không phải phần tử nào cũng có thẻ đóng. Chẳng hạn, `<img>` và `<meta>` là các **void element** trong HTML, không chứa nội dung con và không có thẻ đóng tương ứng.

HTML có quy tắc lồng ghép: nội dung con phải nằm trong cấu trúc phù hợp. Ví dụ, không nên đặt một `<button>` bên trong một `<button>` khác. Trình duyệt có cơ chế sửa lỗi khi phân tích mã đánh dấu không hợp lệ, nhưng DOM thu được có thể khác với cấu trúc mà người viết dự định.

## 3. Bộ khung tối thiểu của một tài liệu HTML

Một tài liệu HTML hiện đại có thể bắt đầu như sau:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Lịch học và tài liệu của lớp HTML cơ bản.">
    <title>Lịch học HTML cơ bản</title>
  </head>
  <body>
    <header>
      <p>Trung tâm học tập</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main>
      <h1>Lịch học HTML cơ bản</h1>
      <p>Xem các buổi học và tài liệu chuẩn bị.</p>
      <h2>Tuần đầu tiên</h2>
      <ul>
        <li>Buổi 1: Cấu trúc tài liệu HTML</li>
        <li>Buổi 2: Liên kết và nội dung có ngữ nghĩa</li>
      </ul>
      <p><a href="/tai-lieu/html-co-ban">Đọc tài liệu trước buổi học</a></p>
    </main>

    <footer>
      <p>Thông tin dành cho học viên.</p>
    </footer>
  </body>
</html>
~~~

Các phần chính có trách nhiệm khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| `<!doctype html>` | Khai báo kiểu tài liệu HTML, giúp trình duyệt sử dụng chế độ kết xuất tiêu chuẩn. |
| `<html lang="vi">` | Phần tử gốc; `lang` cho biết ngôn ngữ chính của tài liệu là tiếng Việt. |
| `<head>` | Chứa siêu dữ liệu và tham chiếu tài nguyên, thường không hiển thị trực tiếp thành nội dung trang. |
| `<meta charset="utf-8">` | Khai báo bảng mã để xử lý văn bản, bao gồm dấu tiếng Việt. |
| `<meta name="viewport" ...>` | Giúp bố cục responsive phù hợp với chiều rộng thiết bị. |
| `<meta name="description" ...>` | Mô tả ngắn về trang, có thể được công cụ tìm kiếm sử dụng. |
| `<title>` | Đặt tên tài liệu, thường xuất hiện trên thẻ trình duyệt và khi lưu dấu trang. |
| `<body>` | Chứa phần nội dung và cấu trúc tương tác mà người dùng làm việc cùng. |

`<title>` và `<h1>` không thay thế cho nhau: `<title>` đặt tên *tài liệu* trong siêu dữ liệu, còn `<h1>` là *tiêu đề nội dung* được hiển thị trong trang.

Trong ví dụ này, kể cả khi chưa có CSS hay JavaScript, người dùng vẫn có thể đọc tiêu đề, duyệt danh sách và nhấp liên kết. Đây là một ưu điểm thực tế của việc bắt đầu bằng HTML phù hợp.

## 4. HTML ngữ nghĩa: thể hiện đúng vai trò của nội dung

**HTML ngữ nghĩa (semantic HTML)** là cách dùng phần tử dựa trên ý nghĩa và chức năng vốn có của nó, thay vì chỉ dựa trên hiệu ứng thị giác. Các phần tử như `<div>` và `<span>` vẫn hữu ích để nhóm nội dung khi không có phần tử ngữ nghĩa phù hợp; bản thân chúng không diễn đạt vai trò cụ thể.

### 4.1. Cấu trúc trang và các vùng nội dung

| Phần tử | Nên dùng khi | Lưu ý |
| --- | --- | --- |
| `<header>` | Vùng mở đầu của trang hoặc một bài viết, có thể chứa tiêu đề và điều hướng | Không phải mọi `<header>` đều là đầu trang toàn cục. |
| `<nav>` | Nhóm liên kết điều hướng chính hoặc quan trọng | Không cần bọc mọi liên kết đơn lẻ trong `<nav>`. |
| `<main>` | Nội dung chính, đặc trưng của trang | Thường có một vùng `<main>` đang hiển thị cho mỗi trang. |
| `<article>` | Nội dung tương đối độc lập, có thể phân phối hoặc đọc riêng | Ví dụ: bài viết, tin tức, bài đăng. |
| `<section>` | Một nhóm nội dung theo chủ đề, thường có tiêu đề | Không dùng thay `<div>` chỉ để tạo bố cục. |
| `<aside>` | Nội dung bổ trợ có liên quan nhưng không phải luồng chính | Ví dụ: giải thích thêm, liên kết tham khảo. |
| `<footer>` | Thông tin kết thúc của trang hoặc một vùng nội dung | Có thể chứa bản quyền, thông tin liên hệ, tài liệu liên quan. |

Ví dụ một bài thông báo có cấu trúc:

~~~html
<main>
  <article>
    <header>
      <h1>Thay đổi lịch học tuần này</h1>
      <p>Cập nhật: <time datetime="2027-01-08">08/01/2027</time></p>
    </header>

    <section aria-labelledby="lich-moi">
      <h2 id="lich-moi">Lịch mới</h2>
      <p>Buổi thực hành chuyển sang sáng thứ Bảy.</p>
    </section>

    <aside>
      <h2>Cần chuẩn bị gì?</h2>
      <p>Mang theo máy tính có trình duyệt hiện đại.</p>
    </aside>
  </article>
</main>
~~~

Tiêu đề, vùng bài viết và vùng thông tin phụ giúp người đọc nhận ra mối quan hệ giữa các phần. Thuộc tính `aria-labelledby="lich-moi"` đặt tên cho vùng `section` theo tiêu đề có `id="lich-moi"`; đây là ví dụ bổ sung nhãn khi cần, không phải yêu cầu phải thêm ARIA cho mọi phần tử HTML.

### 4.2. Tiêu đề, đoạn văn và danh sách

Các cấp `<h1>` đến `<h6>` mô tả thứ bậc tiêu đề. Chọn cấp theo quan hệ giữa các phần nội dung, không theo kích thước chữ mặc định.

~~~html
<h1>Hướng dẫn học HTML</h1>
<h2>Chuẩn bị</h2>
<h3>Cài trình soạn thảo</h3>
<h3>Tạo tệp HTML đầu tiên</h3>
<h2>Thực hành</h2>
~~~

Ở đây, hai mục cấp `<h3>` thuộc mục “Chuẩn bị”; mục “Thực hành” ngang hàng với “Chuẩn bị”. Một trang có thể có nhiều tiêu đề, nhưng thứ bậc phải dễ hiểu khi đọc theo dàn ý. Tránh bỏ cấp tiêu đề tùy tiện chỉ để đạt kiểu chữ mong muốn.

Dùng `<p>` cho đoạn văn, `<ul>` cho danh sách không có thứ tự bắt buộc, `<ol>` cho các bước theo thứ tự, và `<li>` cho từng mục:

~~~html
<h2>Các bước nộp bài</h2>
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Mở tệp bằng trình duyệt để kiểm tra.</li>
  <li>Nộp đường dẫn theo hướng dẫn của lớp.</li>
</ol>
~~~

Không nên dùng một chuỗi `<br>` để giả lập danh sách hay căn lề bằng nhiều dấu cách. Dấu xuống dòng `<br>` phù hợp khi bản thân việc ngắt dòng mang ý nghĩa, chẳng hạn trong địa chỉ hoặc thơ.

### 4.3. Liên kết và nút có nhiệm vụ khác nhau

Một **liên kết** `<a href="...">` đưa người dùng tới tài nguyên hoặc vị trí khác. Một **nút** `<button>` thực hiện hành động trong giao diện, chẳng hạn gửi biểu mẫu hoặc mở một bảng thông tin:

~~~html
<a href="/lich-hoc">Xem lịch học</a>
<button type="button">Hiển thị bộ lọc</button>
~~~

Nút thứ hai chỉ thực sự “hiển thị bộ lọc” khi được kết nối với hành vi thích hợp; HTML chỉ tạo ra điều khiển nút và các hành vi mặc định của nó. Không nên dùng `<div onclick="...">` thay cho nút: `<button>` đã có ngữ nghĩa và khả năng thao tác bằng bàn phím theo mặc định.

Tên liên kết nên mô tả đích đến. “Đọc hướng dẫn nộp bài” có ích hơn một dãy liên kết đều ghi “Bấm vào đây”. Liên kết chỉ có tác dụng điều hướng khi có địa chỉ `href` hợp lệ.

### 4.4. Hình ảnh và nội dung đa phương tiện

Hình ảnh cần văn bản thay thế tương ứng với **mục đích của ảnh trong ngữ cảnh**, không chỉ liệt kê mọi chi tiết nhìn thấy:

~~~html
<figure>
  <img
    src="/images/cau-truc-trang.png"
    alt="Sơ đồ gồm vùng đầu trang, nội dung chính và chân trang"
    width="640"
    height="360">
  <figcaption>Các vùng nội dung trong một bố cục trang đơn giản.</figcaption>
</figure>
~~~

`<figure>` nhóm hình minh họa với chú thích `<figcaption>`. `alt` là lựa chọn thay thế có ý nghĩa nếu ảnh không hiển thị hoặc khi người dùng truy cập bằng công nghệ hỗ trợ. Nếu ảnh **chỉ để trang trí** và không truyền tải thông tin, thường dùng `alt=""` để tránh lặp thông tin không cần thiết. Nếu một sơ đồ mang nhiều dữ liệu, có thể cần phần giải thích đầy đủ bằng văn bản ở gần hình.

Với âm thanh, video, các phần tử `<audio>` và `<video>` cho biết loại nội dung; `controls` yêu cầu trình duyệt cung cấp điều khiển phát. Video có lời nói quan trọng nên có phụ đề chính xác; nội dung âm thanh cần bản chép lời phù hợp:

~~~html
<video controls width="640" preload="metadata">
  <source src="/media/gioi-thieu-html.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/gioi-thieu-html.vi.vtt"
    srclang="vi"
    label="Phụ đề tiếng Việt">
  Trình duyệt không hỗ trợ phát video này.
</video>
~~~

Đoạn mã trên giả định các tệp video và phụ đề thực sự tồn tại. Phần văn bản bên trong `<video>` hỗ trợ tình huống trình duyệt không hỗ trợ phần tử, nhưng không thay thế cho phụ đề hoặc nội dung văn bản cần thiết.

### 4.5. Bảng cho dữ liệu, biểu mẫu cho nhập liệu

Dùng bảng khi dữ liệu có quan hệ giữa hàng và cột, thay vì dùng `<table>` chỉ để xếp bố cục thành các ô:

~~~html
<table>
  <caption>Lịch học tuần đầu tiên</caption>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời gian</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">1</th>
      <td>Cấu trúc HTML</td>
      <td>09:00–10:30</td>
    </tr>
    <tr>
      <th scope="row">2</th>
      <td>HTML ngữ nghĩa</td>
      <td>09:00–10:30</td>
    </tr>
  </tbody>
</table>
~~~

`<caption>` đặt tên bảng; `<th>` đánh dấu ô tiêu đề; `scope="col"` hoặc `scope="row"` chỉ quan hệ của ô tiêu đề với cột hoặc hàng. Các mối liên hệ này giúp người dùng, đặc biệt người dùng công cụ đọc màn hình, hiểu ô dữ liệu thuộc ngữ cảnh nào.

Với biểu mẫu, quan trọng nhất là mỗi ô nhập có **nhãn rõ ràng**, loại dữ liệu phù hợp và cách gửi có chủ đích:

~~~html
<form action="/dang-ky" method="post">
  <div>
    <label for="ho-ten">Họ và tên</label>
    <input id="ho-ten" name="hoTen" type="text" autocomplete="name" required>
  </div>
  <div>
    <label for="email">Email liên hệ</label>
    <input id="email" name="email" type="email" autocomplete="email" required>
  </div>
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

`for` của `<label>` trỏ tới `id` của ô nhập. `name` là tên trường được gửi trong dữ liệu biểu mẫu. `type="email"` và `required` kích hoạt một số kiểm tra cơ bản của trình duyệt, nhưng **máy chủ vẫn phải kiểm tra và xử lý dữ liệu**; đường dẫn `/dang-ky` trong ví dụ phải có phía máy chủ tiếp nhận thì thao tác gửi mới hoàn tất. `placeholder`, nếu có, chỉ là gợi ý và không thay thế nhãn.

## 5. Cấu trúc HTML có ích cho những ai?

### Người đọc và người dùng công nghệ hỗ trợ

Tiêu đề đúng cấp, điều hướng `<nav>`, nội dung chính `<main>`, tên liên kết rõ ràng, nhãn biểu mẫu và tiêu đề bảng tạo ra những “điểm mốc” để tìm thông tin. Người dùng trình đọc màn hình có thể duyệt theo tiêu đề hoặc loại điều khiển; người dùng bàn phím có thể di chuyển tới liên kết, nút và trường nhập liệu chuẩn.

Ngữ nghĩa đúng **là nền tảng**, chưa tự động bảo đảm khả năng tiếp cận: còn cần tương phản màu phù hợp, thứ tự bàn phím hợp lý, trạng thái focus dễ nhận biết, nội dung thay thế chính xác và cách tương tác dễ hiểu. Khi HTML gốc đã có phần tử phù hợp, công việc bổ sung những yêu cầu này thường đơn giản hơn.

### Trình duyệt, công cụ tìm kiếm và các chương trình khác

Trình duyệt dùng HTML để xây dựng cấu trúc trang và áp dụng các hành vi mặc định. Công cụ tìm kiếm và các hệ thống xử lý nội dung có thể khai thác tiêu đề, liên kết, siêu dữ liệu và cấu trúc văn bản để hiểu chủ đề. HTML có ngữ nghĩa là một tín hiệu hữu ích, **không phải cam kết** trang sẽ xếp hạng tìm kiếm cao.

### Người phát triển và người bảo trì

Mã `<article>`, `<nav>`, `<button>` dễ bộc lộ ý định hơn các nhóm `<div>` không tên. Việc phân biệt cấu trúc với trình bày giúp cập nhật CSS, thêm tính năng hoặc thay đổi nội dung mà ít phải đoán chức năng của từng khối.

## 6. Từ mã HTML đến DOM trên trình duyệt

HTML là **mã nguồn tài liệu** được tải về. **DOM (Document Object Model)** là biểu diễn dạng cây của tài liệu mà trình duyệt tạo ra trong quá trình phân tích HTML. Mỗi phần tử trở thành một nút trong cây và có quan hệ cha, con, anh chị em.

Ví dụ:

~~~html
<main>
  <h1>Khóa học HTML</h1>
  <p>Học cách xây dựng tài liệu có cấu trúc.</p>
</main>
~~~

Cây DOM có thể hình dung:

~~~text
main
├── h1
│   └── "Khóa học HTML"
└── p
    └── "Học cách xây dựng tài liệu có cấu trúc."
~~~

Luồng xử lý cơ bản:

1. Trình duyệt nhận tài liệu HTML qua mạng hoặc từ nguồn cục bộ.
2. Bộ phân tích cú pháp đọc các ký tự HTML, nhận diện thẻ, thuộc tính, văn bản và xây dựng các nút DOM. Quá trình có thể bắt đầu trước khi toàn bộ tệp được tải xong.
3. Khi gặp tài nguyên như CSS, JavaScript, hình ảnh hoặc video, trình duyệt có thể bắt đầu yêu cầu tải các tệp liên quan theo quy tắc của từng loại tài nguyên.
4. CSS góp phần xác định cách nội dung được trình bày; trình duyệt phối hợp thông tin cấu trúc và kiểu dáng để bố trí và vẽ trang.
5. JavaScript, nếu được chạy, có thể đọc hoặc thay đổi DOM; do đó DOM tại một thời điểm không nhất thiết giống hoàn toàn với HTML ban đầu.

Ví dụ, đoạn mã:

~~~html
<h1 id="tieu-de">Bài học HTML</h1>
<script defer src="/js/bai-hoc.js"></script>
~~~

cho phép tệp JavaScript truy cập phần tử có `id="tieu-de"` và thay đổi nội dung khi cần. Với script ngoài có `defer` trong ngữ cảnh phân tích tài liệu thông thường, trình duyệt tải script song song và thực thi sau khi HTML đã được phân tích, trước sự kiện `DOMContentLoaded`. Phần nội dung tiêu đề ban đầu vẫn hiện diện trong HTML dù script không tải được.

Lưu ý rằng tài nguyên tải theo các đường khác nhau và có thể ảnh hưởng tốc độ hiển thị: CSS có thể chặn việc dựng hình trong một số tình huống; script thông thường có thể chặn quá trình phân tích; ảnh có thể xuất hiện muộn. Không nên đồng nhất “HTML đã nhận”, “DOM đã phân tích xong” và “mọi tài nguyên đã tải xong”.

## 7. Vì sao HTML tốt giúp trang vẫn hữu dụng khi tải chậm hoặc gặp lỗi?

Một trang có thể gặp tình huống đường truyền yếu, ảnh bị thiếu, CSS lỗi, JavaScript bị chặn hoặc API trả kết quả chậm. **Cấu trúc HTML hữu ích ngay từ đầu** giúp giảm mức độ phụ thuộc vào các tài nguyên bổ sung.

| Tình huống | Nếu HTML có cấu trúc và nội dung phù hợp |
| --- | --- |
| CSS chưa tải hoặc bị lỗi | Tiêu đề, đoạn văn, danh sách và liên kết vẫn có thứ tự đọc hợp lý; giao diện kém đẹp hơn nhưng nội dung cốt lõi có thể đọc được. |
| JavaScript chưa tải hoặc không chạy | Liên kết `<a href>` vẫn điều hướng; biểu mẫu HTML chuẩn vẫn có thể gửi đến máy chủ nếu máy chủ hỗ trợ. |
| Hình ảnh không tải được | `alt` hữu ích có thể thay thế ý nghĩa thiết yếu của hình; nội dung văn bản khác vẫn sử dụng được. |
| Video không phát được | Phụ đề hoặc bản chép lời độc lập có thể giúp người dùng tiếp cận phần thông tin tương ứng. |
| Mạng chậm | Trình duyệt có thể phân tích nội dung HTML theo dòng dữ liệu đến, người đọc có cơ hội thấy thông tin trước khi tất cả tài nguyên hoàn tất. |

Đây là tư duy **tăng cường dần (progressive enhancement)**: cung cấp nội dung và chức năng cơ bản bằng HTML, bổ sung trình bày qua CSS và tính năng nâng cao bằng JavaScript khi phù hợp. Tư duy này không có nghĩa mọi ứng dụng đều hoạt động hoàn toàn khi mất JavaScript; nếu chức năng phụ thuộc vào dữ liệu chỉ được tải bằng JavaScript, cần thiết kế cơ chế dự phòng tương ứng.

Một vài quyết định thực tế:

- Nếu văn bản là nội dung chính, đưa nó vào HTML ngay từ đầu hoặc bảo đảm có đường tải và trạng thái dự phòng rõ ràng.
- Dùng liên kết thực cho điều hướng; không tạo chữ “liên kết” chỉ bằng màu xanh và sự kiện click.
- Dùng nút thực cho hành động; thông báo lỗi biểu mẫu cần diễn đạt bằng chữ chứ không chỉ bằng màu.
- Chỉ dùng ảnh thay cho văn bản khi thật sự thích hợp; cung cấp `alt` hoặc nội dung giải thích khi ảnh mang ý nghĩa.
- Dành chỗ cho ảnh bằng kích thước phù hợp khi biết trước để hạn chế dịch chuyển bố cục trong lúc tải.

**Giới hạn cần hiểu đúng:** nếu chính tệp HTML chưa được tải về, người dùng không thể xem nội dung chỉ vì trang “có HTML ngữ nghĩa”. HTML tốt giúp trang bền vững hơn trước lỗi ở các thành phần phụ trợ, không giải quyết mọi lỗi mạng hoặc máy chủ.

## 8. So sánh một cách đánh dấu chưa tốt và cách đánh dấu phù hợp hơn

Giả sử cần hiển thị tiêu đề “Tài liệu chuẩn bị”, hai bước chuẩn bị và một đường dẫn tới tài liệu.

**Cách khó hiểu về ngữ nghĩa:**

~~~html
<div class="chu-lon">Tài liệu chuẩn bị</div>
<div>1. Cài trình duyệt</div>
<div>2. Tạo tệp HTML</div>
<div class="link" onclick="moTaiLieu()">Xem thêm</div>
~~~

Nhược điểm: tiêu đề không được nhận diện là heading; hai bước không được mã hóa là danh sách có thứ tự; vùng “Xem thêm” chỉ hoạt động nếu hàm JavaScript tồn tại, thiếu hành vi điều hướng và bàn phím mặc định của liên kết.

**Cách thể hiện ý nghĩa rõ ràng hơn:**

~~~html
<section aria-labelledby="tai-lieu">
  <h2 id="tai-lieu">Tài liệu chuẩn bị</h2>
  <ol>
    <li>Cài trình duyệt</li>
    <li>Tạo tệp HTML</li>
  </ol>
  <p><a href="/tai-lieu/chuan-bi">Đọc tài liệu chuẩn bị</a></p>
</section>
~~~

Lúc này, cả trình duyệt và người đọc mã đều thấy rõ đây là một mục nội dung, gồm tiêu đề, các bước theo thứ tự và liên kết. Có thể dùng CSS để tạo giao diện mong muốn mà không thay đổi ý nghĩa cấu trúc.

## 9. Thực hành tự kiểm tra

### Bài tập

Bạn đang tạo trang “Thông báo lớp học” với các yêu cầu:

1. Trên thẻ trình duyệt hiển thị tên “Thông báo lớp học”; tài liệu khai báo nội dung tiếng Việt.
2. Trong trang có tiêu đề chính “Lớp HTML đổi phòng học”.
3. Có đoạn mô tả, danh sách hai vật dụng cần mang theo và liên kết đến trang sơ đồ phòng học ở `/so-do-phong`.
4. Nội dung chính phân biệt với phần điều hướng và chân trang.
5. Khi CSS chưa tải hoặc JavaScript không chạy, thông báo vẫn đọc được và liên kết vẫn truy cập được.

Hãy viết một tài liệu HTML tối thiểu đáp ứng yêu cầu. Với mỗi phần tử quan trọng, tự trả lời: “Nó diễn tả vai trò gì?” trước khi nghĩ đến màu sắc hoặc bố cục.

<details>
<summary>Gợi ý đối chiếu sau khi tự làm</summary>

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông báo lớp học</title>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
      </nav>
    </header>
    <main>
      <article>
        <h1>Lớp HTML đổi phòng học</h1>
        <p>Buổi thực hành tuần này được chuyển sang phòng B203.</p>
        <h2>Cần mang theo</h2>
        <ul>
          <li>Máy tính xách tay</li>
          <li>Sổ ghi chép</li>
        </ul>
        <p><a href="/so-do-phong">Xem sơ đồ phòng học</a></p>
      </article>
    </main>
    <footer>
      <p>Thông báo của lớp HTML.</p>
    </footer>
  </body>
</html>
~~~

Đối chiếu các điểm: `lang`, `title`, `h1`, `main`, `article`, `ul`/`li` và liên kết có `href`. Việc chọn `ul` ở đây phù hợp vì thứ tự hai vật dụng không quan trọng. Không cần JavaScript để liên kết hoạt động.

</details>

### Câu hỏi suy ngẫm

1. Một dòng chữ được CSS làm to và in đậm có tự động trở thành tiêu đề trong cấu trúc tài liệu không? Vì sao?
2. Khi nào dùng `<a>`, khi nào dùng `<button>`?
3. Khác biệt giữa mã HTML nhận từ máy chủ và DOM trong trình duyệt là gì?
4. Nếu ảnh minh họa không tải được, thuộc tính nào có thể truyền tải thông tin thay thế? Nội dung của thuộc tính đó nên được viết theo nguyên tắc gì?
5. Điều gì vẫn sử dụng được nếu CSS hoặc JavaScript gặp lỗi? Điều gì cần hỗ trợ thêm từ phía máy chủ?

## 10. Ghi nhớ và tiêu chí tự đánh giá

HTML không chỉ xác định vị trí các khối trên màn hình. Nó mô tả **cấu trúc, quan hệ và ý nghĩa** của nội dung web: tiêu đề là tiêu đề, liên kết là đường điều hướng, bảng là dữ liệu theo hàng cột và biểu mẫu là nơi nhập thông tin. CSS và JavaScript giúp trình bày và mở rộng hành vi, còn DOM là cấu trúc tài liệu được trình duyệt xây dựng và có thể thay đổi trong thời gian chạy.

Trước khi hoàn thành một trang HTML, hãy tự kiểm tra:

- Tài liệu có `<!doctype html>`, `lang`, `charset` và `title` phù hợp không?
- Người đọc có nhận ra nội dung chính và các cấp tiêu đề theo thứ tự hợp lý không?
- Danh sách, bảng, liên kết, nút và ô nhập có dùng phần tử đúng chức năng không?
- Hình ảnh có văn bản thay thế thích hợp, biểu mẫu có nhãn, dữ liệu bảng có tiêu đề không?
- Nếu tạm tắt CSS hoặc JavaScript, nội dung quan trọng có còn đọc được và các đường điều hướng cơ bản có còn hoạt động không?

Nếu trả lời được những câu hỏi đó, bạn đã nắm được vai trò cốt lõi của HTML: tạo một nền tảng nội dung có ý nghĩa để con người, trình duyệt và các công cụ khác cùng sử dụng.
