# Phần tử a, thuộc tính href và nội dung liên kết có ý nghĩa

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích vì sao `<a>` là phần tử liên kết và `href` xác định nơi người dùng có thể đi tới.
2. Viết liên kết đến trang cùng website, trang bên ngoài, một vị trí trong tài liệu và các đích có giao thức phù hợp.
3. Phân biệt URL tuyệt đối, đường dẫn tương đối, đường dẫn bắt đầu từ gốc website và định danh đoạn `#fragment`.
4. Đặt **nội dung liên kết có ý nghĩa** để người dùng hiểu đích và mục đích kể cả khi đọc riêng danh sách liên kết.
5. Dùng liên kết đúng ngữ nghĩa, hỗ trợ bàn phím và công nghệ hỗ trợ; nhận ra khi nào phải dùng `<button>`.
6. Kiểm tra địa chỉ đích, DOM, đường dẫn bị lỗi và hành vi tải trang bằng trình duyệt cùng DevTools.

Đây là bài trong chương **Liên kết và URL** của module **WEB_HTML**. Việc tổ chức nội dung bằng HTML đúng ngữ nghĩa giúp trang dễ tiếp cận và có thể tiếp tục hoạt động khi JavaScript hoặc một số tài nguyên tải chậm. Một liên kết `<a href="…">` được viết đúng cho phép trình duyệt thực hiện việc điều hướng mà không cần mã xử lý nhấp chuột riêng.

## 1. Một liên kết HTML gồm những gì?

Liên kết đưa người dùng đến **một tài nguyên hoặc một vị trí**: trang bài viết, tài liệu, mục trong trang, địa chỉ email hay đích được định nghĩa bởi một lược đồ URL.

Ví dụ:

~~~html
<a href="bai-hoc.html">Đọc bài học về HTML</a>
~~~

| Thành phần | Ý nghĩa |
| --- | --- |
| `<a>` | Mở phần tử liên kết (anchor). |
| `href="bai-hoc.html"` | Thuộc tính xác định địa chỉ đích. |
| `Đọc bài học về HTML` | **Nội dung liên kết**: người dùng nhìn, nghe hoặc nhận biết để quyết định có mở hay không. |
| `</a>` | Đóng phần tử. |

Khi `<a>` có `href` hợp lệ, trình duyệt thường biểu diễn nó như một **hyperlink**: người dùng có thể nhấp chuột, nhận tiêu điểm bằng phím **Tab**, kích hoạt bằng **Enter**, sao chép địa chỉ đích hoặc mở trong tab mới qua tính năng của trình duyệt.

Nếu bỏ `href`:

~~~html
<a>Tài liệu đang chuẩn bị</a>
~~~

phần tử `<a>` trở thành **vùng giữ chỗ** cho một liên kết có thể có trong tương lai, không phải liên kết điều hướng đang hoạt động. Trình duyệt không tự cung cấp các hành vi của hyperlink cho trường hợp này. Nếu nội dung chỉ là chữ, hãy cân nhắc dùng phần tử văn bản thông thường:

~~~html
<span>Tài liệu đang chuẩn bị</span>
~~~

Không nên giả lập điều hướng bằng việc gắn `onclick` vào `<span>` hoặc `<div>` khi một liên kết `<a href>` đã có thể giải quyết đúng nhu cầu.

### Phân biệt với tiêu đề và phần tử chứa

Một liên kết có thể nằm trong một tiêu đề:

~~~html
<h2><a href="cau-truc-html.html">Cấu trúc tài liệu HTML</a></h2>
~~~

`<h2>` cho biết cấp tiêu đề trong cấu trúc trang; `<a>` cung cấp thao tác **đi tới bài học**. Một phần tử có thể tham gia vào cả nội dung và khả năng điều hướng khi được kết hợp đúng ngữ nghĩa.

## 2. Viết `href` và hiểu cách trình duyệt xác định URL đích

URL (Uniform Resource Locator) cho biết vị trí một tài nguyên và cách truy cập nó. Giá trị `href` có thể là URL đầy đủ hoặc một tham chiếu tương đối được giải quyết dựa trên URL cơ sở của tài liệu.

Giả sử bạn đang xem trang:

~~~text
https://hoc-web.example/khoa-hoc/html/gioi-thieu.html
~~~

Các giá trị bên dưới minh họa cách trình duyệt xác định địa chỉ:

| `href` | Địa chỉ đích sau khi giải quyết | Khi nào dùng? |
| --- | --- | --- |
| `https://example.com/tai-lieu` | `https://example.com/tai-lieu` | URL tuyệt đối có giao thức và tên miền. |
| `bai-1.html` | `https://hoc-web.example/khoa-hoc/html/bai-1.html` | Tệp hoặc trang cùng thư mục. |
| `./bai-1.html` | `https://hoc-web.example/khoa-hoc/html/bai-1.html` | Cách viết tường minh rằng đi từ thư mục hiện tại. |
| `../css/co-ban.html` | `https://hoc-web.example/khoa-hoc/css/co-ban.html` | Đi lên một thư mục rồi vào `css`. |
| `/lien-he` | `https://hoc-web.example/lien-he` | Đường dẫn bắt đầu từ **gốc của origin**, thường gọi là root-relative. |
| `#muc-tieu` | `https://hoc-web.example/khoa-hoc/html/gioi-thieu.html#muc-tieu` | Đi đến phần tử có `id="muc-tieu"` trong tài liệu hiện tại. |
| `?che-do=ngan` | `https://hoc-web.example/khoa-hoc/html/gioi-thieu.html?che-do=ngan` | Cùng đường dẫn, có chuỗi truy vấn được chỉ định. |

Các tên miền `hoc-web.example` và `example.com` trong bảng chỉ dùng để **minh họa**, không khẳng định có website bài học tồn tại ở các địa chỉ đó.

### Đường dẫn tương đối phụ thuộc URL cơ sở

Từ trang:

~~~text
https://hoc-web.example/khoa-hoc/html/
~~~

giá trị `href="bai-1.html"` sẽ đưa đến:

~~~text
https://hoc-web.example/khoa-hoc/html/bai-1.html
~~~

Nhưng từ:

~~~text
https://hoc-web.example/khoa-hoc/
~~~

cùng `href="bai-1.html"` lại đưa tới:

~~~text
https://hoc-web.example/khoa-hoc/bai-1.html
~~~

**Điều cần nhớ:** Không thể xác định đích của một đường dẫn tương đối chỉ bằng cách nhìn vào `href`; phải biết URL cơ sở. Thông thường đó là URL của tài liệu, nhưng phần tử `<base href="…">` trong `<head>` có thể thay đổi cách giải quyết nhiều liên kết tương đối. Chỉ thêm `<base>` khi hiểu rõ tác động tới các đường dẫn và liên kết `#fragment`.

### Khác biệt giữa `/bai-hoc` và `bai-hoc`

- `href="/bai-hoc"`: bắt đầu từ gốc origin của website, **không** bắt đầu từ thư mục hiện tại.
- `href="bai-hoc"`: tìm theo vị trí tương đối so với URL cơ sở.
- `href="../bai-hoc"`: đi lên một cấp thư mục tương đối.

Khi bạn mở file HTML trực tiếp bằng `file://`, đường dẫn bắt đầu bằng `/` được hiểu theo ngữ cảnh URL tệp và có thể trỏ đến vị trí ngoài thư mục thực hành. Với ví dụ tệp cục bộ, nên ưu tiên đường dẫn tương đối như `./bai-hoc.html`.

## 3. Liên kết đến một vị trí trong chính trang

Bạn có thể tạo mục lục hoạt động ngay cả khi JavaScript chưa tải:

~~~html
<nav aria-label="Mục lục bài học">
  <ul>
    <li><a href="#muc-tieu">Đi tới mục tiêu</a></li>
    <li><a href="#thuc-hanh">Đi tới phần thực hành</a></li>
  </ul>
</nav>

<main>
  <h1>Học về liên kết HTML</h1>

  <section aria-labelledby="muc-tieu">
    <h2 id="muc-tieu">Mục tiêu</h2>
    <p>Hiểu cách liên kết tới một tài nguyên.</p>
  </section>

  <section aria-labelledby="thuc-hanh">
    <h2 id="thuc-hanh">Thực hành</h2>
    <p>Viết một liên kết đến trang khác.</p>
  </section>
</main>
~~~

Giá trị sau dấu `#` trong `href` phải khớp với `id` của phần tử đích. Chẳng hạn, `href="#thuc-hanh"` tìm `id="thuc-hanh"`. Mỗi `id` phải **duy nhất trong tài liệu**. Nếu trang rất ngắn, người dùng có thể chưa thấy nội dung cuộn đáng kể, nhưng URL vẫn có thể xuất hiện phần fragment tương ứng.

Bạn cũng có thể liên kết đến một phần của **trang khác**:

~~~html
<a href="bai-hoc.html#vi-du">Xem ví dụ trong bài học</a>
~~~

Đích này chỉ hoạt động đúng nếu `bai-hoc.html` tồn tại và có phần tử `id="vi-du"` tương ứng.

### Vì sao `href="#"` thường không phù hợp cho nút?

~~~html
<!-- Không phù hợp khi chỉ muốn mở một bảng điều khiển -->
<a href="#">Mở bộ lọc</a>
~~~

