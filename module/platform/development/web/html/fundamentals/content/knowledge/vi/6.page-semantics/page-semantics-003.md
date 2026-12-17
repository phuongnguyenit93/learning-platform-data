# `main` và vùng nội dung chính của trang

> **Chương:** Ngữ nghĩa trang  
> **Trọng tâm:** Phần tử `<main>` xác định nội dung chính, đặc trưng của một tài liệu HTML. Dùng đúng phần tử này giúp người đọc và công nghệ hỗ trợ nhận ra nơi bắt đầu nội dung quan trọng, đồng thời tạo cấu trúc ổn định khi CSS, JavaScript hoặc tài nguyên khác tải chậm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `<main>` mang ngữ nghĩa gì và vai trò *main landmark* trong khả năng tiếp cận.
2. Xác định ranh giới giữa nội dung chính của trang với điều hướng, thông tin thương hiệu và chân trang dùng chung.
3. Đặt `<main>` hợp lệ trong cấu trúc HTML cùng `<header>`, `<nav>`, `<article>`, `<section>`, `<aside>` và `<footer>`.
4. Giải thích vì sao một trang nên có một vùng `<main>` đang hiện hữu và vì sao `<main>` không tự động thay thế tiêu đề hoặc dàn ý nội dung.
5. Tạo liên kết “Bỏ qua điều hướng” (*skip link*) để đến nội dung chính bằng bàn phím.
6. Thiết kế trang vẫn đọc và điều hướng được nếu CSS hoặc JavaScript không hoạt động.
7. Phát hiện, sửa các lỗi phổ biến khi dùng `<main>` và tự kiểm tra cấu trúc trên trình duyệt.

## 1. “Nội dung chính” nghĩa là gì?

Mỗi trang web thường có hai nhóm thông tin:

- **Thông tin chung, lặp lại:** logo, tên website, các liên kết điều hướng toàn trang, menu tài khoản, chân trang, thông tin liên hệ dùng chung.
- **Thông tin đặc trưng của tài liệu đang mở:** bài học, bài viết, kết quả tìm kiếm, thông tin một khóa học, biểu mẫu đăng ký hoặc danh sách sản phẩm mà người dùng muốn xem.

Phần tử HTML `<main>` đánh dấu nhóm thứ hai: **nội dung chủ đạo trong phần `<body>` của tài liệu**. Nội dung nằm trong `<main>` phải liên quan trực tiếp đến chủ đề hoặc chức năng chính của trang.

Ví dụ với nền tảng học HTML:

| Trang đang mở | Nội dung thích hợp bên trong `<main>` | Nội dung thường ở ngoài `<main>` |
| --- | --- | --- |
| Trang bài học | Tên bài, mục tiêu, giải thích, ví dụ HTML, bài tập | Logo nền tảng, menu khóa học chung, bản quyền |
| Trang tìm kiếm | Ô tìm kiếm nếu là chức năng chính, bộ lọc kết quả, danh sách kết quả | Điều hướng toàn website, đăng nhập toàn cục |
| Trang chi tiết khóa học | Tên khóa học, mô tả, đề cương, nút đăng ký khóa đó | Liên kết điều hướng toàn hệ thống, chính sách chung |
| Trang đăng ký | Hướng dẫn nhập liệu, biểu mẫu và trạng thái gửi | Menu thương hiệu, liên kết trợ giúp chung đặt ở chân trang |
| Trang báo lỗi 404 | Thông báo không tìm thấy, gợi ý trở lại các trang liên quan | Header và footer dùng chung nếu có |

**Câu hỏi để quyết định:** “Nếu người dùng mở trực tiếp URL này, phần nào là thứ họ đến để đọc hoặc làm?” Phần ấy thường thuộc `<main>`.

Điều này không có nghĩa `<main>` chỉ được chứa văn bản hoặc chỉ được chứa một `<article>`. Nó có thể chứa tiêu đề, hình ảnh, bảng, biểu mẫu, video, các vùng bổ trợ liên quan và điều khiển tương tác phục vụ mục đích chính của trang.

## 2. Một tài liệu có `<main>` được tổ chức như thế nào?

Xem cấu trúc điển hình:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML ngữ nghĩa | Nền tảng học tập</title>
  </head>
  <body>
    <header>
      <p>Nền tảng học tập</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Học HTML ngữ nghĩa</h1>
      <p>Tìm hiểu cách tạo tài liệu có cấu trúc dễ hiểu.</p>

      <section aria-labelledby="muc-tieu">
        <h2 id="muc-tieu">Mục tiêu bài học</h2>
        <ul>
          <li>Phân biệt cấu trúc và trình bày.</li>
          <li>Chọn phần tử HTML đúng ngữ nghĩa.</li>
        </ul>
      </section>

      <section aria-labelledby="vi-du">
        <h2 id="vi-du">Ví dụ thực hành</h2>
        <p>Tạo phần tử main để đánh dấu nội dung chủ đạo.</p>
      </section>
    </main>

    <footer>
      <p>Thông tin chung của nền tảng học tập.</p>
    </footer>
  </body>
