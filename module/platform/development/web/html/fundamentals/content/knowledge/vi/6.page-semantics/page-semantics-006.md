# `article` cho nội dung độc lập và có thể phân phối lại

Trong chương **Ngữ nghĩa trang** của **WEB_HTML**, phần tử `<article>` giúp người đọc, trình duyệt và công nghệ hỗ trợ nhận biết một đơn vị nội dung **tự thân có ý nghĩa**: bài báo, bài blog, bài đăng diễn đàn, một tin cập nhật hoặc bình luận của người dùng. Nội dung ấy có thể được trích dẫn, lưu, chia sẻ, nhúng vào một danh sách hoặc phân phối qua nguồn tin mà vẫn giữ được ý nghĩa cốt lõi. Dùng đúng `<article>` là một phần của việc xây dựng HTML có ngữ nghĩa, dễ tiếp cận và có khả năng sử dụng ngay cả khi CSS, JavaScript hoặc một tài nguyên mạng gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định khi nào nội dung đủ độc lập để dùng `<article>`.
- Phân biệt `<article>` với `<section>`, `<main>`, `<div>` và các vùng `<header>`/`<footer>`.
- Tạo bài viết có tiêu đề, tác giả, thời điểm, nội dung và liên kết cố định bằng HTML ngữ nghĩa.
- Tổ chức danh sách nhiều bài và bình luận lồng nhau một cách hợp lý.
- Kiểm tra cấu trúc DOM, khả năng truy cập và hành vi khi không có CSS/JavaScript hoặc ảnh không tải được.

## 2. Ý nghĩa của phần tử `<article>`

Theo HTML Standard, `<article>` biểu thị một nội dung **hoàn chỉnh hoặc tự chứa trong tài liệu**, về nguyên tắc có thể được phân phối hoặc tái sử dụng một cách độc lập, chẳng hạn trong bản tin tổng hợp (*syndication*). Tính độc lập ở đây là **một tiêu chí về ý nghĩa nội dung**, không phải yêu cầu kỹ thuật phải có sẵn RSS, Atom hay API.

Hãy thử đặt câu hỏi: **“Nếu tách khối này khỏi trang và đưa vào danh sách tin hoặc một liên kết chia sẻ riêng, người đọc còn hiểu nội dung chính không?”**

- **Có:** nhiều khả năng `<article>` phù hợp, ví dụ bài hướng dẫn với tiêu đề và nội dung riêng.
- **Chưa:** cân nhắc `<section>` nếu đó là một phần có chủ đề của tổng thể, hoặc `<div>` nếu chỉ cần nhóm phần tử để tạo bố cục.
- **Có thể nhưng thiếu ngữ cảnh:** bổ sung tiêu đề, thông tin nguồn hoặc đường dẫn liên quan trước khi quyết định; không cần ép mọi khối trở thành `<article>`.

`<article>` là phần tử có ngữ nghĩa, khác với một tên class CSS:

```html
<!-- Có ý nghĩa: đây là một bài viết độc lập -->
<article>
  <h2>Ba bước kiểm tra cấu trúc HTML</h2>
  <p>Kiểm tra DOCTYPE, phần tử ngữ nghĩa và liên kết.</p>
</article>

<!-- Chỉ là hộp chứa chung, chưa diễn đạt loại nội dung -->
<div class="article-card">
  <h2>Ba bước kiểm tra cấu trúc HTML</h2>
  <p>Kiểm tra DOCTYPE, phần tử ngữ nghĩa và liên kết.</p>
</div>
```

Tên class `article-card` **không làm** `<div>` trở thành một bài viết trong cây ngữ nghĩa HTML. Ngược lại, thêm CSS kiểu `article { border: 1px solid; }` không thay đổi ý nghĩa của phần tử.

### Nội dung thường phù hợp với `<article>`

