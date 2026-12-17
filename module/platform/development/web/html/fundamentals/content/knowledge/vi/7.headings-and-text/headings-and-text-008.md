# Tạo cấu trúc nội dung dễ đọc khi không có CSS

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao một trang vẫn cần có **trình tự đọc rõ ràng** khi CSS chưa tải hoặc tải thất bại.
- Tạo hệ thống tiêu đề bằng `<h1>` đến `<h6>` phản ánh đúng **cấu trúc nội dung**, thay vì chỉ chọn theo cỡ chữ.
- Sử dụng đoạn văn, danh sách, trích dẫn, liên kết, văn bản nhấn mạnh và các phần tử liên quan đúng ngữ nghĩa.
- Viết HTML mà người dùng vẫn đọc, tìm ý chính, mở liên kết và dùng biểu mẫu cơ bản khi thiếu CSS hoặc JavaScript.
- Phát hiện bố cục phụ thuộc CSS làm sai **thứ tự nội dung trong DOM** và tự kiểm tra trang ở chế độ không có stylesheet.

Bài thuộc chương **Tiêu đề và văn bản** của module **WEB_HTML**. Mục tiêu của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện rõ ràng; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM, tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Đối với văn bản, tư duy quan trọng nhất là: **nội dung và thứ tự đọc phải nằm trong HTML; CSS bổ sung cách trình bày**.

## 1. “Không có CSS” thực sự có nghĩa gì?

Khi một trang dùng stylesheet ngoài:

~~~html
<link rel="stylesheet" href="/assets/site.css">
~~~

trình duyệt có thể chưa tải xong tệp, nhận lỗi `404`, không kết nối được máy chủ lưu CSS hoặc bị người dùng/công cụ chặn stylesheet. Lúc này, cấu trúc HTML vẫn có thể được phân tích thành **DOM**. Trình duyệt vẫn áp dụng những **kiểu mặc định của chính nó** (*user-agent stylesheet*) để thể hiện tiêu đề, đoạn văn, danh sách, liên kết và nhiều phần tử khác.

Vì vậy, “không có CSS” trong bài này chủ yếu có nghĩa là **không có CSS do tác giả cung cấp**. Trang không nhất thiết trở thành một khối ký tự hoàn toàn không có định dạng. Chẳng hạn, trình duyệt thường hiển thị tiêu đề bằng chữ đậm, danh sách có ký hiệu đầu dòng và liên kết có gạch chân, nhưng chi tiết mặc định có thể khác giữa các trình duyệt.

So sánh hai cách viết:

~~~html
<!-- Chỉ mô tả hình thức: bỏ CSS sẽ mất dấu hiệu tiêu đề -->
<div class="title">Hướng dẫn học HTML</div>
<div class="subtitle">Cấu trúc tài liệu</div>
<div class="paragraph">HTML giúp tổ chức nội dung.</div>
~~~

~~~html
<!-- Cấu trúc có nghĩa ngay cả khi thiếu CSS -->
<main>
  <h1>Hướng dẫn học HTML</h1>
  <h2>Cấu trúc tài liệu</h2>
  <p>HTML giúp tổ chức nội dung.</p>
</main>
~~~

Ở ví dụ thứ hai, trình duyệt và công nghệ hỗ trợ nhận ra một **tiêu đề chính**, một **tiêu đề cấp dưới** và một **đoạn văn**. CSS có thể thay đổi kích thước, màu, khoảng cách; nó không cần tạo ra những ý nghĩa ấy.

### Các dấu hiệu của một trang còn dễ đọc

Khi chỉ xem HTML cơ bản, người đọc nên:

1. Nhận ra chủ đề chính và các phần lớn nhờ tiêu đề.
2. Đọc nội dung theo thứ tự tự nhiên từ trên xuống.
3. Nhìn thấy ranh giới giữa các đoạn, nhóm ý và danh sách.
4. Biết liên kết dẫn đến đâu qua văn bản liên kết.
5. Hiểu bảng, biểu mẫu, hình minh họa nhờ tên, nhãn, tiêu đề hoặc mô tả.
6. Tìm được phần nội dung quan trọng mà không cần tương tác bằng JavaScript.

Các yêu cầu này còn hữu ích cho trình đọc màn hình, chế độ đọc đơn giản (*reader mode*), trình thu thập nội dung và môi trường mạng kém ổn định.

## 2. Bắt đầu từ khung tài liệu có thứ tự đọc hợp lý

Một tài liệu hoàn chỉnh có thể bắt đầu rất giản dị:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML: tiêu đề và văn bản</title>
  </head>
  <body>
    <header>
      <p><a href="/">Thư viện học Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">HTML</a></li>
          <li><a href="/css">CSS</a></li>
        </ul>
      </nav>
    </header>

    <main>
      <article>
        <h1>Tiêu đề và văn bản trong HTML</h1>
        <p>Học cách chia nội dung thành những phần dễ theo dõi.</p>

        <section>
          <h2>Vì sao cấu trúc quan trọng?</h2>
          <p>Nội dung có thứ tự rõ ràng dễ đọc hơn.</p>
        </section>
      </article>
    </main>

    <footer>
      <p>© Thư viện học Web</p>
    </footer>
  </body>
