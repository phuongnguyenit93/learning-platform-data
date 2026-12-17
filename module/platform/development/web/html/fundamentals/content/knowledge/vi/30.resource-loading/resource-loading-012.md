# Giảm tải thừa do khai báo nguồn hoặc gợi ý tải không khớp

Một trang học HTML có ảnh minh họa, font riêng, stylesheet và một JavaScript module. Người phát triển muốn làm trang nhanh hơn nên thêm nhiều gợi ý `preload` trong `head`. Kết quả bất ngờ: **Network waterfall xuất hiện hai request ảnh, hai request font và một số tài nguyên tải về nhưng không được sử dụng**. LCP không cải thiện, còn lượng dữ liệu tải tăng.

Điều gì đã xảy ra?

Nguyên nhân có thể không nằm ở tốc độ mạng. Trình duyệt có thể đã tải trước **một URL hoặc biến thể tài nguyên**, sau đó HTML/CSS/JavaScript thực sự cần **URL hay chế độ request khác**. Khi hai yêu cầu không đủ điều kiện tái sử dụng cùng một kết quả, tài nguyên bị tải thêm lần nữa. Trong trường hợp khác, gợi ý `preload` được tải thành công nhưng **không có thành phần nào dùng đến**. Cả hai đều gây tải thừa, nhưng cách sửa không giống nhau.

Ví dụ cố ý sai:

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/images/hero-desktop-large.webp">
</head>
<body>
  <img
    src="/images/hero-small.webp"
    srcset="
      /images/hero-small.webp 480w,
      /images/hero-medium.webp 960w,
      /images/hero-desktop-large.webp 1440w"
    sizes="(max-width: 40rem) 100vw, 60rem"
    alt="Sơ đồ cách tài nguyên được tải trên trang"
    width="960"
    height="540">
</body>
```

Ở viewport nhỏ, trình duyệt có thể chọn `hero-small.webp` cho `img` nhưng gợi ý `preload` lại yêu cầu `hero-desktop-large.webp`. Hai URL khác nhau có thể được tải, dù người dùng chỉ nhìn thấy một ảnh.

Bài thuộc chương **Tải tài nguyên** trong học phần **WEB_HTML**. Trọng tâm là chọn và khai báo URL, kích thước ảnh, kiểu tài nguyên, chế độ CORS/credentials và resource hints đúng với **tài nguyên thực sự được trang sử dụng**. Bạn sẽ học cách điều tra waterfall, phân biệt tải trùng với cache revalidation, lập ngân sách tài nguyên và bảo đảm trang có cấu trúc HTML ngữ nghĩa vẫn dùng được khi tài nguyên tải chậm hoặc thất bại.

> **Nguyên tắc chính:** Gợi ý tải sớm chỉ hữu ích nếu trình duyệt **cần đúng tài nguyên đã gợi ý**, ở **đúng thời điểm**, với **các thuộc tính request tương thích**. Hãy giảm nhu cầu tải thừa trước khi cố tăng độ ưu tiên cho mọi request.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tải trùng** (*duplicate fetch*), **tải trước không dùng** (*unused preload*) và **request kiểm tra cache** (*revalidation*).
2. Giải thích vì sao hai URL “chỉ tới cùng hình” chưa chắc được tái sử dụng như một request.
3. Liệt kê những thông tin ảnh hưởng tới khả năng dùng lại preload: URL, destination `as`, request mode, credentials, policy và lựa chọn biến thể.
4. Dùng `<link rel="preload">` đúng với tài nguyên thực sự được trang hiện tại sử dụng.
5. Phối hợp `imagesrcset`, `imagesizes` với `srcset`, `sizes` của ảnh responsive.
6. Tránh preload nhầm ảnh desktop trên mobile hoặc tải đồng thời ảnh từ `<picture>` không cần thiết.
7. Preload font với `as="font"`, `type` phù hợp và `crossorigin` khi cần.
8. Phân biệt preload classic script, `modulepreload` và việc sử dụng `async`/`defer`.
9. Hiểu khi nào `as="fetch"` và `crossorigin` cần khớp với yêu cầu `fetch()`.
10. Không dùng `preload`, `prefetch`, `preconnect` hoặc Speculation Rules thay thế lẫn nhau.
11. Nhận diện tải dư do query string, CDN, redirect, `Vary`, cache và cấu trúc DOM bị render lại.
12. Đọc Network → **Initiator, Priority, Size, Timing, Headers**, cùng cảnh báo preload không được dùng.
13. Dùng `HTMLImageElement.currentSrc` để kiểm tra ảnh thực sự được chọn.
14. Tính byte tải dư, chi phí trên nhiều lượt xem và giới hạn của mô hình tính.
15. Thiết kế HTML có nội dung, nhãn, liên kết, ảnh thay thế và form vẫn dùng được khi JS/CSS/ảnh gặp lỗi.
16. Xây dựng quy trình kiểm tra **đo trước → xác nhận nguyên nhân → sửa một chỗ → đo lại**.

## 2. Ba hiện tượng khác nhau đều có thể trông như “tải thừa”

| Hiện tượng | Điều bạn thấy | Nguyên nhân minh họa | Cách tiếp cận |
| --- | --- | --- | --- |
| **Hai request cho hai URL khác nhau** | `hero-large.webp` và `hero-small.webp` đều tải | Preload cứng ảnh lớn, `img` chọn biến thể nhỏ | Đồng bộ URL/`srcset`/`sizes` hoặc bỏ preload |
| **Hai request cho cùng URL** | Hai hàng trùng URL trong Network | Không khớp request mode/credentials, revalidation, redirect hay nguyên nhân khác | So sánh đầy đủ request và cache; không vội kết luận |
| **Một preload không dùng** | Request preload có byte nhưng không có consumer | Preload font không dùng hoặc ảnh dưới màn hình | Bỏ hint hoặc chỉ giữ khi thực sự dùng sớm |

### 2.1. Tải hai URL không đồng nghĩa browser bị lỗi

Nếu HTML chủ ý dùng:

```html
<img src="/images/avatar.webp" alt="Ảnh người hướng dẫn">
<img src="/images/diagram.webp" alt="Sơ đồ tài liệu">
```

thì có hai URL ảnh khác nhau là bình thường. Chỉ gọi là **tải thừa** khi một request không cần thiết cho trải nghiệm hoặc có một kết quả lẽ ra được tái sử dụng nhưng không được.

### 2.2. Hai hàng có cùng URL không tự chứng minh hai lần tải body

Một hàng có thể là:

- Response lấy từ memory cache.
- Request revalidation nhận `304 Not Modified`.
- Request bị hủy rồi tải lại.
- Request chuyển hướng.
- Request được Service Worker xử lý.
- Một request tải khác mode/credentials.
- Hai mục thuộc hai lần điều hướng do bật **Preserve log**.

Cần xem **Transferred/Size**, status, initiator, headers và thời điểm, không kết luận chỉ vì tên giống nhau.

### 2.3. Một request thừa cũng đáng quan tâm

Một URL chỉ tải **một lần** nhưng hoàn toàn không được sử dụng vẫn tiêu tốn mạng, pin, CPU giải mã và có thể cạnh tranh với nội dung đầu trang. Vì vậy, tối ưu không chỉ là xóa các request “trùng tên”.

## 3. Hiểu resource hint và phần tử tiêu thụ thật

Trong HTML có sự khác biệt giữa **gợi ý** và **khai báo sử dụng**:

```html
<link rel="preload" as="image" href="/images/diagram.webp">

<img
  src="/images/diagram.webp"
  alt="Sơ đồ từ HTML tới DOM"
  width="900"
  height="500">
```

- `link rel="preload"` gợi ý tải sớm tài nguyên.
- `img` mới là phần tử dùng ảnh trong nội dung.
- Nếu request preload phù hợp với yêu cầu của `img`, browser **có thể tái sử dụng** dữ liệu đã tải.
- Nếu không, browser có thể tạo request khác hoặc bỏ qua gợi ý.

**Preload không tự hiển thị ảnh.** Gỡ `img` đi và giữ nguyên preload không khiến hình xuất hiện.

### 3.1. Hình dung chuỗi đúng

```text
HTML parser gặp preload
          │
          ▼
Yêu cầu URL /images/diagram.webp
          │
          ▼
Browser giữ kết quả preload phù hợp
          │
          ▼
Parser gặp <img> dùng đúng tài nguyên
          │
          ▼
Tái sử dụng kết quả đã tải
          │
          ▼
Giải mã/vẽ ảnh khi thích hợp
```

### 3.2. Hình dung chuỗi gây dư

```text
Preload: /images/diagram-large.webp
                  │
                  ▼
         Tải ảnh lớn
                  │
                  ├── Không có <img> nào dùng URL này
                  │
<img srcset> chọn /images/diagram-small.webp
                  │
                  ▼
         Tải thêm ảnh nhỏ
```

Có thể xảy ra hai lần tải **hai biến thể**, không phải browser tải cùng một biến thể hai lần do lỗi.

### 3.3. Không phải hint nào cũng hoạt động chắc chắn

Trình duyệt có thể bỏ qua hoặc hoãn hint vì:

- Tài nguyên đã có trong cache.
- Mạng yếu hoặc chế độ tiết kiệm dữ liệu.
- Ưu tiên các tài nguyên quan trọng hơn.
- Giới hạn bộ nhớ, số kết nối hoặc request.
- Môi trường không hỗ trợ tổ hợp thuộc tính.
- Hạn chế CORS, CSP, MIME, cache hoặc chính sách khác.

Vì thế, hãy dùng DevTools để kiểm tra **browser thực sự làm gì**, không suy luận tuyệt đối từ markup.

## 4. Một request có nhiều đặc tính, không chỉ URL

Khi phân tích khả năng dùng lại một preload, tối thiểu cần xem:

| Thành phần | Ví dụ | Vì sao quan trọng? |
| --- | --- | --- |
| URL sau khi giải quyết | `https://site.test/images/a.webp` | Đường dẫn khác tạo đối tượng khác; query string có thể khác |
| Destination | `as="image"`, `as="font"`, `as="script"` | Ảnh hưởng ngữ cảnh tải, ưu tiên, `Accept` và một số chính sách |
| Request mode | `cors`, `no-cors` | Hai yêu cầu cùng URL có thể không dùng chung preload |
| Credentials mode | `same-origin`, `omit`, `include` | Ảnh hưởng cookies và tiêu chí khớp request |
| Loại tài nguyên | JS module, classic script, font, ảnh | Có cơ chế tải riêng |
| `crossorigin` | `anonymous`, `use-credentials` hoặc vắng mặt | Ảnh hưởng mode/credentials theo loại phần tử |
| Policy liên quan | CSP, referrer policy, integrity | Có thể ảnh hưởng việc yêu cầu/được phép sử dụng |
| Lựa chọn ảnh responsive | URL do `srcset`/`sizes`/`picture` chọn | Một `src` nhìn thấy không nhất thiết là URL tải thực |
| Cache key | URL, `Vary`, partition... | Cache có thể không tái sử dụng response theo giả định đơn giản |

### 4.1. Cùng URL không bảo đảm một network fetch

Ví dụ sai về mục đích:

```html
<link
  rel="preload"
  as="font"
  href="/assets/lesson.woff2">

<style>
@font-face {
  font-family: "Lesson";
  src: url("/assets/lesson.woff2") format("woff2");
}
</style>
```

Font thường được tải bằng **CORS request**, kể cả khi font nằm cùng origin. Preload font thiếu `crossorigin` có thể không khớp với request thực sự của font, khiến browser phải tải lại.

### 4.2. Hai URL trông gần giống cũng có thể là hai tài nguyên khác nhau