`#` là một tham chiếu fragment, thường dẫn tới đầu tài liệu; nó không mang ý nghĩa “thực hiện hành động”. Nếu mục tiêu là **mở bộ lọc ngay trên trang**, hãy dùng nút:

~~~html
<button type="button" id="open-filter">Mở bộ lọc</button>
~~~

Sau đó gắn xử lý hành động cho nút khi chức năng đã được triển khai. Một nút chưa được gắn hành vi mới chỉ là phần giao diện; không nên mô tả nó như một chức năng đã hoàn thiện.

## 4. Nội dung liên kết có ý nghĩa là gì?

Nội dung liên kết cần cho biết **đích đến hoặc mục đích** của hành động điều hướng. Nhiều người đọc lướt theo liên kết; một số công cụ hỗ trợ có chức năng liệt kê riêng các liên kết trên trang.

So sánh:

| Nội dung liên kết khó hiểu | Nội dung rõ ràng hơn | Vì sao? |
| --- | --- | --- |
| `Nhấn vào đây` | `Đọc hướng dẫn tạo biểu mẫu HTML` | Biết đích mà không phải đọc hết câu xung quanh. |
| `Xem thêm` lặp trong nhiều thẻ bài viết | `Xem chi tiết khóa học HTML cơ bản` | Phân biệt các đích. |
| `Tải` | `Tải tài liệu HTML cơ bản (PDF)` | Nêu nội dung và loại tài liệu. |
| `Link` | `Mở danh sách bài học CSS` | Có mục đích rõ ràng. |
| `Trang này` | `Xem lịch học tháng 6` | Diễn đạt đúng thông tin người dùng cần. |

Ví dụ nên sửa:

~~~html
<p>
  Chúng tôi có một tài liệu mới. <a href="huong-dan.html">Xem thêm</a>.
</p>
~~~

Phiên bản rõ hơn:

~~~html
<p>
  Bạn có thể
  <a href="huong-dan.html">đọc hướng dẫn tạo biểu mẫu HTML</a>
  trước khi thực hành.
</p>
~~~

Không nhất thiết **mọi** liên kết phải độc lập hoàn toàn với ngữ cảnh; trong một số trường hợp ngữ cảnh ngay cạnh liên kết giúp xác định mục đích. Tuy nhiên, việc viết **tên liên kết đủ cụ thể** thường dễ hiểu, dễ kiểm thử và dễ bảo trì hơn.

### Tránh quá dài và nhồi từ khóa

Một liên kết chứa cả một đoạn văn quảng cáo dài có thể trở nên khó hiểu. Nội dung liên kết nên **ngắn gọn nhưng đủ thông tin**:

~~~html
<a href="html/co-ban.html">Khóa học HTML cơ bản</a>
~~~

Nếu trên trang có nhiều liên kết đến cùng đích, không cần cố viết nhiều tên khác nhau chỉ để tạo khác biệt; điều quan trọng là mỗi tên phải diễn đạt chính xác mục đích.

### Liên kết hình ảnh cần tên truy cập

Nếu một liên kết chỉ chứa hình ảnh, thuộc tính `alt` của ảnh có thể giúp cung cấp tên liên kết:

~~~html
<a href="/trang-chu">
  <img src="logo.svg" alt="Về trang chủ Thư viện học Web">
</a>
~~~

Nếu ảnh không tải, văn bản thay thế vẫn có thể mô tả mục đích. Với ảnh chỉ mang tính trang trí **bên cạnh văn bản liên kết đã đủ rõ**, dùng `alt=""` để tránh đọc lặp:

~~~html
<a href="bai-hoc.html">
  <img src="book.svg" alt="">
  Đọc bài học HTML
</a>
~~~

Không dùng `alt="hình ảnh"` cho mọi ảnh liên kết: tên đó không giúp người dùng biết đích. Nếu dùng biểu tượng SVG làm nội dung duy nhất của liên kết, hãy cung cấp tên truy cập thích hợp và kiểm tra thực tế với công nghệ hỗ trợ.

### Tránh liên kết trống

~~~html
<!-- Sai: không có nội dung nhận biết được -->
<a href="/lien-he"></a>
~~~

Người dùng có thể không biết liên kết làm gì; vùng nhấp cũng có thể không tồn tại như mong đợi. Hãy cung cấp chữ hoặc tên truy cập phù hợp. Ưu tiên văn bản hiển thị nếu điều đó phù hợp với thiết kế.

## 5. Chọn `<a>` hay `<button>`?

Đây là một quyết định về **ngữ nghĩa và hành vi**, không phải lựa chọn kích thước hay màu chữ:

| Người dùng muốn… | Nên dùng | Ví dụ |
| --- | --- | --- |
| Đi đến tài liệu hoặc URL khác | `<a href="…">` | Đọc bài, xem chi tiết, về trang chủ |
| Đi đến một phần trong cùng trang | `<a href="#id">` | Mục lục |
| Mở/đóng hộp thoại, bật bộ lọc, đổi trạng thái | `<button type="button">` | Mở menu, lưu yêu thích |
| Gửi biểu mẫu | `<button type="submit">` | Gửi đăng ký |

Ví dụ:

~~~html
<a href="/tai-lieu">Xem danh sách tài liệu</a>
<button type="button" id="toggle-menu">Mở menu</button>
~~~

Một liên kết có `href` thường được kích hoạt bằng **Enter**; nút HTML thường được kích hoạt bằng **Enter hoặc Space**. Nếu dùng `<a>` cho một hành động không điều hướng, bạn có thể làm mất hành vi bàn phím phù hợp và gây hiểu nhầm về đích đến.

Ngược lại, nếu dùng nút có JavaScript để mô phỏng liên kết:

~~~html
<!-- Không nên dùng nút chỉ để điều hướng đến trang khác -->
<button type="button" onclick="location.href='/tai-lieu'">
  Xem tài liệu
</button>
~~~

người dùng có thể không nhận được đầy đủ những tính năng mặc định của hyperlink như xem địa chỉ đích, mở tab mới bằng menu ngữ cảnh và sao chép liên kết. Cách đơn giản, đúng vai trò hơn là:

~~~html
<a href="/tai-lieu">Xem tài liệu</a>
~~~

### Không lồng các phần tử tương tác vào nhau

Các mẫu dưới đây **không hợp lệ** theo mô hình nội dung HTML:

~~~html
<!-- Sai: liên kết lồng liên kết -->
<a href="a.html">Bài A <a href="b.html">Bài B</a></a>

<!-- Sai: nút bên trong liên kết -->
<a href="bai-hoc.html">
  Xem bài học <button type="button">Lưu bài học</button>
</a>
~~~

Một `<a>` không được chứa `<a>` khác hoặc phần tử tương tác như `<button>`. Các phần tử con cháu có khai báo `tabindex` cũng không được nằm bên trong liên kết. Trình duyệt có thể tự sửa DOM khi gặp các liên kết lồng nhau, khiến cấu trúc thực tế khác mã nguồn.

Nếu một thẻ bài có cả nút **Lưu** và liên kết **Xem bài**, đặt chúng cùng cấp:

~~~html
<article>
  <h2><a href="bai-hoc.html">HTML cơ bản</a></h2>
  <p>Học cách cấu trúc nội dung trên trang.</p>
  <button type="button" id="save-lesson">Lưu bài học</button>
</article>
~~~

Nút lưu trong ví dụ minh họa cấu trúc và cần được gắn chức năng thực tế trước khi dùng trong ứng dụng.

## 6. Các thuộc tính liên quan thường gặp

### `target` và `rel`

Mặc định, liên kết được mở trong ngữ cảnh điều hướng hiện tại. Khi thực sự có nhu cầu mở tab hoặc cửa sổ mới:

~~~html
<a
  href="https://example.com/"
  target="_blank"
  rel="noopener noreferrer">
  Mở website ví dụ trong tab mới
</a>
~~~

- `target="_blank"` yêu cầu mở một ngữ cảnh duyệt mới, thường là tab mới; cách hiển thị cuối cùng phụ thuộc trình duyệt và cài đặt.
- `rel="noopener"` ngăn trang đích truy cập đối tượng `window.opener` của trang nguồn. Trình duyệt hiện đại thường đã áp dụng bảo vệ tương tự mặc định cho `target="_blank"`, nhưng khai báo tường minh vẫn giúp thể hiện mục đích.
- `rel="noreferrer"` yêu cầu không gửi thông tin referrer; nó cũng kéo theo hành vi `noopener` trong các trình duyệt hiện đại hỗ trợ.

Không phải liên kết ngoài nào cũng nên mở tab mới. Mở tab mới bất ngờ có thể gây khó chịu cho người dùng, đặc biệt khi sử dụng công nghệ hỗ trợ. Khi chọn mở tab mới, hãy **cho người dùng biết trước** bằng câu chữ hoặc thông báo phù hợp, thay vì dựa vào biểu tượng không giải thích.

### `download`

Thuộc tính `download` gợi ý rằng người dùng muốn tải tài nguyên:

~~~html
<a href="tai-lieu/so-tay-html.pdf" download>
  Tải sổ tay HTML (PDF)
</a>
~~~