</html>
~~~

Các phần tử có công việc riêng:

- `<!doctype html>` yêu cầu chế độ tiêu chuẩn của HTML hiện đại.
- `<html lang="vi">` khai báo ngôn ngữ chính, hữu ích cho công nghệ hỗ trợ phát âm văn bản.
- `<meta charset="utf-8">` giúp trình duyệt giải mã đúng ký tự tiếng Việt.
- `<title>` đặt tên tài liệu trên tab và những ngữ cảnh liên quan; đây không phải tiêu đề hiển thị thay cho `<h1>`.
- `<header>` chứa phần giới thiệu, `<nav>` nhóm liên kết điều hướng quan trọng, `<main>` chứa nội dung chính, `<footer>` chứa thông tin chân trang.
- `<article>` phù hợp với nội dung tương đối độc lập như một bài học hoặc bài viết.
- `<h1>` và `<h2>` tạo điểm tựa để tìm ý chính ngay trong DOM.

**Đặt nội dung chính vào HTML ban đầu** khi có thể. Nếu dùng JavaScript để tạo mọi tiêu đề và đoạn văn sau khi tải trang, người dùng có thể thấy vùng trống hoặc thiếu thông tin khi script lỗi. Những ứng dụng đặc biệt có thể có cơ chế dựng khác nhau, nhưng mục tiêu vẫn là cung cấp nội dung cốt lõi một cách đáng tin cậy.

## 3. Thiết kế phân cấp tiêu đề bằng `<h1>` đến `<h6>`

Tiêu đề là “bản đồ” của tài liệu. Sáu cấp từ `<h1>` đến `<h6>` biểu thị **mức độ phân cấp**, không phải sáu cỡ chữ cố định.

Một cấu trúc hợp lý:

~~~html
<main>
  <h1>Hướng dẫn xây dựng trang HTML</h1>

  <section>
    <h2>Chuẩn bị</h2>
    <p>Kiểm tra mã hóa và xác định nội dung cần trình bày.</p>

    <section>
      <h3>Đặt tên tài liệu</h3>
      <p>Sử dụng title mô tả rõ chủ đề.</p>
    </section>

    <section>
      <h3>Chọn ngôn ngữ</h3>
      <p>Đặt lang phù hợp với ngôn ngữ của trang.</p>
    </section>
  </section>

  <section>
    <h2>Viết nội dung</h2>
    <p>Chia văn bản thành các phần và đoạn dễ theo dõi.</p>
  </section>
</main>
~~~

Sơ đồ phân cấp tương ứng:

~~~text
h1 Hướng dẫn xây dựng trang HTML
├── h2 Chuẩn bị
│   ├── h3 Đặt tên tài liệu
│   └── h3 Chọn ngôn ngữ
└── h2 Viết nội dung
~~~

### Quy tắc thực hành

1. Với một trang tài liệu thông thường, hãy dùng **một tiêu đề chính `<h1>`** mô tả nội dung chính. HTML không tuyệt đối cấm mọi trường hợp có nhiều `<h1>`, nhưng một tiêu đề chính rõ ràng giúp người học và công nghệ hỗ trợ định hướng dễ hơn.
2. Các chủ đề ngang hàng dùng **cùng cấp tiêu đề**. Hai phần lớn của bài thường là hai `<h2>`, không phải một `<h2>` và một `<h4>` chỉ vì muốn kiểu chữ khác nhau.
3. Khi thêm một mục con, tiến **một cấp** từ tiêu đề của mục cha; tránh nhảy từ `<h2>` thẳng xuống `<h4>` nếu không có lý do cấu trúc thực sự.
4. Không chọn cấp tiêu đề để được chữ lớn hoặc nhỏ. Nếu cần `<h2>` trông nhỏ hơn một nhãn trang, hãy chỉnh bằng CSS mà vẫn giữ cấp `<h2>`.
5. Tiêu đề phải mô tả nội dung tiếp theo. Đừng đặt `<h3>` chỉ để tạo khoảng cách hoặc chứa biểu tượng không mang ý nghĩa.

**Ví dụ sai vì nhảy cấp theo sở thích trình bày:**

~~~html
<h1>Bài học HTML</h1>
<h4>Khái niệm cơ bản</h4>
<p>...</p>
<h6>Ví dụ</h6>
<p>...</p>
~~~

**Sửa theo quan hệ nội dung:**

~~~html
<h1>Bài học HTML</h1>
<h2>Khái niệm cơ bản</h2>
<p>...</p>
<h3>Ví dụ</h3>
<p>...</p>
~~~

Khi nội dung dài, bạn có thể thử dùng trình đọc màn hình hoặc công cụ kiểm tra accessibility để liệt kê tiêu đề. Nếu chỉ đọc danh sách tiêu đề mà vẫn đoán được bố cục nội dung, phân cấp thường đã tương đối hữu ích.

### `<section>` và tiêu đề có thay thế nhau không?

