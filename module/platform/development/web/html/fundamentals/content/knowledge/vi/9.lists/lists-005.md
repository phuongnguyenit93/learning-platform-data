# dl, dt, dd cho thuật ngữ, mô tả và cặp dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận biết khi nào dữ liệu phù hợp với **danh sách mô tả** `<dl>` thay vì danh sách thông thường hoặc bảng.
- Giải thích vai trò của `<dl>`, `<dt>`, `<dd>` và cách trình duyệt nhóm **tên – giá trị/mô tả** theo thứ tự trong HTML.
- Viết danh sách thuật ngữ và giải thích, thông tin sản phẩm, siêu dữ liệu bài viết và các cặp thông tin một cách đúng ngữ nghĩa.
- Xử lý trường hợp **nhiều tên cho một mô tả** hoặc **một tên có nhiều mô tả**, đồng thời biết khi nào có thể nhóm từng cặp bằng `<div>`.
- Bổ sung CSS để trình bày nhiều cột mà vẫn giữ trình tự đọc hợp lý và nội dung dễ dùng khi stylesheet hoặc JavaScript không tải.
- Phát hiện các lỗi thường gặp như dùng `<li>` trong `<dl>`, lạm dụng danh sách mô tả để dàn trang hoặc dùng `<dt>` như tiêu đề cấp độ.

Bài học nằm trong chương **Danh sách** của module **WEB_HTML**. Phạm vi của module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Việc hiểu quá trình trình duyệt phân tích HTML thành DOM và tải tài nguyên cũng giúp chúng ta viết nội dung **vẫn đọc được khi CSS hoặc JavaScript gặp lỗi**. `<dl>`, `<dt>` và `<dd>` là bộ phần tử hữu ích để biểu đạt mối quan hệ giữa các tên và thông tin đi kèm, ngay trong mã nguồn HTML.

## 1. Danh sách mô tả là gì?

Trong HTML, `<dl>` (*description list*) biểu diễn một **danh sách gồm các nhóm tên và giá trị/mô tả**. Một nhóm thường có:

- Một hoặc nhiều **tên, thuật ngữ hay nhãn** biểu diễn bởi `<dt>` (*description term*).
- Một hoặc nhiều **giá trị hoặc phần mô tả** biểu diễn bởi `<dd>` (*description details*).

Ví dụ nhỏ nhất:

~~~html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu dùng để cấu trúc nội dung trên web.</dd>

  <dt>CSS</dt>
  <dd>Ngôn ngữ mô tả cách trình bày nội dung.</dd>
</dl>
~~~

Một cách đọc:

~~~text
Danh sách mô tả (dl)
├── Tên (dt): HTML
│   └── Mô tả (dd): Ngôn ngữ đánh dấu dùng để cấu trúc nội dung trên web.
└── Tên (dt): CSS
    └── Mô tả (dd): Ngôn ngữ mô tả cách trình bày nội dung.
~~~

`<dl>` không có ý nghĩa “bảng hai cột”. Nó có nghĩa **danh sách các nhóm có quan hệ tên – mô tả hoặc tên – giá trị**. Trình duyệt có thể hiển thị `<dt>` và `<dd>` theo các kiểu mặc định của nó; CSS mới quyết định có căn thành hai cột, thêm đường viền hay không.

### Ba phần tử đóng vai trò khác nhau

| Phần tử | Vai trò | Ghi nhớ |
| --- | --- | --- |
| `<dl>` | Bao toàn bộ danh sách mô tả. | Một danh sách có thể có nhiều nhóm tên – giá trị. |
| `<dt>` | Đặt tên/thuật ngữ/nhãn của nhóm. | Không tự động là tiêu đề `<h2>` hay `<label>` của biểu mẫu. |
| `<dd>` | Chứa giá trị, lời giải thích hoặc nội dung liên quan đến tên ở phía trước. | Có thể có đoạn văn, liên kết, danh sách con khi phù hợp. |

Trong ví dụ, HTML có ngữ nghĩa ngay từ đầu. Người dùng vẫn đọc được “HTML” trước mô tả của nó nếu CSS bên ngoài không tải. Mối quan hệ này cũng tồn tại trong DOM để các công cụ có thể phân tích.

### `<dl>` không chỉ dành cho từ điển

Tên phần tử khiến người học dễ nghĩ rằng chỉ nên dùng `<dl>` cho từ vựng. Thực tế, nhiều loại dữ liệu có thể biểu diễn thành các **nhóm tên – giá trị**:

~~~html
<h2>Thông tin bài viết</h2>
<dl>
  <dt>Tác giả</dt>
  <dd>Nguyễn An</dd>

  <dt>Ngày cập nhật</dt>
  <dd><time datetime="2026-12-16">16/12/2026</time></dd>

  <dt>Chủ đề</dt>
  <dd>HTML cơ bản</dd>
</dl>
~~~

