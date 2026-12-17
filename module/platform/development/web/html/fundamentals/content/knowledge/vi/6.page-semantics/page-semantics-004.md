# nav cho nhóm điều hướng quan trọng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích phần tử `<nav>` trong HTML dùng để nhóm **các liên kết điều hướng quan trọng** và tạo *navigation landmark* cho công nghệ hỗ trợ.
- Chọn đúng chỗ dùng `<nav>` trong điều hướng chính, mục lục nội dung, đường dẫn phân cấp (*breadcrumb*) và phân trang; biết khi nào chỉ cần một liên kết hoặc danh sách thông thường.
- Phân biệt vai trò của `<nav>` với `<header>`, `<main>`, `<aside>`, `<footer>`, `<section>` và biểu mẫu tìm kiếm.
- Đặt tên rõ ràng cho nhiều vùng `<nav>` bằng nhãn hiển thị hoặc thuộc tính ARIA, biểu thị trang hiện tại bằng `aria-current="page"`.
- Tạo điều hướng có thứ tự đọc hợp lý, hoạt động bằng bàn phím, vẫn truy cập được khi CSS hoặc JavaScript không tải.
- Kiểm tra cây DOM, các landmark và thao tác điều hướng thực tế trong trình duyệt.

Trong chương **Ngữ nghĩa trang** của module **WEB_HTML**, mục tiêu là xây dựng tài liệu HTML **đúng ngữ nghĩa và dễ tiếp cận**. Điều này phù hợp với phạm vi module: tổ chức cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện và hiểu cách trình duyệt phân tích tài liệu thành DOM, tải tài nguyên để trang vẫn sử dụng được trên mạng chậm hoặc khi gặp lỗi. Bài này tập trung vào một phần tử mang ý nghĩa rất cụ thể trong cấu trúc trang: **`<nav>` dành cho nhóm điều hướng quan trọng**.

## 1. `<nav>` là gì và có ích gì?

`<nav>` biểu diễn một **khu vực của trang chứa các liên kết điều hướng**, có thể dẫn đến trang khác trong website hoặc đến một phần ngay trong tài liệu hiện tại. Về mặt ngữ nghĩa, nó dùng cho **những nhóm liên kết có vai trò điều hướng đáng kể**, chẳng hạn:

- Điều hướng chính giữa các khu vực lớn của một website.
- Mục lục liên kết đến các phần của một bài viết hoặc tài liệu dài.
- Đường dẫn phân cấp từ trang chủ đến trang hiện tại.
- Các liên kết chuyển trang trong danh sách kết quả.

Ví dụ ngắn:

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>
</nav>
~~~

Trình duyệt phân tích `<nav>` thành một phần tử trong **DOM** như các phần tử HTML khác. Về khả năng tiếp cận, `<nav>` mặc định mang vai trò ARIA **`navigation`**, thuộc loại *landmark* (mốc cấu trúc). Nhiều trình đọc màn hình hỗ trợ liệt kê các landmark để người dùng di chuyển nhanh giữa các vùng quan trọng của trang.

**Điểm then chốt:** `<nav>` giúp xác định **nhóm liên kết có mục đích gì**. Nó không tự tạo thanh ngang, menu thả xuống hay nút mở/đóng; các hình thức đó phụ thuộc CSS và, khi thực sự cần, JavaScript.

### Không phải liên kết nào cũng cần `<nav>`

Ví dụ trong một đoạn văn:

~~~html
<p>
  Xem thêm
  <a href="/tai-lieu/html">tài liệu HTML</a>
  để hiểu các phần tử ngữ nghĩa.
</p>
~~~

Đây là một liên kết trong nội dung. Không cần bọc nó bằng `<nav>`. Tương tự, một nhóm liên kết ngắn về bản quyền, điều khoản hoặc chính sách ở cuối trang **không mặc nhiên** là khu điều hướng quan trọng.

Cách đọc ý nghĩa một thành phần:

> Nếu bỏ màu sắc, đường viền và bố cục, người đọc có còn nhận ra đây là **một tập hợp liên kết giúp họ định hướng và đi đến các khu vực quan trọng** không? Nếu có, `<nav>` thường phù hợp.