```text
/assets/hero.webp
/assets/hero.webp?v=2
/assets/Hero.webp
https://cdn.example.org/assets/hero.webp
https://example.org/assets/hero.webp
```

Chúng không nên được mặc định xem là cùng cache key. Server/CDN có thể redirect hoặc chuẩn hóa một số trường hợp, nhưng **đừng thiết kế dựa trên khả năng browser tự nhận ra nội dung hai URL giống nhau**.

### 4.3. Khả năng dùng lại không chỉ là câu chuyện cache HTTP

Browser có cơ chế quản lý các preload **đang chờ consumer**, bên cạnh HTTP cache. Matching của preload còn liên quan request destination/mode/credentials và tình trạng của tài nguyên. Do đó, nhìn một response tồn tại trong HTTP cache là **chưa đủ** để bảo đảm preload đã được dùng như ý định.

## 5. Khi nào thực sự cần `preload`?

`preload` hữu ích nhất khi tài nguyên **quan trọng cho trang hiện tại** nhưng browser sẽ **phát hiện muộn** nếu không có gợi ý.

Ví dụ điển hình:

- Ảnh LCP nằm trong CSS background.
- Font quan trọng chỉ được biết sau khi stylesheet tải và áp dụng.
- Một script hoặc tài nguyên được tải qua chuỗi phụ thuộc khiến việc phát hiện trễ.

Ngược lại, trình duyệt thường có thể phát hiện khá sớm stylesheet trực tiếp trong `head`:

```html
<link rel="stylesheet" href="/assets/site.css">
```

Thêm một preload cùng CSS chưa chắc cải thiện đáng kể. Có thể tạo cấu hình phức tạp hơn và tăng rủi ro mismatch.

### 5.1. Câu hỏi trước khi thêm hint

1. Tài nguyên có thực sự **được dùng** trên lượt trang này?
2. Nó có quan trọng để hiển thị nội dung **đầu trang** hoặc thao tác chính không?
3. Browser đang phát hiện nó muộn hay chỉ đang tải chậm?
4. URL cuối cùng và request mode của consumer là gì?
5. Gợi ý có làm thứ khác tải chậm đi không?
6. Có cách viết HTML trực tiếp giúp browser thấy tài nguyên sớm **mà không cần preload** không?

### 5.2. Không dùng preload như công cụ sửa mọi vấn đề

Nếu TTFB HTML cao, preload trong HTML **không được parse trước khi HTML tới browser**; nó không tự sửa TTFB.

Nếu main thread chạy JavaScript quá nặng, preload chỉ giải quyết một phần thời gian tải, **không làm script tự thực thi nhanh hơn**.

Nếu tài nguyên đã được browser phát hiện sớm, vấn đề có thể ở kích thước hoặc server chứ không phải discovery.

## 6. Ảnh responsive: lỗi preload nhầm biến thể

Ảnh responsive thường khai báo:

```html
<img
  src="/images/hero-960.webp"
  srcset="
    /images/hero-480.webp 480w,
    /images/hero-960.webp 960w,
    /images/hero-1440.webp 1440w"
  sizes="(max-width: 40rem) 100vw, 60rem"
  alt="Sơ đồ vòng đời tải tài nguyên"
  width="960"
  height="540">
```

Browser chọn candidate dựa trên:

- Viewport và cách đánh giá `sizes`.
- Device pixel ratio và thuật toán chọn nguồn.
- `srcset` có những URL và descriptor gì.
- Những điều kiện khác do browser quyết định.

Không nhất thiết tải URL nằm trong `src`.

### 6.1. Sai: preload cố định ảnh desktop

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-1440.webp">
```

Khi trang được xem ở mobile, `img` có thể chọn `hero-480.webp` hoặc `hero-960.webp`. URL `hero-1440.webp` trở thành một tải trước **không dùng**.

### 6.2. Cách phù hợp: responsive image preload

Trình duyệt hiện đại có cơ chế khai báo `imagesrcset` và `imagesizes` trên link preload ảnh:

```html
<head>
  <link
    rel="preload"
    as="image"
    imagesrcset="
      /images/hero-480.webp 480w,
      /images/hero-960.webp 960w,
      /images/hero-1440.webp 1440w"
    imagesizes="(max-width: 40rem) 100vw, 60rem"
    fetchpriority="high">
</head>
<body>
  <main>
    <h1>Tải tài nguyên trong HTML</h1>

    <img
      src="/images/hero-960.webp"
      srcset="
        /images/hero-480.webp 480w,
        /images/hero-960.webp 960w,
        /images/hero-1440.webp 1440w"
      sizes="(max-width: 40rem) 100vw, 60rem"
      alt="Sơ đồ vòng đời tải tài nguyên trong trang HTML"
      width="960"
      height="540">
  </main>
</body>
```

Ở đây, hai phần khai báo dùng **cùng bộ candidate và cùng biểu thức kích thước** để browser có cơ hội chọn đúng URL.

Đoạn preload minh họa **cố ý không có `href`** để không tạo một fallback cố định dễ bị tải nhầm ở môi trường không hỗ trợ responsive preload. Browser không hỗ trợ `imagesrcset` trên link có thể bỏ qua gợi ý đó nhưng vẫn tải ảnh bằng `img` như bình thường.

### 6.3. Không đồng nghĩa mọi thiết bị chọn một URL cố định

Ngay cả khi `imagesrcset`/`imagesizes` khớp `srcset`/`sizes`, browser còn có quyền lựa chọn candidate theo các quy tắc ảnh responsive. Điều cần kiểm tra là **URL thực tế được chọn có được dùng lại hay không**.

### 6.4. Kiểm tra `currentSrc`

```js
const hero = document.querySelector("#hero");

if (hero instanceof HTMLImageElement) {
  console.log("src attribute:", hero.getAttribute("src"));
  console.log("currentSrc thực tế:", hero.currentSrc);
}
```

Nếu dùng đoạn JavaScript này, nhớ thêm `id="hero"` vào ảnh thử nghiệm.

- `getAttribute("src")` cho URL khai báo.
- `currentSrc` cho URL nguồn ảnh hiện đang được browser chọn.

Khi dùng ảnh responsive, **`currentSrc` là bằng chứng hữu ích hơn `src`** để so với request trong Network.

### 6.5. `sizes` không khớp tạo vấn đề gì?

Ví dụ preload:

```html
<link
  rel="preload"
  as="image"
  imagesrcset="/images/small.webp 480w, /images/large.webp 1200w"
  imagesizes="100vw">
```

Ảnh thật:

```html
<img
  src="/images/large.webp"
  srcset="/images/small.webp 480w, /images/large.webp 1200w"
  sizes="40vw"
  alt="Biểu đồ"
  width="1200"
  height="675">
```

Cùng một viewport, hai kích thước tính toán có thể khiến browser chọn **hai candidate khác nhau**. Đây là nguồn tải dư mà chỉ nhìn tên `srcset` khó phát hiện.

### 6.6. Khi không nên dùng responsive preload

Nếu ảnh đã có `<img>` gần đầu HTML và được browser phát hiện sớm, có thể **không cần preload**. Mục tiêu là tránh request bị phát hiện muộn, không phải thêm hint vào mọi thẻ ảnh.

## 7. `<picture>`, art direction và preload theo media

`<picture>` cho phép thay hình/crop hoặc định dạng theo điều kiện:

```html
<picture>
  <source
    media="(max-width: 40rem)"
    srcset="/images/hero-mobile.webp"
    type="image/webp">

  <source
    srcset="/images/hero-desktop.webp"
    type="image/webp">

  <img
    src="/images/hero-desktop.webp"
    alt="Ảnh giới thiệu bài học HTML"
    width="1200"
    height="675">
</picture>
```

Trình duyệt sẽ chọn nguồn theo quy tắc `picture` thay vì tải tất cả `source` đúng chuẩn. Rủi ro xuất hiện khi **người phát triển tự preload thêm các URL không khớp**.

### 7.1. Sai: preload ảnh desktop cho mọi viewport

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-desktop.webp">
```

Trên màn hình nhỏ, `picture` dùng `hero-mobile.webp`; preload desktop có thể là tải thừa.

### 7.2. Nếu thật sự cần tải sớm từng bản theo breakpoint

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-mobile.webp"
  media="(max-width: 40rem)">

<link
  rel="preload"
  as="image"
  href="/images/hero-desktop.webp"
  media="(min-width: 40.001rem)">
```

Đây là cách **minh họa ý tưởng** chọn media tương ứng: trong triển khai thực tế cần bảo đảm điều kiện breakpoint nhất quán, không tạo khoảng trống/chồng lấp ngoài ý định, và quan sát hành vi khi viewport thay đổi.

### 7.3. Những điều cần đo

- Ở mobile có tải desktop không?
- Ở desktop có tải mobile không?
- Khi thay đổi viewport trong lúc trang tải, browser xử lý thế nào?
- URL cuối của `img.currentSrc` có khớp preload không?
- Việc preload có thật sự giảm LCP không?

**Lời khuyên:** với `picture` phức tạp (nhiều định dạng, media và mật độ ảnh), nếu browser đã phát hiện ảnh đủ sớm, **bỏ preload** có thể an toàn hơn một hệ thống hint dễ lệch.

### 7.4. `type` trên `source` không phải lời hứa support

`<source type="image/avif">` hoặc `image/webp` giúp browser chọn định dạng phù hợp. Hãy bảo đảm tệp, MIME thực tế và fallback tương ứng, không cấu hình preload một định dạng mà consumer không thể sử dụng.

## 8. Ảnh nền CSS: preload có thể hữu ích nhưng cần đúng URL

Ví dụ CSS:

```css
.hero {
  background-image: url("/images/hero-bg.webp");
  background-size: cover;
  background-position: center;
}
```

Nếu stylesheet chỉ tải xong khá muộn, browser mới biết URL ảnh nền khi xử lý CSS phù hợp.

Một gợi ý có thể giúp nếu đây là ảnh nội dung quan trọng:

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-bg.webp">
<link rel="stylesheet" href="/css/site.css">
```

### 8.1. Khi preload không khớp

CSS thật:

```css
.hero {
  background-image: url("/images/hero-bg-v2.webp");
}
```

Hint vẫn trỏ `/images/hero-bg.webp`.

Hai URL khác nhau → có thể tải cả bản cũ và bản mới. Sửa ở **một nguồn khai báo URL duy nhất** hoặc có cơ chế phát hành cập nhật hint và CSS cùng lúc.

### 8.2. Media query có thể làm CSS chọn ảnh khác

```css
.hero {
  background-image: url("/images/bg-wide.webp");
}

@media (max-width: 40rem) {
  .hero {
    background-image: url("/images/bg-narrow.webp");
  }
}
```

Preload `bg-wide.webp` trên mọi viewport lại gây tải thừa ở mobile. Dùng hint theo media khi thật sự cần và đối chiếu với CSS, hoặc bỏ preload để tránh đoán sai.

### 8.3. Tính ngữ nghĩa: ảnh nền không thay thế nội dung bằng chữ

Nếu ảnh chứa thông tin cần học, đừng chỉ dùng `background-image` vì CSS background không có `alt`. Dùng `<img>` có mô tả tương đương hoặc cung cấp nội dung chữ gần đó. Tối ưu tải không được làm mất khả năng tiếp cận.

## 9. Font: lỗi `crossorigin` và sai biến thể

Font web thường được khai báo bằng CSS:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular.woff2") format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}
```

### 9.1. Preload font đúng cách

```html
<link
  rel="preload"
  href="/fonts/lesson-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
