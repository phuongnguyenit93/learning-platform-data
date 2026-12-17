# Preload và lựa chọn tài nguyên quan trọng thực sự cần sớm

**Chương:** Tải tài nguyên  
**Học phần:** WEB_HTML

Một trang giới thiệu khóa học có tiêu đề, nút “Bắt đầu học” và một ảnh lớn ở đầu trang. HTML đã được trả về, nhưng người đọc vẫn phải chờ ảnh chính xuất hiện. Người phát triển thêm một loạt thẻ `<link rel="preload">` cho **mọi ảnh, mọi font, mọi tệp CSS và JavaScript**, hy vọng trang sẽ nhanh hơn. Kết quả không chắc như mong đợi: mạng bận tải ảnh cuối trang, CSS quan trọng có thể bị tranh băng thông, và DevTools cảnh báo một số tài nguyên được preload nhưng không dùng.

Vấn đề không nằm ở việc `preload` luôn tốt hoặc luôn xấu. Vấn đề là phải chọn được **tài nguyên thật sự quan trọng cho trải nghiệm hiện tại**, được trình duyệt phát hiện quá muộn nếu không có chỉ dẫn, rồi kiểm tra xem việc tải sớm đó có giúp ích trong điều kiện thực tế hay không.

Ví dụ một trang có ảnh đại diện bài học nằm ngay trong vùng nhìn đầu tiên:

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/assets/html-hero.webp"
  >
</head>

<body>
  <main>
    <h1>Học HTML ngữ nghĩa</h1>
    <img
      src="/assets/html-hero.webp"
      alt="Minh họa cây cấu trúc của tài liệu HTML"
      width="1200"
      height="675"
    >
  </main>
</body>
```

Trong trường hợp phù hợp, thẻ preload giúp trình duyệt **biết sớm URL ảnh** ngay khi đang phân tích phần `<head>`. Tuy nhiên, nếu ảnh vốn đã được trình duyệt phát hiện rất sớm từ `<img>` hoặc bộ quét tài nguyên, preload có thể **không đem lại lợi ích đáng kể**. Nếu URL, chế độ CORS hay biến thể ảnh không khớp, nó thậm chí có thể dẫn đến **một request không được tái sử dụng**.

Bài này thuộc module **WEB_HTML**: xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; hiểu cách trình duyệt parse tài liệu, xây DOM và tải tài nguyên để trang vẫn sử dụng được khi mạng chậm hoặc có lỗi.

**Trọng tâm:** `rel="preload"` là một gợi ý về **phát hiện và mức độ cấp thiết của tài nguyên cho trang hiện tại**. Nó không thay thế việc xây dựng HTML tốt, chọn đúng ảnh và font, quản lý CSS/JavaScript, hoặc đo hiệu năng bằng dữ liệu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt việc **phát hiện tài nguyên**, **tải tài nguyên**, **áp dụng/giải mã/thực thi tài nguyên** và **hiển thị nội dung**.
2. Giải thích khi nào `<link rel="preload" as="...">` hữu ích và khi nào nó chỉ tạo thêm cạnh tranh băng thông.
3. Dùng đúng `href`, `as`, `type`, `media`, `crossorigin`, `imagesrcset`, `imagesizes` và `fetchpriority` trong những tình huống thích hợp.
4. Xác định tài nguyên có khả năng là **LCP image**, font thực sự ảnh hưởng đến nội dung đầu trang, hoặc một tài nguyên bị phát hiện quá muộn.
5. Phân biệt preload với `preconnect`, `dns-prefetch`, `prefetch`, `modulepreload` và các thuộc tính `loading`, `decoding`, `fetchpriority`.
6. Tránh preload nhầm ảnh responsive, biến thể font và các tệp JavaScript/CSS không quan trọng.
7. Hiểu preload **không tự làm ảnh xuất hiện, stylesheet có hiệu lực hay script chạy**.
8. Kiểm tra tải trùng, tải sớm, tài nguyên không dùng và thứ tự request bằng **DevTools Network/Performance**.
9. Lập một thí nghiệm trước/sau có điều kiện mạng nhất quán, đánh giá LCP, thứ tự request, chi phí tải và khả năng sử dụng.
10. Giữ HTML ngữ nghĩa, ảnh có `alt`, liên kết thật và nội dung quan trọng vẫn hiểu được nếu ảnh, CSS, font hoặc JavaScript bị lỗi.

---

## 1. Tài nguyên là gì và trình duyệt phát hiện chúng thế nào?

Một tài liệu HTML có thể tham chiếu đến nhiều loại tài nguyên:

| Tài nguyên | Cách khai báo điển hình | Tại sao cần tải? |
| --- | --- | --- |
| Stylesheet | `<link rel="stylesheet" href="...">` | Tạo kiểu trình bày. |
| JavaScript | `<script src="..." defer>` | Bổ sung hành vi. |
| Ảnh | `<img src="...">` | Hiển thị nội dung hình ảnh. |
| Font web | `@font-face` trong CSS | Dùng font tải riêng. |
| Ảnh nền CSS | `background-image: url(...)` | Trang trí hoặc nội dung hình ảnh, tùy thiết kế. |
| Media | `<video>`, `<audio>` | Phát nội dung đa phương tiện. |
| Tài nguyên dữ liệu | `fetch("/api/...")` | Lấy dữ liệu cho ứng dụng. |
| Module JS | `import ... from "./module.js"` | Nạp các phụ thuộc của module. |

Trình duyệt **không nhất thiết phát hiện mọi URL ở cùng một thời điểm**.

### 1.1. HTML parser và bộ phát hiện tài nguyên

Khi nhận HTML, trình duyệt phân tích nội dung thành DOM. Tùy loại trình duyệt, một cơ chế quét trước tài nguyên có thể phát hiện sớm các URL từ HTML nguồn, ngay cả khi parser đang đợi một script.

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="/assets/site.css">
</head>

<body>
  <h1>Học HTML</h1>
  <img src="/assets/hero.webp" alt="Sơ đồ HTML">
</body>
```

Stylesheet trong `<head>` thường được phát hiện trước ảnh bên dưới. Nhưng trên một tài liệu ngắn, ảnh `<img>` cũng có thể được phát hiện **rất sớm**. Vì vậy, không phải cứ ảnh ở body là bắt buộc preload.

### 1.2. Một số tài nguyên được phát hiện gián tiếp

Ảnh nền được viết trong CSS:

```css
.hero {
  background-image: url("/assets/hero-background.webp");
}
```

Để biết URL đó, trình duyệt có thể phải:

1. Nhận và phân tích HTML.
2. Phát hiện stylesheet.
3. Tải và phân tích CSS.
4. Nhận biết quy tắc có `background-image`.
5. Xác định phần tử nào sử dụng quy tắc.
6. Bắt đầu tải ảnh nền khi cần.

Nếu đó là ảnh chủ đạo của vùng đầu trang, việc phát hiện muộn **có thể** làm chậm hiển thị. Preload có thể tạo lợi ích nếu URL và điều kiện sử dụng thực tế đã biết từ đầu.

### 1.3. Font web cũng thường được phát hiện qua CSS

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-sans.woff2") format("woff2");
  font-display: swap;
}

h1 {
  font-family: "Lesson Sans", sans-serif;
}
```

Font thường chỉ được yêu cầu khi các quy tắc style và nội dung cho thấy **font đó cần dùng**. Trường hợp một font thiết yếu cho phần đầu trang bị phát hiện muộn có thể là ứng viên preload, nhưng không nên tự động preload tất cả font của website.

### 1.4. Tải sớm là một quyết định ưu tiên

Mỗi request sử dụng tài nguyên mạng, kết nối, bộ nhớ và thời gian xử lý. Việc đẩy một tài nguyên lên sớm có thể giúp **tài nguyên đó**, nhưng cũng có thể làm các tài nguyên khác **phải chờ**.

Một mô hình đơn giản:

```text
HTML bắt đầu tải
        |
        v
Browser nhận <head>
        |
        +--> Stylesheet quan trọng
        |
        +--> Preload có chọn lọc: ảnh đầu trang
        |
        v
Browser tiếp tục parse HTML
        |
        +--> Text/heading/link sẵn có
        |
        +--> <img> sử dụng URL đã preload
        |
        v
Ảnh có thể được hiển thị
```

Nhưng nếu thêm hàng chục preload:

```text
HTML
 |
 +--> CSS quan trọng
 +--> Ảnh đầu trang
 +--> 6 font chưa dùng
 +--> 9 ảnh cuối trang
 +--> 4 script phụ
 |
 v
Cạnh tranh request và băng thông
```

Khi đó không thể giả định trang sẽ nhanh hơn.

---

## 2. “Quan trọng” và “cần sớm” không phải là một

Hãy tách hai câu hỏi:

1. **Tài nguyên này có quan trọng cho trang không?**
2. **Nó có cần được tải sớm hơn thời điểm trình duyệt tự phát hiện không?**

Một video hướng dẫn dài có thể là nội dung rất quan trọng nhưng người dùng chỉ xem sau khi cuộn xuống và bấm phát. Điều đó không có nghĩa phải preload toàn bộ video ngay khi tải trang.

Một icon nhỏ trong vùng đầu trang có thể được nhìn thấy ngay nhưng không nhất thiết là yếu tố quyết định LCP hoặc tương tác cốt lõi.

### 2.1. Các nhóm đánh giá tài nguyên

| Nhóm | Ví dụ | Định hướng |
| --- | --- | --- |
| Quan trọng và có thể bị phát hiện muộn | Ảnh hero CSS thực sự hiện ngay, font tiêu đề dùng sớm | **Ứng viên** để thử preload. |
| Quan trọng nhưng đã được phát hiện sớm | CSS trong head, `<img>` ở đầu body | Chưa chắc cần preload; đo trước. |
| Không quan trọng ngay | Ảnh cuối trang, font cho hộp thoại chưa mở | Thường không preload trên trang hiện tại. |
| Chỉ cần cho lượt điều hướng sau | Tài liệu của bài tiếp theo | Cân nhắc prefetch nếu phù hợp, không nhầm với preload. |
| Phục vụ script bổ sung không thiết yếu | Thư viện đo lường hoặc widget phụ | Đừng để nó tranh tài nguyên đầu trang nếu không cần. |

### 2.2. Ưu tiên nội dung có ý nghĩa đối với người dùng

Một website WEB_HTML nên ưu tiên:

- HTML có tiêu đề và nội dung đọc được.
- CSS cần để bố cục không bị che, chồng hoặc khó đọc.
- Ảnh nội dung thực sự hiện sớm nếu ảnh là phần quan trọng của trải nghiệm.
- Liên kết và form HTML native để người dùng tương tác ngay.
- JavaScript chỉ ở những nơi cần thiết.

Đừng preload một ảnh trang trí lớn nếu việc đó khiến nút điều hướng và stylesheet thiết yếu đến muộn.

### 2.3. LCP là một gợi ý, không phải toàn bộ trải nghiệm

**Largest Contentful Paint (LCP)** là một chỉ số Core Web Vitals phản ánh thời điểm phần tử nội dung đủ điều kiện có kích thước lớn nhất trong viewport được hiển thị, theo định nghĩa của chỉ số.

Trên một trang, ứng viên LCP có thể là:

- Ảnh lớn ở phần đầu trang.
- Khối văn bản lớn.
- Một số loại ảnh nền CSS đủ điều kiện.

Không phải **mọi ảnh lớn trong mã nguồn** đều chắc chắn là LCP. Phần tử LCP có thể thay đổi theo kích thước màn hình, font, ảnh tải, nội dung và điều kiện render.

Nếu LCP là **khối văn bản** chứ không phải ảnh, việc preload một ảnh dưới chân trang có thể không giúp gì cho LCP.

### 2.4. Đo trước khi dùng preload

Các câu hỏi nên đặt ra:

1. Phần tử LCP thực tế trên mobile/desktop là gì?
2. Tài nguyên liên quan bắt đầu tải lúc nào?
3. Có bị phát hiện quá muộn do CSS, JS hoặc template không?
4. Tài nguyên đã có request sớm mà chỉ mất nhiều thời gian xử lý/giải mã/hiển thị không?
5. Nếu được tải sớm hơn, liệu có cạnh tranh với CSS/HTML quan trọng không?
6. Sau khi preload, cả **LCP và khả năng sử dụng** có cải thiện trong nhiều lần thử không?

---

## 3. Cú pháp cơ bản của `<link rel="preload">`

Dạng thông dụng:

```html
<link
  rel="preload"
  href="/assets/hero.webp"
  as="image"