</html>
~~~

Với trang này, ta có thể hình dung cây DOM ở mức khái quát:

~~~text
html
├── head
│   ├── meta
│   └── title
└── body
    ├── header
    │   ├── p
    │   └── nav
    ├── main#noi-dung-chinh
    │   ├── h1
    │   ├── p
    │   ├── section
    │   └── section
    └── footer
~~~

Trong ví dụ:

- `<header>` giới thiệu khu vực đầu trang; `<nav>` nhóm liên kết điều hướng toàn website.
- `<main>` bao quanh nội dung riêng của bài “Học HTML ngữ nghĩa”.
- `<section>` chia nội dung chính thành các nhóm theo chủ đề, mỗi nhóm có tiêu đề.
- `<footer>` chứa thông tin chung ở cuối trang.
- `id="noi-dung-chinh"` tạo đích để liên kết có thể nhảy trực tiếp tới vùng chính. Tên `id` có thể chọn khác, nhưng phải khớp chính xác ở mọi nơi tham chiếu.

Phần tử `<main>` tự mang ngữ nghĩa của vùng nội dung chính. Không cần đặt `class="main"` hay `role="main"` để trình duyệt hiểu đó là `<main>`. Có thể thêm `class` nếu cần tạo kiểu CSS.

## 3. `<main>` giúp gì cho người sử dụng công nghệ hỗ trợ?

Trong mô hình khả năng tiếp cận của trình duyệt, `<main>` thường tương ứng với **landmark có vai trò `main`**. *Landmark* là điểm mốc có tên loại rõ ràng, giúp người dùng công nghệ hỗ trợ tìm và chuyển nhanh đến những vùng quan trọng.

Hãy tưởng tượng một trang có logo, menu với 20 liên kết và nhiều nút ở đầu trang. Nếu chỉ đọc tuần tự từ đầu mỗi lần mở trang, người dùng trình đọc màn hình phải đi qua rất nhiều nội dung lặp lại trước khi đến bài học. Khi trang đánh dấu vùng chính bằng `<main>`, người dùng có thể dùng cơ chế điều hướng theo landmark do công nghệ hỗ trợ cung cấp để chuyển tới nội dung chính nhanh hơn.

Một số landmark HTML thường gặp:

| Phần tử / vai trò thông dụng | Landmark thường được ánh xạ | Mục đích |
| --- | --- | --- |
| `<header>` ở cấp trang | `banner` | Phần giới thiệu đầu trang |
| `<nav>` | `navigation` | Nhóm liên kết điều hướng |
| `<main>` | `main` | Nội dung chủ đạo của tài liệu |
| `<aside>` | `complementary` trong nhiều ngữ cảnh | Thông tin bổ trợ liên quan |
| `<footer>` ở cấp trang | `contentinfo` | Thông tin cuối trang |
| `<section>` có tên truy cập | `region` trong các trường hợp phù hợp | Một vùng nội dung được gắn nhãn |

Các vai trò không chỉ phụ thuộc tên thẻ: ví dụ, `<header>` hoặc `<footer>` nằm trong các ngữ cảnh lồng nhau có thể **không** mang vai trò banner/contentinfo toàn trang. Với `<section>`, nhãn có thể được cung cấp bằng tiêu đề liên kết qua `aria-labelledby` khi cần tạo vùng được đặt tên.

### 3.1. `<main>` không tự tạo khả năng truy cập hoàn chỉnh

Chọn phần tử đúng là nền tảng tốt, nhưng trang vẫn cần:

1. **Thứ bậc tiêu đề dễ hiểu:** `<h1>` cho tên nội dung, `<h2>` cho các mục chính, `<h3>` cho mục con khi cần.
2. **Nhãn cho điều khiển:** `<label>` nối với `<input>`, tên liên kết có nghĩa, nút có nội dung hoặc nhãn phù hợp.
3. **Thứ tự DOM hợp lý:** trình đọc màn hình và người dùng bàn phím có thể đọc, di chuyển qua nội dung theo trật tự có ý nghĩa.
4. **Trạng thái focus nhìn thấy:** người dùng bàn phím cần biết phần tử nào đang nhận focus.
5. **Nội dung thay thế:** hình ảnh mang thông tin cần `alt` phù hợp; video có lời nói quan trọng cần phụ đề.

`<main>` cung cấp **landmark**; tiêu đề, nhãn và các phần tử ngữ nghĩa khác cung cấp cấu trúc **bên trong** landmark đó. Hai cấp này bổ sung cho nhau.

### 3.2. Có cần `role="main"` hoặc `aria-label` không?

Trong tài liệu HTML thông thường, cách đúng và đơn giản nhất là:

~~~html
<main>
  <h1>Trang bài học</h1>
</main>
~~~

Không cần viết:

~~~html
<!-- Thừa role, dù thông thường không làm đổi ý nghĩa -->
<main role="main">
  <h1>Trang bài học</h1>
</main>
~~~

`role="main"` là vai trò **ngầm định** của `<main>`. Nếu gặp một hệ thống cũ thật sự không thể sử dụng thẻ `<main>`, `<div role="main">` có thể cung cấp landmark, nhưng không phải lựa chọn ưu tiên cho HTML mới.

Một trang thông thường chỉ có một landmark `main` đang sử dụng, vì vậy thường không cần `aria-label` cho `<main>`. Nếu thêm nhãn, hãy bảo đảm nhãn hữu ích và không lặp vô nghĩa. Không nên thêm ARIA chỉ để “làm cho HTML ngữ nghĩa hơn”.

## 4. Quy tắc đặt `<main>`: vị trí và số lượng

### 4.1. Thường chỉ có một `<main>` đang được hiển thị

Một tài liệu HTML nên có **một vùng nội dung chính đang hoạt động**. Theo quy tắc của HTML, không được có nhiều phần tử `<main>` không có thuộc tính `hidden` trong cùng tài liệu. Vì vậy, mô hình dễ bảo trì nhất là **một `<main>` duy nhất** chứa nội dung riêng của trang:

~~~html
<body>
  <header>...</header>
  <nav aria-label="Điều hướng chính">...</nav>

  <main>
    <h1>Nội dung trang hiện tại</h1>
    <p>...</p>
  </main>

  <footer>...</footer>
</body>
~~~

Đừng chia một trang thành hai vùng `<main>` chỉ vì giao diện có hai cột:

~~~html
<!-- Không phù hợp: có hai main cùng hiện hữu. -->
<main>
  <h1>Chi tiết khóa học</h1>
</main>
<main>
  <h2>Tài liệu cần tải</h2>
</main>
~~~

Thay vào đó, đặt hai khu vực trong **cùng một `<main>`**:

~~~html
<main>
  <h1>Chi tiết khóa học</h1>
  <section aria-labelledby="tai-lieu">
    <h2 id="tai-lieu">Tài liệu cần tải</h2>
    <p><a href="/tai-lieu/html">Mở tài liệu HTML</a></p>
  </section>
</main>
~~~

Quy tắc cho phép có một số `<main hidden>` phục vụ những tình huống hiển thị thay thế, nhưng cách này dễ phát sinh hai vùng chính nếu script quản lý trạng thái sai. Với ứng dụng đổi màn hình trong một tài liệu, giữ **một `<main>` cố định** và thay đổi nội dung bên trong thường rõ ràng hơn. Không cần tạo một `<main>` mới mỗi khi hiển thị một hộp thoại hoặc panel.

### 4.2. `<main>` không được nằm dưới các phần tử nào?

Phần tử `<main>` **không được là hậu duệ** (*descendant*) của `<article>`, `<aside>`, `<footer>`, `<header>` hoặc `<nav>`.

Ví dụ sai:

~~~html
<!-- Sai quan hệ lồng nhau: main nằm trong header. -->
<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
  </nav>
  <main>
    <h1>Bài học HTML</h1>
  </main>
</header>
~~~

Sửa thành:

~~~html
<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
  </nav>
</header>

<main>
  <h1>Bài học HTML</h1>
</main>
~~~

Một vấn đề khác là đặt `<main>` trong `<article>`:

~~~html
<!-- Sai: main nằm bên trong article. -->
<article>
  <main>
    <h1>Thông báo mới</h1>
  </main>
</article>
~~~

Sửa:

~~~html
<main>
  <article>
    <h1>Thông báo mới</h1>
    <p>Thông báo dành cho học viên lớp HTML.</p>
  </article>
</main>
~~~

Ở cách đúng, `<main>` xác định **vùng chính của tài liệu**, còn `<article>` xác định **đơn vị nội dung có thể tồn tại tương đối độc lập**. Bạn có thể có nhiều bài viết `<article>` trong cùng một `<main>`, chẳng hạn trang danh sách tin tức.

### 4.3. `<main>` không phải phần tử phân chia dàn ý

`<main>` không phải là *sectioning content* theo cách `<article>`, `<aside>`, `<nav>` hoặc `<section>` được phân loại. Nó **không tự tạo ra một tiêu đề** và không tự xác định cấp `<h1>`/`<h2>`.

~~~html
<main>
  <h1>Hướng dẫn học HTML</h1>
  <section>
    <h2>Chuẩn bị</h2>
    <p>Mở trình duyệt và trình soạn thảo mã.</p>
  </section>
  <section>
    <h2>Thực hành</h2>
    <p>Tạo trang có nội dung chính rõ ràng.</p>
  </section>
</main>
~~~

Đây là cấu trúc dễ hiểu vì tiêu đề được viết theo quan hệ nội dung. Nếu chỉ dùng `<main>` mà bỏ tiêu đề, người đọc vẫn biết vùng chính ở đâu qua landmark, nhưng có thể không biết nội dung vùng ấy nói về gì.

