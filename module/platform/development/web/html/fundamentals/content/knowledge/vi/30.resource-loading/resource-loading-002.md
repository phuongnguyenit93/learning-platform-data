# Thứ tự tải, mức ưu tiên và giới hạn không thể suy từ thứ tự HTML đơn thuần

Hãy nhìn một trang có stylesheet, JavaScript và hai ảnh:

```html
<head>
  <link rel="stylesheet" href="/css/site.css">
  <script defer src="/js/app.js"></script>
</head>
<body>
  <img src="/images/hero.webp" alt="Hình giới thiệu khóa học">
  <img src="/images/banner.webp" alt="Thông báo về bài học mới">
</body>
```

Một suy luận thường gặp là:

> “`site.css` nằm trước nên sẽ tải xong trước; `app.js` nằm kế tiếp nên tải xong thứ hai; sau đó tới `hero.webp` và `banner.webp`.”

**Suy luận này không đúng như một quy tắc chung.** Thứ tự trong mã HTML chỉ cung cấp *một phần thông tin* về thời điểm trình duyệt có thể **phát hiện tài nguyên**. Nó không bảo đảm thứ tự **bắt đầu yêu cầu mạng**, **được cấp băng thông**, **nhận xong byte**, **giải mã**, **thực thi** hay **xuất hiện trên màn hình**.

Một trình duyệt có thể tải nhiều tài nguyên đồng thời; nhận tệp script nhỏ trước stylesheet lớn; dùng lại ảnh từ cache; chọn một biến thể ảnh khác theo màn hình; trì hoãn ảnh ngoài vùng nhìn; hoặc phát hiện ảnh nền CSS muộn dù vùng hiển thị ảnh nằm ở đầu trang. Bên cạnh đó, **classic scripts có `defer` vẫn giữ thứ tự thực thi theo tài liệu** trong các điều kiện tương ứng, dù thứ tự nhận xong file có thể khác.

Vì vậy, thay vì hỏi “thẻ nào nằm trước?”, hãy hỏi:

1. **Tài nguyên được phát hiện khi nào và bằng cách nào?**
2. **Lệnh yêu cầu được lập lịch lúc nào, có bị chặn hoặc trì hoãn không?**
3. **Tài nguyên có mức ưu tiên tương đối nào?**
4. **Tải xong có đồng nghĩa sẵn sàng dùng chưa?**
5. **Nó là phụ thuộc của render, thực thi script hay chỉ là nội dung bổ trợ?**
6. **Khi tài nguyên bị chậm hoặc lỗi, HTML gốc còn hữu ích không?**

Đây là bài thuộc chương **Tải tài nguyên** của mô-đun **WEB_HTML**, liên hệ trực tiếp với cách trình duyệt phân tích tài liệu, tạo DOM, tải CSS/JavaScript, hiển thị ảnh và bảo đảm tài liệu có cấu trúc ngữ nghĩa, dễ tiếp cận ngay cả khi tải chậm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thứ tự xuất hiện trong HTML**, **thứ tự phát hiện**, **thứ tự yêu cầu**, **thứ tự tải xong**, **thứ tự thực thi** và **thứ tự hiển thị**.
2. Giải thích vì sao HTML parser, *speculative/preload scanner* và tài nguyên phát hiện muộn tạo ra nhiều dòng thời gian song song.
3. Mô tả ảnh hưởng của **CSS render-blocking**, classic scripts, `async`, `defer` và module scripts.
4. Hiểu **mức ưu tiên nội bộ của trình duyệt** là tương đối, có thể thay đổi và không phải hợp đồng giữa các browser.
5. Dùng `fetchpriority="high"`, `"low"`, `"auto"` đúng như **gợi ý**, không phải lệnh ép thứ tự.
6. Chọn đúng tình huống cho `preload`, `modulepreload`, `preconnect`, `dns-prefetch` và `prefetch`.
7. Giải thích ảnh responsive `srcset`/`sizes` và lựa chọn ảnh dựa trên điều kiện hiển thị.
8. Tránh lazy-load ảnh quan trọng ở vùng nhìn đầu tiên; biết tác động tới LCP và thời điểm phát hiện.
9. Hiểu vai trò của cache, Service Worker, redirect, HTTP/2/HTTP/3, CDN và giới hạn băng thông.
10. Đọc DevTools Network waterfall, Initiator, Priority, Timing; phân biệt kết quả quan sát với quy tắc chuẩn.
11. Sử dụng Resource Timing API cho phép đo có điều kiện và nhận biết giới hạn dữ liệu.
12. Thiết kế trang HTML có heading, link, ảnh thay thế, form và nội dung cốt lõi hoạt động khi CSS/JavaScript hoặc ảnh lỗi.
13. Thực hiện một bài thử có kiểm soát, so sánh ít nhất ba phương án tải tài nguyên và nêu kết luận đúng phạm vi.

## 2. Sáu dòng thời gian khác nhau trên cùng một trang

Khi nói “tài nguyên A tải trước B”, hãy xác định **“trước” nghĩa là gì**.

| Dòng thời gian | Câu hỏi chính | Có thể khác thứ tự HTML không? |
| --- | --- | --- |
| **Xuất hiện trong source** | Thẻ hoặc tham chiếu được viết ở dòng nào? | Không, đây là thứ tự ký tự nguồn |
| **Phát hiện** (*discovery*) | Trình duyệt biết URL cần tải từ lúc nào? | **Có**, do preload scanner, CSS, JS, DOM động |
| **Khởi tạo request** | Khi nào trình duyệt lập một yêu cầu tải/thử lấy từ cache? | **Có**, do ưu tiên, điều kiện, chính sách, cache |
| **Hoàn tất nhận dữ liệu** | Khi nào response/tài nguyên tải xong? | **Có**, do dung lượng, mạng, server, cache |
| **Sử dụng tài nguyên** | Khi nào CSS có hiệu lực, JS chạy, ảnh giải mã? | **Có**, do thuật toán, phụ thuộc, lịch thực thi |
| **Hiển thị/kết quả người dùng** | Khi nào nội dung được vẽ, công cụ hỗ trợ đọc được, thao tác hoàn tất? | **Có**, do render, main thread, layout, API/backend |

Ví dụ giả định:

```text
Đầu tài liệu: CSS A → JS B → ảnh C

Phát hiện:     A -------- B -------- C
Request:       A ----- B ---------------- C
Nhận xong:             B ----- A ---------------- C
Thực thi B:                     [sau parsing và ràng buộc defer]
Render:                         [nhiều mốc theo style/layout/paint]
```

**Đây là hình minh họa, không phải quy tắc scheduling bắt buộc.** Nếu muốn đưa ra kết luận về một trang thực, phải đo các mốc thay vì đoán từ vị trí trong tài liệu.

### “Tải xong” cũng cần làm rõ

- JS **tải xong** chưa chắc đã **được thực thi**.
- Ảnh **nhận xong byte** chưa chắc đã **giải mã và được vẽ**.
- CSS **tải xong** chưa chắc giao diện đã **render xong một frame**.
- `fetch()` trả response chưa chắc ứng dụng đã **xử lý xong dữ liệu**.
- Một request được phục vụ từ **cache** có thể không đi qua mạng ngoài theo cách thông thường.

## 3. Từ HTML tới các yêu cầu tài nguyên

Tài liệu khái quát:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Bài học về tải tài nguyên</title>
  <link rel="stylesheet" href="/css/site.css">
  <script defer src="/js/site.js"></script>
</head>
<body>
  <main>
    <h1>Thư viện HTML</h1>
    <img src="/images/cover.webp"
         alt="Ảnh bìa bài học HTML"
         width="960"
         height="540">
  </main>
</body>
</html>
```

Một sơ đồ khái niệm:

```text
HTML response bytes
        |
        v
Giải mã ký tự, HTML parser
        |
        +----> Tạo DOM: html, head, body, main, h1, img...
        |
        +----> Phát hiện link stylesheet ----------> CSS request
        |
        +----> Phát hiện external defer script ----> JS request
        |
        +----> Phát hiện img ----------------------> Image request
                           |
                           v
            Browser scheduler / cache / network
                  |          |          |
                CSS         JS         ảnh
                  |          |          |
                  v          v          v
          Style/layout    Execution   Decode/paint
```

Các nhánh có thể **chồng lấp thời gian**. Trình duyệt không cần đợi CSS tải xong mới bắt đầu mọi request ảnh; cũng không nhất thiết phải đợi nhận xong HTML mới khám phá được các URL có mặt trong phần HTML đã đến.

### Ngữ nghĩa trong HTML vẫn quan trọng

Ngay trước khi các tệp phụ được tải hoàn tất, DOM vẫn có thể chứa `main`, `h1` và văn bản. Khi CSS/JS lỗi, cấu trúc đúng giúp người dùng đọc, điều hướng bằng bàn phím hoặc công nghệ hỗ trợ mà không cần toàn bộ pipeline ứng dụng đã chạy.

## 4. HTML parser và speculative/preload scanner

HTML parser xây dựng DOM bằng thuật toán phân tích HTML. Trong nhiều trình duyệt còn có cơ chế **quét trước** phần HTML nguồn để phát hiện những tài nguyên có thể yêu cầu sớm, thường được gọi là *speculative parser* hoặc *preload scanner*.

Khi parser chính đang chờ một classic script đồng bộ, scanner có thể vẫn tìm các URL tĩnh trong phần HTML nhận được để tải trước.

Ví dụ:

```html
<head>
  <script src="/js/legacy.js"></script>
</head>
<body>
  <img src="/images/intro.webp"
       alt="Hình minh họa bài giới thiệu">
</body>
```

`legacy.js` có thể làm HTML parser tạm dừng để tải/chạy script. Nhưng việc ảnh nằm **sau script trong nguồn** không luôn có nghĩa request ảnh chỉ bắt đầu **sau khi script thực thi xong**: scanner có thể tìm thấy URL trong phần byte HTML đã nhận.

**Hạn chế rất quan trọng:** preload scanner là kỹ thuật tối ưu hóa của trình duyệt, **không phải lời hứa tương thích giống nhau trên mọi UA**. Các đường quét có thể khác giữa engine, phiên bản và trạng thái mạng.

### Scanner không biết trước mọi thứ

Ví dụ:

```html
<div id="hero"></div>
<script defer src="/js/render-hero.js"></script>
```

Nếu `render-hero.js` chỉ tạo `<img src="/images/hero.webp">` sau khi chạy, scanner đọc HTML tĩnh ban đầu **không có tham chiếu trực tiếp** tới ảnh này. URL ảnh thường bị phát hiện muộn hơn.

Điểm cần học: **đặt tài nguyên quan trọng trong HTML nguồn có thể giúp phát hiện sớm**, nhưng không đồng nghĩa mọi request sẽ hoàn tất theo thứ tự HTML.

## 5. Tài nguyên phát hiện sớm và phát hiện muộn

So sánh bốn cách khai báo cùng mục tiêu hiển thị ảnh.

**Cách A — Ảnh có trực tiếp trong HTML:**

```html
<img src="/images/hero.webp"
     alt="Không gian học trực tuyến"
     width="1200"
     height="675">
