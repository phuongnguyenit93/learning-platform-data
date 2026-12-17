# `header`, `footer` và ngữ cảnh vùng nội dung bao quanh

**Chương:** Ngữ nghĩa trang  
**Học phần:** WEB_HTML

Một trang tin tức có thể có phần đầu trang chứa thương hiệu và menu, phần cuối trang chứa thông tin hỗ trợ. Nhưng **mỗi bài báo** trong trang cũng có thể có phần mở đầu riêng (tiêu đề, tác giả, ngày đăng) và phần kết riêng (thông tin tác giả, liên kết đọc tiếp). HTML dùng cùng hai phần tử `<header>` và `<footer>` cho những trường hợp đó. **Ý nghĩa của chúng phụ thuộc vào vùng nội dung bao quanh**.

Đây là kiến thức cốt lõi khi xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: phần tử mô tả vai trò của nội dung trong tài liệu; trình duyệt phân tích HTML thành DOM, còn công nghệ hỗ trợ dựa vào cấu trúc và ngữ nghĩa để giúp người dùng định hướng. Cấu trúc HTML cũng phải dễ đọc khi CSS, JavaScript hoặc tài nguyên đa phương tiện tải chậm hoặc gặp lỗi.

Sau bài này, bạn có thể:

- Phân biệt `<head>` với `<header>`, `<header>` với `<footer>`, và hai phần tử này với `<div>`.
- Giải thích `<header>` hoặc `<footer>` ở cấp toàn trang khác thế nào với chúng ở trong `<article>` hoặc `<section>`.
- Hiểu khi nào `<header>` và `<footer>` tương ứng với các landmark `banner` và `contentinfo` trong cây tiếp cận.
- Tổ chức trang có thương hiệu, điều hướng, nội dung chính, tiêu đề bài viết và thông tin cuối bài mà không tạo vùng landmark dư thừa.
- Kiểm tra cấu trúc DOM, thứ tự đọc và tính hữu ích của nội dung khi không có CSS/JavaScript.

## 1. `<header>` và `<footer>` mô tả điều gì?

### 1.1. `<header>`: nhóm thông tin mở đầu hoặc hỗ trợ điều hướng

`<header>` biểu diễn **một nhóm nội dung giới thiệu hoặc trợ giúp điều hướng** cho vùng nội dung mà nó liên quan đến. Nội dung thường gặp:

- Tiêu đề của trang, bài viết hoặc khu vực.
- Dòng giới thiệu ngắn, tên tác giả, ngày đăng, chuyên mục.
- Logo hoặc tên sản phẩm dẫn về trang chính.
- Điều hướng chính, mục lục hoặc một biểu mẫu tìm kiếm phù hợp.

Ví dụ phần đầu trang:

```html
<header>
  <p><a href="/">Thư viện học web</a></p>
  <nav aria-label="Điều hướng chính">
    <a href="/bai-hoc">Bài học</a>
    <a href="/thuc-hanh">Thực hành</a>
    <a href="/gioi-thieu">Giới thiệu</a>
  </nav>
</header>
```

`<header>` không bắt buộc phải chứa tiêu đề `<h1>`…`<h6>`; có thể chỉ chứa logo hoặc công cụ điều hướng nếu phù hợp. Tuy vậy, nếu có một tiêu đề thật sự trong nội dung, hãy dùng phần tử heading đúng cấp để thể hiện cấu trúc đọc.

### 1.2. `<footer>`: nhóm thông tin kết thúc

`<footer>` biểu diễn **phần kết thúc của vùng nội dung liên quan**. Nội dung thường gặp:

- Thông tin tác giả, quyền sử dụng, bản quyền, thông tin liên hệ.
- Liên kết trợ giúp, chính sách, tài liệu liên quan.
- Nguồn tham khảo, ghi chú xuất bản, đường dẫn quay lại mục lục.

Ví dụ phần cuối trang:

```html
<footer>
  <p><small>© 2026 Thư viện học web.</small></p>
  <nav aria-label="Liên kết hỗ trợ">
    <a href="/tro-giup">Trợ giúp</a>
    <a href="/lien-he">Liên hệ</a>
  </nav>
</footer>
```

`<footer>` **không có nghĩa** là một hộp luôn phải nằm sát đáy màn hình. Nếu muốn cố định một thanh giao diện ở đáy khung nhìn, đó là vấn đề CSS và thiết kế tương tác; ngữ nghĩa `<footer>` không tự làm điều này.

### 1.3. `<header>` khác `<head>` thế nào?

Hai tên gần giống nhau nhưng phục vụ mục đích hoàn toàn khác:

| Phần tử | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| `<head>` | Trong cấu trúc tài liệu, trước `<body>` | Chứa siêu dữ liệu như `<title>`, `<meta>`, `<link>` và khai báo liên quan đến tài nguyên. |
| `<header>` | Trong nội dung của `<body>` hoặc vùng nội dung phù hợp | Nhóm thông tin mở đầu hoặc hỗ trợ điều hướng mà người dùng có thể tiếp nhận. |
| `<footer>` | Trong nội dung của `<body>` hoặc vùng nội dung phù hợp | Nhóm thông tin kết thúc của trang hoặc một vùng nội dung. |

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Trang giới thiệu</title>
  </head>
  <body>
    <header>
      <h1>Trang giới thiệu</h1>
    </header>

    <main>
      <p>Thông tin chính của trang.</p>
    </main>

    <footer>
      <p>Thông tin liên hệ.</p>
    </footer>
  </body>
</html>
```

`<title>` trong `<head>` đặt tiêu đề tài liệu cho trình duyệt và các ngữ cảnh liên quan; `<h1>` ở `<header>` là tiêu đề người đọc nhìn thấy trong nội dung. Chúng có thể cùng nói về một chủ đề nhưng không thay thế vai trò của nhau.

## 2. Ngữ cảnh quyết định: phần đầu/cuối của *đâu*?

Điều cần hỏi khi gặp `<header>` hoặc `<footer>` là: **nó đang giới thiệu hoặc kết thúc vùng nội dung nào?**

Xét cây đơn giản:

```text
body
├── header                  ← Mở đầu cấp trang
├── main
│   └── article
│       ├── header          ← Mở đầu bài viết
│       ├── h2 / p / ...
│       └── footer          ← Kết thúc bài viết
└── footer                  ← Kết thúc cấp trang
```

Cả bốn phần tử đều đúng ngữ nghĩa vì mỗi phần tử có **ngữ cảnh khác nhau**. HTML cho phép có nhiều `<header>` và nhiều `<footer>` trong cùng tài liệu.

### 2.1. Ở cấp trang

Khi phần đầu hoặc cuối phục vụ toàn bộ trang, thường đặt chúng ở cấp cấu trúc trang, ngoài các vùng nội dung chuyên biệt như `<article>` hoặc `<section>`:

```html
<body>
  <header>
    <p>Trang học lập trình</p>
  </header>

  <main id="noi-dung">
    <h1>Bài học mới</h1>
    <p>Nội dung quan trọng nhất của trang.</p>
  </main>

  <footer>
    <p>Trợ giúp và thông tin chung của website.</p>
  </footer>
</body>
```

`<header>` ở đây mở đầu cho trang; `<footer>` cung cấp thông tin cuối trang. `<main>` xác định nội dung chính của tài liệu; bản thân `<header>` và `<footer>` **không thay thế** vai trò của `<main>`.

### 2.2. Trong một bài viết `<article>`

Một bài viết là nội dung có thể được hiểu hoặc phân phối tương đối độc lập: bài báo, mục blog, bài hướng dẫn, thẻ thông tin có nội dung hoàn chỉnh.

```html
<article aria-labelledby="tieu-de">
  <header>
    <p>Chuyên mục HTML</p>
    <h2 id="tieu-de">Đọc cấu trúc trang có ngữ nghĩa</h2>
    <p>Biên soạn: Nhóm nội dung</p>
  </header>

  <p>Phần thân bài viết giải thích các phần tử thường gặp.</p>

  <footer>
    <p>Cập nhật lần cuối: <time datetime="2026-12-16">16/12/2026</time></p>
    <a href="/html/tai-lieu">Tài liệu tham khảo</a>
  </footer>
</article>
```

`<header>` và `<footer>` **thuộc về bài viết này**, không đại diện cho đầu/cuối toàn website. Nếu trên trang có mười bài viết, có thể có mười `article > header` và mười `article > footer` mà vẫn hợp lệ.

`<time datetime="2026-12-16">` biểu diễn ngày theo dạng máy có thể đọc; ngày hiển thị và giá trị `datetime` cần nhất quán.

### 2.3. Trong một vùng `<section>`

Một `<section>` nhóm nội dung theo chủ đề và thường có heading nhận diện chủ đề. Vùng này cũng có thể có mở đầu và kết thúc riêng:

```html
<section aria-labelledby="cau-hoi">
  <header>
    <h2 id="cau-hoi">Câu hỏi thường gặp</h2>
    <p>Tìm giải đáp cho các thao tác cơ bản.</p>
  </header>

  <h3>Khôi phục mật khẩu thế nào?</h3>
  <p>Chọn liên kết đặt lại mật khẩu trên trang đăng nhập.</p>

  <footer>
    <p>Chưa tìm được câu trả lời? <a href="/ho-tro">Liên hệ hỗ trợ</a>.</p>
  </footer>
</section>
```

`<section>` ở đây có tên từ heading thông qua `aria-labelledby`; điều đó cũng giúp vùng được diễn đạt rõ trong cây tiếp cận khi phù hợp. Không cần tạo một `<section>` chỉ để bọc mọi đoạn văn. Chọn `<section>` khi thực sự có một phần nội dung theo chủ đề riêng.

### 2.4. `<div>` không tự tạo một vùng ngữ nghĩa mới

`<div>` là vùng chứa chung, thường dùng cho CSS hoặc JavaScript. Nó không tự tạo một section ngữ nghĩa giống `<article>` hoặc `<section>`.

```html
<article>
  <div class="khung-mo-dau">
    <header>
      <h2>Tên bài viết</h2>
    </header>
  </div>

  <p>Nội dung bài viết.</p>