>
```

Nên đặt trong `<head>` càng sớm càng hợp lý để trình duyệt phát hiện nhanh, nhưng **không nhất thiết xếp mọi preload trước tất cả metadata khác bằng mọi giá**. Quan trọng là cấu trúc head hợp lệ, tài nguyên đích chính xác và không tạo áp lực tải vô ích.

### 3.1. Ý nghĩa các thuộc tính

| Thuộc tính | Vai trò |
| --- | --- |
| `rel="preload"` | Khai báo tài nguyên cần được tải trước để sử dụng trong tài liệu hiện tại. |
| `href` | URL mục tiêu; cần trỏ đúng tài nguyên sẽ được dùng. |
| `as` | Loại đích của request: `image`, `font`, `style`, `script`, `fetch`, ... |
| `type` | MIME type kỳ vọng; có thể giúp trình duyệt bỏ qua tài nguyên nếu không hỗ trợ định dạng. |
| `crossorigin` | Thiết lập chế độ CORS và credentials cho request phù hợp. |
| `media` | Điều kiện media query; tránh tải không cần thiết trên một số viewport. |
| `imagesrcset` | Danh sách ứng viên ảnh responsive cho preload hình ảnh. |
| `imagesizes` | Kích thước hiển thị dự kiến để chọn ảnh responsive. |
| `fetchpriority` | Gợi ý ưu tiên tương đối nếu được hỗ trợ; không phải cam kết thứ tự. |

### 3.2. `as` quan trọng hơn tên file

Ví dụ:

```html
<link rel="preload" href="/assets/main.css" as="style">
<link rel="preload" href="/assets/app.js" as="script">
<link rel="preload" href="/assets/hero.webp" as="image">
<link rel="preload" href="/fonts/heading.woff2" as="font">
```

`as` thông báo **request destination**, giúp trình duyệt áp dụng những chính sách, mức ưu tiên và cách đối chiếu request phù hợp.

Không tự dùng:

```html
<link rel="preload" href="/fonts/heading.woff2" as="image">
```

chỉ vì URL có đuôi tệp. Loại destination sai có thể khiến tài nguyên tải không đúng hoặc không được tái sử dụng cho request thật.

### 3.3. Preload không tự tiêu thụ tài nguyên

Ví dụ:

```html
<link rel="preload" href="/assets/site.css" as="style">
```

**không tự áp dụng CSS**.

```html
<link rel="preload" href="/assets/app.js" as="script">
```

**không tự thực thi JavaScript**.

```html
<link rel="preload" href="/assets/hero.webp" as="image">
```

**không tự tạo phần tử `<img>`** hay làm ảnh xuất hiện.

`preload` chỉ chuẩn bị request/tài nguyên cho **lần sử dụng thật về sau**.

### 3.4. URL phải khớp với cách dùng thật

Để tài nguyên preload được tái sử dụng hiệu quả, request thật cần khớp theo những điều kiện áp dụng như URL đã giải quyết, destination, mode/CORS, credentials và các thông số liên quan.

Ví dụ:

```html
<link rel="preload" as="image" href="/assets/hero.webp">

<img
  src="/assets/hero.webp"
  alt="Sơ đồ tài liệu HTML"
  width="1200"
  height="675"
>
```

Là tình huống khớp URL đơn giản.

Nhưng nếu `<img>` thực sự chọn `/assets/hero-small.webp` từ `srcset`, preload chỉ `/assets/hero.webp` có thể bị dùng sai mục tiêu.

---

## 4. Khi nào preload ảnh quan trọng?

Ảnh lớn đầu trang thường là ứng viên đáng thử, nhất là khi URL được phát hiện **muộn**.

### 4.1. Ảnh `<img>` thông thường

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/assets/html-course-hero.webp"
  >
</head>

<body>
  <main>
    <h1>Khóa học HTML</h1>

    <img
      src="/assets/html-course-hero.webp"
      alt="Minh họa nội dung của khóa HTML"
      width="1200"
      height="675"
      fetchpriority="high"
    >
  </main>
</body>
```

Đây là một cấu hình **có thể thử**. Để kết luận preload đáng giữ lại, phải kiểm tra request bắt đầu sớm hơn và chỉ số thực tế cải thiện.

Nếu `<img>` đã nằm ngay đầu body, trình duyệt có thể đã nhận ra ảnh đủ sớm; thêm preload đôi khi chỉ tăng độ phức tạp mà không tăng tốc.

### 4.2. `fetchpriority="high"` có thể đủ mà không cần preload

Nếu ảnh quan trọng đã được phát hiện sớm:

```html
<img
  src="/assets/html-course-hero.webp"
  alt="Minh họa nội dung của khóa HTML"
  width="1200"
  height="675"
  fetchpriority="high"
>
```

`fetchpriority` giúp gợi ý mức ưu tiên của request **đã được phát hiện**. Nó **không làm URL được phát hiện trước khi trình duyệt biết URL đó**.

Hãy phân biệt:

- **Preload:** gợi ý phát hiện/request tài nguyên sớm hơn.
- **Fetch priority:** gợi ý mức ưu tiên tương đối của request.

Tùy nguyên nhân chậm, một trong hai hoặc cả hai có thể hữu ích. Không có quy tắc bắt buộc rằng mọi ảnh LCP phải dùng cả hai.

### 4.3. Ảnh đầu trang không nên bị lazy-load một cách mù quáng

```html
<img
  src="/assets/html-course-hero.webp"
  loading="lazy"
  alt="Minh họa khóa HTML"
>
```

`loading="lazy"` yêu cầu trình duyệt trì hoãn tải dựa trên điều kiện phù hợp; nếu đây là ảnh đầu trang/LCP, việc trì hoãn có thể gây hại.

Đối với ảnh quan trọng ngay trong viewport, thường nên **không dùng lazy loading** hoặc ghi rõ:

```html
<img
  src="/assets/html-course-hero.webp"
  loading="eager"
  fetchpriority="high"
  alt="Minh họa khóa HTML"
  width="1200"
  height="675"
>
```

`eager` không phải cơ chế tải trước tài liệu khác; nó chỉ tránh chỉ dẫn lazy cho phần tử ảnh tương ứng.

### 4.4. Vì sao nên có `width` và `height`?

```html
<img
  src="/assets/html-course-hero.webp"
  width="1200"
  height="675"
  alt="Minh họa khóa HTML"
>
```

Các thuộc tính kích thước giúp trình duyệt suy ra **tỷ lệ khung hình** và dành chỗ khi ảnh chưa tải, giảm rủi ro dịch chuyển bố cục.

Preload không thay việc dự trù kích thước. Một ảnh tải rất sớm vẫn có thể làm giao diện bị giật nếu bố cục không dành chỗ thích hợp.

### 4.5. Ảnh nền CSS: ứng viên hay gặp

Giả sử HTML:

```html
<head>
  <link rel="stylesheet" href="/assets/site.css">
</head>

<body>
  <header class="hero">
    <h1>Học HTML qua ví dụ</h1>
  </header>
</body>
```

`site.css`:

```css
.hero {
  background-image: url("/assets/hero-background.webp");
  background-size: cover;
  background-position: center;
}
```

Nếu đây là **ảnh cần hiển thị sớm**, nhưng URL chỉ được phát hiện sau khi CSS được tải và xử lý, có thể thử:

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/assets/hero-background.webp"
  >
  <link rel="stylesheet" href="/assets/site.css">
</head>
```

**Điều kiện:** URL thực tế trong CSS phải khớp preload; không dùng preload nếu media query hoặc trạng thái giao diện có thể khiến ảnh không được sử dụng ở trang hiện tại.

### 4.6. Ảnh trang trí không thể thay thế văn bản quan trọng

Nếu ảnh nền thất bại:

```html
<header class="hero">
  <h1>Học HTML qua ví dụ</h1>
  <p>Tài liệu có cấu trúc rõ ràng và ví dụ thực hành.</p>
  <a href="/bai-hoc/dau-tien">Bắt đầu học</a>
</header>
```

Heading, đoạn văn và link vẫn phải đọc được. Preload giúp tốc độ request, **không phải phương án dự phòng cho nội dung thiếu văn bản**.

---

## 5. Ảnh responsive: đừng preload sai biến thể

Ảnh responsive là một trong những tình huống dễ gây tải trùng nếu chỉ chăm chăm vào URL `src`.

### 5.1. `<img srcset sizes>` chọn tài nguyên theo điều kiện

```html
<img
  src="/assets/hero-1200.webp"
  srcset="
    /assets/hero-640.webp 640w,
    /assets/hero-960.webp 960w,
    /assets/hero-1200.webp 1200w
  "
  sizes="(max-width: 700px) 100vw, 900px"
  alt="Minh họa trang HTML responsive"
  width="1200"
  height="675"
>
```

Trình duyệt xem `srcset`, `sizes`, độ phân giải màn hình và những điều kiện liên quan để chọn **một ứng viên thích hợp**.

Nếu mobile thực sự chọn `hero-640.webp`, một preload cứng:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-1200.webp"
>
```