Đây là thông tin minh họa của một bài viết. Tên người, ngày cập nhật và chủ đề là các **nhãn có giá trị**; chúng không nhất thiết là thuật ngữ cần định nghĩa.

## 2. Khi nào nên chọn `<dl>`, `<ul>`, `<ol>` hoặc `<table>`?

Cùng một nội dung có thể được viết dưới nhiều thẻ, nhưng không phải cách viết nào cũng nói đúng **mối quan hệ dữ liệu**.

| Nhu cầu | Phần tử phù hợp | Vì sao |
| --- | --- | --- |
| Liệt kê nhiều vật dụng không cần thứ tự | `<ul>` và `<li>` | Từng mục tương đối độc lập; không có tên gắn với mô tả bắt buộc. |
| Hướng dẫn các bước phải làm theo trình tự | `<ol>` và `<li>` | Thứ tự của các bước có ý nghĩa. |
| Gắn tên hoặc thuật ngữ với phần giải thích/giá trị | `<dl>`, `<dt>`, `<dd>` | Các mục hình thành nhóm tên – giá trị. |
| So sánh nhiều đối tượng theo hàng và cột | `<table>`, `<th>`, `<td>` | Cần quan hệ ô dữ liệu với hàng và cột tiêu đề. |

Ví dụ, danh sách việc cần làm phù hợp với `<ul>`:

~~~html
<h2>Chuẩn bị trước khi học</h2>
<ul>
  <li>Trình duyệt.</li>
  <li>Trình soạn thảo.</li>
  <li>Thư mục dự án.</li>
</ul>
~~~

Nhưng danh sách thông tin của một đơn hàng có thể phù hợp với `<dl>`:

~~~html
<h2>Thông tin đơn hàng</h2>
<dl>
  <dt>Mã đơn</dt>
  <dd>DH-204</dd>

  <dt>Trạng thái</dt>
  <dd>Đang xử lý</dd>

  <dt>Hình thức nhận hàng</dt>
  <dd>Giao đến địa chỉ đã đăng ký</dd>
</dl>
~~~

Nếu cần so sánh giá của ba sản phẩm qua các cột “Sản phẩm”, “Giá”, “Bảo hành”, một **bảng có tiêu đề cột và ô dữ liệu** thường dễ hiểu hơn việc cố nhồi nhiều cột vào một `<dl>`. Lựa chọn phần tử dựa trên ý nghĩa dữ liệu, không chỉ vì có thể định dạng giống nhau bằng CSS.

**Quy tắc nhanh:** nếu câu hỏi tự nhiên là “*Tên thuộc tính này có giá trị gì?*” hoặc “*Thuật ngữ này có nghĩa gì?*”, hãy cân nhắc `<dl>`. Nếu câu hỏi là “*Có những mục nào?*”, cân nhắc `<ul>`; “*Làm bước nào trước?*”, cân nhắc `<ol>`; “*Giá trị nào ở giao điểm hàng và cột?*”, cân nhắc `<table>`.

## 3. Cú pháp và cách nhóm tên – mô tả

### 3.1. Một tên, một mô tả

Cấu trúc phổ biến nhất là một `<dt>` ngay trước một `<dd>`:

~~~html
<dl>
  <dt>DOM</dt>
  <dd>Document Object Model: biểu diễn tài liệu bằng cây đối tượng.</dd>

  <dt>URL</dt>
  <dd>Địa chỉ xác định một tài nguyên trên web.</dd>
</dl>
~~~

Mỗi cặp tạo thành **một nhóm liên hệ**. Giữa hai nhóm không cần dấu phân cách đặc biệt; trình duyệt dựa vào các phần tử `<dt>` và `<dd>` để xác định cấu trúc.

### 3.2. Nhiều tên dùng chung một mô tả

Một khái niệm có thể có tên viết tắt và tên đầy đủ:

~~~html
<dl>
  <dt>HTML</dt>
  <dt>HyperText Markup Language</dt>
  <dd>
    Ngôn ngữ đánh dấu cung cấp cấu trúc và ngữ nghĩa
    cho nội dung của tài liệu web.
  </dd>
</dl>
~~~

Hai `<dt>` liên tiếp là **hai tên thuộc cùng nhóm**, được kết hợp với `<dd>` phía sau. Chúng **không** phải hai nhóm độc lập chỉ vì xuất hiện trên hai dòng trong mã nguồn.

Điều này cũng phù hợp cho tên gọi phổ biến và tên đầy đủ, miễn là cả hai thực sự chỉ cùng một đối tượng. Không nên đưa hai khái niệm khác nhau vào một mô tả chỉ để tiết kiệm markup.

### 3.3. Một tên có nhiều mô tả hoặc giá trị

Một thuật ngữ có thể có nhiều khía cạnh, hoặc một tên có nhiều giá trị:

~~~html
<dl>
  <dt>Phương thức học</dt>
  <dd>Tự học qua tài liệu HTML.</dd>
  <dd>Thực hành bằng ví dụ trên trình duyệt.</dd>

  <dt>Tài liệu tham khảo</dt>
  <dd><a href="/tai-lieu/co-ban">Tài liệu cơ bản</a></dd>
  <dd><a href="/tai-lieu/nang-cao">Tài liệu nâng cao</a></dd>
</dl>
~~~

Các `<dd>` liên tiếp thuộc **cùng tên** đứng trước. Nếu những mô tả chỉ là nhiều mục cùng một kiểu (ví dụ danh sách tài liệu), bạn cũng có thể dùng một `<dd>` chứa `<ul>`:

~~~html
<dl>
  <dt>Tài liệu tham khảo</dt>
  <dd>
    <ul>
      <li><a href="/tai-lieu/co-ban">Tài liệu cơ bản</a></li>
      <li><a href="/tai-lieu/nang-cao">Tài liệu nâng cao</a></li>
    </ul>
  </dd>
</dl>
~~~

Hai cách diễn đạt có khác biệt nhỏ: nhiều `<dd>` là nhiều giá trị/mô tả được gắn trực tiếp với tên; danh sách lồng trong một `<dd>` nhấn mạnh đó là **một giá trị phức hợp** gồm nhiều mục.

### 3.4. Thứ tự tên và mô tả là một phần của ý nghĩa

Trong các nhóm tên – giá trị, trước hết phải xuất hiện **ít nhất một `<dt>`**, rồi đến một hoặc nhiều `<dd>` cho nhóm ấy. Không đặt một `<dd>` trước mọi `<dt>` hoặc sử dụng `<dd>` như đoạn văn bình thường bên ngoài `<dl>`.

~~~html
<!-- Không đúng cấu trúc mong muốn: dd chưa có tên đi trước -->
<dl>
  <dd>Công cụ cấu trúc trang web.</dd>
  <dt>HTML</dt>
</dl>
~~~

~~~html
<!-- Đúng: nhóm tên rồi đến mô tả -->
<dl>
  <dt>HTML</dt>
  <dd>Công cụ cấu trúc trang web.</dd>
</dl>
~~~

Không có quy tắc bắt buộc mỗi `<dl>` chỉ chứa đúng một `<dt>` và một `<dd>`. Đó là **mỗi nhóm**, còn danh sách có thể gồm nhiều nhóm khác nhau.

## 4. Các phần tử con hợp lệ và cách viết nội dung phong phú

### 4.1. `<dt>` dùng để đặt tên, `<dd>` có thể chứa nội dung dài

`<dt>` thường chứa văn bản hoặc các phần tử nội tuyến phù hợp, ví dụ `<code>`, `<abbr>` hoặc `<a>`. `<dd>` có thể chứa nội dung theo luồng (*flow content*), bao gồm đoạn văn và danh sách:

~~~html
<dl>
  <dt><code>alt</code></dt>
  <dd>
    <p>
      Thuộc tính cung cấp văn bản thay thế cho hình ảnh
      trong những ngữ cảnh cần thiết.
    </p>
    <p>
      Viết nội dung thay thế theo mục đích của ảnh,
      thay vì lặp lại tên tệp.
    </p>
  </dd>

  <dt><code>lang</code></dt>
  <dd>
    Cho biết ngôn ngữ của phần tử và nội dung liên quan.
    Ví dụ: <code>lang="vi"</code>.
  </dd>
</dl>
~~~

Trong phần tên, nên dùng **cụm ngắn có ý nghĩa**. `<dt>` không phải một tiêu đề `<h2>` có thể tùy ý bọc nhiều khối nội dung. Nếu có một mục nội dung lớn, hãy đặt tiêu đề cấp phù hợp **ngoài danh sách** và dùng `<dl>` cho phần các cặp dữ liệu.

### 4.2. Có thể nhóm từng cặp bằng `<div>`

HTML hiện đại cho phép dùng `<div>` làm phần tử bao **một nhóm tên – mô tả** bên trong `<dl>`. Cách này hữu ích khi CSS cần tạo các hàng hoặc vùng trang trí độc lập:

~~~html
<dl class="product-specs">
  <div class="spec-row">
    <dt>Chất liệu</dt>
    <dd>Nhôm</dd>
  </div>

  <div class="spec-row">
    <dt>Khối lượng</dt>
    <dd>1,2 kg</dd>
  </div>

  <div class="spec-row">
    <dt>Bảo hành</dt>
    <dd>12 tháng</dd>
  </div>
</dl>
~~~

Khi chọn kiểu nhóm này, mỗi `<div>` phải chứa **một hoặc nhiều `<dt>` theo sau bởi một hoặc nhiều `<dd>`** của cùng nhóm. Không tùy ý thêm các phần tử khác trực tiếp vào `<dl>` để làm khoảng cách; các nhóm tên – mô tả cần được tổ chức theo cấu trúc HTML quy định. Dù có `<div>`, ý nghĩa của `<dl>` vẫn là danh sách mô tả.