</article>
```

Lớp `.khung-mo-dau` chỉ là vùng chứa phục vụ trình bày; phần mở đầu vẫn liên quan đến bài viết đang bao quanh. Việc thêm hay bỏ `<div>` không biến `<header>` này thành phần mở đầu của toàn trang.

**Quy tắc thực hành:** xác định trước vùng nội dung thật sự (toàn trang, bài viết, chủ đề), sau đó đặt `<header>`/`<footer>` vào đúng ngữ cảnh ấy; đừng quyết định bằng vị trí trong CSS.

## 3. `<header>` và `<footer>` có tạo một section mới không?

**Không.** Hai phần tử này không thuộc nhóm *sectioning content* và không tự tạo một mục mới trong cấu trúc các phần nội dung HTML.

Ngược lại, các phần tử như `<article>`, `<section>`, `<nav>` và `<aside>` có vai trò xác định những phần nội dung riêng. `<main>` xác định nội dung chính của tài liệu, nhưng cũng không phải một phần tử sectioning content.

Ví dụ:

```html
<article>
  <header>
    <h2>Thẻ biểu mẫu</h2>
    <p>Phạm vi: nhập liệu cơ bản.</p>
  </header>

  <section aria-labelledby="nhap-lieu">
    <h3 id="nhap-lieu">Nhập liệu</h3>
    <p>Sử dụng label và các điều khiển phù hợp.</p>
  </section>

  <footer>
    <p>Đã hết bài.</p>
  </footer>
</article>
```

Đoạn trên có một bài viết và một section con. `header` và `footer` giúp tổ chức thông tin trong bài, không tạo thêm hai section mới.

Ngoài ra, đừng dựa vào ý tưởng rằng trình duyệt sẽ tự cấp lại thứ bậc heading cho các phần tử được lồng trong `section`/`article`. Trong thực tế, hãy chọn các heading `h1` đến `h6` theo thứ bậc nội dung rõ ràng mà người dùng sẽ đọc.

### `<header>` không bắt buộc đứng đầu tuyệt đối; `<footer>` không bắt buộc đứng cuối tuyệt đối

Tên của chúng gợi vị trí thường gặp, nhưng chức năng chính là **ý nghĩa nội dung**. Một `<header>` có thể bao gồm công cụ điều hướng ở nhiều vị trí trong bố cục, và CSS có thể di chuyển hình thức trình bày. Tuy nhiên, với tài liệu dễ hiểu và dễ tiếp cận, nên giữ **thứ tự DOM hợp lý**: thông tin giới thiệu trước nội dung mà nó giới thiệu; thông tin kết thúc sau nội dung liên quan.

Không dùng `<footer>` chỉ vì một thanh công cụ nằm sát cuối màn hình. Hãy xem thanh công cụ đó là điều hướng, hành động của biểu mẫu hay phần thông tin kết thúc thật sự.

## 4. Landmark trong cây tiếp cận: `banner` và `contentinfo`

Trình duyệt không chỉ tạo **DOM** để hiển thị và cho JavaScript thao tác; nó còn cung cấp **cây tiếp cận (accessibility tree)** để công nghệ hỗ trợ diễn giải các thành phần. Một số phần tử HTML có **vai trò ARIA ngầm định (implicit roles)** tùy vào vị trí của chúng.

Ở cấp trang, hai landmark thường gặp là:

| HTML theo ngữ cảnh | Vai trò ngầm định thường gặp | Cách hiểu khi điều hướng bằng công nghệ hỗ trợ |
| --- | --- | --- |
| `<header>` ở cấp trang, ngoài các vùng lồng như `article`/`section`/`main` | `banner` | Vùng mở đầu chung của trang. |
| `<footer>` ở cấp trang, ngoài các vùng lồng như `article`/`section`/`main` | `contentinfo` | Vùng thông tin kết thúc chung của trang. |
| `<header>` nằm trong `<article>` hoặc `<section>` | Không phải `banner` cấp trang | Phần mở đầu của bài viết/vùng nội dung. |
| `<footer>` nằm trong `<article>` hoặc `<section>` | Không phải `contentinfo` cấp trang | Phần kết của bài viết/vùng nội dung. |
| `<main>` | `main` | Nội dung chính của trang. |
| `<nav>` | `navigation` | Nhóm liên kết điều hướng. |

Bảng tóm tắt tình huống HTML thông thường; vai trò chính xác còn phụ thuộc các ngữ cảnh tổ tiên và quy tắc ánh xạ HTML/ARIA. Chẳng hạn `header`/`footer` lồng trong `main`, `nav`, `aside`, `article` hoặc `section` **không tự mang landmark cấp trang** tương ứng.

### 4.1. Vì sao điều này quan trọng?

Một người dùng trình đọc màn hình có thể mở danh sách **landmark** rồi chuyển nhanh đến `banner`, `main`, `navigation` hoặc `contentinfo`. Nếu mọi `<header>` trong mười bài viết đều được nhận là `banner` cấp trang, việc định hướng sẽ rối. HTML phân biệt ngữ cảnh để tránh điều đó.

Trang thường chỉ cần **một** `banner` chính và **một** `contentinfo` chính. Có thể có nhiều `<header>`/`<footer>` trong các bài viết mà không làm tăng số landmark cấp trang.

### 4.2. Có cần ghi `role="banner"` hoặc `role="contentinfo"` không?

Trong HTML đúng ngữ cảnh, **không cần** gán lặp các vai trò này cho `<header>` hoặc `<footer>` cấp trang:

```html
<!-- Đã có vai trò ngầm định phù hợp trong ngữ cảnh toàn trang -->
<body>
  <header>...</header>
  <main>...</main>
  <footer>...</footer>