```

Với font, `crossorigin` được dùng để làm request preload phù hợp với CORS mode của request font; điều này quan trọng **kể cả khi font được phục vụ cùng origin**.

### 9.2. Sai: không có `crossorigin`

```html
<link
  rel="preload"
  href="/fonts/lesson-regular.woff2"
  as="font"
  type="font/woff2">
```

Trong một số trường hợp, preload được tải theo mode không khớp với request font thật, nên browser không dùng lại kết quả và phải fetch font lần nữa.

**Không nên kết luận chỉ bằng việc thấy hai request:** phải kiểm tra request details, headers, cache và browser trước khi xác nhận nguyên nhân.

### 9.3. Sai: preload font không được dùng

```html
<link
  rel="preload"
  href="/fonts/lesson-bold.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
```

Nếu màn hình đầu chỉ có chữ regular và không sử dụng bold font trước thời điểm quan trọng, hint có thể gây tải font thừa.

Font được dùng hay không còn phụ thuộc:

- `font-family` thật sự áp dụng.
- `font-weight`/`font-style`.
- Nội dung và ký tự có nằm trong `unicode-range` không.
- Hệ thống fallback và font có sẵn.
- Browser hỗ trợ định dạng font tương ứng không.

### 9.4. Sai: URL font trong CSS khác hint

```html
<link
  rel="preload"
  href="/fonts/lesson-regular-v1.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
```

Trong CSS lại có:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular-v2.woff2") format("woff2");
}
```

Đây là hai URL khác nhau. Cần đồng bộ phiên bản, không chỉ thêm `crossorigin`.

### 9.5. Có nên preload tất cả font family?

Không. Hãy ưu tiên **một hoặc vài font thực sự dùng cho nội dung quan trọng sớm**, rồi đo lại. Preload mọi weight, style và subset có thể lãng phí lớn hơn độ trễ font ban đầu.

### 9.6. `font-display` và khả năng đọc khi mạng chậm

`font-display: swap` cho phép trình duyệt dùng font dự phòng theo cơ chế của nó để văn bản xuất hiện sớm. Nhưng vẫn phải kiểm tra layout shift, độ dễ đọc và tương phản; font tải nhanh không tự bảo đảm accessibility.

## 10. Stylesheet: preload không tự áp dụng CSS

```html
<link
  rel="preload"
  as="style"
  href="/css/main.css">
```

Đoạn trên **không tự áp dụng** stylesheet như:

```html
<link rel="stylesheet" href="/css/main.css">
```

### 10.1. Cách dùng khi cần cả preload và stylesheet

```html
<link rel="preload" as="style" href="/css/main.css">
<link rel="stylesheet" href="/css/main.css">
```

Nếu request tương thích, browser có thể dùng lại kết quả preload cho stylesheet. Nhưng hai link sát nhau trong `head` thường không cần thiết: stylesheet đã được khai báo sớm.

### 10.2. Sai: hai đường dẫn CSS không khớp

```html
<link rel="preload" as="style" href="/css/main.css?v=1">
<link rel="stylesheet" href="/css/main.css?v=2">
```

Đây là hai URL khác nhau. Hint v1 dễ bị bỏ phí; stylesheet v2 vẫn phải được tải.

### 10.3. Sai: preload CSS phụ nhưng không dùng

Nếu CSS cho một widget chỉ mở sau khi người dùng bấm nút, preload ở mọi trang có thể làm tải sớm tệp không cần thiết.

Đối với CSS thiết yếu, khai báo stylesheet rõ và sớm. Đối với CSS không thiết yếu, quyết định tải khi cần phù hợp với kiến trúc, tránh gợi ý vô căn cứ.

### 10.4. Cẩn thận với JavaScript đổi `rel`

Một số mẫu cũ viết `rel="preload"` rồi đổi thành `stylesheet` bằng `onload`. Chúng có thể phức tạp với CSP, thứ tự tải, fallback không JS và accessibility. Không nên dùng chỉ để tiết kiệm một request nếu một `<link rel="stylesheet">` bình thường đã đủ.

## 11. Classic script: `preload as="script"` phải khớp request thật

Ví dụ:

```html
<link
  rel="preload"
  as="script"
  href="/js/legacy.js">

<script src="/js/legacy.js" defer></script>
```

Nếu mode và policy phù hợp, browser có thể tái sử dụng preload khi cần classic script. Nhưng cũng cần hỏi: `<script defer src>` trong `head` đã giúp browser phát hiện URL đủ sớm chưa?

### 11.1. Sai: hint và script có crossorigin khác nhau

```html
<link
  rel="preload"
  as="script"
  href="https://cdn.example.org/js/widget.js"
  crossorigin="anonymous">

<script src="https://cdn.example.org/js/widget.js"></script>
```

Preload đã được yêu cầu theo CORS mode từ thuộc tính `crossorigin` trong khi classic script không khai báo thuộc tính đó có thể dùng mode khác. Kết quả tải trước có thể không được tận dụng.

**Cách sửa:** lựa chọn request mode theo yêu cầu của script và bảo đảm hint phù hợp; không thêm `crossorigin` vô điều kiện hoặc xóa nó chỉ để che lỗi. Với tài nguyên cross-origin, máy chủ phải hỗ trợ chính sách tương ứng.

### 11.2. `async` và `defer` không có cùng tác dụng

- `defer` cho classic external script giúp trì hoãn thực thi cho đến sau parsing theo quy tắc tương ứng.
- `async` chạy khi script sẵn sàng, không bảo đảm thứ tự như `defer`.
- `preload` chỉ làm tài nguyên có cơ hội được tải sớm; **không quyết định thay script được thực thi lúc nào**.

Đừng dùng `preload` để thay cho việc tổ chức script hợp lý.

## 12. JavaScript module: ưu tiên hiểu `modulepreload`

JavaScript module có bước phân giải module specifier và tải graph:

```html
<script type="module" src="/js/main.mjs"></script>
```

Module `main.mjs` có thể nhập:

```js
import { init } from "./app.mjs";
init();
```

Một hint dành cho module:

```html
<link rel="modulepreload" href="/js/main.mjs">
<script type="module" src="/js/main.mjs"></script>
```

### 12.1. `modulepreload` khác preload classic script

`modulepreload` dùng đường tải tương ứng với JavaScript module; nó có thể chuẩn bị module cho module map, và tùy browser có thể chủ động tải một phần graph phụ thuộc.

`<link rel="preload" as="script">` dùng một cơ chế tải tài nguyên khác; không nên tự giả định nó hoàn toàn tương đương `modulepreload` cho entry module.

### 12.2. Đừng preload cả graph theo cảm tính

Nếu `modulepreload` và browser/module loader đã tải dependency, thêm nhiều link gợi ý cho cùng graph có thể không tạo lợi ích nhưng lại tăng phức tạp. Nếu một dependency chỉ dùng sau tương tác, preloading nó từ lúc mở trang còn có thể gây tải thừa.

### 12.3. CORS/credentials của module

Module script thường dùng CORS mode; `modulepreload` có những quy tắc về `crossorigin`/credentials tương ứng. Khi mismatch, kết quả preload có thể không được tái sử dụng như mong đợi.

Hãy kiểm tra:

1. URL module entry là URL nào?
2. Có redirect không?
3. Entry có dùng `crossorigin` hoặc policy riêng không?
4. Hint có chọn mode tương thích không?
5. Module graph có cần tải các tệp mới sau đó không?

### 12.4. Import map không phải preload

`<script type="importmap">` chỉ giúp phân giải tên module sang URL, không tự tải mọi URL đã khai báo. Thêm `modulepreload` riêng chỉ khi chứng minh việc tải sớm module đó có lợi.

## 13. Fetch dữ liệu: `as="fetch"` và cùng credentials mode

Một trang có thể dùng JavaScript tải dữ liệu:

```js
const response = await fetch("/api/lesson-summary.json");

if (!response.ok) {
  throw new Error("Không tải được tóm tắt.");
}

const data = await response.json();
```

Nếu muốn preload đúng response dữ liệu, có thể dùng:

```html
<link
  rel="preload"
  href="/api/lesson-summary.json"
  as="fetch"
  crossorigin="anonymous">
```

### 13.1. Vì sao cần `crossorigin`?

Destination `fetch` cần kiểu request phù hợp với API sử dụng dữ liệu. `crossorigin="anonymous"` có thể giúp tạo CORS mode và credentials mode phù hợp với `fetch()` mặc định trong những trường hợp tương ứng (kèm cookie cùng origin khi thích hợp).

Nếu preload dùng mode khác `fetch()`, browser có thể tạo request mới khi JS thực sự cần dữ liệu.

### 13.2. Nếu fetch dùng credentials include?

```js
fetch("https://api.example.org/data", {
  credentials: "include"
});
```

Với cross-origin fetch cần credentials include, request mode/credentials và phản hồi CORS khác ví dụ mặc định. Không copy máy móc preload `crossorigin="anonymous"` từ ví dụ trên; đánh giá có nên preload response có cookie hay không, và nếu có thì cấu hình tương thích theo môi trường.

### 13.3. Dữ liệu có thay đổi nhanh?

Nếu dữ liệu là số ghế còn, giá hoặc token nhạy cảm, preload có thể gây request thừa hoặc làm dữ liệu bị cũ. Hãy cân nhắc **không preload** và để phần nội dung HTML thiết yếu hoạt động trước.

### 13.4. Chú ý chuyện dữ liệu không được dùng

Nếu người dùng chưa mở phần “Thống kê nâng cao”, preloading `/api/analytics` cho mọi phiên có thể tốn byte và backend, dù cùng URL và request mode hoàn toàn khớp.

**Không có duplicate fetch vẫn có thể là một tối ưu sai.**

## 14. `preload` và `prefetch` không giống nhau

Ví dụ:

```html
<link
  rel="preload"
  as="image"
  href="/images/hero.webp">

<link
  rel="prefetch"
  href="/images/next-lesson.webp">
```

- `preload`: gợi ý lấy sớm tài nguyên cần cho **trang hiện tại**.
- `prefetch`: gợi ý lấy tài nguyên có thể cần **trong tương lai**, với chính sách và độ ưu tiên thường khác.

Một hint prefetch ở URL không được dùng cũng gây byte thừa; nhưng đó không phải cùng cơ chế reuse trực tiếp của preload.

### 14.1. Không “nâng cấp” mọi prefetch thành preload

Nếu người dùng chỉ có 10% khả năng mở bài tiếp theo, việc yêu cầu một ảnh lớn bằng preload ở trang hiện tại dễ cạnh tranh với tài nguyên cốt lõi.