```

URL có thể được phát hiện khi parser/scanner thấy markup.

**Cách B — Ảnh nền trong CSS ngoài:**

```html
<link rel="stylesheet" href="/css/site.css">
<div class="hero"></div>
```

```css
.hero {
  background-image: url("/images/hero.webp");
}
```

Trình duyệt thường phải tải/phân tích CSS và xác định quy tắc áp dụng trước khi yêu cầu ảnh nền. Ảnh có thể bị phát hiện **muộn hơn HTML img**.

**Cách C — Ảnh được JS tạo sau khi tải dữ liệu:**

```js
fetch("/api/hero")
  .then((response) => response.json())
  .then((data) => {
    const img = document.createElement("img");
    img.src = data.imageUrl;
    img.alt = data.description;
    document.querySelector("#hero")?.append(img);
  });
```

Request ảnh phụ thuộc JS và phản hồi API; parser HTML **không thể suy ra URL** nếu nó không có trong nguồn.

**Cách D — Ảnh trong HTML có lazy loading:**

```html
<img src="/images/gallery-12.webp"
     alt="Một mẫu bố cục bài tập"
     width="800" height="600"
     loading="lazy">
```

Trình duyệt biết URL nhưng **có thể trì hoãn request** dựa trên khoảng cách vùng nhìn và chính sách lazy-loading.

| Cách | URL có sẵn trong HTML ban đầu? | Điểm cần nhớ |
| --- | --- | --- |
| `img src` tĩnh | Có | Dễ được phát hiện sớm |
| CSS `background-image` | Không trong HTML, có trong CSS | Có thể phải chờ CSS |
| JS tạo ảnh | Không nếu URL chỉ sinh từ script/API | Có thể bị chậm nhiều tầng |
| `img loading="lazy"` | Có | Biết URL không đồng nghĩa tải ngay |

## 6. Chuỗi phụ thuộc làm phát hiện tài nguyên bị chậm

Một trang không chỉ gồm một danh sách phẳng. Các tài nguyên có thể **phụ thuộc nhau**.

```text
HTML
 ├── /css/site.css
 │       ├── /fonts/ui.woff2
 │       └── /images/hero-background.webp
 ├── /js/app.js
 │       ├── /js/chunk-search.js
 │       └── /api/lessons
 └── /images/cover.webp
```

Ở đây:

- Parser có thể phát hiện CSS, script và ảnh trực tiếp.
- Font và ảnh nền có thể chỉ được phát hiện sau khi CSS được tải/áp dụng phù hợp.
- JS chunk có thể chỉ được tải khi module import được phân tích hoặc khi dynamic import chạy.
- API request có thể chỉ bắt đầu khi ứng dụng khởi tạo.

Đó là một **đồ thị phụ thuộc** (*dependency graph*), không phải hàng đợi một chiều từ trên xuống dưới.

### Chuỗi phụ thuộc dài làm tăng độ trễ

Ví dụ về ảnh quan trọng:

```text
HTML tới trình duyệt
   → phát hiện CSS
   → tải CSS
   → phân tích CSS
   → phát hiện background-image
   → tải ảnh
   → giải mã
   → vẽ
```

Nếu chuyển phần nội dung hình chính sang `img` có ngữ nghĩa và URL trong HTML, tài nguyên có thể được phát hiện sớm hơn. **Không dùng ảnh HTML chỉ vì muốn tối ưu** nếu đó thuần là họa tiết trang trí; hãy lựa chọn theo ý nghĩa nội dung trước.

## 7. Mức ưu tiên không phải một con số tác giả điều khiển tuyệt đối

Trình duyệt tự gán mức ưu tiên cho tài nguyên dựa trên loại và vai trò dự đoán: stylesheet, script, ảnh trong viewport, font, fetch, iframe, v.v. Cơ chế có thể thay đổi khi browser có thêm thông tin, chẳng hạn sau layout biết một ảnh có nằm trong vùng nhìn đầu tiên hay không.

Bạn có thể thấy các tên như **Highest**, **High**, **Medium**, **Low** hoặc **Lowest** trong DevTools của một engine. **Đó là cách công cụ diễn giải bộ lập lịch của engine ấy**, không phải bộ tên chuẩn bắt buộc trên mọi trình duyệt hay giao thức HTTP.

Cần phân biệt:

- **Ưu tiên nội bộ** browser dùng khi xếp lịch và phân bổ tài nguyên.
- **Gợi ý từ markup** như `fetchpriority`.
- **Ưu tiên giao thức mạng** có thể được truyền tới server/CDN khi được hỗ trợ.
- **Kết quả thực tế**: thời điểm nhận được byte, phụ thuộc băng thông và backend.

Một request gắn mức “High” vẫn có thể nhận xong **sau** request “Low” nếu tệp lớn hơn, server chậm hơn hoặc được lấy qua đường mạng khác.

### Vì sao không thể chỉ đọc Priority để đoán thời điểm hoàn tất?

Ví dụ giả định:

| Tài nguyên | Ưu tiên tương đối | Dung lượng truyền | Kết quả có thể |
| --- | --- | --- | --- |
| `style.css` | Cao | 150 KiB | Có thể nhận xong sau JS rất nhỏ |
| `metrics.js` | Thấp | 2 KiB | Có thể nhận xong sớm nhờ cache |
| `hero.webp` | Cao | 500 KiB | Có thể mất nhiều thời gian giải mã |
| `icon.svg` | Thấp | 1 KiB | Có thể có sẵn trong memory cache |

**Số liệu trong bảng là giả định để phân tích**, không phải kết quả benchmark hoặc quy tắc phân hạng của một browser cụ thể.

## 8. HTML order vẫn có tác dụng, nhưng trong phạm vi nào?

Không nên cực đoan sang kết luận “thứ tự HTML hoàn toàn vô nghĩa”. Nó **rất quan trọng** cho một số việc:

- Thứ tự **DOM** và thứ tự đọc tài liệu nếu không có script tái sắp xếp.
- Thứ tự parser gặp những thẻ ở luồng đọc thông thường.
- Cơ chế classic synchronous scripts có thể **chặn parser tại vị trí của chúng**.
- **Các classic external scripts có `defer` được parser gặp** sẽ thực thi theo **thứ tự tài liệu** trong điều kiện chuẩn.
- Thứ tự các stylesheet có thể ảnh hưởng **cascade** khi cùng nguồn/tính ưu tiên CSS.
- Vị trí khai báo ảnh/tài nguyên có thể ảnh hưởng thời điểm **phát hiện**.

Tuy nhiên, từ đó **không suy được**:

- Mỗi file sẽ bắt đầu request theo đúng thứ tự dòng.
- File nào nằm trước sẽ nhận xong trước.
- Script `async` sẽ chạy theo thứ tự HTML.
- CSS cuối tài liệu sẽ luôn bị tải sau mọi ảnh phía trước.
- Preload trong `head` bảo đảm vẽ xong tài nguyên trước mọi thứ khác.
- Một tài nguyên có Priority “High” chắc chắn làm cải thiện LCP.

**Ngữ nghĩa, phụ thuộc và hiệu năng là ba lớp cần phân tích cùng nhau.**

## 9. Stylesheet có thể chặn render và ảnh hưởng script

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="/css/site.css">
  <script defer src="/js/app.js"></script>
</head>
```

Một stylesheet áp dụng cho môi trường hiện tại thường có thể là **render-blocking**: trình duyệt cần CSS để tránh vẽ nội dung sai style rồi phải vẽ lại. Các stylesheet đang chặn script còn có thể làm một script phải chờ thực thi, từ đó ảnh hưởng tới `DOMContentLoaded`.

Nhưng có những điều cần tránh nói quá:

- **Render-blocking** không có nghĩa “HTML parser không thể tạo DOM cho `body`”.
- `DOMContentLoaded` **không trực tiếp đợi mọi stylesheet**; nó có thể bị CSS trì hoãn **gián tiếp** qua các script phải chờ CSS.
- Một stylesheet với `media` không áp dụng hiện tại có thể có cách ưu tiên/chặn render khác.
- Tải xong CSS không bảo đảm một frame đã được vẽ hoàn tất.

### Stylesheet theo media

```html
<link rel="stylesheet"
      href="/css/screen.css"
      media="screen">

<link rel="stylesheet"
      href="/css/print.css"
      media="print">
```

Khi người dùng xem trên màn hình, stylesheet `print.css` không nhất thiết được ưu tiên như CSS đang áp dụng để render màn hình. Nhưng **không khẳng định nó sẽ không tải**: trình duyệt có thể vẫn fetch theo chiến lược riêng.

### CSS `@import` thường làm chuỗi phát hiện dài hơn

```css
/* /css/site.css */
@import url("./typography.css");

body {
  font-family: system-ui, sans-serif;
}
```

Trình duyệt phải có `site.css` để phát hiện chỉ thị import bên trong, khiến `typography.css` dễ bị phát hiện **muộn** hơn so với khai báo trực tiếp thích hợp trong HTML. Không có nghĩa phải xóa mọi `@import`; hãy cân nhắc các CSS thực sự quan trọng cho trang đầu và đo đường phụ thuộc.

## 10. Script thường, `async`, `defer` và module làm thay đổi lịch thực thi

Đây là nơi dễ nhầm **thứ tự tải** với **thứ tự chạy**.

```html
<!-- Classic script đồng bộ, có thể chặn HTML parser -->
<script src="/js/legacy.js"></script>

<!-- Classic external defer -->
<script defer src="/js/lib.js"></script>
<script defer src="/js/app.js"></script>

<!-- Classic external async -->
<script async src="/js/analytics.js"></script>

<!-- Module script, có cơ chế defer mặc định nếu không async -->
<script type="module" src="/js/main-module.js"></script>
```

| Loại | Có thể tải khi parser tiếp tục? | Thời điểm/điều kiện chạy | Bảo đảm thứ tự? |
| --- | --- | --- | --- |
| Classic thường | Có thể được scanner phát hiện sớm, nhưng parser chặn khi xử lý tại vị trí | Chạy tại vị trí parser xử lý theo quy tắc | Theo dòng parser đối với script đồng bộ |
| Classic `defer` có `src` | Có | Sau parse; trước `DOMContentLoaded` | **Giữ thứ tự** trong nhóm defer tương ứng |
| Classic `async` có `src` | Có | Khi sẵn sàng, có thể trước khi parse xong | **Không** giữa các async |
| Module không `async` | Có | Trì hoãn theo cơ chế module | Phụ thuộc module graph; không suy từ kết thúc request |
| Module có `async` | Có | Khi module graph sẵn sàng theo cơ chế async | Không dựa vào hàng classic defer |

Hai classic scripts có `defer`:

```html
<script defer src="/js/library.js"></script>
<script defer src="/js/app.js"></script>
```

Ngay cả khi `app.js` tải xong trước `library.js`, **`library.js` vẫn được thực thi trước `app.js`** trong hàng đợi deferred classic scripts tương ứng.

**Đây là một quy tắc thứ tự thực thi cụ thể, không phải thứ tự hoàn thành request.**

### `async` và `defer` cùng có mặt

```html
<script async defer src="/js/feature.js"></script>
```

Đối với external classic script, **`async` được ưu tiên**. Đừng ghi cả hai rồi kỳ vọng cả khả năng chạy ngay của async lẫn thứ tự của defer cùng được bảo đảm.