</body>
```

Không nên dùng `role="banner"` để biến một `<header>` bên trong mỗi `<article>` thành banner, hoặc `role="contentinfo"` cho từng cuối bài; việc đó có thể tạo landmark dư thừa và gây nhầm lẫn.

**Lưu ý quan trọng:** Vai trò ngầm định không có nghĩa trình duyệt sẽ thêm thuộc tính `role` vào mã HTML. Lệnh `element.getAttribute("role")` có thể trả về `null` ngay cả khi cây tiếp cận đang thể hiện `banner`. Để kiểm tra vai trò, hãy dùng bảng *Accessibility* trong DevTools hoặc một công cụ kiểm tra cây tiếp cận, không chỉ tìm chuỗi `role=` trong Elements.

### 4.3. Nếu có nhiều vùng điều hướng?

Một trang có thể có điều hướng chính, mục lục bài viết và các liên kết hỗ trợ. Các `<nav>` này đều mang vai trò `navigation`; nên đặt tên ngắn, phân biệt được:

```html
<header>
  <nav aria-label="Điều hướng chính">...</nav>
</header>

<main>
  <article>
    <nav aria-label="Mục lục bài học">...</nav>
  </article>
</main>

<footer>
  <nav aria-label="Liên kết hỗ trợ">...</nav>
</footer>
```

`aria-label` ở đây đặt **tên truy cập** cho từng vùng điều hướng. Không cần rải nhãn tùy tiện lên mọi `header` hoặc `footer`; việc gắn tên nên xuất phát từ nhu cầu phân biệt vùng trong công nghệ hỗ trợ.

## 5. Cấu trúc trang hoàn chỉnh

Ví dụ dưới đây đặt `<header>` và `<footer>` **ở hai cấp**: toàn trang và bài viết. Tệp HTML có thể mở trực tiếp trong trình duyệt. Các liên kết là đường dẫn minh họa, cần có nội dung hoặc máy chủ phù hợp khi triển khai thật.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hiểu header và footer | Thư viện học web</title>
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung chính</a>

    <!-- Header cấp trang: banner -->
    <header>
      <p><a href="/">Thư viện học web</a></p>
      <nav aria-label="Điều hướng chính">
        <a href="/html">HTML</a>
        <a href="/css">CSS</a>
        <a href="/lien-he">Liên hệ</a>
      </nav>
    </header>

    <!-- Nội dung chính của trang -->
    <main id="noi-dung">
      <article aria-labelledby="tieu-de-bai">
        <!-- Header thuộc article, không phải banner cấp trang -->
        <header>
          <p>Kiến thức HTML</p>
          <h1 id="tieu-de-bai">Hiểu header và footer</h1>
          <p>
            Cập nhật:
            <time datetime="2026-12-16">16/12/2026</time>
          </p>
        </header>

        <p>
          Header và footer có thể mở đầu hoặc kết thúc
          toàn trang, bài viết hay một khu vực theo chủ đề.
        </p>

        <section aria-labelledby="vi-du">
          <h2 id="vi-du">Ví dụ lồng phần tử</h2>
          <p>Mỗi bài viết có thể có phần mở đầu và kết thúc riêng.</p>

          <figure>
            <img
              src="/images/so-do-trang.png"
              alt="Sơ đồ có header và footer toàn trang, cùng header và footer trong bài viết"
              width="720"
              height="400"
            >
            <figcaption>Hai cấp ngữ cảnh trong một trang.</figcaption>
          </figure>
        </section>

        <!-- Footer thuộc article, không phải contentinfo cấp trang -->
        <footer>
          <p>Tác giả: Nhóm biên soạn HTML.</p>
          <p><a href="/html/tai-lieu">Đọc thêm tài liệu HTML</a>.</p>
        </footer>
      </article>
    </main>

    <!-- Footer cấp trang: contentinfo -->
    <footer>
      <p><small>© 2026 Thư viện học web.</small></p>
      <nav aria-label="Liên kết hỗ trợ">
        <a href="/tro-giup">Trợ giúp</a>
        <a href="/chinh-sach">Chính sách</a>
      </nav>
    </footer>
  </body>
</html>
```