có thể khiến trình duyệt tải **file 1200w không cần dùng**, rồi vẫn tải file responsive đã chọn.

### 5.2. Responsive image preload với `imagesrcset` và `imagesizes`

Khi môi trường hỗ trợ, có thể khai báo:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-1200.webp"
  imagesrcset="
    /assets/hero-640.webp 640w,
    /assets/hero-960.webp 960w,
    /assets/hero-1200.webp 1200w
  "
  imagesizes="(max-width: 700px) 100vw, 900px"
>
```

Cặp `imagesrcset`/`imagesizes` giúp preload lựa chọn ứng viên tương ứng với cách chọn nguồn của `<img>`.

Đối với trình duyệt hỗ trợ tính năng, `href` có thể đóng vai trò fallback cho môi trường chưa xử lý responsive preload. Tuy nhiên, nếu URL fallback trỏ đến một biến thể khác và môi trường có cơ chế khác nhau, vẫn cần kiểm tra tải trùng/tải thừa thực tế.

### 5.3. Phải giữ logic tương ứng giữa preload và ảnh thật

HTML dùng ảnh:

```html
<img
  src="/assets/hero-1200.webp"
  srcset="
    /assets/hero-640.webp 640w,
    /assets/hero-960.webp 960w,
    /assets/hero-1200.webp 1200w
  "
  sizes="(max-width: 700px) 100vw, 900px"
  alt="Sơ đồ trang HTML"
  width="1200"
  height="675"
>
```

Preload phải có **cùng danh sách ứng viên và quy tắc kích thước** nếu mục tiêu là khớp lựa chọn ảnh.

Nếu nhóm thiết kế cập nhật `sizes` của `<img>` mà quên cập nhật `imagesizes` trong head, preload có thể chọn URL khác với ảnh thực tế.

### 5.4. Ảnh `<picture>` và art direction

```html
<picture>
  <source
    media="(max-width: 700px)"
    srcset="/assets/hero-mobile.webp"
    type="image/webp"
  >
  <img
    src="/assets/hero-desktop.webp"
    alt="Hình minh họa học HTML"
    width="1200"
    height="675"
  >
</picture>
```

Tại viewport hẹp, trình duyệt có thể dùng `hero-mobile.webp`; tại viewport rộng, nó có thể dùng `hero-desktop.webp`.

Nếu thật sự cần preload trước, có thể **điều kiện hóa từng biến thể**:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-mobile.webp"
  media="(max-width: 700px)"
>

<link
  rel="preload"
  as="image"
  href="/assets/hero-desktop.webp"
  media="(min-width: 701px)"
>
```

Các media query ở trên được thiết kế để **không giao nhau**. Tuy nhiên, `<picture>` còn có logic lựa chọn theo định dạng (`type`) và cấu trúc source; preload không phải lúc nào cũng tái tạo đầy đủ logic đó. Hãy kiểm tra browser mục tiêu và request thực tế.

### 5.5. `type` có thể lọc định dạng chưa được hỗ trợ

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.avif"
  type="image/avif"
>
```

Với trình duyệt có hỗ trợ, `type` có thể giúp quyết định có nên yêu cầu tài nguyên định dạng đó hay không.

Không preload cả AVIF và WebP **cùng lúc** theo kiểu:

```html
<link rel="preload" as="image" href="/assets/hero.avif" type="image/avif">
<link rel="preload" as="image" href="/assets/hero.webp" type="image/webp">
```

nếu cả hai định dạng đều được hỗ trợ và chỉ cần một. Nhiều trình duyệt có thể tải cả hai preload mặc dù phần tử ảnh thực chỉ dùng một.

### 5.6. Khi nào tốt nhất không preload ảnh responsive?

Nếu:

- Ảnh đã được phát hiện sớm.
- Có nhiều điều kiện art direction phức tạp.
- Đã có dấu hiệu tải hai biến thể.
- Ảnh không phải phần nội dung quan trọng đầu trang.
- Việc preload không giúp chỉ số đo.

thì **bỏ preload** thường tốt hơn một cấu hình khó kiểm soát.

---

## 6. Preload font: CORS và chọn đúng biến thể

Font là một tình huống nổi tiếng vì request dùng font web có thể áp dụng chế độ CORS ngay cả khi font nằm trên **cùng origin**.

### 6.1. Cú pháp thường dùng cho WOFF2

```html
<link
  rel="preload"
  href="/fonts/lesson-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

`crossorigin` ở đây rất quan trọng để preload dùng chế độ request phù hợp với request tải font thực tế, giúp **tái sử dụng** tài nguyên đúng cách.

Nếu bỏ `crossorigin`, bạn có thể gặp hiện tượng font đã được preload nhưng trình duyệt vẫn tải một request font khác sau đó vì chế độ request không khớp.

### 6.2. `crossorigin` dạng rỗng nghĩa là gì?

```html
crossorigin
```

tương đương với cách viết:

```html
crossorigin="anonymous"
```

trong các ngữ cảnh HTML phù hợp. Nó không đồng nghĩa với “gửi mọi cookie” hoặc “tắt kiểm tra CORS”.

Nếu nguồn font nằm khác origin, server vẫn phải cấu hình **CORS response header thích hợp** để việc sử dụng font thành công.

### 6.3. CSS phải thực sự dùng đúng file

Trong CSS:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular.woff2") format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

Preload:

```html
<link
  rel="preload"
  href="/fonts/lesson-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

Điều quan trọng là URL và những điều kiện request phù hợp để font mà CSS chọn đúng là font được preload.

### 6.4. Chọn đúng trọng lượng và kiểu chữ

Website có thể cung cấp:

```text
lesson-regular.woff2    → weight 400
lesson-medium.woff2     → weight 500
lesson-bold.woff2       → weight 700
lesson-italic.woff2     → italic
```

Không nên mặc định preload cả bốn. Hãy hỏi:

- Phần đầu trang thật sự dùng biến thể nào?
- CSS có dùng một font variable thay vì nhiều file không?
- Font có nhiều **subset ngôn ngữ** không?
- Các đoạn text hiện tại có sử dụng những glyph của subset đó không?
- Font fallback có đáp ứng trải nghiệm đủ tốt khi tài nguyên chưa về không?

Một trang tiếng Việt có thể dùng subset tiếng Việt và một subset Latin thông dụng. Preload nhầm subset chưa được dùng có thể làm lãng phí băng thông.

### 6.5. `font-display` và preload giải quyết hai câu hỏi khác nhau

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular.woff2") format("woff2");
  font-display: swap;
}
```

`font-display` quyết định **hành vi hiển thị văn bản** trong các giai đoạn font chưa/đã sẵn sàng.

`preload` tác động đến **lúc yêu cầu tài nguyên**.

Không dùng preload như một cách thay thế `font-display`. Trong mọi trường hợp, người dùng nên có **font fallback**:

```css
body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

### 6.6. Tránh preload font khi không chắc nó được dùng

Nếu font chỉ dùng trong một dialog hiếm khi mở, preload ngay từ đầu có thể mang ít lợi ích. Nếu font tải chậm nhưng trang có fallback tốt và không phải điểm nghẽn trải nghiệm, chưa chắc cần đẩy nó lên ưu tiên cao.

**Chỉ giữ font preload khi đo cho thấy đáng giá.**

---

## 7. CSS: preload không thay stylesheet

Một lỗi cơ bản:

```html
<link rel="preload" as="style" href="/assets/site.css">
```

Tệp CSS có thể được yêu cầu sớm, nhưng **không được áp dụng vào trang chỉ vì preload**.

Muốn áp dụng CSS bình thường:

```html
<link rel="stylesheet" href="/assets/site.css">
```

### 7.1. Nếu cần cả preload và stylesheet

```html
<link
  rel="preload"
  as="style"
  href="/assets/late-theme.css"
>

<!-- Tài nguyên này được sử dụng thực sự ở phần sau -->
<link rel="stylesheet" href="/assets/late-theme.css">
```

Nhưng khi stylesheet quan trọng đã được khai báo **rất sớm trong head**, việc thêm preload ngay phía trên thường không mang lợi ích rõ ràng vì trình duyệt đã có thể phát hiện stylesheet qua chính `rel="stylesheet"`.

### 7.2. Stylesheet đầu trang có thể thuộc critical rendering path

CSS có thể ảnh hưởng đến thời điểm trang được trình bày, vì trình duyệt cần biết các quy tắc style để tránh vẽ giao diện sai.

Nếu stylesheet quá lớn, preload **cùng tệp** không làm tệp nhỏ hơn hoặc giúp browser parse CSS nhanh hơn. Những vấn đề cần xem xét khác:

- Có CSS chưa sử dụng trong trang không?
- Có thể giảm lượng CSS không?
- Có CSS chỉ dùng cho một trạng thái hoặc breakpoint riêng không?
- Có thể tổ chức CSS theo trang mà vẫn giữ cache tốt không?
- Có thể tối ưu việc server trả tài nguyên không?

Đừng dùng hàng loạt preload thay cho việc giải quyết **CSS nặng hoặc CSS không cần thiết**.

### 7.3. Không dùng “preload rồi đổi rel bằng onload” thiếu kiểm soát

Một số hướng dẫn cũ dùng mẫu:

```html
<link
  rel="preload"
  as="style"
  href="/assets/site.css"
  onload="this.rel='stylesheet'"
>
```

Mẫu này phụ thuộc JavaScript **trong attribute xử lý sự kiện**, có thể bị CSP chặn, và có thể gây hiện tượng trang thiếu style khi JS không hoạt động.

Nếu dùng kỹ thuật tải stylesheet không đồng bộ trong sản phẩm, cần một thiết kế được kiểm thử kỹ, có fallback và hiểu rõ ảnh hưởng đến hiển thị. Với bài cơ bản, hãy ưu tiên **`<link rel="stylesheet">` trực tiếp** cho CSS cốt lõi.

---

## 8. JavaScript: preload không chạy script

Ví dụ:

```html
<link
  rel="preload"
  as="script"
  href="/assets/app.js"
>
```

Chỉ khai báo như trên không làm `app.js` được chạy.

Phải có một cơ chế **sử dụng script**:

```html
<script src="/assets/app.js" defer></script>
```

### 8.1. Thường không cần preload script classic đã khai báo sớm

```html
<head>
  <script src="/assets/app.js" defer></script>
