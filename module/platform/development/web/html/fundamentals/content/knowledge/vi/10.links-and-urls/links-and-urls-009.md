# Trạng thái liên kết lỗi, URL thiếu và kiểm tra đường dẫn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt một liên kết HTML hợp lệ về **cú pháp và ngữ nghĩa** với một liên kết có **đích đến thực sự hoạt động**.
- Nhận ra sự khác biệt giữa thẻ `<a>` không có `href`, `href=""`, `href="#"`, liên kết đến một `id` không tồn tại và URL trả lỗi từ máy chủ.
- Giải thích cách trình duyệt phân giải URL **tương đối**, URL **tuyệt đối**, URL bắt đầu bằng `/`, liên kết có query string và fragment; từ đó sửa các đường dẫn bị sai.
- Phân biệt trạng thái CSS của liên kết (`:link`, `:visited`, `:hover`, `:focus-visible`, `:active`) với trạng thái HTTP như `404`, `403` và `500`.
- Kiểm tra liên kết trong trình duyệt và DevTools, nhận diện lỗi mạng, đường dẫn, tài nguyên và fragment; thiết kế hướng xử lý dễ hiểu cho người dùng.
- Viết điều hướng HTML có ngữ nghĩa, dùng được bằng bàn phím và tiếp tục hữu ích khi CSS hoặc JavaScript tải chậm hay gặp lỗi.

Bài thuộc chương **Liên kết và URL** của module **WEB_HTML**. Module này hướng đến xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời tìm hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên. Một liên kết đáng tin cậy không chỉ có màu sắc đẹp: nó cần **đích đến rõ ràng, đường dẫn chính xác và cách xử lý hợp lý khi đích bị lỗi**.

## 1. Một liên kết thực sự gồm những gì?

Với HTML, cách phổ biến nhất để điều hướng là phần tử `<a>` có thuộc tính `href`:

~~~html
<a href="/hoc/html/co-ban">Bắt đầu học HTML</a>
~~~

Trong đó:

- `<a>` là phần tử neo (*anchor*). Khi có `href` hợp lệ, nó là **siêu liên kết**.
- `href` xác định địa chỉ hoặc đích điều hướng.
- “Bắt đầu học HTML” là **tên liên kết người dùng nhìn thấy và công nghệ hỗ trợ có thể công bố**.
- Khi được kích hoạt, trình duyệt phân giải URL và thực hiện thao tác phù hợp với loại URL: điều hướng tới tài liệu, chuyển đến một fragment trong trang, mở ứng dụng email theo `mailto:`, gọi điện theo `tel:` trên thiết bị hỗ trợ, v.v.

Một liên kết đi đến trang web thường trải qua chuỗi khái niệm:

~~~text
HTML chứa <a href="...">
          │
          ▼
Trình duyệt phân tích HTML và tạo phần tử trong DOM
          │
          ▼
Người dùng kích hoạt liên kết
          │
          ▼
Trình duyệt phân giải href thành URL đích
          │
          ├── URL có fragment trong cùng tài liệu → tìm phần tử đích
          │
          ├── URL web → có thể cần yêu cầu mạng / dùng cache
          │                     │
          │                     ▼
          │              Nhận phản hồi hoặc lỗi
          │
          └── Giao thức khác (mailto:, tel:, ...) → xử lý theo môi trường
~~~

**Lưu ý:** Có `href` và hiển thị được như liên kết chưa đủ để khẳng định đích hoạt động. HTML không tự kiểm tra rằng máy chủ có một trang ở URL đó. Việc URL đúng cú pháp, tài nguyên tồn tại, người dùng có quyền truy cập và máy chủ đang hoạt động là **những câu hỏi khác nhau**.

## 2. Nhận diện URL thiếu, URL rỗng và liên kết giả

Những tình huống dễ bị nhầm nhất đều có thể viết thành HTML nhưng cho hành vi khác nhau:

| Mẫu HTML | Ý nghĩa/hành vi thường gặp | Có nên dùng để điều hướng? |
| --- | --- | --- |
| `<a href="/tai-lieu">Tài liệu</a>` | Liên kết đến một đường dẫn thật, nếu máy chủ phục vụ URL tương ứng. | Có. |
| `<a>Tài liệu</a>` | Phần tử `<a>` **không có `href`**, không còn là siêu liên kết thông thường; có thể biểu diễn một chỗ giữ chỗ. | Không dùng thay liên kết cần kích hoạt. |
| `<a href="">Tài liệu</a>` | URL tương đối rỗng, thường được phân giải về URL tài liệu hoặc URL cơ sở; có thể tải lại tài liệu khi kích hoạt. | Không dùng làm placeholder. |
| `<a href="#">Tài liệu</a>` | Liên kết có fragment rỗng của tài liệu hiện tại; thường đưa vị trí xem về đầu trang. | Chỉ dùng nếu hành vi đó có chủ đích. |
| `<a href="#muc-2">Mục 2</a>` | Liên kết đến phần tử có `id="muc-2"` trong tài liệu đích. | Có, nếu `id` tồn tại và đúng. |
| `<a href="javascript:void(0)">Mở</a>` | URL dùng scheme `javascript:`; không cung cấp điều hướng bình thường. | Tránh. Nếu là hành động, dùng `<button>`. |
| `<a href="/chua-co">Bài mới</a>` | Liên kết hợp lệ về cú pháp, nhưng URL đích có thể trả `404`. | Chỉ khi đã triển khai trang đích hoặc có chủ đích cho lỗi. |

### 2.1. Không có `href` không giống `href=""`

Xét:

~~~html
<a>Hướng dẫn chưa xuất bản</a>
<a href="">Quay lại tài liệu</a>
~~~