### Đọc ví dụ theo từng vùng

1. **`<head>`:** chứa `charset`, `viewport`, `title`, hỗ trợ giải mã văn bản, hiển thị trên thiết bị và mô tả tài liệu.
2. **Liên kết bỏ qua điều hướng:** `<a href="#noi-dung">` đưa người dùng đến `<main id="noi-dung">`; không cần JavaScript.
3. **`body > header`:** thông tin thương hiệu và điều hướng chính của trang; đây là phần đầu trang chung.
4. **`main > article > header`:** giới thiệu **bài học**, có tiêu đề và ngày cập nhật. Ngữ cảnh là bài viết.
5. **`section`:** một phần theo chủ đề trong bài học, có heading riêng.
6. **`figure` và `img`:** minh họa nội dung, sử dụng `alt` để truyền đạt ý nghĩa khi ảnh không hiển thị; `width`/`height` giúp trình duyệt dự trù kích thước trong lúc tải.
7. **`article > footer`:** tác giả và liên kết đọc thêm cho bài học.
8. **`body > footer`:** thông tin hỗ trợ và chính sách cho **toàn website**.

Nếu ảnh `/images/so-do-trang.png` không tải được, tiêu đề, đoạn văn, liên kết và văn bản thay thế vẫn giúp người đọc hiểu nội dung chính. Nếu CSS chưa tải, các phần tử vẫn có thứ tự nội dung rõ ràng; nếu JavaScript chưa chạy, liên kết `href` vẫn có thể điều hướng đến các đích hợp lệ.

### Sơ đồ hai cấp

```text
TÀI LIỆU HTML
body
├── a[href="#noi-dung"]                  Bỏ qua điều hướng
├── header                              Đầu trang / banner
│   └── nav                             Điều hướng chính
├── main                                Nội dung chính
│   └── article                         Bài học độc lập
│       ├── header                      Đầu bài học
│       │   └── h1                      Tiêu đề bài
│       ├── section                     Một chủ đề trong bài
│       │   └── h2                      Tiêu đề mục
│       └── footer                      Cuối bài học
└── footer                              Cuối trang / contentinfo
    └── nav                             Điều hướng hỗ trợ
```

Sơ đồ thể hiện **quan hệ cha–con trong DOM** và ý nghĩa ngữ cảnh, không quy định phần tử phải có kích thước hoặc vị trí CSS cụ thể.

## 6. Các trường hợp cần suy nghĩ về vùng bao quanh

### 6.1. Danh sách nhiều bài viết trên một trang

```html
<main>
  <h1>Bài viết mới</h1>

  <article>
    <header>
      <h2>Học liên kết HTML</h2>
    </header>
    <p>Đọc cách khai báo href và nội dung liên kết.</p>
    <footer>
      <a href="/bai-viet/lien-ket">Đọc toàn bài</a>
    </footer>
  </article>

  <article>
    <header>
      <h2>Học biểu mẫu HTML</h2>
    </header>
    <p>Đọc cách sử dụng label, input và button.</p>
    <footer>
      <a href="/bai-viet/bieu-mau">Đọc toàn bài</a>
    </footer>
  </article>
</main>
```

Mỗi bài có mở đầu và kết thúc riêng. Không có yêu cầu rằng mỗi bài phải tạo một `banner` hoặc `contentinfo`. Ở đây `<main>` cung cấp nội dung chính; `article` chia thành các đơn vị độc lập.

### 6.2. Header của một khối trong `main` có giống header toàn trang không?

```html
<main>
  <header>
    <h1>Danh mục khóa học</h1>
    <p>Chọn lộ trình phù hợp.</p>
  </header>
  <p>Danh sách khóa học...</p>
</main>
```

Về thực hành, `<header>` này **giới thiệu nội dung chính** chứ không phải thanh thương hiệu/điều hướng cấp trang. Nó cũng **không tự mang landmark `banner`** khi nằm trong `<main>`. Nếu mục tiêu là đầu trang cấp toàn website, đặt `<header>` chung ngoài `<main>` theo cấu trúc trang rõ ràng.

Một điểm kỹ thuật: `<main>` không phải *sectioning content*; các quy tắc HTML về phần nội dung và các quy tắc ánh xạ landmark ARIA là hai điều liên quan nhưng không hoàn toàn giống nhau. Hãy kiểm tra cả **ngữ nghĩa nội dung** lẫn **cây tiếp cận**.

### 6.3. Footer ở trong `section` chỉ phục vụ section đó