| Loại nội dung | Vì sao phù hợp? | Lưu ý |
|---|---|---|
| Bài blog hoặc bài báo | Có chủ đề, tiêu đề và nội dung hoàn chỉnh. | Đặt tiêu đề rõ ràng và đường dẫn cố định nếu có. |
| Tin cập nhật trong danh sách | Mỗi tin có thể được đọc, chia sẻ riêng. | Mỗi tin là một `<article>`. |
| Bài đăng diễn đàn | Mỗi bài do người dùng gửi là một đơn vị độc lập. | Bình luận có thể là `<article>` lồng bên trong khi hợp lý. |
| Đánh giá sản phẩm của người dùng | Một nhận xét có tác giả, nội dung, ngữ cảnh riêng. | Phải giữ thông tin cần thiết để hiểu sản phẩm được đánh giá. |
| Mục nội dung trong bảng tin | Có thể trích dẫn hoặc phân phối riêng. | Phân biệt với các ô trang trí, nút hoặc bộ lọc giao diện. |

Điều đó **không** có nghĩa mọi thẻ `<li>`, mọi ô sản phẩm hoặc mọi card CSS bắt buộc là `<article>`. Quyết định dựa trên nội dung, không dựa trên hình dáng.

## 3. Cấu trúc cơ bản của một bài viết

Một `<article>` có thể gồm `<header>` giới thiệu bài, tiêu đề, thông tin xuất bản, các đoạn nội dung, và `<footer>` dành cho phần kết hoặc thông tin liên quan:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cách viết trang HTML dễ đọc</title>
</head>
<body>
  <header>
    <p>Góc kiến thức WEB_HTML</p>
  </header>

  <main>
    <article aria-labelledby="article-title">
      <header>
        <h1 id="article-title">Cách viết trang HTML dễ đọc</h1>
        <p>
          Tác giả: <span>Nhóm biên soạn</span> ·
          Xuất bản:
          <time datetime="2026-12-16">16/12/2026</time>
        </p>
      </header>

      <p>
        Trang dễ đọc cần có tiêu đề, đoạn văn và liên kết có ý nghĩa.
      </p>

      <section aria-labelledby="structure-title">
        <h2 id="structure-title">Tổ chức nội dung</h2>
        <p>Chia nội dung thành các phần có chủ đề rõ ràng.</p>
      </section>

      <footer>
        <p>
          Chủ đề: <a href="/chu-de/html">HTML</a>.
          <a href="/bai-viet/html-de-doc">Liên kết cố định đến bài viết</a>.
        </p>
      </footer>
    </article>
  </main>
</body>
</html>
```

Phân tích cấu trúc:

1. `<main>` nhận diện nội dung chính của trang; trong đó có một bài `<article>`.
2. `<article>` bọc **toàn bộ đơn vị nội dung có thể đọc riêng**.
3. `<header>` bên trong article mô tả **phần mở đầu của bài**, không phải header toàn website.
4. `<h1>` là tiêu đề của bài duy nhất trong ví dụ; `<h2>` là tiêu đề một phần bên trong.
5. `<time datetime="2026-12-16">` chứa ngày ở dạng máy đọc được theo chuẩn, đồng thời hiển thị ngày phù hợp với người đọc Việt Nam. Phần tử `<time>` không tự xác thực thời điểm xuất bản; giá trị vẫn do người tạo nội dung cung cấp.
6. `<footer>` bên trong article là phần kết của **bài viết này**, không nhất thiết là chân trang toàn bộ website.

Thuộc tính `aria-labelledby` đặt **tên có thể truy cập** cho article từ tiêu đề đã có. Điều này đặc biệt hữu ích khi trang có nhiều article để người dùng trình đọc màn hình phân biệt chúng. Bạn không cần sao chép tiêu đề vào `aria-label` nếu đã có phần tử heading phù hợp để tham chiếu.

## 4. Phân biệt `<article>`, `<section>`, `<main>` và `<div>`

| Phần tử | Câu hỏi gợi ý | Ví dụ nên dùng |
|---|---|---|
| `<article>` | Khối này có đủ ý nghĩa để đọc hoặc phân phối riêng không? | Một bài blog, một tin độc lập, một bình luận có nội dung riêng. |
| `<section>` | Đây có phải một phần có **chủ đề** trong tài liệu lớn hơn không? | “Cài đặt”, “Ví dụ”, “Câu hỏi thường gặp” của một bài hướng dẫn. |
| `<main>` | Đây có phải **nội dung chính** của trang hiện tại không? | Vùng chứa bài viết/danh sách tin, bỏ qua menu và chân trang lặp lại. |
| `<div>` | Chỉ cần nhóm phần tử vì mục đích bố cục hoặc thao tác kỹ thuật? | Khung lưới, container cho CSS, nhóm ô không có ý nghĩa riêng. |
| `<aside>` | Đây là nội dung bổ sung hoặc liên quan gián tiếp? | Giới thiệu tác giả, mục đọc thêm, hộp giải thích thuật ngữ. |

Một article **có thể chứa nhiều section**. Trong trang hiển thị nhiều bài, `<main>` có thể chứa một `<section>` “Bài viết mới” và nhiều `<article>`. Không có quy tắc “chỉ được dùng một article trên một trang”.

Ví dụ về **hai bài độc lập** trong một mục:

```html
<main>
  <h1>Tin mới về HTML</h1>

  <section aria-labelledby="news-heading">
    <h2 id="news-heading">Các bài viết gần đây</h2>

    <article aria-labelledby="post-one">
      <h3 id="post-one">
        <a href="/bai-viet/html-co-ban">HTML cơ bản là gì?</a>
      </h3>
      <p>Tìm hiểu vai trò của cấu trúc HTML trong một trang web.</p>
    </article>

    <article aria-labelledby="post-two">
      <h3 id="post-two">
        <a href="/bai-viet/the-ngu-nghia">Dùng thẻ ngữ nghĩa đúng cách</a>
      </h3>
      <p>Phân biệt article, section, main và div.</p>
    </article>
  </section>