Trình duyệt có thể tải hoặc mở tài nguyên tùy nguồn tài nguyên, header HTTP, chính sách bảo mật và hỗ trợ trình duyệt. Thuộc tính `download` thường áp dụng cho tài nguyên cùng origin và một số loại URL đặc biệt; không nên giả định nó bắt buộc tải mọi tệp từ mọi tên miền. Trong ví dụ, tệp PDF phải **thực sự tồn tại** tại đường dẫn đó.

### `hreflang` và `type`

Trong một số trường hợp, tác giả có thể cung cấp gợi ý thêm:

~~~html
<a href="guide-en.html" hreflang="en">Read the English guide</a>
<a href="so-tay.pdf" type="application/pdf">Xem sổ tay (PDF)</a>
~~~

`hreflang` gợi ý ngôn ngữ của tài nguyên được liên kết; `type` gợi ý loại MIME. Đây là thông tin bổ sung, **không thay thế** tên liên kết rõ ràng và không bảo đảm phản hồi từ máy chủ đúng như gợi ý. Dùng `lang="en"` trên chính đoạn chữ tiếng Anh khi cần công cụ hỗ trợ phát âm đúng ngôn ngữ.

## 7. Những URL đặc biệt: email, điện thoại và chuỗi truy vấn

### Liên kết email

~~~html
<a href="mailto:hotro@example.com">Gửi email cho bộ phận hỗ trợ</a>
~~~

Trình duyệt có thể chuyển yêu cầu sang ứng dụng email được thiết lập. `mailto:` **không tự gửi email** và người dùng có thể chưa cài ứng dụng xử lý giao thức này.

### Liên kết số điện thoại

~~~html
<a href="tel:+84123456789">Gọi bộ phận hỗ trợ: 0123 456 789</a>
~~~

`tel:` cho phép hệ thống có ứng dụng gọi điện xử lý thao tác. Trên thiết bị không hỗ trợ, hành vi có thể khác. Số điện thoại ở đây chỉ là dữ liệu **minh họa**, không phải liên hệ của một dịch vụ thật.

### Liên kết có tham số truy vấn

~~~html
<a href="/khoa-hoc?chu-de=html&amp;cap-do=co-ban">
  Xem khóa học HTML cấp cơ bản
</a>
~~~

URL đích có hai tham số `chu-de=html` và `cap-do=co-ban`. Khi viết trong **thuộc tính HTML**, dấu `&` phân tách tham số nên được biểu diễn thành `&amp;` để mã nguồn HTML đúng. Trình duyệt giải mã thực thể thành dấu `&` khi sử dụng URL.

Không đưa mật khẩu, token lâu dài, mã truy cập riêng tư hoặc thông tin nhạy cảm vào `href`; URL có thể xuất hiện trong lịch sử, nhật ký, thanh địa chỉ hoặc bản sao được chia sẻ. Với ứng dụng có dữ liệu riêng tư, máy chủ phải xác thực và kiểm tra quyền trước khi cung cấp dữ liệu, bất kể liên kết được đặt ở đâu.

## 8. Ví dụ hoàn chỉnh: hai trang HTML liên kết với nhau

Tạo một thư mục:

~~~text
thuc-hanh-lien-ket/
├── index.html
└── bai-hoc.html
~~~

Cả hai tệp đều lưu bằng **UTF-8**. Ví dụ không cần CSS hoặc JavaScript, giúp bạn kiểm tra cách điều hướng gốc của HTML.

### Tệp `index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành điều hướng giữa các trang HTML và các mục trong tài liệu.">
  <title>Thực hành liên kết HTML</title>
</head>
<body>
  <header>
    <nav aria-label="Điều hướng chính">
      <a href="./index.html" aria-current="page">Trang chủ thực hành</a>
      <a href="./bai-hoc.html">Đọc bài học liên kết</a>
    </nav>
  </header>

  <main>
    <h1>Thực hành liên kết HTML</h1>
    <p>Trang này có liên kết đến tệp khác và đến một mục trong trang.</p>

    <h2>Mục lục</h2>
    <ul>
      <li><a href="#muc-tieu">Đi tới mục tiêu thực hành</a></li>
      <li><a href="#ket-qua">Đi tới kết quả mong đợi</a></li>
    </ul>

    <section aria-labelledby="muc-tieu">
      <h2 id="muc-tieu">Mục tiêu thực hành</h2>
      <p>Hiểu cách sử dụng href và đường dẫn tương đối.</p>
    </section>

    <section aria-labelledby="ket-qua">
      <h2 id="ket-qua">Kết quả mong đợi</h2>
      <p>Điều hướng được bằng chuột và bàn phím.</p>
      <p>
        <a href="./bai-hoc.html#vi-du">
          Xem ví dụ liên kết trong trang bài học
        </a>
      </p>
    </section>
  </main>
