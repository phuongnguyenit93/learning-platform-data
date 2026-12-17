# Phân biệt vùng <search>, ô input type=search và danh sách kết quả trong main

Một trang tìm kiếm thường gồm **khu vực nhập tiêu chí**, **ô để gõ từ khóa** và **nội dung kết quả**. Trong HTML, ba phần này có các vai trò khác nhau:

- `<search>` đánh dấu **vùng chức năng tìm kiếm hoặc lọc** của trang hay ứng dụng.
- `<input type="search">` là **điều khiển nhập văn bản tìm kiếm**; nó không tự tạo một vùng tìm kiếm hoặc chạy truy vấn.
- `<main>` chứa **nội dung chính của trang**; với trang kết quả, danh sách kết quả thường nằm ở đây.

Phân biệt đúng giúp người dùng, trình đọc màn hình, trình duyệt và mã JavaScript hiểu cùng một cấu trúc. Đây là kiến thức thuộc chương **Ngữ nghĩa trang** của module **WEB_HTML**: viết HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt tạo DOM và giữ cho nội dung còn dùng được khi mạng chậm hoặc JavaScript, CSS gặp lỗi.

Sau bài này, bạn có thể:

1. Giải thích vai trò và mối quan hệ của `search`, `form`, `input type="search"`, `main` và danh sách kết quả.
2. Tạo biểu mẫu tìm kiếm hoạt động bằng HTML, kể cả khi JavaScript không chạy.
3. Đánh dấu kết quả bằng tiêu đề, danh sách, liên kết và mô tả có ngữ nghĩa.
4. Phân biệt nhãn của **vùng tìm kiếm** với nhãn của **ô nhập**; xử lý hợp lý khi có nhiều vùng tìm kiếm.
5. Thể hiện trạng thái không có kết quả, đang tải và cập nhật động mà không làm mất khả năng tiếp cận.
6. Tự kiểm tra DOM, điều hướng bàn phím và hành vi khi tài nguyên tải lỗi.

## 1. Ba cấp độ ngữ nghĩa khác nhau

Xét trang tìm kiếm bài học về HTML:

~~~html
<search aria-label="Tìm bài học">
  <form action="/tim-kiem" method="get">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</search>

<main>
  <h1>Kết quả tìm kiếm</h1>
  <ol>
    <li><a href="/bai-hoc/semantic-html">HTML đúng ngữ nghĩa</a></li>
    <li><a href="/bai-hoc/form">Biểu mẫu HTML</a></li>
  </ol>
</main>
~~~

| Thành phần | Câu hỏi trả lời | Ý nghĩa/khả năng được trình duyệt cung cấp |
| --- | --- | --- |
| `<search>` | **Khu vực nào dùng để tìm hoặc lọc?** | Tạo vùng có vai trò tìm kiếm (*search landmark*) trong các trình duyệt và công nghệ hỗ trợ có hỗ trợ phần tử này. |
| `<form>` | **Các điều khiển được gửi đi như thế nào?** | Nhóm điều khiển thành biểu mẫu; `action` và `method` xác định cách gửi dữ liệu. |
| `<input type="search">` | **Người dùng gõ chuỗi truy vấn vào đâu?** | Ô nhập một dòng dành cho truy vấn tìm kiếm; có các hành vi nhập liệu gốc của trình duyệt. |
| `<label>` | **Ô nhập có tên gì?** | Tạo tên dễ tiếp cận cho điều khiển được liên kết bằng `for` và `id`. |
| `<button type="submit">` | **Kích hoạt việc gửi bằng gì?** | Nút gửi biểu mẫu, sử dụng được bằng bàn phím và các cơ chế nhập liệu thông thường. |
| `<main>` | **Đâu là nội dung chính của trang?** | Vùng nội dung chính (*main landmark*); trên trang kết quả, nó chứa nội dung người dùng cần đọc. |
| `<ol>`/`<li>`/`<a>` | **Các kết quả được trình bày, sắp xếp và mở ra sao?** | Danh sách có thứ tự, từng mục và liên kết đến tài nguyên tương ứng. |

**Lỗi tư duy hay gặp:** “Đã có `type="search"` nên không cần `<search>`” hoặc “Đã có `<search>` thì kết quả phải nằm bên trong nó”. Cả hai đều nhầm **vai trò của vùng**, **vai trò của ô nhập** và **vai trò của nội dung trả về**.

## 2. `<search>`: vùng chức năng tìm kiếm hoặc lọc

Phần tử `<search>` đại diện cho một phần của tài liệu/ứng dụng chứa các điều khiển hoặc nội dung phục vụ **thao tác tìm kiếm hay lọc**. Nó có vai trò ngữ nghĩa tìm kiếm; trong ánh xạ tiếp cận hỗ trợ phần tử này, nó tương ứng với **search landmark**.

