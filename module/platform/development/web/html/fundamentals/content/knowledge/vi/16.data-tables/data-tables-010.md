# Tránh sử dụng bảng dữ liệu để dàn bố cục trang

Trên một trang web, phần đầu, menu điều hướng, nội dung chính và khối thông tin phụ có thể được xếp thành hai hoặc ba cột. Trước khi CSS trở thành công cụ dàn trang phổ biến, nhiều website dùng `<table>`, `<tr>` và `<td>` để chia toàn bộ trang thành các ô. Cách đó có thể tạo hình thức mong muốn trên màn hình rộng, nhưng lại **gắn ngữ nghĩa bảng dữ liệu cho những vùng vốn không phải dữ liệu dạng bảng**.

Trong chương **Bảng dữ liệu** của học phần **WEB_HTML**, bài này hướng dẫn phân biệt **bảng chứa thông tin có quan hệ hàng–cột** với **bố cục hình ảnh của trang**, hiểu những hệ quả đối với trình duyệt, DOM, trình đọc màn hình và thiết kế responsive, rồi xây dựng bố cục bằng **HTML ngữ nghĩa + CSS Grid/Flexbox**. Mục tiêu là tài liệu HTML rõ cấu trúc, dễ tiếp cận và vẫn sử dụng được khi CSS, JavaScript hoặc các tài nguyên khác tải chậm hay lỗi.

Sau bài học, bạn có thể:

1. Nhận biết khi nào `table` là lựa chọn đúng và khi nào nó bị lạm dụng để dàn trang.
2. Giải thích vì sao một bảng dàn trang có thể gây nhầm lẫn về ý nghĩa, thứ tự đọc và các mối quan hệ giữa nội dung.
3. Chuyển một bố cục dùng bảng thành các vùng `header`, `nav`, `main`, `aside`, `footer` và dùng CSS Grid hoặc Flexbox để trình bày.
4. Giữ bảng thật cho dữ liệu có quan hệ hàng–cột, dùng `caption`, `th`, `scope` khi thích hợp.
5. Kiểm tra DOM, accessibility tree, thứ tự focus và hành vi khi CSS bị vô hiệu hóa.

## 1. Hai bài toán khác nhau: dữ liệu dạng bảng và bố cục trang

Một **bảng dữ liệu** diễn đạt mối quan hệ: một ô ở giao điểm giữa hàng và cột có ý nghĩa nhờ các tiêu đề liên quan.

Ví dụ:

| Bài học | Thời lượng (phút) | Trạng thái |
| --- | ---: | --- |
| Cấu trúc HTML | 30 | Hoàn thành |
| Liên kết | 25 | Đang học |
| Bảng dữ liệu | 40 | Chưa bắt đầu |

Ô “25” có nghĩa là **thời lượng của bài Liên kết**, không chỉ là một chữ số nằm ở cột giữa vì thiết kế muốn như thế.

Trong HTML, nên biểu diễn bằng bảng:

```html
<table>
  <caption>Tiến độ các bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Thời lượng (phút)</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>30</td>
      <td>Hoàn thành</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>25</td>
      <td>Đang học</td>
    </tr>
    <tr>
      <th scope="row">Bảng dữ liệu</th>
      <td>40</td>
      <td>Chưa bắt đầu</td>
    </tr>
  </tbody>
</table>
```

Trong ví dụ này:

- `table` cho biết các ô tạo thành một tập dữ liệu dạng bảng.
- `caption` đặt tên bảng.
- `th scope="col"` xác định tiêu đề cột.
- `th scope="row"` xác định tiêu đề của từng hàng.
- `td` chứa những giá trị dữ liệu tương ứng.

Ngược lại, một trang gồm **logo – menu – bài viết – danh sách liên quan – chân trang** không có mối quan hệ ô dữ liệu kiểu đó. Người dùng cần biết vùng nào là điều hướng, vùng nào là nội dung chính, chứ không cần nghe “hàng 1, cột 2”.

### Câu hỏi quyết định quan trọng

**Nếu bỏ hết đường viền và cách sắp đặt theo cột, nội dung có còn cần khái niệm hàng và cột để được hiểu không?**

- Nếu **có**, nhiều khả năng đó là bảng dữ liệu.
- Nếu **không**, rất có thể bạn đang muốn dàn trang, tạo thẻ sản phẩm, trình bày biểu mẫu hoặc chia cột văn bản; hãy tìm cấu trúc HTML phù hợp và dùng CSS cho cách hiển thị.
- Nếu chưa rõ, hãy xem người dùng có cần **đối chiếu một giá trị với tiêu đề hàng và cột** hay không, thay vì chỉ nhìn giao diện mẫu.

Không phải mọi nội dung được trình bày thành ô vuông đều là bảng dữ liệu. Một lưới sáu thẻ khóa học có thể là **danh sách**; sáu mục điều hướng có thể là **liên kết trong `nav`**; một form hai cột vẫn phải có **`label` và trường nhập**.

## 2. Vì sao bảng dàn trang từng phổ biến nhưng không phù hợp với trang HTML thông thường?

Ví dụ bố cục bằng bảng:

```html
<table>
  <tr>
    <td colspan="2">
      <h1>Thư viện HTML</h1>
    </td>
  </tr>
  <tr>
    <td>
      <a href="/html">HTML</a>
      <a href="/css">CSS</a>
    </td>
    <td>
      <h2>Bài mới</h2>
      <p>Giới thiệu cấu trúc trang HTML.</p>
    </td>
  </tr>
  <tr>
    <td colspan="2">Liên hệ và điều khoản</td>
  </tr>
</table>
```

Mục đích của người viết là tạo một đầu trang rộng, một cột menu bên trái, một cột bài viết bên phải và một chân trang. Nhưng khi trình duyệt tạo DOM, nó vẫn tạo **cấu trúc bảng**: bảng có hàng, ô và các thuộc tính gộp cột. Nếu các phần tử cần thiết không được viết rõ, bộ phân tích HTML cũng có thể tự tạo cấu trúc như `tbody` theo quy tắc phân tích.

Bảng trên còn thiếu những mốc ngữ nghĩa quan trọng:

- Không có `header` cấp trang để giới thiệu website.
- Không có `nav` để chỉ ra nhóm liên kết điều hướng.
- Không có `main` để nhận diện nội dung chính.
- Không có `footer` cấp trang cho nội dung cuối trang.
- Không có dữ liệu mà các ô `td` cần được hiểu theo hàng/cột.