</head>
```

Đây đã là một cách cho trình duyệt biết sớm tài nguyên cần tải, đồng thời `defer` xử lý lịch thực thi so với parsing.

Thêm:

```html
<link rel="preload" as="script" href="/assets/app.js">
```

trước đó không tự tạo lợi ích lớn, đặc biệt khi script đã ở đầu head và file được phát hiện ngay.

### 8.2. Khi nào preload script có thể hữu ích?

Nếu một tài nguyên JS sẽ **thực sự được dùng sớm** nhưng URL chỉ được ứng dụng phát hiện muộn do một số cơ chế tải, preload có thể đáng thử. Tuy nhiên, cần kiểm tra:

- Nó có phải script classic hay module?
- Tài nguyên có cần thiết cho giao diện đầu trang không?
- Có làm tranh băng thông với ảnh LCP/CSS không?
- Request preload có khớp request thật không?
- Có nên sửa cách tổ chức script trước khi thêm preload không?

### 8.3. `defer` và `async` là vấn đề lịch thực thi

```html
<script src="/assets/app.js" defer></script>
<script src="/assets/metrics.js" async></script>
```

- `defer`: classic script ngoài được xử lý sau parsing, theo thứ tự tương ứng với các script deferred khác.
- `async`: classic script ngoài có thể thực thi khi sẵn sàng, không bảo đảm thứ tự với script khác.

`preload` **không thay** các quy tắc này. Preload một `async` script không làm nó thành deferred, và preload một deferred script không khiến nó được chạy trước parsing.

### 8.4. `modulepreload` dành cho JavaScript module

Khi trang sử dụng module:

```html
<script type="module" src="/assets/main.js"></script>
```

có thể cân nhắc:

```html
<link
  rel="modulepreload"
  href="/assets/main.js"
>
```

`rel="modulepreload"` được thiết kế để **tải và chuẩn bị module** theo mô hình module, bao gồm những xử lý thích hợp như parse/compile tùy trình duyệt.

Đừng đồng nhất nó với:

```html
<link
  rel="preload"
  as="script"
  href="/assets/main.js"
>
```

vì preload classic script và module loading có thể có **ngữ nghĩa request/chuẩn bị khác nhau**.

### 8.5. Module graph và phụ thuộc

Giả sử:

```js
// main.js
import { renderLesson } from "./lesson-view.js";

renderLesson();
```

Trình duyệt có thể phải tải `lesson-view.js`. Một số browser có hành vi nạp trước các phụ thuộc module tùy mô hình modulepreload.

Nếu thật sự cần một module cụ thể sớm, có thể khai báo:

```html
<link rel="modulepreload" href="/assets/lesson-view.js">
```

Nhưng không nên preload **mọi file trong module graph** chỉ vì chúng được import ở đâu đó. Hãy kiểm tra waterfall và điểm nghẽn thực tế. Nếu module chỉ được dùng khi người dùng mở một dialog sau vài phút, tải nó ngay từ đầu có thể không hợp lý.

### 8.6. Preload không khắc phục lỗi JavaScript nặng

Một file JS đã tải xong nhanh nhưng chạy trong 300 ms trên main thread vẫn có thể làm giao diện phản hồi chậm. Cần tối ưu **khối lượng công việc JS**, chia nhỏ chức năng, hoặc cải thiện cấu trúc HTML để bớt phụ thuộc JS.

`preload` không phải thuốc chữa mọi loại chậm trang.

---

## 9. `fetchpriority`: gợi ý ưu tiên, không phải ra lệnh tuyệt đối

Thuộc tính `fetchpriority` có những giá trị phổ biến:

```text
high
low
auto
```

Có thể dùng trên những phần tử tài nguyên được hỗ trợ, chẳng hạn `<img>`, `<link>` và `<script>` trong các trình duyệt hiện đại phù hợp.

Ví dụ ảnh đầu trang:

```html
<img
  src="/assets/hero.webp"
  fetchpriority="high"
  alt="Sơ đồ HTML"
  width="1200"
  height="675"
>
```

### 9.1. `fetchpriority="high"` nên dùng có chọn lọc

Nếu đánh dấu **mọi ảnh** là `high`:

```html
<img src="/assets/hero.webp" fetchpriority="high" alt="...">
<img src="/assets/feature-a.webp" fetchpriority="high" alt="...">
<img src="/assets/footer.webp" fetchpriority="high" alt="...">
```

mức ưu tiên sẽ mất khả năng thể hiện sự khác biệt có ý nghĩa, đồng thời tạo cạnh tranh với ảnh thật sự quan trọng.

Chỉ chọn những tài nguyên có lý do rõ ràng cần được ưu tiên tương đối.

### 9.2. `low` cho tài nguyên không khẩn cấp

```html
<img
  src="/assets/decorative.webp"
  loading="lazy"
  fetchpriority="low"
  alt=""
  width="800"
  height="450"
>
```

Đây có thể là ảnh trang trí ở phần dưới của trang. Tuy nhiên, `low` không phải cơ chế đảm bảo **không tải** và cũng không thay thế `loading="lazy"`.

### 9.3. Preload có thể kết hợp fetchpriority

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.webp"
  fetchpriority="high"
>
```

Phù hợp khi tài nguyên thật sự quan trọng và cần **được phát hiện sớm lẫn ưu tiên cao**.

Nhưng thêm `high` không thể sửa một preload URL sai hoặc một tài nguyên chưa bao giờ được dùng.

### 9.4. Trình duyệt có quyền điều chỉnh

Các mức `high`, `low`, `auto` là **gợi ý** chứ không phải hợp đồng tuyệt đối về thứ tự HTTP request. Browser còn áp dụng những quy tắc ưu tiên nội bộ, điều kiện mạng và khả năng server.

Dùng Network/Performance để biết kết quả thực, không kết luận rằng mọi request `high` sẽ bắt đầu trước mọi request `auto` trong mọi phiên bản trình duyệt.

---

## 10. `preload`, `prefetch`, `preconnect` và `dns-prefetch` khác nhau

Một trang web có nhiều **resource hints** nhưng không phải tất cả có cùng mục đích.

| Chỉ dẫn | Mục đích chính | Phạm vi kỳ vọng |
| --- | --- | --- |
| `rel="preload"` | Tải sớm tài nguyên sẽ được dùng cho **trang hiện tại** | Trang đang mở |
| `rel="modulepreload"` | Tải/chuẩn bị JavaScript module để dùng trong trang | Module hiện tại hoặc sắp dùng |
| `rel="prefetch"` | Tải trước tài nguyên có thể dùng cho **lượt điều hướng sau** | Tương lai, mức ưu tiên phụ thuộc browser |
| `rel="preconnect"` | Thiết lập sớm những kết nối tới một origin | Kết nối mạng |
| `rel="dns-prefetch"` | Phân giải tên miền sớm | DNS |
| `fetchpriority` | Gợi ý mức ưu tiên cho một request | Request của phần tử/tài nguyên được hỗ trợ |
| `loading="lazy"` | Hoãn tải ảnh/iframe phù hợp | Tài nguyên chưa cần ngay |

### 10.1. Preconnect không tải file cụ thể

```html
<link
  rel="preconnect"
  href="https://cdn.example.org"
>
```

Nó gợi ý trình duyệt **kết nối sớm tới origin**, có thể giảm một phần độ trễ DNS/TCP/TLS khi trang thật sự cần tài nguyên tại đó.

Không yêu cầu cụ thể `/js/app.js` hoặc `/fonts/font.woff2`.

### 10.2. `dns-prefetch` còn hẹp hơn preconnect

```html
<link
  rel="dns-prefetch"
  href="//cdn.example.org"
>
```

Chủ yếu gợi ý **tra DNS sớm**, không thiết lập toàn bộ kết nối như preconnect có thể làm.

Nếu nhiều kết nối quan trọng đến một origin ngoài được dùng rất sớm, preconnect có thể đáng thử. Nhưng **không preconnect hàng loạt origin** vì mỗi kết nối cũng có chi phí.

### 10.3. Prefetch cho điều hướng có khả năng xảy ra sau

```html
<link
  rel="prefetch"
  href="/bai-hoc/html-tiep-theo"
>
```

Đây là ví dụ mang ý định “có thể cần ở lần sau”. Trình duyệt có thể quyết định bỏ qua hoặc trì hoãn tùy điều kiện.

Đừng dùng `prefetch` khi ý định chính là làm một ảnh đầu trang xuất hiện ngay lập tức: đó là bài toán **tài nguyên hiện tại**.

### 10.4. `preload` không tương đương `loading="eager"`

```html
<img
  src="/assets/hero.webp"
  loading="eager"
  alt="..."
>
```

`eager` giúp phần tử không ở chế độ lazy loading; trình duyệt vẫn phải **phát hiện phần tử `<img>`**.

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.webp"
>
```

có thể đưa URL đến browser từ head trước khi nó đi tới phần tử ảnh. Hai cơ chế có thể bổ sung nhau nhưng không đồng nghĩa.

---

## 11. Request được tái sử dụng hay bị tải lại?

Một nguyên tắc thiết kế là: **preload thành công chỉ có ích khi tài nguyên preload được sử dụng đúng cách**.

### 11.1. Ví dụ đơn giản được kỳ vọng tái sử dụng

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.webp"
>

<img
  src="/assets/hero.webp"
  alt="Sơ đồ HTML"
  width="1200"
  height="675"
>
```

Trong môi trường hỗ trợ, với các điều kiện request phù hợp, browser có thể dùng tài nguyên được preload cho `<img>`.

### 11.2. URL khác là tài nguyên khác

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.webp"
>

<img
  src="/assets/hero-v2.webp"
  alt="Sơ đồ HTML"
>
```

Hai URL khác nhau. Preload file cũ không trực tiếp giúp tải file mới; nếu file cũ không dùng, bạn chỉ tạo thêm request.

### 11.3. Mode CORS khác nhau có thể gây request không khớp

Đặc biệt với font:

```html
<link
  rel="preload"
  href="/fonts/lesson.woff2"
  as="font"
  crossorigin
>
```

Nếu bỏ `crossorigin`, request preload có thể không tương thích với request font thật; đừng xem hai URL giống nhau là điều kiện **duy nhất**.

Với ảnh hoặc request `fetch`, việc đặt hay bỏ `crossorigin` cũng phải tương ứng với cách tài nguyên được yêu cầu thật.

### 11.4. `as="fetch"` có yêu cầu riêng

Một trường hợp nâng cao:

```html
<link
  rel="preload"
  as="fetch"
  href="/data/lesson-list.json"
  crossorigin
>
```

Và mã JS sử dụng sau:

```js
fetch("/data/lesson-list.json")
  .then((response) => {
    if (!response.ok) {
      throw new Error("Không tải được danh sách bài học");
    }

    return response.json();
  })
  .then((data) => {
    console.log(data);
  })
  .catch((error) => {
    console.error(error);
  });