## 5. Phân biệt `<main>` với `<header>`, `<nav>`, `<article>`, `<section>` và `<aside>`

Một cách kiểm tra hữu ích là dựa trên **mục đích nội dung**, không dựa trên vị trí trái/phải, kích thước hay màu nền.

| Phần tử | Câu hỏi chọn phần tử | Ví dụ |
| --- | --- | --- |
| `<main>` | Đây có phải nội dung/chức năng chủ đạo, đặc trưng của trang đang mở không? | Toàn bộ bài học hiện tại |
| `<header>` | Đây có phải phần mở đầu của trang hoặc một vùng nội dung không? | Logo và tiêu đề mở đầu trang |
| `<nav>` | Đây có phải nhóm liên kết điều hướng quan trọng không? | Menu chính, mục lục nội bộ |
| `<article>` | Đây có phải đơn vị nội dung độc lập, có thể đọc hoặc phân phối riêng không? | Bài viết, thông báo, bình luận |
| `<section>` | Đây có phải một nhóm nội dung theo chủ đề, thường có tiêu đề không? | Mục “Mục tiêu học tập” |
| `<aside>` | Đây có phải nội dung bổ trợ liên quan đến vùng xung quanh không? | Ghi chú, giải thích thêm, liên kết tham khảo |
| `<footer>` | Đây có phải thông tin kết thúc của trang hoặc một vùng nội dung không? | Bản quyền, tài liệu liên quan cuối bài |

**Trường hợp dễ nhầm:** một mục lục của *riêng bài học hiện tại* có thể là `<nav>` **bên trong** `<main>`, vì nó phục vụ trực tiếp nội dung chính. Ngược lại, menu điều hướng toàn website thường nằm ngoài `<main>` vì nó lặp lại ở nhiều trang.

~~~html
<header>
  <nav aria-label="Điều hướng website">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Danh sách bài học</a>
  </nav>
</header>

<main>
  <h1>Tìm hiểu cấu trúc trang</h1>

  <nav aria-label="Mục lục bài học">
    <a href="#khai-niem">Khái niệm</a>
    <a href="#thuc-hanh">Thực hành</a>
  </nav>

  <section id="khai-niem">
    <h2>Khái niệm</h2>
    <p>main đánh dấu nội dung chủ đạo của tài liệu.</p>
  </section>

  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>Thử tạo một trang HTML với một vùng main.</p>
  </section>
</main>
~~~

Hai vùng `<nav>` có tên phân biệt giúp công nghệ hỗ trợ định vị đúng menu cần dùng. `<nav>` ở đây không thay thế vai trò của `<main>`.

## 6. Tạo liên kết “Bỏ qua điều hướng” (*skip link*)

`<main>` cung cấp landmark cho công nghệ hỗ trợ, nhưng người dùng **chỉ dùng bàn phím** cũng cần một con đường dễ dàng để tránh các nhóm liên kết lặp lại ở đầu trang. Giải pháp phổ biến là đặt một liên kết ở đầu `<body>`, trỏ đến `id` của `<main>`.

### 6.1. HTML tối thiểu, sử dụng được khi không có JavaScript

~~~html
<body>
  <a href="#noi-dung-chinh">Bỏ qua điều hướng, đến nội dung chính</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/khoa-hoc">Khóa học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="noi-dung-chinh" tabindex="-1">
    <h1>Hướng dẫn sử dụng HTML</h1>
    <p>Đây là nội dung mà người đọc muốn đến.</p>
  </main>
</body>
~~~

Khi nhấn **Tab** từ đầu tài liệu, người dùng có thể gặp liên kết bỏ qua điều hướng ngay trước menu. Nhấn **Enter** để đi đến vị trí `#noi-dung-chinh`. Thuộc tính `tabindex="-1"` cho phép `<main>` nhận focus trong những cơ chế điều hướng/chuyển focus thích hợp mà không đưa nó vào thứ tự Tab thông thường. Việc trình duyệt chuyển focus trực tiếp khi kích hoạt liên kết fragment có thể khác nhau theo môi trường; cần kiểm tra bằng bàn phím trên trình duyệt mục tiêu.

**Lưu ý:** `tabindex="-1"` là một trợ giúp có thể dùng trong mẫu skip link, không phải thuộc tính bắt buộc của mọi `<main>`. Nếu chỉ cần landmark và không có yêu cầu focus cụ thể, `<main>` có thể không cần `tabindex`.

### 6.2. Giấu liên kết bằng CSS khi chưa focus, nhưng luôn giữ khả năng truy cập

Không cần ẩn hẳn skip link khỏi người dùng. Nhiều giao diện đặt liên kết ở ngoài vùng nhìn thấy và **làm hiện rõ khi nó nhận focus**:

~~~html
<style>
  .skip-link {
    position: absolute;
    left: -9999px;
    top: 0;
  }

  .skip-link:focus {
    left: 1rem;
    top: 1rem;
    z-index: 1000;
    padding: 0.75rem 1rem;
    background: white;
    color: black;
    outline: 3px solid currentColor;
  }