Cũng không bắt buộc phải có `<div>`: ví dụ `<dt>`/`<dd>` trực tiếp trong `<dl>` đã đủ khi trình bày đơn giản.

### 4.3. Danh sách mô tả lồng nhau

Một giá trị có thể là thông tin gồm những cặp tên – giá trị nhỏ hơn:

~~~html
<dl>
  <dt>Người liên hệ</dt>
  <dd>
    <dl>
      <dt>Họ tên</dt>
      <dd>Mai Anh</dd>

      <dt>Vai trò</dt>
      <dd>Biên tập nội dung</dd>
    </dl>
  </dd>
</dl>
~~~

Trình duyệt có thể phân tích cấu trúc này vì `<dd>` cho phép nội dung dạng khối. Tuy nhiên, nếu lồng nhiều tầng, tài liệu có thể khó theo dõi. Hãy cân nhắc **tách thành các phần có tiêu đề** khi nội dung thực chất là các nhóm độc lập lớn hơn.

## 5. Ví dụ thực tế: bộ từ điển thuật ngữ HTML

Một trang thuật ngữ thường cần giới thiệu khái niệm cùng giải thích và đôi khi có liên kết tham khảo. `<dl>` là lựa chọn tự nhiên:

~~~html
<section aria-labelledby="glossary-title">
  <h2 id="glossary-title">Thuật ngữ HTML cơ bản</h2>

  <dl>
    <dt><dfn id="term-element">Phần tử HTML</dfn></dt>
    <dd>
      Đơn vị nội dung có cấu trúc trong tài liệu HTML;
      ví dụ một phần tử tiêu đề hoặc một phần tử đoạn văn.
    </dd>

    <dt><dfn id="term-attribute">Thuộc tính</dfn></dt>
    <dd>
      Thông tin bổ sung được đặt trên phần tử, ví dụ
      <code>lang="vi"</code> hoặc
      <code>href="/tai-lieu"</code>.
    </dd>

    <dt><dfn id="term-dom">DOM</dfn></dt>
    <dd>
      Mô hình đối tượng mà trình duyệt xây dựng khi
      phân tích tài liệu; JavaScript có thể tương tác
      với các nút trong mô hình này.
    </dd>
  </dl>

  <p>
    Xem thêm <a href="#term-dom">thuật ngữ DOM</a>
    trong danh sách trên.
  </p>
</section>
~~~

Ở đây:

- `<h2>` đặt tên **cho cả phần nội dung**, còn `<dt>` đặt tên từng thuật ngữ. Hai vai trò không thay thế nhau.
- `<dfn>` có thể dùng để xác định nơi một thuật ngữ được **định nghĩa**; `id` làm đích cho liên kết nội trang.
- `<dd>` mô tả khái niệm; `<code>` đánh dấu đoạn mã trong lời giải thích.
- Nếu `<dfn>` không phù hợp với ngữ cảnh thực tế, vẫn có thể dùng văn bản thường trong `<dt>`. Không phải mọi tên trong danh sách đều là một “định nghĩa” trang trọng.

Hãy để thuật ngữ và mô tả trong HTML; CSS không cần sinh dấu hai chấm, chú thích hay nội dung định nghĩa thiết yếu.

## 6. Ví dụ thực tế: thông tin có tên và giá trị

Với một **thẻ giới thiệu sự kiện**, ta có thể dùng `<dl>` để hiển thị các thuộc tính mà người đọc muốn kiểm tra:

~~~html
<article aria-labelledby="event-title">
  <h2 id="event-title">Buổi thực hành HTML</h2>
  <p>Thực hành tổ chức nội dung theo ngữ nghĩa.</p>

  <dl>
    <dt>Ngày tổ chức</dt>
    <dd>
      <time datetime="2027-01-15">15/01/2027</time>
    </dd>

    <dt>Hình thức</dt>
    <dd>Trực tuyến</dd>

    <dt>Thời lượng</dt>
    <dd>90 phút</dd>

    <dt>Đối tượng</dt>
    <dd>Người mới học HTML</dd>
  </dl>

  <p><a href="/su-kien/html-thuc-hanh">Chi tiết sự kiện</a></p>
</article>
~~~

Các dữ kiện ở ví dụ chỉ phục vụ minh họa. Trong hệ thống thật, nội dung ngày giờ phải nhất quán với dữ liệu sự kiện, và liên kết phải có đích đến đang hoạt động.

Trường ngày có thể dùng `<time datetime="2027-01-15">` để cung cấp dạng ngày máy có thể đọc, trong khi người dùng thấy ngày theo cách trình bày tiếng Việt. Không cần sử dụng JavaScript để gắn nhãn các giá trị cơ bản.