### 14.2. Speculation Rules dành cho điều hướng tài liệu

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "list",
      "urls": ["/bai-hoc/2"],
      "eagerness": "moderate"
    }
  ]
}
</script>
```

Speculation Rules `prefetch` hướng tới **tài liệu trang sẽ điều hướng tới**, không phải cách preload đúng một font/ảnh của trang hiện tại. `prerender` còn có thể chuẩn bị cả trang trong nền, chi phí lớn hơn.

Nếu vừa prefetch document bằng Speculation Rules vừa preload bừa nhiều subresources của trang đích, có thể tạo tải sớm không cần thiết. Hãy đánh giá riêng từng chiến lược và tỷ lệ dự đoán được sử dụng.

### 14.3. Tránh speculate URL GET gây tác dụng phụ

Không prefetch/prerender:

- URL đăng xuất làm đổi phiên.
- URL thêm sản phẩm vào giỏ bằng GET.
- URL gửi OTP, tạo đơn hoặc tiêu hao lượt.
- URL cá nhân hóa/nhạy cảm mà chưa đánh giá riêng tư và cache.

HTTP GET cần được thiết kế an toàn. Việc browser tải trước **không có nghĩa người dùng đã quyết định thực hiện một hành động**.

## 15. `preconnect` và `dns-prefetch`: không tải body nhưng vẫn có chi phí

`preconnect` gợi ý tạo kết nối sớm tới origin:

```html
<link rel="preconnect" href="https://assets.example.org">
```

`dns-prefetch` chủ yếu gợi ý DNS:

```html
<link rel="dns-prefetch" href="//assets.example.org">
```

### 15.1. Kết nối sớm tới origin không dùng là lãng phí

Nếu trang hiếm khi tải tài nguyên từ một origin, `preconnect` có thể chiếm socket, CPU handshake, năng lượng và tạo thông tin liên lạc không cần thiết.

Không nên thêm preconnect tới mười CDN chỉ vì một vài tệp **có thể** xuất hiện.

### 15.2. `preconnect` và `dns-prefetch` cùng origin có phải luôn nhân đôi DNS?

Không. Trình duyệt có thể dùng lại kết quả DNS hoặc bỏ qua hint trùng. Tuy nhiên, cấu hình lặp không tự tăng tốc gấp đôi; nó làm tài liệu khó đọc hơn và có thể có công việc không cần thiết.

### 15.3. Cẩn trọng với mode kết nối

Đối với một số tài nguyên cross-origin như font, `crossorigin` trên preconnect có thể ảnh hưởng khả năng kết nối được dùng lại phù hợp với yêu cầu thật.

```html
<link
  rel="preconnect"
  href="https://fonts.example.org"
  crossorigin>
```

Khi kiểm tra hiệu quả, xem thời gian DNS/connect/TLS của tài nguyên thực. Đừng đo bằng việc “có thẻ preconnect trong source”.

### 15.4. Preconnect không tải stylesheet hay font

Nó chỉ gợi ý chuẩn bị kết nối. Không cần coi việc không có request tài nguyên ngay sau preconnect là lỗi.

## 16. `fetchpriority`: đổi ưu tiên không giải quyết URL sai

Ví dụ:

```html
<img
  src="/images/hero.webp"
  alt="Minh họa HTML"
  width="1200"
  height="700"
  fetchpriority="high">
```

`fetchpriority="high"` là một **priority hint**. Nó không sửa:

- `srcset` chọn biến thể khác preload.
- Font preload sai CORS.
- URL CSS lệch phiên bản.
- Một API bị fetch hai lần bởi logic ứng dụng.

### 16.1. Không gắn high cho mọi tài nguyên

Nếu có ba ảnh lớn, một ảnh hero quan trọng và hai ảnh dưới trang, việc gắn `fetchpriority="high"` cho cả ba có thể làm tải ảnh ngoài màn hình cạnh tranh với CSS, script và ảnh LCP.

### 16.2. Kiểm tra kết hợp với `loading="lazy"`

Đối với ảnh dưới màn hình:

```html
<img
  src="/images/gallery-4.webp"
  loading="lazy"
  alt="Ví dụ cây DOM thứ tư"
  width="800"
  height="450">
```

Không preload ảnh ấy ở đầu tài liệu nếu mục tiêu chính là **tránh tải sớm**.

Đối với ảnh hero LCP, thông thường nên tránh `loading="lazy"` và chỉ tăng ưu tiên khi có bằng chứng.

### 16.3. Ưu tiên không đồng nghĩa sử dụng

Một tài nguyên có Priority High nhưng không được dùng vẫn là tải dư. Hãy kiểm tra “có consumer thật không” **trước** khi bàn đến Priority.

## 17. Ảnh dưới màn hình, poster video và tải đa phương tiện

### 17.1. Ảnh nằm xa dưới trang

```html
<img
  src="/images/appendix.webp"
  loading="lazy"
  width="900"
  height="500"
  alt="Sơ đồ phụ lục về thẻ HTML">
```

Native lazy-loading có thể trì hoãn request theo khoảng cách tới viewport và heuristic. Nếu thêm:

```html
<link rel="preload" as="image" href="/images/appendix.webp">
```

bạn có thể làm mất lợi ích giảm byte ban đầu của lazy-loading, dù ảnh vẫn chỉ tải một lần.

### 17.2. Video và `preload` của `video`

```html
<video
  controls
  preload="metadata"
  poster="/images/video-poster.webp"
  width="800"
  height="450">
  <source src="/media/html-intro.webm" type="video/webm">
  <source src="/media/html-intro.mp4" type="video/mp4">
  <p>
    Trình duyệt không phát được video.
    <a href="/media/html-intro.mp4">Tải video</a>.
  </p>
</video>
```

`preload="metadata"` là gợi ý tải metadata khi thích hợp, không có nghĩa toàn bộ video được tải. `preload="none"` cũng là hint; browser có quyền theo chính sách/thiết bị.

**Đừng tự preload tệp video dung lượng lớn ở `head`** khi người dùng chưa có ý định xem, nhất là trên mạng di động.

### 17.3. Poster là tài nguyên ảnh riêng

`poster` có thể khiến browser tải ảnh poster dù `video preload="none"`. Nếu bạn preload thêm một poster khác URL hoặc một bản không dùng, đó là tải thừa.

### 17.4. Nhiều `<source>` không mặc định tải mọi video

Browser thường chọn nguồn được hỗ trợ theo quy tắc; không nên coi việc có hai `source` là hai lần tải video đầy đủ. Muốn biết thực tế, kiểm tra Network và codec/MIME/thiết bị.

### 17.5. Phương án cho mạng chậm

Cung cấp phụ đề và nội dung thay thế dạng văn bản khi phù hợp; để người dùng quyết định thời điểm phát phương tiện, thay vì ép tải toàn bộ chỉ để trang trông “sẵn sàng”.

## 18. Query string, base URL, redirect và đường dẫn CDN

### 18.1. Query string tạo URL khác

```html
<link
  rel="preload"
  as="image"
  href="/images/hero.webp?v=17">

<img
  src="/images/hero.webp?v=18"
  alt="Sơ đồ tải tài nguyên"
  width="960"
  height="540">
```

Đây là hai URL, thường có cache key khác nhau. Nếu server trả cùng byte ảnh, trình duyệt không có nghĩa vụ đoán chúng tương đương.

### 18.2. `<base href>` ảnh hưởng đường dẫn tương đối

```html
<head>
  <base href="/courses/html/">
  <link rel="preload" as="image" href="./hero.webp">
</head>
```

URL của hint có thể được giải quyết thành `/courses/html/hero.webp`. Nếu phần tử ảnh ở body dùng `/images/hero.webp`, hai đường dẫn khác nhau dù tên file giống.

### 18.3. Khác origin

```text
https://example.org/images/hero.webp
https://cdn.example.org/images/hero.webp
```

Là hai URL với origin khác nhau. Có thể có CDN rewrite hoặc redirects, nhưng không nên thiết kế như thể browser mặc định dùng chung cache giữa chúng.

### 18.4. Redirect có thể che nguồn của lần tải

Nếu hint yêu cầu `/images/hero-old.webp` rồi server chuyển sang `/images/hero-new.webp`, trong khi `img` trực tiếp dùng URL mới, việc tái sử dụng còn phụ thuộc request, cache và chính sách redirect. Đừng giả định browser sẽ tự hợp nhất hoàn hảo.

**Cách tốt nhất:** cập nhật HTML/hint tới URL canonical đang được dùng, giảm redirect không cần thiết.

### 18.5. Tệp fingerprint phải đồng bộ

Đối với asset theo content hash:

```text
/images/hero.a1b2.webp
/images/hero.c3d4.webp
```

Khi phát hành bản mới, cần đổi **cả hint và consumer** đồng bộ. Hệ thống template hoặc build pipeline nên sinh URL từ cùng manifest, không nhập tay hai nơi rồi quên cập nhật.

## 19. Cache: vì sao hai request cùng URL vẫn có thể khác

HTTP cache cân nhắc nhiều yếu tố hơn “tên file giống nhau”.

### 19.1. `Cache-Control`

```http
Cache-Control: public, max-age=31536000, immutable
```

phù hợp với asset công khai có URL đổi theo nội dung.

```http
Cache-Control: no-cache
ETag: "resource-v4"
```

có thể cho phép lưu response nhưng yêu cầu **revalidate** trước khi dùng.

```http
Cache-Control: no-store
```

yêu cầu cache không lưu response theo chính sách HTTP cache tương ứng.

### 19.2. `304` không phải tải hai body

Khi client đã có response:

```http
If-None-Match: "resource-v4"
```

server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "resource-v4"
```

Response `304` thường không mang body đầy đủ. Trong Network có thêm request, nhưng đây là **revalidation**, không phải bằng chứng đã chuyển hai lần toàn bộ asset.

### 19.3. `Vary` và request headers

```http
Vary: Accept
```

có thể khiến cache phải phân biệt những response được chọn theo `Accept`. Request destination `as` có thể góp phần ảnh hưởng header chấp nhận loại tài nguyên.

Đây là một trong các lý do **chỉ đối chiếu URL không đủ** để giải thích preload mismatch.

### 19.4. Credentials và cache partitioning

Cookie/session, request credentials mode và chính sách chia cache theo site/ngữ cảnh có thể ảnh hưởng khả năng tái sử dụng response. Đừng gộp tài nguyên cá nhân hóa với asset công khai trong một cache policy chỉ để giảm số request.

### 19.5. Service Worker

Service Worker có thể chặn request và trả từ Cache Storage, mạng hoặc chiến lược kết hợp. Hai dòng Network có thể phản ánh thao tác của Service Worker hoặc ứng dụng, không phải preload mismatch.

Khi điều tra, kiểm tra tab Application → Service Workers và thử **Bypass for network** có kiểm soát nếu môi trường hỗ trợ.

## 20. Mã JavaScript tạo tải trùng dù HTML không có hai hint

Không phải mọi tải thừa đều do `<link>`. Một nguyên nhân thường gặp là mã khởi tạo hai lần hoặc thay DOM khiến trình duyệt phải tải URL mới.

### 20.1. Cùng API được gọi ở hai nơi

```js
async function loadLessons() {
  const response = await fetch("/api/lessons");
  return response.json();
}

loadLessons();
loadLessons();
```

Đoạn này **yêu cầu** hai lần gọi `fetch()`. Browser/network/cache có thể tối ưu hoặc kết hợp trong một số hoàn cảnh, nhưng không nên dựa vào điều đó để che logic gọi trùng.

Sửa bằng cách chia sẻ kết quả Promise khi phù hợp:

```js
let lessonsPromise;

function getLessons() {
  if (!lessonsPromise) {
    lessonsPromise = fetch("/api/lessons").then((response) => {
      if (!response.ok) {
        throw new Error("Không tải được danh sách.");
      }
      return response.json();
    });
  }

  return lessonsPromise;
}
```

**Lưu ý:** cơ chế memoize trên không tự xử lý retry sau lỗi, hết hạn dữ liệu hay thay người dùng. Hệ thống thật cần chính sách làm mới và lỗi phù hợp.

### 20.2. Hydration thay ảnh khác URL

HTML server:

```html
<img
  src="/images/hero-960.webp"
  alt="Sơ đồ tài nguyên"
  width="960"
  height="540">
```

Sau đó ứng dụng JS thay cây và sinh:

```html
<img
  src="/images/hero.webp?width=960"
  alt="Sơ đồ tài nguyên"
  width="960"
  height="540">
```

Dù nhìn gần như cùng ảnh, URL khác → có thể tải thêm. Cần giữ **đồng nhất URL và quy tắc responsive** giữa server render và client hydration.

### 20.3. Đừng thay toàn bộ `innerHTML` khi chỉ muốn cập nhật chữ