</style>

<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng
</a>
~~~

Ở trạng thái focus, liên kết có vị trí, màu nền và đường viền rõ ràng. Nếu CSS **không tải**, liên kết vẫn hiện như liên kết HTML bình thường và vẫn có thể kích hoạt. Không nên dùng `display: none` hoặc `visibility: hidden` cho skip link ở trạng thái chờ, vì chúng có thể làm liên kết không nhận focus theo cách mong muốn.

### 6.3. Kiểm tra đúng luồng bàn phím

1. Tải lại trang và bắt đầu từ đầu tài liệu.
2. Nhấn **Tab**: skip link phải nhận focus và có dấu hiệu nhìn thấy rõ.
3. Nhấn **Enter**: vị trí đọc/cuộn phải chuyển đến vùng `<main>`.
4. Nhấn **Tab** tiếp: kiểm tra focus tiếp tục theo trật tự hợp lý trong vùng chính.
5. Tắt CSS rồi thử lại: liên kết vẫn có nội dung rõ và đích `id` vẫn tồn tại.
6. Dùng trình đọc màn hình (nếu có) để kiểm tra landmark `main` được nhận diện cùng các vùng `navigation` liên quan.

Nếu skip link nhảy đến sai vùng, thường cần kiểm tra `href="#noi-dung-chinh"` có khớp **chính xác** với `id="noi-dung-chinh"` không, `id` có bị lặp không và phần tử đích có đang bị `hidden` hay không.

## 7. `<main>` và nội dung có thể tương tác

Vùng chính không chỉ chứa những đoạn chữ. Nếu nhiệm vụ chủ đạo của trang là đăng ký khóa học, **biểu mẫu đăng ký thuộc `<main>`**:

~~~html
<main id="noi-dung-chinh">
  <h1>Đăng ký học HTML</h1>
  <p>Nhập thông tin để đăng ký nhận lịch học.</p>

  <form action="/dang-ky" method="post">
    <div>
      <label for="ho-ten">Họ và tên</label>
      <input id="ho-ten" name="hoTen" type="text"
             autocomplete="name" required>
    </div>

    <div>
      <label for="email">Email</label>
      <input id="email" name="email" type="email"
             autocomplete="email" required>
    </div>

    <button type="submit">Gửi đăng ký</button>
  </form>
</main>
~~~

Sự có mặt của `<main>` không tự sửa những lỗi biểu mẫu. Cần thêm:

- `<label for="...">` khớp với `id` của ô nhập để người dùng hiểu và thao tác dễ dàng.
- `name` để dữ liệu trường được gửi theo biểu mẫu.
- Kiểu trường phù hợp, ví dụ `type="email"`, và kiểm tra dữ liệu ở cả trình duyệt lẫn máy chủ.
- Nút `type="submit"` có tên rõ; không thay thế bằng một `<div>` gắn sự kiện click.

Đường dẫn `/dang-ky` là ví dụ: để gửi dữ liệu thật, **máy chủ phải có xử lý tương ứng**. Nếu JavaScript tải lỗi, việc gửi biểu mẫu HTML cơ bản vẫn có thể hoạt động khi phía máy chủ hỗ trợ.

Khi dùng script để thêm kiểm tra tương tác, hãy duy trì thứ tự focus và thông báo lỗi rõ ràng. Bổ sung chức năng không nên làm mất các liên kết hoặc điều khiển chuẩn của HTML.

## 8. Tài liệu, DOM và khả năng hoạt động khi tài nguyên tải chậm

Trình duyệt nhận mã HTML, phân tích thành các nút trong **DOM (Document Object Model)** rồi kết hợp với CSS, JavaScript và các tài nguyên khác để trình bày trang. Phần tử `<main>` là một nút trong DOM và mang ngữ nghĩa riêng ngay từ mã đánh dấu.

Đoạn mã:

~~~html
<main id="noi-dung-chinh">
  <h1>Học HTML</h1>
  <p>Chọn phần tử đúng ý nghĩa trước khi tạo kiểu.</p>
</main>
~~~

cho phép truy cập qua JavaScript:

~~~js
const vungChinh = document.querySelector("main");
console.log(vungChinh?.id); // "noi-dung-chinh"
~~~

Nhưng script **không cần chạy** để trình duyệt nhận ra `<main>` và hiển thị đoạn văn trong HTML.