## 11. DOM hoàn thành không đồng nghĩa mọi tài nguyên đã xong

Có ba mốc thường được nhắc:

| Mốc | Ý nghĩa thực hành | Không đồng nghĩa |
| --- | --- | --- |
| HTML parser hoàn tất | DOM ban đầu đã được phân tích | Tất cả ảnh/CSS/API xong |
| `DOMContentLoaded` | DOM parse xong và deferred/module work liên quan được xử lý trước khi phát sự kiện | Mọi ảnh hoặc kết quả API đã tải |
| `window.load` | Tài liệu và tập tài nguyên liên quan phải chờ `load` đã hoàn thành theo quy tắc | Mọi request tương lai hoặc lazy resource đã xong |

Ví dụ:

```js
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM đã qua mốc DCL");
});

window.addEventListener("load", () => {
  console.log("Đã qua mốc load của trang");
});
```

Một ảnh tải chậm có thể hoàn tất **sau `DOMContentLoaded`**. Một request API `fetch()` do script khởi tạo có thể tiếp tục sau cả `load`. Một ảnh `loading="lazy"` có thể chưa được tải khi những mốc tài liệu này diễn ra.

### Không tự đồng nhất `document.readyState="interactive"` với tất cả JS sẵn sàng

Trong lúc deferred scripts đang chạy/chờ, `readyState` có thể đã là `"interactive"`. Nếu ứng dụng cần một thư viện cụ thể, hãy quản lý phụ thuộc, không suy từ một trạng thái tài liệu.

## 12. Ảnh có thể được chọn sau khi biết viewport, `sizes` và DPR

Một thẻ `img` có thể khai báo **nhiều ứng viên URL**:

```html
<img
  src="/images/lesson-640.webp"
  srcset="
    /images/lesson-640.webp 640w,
    /images/lesson-960.webp 960w,
    /images/lesson-1280.webp 1280w"
  sizes="(max-width: 40rem) 100vw, 40rem"
  width="1280"
  height="720"
  alt="Người học đang xem tài liệu HTML"
  style="max-width: 100%; height: auto">
```

Trình duyệt dùng thông tin như **viewport, dự kiến chiều rộng hiển thị, mật độ điểm ảnh, hỗ trợ định dạng, tình trạng môi trường** để chọn một ứng viên thích hợp. **Không phải tất cả URL trong `srcset` đều phải được tải.**

Vì vậy, không thể đọc từng URL từ trên xuống rồi kết luận trình duyệt sẽ phát request theo thứ tự ấy.

### `sizes` là mô tả độ rộng dự kiến, không phải CSS thay thế

- `srcset` với `640w`, `960w`, `1280w` mô tả **độ rộng thực của các file ảnh**.
- `sizes` mô tả ảnh dự kiến chiếm bao nhiêu không gian CSS tùy điều kiện.
- Trình duyệt kết hợp thông tin để chọn ứng viên.
- `width` và `height` trên `img` hỗ trợ **tỷ lệ khung hình**, giảm thay đổi bố cục đột ngột.

Đừng dùng `sizes="100vw"` nếu ảnh thực tế chỉ rộng một nửa viewport: điều này có thể khiến trình duyệt chọn file lớn hơn nhu cầu.

### `picture` có thể đổi nguồn theo điều kiện

```html
<picture>
  <source
    media="(max-width: 40rem)"
    srcset="/images/lesson-mobile.webp"
    type="image/webp">
  <img
    src="/images/lesson-desktop.webp"
    width="1200" height="675"
    alt="Ảnh minh họa bài học HTML">
</picture>
```

Người dùng màn hình nhỏ có thể nhận file khác người dùng desktop. Muốn tối ưu, phải xác định **tài nguyên mà browser thật sự yêu cầu**, không chỉ nhìn `src` của ảnh fallback.

## 13. Ảnh vùng nhìn đầu tiên và LCP

**Largest Contentful Paint (LCP)** là một chỉ số trải nghiệm liên quan đến thời điểm phần tử nội dung lớn nhất trong viewport được trình bày, theo quy tắc đo của chỉ số. Trên nhiều trang, phần tử ấy là **ảnh hero** hoặc khối văn bản lớn.

Một ảnh LCP quan trọng:

```html
<img
  src="/images/hero.webp"
  alt="Người học trao đổi trong phòng học trực tuyến"
  width="1200"
  height="675"
  loading="eager"
  fetchpriority="high">
```

Ba điều khác nhau:

- `src` trong HTML giúp URL được phát hiện sớm.
- `loading="eager"` yêu cầu không áp dụng cơ chế trì hoãn lazy của thuộc tính này.
- `fetchpriority="high"` **gợi ý** rằng tài nguyên có tầm quan trọng cao hơn mức browser tự suy ra.

Không bảo đảm cả ba cùng làm ảnh trở thành LCP trong mọi bố cục. Nếu phần tử lớn nhất là heading văn bản, chiến lược ưu tiên ảnh cũng không tự giải quyết thời điểm xuất hiện heading.

### Sai lầm: lazy-load ảnh LCP

```html
<!-- Thường là lựa chọn sai cho ảnh quan trọng ngay đầu màn hình -->
<img
  src="/images/hero.webp"
  alt="Ảnh chính của bài học"
  width="1200"
  height="675"
  loading="lazy">
```

`loading="lazy"` có thể trì hoãn request cho đến khi browser đánh giá vị trí ảnh sau layout/heuristic. Điều này gây **resource load delay** không cần thiết cho ảnh cần hiển thị sớm.

**Quy tắc thực hành:** không lazy-load ảnh được xác định là LCP, và hạn chế `fetchpriority="high"` vào những tài nguyên thật sự quan trọng sau khi đo.

## 14. `loading="lazy"` hữu ích cho nội dung dưới màn hình

Ví dụ một danh sách dài:

```html
<section aria-labelledby="gallery-title">
  <h2 id="gallery-title">Bài tập minh họa</h2>

  <figure>
    <img src="/images/task-1.webp"
         alt="Giao diện bài tập số một"
         width="800" height="450"
         loading="lazy"
         decoding="async">
    <figcaption>Bài tập 1: cấu trúc trang.</figcaption>
  </figure>

  <figure>
    <img src="/images/task-2.webp"
         alt="Giao diện bài tập số hai"
         width="800" height="450"
         loading="lazy"
         decoding="async">
    <figcaption>Bài tập 2: biểu mẫu.</figcaption>
  </figure>
</section>
```

Nếu những ảnh ở xa vùng nhìn, lazy loading có thể giúp tiết kiệm băng thông lúc đầu. Nhưng:

- “Lazy” **không có nghĩa chắc chắn không tải** cho đến đúng lúc ảnh hiện.
- Browser có thể dùng **ngưỡng khoảng cách** và điều kiện mạng riêng.
- Một ảnh ở ngay vùng nhìn hoặc gần đó có thể vẫn được tải sớm.
- Lazy loading không thay thế `alt`, `width`/`height` hoặc fallback nội dung.
- Đánh giá tác động đối với ảnh quan trọng thay vì gắn `loading="lazy"` cho tất cả.

### `decoding="async"` khác `loading="lazy"`

- `loading` gợi ý **khi nào bắt đầu tải**.
- `decoding` gợi ý **cách phối hợp giải mã ảnh với các công việc khác**.

`decoding="async"` không có nghĩa browser sẽ phát request muộn, và cũng không bảo đảm thứ tự ảnh xuất hiện. Đừng đánh đồng nó với `async` của script.

## 15. `fetchpriority`: gợi ý quan trọng, không phải mệnh lệnh

`fetchpriority` có thể được đặt trên những phần tử như `img`, `link` và `script` trong các trình duyệt hỗ trợ.

```html
<img src="/images/hero.webp"
     alt="Ảnh chính"
     width="1200" height="675"
     fetchpriority="high">

<img src="/images/thumbnail.webp"
     alt="Ảnh xem trước bài tập"
     width="320" height="180"
     fetchpriority="low">
```

Các giá trị:

| Giá trị | Ý định của tác giả | Không bảo đảm |
| --- | --- | --- |
| `high` | Ưu tiên tương đối cao hơn suy luận mặc định | Không ép tải xong đầu tiên |
| `low` | Có thể dành ưu tiên cho việc khác | Không cấm tài nguyên tải sớm |
| `auto` | Để browser tự quyết | Không có một mức cố định áp dụng mọi tài nguyên |

**Tác động của `fetchpriority` phụ thuộc browser** và bối cảnh. Engine có thể đã xếp ảnh quan trọng ở mức cao; thêm `high` có thể ít lợi ích. Nếu đánh dấu hàng chục tài nguyên là high, bạn làm **mất tính phân biệt**, tăng cạnh tranh băng thông.

### Gợi ý không giúp tài nguyên được phát hiện sớm nếu URL chưa tồn tại

Một ảnh nền chỉ nằm trong CSS thì `fetchpriority="high"` trên một `img` không liên quan **không làm ảnh nền tự xuất hiện trong HTML scanner**. Để xử lý phát hiện muộn, có thể cần `preload` hoặc đổi cách đặt tài nguyên.

Đây là khác biệt trọng yếu:

- **`preload`**: cung cấp **tham chiếu sớm** để bắt đầu việc lấy tài nguyên.
- **`fetchpriority`**: gợi ý **mức ưu tiên tương đối** khi browser quyết định xử lý việc lấy tài nguyên.

Hai tính năng bổ sung nhau nhưng **không thay thế nhau**.

## 16. `rel="preload"`: giúp phát hiện sớm tài nguyên cần cho trang hiện tại

Ví dụ ảnh nền quan trọng chỉ được phát hiện trong CSS:

```html
<head>
  <link rel="preload"
        href="/images/hero-background.webp"
        as="image"
        type="image/webp"
        fetchpriority="high">

  <link rel="stylesheet" href="/css/site.css">
</head>
```

```css
.hero {
  background-image: url("/images/hero-background.webp");
}
```

`preload` giúp browser biết về URL **ngay khi gặp hint**, thay vì chờ tải/phân tích CSS có khai báo `background-image`. Khi tài nguyên đó thật sự được dùng, browser có thể tái sử dụng response nếu các thuộc tính request tương thích.

### Những gì `preload` không làm

- Không chèn ảnh thành nội dung HTML.
- Không tự thêm CSS rule.
- Không tự chạy JavaScript được preload.
- Không bảo đảm giao diện đã vẽ hoặc tải thành công.
- Không có nghĩa mọi resource cần preload.
- Không phải cách tự làm một script có `defer` chạy sớm hơn mốc cho phép.

### `as` là thành phần rất quan trọng

```html
<link rel="preload" href="/css/site.css" as="style">
<link rel="preload" href="/images/hero.webp" as="image">
```

`as` mô tả **đích sử dụng/request destination** để browser áp dụng chính sách, mức ưu tiên và cách khớp request. Nếu thiếu/sai `as`, preload có thể không được tái sử dụng như kỳ vọng hoặc tạo request thừa.

Trong nhiều trang, CSS và ảnh `img` quan trọng **đã được khai báo trực tiếp rất sớm**; thêm preload trùng có thể không cải thiện gì. Hãy đo *resource load delay* trước khi quyết định.