Không. `<section>` nhóm nội dung theo một chủ đề, còn `<h2>` hay `<h3>` cho biết **tên và cấp** của chủ đề. Thông thường, một `<section>` nên có tiêu đề rõ ràng nếu nó thực sự là một phần nội dung độc lập. Nhưng **không cần bọc mọi `<h2>` hoặc mọi đoạn văn vào `<section>`**. Nếu chỉ có một mục tiêu đề theo sau vài đoạn, một luồng `<h2>` và `<p>` trực tiếp trong `<article>` cũng hoàn toàn hợp lý.

## 4. Viết đoạn văn để trình duyệt giữ được mạch đọc

`<p>` đánh dấu một đoạn văn, tức một đơn vị nội dung tương đối hoàn chỉnh. Hãy chia đoạn khi chuyển ý, thay vì tạo khoảng trống bằng nhiều thẻ `<br>`:

~~~html
<h2>Vì sao dùng HTML có ngữ nghĩa?</h2>

<p>
  Một tài liệu HTML có cấu trúc cho người đọc biết đâu là
  tiêu đề, đoạn giải thích và danh sách công việc.
</p>

<p>
  Cách tổ chức này cũng giúp trình duyệt và công nghệ hỗ trợ
  hiểu các phần của tài liệu.
</p>
~~~

**Không nên** dùng cách sau chỉ để có khoảng trắng giữa các đoạn:

~~~html
Một tài liệu HTML có cấu trúc.<br><br>
Nội dung vẫn cần dễ đọc khi thiếu CSS.
~~~

`<br>` biểu thị **ngắt dòng có ý nghĩa trong nội dung**, ví dụ địa chỉ bưu chính hoặc các dòng thơ; không phải công cụ tạo khoảng cách giữa hai đoạn. Tương tự, không dùng một chuỗi `&nbsp;` để đẩy văn bản qua bên phải: cách này gây khó khăn khi độ rộng màn hình thay đổi.

### Khoảng trắng trong mã nguồn và trình bày

Trong luồng văn bản thông thường của HTML, nhiều khoảng trắng và lần xuống dòng liền nhau thường được trình duyệt **gộp lại khi hiển thị**. Ví dụ:

~~~html
<p>
  HTML      có thể
  chứa nhiều khoảng trắng trong mã nguồn.
</p>
~~~

Nội dung vẫn xuất hiện như một đoạn văn liên tục theo cơ chế xử lý khoảng trắng thông thường. Vì vậy:

- Dùng `<p>` để phân đoạn, `<h2>` để đặt tiêu đề và `<ul>` để nhóm ý.
- Nếu cần giữ chính xác xuống dòng hoặc khoảng trắng trong một đoạn mã, dùng `<pre>` phù hợp với ngữ cảnh.
- Không dùng thụt lề bằng dấu cách hoặc xuống dòng tùy ý để thay cho ngữ nghĩa của phần tử.

## 5. Dùng danh sách khi nội dung thực sự là một tập hợp mục

Danh sách làm rõ các ý song song hoặc chuỗi bước, kể cả khi trình duyệt chỉ áp dụng kiểu mặc định.

| Phần tử | Ý nghĩa | Nên dùng khi |
| --- | --- | --- |
| `<ul>` | Danh sách không thứ tự | Các tính năng, nhóm lợi ích, tập hợp mục ngang hàng. |
| `<ol>` | Danh sách có thứ tự | Quy trình theo bước, thứ tự ưu tiên hoặc các mục có trình tự quan trọng. |
| `<li>` | Một mục trong `<ul>` hoặc `<ol>` | Mỗi bước hoặc mỗi ý trong danh sách. |
| `<dl>`, `<dt>`, `<dd>` | Danh sách thuật ngữ–mô tả, cặp tên–giá trị | Bảng chú giải ngắn, mô tả thuộc tính hoặc dữ kiện. |

**Danh sách không thứ tự:**

~~~html
<h2>Điều cần chuẩn bị</h2>
<ul>
  <li>Trình soạn thảo văn bản.</li>
  <li>Trình duyệt để xem kết quả.</li>
  <li>Một tệp HTML có mã hóa UTF-8.</li>
</ul>
~~~

**Danh sách theo trình tự:**

~~~html
<h2>Các bước tạo trang</h2>
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Viết khung tài liệu HTML.</li>
  <li>Thêm tiêu đề, đoạn và liên kết.</li>
  <li>Mở trang trong trình duyệt để kiểm tra.</li>
</ol>
~~~

**Danh sách mô tả:**

~~~html
<h2>Thuật ngữ</h2>
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu cấu trúc và ngữ nghĩa nội dung.</dd>

  <dt>DOM</dt>
  <dd>Mô hình đối tượng của tài liệu đang được trình duyệt xử lý.</dd>
</dl>
~~~

Nếu cần danh sách lồng nhau, đặt danh sách con **bên trong `<li>` của mục cha**:

~~~html
<ul>
  <li>
    Nội dung
    <ul>
      <li>Tiêu đề</li>
      <li>Đoạn văn</li>
    </ul>
  </li>
  <li>Điều hướng</li>