**HTML có thể hiển thị được không đồng nghĩa HTML diễn đạt đúng ý nghĩa.** Việc trình duyệt vẽ hai cột như mong muốn không biến menu và bài viết thành dữ liệu dạng bảng.

### Các vấn đề thường gặp

| Khía cạnh | Bảng dùng để dàn trang | Cách tiếp cận phù hợp hơn |
| --- | --- | --- |
| Ý nghĩa | Phát tín hiệu bảng/hàng/ô, dù dữ liệu không có quan hệ đó | `header`, `nav`, `main`, `aside`, `footer` |
| Trình đọc màn hình | Có thể công bố bảng hoặc cho phép duyệt theo ô gây mất ngữ cảnh | Landmark và heading giúp điều hướng đúng vai trò |
| Thay đổi giao diện | Phụ thuộc bố trí hàng, cột, `colspan` và `rowspan` | CSS Grid/Flexbox quy định bố cục |
| Màn hình nhỏ | Các cột cứng có thể bị nén hoặc tạo cuộn ngang | Media query và layout linh hoạt |
| Thứ tự nguồn | Nội dung thường bị viết theo hàng của bố cục | Đặt DOM theo trình tự nội dung hợp lý |
| Bảo trì | Đổi bố cục phải can thiệp vào cấu trúc ô | Đổi CSS mà giữ nguyên cấu trúc ngữ nghĩa |
| Tải CSS lỗi | Vẫn là cấu trúc bảng, thường chưa phải thứ tự đọc tốt | Nội dung theo luồng HTML tự nhiên vẫn hiểu được |

Mức độ khó khăn thực tế phụ thuộc trình duyệt và công nghệ hỗ trợ. Một số trình đọc màn hình có thể có cơ chế nhận diện hoặc bỏ qua bảng được dùng để dàn trang, nhưng **không nên dựa vào phỏng đoán đó để chọn sai phần tử**.

## 3. Đọc sai thứ tự: rủi ro không chỉ nằm ở giao diện

Trong bảng, nội dung thường được viết theo hàng, từ ô trước đến ô sau:

```html
<table>
  <tr>
    <td>Khối điều hướng A</td>
    <td>Tiêu đề bài học</td>
  </tr>
  <tr>
    <td>Khối điều hướng B</td>
    <td>Đoạn đầu của bài học</td>
  </tr>
</table>
```

Khi nhìn trên màn hình, người dùng có thể thấy:

```text
CỘT TRÁI             CỘT PHẢI
Khối điều hướng A     Tiêu đề bài học
Khối điều hướng B     Đoạn đầu của bài học
```

Nhưng thứ tự các nút trong DOM theo từng hàng là:

```text
1. Khối điều hướng A
2. Tiêu đề bài học
3. Khối điều hướng B
4. Đoạn đầu của bài học
```

Người nghe nội dung theo thứ tự tài liệu có thể nhận được **một đoạn menu, một đoạn bài, rồi lại menu**, không phải hai vùng mạch lạc. Việc thay đổi màu nền hay viền ô không sửa được trình tự này.

**Thứ tự DOM không phải lúc nào cũng giống mọi chế độ đọc của trình đọc màn hình**, nhưng nó là nền tảng quan trọng cho thứ tự trình bày nội dung, di chuyển tuần tự và nhiều hành vi bàn phím. Thiết kế nên làm cho thứ tự nguồn có nghĩa ngay khi không có CSS.

### Bố cục có hai cột cần bắt đầu từ thứ tự nội dung

Thứ tự nguồn có thể được thiết kế như sau:

```text
header
  └── tên website
nav
  └── các liên kết điều hướng
main
  └── h1, nội dung bài viết, liên kết chính
aside
  └── tài liệu liên quan
footer
  └── thông tin cuối trang
```

Sau đó dùng CSS để dàn `main` và `aside` thành hai cột khi màn hình đủ rộng. Khi tắt CSS, thứ tự trên vẫn tự nhiên và dễ hiểu.

## 4. Chuyển từ bảng dàn trang sang HTML ngữ nghĩa

### 4.1. Trước khi sửa: tách nội dung khỏi các ô

Giả sử trang hiện tại:

```html
<table class="layout">
  <tr>
    <td colspan="2">WEB_HTML</td>
  </tr>
  <tr>
    <td>
      <a href="/bai-hoc">Bài học</a>
      <a href="/lien-he">Liên hệ</a>
    </td>
    <td>
      <h1>Học cấu trúc HTML</h1>
      <p>Viết trang có ngữ nghĩa rõ ràng.</p>
    </td>
  </tr>
</table>
```

Bước đầu không phải “đổi toàn bộ `td` thành `div`”. Hãy xác định **ý nghĩa thật**:

- “WEB_HTML” là nhận diện website → phần đầu, có thể dùng `header`.
- Hai liên kết dẫn sang trang khác → nhóm `nav`.
- Tiêu đề và đoạn văn → nội dung chính `main`.
- Hai cột chỉ là **cách trình bày** → CSS, không cần ô dữ liệu.

### 4.2. Sau khi sửa: HTML diễn đạt vai trò

```html
<header class="site-header">
  <p><a href="/">WEB_HTML</a></p>
</header>

<div class="page-layout">
  <nav class="site-nav" aria-label="Chính">
    <ul>
      <li><a href="/bai-hoc">Bài học</a></li>
      <li><a href="/lien-he">Liên hệ</a></li>
    </ul>
  </nav>

  <main class="site-main">
    <h1>Học cấu trúc HTML</h1>
    <p>Viết trang có ngữ nghĩa rõ ràng.</p>
  </main>
</div>

<footer class="site-footer">
  <p>Thông tin về website và chính sách sử dụng.</p>
</footer>
```

Lớp `page-layout` là `div` **trung tính**, có mục đích gom các vùng để dàn trang. Dùng `div` trong trường hợp này là hợp lý: không có loại phần tử HTML riêng nào biểu diễn “khung chia hai cột”. Trong khi đó, `nav` và `main` giữ ngữ nghĩa của chính các vùng nội dung.

### 4.3. CSS Grid thay công việc của bảng

```css
.page-layout {
  display: grid;
  grid-template-columns: minmax(12rem, 1fr) minmax(0, 3fr);
  gap: 2rem;
  align-items: start;
}

.site-nav ul {
  margin: 0;
  padding-inline-start: 1.5rem;
}

@media (max-width: 48rem) {
  .page-layout {
    grid-template-columns: 1fr;
  }
}
```

Ý nghĩa:

- `display: grid` tạo hệ thống chia cột, **không thay cấu trúc DOM**.
- `grid-template-columns` xác định tỷ lệ giữa menu và nội dung chính khi đủ chỗ.
- `gap` tạo khoảng cách mà không cần ô trống hoặc thuộc tính `cellspacing`.
- Ở màn hình hẹp, media query chuyển về **một cột**.
- HTML vẫn là header, nav, main, footer; CSS chỉ phụ trách vị trí và kích thước.

Không cần tạo hàng rỗng trong bảng để đẩy nội dung xuống hoặc tạo ô chỉ chứa khoảng trắng. Đó là những nhiệm vụ của `margin`, `padding` và `gap` trong CSS.

## 5. Ví dụ trang hoàn chỉnh: bố cục thay đổi theo màn hình

Mẫu dưới đây dùng HTML có ngữ nghĩa cho một trang tài liệu, đồng thời thể hiện cách dàn các vùng bằng CSS mà không dùng bảng để tổ chức toàn trang.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cấu trúc trang HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Trang minh họa phần đầu, điều hướng, nội dung chính và vùng liên quan.">

  <style>
    body {
      margin: 0;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    .site-header,
    .site-footer {
      padding: 1rem;
      background: #edf3fa;
    }

    .site-header a {
      color: #173a68;
    }

    .skip-link {
      position: absolute;
      top: -10rem;
      left: 1rem;
      z-index: 10;
      padding: 0.6rem 1rem;
      background: white;
      color: black;
    }

    .skip-link:focus {
      top: 0.5rem;
      outline: 3px solid #0b57d0;
    }

    .page-layout {
      display: grid;
      grid-template-columns: minmax(10rem, 1fr) minmax(0, 3fr);
      gap: 1.5rem;
      max-width: 75rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .site-nav,
    .related {
      padding: 0.75rem;
      border: 1px solid #aaa;
    }

    .site-main {
      min-width: 0;
    }

    .related {
      margin-block-start: 1.5rem;
    }

    @media (max-width: 50rem) {
      .page-layout {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>

<body>
  <a class="skip-link" href="#noi-dung">Đến nội dung chính</a>

  <header class="site-header">
    <p><a href="/">WEB_HTML</a></p>
  </header>

  <div class="page-layout">
    <nav class="site-nav" aria-label="Chính">
      <ul>
        <li><a href="/html">HTML</a></li>
        <li><a href="/css">CSS</a></li>
        <li><a href="/bai-tap">Bài tập</a></li>
      </ul>
    </nav>

    <div>
      <main class="site-main" id="noi-dung" tabindex="-1">
        <article>
          <h1>Cấu trúc trang HTML</h1>
          <p>
            Một trang tốt phân biệt vùng điều hướng với nội dung chính.
          </p>

          <h2>Phần tử ngữ nghĩa</h2>
          <p>
            Dùng header, nav, main, article và footer theo ý nghĩa.
          </p>

          <p><a href="/html/thuc-hanh">Thực hành cấu trúc trang</a></p>
        </article>
      </main>

      <aside class="related" aria-labelledby="related-title">
        <h2 id="related-title">Đọc thêm</h2>
        <ul>
          <li><a href="/html/landmark">Landmark HTML</a></li>
          <li><a href="/html/danh-sach">Danh sách HTML</a></li>
        </ul>
      </aside>
    </div>
  </div>

  <footer class="site-footer">
    <p>© WEB_HTML. <a href="/lien-he">Liên hệ</a></p>
  </footer>
</body>
</html>
```

### Phân tích

1. `header` chứa nhận diện website; `nav` chứa danh sách các liên kết điều hướng; `main` chứa bài học và `aside` chứa tài liệu liên quan.
2. `page-layout` và `div` bên trong là những **khung bố cục trung tính**, không phải bảng dữ liệu. Chúng không tạo thêm ngữ nghĩa giả.
3. CSS Grid chia hai cột khi rộng và một cột khi hẹp. **Không có `table`, `tr` hay `td` dùng để dàn trang**.
4. `minmax(0, 3fr)` và `min-width: 0` giúp vùng nội dung có khả năng thu hẹp theo bố cục; nội dung dài vẫn cần quy tắc xử lý riêng.
5. Skip link giúp người dùng bàn phím bỏ qua các liên kết lặp lại và đến `main`.
6. Các URL như `/html`, `/css` và `/lien-he` là ví dụ; website thực tế phải triển khai trang đích.
7. Nếu CSS không tải, người dùng vẫn thấy **nội dung theo thứ tự nguồn** cùng liên kết và tiêu đề. Nếu JavaScript lỗi, cấu trúc cơ bản và điều hướng bằng `a href` vẫn dùng được.

### Vì sao `aside` nằm sau `main` trong DOM?

Đây là nội dung **bổ sung**. Khi không có CSS, người đọc gặp bài chính trước danh sách “Đọc thêm”, hợp lý hơn việc đưa phần phụ xen vào từng đoạn của bài. Một trang khác có thể có thứ tự nguồn khác theo mục đích; điều cần giữ là **thứ tự đọc hiểu được mà không dựa vào vị trí trực quan**.

## 6. CSS Grid và Flexbox khác nhau ở đâu?

Cả hai là công cụ bố cục, **không có ngữ nghĩa dữ liệu**.

| Công cụ | Phù hợp khi | Ví dụ |
| --- | --- | --- |
| CSS Grid | Bố cục hai chiều gồm hàng và cột, vùng nội dung chính/phụ | Trang có menu, bài viết và sidebar |
| Flexbox | Bố cục một chiều, căn và phân phối các mục | Hàng nút, menu ngang, nhóm điều khiển |
| `table` HTML | Dữ liệu thực sự cần quan hệ hàng/cột | Bảng điểm, giá, lịch trực, thống kê |

Một menu ngang bằng Flexbox:

```html
<nav aria-label="Chính">
  <ul class="menu">
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
```

```css
.menu {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.5rem;
  padding-inline-start: 1.25rem;
}
```

Các liên kết vẫn ở trong `nav` và `ul`; Flexbox chỉ đổi hình thức từ xếp dọc sang nằm ngang.

**Không phải cứ dùng Grid là giao diện trở thành bảng dữ liệu.** CSS Grid có khái niệm hàng và cột hình học, còn `table` HTML có **quan hệ dữ liệu hàng/cột**. Hai thứ có thể giống nhau khi nhìn nhưng không đồng nghĩa.

## 7. Lưới thẻ sản phẩm hoặc khóa học có phải bảng dữ liệu?

Giả sử trang giới thiệu ba khóa học:

```html
<section aria-labelledby="courses-heading">
  <h2 id="courses-heading">Khóa học hiện có</h2>

  <ul class="course-grid">
    <li>
      <article>
        <h3><a href="/khoa-hoc/html">HTML cơ bản</a></h3>
        <p>Học cấu trúc và ngữ nghĩa tài liệu.</p>
      </article>
    </li>
    <li>
      <article>
        <h3><a href="/khoa-hoc/css">CSS cơ bản</a></h3>
        <p>Tìm hiểu cách trình bày và bố cục.</p>
      </article>
    </li>
    <li>
      <article>
        <h3><a href="/khoa-hoc/js">JavaScript cơ bản</a></h3>
        <p>Làm quen với tương tác phía trình duyệt.</p>
      </article>
    </li>
  </ul>
</section>
```

Dùng CSS:

```css
.course-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));
  gap: 1rem;
  padding-inline-start: 1.5rem;
}

.course-grid > li {
  border: 1px solid #999;
  border-radius: 0.5rem;
  padding: 1rem;
}
```

Ba khóa học tạo thành một **tập hợp**, chứ không phải các giá trị ở giao điểm giữa hàng và cột của ma trận dữ liệu. Bởi vậy `ul`/`li` phù hợp, còn CSS Grid tạo giao diện các thẻ.

Nếu sau này thiết kế đổi từ ba cột sang một cột, **HTML không cần đổi**. Nếu CSS bị tắt, danh sách và nội dung từng khóa học vẫn hiểu được.

### Khi nào trang khóa học thật sự cần `table`?

Nếu người dùng muốn **so sánh thuộc tính của các khóa học** theo từng hàng và cột, có thể tạo một bảng như:

| Khóa học | Số buổi | Học phí |
| --- | ---: | ---: |
| HTML | 6 | 0 đồng |
| CSS | 8 | 0 đồng |
| JavaScript | 10 | 0 đồng |

Các con số chỉ minh họa. Lúc này người dùng đối chiếu giá trị theo **cột số buổi** và **cột học phí**, nên bảng dữ liệu là hợp lý. **Cùng một chủ đề có thể cần danh sách ở nơi này và bảng dữ liệu ở nơi khác**, tùy mục đích.

## 8. Biểu mẫu hai cột không phải một bảng

Một bố cục biểu mẫu có thể có nhãn bên trái và ô nhập bên phải. Điều này **không đủ lý do** để dùng `table`.

Không nên:

```html
<table>
  <tr>
    <td>Họ tên</td>
    <td><input name="name"></td>
  </tr>
  <tr>
    <td>Email</td>
    <td><input name="email"></td>
  </tr>
</table>
```

Ngoài việc dùng sai mục đích của bảng, hai ô chữ “Họ tên” và “Email” ở đây **không phải `label` gắn với input**. Người dùng công nghệ hỗ trợ có thể không nhận được tên trường đúng như mong muốn.

Cách tốt hơn:

```html
<form action="/lien-he" method="post" class="contact-form">
  <div class="form-row">
    <label for="full-name">Họ tên</label>
    <input id="full-name" name="name" autocomplete="name" required>
  </div>

  <div class="form-row">
    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required>
  </div>

  <button type="submit">Gửi liên hệ</button>
</form>
```

```css
.form-row {
  display: grid;
  grid-template-columns: minmax(8rem, 1fr) minmax(0, 2fr);
  gap: 0.75rem;
  align-items: center;
  margin-block-end: 1rem;
}

@media (max-width: 38rem) {
  .form-row {
    grid-template-columns: 1fr;
  }
}
```

`label for` gắn với `id` của trường nhập, mang ý nghĩa **nhãn điều khiển**; CSS Grid chỉ quyết định cách đặt nhãn cạnh ô nhập.

Đường dẫn `/lien-he` và xử lý `POST` cần được máy chủ triển khai. Nếu trang có JavaScript tăng cường biểu mẫu nhưng script lỗi, form vẫn có hành vi gửi theo HTML khi endpoint hoạt động.

### Đừng dùng `th` để “đặt tên trường” theo cột

Một bảng với `th` chứa “Họ tên” bên trái ô `input` có thể trông như đã “có nhãn” nhưng **`th` không thay thế `label` trong ngữ nghĩa biểu mẫu**. Các phần tử khác nhau phục vụ những mối quan hệ khác nhau. Với biểu mẫu, hãy ưu tiên `label`, `fieldset`/`legend` cho nhóm trường khi phù hợp, rồi dàn trang bằng CSS.

## 9. Bảng dữ liệu thật: giữ nguyên cấu trúc bảng và cải thiện cách trình bày

Tránh dùng bảng để **dàn trang** không có nghĩa là phải loại bỏ bảng khỏi website. Ngược lại, khi dữ liệu có quan hệ hàng–cột, `table` đúng ngữ nghĩa thường là lựa chọn tốt hơn những `div` giả bảng.

Ví dụ lịch học:

```html
<table class="schedule">
  <caption>Lịch học minh họa</caption>

  <thead>
    <tr>
      <th scope="col">Ngày</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời gian</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Thứ Hai</th>
      <td>Cấu trúc HTML</td>
      <td>08:00–09:00</td>
    </tr>
    <tr>
      <th scope="row">Thứ Tư</th>
      <td>Biểu mẫu</td>
      <td>08:00–09:30</td>
    </tr>
    <tr>
      <th scope="row">Thứ Sáu</th>
      <td>Bảng dữ liệu</td>
      <td>14:00–15:30</td>
    </tr>
  </tbody>
</table>
```

Tại đây `caption` nêu chủ đề bảng, `th scope="col"` gắn tiêu đề cột và `th scope="row"` đặt tên cho từng hàng. Thứ trong mỗi ô có thể được hiểu bằng tiêu đề tương ứng.

### 9.1. CSS trang trí bảng không làm bảng mất ý nghĩa

```css
.schedule {
  border-collapse: collapse;
  width: 100%;
}

.schedule th,
.schedule td {
  border: 1px solid #8b8b8b;
  padding: 0.6rem 0.75rem;
  text-align: start;
}

.schedule thead {
  background: #e8f0fa;
}

.schedule caption {
  font-weight: 700;
  margin-block-end: 0.5rem;
}
```

Việc đổi đường viền, nền và căn chữ không thay đổi mối quan hệ dữ liệu. Bảng vẫn là bảng trong HTML.

### 9.2. Khi màn hình nhỏ, đừng biến bảng thật thành bố cục giả

Một bảng nhiều cột có thể vượt chiều rộng điện thoại. Cách đơn giản là đặt **vùng cuộn ngang** quanh bảng:

```html
<div class="table-scroll">
  <table>
    <caption>So sánh ba gói dịch vụ</caption>
    <thead>
      <tr>
        <th scope="col">Gói</th>
        <th scope="col">Dung lượng</th>
        <th scope="col">Thời hạn</th>
        <th scope="col">Giá</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">A</th>
        <td>5 GB</td>
        <td>1 tháng</td>
        <td>50.000 đồng</td>
      </tr>
      <tr>
        <th scope="row">B</th>
        <td>10 GB</td>
        <td>1 tháng</td>
        <td>80.000 đồng</td>
      </tr>
    </tbody>
  </table>
</div>
```

```css
.table-scroll {
  max-width: 100%;
  overflow-x: auto;
}

.table-scroll table {
  min-width: 38rem;
  border-collapse: collapse;
}
```

Vùng cuộn giữ **bảng dữ liệu thật** thay vì đổi nó thành hàng thẻ bằng cách thao tác sai với `tr`/`td`. Khi cần cuộn bằng bàn phím, phải kiểm tra trên trình duyệt mục tiêu; nếu vùng cuộn không thể tiếp cận thuận tiện, cân nhắc cho nó khả năng focus với `tabindex="0"`, **tên dễ hiểu** và dấu focus rõ. Tránh thêm mọi vùng cuộn vào thứ tự Tab khi không cần thiết.

Khi người dùng cần phóng to rất lớn, cuộn bảng nhiều chiều có thể vẫn khó theo dõi. Với dữ liệu phức tạp, có thể cung cấp một dạng xem khác dễ đọc hơn hoặc chức năng tải dữ liệu, miễn là các mối quan hệ và thông tin quan trọng không bị mất.

### 9.3. Cẩn trọng khi áp dụng `display: grid` trực tiếp cho `table`

Có những mẹo CSS biến `table`, `tr` hoặc `td` thành `display: block`/`grid` nhằm tạo “bảng thẻ” trên điện thoại. Một số tổ hợp trình duyệt và công nghệ hỗ trợ có thể công bố bảng hoặc mối quan hệ ô khác với dự đoán khi thay đổi kiểu hiển thị sâu như vậy.

Không nên chọn cách đó mặc định. Nếu cần trình bày dữ liệu dạng thẻ, hãy thiết kế một **cách xem tương đương** rõ ngữ nghĩa và kiểm tra các cặp nhãn–giá trị, thay vì giả định mọi `th` sẽ tiếp tục gắn đúng mọi `td` sau khi thay đổi display.

## 10. Đừng dùng bảng để dựng layout rồi thêm ARIA để “xóa nghĩa”

Một cách sửa tạm cho bảng dàn trang cũ là:

```html
<table role="presentation">
  <tr>
    <td>
      <nav aria-label="Chính">
        <a href="/">Trang chủ</a>
      </nav>
    </td>
    <td>
      <main>
        <h1>Nội dung chính</h1>
      </main>
    </td>
  </tr>
</table>
```

`role="presentation"` (hoặc `role="none"`) có thể loại bỏ ngữ nghĩa bảng/hàng/ô trong những ngữ cảnh và tổ hợp công nghệ hỗ trợ phù hợp. Nhưng **đây không phải cách biến bảng dàn trang thành thiết kế tốt**:

- Nó không tự sắp xếp thứ tự DOM hợp lý.
- Nó không tạo responsive layout hoặc xử lý các cột quá hẹp.
- Hành vi ARIA chịu quy tắc về phần tử có thể focus/thuộc tính toàn cục và có thể khác nhau giữa môi trường hỗ trợ.
- Việc gắn presentation lên **bảng dữ liệu thật** có thể làm mất những mối quan hệ hàng–cột rất cần thiết.
- Bảng tiếp tục là cấu trúc phụ thuộc các ô, khó thay đổi và bảo trì.

Có thể cân nhắc vai trò trình bày khi **duy trì hệ thống cũ chưa thể sửa ngay**, sau khi xác nhận bảng thực sự chỉ dàn trang và thực hiện kiểm tra trợ năng. Nhưng với code mới hoặc khi có cơ hội cải tiến, **sửa cấu trúc HTML + CSS** là giải pháp nên ưu tiên.

### Vì sao không đặt `role="presentation"` cho mọi `table`?

Nếu một bảng thật chứa các số liệu với `th` và `td`, công nghệ hỗ trợ cần nhận diện quan hệ đó. Vô hiệu hóa ngữ nghĩa bảng có thể làm người dùng khó đối chiếu tiêu đề cột và giá trị. **ARIA không phải công cụ để hợp thức hóa việc chọn phần tử sai; nó cũng không nên xóa ý nghĩa của phần tử đúng.**

## 11. Những trường hợp dễ nhầm giữa bảng và bố cục

| Nội dung | Nên chọn | Lý do |
| --- | --- | --- |
| Logo, menu, bài viết, chân trang | `header`, `nav`, `main`, `footer` + CSS | Là các vùng của trang |
| Ảnh và chú thích nằm cạnh nhau | `figure`, `figcaption` + CSS | Quan hệ hình–chú thích, không phải dữ liệu theo cột |
| Các bước đăng ký liên tiếp | `ol` + CSS | Trật tự thao tác có ý nghĩa |
| Nhóm tiện ích/tính năng | `ul` + CSS Grid | Tập hợp các mục, không phải ma trận |
| Tên thuộc tính và mô tả | `dl` với `dt`/`dd` | Quan hệ thuật ngữ–mô tả |
| Form hai cột nhãn và ô nhập | `form`, `label`, `input` + CSS | Quan hệ nhãn–điều khiển |
| Bảng điểm môn học với nhiều cột | `table`, `caption`, `th`, `td` | Dữ liệu cần đối chiếu theo hàng/cột |
| Dữ liệu tài chính theo tháng và loại chi phí | `table` | Quan hệ các hàng/cột thiết yếu |
| Biểu đồ đường và số liệu gốc | SVG/ảnh kèm bảng dữ liệu tương ứng | Đồ họa và bảng có vai trò bổ sung |
| Menu chân trang ở nhiều cột | `nav` và các danh sách liên kết + CSS | Nhóm điều hướng, không phải bảng |

### Tình huống ngoại lệ: HTML email

Một số hệ thống gửi **email HTML** vẫn dùng bảng để dàn trang vì mức hỗ trợ CSS giữa các ứng dụng đọc email không đồng nhất. Đó là bối cảnh tương thích riêng; nó **không làm bảng dàn trang trở thành lựa chọn mặc định đúng cho website**.

Khi làm email HTML, cần kiểm tra các ứng dụng đọc thư mục tiêu và các kỹ thuật trợ năng phù hợp. Không nên bê nguyên cấu trúc email sang trang web rồi coi đó là thiết kế hiện đại.

## 12. Không để CSS quyết định nghĩa của nội dung

Với một trang đã xây đúng ngữ nghĩa, CSS có thể đổi số cột, kích thước hoặc vị trí mà vẫn giữ nội dung:

```html
<div class="layout">
  <main>
    <h1>Tiêu đề bài học</h1>
    <p>Nội dung quan trọng.</p>
  </main>

  <aside aria-labelledby="extra-title">
    <h2 id="extra-title">Tài liệu tham khảo</h2>
    <p>Nội dung bổ sung.</p>
  </aside>
</div>
```

```css
.layout {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(12rem, 1fr);
  gap: 2rem;
}

@media (max-width: 48rem) {
  .layout {
    grid-template-columns: 1fr;
  }
}
```

Nếu CSS bị tắt, người dùng đọc `main` trước `aside`. Đó chính là trình tự người viết muốn.

### Tránh dùng CSS để đánh lừa thứ tự nhìn thấy

Ví dụ rủi ro:

```css
/* Chỉ thay vị trí thị giác, không thay thứ tự DOM. */
.layout aside {
  order: -1;
}
```

Thuộc tính `order` tác động lên Flex/Grid item trong ngữ cảnh tương ứng. Nó có thể đổi thứ tự trực quan, trong khi **thứ tự DOM và nhiều cơ chế điều hướng bàn phím vẫn theo nguồn**. Nếu người dùng nhìn thấy sidebar trước nhưng focus di chuyển đến bài trước, trải nghiệm có thể thiếu nhất quán.

Với bố cục thông thường, hãy chọn **thứ tự DOM đúng ý nghĩa** rồi thiết kế CSS sao cho thứ tự nhìn thấy tương thích, thay vì dùng `order` để che một thứ tự nguồn sai.

### Có nên dùng `display: contents` để bỏ khung `div`?

`display: contents` có thể khiến phần tử không tạo hộp bố cục riêng, giúp các phần tử con tham gia layout cha. Nhưng điều này cũng từng có các khác biệt về accessibility tree ở một số nền tảng. Không cần dùng nó chỉ để tránh một `div` trung tính; chọn cấu trúc HTML rõ, Grid phù hợp rồi kiểm tra trên trình duyệt mục tiêu.

## 13. Kiểm tra cấu trúc qua View Source, DOM và công nghệ hỗ trợ

### 13.1. Trong mã nguồn HTML

Mở **View Page Source** và tìm các phần tử:

- Có `table` nào bao toàn bộ header, menu, main hoặc footer không?
- Mỗi `table` có thực sự chứa dữ liệu ở giao điểm giữa hàng và cột không?
- Bảng dữ liệu có tiêu đề/quan hệ `th` đúng với nội dung không?
- Các vùng trang có `main`, `nav` và heading phù hợp không?

Không phải cứ thấy `table` là có lỗi: cần **đọc mục đích nội dung**, không chỉ đếm thẻ.

### 13.2. Trong DevTools → Elements

Kiểm tra:

1. Trình duyệt đã xây cây DOM nào từ nguồn? `tbody` có được tự tạo khi HTML không ghi rõ không?
2. Liệu `nav` có chứa liên kết thật? `main` có nội dung chính?
3. Khi đổi viewport, CSS có làm các mục chuyển vị trí thị giác mà thứ tự DOM không đổi?
4. Các bảng thật có `caption`, `thead`, `tbody`, `th scope` phù hợp không?
5. Có phần tử hoặc nội dung bị ẩn do CSS nhưng vẫn đang được lấy làm cấu trúc điều hướng không?

Trong Console, có thể khảo sát:

```js
const tables = [...document.querySelectorAll("table")];

console.log("Số phần tử table:", tables.length);

for (const table of tables) {
  console.log({
    caption: table.caption?.textContent?.trim() ?? "(không có)",
    rows: table.rows.length,
    headers: table.querySelectorAll("th").length,
    excerpt: table.textContent.trim().slice(0, 100)
  });
}
```

Đoạn mã giúp liệt kê bảng, **không tự phân loại bảng đúng hay sai**. Bảng không có `th` có thể là bảng dàn trang, nhưng cũng có thể là bảng dữ liệu được khai báo chưa đầy đủ; bạn cần xem ý nghĩa và cách sử dụng.

### 13.3. Accessibility tree và thử nghiệm trình đọc màn hình

Nếu có công nghệ hỗ trợ, hãy kiểm tra:

- Người dùng có gặp một cấu trúc **table** không mong đợi khi đi qua vùng menu hoặc bài viết?
- Họ có thể nhảy đến landmark **main** và **navigation** đúng không?
- Với bảng thật, họ có thể đối chiếu ô dữ liệu với tiêu đề hàng và cột không?
- Có yếu tố quan trọng nào chỉ được nhận ra nhờ vị trí cột hoặc màu nền không?
- Tại viewport nhỏ, thứ tự đọc/focus có hợp lý so với nội dung nhìn thấy không?

Công cụ tự động có thể phát hiện thiếu nhãn, thiếu header hoặc quan hệ không rõ, nhưng không thể luôn xác định **ý định thực tế của dữ liệu**. Cần kết hợp kiểm tra thủ công.

### 13.4. Thử khi CSS hoặc JavaScript không hoạt động

Tắt CSS hoặc mô phỏng mạng chậm:

- Có đọc được tiêu đề và nội dung chính theo thứ tự tự nhiên không?
- Menu có còn là danh sách liên kết thật, chứ không phải các phần tử chỉ gắn sự kiện JavaScript?
- Biểu mẫu có `label` và nút gửi đúng loại?
- Bảng dữ liệu thật có còn hàng, cột và tiêu đề để đối chiếu?
- Hình ảnh quan trọng có `alt`, nội dung chính có phụ thuộc ảnh hoặc script để xuất hiện không?

Với tài liệu học tập, các phép thử này giúp xác nhận nội dung **không phụ thuộc hoàn toàn vào lớp trình bày**.

## 14. Những lỗi phổ biến khi thay bảng dàn trang

**“Cứ thay mọi `table` bằng `div` là đúng.”** Không. Bảng dữ liệu thật cần `table`; trang không có bảng cũng cần những phần tử có ngữ nghĩa như `nav`, `main`, `section`, `label` và danh sách. `div` chỉ là khung trung tính khi không có phần tử chuyên biệt hơn.

**“Bảng dàn trang chỉ sai vì không responsive.”** Responsive là một vấn đề, nhưng còn có ngữ nghĩa bảng sai, thứ tự DOM khó hiểu, thiếu landmark và khó bảo trì.

**“Thêm `role="presentation"` giải quyết tất cả.”** Không. ARIA có thể ảnh hưởng cách công nghệ hỗ trợ công bố bảng, nhưng không sửa thứ tự nguồn, cách dàn cột hoặc quan hệ nội dung bị viết sai.

**“Hai cột dữ liệu lúc nào cũng phải dùng bảng.”** Không. Hai cột nhãn–ô nhập của form cần `label` và `input`; hai cột thẻ khóa học có thể là `ul`/`li`. Mối quan hệ dữ liệu quyết định loại phần tử.

**“CSS Grid là bảng dữ liệu hiện đại.”** CSS Grid là công cụ layout. Một lưới hình học không tự cung cấp `caption` hay quan hệ tiêu đề ô như bảng HTML.

**“Một bảng thật có nhiều cột thì phải đổi hết thành các thẻ trên điện thoại.”** Không nhất thiết. Có thể giữ bảng, bổ sung vùng cuộn ngang, điều chỉnh kích thước và kiểm tra reflow. Nếu tạo dạng xem thay thế, cần giữ đủ tên và giá trị cho từng dữ liệu.

**“`th` ở cột trái là nhãn của mọi `input`.”** Không. `th` giúp bảng diễn đạt tiêu đề hàng/cột; `label` liên kết với điều khiển form.

**“Thứ tự visual đã đúng thì thứ tự đọc luôn đúng.”** Không. CSS `order`, vị trí Grid và cách dàn nhiều cột có thể khác thứ tự DOM. Cần kiểm tra bàn phím và công nghệ hỗ trợ.

**“Nếu không dùng bảng, mất đi các đường viền và khoảng cách ô.”** Không. CSS cung cấp `border`, `padding`, `gap`, `grid-template-columns` và nhiều cách căn chỉnh phù hợp.

## 15. Bài tập thực hành

### Bài 1: Phân loại bảng thật và bố cục

Với mỗi tình huống, cho biết có nên dùng `table` hay không:

1. Danh sách điểm theo tên học viên, môn và điểm số.
2. Trang có header ở trên, menu bên trái, bài viết bên phải.
3. Ba thẻ sản phẩm được xếp cùng một hàng.
4. Lịch trực gồm ngày, ca sáng và ca chiều.
5. Biểu mẫu nhập tên và email, nhãn nằm bên trái ô nhập.
6. Một danh sách tên thuật ngữ và giải thích tương ứng.

Giải thích dựa trên **quan hệ nội dung**, không dựa trên số cột nhìn thấy.

### Bài 2: Sửa trang dùng bảng dàn bố cục

Cho đoạn HTML:

```html
<table>
  <tr>
    <td colspan="2">Cổng học tập</td>
  </tr>
  <tr>
    <td>
      <a href="/mon-hoc">Môn học</a>
      <a href="/lien-he">Liên hệ</a>
    </td>
    <td>
      <h1>Học HTML</h1>
      <p>Nội dung bài học.</p>
    </td>
  </tr>
</table>
```

Yêu cầu: viết lại bằng `header`, `nav`, `main` và một khung `div` nếu cần, không dùng `table` để dàn trang. Thêm CSS hai cột và một cột khi màn hình hẹp.

### Bài 3: Giữ bảng dữ liệu đúng nghĩa

Viết bảng thống kê ba tuần học, có các cột “Tuần”, “Số bài hoàn thành” với dữ liệu:

| Tuần | Số bài hoàn thành |
| --- | ---: |
| 1 | 2 |
| 2 | 5 |
| 3 | 4 |

Yêu cầu: `caption`, tiêu đề cột bằng `th scope="col"`, tiêu đề hàng bằng `th scope="row"` và giá trị dữ liệu bằng `td`. Đề xuất CSS tạo đường viền rõ ràng mà không làm mất cấu trúc bảng.

### Bài 4: Hai kiểu giao diện có cùng dữ liệu nội dung

Bạn đang thiết kế ba thẻ khóa học “HTML”, “CSS”, “JavaScript”. Trên desktop, chúng xếp thành ba cột; trên điện thoại, chúng xếp thành một cột.

1. Chọn cấu trúc HTML có ngữ nghĩa.
2. Viết CSS thực hiện đổi số cột.
3. Giải thích vì sao không cần `table` hoặc thao tác DOM bằng JavaScript để đổi bố cục.

### Bài 5: Phát hiện lỗi trong form

Một form dùng:

```html
<table>
  <tr>
    <th>Họ tên</th>
    <td><input id="name" name="name"></td>
  </tr>
</table>
```

Hãy sửa để trường có nhãn đúng và bố cục vẫn có thể đặt nhãn cạnh input.

### Bài 6: Đánh giá `role="presentation"`

Nhóm bảo trì thấy một bảng gồm header, menu, bài viết. Một người đề nghị thêm `role="presentation"` để kết thúc công việc. Hãy liệt kê:

1. Điều thuộc tính có thể tác động tới.
2. Hai vấn đề mà thuộc tính **không tự giải quyết**.
3. Giải pháp dài hạn phù hợp hơn.

### Bài 7: Bảng thật trên màn hình nhỏ

Một bảng có 10 cột bị tràn ngoài điện thoại. Hãy đề xuất cách xử lý mà **không xóa ngữ nghĩa hàng/cột**, cách kiểm tra cuộn bằng bàn phím và một lựa chọn bổ sung nếu người dùng cần đọc từng bản ghi ở dạng đơn giản.

## 16. Đáp án tham khảo

### Đáp án bài 1

1. Dùng `table`: điểm số cần đối chiếu theo hàng học viên và cột môn.
2. Không dùng `table`: đây là các vùng trang; dùng `header`, `nav`, `main` và CSS.
3. Không dùng `table` mặc định: đó là một tập hợp thẻ; có thể dùng `ul` và CSS Grid.
4. Dùng `table` nếu biểu diễn lịch trực theo ngày và ca.
5. Không dùng `table`: form cần `label`, `input` và CSS Grid/Flexbox.
6. Dùng `dl` nếu thật sự là các cặp thuật ngữ–mô tả; không cần bảng.

### Đáp án bài 2

```html
<header>
  <p><a href="/">Cổng học tập</a></p>
</header>

<div class="layout">
  <nav aria-label="Chính">
    <ul>
      <li><a href="/mon-hoc">Môn học</a></li>
      <li><a href="/lien-he">Liên hệ</a></li>
    </ul>
  </nav>

  <main>
    <h1>Học HTML</h1>
    <p>Nội dung bài học.</p>
  </main>
</div>
```

```css
.layout {
  display: grid;
  grid-template-columns: minmax(10rem, 1fr) minmax(0, 3fr);
  gap: 1.5rem;
}

@media (max-width: 48rem) {
  .layout {
    grid-template-columns: 1fr;
  }
}
```

Vai trò các vùng được biểu diễn bằng HTML; bố cục thay đổi trong CSS. Khi không có CSS, nội dung vẫn có trình tự hợp lý.

### Đáp án bài 3

```html
<table class="progress">
  <caption>Số bài đã hoàn thành theo tuần</caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Số bài hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>2</td></tr>
    <tr><th scope="row">2</th><td>5</td></tr>
    <tr><th scope="row">3</th><td>4</td></tr>
  </tbody>
</table>
```

```css
.progress {
  border-collapse: collapse;
}

.progress th,
.progress td {
  border: 1px solid #777;
  padding: 0.5rem;
}
```

Đây là bảng dữ liệu vì mỗi số bài hoàn thành gắn với một tuần và tên cột tương ứng.

### Đáp án bài 4

```html
<ul class="courses">
  <li><a href="/html">HTML</a></li>
  <li><a href="/css">CSS</a></li>
  <li><a href="/javascript">JavaScript</a></li>
</ul>
```

```css
.courses {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 40rem) {
  .courses {
    grid-template-columns: 1fr;
  }
}
```

Ba mục là danh sách. CSS quyết định số cột; không cần biến danh sách thành bảng dữ liệu hay dựng lại DOM theo màn hình.

### Đáp án bài 5

```html
<form action="/luu" method="post">
  <div class="form-row">
    <label for="name">Họ tên</label>
    <input id="name" name="name" autocomplete="name" required>
  </div>
  <button type="submit">Lưu</button>
</form>
```

```css
.form-row {
  display: grid;
  grid-template-columns: 10rem minmax(0, 1fr);
  gap: 0.75rem;
}
```

`label for="name"` gắn với `input id="name"`. Mục tiêu của bảng dữ liệu và biểu mẫu là khác nhau; bố cục hai cột có thể được thực hiện bằng CSS.

### Đáp án bài 6

`role="presentation"` có thể ảnh hưởng cách bảng được công bố trong accessibility tree, tùy quy tắc và mức hỗ trợ. Nó **không sửa thứ tự DOM**, không tạo bố cục responsive và không tự biến ô chứa menu thành `nav`. Giải pháp dài hạn là tách nội dung thành header/nav/main/footer đúng vai trò rồi dàn bằng CSS Grid hoặc Flexbox; chỉ cân nhắc vai trò presentation như một biện pháp tương thích có kiểm tra trong quá trình chuyển đổi hệ thống cũ.

### Đáp án bài 7

Đặt bảng trong vùng `div` có `overflow-x: auto`, giữ `table`, `caption`, `th` và `td` đúng cấu trúc. Trên trình duyệt mục tiêu, thử cuộn ngang bằng bàn phím và kiểm tra dấu focus; nếu cần thêm `tabindex="0"`, cung cấp tên cho vùng cuộn và không thêm điểm Tab thừa không cần thiết. Nếu 10 cột quá khó theo dõi, có thể bổ sung dạng xem **từng bản ghi với nhãn–giá trị rõ** hoặc chức năng chọn cột cần xem, bảo đảm không làm mất dữ liệu quan trọng.

## 17. Checklist trước khi dùng `table`

1. **Mục đích:** dữ liệu có quan hệ hàng/cột thật, hay chỉ là bố cục nhìn giống lưới?
2. **Ngữ nghĩa:** nếu là vùng trang, đã dùng `header`, `nav`, `main`, `aside`, `footer` theo ý nghĩa?
3. **Nhóm nội dung:** nếu là tập hợp thẻ, có nên dùng `ul`/`li`? Nếu là cặp tên–mô tả, có nên dùng `dl`?
4. **Biểu mẫu:** trường nhập có `label` đúng thay vì dùng `td` hoặc `th` giả làm nhãn?
5. **CSS:** Grid/Flexbox có phụ trách số cột, khoảng cách, kích thước thay cho cấu trúc ô dữ liệu?
6. **Thứ tự nguồn:** khi tắt CSS, người dùng có đọc nội dung theo trình tự tự nhiên và hợp lý?
7. **Bàn phím:** thứ tự Tab có khớp cách người dùng nhìn và thao tác trên giao diện?
8. **Trình đọc màn hình:** có bảng giả gây rối, thiếu landmark, hoặc bảng thật thiếu quan hệ tiêu đề không?
9. **Bảng đúng nghĩa:** có `caption` và `th scope` thích hợp khi dữ liệu cần nhãn hàng/cột?
10. **Responsive:** layout có chuyển cột hợp lý; bảng thật có giải pháp khi nhiều cột tràn màn hình?
11. **ARIA:** có đang dùng `role="presentation"` để che một cấu trúc sai thay vì sửa HTML gốc?
12. **Tải lỗi:** nếu CSS hoặc JavaScript không hoạt động, nội dung chính, liên kết, biểu mẫu và bảng dữ liệu vẫn hiểu và dùng được?

**Nguyên tắc cốt lõi:** `table` diễn đạt **mối quan hệ dữ liệu**, không phải **bộ khung để xếp mọi thứ trên trang**. Hãy xây HTML theo ý nghĩa nội dung trước, rồi giao việc tạo hàng, cột, khoảng cách và responsive layout cho CSS. Giữ `table` cho dữ liệu thực sự cần đối chiếu theo hàng–cột, còn các vùng trang, danh sách và biểu mẫu nên dùng phần tử chuyên biệt. Cách làm này tạo DOM rõ ràng, hỗ trợ điều hướng và giữ nội dung có ích khi lớp trình bày không hoạt động.