Ví dụ một khu vực tìm kiếm toàn website:

~~~html
<header>
  <a href="/">Trang chủ</a>
  <search aria-label="Tìm trong toàn bộ website">
    <form action="/tim-kiem" method="get">
      <label for="site-query">Tìm nội dung</label>
      <input id="site-query" type="search" name="q">
      <button type="submit">Tìm</button>
    </form>
  </search>
</header>
~~~

Giải thích:

- Vùng `search` giúp phân định **công cụ tìm kiếm toàn trang** với các vùng như điều hướng, nội dung chính và chân trang.
- `aria-label` đặt **tên cho cả vùng tìm kiếm**. Tên này hữu ích khi trang có nhiều vùng tìm kiếm/lọc, để người dùng công nghệ hỗ trợ phân biệt chúng.
- `label for="site-query"` đặt **tên cho riêng ô nhập**, để biết cần gõ gì. Hai loại nhãn có nhiệm vụ khác nhau.
- Thẻ `<search>` **không thay thế `<form>`**. Nếu cần gửi tiêu chí theo cơ chế biểu mẫu HTML, vẫn sử dụng `form` với `action`/`method` và điều khiển có `name`.

`<search>` có thể nằm trong `header`, `main`, `aside` hoặc một phần thích hợp khác tùy giao diện. **Không có quy tắc bắt buộc mọi `search` phải đứng ngoài `main`.** Ví dụ, bộ lọc nằm ngay đầu danh sách bài học có thể thuộc `main` vì nó phục vụ riêng nội dung chính của trang.

### Nhiều vùng tìm kiếm trên cùng trang

Một website có thể có công cụ tìm kiếm chung ở đầu trang và bộ lọc chỉ dành cho danh sách khóa học:

~~~html
<header>
  <search aria-label="Tìm trên website">
    <form action="/tim-kiem" method="get">
      <label for="q-site">Từ khóa website</label>
      <input type="search" id="q-site" name="q">
      <button>Tìm</button>
    </form>
  </search>
</header>

<main>
  <h1>Khóa học</h1>
  <search aria-label="Lọc danh sách khóa học">
    <form action="/khoa-hoc" method="get">
      <label for="q-course">Tên khóa học</label>
      <input type="search" id="q-course" name="q">
      <button>Lọc</button>
    </form>
  </search>
  <!-- Danh sách khóa học được hiển thị tại đây. -->
</main>
~~~

Hai vùng `search` làm **hai nhiệm vụ khác nhau**, nên được đặt tên khác nhau. Mỗi `id` của ô nhập phải duy nhất trong tài liệu. Với **một vùng tìm kiếm duy nhất**, thường có thể không cần `aria-label` trên `<search>`; nhưng nhãn rõ ràng cho ô nhập vẫn cần thiết.

### Nếu dự án cần hỗ trợ môi trường chưa nhận diện `<search>`

`<search>` là phần tử HTML được bổ sung tương đối gần đây. Khi cần hỗ trợ công nghệ hỗ trợ/trình duyệt cũ chưa nhận diện đầy đủ, có thể dùng `role="search"` trên chính `form`:

~~~html
<form role="search" action="/tim-kiem" method="get">
  <label for="fallback-q">Tìm trong website</label>
  <input type="search" id="fallback-q" name="q">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Đây là một cách thay thế có vai trò tìm kiếm rõ ràng. Khi đã dùng `<search>`, **không cần** tiếp tục đặt `role="search"` lên một `form` lồng bên trong vì có thể tạo hai vùng tìm kiếm lồng nhau không cần thiết. Không đặt `role="search"` lên từng ô nhập: vai trò của **vùng** khác vai trò của **điều khiển**.

## 3. `<input type="search">`: ô nhập dành cho truy vấn

`<input type="search">` là một điều khiển biểu mẫu dạng văn bản một dòng dành cho từ khóa tìm kiếm. Nó có thể được công nghệ hỗ trợ xác định là **searchbox** trong các môi trường tương thích; điều đó vẫn **khác** vùng landmark `search`.

~~~html
<label for="article-query">Từ khóa bài viết</label>
<input
  id="article-query"
  type="search"
  name="q"
  minlength="2"
  maxlength="100"
  autocomplete="off">
~~~

Một số đặc điểm:

- `type="search"` gợi ý chức năng nhập từ khóa. Trình duyệt có thể có giao diện riêng, như nút xóa nội dung hoặc bàn phím ảo phù hợp; **không bảo đảm mọi trình duyệt đều hiển thị giống nhau**.
- `id` tạo điểm liên kết với `label for`. `name="q"` đặt **tên trường được gửi** khi gửi biểu mẫu; hai thuộc tính không thay thế nhau.
- `minlength`, `maxlength`, `required`, `pattern` có thể được dùng khi phù hợp để giới hạn đầu vào. Đừng đặt ràng buộc quá chặt nếu sản phẩm có nhu cầu cho phép từ khóa ngắn hoặc truy vấn trống.
- `placeholder` có thể thêm ví dụ, nhưng **không phải nhãn thay thế** vì có thể biến mất khi nhập và không phải lúc nào cũng được công nghệ hỗ trợ diễn giải nhất quán.
- Người dùng có thể nhấn **Enter** trong ô nhập để gửi biểu mẫu khi cấu trúc biểu mẫu cho phép; nút gửi tường minh vẫn giúp thao tác rõ ràng.

Ví dụ cần tránh:

~~~html
<!-- Chỉ có placeholder, thiếu nhãn rõ ràng -->
<input type="search" name="q" placeholder="Nhập từ khóa">
~~~

Cách sửa:

~~~html
<label for="q-example">Tìm bài học</label>
<input id="q-example"
       type="search"
       name="q"
       placeholder="Ví dụ: bảng HTML">
~~~

**Lưu ý:** ô tìm kiếm không tự truy vấn cơ sở dữ liệu, không tự lọc DOM và không tạo danh sách kết quả. Hành vi đó đến từ biểu mẫu và máy chủ, hoặc từ mã JavaScript được viết thêm.

## 4. `<form>` kết nối ô nhập với hành động tìm kiếm

Với nhu cầu tìm kiếm bài viết công khai, biểu mẫu dùng phương thức `GET` thường phù hợp:

~~~html
<search>
  <form action="/tim-kiem" method="get">
    <label for="q">Từ khóa</label>
    <input id="q" type="search" name="q" required>
    <button type="submit">Tìm kiếm</button>
  </form>
</search>
~~~

Nếu người dùng nhập `HTML`, trình duyệt tạo truy vấn tương tự:

~~~text
GET /tim-kiem?q=HTML
~~~

Thực tế trình duyệt sẽ mã hóa giá trị theo quy tắc của biểu mẫu khi cần. Ví dụ, từ khóa có dấu hoặc ký tự đặc biệt sẽ được mã hóa trong URL. Máy chủ nhận `q`, kiểm tra dữ liệu, tìm kết quả rồi **trả về một trang HTML mới** hoặc phản hồi thích hợp. `action="/tim-kiem"` chỉ hoạt động khi ứng dụng thực sự có đường dẫn xử lý này.

Lợi ích của `GET` với tìm kiếm thông thường: người dùng có thể sao chép, lưu dấu trang hoặc chia sẻ URL truy vấn; chức năng này hoạt động kể cả khi không có JavaScript nếu máy chủ xử lý được yêu cầu.

Không mặc định rằng mọi loại “tìm kiếm” đều nên `GET`. Nếu truy vấn chứa thông tin nhạy cảm hoặc hành động thực chất làm thay đổi dữ liệu, phải thiết kế phương thức và cơ chế bảo vệ phù hợp; `GET` đặt tham số trong URL, có thể xuất hiện trong lịch sử duyệt, nhật ký và các nơi liên quan.

### Phân biệt lọc tại trang và tìm trên máy chủ

| Cách triển khai | Bản chất | Khi JavaScript bị lỗi |
| --- | --- | --- |
| Biểu mẫu `GET` tới trang kết quả | Máy chủ đọc từ khóa và trả HTML kết quả. | **Vẫn hoạt động** khi tuyến xử lý máy chủ tồn tại. |
| JavaScript lọc các mục đã tải | Script đọc ô nhập và ẩn/hiện phần tử trong DOM. | Tương tác lọc không chạy; danh sách HTML ban đầu vẫn có thể đọc nếu được xuất sẵn. |
| JavaScript gọi API để tải kết quả mới | Script gửi yêu cầu, cập nhật DOM. | Cần phương án dự phòng, chẳng hạn biểu mẫu GET hoặc liên kết đến trang kết quả máy chủ. |

Trong module WEB_HTML, nên ưu tiên để **nội dung và điều hướng thiết yếu có sẵn trong HTML**, rồi bổ sung JavaScript cho tính năng nâng cao. Đó là tinh thần *progressive enhancement*.

## 5. `<main>`: nội dung chính và danh sách kết quả

`<main>` biểu diễn **nội dung chính** của tài liệu. Với một trang hiển thị kết quả tìm kiếm, kết quả thường là mục đích chính của trang; do vậy chúng nên nằm trong `main`, cùng tiêu đề, số lượng, mô tả hoặc thông báo không có kết quả.