</main>
```

Tiêu đề `<h3>` ở đây phù hợp với cách tổ chức dưới `<h1>` của trang và `<h2>` của mục. **Không dựa vào thuật toán tạo outline tự động** để bỏ qua cấp heading hoặc đặt cùng một heading level cho mọi trường hợp; chọn cấp tiêu đề theo thứ bậc thực tế của trang.

Ngược lại, một card chỉ gồm bộ lọc “Mới nhất / Phổ biến” hoặc một hàng chứa nút “Thêm vào giỏ” mà không có nội dung độc lập thì thường không phải article.

## 5. Nội dung lồng nhau: bình luận trong một bài viết

HTML cho phép `<article>` nằm trong `<article>` khác. Trường hợp điển hình là **các bình luận** gắn với bài viết; article con biểu thị một đơn vị nội dung có liên quan đến article cha. Khi phân phối hoặc trích riêng bình luận, nên giữ đủ ngữ cảnh để không đánh mất ý nghĩa.

```html
<article aria-labelledby="guide-title">
  <header>
    <h1 id="guide-title">Khi nào nên dùng article?</h1>
    <p>Giải thích cách chọn thẻ dựa trên nội dung.</p>
  </header>

  <p>Article phù hợp với nội dung có thể đọc độc lập.</p>

  <section aria-labelledby="comments-title">
    <h2 id="comments-title">Bình luận</h2>

    <article aria-labelledby="comment-1-title">
      <h3 id="comment-1-title">Ý kiến của Lan</h3>
      <p>Tôi thường dùng article cho từng bài đăng diễn đàn.</p>
      <footer>
        <p><time datetime="2026-12-16T09:30:00+07:00">09:30, 16/12/2026</time></p>
      </footer>
    </article>

    <article aria-labelledby="comment-2-title">
      <h3 id="comment-2-title">Phản hồi của Minh</h3>
      <p>Còn các phần con trong một bài, tôi dùng section.</p>
    </article>
  </section>
</article>
```

Trong ví dụ này:

- Article cha là **bài hướng dẫn**. Hai article con là **hai bình luận độc lập theo từng người viết**.
- `<section>` “Bình luận” nhóm các comment có cùng chủ đề.
- Mỗi bình luận có heading riêng để người dùng phân biệt, nhất là khi có nhiều article lồng nhau.
- `<time datetime="2026-12-16T09:30:00+07:00">` biểu thị một thời điểm có múi giờ rõ ràng; tên và ngày giờ trong ví dụ chỉ là dữ liệu minh họa.

Không phải mọi bình luận ngắn đều **bắt buộc** được bọc trong `<article>`. Có thể dùng `<li>` trong danh sách nếu đó là cách thể hiện phù hợp với cấu trúc sản phẩm. Khi dùng article lồng nhau, ưu tiên mô hình ngữ nghĩa dễ hiểu và nhãn bài/bình luận rõ ràng.

## 6. `<article>` và khả năng phân phối lại nội dung

Khả năng phân phối (*syndication*) là một **đặc tính nội dung có thể tái sử dụng**: bài viết có tiêu đề, đường dẫn riêng, phần tóm tắt và thông tin xuất bản có thể được hiển thị trong ứng dụng đọc tin hoặc trang tổng hợp. Chẳng hạn:

```text
Website gốc
└── Trang /bai-viet/html-ngu-nghia
    └── <article> Bài “HTML ngữ nghĩa” </article>

