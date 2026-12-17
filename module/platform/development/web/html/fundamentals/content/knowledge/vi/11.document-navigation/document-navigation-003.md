# Breadcrumb và thể hiện trang hiện tại

Khi đang xem một bài học nằm sâu trong website, người đọc cần biết mình ở vị trí nào và có thể quay về các cấp nội dung cha ra sao. **Breadcrumb** (đường dẫn phân cấp) là chuỗi các mục, thường bắt đầu từ trang chủ và kết thúc ở trang đang mở: **Trang chủ → Khóa học → Phát triển web → HTML cơ bản**. Nếu cấu trúc này được viết bằng HTML đúng ngữ nghĩa, người dùng bàn phím và công nghệ hỗ trợ đều có thể nhận ra nhóm điều hướng và mục hiện tại.

Bài thuộc chương **Điều hướng tài liệu** của mô-đun **WEB_HTML**. Ngoài các vùng trang, liên kết và thuộc tính truy cập được, bài tập trung vào `nav`, `ol`, `li`, `a` và `aria-current="page"`. Mục tiêu là tạo điều hướng hiểu được từ HTML gốc để nội dung vẫn dùng được khi CSS hoặc JavaScript tải chậm, bị tắt hoặc gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích breadcrumb biểu diễn **phân cấp vị trí** trong website, phân biệt với lịch sử truy cập, mục lục nội bộ và phân trang.
- Tạo breadcrumb bằng `nav` có tên, một danh sách `ol` gồm các `li`, liên kết đến trang cha và nhãn của trang hiện tại.
- Dùng `aria-current="page"` đúng vị trí; hiểu sự khác biệt giữa trạng thái ngữ nghĩa và lớp CSS chỉ phục vụ kiểu dáng.
- Chọn giữa hiển thị mục hiện tại dưới dạng văn bản và dưới dạng liên kết có `aria-current`.
- Làm dấu phân cách, bố cục thích ứng và trạng thái focus mà không làm mất tên mục hoặc thứ tự DOM.
- Kiểm tra đích liên kết, thứ tự bàn phím, khả năng đọc khi không có CSS/JavaScript và việc cập nhật breadcrumb khi đổi trang.

## 2. Breadcrumb là gì và khi nào nên dùng?

Breadcrumb trả lời câu hỏi **“Trang này nằm ở đâu trong cấu trúc nội dung?”**. Một đường dẫn có thể là:

~~~text
Trang chủ
  └── Khóa học
      └── Phát triển web
          └── HTML cơ bản (trang hiện tại)
~~~

Với trang “HTML cơ bản” ở địa chỉ minh họa `/khoa-hoc/web/html/`, các cấp cha có thể là `/`, `/khoa-hoc/` và `/khoa-hoc/web/`. Người đọc chọn **Phát triển web** để quay về trang tập hợp của cấp trên, hoặc chọn **Trang chủ** để đi đến đầu hệ thống. Nội dung breadcrumb phải phản ánh **phân cấp thực sự**, không chỉ là các trang người dùng từng mở.

| Kiểu điều hướng | Câu hỏi nó trả lời | Ví dụ | Cơ chế thường dùng |
| --- | --- | --- | --- |
| Breadcrumb | Trang hiện tại thuộc những cấp nào? | Trang chủ → Khóa học → HTML | `nav` + `ol` + liên kết đến trang cha |
| Thanh điều hướng chính | Những khu vực lớn nào có thể truy cập? | Khóa học, Tài liệu, Giới thiệu | `nav` + tập liên kết |
| Mục lục trong trang | Trong trang dài này có những mục nào? | Tổng quan, Ví dụ, Thực hành | Liên kết `href="#id"` đến các tiêu đề trong trang |
| Phân trang kết quả | Đang xem trang kết quả thứ mấy? | 1, 2, 3, Trang tiếp | `nav` + liên kết trang kết quả |
| Lịch sử/Back | Trước đó người dùng vừa xem gì? | Quay lại trang vừa mở | Điều khiển của trình duyệt hoặc luồng ứng dụng |

**Không nên tạo breadcrumb chỉ để lấp đầy giao diện.** Một trang đơn lẻ không có nhiều cấp có thể không cần breadcrumb. Website có cấu trúc sâu, nhiều chuyên mục hay danh mục sản phẩm thường được lợi từ nó vì người đọc có thể trở về cấp cha mà không phải tìm lại thanh điều hướng chính.

Breadcrumb không phải một “đường đi bắt buộc” từ đầu đến cuối: người dùng có thể đi thẳng tới trang hiện tại bằng liên kết ngoài hoặc dấu trang mà chuỗi cấp cha vẫn giữ nguyên.

## 3. Cấu trúc HTML ngữ nghĩa cơ bản