~~~html
<main id="noi-dung-chinh">
  <h1>Kết quả tìm kiếm cho “HTML”</h1>
  <p>Tìm thấy 3 bài học.</p>

  <section aria-labelledby="results-heading">
    <h2 id="results-heading">Các bài học phù hợp</h2>
    <ol>
      <li>
        <article>
          <h3><a href="/bai-hoc/html-la-gi">HTML là gì?</a></h3>
          <p>Giải thích tài liệu, phần tử và thẻ HTML.</p>
        </article>
      </li>
      <li>
        <article>
          <h3><a href="/bai-hoc/ngu-nghia">HTML đúng ngữ nghĩa</a></h3>
          <p>Cách chọn phần tử phù hợp với nội dung.</p>
        </article>
      </li>
      <li>
        <article>
          <h3><a href="/bai-hoc/bieu-mau">Tạo biểu mẫu HTML</a></h3>
          <p>Thực hành label, input và nút gửi.</p>
        </article>
      </li>
    </ol>
  </section>
</main>
~~~

Trong ví dụ:

- `h1` cho biết đây là trang kết quả của từ khóa nào.
- Đoạn `p` nêu **số lượng kết quả** bằng văn bản, thay vì chỉ thể hiện số bằng hình ảnh.
- `section` tập hợp những kết quả cùng chủ đề; `aria-labelledby` đặt tên vùng này qua `h2`. Chỉ tạo các vùng `section` có tên khi thực sự hữu ích để tổ chức nội dung; quá nhiều vùng landmark có thể gây nhiễu.
- `ol` phù hợp khi **thứ tự xếp hạng** của các kết quả là thông tin có ý nghĩa. Nếu chỉ là tập hợp không theo thứ hạng, `ul` cũng phù hợp.
- Mỗi `li` biểu diễn một kết quả. Có thể dùng `article` khi từng kết quả là một nội dung độc lập, có tiêu đề và mô tả; với kết quả rất ngắn, một `li` chứa liên kết và mô tả là đủ.
- `a href="..."` tạo liên kết thật, điều hướng được bằng bàn phím và còn hoạt động khi script không chạy.

Không có phần tử HTML chuẩn riêng tên là `<results>` dành cho một danh sách kết quả web nói chung. Sử dụng **tiêu đề, danh sách và liên kết** theo ý nghĩa của dữ liệu thực tế.

### Vì sao không đặt toàn bộ kết quả trong `<search>`?

Mục đích ngữ nghĩa của `search` là **giao diện để người dùng thực hiện tìm kiếm hoặc lọc**. Danh sách kết quả là **nội dung được tìm thấy**, trên trang kết quả thường thuộc nội dung chính trong `main`. Đặt tách nhau giúp người dùng đi đến vùng tìm kiếm để sửa từ khóa hoặc vùng chính để đọc kết quả.

Điều này là **khuyến nghị cấu trúc ngữ nghĩa**, không phải lệnh cấm cú pháp: `<search>` có thể chứa nội dung dạng flow trong ngữ cảnh được phép. Nhưng nó không tự biến các phần tử con thành “kết quả tìm kiếm”, và không nên dùng để bao bọc mọi nội dung của trang chỉ vì trang có chức năng tìm kiếm.

### Nếu không có kết quả

~~~html
<main>
  <h1>Kết quả tìm kiếm cho “HTMLXYZ”</h1>
  <p>Không tìm thấy bài học nào phù hợp.</p>
  <p>Thử từ khóa ngắn hơn hoặc <a href="/bai-hoc">xem toàn bộ bài học</a>.</p>
</main>
~~~

Đừng dựng một danh sách `ol` rỗng rồi dựa hoàn toàn vào hình ảnh để báo không có dữ liệu. Thông báo bằng văn bản và một hướng tiếp tục giúp cả người dùng bàn phím lẫn trình đọc màn hình.

## 6. Ví dụ trang hoàn chỉnh: tìm bằng GET, kết quả ở `main`

Ví dụ sau mô tả phản hồi HTML mà máy chủ **đã tạo cho yêu cầu `/tim-kiem?q=HTML`**. Các đường dẫn thuộc ví dụ; hệ thống thật phải có tuyến xử lý tìm kiếm và trang bài học tương ứng.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Kết quả tìm kiếm HTML | Thư viện bài học</title>
    <meta name="description"
          content="Danh sách bài học phù hợp với từ khóa HTML.">
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua vùng tìm kiếm, đến kết quả</a>

    <header>
      <a href="/">Thư viện bài học</a>
      <search aria-label="Tìm bài học">
        <form action="/tim-kiem" method="get">
          <label for="tu-khoa">Từ khóa bài học</label>
          <input
            id="tu-khoa"
            type="search"
            name="q"
            value="HTML"
            required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </search>
    </header>

    <main id="noi-dung">
      <h1>Kết quả tìm kiếm cho “HTML”</h1>
      <p>Có 2 bài học phù hợp.</p>

      <section aria-labelledby="danh-sach-ket-qua">
        <h2 id="danh-sach-ket-qua">Danh sách kết quả</h2>
        <ol>
          <li>
            <h3>
              <a href="/bai-hoc/nen-tang-html">Nền tảng HTML</a>
            </h3>
            <p>Cách trình duyệt phân tích và hiển thị HTML.</p>
          </li>
          <li>
            <h3>
              <a href="/bai-hoc/html-ngu-nghia">HTML ngữ nghĩa</a>
            </h3>
            <p>Cấu trúc trang dễ đọc và dễ tiếp cận.</p>
          </li>
        </ol>
      </section>
    </main>
  </body>