</ul>
~~~

Không dùng nhiều dấu gạch ngang viết như văn bản thuần rồi trông chờ CSS biến chúng thành danh sách. Cũng không nên chọn `<ol>` chỉ vì muốn trình duyệt tự đánh số, nếu các mục thực chất không có thứ tự.

## 6. Diễn đạt ý nghĩa của văn bản bên trong đoạn

Các phần tử văn bản nội tuyến cho biết **một cụm từ đóng vai trò gì**, thay vì chỉ làm đẹp:

| Phần tử | Ý nghĩa chính | Ví dụ |
| --- | --- | --- |
| `<strong>` | Mức độ quan trọng, nghiêm trọng hoặc khẩn cấp. | “Lưu ý: thao tác này sẽ xóa dữ liệu.” |
| `<em>` | Nhấn mạnh một từ hoặc cụm trong câu. | “Hãy kiểm tra *trước khi* gửi.” |
| `<code>` | Đoạn mã hoặc tên kỹ thuật trong nội dung. | `<code>index.html</code>` |
| `<kbd>` | Đầu vào của người dùng, thường là phím bấm. | `<kbd>Enter</kbd>` |
| `<abbr>` | Từ viết tắt; có thể giải thích trong văn bản hoặc `title`. | `<abbr title="HyperText Markup Language">HTML</abbr>` |
| `<mark>` | Đánh dấu nội dung liên quan trong ngữ cảnh. | Từ trùng với truy vấn tìm kiếm. |
| `<time>` | Ngày/giờ hoặc khoảng thời gian có thể biểu diễn bằng máy. | `<time datetime="2026-12-16">16/12/2026</time>` |

Ví dụ:

~~~html
<p>
  <strong>Quan trọng:</strong> Hãy lưu tệp
  <code>index.html</code> trước khi bấm
  <kbd>Ctrl</kbd> + <kbd>S</kbd>.
</p>

<p>
  Bạn cần kiểm tra kết quả <em>ngay cả khi không tải được CSS</em>.
</p>
~~~

Đừng dùng `<strong>` chỉ vì muốn chữ đậm ở mọi nơi, hoặc dùng `<em>` chỉ vì muốn chữ nghiêng. Nếu chỉ cần hình thức, CSS là nơi thích hợp. Nhưng khi thật sự có mức quan trọng hoặc nhấn mạnh trong ý nghĩa câu, HTML nên thể hiện điều đó.

### Trích dẫn, mã nguồn và đường phân tách

Đối với trích dẫn độc lập, `<blockquote>` biểu thị một khối được trích từ nguồn khác. Nếu có nguồn trực tuyến, có thể dùng thuộc tính `cite` để chỉ URL nguồn, nhưng vẫn nên hiển thị thông tin nguồn trong nội dung khi cần:

~~~html
<figure>
  <blockquote>
    <p>Viết nội dung theo trình tự để người đọc hiểu ý trước khi trang được tạo kiểu.</p>
  </blockquote>
  <figcaption>Nguyên tắc biên soạn minh họa của nhóm học tập.</figcaption>
</figure>
~~~

Đây là câu minh họa do bài học tự đặt ra, **không phải trích dẫn từ một tiêu chuẩn**. Nếu chỉ trích một cụm ngắn nằm trong câu, có thể dùng `<q>`.

Đối với mã cần giữ các dòng và khoảng trắng:

~~~html
<pre><code>&lt;h1&gt;Bài học HTML&lt;/h1&gt;
&lt;p&gt;Một đoạn văn.&lt;/p&gt;</code></pre>
~~~

Trong nội dung `<code>` muốn hiện dấu `<` hoặc `>` như ký tự, cần escape thành `&lt;` và `&gt;` để tránh bị trình duyệt phân tích thành thẻ HTML thật. Với nội dung dài, một khối `<pre>` có thể quá rộng màn hình nhỏ khi chưa có CSS; hãy trình bày dòng mã ngắn, có chỗ ngắt hợp lý trong tài liệu hướng dẫn.

`<hr>` thể hiện **chuyển đoạn chủ đề** (*thematic break*), không phải cách tạo đường kẻ trang trí sau mọi tiêu đề:

~~~html
<p>Phần tổng kết của câu chuyện thứ nhất.</p>
<hr>
<p>Một cảnh mới bắt đầu.</p>
~~~

## 7. Liên kết có ý nghĩa kể cả khi bỏ giao diện

Một liên kết có `href` thật giúp người đọc tự chọn đích và dùng được bằng bàn phím:

~~~html
<p>
  Đọc tiếp <a href="/html/bieu-mau">hướng dẫn biểu mẫu HTML</a>
  để tìm hiểu cách nhận dữ liệu.
</p>
~~~

Liên kết có văn bản “Bấm vào đây” thường thiếu ngữ cảnh, nhất là khi người dùng liệt kê tất cả các liên kết bằng công nghệ hỗ trợ. Hãy mô tả **đích đến hoặc hành động** ngay trong tên liên kết.