</body>
</html>
~~~

### Tệp `bai-hoc.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học về liên kết HTML</title>
</head>
<body>
  <main>
    <h1>Bài học về liên kết HTML</h1>
    <p>
      <a href="./index.html">Quay lại trang chủ thực hành</a>
    </p>

    <section aria-labelledby="vi-du">
      <h2 id="vi-du">Ví dụ liên kết</h2>
      <p>
        <a href="./index.html#muc-tieu">
          Xem mục tiêu ở trang chủ thực hành
        </a>
      </p>
    </section>
  </main>
</body>
</html>
~~~

### Cách thực hiện

1. Mở `index.html` bằng trình duyệt, chẳng hạn nhấp đúp vào tệp hoặc dùng **Ctrl+O**.
2. Nhấp **Đọc bài học liên kết**. Trình duyệt mở `bai-hoc.html` trong cùng tab theo hành vi mặc định.
3. Nhấp **Quay lại trang chủ thực hành** để quay về `index.html`.
4. Nhấp **Đi tới mục tiêu thực hành**. Quan sát phần cuối địa chỉ có thể xuất hiện `#muc-tieu`.
5. Nhấp **Xem ví dụ liên kết trong trang bài học**. Địa chỉ đích có cả tên tệp và `#vi-du`.
6. Dùng **Tab** để chuyển giữa các liên kết và **Enter** để kích hoạt, kiểm tra xem tiêu điểm có rõ ràng và thứ tự có hợp lý không.

Khi mở trực tiếp tệp, URL thường bắt đầu bằng `file:///`; đây không phải yêu cầu HTTP thông thường. Để khảo sát phản hồi HTTP, mã `404` và hành vi tải qua mạng, hãy chạy trang bằng máy chủ phát triển cục bộ phù hợp. Cấu trúc HTML và liên kết tương đối của ví dụ vẫn có thể thực hành qua tệp cục bộ.

## 9. Kiểm tra liên kết bằng DevTools

### 9.1. Xem `href` được viết và địa chỉ đã phân giải

Mở **DevTools → Elements / Inspector**, chọn liên kết bất kỳ trong ví dụ. Xác minh thẻ `<a>`, giá trị `href` và phần văn bản nằm bên trong.

Trong **Console**, thử:

~~~js
const firstLink = document.querySelector("a[href]");

firstLink.getAttribute("href")
firstLink.href
~~~

- `getAttribute("href")` đọc **giá trị thuộc tính** như được biểu diễn trong DOM, ví dụ `./index.html`.
- Thuộc tính DOM `firstLink.href` trả về **URL đã được phân giải** theo URL cơ sở, ví dụ `file:///…/index.html` hoặc `https://…/index.html`.

Nếu JavaScript đã sửa thuộc tính sau khi tải, giá trị DOM hiện tại có thể khác HTML gốc. Hãy so sánh với tệp trong trình soạn thảo hoặc **View Page Source / Xem nguồn trang** khi cần.

### 9.2. Liệt kê tên và đích của các liên kết

Chạy đoạn mã chỉ đọc sau trên trang thực hành:

~~~js
const links = [...document.querySelectorAll("a[href]")].map((link) => ({
  text: link.textContent.trim() || "(không có văn bản)",
  hrefWritten: link.getAttribute("href"),
  resolvedUrl: link.href
}));

console.table(links);
~~~

Dùng bảng kết quả để hỏi:

- Có liên kết nào mang tên **“Xem thêm”** mà không rõ xem nội dung gì?
- Có liên kết trống hoặc chỉ có ký hiệu trang trí không?
- Có đường dẫn tương đối nào đang trỏ tới thư mục không mong muốn?
- Có liên kết `#fragment` nào không tìm được phần tử mang `id` tương ứng?

Để xem nhanh những liên kết fragment trong **cùng tài liệu**, có thể kiểm tra:

~~~js
const localFragments = [...document.querySelectorAll('a[href^="#"]')];

console.table(localFragments.map((link) => ({
  text: link.textContent.trim(),
  fragment: link.getAttribute("href"),
  exists: Boolean(document.getElementById(
    link.getAttribute("href").slice(1)
  ))
})));
~~~

Đây là kiểm tra đơn giản dành cho các ID ASCII như ví dụ. Nó không xử lý đầy đủ fragment đã mã hóa theo URL, trường hợp liên kết chỉ có `#`, `<base>` thay đổi URL cơ sở hoặc những URL trang khác có fragment. Không coi kết quả là trình xác thực liên kết toàn diện.

### 9.3. Dùng Network khi đích không mở được