</html>
~~~

Điểm quan trọng:

1. `html lang="vi"`, `meta charset="utf-8"` và `title` giúp tài liệu tiếng Việt được nhận diện, giải mã và đặt tên phù hợp.
2. `search` mô tả **khu vực tìm kiếm**; `form` dùng `GET` và có ô nhập `name="q"` với nhãn tường minh.
3. `value="HTML"` giữ lại từ khóa sau khi máy chủ tạo trang kết quả. Trong ứng dụng thật, phải **escape giá trị truy vấn trước khi chèn vào thuộc tính HTML và văn bản** để tránh lỗi cú pháp hoặc chèn mã.
4. `main` chứa tiêu đề, tổng số kết quả và danh sách có thứ tự. Từng kết quả có văn bản và liên kết thực.
5. Liên kết “Bỏ qua vùng tìm kiếm” giúp người dùng bàn phím chuyển nhanh đến nội dung chính. Trong ứng dụng thật có thể thêm CSS để đường dẫn này chỉ hiển thị rõ khi được focus, nhưng đừng làm mất khả năng truy cập bằng bàn phím.

Trang này không cần JavaScript để **gửi truy vấn hoặc đọc kết quả**, với điều kiện máy chủ cung cấp phản hồi HTML đúng theo từ khóa. Nếu CSS tải chậm, trình duyệt vẫn hiển thị các phần tử và liên kết theo kiểu mặc định.

## 7. Tương tác động: thông báo kết quả mới mà không làm rối trình đọc màn hình

Một số sản phẩm cập nhật danh sách ngay khi người dùng nhập ký tự, hoặc gọi API sau khi bấm nút. Với cách này, **kết quả vẫn là nội dung trong `main`**; JavaScript chỉ thay đổi những nút DOM đang hiển thị.

Không nên dùng CSS để “giả lập” kết quả mà thiếu văn bản, cũng không nên đặt `aria-live` lên toàn bộ danh sách dài khiến hàng chục mục được đọc lại khi có thay đổi. Tốt hơn là cập nhật **một thông báo trạng thái ngắn**.

Ví dụ minh họa lọc một danh sách có sẵn:

~~~html
<main>
  <h1>Bài học HTML</h1>
  <search aria-label="Lọc bài học đang hiển thị">
    <form action="/bai-hoc" method="get">
      <label for="filter-text">Từ khóa</label>
      <input id="filter-text" name="q" type="search">
      <button type="submit">Lọc</button>
    </form>
  </search>

  <p id="filter-status" role="status">Có 3 bài học.</p>
  <ul id="lesson-results">
    <li><a href="/bai-hoc/co-ban">HTML cơ bản</a></li>
    <li><a href="/bai-hoc/form">Biểu mẫu HTML</a></li>
    <li><a href="/bai-hoc/bang">Bảng dữ liệu HTML</a></li>
  </ul>
</main>
~~~

~~~javascript
const input = document.querySelector("#filter-text");
const results = document.querySelector("#lesson-results");
const status = document.querySelector("#filter-status");

if (input && results && status) {
  const items = Array.from(results.querySelectorAll("li"));

  input.addEventListener("input", () => {
    const query = input.value.trim().toLocaleLowerCase("vi");
    let visibleCount = 0;

    for (const item of items) {
      const text = item.textContent.toLocaleLowerCase("vi");
      const matches = text.includes(query);
      item.hidden = !matches;
      if (matches) visibleCount += 1;
    }

    status.textContent = "Có " + visibleCount + " bài học phù hợp.";
  });
}
~~~

Trong ví dụ:

- `role="status"` là vùng thông báo lịch sự (*polite live region*) theo ánh xạ ARIA, thích hợp để công nghệ hỗ trợ thông báo **số lượng kết quả mới** mà thường không ngắt lời người dùng.
- `item.hidden` loại mục không khớp khỏi hiển thị và khỏi cây tiếp cận trong trạng thái thông thường; khi xóa từ khóa, các mục được hiện lại.
- Script chỉ lọc chuỗi có sẵn và không phân tích từ đồng nghĩa hay tự loại bỏ dấu tiếng Việt. Đây là ví dụ cơ bản, không phải một thuật toán tìm kiếm hoàn chỉnh.
- Biểu mẫu `GET` vẫn có thể được gửi bằng nút **Lọc**. Nếu đường dẫn `/bai-hoc` được máy chủ triển khai để xử lý `q`, người dùng không có JavaScript vẫn lọc được qua trang trả về; nếu máy chủ không hỗ trợ, chỉ có danh sách nguyên gốc còn đọc được.

