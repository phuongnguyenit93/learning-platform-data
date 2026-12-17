# link stylesheet, style và cách gắn CSS với tài liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích quan hệ giữa **HTML (cấu trúc và ngữ nghĩa)**, **CSS (trình bày)** và **JavaScript (hành vi)**; xác định CSS được gắn vào tài liệu bằng những cách nào.
- Viết đúng `<link rel="stylesheet" href="...">` để tải một tệp CSS ngoài; biết ý nghĩa của `rel`, `href`, `media` và vị trí thích hợp trong `head`.
- Viết đúng `<style> ... </style>` để khai báo CSS ngay trong HTML; phân biệt với thuộc tính `style="..."` trên từng phần tử.
- Tách mã HTML và CSS thành các tệp rõ ràng, giải thích cách trình duyệt **giải quyết đường dẫn tương đối và tuyệt đối theo đường dẫn website**.
- Hiểu các quy tắc CSS **chọn phần tử trong DOM**, điều kiện áp dụng theo thiết bị, và các nguyên tắc đầu tiên của cascade: nguồn, độ ưu tiên, specificity và thứ tự khai báo.
- Phân biệt **tải CSS**, **phân tích CSS** và **trình bày trang**; biết CSS thường có thể trì hoãn việc vẽ giao diện nhưng không phải là thứ tạo nội dung HTML bắt buộc.
- Dùng `media="print"`, `@media` và một vài thuộc tính CSS cơ bản để trang thích nghi với màn hình nhỏ hoặc khi in.
- Kiểm tra đường dẫn sai, lỗi 404, MIME type, cấu hình bảo mật và CSS không tải bằng DevTools.
- Giữ nội dung, liên kết, biểu mẫu, focus và thông tin quan trọng **tiếp cận được khi stylesheet hoặc JavaScript bị lỗi**.
- Hoàn thành hai mẫu thực hành: một trang dùng CSS ngoài, một trang HTML độc lập với `style`; giải thích điều gì xảy ra khi một tài nguyên không tải.

## 1. HTML quyết định nội dung là gì; CSS quyết định trình bày ra sao

Một trang chi tiết phòng thuê có các dữ kiện:

- Tên phòng: **P201**.
- Giá tham khảo: **5.000.000 đồng/tháng**.
- Tiền cọc tham khảo: **5.000.000 đồng**.
- Điện và nước: **tính riêng, cần xác nhận đơn giá**.
- Liên kết đến điều khoản thuê và biểu mẫu đăng ký xem phòng.

Những thông tin này phải là **nội dung HTML thật**. CSS có thể làm chúng dễ nhìn hơn — thay màu chữ, khoảng cách, bố cục, viền bảng — nhưng CSS không nên là nguồn duy nhất của giá và điều kiện thuê.

```html
<main>
  <h1>Phòng P201</h1>

  <section aria-labelledby="tieu-de-chi-phi">
    <h2 id="tieu-de-chi-phi">Chi phí</h2>
    <p>Tiền thuê: <strong>5.000.000 đồng/tháng</strong>.</p>
    <p>Tiền cọc: <strong>5.000.000 đồng</strong>.</p>
    <p>Điện, nước: tính riêng; cần xác nhận đơn giá.</p>
  </section>
</main>
```

HTML trên đã có:

1. `main` cho nội dung chính của trang.
2. `h1` và `h2` cho thứ bậc tiêu đề.
3. `section` cho một nhóm nội dung có chủ đề.
4. `p` và `strong` cho đoạn văn và phần nhấn mạnh.
5. Văn bản giá, cọc và phí trong DOM, **không cần CSS mới xuất hiện**.

Nếu thêm CSS:

```css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}

section {
  border: 1px solid #8796a3;
  padding: 1rem;
  border-radius: 0.5rem;
}

strong {
  color: #164b70;
}
```

Trang có thể được trình bày khác đi nhưng quan hệ ngữ nghĩa `main → section → h2/p` không thay đổi.

### Ba lớp làm việc cùng nhau

```text
HTML có cấu trúc
  │
  ├── Văn bản, tiêu đề, bảng, link, form
  ├── DOM và quan hệ cha–con
  └── Ngữ nghĩa hỗ trợ trình đọc màn hình
           │
           ▼
CSS được gắn với HTML
  │
  ├── Chọn phần tử phù hợp
  ├── Cascade, thừa kế, điều kiện media
  └── Bố cục, màu, chữ, focus, hiển thị
           │
           ▼
JavaScript (khi cần)
  ├── Xử lý tương tác bổ sung
  └── Có thể thay class/thuộc tính/nội dung DOM
           │
           ▼
Giao diện người dùng
```

Không cần JavaScript chỉ để liên kết một stylesheet. Trình duyệt có khả năng đọc `<link rel="stylesheet">` và `<style>` theo HTML/CSS.

## 2. Ba cách viết CSS liên quan tới HTML

| Cách | Cú pháp chính | Nên dùng khi nào? | Cần lưu ý |
| --- | --- | --- | --- |
| **Stylesheet ngoài** | `<link rel="stylesheet" href="...">` | CSS dùng chung nhiều trang, dễ bảo trì và cache. | Phụ thuộc tải được file ngoài; đường dẫn phải đúng. |
| **Khối style trong HTML** | `<style> ... </style>` | Ví dụ độc lập, vài quy tắc thực sự gắn với tài liệu, hoặc CSS nhỏ có chủ đích. | Khó tái sử dụng; HTML có thể dài; chịu chính sách CSP tương ứng. |
| **Thuộc tính style** | `<p style="color: ...">` | Thao tác rất cục bộ, thử nghiệm, hoặc nhu cầu đặc biệt có kiểm soát. | Khó bảo trì, dễ rải thiết kế khắp HTML; có độ ưu tiên riêng trong cascade. |

Ba ví dụ cùng làm văn bản có màu:

```html
<!-- Cách 1: stylesheet ngoài -->
<link rel="stylesheet" href="assets/css/site.css">

<!-- Cách 2: style trong tài liệu -->
<style>
  .gia-thue {
    color: #164b70;
  }
</style>

<!-- Cách 3: style attribute của riêng một phần tử -->
<p class="gia-thue" style="color: #164b70">
  Giá thuê: 5.000.000 đồng/tháng
</p>
```

Đây chỉ là minh họa cú pháp, **không phải gợi ý đặt cả ba cách trên cùng một giá trị**. Trong ứng dụng thực tế, chọn một chiến lược nhất quán để tránh xung đột khó hiểu.

**Quy tắc khởi đầu cho người mới:** ưu tiên **CSS ngoài** cho website nhiều trang; dùng **`style` trong `head`** cho bài minh họa đơn tệp; tránh lạm dụng `style="..."` trên mọi phần tử.

## 3. `<link rel="stylesheet">` gắn tệp CSS ngoài vào tài liệu

Một tài liệu HTML điển hình:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Thông tin thuê</title>

    <link rel="stylesheet" href="assets/css/site.css">
  </head>

  <body>
    <main>
      <h1>Phòng P201</h1>
      <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
    </main>
  </body>
</html>
```

Giải thích từng phần:

- `link` là phần tử HTML biểu thị một **liên kết tới tài nguyên có quan hệ với tài liệu**. Nó không phải liên kết để người dùng bấm điều hướng; đó là vai trò của `a href`.
- `rel="stylesheet"` nói rằng tài nguyên liên kết là **stylesheet** cần được áp dụng theo các điều kiện liên quan.
- `href="assets/css/site.css"` là **URL của tệp CSS**. Đường dẫn phải phù hợp với nơi trang được phục vụ.
- Đặt `link` trong `head` giúp trình duyệt biết stylesheet sớm khi phân tích tài liệu.
- `link` là **void element**: không có thẻ đóng `</link>`, không chứa quy tắc CSS bên trong.
- `type="text/css"` thường **không cần ghi**, vì `rel="stylesheet"` đã xác định loại tài nguyên mong đợi. Nếu khai báo kiểu, phải chính xác.
- CSS từ file ngoài và CSS trong `style` đều là **quy tắc CSS áp dụng cho tài liệu**; không nên cho rằng chỉ stylesheet ngoài mới tham gia cascade.

### Tệp CSS ngoài chứa gì?

Trong tệp `assets/css/site.css`, nội dung là CSS thuần:

```css
body {
  margin: 0 auto;
  max-width: 46rem;
  padding: 1rem;
  font: 1rem/1.5 system-ui, sans-serif;
}

h1 {
  color: #173d5c;
}

.gia-thue {
  font-weight: 700;
}
```

**Không** thêm thẻ HTML `<style>`, `<head>` hoặc `<link>` vào chính tệp `.css`. Tệp CSS là tài nguyên được trình duyệt tải và phân tích theo cú pháp CSS.

Để quy tắc `.gia-thue` áp dụng, trong HTML phải có phần tử mang class tương ứng:

```html
<p class="gia-thue">Giá tham khảo: 5.000.000 đồng/tháng.</p>
```

Nếu HTML không có class `gia-thue`, quy tắc vẫn hợp lệ nhưng **không khớp phần tử đó**.

### `rel` và `href` đều cần đúng

Sai:

```html
<!-- Thiếu quan hệ stylesheet: không tự áp dụng như CSS -->
<link href="assets/css/site.css">