| Tình huống | Điều `<main>` góp phần bảo đảm | Điều cần làm thêm |
| --- | --- | --- |
| CSS tải chậm hoặc không tải | Nội dung có cấu trúc và thứ tự đọc có nghĩa vẫn nằm trong HTML | Viết tiêu đề, đoạn văn, danh sách, liên kết rõ ràng; không phụ thuộc CSS để “tạo” nội dung thiết yếu |
| JavaScript bị lỗi | Landmark và nội dung đã có sẵn trong HTML vẫn tồn tại | Chức năng chính như điều hướng hoặc gửi biểu mẫu cần HTML/đường xử lý phù hợp |
| Hình ảnh không tải | `<main>` vẫn giữ vùng nội dung chính và văn bản liên quan | Viết `alt` phù hợp cho hình ảnh truyền tải thông tin |
| Mạng chậm | Trình duyệt có thể phân tích HTML dần khi nhận dữ liệu | Đưa thông tin quan trọng vào HTML và tránh trì hoãn vô lý |
| Nội dung được thay bằng JavaScript | Có thể giữ cùng một landmark `<main>` ổn định | Quản lý tiêu đề, focus và thông báo trạng thái mới hợp lý |

**Giới hạn:** `<main>` không tự cải thiện tốc độ mạng, không ngăn script chặn quá trình phân tích, và không bảo đảm dữ liệu được tải bằng API sẽ xuất hiện nếu API lỗi. Nó cung cấp cấu trúc và ngữ nghĩa bền vững khi **nội dung tương ứng có mặt trong tài liệu HTML**.

### Khi xây dựng ứng dụng một trang (SPA)

Trong ứng dụng chuyển giữa nhiều màn hình mà không tải lại tài liệu, nên giữ **một `<main>` ổn định** rồi cập nhật nội dung bên trong nó. Sau khi chuyển màn hình, ứng dụng cần cập nhật tiêu đề trang và cân nhắc chuyển focus tới tiêu đề hoặc điểm bắt đầu nội dung mới, thay vì để người dùng công nghệ hỗ trợ không biết trang đã thay đổi.

Không nên thay đổi `<main>` bằng cách sao chép thêm một `<main>` mới mỗi lần điều hướng. Với thông báo đang tải, có thể cung cấp trạng thái thích hợp, và với chức năng thiết yếu cần có phương án xử lý lỗi hoặc dự phòng.

## 9. Những cách dùng sai và cách sửa

### Sai lầm 1: Đổi tên `<div>` thành lớp `main` và nghĩ đã có landmark

~~~html
<!-- Lớp CSS không tạo ra ngữ nghĩa main. -->
<div class="main">
  <h1>Bài học</h1>
</div>
~~~

Sửa thành:

~~~html
<main>
  <h1>Bài học</h1>
</main>
~~~

Tên lớp chỉ phục vụ việc chọn phần tử trong CSS/JavaScript; nó không làm `<div>` trở thành landmark `main`.

### Sai lầm 2: Bao toàn bộ trang trong `<main>`

~~~html
<!-- Không phù hợp: điều hướng chung và footer chung nằm trong main. -->
<main>
  <header>
    <nav aria-label="Điều hướng chính">...</nav>
  </header>
  <h1>Chi tiết bài học</h1>
  <footer>Thông tin chung</footer>
</main>
~~~

Không phải mọi `<header>` hoặc `<footer>` đều bắt buộc nằm ngoài `<main>`; một `<article>` bên trong `<main>` có thể có header/footer **riêng cho bài viết**. Vấn đề ở ví dụ trên là **toàn bộ giao diện chung** được đưa vào vùng nội dung chính, khiến ranh giới landmark không còn phản ánh chức năng của trang.

Sửa:

~~~html
<header>
  <nav aria-label="Điều hướng chính">...</nav>
</header>
<main>
  <h1>Chi tiết bài học</h1>
</main>
<footer>Thông tin chung</footer>
~~~

### Sai lầm 3: Đặt `<main>` vào mỗi `<article>`

~~~html
<!-- Sai: nhiều main và còn lồng trong article. -->
<article>
  <main><h2>Tin thứ nhất</h2></main>
</article>
<article>
  <main><h2>Tin thứ hai</h2></main>
</article>
~~~

Sửa:

~~~html
<main>
  <h1>Tin tức mới</h1>
  <article>
    <h2>Tin thứ nhất</h2>
    <p>Nội dung tin thứ nhất.</p>
  </article>
  <article>
    <h2>Tin thứ hai</h2>
    <p>Nội dung tin thứ hai.</p>
  </article>
</main>
~~~

### Sai lầm 4: Có `<main>` nhưng không có tiêu đề nội dung

~~~html
<main>
  <div class="chu-to">Khóa HTML cơ bản</div>
  <p>Học về cấu trúc HTML.</p>
</main>
~~~

Sửa:

~~~html
<main>
  <h1>Khóa HTML cơ bản</h1>
  <p>Học về cấu trúc HTML.</p>
</main>
~~~

Chữ lớn tạo bằng CSS không thay cho tiêu đề có ngữ nghĩa. `<main>` cho biết vùng chính **ở đâu**, `<h1>` cho biết nội dung chính **nói về điều gì**.

### Sai lầm 5: Ẩn vùng chính nhưng không có cách mở

~~~html
<main hidden>
  <h1>Nội dung bài học</h1>
  <p>Thông tin quan trọng.</p>