Nếu chỉ cần thay một thông báo, dùng `textContent` trên nút hiện có. Việc render lại toàn bộ vùng có nhiều ảnh có thể thay node, kích hoạt đánh giá lại resource selection hoặc request trong những điều kiện nhất định.

### 20.4. Import hai đường tới cùng module thực tế

```js
import "/js/tools.mjs";
import "/js/tools.mjs?build=2";
```

Đây là hai URL module khác nhau; browser có thể coi chúng là hai module riêng. Tối ưu tên đường dẫn và build output, không trông chờ trình duyệt suy chúng là một.

## 21. HTTP 103 Early Hints và preload xuất hiện trước HTML

Máy chủ có thể gửi **103 Early Hints** để browser nhận các gợi ý tải sớm trước response HTML chính.

Ví dụ minh họa:

```http
HTTP/1.1 103 Early Hints
Link: </assets/hero.webp>; rel=preload; as=image
```

Sau đó response cuối:

```http
HTTP/1.1 200 OK
Content-Type: text/html
```

### 21.1. Lợi ích

Browser có thể bắt đầu lấy một tài nguyên quan trọng **trước khi HTML hoàn chỉnh được trả**, giảm thời gian phát hiện URL.

### 21.2. Rủi ro mismatch

Nếu Early Hints preloads `/assets/hero-v1.webp` nhưng HTML thực dùng `/assets/hero-v2.webp`, URL v1 có thể trở thành tải trước thừa.

Tương tự, nếu header thiếu hoặc khác thông tin request cần thiết như destination/credentials cho một tài nguyên đặc biệt, khả năng dùng lại có thể không như kỳ vọng.

### 21.3. Kiểm soát phiên bản giữa CDN/server/HTML

Vì Early Hints có thể được cấu hình ở proxy/CDN, cần tránh việc cấu hình hint ở một nơi, còn ứng dụng đổi đường dẫn tài nguyên ở nơi khác mà không đồng bộ.

Đường kiểm tra:

1. Xác định response 103 có xuất hiện không.
2. Ghi URL/hint.
3. So URL thật trong HTML/Network.
4. Kiểm tra request nào được consumer dùng.
5. Đồng bộ manifest/cấu hình rồi đo lại.

Không phải môi trường nào cũng hỗ trợ hoặc phát ra Early Hints; chỉ thiết kế tối ưu dựa trên dữ liệu đo được.

## 22. Cách đọc Network waterfall để xác minh tải thừa

Khi nghi có tải trùng:

1. Mở DevTools → **Network** trước khi reload.
2. Ghi trạng thái **Disable cache** và **Preserve log**.
3. Tải lại trang bằng một chế độ xác định.
4. Lọc theo URL hoặc loại **Img, Font, CSS, JS, Fetch/XHR**.
5. Đối chiếu **Name, Status, Type, Initiator, Size/Transferred, Time, Priority**.
6. Chọn request, xem **Headers**: URL cuối, phương thức, request/response headers, redirect.
7. Xem **Timing**: bắt đầu khi nào, đang chờ gì, có nhận body qua mạng không.
8. Xem **Initiator** để biết preload, HTML parser, CSS hay script tạo request.
9. Kiểm tra một request có là **304**, memory/disk cache, Service Worker hay bị hủy không.
10. Nếu là ảnh, đọc `currentSrc` trên element.
11. Nếu là font, đối chiếu CSS `@font-face`, font được áp dụng và `crossorigin` của preload.
12. Nếu là script, đối chiếu classic/module, `src`, module graph và `modulepreload`.
13. Nếu nghi CPU, mở **Performance**; Network không hiển thị toàn bộ parse/execute/render.
14. Sau khi xác định một giả thuyết, sửa **một chỗ**, reload trong điều kiện tương đương rồi đo lại.

### 22.1. Nhận diện cặp request nghi vấn

Ví dụ:

| Name | Initiator | Size | Ý nghĩa cần kiểm tra |
| --- | --- | --- | --- |
| `hero-large.webp` | preload | 380 KiB | Preload có đúng candidate không? |
| `hero-small.webp` | parser | 100 KiB | `img.currentSrc` là URL nào? |
| `lesson.woff2` | preload | 68 KiB | Có `crossorigin` đúng không? |
| `lesson.woff2` | css | 68 KiB | Mode/credentials và cache ra sao? |

Các số trên chỉ là **giả định để luyện điều tra**, không phải kết quả thực nghiệm.

### 22.2. Đừng chỉ xem cột Name

Hai request có cùng tên file nhưng origin khác nhau hoặc query khác nhau. Bật cột Domain/Path hoặc xem full Request URL trong Headers.

### 22.3. Quan sát warning preload không dùng

Một số trình duyệt Chromium có thể cảnh báo preload được lấy nhưng **không được dùng trong khoảng thời gian sau sự kiện load**. Đây là tín hiệu hữu ích, nhưng:

- Không phải mọi preload thừa đều được cảnh báo.
- Có preload dùng muộn theo ý đồ.
- Việc có warning không chứng minh có hai lần tải cùng tài nguyên.
- Cần kiểm tra “có nên preload ngay từ đầu?” chứ không chỉ tìm cách làm mất warning.

### 22.4. Không để Disable cache gây chẩn đoán sai

Bật **Disable cache** giúp quan sát request mạng rõ hơn, nhưng có thể khiến những lần lấy lặp được giải quyết khác so với tải thông thường. Muốn đánh giá tác động thực tế, hãy so sánh **cold-ish** và **warm** hợp lý, không chỉ đo một chế độ cache bị ép tắt.

## 23. Phân biệt request trùng với request hợp lệ

| Dấu hiệu | Có thể là tải thừa? | Cần kiểm tra thêm |
| --- | --- | --- |
| Preload ảnh lớn và `img` dùng ảnh nhỏ | Có, nếu ảnh lớn không được dùng | `currentSrc`, viewport, DPR, `sizes` |
| Cùng URL hai hàng nhưng hàng sau 304 | Không phải hai lần tải body đầy đủ | Conditional request, headers, freshness |
| Cùng URL một hàng từ memory cache | Có thể tái sử dụng tốt | Transfer bytes thực tế |
| Ảnh mobile và desktop đều có request | Có thể do preload sai/media thay đổi | `picture`, media, Resize/rotation |
| Hai font weight khác nhau đều tải | Có thể hợp lệ nếu hai weight đều dùng | Computed style, font usage |
| Preconnect tới origin không có request con | Có thể lãng phí kết nối | Domain usage, timing, nhu cầu trang |
| Hai API fetch cùng endpoint | Có thể do logic gọi hai lần | Initiator stack, response cache, retry |
| Một request có redirect | Không tự là duplicate | Chain, URL canonical, status |
| HTTP OPTIONS rồi GET/POST | Có thể là CORS preflight hợp lệ | Method, headers, CORS |
| Speculation Rules prefetch trang đích | Có thể là tải có chủ đích | Người dùng có điều hướng dùng được response không? |

### 23.1. CORS preflight không phải duplicate tài nguyên

Nếu DevTools có request `OPTIONS` trước `POST` hoặc một `fetch` cross-origin, có thể đó là **CORS preflight**. Nó xác minh chính sách, không phải browser tải cùng body dữ liệu hai lần.

Không nên “tối ưu” bằng cách loại bỏ kiểm tra CORS cần thiết một cách thiếu an toàn.

### 23.2. HTTP 206 Partial Content

Một tài nguyên media có thể được tải bằng **Range requests**, server trả `206 Partial Content` cho từng đoạn. Nhiều request tới cùng URL video không tự là tải thừa; trình phát có thể cần các đoạn khác nhau.

### 23.3. Retry sau lỗi

Nếu request đầu thất bại và logic có retry, hai request là **một chiến lược phục hồi**. Cần xem retry có giới hạn, backoff và idempotency phù hợp, không đơn giản gộp nó thành lỗi preload.

## 24. Tính byte tải thừa: ví dụ một trang

Giả sử trong một lần tải trang, điều tra xác nhận ba trường hợp:

| Trường hợp | Byte chuyển không cần thiết | Vì sao? |
| --- | ---: | --- |
| Preload desktop trong khi mobile chọn ảnh khác | 340 KiB | Ảnh preload không được dùng |
| Preload font sai mode, font thật phải tải lại | 76 KiB | Một bản tải không được tái sử dụng |
| Dữ liệu API được prefetch nhưng người dùng không mở panel | 95 KiB | Request không có consumer |
| **Tổng** | **511 KiB** | Ba nguyên nhân khác nhau |

### 24.1. Đổi đơn vị

\[
511\ \text{KiB} \div 1024 \approx 0.499\ \text{MiB}
\]

Giả sử trang được tải **2.500 lần** trong một giai đoạn, các tình huống trên xuất hiện như nhau trong mọi lượt, không có cache và không hủy request giữa chừng:

\[
511\times 2500 = 1\,277\,500\ \text{KiB}
\]

\[
1\,277\,500 / 1024 \approx 1247.56\ \text{MiB}
\]

\[
1247.56 / 1024 \approx 1.218\ \text{GiB}
\]

Theo mô hình đơn giản, chỉ ba lỗi có thể tạo khoảng **1,22 GiB dữ liệu truyền dư** trong 2.500 lượt.

### 24.2. Những giả định bắt buộc nêu

- Mỗi lỗi thật sự xảy ra ở mọi lượt.
- Browser tải xong các byte thừa.
- Không có reuse qua cache hay người dùng sử dụng về sau.
- Không có request bị hủy sớm.
- Không có tối ưu chia sẻ giữa lượt truy cập.
- Byte trong bảng là **transferred bytes**, không phải decoded size.

Trên website thật, phải đo **tần suất xảy ra lỗi** theo viewport và trạng thái cache, không lấy một mẫu mobile rồi nhân cho tất cả thiết bị.

### 24.3. Không cộng thời gian request để tính thời gian trang

Nếu ảnh desktop thừa tải 400 ms và ảnh mobile cần thiết tải 300 ms **song song**, thời gian trang không phải 700 ms.

Tác động về thời gian phụ thuộc cạnh tranh băng thông, priority, critical path và mốc như LCP. Nhưng chi phí byte thừa vẫn đáng quan tâm.

## 25. Bài toán nhiều viewport: preload một phiên bản có đáng không?

Giả sử website có:

- 60% lượt ở mobile: ảnh thật 110 KiB.
- 40% lượt ở desktop: ảnh thật 320 KiB.
- Hint cứng preload ảnh desktop 320 KiB cho **mọi lượt**.
- Mobile không dùng bản desktop; desktop dùng lại được preload.
- Không có cache/hủy giữa chừng.

### 25.1. Chi phí preload dư kỳ vọng

Mỗi mobile visit tạo một preload desktop thừa 320 KiB.

\[
0.60\times 320=192\ \text{KiB/lượt trung bình}
\]

Trong 10.000 lượt:

\[
192\times10\,000=1\,920\,000\ \text{KiB}
\]

\[
1\,920\,000/1024 \approx 1875\ \text{MiB}
\]

Tương đương khoảng **1,83 GiB** chỉ riêng từ hint không dùng trên nhóm mobile.

### 25.2. Không nhất thiết bỏ mọi preload

Một responsive preload với `imagesrcset`/`imagesizes` khớp consumer có thể giải quyết vấn đề, nếu ảnh là quan trọng và bị phát hiện muộn.

Nhưng nếu `img` đã ở đầu HTML và tải sớm, **bỏ hint** có thể mang lại cấu trúc đơn giản hơn với cùng hiệu năng.

### 25.3. Kiểm chứng