```html
<section aria-labelledby="tin-cap-nhat">
  <h2 id="tin-cap-nhat">Thông báo cập nhật</h2>
  <p>Phiên bản mới bổ sung hướng dẫn biểu mẫu.</p>
  <footer>
    <p>Nguồn: Nhóm phát triển tài liệu.</p>
  </footer>
</section>
```

Thông tin nguồn nằm trong `<footer>` này có ý nghĩa đối với **thông báo cập nhật**, chứ không phải bản quyền hoặc liên hệ của toàn website.

### 6.4. `<address>` trong footer: dùng đúng ngữ nghĩa

`<address>` biểu diễn thông tin liên hệ cho phần tử `<article>` gần nhất hoặc cho tài liệu, tùy ngữ cảnh:

```html
<article>
  <h2>Ghi chú kỹ thuật</h2>
  <p>Các khuyến nghị khi viết HTML.</p>
  <footer>
    <address>
      Liên hệ tác giả:
      <a href="mailto:editor@example.com">editor@example.com</a>
    </address>
  </footer>
</article>
```

Dùng `<address>` cho thông tin liên hệ có ý nghĩa. Đừng dùng nó chỉ để trình bày bất kỳ địa chỉ bưu chính nào hoặc bất kỳ dòng chữ in nghiêng nào không liên quan đến thông tin liên hệ. `footer` có thể chứa thông tin này, nhưng **không bắt buộc** mọi footer phải có `<address>`.

## 7. Quy tắc lồng phần tử và lỗi thường gặp

`<header>` và `<footer>` là các phần tử có nội dung con là flow content với những giới hạn riêng. Khi viết HTML hợp lệ, **không đặt một `<header>` hoặc `<footer>` khác làm hậu duệ của chính các phần tử này**. Điều này khác với việc có nhiều header/footer nằm ở các vùng khác nhau.

Ví dụ dễ mắc:

```html
<!-- Không hợp lệ: footer nằm bên trong header -->
<header>
  <h1>Trang học HTML</h1>
  <footer>Liên hệ chúng tôi</footer>
</header>
```

Hãy tách theo ý nghĩa:

```html
<header>
  <h1>Trang học HTML</h1>
</header>

<main>
  <p>Nội dung chính.</p>
</main>

<footer>
  <p>Liên hệ chúng tôi.</p>
</footer>
```

Các lỗi phổ biến khác:

| Cách làm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `<head>` thay `<header>` để hiển thị logo | `<head>` là nơi chứa siêu dữ liệu, không phải nội dung đầu trang. | Đặt logo/tên trang trong `<header>` ở `<body>`. |
| Dùng `<header>` chỉ vì CSS cần `position: sticky` | Vị trí dính không quyết định ngữ nghĩa. | Chọn phần tử theo ý nghĩa; dùng CSS để thiết kế hiển thị. |
| Đặt footer toàn website vào cuối từng `<article>` | Làm người đọc hiểu nhầm thông tin chung thuộc mỗi bài. | Đưa thông tin toàn trang vào `<footer>` chung, ngoài các bài. |
| Dùng `role="banner"` cho mọi header trong bài viết | Tạo nhiều landmark cấp trang gây khó điều hướng. | Để role ngầm định theo ngữ cảnh; tránh ép role không cần thiết. |
| Dùng `role="contentinfo"` cho từng footer của card | Tạo nhiều landmark kết thúc cấp trang không đúng nghĩa. | Footer của từng card chỉ nên nói về card đó. |
| Chỉ dùng `<div class="header">` và `<div class="footer">` cho các vùng thực sự mang ngữ nghĩa | Mất ngữ nghĩa HTML sẵn có nếu không có lý do đặc biệt. | Ưu tiên `<header>`/`<footer>` khi đúng vai trò. |
| Đặt `<h1>` trên từng bài chỉ vì có `<article>` | Có thể tạo thứ bậc heading khó theo dõi trên trang liệt kê. | Lập cấp heading rõ ràng cho toàn trang, ví dụ `h1` của trang và `h2` của mỗi bài. |
| Coi footer là mọi nội dung nằm dưới cùng màn hình | CSS và thứ tự hiển thị không quyết định vai trò của nội dung. | Chọn theo chức năng kết thúc vùng nội dung. |
| Có nhiều `<nav>` nhưng tên đều là “Menu” | Người dùng công nghệ hỗ trợ khó phân biệt chúng. | Dùng tên cụ thể: “Điều hướng chính”, “Mục lục bài học”, “Liên kết hỗ trợ”. |
| Chỉ dựa vào ảnh logo để truyền tải tên website | Khi ảnh lỗi, người dùng có thể mất thông tin định danh. | Có văn bản tên site hoặc `alt` có nghĩa theo ngữ cảnh. |

## 8. Kiểm tra bằng DOM và công cụ tiếp cận

### 8.1. So sánh cấu trúc mã nguồn với DOM

Mở ví dụ ở mục 5 rồi kiểm tra DevTools → **Elements**. Bạn sẽ thấy hai cặp `header`/`footer` cùng tồn tại ở những tầng khác nhau.