## 17. `preload` có thể gây tải trùng hoặc lãng phí

Xét:

```html
<!-- Preload một URL -->
<link rel="preload"
      href="/images/hero-1280.webp"
      as="image">

<!-- Ảnh responsive có thể chọn URL khác -->
<img
  src="/images/hero-640.webp"
  srcset="
    /images/hero-640.webp 640w,
    /images/hero-1280.webp 1280w"
  sizes="(max-width: 40rem) 100vw, 40rem"
  alt="Hình minh họa khóa học"
  width="1280"
  height="720">
```

Nếu viewport/DPR khiến browser chọn `hero-640.webp`, preload của `hero-1280.webp` có thể trở thành một download **không dùng đến**. Đây là một lý do phải **đo tài nguyên thực tế được chọn**.

### Preload ảnh responsive có cơ chế riêng

```html
<link rel="preload"
      as="image"
      imagesrcset="
        /images/hero-640.webp 640w,
        /images/hero-1280.webp 1280w"
      imagesizes="(max-width: 40rem) 100vw, 40rem">
```

`imagesrcset`/`imagesizes` hỗ trợ browser chọn ứng viên phù hợp cho preload, tương tự `srcset`/`sizes` trên `img`. Với cách viết chỉ dùng `imagesrcset`, trình duyệt không hỗ trợ cơ chế responsive-preload có thể **không thực hiện preload**, thay vì tải nhầm một file fallback quá lớn.

Khi triển khai, cần bảo đảm **`imagesrcset`/`imagesizes` thực sự khớp với `img` dùng sau đó**. Nếu browser chọn ứng viên khác hoặc khác thông số request, có thể vẫn có tải thừa.

### CORS và thông số request cũng quan trọng

Một preload không khớp request thực tế ở các yếu tố như **URL, destination, mode/credentials, CORS** có thể không được tái sử dụng. Đặc biệt với font, thuộc tính `crossorigin` thường rất quan trọng, kể cả khi font cùng origin.

**Kiểm tra thực tế:** Network có hai request cùng URL không? Initiator là preload hay CSS/HTML? Browser có cảnh báo “preloaded but not used” không? Không kết luận preload thành công chỉ vì có thẻ `link`.

## 18. Preload font: dùng đúng tệp và CORS

Font từ CSS thường được phát hiện sau khi stylesheet đã được tải và browser biết font nào thực sự cần cho văn bản.

Ví dụ CSS:

```css
@font-face {
  font-family: "HocHTML";
  src: url("/fonts/hoc-html-regular.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "HocHTML", system-ui, sans-serif;
}
```

Khi đã đo được font này quan trọng cho vùng nhìn đầu tiên, có thể thử preload:

```html
<link rel="preload"
      href="/fonts/hoc-html-regular.woff2"
      as="font"
      type="font/woff2"
      crossorigin>
```

**Ghi nhớ:**

- `as="font"` mô tả đúng loại tài nguyên.
- `type="font/woff2"` là một khai báo loại tệp để UA quyết định nếu hỗ trợ.
- `crossorigin` cần cho preload font phù hợp với kiểu yêu cầu font, **ngay cả khi cùng origin**.
- URL font preload phải **khớp đúng file thật** được CSS dùng.
- `font-display: swap` cho phép dùng font dự phòng trong thời gian tải tùy chiến lược hiển thị font.

### Không preload mọi biến thể font

Nếu preload regular, bold, italic, nhiều font khác ngôn ngữ, chúng sẽ tranh băng thông với CSS, JS và ảnh quan trọng. Chỉ preload **font thực sự quan trọng và được dùng sớm**, có phép đo chứng minh.

Nếu mục tiêu là trang sử dụng được khi font không tải, một **fallback `system-ui` rõ ràng** quan trọng không kém thủ thuật ưu tiên.

## 19. `modulepreload`: dành cho module script, không phải classic script

`modulepreload` cho phép browser **tải sớm module**, chuẩn bị để dùng trong hệ thống module. Nó khác `preload as="script"` vì còn liên quan tới module map, phân tích/biên dịch module và các phụ thuộc.

```html
<link rel="modulepreload" href="/js/course-utils.js">
<script type="module" src="/js/main.js"></script>
```

`main.js` có thể import `course-utils.js`:

```js
// /js/main.js
import { formatTitle } from "./course-utils.js";

console.log(formatTitle("HTML"));
```

```js
// /js/course-utils.js
export function formatTitle(value) {
  return "Bài học: " + value;
}
```

**Không phải cứ có module là phải modulepreload tất cả phụ thuộc.** Browser đã có cơ chế tải module graph. Preload những module **được đo thấy phát hiện muộn nhưng thật sự cần sớm**; trình duyệt có thể xử lý phụ thuộc khác nhau theo implemention.

### `modulepreload` không tự thực thi module

Tệp được modulepreload **không chạy chỉ vì có link**; `script type="module"` hoặc `import` mới tạo điều kiện đánh giá theo quy tắc module.

Và cũng đừng dùng classic `defer` như một cách thay thế module dependency graph; hai cơ chế giải quyết những phần khác nhau của bài toán.

## 20. `preconnect` và `dns-prefetch`: chuẩn bị kết nối, không tải tài nguyên

Nếu trang cần tài nguyên quan trọng từ một origin khác, giai đoạn **DNS, thiết lập kết nối, TLS/QUIC** có thể tạo thêm độ trễ.

```html
<link rel="preconnect"
      href="https://static.example.com"
      crossorigin>
```

`preconnect` gợi ý browser **chuẩn bị kết nối sớm** tới origin đó khi phù hợp. Nó **không tải `site.css` hoặc `hero.webp` tự động**; request tài nguyên vẫn cần được kích hoạt bởi markup/CSS/JS.

```html
<link rel="dns-prefetch"
      href="//static.example.com">
```

`dns-prefetch` thường chỉ gợi ý **phân giải DNS sớm**, nhẹ hơn preconnect nhưng không chuẩn bị đầy đủ kết nối.

### Khi nào hữu ích?

- Có **origin ngoài** chắc chắn được dùng sớm.
- Chi phí tạo kết nối mới đáng kể.
- Không có sẵn kết nối có thể tái sử dụng.
- Việc preconnect không làm tranh tài nguyên với những kết nối quan trọng hơn.

### Khi nào không nên thêm?

- Đối với hàng chục origin theo dõi không chắc được dùng.
- Khi origin đã được kết nối sẵn hoặc hint không mang lợi ích.
- Khi thêm quá nhiều kết nối gây chi phí tài nguyên/cạnh tranh.

**Bảo mật và quyền riêng tư:** các kết nối sớm tới bên thứ ba cũng là một quyết định kiến trúc, không chỉ vấn đề tốc độ. Không thêm preconnect tới dịch vụ chưa được phép chỉ vì một công cụ tối ưu đề xuất.

## 21. `prefetch` khác `preload`: tài nguyên cho tương lai

`prefetch` thường là gợi ý tải tài nguyên **có thể cần cho điều hướng hoặc bước kế tiếp**, với mức ưu tiên và điều kiện tùy UA.

```html
<link rel="prefetch"
      href="/tai-lieu/bai-tiep-theo">
```

Một người học đang đọc bài hiện tại có thể sắp mở bài kế tiếp, nhưng **không chắc chắn**. Vì thế browser có thể quyết định có thực hiện prefetch hay không tùy băng thông, bộ nhớ cache, chính sách bảo mật và mức ưu tiên tác vụ hiện tại.

So sánh:

| Hint | Tài nguyên nhằm phục vụ | Tác động chính |
| --- | --- | --- |
| `preload` | **Trang hiện tại**, cần sớm | Phát hiện và yêu cầu sớm |
| `modulepreload` | **Module** dự kiến cần sớm | Nạp/chuẩn bị module sớm |
| `prefetch` | Có thể cần ở **bước sau** | Gợi ý fetch trước khi điều hướng |
| `preconnect` | Origin sắp cần kết nối | Chuẩn bị kết nối |
| `dns-prefetch` | Origin có thể cần | Chuẩn bị DNS |

**Không dùng `prefetch` thay `preload` cho ảnh hero của trang hiện tại.** Ngược lại, preload trước tất cả bài học tương lai sẽ tốn băng thông không cần thiết.

## 22. HTTP, băng thông và mức ưu tiên của server/CDN

Tại tầng mạng, request có thể chịu ảnh hưởng của:

- Độ trễ (RTT) và băng thông thực tế.
- Khoảng cách tới server, CDN và tình trạng cache edge.
- Chuyển hướng HTTP.
- Số kết nối, thiết lập TLS/QUIC, giới hạn máy chủ.
- HTTP/1.1 với giới hạn song song theo kết nối/origin trong nhiều triển khai.
- HTTP/2/HTTP/3 hỗ trợ nhiều luồng trên kết nối, nhưng vẫn có **flow control, congestion và tài nguyên hữu hạn**.
- Bộ lập lịch ưu tiên của browser và cách server/CDN xử lý tín hiệu ưu tiên.
- Cơ chế retry hoặc request bị hủy khi điều kiện trang thay đổi.

### HTTP/2/HTTP/3 không có nghĩa mọi request “cùng lúc, nhanh như nhau”

Nhiều stream có thể chia sẻ một kết nối nhưng **vẫn cạnh tranh băng thông và giới hạn mạng**. Một ảnh lớn có thể chiếm nhiều dữ liệu; một request quan trọng có thể bị server xử lý chậm. Hệ thống CDN cũng **không bắt buộc** tôn trọng thứ tự ưu tiên nội bộ của browser theo cùng cách.

`fetchpriority="high"` có thể ảnh hưởng tới ưu tiên nội bộ, có thể góp phần vào thông tin priority được truyền qua giao thức, nhưng **không phải cam kết end-to-end** rằng origin sẽ gửi tài nguyên ấy trước tất cả request khác.

### Tránh tối ưu bằng cách “đánh high hết”

Nếu CSS, JS, ảnh và font đều được gắn high, browser khó biết tài nguyên nào có giá trị lớn nhất. **Ưu tiên tài nguyên cụ thể, dựa trên đo lường**, không chỉ nhìn số lượng resource trên trang.

## 23. Cache, Service Worker và dữ liệu đã có sẵn

Một trang tải lại lần hai có thể khác lần đầu rất nhiều:

```text
Lần đầu:
  HTML → yêu cầu CSS/JS/ảnh → nhận từ mạng → lưu cache nếu được phép

Lần sau:
  HTML → kiểm tra cache → có tài nguyên dùng lại hoặc revalidate
         → một số request có thể không tải lại toàn bộ byte
```

Các cơ chế có thể gồm:

- Memory cache hoặc disk cache.
- HTTP cache với `Cache-Control`, `ETag` và phản hồi `304 Not Modified` trong tình huống revalidation.
- Service Worker can thiệp request trong phạm vi đã đăng ký, có thể trả nội dung từ cache hoặc chiến lược riêng.
- Cache của CDN hoặc reverse proxy trước origin.

### Vì sao không suy thứ tự từ một lần reload?

Một script đã nằm trong cache có thể hoàn tất **rất sớm**, trong khi ảnh phía trước ở HTML lại phải tải từ mạng. Ở lần khác, chính ảnh đó cũng được cache.