1. Mở tab **Network / Mạng**, bật ghi nhận và kích hoạt liên kết thử nghiệm.
2. Kiểm tra URL được yêu cầu và phản hồi của máy chủ nếu đang dùng `http://` hoặc `https://`.
3. Nếu gặp `404 Not Found`, đối chiếu đường dẫn và sự tồn tại của tài nguyên.
4. Nếu liên kết bị chuyển hướng, quan sát URL cuối cùng và cân nhắc dùng địa chỉ đích thích hợp trong nội dung.
5. Nếu trang tải chậm, quan sát tài liệu chính và tài nguyên phụ; liên kết HTML gốc vẫn có thể điều hướng khi JavaScript chưa sẵn sàng.

Với `file://`, lỗi tệp không tồn tại có thể hiển thị dưới dạng lỗi đọc tệp hoặc thông báo như `ERR_FILE_NOT_FOUND` thay vì mã HTTP. Khi kiểm tra mạng thực, cần máy chủ hoặc môi trường HTTP phù hợp.

## 10. Những lỗi thường gặp

| Vấn đề | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- |
| Nhấp liên kết không có hành vi điều hướng | `<a>` thiếu `href` hoặc liên kết không được gắn đích | Thêm `href` hợp lệ, hoặc dùng phần tử văn bản/nút đúng mục đích. |
| Liên kết về nhầm trang | Nhầm `/tai-lieu` với `tai-lieu`, hoặc sai thư mục tương đối | Xác định URL cơ sở, đọc `link.href` trong Console và sửa đường dẫn. |
| `#muc-tieu` không đưa đến phần mong muốn | Không có `id="muc-tieu"` hoặc `id` trùng nhau | Đảm bảo ID tồn tại và duy nhất. |
| Tất cả liên kết đều có chữ “Xem thêm” | Dùng tên chung cho nhiều tài nguyên | Đặt tên như “Xem chi tiết bài học HTML”. |
| Link chỉ có hình nhưng không có tên | Ảnh thiếu `alt` có ý nghĩa, hoặc liên kết rỗng | Dùng văn bản hiển thị hay tên truy cập thích hợp. |
| Dùng `href="#"` để mở menu | Nhầm hành động trong trang với điều hướng | Dùng `<button type="button">` và triển khai hành vi tương ứng. |
| Nút nằm trong liên kết hoặc liên kết lồng nhau | Lồng phần tử tương tác không hợp lệ | Tách điều khiển thành phần tử cùng cấp. |
| Link tự mở tab mới không báo trước | Dùng `target="_blank"` không có chỉ dẫn | Chỉ dùng khi cần và cho người dùng biết trước. |
| Tài liệu không tải khi dùng `download` | Đường dẫn sai, khác origin, hoặc trình duyệt/server không áp dụng gợi ý tải | Kiểm tra URL, phản hồi, header và chính sách trình duyệt. |
| Liên kết bị mất dấu tiêu điểm | CSS xóa `outline` hoặc không có kiểu thay thế | Giữ dấu tiêu điểm nhìn thấy, thử điều hướng bằng Tab. |
| Mã truy cập xuất hiện trong URL | Đưa dữ liệu bí mật vào `href` | Thiết kế lại cơ chế xác thực và xử lý dữ liệu nhạy cảm ở phía máy chủ. |

## 11. Bài tập thực hành

### Bài 1: Viết tên liên kết rõ nghĩa

Cho một trang danh sách gồm ba mục:

~~~html
<ul>
  <li>Giới thiệu HTML – <a href="html.html">Xem thêm</a></li>
  <li>Biểu mẫu HTML – <a href="forms.html">Xem thêm</a></li>
  <li>Bảng HTML – <a href="tables.html">Xem thêm</a></li>
</ul>
~~~

**Yêu cầu:** Viết lại để mỗi liên kết có nội dung phân biệt được cả khi được đọc riêng, không lặp nhãn “Xem thêm”.

### Bài 2: Dự đoán đường dẫn

Giả sử tài liệu hiện tại có URL:

~~~text
https://hoc-web.example/khoa-hoc/html/gioi-thieu.html
~~~

Hãy dự đoán URL đích của các giá trị `href` sau: `co-ban.html`, `../css/nhap-mon.html`, `/lien-he` và `#tong-ket`. Ghi lại đích đầy đủ rồi tự đối chiếu.

### Bài 3: Sửa liên kết và nút dùng sai vai trò

~~~html
<a href="#" onclick="openMenu()">Mở menu</a>
<button type="button" onclick="location.href='/bai-hoc'">
  Đọc bài học
</button>
~~~

**Yêu cầu:** Thay phần tử đầu bằng nút cho hành động mở menu và phần tử thứ hai bằng liên kết điều hướng. Giả sử hàm `openMenu()` đã được triển khai ở nơi khác; nêu rõ điều gì xảy ra nếu hàm đó chưa có.