- Kiểm tra ít nhất hai viewport và các DPR phổ biến.
- Đo `currentSrc`.
- Đo transferred bytes và LCP.
- Kiểm tra request nào do preload, request nào do parser.
- Đọc số liệu hiện trường theo nhóm viewport trước khi ra quyết định.

## 26. Tình huống học tập: form và nội dung thiết yếu tải từ mạng

Một trang đăng ký khóa học tạo toàn bộ form sau khi tải một JS bundle và fetch dữ liệu. Nhóm thêm `preload as="fetch"` cho API nhưng preload thường không được dùng do script lại gọi một URL khác query string.

HTML:

```html
<link
  rel="preload"
  as="fetch"
  href="/api/form-options?version=1"
  crossorigin>
```

JavaScript:

```js
const response = await fetch("/api/form-options?version=2");
```

Đây là **hai URL khác nhau**, bất kể thông tin trả về có giống nhau hay không.

### 26.1. Cách sửa cấp độ request

- Đồng bộ phiên bản/URL.
- Chỉ preload nếu API thật sự cần sớm.
- Kiểm tra CORS/credentials/request mode.
- Tránh gọi fetch trùng từ nhiều phần ứng dụng.

### 26.2. Cách sửa cấp độ thiết kế HTML

Nếu các lựa chọn cơ bản ít thay đổi, render một phần form từ server:

```html
<form action="/dang-ky" method="post">
  <label for="full-name">Họ tên</label>
  <input
    id="full-name"
    name="full_name"
    autocomplete="name"
    required>

  <label for="course">Khóa học</label>
  <select id="course" name="course" required>
    <option value="">-- Chọn khóa học --</option>
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </select>

  <button type="submit">Đăng ký</button>
</form>
```

Khi đó, người dùng **không cần chờ một API chỉ để nhìn thấy các lựa chọn cơ bản**. JavaScript có thể nâng cao thêm chức năng, nhưng không nên làm mất đường gửi gốc.

Máy chủ vẫn cần triển khai endpoint, kiểm tra dữ liệu và quyền. Form HTML không tự bảo đảm lưu đăng ký thành công.

## 27. Trang HTML hoàn chỉnh: một ảnh quan trọng, ít gợi ý và fallback rõ

Ví dụ sau cố ý **không preload mọi tài nguyên**. Nó dùng:

- Nội dung chính trong HTML.
- Một ảnh hero có `srcset`/`sizes` trực tiếp.
- Stylesheet được phát hiện sớm.
- Script nâng cao dùng `defer`.
- Ảnh dưới trang dùng `loading="lazy"`.
- Form có action/method thật về mặt cấu trúc, không phụ thuộc JS.
- Không preconnect tới origin không được dùng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">
  <title>Giảm tải thừa | WEB_HTML</title>
  <meta
    name="description"
    content="Bài học về preload, ảnh responsive và cache.">

  <link rel="stylesheet" href="/assets/lesson.a1b2.css">

  <!-- Chỉ thêm preload ảnh sau khi chứng minh ảnh
       được phát hiện muộn và đúng URL được chọn.
       Ví dụ này không cần hint mặc định. -->

  <script
    src="/assets/lesson.c3d4.js"
    defer></script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng học phần">
      <a href="/">Trang chủ</a>
      <a href="/html">HTML</a>
      <a href="/html/resource-loading">Tải tài nguyên</a>
    </nav>
  </header>

  <main id="main">
    <h1>Giảm tài nguyên tải thừa</h1>

    <p>
      Gợi ý preload phải phù hợp với tài nguyên
      được trang thực sự sử dụng.
      Không nên tải sớm ảnh, font hay module không cần thiết.
    </p>

    <figure>
      <img
        id="hero"
        src="/images/hero-960.webp"
        srcset="
          /images/hero-480.webp 480w,
          /images/hero-960.webp 960w,
          /images/hero-1440.webp 1440w"
        sizes="(max-width: 40rem) 100vw, 60rem"
        width="960"
        height="540"
        alt="Sơ đồ phân biệt request cần thiết và request tải dư">

      <figcaption>
        Ảnh responsive cho phép trình duyệt chọn
        biến thể phù hợp với nhu cầu hiển thị.
      </figcaption>
    </figure>

    <section aria-labelledby="test-heading">
      <h2 id="test-heading">Tự kiểm tra</h2>

      <form action="/bai-tap/preload" method="post">
        <fieldset>
          <legend>
            Gợi ý preload nào dễ gây tải thừa trên mobile?
          </legend>

          <label>
            <input
              type="radio"
              name="answer"
              value="desktop-fixed"
              required>
            Preload cố định ảnh desktop lớn
          </label>

          <label>
            <input
              type="radio"
              name="answer"
              value="responsive">
            Khai báo ảnh responsive phù hợp
          </label>
        </fieldset>

        <button type="submit">Gửi câu trả lời</button>
      </form>
    </section>

    <section aria-labelledby="more-heading">
      <h2 id="more-heading">Nội dung bổ sung</h2>

      <p>
        Đọc thêm về
        <a href="/html/caching">HTTP cache</a>
        và kiểm tra cột Initiator trong Network.
      </p>

      <img
        src="/images/appendix.webp"
        alt="Bảng minh họa các pha tải tài nguyên"
        loading="lazy"
        width="800"
        height="500">
    </section>
  </main>

  <footer>
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 27.1. Tại sao ví dụ không có preload mặc định?

Ảnh quan trọng đã có thẻ `img` ngay trong HTML, không cần chờ JavaScript dựng ảnh. Trước khi thêm preload, nên đo xem browser có thực sự phát hiện ảnh muộn không.

### 27.2. Nếu vẫn xác nhận ảnh hero bị phát hiện muộn?

Có thể thử responsive preload ở `head`:

```html
<link
  rel="preload"
  as="image"
  imagesrcset="
    /images/hero-480.webp 480w,
    /images/hero-960.webp 960w,
    /images/hero-1440.webp 1440w"
  imagesizes="(max-width: 40rem) 100vw, 60rem">
```

Đặt đúng URL và biểu thức kích thước như ảnh thực, sau đó đo request và LCP trên mobile/desktop.

### 27.3. Khi CSS hoặc JavaScript lỗi

- `h1`, đoạn văn và link vẫn có trong DOM.
- Ảnh có `alt` và `figcaption`; thông tin quan trọng nên có bản chữ tương đương khi cần.
- Form vẫn có nhãn, radio, nút submit và endpoint để máy chủ xử lý.
- Không có nút “mở nội dung” phụ thuộc script mà trang không thể dùng khi JS bị chặn.

### 27.4. Giới hạn

Các đường dẫn là minh họa và cần được triển khai trên website. Tệp CSS thật phải đảm bảo focus, tương phản và responsive; endpoint server phải kiểm tra form. Không có kết luận LCP khi chưa đo.

## 28. Quy trình đánh giá trước khi thêm hoặc bỏ một resource hint

Một cây quyết định đơn giản:

```text
Tài nguyên có thực sự được dùng trên trang này?
                     │
                ┌────┴────┐
               Không     Có
                │         │
                ▼         ▼
            Bỏ hint    Có cần cho nội dung
                       đầu trang / thao tác chính?
                             │
                        ┌────┴────┐
                       Không     Có
                        │         │
                        ▼         ▼
                  Cân nhắc bỏ  Browser có phát
                  hoặc tải khi hiện URL muộn?
                  người dùng cần    │
                                ┌───┴───┐
                               Không    Có
                                │       │
                                ▼       ▼
                         Không thêm   Xác định
                         hint theo    đúng URL,
                         thói quen    as/mode/CORS/
                                      media/sizes
                                          │
                                          ▼
                                      Thử hint
                                          │
                                          ▼
                                     Đo request
                                     và trải nghiệm
                                          │
                               ┌──────────┴─────────┐
                              Tốt                Tải dư/
                               │                 không lợi
                               ▼                    ▼
                          Giữ + theo dõi        Bỏ/sửa hint
```

### 28.1. Một thay đổi, một giả thuyết

Nếu bạn đồng thời đổi URL ảnh, thêm preload, đổi CDN, đổi cache header và bật high priority, rất khó biết yếu tố nào khiến hai request biến mất hoặc LCP thay đổi.

Trong thử nghiệm ban đầu, hãy thay **một nguồn mismatch** rồi kiểm chứng.

### 28.2. Đừng chỉ đo trên một kích thước màn hình

Đặc biệt với `srcset`, `sizes`, `picture` và CSS media query, một hint đúng trên desktop có thể sai trên mobile hoặc DPR khác. Cần ít nhất hai viewport, tốt hơn là phân tích nhóm thiết bị trong dữ liệu thực tế.

### 28.3. Tập trung vào hiệu quả cuối

Bỏ một preload thừa giảm byte có thể tốt cho người dùng. Nhưng nếu lỡ xóa preload font/ảnh rất quan trọng và LCP tăng, cần tìm phương án khớp đúng thay vì xóa mọi hint.

**Mục tiêu là chi phí tối thiểu cho trải nghiệm tốt, không phải số request ít nhất bằng mọi giá.**

## 29. Ma trận kiểm thử để bắt tải thừa

| Ca thử | Thiết lập | Điều cần quan sát |
| --- | --- | --- |
| Mobile viewport | Chiều rộng nhỏ | `currentSrc`, preload desktop có bị tải không |
| Desktop viewport | Chiều rộng lớn | Preload ảnh lớn có dùng không |
| DPR cao | Thiết bị/giả lập DPR cao | Candidate ảnh có đổi không |
| Mạng chậm | Network throttling | Hint có cạnh tranh CSS/ảnh LCP không |
| Cold-ish cache | Disable cache có ghi chép | Request mạng đầy đủ |
| Warm cache | Tắt Disable cache, lấp đầy cache | Memory/disk cache, `304` |
| Font thường | Regular body text | Có tải weight/style không dùng không |
| Font đậm | Đoạn `strong` có dùng bold font | Variant cần thiết có đúng URL không |
| Video chưa phát | `preload="metadata"` hoặc `none` | Có tải cả file lớn không |
| Ảnh dưới màn hình | `loading="lazy"` | Preload có phá mục tiêu trì hoãn không |
| Classic script | `defer` và preload có/không `crossorigin` | Mode có khớp không |
| Module script | `modulepreload` | Có request trùng entry/dependency không |
| API fetch | Cùng URL và credentials | API có bị gọi hai lần không |
| Service Worker | Có và bypass trong môi trường thử | Cache Storage hay network tạo request |
| Ảnh lỗi | Chặn URL ảnh | Alt và nội dung chính còn dùng được |
| CSS lỗi | Chặn stylesheet | DOM, heading, form và link còn đọc được |
| JS lỗi | Chặn script | Nội dung thiết yếu và form HTML còn hoạt động |
| Keyboard | Tab/Enter/Space | Các control có tên, focus và tác dụng đúng |

### 29.1. Ghi lại các số liệu

Trong mỗi ca, ghi:

- URL tài nguyên do preload yêu cầu.
- URL consumer thực sử dụng.
- `currentSrc` nếu là ảnh.
- Request mode/credentials khi công cụ cho phép quan sát.
- Transferred bytes.
- Số request và cache status.
- LCP, tương tác đầu trang và hành vi người dùng.
- Browser/phiên bản/thiết bị/cache mode.

Không ghi full URL query chứa token, email hay thông tin cá nhân vào báo cáo công khai.

## 30. Những nhầm lẫn thường gặp

**“Cùng tên ảnh thì trình duyệt tự biết là một tệp.”** Không. URL đầy đủ, origin và query string có ý nghĩa.

**“Có preload thì chắc chắn chỉ một lần tải.”** Không. Cần khớp với consumer và điều kiện môi trường.