### Khi cập nhật thông qua mạng

Với tìm kiếm gọi API, trải nghiệm nên xử lý ba trạng thái:

| Trạng thái | Cách trình bày khuyến nghị |
| --- | --- |
| Đang tải | Có thông báo ngắn “Đang tìm kiếm…”. Có thể đánh dấu vùng kết quả `aria-busy="true"` trong thời gian cập nhật và trả về `false` khi hoàn tất. |
| Có kết quả | Cập nhật danh sách có liên kết và số lượng; thông báo ngắn trong vùng `role="status"`. |
| Không có kết quả/lỗi | Hiển thị thông báo bằng văn bản và lựa chọn tiếp theo, ví dụ chỉnh từ khóa hoặc thử lại. |

Đừng tự động chuyển focus đến từng kết quả mỗi khi người dùng gõ một chữ: điều đó có thể làm họ mất vị trí nhập. Với một thao tác gửi tìm kiếm rõ ràng, có thể cân nhắc hướng focus đến tiêu đề kết quả sau khi trang cập nhật theo cách phù hợp, nhưng cần thiết kế và kiểm thử thực tế với bàn phím và công nghệ hỗ trợ.

Khi thêm `aria-busy` hoặc trạng thái thông báo, phải **cập nhật đúng trạng thái DOM**; chỉ đổi một thuộc tính `data-loading` tùy chỉnh sẽ không tự tạo ngữ nghĩa đang tải.

## 8. Điều hướng và kiểm tra khả năng tiếp cận

### Landmark và nhãn: mỗi lớp có tên riêng

Một trình đọc màn hình có thể hỗ trợ di chuyển trực tiếp đến các landmark như **search** và **main**. Mục tiêu không phải tạo thật nhiều landmark, mà là giúp người dùng hiểu nơi nhập truy vấn và nơi đọc kết quả.

Sơ đồ thành phần của ví dụ trang kết quả:

~~~text
Document
├── header
│   └── search  ← vùng tìm kiếm
│       └── form
│           ├── label "Từ khóa bài học"
│           ├── input type=search (name="q")  ← ô nhập từ khóa
│           └── button "Tìm kiếm"
└── main  ← nội dung chính
    ├── h1 "Kết quả tìm kiếm cho HTML"
    ├── p "Có 2 bài học phù hợp"
    └── section "Danh sách kết quả"
        ├── h2
        └── ol
            ├── li → h3 → a
            └── li → h3 → a
~~~

Những điểm nên kiểm tra:

- Có thể đi từ ô tìm kiếm sang nút gửi bằng **Tab**, kích hoạt nút bằng bàn phím và dùng liên kết kết quả mà không cần chuột.
- Ô nhập có **tên dễ tiếp cận** từ `label`; đừng chỉ dựa vào placeholder hoặc biểu tượng kính lúp.
- Nếu có hai vùng tìm kiếm, nhãn `aria-label`/`aria-labelledby` phân biệt được phạm vi tìm kiếm.
- Trang có vùng `main` phù hợp và hệ thống đề mục `h1`, `h2`, `h3` phản ánh cấu trúc thật.
- Tên liên kết kết quả diễn đạt đích đến; tránh danh sách toàn các liên kết “Xem thêm” không có ngữ cảnh.
- Khi kết quả cập nhật động, thông báo trạng thái không đọc lặp lại toàn bộ danh sách; khi không có kết quả, thông điệp vẫn đọc được.

### Phân biệt vai trò HTML với bố cục CSS

Bạn có thể dùng CSS để đặt ô tìm kiếm bên trái, kết quả bên phải hoặc để công cụ tìm kiếm ở cùng hàng với logo. **Vị trí trực quan không quyết định ngữ nghĩa**: một `input` được vẽ ở đầu trang không tự trở thành search landmark; một `div` có phông chữ lớn không tự trở thành tiêu đề kết quả. Hãy dùng phần tử đúng ý nghĩa trước khi tạo bố cục.

### Quan sát DOM và kiểm thử không có tài nguyên

Trong trình duyệt, mở **Developer Tools → Elements** và kiểm tra:

1. Có phần tử `search` bao lấy các điều khiển tìm kiếm, `form` với `action`/`method` và `input` với `type="search"`/`name`.
2. Vùng `main` chứa tiêu đề trang, số lượng và danh sách kết quả.
3. Những liên kết có `href` hợp lệ; nhãn `for` trỏ đến `id` đúng.
4. Nếu có JavaScript, những mục lọc bị ẩn bằng `hidden` và thông báo trạng thái được cập nhật khi người dùng thay từ khóa.