Thẻ đầu tiên không có đích. Nó không có hành vi điều hướng hoặc khả năng nhận focus bằng Tab như một liên kết có `href` thông thường. Thẻ thứ hai **có đích**, dù chuỗi `href` rỗng; nếu người dùng nhấp, trình duyệt có thể điều hướng về tài liệu hiện tại và phát sinh một lần điều hướng/tải mới.

Nếu trang chưa có đích, có thể hiển thị văn bản đơn thuần:

~~~html
<p>Bài học nâng cao: Sắp phát hành</p>
~~~

Nếu là một hành động tại chỗ, hãy dùng nút:

~~~html
<button type="button" id="show-topics">
  Hiện danh sách chủ đề
</button>
~~~

Nút cần JavaScript hoặc một cơ chế tương tác thực tế để thực hiện hành động đã nêu; không nên đặt nút không có chức năng. Một lựa chọn HTML gốc cho phần nội dung đóng/mở đơn giản có thể là `<details>` và `<summary>`.

### 2.2. `href="#"` không phải cách “vô hiệu hóa” liên kết

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="#">Khóa học</a></li>
  </ul>
</nav>
~~~

Trong ví dụ, “Khóa học” có vẻ là liên kết hoạt động, nhưng kích hoạt thường chỉ điều hướng tới fragment rỗng, có thể kéo trang về đầu. Điều này gây hiểu nhầm cho người dùng, nhất là khi dùng bàn phím hoặc trình đọc màn hình.

Một số tác giả thử `aria-disabled="true"` để xử lý. Tuy nhiên, thuộc tính ARIA này **không tự chặn việc nhấp hoặc điều hướng của `<a href>`**. Nếu đích chưa tồn tại, tốt hơn là diễn đạt trạng thái bằng nội dung thật hoặc chưa hiển thị như một liên kết đang hoạt động.

### 2.3. Fragment không có đích là lỗi trải nghiệm dù trang vẫn tải

~~~html
<nav aria-label="Mục lục">
  <a href="#cai-dat">Cài đặt</a>
</nav>

<main>
  <h1>Hướng dẫn</h1>
  <h2 id="cau-hinh">Cấu hình</h2>
</main>
~~~

`#cai-dat` không trùng `id="cau-hinh"`, vì vậy trình duyệt không thể di chuyển tới mục mong muốn. Trang chính vẫn có thể tải với mã HTTP `200`, nên một bài kiểm tra chỉ tìm liên kết HTTP lỗi **có thể không phát hiện sai sót này**.

Sửa bằng cách thống nhất đích:

~~~html
<nav aria-label="Mục lục">
  <a href="#cai-dat">Cài đặt</a>
</nav>

<main>
  <h1>Hướng dẫn</h1>
  <h2 id="cai-dat">Cài đặt</h2>
</main>
~~~

`id` cần duy nhất trong tài liệu để các liên kết fragment, CSS và API DOM xác định đúng phần tử. Nếu nhiều phần tử có cùng `id`, hành vi có thể không trỏ đến phần mà bạn mong đợi.

## 3. Cách trình duyệt phân giải URL tương đối

Để kiểm tra đường dẫn, trước tiên cần biết **URL cơ sở** (*base URL*) của tài liệu. Với một trang có URL:

~~~text
https://hoc.example.org/khoa/html/bai-1.html
~~~

các `href` sau được phân giải như sau, giả sử không có phần tử `<base>` làm thay đổi URL cơ sở:

| Trong HTML | URL đích sau phân giải |
| --- | --- |
| `href="bai-2.html"` | `https://hoc.example.org/khoa/html/bai-2.html` |
| `href="./bai-2.html"` | `https://hoc.example.org/khoa/html/bai-2.html` |
| `href="../css/gioi-thieu.html"` | `https://hoc.example.org/khoa/css/gioi-thieu.html` |
| `href="/lien-he"` | `https://hoc.example.org/lien-he` |
| `href="https://example.net/tai-lieu"` | `https://example.net/tai-lieu` |
| `href="#thuc-hanh"` | `https://hoc.example.org/khoa/html/bai-1.html#thuc-hanh` |
| `href="?lang=vi"` | `https://hoc.example.org/khoa/html/bai-1.html?lang=vi` |

Phân biệt:

- **URL tuyệt đối:** nêu đầy đủ scheme và host, ví dụ `https://example.net/tai-lieu`.
- **Đường dẫn tương đối:** dựa trên vị trí của URL cơ sở, ví dụ `bai-2.html` hoặc `../css/gioi-thieu.html`.
- **Đường dẫn bắt đầu bằng `/`:** bắt đầu tại **gốc đường dẫn của cùng origin** với URL cơ sở, ví dụ `/lien-he`; không phải đường dẫn tuyệt đối trên ổ đĩa máy người dùng.
- **Fragment:** phần sau `#` chỉ một vị trí hoặc đích bên trong tài liệu, nếu có.
- **Query string:** phần sau `?` truyền tham số cho URL, không tự xác nhận rằng máy chủ biết xử lý tham số đó.

### 3.1. Dấu `/` cuối URL làm thay đổi kết quả

So sánh hai trang:

~~~text
A. https://hoc.example.org/khoa/html
B. https://hoc.example.org/khoa/html/
~~~

Với cùng `href="bai-2"`:

~~~text
A → https://hoc.example.org/khoa/bai-2
B → https://hoc.example.org/khoa/html/bai-2
~~~

Lý do: với URL **không có dấu `/` cuối**, đoạn cuối `html` được xem như phần cuối có thể thay thế của đường dẫn; với URL **có dấu `/` cuối**, nó được xem như một thư mục đường dẫn để nối tiếp.

Điều này đặc biệt dễ gây lỗi khi website dùng **URL đẹp** không có đuôi `.html` và có hoặc không có dấu gạch chéo cuối. Hãy kiểm tra URL thật trong thanh địa chỉ, bao gồm việc máy chủ có chuyển hướng từ dạng này sang dạng khác không.