Đối với mục lục nội trang, liên kết cần trỏ đến `id` thật:

~~~html
<nav aria-label="Mục lục bài học">
  <ul>
    <li><a href="#muc-tieu">Mục tiêu</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
  </ul>
</nav>

<main>
  <h1>Hướng dẫn HTML</h1>

  <section id="muc-tieu">
    <h2>Mục tiêu</h2>
    <p>...</p>
  </section>

  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>...</p>
  </section>
</main>
~~~

Trình duyệt có thể đi đến mục tiêu bằng **chức năng điều hướng gốc của URL fragment**, không cần viết JavaScript. Nếu CSS thất bại, danh sách mục lục và các `id` vẫn tồn tại trong DOM.

### Tên và mô tả của nội dung phi văn bản

Văn bản là trọng tâm bài học, nhưng ảnh và biểu mẫu xuất hiện trong bài viết cũng cần ngữ nghĩa để không làm đứt mạch đọc.

~~~html
<figure>
  <img
    src="/assets/cau-truc-tai-lieu.png"
    width="640"
    height="360"
    alt="Sơ đồ: tiêu đề chính chia thành hai phần, mỗi phần có các đoạn văn">
  <figcaption>Sơ đồ phân cấp tiêu đề của bài học.</figcaption>
</figure>
~~~

`alt` cung cấp văn bản thay thế phù hợp với **ý nghĩa của ảnh** nếu ảnh không hiện hoặc người dùng dùng công nghệ hỗ trợ. Nếu ảnh chỉ để trang trí và không truyền thông tin, thường dùng `alt=""`.

~~~html
<form action="/tim-kiem" method="get" role="search">
  <label for="query">Tìm bài học</label>
  <input id="query" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Trong biểu mẫu, nhãn `<label>` cho biết trường dùng để làm gì và `name` xác định tham số gửi đi. Ví dụ này cần máy chủ thực sự hỗ trợ URL `/tim-kiem` để trả kết quả. HTML vẫn cho phép người dùng nhập và gửi biểu mẫu khi không có JavaScript, nhưng không tự tạo dịch vụ tìm kiếm ở phía máy chủ.

## 8. Ví dụ hoàn chỉnh: bài học đọc được với HTML nguyên bản

Tình huống: một trang hướng dẫn học viên cách chuẩn bị bài thực hành. Trang có tiêu đề, phần giới thiệu, mục lục, các bước, chú giải thuật ngữ, lưu ý và liên kết hỗ trợ. Các yếu tố đó được ghi **thành nội dung thật trong HTML**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Chuẩn bị bài thực hành HTML</title>
    <link rel="stylesheet" href="/assets/lesson.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học lập trình Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/bai-tap">Bài tập</a></li>
          <li><a href="/tro-giup">Trợ giúp</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <article>
        <header>
          <h1>Chuẩn bị bài thực hành HTML</h1>
          <p>
            Hãy hoàn thành những việc dưới đây trước khi nộp bài.
          </p>
        </header>

        <nav aria-label="Mục lục bài học">
          <ul>
            <li><a href="#chuan-bi">Chuẩn bị</a></li>
            <li><a href="#cac-buoc">Các bước thực hiện</a></li>
            <li><a href="#thuat-ngu">Thuật ngữ</a></li>
          </ul>
        </nav>

        <section id="chuan-bi">
          <h2>Chuẩn bị</h2>
          <p>Bạn cần:</p>
          <ul>
            <li>Trình soạn thảo văn bản.</li>
            <li>Trình duyệt hiện đại.</li>
            <li>Một thư mục chứa tệp HTML.</li>
          </ul>
        </section>

        <section id="cac-buoc">
          <h2>Các bước thực hiện</h2>
          <ol>
            <li>Tạo tệp <code>index.html</code>.</li>
            <li>Thêm cấu trúc tài liệu cơ bản.</li>
            <li>Viết một tiêu đề <code>&lt;h1&gt;</code>
                và hai đoạn văn.</li>
            <li>Mở tệp trong trình duyệt và kiểm tra.</li>
          </ol>

          <section>
            <h3>Kiểm tra nội dung khi thiếu CSS</h3>
            <p>
              <strong>Lưu ý:</strong> Thứ tự tiêu đề và
              nội dung vẫn phải dễ hiểu khi stylesheet không tải.
            </p>
            <p>
              Hãy thử tắt CSS rồi đọc trang từ đầu đến cuối.
            </p>
          </section>
        </section>

        <section id="thuat-ngu">
          <h2>Thuật ngữ</h2>
          <dl>
            <dt>HTML</dt>
            <dd>Ngôn ngữ đánh dấu nội dung trang web.</dd>

            <dt>CSS</dt>
            <dd>Quy tắc trình bày và bố cục trang web.</dd>
          </dl>
        </section>

        <p>
          Nếu gặp lỗi, hãy đọc
          <a href="/tro-giup/html">hướng dẫn khắc phục lỗi HTML</a>.
        </p>
      </article>
    </main>

    <footer>
      <p>© Thư viện học tập</p>
    </footer>
  </body>