Trong Console:

```js
// Các vùng cấp trang trong ví dụ.
console.log(document.querySelector("body > header"));
console.log(document.querySelector("body > footer"));

// Các vùng thuộc bài viết.
console.log(document.querySelector("article > header"));
console.log(document.querySelector("article > footer"));

// Đếm tất cả header và footer trong tài liệu.
console.log(document.querySelectorAll("header").length); // 2
console.log(document.querySelectorAll("footer").length); // 2
```

Các kết quả đếm ở trên áp dụng **đúng cho ví dụ đầy đủ mục 5**. Thêm một bài viết khác thì số lượng header/footer có thể tăng; đó không phải lỗi.

Thử:

```js
const dauTrang = document.querySelector("body > header");
console.log(dauTrang.getAttribute("role")); // null nếu không khai báo role
```

Giá trị `null` **không** cho biết vùng này thiếu ý nghĩa `banner`. Đó chỉ là kết quả đọc **thuộc tính HTML được khai báo tường minh**, không phải toàn bộ ánh xạ ngữ nghĩa.

### 8.2. Kiểm tra trong cây tiếp cận

Mở DevTools, chọn `<header>` cấp trang và xem phần *Accessibility* hoặc cây tiếp cận của trình duyệt. Tùy công cụ, bạn sẽ quan sát vai trò `banner` ở vùng cấp trang. Với `<footer>` cấp trang, vai trò tương ứng thường là `contentinfo`.

Kiểm tra tiếp `<header>` và `<footer>` **bên trong `<article>`**. Chúng không phải một cặp landmark `banner`/`contentinfo` khác của toàn trang.

Sau đó thực hành với trình đọc màn hình (nếu có) và lệnh điều hướng landmark của công cụ đang dùng: xác nhận việc chuyển giữa vùng điều hướng, nội dung chính và thông tin cuối trang có ý nghĩa, và các vùng điều hướng được đặt tên khác nhau có thể phân biệt được.

### 8.3. Tắt CSS hoặc mô phỏng mạng chậm

Thử tắt stylesheet hoặc chặn tải ảnh:

- Tên website và liên kết chính vẫn đọc được ở đầu trang.
- Heading và phần mô tả của bài viết xuất hiện trước phần nội dung.
- Thông tin cuối bài vẫn ở sau bài, thông tin cuối trang vẫn ở cuối cấu trúc trang.
- Các liên kết HTML có `href` vẫn có thể dùng nếu đích tồn tại.
- Ảnh có văn bản `alt` phù hợp để không đánh mất ý nghĩa khi ảnh lỗi.

Nếu chỉ nhìn thấy các ô màu mà không phân biệt được phần mở đầu của trang và phần mở đầu của bài viết, có thể bạn đang dựa quá nhiều vào CSS để tạo cấu trúc.

## 9. Bài thực hành

### Bài 1 — Xác định ngữ cảnh

Đọc HTML:

```html
<body>
  <header><p>Cổng kiến thức</p></header>
  <main>
    <article>
      <header><h2>Bài HTML đầu tiên</h2></header>
      <p>Đây là nội dung bài học.</p>
      <footer><p>Tác giả: Nhóm A</p></footer>
    </article>
  </main>
  <footer><p>Hỗ trợ: help@example.com</p></footer>
</body>
```

Hãy xác định:

1. Có bao nhiêu `<header>` và `<footer>`?
2. Phần tử nào là đầu/cuối trang?
3. Phần tử nào là đầu/cuối bài viết?
4. Header và footer nào tương ứng với `banner` và `contentinfo` cấp trang trong ngữ cảnh thông thường?

### Bài 2 — Sửa bố cục sai ngữ nghĩa

Một trang danh sách tin được viết như sau:

```html
<div class="site-head">
  <p>Trang tin của nhóm</p>
</div>
<main>
  <article>
    <div class="article-head"><h2>Tin mới</h2></div>
    <p>Nội dung tin.</p>
    <div class="site-footer">© Nhóm phát triển</div>
  </article>
</main>
```

Yêu cầu:

- Thể hiện rõ phần đầu trang chung và phần mở đầu của bài.
- Đưa bản quyền toàn site vào ngữ cảnh thích hợp.
- Bổ sung phần cuối bài riêng nếu cần, có thể chứa tên tác giả “Ban biên tập”.
- Không dùng `role="banner"` hoặc `role="contentinfo"` tường minh khi HTML đã có vai trò ngầm định phù hợp.

### Bài 3 — Phân biệt DOM và cây tiếp cận

Với trang chỉ có:

```html
<body>
  <header><h1>Kho tài liệu</h1></header>
  <main><p>Nội dung chính</p></main>
  <footer><p>Thông tin liên hệ</p></footer>
</body>
```

Hãy dự đoán kết quả của:

```js
document.querySelector("header").getAttribute("role");
```