```

Với `as="fetch"`, cần hiểu **request mode, credentials và CORS** để preload có thể khớp với request thật. Cấu hình có thể cần thay đổi theo việc ứng dụng sử dụng `fetch()` với credentials hoặc headers khác.

**Cảnh báo:** Không preload một API chỉ vì “sau này chắc sẽ fetch”. Nếu request chỉ cần sau khi người dùng tìm kiếm hoặc đăng nhập, tải trước có thể tạo request không cần thiết hoặc tải dữ liệu nhạy cảm sai thời điểm.

### 11.5. Cache không phải bằng chứng duy nhất preload hoạt động

Nếu Network hiện hai dòng request cùng URL, cần kiểm tra:

- Có phải hai lần tải mạng thật không?
- Có request được phục vụ từ cache không?
- Có sự khác biệt destination/CORS/credentials không?
- Có redirect hoặc khác query string không?
- Có phải trang/iframe khác tạo request không?
- Browser đã tái sử dụng kết quả preload như thế nào?

Đừng chỉ đếm tên URL mà bỏ qua timing, initiator, transfer size và thông tin request.

---

## 12. Chọn ứng viên preload bằng quy trình ra quyết định

Một bảng nhỏ có thể giúp tránh “preload tất cả”.

### 12.1. Bước 1 — Xác định nội dung đầu trang

Hãy quan sát trang trên:

- Màn hình điện thoại hẹp.
- Màn hình desktop rộng.
- Kết nối chậm.
- Máy có CPU chậm.
- Chế độ JavaScript bị chặn nếu nội dung cốt lõi phải hoạt động không JS.

Xác định phần nào người dùng **cần sớm** để đọc, điều hướng hoặc hoàn thành tác vụ.

### 12.2. Bước 2 — Đo trước

Dùng DevTools Network và Performance để ghi:

- HTML document đến lúc nào.
- Stylesheet bắt đầu tải lúc nào.
- Ảnh đầu trang bắt đầu tải lúc nào.
- Font chính được yêu cầu lúc nào.
- LCP element là gì.
- Request nào bắt đầu muộn do URL bị ẩn sau CSS/JS.
- Có tài nguyên nào không được dùng không.

Đối với dữ liệu người dùng thật, có thể cần kết hợp đo thực địa (field data) và kiểm thử lab. Một lần thử trên máy mạnh không đại diện cho mọi thiết bị.

### 12.3. Bước 3 — Tìm nguyên nhân chậm

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý trước/sau preload |
| --- | --- | --- |
| Ảnh CSS đầu trang bắt đầu tải muộn | Browser chỉ thấy URL sau khi CSS được parse | Thử preload đúng URL; kiểm tra media. |
| Ảnh `<img>` đầu trang đã yêu cầu sớm | Không phải vấn đề phát hiện URL | Kiểm tra kích thước ảnh, định dạng, server, ưu tiên. |
| Font tiêu đề chỉ được yêu cầu muộn | Font nằm trong CSS, được sử dụng sau style calculation | Thử font preload đúng biến thể/CORS; đánh giá fallback. |
| CSS đầu trang tải chậm nhưng được yêu cầu sớm | File lớn hoặc server chậm | Tối ưu CSS/server thay vì preload lại. |
| JS chạy lâu | CPU/script nặng | Giảm JS, cải thiện code và phụ thuộc; preload không sửa CPU. |
| Ảnh responsive tải hai phiên bản | Preload URL khác source được chọn | Sửa `imagesrcset/imagesizes` hoặc bỏ preload. |
| Cảnh báo preload không dùng | Tài nguyên không được tiêu thụ trong thời gian hữu ích | Xác định nhu cầu; gỡ nếu không cần. |

### 12.4. Bước 4 — Thử **một** thay đổi có chủ đích

Ví dụ chỉ thử preload ảnh nền:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-background.webp"
>
```

Giữ nguyên các điều kiện khác và đo lại. Nếu đồng thời sửa CSS, hình ảnh, font, JS và server, sẽ khó biết thay đổi nào tạo ra hiệu quả.

### 12.5. Bước 5 — So sánh và quyết định giữ hay bỏ

Một thay đổi đáng giữ khi có bằng chứng:

- Request tài nguyên quan trọng bắt đầu sớm hơn.
- Không xuất hiện request dư thừa đáng kể.
- LCP hoặc thời điểm nội dung hữu ích xuất hiện cải thiện ổn định.
- Không làm giảm trải nghiệm ở các viewport khác.
- Không làm tài nguyên cốt lõi khác đến muộn.
- Không gây lỗi khi JS, CSS hoặc ảnh bị chặn.

**Nếu không có cải thiện đo được, đừng giữ preload chỉ vì nó “trông như tối ưu”.**

---

## 13. Bài thực hành hoàn chỉnh: ảnh hero được phát hiện muộn

Trong bài này, người học thiết kế hai phương án với **cùng một ảnh nền**. Việc giả lập tài nguyên và thời gian tải cần được quan sát trên trình duyệt thử.

### 13.1. Cấu trúc giả định

```text
demo-preload/
├── index.html
└── assets/
    ├── site.css
    └── hero-background.webp
```

Đây là tên các tệp minh họa; bài học không yêu cầu bạn tải một ảnh có thật từ Internet. Nếu chạy thử, hãy tự chuẩn bị một ảnh WebP phù hợp và điều chỉnh URL. Không tạo ảnh rỗng hoặc URL không tồn tại rồi kết luận kết quả hiệu năng.

### 13.2. Phương án A — Không preload

`index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành tải tài nguyên</title>

  <link rel="stylesheet" href="./assets/site.css">
</head>
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <h1>Học HTML từ nền tảng</h1>
    <p>Đọc nội dung trước, nâng cấp giao diện sau.</p>
  </header>

  <main id="noi-dung">
    <section class="hero" aria-labelledby="hero-title">
      <h2 id="hero-title">Thiết kế trang HTML đáng tin cậy</h2>
      <p>
        Học cách trình duyệt tạo DOM, tải ảnh,
        stylesheet, script và font.
      </p>
      <a href="#bai-hoc">Bắt đầu học</a>
    </section>

    <section id="bai-hoc">
      <h2>Các nội dung chính</h2>

      <ul>
        <li>HTML ngữ nghĩa.</li>
        <li>Khả năng tiếp cận.</li>
        <li>Hiệu năng và tải tài nguyên.</li>
      </ul>
    </section>
  </main>

  <footer>
    <p>Trang thực hành không cần JavaScript.</p>
  </footer>
</body>
</html>
```

`assets/site.css`:

```css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.5;
  max-width: 60rem;
  margin: 2rem auto;
  padding: 0 1rem;
}

.hero {
  min-height: 20rem;
  padding: 2rem;
  color: #fff;
  background-color: #193d60;
  background-image: url("./hero-background.webp");
  background-position: center;
  background-size: cover;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Chú ý: CSS dùng `url("./hero-background.webp")` tương đối với **URL của file stylesheet** `assets/site.css`, nên trỏ tới `assets/hero-background.webp`.

### 13.3. Phương án B — Thêm preload cho ảnh nền

Chỉ thay phần `<head>` của `index.html`:

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành tải tài nguyên</title>

  <link
    rel="preload"
    as="image"
    href="./assets/hero-background.webp"
  >

  <link rel="stylesheet" href="./assets/site.css">
</head>
```

**Cùng URL sau khi được giải quyết:** preload từ HTML và URL ảnh tương đối trong CSS phải cùng trỏ tới file `assets/hero-background.webp`.

### 13.4. Dự đoán trước khi đo

Phương án A:

```text
HTML
  |
  +-- phát hiện site.css
         |
         +-- tải/parse CSS
                |
                +-- nhận biết URL ảnh nền
                       |
                       +-- tải hero-background.webp
```

Phương án B:

```text
HTML
  |
  +-- phát hiện preload ảnh ----> bắt đầu request ảnh sớm hơn (có thể)
  |
  +-- phát hiện site.css
         |
         +-- CSS yêu cầu ảnh nền đã được preload
```

Nếu ảnh là nội dung đầu trang và thực sự được hiển thị, phương án B **có cơ hội** rút ngắn thời gian chờ ảnh.

Nhưng nếu CSS rất nhỏ, cache nóng hoặc browser đã tự phát hiện ảnh sớm, khác biệt có thể không đáng kể.

### 13.5. Quy trình đo

1. Mở DevTools → Network.
2. Bật Preserve log nếu cần theo dõi điều hướng, và Disable cache nếu công cụ cho phép khi DevTools mở.
3. Chọn cùng một mức mạng chậm cho cả hai phương án.
4. Reload phương án A nhiều lần, ghi thời điểm request ảnh bắt đầu so với document và CSS.
5. Ghi kết quả LCP nếu Performance có hỗ trợ.
6. Thử phương án B trong **cùng điều kiện**.
7. Kiểm tra có **một request được dùng** hay có tải lặp.
8. So sánh tổng tài nguyên và thời điểm render.
9. Thử màn hình hẹp; xem ảnh nền thực sự có được dùng không.
10. Chặn ảnh: kiểm tra heading, đoạn văn và link vẫn đọc được trên màu nền fallback.

### 13.6. Điểm quan trọng về accessibility

Ảnh nền CSS thường là một phần trình bày và **không có `alt` như `<img>`**. Nếu ảnh chứa nội dung bắt buộc để hiểu bài học, hãy cung cấp văn bản tương ứng trong HTML, hoặc cân nhắc dùng `<img alt="...">` khi ảnh thật sự mang nghĩa.

Preload không làm ảnh nền tự có nội dung thay thế. Bài demo có văn bản HTML độc lập để người dùng vẫn hiểu trang khi ảnh không tải.

### 13.7. Nếu phương án B không tốt hơn?

Hãy kiểm tra:

- URL trong preload có khớp URL ảnh nền đã giải quyết không?
- Có `media` khiến CSS không dùng ảnh ở viewport hiện tại không?
- Ảnh có nằm trên đường ảnh hưởng LCP không?
- Browser có cache không?
- Thời gian ảnh được tải hay thời gian render là điểm nghẽn?
- CSS/HTML có thể được tối ưu trực tiếp hơn không?
- Có tài nguyên khác bị đẩy xuống ưu tiên không?

Không nên tự động thêm `fetchpriority="high"` hoặc preload thêm nhiều tệp chỉ vì lần thử đầu chưa cải thiện.

---

## 14. Thực hành thứ hai: chọn đúng font quan trọng

Giả sử stylesheet:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-bold.woff2") format("woff2");
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}

h1 {
  font-weight: 700;
}
```

Trên trang đầu, heading lớn dùng bold, các đoạn văn dùng regular. Nếu chỉ có băng thông hạn chế, preload cả hai file cần được **đo riêng**, không mặc định luôn tốt.

### 14.1. Chỉ thử preload biến thể đang gây chậm

```html
<link
  rel="preload"
  href="/fonts/lesson-bold.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