</html>
~~~

### Vì sao ví dụ vẫn đọc được khi không có `lesson.css`?

- Tên tài liệu có ở `<title>`, nội dung chính có `<h1>`, các phần lớn dùng `<h2>` và mục con dùng `<h3>`.
- `<p>` tách các đoạn giải thích; `<ul>` và `<ol>` xác định rõ tập hợp vật dụng và thứ tự công việc; `<dl>` phân biệt thuật ngữ với mô tả.
- Mục lục có `href` dẫn tới các `id` tồn tại thật, nên hoạt động ngay cả khi không có script.
- Câu “Lưu ý” có `<strong>` theo đúng ý nghĩa; sự quan trọng không phụ thuộc vào màu đỏ.
- Liên kết trợ giúp chứa mô tả đích đến; các nhóm nội dung theo thứ tự học hợp lý trong mã nguồn.
- Trang vẫn có thể đọc khi tệp CSS không tải. Các URL `/khoa-hoc`, `/tro-giup/html` và `/assets/lesson.css` là đường dẫn minh họa; hệ thống thật cần phục vụ các địa chỉ đó.

### Bổ sung CSS mà vẫn giữ HTML làm nền tảng

Tùy chọn tạo `/assets/lesson.css`:

~~~css
body {
  max-width: 70rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
  color: #222;
}

main {
  max-width: 45rem;
}