Sau đó giải thích vì sao việc không có thuộc tính `role` trong DOM **không đồng nghĩa** với việc `<header>` không có vai trò tiếp cận.

### Bài 4 — Thiết kế trang có hai bài viết

Viết khung HTML cho một trang có:

- Một header cấp trang gồm tên website và một `<nav>` điều hướng chính.
- Một `<main>` chứa heading của trang.
- Hai bài viết độc lập, mỗi bài có `<header>`, một đoạn nội dung và `<footer>` ghi ngày cập nhật.
- Một footer chung có liên kết hỗ trợ.

Chọn cấp heading hợp lý, và đặt tên cho vùng điều hướng để người dùng công nghệ hỗ trợ nhận biết.

---

## 10. Đáp án tự đối chiếu

### Đáp án bài 1

Có **hai `<header>` và hai `<footer>`**. Cặp trực tiếp trong `body` là phần mở đầu và kết thúc của **toàn trang**; cặp trong `article` thuộc **bài viết**. Trong ngữ cảnh HTML thông thường, `<header>` cấp trang có vai trò ngầm định `banner`, còn `<footer>` cấp trang có vai trò ngầm định `contentinfo`. Cặp bên trong `article` không tạo thêm hai landmark cấp trang đó.

### Đáp án bài 2

Một cách tổ chức phù hợp:

```html
<header>
  <p>Trang tin của nhóm</p>
</header>

<main>
  <h1>Tin mới</h1>

  <article>
    <header>
      <h2>Bản tin cập nhật</h2>
    </header>

    <p>Nội dung tin.</p>

    <footer>
      <p>Tác giả: Ban biên tập.</p>
    </footer>
  </article>
</main>

<footer>
  <p><small>© Nhóm phát triển.</small></p>
</footer>
```

Tên trang và cấp heading có thể thay đổi theo nội dung thật. Điểm chính là thông tin bản quyền chung được đưa ra **ngoài bài viết**, trong footer cấp trang, còn thông tin tác giả của bài nằm trong footer của bài.

### Đáp án bài 3

`getAttribute("role")` trả về **`null`** khi không có `role` được ghi trực tiếp trong mã nguồn. Tuy nhiên, phần tử `<header>` cấp trang trong ví dụ có ngữ nghĩa `banner` **ngầm định** theo ánh xạ HTML/ARIA. Muốn xác nhận vai trò đó, kiểm tra cây tiếp cận trong trình duyệt, không kết luận chỉ từ giá trị trả về của `getAttribute()`.

### Đáp án bài 4

Một khung đáp án:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tin từ thư viện học web</title>
</head>
<body>
  <header>
    <p>Thư viện học web</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/tin-tuc">Tin tức</a>
    </nav>
  </header>

  <main>
    <h1>Tin tức</h1>

    <article>
      <header><h2>Đã có bài học về HTML</h2></header>
      <p>Bài học mới giới thiệu các phần tử có ngữ nghĩa.</p>
      <footer>
        <p>Cập nhật: <time datetime="2026-12-10">10/12/2026</time></p>
      </footer>
    </article>

    <article>
      <header><h2>Thêm bài thực hành biểu mẫu</h2></header>
      <p>Người học có thể luyện tập với label và input.</p>
      <footer>
        <p>Cập nhật: <time datetime="2026-12-12">12/12/2026</time></p>
      </footer>
    </article>
  </main>

  <footer>
    <p><a href="/ho-tro">Trung tâm hỗ trợ</a></p>
  </footer>
</body>
</html>
```

Cấp heading ở đây là: `h1` cho trang Tin tức, `h2` cho từng bài viết. Trang có một vùng đầu trang chung và một vùng cuối trang chung; các bài viết có phần mở đầu và kết thúc riêng mà không thêm `banner`/`contentinfo` cấp trang.

## 11. Ghi nhớ khi áp dụng

Trước khi viết `<header>` hoặc `<footer>`, hãy trả lời ba câu hỏi:

1. **Nội dung này đang giới thiệu hoặc kết thúc phần nào?** Toàn trang, một bài viết hay một khu vực?
2. **Vùng bao quanh đã có ngữ nghĩa đúng chưa?** Chọn `<main>`, `<article>`, `<section>` hoặc phần tử thích hợp thay vì chỉ dựng các `<div>` rồi cố gắng đoán quan hệ bằng CSS.
3. **Người dùng công nghệ hỗ trợ có định hướng được không?** Giữ một hệ thống landmark cấp trang rõ ràng, các nhóm điều hướng được đặt tên khi cần và heading có thứ bậc hợp lý.

`<header>` và `<footer>` là **phần mở đầu và kết thúc theo ngữ cảnh**, chứ không chỉ là hai vị trí trên màn hình. Dùng chúng cùng với cấu trúc HTML đúng giúp trang dễ hiểu, dễ tiếp cận, và giữ được trật tự thông tin khi CSS, JavaScript hoặc hình ảnh tải chậm hay gặp lỗi.