Khi đo:

1. Phân biệt **cold cache** và **warm cache**.
2. Ghi rõ có bật **Disable cache** trong DevTools không.
3. Kiểm tra Service Worker có tham gia không.
4. Quan sát cột Size/Transferred và Timing để biết nguồn dữ liệu.
5. Không so sánh một lần cold với một lần warm rồi kết luận attribute đã làm tăng tốc.

### Cache không làm mất quy tắc thứ tự thực thi

Dù `app.js` tải từ cache nhanh hơn `library.js`, hai classic parser-inserted `defer` vẫn phải được xét theo **thứ tự thực thi defer**, không theo thứ tự byte được nhận.

## 24. HTTP Early Hints và server có thể giúp phát hiện sớm

Trong một số kiến trúc, server có thể dùng phản hồi tạm thời **`103 Early Hints`** để cung cấp gợi ý về tài nguyên trước khi tài liệu HTML chính sẵn sàng.

Ví dụ định hướng:

```http
HTTP/1.1 103 Early Hints
Link: </css/site.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

Ý tưởng: nếu browser và hạ tầng hỗ trợ, nó có thể bắt đầu xem xét việc tải `site.css` **trước khi nhận hết response HTML cuối cùng**.

Không phải mọi server/CDN/browser đều triển khai hoặc tận dụng Early Hints theo cùng một cách. **Không mặc định rằng response 103 chắc chắn rút ngắn thời gian tải**, và không dùng nó để thay việc khai báo stylesheet chính xác trong HTML.

### Ranh giới bài học

Ở mức HTML căn bản, người học cần biết **phát hiện tài nguyên không chỉ bắt đầu từ thẻ đã được parser tạo thành DOM**. Những gợi ý ở tầng HTTP càng củng cố rằng thứ tự source không thể là quy tắc tuyệt đối để dự đoán thời gian.

## 25. Tài nguyên bị chặn, bỏ qua hoặc không cần request

Không phải URL có mặt trong HTML đồng nghĩa sẽ có một network request thành công.

Ví dụ:

```html
<img src="/images/illustration.webp"
     alt="Sơ đồ bài học"
     width="800"
     height="450"
     loading="lazy">

<link rel="stylesheet"
      href="/css/print.css"
      media="print">
```

Có thể xảy ra:

- Ảnh lazy ngoài viewport chưa được tải.
- CSS print tải theo mức ưu tiên khác, có thể bị trì hoãn.
- Tài nguyên đã ở cache nên không có chuyển dữ liệu mạng đáng kể.
- Chính sách CSP hoặc tiện ích chặn tài nguyên.
- Request bị hủy do điều hướng sang trang khác.
- Browser chọn URL khác trong `picture`/`srcset`.
- Tài nguyên `preload` không được dùng, hoặc hint bị UA bỏ qua.
- Phần tử bị xóa/thay đổi trước khi browser hoàn tất việc dùng tài nguyên.

**Đừng kết luận “tài nguyên không có trong Network nên HTML parser không đọc thẻ”.** Hãy kiểm tra DOM, trạng thái tải, bộ lọc Network, cache, chính sách và lựa chọn responsive.

## 26. Ví dụ hoàn chỉnh: trang tài liệu ưu tiên nội dung quan trọng

Đây là trang minh họa có thể triển khai với asset thật. Nó ưu tiên:

- HTML có ngữ nghĩa và đầy đủ nội dung chính.
- Stylesheet khai báo sớm.
- Một external classic script `defer` để nâng cấp trải nghiệm.
- Ảnh chính khai báo trực tiếp với kích thước và `alt`.
- Ảnh dưới vùng nhìn dùng lazy.
- Form tìm kiếm GET và link vẫn hoạt động khi JavaScript lỗi.

**Tệp HTML:**

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học cách tải tài nguyên web</title>

  <link rel="stylesheet" href="/assets/css/site.css">
  <script defer src="/assets/js/enhance.js"></script>
</head>
<body>
  <a href="#noi-dung" class="skip-link">
    Bỏ qua điều hướng
  </a>

  <header>
    <p>Thư viện WEB_HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/tai-lieu">Tài liệu</a>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Tài nguyên và tốc độ hiển thị</h1>

    <p>
      HTML cung cấp nội dung trước khi các nâng cấp
      JavaScript chạy xong.
    </p>

    <img
      src="/assets/images/hero-960.webp"
      srcset="
        /assets/images/hero-640.webp 640w,
        /assets/images/hero-960.webp 960w,
        /assets/images/hero-1280.webp 1280w"
      sizes="(max-width: 40rem) 100vw, 48rem"
      width="1280"
      height="720"
      loading="eager"
      fetchpriority="high"
      alt="Sơ đồ HTML, CSS và JavaScript được tải song song"
      class="hero">

    <form action="/tai-lieu"
          method="get"
          role="search">
      <label for="q">Từ khóa</label>
      <input id="q"
             name="q"
             type="search"
             required>
      <button type="submit">Tìm tài liệu</button>
    </form>

    <p id="status" role="status"></p>

    <section aria-labelledby="bai-title">
      <h2 id="bai-title">Bài học nổi bật</h2>
      <ul>
        <li>
          <a href="/tai-lieu/html-parser">
            HTML parser
          </a>
        </li>
        <li>
          <a href="/tai-lieu/resource-hints">
            Resource hints
          </a>
        </li>
      </ul>
    </section>

    <section aria-labelledby="anh-phu-title">
      <h2 id="anh-phu-title">Ảnh minh họa bổ sung</h2>

      <figure>
        <img
          src="/assets/images/example.webp"
          width="900" height="600"
          loading="lazy"
          decoding="async"
          alt="Ví dụ waterfall gồm nhiều request giao nhau">
        <figcaption>
          Các request có thể tải chồng lấp thay vì lần lượt.
        </figcaption>
      </figure>
    </section>

    <details>
      <summary>Vì sao không thể suy từ thứ tự HTML?</summary>
      <p>
        Browser xét nhiều điều kiện: discovery, priority,
        cache, network và phụ thuộc CSS/JS.
      </p>
    </details>
  </main>

  <footer>
    <p>Học HTML có ngữ nghĩa và dễ tiếp cận.</p>
  </footer>
</body>
</html>
```

**Tệp CSS `/assets/css/site.css`:**

```css
body {
  font: 1rem/1.6 system-ui, sans-serif;
  max-width: 56rem;
  margin: 2rem auto;
  padding: 0 1rem;
  color: #17212b;
  background: #fff;
}

.hero,
figure img {
  max-width: 100%;
  height: auto;
}

.skip-link {
  position: absolute;
  left: -10000px;
  top: 0;
}

.skip-link:focus {
  left: 1rem;
  top: 1rem;
  background: white;
  padding: 0.5rem;
}

a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid #205bb9;
  outline-offset: 3px;
}
```

**Tệp JavaScript `/assets/js/enhance.js`:**

```js
const input = document.querySelector("#q");
const status = document.querySelector("#status");

if (input && status) {
  input.addEventListener("input", () => {
    const value = input.value.trim();

    status.textContent = value
      ? "Bạn đang nhập: " + value
      : "";
  });
}
```

### Phân tích quyết định tải

1. CSS có URL trực tiếp trong `head`, browser có thể phát hiện sớm.
2. Script external `defer` có thể tải trong khi HTML tiếp tục parse, thực thi sau parsing và trước DCL theo quy tắc.
3. Ảnh hero được khai báo trong HTML, tránh phụ thuộc vào JS hoặc CSS nền để tìm URL.
4. `srcset`/`sizes` cho phép chọn file phù hợp, không tải mọi ứng viên.
5. `fetchpriority="high"` chỉ hợp lý nếu đã xác định đây là ảnh ảnh hưởng LCP của trang. Nếu không phải, nên bỏ.
6. Ảnh phụ được lazy-load, giảm tranh chấp tải ban đầu khi nằm ngoài vùng nhìn.
7. Khi JS lỗi, `form` vẫn gửi GET; khi CSS lỗi, nội dung, heading, link và label vẫn có ý nghĩa.
8. Khi ảnh lỗi, `alt` có thể cung cấp thông tin thay thế.

**Các đường dẫn trong mẫu chỉ là ví dụ.** Khi tự triển khai phải cung cấp asset và endpoint thật; mẫu không tự tạo ảnh/CSS/JS hoặc kết quả tìm kiếm trên server.

## 27. Một biến thể: khi ảnh nền CSS là nội dung quan trọng

Có trường hợp thiết kế buộc dùng ảnh nền lớn làm vùng giới thiệu. Nếu đo thấy URL bị phát hiện muộn, có thể cân nhắc:

```html
<head>
  <link rel="preload"
        href="/assets/images/hero-bg.webp"
        as="image"
        type="image/webp"
        fetchpriority="high">

  <link rel="stylesheet"
        href="/assets/css/site.css">
</head>
```

```css
.hero-banner {
  background-image: url("/assets/images/hero-bg.webp");
  background-size: cover;
  background-position: center;
}
```

**Nhưng:** nếu ảnh nền truyền tải thông tin không có ở nơi khác, CSS background **không có `alt`**. Hãy đưa thông tin ấy thành nội dung văn bản hoặc xem lại việc dùng `img`/`picture` để bảo đảm khả năng tiếp cận.

### Preload chỉ khi chứng minh được nhu cầu

Không nhất thiết đưa ví dụ preload này vào bản HTML hoàn chỉnh ở phần trước: ảnh hero của phần trước đã là `img` trong nguồn, còn preload thêm có thể gây tải thừa. **Hai ví dụ diễn đạt hai tình huống khác nhau**, không phải công thức “mọi trang đều phải thêm preload”.

## 28. Đo bằng DevTools Network: nhìn đúng các cột

Một quy trình kiểm tra:

1. Mở trang bằng trình duyệt mục tiêu.
2. Mở **DevTools → Network**.
3. Bật **Preserve log** khi cần theo dõi điều hướng, và **Disable cache** nếu đang đo cold-cache trong DevTools.
4. Chọn **network throttling** phù hợp để quan sát điều kiện mạng hạn chế.
5. Reload trang; giữ cùng thiết bị, viewport và điều kiện thử.
6. Đọc cột **Name/URL**, **Type**, **Initiator**, **Size/Transferred**, **Priority** (nếu có), **Waterfall/Timing**.
7. So **Start Time**, **response end** và thời điểm tài nguyên được sử dụng.
8. Mở **Headers** để xem cache headers, redirect, Content-Type, CORS/CSP khi cần.
9. Dùng **Elements** kiểm tra ảnh có `currentSrc` nào; DOM có đúng cấu trúc không.
10. Dùng **Performance** để liên hệ request với style, layout, script evaluation và render.
11. Thử tắt một request JS/CSS/ảnh để đánh giá fallback.
12. Ghi nhận browser, phiên bản, viewport, trạng thái cache và kết quả **nhiều lượt**, không chỉ một lần.

### `Initiator` giải thích đường phát hiện

- **Parser**: tài nguyên được phát hiện từ HTML ở một bước thích hợp.
- **CSS**: tài nguyên bắt nguồn từ stylesheet, chẳng hạn font/ảnh nền.
- **Script**: tài nguyên do JavaScript hoặc API được gọi.
- **Preload/Other**: có thể liên quan tới hint hoặc cơ chế nội bộ khác.