h1, h2, h3 {
  line-height: 1.25;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

CSS trên cải thiện khoảng trắng, độ dài dòng, phông chữ và trạng thái lấy nét. **Nó không phải điều kiện để tiêu đề có cấp bậc hoặc danh sách có thứ tự.** Nếu cần đổi cỡ chữ một `<h3>`, hãy chỉnh CSS; không thay `<h3>` thành `<h5>` chỉ để giống một kích thước mong muốn.

## 9. Thứ tự DOM quyết định mạch đọc, không phải bố cục nhìn thấy

CSS có thể đưa một cột ở bên phải lên vị trí hiển thị bên trái bằng Grid, Flexbox hoặc thuộc tính `order`. Tuy nhiên, trình tự DOM và thứ tự truy cập bàn phím **không tự thay đổi theo bố cục trực quan**.

Ví dụ dễ gây nhầm lẫn:

~~~html
<div class="layout">
  <aside class="sidebar">
    <h2>Tài liệu tham khảo</h2>
    <p>Đây là những đường dẫn bổ sung.</p>
  </aside>

  <main class="content">
    <h1>Bắt đầu học HTML</h1>
    <p>Đây là nội dung chính người đọc tìm kiếm.</p>
  </main>
</div>
~~~

Nếu dùng CSS để đưa `.content` lên trước `.sidebar`, trang có thể **trông đúng** khi CSS còn hoạt động. Nhưng khi bỏ CSS, người đọc sẽ gặp phần tham khảo **trước nội dung chính**. Trình đọc màn hình hoặc bàn phím cũng có thể tiếp cận các phần tử theo thứ tự khác với màn hình.

Hãy đặt HTML theo trình tự hợp lý trước, sau đó mới thiết kế cột:

~~~html
<div class="layout">
  <main class="content">
    <h1>Bắt đầu học HTML</h1>
    <p>Đây là nội dung chính người đọc tìm kiếm.</p>
  </main>

  <aside class="sidebar">
    <h2>Tài liệu tham khảo</h2>
    <p>Đây là những đường dẫn bổ sung.</p>
  </aside>
</div>
~~~

Khi đó, bố cục vẫn có thể dùng CSS để đặt sidebar theo ý muốn, trong khi phiên bản không CSS bắt đầu bằng nội dung chính. Không có quy tắc “mọi aside phải luôn nằm sau main”; điều quan trọng là **thứ tự nội dung phù hợp với mục đích của trang và người dùng**.

### Đừng đưa thông tin thiết yếu vào CSS

Nội dung của `::before` và `::after` trong CSS có thể biến mất hoàn toàn nếu stylesheet không tải:

~~~css
.warning::before {
  content: "Cảnh báo: ";
  color: red;
}
~~~

Nếu “Cảnh báo” là thông tin quan trọng, hãy để trong HTML:

~~~html
<p class="warning">
  <strong>Cảnh báo:</strong> Dữ liệu chưa lưu có thể bị mất.
</p>
~~~

Tương tự, không truyền đạt sự phân biệt chỉ bằng màu; dùng tiêu đề, từ ngữ, thứ tự, nhóm và nhãn đúng ý nghĩa.

## 10. Kiểm thử khả năng đọc khi thiếu CSS hoặc gặp lỗi tài nguyên

### Quy trình thử đơn giản

1. **Viết xong HTML trước:** kiểm tra có tiêu đề chính, các tiêu đề cấp dưới, đoạn văn và danh sách phù hợp.
2. **Mở trong trình duyệt:** đọc từ đầu đến cuối mà chưa tập trung vào màu sắc, khoảng cách.
3. **Chặn hoặc tắt stylesheet tác giả:** trong DevTools có thể dùng tính năng chặn URL CSS trong tab Network, hoặc tạm loại bỏ liên kết `<link rel="stylesheet">` trên bản thử nghiệm. Tải lại trang.
4. **Đọc lại theo thứ tự DOM:** nội dung chính có xuất hiện vào đúng lúc? Tiêu đề còn thể hiện đúng cấp bậc? Có ý nào chỉ tồn tại trong CSS?
5. **Dùng bàn phím:** Tab qua liên kết và điều khiển, kích hoạt liên kết bằng Enter; xem thứ tự Tab có nhất quán với trình tự đọc không.
6. **Dùng cây tiếp cận nếu có:** trong DevTools Accessibility hoặc trình đọc màn hình, thử liệt kê các tiêu đề và landmark. Danh sách tiêu đề có thể hiểu được không?
7. **Thử chặn JavaScript và làm chậm mạng:** nếu bài viết phụ thuộc script để đổ nội dung, hãy kiểm tra xem người dùng còn đọc được chủ đề và phần quan trọng không.
8. **Đối chiếu lỗi:** Network giúp phát hiện `404`/lỗi tải tệp CSS; Elements/Inspector giúp kiểm tra DOM; Console giúp tìm lỗi script ảnh hưởng nội dung.

Các bộ công cụ DevTools khác nhau có tên lệnh khác nhau. Khi chỉ muốn kiểm tra khả năng đọc **không có CSS tác giả**, hãy ưu tiên chặn stylesheet của trang. Một số cơ chế “disable styles” còn ảnh hưởng kiểu mặc định hoặc stylesheet người dùng, nên kết quả không hoàn toàn giống trường hợp CSS ngoài thất bại trên mạng.

### Bảng kiểm dành cho người viết tài liệu

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Chủ đề chính có dễ nhận ra? | Có `<h1>` mô tả nội dung và `<title>` đặt tên tài liệu. |
| Các phần có tổ chức theo cấp? | `<h2>`/`<h3>` thể hiện quan hệ cha–con, không nhảy cấp chỉ vì định dạng. |
| Người dùng phân biệt các đoạn ý? | Đoạn văn dùng `<p>`, không nối các ý bằng `<br><br>`. |
| Nhóm ý và quy trình đúng ngữ nghĩa? | `<ul>` cho nhóm không thứ tự, `<ol>` cho trình tự, `<dl>` cho cặp thuật ngữ–mô tả. |
| Liên kết có ý nghĩa? | Có `href` thật và tên liên kết cho biết đích. |
| Nội dung quan trọng có trong HTML? | Không chỉ xuất hiện ở `content` của CSS hay sau một script có thể lỗi. |
| Thứ tự đọc và thứ tự Tab có hợp lý? | Nội dung chính xuất hiện theo trình tự tự nhiên ngay trong DOM. |
| Biểu mẫu, hình ảnh có thông tin thay thế? | Có `<label>`, `alt` phù hợp và chú thích khi cần. |

## 11. Những lỗi thường gặp

**Lỗi 1 — Dùng `<div>` giả tiêu đề.**

~~~html
<div class="large-bold">Các bước thực hành</div>
~~~

CSS có thể làm chữ to, nhưng không tạo tiêu đề HTML. Sửa thành `<h2>` hoặc cấp phù hợp với cấu trúc bài.

**Lỗi 2 — Chọn cấp tiêu đề theo cỡ chữ.** Nếu muốn một tiêu đề trông nhỏ, chỉnh `font-size` trong CSS. Đừng chuyển `<h2>` thành `<h5>` khiến quan hệ nội dung bị sai.

**Lỗi 3 — Thêm `<br>` liên tục để tạo các đoạn.** Dùng `<p>` cho từng đoạn độc lập; `<br>` chỉ dành cho ngắt dòng thực sự có ý nghĩa.

**Lỗi 4 — Tạo danh sách bằng dấu gạch ngang và xuống dòng.** Dùng `<ul>`/`<ol>`, để trình duyệt và công nghệ hỗ trợ hiểu được số lượng và quan hệ các mục.

**Lỗi 5 — Để thông tin thiết yếu trong màu hoặc CSS `content`.** Viết thông tin bằng văn bản trong HTML, sau đó CSS làm nổi bật.

**Lỗi 6 — Đảo thứ tự trực quan bằng CSS nhưng bỏ qua DOM.** Kiểm tra mạch đọc khi stylesheet không tải và thứ tự bàn phím vẫn hợp lý.

**Lỗi 7 — Nội dung chỉ sinh ra khi JavaScript chạy.** Nếu phần quan trọng cần script để có mặt, thiếu JS có thể khiến bài trống. Cân nhắc cung cấp HTML nội dung ban đầu hoặc một phương án dự phòng phù hợp.

**Lỗi 8 — Sử dụng `<pre>` cho mọi đoạn văn để giữ xuống dòng.** `<pre>` dành cho văn bản có định dạng khoảng trắng mang ý nghĩa, như mã nguồn hoặc sơ đồ chữ. Đoạn thường nên dùng `<p>`.

## 12. Thực hành

### Bài 1 — Tìm lỗi ngữ nghĩa

Đọc đoạn sau và nêu ít nhất năm vấn đề khiến trang khó đọc khi bỏ CSS hoặc khó hiểu bằng công nghệ hỗ trợ:

~~~html
<div class="title">Cẩm nang HTML</div>
<div class="heading">Chuẩn bị</div>
<div>1. Tạo tệp<br>2. Viết nội dung<br>3. Mở trình duyệt</div>
<br><br>
<div class="heading-small">Lưu ý</div>
<div class="warning">Nhớ lưu tệp trước khi đóng!</div>
<a href="#">Xem thêm</a>
~~~

Hãy sửa bằng `<h1>`, `<h2>`, `<ol>`, `<p>`, `<strong>` và một liên kết có đích thật. Giả sử trang hướng dẫn bổ sung có URL `/html/huong-dan`.

### Bài 2 — Phân cấp tiêu đề

Tạo cấu trúc HTML cho nội dung sau, dùng tiêu đề cấp phù hợp:

~~~text
Học HTML
  Khởi đầu
    Tạo tài liệu
    Chọn ngôn ngữ
  Nội dung cơ bản
    Tiêu đề
    Đoạn văn
~~~

Sau mỗi mục cuối, viết một đoạn giải thích ngắn. Không chọn cấp tiêu đề dựa vào mong muốn có chữ lớn hay nhỏ.

### Bài 3 — Đọc trong điều kiện thiếu CSS

Dùng ví dụ hoàn chỉnh ở mục 8, giả sử `/assets/lesson.css` trả lỗi `404`. Hãy trả lời:

1. Những phần tử HTML nào giúp người đọc nhận ra bài học chính và các mục?
2. Mục lục liên kết đến `#chuan-bi` và `#thuat-ngu` có dùng được không? Vì sao?
3. Điều gì mất đi khi CSS thất bại, và điều gì vẫn còn?
4. Nếu đổi thứ tự `<main>` và `<header>` trong mã nguồn chỉ để đạt bố cục mong muốn, có thể phát sinh vấn đề gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Một cách sửa:

~~~html
<main>
  <h1>Cẩm nang HTML</h1>

  <section>
    <h2>Chuẩn bị</h2>
    <ol>
      <li>Tạo tệp.</li>
      <li>Viết nội dung.</li>
      <li>Mở trình duyệt.</li>
    </ol>

    <h3>Lưu ý</h3>
    <p><strong>Nhớ lưu tệp trước khi đóng!</strong></p>
    <p>
      Xem thêm
      <a href="/html/huong-dan">hướng dẫn HTML đầy đủ</a>.
    </p>
  </section>
</main>
~~~

Bản gốc thiếu tiêu đề ngữ nghĩa; các bước được viết như văn bản thường; khoảng cách được tạo bằng `<br>`; liên kết `href="#"` không dẫn đến trang cần thiết; nhãn liên kết không mô tả đích. `<strong>` phù hợp khi thông điệp thực sự mang tính nhắc nhở quan trọng.

**Bài 2:** Một `<h1>` là “Học HTML”; hai `<h2>` là “Khởi đầu” và “Nội dung cơ bản”; bốn `<h3>` là “Tạo tài liệu”, “Chọn ngôn ngữ”, “Tiêu đề”, “Đoạn văn”. Các đoạn giải thích dùng `<p>`.

**Bài 3:** (1) `<h1>`, `<h2>`, `<h3>`, `<p>`, danh sách và landmark `<main>`; (2) có, vì `href` dẫn tới `id` thật và trình duyệt xử lý liên kết fragment; (3) mất định dạng tác giả về phông, khoảng cách, màu và trạng thái lấy nét tùy chỉnh nhưng còn nội dung và điều hướng HTML; (4) người đọc không có CSS và một số phương thức truy cập có thể gặp trình tự thông tin khó hiểu.

</details>

## Ghi nhớ

Trang dễ đọc khi không có CSS bắt đầu từ **HTML có nội dung thật, tiêu đề phân cấp đúng, đoạn văn tách ý, danh sách đúng loại và liên kết có đích rõ ràng**. Trình duyệt có thể tạo DOM và hiển thị nội dung bằng kiểu mặc định ngay cả khi stylesheet chưa tải. CSS giúp trang đẹp, thoáng và thích nghi màn hình; nó không thay thế nhiệm vụ tổ chức nội dung. Hãy kiểm tra trang sau khi chặn CSS và đọc lại từ trên xuống trước khi coi thiết kế hoàn tất.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Sections](https://html.spec.whatwg.org/multipage/sections.html)
- [WHATWG HTML Standard — Grouping content](https://html.spec.whatwg.org/multipage/grouping-content.html)
- [WHATWG HTML Standard — Text-level semantics](https://html.spec.whatwg.org/multipage/text-level-semantics.html)
- [MDN — HTML elements reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements)
- [W3C WAI — Headings](https://www.w3.org/WAI/tutorials/page-structure/headings/)