### Có nên dùng `<dl>` cho biểu mẫu không?

Không nhầm một cặp thông tin hiển thị với **nhãn điều khiển nhập liệu**. Đối với biểu mẫu, `<label>` liên kết với `<input>` là cơ chế đúng để đặt nhãn:

~~~html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Viết `<dt>Từ khóa</dt>` không tự biến “Từ khóa” thành nhãn truy cập được của `<input>`. `<dl>` có thể hiển thị **dữ liệu đã nhập** ở trang xác nhận, nhưng không thay `<label>` của điều khiển biểu mẫu.

## 7. Tài liệu HTML hoàn chỉnh không phụ thuộc CSS để hiểu dữ liệu

Xét trang thông tin một khóa học. Nội dung chính được tạo bởi HTML, bao gồm tiêu đề, mô tả, thông tin khóa học, liên kết và một vùng thuật ngữ.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa học HTML cơ bản</title>
    <link rel="stylesheet" href="/assets/course.css">
  </head>

  <body>
    <header>
      <p><a href="/">Trang chủ học tập</a></p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main>
      <article>
        <h1>Khóa học HTML cơ bản</h1>
        <p>
          Học cách tạo trang có cấu trúc rõ ràng,
          đúng ngữ nghĩa và dễ tiếp cận.
        </p>

        <section aria-labelledby="facts-heading">
          <h2 id="facts-heading">Thông tin khóa học</h2>

          <dl class="course-facts">
            <div>
              <dt>Trình độ</dt>
              <dd>Cơ bản</dd>
            </div>

            <div>
              <dt>Thời lượng dự kiến</dt>
              <dd>6 giờ</dd>
            </div>

            <div>
              <dt>Hình thức</dt>
              <dd>Tự học</dd>
            </div>

            <div>
              <dt>Yêu cầu trước khi học</dt>
              <dd>Biết sử dụng trình duyệt và trình soạn thảo.</dd>
            </div>
          </dl>
        </section>

        <section aria-labelledby="terms-heading">
          <h2 id="terms-heading">Thuật ngữ cần biết</h2>

          <dl>
            <dt>HTML</dt>
            <dd>
              Ngôn ngữ đánh dấu cấu trúc nội dung
              trong tài liệu web.
            </dd>

            <dt>DOM</dt>
            <dd>
              Mô hình đối tượng mà trình duyệt tạo
              từ tài liệu đang được phân tích.
            </dd>
          </dl>
        </section>

        <p>
          <a href="/khoa-hoc/html/bat-dau">Bắt đầu bài học</a>
        </p>
      </article>
    </main>

    <footer>
      <p>Thông tin khóa học dành cho mục đích minh họa.</p>
    </footer>
  </body>
</html>
~~~

Ở ví dụ này, trang có `lang="vi"`, tiêu đề tài liệu và tiêu đề chính, các phần thông tin được giới thiệu bằng `<h2>`, còn mỗi `<dl>` thể hiện **một danh sách nhóm tên – mô tả rõ ràng**. Các đường dẫn đến tài nguyên và khóa học là URL minh họa; khi triển khai cần tạo trang đích tương ứng.

Trình duyệt tải HTML, phân tích thành DOM và có thể tải `/assets/course.css` song song với các công việc khác. Nếu stylesheet không đến được, vẫn có `<h1>`, `<h2>`, `<dl>`, `<dt>`, `<dd>` và các liên kết thật trong HTML. **Thứ tự đọc** các cặp dữ liệu là: tên trước, mô tả sau.

### CSS tăng tính dễ quét nhưng không làm thay đổi ý nghĩa

Ví dụ stylesheet `/assets/course.css`:

~~~css
body {
  max-width: 64rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.5 system-ui, sans-serif;
}

.course-facts {
  max-width: 38rem;
}

.course-facts > div {
  display: grid;
  grid-template-columns: minmax(9rem, 1fr) 2fr;
  gap: 0.75rem;
  padding-block: 0.6rem;
  border-bottom: 1px solid #aaa;
}

.course-facts dt {
  font-weight: 700;
}

.course-facts dd {
  margin: 0;
}

a:focus-visible {
  outline: 2px solid currentColor;
  outline-offset: 3px;
}

@media (max-width: 32rem) {
  .course-facts > div {
    grid-template-columns: 1fr;
    gap: 0.2rem;
  }
}
~~~

Những khai báo trên:

1. Dàn mỗi nhóm thành hai cột ở màn hình đủ rộng, về một cột trên màn hình nhỏ.
2. Nhấn mạnh tên bằng `font-weight`, dùng đường viền để phân biệt các nhóm.
3. Điều chỉnh lề mặc định của `<dd>` mà không xóa nội dung.
4. Giữ dấu hiệu lấy nét để người dùng bàn phím nhận ra liên kết đang chọn.