Nguồn tin RSS/Atom hoặc ứng dụng tổng hợp
└── Một mục tin: tiêu đề + URL cố định + tóm tắt
    └── Người đọc mở về bài gốc khi cần
```

Điểm cần phân biệt:

1. `<article>` **không tự xuất bản RSS/Atom** và không tự tạo nội dung nguồn tin.
2. RSS/Atom là các tài liệu có định dạng riêng; server hoặc hệ thống xuất bản cần cung cấp chúng.
3. Trên trang HTML, `<link rel="alternate" type="application/rss+xml" href="/feed.xml">` có thể giúp ứng dụng tìm thấy RSS, nhưng đó là **metadata khám phá feed**, không thay thế `<article>` trong nội dung trang.
4. Đường dẫn cố định (*permalink*) và tiêu đề có nghĩa giúp bài viết có thể được chia sẻ ngay cả khi không có feed.

Ví dụ bổ sung metadata cho một trang bài viết (giả sử feed thực sự tồn tại):

```html
<head>
  <meta charset="utf-8">
  <title>HTML ngữ nghĩa | Tạp chí Web</title>
  <link rel="alternate"
        type="application/atom+xml"
        title="Các bài viết của Tạp chí Web"
        href="/feeds/articles.atom">
</head>
```

Phần tử `<article>` vẫn nằm trong `<body>`. Trình đọc feed có thể dùng nguồn tin để hiển thị tiêu đề và đường dẫn tới bài, nhưng không thể suy ra rằng feed đã tồn tại chỉ vì tìm thấy một article. Cũng vậy, việc phân tích HTML thành DOM **không đồng nghĩa** mọi phần tử có thể đọc ngay trong một trình tổng hợp tin.

## 7. HTML ngữ nghĩa và khả năng tiếp cận

Trình duyệt có thể ánh xạ phần tử `<article>` tới vai trò truy cập (*accessible role*) `article` để công nghệ hỗ trợ nhận biết các bài. Tuy nhiên, **chỉ dùng đúng tên thẻ chưa đủ để trang dễ tiếp cận**. Hãy xem xét:

**Tiêu đề rõ ràng.** Mỗi bài nên có heading giúp người dùng nhận biết nội dung. Khi có nhiều article trên một trang, `aria-labelledby` trỏ tới heading giúp đặt tên từng article một cách nhất quán.

**Thứ bậc heading hợp lý.** Trang có một `<h1>` chung thường dùng `<h2>` cho tên các bài trong danh sách. Trang chi tiết có `<h1>` là tên bài thường dùng `<h2>` cho các section bên trong. Chọn theo vị trí và cấu trúc thật, không có quy tắc tuyệt đối rằng mọi article phải mở đầu bằng `<h1>`.

**Liên kết có ý nghĩa.** Dùng `<a href="/bai-viet/do-ctype">Tìm hiểu DOCTYPE trong HTML</a>` thay vì nhiều liên kết cùng nhãn “Xem thêm” không có ngữ cảnh. Đường dẫn phải hoạt động khi không có JavaScript.

**Thông tin con người đọc được.** Bên cạnh ngày máy đọc được trong `datetime`, hiển thị ngày ở dạng dễ hiểu. Không chỉ dựa vào biểu tượng hoặc màu sắc để truyền đạt tác giả, trạng thái hoặc danh mục bài.

**Tài nguyên dự phòng.** Ảnh cần `alt` phù hợp với mục đích. Nếu ảnh mang thông tin quan trọng, văn bản trong bài vẫn nên thể hiện những ý không thể thiếu khi ảnh không tải được. Với video hoặc âm thanh chứa nội dung cần thiết, cân nhắc phụ đề, bản ghi hoặc văn bản tương đương.

Ví dụ:

```html
<article aria-labelledby="news-title">
  <h2 id="news-title">
    <a href="/bai-viet/toi-uu-hinh-anh">Tối ưu hình ảnh cho trang web</a>
  </h2>
  <p>Ba cách giúp ảnh tải hiệu quả hơn trên kết nối chậm.</p>
  <figure>
    <img
      src="/images/tinh-trang-tai.png"
      width="640" height="360"
      loading="lazy"
      alt="Sơ đồ minh họa ba giai đoạn tải ảnh: chờ, nhận dữ liệu, hiển thị">
    <figcaption>Ba giai đoạn chính khi trình duyệt tải ảnh.</figcaption>
  </figure>
  <p>
    Trang nên luôn có phần mô tả bằng chữ để người đọc vẫn hiểu nội dung
    khi ảnh chưa sẵn sàng.
  </p>