Sau đó thử vô hiệu hóa JavaScript hoặc chặn tài nguyên CSS để xác định phần nào hoạt động theo cơ chế HTML gốc, phần nào phụ thuộc vào script. Có thể nhìn thấy HTML nguồn qua **View Source** và đối chiếu với DOM; JavaScript có thể thay đổi DOM sau khi trang tải.

## 9. Lỗi thường gặp

| Cách viết/vấn đề | Vì sao chưa phù hợp | Cách sửa |
| --- | --- | --- |
| Dùng `<input type="search">` và nghĩ cả trang đã có search landmark. | Loại ô nhập không tạo vùng `search`. | Bao nhóm công cụ trong `<search>` hoặc dùng `<form role="search">` phù hợp. |
| Đặt `role="search"` cho cả `<search>` và `<form>` lồng trong nó. | Tạo vùng tìm kiếm lồng nhau không cần thiết. | Chỉ dùng vai trò trên container đại diện một vùng tìm kiếm. |
| Dùng `<search>` mà không có `form` trong lúc muốn gửi `GET`. | `search` tự nó không gửi biểu mẫu. | Tạo `form action=... method="get"` với `name` trên ô nhập và nút gửi. |
| Chỉ có `placeholder` cho ô tìm kiếm. | Nhãn có thể biến mất khi nhập; khả năng tiếp cận kém ổn định. | Dùng `<label for="...">` tường minh. |
| Đặt danh sách kết quả trong `<header>` vì ô tìm kiếm ở đó. | Kết quả chính không được tổ chức như nội dung của trang. | Đặt tiêu đề và danh sách kết quả trong `main`. |
| Dùng một chuỗi `<div>` và `<span>` cho mọi kết quả. | Mất cấu trúc danh sách và liên kết có ý nghĩa. | Dùng `ol`/`ul`, `li`, tiêu đề và `a href`. |
| Có 0 kết quả nhưng không thông báo gì. | Người dùng không biết truy vấn đã chạy hay đang lỗi. | Hiển thị “Không tìm thấy kết quả” và hướng tiếp tục. |
| Kết quả chỉ được tạo bởi JavaScript, HTML ban đầu trống. | Khi script lỗi, người dùng không xem được nội dung chính. | Dựng HTML kết quả ở máy chủ hoặc có phương án dự phòng. |
| Cập nhật toàn bộ danh sách trong `aria-live`. | Có thể tạo thông báo rất dài và lặp. | Dùng `role="status"` cho câu tóm tắt số lượng/trạng thái. |
| Tin rằng `input type="search"` tự mã hóa/kiểm tra truy vấn an toàn. | Đầu vào vẫn có thể sai hoặc nguy hiểm khi xử lý ở máy chủ. | Kiểm tra dữ liệu, phân quyền và escape đầu ra theo ngữ cảnh. |

## 10. Bài tập thực hành

### Bài 1 — Gọi đúng tên từng thành phần

Xét đoạn HTML:

~~~html
<search>
  <form action="/tim-kiem" method="get">
    <label for="q1">Tìm sách</label>
    <input id="q1" type="search" name="q">
    <button type="submit">Tìm</button>
  </form>
</search>
<main>
  <h1>Kết quả tìm sách</h1>
  <ul>
    <li><a href="/sach/html">Sách học HTML</a></li>
  </ul>
</main>
~~~

Trả lời: phần tử nào tạo vùng tìm kiếm, phần tử nào nhận từ khóa, thuộc tính nào đặt tên tham số truy vấn, phần tử nào chứa nội dung chính, và `ul`/`li`/`a` đóng vai trò gì?

### Bài 2 — Sửa HTML thiếu ngữ nghĩa

Đoạn mã:

~~~html
<div>
  <input type="search" placeholder="Tìm bài học">
  <span onclick="runSearch()">Tìm</span>
</div>
<div>
  <div>Kết quả</div>
  <div>HTML cơ bản</div>
  <div>Biểu mẫu HTML</div>
</div>
~~~

Viết lại để:

- Có một vùng tìm kiếm với biểu mẫu `GET` gửi đến `/tim-kiem` và tham số `q`.
- Ô nhập có nhãn tường minh, nút gửi gốc của HTML.
- Danh sách kết quả trong `main`, mỗi mục là liên kết thật tới `/bai-hoc/html` và `/bai-hoc/form`.
- Người dùng vẫn tìm kiếm được khi JavaScript không chạy, với giả định máy chủ xử lý tuyến GET trên.

### Bài 3 — Tìm hai lỗi tiếp cận

~~~html
<search aria-label="Tìm trong thư viện">
  <form action="/tim-kiem" method="get">
    <input type="search" name="q" placeholder="Gõ từ khóa">
    <button type="submit">Tìm</button>
  </form>