### 3.1. Mẫu chuẩn có trang hiện tại là văn bản

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc/">Khóa học</a></li>
    <li><a href="/khoa-hoc/web/">Phát triển web</a></li>
    <li><span aria-current="page">HTML cơ bản</span></li>
  </ol>
</nav>
~~~

Mã trên là breadcrumb cho một website **giả định** có các đường dẫn nói trên. Khi triển khai, các địa chỉ trong `href` phải dẫn đến trang có thật. Không nên sao chép nguyên liên kết `/khoa-hoc/` vào website không có tuyến đó.

Phân tích các phần:

1. **`nav`** đánh dấu một vùng điều hướng (*navigation landmark*). Người dùng công nghệ hỗ trợ có thể tìm và chuyển đến vùng này.
2. **`aria-label="Đường dẫn phân cấp"`** đặt tên cho vùng. Điều này đặc biệt hữu ích khi trang còn có một `nav` khác cho menu chính.
3. **`ol`** thể hiện một trình tự có ý nghĩa: các cấp đi từ rộng đến hẹp. `ul` vẫn có thể diễn đạt một tập mục nhưng `ol` nhấn mạnh thứ tự phân cấp.
4. **`li`** phân tách từng cấp. Mỗi mục trực tiếp trong `ol` phải nằm trong một `li` hợp lệ.
5. **`a href`** ở các cấp trước cho phép tới trang cha bằng trình duyệt, bàn phím và các công nghệ hỗ trợ.
6. **`span aria-current="page"`** ghi rõ tên trang đang mở và thông báo trạng thái hiện tại, không tạo liên kết quay về chính nó.

Thứ tự HTML đã đủ để đọc hiểu ngay cả khi không có kiểu dáng. Dấu mũi tên hay dấu gạch chéo chỉ là dấu phân cách thị giác, không phải thành phần quyết định ý nghĩa breadcrumb.

### 3.2. Có bắt buộc trang hiện tại phải là span không?

Không. Nếu sản phẩm muốn mục hiện tại vẫn là liên kết thật, có thể viết:

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc/">Khóa học</a></li>
    <li>
      <a href="/khoa-hoc/web/html/" aria-current="page">
        HTML cơ bản
      </a>
    </li>
  </ol>
</nav>
~~~

Cả hai biến thể đều hợp lệ. **Dùng `span`** khi không cần tạo liên kết đến chính trang đang xem; **dùng `a`** khi trang hiện tại thật sự có URL đích hữu ích. Dù chọn dạng nào, chỉ nên có **một mục hiện tại trong một tập breadcrumb**.

Dùng `aria-current="page"` để thể hiện trạng thái của trang, không dựa riêng vào CSS:

~~~html
<!-- Chỉ thay đổi diện mạo, không công bố trạng thái cho công nghệ hỗ trợ -->
<span class="dang-xem">HTML cơ bản</span>

<!-- Có cả thông tin ngữ nghĩa lẫn khả năng tạo kiểu -->
<span class="dang-xem" aria-current="page">HTML cơ bản</span>
~~~

Tên lớp như `active`, `selected` hoặc `dang-xem` là tên tự đặt cho ứng dụng; chúng không tự mang ý nghĩa truy cập được.

### 3.3. Vì sao dùng aria-current="page"?

`aria-current` là thuộc tính ARIA thể hiện một phần tử là mục hiện tại **trong một tập hợp có liên quan**. Các giá trị gồm `page` (trang hiện hành), `step` (bước hiện hành), `location` (vị trí hiện hành), `date`, `time`, `true` và `false`. Với breadcrumb của website, `page` mô tả rõ nhất ý nghĩa.

~~~html
<li><span aria-current="page">HTML cơ bản</span></li>
~~~

Một vài quy tắc thực hành:

- `aria-current="page"` đánh dấu trang hiện tại trong breadcrumb; **không làm chữ tự đậm**, không tự thêm mũi tên và không điều hướng.
- `aria-current="false"` có nghĩa phần tử không phải mục hiện tại; thiếu `aria-current` cũng được xem là không có trạng thái hiện tại.
- `aria-selected="true"` phục vụ mô hình chọn mục trong một số widget như tab hoặc listbox; **không dùng nó để thay `aria-current` trong breadcrumb**.
- `aria-current="step"` thường phù hợp với các bước của quy trình, còn breadcrumb thường biểu thị trang. Hãy chọn giá trị theo bản chất của tập hợp.
- Một trang có thể có nhiều hệ điều hướng, mỗi nhóm có thể đánh dấu mục hiện tại theo ngữ cảnh của nó; trong **một breadcrumb** không nên đánh dấu hai cấp là “trang hiện tại”.