Nếu toàn bộ CSS gặp lỗi `404`, trình duyệt sẽ dùng kiểu mặc định, nhưng thứ tự `<dt>` rồi `<dd>` vẫn được giữ. **Đừng dùng CSS `content` để chèn giá trị quan trọng** vốn chưa có trong HTML.

## 8. Khả năng tiếp cận và trải nghiệm đọc

HTML có ngữ nghĩa giúp trang có cấu trúc, nhưng cần viết nội dung tốt để người dùng thật sự hiểu thông tin.

### 8.1. Tên và mô tả phải dễ phân biệt

Ví dụ khó hiểu:

~~~html
<dl>
  <dt>Thông tin</dt>
  <dd>A12</dd>
  <dt>Dữ liệu</dt>
  <dd>90</dd>
</dl>
~~~

Người đọc không biết “A12” là mã gì hay “90” là số đo nào. Hãy viết nhãn cụ thể và bổ sung đơn vị:

~~~html
<dl>
  <dt>Mã sản phẩm</dt>
  <dd>A12</dd>

  <dt>Thời lượng</dt>
  <dd>90 phút</dd>
</dl>
~~~

Tên của `<dt>` cần đủ ngữ cảnh và `<dd>` cần đủ thông tin. Nếu giá trị có đơn vị như giờ, kg, MB hoặc phần trăm, hãy ghi rõ đơn vị thay vì chỉ dựa vào chú thích ở chỗ khác.

### 8.2. Đừng lặp giá trị quan trọng chỉ trong hình thức

Một số giao diện dùng biểu tượng trạng thái hoặc màu xanh/đỏ để diễn đạt giá trị. Nếu biểu tượng không tải, CSS bị chặn hoặc người dùng không phân biệt màu, thông tin có thể biến mất. Viết giá trị bằng **văn bản thực**:

~~~html
<dl>
  <dt>Trạng thái đăng ký</dt>
  <dd><strong>Đã xác nhận</strong></dd>
</dl>
~~~

CSS có thể thêm màu hoặc biểu tượng sau đó. Nếu dùng ảnh mang thông tin, cung cấp `alt` phù hợp; nếu ảnh chỉ trang trí, dùng `alt=""`.

### 8.3. Trình đọc màn hình và các lớp accessibility

Trình duyệt có thể ánh xạ `<dl>`, `<dt>` và `<dd>` vào thông tin tiếp cận, nhưng cách trình đọc màn hình thông báo danh sách và quan hệ tên – mô tả **không hoàn toàn giống nhau** giữa các trình duyệt và công nghệ hỗ trợ. Vì vậy:

- Viết tên và giá trị rõ ràng ngay trong DOM.
- Giữ từng nhóm liền kề theo đúng thứ tự HTML.
- Không dựa vào đường kẻ, vị trí cột, màu hay ký tự được sinh bởi CSS để làm quan hệ dữ liệu trở nên có nghĩa.
- Khi dữ liệu phức tạp, thử đọc bằng một trình đọc màn hình và bàn phím trên môi trường mục tiêu.

`<dl>` không phải vùng điều hướng (*navigation landmark*), nên không dùng nó thay `<nav>` cho thanh menu. Cũng không tự gắn vai trò ARIA `table` vào `<dl>` chỉ để nó trông như bảng: nếu thông tin là dữ liệu dạng bảng thật, hãy dùng `<table>`.

## 9. Những lỗi thường gặp

### Lỗi 1 — Dùng `<li>` trực tiếp trong `<dl>`

~~~html
<!-- Không đúng -->
<dl>
  <li>HTML: Ngôn ngữ đánh dấu</li>
  <li>CSS: Quy tắc trình bày</li>
</dl>
~~~

`<li>` là mục của danh sách `<ul>` hoặc `<ol>`, không đại diện cho một cặp tên – mô tả trong `<dl>`.

Sửa:

~~~html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu.</dd>

  <dt>CSS</dt>
  <dd>Quy tắc trình bày.</dd>
</dl>
~~~

### Lỗi 2 — Dùng `<dl>` chỉ để thụt lề

Một số trình duyệt mặc định thụt lề `<dd>`, khiến người viết lạm dụng:

~~~html
<!-- Sai về ý nghĩa: hai khối văn bản không tạo nhóm tên – mô tả -->
<dl>
  <dt>Mở đầu câu chuyện</dt>
  <dd>Đây là toàn bộ bài viết được cố tình thụt vào.</dd>
</dl>
~~~

Nếu đó là bài viết bình thường có tiêu đề, dùng `<h2>` và `<p>`; tạo khoảng cách trong CSS.

### Lỗi 3 — Xem `<dt>` là tiêu đề cấp hai

~~~html
<!-- Thiếu cấp tiêu đề cho chủ đề lớn -->
<dl>
  <dt>Thông tin sản phẩm</dt>
  <dd>...</dd>
</dl>
~~~