<!-- Thiếu URL: không biết tải CSS nào -->
<link rel="stylesheet">

<!-- Dùng a để dẫn tới file CSS: tạo link bấm, không áp CSS -->
<a href="assets/css/site.css">Xem CSS</a>
```

Đúng:

```html
<link rel="stylesheet" href="assets/css/site.css">
```

Một phần tử `a` có thể dẫn tới tài liệu CSS để tải/xem nội dung, nhưng **nó không yêu cầu trình duyệt sử dụng CSS đó để tạo kiểu trang**.

## 4. Đường dẫn `href`: tương đối, từ gốc website và URL đầy đủ

Nhiều trường hợp “CSS không chạy” thực ra là **đường dẫn file sai**.

Giả sử cấu trúc website:

```text
website/
├── index.html
├── phong/
│   └── p201.html
└── assets/
    ├── css/
    │   └── site.css
    └── img/
        └── phong-p201.jpg
```

Trang `index.html` và trang `phong/p201.html` nằm ở **hai thư mục khác nhau**.

### Đường dẫn tương đối với trang hiện tại

Trong `index.html`:

```html
<link rel="stylesheet" href="assets/css/site.css">
```

Nếu `index.html` được phục vụ tại đường dẫn `/index.html`, URL CSS tương ứng là `/assets/css/site.css`.

Trong `phong/p201.html`, để dùng **cùng tệp CSS đó**:

```html
<link rel="stylesheet" href="../assets/css/site.css">
```

`../` đi lên một cấp thư mục tính từ URL tài liệu. Nếu viết `href="assets/css/site.css"` ở trang `/phong/p201.html`, trình duyệt sẽ tìm `/phong/assets/css/site.css` — dễ dẫn tới 404.

### Đường dẫn từ gốc website

Nếu website được triển khai ở **gốc origin** và thư mục assets có đường dẫn công khai tương ứng:

```html
<link rel="stylesheet" href="/assets/css/site.css">
```

Dấu `/` ở đầu chỉ **gốc đường dẫn của origin**, không phải “thư mục gần nhất”. Đây là cách hữu ích khi nhiều trang ở nhiều cấp thư mục dùng chung CSS.

**Cảnh báo khi thử bằng `file://` hoặc triển khai trong thư mục con:** đường dẫn bắt đầu bằng `/` có thể không trỏ tới nơi bạn nghĩ. Trên máy mở tệp cục bộ, nó có thể được hiểu theo gốc hệ thống tệp; trên website triển khai dưới `/hoc-html/`, nó có thể trỏ sai gốc dự án. Hãy căn cứ **URL thật của tài liệu**.

### URL đầy đủ

```html
<link
  rel="stylesheet"
  href="https://static.example.org/css/site.css"
>
```

Đây là URL minh họa, **không bảo đảm tệp có thật**. Với tài nguyên ở máy chủ khác, các yếu tố như HTTPS, quyền truy cập, redirect, chính sách bảo mật nội dung, trạng thái server và khả năng kết nối đều có thể ảnh hưởng việc tải.

### Tệp CSS tham chiếu ảnh/font thì tính từ đâu?

Một quy tắc nằm trong `/assets/css/site.css`:

```css
.anh-nen {
  background-image: url("../img/nen-trang-tri.svg");
}
```

`../img/nen-trang-tri.svg` ở đây được giải quyết **theo URL của chính stylesheet ngoài** (`/assets/css/site.css`), nên thành `/assets/img/nen-trang-tri.svg`.

Ngược lại, nếu cùng quy tắc nằm trong `<style>` của trang HTML, URL tương đối trong CSS thường được giải quyết **theo URL nền của tài liệu HTML**. Do đó, chuyển CSS từ `<style>` sang một tệp khác có thể đòi hỏi sửa đường dẫn `url(...)`.

Một phần tử `<base href="...">` trong `head` cũng có thể thay đổi cách giải quyết **URL tương đối của tài liệu**, bao gồm `href` trên `link`; không tự thêm `base` nếu không có yêu cầu vì nó ảnh hưởng nhiều liên kết, form và tài nguyên khác.

**Nguyên tắc kiểm tra:** xem URL tải thực tế trong DevTools → Network, không đoán chỉ bằng tên tệp.

## 5. `<style>`: CSS viết trực tiếp trong tài liệu