</search>
<main>
  <h1>Kết quả tìm kiếm</h1>
  <p>Không có kết quả nào.</p>
</main>
~~~

Hãy cho biết: ô nhập còn thiếu thông tin gì để có tên dễ tiếp cận rõ ràng? `aria-label` trên `search` có thay thế được nhãn của ô nhập không? Bạn có thể đề xuất thêm một cải tiến cho thông điệp khi không có kết quả.

### Bài 4 — Dữ liệu động và phương án dự phòng

Một trang chỉ trả:

~~~html
<search>
  <input type="search" id="query" placeholder="Tìm tài liệu">
</search>
<main id="results"></main>
<script src="/search-app.js"></script>
~~~

Khi script tải lỗi, trang không tìm kiếm hay hiển thị được kết quả. Hãy xác định ít nhất **ba thiếu sót** liên quan đến HTML gốc, gửi truy vấn hoặc nội dung kết quả. Đề xuất phương án sửa có biểu mẫu và kết quả do máy chủ trả, và nêu cách thông báo số kết quả nếu sau này bổ sung cập nhật bằng JavaScript.

### Đáp án tự đối chiếu

**Bài 1:** `search` là vùng tìm kiếm; `input type="search"` là ô nhập; `name="q"` đặt tên tham số để trình duyệt gửi cùng biểu mẫu; `main` là nội dung chính; `ul` tập hợp các kết quả không thể hiện thứ hạng, `li` chứa từng mục và `a href` giúp mở sách tương ứng.

**Bài 2:** Một cách sửa:

~~~html
<search aria-label="Tìm bài học">
  <form action="/tim-kiem" method="get">
    <label for="query">Từ khóa bài học</label>
    <input id="query" type="search" name="q">
    <button type="submit">Tìm</button>
  </form>
</search>

<main>
  <h1>Kết quả tìm kiếm</h1>
  <ul>
    <li><a href="/bai-hoc/html">HTML cơ bản</a></li>
    <li><a href="/bai-hoc/form">Biểu mẫu HTML</a></li>
  </ul>
</main>
~~~

Nút `button` và biểu mẫu `GET` hoạt động bằng HTML gốc. Script có thể tăng trải nghiệm nhưng không phải điều kiện để người dùng gửi yêu cầu.

**Bài 3:** Ô nhập thiếu `label` gắn với `id` (hoặc cơ chế đặt tên dễ tiếp cận tương đương). `aria-label` trên `search` chỉ đặt tên **vùng**, không tự đặt tên cho ô `input` bên trong. Có thể thêm “Thử từ khóa ngắn hơn” hoặc liên kết đến danh mục để người dùng tiếp tục.

**Bài 4:** Các thiếu sót gồm: thiếu `form action/method` nên không có cách gửi truy vấn bằng HTML gốc; ô nhập thiếu `name` và nhãn tường minh; `main` rỗng vì kết quả phụ thuộc hoàn toàn vào script. Cách sửa là dùng `<search><form action="/tim-kiem" method="get">...` với ô nhập có `label`, `name="q"`, nút `submit`, và máy chủ trả `main` có tiêu đề cùng danh sách kết quả hoặc thông báo không có kết quả. Khi thêm cập nhật động, một `<p role="status">` bên ngoài danh sách có thể thông báo số lượng mới.

## Ghi nhớ

- **`<search>`** xác định **vùng chức năng tìm kiếm/lọc**; nó có thể là search landmark, nhưng không tự gửi truy vấn.
- **`<input type="search">`** là **ô nhập từ khóa**. Nó cần nhãn rõ ràng, thường có `name` và nên nằm trong `form` khi cần gửi truy vấn.
- **`<form>`** cung cấp cơ chế gửi biểu mẫu qua `action` và `method`. Với tìm kiếm thông thường, `GET` giúp truy vấn có URL có thể chia sẻ và không yêu cầu JavaScript nếu máy chủ xử lý.
- **`<main>`** chứa **nội dung chính**; trang kết quả nên có tiêu đề, số lượng hoặc thông báo rõ ràng, và kết quả trình bày bằng `ol`/`ul`, `li`, liên kết `a` có nghĩa.
- Vùng tìm kiếm và ô nhập có **hai loại nhãn khác nhau**. Khi nhiều vùng tìm kiếm, đặt tên cho từng vùng; đừng dùng placeholder thay nhãn ô nhập.
- Nếu kết quả cập nhật động, thông báo thay đổi bằng vùng trạng thái ngắn thay vì bắt công nghệ hỗ trợ đọc lại cả danh sách. Giữ HTML nền tảng và đường dẫn hoạt động để trang còn hữu ích khi CSS, JavaScript hoặc tài nguyên mạng bị lỗi.