Nếu “Thông tin sản phẩm” là tên của toàn bộ **phần nội dung**, hãy dùng tiêu đề ngoài danh sách:

~~~html
<section>
  <h2>Thông tin sản phẩm</h2>
  <dl>
    <dt>Khối lượng</dt>
    <dd>250 g</dd>
  </dl>
</section>
~~~

### Lỗi 4 — Viết `<dd>` không có `<dt>` tương ứng

Một giá trị không có tên đứng trước sẽ làm hỏng mô hình nhóm tên – mô tả. Hãy kiểm tra mỗi nhóm có ít nhất một tên và một mô tả.

### Lỗi 5 — Tạo cả biểu mẫu bằng `<dt>`/`<dd>` rồi bỏ `<label>`

Tên đặt trong `<dt>` không tự trở thành nhãn gắn với điều khiển nhập. Biểu mẫu vẫn cần `<label for="...">` liên kết với `id` của `<input>`, `<select>` hoặc `<textarea>`.

### Lỗi 6 — Dàn cột bằng CSS nhưng đổi thứ tự đọc

Nếu có mã HTML theo thứ tự “giá trị rồi mới tên”, CSS có thể đưa nhãn lên trước về mặt hiển thị, nhưng người đọc không có CSS và một số công nghệ hỗ trợ vẫn gặp thứ tự khó hiểu. Hãy sắp xếp **tên trước, mô tả sau ngay trong HTML**.

### Lỗi 7 — Cố thay bảng dữ liệu phức tạp bằng một `<dl>`

Khi nhiều hàng đối tượng phải được so sánh trên các cột chung, `<table>` với `<caption>`, `<th>` và `<td>` thường diễn đạt đúng hơn. `<dl>` phù hợp với tập hợp tên – giá trị của **một đối tượng hoặc một tập thuật ngữ**.

## 10. Kiểm tra HTML và DOM của danh sách mô tả

Bạn có thể tự kiểm tra mà không cần cài đặt công cụ đặc biệt:

1. Mở tệp HTML trong trình duyệt; xem các `<dt>` và `<dd>` có xuất hiện theo đúng thứ tự.
2. Mở DevTools → **Elements/Inspector**, mở rộng `<dl>` để kiểm tra cây DOM và từng nhóm. Nếu mã nguồn có phần tử đặt sai chỗ, trình duyệt có thể tự sửa cây theo thuật toán phân tích HTML, nên DOM có thể khác mã nguồn.
3. Nếu có CSS, chặn stylesheet trong tab **Network** hoặc thử phiên bản không có liên kết đến stylesheet. Quan sát nội dung có còn đọc theo tên – giá trị hay không.
4. Thử cửa sổ hẹp hoặc màn hình điện thoại; các giá trị dài có bị tràn màn hình hay bị cắt không? Nên cho giá trị xuống dòng tự nhiên.
5. Nếu có trình đọc màn hình, thử đọc danh sách và xác nhận tên, mô tả, trình tự vẫn hiểu được. Đừng giả định mọi phần mềm sẽ công bố cùng một kiểu danh sách.
6. Nếu có JavaScript cập nhật giá trị động, thử tắt/chặn script; thông tin cốt lõi có sẵn trong HTML vẫn nên hữu ích, hoặc có cơ chế thay thế phù hợp.

Một bảng tự kiểm tra:

| Câu hỏi | Kết quả nên đạt |
| --- | --- |
| Mỗi nhóm có tên và mô tả/giá trị? | Có ít nhất một `<dt>` đứng trước `<dd>`. |
| Các nhóm có quan hệ tên – giá trị? | Có; nếu không, cân nhắc `<ul>`/`<ol>`/`<table>`. |
| Tên và giá trị tự hiểu được? | Có nhãn cụ thể, giá trị có đơn vị khi cần. |
| DOM có thứ tự đọc tự nhiên? | Tên xuất hiện trước giá trị, cả khi bỏ CSS. |
| Nhóm trong `<div>` đúng cấu trúc? | Mỗi nhóm chứa các `<dt>` rồi tới các `<dd>`. |
| Thông tin quan trọng có trong HTML? | Không chỉ tồn tại trong CSS hoặc script có thể lỗi. |
| Các liên kết và biểu mẫu liên quan có ngữ nghĩa? | Liên kết có `href` thật; điều khiển biểu mẫu có `<label>`. |

## 11. Thực hành

### Bài 1 — Chọn phần tử phù hợp

Với từng tình huống, hãy chọn `<dl>`, `<ul>`, `<ol>` hoặc `<table>`:

1. Danh sách 5 tài nguyên cần chuẩn bị, thứ tự không quan trọng.
2. Quy trình gửi bài gồm 4 bước phải làm lần lượt.
3. Bảng so sánh ba laptop theo cột “Tên”, “Bộ nhớ”, “Giá”.
4. Các thông tin “Mã khóa học”, “Thời lượng”, “Trình độ” của **một** khóa học.
5. Bộ thuật ngữ “HTML”, “CSS”, “DOM” và phần giải thích của từng từ.
6. Một loạt liên kết điều hướng “Trang chủ”, “Khóa học”, “Liên hệ”.