Tên hiển thị và cách gán Initiator **thay đổi tùy DevTools**. Dùng nó để điều tra, không coi một nhãn duy nhất là chuẩn liên trình duyệt.

### Cột `Priority` không phải hợp đồng thực thi

Ngay cả khi thấy “Highest” trên một stylesheet, điều đó không có nghĩa file sẽ được nhận xong trước mọi file khác. Hãy xem **thời gian thật** và **tài nguyên cạnh tranh**.

## 29. Resource Timing API: kiểm tra thời điểm đã đo được

Trong trình duyệt hỗ trợ Resource Timing API, có thể xem các bản ghi tài nguyên:

```js
const entries = performance.getEntriesByType("resource");

const rows = entries.map((entry) => ({
  url: entry.name,
  initiatorType: entry.initiatorType,
  startMs: Math.round(entry.startTime),
  endMs: Math.round(entry.responseEnd),
  durationMs: Math.round(entry.duration),
  transferBytes: entry.transferSize,
}));

console.table(rows);
```

Các trường mang ý nghĩa:

- `startTime`: mốc bắt đầu hoạt động fetch của resource theo Resource Timing, tính từ time origin của trang.
- `responseEnd`: mốc kết thúc nhận response theo định nghĩa API.
- `duration`: thời lượng được đo trong resource entry.
- `transferSize`: kích thước chuyển tải theo API khi được phép quan sát; nó **không đơn giản là kích thước file chưa nén**.
- `initiatorType`: loại khởi tạo khái quát như `img`, `script`, `link`, `fetch` tùy request.

### Giới hạn rất quan trọng của phép đo

1. Bản ghi phản ánh **các request đã được quan sát**, không phải mọi URL trong source.
2. Thông tin thời gian chi tiết của **cross-origin resources** có thể bị hạn chế nếu thiếu `Timing-Allow-Origin` thích hợp.
3. Cache/Service Worker có thể làm số liệu khác network “thô”; `transferSize` bằng 0 cần được giải thích theo bối cảnh.
4. Resource Timing **không cung cấp một cột priority chuẩn cho mọi tài nguyên** tương đương DevTools.
5. `responseEnd` không phải “ảnh đã paint” hoặc “JS đã hoàn tất nghiệp vụ”.
6. Tài nguyên lazy có thể chưa có entry khi bạn gọi hàm.
7. Dữ liệu có thể chịu giới hạn kích thước buffer và chính sách môi trường.

### Sắp xếp theo lúc bắt đầu hay kết thúc

```js
const assets = performance.getEntriesByType("resource");

const byStart = [...assets].sort(
  (a, b) => a.startTime - b.startTime
);

const byEnd = [...assets].sort(
  (a, b) => a.responseEnd - b.responseEnd
);

console.table(byStart.map((x) => ({
  name: x.name,
  start: Math.round(x.startTime),
  end: Math.round(x.responseEnd)
})));

console.table(byEnd.map((x) => ({
  name: x.name,
  start: Math.round(x.startTime),
  end: Math.round(x.responseEnd)
})));
```

Nếu thứ tự hai bảng khác nhau, bạn vừa thấy bằng chứng thực nghiệm rằng **request bắt đầu trước không bắt buộc kết thúc trước**.

## 30. Ví dụ timeline giả định: đọc mà không suy diễn quá mức

Giả sử một trang có tài nguyên từ cùng một server, network chưa cache và kết quả được ghi thành bảng (số **do bài tập đặt ra, không phải số đo thực tế**).

| Sự kiện | Mốc thời gian giả định tính từ điều hướng |
| --- | ---: |
| Browser nhận byte HTML đầu tiên | 30 ms |
| Phát hiện `site.css` | 40 ms |
| Phát hiện `app.js` (defer) | 55 ms |
| Phát hiện ảnh `hero.webp` | 90 ms |
| `app.js` nhận xong dữ liệu | 145 ms |
| HTML parser hoàn tất | 175 ms |
| `site.css` nhận xong và không còn chặn script | 260 ms |
| Deferred `app.js` được thực thi xong | 275 ms |
| `DOMContentLoaded` phát | 285 ms |
| `hero.webp` nhận xong | 380 ms |
| `load` phát (giả sử các điều kiện liên quan đã xong) | 410 ms |

Điều có thể kết luận từ dữ liệu giả định:

1. `app.js` **nhận xong trước `site.css`**, dù có thể được khai báo sau stylesheet.
2. Deferred script **không thực thi ngay khi tải xong**; nó còn chờ parser và những điều kiện liên quan.
3. `DOMContentLoaded` diễn ra **trước khi ảnh hero nhận xong**.
4. Mốc `load` trong ví dụ đến sau DCL và ảnh; **không có nghĩa `load` luôn chờ mọi request tương lai**.
5. Không thể suy ra ảnh hero được vẽ ở **đúng 380 ms** chỉ vì response kết thúc lúc ấy; còn giải mã/render.

Điều **không** thể kết luận chỉ từ bảng:

- Browser đã chọn mức Priority nào cho từng resource.
- Ảnh hero có là LCP hay không.
- LCP thực tế có tốt hơn sau khi thêm preload hay không.
- CSS có được phục vụ từ CDN hay không.
- Script có tạo thêm `fetch()` hay tác vụ render nào khác.

**Bài học về phương pháp:** trình bày rõ số liệu **quan sát**, **giả định** và **suy luận** để tránh tối ưu dựa trên câu chuyện không có bằng chứng.

## 31. Khi nào nên tối ưu và đo điều gì?

Đừng thay đổi mọi thứ cùng lúc. Hãy chọn **triệu chứng có thật**.

| Triệu chứng | Cần điều tra | Giải pháp có thể cân nhắc |
| --- | --- | --- |
| Ảnh LCP bắt đầu request muộn | URL được phát hiện từ HTML, CSS hay JS? | Đưa ảnh vào HTML; preload ảnh nền thật sự quan trọng |
| Ảnh LCP được phát hiện sớm nhưng tải chậm vì tranh băng thông | Priority, dung lượng, kết nối | Dùng ảnh nhỏ/phù hợp; thử `fetchpriority="high"` |
| Hàng loạt ảnh dưới màn hình tải sớm | Lazy loading, layout, kích thước | `loading="lazy"` cho ảnh phụ |
| Font làm chữ hiện muộn | CSS @font-face, font resource discovery, render behavior | Font fallback, `font-display`, preload font đã đo |
| JS chặn parser quá lâu | Script thường, main-thread work | `defer`, module, chia nhỏ và giảm JS |
| CSS chính đến muộn | Chuỗi `@import`, origin, cache | Khai báo sớm, rút ngắn chuỗi phụ thuộc |
| Nhiều file preload không dùng | URL/type/as/mode, request matching | Bỏ preload thừa, sửa thuộc tính |
| Request qua origin ngoài có thiết lập kết nối tốn thời gian | DNS, connection, handshake | Preconnect có chọn lọc |
| Dữ liệu API chậm | Backend, payload, caching | Tối ưu API/hiển thị trạng thái; HTML fallback |
| Trang JS lỗi là trắng | Cấu trúc server-rendered, progressive enhancement | Giữ nội dung và đường thao tác gốc |

Các chỉ số có thể liên quan: **LCP**, thời gian phản hồi tài liệu, resource load delay, transfer size, thời gian main thread, khả năng tương tác và **CLS** khi ảnh thiếu kích thước. Tập chỉ số phù hợp phụ thuộc mục tiêu; không có một attribute HTML duy nhất tối ưu mọi thứ.

### Thay một biến mỗi lần

Ví dụ thử `fetchpriority="high"` cho ảnh LCP:

1. Xác định ảnh thật sự có ảnh hưởng đến LCP.
2. Ghi số đo nền với cùng điều kiện thử.
3. Chỉ đổi `fetchpriority` trên ảnh đó.
4. Lặp lại nhiều lượt với cold/warm cache tách biệt.
5. Quan sát LCP, request start/finish và tài nguyên khác có bị chậm hơn không.
6. Giữ thay đổi nếu hiệu quả thực và không gây hồi quy đáng kể.

## 32. Khả năng tiếp cận và tải tài nguyên là hai bài toán liên hệ

Một trang tải nhanh nhưng chỉ có icon không tên hoặc form không có `label` vẫn khó sử dụng. Ngược lại, HTML ngữ nghĩa giúp giao diện **giữ được giá trị ngay khi chưa tải mọi CSS/JS/ảnh**.

### Ví dụ đúng ngữ nghĩa

```html
<main>
  <h1>Tra cứu tài liệu HTML</h1>

  <form action="/tai-lieu" method="get">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" name="q" type="search">
    <button type="submit">Tìm</button>
  </form>

  <figure>
    <img src="/images/flow.webp"
         width="960" height="540"
         alt="Sơ đồ: HTML dẫn tới DOM; CSS dẫn tới kiểu hiển thị; JavaScript bổ sung tương tác.">
    <figcaption>Luồng xử lý cơ bản của trang web.</figcaption>
  </figure>
</main>
```

Khi ảnh lỗi, văn bản `alt` vẫn chứa **thông tin quan trọng**. Khi JS lỗi, nút submit và form có hành vi HTML gốc nếu endpoint tồn tại. Khi CSS không tải, heading và label vẫn có quan hệ rõ.

### Các lỗi thiết kế liên quan

- Dùng CSS background cho **thông tin duy nhất** mà không có văn bản tương ứng.
- Dùng `div onclick` làm link, nên khi script lỗi không thể điều hướng.
- Tạo toàn bộ heading/form sau một API request; khi API chậm thì trang ban đầu không có nội dung.
- Lazy-load ảnh mang thông tin cần đọc ngay đầu trang rồi không có alternative.
- Thay văn bản thực bằng icon font tải từ mạng; khi font lỗi, người dùng chỉ thấy ô vuông không có nhãn.

**Không phải mọi hình ảnh phải có `alt` dài**; ảnh trang trí có thể dùng `alt=""`. Hãy lựa chọn theo **thông tin ảnh truyền đạt trong ngữ cảnh**.

## 33. Thực hành: nhận diện sai lầm từ vị trí tài nguyên

**Bối cảnh:** nhóm phát triển một trang bài học WEB_HTML. Người quản lý cho rằng “thẻ nào xuất hiện trước trong HTML sẽ tải trước” và yêu cầu đưa mọi tài nguyên lên đầu `head`, gắn `fetchpriority="high"` cho tất cả. Bạn cần giải thích các rủi ro và thiết kế một phương án đo.

### Mã ban đầu cố tình có vấn đề

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thư viện bài học</title>

  <link rel="preload" href="/images/hero-1280.webp" as="image">
  <link rel="preload" href="/images/gallery.webp" as="image">
  <link rel="preload" href="/fonts/regular.woff2" as="font">

  <script src="/js/app.js"></script>
  <link rel="stylesheet" href="/css/site.css">
</head>
<body>
  <div class="big-title">Học HTML</div>
  <div class="hero"></div>

  <img src="/images/gallery.webp"
       fetchpriority="high"
       width="800"
       height="500">

  <input id="q" placeholder="Tìm bài">
  <div onclick="runSearch()">Tìm</div>