Một khối `style` phổ biến nằm trong `head`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trang minh họa CSS</title>

    <style>
      body {
        max-width: 40rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
      }

      .ghi-chu {
        border-inline-start: 0.25rem solid #225b82;
        padding-inline-start: 0.8rem;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Chi phí thuê phòng</h1>
      <p class="ghi-chu">
        Đây là thông tin minh họa, cần xác nhận trước khi thuê.
      </p>
    </main>
  </body>
</html>
```

Khác với `link`, `style` **có nội dung CSS ở giữa thẻ mở và thẻ đóng**. Không dùng `src` hoặc `href` trên `style` để “đọc file CSS” như sau:

```html
<!-- Sai: style không dùng src để tải stylesheet ngoài -->
<style src="assets/css/site.css"></style>
```

Nếu cần file ngoài, dùng `link rel="stylesheet"`.

### Cú pháp CSS trong `style`

Một quy tắc thông thường:

```css
.gia {
  color: #154b69;
  font-weight: 700;
}
```

Có các phần:

1. **Selector**: `.gia` chọn Element có class `gia`.
2. **Khối khai báo**: phần giữa `{` và `}`.
3. **Property**: `color`, `font-weight`.
4. **Value**: `#154b69`, `700`.
5. Dấu `:` ngăn property và value; dấu `;` tách các khai báo.

Nếu property không được trình duyệt hỗ trợ hoặc khai báo không hợp lệ, quy tắc đó có thể bị bỏ qua theo cơ chế xử lý lỗi của CSS. Các khai báo hợp lệ khác vẫn có cơ hội được áp dụng.

**Đừng cho rằng có `<style>` là toàn bộ CSS đều hợp lệ.** Trình duyệt có thể bỏ qua một property viết sai mà không bật một hộp thoại lỗi.

### CSS trực tiếp không đồng nghĩa luôn tốt hơn CSS ngoài

`style` không cần một request riêng cho chính khối quy tắc trong HTML, nhưng:

- Quy tắc CSS làm tài liệu HTML lớn hơn.
- Nhiều trang sao chép cùng `style` dễ lệch thiết kế.
- Tệp ngoài có thể được trình duyệt cache và dùng lại giữa nhiều trang.
- Chính sách CSP có thể giới hạn inline style.
- Khi nội dung/cấu trúc thay đổi, CSS nằm rải trong HTML khó bảo trì hơn.

Dùng `style` phù hợp với bài thực hành độc lập hoặc trường hợp thật sự có lý do; không phải mặc định cho một website lớn.

## 6. Thuộc tính `style="..."` trên phần tử

`style` cũng là **tên một thuộc tính toàn cục** trên phần tử HTML. Đây là khái niệm khác với phần tử `<style>`.

```html
<p style="color: #154b69; font-weight: 700;">
  Giá thuê tham khảo: 5.000.000 đồng/tháng.
</p>
```

- `style="..."` chứa **các khai báo CSS**, không có selector hoặc cặp ngoặc nhọn bao toàn quy tắc.
- Khai báo chỉ gắn trực tiếp với **Element mang thuộc tính**.
- Thuộc tính này tham gia cascade theo quy tắc riêng; trong các quy tắc tác giả bình thường, nó thường ưu tiên hơn một selector trong stylesheet.
- Nhưng không thể nói “inline style luôn thắng tất cả”: các lớp ưu tiên, `!important` và cơ chế cascade khác có thể ảnh hưởng kết quả.
- Rải `style="..."` trên hàng trăm phần tử làm thay đổi thiết kế khó đồng bộ.
- Chính sách CSP có thể hạn chế inline style attribute, khác với stylesheet ngoài.

Ví dụ nên ưu tiên class:

```html
<p class="gia-thue">Giá thuê tham khảo: 5.000.000 đồng/tháng.</p>
```

```css
.gia-thue {
  font-weight: 700;
  color: #154b69;
}
```

Khi đổi màu thương hiệu, bạn chỉ sửa quy tắc CSS dùng chung. Nội dung HTML vẫn chủ yếu diễn đạt **nghĩa của dữ liệu**.

### Điều gì là “inline” trong tài liệu kỹ thuật?

Một số người gọi cả `<style>` trong HTML và `style="..."` là “inline CSS”. Để tránh nhầm khi học, nên nói rõ:

- **Internal/embedded stylesheet**: quy tắc trong **`<style>`**.
- **Style attribute**: khai báo gắn trên **một Element**.
- **External stylesheet**: quy tắc trong **tệp CSS** được nối bằng `link`.

Khi debug, sự phân biệt này quan trọng vì độ ưu tiên và nguồn quy tắc không giống nhau.

## 7. CSS chọn Element trong DOM bằng selector

CSS được gắn với **tài liệu**, sau đó quy tắc áp dụng tới những Element khớp điều kiện chọn.

Ví dụ HTML:

```html
<main>
  <h1>Thông tin phòng</h1>
  <article class="the-phong" id="phong-p201">
    <h2>Phòng P201</h2>
    <p class="gia-thue">5.000.000 đồng/tháng</p>
  </article>
</main>
```

CSS:

```css
/* Chọn theo tên phần tử */
h2 {
  margin-block-end: 0.5rem;
}

/* Chọn theo class */
.gia-thue {
  font-weight: 700;
}

/* Chọn theo id */
#phong-p201 {
  border: 1px solid #94a5b0;
}

/* Chọn phần tử p là hậu duệ của article.the-phong */
article.the-phong p {
  line-height: 1.6;
}

/* Chọn trực tiếp p là con của article */
article.the-phong > p {
  margin-block: 0.5rem;
}
```

**Lưu ý:**

- `.gia-thue` và `#phong-p201` là **selector**, không phải cách khai báo `class` hoặc `id` trong HTML.
- `id` nên duy nhất trong tài liệu khi dùng để định danh phần tử và nối quan hệ như `label for`, fragment URL.
- `article.the-phong p` chọn các `p` là **hậu duệ** của một article mang class đó.
- `article.the-phong > p` chỉ chọn `p` **con trực tiếp**.
- CSS selector chủ yếu xét **Element** và quan hệ cấu trúc; Text node không phải phần tử để có thể gắn class cho riêng từng từ trong cùng đoạn văn.

### Đọc DOM để hiểu vì sao quy tắc không khớp

Nếu CSS viết:

```css
article > .gia-thue {
  color: #174e70;
}
```

nhưng HTML lại là:

```html
<article>
  <div>
    <p class="gia-thue">5.000.000 đồng/tháng</p>
  </div>
</article>
```

Quy tắc **không khớp `p`**, vì `p` không phải con trực tiếp của `article`. Trong trường hợp cần chọn bất kỳ hậu duệ, dùng `article .gia-thue`; hoặc sửa cấu trúc HTML nếu yêu cầu ngữ nghĩa cho phép.

Khi CSS “không có tác dụng”, nên kiểm tra **đường dẫn CSS, selector và cascade**, thay vì thêm hàng loạt `!important`.

## 8. Khi có nhiều nơi khai báo CSS: cascade quyết định kết quả

Một trang có thể nạp CSS ngoài rồi bổ sung CSS trong `style`:

```html
<head>
  <link rel="stylesheet" href="assets/css/site.css">

  <style>
    .gia-thue {
      color: #195d85;
    }
  </style>
</head>
```

Giả sử tệp ngoài có:

```css
.gia-thue {
  color: #8b2232;
}
```

Trong tình huống hai khai báo `color` cùng nguồn ưu tiên, không có phân lớp đặc biệt, không dùng `!important` và có specificity bằng nhau, khai báo xuất hiện **sau** trong thứ tự áp dụng sẽ thắng. Ở đây `style` đặt sau stylesheet ngoài nên `color` từ `style` có thể được dùng.

Nhưng **đừng suy ra “CSS viết sau luôn thắng”**. Cascade xét nhiều yếu tố, trong đó có:

1. Quy tắc có khớp phần tử và điều kiện media/support không?
2. Nguồn style và tầm quan trọng (`origin`, `!important`, animation/transition khi có).
3. **Cascade layer** nếu ứng dụng dùng `@layer`.
4. **Specificity** của selector, cùng những tiêu chí cascade liên quan.
5. **Thứ tự xuất hiện** khi các yếu tố ưu tiên cao hơn không phân biệt được.

Đây là phần nhập môn nên chỉ dùng những tình huống đơn giản để dự đoán kết quả; cần xem **Computed styles** trong DevTools khi có nhiều quy tắc phức tạp.

### Ví dụ specificity: ID và class

```html
<p id="gia-p201" class="gia-thue">5.000.000 đồng/tháng</p>
```

```css
#gia-p201 {
  color: #145372;
}

.gia-thue {
  color: #b02e31;
}
```

Trong điều kiện cùng nguồn/layer và khai báo bình thường, selector ID `#gia-p201` có specificity cao hơn selector class `.gia-thue`. Vì vậy, không thể kết luận màu đỏ thắng chỉ vì rule `.gia-thue` viết sau.

### Ví dụ thuộc tính `style`

```html
<p class="gia-thue" style="color: #265d36">
  5.000.000 đồng/tháng
</p>
```

Khai báo `color` trong thuộc tính `style` thường thắng **quy tắc CSS tác giả bình thường** nhắm cùng phần tử, nhưng đây không phải lý do để dùng style attribute khắp nơi. Nếu gặp một giá trị bất ngờ, kiểm tra `!important`, cascade layer và những nguồn khác; không giải quyết bằng cách tiếp tục tăng specificity vô hạn.

### Thừa kế cũng ảnh hưởng kết quả

```css
body {
  color: #202020;
  font-family: system-ui, sans-serif;
}

section {
  border: 1px solid #888;
}
```

Các phần tử con có thể **thừa kế** một số giá trị như `color` và `font-family` nếu không có quy tắc áp dụng trực tiếp khác. Nhưng không phải mọi property đều thừa kế: `border` của section không tự trở thành border của từng `p` con.

**Tóm lại:** việc gắn CSS chỉ khiến các quy tắc có cơ hội tham gia cascade. Đừng dự đoán kết quả cuối chỉ bằng vị trí của một dòng `link`.

## 9. `media`: cùng tài liệu, cách trình bày theo điều kiện khác nhau

Phần tử `link` có thể giới hạn stylesheet theo điều kiện media:

```html
<link rel="stylesheet" href="assets/css/site.css">
<link rel="stylesheet" href="assets/css/print.css" media="print">
```

- `site.css` áp dụng theo cách thông thường cho các môi trường phù hợp nếu file tải thành công.
- `print.css` dành cho **chế độ in/print media**, không phải CSS ưu tiên trên màn hình chỉ vì được đặt sau.
- Media query không tự thay đổi ngữ nghĩa HTML.
- Một stylesheet có `media` không khớp tại một thời điểm có thể được trình duyệt tải bằng chiến lược riêng; không nên coi `media="print"` là cam kết file sẽ không hề được tải khi xem trên màn hình.

Ví dụ tệp `print.css`:

```css
@media print {
  body {
    color: #000;
    background: #fff;
  }

  .skip-link,
  .dieu-huong-chinh {
    display: none;
  }

  a {
    text-decoration: underline;
  }
}
```

Nếu file `print.css` đã được nạp riêng bằng `media="print"` thì bọc thêm `@media print` thường không cần thiết; ví dụ trên minh họa **một lựa chọn khác** là chứa quy tắc print trong một stylesheet dùng chung.

Điều gì **không** nên làm khi in?

- Không ẩn bảng giá, tiền cọc hoặc điều khoản quan trọng chỉ để bản in “gọn hơn”.
- Không chỉ dựa vào ảnh nền để in chữ cần thiết.
- Không che mất URL hoặc ngữ cảnh của tài liệu nếu người dùng cần lưu bản in làm tham khảo.

### `@media` trong CSS để thích nghi màn hình nhỏ

```css
.danh-sach-phong {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 42rem) {
  .danh-sach-phong {
    grid-template-columns: 1fr;
  }
}
```

CSS thay cách xếp các thẻ phòng từ hai cột xuống một cột. **DOM vẫn chứa cùng các phần tử `article` theo thứ tự HTML**, hữu ích khi CSS lỗi hoặc người dùng đọc theo cấu trúc.

### Media không thay thế viewport meta

Một tài liệu responsive thường có:

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Nó giúp trình duyệt di động sử dụng kích thước vùng nhìn phù hợp thay vì giả lập một bố cục desktop thu nhỏ. CSS vẫn cần thiết kế bố cục linh hoạt; chỉ thêm viewport không tự làm mọi bảng và hình ảnh co giãn hợp lý.

### `<style media="print">` cũng có thể dùng

```html
<style media="print">
  body {
    font-size: 11pt;
  }
</style>
```

Đây là một cách định phạm vi theo media cho **khối CSS trong HTML**. Trong dự án thật, giữ quy tắc print ở một nơi dễ quản lý, tránh trùng lặp bất ngờ với stylesheet ngoài.

## 10. Tài nguyên CSS được tải và áp dụng thế nào?

Luồng giản lược:

```text
Trình duyệt nhận HTML
        │
        ▼
Phân tích head
        │
        ├── <link rel="stylesheet" href="...">
        │          │
        │          ▼
        │     Yêu cầu HTTP/file
        │          │
        │     ┌────┴────┐
        │     ▼         ▼
        │  Tải được   Lỗi / bị chặn
        │     │         │
        │     ▼         └─ Không áp dụng được quy tắc từ file đó
        │  Parse CSS
        │     │
        └── <style> parse CSS trong tài liệu
                    │
                    ▼
        Quy tắc CSS + DOM
                    │
                    ▼
           Cascade, computed values
                    │
                    ▼
             Layout và paint
```

Đây là một mô hình khái quát, không phải biểu đồ lịch chính xác cho mọi trình duyệt. Trình duyệt có thể tải trước, cache, phân tích song song hoặc trì hoãn xử lý dựa trên điều kiện media và độ ưu tiên tài nguyên.

### CSS có thể chặn hiển thị

Stylesheet ngoài ở `head` với điều kiện phù hợp thường **có thể làm trì hoãn lần vẽ đầu tiên** cho tới khi CSS sẵn sàng, để tránh trang hiện trước với một kiểu rồi đột ngột đổi sang kiểu khác.

Điều này thường được gọi là **render-blocking CSS**. Tuy nhiên:

- Nó **không có nghĩa toàn bộ quá trình phân tích HTML luôn dừng hẳn** chỉ vì file CSS đang tải.
- Các script theo thứ tự nhất định có thể phải chờ stylesheet đã gặp trước đó vì script có thể truy vấn kiểu đã tính. Quan hệ tải CSS, script và `DOMContentLoaded` có nhiều chi tiết; đừng suy diễn chỉ từ một thẻ `link`.
- Một file CSS lớn, từ máy chủ chậm hoặc qua nhiều `@import` có thể kéo dài thời gian trang hiển thị.
- Một stylesheet `media` không khớp màn hình có thể không mang cùng ảnh hưởng chặn hiển thị như stylesheet áp dụng ngay.
- Các bộ nhớ đệm và chiến lược của trình duyệt ảnh hưởng thực tế; hãy đo bằng DevTools thay vì tin mọi trường hợp có thời gian cố định.

**Không loại bỏ CSS quan trọng một cách tùy tiện chỉ để “tăng tốc” nếu điều đó làm giao diện khó đọc hoặc gây chuyển bố cục lớn.** Tối ưu tải CSS cần cân bằng giữa trải nghiệm, khả năng tiếp cận và tốc độ.

### `@import` và `link` khác nhau ở đâu?

Một tệp CSS có thể nhập stylesheet khác:

```css
@import url("base.css");

body {
  font-family: system-ui, sans-serif;
}
```

`@import` là cơ chế của CSS, không phải thẻ HTML. Nó có những quy tắc vị trí và xử lý tải riêng; lồng nhiều cấp có thể làm đường tải tài nguyên dài hơn.

Với một số file dùng chung và được biết trước, `link rel="stylesheet"` trong `head` thường rõ ràng hơn khi muốn trình duyệt phát hiện sớm tài nguyên. Không nên mặc định sử dụng `@import` cho mọi tệp mà không xem xét ảnh hưởng tải.

### `rel="preload"` không phải `rel="stylesheet"`

```html
<!-- Chỉ yêu cầu chuẩn bị/tải trước: không tự áp dụng CSS -->
<link rel="preload" href="assets/css/site.css" as="style">
```

Đây **không phải** cách thay trực tiếp cho:

```html
<link rel="stylesheet" href="assets/css/site.css">
```

`preload` là gợi ý tải tài nguyên, không tự biến tài nguyên thành stylesheet đang áp dụng. Nếu dùng preload, cần có cơ chế thực sự áp stylesheet và đo hiệu quả, không nên chèn chỉ vì nghĩ nó “làm CSS chạy nhanh hơn”.

## 11. CSS được áp dụng cho DOM, không tự biến HTML thành phần tử khác

Ví dụ:

```html
<div class="nut-gia">
  Xem điều khoản
</div>
```

```css
.nut-gia {
  display: inline-block;
  padding: 0.6rem 1rem;
  border: 1px solid #155d83;
  cursor: pointer;
}
```

Phần tử nhìn giống nút, nhưng **vẫn là `div`**, không tự có hành vi bàn phím, vai trò button và thao tác điều hướng.

Nếu mục đích là **đi tới tài liệu**:

```html
<a class="nut-hanh-dong" href="/dieu-khoan">
  Đọc điều khoản thuê
</a>
```

Nếu mục đích là **gửi biểu mẫu**:

```html
<button class="nut-hanh-dong" type="submit">
  Gửi yêu cầu xem phòng
</button>
```

CSS có thể chia sẻ một class cho cả hai loại trình bày. **Ngữ nghĩa và hành vi** vẫn đến từ phần tử HTML đúng mục đích.

### Nội dung tạo bởi CSS không thay thế văn bản thiết yếu

```css
/* Không nên dùng làm nguồn duy nhất của tiền cọc */
.the-phong::after {
  content: "Tiền cọc: 5.000.000 đồng";
}
```

`::after` là nội dung được tạo để trình bày, không thay thế dữ liệu thực trong HTML; cách công nghệ hỗ trợ xử lý nội dung CSS generated có thể khác nhau. Khi CSS bị chặn, thông tin này mất.

Tốt hơn:

```html
<p>Tiền cọc tham khảo: 5.000.000 đồng.</p>
```

Đồng thời, CSS chỉ cung cấp trang trí hoặc ký hiệu thứ cấp.

### CSS background không có `alt`

```css
.anh-dau-trang {
  background-image: url("../img/phong-p201.jpg");
}
```

Ảnh nền không có thuộc tính `alt` như `img`. Nếu ảnh truyền đạt ý nghĩa nội dung, hãy dùng `img alt` với văn bản tương đương phù hợp. Ảnh nền nên dành cho trang trí, không phải bảng giá hay sơ đồ bắt buộc duy nhất.

## 12. Khả năng tiếp cận khi gắn CSS

Một stylesheet tốt không chỉ “đẹp” mà còn duy trì khả năng đọc và thao tác.

### Không ẩn dấu focus của bàn phím

```css
:focus-visible {
  outline: 3px solid #145f8b;
  outline-offset: 3px;
}
```

Dấu focus giúp người dùng bàn phím biết điều khiển nào đang được chọn. Nếu viết `outline: none` cho mọi `a`, `button` hoặc `input` mà không có dấu thay thế đủ rõ, người dùng có thể mất định hướng.

`:focus-visible` là một cơ chế hữu ích, nhưng vẫn cần thử thực tế ở những môi trường trình duyệt mục tiêu. Không nên phụ thuộc chỉ vào thay đổi màu rất nhẹ để báo focus.

### Không chỉ dùng màu biểu thị trạng thái

Sai:

```html
<p class="xanh">Phòng P201</p>
```

```css
.xanh {
  color: green;
}
```

Nếu màu xanh có nghĩa là “còn lịch”, thông tin đó **không có trong văn bản**. Người dùng không phân biệt màu, in đen trắng hoặc dùng CSS khác có thể không hiểu.

Tốt hơn:

```html
<p>
  Phòng P201 —
  <strong>Chưa xác nhận lịch xem còn trống</strong>.
</p>
```

Nếu hệ thống nhận được dữ liệu lịch thật, cập nhật **văn bản trạng thái** theo thông tin đã xác minh. CSS màu có thể bổ sung, không phải nguồn duy nhất.

### CSS ẩn nội dung: cần cân nhắc

```css
.chi-tiet-phu {
  display: none;
}
```

`display: none` thường làm vùng nội dung không hiển thị và không có mặt trong cây tiếp cận thông thường. Vì vậy, đừng để **giá, cọc, phí, điều kiện hủy, nhãn nhập** chỉ nằm trong vùng bị ẩn bằng CSS rồi cần hover hoặc JavaScript mới mở.

Nếu một đoạn chỉ là **giải thích bổ sung**, HTML có sẵn `details`/`summary`:

```html
<details>
  <summary>Mẹo kiểm tra điện, nước</summary>
  <p>Hỏi đơn giá, cách đọc công tơ và chu kỳ thanh toán.</p>
</details>
```

Nó có tương tác khai báo theo hỗ trợ trình duyệt, không cần viết một rule CSS `:hover` mới xem được nội dung.

### Không ẩn skip link bằng `display: none`

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<header>
  <nav aria-label="Chính">
    <a href="/tim-phong">Tìm phòng</a>
  </nav>
</header>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Danh sách phòng</h1>
</main>
```

```css
.skip-link {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  transform: translateY(-200%);
  padding: 0.6rem 1rem;
  background: white;
  color: black;
}

.skip-link:focus {
  transform: translateY(0);
  z-index: 10;
}
```

Khi CSS tải, skip link thường chỉ hiện khi nhận focus; khi CSS không tải, nó vẫn là **liên kết thật ở đầu trang**. `href` và đích `id` không cần JavaScript.

Nếu thiết kế hỗ trợ nội dung dính `position: sticky`, cần thử skip link có cuộn đến chỗ dễ nhìn hay không; đừng để header cố định che mất tiêu đề mà người dùng muốn tới.

### Chữ, tương phản và phóng to

- Ưu tiên font dễ đọc, chiều cao dòng hợp lý, khoảng cách thích hợp.
- Dùng giá trị tương đối như `rem` khi có ích, không khóa giao diện vào một kích thước font cố định quá nhỏ.
- Kiểm tra tương phản của chữ và nền trong các trạng thái normal, hover, focus, error.
- Thử zoom và chữ lớn trên màn hình nhỏ, tránh cắt một hàng dữ liệu không có đường cuộn.
- Kiểm tra chế độ tương phản cao và các ưu tiên hệ điều hành nếu sản phẩm hỗ trợ.
- Nếu có animation, xem xét tùy chọn giảm chuyển động, ví dụ `@media (prefers-reduced-motion: reduce)`; không cần animation để người dùng nhận thông báo quan trọng.

Ví dụ giảm chuyển động cho hiệu ứng phụ:

```css
.the-phong {
  transition: box-shadow 150ms ease;
}

@media (prefers-reduced-motion: reduce) {
  .the-phong {
    transition: none;
  }
}
```

Đừng ẩn focus hoặc nội dung thiết yếu trong suốt thời gian animation.

## 13. Nếu CSS không tải, điều gì vẫn nên hoạt động?

Một website HTML-first phải có ý nghĩa dù stylesheet ngoài trả 404, bị proxy chặn, lỗi máy chủ hoặc người dùng tắt CSS.

```text
HTML đã tải
  │
  ├── h1/h2, p, table, label, a, form vẫn có cấu trúc
  │
  ├── <link rel=stylesheet> tải thành công
  │       └── Trang có màu sắc, bố cục và khoảng cách
  │
  └── <link rel=stylesheet> lỗi
          └── Trang vẫn còn tiêu đề, nội dung, liên kết,
              bảng, biểu mẫu theo cách hiển thị mặc định
```

Cách thiết kế bền vững:

1. Đưa **văn bản quyết định** vào HTML, không vẽ trong ảnh nền hoặc pseudo-element CSS.
2. Dùng `h1`–`h6`, `main`, `nav`, `table`/`th` và `label` đúng mục đích trước khi tạo bố cục.
3. Giữ `href` thật cho link và `action`/`method` thật cho form; CSS không được biến điều khiển giả thành chức năng chính.
4. Sắp thứ tự HTML theo cách đọc hợp lý, không phụ thuộc CSS `order` để làm nội dung “đúng”.
5. Không chặn mọi nội dung ban đầu bằng `display: none` rồi hy vọng stylesheet khác hoặc script sẽ sửa sau.
6. Nếu cần ẩn phần tử đang không dùng, phải có **cơ chế mở/đóng đáng tin cậy** và đảm bảo nội dung bắt buộc không bị khóa.

### CSS tải chậm không tự đồng nghĩa tài liệu đã lỗi

Một số trang chưa vẽ trong lúc stylesheet quan trọng đang tải. Điều này có thể làm người dùng đợi dù HTML đã tới trình duyệt. Cần đo **thời gian hiển thị thực tế**, kích thước CSS, sự phụ thuộc mạng và trải nghiệm trên mạng chậm.

Không có một “giá trị thời gian tốt” cố định cho mọi ứng dụng; quan trọng là tối ưu tài nguyên mà không đánh đổi khả năng đọc và thao tác.

### Lỗi CSS khác lỗi JavaScript

Trình duyệt có thể áp dụng CSS mà **không cần JavaScript**. Ngược lại, nếu JavaScript lỗi, CSS vẫn có thể trình bày nội dung HTML cơ bản. Đừng viết một giao diện chỉ tạo `h1`, giá hoặc nút liên hệ bằng JavaScript nếu những thông tin này cần sẵn ngay từ đầu.

## 14. Các nguyên nhân phổ biến khiến stylesheet không được áp dụng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| HTML hiện nhưng không có kiểu | `href` sai hoặc tệp không tồn tại. | Network: URL, status 404/403, đường dẫn thực. |
| Tệp được tải nhưng rule không khớp | Selector sai class, ID hoặc quan hệ cha–con. | Elements → Styles, xem rule có khớp không. |
| Rule có xuất hiện nhưng bị gạch ngang | Một khai báo khác thắng cascade. | Styles/Computed, xem specificity và nguồn. |
| Chỉ lỗi ở trang trong thư mục con | Đường dẫn tương đối tính theo trang khác. | So URL trang và URL CSS được yêu cầu. |
| CSS ngoài không được dùng | `rel` thiếu/sai, `href` sai hoặc MIME bất hợp lệ. | Kiểm tra HTML và Response Headers/Console. |
| CSS trong `style` không tác dụng | Cú pháp CSS sai, selector không khớp hoặc CSP chặn. | Console và Styles; kiểm tra chính sách. |
| CSS chỉ áp dụng khi in | `media="print"` hoặc rule `@media print`. | Kiểm tra điều kiện media, Print Preview. |
| Màu mong đợi không xuất hiện | ID/class/inline style/`!important` khác thắng. | Computed → quy tắc áp dụng cho property. |
| Ảnh nền không hiện nhưng CSS khác vẫn chạy | `url(...)` tính theo vị trí CSS, tệp ảnh lỗi. | Network tab lọc Img, xem URL cuối. |
| Trang đổi bố cục muộn | CSS/asset tải muộn hoặc chiến lược hiển thị. | Network, Performance, kiểm tra tài nguyên chặn vẽ. |
| Chỉ bị lỗi trên vài môi trường | Property CSS chưa hỗ trợ hoặc media query không khớp. | Kiểm tra hỗ trợ trình duyệt và rule thực được áp dụng. |
| CSS bị từ chối bởi CSP | Chính sách hạn chế nguồn stylesheet hoặc inline style. | Console: thông báo CSP; cấu hình hệ thống. |

### MIME type và HTTP response

Máy chủ thường cần phục vụ tệp CSS với kiểu nội dung `text/css`. Nếu URL trả một trang HTML lỗi đăng nhập/404 thay vì CSS, trình duyệt có thể từ chối áp dụng stylesheet (đặc biệt dưới các chế độ kiểm tra MIME nghiêm ngặt).

Ví dụ lỗi cấu hình:

```text
Request:  GET /assets/css/site.css
Response: 200 OK
Content-Type: text/html

<body>Trang đăng nhập...</body>
```

Dù status 200, đây **không phải nội dung CSS đúng**. Đừng chỉ nhìn status; kiểm tra cả `Content-Type`, response body và log/Console.

### Chính sách CSP

Chính sách bảo mật nội dung (*Content Security Policy*, CSP) có thể giới hạn những nguồn CSS nào được phép tải và loại inline style nào được phép sử dụng. Một hệ thống có chính sách chặt có thể chặn `<style>` hoặc `style="..."` nếu không có quyền phù hợp; file ngoài cũng có thể bị chặn nếu URL không thuộc nguồn được cho phép.

Không “sửa” lỗi bằng cách vô hiệu hóa toàn bộ CSP trong sản phẩm. Cần phối hợp cấu hình bảo mật đúng và cách tổ chức stylesheet phù hợp. Ở cấp độ nhập môn, hãy nhớ: **CSS hợp lệ về cú pháp vẫn có thể bị trình duyệt chặn vì chính sách**.

### Đừng nhầm lỗi tài nguyên với quyền đọc CSSOM

Tệp CSS từ một origin khác có thể **được áp dụng** nhưng việc JavaScript đọc một số thông tin chi tiết như `cssRules` của stylesheet đó bị giới hạn theo quy tắc bảo mật cùng origin/CORS. Không kết luận stylesheet không hoạt động chỉ vì một script không đọc được danh sách rule.

## 15. Mẫu nhiều tệp: HTML và stylesheet ngoài tách biệt

Đây là ví dụ thực hành chính để hiểu `link rel="stylesheet"`. Người học tự tạo hai tệp theo cấu trúc sau:

```text
du-an-mau/
├── index.html
└── assets/
    └── css/
        └── site.css
```

Hai khối mã sau tương ứng với hai tệp; chúng là **mã minh họa trong tài liệu**, không phải các tệp đã được tạo tự động.

### Nội dung `index.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Chi phí và đăng ký xem phòng</title>

    <link rel="stylesheet" href="assets/css/site.css">
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header class="dau-trang">
      <p class="ten-website">Ứng dụng tìm phòng — ví dụ học HTML</p>
      <nav aria-label="Chính">
        <ul class="danh-sach-link">
          <li><a href="/tim-phong">Tìm phòng</a></li>
          <li><a href="/huong-dan">Hướng dẫn thuê</a></li>
          <li><a href="/dieu-khoan">Điều khoản</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Phòng P201 — Thông tin thuê phòng</h1>

      <p class="luu-y">
        Các mức phí dưới đây chỉ dùng cho bài học,
        không phải giá hoặc điều kiện thuê có hiệu lực.
      </p>

      <section class="the-noi-dung" aria-labelledby="tieu-de-chi-phi">
        <h2 id="tieu-de-chi-phi">Chi phí cần biết</h2>

        <dl class="bang-chi-phi">
          <dt>Tiền thuê</dt>
          <dd>5.000.000 đồng/tháng</dd>

          <dt>Tiền cọc</dt>
          <dd>5.000.000 đồng</dd>

          <dt>Điện và nước</dt>
          <dd>Tính riêng; cần xác nhận đơn giá</dd>
        </dl>

        <p>
          Hãy xem
          <a href="/dieu-khoan">
            điều khoản hoàn cọc và chi phí phát sinh
          </a>
          trước khi quyết định thuê.
        </p>
      </section>

      <section class="the-noi-dung" aria-labelledby="tieu-de-meo">
        <h2 id="tieu-de-meo">Lưu ý bổ sung</h2>
        <details>
          <summary>Mẹo khi đến xem phòng</summary>
          <p>
            Hỏi rõ cách tính điện, nước; kiểm tra khóa cửa
            và tình trạng thiết bị khi được phép.
          </p>
        </details>
      </section>

      <section class="the-noi-dung" aria-labelledby="tieu-de-lien-he">
        <h2 id="tieu-de-lien-he">Đăng ký xem phòng</h2>

        <p>
          Gửi yêu cầu chưa đồng nghĩa lịch đã được xác nhận.
          Website thật cần kiểm tra lịch trước khi chấp nhận.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <div class="truong">
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </div>

          <div class="truong">
            <label for="email">Email (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </div>

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>

    <footer class="chan-trang">
      <p>Ví dụ dành cho bài học liên kết CSS với HTML.</p>
    </footer>
  </body>
</html>
```

### Nội dung `assets/css/site.css`

```css
/* Quy tắc toàn trang */
*,
*::before,
*::after {
  box-sizing: border-box;
}

body {
  max-width: 56rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.55 system-ui, Arial, sans-serif;
  color: #202b33;
  background: #fff;
}

a {
  color: #155c85;
}

a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid #135c89;
  outline-offset: 3px;
}

/* Điều hướng và skip link */
.skip-link {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  transform: translateY(-200%);
  padding: 0.65rem 1rem;
  color: #111;
  background: #fff;
  border: 2px solid currentColor;
}

.skip-link:focus {
  transform: translateY(0);
  z-index: 10;
}

.dau-trang,
.chan-trang {
  border-block: 1px solid #bac5cb;
  padding-block: 1rem;
}

.ten-website {
  font-weight: 700;
}

.danh-sach-link {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.25rem;
  padding-inline-start: 1.5rem;
}

/* Khối nội dung */
.the-noi-dung {
  margin-block: 1.5rem;
  padding: 1rem;
  border: 1px solid #96a6ae;
  border-radius: 0.5rem;
}

.luu-y {
  border-inline-start: 0.25rem solid #2a6785;
  padding-inline-start: 0.8rem;
}

.bang-chi-phi {
  display: grid;
  grid-template-columns: minmax(8rem, 1fr) 2fr;
  gap: 0.5rem 1rem;
}

.bang-chi-phi dt {
  font-weight: 700;
}

.bang-chi-phi dd {
  margin: 0;
}

/* Form */
.truong {
  margin-block: 1rem;
}

.truong label,
.truong input {
  display: block;
}

input,
button {
  font: inherit;
  max-width: 100%;
}

input {
  padding: 0.5rem;
}

button {
  padding: 0.65rem 1rem;
  cursor: pointer;
}

/* Màn hình hẹp */
@media (max-width: 40rem) {
  .bang-chi-phi {
    display: block;
  }

  .bang-chi-phi dt {
    margin-block-start: 0.75rem;
  }
}

/* Bản in: giữ giá, cọc, điều kiện và form có nghĩa */
@media print {
  .skip-link,
  .dau-trang nav,
  button {
    display: none;
  }

  body {
    max-width: none;
    color: #000;
  }
}
```

### Đọc quan hệ giữa hai tệp

Tệp HTML có:

```html
<link rel="stylesheet" href="assets/css/site.css">
```

Trình duyệt tìm tệp CSS tại đường dẫn tương ứng. Tệp CSS có các selector:

- `body` → toàn bộ vùng thân trang.
- `.dau-trang` → `header class="dau-trang"`.
- `.the-noi-dung` → các `section` mang class đó.
- `.truong label` → nhãn bên trong nhóm trường.
- `.skip-link:focus` → liên kết bỏ qua điều hướng khi nhận focus.
- `@media (max-width: 40rem)` → quy tắc khi điều kiện chiều rộng khớp.

**Mã CSS không thay đổi tên các phần tử HTML**: `section` vẫn là section; `input` vẫn là input; các URL `href`/`action` vẫn là URL thật.

### Khi stylesheet bị chặn hoặc sai đường dẫn

Thử đổi tạm `href` thành một đường dẫn không tồn tại trong **bản thực hành**:

```html
<link rel="stylesheet" href="assets/css/khong-ton-tai.css">
```

Trang có thể mất bố cục grid, viền khối, màu và skip link chuyển từ chỉ hiện khi focus sang hiện trực tiếp. Tuy nhiên:

- Tiêu đề `h1`, `h2` vẫn có trong HTML.
- Giá, cọc và chi phí khác vẫn đọc được.
- Link điều khoản vẫn là `a href`.
- Form có `label`, `input`, `required` và `button type="submit"`.
- `details`/`summary` có tương tác HTML gốc trên trình duyệt hỗ trợ.

**Đây là mục tiêu quan trọng:** CSS làm việc hiển thị dễ hơn, không được là điều kiện duy nhất để tác vụ còn tồn tại.

### Những giới hạn của ví dụ

- Các URL `/tim-phong`, `/huong-dan`, `/dieu-khoan` và `/yeu-cau-xem-phong` là **đường dẫn minh họa**. Để hoạt động thật, website phải triển khai trang và endpoint.
- Với POST, máy chủ phải xác thực/kiểm tra đầu vào, chống gửi trùng khi cần và áp dụng bảo vệ CSRF phù hợp với cơ chế xác thực. Mẫu HTML không xác nhận đăng ký đã thành công.
- Ví dụ dùng CSS Grid cho `dl`; nội dung `dt`/`dd` vẫn có ngữ nghĩa khi CSS không tải. Phải thử trên thiết bị và trình đọc màn hình mục tiêu nếu dùng bố cục phức tạp hơn.
- Bộ màu, kích thước và khoảng cách chỉ minh họa. Sản phẩm cần kiểm tra tương phản, zoom, văn bản dài và hướng chữ.
- Các mức giá/cọc là giả định học tập; không được hiểu như mức thuê thực tế.

## 16. Mẫu đơn tệp: dùng `<style>` khi không có CSS ngoài

Khi chỉ muốn gửi cho người học **một tệp HTML có thể tự mở**, `style` trong `head` là cách nhanh để minh họa.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ví dụ CSS trong style</title>

    <style>
      body {
        max-width: 40rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.5 system-ui, sans-serif;
      }

      .the-phong {
        padding: 1rem;
        border: 1px solid #8e9da6;
        border-radius: 0.5rem;
      }

      .gia-thue {
        font-weight: 700;
        color: #185276;
      }

      :focus-visible {
        outline: 3px solid #185276;
        outline-offset: 3px;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Phòng P202</h1>
      <article class="the-phong">
        <h2>Thông tin tham khảo</h2>
        <p class="gia-thue">
          Giá thuê: 6.000.000 đồng/tháng
        </p>
        <p>
          Điện, nước tính riêng; cần xác nhận trước khi ký.
        </p>
        <p>
          <a href="/dieu-khoan">
            Đọc điều khoản thuê đầy đủ
          </a>
        </p>
      </article>
    </main>
  </body>
</html>
```

Tệp HTML này chứa cả nội dung và CSS, **không cần tải file `site.css` riêng**. Nếu trình duyệt không áp dụng CSS do thiết lập hoặc lỗi cú pháp, nội dung vẫn là văn bản HTML có cấu trúc.

Khi muốn chuyển sang CSS ngoài, sao chép **chỉ quy tắc bên trong `<style>`** sang file `.css`, thay khối `<style>` bằng `<link rel="stylesheet" href="...">` và kiểm tra lại đường dẫn `url(...)` nếu có.

Đừng chuyển cả thẻ `<style>` vào tệp `.css`.

## 17. Kết hợp CSS ngoài và CSS trong trang có mục đích

Việc kết hợp là hợp lệ khi bạn có quy tắc nền dùng chung và một số quy tắc riêng của trang.

```html
<head>
  <link rel="stylesheet" href="/assets/css/base.css">

  <style>
    /* Chỉ dùng cho một khối giới thiệu trong trang này */
    .gioi-thieu-phong {
      border-inline-start: 0.25rem solid #1d6589;
      padding-inline-start: 1rem;
    }
  </style>
</head>
```

Một số cân nhắc:

- File ngoài chứa **quy tắc lặp lại trên nhiều trang**: font, tiêu chuẩn màu, form, navigation.
- Khối `style` chứa **quy tắc thực sự riêng** cho một trang hoặc trường hợp đặc biệt.
- Đặt quy tắc trong vị trí nhất quán để dự đoán cascade.
- Tránh lặp lại cùng selector và property ở nhiều file mà không hiểu quy tắc nào thắng.
- Nếu sản phẩm có CSP chặn inline style, chuyển quy tắc riêng sang file ngoài hoặc dùng cách được chính sách cho phép.

Việc kết hợp **không tự là tối ưu hiệu năng**. Một file chung bị tải chậm hoặc quy tắc lặp quá nhiều vẫn cần đo. Khi ứng dụng lớn, có thể cần một chiến lược CSS có cấu trúc hơn, nhưng bài này tập trung vào hai điểm gắn cơ bản `link` và `style`.

## 18. Kiểm thử với DevTools: xác minh CSS đã được gắn và áp dụng

Thực hiện trên trang mẫu ở mục 15 hoặc 16.

### A. Kiểm tra trong tab Elements

1. Mở trang bằng trình duyệt.
2. Chọn phần tử `p` hoặc `section` muốn kiểm tra.
3. Trong **Elements → Styles**, xem những quy tắc CSS khớp, file nguồn và dòng của chúng.
4. Tìm quy tắc có bị gạch ngang vì thua cascade không.
5. Trong **Computed**, xem giá trị cuối cùng của `color`, `font-family`, `margin` hay `display`.
6. Đổi tạm một khai báo trong DevTools để hiểu tác động. Đây là chỉnh **trạng thái trình duyệt hiện tại**, không tự lưu ngược vào tệp CSS.

### B. Kiểm tra trong tab Network

1. Mở **Network**, tải lại trang.
2. Lọc tài nguyên CSS.
3. Xem URL thực của `site.css` và trạng thái tải.
4. Kiểm tra `Content-Type`, kích thước tải và response; phân biệt file CSS hợp lệ với một trang HTML lỗi.
5. Nếu CSS có ảnh nền, xem cả yêu cầu ảnh; URL ảnh có thể được giải quyết tương đối theo stylesheet ngoài.
6. Dùng chế độ giả lập mạng chậm khi cần, quan sát nội dung và thời điểm giao diện xuất hiện.

**Lưu ý:** một tệp được trả từ cache có thể không có thời gian tải mạng giống lần đầu. Khi cần đo cold load, dùng thiết lập DevTools phù hợp, tránh kết luận từ một lần tải duy nhất.

### C. Chặn CSS và kiểm tra HTML-first

Trong bản thử nghiệm, chặn `site.css` hoặc đổi `href` sai rồi tải lại:

- Các **heading** còn ở đúng thứ tự không?
- Giá, cọc, điện/nước và điều khoản có còn đọc được?
- Link đến điều khoản có `href` thật không?
- Form có thể dùng với bàn phím và có nhãn không?
- Skip link có còn tới `main` không?
- Có phần nào chỉ xuất hiện nhờ `::before`, `::after` hay ảnh nền khiến ý nghĩa bị mất không?

Nếu có dữ kiện thiết yếu bị mất, hãy sửa **HTML ban đầu** thay vì chỉ thêm một tệp CSS dự phòng nữa.

### D. Tắt JavaScript riêng biệt

Tắt JS không giống tắt CSS. Kiểm tra hai chế độ riêng:

| Điều kiện | Điều cần quan sát |
| --- | --- |
| CSS chạy, JS tắt | Styling vẫn áp dụng; navigation `a` và form HTML cơ bản vẫn có nghĩa. |
| CSS tắt, JS chạy | Nội dung HTML vẫn đọc được; script không được tạo chức năng làm mất link/form khi thiếu style. |
| CSS và JS đều tắt | Tiêu đề, giá, cọc, link, form và hướng dẫn quan trọng vẫn hiện theo mặc định. |
| CSS tải chậm | Không có dữ liệu quyết định chỉ tồn tại trong hình ảnh hoặc CSS; theo dõi render. |
| CSS từ server trả 404 | Không xuất hiện điều khiển giả chỉ hiểu được bằng icon/cách tô màu. |

Một website có ứng dụng phức tạp có thể có chức năng nâng cao thật sự cần JS. Điều này không biện minh cho việc **khóa toàn bộ nội dung thiết yếu** sau JS hoặc CSS mà không có đường thay thế.

### E. Kiểm tra bàn phím và màn hình hẹp

- Nhấn Tab, Shift+Tab, Enter: điều hướng link và nút thật; focus phải thấy rõ.
- Thử zoom lớn, nội dung dài hoặc ngôn ngữ khác để phát hiện chữ bị cắt.
- Trên màn hình nhỏ, kiểm tra layout lưới có chuyển thành một cột; thứ tự đọc vẫn hợp lý.
- Nếu có trình đọc màn hình, duyệt heading/landmark/link, thay vì chỉ nhìn giao diện có màu.
- Với Print Preview, xác nhận bảng phí và điều kiện không bị ẩn bởi quy tắc in.

## 19. Những sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai hoặc rủi ro? | Cách làm đúng |
| --- | --- | --- |
| Viết `<link href="site.css">` không có `rel`. | Không khai báo quan hệ stylesheet. | `<link rel="stylesheet" href="site.css">`. |
| Đóng `</link>` hoặc viết CSS bên trong `link`. | `link` là void element. | Dùng `link` để trỏ URL, `style` để chứa CSS. |
| Viết `<style src="site.css"></style>`. | `style` không tải CSS bằng `src`. | Dùng `<link rel="stylesheet" href="site.css">`. |
| Đưa cả thẻ `<style>` vào tệp `.css`. | Tệp ngoài cần nội dung CSS thuần. | Chỉ đặt selector/quy tắc CSS. |
| Dùng `<a href="site.css">` để “áp dụng CSS”. | `a` tạo liên kết điều hướng, không áp stylesheet. | Dùng `link rel="stylesheet"`. |
| Đặt `href="assets/css/site.css"` ở trang trong thư mục con mà không tính cấp. | Trình duyệt tìm nhầm `/phong/assets/css/site.css`. | Kiểm tra URL trang và đường dẫn tương ứng. |
| Dùng `/assets/...` trong tệp mở bằng `file://` rồi nghĩ là đường dẫn tương đối. | Dấu `/` thường chỉ gốc đường dẫn, không phải thư mục HTML. | Dùng đường dẫn phù hợp cách phục vụ/triển khai. |
| Quên rằng `url(...)` trong file ngoài tính theo URL CSS. | Ảnh/font có thể 404. | Kiểm tra đường dẫn tương đối tới stylesheet. |
| Dùng selector `#gia` trong CSS nhưng HTML chỉ có `class="gia"`. | Selector không khớp. | Dùng `.gia` hoặc sửa ID phù hợp. |
| Cứ viết CSS sau là chắc chắn thắng. | Cascade còn xét specificity, nguồn, layer và importance. | Xem Styles/Computed và ưu tiên đúng. |
| Thêm `!important` liên tục để sửa xung đột. | Mã ngày càng khó bảo trì. | Sửa selector/cấu trúc và chiến lược cascade. |
| Ghi `style="color:red"` trên mọi dòng giá. | Khó thay đổi thiết kế nhất quán. | Tạo class và stylesheet dùng chung. |
| Cho rằng `media="print"` áp dụng ngay trên màn hình. | Điều kiện media khác. | Dùng `@media` và test Print Preview. |
| Dùng `rel="preload"` thay `rel="stylesheet"`. | Preload không tự áp quy tắc CSS. | Vẫn phải có cơ chế gắn stylesheet. |
| Dùng `div` với `cursor:pointer` như liên kết. | CSS không tạo ngữ nghĩa, focus hay hành vi link. | Dùng `a href` hoặc `button` đúng mục đích. |
| Vẽ giá/cọc chỉ bằng `::after` hoặc background image. | CSS lỗi là mất thông tin quan trọng. | Viết dữ liệu trong HTML thật. |
| Ẩn skip link bằng `display:none`. | Người dùng bàn phím không Tab tới được. | Chỉ đưa ra ngoài màn hình, hiện khi focus. |
| Ẩn cả form mặc định và chỉ mở bằng JS. | JS lỗi khiến người dùng không hoàn tất tác vụ. | Form HTML cơ bản phải có đường dùng độc lập. |
| Mất CSS thì thứ tự đọc khác xa cách người nhìn hiểu. | DOM order không hợp lý, khó dùng bàn phím/reader. | Thiết kế thứ tự HTML có nghĩa trước khi bố cục CSS. |
| Chỉ kiểm tra trang bằng mắt trên mạng nhanh. | Bỏ sót 404, CSP, media, zoom và focus. | Kiểm thử Network, Elements, CSS tắt, bàn phím. |

## 20. Bài thực hành: sửa trang có stylesheet không hoạt động

### Đề bài

Bạn được giao một trang **phòng P305 giả định**. Thông tin cần luôn hiện:

- **Giá thuê tham khảo:** 6.000.000 đồng/tháng.
- **Tiền cọc tham khảo:** 6.000.000 đồng.
- **Điện, nước:** tính riêng; cần xác nhận đơn giá.
- **Điều khoản:** liên kết tới `/dieu-khoan` (URL minh họa).
- **Biểu mẫu liên hệ:** họ tên và email là bắt buộc; gửi POST tới `/yeu-cau-xem-phong` (endpoint minh họa).
- Muốn đổi bố cục đơn cột khi màn hình có chiều rộng tối đa **40rem**.
- Muốn CSS chung nằm trong tệp `assets/css/site.css`, tính từ `index.html` cùng cấp với thư mục `assets`.
- Nếu CSS hoặc JavaScript lỗi, nội dung chính và biểu mẫu HTML vẫn cần đọc và thao tác được.

Mã ban đầu chưa đúng:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Phòng P305</title>

    <link href="assets/css/site.css">
    <style src="assets/css/extra.css"></style>
  </head>
  <body>
    <div class="title">Phòng P305</div>

    <div class="layout">
      <div class="box">Giá thuê: 6.000.000 đồng/tháng</div>
      <div class="box">Tiền cọc: 6.000.000 đồng</div>
      <div class="box">Điện, nước tính riêng</div>
    </div>

    <span class="link" onclick="moDieuKhoan()">
      Đọc điều khoản
    </span>

    <form>
      <input name="ho_ten" placeholder="Họ tên">
      <input name="email" placeholder="Email">
      <button type="button" onclick="guiForm()">Gửi</button>
    </form>
  </body>
</html>
```

Mã CSS dự kiến (chưa chắc được tải):

```css
.layout {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
}

@media (max-width: 40rem) {
  .layout {
    grid-template-columns: 1fr;
  }
}

.link {
  color: blue;
  cursor: pointer;
}
```

### Yêu cầu

1. Chỉ ra ít nhất **sáu lỗi** trong HTML/CSS liên quan tới `link`, `style`, ngữ nghĩa, khả năng tiếp cận và luồng dự phòng.
2. Sửa `link` để stylesheet ngoài được áp dụng đúng.
3. Nếu thật sự cần CSS trong tài liệu, dùng `style` **chứa quy tắc**; không dùng `src`. Hoặc bỏ hoàn toàn khối đó nếu chưa cần.
4. Dùng `main`, `h1`, `section`/`h2` hoặc danh sách mô tả `dl` phù hợp để trình bày dữ liệu phòng.
5. Thay `span onclick` bằng `a href="/dieu-khoan"`.
6. Thêm `label`, `id`, `type="email"`, `required` và `form action/method`; dùng `button type="submit"`.
7. Viết CSS đơn giản cho `.layout`, `.box` và trạng thái focus; bảo đảm màn hình hẹp một cột.
8. Giải thích stylesheet được tìm theo đường dẫn nào và sự khác biệt giữa `href="assets/css/site.css"` với `href="/assets/css/site.css"`.
9. Mô tả cách thử **chặn stylesheet** bằng DevTools và kết quả tối thiểu mong đợi.

### Đáp án gợi ý: `index.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P305 — Chi phí và liên hệ</title>

    <link rel="stylesheet" href="assets/css/site.css">
  </head>

  <body>
    <main>
      <h1>Phòng P305</h1>

      <section aria-labelledby="chi-phi-p305">
        <h2 id="chi-phi-p305">Chi phí cần biết</h2>

        <dl class="layout">
          <div class="box">
            <dt>Giá thuê</dt>
            <dd>6.000.000 đồng/tháng</dd>
          </div>

          <div class="box">
            <dt>Tiền cọc</dt>
            <dd>6.000.000 đồng</dd>
          </div>

          <div class="box">
            <dt>Điện, nước</dt>
            <dd>Tính riêng; cần xác nhận đơn giá</dd>
          </div>
        </dl>

        <p>
          <a href="/dieu-khoan">
            Đọc điều khoản thuê và hoàn cọc
          </a>
        </p>
      </section>

      <section aria-labelledby="lien-he-p305">
        <h2 id="lien-he-p305">Đăng ký xem phòng</h2>

        <form action="/yeu-cau-xem-phong" method="post">
          <p>
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </p>

          <p>
            <label for="email">Email (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </p>

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

### Đáp án gợi ý: `assets/css/site.css`

```css
*,
*::before,
*::after {
  box-sizing: border-box;
}

body {
  max-width: 52rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.5 system-ui, sans-serif;
}

.layout {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
  padding: 0;
}

.box {
  margin: 0;
  padding: 0.75rem;
  border: 1px solid #93a2ad;
}

.box dt {
  font-weight: 700;
}

.box dd {
  margin: 0;
  overflow-wrap: anywhere;
}

:focus-visible {
  outline: 3px solid #145e88;
  outline-offset: 3px;
}

@media (max-width: 40rem) {
  .layout {
    grid-template-columns: 1fr;
  }
}
```

Khi CSS chạy, ba khoản phí có thể đứng cạnh nhau ở viewport rộng, sau đó chuyển thành một cột ở màn hình hẹp. Khi CSS không tải, `dl`/`dt`/`dd` vẫn truyền đạt quan hệ **tên khoản phí ↔ giá trị**; liên kết và form vẫn có ngữ nghĩa.

### Vì sao đáp án xử lý được lỗi?

- `rel="stylesheet"` được khai báo đúng.
- `href="assets/css/site.css"` phù hợp với **tệp index.html ở cùng cấp với thư mục assets**. Nếu trang chuyển vào `phong/p305.html`, đường dẫn có thể phải đổi thành `../assets/css/site.css`.
- Không dùng `<style src>` sai cú pháp.
- Có viewport meta cho màn hình nhỏ.
- Nội dung giá/cọc là HTML, không phải chỉ nhờ CSS sinh ra.
- Liên kết điều khoản có `href` thật, không cần hàm `moDieuKhoan()`.
- Biểu mẫu có nhãn và nút submit thật, không cần `guiForm()` mới thực hiện được yêu cầu gửi.
- Máy chủ vẫn phải tồn tại ở `/yeu-cau-xem-phong` và kiểm tra toàn bộ dữ liệu. HTML không tự tạo backend, không xác nhận lịch hoặc khoản cọc là thật.

### Kiểm tra theo tình huống lỗi

1. Mở trang bằng server thử nghiệm hoặc URL phù hợp: kiểm tra CSS được áp dụng, bố cục có viền và khoảng cách.
2. Trong DevTools → Network, xác nhận `assets/css/site.css` được tải với status phù hợp, `Content-Type` là `text/css`.
3. Chặn stylesheet rồi tải lại: mất trình bày CSS nhưng **vẫn đọc được ba khoản phí**, điều khoản và nhãn trường.
4. Tắt JavaScript: liên kết `/dieu-khoan` và form HTML vẫn có hành vi cơ bản khi website có trang đích/endpoint.
5. Thu hẹp viewport dưới 40rem: nhóm phí chuyển thành một cột khi CSS chạy.
6. Dùng bàn phím Tab tới liên kết, hai ô nhập và nút gửi; focus phải thấy rõ.
7. Thử bỏ trống một ô và nhập email không đúng: trình duyệt có phản hồi; backend vẫn phải xác thực request trực tiếp.
8. Dùng trình đọc màn hình (nếu có): tiêu đề, danh sách mô tả, label, link và nút cần có tên rõ.
9. Nếu đổi tệp HTML sang thư mục con, kiểm tra lại URL tải CSS trong Network để phát hiện đường dẫn sai.
10. Xem Print Preview và thử zoom lớn; dữ liệu chi phí, điều khoản và nhãn không được bị cắt không thể đọc.

## Ghi nhớ

- `<link rel="stylesheet" href="...">` **liên kết một tệp CSS ngoài** với tài liệu. `link` là void element, không chứa CSS và không cần thẻ đóng.
- `<style> ... </style>` chứa **quy tắc CSS trong HTML**, thường đặt ở `head`. Thuộc tính `style="..."` trên một Element là **khai báo trực tiếp cho Element đó**, không giống một stylesheet.
- **Đường dẫn tài nguyên phải được kiểm tra theo URL thật.** `href="assets/css/site.css"` là tương đối; `href="/assets/css/site.css"` tính từ gốc đường dẫn origin; `url(...)` trong CSS ngoài thường tính theo đường dẫn stylesheet.
- CSS chọn Element bằng selector rồi tham gia **cascade**. Không có quy tắc chung “viết sau là luôn thắng”; specificity, importance, layer và điều kiện media đều có thể ảnh hưởng.
- `media="print"` và `@media` giúp điều chỉnh trình bày theo ngữ cảnh; không làm thay đổi thứ bậc HTML hoặc tự tạo nội dung.
- Stylesheet ở `head` có thể ảnh hưởng thời điểm trang được vẽ; hãy đo tải thực, nhưng đừng vì tối ưu mà làm mất nội dung hoặc đường thao tác.
- CSS **không biến `div` thành nút, không biến `span` thành liên kết, không tự tạo nhãn form**. Dùng `a href`, `button`, `label` và các phần tử HTML có ngữ nghĩa trước khi trang trí.
- Khi CSS bị 404, bị CSP chặn hoặc không được áp dụng, **giá, tiền cọc, điều khoản, link và form vẫn phải tồn tại và có nghĩa trong HTML**. Kiểm thử Network, Styles/Computed, keyboard và chế độ không có CSS/JS.
- Ưu tiên **stylesheet ngoài** cho các quy tắc dùng chung, dùng `style` cho ví dụ/tình huống có chủ đích, và hạn chế style attribute để HTML dễ bảo trì, truy cập và phát triển.