### Bài 4: Thử liên kết đến mục trong trang

Viết `<h2 id="cau-hoi">Câu hỏi thường gặp</h2>` và tạo một liên kết đưa người dùng đến mục đó. Dùng trình duyệt kiểm tra URL và dùng DevTools tìm đúng phần tử mang `id`.

### Bài 5: Đọc đích thực tế trong trình duyệt

Dùng hai tệp `index.html` và `bai-hoc.html` ở phần 8. Trong Console, chọn liên kết đầu tiên và so sánh kết quả của `getAttribute("href")` với thuộc tính DOM `href`. Giải thích vì sao chúng có thể khác nhau.

### Tự đối chiếu

**Bài 1 – một cách sửa:**

~~~html
<ul>
  <li><a href="html.html">Đọc bài giới thiệu HTML</a></li>
  <li><a href="forms.html">Học cách tạo biểu mẫu HTML</a></li>
  <li><a href="tables.html">Học cách tạo bảng HTML</a></li>
</ul>
~~~

**Bài 2:**

| `href` | Đích đúng |
| --- | --- |
| `co-ban.html` | `https://hoc-web.example/khoa-hoc/html/co-ban.html` |
| `../css/nhap-mon.html` | `https://hoc-web.example/khoa-hoc/css/nhap-mon.html` |
| `/lien-he` | `https://hoc-web.example/lien-he` |
| `#tong-ket` | `https://hoc-web.example/khoa-hoc/html/gioi-thieu.html#tong-ket` |

**Bài 3:**

~~~html
<button type="button" onclick="openMenu()">Mở menu</button>
<a href="/bai-hoc">Đọc bài học</a>
~~~

Đây là cấu trúc đúng về **vai trò phần tử**. Nếu `openMenu()` chưa được định nghĩa, nút không mở menu và có thể sinh lỗi JavaScript. Trong ứng dụng thật, phải triển khai hành vi, trạng thái và khả năng dùng bàn phím phù hợp.

**Bài 4:**

~~~html
<a href="#cau-hoi">Đi tới câu hỏi thường gặp</a>
<section>
  <h2 id="cau-hoi">Câu hỏi thường gặp</h2>
  <p>Nội dung giải đáp sẽ được trình bày ở đây.</p>
</section>
~~~

**Bài 5:** `getAttribute("href")` đọc giá trị tương đối như `./index.html`; thuộc tính `href` trên đối tượng liên kết cung cấp URL đã giải quyết, phụ thuộc địa chỉ trang hiện tại và URL cơ sở.

## 12. Checklist trước khi hoàn thành trang

- [ ] Mỗi thao tác **đi tới URL hoặc vị trí khác** sử dụng `<a>` có `href` phù hợp.
- [ ] Mỗi thao tác **thay đổi trạng thái hoặc thực thi chức năng** sử dụng điều khiển thích hợp, thường là `<button>`.
- [ ] Nội dung liên kết cho biết **đích hoặc mục đích**, tránh “Bấm vào đây” và nhiều liên kết “Xem thêm” không phân biệt.
- [ ] Liên kết chỉ có hình có tên truy cập hữu ích; hình trang trí trong liên kết có chữ có `alt=""`.
- [ ] Đường dẫn tương đối, root-relative và URL tuyệt đối được chọn đúng theo vị trí của trang.
- [ ] Các liên kết `#fragment` trỏ đến `id` tồn tại, duy nhất và phù hợp.
- [ ] Không lồng `<a>` vào `<a>` hoặc đặt nút và phần tử tương tác bên trong liên kết.
- [ ] Liên kết mở tab mới chỉ được dùng khi hợp lý và thông báo rõ; sử dụng `rel` thích hợp.
- [ ] URL không chứa thông tin bí mật không cần thiết và các tham số HTML được viết đúng cú pháp.
- [ ] Có thể dùng **Tab**, **Enter**, menu ngữ cảnh và nhìn thấy dấu tiêu điểm.
- [ ] Đã kiểm tra nguồn HTML, DOM và URL thực tế; các đích nội bộ tồn tại khi triển khai.
- [ ] Liên kết cốt lõi vẫn hoạt động nếu CSS hoặc JavaScript chưa tải xong.

**Ghi nhớ:** `<a>` diễn đạt **sự điều hướng**, `href` diễn đạt **địa chỉ**, và nội dung nằm trong liên kết diễn đạt **lý do người dùng nên mở đích đó**. Khi ba phần thống nhất, tài liệu HTML trở nên rõ ràng, dễ dùng bằng nhiều cách tương tác và ít phụ thuộc vào mã JavaScript để thực hiện điều hướng cơ bản.