### 3.2. Phần tử `<base>` có thể làm thay đổi mọi URL tương đối

Nếu trang khai báo:

~~~html
<head>
  <base href="https://hoc.example.org/thu-vien/">
</head>
<body>
  <a href="bai-2.html">Bài 2</a>
</body>
~~~

`bai-2.html` được phân giải dưới `/thu-vien/`, không phải thư mục của URL đang hiện trên thanh địa chỉ. Điều đáng chú ý là một liên kết như `href="#muc-2"` cũng có thể dùng URL cơ sở mới, từ đó điều hướng tới một **URL khác** thay vì chỉ cuộn trong tài liệu đang xem.

Chỉ sử dụng `<base>` khi thực sự hiểu tác động tới toàn bộ URL tương đối trong tài liệu; khi gỡ lỗi, hãy kiểm tra `document.baseURI`.

### 3.3. Query string và ký tự đặc biệt

Trong mã HTML, ký tự `&` là ký tự mở đầu một tham chiếu thực thể, nên các dấu `&` phân tách tham số trong giá trị thuộc tính nên được viết thành `&amp;`:

~~~html
<a href="/tim-kiem?q=html&amp;page=2">
  Xem trang 2 kết quả HTML
</a>
~~~

Khi đọc DOM và điều hướng, URL tương ứng có query:

~~~text
/tim-kiem?q=html&page=2
~~~

Đừng tự nối chuỗi query phức tạp khi giá trị có khoảng trắng, dấu tiếng Việt hoặc ký tự đặc biệt. JavaScript có thể dùng API `URL` và `URLSearchParams` để mã hóa tham số chính xác; trên máy chủ, cũng cần dùng công cụ tạo URL phù hợp thay vì nối chuỗi tùy ý.

~~~js
const url = new URL("/tim-kiem", "https://hoc.example.org");
url.searchParams.set("q", "học HTML & CSS");
url.searchParams.set("page", "2");

console.log(url.href);
// https://hoc.example.org/tim-kiem?q=h%E1%BB%8Dc+HTML+%26+CSS&page=2
~~~

Ví dụ này minh họa cách tạo URL. Phần mã hóa có thể biểu diễn ký tự theo dạng percent-encoding, dấu cách có thể thành `+` trong query do `URLSearchParams` tạo. URL chính xác được trình duyệt xử lý từ các thành phần, không cần tác giả tự đoán mã hóa.

## 4. Trạng thái liên kết trong CSS khác lỗi điều hướng

“Trạng thái liên kết” có hai lớp ý nghĩa rất dễ bị lẫn:

1. **Trạng thái tương tác và lịch sử duyệt**, dùng để tạo kiểu CSS.
2. **Kết quả truy cập đích**, phụ thuộc URL, mạng, máy chủ và tài nguyên.

### 4.1. Các pseudo-class của liên kết

| Pseudo-class | Khi nào có thể khớp? | Có phản ánh URL còn sống không? |
| --- | --- | --- |
| `:link` | Liên kết có `href` chưa được đánh dấu đã truy cập theo lịch sử trình duyệt. | Không. |
| `:visited` | Liên kết có URL được trình duyệt coi là đã truy cập. | Không. |
| `:hover` | Con trỏ đang trỏ lên phần tử. | Không. |
| `:focus-visible` | Phần tử đang được lấy nét theo tiêu chí hiển thị vòng focus của trình duyệt. | Không. |
| `:active` | Phần tử đang ở trạng thái được kích hoạt, thường khi người dùng nhấn giữ. | Không. |

Ví dụ CSS:

~~~css
a:link {
  color: #0b57d0;
}

a:visited {
  color: #6d328a;
}