</main>
~~~

Nếu script chịu trách nhiệm bỏ thuộc tính `hidden` không chạy, người dùng sẽ không đọc được nội dung. Khi mục tiêu là một tài liệu giáo dục vẫn hữu dụng nếu tải chậm hoặc lỗi, nên để nội dung chính **có thể đọc ngay trong HTML**, chỉ thay đổi trạng thái bằng JavaScript khi tính năng đã khởi tạo an toàn.

## 10. Một trang mẫu có ngữ nghĩa và đường truy cập rõ ràng

Đây là ví dụ hoàn chỉnh tập trung vào một `<main>`, có điều hướng toàn trang, skip link, mục lục bài học và nội dung chính đọc được khi không có JavaScript:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Hướng dẫn sử dụng phần tử main trong HTML.">
    <title>Vùng nội dung chính trong HTML</title>
    <style>
      .skip-link {
        position: absolute;
        left: -9999px;
        top: 0;
      }

      .skip-link:focus {
        left: 1rem;
        top: 1rem;
        padding: 0.75rem;
        z-index: 1000;
        background: white;
        color: black;
        outline: 3px solid black;
      }
    </style>
  </head>
  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng
    </a>

    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng website">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
        <a href="/ho-tro">Hỗ trợ</a>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Vùng nội dung chính trong HTML</h1>
      <p>Tìm hiểu cách dùng main để xác định nội dung quan trọng.</p>

      <nav aria-label="Mục lục bài học">
        <a href="#ly-thuyet">Lý thuyết</a>
        <a href="#thuc-hanh">Thực hành</a>
      </nav>

      <article>
        <h2 id="ly-thuyet">Lý thuyết</h2>
        <p>Phần tử main đánh dấu nội dung chính của tài liệu.</p>

        <section aria-labelledby="vi-du">
          <h3 id="vi-du">Ví dụ</h3>
          <p>Đặt tiêu đề, văn bản và các nhóm nội dung trong main.</p>
        </section>

        <section aria-labelledby="thuc-hanh">
          <h3 id="thuc-hanh">Thực hành</h3>
          <ol>
            <li>Tạo một tài liệu HTML có tiêu đề rõ ràng.</li>
            <li>Đặt duy nhất một vùng main đang hiển thị.</li>
            <li>Kiểm tra liên kết bỏ qua điều hướng bằng bàn phím.</li>
          </ol>
        </section>
      </article>
    </main>

    <footer>
      <p>Thông tin chung của nền tảng học HTML.</p>
    </footer>
  </body>
</html>
~~~

**Những điều nên tự kiểm tra trên mẫu này:**

- `<header>`, `<nav>` chung và `<footer>` nằm ngoài `<main>`.
- Trang có đúng một `<main>`; mã định danh của nó khớp với liên kết skip.
- Có `<h1>` nêu chủ đề của trang; các tiêu đề thấp hơn phản ánh thứ bậc nội dung.
- `<article>` là bài học tương đối độc lập; `<section>` chia thành các nhóm theo chủ đề.
- Các liên kết dùng `href` thật; không phụ thuộc sự kiện JavaScript để điều hướng.
- CSS chỉ tăng khả năng nhìn thấy skip link khi focus; nếu CSS bị lỗi, liên kết vẫn có thể sử dụng.

## 11. Thực hành và tự đối chiếu

### Bài A — Phân chia đúng vùng trang

Bạn đang xây dựng trang **“Bài tập HTML cơ bản”** có:

1. Logo và các liên kết “Trang chủ”, “Khóa học” dùng chung toàn website.
2. Tiêu đề “Bài tập HTML cơ bản”, đoạn giới thiệu và danh sách ba yêu cầu thực hành.
3. Một liên kết tới tài liệu chuẩn bị tại `/tai-lieu/chuan-bi`.
4. Thông tin bản quyền dùng chung ở cuối trang.
5. Một skip link đưa bàn phím đến nội dung bài tập.

Hãy phác thảo tài liệu HTML có `<header>`, `<nav>`, `<main>`, `<footer>`, `<h1>`, `<ol>`, `<a>` và `id`/`href` khớp nhau. Giải thích phần nào là nội dung chính và vì sao.

### Bài B — Tìm và sửa lỗi cấu trúc

Cho đoạn mã:

~~~html
<header>
  <main>
    <nav>
      <a href="/">Trang chủ</a>
    </nav>
  </main>
</header>

<article>
  <main>
    <div class="tieu-de">Hướng dẫn học HTML</div>
    <p>Nội dung bài học.</p>
  </main>
</article>
~~~

Hãy tìm ít nhất **ba vấn đề** liên quan đến vị trí `<main>`, số lượng vùng chính và cấu trúc tiêu đề. Sau đó viết lại với **một** `<main>`.

### Bài C — Đánh giá khả năng tiếp cận