Kiểm tra:

- Font bold có thực sự được yêu cầu khi render không?
- CSS có đang dùng font variable thay vì file này không?
- Có lựa chọn subset ngôn ngữ khác không?
- Font preload có được **tái sử dụng** không?
- Văn bản fallback có xuất hiện ngay trong khi font chưa tải không?
- Có dấu hiệu layout shift do font thay đổi không?

### 14.2. Nếu font chưa dùng?

Nếu trang chỉ dùng regular, preload bold sẽ tạo request thừa. Xóa preload thường là cách đúng.

### 14.3. Nếu font tải lỗi?

Với:

```css
font-family: "Lesson Sans", system-ui, sans-serif;
```

trình duyệt vẫn có font hệ thống để trình bày văn bản. **Khả năng đọc** quan trọng hơn việc phụ thuộc tuyệt đối vào một file font ngoài.

---

## 15. DevTools: quan sát thay vì suy đoán

### 15.1. Tab Network

Một quy trình cơ bản:

1. Mở trang trong trình duyệt hiện đại có DevTools.
2. Mở tab **Network** trước khi reload.
3. Reload để ghi các request từ đầu.
4. Tìm document HTML, CSS, JS, ảnh và font.
5. Xem cột **Initiator** hoặc chi tiết tương tự.
6. Xem thời điểm bắt đầu request và khoảng chờ/tải.
7. Xem resource size và transfer size.
8. Kiểm tra request có từ preload, stylesheet, `<img>`, CSS hay JS không.
9. Kiểm tra HTTP status, redirect, CORS và cache.
10. Ghi kết quả trong cùng điều kiện network/viewport.

### 15.2. Tab Performance

Trong những trình duyệt có hỗ trợ:

- Ghi lại quá trình tải trang.
- Xác định phần tử **LCP**.
- Quan sát thời điểm render và những task JavaScript lớn.
- Xem main-thread activity nếu cần.
- Xác định rằng một ảnh tải sớm hơn có thực sự được vẽ sớm hơn không.

Preload có thể làm request sớm hơn nhưng nếu main thread bị JavaScript chặn hoặc CSS chưa sẵn sàng, **LCP vẫn không cải thiện**.

### 15.3. Console

Có thể thấy cảnh báo tương tự:

```text
The resource ... was preloaded but not used ...
```

Nội dung cảnh báo, điều kiện phát và cách tính thời gian có thể thay đổi theo trình duyệt. Nó là một **tín hiệu để điều tra**, không phải kết luận tuyệt đối rằng mọi preload có cảnh báo đều sai.

Hãy xác minh tài nguyên có được dùng trong trang, chỉ dùng sau tương tác hay tải quá sớm không cần thiết.

### 15.4. Kiểm tra `document.querySelectorAll()`

Ví dụ xem các preload trong DOM:

```js
const preloads = [
  ...document.querySelectorAll(
    'head link[rel~="preload"]'
  )
];

console.table(
  preloads.map((link) => ({
    url: link.href,
    as: link.as,
    type: link.type,
    crossOrigin: link.crossOrigin,
    media: link.media,
    fetchPriority: link.fetchPriority
  }))
);
```

Kết quả giúp kiểm tra **markup sau parsing**. Tuy nhiên, danh sách DOM không cho biết một request preload đã được tái sử dụng hay LCP đã cải thiện. Cần đối chiếu Network/Performance.

### 15.5. Resource Timing API

Có thể quan sát một số mục resource timing:

```js
const entries = performance.getEntriesByType("resource");

console.table(
  entries
    .filter((entry) => entry.name.includes("hero"))
    .map((entry) => ({
      name: entry.name,
      startTime: entry.startTime,
      duration: entry.duration,
      transferSize: entry.transferSize
    }))
);
```

Lưu ý:

- Thời gian thường tính theo mốc thời gian của trang.
- Một số trường thông tin có thể bị giới hạn với tài nguyên cross-origin nếu server không cho phép timing detail.
- Có dữ liệu được phục vụ từ cache.
- Resource Timing không thay thế quan sát initiator/priority/network waterfall.
- Không suy rằng `duration` chính là thời gian ảnh được render hoặc thời điểm LCP.

### 15.6. `fetchPriority` trong DOM không phải priority thực tế

```js
const img = document.querySelector("img");

console.log(img?.fetchPriority);
```

Giá trị này phản ánh thuộc tính/hint ở mức DOM API khi được hỗ trợ, không phải một cam kết rằng request được gửi với ưu tiên máy chủ tuyệt đối như mong muốn.

Hãy đối chiếu network request thực tế.

---

## 16. Kiểm thử với mạng chậm và điều kiện lỗi

### 16.1. Vì sao phải mô phỏng mạng chậm?

Trên máy phát triển dùng cache và kết nối nhanh, khác biệt preload có thể rất nhỏ. Khi mạng chậm, khoảng trễ phát hiện tài nguyên có thể đáng kể hơn.

Nhưng kết luận cần dựa trên **nhiều lần thử nhất quán**, không chọn một kết quả tốt nhất để quảng bá.

### 16.2. Kiểm thử cold và warm cache

Hai tình huống:

- **Cold cache:** những tài nguyên cần tải lại có thể tạo độ trễ lớn.
- **Warm cache:** tài nguyên đã có trong cache phù hợp, thời gian có thể ngắn hơn.

Đừng trộn kết quả cold cache của phương án A với warm cache của phương án B.

### 16.3. Thử chặn ảnh

Nếu ảnh chủ đạo lỗi tải:

- Heading có còn đọc được không?
- Link có còn nhấp/Enter được không?
- Ảnh dùng `<img>` có `alt` thích hợp không?
- CSS có fallback `background-color` đủ tương phản không?
- Bố cục có bị nhảy mạnh không?

Preload không thay **error handling** hay nội dung thay thế.

### 16.4. Thử chặn font

Nếu font lỗi:

- Trang còn hiển thị văn bản bằng fallback không?
- Có phụ thuộc glyph đặc biệt mà font dự phòng không hỗ trợ không?
- Giao diện có bị cắt chữ khi zoom lớn không?
- Tốc độ tải font có phải điểm nghẽn thật hay chỉ là vấn đề thẩm mỹ?

### 16.5. Thử tắt JavaScript rồi reload

Một trang học HTML nên có phần nội dung cơ bản:

```html
<h1>Preload tài nguyên</h1>
<p>Preload giúp yêu cầu sớm những tài nguyên cần dùng.</p>
<a href="/bai-tap/preload">Làm bài tập</a>
```

Các phần tử này có ý nghĩa và hoạt động mà không cần JavaScript. Nếu một bộ xử lý JS lỗi làm trang **trống hoàn toàn**, thêm preload cho file JS không giải quyết kiến trúc phụ thuộc JS đó.

### 16.6. Tránh chặn request trên production không kiểm soát

Nếu đang kiểm thử trên hệ thống có dữ liệu thật, chỉ dùng DevTools/request blocking cho **những request không làm thay đổi dữ liệu người dùng**. Không chạy code đo lường lạ trong Console hoặc dùng request thử có tác dụng ghi/xóa dữ liệu ngoài ý muốn.

---

## 17. HTTP Link header và Early Hints: biết để nhận diện

Ngoài HTML `<link>`, một máy chủ có thể gửi chỉ dẫn preload bằng HTTP header:

```http
Link: </assets/hero.webp>; rel=preload; as=image
```

Một số môi trường triển khai hỗ trợ **HTTP 103 Early Hints** để cung cấp thông tin tài nguyên cần tải sớm **trước khi response HTML chính hoàn tất**.

### 17.1. Tại sao cơ chế này có thể giúp?

Nếu server mất thời gian tạo HTML, browser có thể bắt đầu xử lý resource hints trước khi nhận được toàn bộ response.

Tuy nhiên, tính năng này phụ thuộc:

- Hỗ trợ của trình duyệt.
- CDN/proxy/server.
- Cấu hình HTTP và chính sách bảo mật.
- Kiểu tài nguyên.
- Đường triển khai thực tế.
- Việc tài nguyên đó có được dùng thật không.

### 17.2. Không phải yêu cầu cho người mới học HTML

Để hiểu `preload`, bạn chỉ cần nắm chắc thẻ:

```html
<link rel="preload" as="image" href="/assets/hero.webp">
```

HTTP Link header và Early Hints là **mở rộng ở cấp hạ tầng**, không phải lý do phải sửa cấu hình máy chủ khi chưa xác định điểm nghẽn.

### 17.3. Tránh khai báo trùng không kiểm soát

Nếu server đã gửi header preload, HTML lại tạo những annotation khác URL, `as` hoặc điều kiện, browser có thể tạo request không mong muốn.

Hệ thống cần có **một nguồn dữ liệu nhất quán** về tài nguyên quan trọng; các layer ứng dụng, SSR, CDN và browser hints không nên tự đoán khác nhau.

---

## 18. Những lỗi thiết kế và hiểu nhầm phổ biến