a:hover {
  text-decoration-thickness: 0.2em;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

a:active {
  text-decoration-style: dotted;
}
~~~

Các quy tắc trên giúp người dùng nhận biết tương tác. Nhưng nếu `href="/khong-ton-tai"` dẫn tới `404`, liên kết **vẫn có thể khớp `:link` hoặc `:visited` như bình thường**. Trình duyệt không tự gắn một pseudo-class CSS chuẩn mang nghĩa “HTTP 404”.

Lịch sử truy cập cũng không bảo đảm trang còn hoạt động: một URL từng truy cập hôm qua có thể bị gỡ hôm nay. Vì lý do bảo vệ quyền riêng tư, trình duyệt giới hạn những kiểu CSS và dữ liệu có thể suy ra từ `:visited`. Không xây dựng logic xác minh liên kết dựa vào trạng thái này.

### 4.2. Không xóa dấu hiệu focus chỉ để có giao diện đẹp

~~~css
/* Tránh xóa outline mà không có dấu hiệu thay thế */
a:focus {
  outline: none;
}
~~~

Nếu xóa mọi dấu hiệu lấy nét, người dùng bàn phím khó biết liên kết nào đang được chọn. `:focus-visible` thường phù hợp để tạo kiểu nhận diện. Ngay khi stylesheet không tải, trình duyệt thường có chỉ báo focus mặc định; hãy bảo đảm CSS bổ sung không làm mất khả năng đó.

### 4.3. Trạng thái “đang chọn” của điều hướng

Một liên kết dẫn tới trang hiện tại có thể dùng `aria-current="page"`:

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/tai-lieu" aria-current="page">Tài liệu</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>
</nav>
~~~

`aria-current="page"` mô tả vị trí của mục trong nhóm điều hướng để công nghệ hỗ trợ có thể thông báo. Nó **không** có nghĩa URL đã được kiểm tra là còn hoạt động; cũng không tự chặn việc nhấp. Chỉ dùng khi trang được đánh dấu đúng là trang hiện tại trong ngữ cảnh điều hướng.

## 5. Những loại lỗi liên kết thường gặp

Một URL đích có thể thất bại theo nhiều cách. Hãy quan sát kết quả thật thay vì gọi tất cả là “liên kết hỏng 404”.

| Tình huống | Điều quan sát được | Ý nghĩa và hướng điều tra |
| --- | --- | --- |
| `404 Not Found` | Máy chủ trả phản hồi HTTP 404. | Máy chủ không tìm thấy tài nguyên ở URL yêu cầu; có thể sai đường dẫn, đổi route hoặc nội dung đã gỡ. |
| `410 Gone` | Máy chủ trả HTTP 410. | Máy chủ cho biết tài nguyên không còn và được coi là đã gỡ lâu dài. |
| `403 Forbidden` | Máy chủ trả HTTP 403. | URL có thể tồn tại nhưng quyền truy cập không được cấp; cần kiểm tra xác thực/chính sách. |
| `401 Unauthorized` | Máy chủ yêu cầu xác thực phù hợp. | Có thể cần đăng nhập/chứng thực; không kết luận URL không tồn tại. |
| `500` hoặc `503` | Máy chủ gặp lỗi hoặc dịch vụ tạm không sẵn sàng. | Đích có thể đúng, nhưng hạ tầng/ứng dụng đang gặp vấn đề. |
| `301`, `302`, `307`, `308` | Máy chủ chuyển hướng tới URL khác. | Chưa hẳn lỗi; cần kiểm tra URL cuối có hoạt động, chuyển hướng có hợp lý không. |
| Lỗi DNS, TLS, kết nối hoặc offline | Trình duyệt báo không thể truy cập, thường không có phản hồi HTTP hữu ích. | Lỗi xảy ra trước khi nhận được trạng thái HTTP từ đích. |
| `#id` không tồn tại | Trang tải được nhưng không chuyển đến phần mong muốn. | Vấn đề fragment và cấu trúc DOM, không nhất thiết là lỗi HTTP. |
| Route máy khách trả HTML khung nhưng sai trang | Phản hồi có thể là `200` dù ứng dụng không hiển thị nội dung mong muốn. | Cần kiểm tra nội dung thực tế, không chỉ mã trạng thái. |

### Lỗi 404 có thể đến từ đâu?

Giả sử trang đang ở:

~~~text
https://hoc.example.org/khoa/html/bai-1.html
~~~

và khai báo:

~~~html
<a href="css/co-ban">Bắt đầu học CSS</a>
~~~

Trình duyệt có thể điều hướng tới:

~~~text
https://hoc.example.org/khoa/html/css/co-ban
~~~

Trong khi route thực sự được triển khai là:

~~~text
https://hoc.example.org/khoa/css/co-ban
~~~

Đường dẫn đầu tiên có thể trả `404`. Trong trường hợp này cần sửa `href` thành `../css/co-ban` hoặc dùng đường dẫn từ gốc `/khoa/css/co-ban`, tùy quy ước định tuyến của website.

### “Không có mã HTTP” khác “HTTP lỗi”

Khi trang không kết nối được tới máy chủ, không thể giải mã DNS, chứng chỉ TLS không hợp lệ hoặc bị mất mạng, trình duyệt có thể hiển thị lỗi riêng mà không nhận được phản hồi `404`. Trong DevTools → Network, yêu cầu có thể hiển thị trạng thái lỗi hoặc thông báo như *failed*, tùy trình duyệt.

Đừng gắn nhãn mọi lỗi mạng thành 404; hướng xử lý “sửa đường dẫn tài nguyên” không thể chữa lỗi người dùng đang ngoại tuyến.

### Link email, điện thoại, tải xuống có cách kiểm tra khác

~~~html
<p><a href="mailto:hotro@example.org">Gửi email hỗ trợ</a></p>
<p><a href="tel:+842812345678">Gọi bộ phận hỗ trợ</a></p>
<p><a href="/tai-lieu/tai-nguyen.pdf" download>Tải tài liệu PDF</a></p>
~~~

- `mailto:` và `tel:` dùng scheme riêng, có thể mở ứng dụng hệ thống; không thể kiểm tra bằng cách chờ phản hồi HTTP 200 từ chính scheme đó.
- `download` là gợi ý tải về cho tài nguyên liên kết, phụ thuộc URL, chính sách nguồn và cách trình duyệt xử lý; nó không bảo đảm tệp có tồn tại.
- Tên tệp trong `href` phải đúng URL thực. Nếu tài liệu PDF trả 404, gắn `download` cũng không làm nó trở thành tài nguyên hợp lệ.

## 6. Quy trình kiểm tra đường dẫn bằng trình duyệt

Khi một liên kết có vẻ không hoạt động, hãy kiểm tra theo thứ tự từ dễ xác nhận đến khó:

### Bước 1 — Xem HTML và URL đang dùng

Kiểm tra có `href` không, giá trị thực của nó là gì, có khoảng trắng, sai chính tả, sai chữ hoa/thường hoặc dùng nhầm `#` không. Đọc thanh địa chỉ của trang hiện tại, vì URL tương đối được phân giải từ URL cơ sở, không phải luôn từ vị trí tệp trong trình soạn thảo.

Ví dụ:

~~~html
<a href="/khoa-hoc/html">Khóa học HTML</a>
~~~

Có `href` thật, nhưng phải tiếp tục kiểm tra xem website có phục vụ `/khoa-hoc/html` không.

### Bước 2 — Quan sát URL đã phân giải trong DOM

Trong tab **Elements/Inspector**, chọn thẻ `<a>`. Có thể dùng Console để xem giá trị thuộc tính ban đầu và URL hoàn chỉnh:

~~~js
const link = document.querySelector("a[href]");

if (link) {
  console.log("Viết trong HTML:", link.getAttribute("href"));
  console.log("URL đã phân giải:", link.href);
  console.log("URL cơ sở:", document.baseURI);
}
~~~

- `getAttribute("href")` trả giá trị thuộc tính như DOM đang lưu, ví dụ `../css/bai-1`.
- Thuộc tính `link.href` của phần tử neo trả URL hoàn chỉnh sau phân giải khi có thể.
- `document.baseURI` cho biết URL cơ sở đang có hiệu lực và phản ánh `<base>` nếu trang dùng.

**Đoạn mã chỉ đọc DOM và in URL**, chưa gửi yêu cầu kiểm tra đích. Nó giúp xác định một lỗi đường dẫn tương đối, nhưng không chứng minh tài nguyên tồn tại.

### Bước 3 — Kích hoạt và kiểm tra Network

Mở DevTools → **Network**, bật ghi lại yêu cầu, rồi kích hoạt liên kết. Nếu điều hướng thay trang, có thể bật tùy chọn giữ bản ghi (*Preserve log*) để thấy yêu cầu trước khi điều hướng.

Kiểm tra:

1. **Request URL:** trình duyệt thực sự yêu cầu URL nào?
2. **Status:** có nhận HTTP 200, 3xx, 403, 404 hoặc 5xx không?
3. **Redirects:** URL có được chuyển hướng sang địa chỉ khác không?
4. **Response:** đó là nội dung mong muốn, một trang báo lỗi, hay khung HTML rỗng?
5. **Timing:** yêu cầu có chậm, bị hủy hoặc không thể kết nối không?

Không chỉ nhìn mã trạng thái. Website sử dụng điều hướng phía khách có thể trả `200` và trang ứng dụng vẫn hiển thị “Không tìm thấy trang”; ngược lại, một phản hồi 3xx hợp lệ có thể dẫn đến nội dung đúng.

### Bước 4 — Thử mở URL trực tiếp

Sao chép URL đã phân giải và mở trong thanh địa chỉ hoặc tab mới. Điều này giúp phân biệt lỗi tạo URL với lỗi khi người dùng thao tác trong một menu có JavaScript. Nếu URL trực tiếp chạy đúng nhưng nhấp trong trang không hoạt động, kiểm tra các lớp phủ CSS, sự kiện JavaScript ngăn điều hướng, nút giả liên kết hoặc trạng thái disabled được xử lý sai.

Trên máy chủ có phân quyền, cần thử ở **trạng thái đăng nhập phù hợp**. Một URL trả 403 cho người chưa đăng nhập nhưng dùng được sau xác thực là vấn đề quyền truy cập, không đơn giản là lỗi đường dẫn.

### Bước 5 — Kiểm tra fragment trong trang

Khi một liên kết dạng `href="#cau-hoi"` không cuộn tới đúng mục:

~~~js
const target = document.getElementById("cau-hoi");
console.log(target);
~~~

Nếu trả `null`, kiểm tra `id` có được viết chính xác không và mục tiêu đã xuất hiện trong DOM chưa. Đặc biệt với nội dung sinh bằng JavaScript, phần tử có thể chưa tồn tại ở thời điểm kích hoạt. Nếu trang có `<base>`, cần kiểm tra cả URL hoàn chỉnh của liên kết fragment, vì nó có thể không còn trỏ đến tài liệu hiện tại.

### Bước 6 — Kiểm tra trên nhiều môi trường

- Máy chủ local và môi trường triển khai có thể có **đường dẫn gốc khác nhau**.
- Một số hệ thống tệp khi phát triển ít phân biệt chữ hoa/thường, còn máy chủ triển khai có thể phân biệt `Bai-1` và `bai-1`.
- Trang chủ thư mục có thể được triển khai tại `/hoc/` nhưng route `/hoc` cần chuyển hướng riêng.
- Khi chạy trang bằng `file://`, đường dẫn bắt đầu `/` không có ý nghĩa như đường dẫn gốc website được phục vụ qua HTTP(S). Nên thử trong môi trường máy chủ phù hợp với ứng dụng thật.
- Nếu một liên kết chỉ hỏng trong mạng nội bộ hoặc khi tắt VPN, kiểm tra mạng, DNS và chính sách truy cập.

## 7. Kiểm tra nhiều liên kết mà không nhầm với kiểm tra tồn tại

Có thể dùng Console để **liệt kê URL đã phân giải** của các liên kết. Đây là thao tác kiểm tra cấu trúc DOM, không tạo ra yêu cầu mạng:

~~~js
const links = [...document.querySelectorAll("a[href]")];

console.table(
  links.map((a) => ({
    text: a.textContent.trim(),
    writtenHref: a.getAttribute("href"),
    resolvedUrl: a.href
  }))
);
~~~

Để kiểm tra **fragment trong tài liệu hiện tại**, có thể dùng ví dụ cơ bản sau:

~~~js
const missingLocalFragments = [...document.querySelectorAll('a[href^="#"]')]
  .map((a) => ({
    text: a.textContent.trim(),
    fragment: a.getAttribute("href").slice(1)
  }))
  .filter((item) => item.fragment !== "")
  .filter((item) => !document.getElementById(item.fragment));

console.table(missingLocalFragments);
~~~

Ví dụ này cố tình đơn giản: nó xem các fragment viết trực tiếp như `#muc-tieu` trong cùng tài liệu. Nó **không** xử lý đầy đủ fragment đã mã hóa percent, ảnh hưởng của `<base>` hoặc các cách định danh URL phức tạp. Nó giúp phát hiện sai `id` phổ biến, nhưng không thay cho công cụ kiểm tra liên kết toàn diện.

### Khi cần kiểm tra cả website

Một công cụ kiểm tra liên kết ở cấp website hoặc trong quy trình CI có thể:

1. Bắt đầu từ các URL được phép kiểm tra.
2. Trích xuất `href` từ các tài liệu HTML.
3. Phân giải URL tương đối theo URL cơ sở.
4. Kiểm tra phản hồi từ các URL nội bộ và phân loại lỗi, chuyển hướng.
5. Kiểm tra fragment đối với tài liệu có thể tải và phân tích.
6. Xuất báo cáo gồm URL nguồn, URL đích và loại lỗi để tác giả sửa.

Không nên gửi yêu cầu ồ ạt đến website bên ngoài; cần giới hạn phạm vi, tốc độ và xử lý lỗi tạm thời. Một số máy chủ chặn bot hoặc yêu cầu đăng nhập, khiến trình kiểm tra tự động báo kết quả khác với người dùng thật. Phương thức `HEAD` cũng có thể không được máy chủ hỗ trợ dù `GET` hoạt động. Những kết quả như `403` hoặc `405` cần kiểm tra lại theo ngữ cảnh trước khi kết luận liên kết hỏng.

## 8. Thiết kế liên kết có thể dùng khi CSS hoặc JavaScript gặp lỗi

Một nhóm điều hướng quan trọng nên được viết bằng HTML có ngữ nghĩa, các liên kết thật, tên rõ ràng và thứ tự hợp lý:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hỗ trợ học HTML</title>
    <link rel="stylesheet" href="/assets/site.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <h1>Trung tâm hỗ trợ học HTML</h1>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/khoa-hoc/html">Khóa học HTML</a></li>
          <li><a href="/huong-dan">Hướng dẫn</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h2>Các chủ đề hỗ trợ</h2>
      <p>
        Xem <a href="/huong-dan/kiem-tra-url">
        cách kiểm tra đường dẫn</a> trước khi báo lỗi.
      </p>

      <nav aria-label="Mục lục hỗ trợ">
        <ul>
          <li><a href="#url-sai">Liên kết sai URL</a></li>
          <li><a href="#tai-that-bai">Không tải được trang</a></li>
          <li><a href="#lien-he">Liên hệ hỗ trợ</a></li>
        </ul>
      </nav>

      <section id="url-sai">
        <h2>Liên kết sai URL</h2>
        <p>
          Kiểm tra đường dẫn đã phân giải và sửa
          URL nguồn nếu nó không trỏ đúng trang.
        </p>
      </section>

      <section id="tai-that-bai">
        <h2>Không tải được trang</h2>
        <p>
          Nếu URL đúng, kiểm tra kết nối mạng và trạng thái
          phản hồi từ máy chủ.
        </p>
      </section>

      <section id="lien-he">
        <h2>Liên hệ hỗ trợ</h2>
        <p>
          Gửi thông tin lỗi qua
          <a href="mailto:hotro@example.org">email hỗ trợ</a>.
        </p>
      </section>
    </main>

    <footer>
      <p>Hướng dẫn minh họa cho người học HTML.</p>
    </footer>
  </body>
</html>
~~~

**Điểm đáng chú ý:**

- `lang="vi"` khai báo ngôn ngữ chính, `<title>` và các tiêu đề nêu rõ trang nói về gì.
- `<nav>` cung cấp vùng điều hướng có ngữ nghĩa; các `<a href>` giữ khả năng kích hoạt bằng bàn phím ngay cả khi không có JavaScript.
- Các liên kết nội trang dẫn tới `id` có thật. Không cần viết sự kiện `onclick` chỉ để cuộn đến một phần của trang.
- Tên liên kết mô tả đích như “cách kiểm tra đường dẫn”, tránh chỉ ghi “Bấm đây”.
- CSS chỉ bổ sung trình bày. Khi `/assets/site.css` bị lỗi, nội dung, liên kết và thứ tự đọc vẫn có trong HTML.
- Các route `/khoa-hoc/html`, `/huong-dan`, `/huong-dan/kiem-tra-url` và địa chỉ email trong ví dụ là **minh họa**. Website triển khai phải có các route và địa chỉ liên hệ thực tế.

### Bổ sung kiểu CSS mà không che mất liên kết

~~~css
body {
  max-width: 64rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

nav ul {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  padding-left: 1.25rem;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

CSS có thể cho một thanh điều hướng nằm ngang, nhưng khi CSS không tải, danh sách liên kết sẽ được trình duyệt thể hiện theo mặc định. Người dùng vẫn có thể đọc và điều hướng. Đừng dùng cách `display: none` cho toàn bộ menu rồi chỉ dùng JavaScript để bật lên nếu trang cần hoạt động khi script thất bại.

### Trường hợp cần mở liên kết trong tab mới

~~~html
<a
  href="https://developer.mozilla.org/en-US/docs/Web/HTML"
  target="_blank"
  rel="noopener">
  Tài liệu HTML trên MDN (mở trong tab mới)
</a>
~~~

`target="_blank"` yêu cầu mở ngữ cảnh duyệt mới; `rel="noopener"` giúp ngăn trang đích điều khiển đối tượng cửa sổ mở nó qua `window.opener`, dù nhiều trình duyệt hiện đại cũng đã xử lý mặc định cho `_blank`. Tránh tự động mở tab mới nếu không có nhu cầu rõ ràng; nếu mở, nhãn hoặc thông báo phù hợp giúp người dùng biết điều gì sẽ xảy ra.

## 9. Khi đích hỏng, người dùng nên được hỗ trợ thế nào?

Mục tiêu của kiểm tra đường dẫn là làm cho người dùng không bị mắc kẹt. Cách xử lý phụ thuộc loại lỗi:

- **Trang bị đổi URL:** cập nhật `href` ở trang nguồn; nếu bạn quản lý URL cũ và muốn giữ tương thích, cấu hình chuyển hướng phù hợp ở máy chủ.
- **Nội dung đã gỡ lâu dài:** không giữ một liên kết như thể vẫn còn bài viết. Thay bằng đích liên quan hoặc thông báo rõ ràng nội dung không còn, nếu thực sự cần.
- **Người dùng chưa đăng nhập:** cho biết cần xác thực và dẫn đến luồng đăng nhập đúng, tránh dùng thông báo chung “không tìm thấy trang” khi vấn đề là quyền truy cập.
- **Máy chủ tạm lỗi:** hiển thị thông báo dễ hiểu và cách thử lại; đừng âm thầm thay URL thành `#`.
- **Fragment sai:** sửa `href` hoặc `id` theo cấu trúc tài liệu; đảm bảo nội dung vẫn có tiêu đề để người dùng tự tìm được.
- **Nội dung chưa sẵn sàng:** trình bày là “Sắp có” hoặc không đưa vào điều hướng, thay vì tạo một liên kết giả kích hoạt được.
- **Tài nguyên ngoài không còn hoạt động:** xem có nguồn chính thức mới hoặc tài liệu thay thế đáng tin cậy; cập nhật văn bản liên kết nếu mục đích đích đến thay đổi.

Có thể tạo trang lỗi 404 riêng với tiêu đề rõ ràng, mô tả tình huống và một liên kết hoạt động về trang chủ hoặc trang tìm kiếm. Nhưng **máy chủ phải trả đúng mã trạng thái HTTP**, và trang lỗi vẫn cần HTML dễ đọc, liên kết thật. Một giao diện trông như trang 404 nhưng máy chủ trả `200` có thể gây khó cho các hệ thống kiểm tra.

### Đừng dùng JavaScript như điều kiện bắt buộc để điều hướng

Ví dụ không cần thiết:

~~~html
<!-- Tránh: nếu JS lỗi, liên kết không đưa người dùng đi đâu -->
<a href="#" onclick="location.href='/khoa-hoc/html'; return false;">
  Khóa học HTML
</a>
~~~

Thay bằng:

~~~html
<a href="/khoa-hoc/html">Khóa học HTML</a>
~~~

JavaScript có thể bổ sung theo dõi sự kiện hoặc điều hướng mượt mà cho ứng dụng, nhưng **`href` vẫn nên phản ánh URL đích thật** khi có thể. Đây là một phần của tư duy tăng cường lũy tiến (*progressive enhancement*).

## 10. Các lỗi thường gặp cần tránh

**Lỗi 1 — Xem `href="#"` là liên kết tạm “an toàn”.** Thực tế nó có thể kéo trang về đầu và khiến người dùng tưởng có trang đích. Nếu đích chưa có, dùng văn bản rõ trạng thái.

**Lỗi 2 — Nghĩ `href=""` đồng nghĩa không có `href`.** Thuộc tính rỗng vẫn có thể tạo một URL điều hướng, thường là URL tài liệu hoặc URL cơ sở hiện tại.

**Lỗi 3 — Nhầm đường dẫn bắt đầu bằng `/` với đường dẫn từ thư mục đang mở.** `/khoa-hoc` trỏ tới gốc đường dẫn của origin, còn `khoa-hoc` được phân giải tương đối.

**Lỗi 4 — Bỏ qua dấu `/` ở cuối URL cơ sở.** Cùng một `href="bai-2"` có thể cho URL đích khác giữa `/hoc/html` và `/hoc/html/`.

**Lỗi 5 — Kiểm tra chỉ bằng màu `:visited`.** Trạng thái đã truy cập không phản ánh URL hiện còn hoạt động hay không.

**Lỗi 6 — Coi mọi liên kết không mở được là HTTP 404.** Lỗi mạng, chứng chỉ, phân quyền, chuyển hướng, route máy khách và fragment sai cần cách kiểm tra khác nhau.

**Lỗi 7 — Chỉ xem `200` mà không kiểm tra nội dung.** Có những website trả 200 với trang ứng dụng rỗng hoặc thông báo “Không tìm thấy nội dung”.

**Lỗi 8 — Để URL đích phụ thuộc hoàn toàn vào sự kiện `onclick`.** Khi script không tải hoặc có lỗi, người dùng có thể mất chức năng điều hướng quan trọng.

**Lỗi 9 — Dùng tên liên kết mơ hồ.** “Xem thêm” hoặc “Tại đây” có thể không diễn đạt đích khi được đọc tách khỏi đoạn văn; nên dùng tên phù hợp với nội dung đích.

**Lỗi 10 — Tưởng một script dò liên kết đơn giản là kiểm thử toàn diện.** Kiểm tra DOM chỉ xác nhận cú pháp và một số fragment; xác nhận tài nguyên cần truy cập mạng, quyền truy cập và đôi khi quan sát giao diện sau khi tải.

## 11. Thực hành

### Bài 1 — Phân loại các mẫu liên kết

Cho các mẫu sau:

~~~html
<a>Học JavaScript</a>
<a href="">Học CSS</a>
<a href="#">Bài tập</a>
<a href="#phan-2">Phần 2</a>
<a href="/tai-lieu">Tài liệu</a>
<a href="javascript:void(0)">Chi tiết</a>
~~~

Hãy trả lời:

1. Mẫu nào **không có `href`** và không có hành vi siêu liên kết thông thường?
2. Mẫu nào có thể đưa người dùng về tài liệu hiện tại hoặc đầu trang?
3. Mẫu nào cần một `id` tương ứng để đạt mục tiêu?
4. Mẫu nào có thể hợp lệ về cú pháp nhưng vẫn dẫn đến HTTP 404?
5. Nếu “Chi tiết” là hành động mở rộng một khối nội dung tại chỗ, bạn nên dùng phần tử nào?

### Bài 2 — Tính URL đích

Giả sử tài liệu được mở tại:

~~~text
https://example.org/khoa/html/bai-1.html
~~~

Không có `<base>`. Hãy tính URL đích cho:

1. `href="bai-2.html"`
2. `href="../css/co-ban.html"`
3. `href="/gioi-thieu"`
4. `href="#cau-hoi"`
5. `href="?che-do=ngan"`

Sau đó thử lại với URL cơ sở là `https://example.org/khoa/html` (**không có dấu `/` cuối và không có tên tệp**). Mẫu `href="bai-2.html"` thay đổi như thế nào?

### Bài 3 — Gỡ lỗi một mục lục

Cho đoạn HTML:

~~~html
<nav aria-label="Mục lục">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
  </ul>
</nav>

<main>
  <h1>Bài học</h1>
  <h2 id="gioi-thieu">Giới thiệu</h2>
  <p>...</p>
  <h2 id="vi-du">Ví dụ</h2>
  <p>...</p>
  <h2 id="bai-tap">Thực hành</h2>
  <p>...</p>
</main>
~~~

Người dùng báo rằng nhấp “Thực hành” không nhảy đến phần bài tập. Hãy xác định lỗi, sửa markup và giải thích vì sao kiểm tra trạng thái HTTP có thể không tìm thấy vấn đề.

### Bài 4 — Điều tra hai lỗi khác nhau

Bạn đang thử một website có địa chỉ:

~~~text
https://example.org/hoc/html
~~~

- Liên kết “Bài 2” có `href="bai-2"`. Khi nhấp, trình duyệt chuyển đến `/hoc/bai-2` và nhận `404`, trong khi URL thực sự của bài 2 là `/hoc/html/bai-2`. Hãy giải thích vì sao URL được phân giải như vậy và đề xuất `href` ít phụ thuộc đường dẫn hiện tại hơn.
- Liên kết “Hỗ trợ” có `href="/ho-tro"` nhưng khi kích hoạt, trình duyệt báo lỗi kết nối và **không có phản hồi HTTP**. Hãy giải thích vì sao không nên kết luận ngay đây là lỗi 404.

Lưu ý: Khi điều tra, luôn đối chiếu **URL đã phân giải thật** trong DevTools; một mô tả bằng lời về đường dẫn có thể sai.

### Bài 5 — Kiểm tra trải nghiệm không CSS/JS

Tạo một trang có `<nav>` gồm ba liên kết đến các URL thật trong dự án của bạn, một liên kết bỏ qua điều hướng đến `<main>` và mục lục có hai fragment. Sau đó:

1. Chặn CSS ngoài và JavaScript trong DevTools.
2. Dùng bàn phím Tab và Enter để kích hoạt từng liên kết.
3. Kiểm tra mọi fragment có `id` thật.
4. Mở Network để xác nhận URL được yêu cầu và mã trạng thái.
5. Ghi lại lỗi do HTML sai, URL sai, máy chủ lỗi và mạng lỗi nếu gặp.

<details>
<summary><strong>Gợi ý tự đối chiếu</strong></summary>

**Bài 1:** (1) `<a>` không `href`; (2) `href=""` có thể trỏ về tài liệu/cơ sở, `href="#"` thường về đầu trang; (3) `href="#phan-2"`; (4) những URL như `/tai-lieu` vẫn có thể 404 nếu server không có route; (5) `<button type="button">` có hành vi thực hoặc `<details>`/`<summary>` khi phù hợp.

**Bài 2:** (1) `https://example.org/khoa/html/bai-2.html`; (2) `https://example.org/khoa/css/co-ban.html`; (3) `https://example.org/gioi-thieu`; (4) `https://example.org/khoa/html/bai-1.html#cau-hoi`; (5) `https://example.org/khoa/html/bai-1.html?che-do=ngan`. Nếu URL cơ sở là `https://example.org/khoa/html`, liên kết `bai-2.html` lại trỏ đến `https://example.org/khoa/bai-2.html` vì phần cuối `html` được thay thế.

**Bài 3:** `href="#thuc-hanh"` không khớp `id="bai-tap"`; đổi một trong hai để thống nhất. Có thể trang vẫn trả 200 nên lỗi này không hiện như HTTP 404.

**Bài 4:** Tại URL `https://example.org/hoc/html`, liên kết `href="bai-2"` được phân giải thành `https://example.org/hoc/bai-2`: phần cuối `html` bị thay thế vì URL cơ sở không kết thúc bằng `/`. Để đến route thực tế, có thể dùng `href="/hoc/html/bai-2"`. Nếu URL cơ sở là `https://example.org/hoc/html/`, cùng `href="bai-2"` sẽ trỏ đến `/hoc/html/bai-2`. Lỗi kết nối của “Hỗ trợ” chưa có phản hồi HTTP, vì vậy cần kiểm tra mạng/DNS/TLS hoặc máy chủ trước khi xét route.

**Bài 5:** Khi CSS/JS bị chặn, điều hướng HTML đúng vẫn sử dụng được qua `<a href>`, mục lục vẫn trỏ tới `id` và văn bản vẫn đọc được. Các đường dẫn và mã HTTP cần kiểm tra trong môi trường thực.

</details>

## Ghi nhớ

**Một liên kết đáng tin cậy có `href` đúng, tên dễ hiểu và URL đích tồn tại/hoạt động trong ngữ cảnh sử dụng.** Phân biệt rõ URL thiếu, URL rỗng, fragment sai và lỗi HTTP hoặc mạng. Trạng thái CSS như `:visited`, `:hover` hay `:focus-visible` chỉ mô tả tương tác, không xác nhận đích còn sống. Khi gỡ lỗi, hãy xem **URL cơ sở → URL đã phân giải → yêu cầu mạng → phản hồi hoặc lỗi → nội dung đích**. Giữ liên kết thật trong HTML để người dùng vẫn điều hướng được khi CSS và JavaScript tải chậm hay gặp sự cố.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The a element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)
- [WHATWG HTML Standard — Links](https://html.spec.whatwg.org/multipage/links.html)
- [WHATWG URL Standard — URL parsing](https://url.spec.whatwg.org/)
- [MDN — The a element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — Resolving relative references to a URL](https://developer.mozilla.org/en-US/docs/Web/API/URL_API/Resolving_relative_references)
- [MDN — HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)