Một trang có `<main>` nhưng không có skip link. Menu điều hướng chính đứng đầu trang với 30 liên kết. Một người dùng bàn phím phải đi qua tất cả các liên kết đó trước khi đến bài học.

Trả lời:

1. `<main>` giúp ích theo cách nào? Vì sao chỉ có `<main>` chưa giải quyết triệt để vấn đề này?
2. Nên đặt skip link ở đâu và trỏ đến đâu?
3. Làm thế nào bảo đảm skip link vẫn có thể sử dụng khi CSS hoặc JavaScript không chạy?

<details>
<summary>Đáp án tham khảo — mở sau khi tự làm</summary>

**Bài A:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Bài tập HTML cơ bản</title>
  </head>
  <body>
    <a href="#bai-tap">Bỏ qua điều hướng</a>

    <header>
      <p>Nền tảng học tập</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main id="bai-tap" tabindex="-1">
      <h1>Bài tập HTML cơ bản</h1>
      <p>Hãy thực hiện các bước sau:</p>
      <ol>
        <li>Tạo tài liệu HTML có phần head và body.</li>
        <li>Thêm tiêu đề và đoạn văn có ngữ nghĩa.</li>
        <li>Kiểm tra cấu trúc bằng trình duyệt.</li>
      </ol>
      <p><a href="/tai-lieu/chuan-bi">Đọc tài liệu chuẩn bị</a></p>
    </main>

    <footer>
      <p>Thông tin bản quyền của nền tảng.</p>
    </footer>
  </body>
</html>
~~~

Phần tiêu đề, yêu cầu và tài liệu phục vụ bài tập thuộc `<main>` vì là nội dung người dùng đến trang để đọc và làm. Logo, điều hướng và bản quyền chung thuộc vùng ngoài `<main>`.

**Bài B:** Hai `<main>` cùng hiện hữu; một nằm dưới `<header>`, một nằm dưới `<article>` (đều không phù hợp). Dòng `<div class="tieu-de">` cũng không mang ngữ nghĩa tiêu đề. Sửa:

~~~html
<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
  </nav>
</header>

<main>
  <article>
    <h1>Hướng dẫn học HTML</h1>
    <p>Nội dung bài học.</p>
  </article>
</main>
~~~

**Bài C:** `<main>` tạo landmark để công nghệ hỗ trợ chuyển nhanh đến vùng chính. Nó không tự thêm một liên kết mà bàn phím có thể Tab đến, do đó skip link có ích cho người dùng chỉ dùng bàn phím. Đặt liên kết ở đầu `<body>` và cho `href` trỏ đến `id` của `<main>`. Dùng liên kết HTML thật, cung cấp dấu hiệu focus rõ ràng, và tránh phụ thuộc JavaScript để thực hiện chuyển hướng.

</details>

## 12. Câu hỏi tự kiểm tra

1. `<main>` xác định **vùng nội dung gì** trong tài liệu HTML?
2. Vì sao menu chung của cả website thường nên đặt ngoài `<main>`?
3. Một trang có thể đặt nhiều `<article>` trong một `<main>` không?
4. Tại sao không nên đặt `<main>` bên trong `<header>` hoặc `<article>`?
5. Vì sao `class="main"` không thay thế được phần tử `<main>`?
6. `<main>` và `<h1>` giải quyết hai nhiệm vụ khác nhau như thế nào?
7. Skip link giúp ích cho nhóm người dùng nào, và vì sao vẫn cần nó khi đã có landmark `main`?
8. `tabindex="-1"` trên đích skip link có tác dụng gì?
9. Nếu JavaScript không tải, nội dung chính và các liên kết HTML có còn hoạt động không? Điều kiện cần là gì?
10. Khi ứng dụng cập nhật nội dung của một trang mà không tải lại, cần lưu ý gì về landmark, tiêu đề và focus?

## 13. Ghi nhớ

`<main>` đánh dấu **nội dung chủ đạo, đặc trưng của trang hiện tại**. Với HTML ngữ nghĩa, vùng này là landmark `main` hỗ trợ người dùng công nghệ hỗ trợ điều hướng đến nơi có thông tin quan trọng. Một tài liệu nên duy trì **một vùng `<main>` đang được trình bày**, tránh lồng nó trong `<article>`, `<aside>`, `<header>`, `<footer>` hoặc `<nav>`.

`<main>` không thay thế `<h1>`, `<section>` hoặc `<article>`, và bản thân nó không tự bảo đảm bàn phím có đường đi tắt. Hãy kết hợp **cấu trúc có ngữ nghĩa, thứ bậc tiêu đề đúng, skip link có đích rõ ràng và điều khiển HTML chuẩn**. Đặt nội dung quan trọng ngay trong HTML giúp trang vẫn đọc được khi CSS hoặc JavaScript tải chậm hay gặp lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — The main element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-main-element)
- [MDN — `<main>`: The Main element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/main)
- [W3C WAI — Landmark Regions](https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/)
- [W3C WAI — Bypass Blocks (WCAG 2.4.1)](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html)