Hãy xét vai trò của cả nhóm trong **ngữ cảnh trang cụ thể**, không quyết định chỉ vì nhóm có nhiều thẻ `<a>`.

## 2. `<nav>` khác các phần tử cấu trúc trang như thế nào?

Trang HTML thường có nhiều vùng ngữ nghĩa:

| Phần tử | Ý nghĩa chính | Ví dụ điển hình |
| --- | --- | --- |
| `<header>` | Phần giới thiệu của một trang hoặc một vùng nội dung. | Logo, tên website, tiêu đề bài viết. |
| **`<nav>`** | Một khu vực có các **liên kết điều hướng quan trọng**. | Thanh điều hướng chính, mục lục, breadcrumb. |
| `<main>` | Nội dung chính, đặc trưng của tài liệu; thông thường có một vùng chính hiện diện. | Bài học, nội dung trang sản phẩm. |
| `<aside>` | Nội dung bổ sung, có liên hệ gián tiếp với nội dung xung quanh. | Ghi chú, thông tin liên quan, thanh bên. |
| `<section>` | Một phần nội dung theo chủ đề, thường có tiêu đề. | Phần “Câu hỏi thường gặp”. |
| `<footer>` | Thông tin chân trang hoặc chân của một vùng nội dung. | Tác giả, bản quyền, liên hệ. |

Các phần tử có thể **lồng nhau khi phù hợp**. Ví dụ, `<nav>` thường nằm trong `<header>`, nhưng không bắt buộc:

~~~html
<header>
  <p><a href="/">Học Web</a></p>

  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/html">HTML</a></li>
      <li><a href="/css">CSS</a></li>
      <li><a href="/javascript">JavaScript</a></li>
    </ul>
  </nav>
</header>

<main id="noi-dung">
  <h1>Học HTML có ngữ nghĩa</h1>
  <p>...</p>
</main>

<footer>
  <p>© Nền tảng học tập</p>
</footer>
~~~

`<header>` mô tả vùng đầu, `<nav>` mô tả **nhóm liên kết điều hướng**, còn `<main>` chứa nội dung chính. Cùng là liên kết, logo có thể nằm trong header và không cần một `<nav>` riêng nếu không thuộc một nhóm điều hướng.

Một khu điều hướng theo chủ đề cũng có thể xuất hiện trong `<aside>` hoặc trong phần chính của tài liệu, ví dụ mục lục một bài dài:

~~~html
<aside>
  <nav aria-labelledby="related-heading">
    <h2 id="related-heading">Chủ đề liên quan</h2>
    <ul>
      <li><a href="/html/links">Liên kết HTML</a></li>
      <li><a href="/html/forms">Biểu mẫu HTML</a></li>
    </ul>
  </nav>
</aside>
~~~

Như vậy, `<nav>` không nhất thiết chỉ xuất hiện một lần hoặc chỉ nằm ở đầu trang.

## 3. Chọn `<nav>` cho những nhóm điều hướng nào?

### 3.1. Điều hướng chính

Đây là tập hợp liên kết thể hiện cấu trúc khu vực lớn của website. Nó thường được dùng trên nhiều trang và giúp người dùng trả lời câu hỏi **“Tôi có thể đi đến khu vực nào?”**.

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/hoc">Học tập</a></li>
    <li><a href="/thu-vien">Thư viện</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
~~~

Cấu trúc `<ul>` phù hợp vì thứ tự liên kết ở đây thường không phải là dữ liệu có thứ tự bắt buộc. Không cần thêm `role="navigation"` vì `<nav>` đã có vai trò ngầm định đó.

### 3.2. Mục lục của một tài liệu dài

Một bài có nhiều phần được hưởng lợi từ mục lục liên kết đến `id` trong cùng tài liệu:

~~~html
<nav aria-labelledby="toc-heading">
  <h2 id="toc-heading">Mục lục bài học</h2>
  <ol>
    <li><a href="#khai-niem">Khái niệm</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
  </ol>
</nav>

<main>
  <h1>Ngữ nghĩa của HTML</h1>

  <section id="khai-niem">
    <h2>Khái niệm</h2>
    <p>...</p>
  </section>

  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>...</p>
  </section>

  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>...</p>
  </section>
</main>
~~~