| Hiểu nhầm hoặc lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Preload là càng nhiều càng tốt” | Request thừa tranh băng thông. | Chọn vài tài nguyên thật sự cần sớm. |
| Preload mọi ảnh trang | Tải cả ảnh cuối trang khi chưa cần. | Ưu tiên ảnh đầu trang/LCP nếu bị phát hiện muộn. |
| Preload ảnh đã được phát hiện từ đầu | Lợi ích có thể không đáng kể. | Đo waterfall trước khi thêm. |
| `as="image"` cho font | Destination sai, có thể không dùng được request. | Dùng `as="font"`. |
| Font preload thiếu `crossorigin` | Có nguy cơ request không khớp, tải lại. | Dùng cấu hình CORS phù hợp. |
| Preload WOFF2 không dùng trên trang | Cảnh báo unused, tăng lưu lượng. | Chỉ preload font/biến thể đang cần. |
| Preload cả font regular, bold, italic, nhiều subset | Băng thông bị chiếm bởi font phụ. | Xác định font thực sự dùng đầu trang. |
| `rel="preload" as="style"` thay `rel="stylesheet"` | CSS không được áp dụng. | Dùng stylesheet thật. |
| `rel="preload" as="script"` thay `<script>` | JS không chạy. | Dùng script thực theo lịch phù hợp. |
| Dùng `as="script"` cho module và coi bằng modulepreload | Request/chuẩn bị module có thể khác. | Dùng `rel="modulepreload"` khi phù hợp. |
| Preload cả hai định dạng ảnh tương đương | Có thể tải cả hai dù chỉ dùng một. | Chọn định dạng/điều kiện phù hợp. |
| Preload `src` nhưng `<img>` dùng `srcset` khác | Có thể tải hai ảnh. | Dùng `imagesrcset/imagesizes` đúng hoặc bỏ preload. |
| `media` trong preload không khớp CSS | Tài nguyên không được dùng khi cần hoặc bị preload thừa. | Kiểm tra breakpoint thực tế. |
| Dùng `loading="lazy"` cho ảnh LCP | Có thể làm phát hiện/tải ảnh chậm. | Không lazy-load ảnh quan trọng đầu trang. |
| Gắn `fetchpriority="high"` lên mọi ảnh | Không thể hiện ưu tiên tương đối có ý nghĩa. | Chỉ chọn tài nguyên quan trọng. |
| Nghĩ fetchpriority tự phát hiện URL sớm | URL chưa biết thì chưa có request để ưu tiên. | Dùng preload nếu vấn đề là discovery delay. |
| Nghĩ preload sửa được JS CPU nặng | Mã vẫn chạy lâu. | Tối ưu thực thi/kiến trúc JS. |
| Nghĩ preload sửa được ảnh kích thước quá lớn | File vẫn tốn dữ liệu tải/giải mã. | Tối ưu ảnh, codec, responsive sizing. |
| CSS có preload nhưng file không được tiêu thụ | Request bị tải rồi không dùng. | Đảm bảo có stylesheet thực, hoặc bỏ preload. |
| Request preload khác URL hoặc credentials với lần dùng thật | Có thể không tái sử dụng. | Khớp URL/destination/CORS. |
| Coi cảnh báo unused preload là lỗi trình duyệt | Có thể là lựa chọn không đúng thời điểm hoặc URL. | Điều tra Network và nhu cầu thực. |
| Đo trên một lần reload duy nhất | Sai lệch do cache/nhiễu mạng. | Nhiều lần thử, điều kiện nhất quán. |
| Chỉ nhìn LCP mà không xem UX | Có thể nhanh hơn ở ảnh nhưng nút/form chậm. | Đánh giá cả nội dung và tương tác. |
| Preload chỉ để xóa cảnh báo công cụ | Có thể tăng tải mà không thêm giá trị. | Ưu tiên bằng chứng thực địa. |
| Không thử mobile | Biến thể ảnh khác desktop có thể bị preload thừa. | Đo nhiều viewport. |
| Xem preload là giải pháp fallback | Ảnh vẫn có thể lỗi, văn bản vẫn có thể mất. | HTML ngữ nghĩa, alt, fallback font, CSS. |

---

## 19. Bài tập thực hành

Làm bài trước khi xem đáp án. Những URL trong đề là ví dụ giả định; nếu triển khai thật, thay bằng tài nguyên có tồn tại và có kiểu nội dung phù hợp.

### Bài 1 — Preload thực sự làm gì?

Cho:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero.webp"
>
```

Hãy giải thích liệu thẻ này có:

1. Tạo một `<img>` trên trang không?
2. Làm ảnh tự xuất hiện không?
3. Giúp browser biết sớm URL ảnh không?
4. Bắt buộc ảnh phải có mức ưu tiên cao nhất không?

### Bài 2 — Phát hiện muộn qua CSS

Một ảnh nền hero chỉ được khai báo trong stylesheet được tải từ `<head>`. HTML không có `<img>` cho ảnh đó. Vì sao ảnh có thể bắt đầu tải muộn? Hãy đưa ra cấu hình preload phù hợp khi URL ảnh được dùng thật ở đầu trang.

### Bài 3 — Preload hay không?

Phân loại từng tài nguyên:

- Ảnh lớn đang hiển thị đầu trang, URL chỉ xuất hiện sau khi CSS tải xong.
- Ảnh thứ 12 ở cuối bài học dài.
- Font bold chỉ dùng trong dialog chưa mở.
- Stylesheet cốt lõi đã nằm đầu `<head>`.
- Một JS analytics độc lập.
- Ảnh LCP `<img>` đã được parser phát hiện sớm.

Với mỗi mục, nói nên **thử preload**, **không preload**, hay **đo trước khi quyết định**, kèm lý do.

### Bài 4 — Khắc phục preload font

Mã:

```html
<link
  rel="preload"
  href="/fonts/lesson.woff2"
  as="font"
  type="font/woff2"
>
```

Font thực sự được dùng bởi `@font-face`. Hãy chỉ ra thuộc tính quan trọng còn thiếu và giải thích vai trò của nó.

### Bài 5 — Preload không phải stylesheet

Tại sao đoạn sau có thể khiến trang chưa được áp dụng CSS?

```html
<link rel="preload" as="style" href="/assets/site.css">
```

Hãy viết cách tối thiểu để CSS được áp dụng, rồi giải thích khi nào có thể không cần thêm preload.

### Bài 6 — Preload không thực thi JS

Một lập trình viên viết:

```html
<link rel="preload" as="script" href="/assets/app.js">
```

nhưng không có `<script>` nào dùng file đó. Hãy nêu vấn đề và cách sửa.

### Bài 7 — Responsive image preload

Cho:

```html
<img
  src="/assets/hero-1200.webp"
  srcset="
    /assets/hero-640.webp 640w,
    /assets/hero-1200.webp 1200w
  "
  sizes="(max-width: 700px) 100vw, 900px"
  alt="Sơ đồ HTML"
>
```

Vì sao preload cứng `/assets/hero-1200.webp` có thể gây tải thừa trên mobile? Viết cách cải thiện bằng `imagesrcset` và `imagesizes` trong môi trường hỗ trợ.

### Bài 8 — `fetchpriority` và `loading`

Bạn có ảnh LCP ở đầu trang và 10 ảnh phụ phía dưới. Đề xuất thuộc tính `loading`/`fetchpriority` hợp lý cho hai loại ảnh, giải thích vì sao không đặt tất cả là `high`.

### Bài 9 — Module preload

Phân biệt:

```html
<link rel="preload" as="script" href="/assets/main.js">
```

và:

```html
<link rel="modulepreload" href="/assets/main.js">
```

Nếu `main.js` là module có import, cách nào phù hợp hơn khi muốn chuẩn bị module sớm?

### Bài 10 — Phân biệt các resource hints

Hãy ghép đúng:

- `preload`
- `prefetch`
- `preconnect`
- `dns-prefetch`

với các tình huống:

1. Muốn chuẩn bị DNS cho CDN.
2. Muốn thiết lập kết nối sớm tới origin của font.
3. Muốn tải trước ảnh đang cần trên trang hiện tại.
4. Muốn gợi ý lấy sẵn tài nguyên có thể cần ở lượt điều hướng tiếp theo.

### Bài 11 — Phát hiện tải trùng

Preload:

```html
<link rel="preload" as="image" href="/assets/hero.webp">
```

Ảnh thật:

```html
<img src="/assets/hero-v2.webp" alt="Sơ đồ HTML">
```

Nêu vì sao đây là lỗi cấu hình, kiểm tra trong DevTools tab nào và cách sửa.

### Bài 12 — Ảnh LCP tải sớm nhưng render vẫn chậm

Network cho thấy request ảnh bắt đầu rất sớm và trả về xong, nhưng LCP vẫn muộn. Nêu ít nhất ba nguyên nhân khác có thể giải thích, ngoài việc “ảnh bị phát hiện muộn”.

### Bài 13 — Thí nghiệm trước/sau

Lập một kế hoạch đo **phương án A không preload** và **phương án B preload ảnh nền CSS**. Đảm bảo cùng viewport, điều kiện mạng, cache, nhiều lần thử và có kiểm tra tải trùng.

### Bài 14 — Fallback khi tài nguyên lỗi

Một trang có ảnh nền hero, font web và nút chuyển sang bài học mới. Nếu ảnh và font lỗi, JavaScript bị tắt, người đọc vẫn cần hiểu nội dung và dùng được nút điều hướng.

Hãy đề xuất HTML/CSS phù hợp mà không phụ thuộc preload như phương án fallback.

### Bài 15 — Câu hỏi về unused preload

Console cảnh báo một font đã preload nhưng không được dùng ngay sau `load`. Hãy nêu bốn khả năng cần kiểm tra trước khi quyết định giữ hay gỡ preload.

### Bài 16 — Ứng dụng nhiều trang

Trang chủ dùng font `Lesson Sans`, ảnh hero, stylesheet và một module JS cho hộp thoại cài đặt chỉ mở khi người dùng nhấp. Hãy đề xuất tài nguyên nào có thể thử preload và tài nguyên nào không nên tải sớm mặc định.

---

## 20. Đáp án tự đối chiếu

### Đáp án bài 1

1. **Không** tự tạo phần tử `<img>`.
2. **Không** tự làm ảnh xuất hiện.
3. **Có**, đó là mục đích của preload: thông báo URL tài nguyên được dùng trên trang sớm hơn.
4. **Không**, mức ưu tiên và lịch tải thực tế thuộc quyết định của trình duyệt, có thể được gợi ý thêm bằng `fetchpriority` nếu phù hợp.

### Đáp án bài 2

URL nằm trong CSS nên trình duyệt có thể phải tải/parse stylesheet và áp dụng quy tắc trước khi nhận biết request ảnh nền. Nếu ảnh thực sự dùng đầu trang:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-background.webp"
>

<link
  rel="stylesheet"
  href="/assets/site.css"
>
```

Cần đo và xác minh CSS dùng **đúng URL**.

### Đáp án bài 3

- Ảnh nền CSS đầu trang phát hiện muộn: **ứng viên mạnh để thử preload**.
- Ảnh cuối bài: thường **không preload**; có thể dùng lazy loading.
- Font chỉ dùng trong dialog chưa mở: thường **không preload**.
- Stylesheet cốt lõi ở đầu head: **đo trước**, thường không cần preload lại.
- Analytics độc lập: thường **không preload**; xem cách nạp/ưu tiên riêng.
- Ảnh `<img>` LCP phát hiện sớm: **đo trước**; có thể xem `fetchpriority`, kích thước/định dạng ảnh.

### Đáp án bài 4

Thêm `crossorigin`:

```html
<link
  rel="preload"
  href="/fonts/lesson.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

Font loading thường dùng chế độ CORS; preload phải dùng cấu hình phù hợp để được tái sử dụng và không tạo request không khớp.

### Đáp án bài 5

`rel="preload" as="style"` chỉ gợi ý tải sớm, không áp dụng CSS. Để áp dụng:

```html
<link rel="stylesheet" href="/assets/site.css">
```

Nếu stylesheet đã được phát hiện sớm bằng thẻ này, thêm preload riêng có thể không cải thiện tốc độ.

### Đáp án bài 6

Preload không tự chạy JavaScript. Phải dùng:

```html
<script src="/assets/app.js" defer></script>
```

Nếu chỉ cần chạy app.js sau parsing và thẻ script đã nằm sớm trong head, có thể **bỏ hẳn preload** nếu đo không thấy lợi ích.

### Đáp án bài 7

Mobile có thể chọn `hero-640.webp` trong khi preload cứng file 1200w khiến tải thừa.

Trong môi trường hỗ trợ:

```html
<link
  rel="preload"
  as="image"
  href="/assets/hero-1200.webp"
  imagesrcset="
    /assets/hero-640.webp 640w,
    /assets/hero-1200.webp 1200w
  "
  imagesizes="(max-width: 700px) 100vw, 900px"