Không cần thêm `role="navigation"` lên `nav` hoặc `role="link"` lên `a`: HTML đã cung cấp các vai trò này.

## 4. Tên mục, liên kết và nguồn dữ liệu điều hướng

### 4.1. Tên phải diễn tả đúng cấp nội dung

Giả sử trang có tiêu đề chính `<h1>HTML cơ bản</h1>`. Mục cuối breadcrumb nên trùng hoặc gần nghĩa với tên trang:

~~~html
<li><span aria-current="page">HTML cơ bản</span></li>
~~~

Tránh các mục chỉ có nhãn mơ hồ như “Xem”, “Chi tiết”, “Tiếp theo”. Nếu một chuyên mục tên dài, có thể rút gọn **có chủ đích**, nhưng không làm mất ý nhận diện. Thuộc tính `title` trên liên kết không phải giải pháp thay thế cho tên liên kết rõ ràng vì không phải lúc nào nó cũng được trình bày hoặc đọc.

Breadcrumb nên được xây từ cấu trúc điều hướng của website:

| URL của trang | Breadcrumb hợp lý |
| --- | --- |
| `/` | Thường không cần breadcrumb. |
| `/khoa-hoc/` | Trang chủ → Khóa học |
| `/khoa-hoc/web/` | Trang chủ → Khóa học → Phát triển web |
| `/khoa-hoc/web/html/` | Trang chủ → Khóa học → Phát triển web → HTML cơ bản |

Các đường dẫn trong bảng là ví dụ thiết kế, không khẳng định đã tồn tại trên một máy chủ. Chỉ thêm cấp nếu cấp đó thực sự có ý nghĩa trong cấu trúc thông tin. Không suy breadcrumb chỉ bằng cách tách các đoạn URL rồi lấy nguyên tên thư mục: có thể có URL chứa mã kỹ thuật, danh mục ảo hoặc tên không phù hợp với người đọc.

### 4.2. Đích liên kết phải hoạt động thật

Với breadcrumb, liên kết đến cấp cha cần là **URL của trang cha**, không phải nút hoặc liên kết giả:

~~~html
<!-- Đúng khi /khoa-hoc/ thực sự là một trang -->
<a href="/khoa-hoc/">Khóa học</a>

<!-- Không nên: bấm vào thường chỉ quay về đầu tài liệu -->
<a href="#">Khóa học</a>

<!-- Không phải breadcrumb phân cấp, nếu đây là mục nằm trong cùng trang -->
<a href="#khoa-hoc">Khóa học</a>
~~~

Liên kết `#khoa-hoc` có thể hoàn toàn đúng cho **mục lục nội bộ** khi có phần tử `id="khoa-hoc"` trong trang; chỉ không nên nhầm nó với cấp trang cha của breadcrumb. Với liên kết đến trang chủ, `href="/"` hoạt động khi trang được phân phối ở gốc website tương ứng. Nếu chỉ mở tệp bằng `file://`, đường dẫn bắt đầu bằng `/` không đại diện cho website và có thể không mở đúng đích: hãy thử trên máy chủ có các tuyến đã thiết kế.

### 4.3. Không đưa trạng thái lọc, lịch sử và phân trang thành cấp cha giả

Một trang kết quả có bộ lọc “Bài HTML” không nhất thiết phải có breadcrumb “Trang chủ → Đã chọn lọc → Bài HTML”. Bộ lọc thường là **trạng thái trong trang kết quả**, không phải một cấp cha của hệ thống thông tin. Tương tự, “Trang 2” của danh sách kết quả phù hợp với **phân trang**, không phải một tầng thư mục giả.

Nếu một sản phẩm thực sự có cấu trúc URL và danh mục con riêng cho từng loại lọc, vẫn có thể tạo breadcrumb dựa trên cấu trúc đó; điều quan trọng là nội dung phải phản ánh mô hình điều hướng đã xác định, không phản ánh ngẫu nhiên thứ tự người dùng bấm nút.

## 5. Kiểu dáng và dấu phân cách không làm mất ngữ nghĩa

### 5.1. Dấu phân cách chỉ mang tính trang trí

Breadcrumb thường được hiển thị theo dạng:

~~~text
Trang chủ  ›  Khóa học  ›  Phát triển web  ›  HTML cơ bản
~~~

Không cần đặt ký tự “›” thành một mục danh sách riêng hoặc gắn nó vào tên liên kết. Có thể dùng CSS để vẽ mũi tên trang trí, ví dụ từ đường viền:

~~~css
.breadcrumb ol {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.breadcrumb li {
  display: inline-flex;
  align-items: center;
}

.breadcrumb li:not(:last-child)::after {
  content: "";
  display: inline-block;
  inline-size: 0.4em;
  block-size: 0.4em;
  border-top: 0.12em solid currentColor;
  border-right: 0.12em solid currentColor;
  transform: rotate(45deg);
  margin-inline: 0.7em;
}

.breadcrumb [aria-current="page"] {
  font-weight: 700;
}

.breadcrumb a:focus-visible {
  outline: 2px solid currentColor;
  outline-offset: 3px;
}
~~~

CSS chỉ giúp các mục nằm trên một hoặc nhiều dòng và vẽ dấu phân cách bằng viền. Do `content: ""` không tạo chữ “/” hay “›” mới, không cần giấu một ký tự phân cách khỏi cây trợ năng. Nếu quyết định đặt ký tự phân cách vào **HTML**, nên đánh dấu riêng như `<span aria-hidden="true">›</span>` và đặt ngoài nội dung tên liên kết; đừng khiến trình đọc màn hình phải đọc dấu phân cách ở mọi cấp.

Một số tổ hợp trình duyệt và trình đọc màn hình có thể xử lý danh sách khác đi khi CSS dùng `list-style: none`, đặc biệt trong vài môi trường Safari/VoiceOver. Khi yêu cầu sản phẩm cần thông báo rõ ngữ nghĩa danh sách, hãy kiểm thử cụ thể; có thể bổ sung `role="list"` cho `ol` nếu môi trường mục tiêu gặp vấn đề. Vai trò này thường dư thừa vì `ol` đã là danh sách.

### 5.2. Đừng làm mất khả năng sử dụng khi màn hình hẹp

Khi breadcrumb dài, hãy cho phép xuống dòng (`flex-wrap: wrap`), rút ngắn tên chỉ khi nó vẫn nhận diện được hoặc xem xét các phương án trình bày phù hợp. Tránh mặc định ẩn toàn bộ các cấp cha trên màn hình nhỏ; chúng là đường điều hướng hữu ích. Nếu thiết kế buộc phải thu gọn, phần nội dung không hiển thị phải có cách truy cập rõ ràng bằng bàn phím và trình đọc màn hình.

Không dùng màu làm tín hiệu duy nhất của mục hiện tại. Trạng thái `aria-current="page"` vẫn cần có, đồng thời kiểu chữ hoặc khoảng cách nên giúp người dùng thị giác nhận ra cấp cuối. Duy trì độ tương phản và dấu focus đủ rõ khi CSS hoạt động.

### 5.3. Nếu CSS hoặc JavaScript tải lỗi

Trong mã HTML có sẵn `nav`, `ol`, `li` và `a`, trình duyệt vẫn trình bày danh sách mặc định nếu CSS không tải. Người đọc vẫn biết thứ tự các cấp và chọn liên kết về trang cha. Không nên dựng toàn bộ breadcrumb bằng JavaScript rồi để vùng điều hướng rỗng trước khi script chạy nếu mục tiêu là trang có khả năng sử dụng cơ bản khi mạng chậm hoặc JavaScript bị tắt.

## 6. Mẫu hoàn chỉnh: breadcrumb cho một trang bài học

Giả sử website phục vụ các tuyến `/`, `/khoa-hoc/`, `/khoa-hoc/web/` và `/khoa-hoc/web/html/`. Mẫu sau là nội dung HTML cho tuyến cuối cùng, có hai vùng `nav`: điều hướng chính và breadcrumb. Các đoạn mô tả, tên danh mục và URL là **dữ liệu minh họa**; trên website thật phải tạo trang tương ứng cho từng URL.

Lưu làm tệp HTML UTF-8, hoặc dùng làm mẫu phản hồi của tuyến `/khoa-hoc/web/html/`:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Bài học HTML cơ bản thuộc chuyên mục Phát triển web."
    >
    <title>HTML cơ bản - Khóa học</title>
    <style>
      body {
        max-width: 64rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      .breadcrumb ol {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.25rem;
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .breadcrumb li {
        display: inline-flex;
        align-items: center;
      }

      .breadcrumb li:not(:last-child)::after {
        content: "";
        display: inline-block;
        inline-size: 0.4em;
        block-size: 0.4em;
        border-top: 0.12em solid currentColor;
        border-right: 0.12em solid currentColor;
        transform: rotate(45deg);
        margin-inline: 0.7em;
      }

      .breadcrumb [aria-current="page"] {
        font-weight: 700;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng</a>

    <header>
      <p><strong>Thư viện khóa học</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/khoa-hoc/">Khóa học</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <nav class="breadcrumb" aria-label="Đường dẫn phân cấp">
        <ol>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/khoa-hoc/">Khóa học</a></li>
          <li><a href="/khoa-hoc/web/">Phát triển web</a></li>
          <li><span aria-current="page">HTML cơ bản</span></li>
        </ol>
      </nav>

      <h1>HTML cơ bản</h1>
      <p>
        Bài học này giới thiệu cấu trúc tài liệu và cách dùng
        các phần tử HTML có ý nghĩa.
      </p>

      <section id="noi-dung">
        <h2>Nội dung bài học</h2>
        <p>
          HTML mô tả tiêu đề, đoạn văn, danh sách, liên kết
          và các vùng nội dung để trình duyệt xây dựng DOM.
        </p>
      </section>

      <section id="thuc-hanh">
        <h2>Thực hành</h2>
        <p>Viết một trang có tiêu đề và liên kết đến mục thực hành.</p>
        <p><a href="#noi-dung">Quay đến mục nội dung bài học</a></p>
      </section>
    </main>

    <footer>
      <p>Ví dụ học tập về điều hướng trong HTML.</p>
    </footer>
  </body>
</html>
~~~

### Phân tích các quyết định

| Thành phần | Lý do |
| --- | --- |
| `<html lang="vi">` | Khai báo ngôn ngữ chính của trang để hỗ trợ đọc và xử lý tiếng Việt. |
| `<title>` và `<h1>` | Đặt tên tab và tên nội dung trang, cùng chỉ đến “HTML cơ bản”. |
| `<nav aria-label="Điều hướng chính">` | Là nhóm liên kết chung đến các khu vực lớn. |
| `<nav aria-label="Đường dẫn phân cấp">` | Là landmark riêng để người dùng tìm breadcrumb. |
| `<ol>` và `<li>` | Giữ thứ tự các cấp từ trang chủ tới trang hiện tại. |
| Các liên kết `href="/..."` | Mở trang cấp cha khi server có tuyến thực. |
| `<span aria-current="page">HTML cơ bản</span>` | Cho biết trang đang mở mà không tạo liên kết tự trỏ. |
| `<main id="noi-dung-chinh" tabindex="-1">` | Làm đích cho liên kết bỏ qua điều hướng; `tabindex="-1"` hỗ trợ nhận focus bằng chương trình/điều hướng mảnh trong các trường hợp thích hợp nhưng không đưa `main` thành điểm Tab thường xuyên. |
| `<a href="#noi-dung">` | Liên kết **mục lục trong trang**, minh họa cơ chế khác breadcrumb. |

**Kiểm tra với tệp cục bộ:** nếu bạn mở bằng `file://`, nội dung trang, liên kết `#noi-dung` và liên kết bỏ qua điều hướng vẫn dùng được, nhưng các `href="/"` và `href="/khoa-hoc/"` **không tự trỏ đến trang trong website minh họa**. Muốn kiểm tra toàn bộ breadcrumb, hãy triển khai các tuyến đó trên một máy chủ cục bộ hoặc dùng URL thật của hệ thống đang học. Không biến liên kết cấp cha thành `href="#"` để khiến demo “có vẻ hoạt động”.

**Kiểm tra khi CSS tắt:** nội dung breadcrumb vẫn là một danh sách có thứ tự, các trang cha vẫn là liên kết và mục hiện tại vẫn mang `aria-current="page"`. Không có JavaScript trong mẫu nên nội dung chính không cần đợi script để hiển thị.

## 7. Breadcrumb trong website nhiều trang hoặc ứng dụng điều hướng động

### 7.1. Tạo từ dữ liệu phân cấp

Thay vì phân tích chuỗi URL một cách máy móc, ứng dụng nên có mô hình dữ liệu mô tả **tên hiển thị và URL của từng cấp**:

~~~js
const duongDan = [
  { ten: "Trang chủ", url: "/" },
  { ten: "Khóa học", url: "/khoa-hoc/" },
  { ten: "Phát triển web", url: "/khoa-hoc/web/" },
  { ten: "HTML cơ bản", url: "/khoa-hoc/web/html/", hienTai: true }
];
~~~

Đây là dữ liệu JavaScript minh họa, không bắt buộc phải dùng JavaScript để xuất bản breadcrumb. Với website nhiều trang, server hoặc bộ tạo trang tĩnh có thể dùng dữ liệu này để xuất trực tiếp `nav/ol/li` trong HTML. Cách đó giúp người dùng có điều hướng trước khi script tải.

Nếu cần dựng danh sách qua DOM, gán tên bằng `textContent` thay vì chèn trực tiếp chuỗi chưa tin cậy qua `innerHTML`. Tuy nhiên, nếu một trang chỉ có điều hướng do script tạo, hãy có phương án dự phòng khi script không chạy.

### 7.2. Khi đổi trang trong ứng dụng SPA

Với ứng dụng thay đổi nội dung mà không tải lại toàn bộ HTML, breadcrumb **không tự cập nhật** chỉ vì URL hoặc nội dung chính đổi. Khi điều hướng, ứng dụng cần cập nhật đồng bộ:

1. Danh sách cấp cha và liên kết của tuyến mới; bỏ các cấp không còn liên quan.
2. Mục được gắn `aria-current="page"`, bảo đảm mỗi breadcrumb chỉ có một mục hiện tại.
3. Tiêu đề chính `h1` và `document.title` tương ứng với trang mới.
4. Vị trí focus hoặc thông báo điều hướng phù hợp với người dùng bàn phím và công nghệ hỗ trợ, theo thiết kế trải nghiệm của ứng dụng.
5. Lịch sử và hành vi Back/Forward sao cho breadcrumb luôn mô tả **tuyến hiện tại**, không phải tuyến vừa ghé trước đó.

Cập nhật một lớp `.active` bằng CSS nhưng quên `aria-current` chỉ giải quyết một phần. Cũng không nên gắn `aria-current="page"` cho nhiều mục cũ sau các lần chuyển trang.

### 7.3. Dữ liệu có nhiều đường phân loại

Một trang có thể nằm trong nhiều chuyên mục; ví dụ một bài về HTML được liệt kê cả dưới “Phát triển web” và “Tài liệu tham khảo”. Trong trường hợp đó, website cần quy tắc biên tập **chọn một đường phân cấp nhất quán** cho breadcrumb của trang, thay vì nối cả hai cây vào một danh sách khó hiểu. Có thể cung cấp các liên kết “Danh mục liên quan” ở khu vực khác nếu người đọc cần khám phá thêm.

Đừng gọi đường đi mà người dùng vừa bấm qua là breadcrumb nếu nó không phù hợp với vị trí của trang trong cấu trúc nội dung. Lịch sử truy cập nên do nút Back hoặc điều hướng lịch sử xử lý.

## 8. Khả năng tiếp cận: các tình huống cần kiểm tra

### 8.1. Nhiều landmark navigation trên cùng trang

Một trang thường có menu chính, breadcrumb và phân trang. Cả ba đều có thể dùng `nav`, nhưng nên có nhãn phân biệt:

~~~html
<nav aria-label="Điều hướng chính">
  <!-- Các liên kết tới khu vực lớn -->
</nav>

<nav aria-label="Đường dẫn phân cấp">
  <!-- Các cấp trang cha và trang hiện tại -->
</nav>

<nav aria-label="Phân trang kết quả">
  <!-- Các trang của danh sách kết quả -->
</nav>
~~~

Ba chú thích chỉ đại diện cho phần nội dung cần điền vào. Trong trang thật, mỗi vùng `nav` phải chứa các liên kết hoặc điều hướng có ích. Nhãn không nên chỉ là “Menu” lặp lại ở tất cả các nơi.

### 8.2. Focus và nhãn liên kết

Khi nhấn Tab, người dùng thường đến **các liên kết** của breadcrumb; mục hiện tại dạng `span` không nhận focus vì nó không phải điều khiển. Đây là hành vi hợp lý: nó là thông tin vị trí, không phải hành động.

Tên liên kết như “Khóa học” hay “Phát triển web” phải dễ hiểu khi được đọc độc lập. Đừng dùng liên kết chỉ chứa một biểu tượng mà không có tên truy cập được. Nếu thêm biểu tượng ngôi nhà cho “Trang chủ”, vẫn cần nhãn văn bản hoặc tên tương đương rõ nghĩa.

Nếu dùng CSS đặt `outline: none` mà không có dấu focus thay thế, người dùng bàn phím sẽ khó biết đang đứng ở liên kết nào. Giữ hoặc tự tạo dấu focus đủ rõ.

### 8.3. Cách ghi dấu phân cách

Nếu dùng CSS để vẽ mũi tên bằng viền và không thêm ký tự văn bản, dấu phân cách thường chỉ tác động thị giác. Nếu dùng ký tự thật:

~~~html
<li>
  <a href="/khoa-hoc/">Khóa học</a>
  <span aria-hidden="true">›</span>
</li>
~~~

Ký tự phân cách trên chỉ có tính trang trí; `aria-hidden="true"` ngăn nó xuất hiện trong cây trợ năng. Nhưng không đặt `aria-hidden="true"` lên chính liên kết hoặc vùng breadcrumb, vì người dùng công nghệ hỗ trợ sẽ mất nội dung điều hướng. Không đặt dấu phân cách sau mục cuối.

### 8.4. Tên hiện tại và cách người đọc tìm trang

Breadcrumb bổ sung cho hệ thống tiêu đề, không thay `h1`. Trang ví dụ có thể có nhãn hiện tại “HTML cơ bản” trong breadcrumb, đồng thời có `<h1>HTML cơ bản</h1>` trong nội dung chính. Sự lặp này là có chủ đích: một chỗ chỉ **vị trí điều hướng**, chỗ kia là **tiêu đề tài liệu**.

Nếu đổi tên trang, cập nhật cả mục cuối, `h1`, `title` và liên kết của các trang khác khi cần. Nếu các tên mâu thuẫn, người dùng không biết mình đã đến đúng trang hay chưa.

## 9. Lỗi thường gặp và cách sửa

| Tình huống sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Breadcrumb chỉ là chuỗi chữ nối bằng dấu `>` trong một `div`. | Thiếu landmark và quan hệ danh sách. | Dùng `nav` có tên, `ol` và `li`; phân cách bằng CSS. |
| Không phân biệt hai `nav` của menu chính và breadcrumb. | Người dùng công nghệ hỗ trợ khó tìm đúng vùng. | Đặt các nhãn như “Điều hướng chính” và “Đường dẫn phân cấp”. |
| Dùng `aria-selected="true"` trên mục cuối. | Mô tả sai mô hình chọn mục của widget. | Dùng `aria-current="page"` cho breadcrumb. |
| Chỉ tô đậm mục cuối bằng `class="active"`. | Trạng thái hiện tại thiếu tín hiệu ngữ nghĩa. | Giữ CSS nếu muốn và bổ sung `aria-current="page"`. |
| Đánh dấu mọi `li` là trang hiện tại. | Không xác định được trang nào đang được xem. | Chỉ đánh dấu một mục trong một breadcrumb. |
| Dùng `href="#"` hoặc URL không tồn tại cho cấp cha. | Người dùng không điều hướng đúng nơi. | Dùng URL thật của từng cấp; chưa có trang thì cân nhắc bỏ mục/điều chỉnh mô hình phân cấp. |
| Liên kết “Trang chủ” trỏ đến một phần tử cuối trang. | Nhãn và đích không khớp. | Dẫn tới trang chủ thật hoặc đặt tên đích đúng chức năng. |
| Dùng đường đi vừa truy cập thay cho phân cấp. | Breadcrumb thay đổi khó đoán theo lịch sử cá nhân. | Xây từ cây nội dung và tuyến trang hiện tại. |
| Chèn các mục kết quả tìm kiếm hoặc bộ lọc như cấp cha giả. | Người đọc hiểu nhầm cấu trúc website. | Để bộ lọc/phân trang trong điều khiển riêng. |
| Dấu phân cách thành liên kết hoặc được đọc liên tục như nội dung. | Tăng nhiễu khi đọc bằng công nghệ hỗ trợ. | Vẽ bằng CSS hoặc dùng phần tử trang trí `aria-hidden="true"`. |
| Ẩn hoàn toàn breadcrumb trên màn hình hẹp. | Người dùng mất đường trở về cấp cha. | Ưu tiên xuống dòng/thiết kế thu gọn truy cập được. |
| Dựng toàn bộ breadcrumb sau khi tải JS, không có HTML dự phòng. | Điều hướng biến mất khi script lỗi hoặc tải chậm. | Xuất HTML từ server/trang tĩnh khi có thể, dùng JS để bổ sung. |
| SPA đổi URL nhưng giữ `aria-current` cũ. | Breadcrumb đưa sai thông tin về trang đang xem. | Cập nhật toàn bộ các cấp và trạng thái khi điều hướng. |

## 10. Bài tập thực hành

### Bài A — Chọn cấu trúc đúng

Bạn đang ở trang “Cấu trúc tài liệu” có tuyến minh họa `/khoa-hoc/web/html/cau-truc/`. Cây nội dung là:

~~~text
Trang chủ (/)
  └── Khóa học (/khoa-hoc/)
      └── Phát triển web (/khoa-hoc/web/)
          └── HTML (/khoa-hoc/web/html/)
              └── Cấu trúc tài liệu (trang hiện tại)
~~~

Hãy viết breadcrumb có `nav`, `ol`, đủ các `li` và liên kết cho bốn cấp cha. Mục cuối là văn bản có `aria-current="page"`. Đặt tên vùng điều hướng để phân biệt nó với menu chính.

### Bài B — Sửa một breadcrumb nhiều lỗi

Đoạn sau có một số lỗi ngữ nghĩa và điều hướng:

~~~html
<div class="duong-dan">
  <a href="#">Trang chủ</a> /
  <a href="/khoa-hoc/">Khóa học</a> /
  <span class="active" aria-selected="true">HTML</span>
</div>
~~~

Giả sử website thật sự có ba trang `/`, `/khoa-hoc/` và `/khoa-hoc/html/`; hiện bạn đang ở trang thứ ba. Hãy sửa để có landmark, danh sách có thứ tự, liên kết đúng trang cha, và thông tin mục hiện tại được công nghệ hỗ trợ nhận biết. Có thể dùng CSS cho dấu phân cách, nhưng bài tập trước hết yêu cầu HTML đúng.

### Bài C — Kiểm tra trải nghiệm

Dùng mẫu HTML ở mục 6 và thực hiện:

1. Trên môi trường có các tuyến thật, bấm “Phát triển web” trong breadcrumb và kiểm tra URL đích. Nếu chỉ mở tệp local, mô tả vì sao liên kết gốc không có đích website tương ứng.
2. Nhấn Tab để duyệt từng liên kết. Kiểm tra mục cuối dạng `span` không tạo điểm Tab không cần thiết.
3. Tắt CSS hoặc không tải phần `style`; xác nhận breadcrumb vẫn là danh sách đọc được, có đúng thứ tự.
4. Dùng Developer Tools → Elements tìm `nav[aria-label="Đường dẫn phân cấp"]`, `ol`, `li` và phần tử có `aria-current="page"`.
5. Thử đổi tên trang thành “HTML nâng cao” trong `h1`, rồi tìm những nơi phải sửa tương ứng để breadcrumb không mâu thuẫn.
6. Đề xuất cách xử lý khi website chỉ có “Trang chủ → Khóa học”, tức trang không có nhiều tầng như ví dụ.

### Gợi ý tự đối chiếu

**Bài A — Mẫu đáp án:**

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc/">Khóa học</a></li>
    <li><a href="/khoa-hoc/web/">Phát triển web</a></li>
    <li><a href="/khoa-hoc/web/html/">HTML</a></li>
    <li><span aria-current="page">Cấu trúc tài liệu</span></li>
  </ol>
</nav>
~~~

**Bài B — Mẫu đáp án:**

~~~html
<nav class="duong-dan" aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc/">Khóa học</a></li>
    <li><span aria-current="page">HTML</span></li>
  </ol>
</nav>
~~~

Đáp án bỏ `href="#"` và `aria-selected`, thay bằng đích thật và `aria-current="page"`. Mục HTML cuối có thể là liên kết tới `/khoa-hoc/html/` nếu sản phẩm có lý do giữ nó bấm được; khi đó vẫn đặt `aria-current="page"` trên `a`.

**Bài C — Những điều cần nhận ra:** thứ tự trang cha có ý nghĩa và khác với các mục trong tài liệu; tệp local không đại diện cho router của website; các liên kết vẫn focus được khi không tải CSS; mục cuối là thông tin vị trí và không cần focus; việc đổi tên cần nhất quán giữa `title`, `h1` và mục breadcrumb hiện tại. Website rất nông có thể chỉ hiển thị hai cấp hoặc bỏ breadcrumb khi nó không đem lại giá trị điều hướng đáng kể.

## 11. Danh sách tự kiểm tra trước khi xuất bản

- [ ] Breadcrumb phản ánh **phân cấp trang**, không phải lịch sử, phân trang hay mục lục nội bộ.
- [ ] Nó nằm trong `nav` có tên dễ phân biệt với các vùng điều hướng khác.
- [ ] Các cấp được viết bằng `ol` và các `li` theo thứ tự từ cấp cha đến trang hiện tại.
- [ ] Những mục cha có `a href` dẫn đến URL thật, không có `href="#"` dùng tạm.
- [ ] Mục hiện tại có tên dễ hiểu và `aria-current="page"`; trong một breadcrumb không đánh dấu hai mục hiện tại.
- [ ] Tôi chọn rõ mục hiện tại là `span` hay `a` theo hành vi muốn cung cấp.
- [ ] Dấu phân cách chỉ trang trí; tên liên kết và trạng thái hiện tại không dựa vào màu sắc hay biểu tượng duy nhất.
- [ ] Người dùng bàn phím thấy focus rõ và có thể đến từng liên kết bằng Tab/Enter.
- [ ] Thứ tự và thông tin vẫn đọc được khi CSS hoặc JavaScript bị tắt.
- [ ] Nếu URL, tên trang hoặc tuyến ứng dụng thay đổi, dữ liệu breadcrumb, `h1` và `title` được cập nhật nhất quán.

**Ghi nhớ:** breadcrumb dùng `nav` để biểu thị **vùng điều hướng**, `ol/li` để diễn đạt **thứ tự phân cấp**, `a` để mở **các cấp cha**, và `aria-current="page"` để đánh dấu **trang đang xem**. Khi các dữ kiện này đã đúng trong HTML, CSS chỉ cần giúp người đọc quan sát rõ hơn và JavaScript chỉ cần cập nhật chúng khi đường dẫn thực sự thay đổi.