Khi bấm `href="#vi-du"`, trình duyệt dùng mảnh URL (*fragment*) để tìm phần tử có `id="vi-du"` trong DOM và chuyển đến vị trí đó. Điều hướng nội trang hoạt động bằng **khả năng gốc của HTML**; không cần JavaScript.

`<ol>` thích hợp nếu các mục phản ánh trình tự logic của tài liệu. Tuy nhiên, danh sách mục lục không nhất thiết phải dùng `<ol>` nếu thứ tự không mang ý nghĩa quan trọng.

### 3.3. Đường dẫn phân cấp (breadcrumb)

Breadcrumb giúp người dùng nhận biết vị trí của trang trong cấu trúc website:

~~~html
<nav aria-label="Đường dẫn trang">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/hoc">Học tập</a></li>
    <li><a href="/hoc/html">HTML</a></li>
    <li aria-current="page">Ngữ nghĩa của nav</li>
  </ol>
</nav>
~~~

Tại đây:

- `<ol>` biểu diễn **trình tự phân cấp** từ cấp cao đến trang hiện tại.
- `aria-current="page"` đánh dấu mục đang là **trang hiện tại**. Thuộc tính này hỗ trợ công nghệ tiếp cận nhận biết vị trí trong tập hợp.
- Mục hiện tại có thể là văn bản không có liên kết; nếu vẫn dùng `<a href>`, thuộc tính `aria-current="page"` có thể đặt trên liên kết đó.
- `aria-label="Đường dẫn trang"` cho người dùng phân biệt breadcrumb với điều hướng chính.

Dấu phân cách như `/` hoặc `>` chỉ là yếu tố trình bày. Nếu thêm bằng CSS, nên nghĩ đến cách trình đọc màn hình công bố ký tự; có thể dùng dấu trang trí riêng với `aria-hidden="true"` khi cần.

### 3.4. Điều hướng phân trang

Nếu kết quả được chia thành nhiều URL trang, `<nav>` cho biết đây là khu chuyển trang:

~~~html
<nav aria-label="Các trang kết quả">
  <ul>
    <li><a href="/tim-kiem?q=html&page=1">Trang 1</a></li>
    <li>
      <a href="/tim-kiem?q=html&page=2" aria-current="page">
        Trang 2
      </a>
    </li>
    <li><a href="/tim-kiem?q=html&page=3">Trang 3</a></li>
  </ul>
</nav>
~~~

Các `href` phải dẫn đến **URL thực** phục vụ kết quả tương ứng. Chỉ đổi màu số trang bằng JavaScript mà không có liên kết hoạt động sẽ làm mất chức năng cơ bản khi script lỗi.

Lưu ý: khi điều hướng là một **hành động thay đổi trạng thái tại chỗ** mà không có đích URL, `<button>` có thể phù hợp hơn `<a>`. Khi đó hãy đánh giá lại xem cả nhóm có thực sự là vùng điều hướng hay là một bộ điều khiển tương tác.

## 4. Nhiều `<nav>` trên một trang: đặt tên rõ ràng

`<nav>` tạo landmark điều hướng. Nếu chỉ có một khu `<nav>` dễ nhận biết, đôi khi tên bổ sung không bắt buộc. Nhưng khi trang có **nhiều khu điều hướng**, hãy đặt **tên riêng ngắn, mô tả chức năng** để người dùng công nghệ hỗ trợ phân biệt:

~~~html
<header>
  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/hoc">Học tập</a></li>
    </ul>
  </nav>
</header>

<nav aria-label="Đường dẫn trang">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li aria-current="page">HTML</li>
  </ol>
</nav>

<main>
  <h1>HTML</h1>

  <nav aria-labelledby="chapters-heading">
    <h2 id="chapters-heading">Các chương trong bài</h2>
    <ul>
      <li><a href="#nen-tang">Nền tảng</a></li>
      <li><a href="#thuc-hanh">Thực hành</a></li>
    </ul>
  </nav>

  <section id="nen-tang">
    <h2>Nền tảng</h2>
    <p>...</p>
  </section>

  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>...</p>
  </section>
</main>
~~~

Hai cách đặt tên thông dụng:

| Cách | Khi nào nên dùng? | Ví dụ |
| --- | --- | --- |
| `aria-label="..."` | Khu điều hướng không có tiêu đề hiển thị phù hợp. | `<nav aria-label="Điều hướng chính">` |
| `aria-labelledby="id-tieu-de"` | Đã có tiêu đề hiển thị nên dùng chính tiêu đề đó. | `<nav aria-labelledby="chapters-heading">` cùng `<h2 id="chapters-heading">` |

Ưu tiên dùng **tiêu đề hiện hữu** qua `aria-labelledby` nếu nó phù hợp; cách này giảm khả năng tên nhìn thấy và tên công nghệ hỗ trợ bị lệch nhau. Không cần đặt tên quá dài hoặc lặp thêm từ “điều hướng” theo cách máy đọc đã thông báo vai trò navigation.

Khi hai vùng `<nav>` có **cùng chức năng và bộ liên kết giống nhau** (ví dụ điều hướng chính được lặp lại), có thể dùng cùng tên nhất quán. Khi chức năng khác nhau, tên phải khác nhau: “Điều hướng chính”, “Mục lục bài học”, “Đường dẫn trang”, “Các trang kết quả”.

### `aria-current` mô tả vị trí hiện tại

`aria-current` hữu ích với một tập hợp liên kết hoặc mục:

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/hoc" aria-current="page">Học tập</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
~~~

Khi muốn diễn đạt **đây là trang hiện tại**, dùng `aria-current="page"`. Không dùng `aria-selected="true"` như một cách thay thế tùy tiện: `aria-selected` dành cho các mẫu widget có vai trò hỗ trợ tương ứng, chẳng hạn tab. Trong một nhóm điều hướng, thông thường chỉ nên có **một mục** được đánh dấu là trang hiện tại ở cùng cấp quan hệ.

**ARIA bổ sung ngữ nghĩa, không tạo hành vi:** `aria-current` không tự cập nhật đường dẫn khi điều hướng và không tự tô màu. Ứng dụng cần xuất ra trạng thái chính xác; CSS có thể dựa vào thuộc tính để làm nổi bật:

~~~css
nav a[aria-current="page"] {
  font-weight: 700;
  text-decoration-thickness: 0.15em;
}
~~~

Không bỏ dấu hiệu vị trí hiện tại hoàn toàn vào màu sắc; chữ đậm, gạch chân hoặc mô tả rõ ràng hỗ trợ nhiều nhóm người dùng hơn.

## 5. Ví dụ hoàn chỉnh: một trang học tập có nhiều vùng điều hướng

Ví dụ sau gồm điều hướng chính, đường dẫn phân cấp, mục lục liên kết nội trang và liên kết chuyển bài. HTML có đủ nội dung cơ bản để sử dụng khi CSS hoặc JavaScript không sẵn sàng.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ngữ nghĩa HTML | Học Web</title>
    <link rel="stylesheet" href="/assets/styles.css">
  </head>

  <body>
    <a class="skip-link" href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <p class="site-name"><a href="/">Học Web</a></p>

      <nav aria-label="Điều hướng chính">
        <ul class="site-links">
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
          <li><a href="/ho-tro">Hỗ trợ</a></li>
        </ul>
      </nav>
    </header>

    <nav aria-label="Đường dẫn trang">
      <ol class="breadcrumbs">
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/khoa-hoc">Khóa học</a></li>
        <li><a href="/khoa-hoc/html">HTML</a></li>
        <li aria-current="page">Ngữ nghĩa trang</li>
      </ol>
    </nav>

    <main id="noi-dung" tabindex="-1">
      <article>
        <h1>Ngữ nghĩa trang trong HTML</h1>
        <p>
          Tìm hiểu cách phân chia các khu vực để nội dung dễ
          đọc, dễ điều hướng và dễ tiếp cận.
        </p>

        <nav aria-labelledby="toc-title">
          <h2 id="toc-title">Trong bài này</h2>
          <ol>
            <li><a href="#vai-tro">Vai trò của phần tử</a></li>
            <li><a href="#thuc-hanh">Ví dụ thực hành</a></li>
          </ol>
        </nav>

        <section id="vai-tro">
          <h2>Vai trò của phần tử</h2>
          <p>
            Các phần tử HTML cho biết ý nghĩa và mối quan hệ
            giữa các phần nội dung.
          </p>
        </section>

        <section id="thuc-hanh">
          <h2>Ví dụ thực hành</h2>
          <p>
            Hãy dùng bàn phím để mở các liên kết trong mục lục.
          </p>
        </section>
      </article>

      <nav aria-label="Chuyển bài học">
        <ul>
          <li><a href="/bai-hoc/truoc">Bài trước</a></li>
          <li><a href="/bai-hoc/tiep">Bài tiếp theo</a></li>
        </ul>
      </nav>
    </main>

    <footer>
      <p>© Học Web. Nội dung dành cho mục đích học tập.</p>
    </footer>
  </body>