**“Hai hàng Network cùng URL chắc chắn tải hai body.”** Không. Có thể là 304, cache, retry hoặc request khác mode.

**“Chỉ cần `href` giống `src`, mọi preload đều được dùng lại.”** Chưa đủ. Phải xét `as`, mode, credentials, URL cuối và policy.

**“Ảnh trong `srcset` luôn dùng `src`.”** Không. Browser chọn candidate; cần xem `currentSrc`.

**“Preload ảnh lớn desktop giúp mobile hiển thị ảnh nhanh hơn.”** Có thể ngược lại: mobile dùng bản nhỏ và bản lớn tải thừa.

**“`imagesrcset` có thể khác `srcset` mà vẫn luôn dùng lại.”** Không. Lựa chọn candidate có thể khác nhau.

**“`<picture>` tự tải mọi `source`.”** Không theo cơ chế chọn nguồn thông thường. Tải dư thường do hint/điều kiện sai hoặc thay đổi runtime.

**“Font cùng origin không cần `crossorigin` trên preload.”** Font load có CORS mode; preload cần cấu hình mode phù hợp, kể cả same-origin.

**“Font preload thành công nghĩa là font đang được dùng.”** Không. Có thể không có text ở weight/style đó.

**“`<link rel=preload as=style>` tự áp dụng CSS.”** Không. Cần stylesheet consumer hoặc logic áp dụng khác.

**“`modulepreload` giống hệt `preload as=script`.”** Không. Module loading có cơ chế riêng.

**“`async`, `defer` và `preload` chỉ khác cú pháp.”** Sai. Hai thuộc tính script điều khiển thực thi, preload là gợi ý tải.

**“Preload fetch luôn chia sẻ response với mọi `fetch()`.”** Không. Mode/credentials/URL/policy và cache quan trọng.

**“Preconnect không có request body nên hoàn toàn miễn phí.”** Không. DNS/handshake/connection state tiêu tốn tài nguyên.

**“Preload ảnh lazy giúp lazy-load nhanh hơn mà không có bất lợi.”** Có thể làm mất lợi ích tránh tải sớm.

**“`fetchpriority=high` sửa được duplicate fetch.”** Không. Nó gợi ý ưu tiên, không đồng bộ URL hay mode.

**“`Cache-Control: no-cache` nghĩa là không có cache.”** Sai. Có thể lưu và revalidate.

**“304 giống tải lại toàn bộ asset.”** Không. 304 thường không có full body.

**“Bật Disable cache là cách đo chính xác người dùng thường ngày.”** Không. Đây là một điều kiện thử nghiệm.

**“Một resource từ Service Worker chắc chắn không có network.”** Không. SW có thể fetch mạng.

**“Một warning unused preload chứng minh trang đã tải cùng URL hai lần.”** Không. Chỉ cho biết preload không có consumer kịp thời theo điều kiện kiểm tra.

**“Giảm một request sẽ giảm load time bằng đúng Time của request ấy.”** Không. Các request có thể chồng lấp hoặc nằm ngoài critical path.

**“Server render HTML làm JS không cần thiết nữa.”** Không hẳn. JavaScript vẫn có thể nâng cao chức năng; ý chính là nội dung cốt lõi không phải đợi một chuỗi tải không cần thiết.

**“Để giảm tải, có thể bỏ alt, label hoặc form server.”** Sai. Tối ưu tài nguyên không được làm giảm ngữ nghĩa, khả năng tiếp cận và chức năng nền tảng.

## 31. Bài tập thực hành

### Bài 1: Phân loại tải thừa

Một trang có:

1. Preload `hero-large.webp`, `img` dùng `hero-small.webp`.
2. Một request CSS `200` rồi lần sau `304`.
3. Preconnect tới một origin nhưng trang không tải tài nguyên từ origin ấy.
4. Hai ảnh khác nhau đều xuất hiện trên trang.
5. Một font được preload nhưng không có chữ nào dùng font đó.

Hãy phân loại: *tải dư*, *tái xác thực cache*, *tải hợp lệ* hoặc *cần kiểm tra thêm*. Giải thích.

### Bài 2: URL ảnh khớp hay không?

```html
<link rel="preload" as="image" href="/img/a.webp?v=1">

<img
  src="/img/a.webp?v=2"
  alt="Ảnh bài học"
  width="800"
  height="450">
```

Vì sao có thể có hai request? Sửa markup nếu tệp đúng phải là bản v2.

### Bài 3: `srcset`/`sizes`

Ảnh có ba candidate 480w, 960w và 1440w. Preload luôn dùng candidate 1440w; mobile chọn 480w. Hãy đề xuất cách dùng `imagesrcset`/`imagesizes` để giảm tải dư.

### Bài 4: `currentSrc`

Viết JavaScript tìm `img#hero`, in ra `src` attribute và `currentSrc`, sau đó giải thích vì sao hai giá trị có thể khác nhau.

### Bài 5: `picture` art direction

Trang có ảnh mobile `/img/mobile.webp` và desktop `/img/desktop.webp`. Người phát triển preload desktop không có `media`. Nêu nguy cơ và hai phương án sửa.

### Bài 6: Font preload

```html
<link rel="preload" as="font"
      href="/fonts/body.woff2"
      type="font/woff2">
```

CSS `@font-face` dùng đúng URL. Vẫn có hai request. Nêu một nguyên nhân quan trọng và cách kiểm tra/sửa. Giải thích vì sao preload tất cả font weight không phải giải pháp.

### Bài 7: Stylesheet

```html
<link rel="preload" as="style" href="/css/site.css?v=1">
<link rel="stylesheet" href="/css/site.css?v=2">
```

Cho biết điều gì có thể tải dư, và liệu preload đầu tiên có tự áp dụng CSS không.

### Bài 8: Script

Tại sao `<link rel="preload" as="script">` không đồng nghĩa `<script defer>` hoặc `<script async>`? Với ES module, gợi ý nào thường phù hợp hơn?

### Bài 9: `as="fetch"`

JavaScript fetch `/api/summary.json` với credentials mặc định. Viết một preload có destination phù hợp, rồi nêu hai lý do nó vẫn có thể không được dùng.

### Bài 10: Preconnect

Một trang khai báo `preconnect` tới sáu origin nhưng chỉ tải tài nguyên từ một origin. Đây có phải sáu lần tải body trùng không? Vì sao vẫn đáng tối ưu?

### Bài 11: Cache 304

Một ảnh có dòng `200 (from disk cache)` và trong thử nghiệm khác dòng `304`. Vì sao không thể cộng hai dòng thành “đã tải hai full ảnh”? Phân biệt browser cache với network revalidation.

### Bài 12: Tính byte

Một lượt trang có preload ảnh dư 300 KiB và font preload sai mode gây dư 80 KiB. Các lỗi xảy ra ở 40% của 2.000 lượt, không có cache/hủy. Tính byte tải thừa tổng cộng theo KiB và MiB.

### Bài 13: Tính responsive waste

70% lượt dùng mobile và không dùng preload desktop 350 KiB, 30% desktop dùng được. Trong 5.000 lượt, ước lượng tổng MiB preload dư theo mô hình không cache.

### Bài 14: Hydration và URL

Server render `/img/hero-960.webp`; client hydrate thành `/img/hero.webp?w=960`. Vì sao tải thừa có thể xảy ra dù hình trông giống nhau? Đề xuất cách quản lý URL.

### Bài 15: Early Hints

Proxy phát `103 Early Hints` preload `/assets/app-v1.js`, HTML thật dùng `/assets/app-v2.js`. Phân tích nguy cơ và cách kiểm tra hệ thống build/CDN để khắc phục.

### Bài 16: Network waterfall

Trong DevTools thấy:

| Tài nguyên | Initiator | Transferred |
| --- | --- | ---: |
| `hero-large.webp` | preload | 400 KiB |
| `hero-small.webp` | parser | 120 KiB |
| `hero-large.webp` | memory cache | 0 KiB |

Có thể nói browser đã tải ba full ảnh không? Có thể kết luận preload đầu chắc chắn vô ích không? Hãy chỉ ra các bước cần kiểm tra.

### Bài 17: Chọn tài nguyên thiết yếu

Một trang học có ảnh hero đầu trang, ba ảnh phụ bên dưới, một font regular, một font bold chỉ dùng trong modal, video người dùng chưa mở. Hãy đề xuất thứ tự ưu tiên tải và những hint nên tránh.

### Bài 18: Progressive enhancement

Một trang chỉ hiển thị form sau khi tải JavaScript, đồng thời preload cả bundle, API dữ liệu và nhiều ảnh. Nếu JS lỗi, trang trống. Hãy đề xuất ít nhất sáu cải tiến giúp trang sử dụng được khi mạng chậm hoặc JS lỗi, đồng thời giảm tải thừa.

## 32. Đáp án tham khảo

### Đáp án bài 1

1. **Tải dư có khả năng rõ:** preload ảnh lớn không được consumer mobile dùng.
2. **Revalidation:** `304` thường không mang body đầy đủ; không đủ để gọi tải trùng.
3. **Kết nối sớm có thể lãng phí:** không phải tải body, nhưng có chi phí DNS/handshake.
4. **Tải hợp lệ** nếu cả hai ảnh được trang sử dụng.
5. **Unused preload:** font không có consumer; cần xem cấu hình và thời điểm font có thể được dùng.

### Đáp án bài 2

Query string khác khiến hai URL thường có cache key khác nhau. Nếu consumer cần v2, sửa:

```html
<link rel="preload" as="image" href="/img/a.webp?v=2">

<img
  src="/img/a.webp?v=2"
  alt="Ảnh bài học"
  width="800"
  height="450">
```

Nhưng chỉ giữ preload khi có lợi ích tải sớm, không phải để hợp thức hóa một hint vốn không cần.

### Đáp án bài 3

```html
<link
  rel="preload"
  as="image"
  imagesrcset="
    /img/hero-480.webp 480w,
    /img/hero-960.webp 960w,
    /img/hero-1440.webp 1440w"
  imagesizes="(max-width: 40rem) 100vw, 60rem">
```

`<img>` phải có cùng bộ `srcset` và `sizes` theo nhu cầu hiển thị. Nếu ảnh đã được phát hiện sớm qua HTML, có thể bỏ preload.

### Đáp án bài 4

```js
const image = document.querySelector("#hero");

if (image instanceof HTMLImageElement) {
  console.log(image.getAttribute("src"));
  console.log(image.currentSrc);
}
```

`currentSrc` là URL nguồn đang được chọn; `src` là giá trị khai báo. Với responsive image, `currentSrc` có thể tới một candidate khác.

### Đáp án bài 5

Preload desktop có thể tải ảnh không được dùng trên mobile. Hai phương án:

1. Bỏ preload, để `picture` chọn ảnh bình thường.
2. Chỉ preload theo các điều kiện `media` phù hợp và kiểm tra ở các viewport, bảo đảm URL giống nguồn `picture` thực sự chọn.

### Đáp án bài 6

Preload font thiếu `crossorigin` có thể dùng request mode khác yêu cầu font thật. Thử:

```html
<link
  rel="preload"
  as="font"
  href="/fonts/body.woff2"
  type="font/woff2"
  crossorigin>
```

Kiểm tra Headers/Initiator/Size và CSS `@font-face`. Không preload weight không dùng ở nội dung đầu vì gây request thừa dù mode đúng.

### Đáp án bài 7

URL `v1` không khớp URL `v2`; preload có thể không được dùng và CSS v2 phải tải. `rel="preload" as="style"` không tự áp dụng stylesheet. Nên bỏ hint nếu stylesheet đã khai báo sớm, hoặc đồng bộ hai URL nếu có lý do preload.

### Đáp án bài 8