</article>
```

Ở ví dụ này, `width` và `height` giúp trình duyệt dự trù không gian cho ảnh theo tỷ lệ, giảm dịch chuyển bố cục trong trường hợp phù hợp; `loading="lazy"` là gợi ý hoãn tải ảnh ngoài vùng hiển thị. Chúng **không thay thế** `alt`, và `alt` không thay thế toàn bộ phần diễn giải nếu hình có thông tin quan trọng.

## 8. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách xử lý |
|---|---|---|
| Dùng article làm hộp chứa mọi thành phần giao diện | Làm loãng ý nghĩa “nội dung độc lập”. | Dùng `<div>`, `<section>` hoặc phần tử phù hợp theo nội dung. |
| Dùng `<section>` cho một bài đăng hoàn chỉnh vì bài có nhiều đoạn | Không diễn đạt được đơn vị bài độc lập. | Dùng `<article>` cho toàn bài; dùng `<section>` cho các mục trong bài. |
| Đặt article cho một bộ lọc, sidebar điều hướng hoặc nút thao tác | Đây không phải một ấn phẩm độc lập. | Xem xét `<nav>`, `<aside>`, `<form>`, `<button>` hoặc `<div>`. |
| Không có heading rõ ràng trong danh sách nhiều article | Người dùng khó phân biệt các bài. | Thêm heading, cấp heading hợp lý và tên có thể truy cập khi cần. |
| Cho rằng mọi article tự xuất hiện trong RSS | HTML article không tự tạo nguồn tin. | Xuất feed tại URL riêng và khai báo metadata feed nếu sản phẩm cần tính năng đó. |
| Đặt toàn bộ website trong một article chỉ vì trang có nội dung | Mất ranh giới với menu, chân trang hoặc các chức năng toàn site. | Dùng cấu trúc trang: header, nav, main, article và footer đúng phạm vi. |
| Nhét phần giới thiệu tác giả của **toàn website** vào footer của từng article | Dễ làm người đọc hiểu đây là thông tin riêng của bài. | Đặt metadata bài trong article, thông tin chung của website ở footer trang. |
| Xem article là yêu cầu bắt buộc để SEO hoặc accessibility | Có ngữ nghĩa đúng nhưng không tự bảo đảm chất lượng tìm kiếm hay tính truy cập. | Kết hợp heading, nội dung, link, metadata và kiểm thử công nghệ hỗ trợ. |

## 9. Thực hành: thiết kế trang danh sách bài viết

**Bối cảnh:** Website học HTML có một trang “Bài viết mới” gồm hai bài: “DOCTYPE là gì?” (mô tả cách chọn chế độ hiển thị) và “Các phần tử ngữ nghĩa” (mô tả `<main>`, `<section>` và `<article>`). Mỗi bài có URL riêng, thời điểm xuất bản và đường dẫn “Đọc toàn bộ bài”. Trang còn có thanh điều hướng chung và một hộp “Lọc theo chủ đề”.

**Yêu cầu:**

1. Chọn phần tử phù hợp cho phần điều hướng, nội dung chính, nhóm các bài, từng bài và hộp lọc.
2. Viết HTML có tiêu đề trang, tiêu đề riêng cho từng bài, tóm tắt và URL cố định. Bài thứ nhất xuất bản ngày `2026-12-12`, bài thứ hai ngày `2026-12-15`.
3. Đặt tên có thể truy cập cho hai article bằng heading; bảo đảm có thể dùng liên kết khi JavaScript bị tắt.
4. Giải thích vì sao không nên bọc cả hộp lọc trong `<article>`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

Một cách triển khai:

```html
<header>
  <p>Học HTML</p>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-viet">Bài viết</a>
  </nav>