</body>
</html>
```

Trong CSS:

```css
.hero {
  background-image: url("/images/hero-mobile.webp");
}
```

Giả sử **ở viewport đang kiểm thử**, `hero-mobile.webp` mới là ảnh thật được áp dụng làm nền của vùng đầu trang; ảnh gallery nằm sâu dưới màn hình.

### Yêu cầu

1. Tại sao preload `hero-1280.webp` có thể là request thừa?
2. Vì sao script thường trong `head` có thể kéo dài thời gian parse?
3. Đổi script sang cơ chế phù hợp nếu script chỉ cần khởi tạo DOM và không phụ thuộc thứ tự async.
4. Nên xử lý ảnh gallery thế nào khi nằm dưới vùng nhìn?
5. `fetchpriority="high"` trên gallery có hợp lý không?
6. Nếu vẫn dùng ảnh nền hero và đã xác định đây là tài nguyên quan trọng, có thể chọn hint nào?
7. Nếu preload font, thiếu thuộc tính quan trọng nào và còn cần điều kiện khớp nào?
8. Sửa heading, ô tìm kiếm và nút để dùng HTML có ngữ nghĩa và sử dụng được khi JS lỗi.
9. Nêu tối thiểu **bốn cột/nguồn thông tin** trong DevTools cần xem trước khi kết luận tối ưu.
10. Cho ba request X/Y/Z có start lần lượt 40/60/70 ms, end lần lượt 250/110/180 ms. Hãy nêu thứ tự **bắt đầu** và **hoàn tất**.
11. Giải thích tại sao `DOMContentLoaded` không thể dùng làm mốc “ảnh hero đã vẽ”.
12. Đề xuất một thử nghiệm A/B nhỏ chỉ thay **một biến**; nêu điều kiện so sánh.
13. Khi JS/CSS đều lỗi, trang nên còn chức năng gì?
14. Vì sao gắn `high` cho mọi resource có thể làm ưu tiên mất ý nghĩa?
15. Nêu trường hợp **đặt `preload` không hề giúp** vì tài nguyên đã được phát hiện sớm.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

### Câu 1–7: Phân tích cơ chế tải

1. CSS thực tế dùng `hero-mobile.webp`, không phải `hero-1280.webp`. Preload file không sử dụng có thể lãng phí băng thông.
2. Classic `<script src>` không có `async`/`defer` có thể chặn HTML parser trong lúc tải/chạy.
3. Nếu là classic external script cần DOM, có thể dùng `<script defer src="/js/app.js"></script>`. Nếu kiến trúc dùng module, `type="module"` có cơ chế defer mặc định.
4. Với gallery ở xa vùng nhìn: cân nhắc `loading="lazy"`, giữ `width`/`height` và `alt` phù hợp.
5. Không nên đặt high cho ảnh không quan trọng ở vùng nhìn ban đầu nếu nó tranh băng thông với ảnh chính.
6. Nếu ảnh nền thực sự cần tải sớm và được phát hiện muộn qua CSS, cân nhắc `rel="preload" as="image" href="/images/hero-mobile.webp" fetchpriority="high"`, nhưng chỉ sau khi xác minh đúng URL và đo hiệu quả.
7. Preload font thường cần `crossorigin`. Còn phải khớp URL, kiểu request, font thực sự dùng; có thể không cần preload nếu font không nằm trên đường găng.

### Câu 8: Một bản HTML sửa cấu trúc

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện bài học</title>

  <link rel="stylesheet" href="/css/site.css">
  <script defer src="/js/app.js"></script>
</head>
<body>
  <main>
    <h1>Học HTML</h1>

    <p>
      Tìm bài học theo từ khóa hoặc chọn một tài liệu
      trong danh sách bên dưới.
    </p>

    <form action="/tai-lieu" method="get" role="search">
      <label for="q">Từ khóa</label>
      <input id="q" name="q" type="search">
      <button type="submit">Tìm</button>
    </form>

    <h2>Tài liệu nổi bật</h2>
    <ul>
      <li>
        <a href="/tai-lieu/cau-truc">
          Cấu trúc tài liệu
        </a>
      </li>
    </ul>

    <img src="/images/gallery.webp"
         width="800"
         height="500"
         loading="lazy"
         alt="Ví dụ minh họa giao diện bài tập">
  </main>
</body>
</html>
```

Nếu ảnh hero là **nội dung thông tin** chứ không phải trang trí, nên đưa nó vào HTML như một `img` với `alt` phù hợp, thay vì chỉ là background không có phương án thay thế.

### Câu 9: DevTools

Kiểm tra `Network → Initiator`, `Priority`, `Waterfall/Timing`, `Size/Transferred`, trạng thái cache, response headers, `Performance` và `Elements` để biết `currentSrc` thực tế.

### Câu 10: Thứ tự

```text
Bắt đầu: X (40) → Y (60) → Z (70)
Hoàn tất: Y (110) → Z (180) → X (250)
```

Đây là ví dụ rõ ràng cho thấy **thứ tự bắt đầu khác thứ tự nhận xong**.

### Câu 11–15: Kết luận kỹ thuật

11. DCL không trực tiếp đợi ảnh; tải/giải mã/vẽ ảnh có các điều kiện riêng.
12. Chẳng hạn: kiểm tra **chỉ một thay đổi** preload đúng ảnh nền so với không preload, giữ cùng viewport, băng thông, browser, trạng thái cache; chạy nhiều lượt và so request start, LCP, tải thừa.
13. Heading, văn bản, link, form GET và nội dung đã được render từ HTML vẫn đọc và thao tác được nếu endpoint tồn tại.
14. Khi mọi request được gợi ý ưu tiên cao, tài nguyên ít quan trọng có thể tranh chấp băng thông với tài nguyên chính.
15. Khi ảnh LCP đã được `img src` phát hiện ngay đầu HTML và browser đã ưu tiên đủ, preload bổ sung có thể không cải thiện kết quả.

**Lưu ý:** các đường dẫn trong đáp án là ví dụ; cần tạo file/endpoint thật khi chạy. Kết luận về hiệu năng phải dựa trên **số đo**, không chỉ cú pháp.

</details>

## 34. Những lỗi phổ biến và cách khắc phục

### Lỗi 1: “Thẻ đứng trước tải xong trước”

**Sai.** Source order chỉ là một trong những yếu tố phát hiện. **Sửa:** đo start/end riêng và kiểm tra cache, ưu tiên, network.

### Lỗi 2: Đồng nhất preload với ưu tiên cao nhất

`preload` làm tài nguyên được biết sớm; mức ưu tiên vẫn phụ thuộc loại request và browser. **Sửa:** dùng `fetchpriority` có chọn lọc nếu thật sự cần và đo tác động.

### Lỗi 3: Gắn `fetchpriority="high"` cho mọi tài nguyên

Làm cạnh tranh băng thông và mất tín hiệu phân biệt. **Sửa:** chỉ ưu tiên một số tài nguyên có ảnh hưởng rõ, ví dụ ảnh LCP đã xác định.

### Lỗi 4: Preload ảnh sai URL so với ảnh được dùng

Thường gặp với ảnh responsive, CSS theo media hoặc variant mới. **Sửa:** xem `currentSrc`/style thực tế, dùng `imagesrcset`/`imagesizes` khi phù hợp, tránh download thừa.

### Lỗi 5: Dùng `loading="lazy"` cho ảnh LCP

Có thể trì hoãn request ảnh quan trọng. **Sửa:** để eager và thử high nếu browser ưu tiên chưa đủ.

### Lỗi 6: Lazy-load mọi ảnh rồi cho rằng không ảnh nào tải cho đến khi cuộn

Trình duyệt có heuristics và khoảng cách. **Sửa:** hiểu lazy là cơ chế tùy UA, kiểm thử ở viewport mục tiêu.

### Lỗi 7: Coi `decoding="async"` là `loading="lazy"`

Hai thuộc tính tác động tới các bước khác nhau. **Sửa:** lựa chọn theo nhu cầu tải/giải mã.

### Lỗi 8: Dùng `preconnect` như cách tải trước CSS

`preconnect` chuẩn bị kết nối, **không request CSS**. **Sửa:** dùng link stylesheet/preload phù hợp nếu thực sự cần lấy tài nguyên.

### Lỗi 9: Dùng `prefetch` để tải ảnh chính của trang hiện tại

Prefetch hướng tới tài nguyên có thể cần sau. **Sửa:** dùng ảnh trong HTML hoặc preload cho tài nguyên trang hiện tại nếu có lý do.

### Lỗi 10: Preload tất cả font

Font không cần ngay có thể tranh băng thông. **Sửa:** dùng font fallback, font-display và preload chỉ font thật sự dùng sớm.

### Lỗi 11: Preload font thiếu `crossorigin`

Có thể khiến request preload và request font thực tế không khớp, gây tải trùng. **Sửa:** chỉ định `as="font"`, kiểu phù hợp và `crossorigin`.

### Lỗi 12: Quên `as` hoặc khai báo sai request destination

Có thể giảm khả năng tái sử dụng response. **Sửa:** đặt đúng `as="image"`, `"style"`, `"font"`... theo tài nguyên.

### Lỗi 13: Nghĩ `defer` khiến file nhận xong theo thứ tự HTML

Defer bảo đảm **thứ tự thực thi** trong nhóm classic parser-inserted tương ứng, không ép thứ tự response end. **Sửa:** phân biệt network và execution timeline.

### Lỗi 14: Dùng `async` cho hai script có phụ thuộc thứ tự

Không có bảo đảm chạy tuần tự. **Sửa:** classic defer có thứ tự hoặc module imports.

### Lỗi 15: Tưởng `DOMContentLoaded` chờ mọi ảnh

Không trực tiếp. **Sửa:** theo dõi tải/giải mã ảnh riêng và kiểm tra LCP/render nếu mục tiêu là thị giác.

### Lỗi 16: Tưởng CSS chậm không thể ảnh hưởng DCL

Stylesheet chặn script có thể làm deferred scripts chờ, khiến DCL đến muộn **gián tiếp**. **Sửa:** phân tích dependency.

### Lỗi 17: Chỉ nhìn một lần tải cache nóng

Dễ dẫn tới kết luận sai. **Sửa:** phân biệt cold/warm cache, kiểm soát viewport/network và chạy nhiều lượt.

### Lỗi 18: Coi cột DevTools Priority là chuẩn toàn cầu

Tên và thuật toán tùy browser. **Sửa:** ghi browser/version và đo tác động thực tế.

### Lỗi 19: Dùng `transferSize === 0` để khẳng định không tải gì

Có thể do cache hoặc giới hạn Timing-Allow-Origin. **Sửa:** xem Initiator, Headers, Size, cache và chính sách timing.

### Lỗi 20: Chỉ dựa vào thứ tự Network để đánh giá khả năng tiếp cận

**Sửa:** kiểm tra heading, landmark, `label`, `alt`, bàn phím và fallback khi JS/CSS/ảnh bị lỗi.

### Lỗi 21: Đưa toàn bộ nội dung vào JS dù muốn trang dùng được khi JS lỗi