`preload` chỉ gợi ý tải tài nguyên. `defer` và `async` điều khiển thời điểm thực thi classic script theo quy tắc khác nhau. Với module, thường xem xét `modulepreload` khi thực sự cần tải sớm module.

### Đáp án bài 9

```html
<link
  rel="preload"
  as="fetch"
  href="/api/summary.json"
  crossorigin="anonymous">
```

Có thể không được dùng nếu JavaScript gọi một URL khác/query khác hoặc thay đổi credentials/request mode; cũng có thể vì script không bao giờ gọi API (preload thừa). Ngoài ra còn chính sách cache, CORS và điều kiện browser.

### Đáp án bài 10

Không phải sáu lần tải body. `preconnect` chủ yếu chuẩn bị kết nối tới origin; có thể gây DNS/TCP/TLS/QUIC handshake và trạng thái socket không cần thiết, tốn tài nguyên/riêng tư. Nên giữ origin được đo là cần thiết.

### Đáp án bài 11

`from disk cache` cho thấy browser có thể dùng body đã lưu mà không tải body qua mạng trong lượt đó. `304` thường là request điều kiện qua mạng để xác thực body cũ. Cả hai khác tải body đầy đủ hai lần; cần kiểm tra transferred bytes và headers.

### Đáp án bài 12

Mỗi lượt bị lỗi:

\[
300+80=380\text{ KiB}
\]

Số lượt bị lỗi:

\[
2000\times0.40=800
\]

Tổng:

\[
380\times800=304\,000\text{ KiB}
\]

\[
304\,000/1024=296.875\text{ MiB}
\]

Kết quả theo giả định byte đều truyền đầy đủ và lỗi xuất hiện ở đúng 40% lượt.

### Đáp án bài 13

Số lượt mobile:

\[
5000\times0.70=3500
\]

Byte preload desktop thừa:

\[
3500\times350=1\,225\,000\text{ KiB}
\]

\[
1\,225\,000/1024\approx1196.29\text{ MiB}
\]

Khoảng **1.168 GiB** theo mô hình không cache, không hủy giữa chừng.

### Đáp án bài 14

URL khác, browser có thể coi là hai tài nguyên/cache key khác. Nên sinh URL từ cùng dữ liệu/manifest cho SSR và hydration, tránh thay `src` khi không cần, và kiểm tra `currentSrc`/Network trên viewport thật.

### Đáp án bài 15

Early Hints có thể tải v1 trước khi browser nhận HTML, còn HTML yêu cầu v2, gây tải dư. Cần đồng bộ asset manifest, cấu hình 103 ở proxy/CDN và HTML của bản phát hành; xác minh Network/Headers và URL cuối thực tế.

### Đáp án bài 16

Không. Hàng memory cache 0 KiB không chứng minh lần tải full thứ ba. `hero-large.webp` và `hero-small.webp` là hai URL nên có thể đã tải hai biến thể, nhưng còn cần kiểm tra `currentSrc`, viewport, thời điểm và khả năng dùng bản large ở vị trí khác.

Nếu large không có consumer thật trên lượt mobile thì preload large thừa; nếu large còn được dùng bởi một phần khác hoặc viewport thay đổi, kết luận cần điều chỉnh.

### Đáp án bài 17

- Ảnh hero đầu trang: ưu tiên đúng biến thể; chỉ thử preload responsive nếu phát hiện muộn.
- Font regular: cân nhắc preload nếu thực sự được dùng sớm và tải muộn, phải khớp `crossorigin`.
- Ba ảnh phụ: dùng `loading="lazy"` khi phù hợp, tránh preload đầu trang.
- Font bold chỉ trong modal: không preload ngay nếu ít người mở.
- Video chưa mở: không tự preload toàn bộ; dùng `preload="metadata"` hoặc `none` tùy trải nghiệm và kiểm thử.
- Luôn kiểm tra total bytes, LCP và khả năng đọc khi tài nguyên lỗi.

### Đáp án bài 18

Các cải tiến:

1. Render heading, giải thích và form cơ bản bằng HTML từ server.
2. Form có `label`, `name`, `action`, `method` và nút submit HTML gốc.
3. Server phải kiểm tra dữ liệu và trả thông báo lỗi rõ ràng.
4. Chỉ tải API khi cần nếu thông tin không thể render từ server.
5. Không preload các ảnh phụ chưa dùng.
6. Đồng bộ URL ảnh/JS/CSS giữa server, client và hints.
7. Dùng `defer` cho classic script cần DOM khi phù hợp; tránh chặn parser không cần thiết.
8. Nút chức năng phụ thuộc JS chỉ xuất hiện khi handler hoạt động.
9. Cung cấp `alt` và mô tả văn bản cho hình quan trọng.
10. Thử tắt JS/CSS, chặn ảnh và throttle mạng, kiểm tra thao tác bàn phím.

## 33. Checklist trước khi xuất bản

1. **Nguồn tài nguyên:** trang có mô tả rõ các ảnh/font/CSS/JS quan trọng không?
2. **Consumer:** mỗi preload có phần tử/script/CSS thực sự dùng không?
3. **Phát hiện muộn:** có bằng chứng từ waterfall rằng resource cần tải sớm hơn không?
4. **URL:** URL preload giống URL cuối consumer sử dụng không?
5. **Query/fragment:** có phiên bản query khác nhau giữa hint và consumer không?
6. **Base URL:** có `<base href>` làm đường tương đối giải quyết khác dự kiến không?
7. **Redirect:** hint còn trỏ URL cũ gây redirect hoặc cache mismatch không?
8. **Destination:** `as` đúng với kiểu consumer không?
9. **Mode:** CORS/no-CORS của preload và consumer có khớp không?
10. **Credentials:** cookie/credentials mode có phù hợp không?
11. **Font:** `as="font"`, MIME và `crossorigin` được khai báo đúng?
12. **Font usage:** có preload variant không được hiển thị/không cần sớm không?
13. **Ảnh responsive:** `imagesrcset` và `imagesizes` khớp `srcset` và `sizes`?
14. **`currentSrc`:** đã kiểm tra ảnh được chọn trên mobile và desktop?
15. **Picture:** art direction và `media` có làm hint chọn sai nguồn không?
16. **CSS background:** URL trong preload khớp CSS thực đang áp dụng không?
17. **Stylesheet:** có preload một CSS mà không bao giờ dùng `rel="stylesheet"` không?
18. **Classic script:** hint `as="script"` có thực sự cần và khớp mode với script không?
19. **Module:** có dùng `modulepreload` đúng nhu cầu và tránh tải graph không cần không?
20. **Fetch:** `as="fetch"` có khớp URL, credentials và thời điểm dùng không?
21. **Lazy image:** có tránh preload ảnh dưới màn hình trừ khi có lý do đặc biệt?
22. **Priority:** không gắn high cho mọi ảnh/font/script?
23. **Preconnect:** chỉ tới origin được dùng và đo là có lợi?
24. **Prefetch:** không nhầm trang tương lai với tài nguyên thiết yếu hiện tại?
25. **Speculation:** không tự prefetch/prerender endpoint GET có side effect?
26. **Video/audio:** không tải toàn bộ phương tiện khi người dùng chưa cần?
27. **Poster:** poster preload có đúng URL của `video poster` và có đáng làm không?
28. **103 Early Hints:** server/CDN và HTML dùng cùng asset version?
29. **Cache:** có phân biệt 200 từ cache, 304, 206, redirect và request thật?
30. **Vary:** có kiểm tra request headers khi cùng URL không reuse?
31. **Service Worker:** có kiểm tra việc chặn request và Cache Storage không?
32. **Initiator:** biết hint, parser, CSS, script hay redirect đã khởi tạo?
33. **Byte:** đo transferred bytes thực, không chỉ decoded size?
34. **Cold/warm:** có thử với cache bật và tắt hợp lý?
35. **Viewport/DPR:** có thử nhiều kích thước và mật độ ảnh?
36. **LCP:** có đo xem bỏ/sửa preload thật sự giúp nội dung chính không?
37. **CPU:** có kiểm tra parse/execute/render nếu network nhanh nhưng UI vẫn chậm?
38. **SSR/hydration:** có giữ URL và lựa chọn tài nguyên ổn định không?
39. **JS lỗi:** nội dung/đường thao tác cốt lõi vẫn có trong HTML?
40. **CSS lỗi:** heading, label, bảng, link và form vẫn đọc được?
41. **Ảnh lỗi:** có `alt` và thông tin chữ tương đương khi cần?
42. **Bàn phím:** có thể Tab/Enter/Space để dùng các control?
43. **Máy chủ:** endpoint form hoạt động và kiểm tra dữ liệu, không tin client?
44. **Thông tin nhạy cảm:** không log HAR/cookie/token/URL chứa bí mật?
45. **Đo lại:** đã kiểm tra một thay đổi riêng trong điều kiện tương đương?
46. **Kết quả:** số byte thừa giảm và trải nghiệm không bị xấu đi?
47. **Bảo trì:** hint và consumer có được sinh từ cùng cấu hình/version?
48. **Dự phòng:** browser không hỗ trợ hint vẫn hiển thị trang bình thường?

## 34. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Link types:** https://html.spec.whatwg.org/multipage/links.html
- **WHATWG HTML Living Standard — The `img` element:** https://html.spec.whatwg.org/multipage/embedded-content.html#the-img-element
- **WHATWG HTML Living Standard — The `link` element:** https://html.spec.whatwg.org/multipage/semantics.html#the-link-element
- **MDN — Preload:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload
- **MDN — Responsive images:** https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images
- **MDN — `<picture>` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture
- **MDN — `HTMLImageElement.currentSrc`:** https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/currentSrc
- **MDN — `modulepreload`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload
- **MDN — `preconnect`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preconnect
- **MDN — `dns-prefetch`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/dns-prefetch
- **MDN — HTML `fetchpriority`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority
- **MDN — HTTP caching:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- **MDN — PerformanceResourceTiming:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming
- **Chrome for Developers — Network panel:** https://developer.chrome.com/docs/devtools/network/
- **web.dev — Preload responsive images:** https://web.dev/articles/preload-responsive-images
- **web.dev — Optimize Largest Contentful Paint:** https://web.dev/articles/optimize-lcp

Các ví dụ URL, tên tệp và số liệu trong bài là **dữ liệu học tập**. Trình duyệt có thể thay đổi heuristic, ưu tiên tài nguyên, hỗ trợ định dạng ảnh và cách hiển thị waterfall; khi triển khai, cần thử trên môi trường người dùng thực. Một gợi ý đúng về cú pháp chưa đủ chứng minh cải thiện hiệu năng.

**Ghi nhớ:** Tải thừa có thể do **preload không dùng**, **preload không khớp consumer**, **hai URL khác nhau**, **request mode/credentials khác**, **cache revalidation** bị hiểu nhầm hoặc **logic JavaScript gọi tải lặp**. Để tối ưu, hãy xác định URL thực sự được chọn, destination và mode, quan sát transferred bytes/Initiator/Timing, rồi bỏ hoặc sửa những hint thiếu bằng chứng. Với ảnh responsive, đồng bộ `imagesrcset`/`imagesizes` với `srcset`/`sizes`; với font, nhớ CORS mode và đúng weight; với CSS/JS/API, ưu tiên khai báo rõ thay vì gợi ý tất cả. Tài nguyên quan trọng nên được phát hiện sớm nhưng không tranh băng thông với dữ liệu vô ích. Và dù browser bỏ qua preload hay tài nguyên tải lỗi, **nội dung HTML có ngữ nghĩa, liên kết và biểu mẫu cốt lõi vẫn phải đọc và sử dụng được**.