>
```

Đảm bảo `imagesrcset/imagesizes` khớp `srcset/sizes` của ảnh thật và kiểm thử Network trên mobile/desktop.

### Đáp án bài 8

Ảnh LCP đầu trang:

```html
<img
  src="/assets/hero.webp"
  loading="eager"
  fetchpriority="high"
  alt="Sơ đồ HTML"
  width="1200"
  height="675"
>
```

Ảnh dưới trang:

```html
<img
  src="/assets/lesson-detail.webp"
  loading="lazy"
  fetchpriority="low"
  alt="Ảnh minh họa phần tiếp theo"
  width="800"
  height="450"
>
```

Đó là phương án **có thể thử**, không phải cấu hình bắt buộc cho mọi ảnh. `high` trên mọi ảnh làm mất ưu tiên tương đối và tạo tranh chấp tài nguyên.

### Đáp án bài 9

`modulepreload` phù hợp hơn để chuẩn bị **JavaScript module**. Preload với `as="script"` có ngữ nghĩa preload script thông thường, không tương đương đầy đủ với module loading/chuẩn bị module graph.

### Đáp án bài 10

1. DNS của CDN → `dns-prefetch`.
2. Kết nối tới origin của font → `preconnect`.
3. Ảnh trang hiện tại → `preload`.
4. Tài nguyên có thể dùng lần điều hướng sau → `prefetch`.

Các hints đều phụ thuộc hỗ trợ và điều kiện thực tế; không phải yêu cầu chắc chắn thực thi.

### Đáp án bài 11

Hai URL khác nhau, nên request preload có thể không được ảnh thật sử dụng. Dùng **Network** để xem request/timing/initiator; sửa `href` preload thành URL thật được dùng, hoặc bỏ preload nếu ảnh được phát hiện sớm.

### Đáp án bài 12

Có thể do:

- Ảnh quá lớn, giải mã/render tốn thời gian.
- Stylesheet hoặc layout chưa sẵn sàng.
- JavaScript dài chặn main thread.
- Phần tử LCP không phải ảnh đã preload.
- Ảnh hoặc vùng chứa bị ẩn cho đến khi JS đổi trạng thái.
- Font/layout thay đổi làm LCP đến muộn theo điều kiện.
- Tài nguyên đã nhận xong nhưng cần thêm bước xử lý khác trước khi được vẽ.

Cần dùng Performance để xác định nguyên nhân.

### Đáp án bài 13

Kế hoạch:

1. Dùng cùng URL, cùng ảnh, cùng viewport.
2. Chọn cùng cấu hình CPU/network throttling.
3. Kiểm tra cache nhất quán giữa A và B.
4. Reload và đo nhiều lần cho A.
5. Thêm preload duy nhất, đo nhiều lần cho B.
6. Ghi thời điểm request ảnh bắt đầu.
7. Ghi thời điểm ảnh được render/LCP nếu công cụ hỗ trợ.
8. Kiểm tra số request và transfer size.
9. Kiểm tra CSS/ảnh quan trọng khác có bị chậm đi không.
10. Thử thêm viewport mobile và kết nối khác trước khi kết luận.

### Đáp án bài 14

HTML:

```html
<header class="hero">
  <h1>Học HTML ngữ nghĩa</h1>
  <p>Học cấu trúc tài liệu và tạo liên kết có ý nghĩa.</p>
  <a href="/bai-hoc/dau-tien">Mở bài đầu tiên</a>
</header>
```

CSS:

```css
body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}

.hero {
  color: #fff;
  background-color: #193d60;
  background-image: url("/assets/hero.webp");
  background-position: center;
  background-size: cover;
}
```

Khi ảnh nền hoặc font thất bại, văn bản vẫn có nền màu và font fallback để đọc. Liên kết `<a href>` vẫn điều hướng không cần JavaScript. Preload không đảm nhiệm vai trò fallback này.

### Đáp án bài 15

Bốn khả năng:

1. Font preload sai **weight/style/subset**, không được CSS chọn.
2. CSS không sử dụng font đó ở trang hoặc viewport hiện tại.
3. URL/CORS request không khớp nên tài nguyên preload không được tái sử dụng.
4. Font chỉ cần khi mở dialog hoặc một phần giao diện xuất hiện muộn.

Cũng nên kiểm tra resource timing và tải trùng trước khi quyết định.

### Đáp án bài 16

Có thể thử:

- Ảnh hero nếu là phần nội dung đầu trang và bị phát hiện muộn.
- Một font thật sự dùng sớm nếu việc phát hiện font là điểm nghẽn, với `as="font"` và `crossorigin`.

Thường không nên preload mặc định:

- Module của dialog chỉ mở sau thao tác.
- Font phụ không dùng ở đầu trang.
- Ảnh dưới trang.
- Stylesheet cốt lõi đã khai báo sớm (trừ khi đo chỉ ra tình huống đặc biệt).

Cần xem request thực tế trước khi giữ bất kỳ preload nào.

---

## 21. Checklist triển khai

1. **Đã xác định phần nội dung cần hiển thị sớm chưa?** Không chọn theo kích thước file hoặc cảm tính.
2. **Đã đo tài nguyên nào bị phát hiện muộn chưa?** Dùng Network/Performance.
3. **Tài nguyên có thật sự dùng cho trang hiện tại không?** Không preload chỉ để dự phòng mơ hồ.
4. **Nó đã được browser phát hiện sớm chưa?** Nếu có, preload có thể thừa.
5. **`href` có đúng URL được dùng không?** Chú ý đường tương đối, redirect, query string.
6. **`as` đã đúng destination chưa?** `image`, `font`, `style`, `script`, `fetch`.
7. **`type` có đúng MIME/định dạng khi khai báo không?** Không gắn giả định sai.
8. **Font có `crossorigin` thích hợp không?** Kiểm tra CORS và reuse.
9. **Font preload có đúng weight/style/subset không?** Không tự tải mọi biến thể.
10. **Ảnh responsive có `imagesrcset/imagesizes` tương ứng không?** Tránh tải hai file.
11. **Có dùng `media` đúng với điều kiện thực tế không?** Không preload sai viewport.
12. **Ảnh LCP có bị `loading="lazy"` không?** Thử bỏ lazy nếu ảnh quan trọng.
13. **Có cần `fetchpriority="high"` không?** Dùng hạn chế, đo tác động.
14. **Có preload cả AVIF/WebP cùng một nội dung không?** Tránh tải nhiều bản không cần.
15. **CSS có được áp dụng bằng `rel="stylesheet"` không?** Preload không thay thẻ stylesheet.
16. **JavaScript có được thực thi bằng `<script>` phù hợp không?** Preload không tự chạy.
17. **Module có dùng `modulepreload` khi cần không?** Không nhầm với classic script preload.
18. **Các script phụ có đang tranh băng thông đầu trang không?** Tối ưu theo mức quan trọng.
19. **Đã kiểm tra unused preload trong Console chưa?** Điều tra nguyên nhân, không bỏ qua.
20. **Đã xem Network để phát hiện tải trùng chưa?** So URL, request mode/CORS và timing.
21. **Đã kiểm tra LCP thực tế chưa?** Không mặc định mọi ảnh hero đều là LCP.
22. **Đã thử trước/sau trong điều kiện nhất quán chưa?** Cùng viewport, mạng, cache, nhiều lần.
23. **Đã thử mobile và desktop chưa?** Nguồn ảnh và nội dung đầu trang có thể khác.
24. **Đã thử khi ảnh/font/CSS lỗi chưa?** HTML vẫn có nghĩa và đọc được.
25. **Đã thử tắt JS rồi reload chưa?** Link, form và nội dung HTML cốt lõi vẫn dùng được.
26. **Có dùng preconnect/prefetch đúng mục đích không?** Không thay preload vô tội vạ.
27. **Có nguồn dữ liệu thống nhất giữa HTML và hạ tầng không?** Tránh Link header/HTML mâu thuẫn.
28. **Có ghi lại bằng chứng để giữ hoặc gỡ preload không?** Mỗi hint cần một lý do rõ ràng.

---

## 22. Tài liệu tham khảo

- [MDN – `rel="preload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): mục đích của preload, `as`, `type`, `crossorigin`, ảnh responsive.
- [MDN – `<link>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): những loại quan hệ tài nguyên và thuộc tính của link trong HTML.
- [MDN – `<img>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `srcset`, `sizes`, `loading`, `fetchpriority`, `width`, `height`, `alt`.
- [MDN – `fetchpriority`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority): gợi ý ưu tiên của trình duyệt.
- [MDN – `rel="modulepreload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload): nạp trước JavaScript modules.
- [MDN – `rel="preconnect"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preconnect): chuẩn bị kết nối sớm.
- [MDN – `rel="prefetch"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/prefetch): gợi ý tài nguyên cho lượt sử dụng sau.
- [web.dev – Preload critical assets](https://web.dev/articles/preload-critical-assets): trường hợp dùng preload với tài nguyên quan trọng.
- [web.dev – Optimize LCP](https://web.dev/articles/optimize-lcp): phân tích LCP và hướng tối ưu.
- [web.dev – Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): cân nhắc ưu tiên resource hints.
- [Chrome DevTools – Network](https://developer.chrome.com/docs/devtools/network/): xác minh request, timing, priority và cache.
- [WHATWG HTML Living Standard – Link types](https://html.spec.whatwg.org/multipage/links.html#linkTypes): mô hình quan hệ link trong HTML.

**Ghi nhớ cốt lõi:** **Preload chỉ đáng dùng khi một tài nguyên thực sự quan trọng cho trang hiện tại cần được trình duyệt biết và yêu cầu sớm hơn.** Chọn đúng URL, `as`, loại tài nguyên, CORS và biến thể responsive; không preload hàng loạt font, ảnh cuối trang hoặc script ít quan trọng. Hãy xác minh bằng Network/Performance, so sánh nhiều lần trong cùng điều kiện và **bỏ preload nếu không có cải thiện thực sự**. Quan trọng hơn hết, HTML ngữ nghĩa, văn bản đọc được, liên kết thật, kích thước ảnh và fallback font vẫn phải giúp người dùng sử dụng trang khi tài nguyên tải chậm hoặc gặp lỗi.