</html>
~~~

**Giải thích cấu trúc:**

1. `<!doctype html>`, `lang="vi"`, `<meta charset>`, `<title>` và viewport tạo nền tảng tài liệu rõ ràng cho trình duyệt và công nghệ hỗ trợ.
2. Liên kết **“Bỏ qua điều hướng”** nằm ở đầu body, đưa người dùng bàn phím đến `#noi-dung` mà không cần nhấn Tab qua toàn bộ liên kết ở header.
3. Điều hướng chính, breadcrumb, mục lục và chuyển bài có **các mục đích khác nhau**, nên mỗi `<nav>` có tên mô tả khác nhau.
4. Breadcrumb có danh sách theo thứ tự và đánh dấu chính xác mục “Ngữ nghĩa trang” là trang hiện tại. Liên kết “Khóa học” trong thanh điều hướng chính là đường dẫn đến một **trang cha**, nên không gắn `aria-current="page"` cho nó. Chỉ đánh dấu trang hiện tại tại nơi trạng thái đó đúng với URL và cấu trúc điều hướng thực tế.
5. Mục lục dùng `href="#vai-tro"` và `href="#thuc-hanh"`, tương ứng với `id` đích trong tài liệu.
6. Tên `<nav>` của mục lục đến từ tiêu đề hiển thị “Trong bài này”; không cần lặp lại một nhãn ARIA khác.
7. Không có JavaScript trong ví dụ. Các liên kết là URL thật, có thể mở trực tiếp, sao chép, lưu dấu trang và dùng với bàn phím.

### CSS bổ sung nhưng không quyết định ngữ nghĩa

Có thể tạo tệp `/assets/styles.css`:

~~~css
body {
  max-width: 72rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

.site-links,
.breadcrumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  padding: 0;
  list-style: none;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

.skip-link {
  position: absolute;
  left: -10000px;
  top: auto;
}

.skip-link:focus {
  position: static;
}

nav a[aria-current="page"] {
  font-weight: bold;
}
~~~

CSS trên chủ yếu thay đổi bố cục, khoảng cách, trạng thái lấy nét và cách biểu thị mục hiện tại. Nếu stylesheet tải lỗi `404` hoặc mạng quá chậm, **thứ tự đọc, liên kết, mục lục và landmark vẫn nằm trong HTML**. Do đó người dùng không mất toàn bộ điều hướng chỉ vì CSS không tải.

Trong ứng dụng thực, phải kiểm tra rằng đường dẫn `href` và các URL của ví dụ đã được máy chủ phục vụ. Một liên kết đúng cú pháp nhưng dẫn đến trang không tồn tại vẫn là lỗi về chức năng.

## 6. Chọn liên kết hay nút? Có cần JavaScript để điều hướng không?

Trong vùng `<nav>`, lựa chọn phổ biến là **liên kết** vì mục đích là chuyển tới URL hoặc phần của tài liệu:

~~~html
<a href="/chuong-2">Sang chương 2</a>
<a href="#tai-lieu">Đến phần tài liệu</a>
~~~

Dùng **nút** cho một hành động thay đổi trạng thái trong giao diện:

~~~html
<button type="button" aria-expanded="false" aria-controls="menu-links">
  Mở danh sách điều hướng
</button>
~~~

Nút chỉ có ý nghĩa là cơ chế **mở/đóng** nhóm liên kết; khi click nó không tự mở/đóng. Muốn dùng mô hình này cần lập trình JavaScript đúng trạng thái `aria-expanded`, trạng thái hiển thị, thao tác bàn phím và vị trí lấy nét. Đừng tạo một nút có hình dáng liên kết chỉ để “đi đến trang khác” nếu `<a href>` đã làm tốt việc đó.

Nếu cần điều hướng gọn trên màn hình nhỏ, trước tiên có thể để danh sách liên kết **tự xuống dòng bằng CSS** như ví dụ trên. Nếu thật sự cần đóng/mở, một lựa chọn đơn giản là sử dụng `<details>` và `<summary>` để tận dụng hành vi gốc của HTML:

~~~html
<nav aria-label="Điều hướng chính">
  <details open>
    <summary>Danh sách chuyên mục</summary>
    <ul>
      <li><a href="/tin-tuc">Tin tức</a></li>
      <li><a href="/huong-dan">Hướng dẫn</a></li>
      <li><a href="/lien-he">Liên hệ</a></li>
    </ul>
  </details>
</nav>
~~~

`open` giúp danh sách mở sẵn khi trang tải, người dùng có thể đóng/mở qua `<summary>` ở trình duyệt hỗ trợ. Việc đặt liên kết vào vùng thu gọn có thể khiến chúng không hiện trong thứ tự Tab lúc đóng; người dùng vẫn cần nhận ra điều khiển mở danh sách. Với điều hướng chính, cân nhắc **giữ các liên kết hiển thị** để không tạo thêm thao tác cho người dùng.

**Không tự thêm `role="menu"` cho `<nav>`.** Trong ARIA, `menu` và `menuitem` mô tả một dạng widget tương tác có quy tắc bàn phím và quản lý focus riêng. Danh sách liên kết website thông thường chỉ cần `<nav>`, `<ul>` và `<a>`.

## 7. Điều hướng, khả năng tiếp cận và trường hợp tải chậm

HTML đúng ngữ nghĩa giúp trình duyệt và công nghệ hỗ trợ có cấu trúc rõ ràng trước khi các tài nguyên bổ sung hoàn tất tải.

### 7.1. Bàn phím và trạng thái lấy nét

- Dùng liên kết có `href` để người dùng có thể di chuyển bằng **Tab** và kích hoạt bằng **Enter**.
- Duy trì thứ tự DOM hợp lý; CSS có thể đổi vị trí trực quan nhưng không nên làm thứ tự Tab trở nên khó đoán.
- Đảm bảo trạng thái lấy nét hiện rõ, ví dụ bằng `:focus-visible`, và có đủ tương phản.
- Tránh các phần tử giả liên kết như `<span onclick="...">` hoặc `<div>` thay cho `<a>`: chúng không có sẵn các hành vi bàn phím, vai trò và tương tác của liên kết.
- Nếu trang có rất nhiều liên kết điều hướng trước nội dung, thêm liên kết bỏ qua đến `<main>`.

### 7.2. Tên liên kết phải diễn đạt đích đến

Trong cùng một khu điều hướng, các nhãn như “Xem”, “Bấm đây”, “Chi tiết” dễ gây nhầm lẫn. Nên dùng:

~~~html
<nav aria-label="Tài liệu tham khảo">
  <ul>
    <li><a href="/huong-dan/html">Hướng dẫn HTML</a></li>
    <li><a href="/huong-dan/css">Hướng dẫn CSS</a></li>
    <li><a href="/huong-dan/javascript">Hướng dẫn JavaScript</a></li>
  </ul>
</nav>
~~~

Tên liên kết rõ ràng giúp người đọc nhìn thấy văn bản cũng như người dùng duyệt danh sách liên kết qua công nghệ hỗ trợ. Nếu liên kết chỉ có biểu tượng, cần cung cấp tên truy cập có nghĩa; đừng dựa hoàn toàn vào hình dạng biểu tượng.

### 7.3. CSS, JavaScript và mạng có thể gặp lỗi

| Tình huống | Điều hướng HTML tốt nên duy trì | Cần kiểm tra thêm |
| --- | --- | --- |
| CSS không tải | Các `<nav>`, danh sách và `<a href>` vẫn có trong DOM và người dùng có thể kích hoạt liên kết. | Thứ tự nội dung khi không có kiểu có hợp lý không? |
| JavaScript không tải | Các liên kết điều hướng thông thường vẫn dẫn đến URL thật. | Có đang giấu toàn bộ danh sách rồi chỉ mở bằng JS không? |
| Mạng chậm | Văn bản liên kết sẵn trong phản hồi HTML có thể hiển thị và thao tác sớm. | Tài nguyên ngoài có chặn hiển thị không cần thiết không? |
| Một URL đích lỗi | Nhóm điều hướng vẫn có cấu trúc nhưng riêng đích đó có thể không dùng được. | Trình duyệt có báo `404`, `500` hay lỗi mạng không? |
| Người dùng dùng trình đọc màn hình | Mốc navigation và tên vùng giúp định hướng. | Nhiều `<nav>` có tên dễ phân biệt và liên kết đọc dễ hiểu không? |

Trong DevTools, cây **Elements/Inspector** cho thấy `<nav>` và các nút con trong DOM. Trình duyệt còn có bảng **Accessibility** hoặc trình xem cây tiếp cận để xác nhận vai trò `navigation` và tên truy cập từ `aria-label`/`aria-labelledby`. Công cụ **Network** giúp kiểm tra stylesheet, script và URL đích; **Console** hữu ích nếu một menu cần JS và gặp lỗi.

## 8. Lỗi thường gặp và cách sửa

### Lỗi 1 — Bọc mọi liên kết bằng `<nav>`

~~~html
<!-- Không cần thêm nav cho một liên kết trong đoạn văn -->
<p>Đọc <a href="/quy-dinh">quy định sử dụng</a> trước khi đăng ký.</p>
~~~

Lạm dụng `<nav>` tạo ra quá nhiều landmark, khiến việc điều hướng theo landmark kém hữu ích. Chỉ đánh dấu **những nhóm điều hướng quan trọng**.

### Lỗi 2 — Coi `<nav>` là công cụ để căn menu ngang

~~~html
<!-- Nav vẫn có cùng ý nghĩa dù không có CSS -->
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/hoc">Học tập</a></li>
    <li><a href="/bai-viet">Bài viết</a></li>
  </ul>
</nav>
~~~

Muốn hiển thị ngang hãy dùng CSS. Không thay `<nav>` bằng `<div>` chỉ vì hai phần tử có thể được tạo kiểu giống nhau.

### Lỗi 3 — Nhiều khu điều hướng đều tên “Menu”

Tên “Menu” không đủ mô tả nếu có điều hướng chính, điều hướng trong khóa học và phân trang. Đặt theo **vai trò cụ thể** như “Điều hướng chính”, “Mục lục bài học”, “Các trang kết quả”.

### Lỗi 4 — Mục hiện tại chỉ khác màu

Nếu trang hiện tại chỉ được tô màu khác, người dùng khó nhận diện khi không phân biệt được màu sắc. Cân nhắc kết hợp `aria-current="page"` với một dấu hiệu trực quan khác, ví dụ chữ đậm hoặc gạch chân.

### Lỗi 5 — Dùng `href="#"` cho mọi liên kết

`href="#"` thường chỉ nhảy về đầu trang; nó không thay thế cho URL đích thật. Nếu một mục điều hướng chưa có trang đích, cần thiết kế hành vi phù hợp thay vì để liên kết giả có vẻ hoạt động.

### Lỗi 6 — Menu phụ thuộc hoàn toàn vào script

Nếu danh sách liên kết bị giấu từ HTML và chỉ được tạo khi JS chạy, lỗi script có thể làm người dùng không thể điều hướng. Cân nhắc xuất sẵn liên kết trong HTML, chỉ tăng cường hành vi tương tác khi cần.

## 9. Thực hành

### Bài 1 — Có nên dùng `<nav>` không?

Hãy quyết định có dùng `<nav>` trong những trường hợp sau và giải thích:

1. Thanh liên kết “Trang chủ — Khóa học — Blog — Liên hệ” xuất hiện trên toàn website.
2. Cụm một liên kết “Đọc điều khoản sử dụng” trong đoạn văn.
3. Mục lục 12 mục liên kết đến từng phần của một tài liệu dài.
4. Một nhóm ba nút “Đậm — Nghiêng — Gạch chân” trong trình soạn thảo văn bản.
5. Dãy liên kết “Trang 1 — Trang 2 — Trang 3” chuyển trang kết quả tìm kiếm.
6. Ba liên kết nhỏ trong footer dẫn đến các thông tin pháp lý, không đóng vai trò nhóm điều hướng chính trên website.

### Bài 2 — Sửa markup

Đoạn HTML sau có hai `<nav>` không có tên phân biệt, dùng liên kết giả và không đánh dấu trang hiện tại:

~~~html
<nav>
  <a href="#">Trang chủ</a>
  <a href="#">Bài học</a>
</nav>

<nav>
  <a href="#">1</a>
  <a href="#">2</a>
  <a href="#">3</a>
</nav>
~~~

Hãy chỉnh thành một khu điều hướng chính và một khu phân trang. Giả sử ứng dụng có URL `/`, `/bai-hoc` và `/bai-hoc?page=1` đến `/bai-hoc?page=3`; người dùng đang xem **trang kết quả số 2** ở khu vực Bài học.

Yêu cầu: có tên vùng khác nhau, `href` thật, danh sách liên kết, mục phân trang hiện tại có `aria-current="page"`.

### Bài 3 — Thử với trình duyệt

Dùng ví dụ ở mục 5 và:

1. Mở DevTools, xác định bốn khu `<nav>` trong DOM.
2. Kiểm tra vai trò `navigation` và tên của mỗi khu trong trình xem Accessibility nếu trình duyệt có hỗ trợ.
3. Nhấn Tab từ đầu trang; thử liên kết “Bỏ qua điều hướng”, một liên kết mục lục và một liên kết chuyển bài.
4. Chặn tải `/assets/styles.css`; thử lại các liên kết và quan sát thứ tự đọc.
5. Nếu bổ sung một menu mở/đóng bằng JS, chặn JS và ghi lại liệu điều hướng cốt lõi còn sử dụng được hay không.

### Tự đối chiếu

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1:**

1. Có, đây là điều hướng chính.
2. Không cần, vì đó là liên kết nằm trong nội dung.
3. Có, mục lục quan trọng trong tài liệu dài.
4. Không, đây là nhóm lệnh thao tác, không phải các liên kết điều hướng.
5. Có, đó là điều hướng phân trang.
6. Không nhất thiết; chỉ nên dùng `<nav>` nếu nhóm thực sự là một khu điều hướng quan trọng trong ngữ cảnh website.

**Bài 2 — Một cách sửa:**

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
  </ul>
</nav>

<nav aria-label="Các trang kết quả">
  <ul>
    <li><a href="/bai-hoc?page=1">Trang 1</a></li>
    <li>
      <a href="/bai-hoc?page=2" aria-current="page">Trang 2</a>
    </li>
    <li><a href="/bai-hoc?page=3">Trang 3</a></li>
  </ul>
</nav>
~~~

Trong trường hợp có trạng thái điều hướng ở cấp khu vực, trang “Bài học” thuộc một nhánh điều hướng chính, nhưng không đồng nhất với URL trang phân trang số 2. Vì vậy không buộc phải gắn `aria-current="page"` cho liên kết `/bai-hoc` ở thanh điều hướng chính.

**Bài 3:** Điều cần xác nhận là các landmark tồn tại với tên rõ ràng, liên kết hoạt động bằng bàn phím, người dùng có thể bỏ qua nhóm điều hướng lặp và HTML vẫn duy trì các đích điều hướng khi stylesheet hoặc script không tải.

</details>

## Ghi nhớ

- **`<nav>` dành cho nhóm liên kết điều hướng quan trọng**, không phải mọi liên kết trên trang.
- `<nav>` cung cấp landmark `navigation`; khi có nhiều khu, dùng tên rõ ràng để phân biệt.
- Dùng `<a href>` cho điều hướng đến URL hoặc `id`; dùng `<button>` cho hành động tại chỗ.
- Dùng `aria-current="page"` để biểu thị mục tương ứng với trang hiện tại, không chỉ tô màu.
- Bắt đầu từ **HTML đúng ngữ nghĩa và liên kết thật**; CSS và JavaScript có thể nâng cấp trải nghiệm mà không làm mất điều hướng cơ bản khi tài nguyên lỗi.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The nav element](https://html.spec.whatwg.org/multipage/sections.html#the-nav-element)
- [MDN — The nav element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/nav)
- [W3C WAI — Navigation Landmark](https://www.w3.org/WAI/ARIA/apg/patterns/landmarks/examples/navigation.html)