**Sửa:** cung cấp HTML ban đầu có ý nghĩa, giữ link/form gốc, dùng JS để nâng cấp.

### Lỗi 22: Coi `link rel="preload"` như bộ sửa mọi chậm trễ

Preload có thể tranh băng thông, tải nhầm variant hoặc tạo request không được dùng. **Sửa:** giải quyết nguyên nhân phát hiện muộn, tối ưu file và đo lại.

### Lỗi 23: Quên URL ở CSS có thể được phát hiện muộn

Ví dụ `background-image` hoặc `@import`. **Sửa:** kiểm tra Initiator/dependency chain; cân nhắc HTML trực tiếp hoặc preload khi phù hợp.

### Lỗi 24: Coi một ảnh “đã tải xong” là “đã được vẽ”

Giải mã, layout, paint còn là các bước khác. **Sửa:** dùng Performance/LCP/image events theo mục tiêu.

### Lỗi 25: Quên kiểm tra response bị chặn, hủy, redirect hoặc được phục vụ bởi Service Worker

**Sửa:** xem Network/Console/Application và thử trong cấu hình có/không cache/Service Worker khi cần.

## 35. Câu hỏi tự kiểm tra

1. Thứ tự HTML có luôn quyết định thứ tự request bắt đầu không?
2. Phân biệt *discovery time* với *responseEnd*.
3. Vì sao request B có thể hoàn tất trước A dù B được khai báo sau?
4. Speculative/preload scanner giúp việc gì?
5. Vì sao ảnh nền CSS thường có nguy cơ được phát hiện muộn?
6. HTML trực tiếp có thể giúp ảnh LCP được phát hiện sớm bằng cách nào?
7. Khi nào `loading="lazy"` không phù hợp?
8. `fetchpriority="high"` là lệnh hay gợi ý?
9. `fetchpriority` có tự khiến một URL chỉ nằm trong CSS được phát hiện sớm không?
10. `preload` và `fetchpriority` khác nhau ở điểm gì?
11. Tại sao `as` quan trọng với preload?
12. Preload ảnh responsive cần chú ý `imagesrcset`/`imagesizes` như thế nào?
13. Tại sao preload font thường cần `crossorigin`?
14. `preconnect` có tải `.woff2` hay `.js` cụ thể không?
15. `dns-prefetch` và `preconnect` khác nhau ở mức chuẩn bị nào?
16. `prefetch` thích hợp cho trang hiện tại hay bước tương lai?
17. `modulepreload` có tự chạy module không?
18. Hai classic `defer` scripts có thể nhận xong đảo thứ tự rồi vẫn chạy theo markup không?
19. `async` có giữ thứ tự giữa nhiều scripts không?
20. `DOMContentLoaded` có trực tiếp chờ mọi stylesheet và ảnh không?
21. Vì sao CSS có thể gián tiếp làm DCL muộn?
22. `window.load` có phải chứng minh mọi dữ liệu API đã sẵn sàng không?
23. HTTP/2/3 có loại bỏ hoàn toàn việc cạnh tranh băng thông không?
24. Vì sao cold/warm cache phải được đo riêng?
25. `performance.getEntriesByType("resource")` có cung cấp thứ tự paint không?
26. Vì sao Priority trong DevTools không phải một thuật toán chuẩn liên browser?
27. Khi JS 404, một form GET có thể làm được gì?
28. Khi ảnh không tải, `alt` giúp gì?
29. Tại sao không nên preload mọi tài nguyên “để chắc chắn nhanh”?
30. Kết luận hiệu năng nên dựa trên những phép đo nào?

**Tự đối chiếu ngắn:** 1 không; 4 phát hiện URL sớm; 7 ảnh LCP/đầu màn hình; 8 gợi ý; 9 không; 10 discovery khác priority; 14 không; 17 không; 18 có; 19 không; 23 không; 25 không.

## 36. Danh sách kiểm tra trước khi xuất bản

- [ ] Đã xác định nội dung và thao tác nào **quan trọng nhất** với người dùng?
- [ ] Phân biệt thứ tự **source**, **discovery**, **request start**, **response end**, **execution** và **paint**?
- [ ] HTML ban đầu có heading, văn bản, link và form đủ dùng khi JS lỗi?
- [ ] Trang có `lang`, `meta charset` và viewport phù hợp?
- [ ] Link là `a href`, nút hành động là `button`, form có `label` và `name`?
- [ ] Ảnh thông tin có `alt`; ảnh trang trí được xử lý đúng?
- [ ] Ảnh có `width`/`height` hoặc cơ chế giữ tỷ lệ để giảm layout shift?
- [ ] Tài nguyên cần sớm có URL được phát hiện rõ trong HTML khi hợp lý?
- [ ] Đã kiểm tra ảnh nền CSS và ảnh tạo từ JS có bị phát hiện muộn?
- [ ] Đã xác định ảnh nào thật sự có ảnh hưởng LCP?
- [ ] Không lazy-load ảnh LCP hoặc ảnh quan trọng đầu màn hình?
- [ ] `loading="lazy"` chỉ dùng cho ảnh/iframe phù hợp và đã kiểm thử?
- [ ] `srcset`/`sizes` phù hợp kích thước ảnh hiển thị?
- [ ] Khi dùng `picture`, đã xác nhận URL browser thật sự chọn?
- [ ] `fetchpriority="high"` được dùng có chọn lọc, không rải khắp trang?
- [ ] Có phép đo trước/sau khi tăng hoặc giảm priority?
- [ ] Nếu dùng preload, URL có thực sự cần cho **trang hiện tại**?
- [ ] `as` và `type` (khi có) đúng với loại tài nguyên?
- [ ] Preload và request thực tế khớp URL/mode/CORS/credentials?
- [ ] Với font preload, có `crossorigin` phù hợp?
- [ ] Font được dùng sớm hay preload đang lãng phí băng thông?
- [ ] Với ảnh responsive preload, đã xét `imagesrcset`/`imagesizes`?
- [ ] Không preload trùng tài nguyên đã được phát hiện rất sớm mà không có lý do?
- [ ] `modulepreload` chỉ dùng cho module cần sớm khi đã có bằng chứng?
- [ ] `prefetch` chỉ áp dụng cho nhu cầu tương lai phù hợp?
- [ ] `preconnect`/`dns-prefetch` chỉ tới origin thực sự có ích?
- [ ] Đã nhận biết stylesheet render-blocking và các phụ thuộc CSS?
- [ ] Classic script có `defer`/`async` phù hợp với quan hệ phụ thuộc?
- [ ] Không suy thứ tự thực thi của async từ thứ tự HTML?
- [ ] Không coi `DOMContentLoaded` hoặc `load` là “mọi thứ đã xong”?
- [ ] Đã kiểm tra cache/Service Worker/redirect nếu kết quả khó giải thích?
- [ ] Đã xem Network Initiator, Priority, Timing, Size, Headers?
- [ ] Đã dùng Performance hoặc dữ liệu LCP khi mục tiêu là hiển thị?
- [ ] Đã đo với viewport và mức mạng phù hợp người dùng thực?
- [ ] Đã tách cold-cache và warm-cache?
- [ ] Đã thử CSS, JS, ảnh hoặc API trả lỗi?
- [ ] Không dùng Resource Timing `responseEnd` làm thời điểm paint?
- [ ] Không ghi nhận “cải thiện” chỉ từ một lượt thử không kiểm soát?
- [ ] Đã xét tác động tới tài nguyên khác khi nâng priority?
- [ ] Máy chủ/endpoint vẫn xác thực dữ liệu và quyền; tối ưu tải không thay bảo mật?

## 37. Ghi nhớ

- **Thứ tự HTML không bảo đảm thứ tự tải tài nguyên.** Phân biệt **phát hiện**, **yêu cầu**, **nhận xong**, **thực thi**, **giải mã** và **hiển thị**.
- Trình duyệt có **HTML parser, preload scanner, scheduler, cache và network stack**; tài nguyên từ CSS/JS có thể được phát hiện muộn, còn các request có thể tải đồng thời.
- **Mức ưu tiên là tương đối, phụ thuộc browser**, có thể thay đổi và không cam kết response nào về trước.
- **`fetchpriority` là hint**, không phải lệnh ép thứ tự. Dùng có chọn lọc cho tài nguyên quan trọng đã xác định.
- **`preload` giúp phát hiện sớm**, nhưng nếu URL/type/CORS không khớp hoặc tài nguyên không dùng, nó có thể gây request thừa.
- **`preconnect`/`dns-prefetch` chuẩn bị kết nối/DNS**; **`prefetch`** hướng tới nhu cầu có thể xảy ra sau; **`modulepreload`** chuẩn bị module.
- **`srcset`/`sizes` và `picture`** khiến browser chọn ảnh phù hợp; không phải mọi URL được liệt kê đều được tải.
- **Không lazy-load ảnh LCP**. Dùng lazy cho ảnh phụ ở xa vùng nhìn, đồng thời giữ `alt` và kích thước để đảm bảo trải nghiệm.
- **CSS có thể chặn render và gián tiếp trì hoãn DCL**; classic `defer` giữ thứ tự thực thi theo tài liệu, khác thứ tự tải xong; `async` không có bảo đảm thứ tự.
- **Cache, HTTP/2/3, CDN, Service Worker và trạng thái mạng** làm kết quả thực tế khác giữa lần thử và môi trường.
- **Đo trước khi kết luận:** Network Initiator/Timing/Priority, Resource Timing, Performance, LCP và phản hồi khi tài nguyên lỗi.
- **Tối ưu tải không thay HTML ngữ nghĩa.** Nội dung, heading, liên kết, nhãn biểu mẫu và đường tương tác gốc giúp trang vẫn dùng được khi mạng, CSS hoặc JavaScript gặp vấn đề.

**Tài liệu tham khảo:**

- [WHATWG HTML Living Standard – Loading web pages](https://html.spec.whatwg.org/multipage/browsing-the-web.html): điều hướng, nạp tài liệu và các mốc liên quan.
- [WHATWG HTML Living Standard – The `link` element](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element): các liên kết và resource hints.
- [WHATWG HTML Living Standard – The `script` element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): classic/module, `async` và `defer`.
- [MDN – `fetchpriority`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority): các giá trị ưu tiên và giới hạn phụ thuộc browser.
- [MDN – `link` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): `as`, `imagesrcset`, `imagesizes` và preload.
- [MDN – `modulepreload`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload): chuẩn bị module sớm.
- [MDN – `preload`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): thời điểm phát hiện và điều kiện tái sử dụng.
- [MDN – Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API/Resource_timing): đo start/end và giới hạn quan sát timing.
- [MDN – HTML img loading](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img#loading): lazy/eager và ảnh.
- [web.dev – Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): preload scanner, resource discovery và chuỗi phụ thuộc.
- [web.dev – Resource hints](https://web.dev/learn/performance/resource-hints): preload, preconnect, prefetch và sử dụng có chọn lọc.
- [web.dev – Optimize resource loading with Fetch Priority](https://web.dev/articles/fetch-priority): priority hint, quan hệ với preload và cách đánh giá.
- [web.dev – Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp): phát hiện sớm và ưu tiên ảnh LCP.
- [W3C WAI – Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế và nội dung hình ảnh.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): form có nhãn và thao tác gốc.