</header>

<main>
  <h1>Bài viết mới</h1>

  <form action="/bai-viet" method="get">
    <label for="chu-de">Lọc theo chủ đề</label>
    <select id="chu-de" name="topic">
      <option value="">Tất cả</option>
      <option value="html">HTML</option>
    </select>
    <button type="submit">Lọc</button>
  </form>

  <section aria-labelledby="danh-sach">
    <h2 id="danh-sach">Danh sách bài viết</h2>

    <article aria-labelledby="bai-1">
      <h3 id="bai-1">DOCTYPE là gì?</h3>
      <p>Khám phá các chế độ hiển thị của trình duyệt.</p>
      <p><time datetime="2026-12-12">12/12/2026</time></p>
      <a href="/bai-viet/doctype">Đọc bài “DOCTYPE là gì?”</a>
    </article>

    <article aria-labelledby="bai-2">
      <h3 id="bai-2">Các phần tử ngữ nghĩa</h3>
      <p>Tìm hiểu main, section và article.</p>
      <p><time datetime="2026-12-15">15/12/2026</time></p>
      <a href="/bai-viet/phan-tu-ngu-nghia">
        Đọc bài “Các phần tử ngữ nghĩa”
      </a>
    </article>
  </section>
</main>
```

Biểu mẫu lọc dùng `<form>` vì đó là chức năng tương tác; chọn `method="get"` và một nút submit giúp chức năng có thể hoạt động không phụ thuộc JavaScript **nếu** server xử lý tham số `topic`. Hai article có tiêu đề và URL khác nhau, nên có thể đọc và chia sẻ riêng.

</details>

### Tự kiểm tra trong trình duyệt

1. Mở tài liệu trong trình duyệt và kiểm tra cây DOM ở **Elements**: mỗi bài độc lập là một article bên trong vùng nội dung chính.
2. Trong **Console**, có thể chạy `document.querySelectorAll('article').length` để đếm các article; ví dụ đối chiếu có **2** article.
3. Kiểm tra heading và tên article bằng **Accessibility Tree** của Developer Tools (nếu trình duyệt có hỗ trợ).
4. Tắt CSS hoặc dùng chế độ tải mạng chậm để kiểm tra thứ tự đọc: tiêu đề, tóm tắt, ngày và đường dẫn phải vẫn rõ ràng.
5. Tắt JavaScript rồi thử các liên kết. Với biểu mẫu lọc, xác minh server nhận `GET /bai-viet?topic=html` và trả về kết quả phù hợp; HTML tự nó không thực hiện thuật toán lọc.

## 10. Ghi nhớ và tham khảo

- **`<article>` biểu thị một đơn vị nội dung độc lập**; khả năng trích dẫn hay phân phối riêng là phép thử tốt để quyết định.
- `<section>` chia một tài liệu thành các chủ đề; `<main>` nhận diện nội dung chính; `<div>` nhóm nội dung không có ngữ nghĩa chuyên biệt.
- Có thể có nhiều article trong một trang hoặc article lồng nhau, như bài đăng và bình luận; nên có tiêu đề và tên truy cập rõ ràng.
- Article **không tự tạo RSS/Atom**, không tự bảo đảm SEO và không thay thế quy trình kiểm tra accessibility.
- Cấu trúc HTML tốt cần đứng vững khi ảnh hoặc script thất bại: cung cấp nội dung chữ, liên kết có `href`, `alt` phù hợp và thứ tự đọc hợp lý.

Tài liệu tham khảo: [HTML Standard – The `article` element](https://html.spec.whatwg.org/multipage/sections.html#the-article-element) và [MDN – `<article>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/article).