### Bài 2 — Sửa cấu trúc

Đoạn HTML sau có nhiều lỗi:

~~~html
<dl>
  <dd>12 tháng</dd>
  <dt>Bảo hành</dt>
  <li>Khối lượng: 500 g</li>
  <h2>Giao hàng</h2>
  <dd>Trong 3 ngày</dd>
</dl>
~~~

Hãy sửa thành `<dl>` hợp lệ cho ba thuộc tính của một sản phẩm: “Bảo hành: 12 tháng”, “Khối lượng: 500 g”, “Thời gian giao hàng: Trong 3 ngày”. Bổ sung tiêu đề cấp hai “Thông số sản phẩm” nằm **ngoài** `<dl>`.

### Bài 3 — Xây dựng khối thông tin tự chứa

Hãy tạo một `<article>` có tiêu đề “Tổng quan bài học” và một danh sách mô tả với:

- Mã bài: `HTML-05`.
- Thời lượng: `45 phút`.
- Nội dung chính: `dl`, `dt`, `dd`.
- Tài liệu: một liên kết “Ví dụ danh sách mô tả” dẫn tới `/html/vi-du-dl`.

Tùy chọn bọc mỗi nhóm bằng `<div>` và thêm CSS đơn giản để chia hai cột. Sau đó thử **xóa hoặc chặn CSS** để chắc rằng tên và giá trị vẫn theo thứ tự hợp lý.

### Bài 4 — Phân tích nhiều tên và nhiều mô tả

Đọc markup:

~~~html
<dl>
  <dt>JS</dt>
  <dt>JavaScript</dt>
  <dd>Ngôn ngữ lập trình thường dùng trong ứng dụng web.</dd>
  <dd>Có thể tương tác với DOM qua các Web API.</dd>
</dl>
~~~

Hỏi: có bao nhiêu nhóm tên – mô tả? Có bao nhiêu tên và bao nhiêu mô tả trong nhóm đó? Vì sao không nên hiểu đây là hai cặp tách biệt chỉ vì có hai `<dt>`?

<details>
<summary><strong>Gợi ý tự đối chiếu</strong></summary>

**Bài 1:** (1) `<ul>`; (2) `<ol>`; (3) `<table>`; (4) `<dl>`; (5) `<dl>`; (6) `<nav>` chứa `<ul>` và các `<a href>` là cấu trúc phù hợp hơn một `<dl>`.

**Bài 2 — Một cách sửa:**

~~~html
<section>
  <h2>Thông số sản phẩm</h2>
  <dl>
    <dt>Bảo hành</dt>
    <dd>12 tháng</dd>

    <dt>Khối lượng</dt>
    <dd>500 g</dd>

    <dt>Thời gian giao hàng</dt>
    <dd>Trong 3 ngày</dd>
  </dl>
</section>
~~~

**Bài 3 — Khung tham khảo:**

~~~html
<article>
  <h2>Tổng quan bài học</h2>
  <dl>
    <dt>Mã bài</dt>
    <dd>HTML-05</dd>

    <dt>Thời lượng</dt>
    <dd>45 phút</dd>

    <dt>Nội dung chính</dt>
    <dd><code>dl</code>, <code>dt</code>, <code>dd</code></dd>

    <dt>Tài liệu</dt>
    <dd>
      <a href="/html/vi-du-dl">Ví dụ danh sách mô tả</a>
    </dd>
  </dl>
</article>
~~~

**Bài 4:** Có **một nhóm** gồm **hai tên** (`JS` và `JavaScript`) theo sau bởi **hai mô tả**. Các phần tử `<dt>` liên tiếp và `<dd>` liên tiếp được gộp trong cùng nhóm cho đến khi bắt đầu nhóm tên mới.

</details>

## Ghi nhớ

`<dl>` biểu diễn một **danh sách các nhóm tên – giá trị hoặc thuật ngữ – mô tả**. Trong mỗi nhóm, `<dt>` đặt một hoặc nhiều tên; `<dd>` cung cấp một hoặc nhiều giá trị/mô tả. Chọn `<dl>` theo ý nghĩa dữ liệu, không dựa vào mong muốn dàn cột. Nhờ tên và giá trị được tổ chức ngay trong HTML, tài liệu vẫn có trật tự đọc khi CSS chưa tải và vẫn có thể được trình duyệt phân tích thành DOM có cấu trúc rõ ràng.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The dl element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-dl-element)
- [WHATWG HTML Standard — The dt element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-dt-element)
- [WHATWG HTML Standard — The dd element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-dd-element)
- [MDN — The dl element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dl)
- [MDN — The dt element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dt)
- [MDN — The dd element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dd)

