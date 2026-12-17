# Tương tác giữa stylesheet, script và thời điểm nội dung xuất hiện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích trình duyệt biến HTML, CSS và JavaScript thành trang hiển thị: **HTML parser → DOM**, **CSS → quy tắc kiểu/CSSOM**, **style calculation → layout → paint → compositing**, với JavaScript có thể đọc, thay đổi hoặc trì hoãn từng giai đoạn.
- Phân biệt **parser-blocking**, **script-blocking**, **render-blocking**, **tải tài nguyên song song** và **main-thread blocking**; không dùng các thuật ngữ “chặn tải trang” như một khái niệm duy nhất.
- Giải thích vì sao `<link rel="stylesheet">` ở `<head>` thường chặn render ban đầu, trong khi classic `<script src>` không có `async`/`defer` thường chặn parser.
- Phân tích trường hợp **stylesheet đang tải làm script parser-blocking phải đợi**, khiến HTML phía sau script cũng xuất hiện muộn dù CSS không trực tiếp chặn parser.
- Chọn `defer`, `async`, `type="module"` hoặc classic script đúng nhu cầu; nêu các giới hạn của script inline và thứ tự chạy.
- Phân biệt `document.readyState`, `DOMContentLoaded`, `window.load`, **First Contentful Paint (FCP)**, **Largest Contentful Paint (LCP)** và **Cumulative Layout Shift (CLS)** trong việc đánh giá thời điểm người dùng thấy nội dung.
- Hiểu tác động của `media` trên stylesheet, CSS `@import`, font web, hình ảnh, preload và mức ưu tiên tải đến trải nghiệm hiển thị.
- Tạo trang HTML **đúng ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi JS/CSS tải chậm hoặc lỗi**, với biểu mẫu và liên kết native trước, JavaScript chỉ tăng cường.
- Dùng DevTools Network/Performance/Elements/Computed/Accessibility cùng Navigation Timing để phân biệt lỗi CSS tải chậm, script chặn parser, script nặng, chưa paint hoặc dữ liệu chưa tới.
- Tự thực hành các tình huống, giải thích quan hệ nhân–quả và sửa mã thay vì chỉ đổi tất cả script sang `async` hay preload mọi tài nguyên.

Bài thuộc chương **CSS và JavaScript trong HTML** của module **WEB_HTML**. Mục tiêu rộng của module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang **vẫn dùng được khi tải chậm hoặc gặp lỗi**. Ở đây, trọng tâm là sự phối hợp giữa **stylesheet**, **script** và **thời điểm người dùng thực sự thấy hoặc sử dụng được nội dung**, chứ không chỉ học cú pháp `<link>` hay `<script>`.

> **Ý chính:** Có HTML trong response, có node trong DOM, có CSS được tải, JavaScript đã chạy và người dùng nhìn thấy nội dung là **những mốc khác nhau**. Tối ưu trang cần biết thứ gì đang chặn **parser**, thứ gì chặn **render**, và thứ gì chỉ chặn **main thread**.

## 1. Trình duyệt phối hợp HTML, CSS và JavaScript ra sao?

Một sơ đồ khái niệm:

~~~text
HTTP navigation → HTML bytes
                     │
                     ▼
              HTML parser
                     │
             tạo DOM tăng dần ──────────────────────────┐
                     │                                  │
                     ├─ phát hiện <link> stylesheet     │
                     │          │                       │
                     │          ▼                       │
                     │      tải/parse CSS               │
                     │          │                       │
                     │        CSSOM / style rules       │
                     │          │                       │
                     └──────────┴──────────────┐        │
                                               ▼        ▼
                                         style calculation
                                               │
                                               ▼
                                           layout
                                               │
                                               ▼
                                        paint/composite
                                               │
                                               ▼
                                          màn hình

HTML parser ── phát hiện <script> ── tải/thực thi JavaScript
                                       │
                            đọc/thay DOM, CSSOM, style
                                       │
                            gây thêm layout/paint khi cần
~~~

Sơ đồ cố ý đơn giản hóa: các trình duyệt có preload scanner, nhiều luồng xử lý, bộ đệm, scheduler và quá trình dựng khung hình riêng. Tuy vậy, nó giúp trả lời ba câu hỏi:

1. **Parser đã đi tới phần tử cần xem chưa?** Nếu chưa, có thể vì chưa nhận đủ HTML hoặc đang đợi classic script.
2. **Trình duyệt đã sẵn sàng vẽ nội dung đó chưa?** Có thể CSS quan trọng chưa tới, JavaScript đang chiếm main thread hoặc browser đang gom việc vẽ.
3. **Nội dung đã thao tác được chưa?** Một liên kết/form HTML gốc có thể thao tác trước khi JS tăng cường xong; một nút chỉ có handler JS thì chưa chắc.

### 1.1. Các khái niệm cần tách bạch

| Thuật ngữ | Cái gì bị trì hoãn? | Trường hợp minh họa |
| --- | --- | --- |
| **HTML parser bị chặn** (*parser-blocking*) | Parser không tiếp tục dựng DOM từ các token HTML sau điểm chặn. | Classic `<script src="/app.js"></script>` đồng bộ. |
| **Script phải đợi stylesheet** (*style/script dependency*) | Script chưa thực thi vì stylesheet đã được phân tích trước nó còn đang tải. | `<link rel="stylesheet">` trước classic script. |
| **Render bị chặn** (*render-blocking*) | Browser trì hoãn render ban đầu theo cơ chế phù hợp. | Stylesheet matching trong `<head>`. |
| **Main thread đang bận** | Trình duyệt khó xử lý tương tác/layout/paint đúng lúc. | Script JavaScript đồng bộ xử lý hàng triệu phép tính. |
| **Tài nguyên đang tải** | CSS/JS/ảnh/font chưa nhận đủ byte. | Ảnh lớn đang download, parser vẫn có thể tiếp tục. |
| **Tải/làm mới nội dung dữ liệu bị chậm** | Phần dữ liệu ứng dụng hoặc kết quả backend chưa sẵn sàng. | Form đã có nhưng danh sách kết quả còn chờ server. |

**Không nói “CSS luôn chặn HTML parser”.** Mối liên hệ thực tế phức tạp hơn: CSS thường ảnh hưởng đến render; CSS còn có thể khiến một script đang chặn parser phải đợi, từ đó **gián tiếp trì hoãn parse**. Cần quan sát đúng chuỗi phụ thuộc thay vì quy mọi độ trễ cho “CSS tải chậm”.

### 1.2. Có DOM chưa chắc đã paint

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thời điểm nội dung xuất hiện</title>
    <link rel="stylesheet" href="/assets/slow.css">
  </head>
  <body>
    <main>
      <h1>Tôi có thể đã ở trong DOM</h1>
      <p>Nhưng có thể chưa được vẽ ra màn hình.</p>
    </main>
  </body>
</html>
~~~

HTML parser có thể tạo `<h1>` và `<p>` trong khi stylesheet ở `<head>` vẫn tải. Browser thường **trì hoãn lần vẽ đầu** để tránh hiển thị nội dung không có kiểu rồi nhảy sang kiểu cuối. Điều này khác với việc parser chưa tạo node.

### 1.3. Đã paint chưa chắc JavaScript đã xong

~~~html
<head>
  <script defer src="/assets/enhance.js"></script>
</head>
<body>
  <main>
    <h1>Hướng dẫn HTML</h1>
    <p>Nội dung có ngay trong markup.</p>
  </main>
</body>
~~~

Script `defer` được tải trong lúc parser tiếp tục; browser có thể **vẽ nội dung HTML** trước khi script hoàn tất, tùy CSS/render scheduling. Do đó **first paint** không đồng nghĩa ứng dụng tăng cường đã chạy.

**Nguyên tắc thiết kế:** nội dung cốt lõi phải hữu ích ngay từ HTML, còn JS nên bổ sung hành vi không thiết yếu nếu tính năng cho phép.

## 2. Stylesheet trong HTML: fetch, CSSOM và render

### 2.1. Stylesheet ngoài ở `<head>`

~~~html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học HTML</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
~~~

Khi HTML parser phát hiện `<link rel="stylesheet">`:

1. Browser có thể khởi tạo request tới URL CSS.
2. CSS được tải, phân tích thành các quy tắc/style sheet, xử lý dependency phù hợp.
3. Kết quả có thể tham gia **cascade** và tính kiểu cho DOM.
4. Nếu stylesheet thuộc diện render-blocking, browser thường **đợi** nó trước khi vẽ nội dung lần đầu.
5. Parser HTML **thường vẫn tiếp tục**, trừ khi gặp yếu tố khác như script phải đợi CSS.

Một stylesheet đặt đúng trong `<head>`, có `rel="stylesheet"` và `media` phù hợp thường **render-blocking theo mặc định khi được parser phát hiện**. Điều này có ích khi CSS quyết định vị trí, màu, kiểu chữ, kích thước của nội dung đầu trang.

### 2.2. Vì sao trình duyệt đợi CSS trước lần vẽ đầu?

Nếu browser vẽ HTML trước khi áp dụng stylesheet, người dùng có thể nhìn thấy **Flash of Unstyled Content (FOUC)**: văn bản, menu, các khối trang xuất hiện với kiểu mặc định rồi đổi bố cục khi CSS đến.

~~~html
<!-- CSS có thể quyết định bố cục đầu trang -->
<link rel="stylesheet" href="/assets/layout.css">

<header>
  <nav aria-label="Điều hướng chính">...</nav>
</header>
~~~

CSS có thể quyết định:

- Điều hướng có nằm ngang hay dọc.
- Khoảng cách, kích thước chữ và màu tương phản.
- Vị trí của các phần tử và quy tắc responsive.
- Kiểu focus, trạng thái lỗi và các lựa chọn hiển thị.
- Những nội dung cần ẩn hoặc hiển thị theo thiết kế.

Chờ CSS ở bước render có thể tránh trạng thái **vẽ tạm sai kiểu**. Tuy nhiên, nếu file CSS quá lớn hoặc server chậm, việc chờ này có thể kéo dài làm người dùng thấy màn hình trắng lâu hơn.

**Không tự động coi mọi render-blocking CSS là xấu**; cần giữ CSS quan trọng nhưng hạn chế khối lượng và chuỗi phụ thuộc không cần thiết.

### 2.3. Inline `<style>` không tạo request mạng riêng

~~~html
<head>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      margin: 0 auto;
      max-width: 72rem;
      padding: 1rem;
    }

    :focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
~~~

Các quy tắc CSS nằm ngay trong HTML, vì vậy không phải tải thêm file chỉ để lấy chính đoạn CSS đó. Nhưng browser vẫn cần **parse CSS** và **tính style**; CSS inline **không có nghĩa mọi thứ sẽ được vẽ tức thì**.

Sử dụng một lượng CSS đầu trang hợp lý có thể giúp nội dung sớm có kiểu cơ bản, trong khi phần CSS còn lại được tối ưu riêng. Mặt trái là CSS inline làm HTML lớn hơn, khó cache độc lập và chịu yêu cầu Content Security Policy (CSP); không chèn tất cả CSS vào mọi trang nếu không có bằng chứng đo lường.

### 2.4. `media` quyết định tính phù hợp của stylesheet

~~~html
<link
  rel="stylesheet"
  href="/assets/screen.css"
  media="screen">

<link
  rel="stylesheet"
  href="/assets/print.css"
  media="print">
~~~

- `screen.css` phù hợp với môi trường màn hình, thường tham gia render-blocking đầu trang trong bối cảnh đó.
- `print.css` chủ yếu áp dụng khi in; trong bối cảnh màn hình, trình duyệt **thường không chặn render ban đầu** vì nó không phù hợp với media hiện tại.
- Browser vẫn **có thể tải** stylesheet không phù hợp, có thể với mức ưu tiên thấp hơn; không suy `media="print"` đồng nghĩa “không phát request”.
- Khi media thay đổi (ví dụ người dùng mở chế độ in), stylesheet tương ứng cần được sử dụng.

Ví dụ media query phụ thuộc viewport:

~~~html
<link
  rel="stylesheet"
  href="/assets/wide.css"
  media="(min-width: 60rem)">
~~~

Chỉ nên tách stylesheet nếu thực sự giúp tổ chức/tải tài nguyên; quá nhiều file CSS phụ có thể tăng số request và độ phức tạp cache.

### 2.5. `@import` có thể tạo chuỗi phụ thuộc CSS

~~~css
/* site.css */
@import url("/assets/tokens.css");
@import url("/assets/layout.css");

body {
  font-family: system-ui, sans-serif;
}
~~~

Trình duyệt cần tải/parse file CSS gốc rồi mới phát hiện các `@import` bên trong. Khi stylesheet đang render-blocking, các import phù hợp có thể **kéo dài đường găng (critical path)** trước render.

So với các `<link rel="stylesheet">` độc lập có thể được phát hiện sớm từ HTML, chuỗi import có nguy cơ tải tuần tự/khó tối ưu hơn. Không nói `@import` luôn sai, nhưng cần tránh **cascade import sâu** cho CSS đầu trang, nhất là khi có thể dùng build pipeline hoặc các `<link>` được tổ chức hợp lý.

### 2.6. Render-blocking là thuộc tính theo ngữ cảnh, không phải “mọi CSS”

Các yếu tố có thể thay đổi hành vi:

- Stylesheet trong `<head>` hay được thêm động.
- Thuộc tính `media` có phù hợp lúc load không.
- File đã có trong cache hay chưa.
- `rel="stylesheet"` hay chỉ `rel="preload"`.
- Link và các thuộc tính khác như `blocking="render"` trong ngữ cảnh được chuẩn/browser hỗ trợ.
- Browser đã paint trước đó hay chưa.

Với `<link>` được thêm động qua script, kiểu render-blocking mặc định **không hoàn toàn tương đương** một link parser-discovered trong `<head>`. Nếu tác giả thật sự muốn yêu cầu render-blocking theo API thích hợp, đặc tả HTML có cơ chế `blocking="render"` cho một số loại phần tử trong `<head>`; đây là **khả năng nâng cao**, không phải tối ưu mặc định cần thêm vào mọi stylesheet.

**Đừng lạm dụng `blocking="render"`:** cố ý giữ màn hình trống trong lúc chờ tài nguyên có thể làm trải nghiệm tệ hơn. Ưu tiên đo kết quả và giải quyết CSS quan trọng trước.

## 3. Script đồng bộ: parser-blocking và phụ thuộc vào CSS

### 3.1. Classic script ngoài không có `async`/`defer`

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Chặn parser</title>

    <script src="/assets/legacy.js"></script>
  </head>

  <body>
    <h1>Hướng dẫn thực hành</h1>
    <p>Nội dung này nằm sau script.</p>
  </body>
</html>
~~~

Với **classic script được parser chèn vào** mà không có `async`/`defer`, browser thường phải:

1. Phát hiện thẻ script.
2. Tải file JS nếu cần.
3. Đợi những stylesheet liên quan đang chặn script (nếu có).
4. Thực thi script.
5. **Sau đó mới tiếp tục HTML parser** với markup phía sau.

Do vậy, `<h1>` sau script **có thể chưa được tạo trong DOM** trong lúc browser chờ `legacy.js`. Byte của phần body có thể đã tới mạng và được buffer, nhưng không đồng nghĩa parser đã xử lý chúng.

### 3.2. Inline script cũng có thể chặn parser

~~~html
<h1 id="before">Phần đã parse</h1>

<script>
  console.log(
    document.getElementById("before") !== null
  ); // true

  console.log(
    document.getElementById("after") !== null
  ); // thường false khi chạy ở vị trí này
</script>

<p id="after">Phần phía sau</p>
~~~

Một inline classic script cũng được thực thi khi parser gặp nó theo quy tắc phù hợp; parser thường **đợi script chạy xong** trước khi tạo node `<p id="after">`.

Nếu script inline làm tính toán CPU rất nặng, cả parsing và cơ hội vẽ/nhận tương tác có thể bị trì hoãn. Vì vậy, không chỉ **download JS** mới gây chậm: **execution time** cũng rất quan trọng.

### 3.3. CSS có thể gián tiếp chặn parser qua script

Xét tài liệu:

~~~html
<head>
  <meta charset="utf-8">

  <link
    rel="stylesheet"
    href="/assets/slow.css">

  <script src="/assets/classic.js"></script>
</head>

<body>
  <main>
    <h1>Nội dung chính</h1>
  </main>
</body>
~~~

Nếu `slow.css` chưa tải xong trong lúc parser gặp `classic.js`:

~~~text
HTML parser gặp <link rel="stylesheet">
               │
               ├──── fetch /slow.css ────────────────┐
               │                                     │
               ▼                                     │
HTML parser gặp <script src="/classic.js">           │
               │                                     │
               ├──── fetch /classic.js               │
               │                                     │
               ▼                                     │
  Chưa thể thực thi script khi stylesheet             │
  đã parse và còn chặn script chưa sẵn sàng  ◀────────┘
               │
               ▼
   Script thực thi
               │
               ▼
HTML parser mới tiếp tục đến <main>/<h1>
~~~

Hệ quả **có thể thấy từ người dùng**:

- CSS chậm gây chậm render ban đầu.
- Classic script đứng sau CSS bị hoãn thực thi.
- Vì script chặn parser, HTML phía sau script chưa được thêm vào DOM.
- DOMContentLoaded cũng đến muộn vì parser chưa kết thúc.

**Phân biệt chính xác:** stylesheet **không trực tiếp chặn tokenizer/tree builder** trong mọi trường hợp; nó **chặn một script cần chạy**, và script ấy đang chặn parser.

### 3.4. Vì sao JavaScript phải đợi stylesheet trước nó?

Script có thể đọc thông tin kiểu và bố cục:

~~~js
const element = document.querySelector(".result");
const color = getComputedStyle(element).color;
const width = element.getBoundingClientRect().width;
~~~

Nếu script được phép chạy trước khi những stylesheet đã phân tích trước nó sẵn sàng, kết quả computed style/layout có thể khác sau khi CSS tới. Quy tắc chờ stylesheet đối với những script thích hợp giúp duy trì hành vi nhất quán trong HTML parser.

**Không suy rằng mọi lần gọi `getComputedStyle()` làm browser tự tải lại CSS**. Đây là mối phụ thuộc về thứ tự và trạng thái stylesheet khi script thực thi, không phải một request mới do getter kích hoạt.

### 3.5. Không dựa vào thứ tự tải xong để suy thứ tự script đồng bộ

~~~html
<script src="/assets/first.js"></script>
<script src="/assets/second.js"></script>
~~~

Với classic scripts parser-inserted không có `async`/`defer`, **thứ tự thực thi** phù hợp với thứ tự trong tài liệu: `first.js` trước `second.js`. Nhưng cái giá là parser bị chặn theo các điểm script. Browser có thể tải trước một số tài nguyên nhờ **preload scanner**, song phát hiện tải trước **không đổi** quy tắc thực thi của classic scripts ấy.

Nếu chúng chỉ cần chạy sau khi DOM hoàn tất, có thể dùng `defer` để giảm parser-blocking.

## 4. `defer`, `async`, `type="module"` và thứ tự thực thi

### 4.1. `defer` cho classic external script cần DOM đầy đủ

~~~html
<head>
  <script defer src="/assets/library.js"></script>
  <script defer src="/assets/page.js"></script>
</head>
~~~

Với **external classic scripts** có `defer`:

- Browser tải file trong lúc tiếp tục parse HTML.
- Script được thực thi **sau khi tài liệu parse xong**, theo thứ tự thích hợp trong HTML.
- `library.js` chạy trước `page.js` nếu cả hai theo thứ tự đó và điều kiện chuẩn thỏa.
- `DOMContentLoaded` **đợi** các deferred scripts liên quan tải và thực thi.
- Các deferred scripts cũng có thể phải đợi stylesheet đang chặn script theo quy tắc, khiến DOMContentLoaded bị trì hoãn **gián tiếp bởi CSS**.

`defer` trên **inline classic script không có `src`** không có tác dụng như trên external script:

~~~html
<!-- Không nên kỳ vọng defer trì hoãn inline classic script -->
<script defer>
  console.log("Inline classic script vẫn theo cơ chế riêng");
</script>
~~~

Nếu script inline cần chạy sau DOM, đặt nó phù hợp ở cuối body hoặc tổ chức listener/điều kiện `readyState` rõ ràng.

### 4.2. `async` cho script độc lập

~~~html
<head>
  <script async src="/assets/analytics.js"></script>
</head>
~~~

Classic script có `async`:

- Có thể tải đồng thời với parser.
- Khi sẵn sàng, được thực thi **không bảo đảm thứ tự** với các script async khác.
- Không bị DOMContentLoaded đợi theo quy tắc thông thường.
- **Vẫn dùng main thread khi chạy**, nên nếu code nặng nó có thể làm chậm paint, layout hoặc tương tác vào thời điểm thực thi.
- Không nên dùng làm phương án mặc định cho code cần những node ở cuối body hoặc phụ thuộc một file JS khác.

Ví dụ dễ lỗi:

~~~html
<script async src="/assets/a.js"></script>
<script async src="/assets/b.js"></script>
~~~

Đừng giả định `a.js` sẽ chạy trước `b.js` chỉ vì xuất hiện trước: tải mạng và scheduling quyết định thời điểm sẵn sàng.

### 4.3. Module script mặc định có hành vi gần `defer`

~~~html
<script type="module" src="/assets/app.js"></script>
~~~

Với module script được parser chèn vào:

- Browser tải module và các dependency theo cơ chế module.
- Thường **không chặn HTML parser** như classic script mặc định.
- Mặc định chạy trong giai đoạn phù hợp **sau parse**, tương tự deferred script ở những điểm chính.
- `DOMContentLoaded` đợi việc thực thi module không-async liên quan theo quy tắc.
- Module chịu ràng buộc CORS, module scope, import/export và các điều kiện tải riêng.

Không thêm `defer` chỉ với kỳ vọng làm module “defer hơn”; module đã có hành vi defer mặc định. Với `<script type="module" async>`, module có cơ chế async riêng và không còn bảo đảm thứ tự như mặc định.

### 4.4. Bảng so sánh để chọn script

| Cách khai báo | Parser có phải đợi tải/thực thi script theo cách classic sync không? | Thứ tự thực thi | `DOMContentLoaded` đợi? | Phù hợp |
| --- | --- | --- | --- | --- |
| `<script src="a.js"></script>` | **Có**, với classic parser-inserted script thông thường. | Theo vị trí document. | Gián tiếp, vì parser chưa kết thúc. | Khi thật sự cần thực thi đồng bộ ở vị trí đó. |
| `<script>/* inline */</script>` | **Có** trong lúc thực thi. | Tại vị trí parser gặp. | Gián tiếp. | Mã rất nhỏ, có lý do chạy ngay; tránh lạm dụng. |
| `<script defer src="a.js"></script>` | Không chặn parser như classic sync. | Các deferred classic scripts theo thứ tự phù hợp. | **Có**. | Tính năng cần DOM cuối, phụ thuộc script có thứ tự. |
| `<script async src="a.js"></script>` | Không đợi fetch, nhưng execution có thể chiếm main thread. | Không đảm bảo thứ tự giữa các async. | Thông thường **không**. | Analytics/script độc lập, chịu được chạy bất kỳ thời điểm nào. |
| `<script type="module" src="a.js"></script>` | Mặc định không chặn parser như classic sync. | Theo cơ chế module/dependency; không suy từ độ dài download. | **Có** với module không-async phù hợp. | Ứng dụng JS có import/export. |
| `<script type="module" async src="a.js"></script>` | Không chặn parser theo kiểu classic sync. | Khi module và dependency sẵn sàng. | Không dùng kỳ vọng như module mặc định. | Module độc lập cần chạy khi sẵn sàng. |

**Không biến mọi script thành `async` chỉ vì muốn nhanh.** Script phụ thuộc DOM hoặc script khác có thể chạy trước khi điều kiện cần có, gây lỗi hoặc nội dung chưa hoàn thiện.

### 4.5. Một trang dùng ba loại script hợp lý

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML</title>

    <link rel="stylesheet" href="/assets/site.css">

    <script defer src="/assets/ui.js"></script>
    <script async src="/assets/analytics.js"></script>
  </head>

  <body>
    <main>
      <h1>Bài học HTML</h1>
      <p>Nội dung văn bản không phụ thuộc hai script này.</p>
    </main>
  </body>
</html>
~~~

- `site.css` đảm nhiệm kiểu dáng, không tạo nội dung cốt lõi duy nhất.
- `ui.js` có thể chờ DOM hoàn chỉnh để thêm tương tác.
- `analytics.js` không nên phụ thuộc giao diện hay thứ tự với `ui.js`.
- HTML vẫn có tiêu đề và nội dung nếu cả hai script gặp lỗi.

**Giả định:** các URL minh họa phải có tài nguyên thật trên server nếu muốn thử thực tế; ví dụ không tự cung cấp ba file ấy.

### 4.6. Script được thêm bằng JavaScript có quy tắc khác

~~~js
const script = document.createElement("script");
script.src = "/assets/widget.js";
document.head.append(script);
~~~

Script được tạo/thêm động thường **không có hành vi parser-blocking giống** classic script được HTML parser chèn vào; thứ tự async/tải có các quy tắc riêng. Vì thế không dùng bảng trên một cách máy móc cho **mọi** script bất kể cách được tạo.

Nếu cần thứ tự hoặc hành vi render-blocking của script chèn động, phải nghiên cứu đúng API và điều kiện cho phép. Bài nhập môn ưu tiên script **khai báo trực tiếp trong HTML** để dễ kiểm soát và đo.

## 5. CSS có ảnh hưởng đến `DOMContentLoaded` và `load` không?

### 5.1. `DOMContentLoaded`: parse xong + các script liên quan

Theo HTML/MDN, `DOMContentLoaded` xảy ra khi HTML đã được parse hoàn tất và các script `defer` hoặc module không-async thích hợp đã tải/thực thi xong. Nó **không trực tiếp đợi mọi stylesheet**, nhưng **script đang đợi stylesheet** có thể trì hoãn nó.

Ví dụ:

~~~html
<head>
  <link rel="stylesheet" href="/assets/slow.css">
  <script defer src="/assets/setup.js"></script>
</head>
<body>
  <h1>Hướng dẫn</h1>
</body>
~~~

Chuỗi phụ thuộc có thể là:

~~~text
Parser đọc hết HTML
        │
        ▼
readyState = interactive
        │
        ▼
setup.js (defer) cần chờ CSS phù hợp
        │
        ▼
slow.css sẵn sàng
        │
        ▼
setup.js thực thi
        │
        ▼
DOMContentLoaded
~~~

Vì vậy câu “DOMContentLoaded không đợi stylesheet” **không** đồng nghĩa “stylesheet không thể tác động đến thời điểm DOMContentLoaded”.

### 5.2. `window.load`: đợi các tài nguyên liên quan

`load` của window thường xảy ra sau khi document và các tài nguyên phụ thuộc theo quy tắc đã hoàn tất, ví dụ stylesheet, scripts, ảnh hoặc iframe, **ngoại trừ những tài nguyên lazy-loaded được xử lý riêng**.

Ví dụ:

~~~html
<h1>Tài liệu học</h1>
<img
  src="/images/large.webp"
  alt="Ảnh minh họa cấu trúc tài liệu"
  width="960"
  height="540">
~~~

Trình duyệt có thể đã có `h1` trong DOM và vẽ chữ trước khi ảnh lớn tải xong. `load` có thể đến muộn hơn. Không đợi `load` để cho phép người dùng đọc một đoạn HTML thuần nếu không cần ảnh hay tài nguyên đó.

### 5.3. `document.readyState` qua ba trạng thái

| `readyState` | Ý nghĩa cơ bản | Những việc vẫn có thể chưa xong |
| --- | --- | --- |
| `"loading"` | Parser còn đang xử lý HTML. | HTML phía sau, CSS, script, ảnh, mạng... |
| `"interactive"` | HTML parser đã hoàn tất. | Deferred/module scripts có thể còn đang chạy; DCL/load có thể chưa phát. |
| `"complete"` | Đã tới trạng thái tài liệu hoàn tất theo điều kiện load. | Tác vụ ứng dụng như fetch tiếp theo, font/lazy resources hoặc interaction vẫn có thể xảy ra. |

Trong một số tình huống, `readyState === "interactive"` **trước khi** các deferred scripts chạy xong. Không coi nó là “mọi script setup đã sẵn sàng”.

### 5.4. Đăng ký `DOMContentLoaded` không bị bỏ lỡ bởi script chạy muộn

~~~js
function enhancePage() {
  const main = document.querySelector("main");
  if (!main) return;

  console.log("Nội dung chính:", main.querySelector("h1")?.textContent);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", enhancePage, {
    once: true
  });
} else {
  enhancePage();
}
~~~

Script `async` hoặc import động có thể chạy **sau DCL**; nếu lúc đó bạn chỉ thêm listener DCL, callback có thể không bao giờ chạy. Mẫu trên kiểm tra trạng thái trước và gọi ngay nếu DOM đã parse.

Tuy vậy, hàm `enhancePage()` vẫn chỉ là **tăng cường**. Văn bản, liên kết, label và form nên có ngay trong HTML để không bị phụ thuộc callback.

## 6. Thời điểm hiển thị: DOM, FCP, LCP và layout shift

### 6.1. DOM đầy đủ và FCP là hai mốc khác nhau

Giả sử trang có HTML:

~~~html
<head>
  <link rel="stylesheet" href="/assets/theme.css">
  <script defer src="/assets/behavior.js"></script>
</head>
<body>
  <main>
    <h1>Đọc tài liệu</h1>
  </main>
</body>
~~~

Trình duyệt có thể parse `h1` sớm nhưng render chờ `theme.css`; DCL còn chờ `behavior.js`. Do đó:

- **Có node DOM** không chứng minh đã có pixel trên màn hình.
- **FCP** ghi nhận khi browser vẽ một phần nội dung đầu tiên thuộc loại được tính là contentful, **không** là thời điểm parser tạo node đầu tiên.
- **LCP** đánh giá thời điểm phần tử nội dung lớn nhất phù hợp đã được vẽ trong viewport (theo thuật toán/điều kiện của metric), không nhất thiết trùng FCP hoặc load.
- **Load** không phải lần đầu người dùng nhìn thấy nội dung.

### 6.2. Bảng timeline minh họa

~~~text
0 ms     Bắt đầu điều hướng
100 ms   Response HTML bắt đầu tới
160 ms   HTML parser tạo <h1>
200 ms   CSS từ <head> vẫn đang tải
420 ms   CSS sẵn sàng, browser thực hiện FCP
510 ms   HTML parser hoàn tất
650 ms   Deferred script hoàn tất
660 ms   DOMContentLoaded
900 ms   Ảnh quan trọng hiển thị, có thể là LCP
1400 ms  Window load sau các tài nguyên cần chờ
~~~

**Các mốc trên hoàn toàn minh họa**, không phải phép đo của trang cụ thể hay cam kết thứ tự tuyệt đối. Một trang khác có FCP trước khi DCL rất lâu; trang khác có DCL trước FCP; ảnh lazy hoặc tác vụ động có thể diễn ra sau load.

### 6.3. LCP có thể bị ảnh hưởng bởi CSS và ảnh phát hiện muộn

~~~html
<style>
  .hero {
    background-image: url("/images/large-hero.webp");
  }
</style>

<section class="hero" aria-labelledby="hero-heading">
  <h1 id="hero-heading">Tài liệu thực hành</h1>
</section>
~~~

Một ảnh đặt qua CSS `background-image` có thể chỉ được phát hiện sau khi CSS được tải/parse và selector áp dụng. Nếu ảnh ấy là nội dung lớn được tính vào LCP, chậm CSS có thể chậm **phát hiện/tải ảnh** và chậm LCP.

Khi ảnh **mang ý nghĩa nội dung**, thường nên dùng `<img>` hoặc `<picture>` với văn bản thay thế phù hợp; background CSS chủ yếu dành cho trang trí. Không dùng background để thay một ảnh nội dung chỉ vì muốn bố cục đẹp.

### 6.4. CLS: CSS và ảnh tới sau làm bố cục dịch chuyển

~~~html
<img
  src="/images/lesson-banner.webp"
  alt="Minh họa bài học HTML"
  width="1200"
  height="600">
~~~

Khai báo `width`/`height` giúp browser dự trữ tỷ lệ khung ảnh trước khi tải xong, giảm nguy cơ nội dung phía dưới nhảy khi ảnh xuất hiện.

CSS và font tải muộn có thể làm kích thước văn bản hoặc vị trí thay đổi. Nhưng **không phải mọi layout thay đổi đều đóng góp vào CLS**, vì metric có các quy tắc loại trừ/đánh giá tương tác; cần đo thay vì suy chỉ từ một cú nhảy.

### 6.5. INP và main thread: script async vẫn có thể gây chậm thao tác

Một script `async` không parser-blocking khi đang tải, nhưng khi thực thi một vòng lặp CPU nặng trên main thread, nó vẫn có thể chặn browser phản hồi input, update style hoặc paint đúng lúc.

~~~js
// Mã minh họa khái niệm; KHÔNG chạy vòng lặp nặng trên trang thật.
function expensiveCalculation(items) {
  let total = 0;
  for (const item of items) {
    total += item.value;
  }
  return total;
}
~~~

Vấn đề hiệu năng không chỉ là **tải JS khi nào**, mà còn **script làm gì khi chạy**. Hãy hạn chế xử lý đồng bộ quá dài, tách công việc và cân nhắc web worker khi bài toán thật phù hợp.

### 6.6. FOUC, FOIT, FOUT: ba hiện tượng khác nhau

- **FOUC:** nội dung không có kiểu xuất hiện rồi đổi kiểu khi CSS tới.
- **FOIT (Flash of Invisible Text):** chữ dùng web font bị ẩn trong một khoảng chờ font theo chính sách font rendering.
- **FOUT (Flash of Unstyled Text):** chữ được hiển thị trước bằng font dự phòng rồi đổi sang web font, có thể tạo thay đổi kích thước/bố cục.

Các thuật ngữ font này mô tả **trải nghiệm nhìn thấy** và phụ thuộc browser/font-display. Không suy rằng CSS render-blocking đồng nghĩa người dùng nhất định gặp FOIT.

## 7. Font, ảnh, preload và mức ưu tiên tải

### 7.1. Web font không nên là điều kiện duy nhất để đọc chữ

~~~css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-sans.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
~~~

`font-display: swap` thường cho phép hiện chữ với font dự phòng trước, rồi thay bằng web font khi tải xong theo quy tắc áp dụng. Điều này giúp tránh thời gian chữ bị ẩn lâu, nhưng có thể gây **FOUT/layout shift** nếu metric font khác nhau.

Các giá trị `block`, `swap`, `fallback`, `optional` có chiến lược chờ/thay font khác nhau. **Không có một giá trị duy nhất tốt nhất cho mọi dự án**: lựa chọn phải cân bằng việc đọc sớm, tính ổn định bố cục, nhận diện thương hiệu và khả năng font thực sự tải được.

### 7.2. `preload` không tự áp dụng stylesheet

~~~html
<link
  rel="preload"
  href="/assets/site.css"
  as="style">

<link
  rel="stylesheet"
  href="/assets/site.css">
~~~

`rel="preload"` gợi ý browser tải tài nguyên sớm; **nó không áp dụng CSS lên document**. Link `rel="stylesheet"` mới tham gia stylesheet. Việc preload file CSS **đã được khai báo ngay đầu head** có thể không tạo lợi ích, thậm chí tăng độ phức tạp và ưu tiên mạng sai; chỉ preload khi có vấn đề **phát hiện muộn** được đo rõ.

Ví dụ để preload một font quan trọng dùng ở đầu trang:

~~~html
<link
  rel="preload"
  href="/fonts/lesson-sans.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
~~~

Với font, `crossorigin` giúp đáp ứng chế độ fetch/CORS đúng của font preload. Nếu thiếu hoặc sai tham số cache/request mode, browser có thể tải trùng hoặc không tái sử dụng preload. Không preload **mọi font, mọi ảnh**.

### 7.3. `preconnect` và `dns-prefetch` chỉ là resource hints

~~~html
<link rel="preconnect" href="https://static.example.org">
<link rel="dns-prefetch" href="//static.example.org">
~~~

Đây là gợi ý chuẩn bị kết nối/giải tên sớm với origin có khả năng cần thiết. Chúng **không**:

- Tạo DOM.
- Áp dụng CSS.
- Thực thi script.
- Bảo đảm byte tài nguyên sẽ đến trước mọi request khác.
- Tự giải quyết server chậm hoặc CSS lớn.

Giữ số origin được preconnect ít và có cơ sở đo lường; mở kết nối không dùng gây hao tài nguyên.

### 7.4. `fetchpriority` là gợi ý, không phải cam kết

~~~html
<img
  src="/images/article-hero.webp"
  alt="Bìa hướng dẫn HTML"
  width="1200"
  height="600"
  fetchpriority="high">

<img
  src="/images/related.webp"
  alt="Bài học liên quan"
  width="480"
  height="270"
  loading="lazy">
~~~

- `fetchpriority="high"` đề xuất browser ưu tiên một tài nguyên; browser vẫn quyết định lịch fetch trong ngữ cảnh thực.
- `loading="lazy"` trên ảnh thường cho phép trì hoãn tải theo điều kiện, hữu ích cho ảnh **ngoài viewport**.
- **Không gắn lazy cho ảnh LCP đầu trang** chỉ để giảm request, vì nó có thể làm ảnh quan trọng phát hiện/tải muộn.
- Khai báo kích thước để giảm thay đổi bố cục, giữ `alt` phù hợp nội dung.

### 7.5. Preload scanner tìm tài nguyên trước DOM parser trong một số tình huống

Browser hiện đại thường có **speculative/preload scanner** phát hiện URL CSS, script, image trong HTML bytes được nhận trước khi parser chính xử lý các thẻ tương ứng thành DOM.

Điều này giải thích vì sao Network đôi khi ghi nhận request tới `banner.webp` **trước khi bạn thấy node `<img>` trong Elements**. Scanner là tối ưu hóa của browser, không có nghĩa:

- DOM đã có node ấy.
- File JS đã chạy.
- CSS đã được áp dụng.
- Dữ liệu được tải theo thứ tự nhìn thấy trong source.

**Không dùng Network request start làm bằng chứng duy nhất về parser progress.**

## 8. Ba thí nghiệm: CSS chậm, classic script và `defer`

Các thí nghiệm sau không nhằm ép trình duyệt vẽ đúng một lần sau mỗi đoạn HTML. Chúng giúp **phân tích thứ gì đang chặn parser và thứ gì đang chặn render**.

### 8.1. Thí nghiệm A — Chỉ có stylesheet chậm

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thí nghiệm A</title>
  <link rel="stylesheet" href="/slow.css">
</head>
<body>
  <main>
    <h1>CSS chậm</h1>
    <p>Parser vẫn có thể tạo DOM của đoạn này.</p>
  </main>
</body>
</html>
~~~

Dự đoán:

- HTML parser thường tiếp tục xử lý `<main>`, `<h1>` và `<p>`.
- Stylesheet matching trong `<head>` có thể **trì hoãn lần render đầu**.
- DOM có thể đã có nội dung nhưng người dùng chưa thấy nội dung được vẽ.
- Khi CSS hoàn tất hoặc browser giải quyết việc tải lỗi, có thể render với CSS có được hoặc kiểu mặc định.

**Không lấy màn hình trắng làm bằng chứng DOM chưa tồn tại.** Kiểm tra Elements và Performance để biết node đã có hay chưa và khi nào paint.

### 8.2. Thí nghiệm B — CSS chậm trước classic script đồng bộ

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thí nghiệm B</title>
  <link rel="stylesheet" href="/slow.css">
  <script src="/probe.js"></script>
</head>
<body>
  <main>
    <h1 id="after-script">Nội dung sau script</h1>
  </main>
</body>
</html>
~~~

Giả sử `/probe.js` có:

~~~js
console.log(
  "Heading đã có?",
  Boolean(document.getElementById("after-script"))
);
~~~

Khi script thực thi tại vị trí trong `<head>`, heading phía sau **chưa được parser tạo**, vì script chặn parser. Kết quả thường là `false`. Nếu `slow.css` chưa sẵn sàng, script có thể **đợi CSS** trước khi chạy:

~~~text
Parser gặp CSS → fetch CSS đang chậm
        │
        ▼
Parser gặp classic script → cần chạy trước khi parse body
        │
        ▼
Script chờ stylesheet đã parse trước nó
        │
        ▼
CSS sẵn sàng → script chạy
        │
        ▼
Parser mới tiếp tục tới <main>/<h1>
~~~

Mối quan hệ này là **CSS → script → parser**, không phải CSS trực tiếp chặn mọi token HTML.

### 8.3. Thí nghiệm C — Thay classic script bằng `defer`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thí nghiệm C</title>
  <link rel="stylesheet" href="/slow.css">
  <script defer src="/probe.js"></script>
</head>
<body>
  <main>
    <h1 id="after-script">Nội dung sau script defer</h1>
  </main>
</body>
</html>
~~~

Với file `probe.js` giống trên, khi deferred script chạy, HTML parser đã hoàn tất theo quy tắc, vì vậy heading thường **đã tồn tại**. Tuy nhiên:

- `slow.css` vẫn có thể chặn render đầu.
- Deferred script vẫn có thể **đợi stylesheet phù hợp**.
- `DOMContentLoaded` đợi deferred script, nên CSS có thể **gián tiếp trì hoãn** DCL.
- Chuyển sang `defer` không giảm dung lượng hay chi phí chạy của script.

| Thử nghiệm | Parser chờ script trước `<main>`? | CSS có thể trì hoãn first paint? | DCL có thể gián tiếp chờ CSS? |
| --- | --- | --- | --- |
| A — CSS đơn thuần | Không vì script. | Có. | Không có mối phụ thuộc script trong ví dụ. |
| B — CSS + classic script | **Có**. | Có. | Có, qua script/parser. |
| C — CSS + defer script | Không như classic sync. | Có. | Có, qua deferred script. |

Kết quả thực còn phụ thuộc cache, browser, lịch tải và main thread. Đừng suy số mili giây từ HTML nguồn.

## 9. Máy chủ thử nghiệm với CSS chậm

Để thử trong môi trường do người học kiểm soát, có thể dùng module chuẩn `node:http` của Node.js. Đoạn sau tạo hai trang `/blocking` và `/deferred`, một file CSS trả chậm và một file JS ghi thời điểm quan sát. **Không cần cài thư viện ngoài**, nhưng cần môi trường Node.js có hỗ trợ ES modules.

Lưu thành `server.mjs` trên máy thực hành:

~~~js
import { createServer } from "node:http";

const makeHtml = (deferred) => [
  "<!doctype html>",
  '<html lang="vi">',
  "<head>",
  '<meta charset="utf-8">',
  "<title>CSS và script</title>",
  '<link rel="stylesheet" href="/slow.css">',
  deferred
    ? '<script defer src="/probe.js"></script>'
    : '<script src="/probe.js"></script>',
  "</head>",
  "<body><main>",
  '<h1 id="after-script">Nội dung chính</h1>',
  "<p>Script chỉ ghi log; không tạo nội dung cốt lõi.</p>",
  '<p><a href="/deferred">Thử bản defer</a></p>',
  "</main></body></html>"
].join("");

const server = createServer((request, response) => {
  const path = new URL(
    request.url || "/",
    "http://localhost"
  ).pathname;

  if (path === "/slow.css") {
    response.writeHead(200, {
      "Content-Type": "text/css; charset=utf-8",
      "Cache-Control": "no-store"
    });

    setTimeout(() => {
      if (response.destroyed) return;

      response.end(
        "body { max-width: 48rem; margin: 2rem auto;" +
        " font: 1rem/1.6 system-ui, sans-serif; }" +
        "h1 { color: darkblue; }"
      );
    }, 1500);

    return;
  }

  if (path === "/probe.js") {
    response.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-store"
    });

    response.end(
      'console.log("Probe:", performance.now());' +
      'console.log("readyState:", document.readyState);' +
      'console.log("Heading exists:",' +
      ' Boolean(document.getElementById("after-script")));'
    );

    return;
  }

  if (path === "/blocking" || path === "/deferred") {
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });

    response.end(makeHtml(path === "/deferred"));
    return;
  }

  response.writeHead(302, { Location: "/blocking" });
  response.end();
});

server.listen(3000, () => {
  console.log("http://localhost:3000/blocking");
  console.log("http://localhost:3000/deferred");
});
~~~

Chạy:

~~~bash
node server.mjs
~~~

Sau đó mở `http://localhost:3000/blocking` và `http://localhost:3000/deferred`.

### 9.1. Phương pháp quan sát

1. Bật DevTools → Network, chọn Disable cache.
2. Tải `/blocking`, xem thời điểm CSS và JS bắt đầu/kết thúc request.
3. Đọc log `Heading exists`, `readyState`.
4. Mở Performance, ghi thời gian parser bị trì hoãn và mốc FCP.
5. Lặp lại với `/deferred` dưới điều kiện tương tự.
6. Thử sửa thời gian CSS hoặc loại `<link>`, so sánh mốc.
7. Tắt JavaScript, xác nhận HTML cơ bản vẫn đọc được sau khi điều kiện render CSS được giải quyết.

### 9.2. Những giới hạn phải nêu

- `setTimeout(..., 1500)` tạo một trì hoãn **ước lượng** trên server local, không cam kết chính xác 1.500 ms ở trình duyệt.
- Browser có thể cache một số tài nguyên hoặc ưu tiên tải khác nhau; Disable cache giúp thử nhưng không mô phỏng mọi người dùng.
- Thời điểm **response download** khác **script execution**.
- Script có thể tải nhanh nhưng vẫn chờ CSS trước khi chạy.
- Server local không mô phỏng đầy đủ CDN, TLS, mạng di động, proxy hay CPU thiết bị thật.
- Kết luận tốt là “trên môi trường đo này, parser chờ script và script chờ CSS”, **không** phải “defer luôn làm FCP nhanh hơn đúng 1,5 giây”.

## 10. Ví dụ trang hoàn chỉnh: HTML trước, CSS và JavaScript chỉ tăng cường

Tình huống: một trang tìm kiếm bài học HTML. Người dùng cần đọc tiêu đề, tìm bằng form và mở mẹo mà không chờ JavaScript. Script tải riêng chỉ bổ sung bộ đếm ký tự.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Tìm bài học HTML và các hướng dẫn dễ tiếp cận.">
    <title>Tìm bài học HTML</title>

    <style>
      body {
        max-width: 70rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }

      main {
        max-width: 42rem;
      }

      label {
        display: block;
        font-weight: 600;
      }

      input,
      button {
        font: inherit;
      }

      a:focus-visible,
      input:focus-visible,
      button:focus-visible,
      summary:focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>

    <script defer src="/assets/search-enhancement.js"></script>
  </head>

  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">Bài học HTML</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
          <li><a href="/ho-tro">Hỗ trợ</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Tìm bài học HTML</h1>

      <p>
        Nhập từ khóa để tìm bài học.
        Nếu tìm kiếm chưa sẵn sàng, bạn vẫn có thể
        <a href="/tai-lieu">duyệt danh mục tài liệu</a>.
      </p>

      <form action="/tim-kiem" method="get" role="search">
        <label for="search-query">Từ khóa</label>
        <p id="search-help">
          Ví dụ: liên kết, bảng, biểu mẫu hoặc âm thanh.
        </p>

        <input
          id="search-query"
          name="q"
          type="search"
          aria-describedby="search-help"
          required>

        <button type="submit">Tìm bài học</button>
      </form>

      <p id="character-count">
        Bạn có thể nhập từ khóa rồi nhấn “Tìm bài học”.
      </p>

      <details>
        <summary>Mẹo chọn từ khóa</summary>
        <p>
          Bắt đầu bằng thuật ngữ ngắn, sau đó thêm từ
          cụ thể nếu có quá nhiều kết quả.
        </p>
      </details>

      <section aria-labelledby="topics-heading">
        <h2 id="topics-heading">Chủ đề thường xem</h2>

        <ul>
          <li><a href="/html/lien-ket">Liên kết HTML</a></li>
          <li><a href="/html/bang">Bảng dữ liệu</a></li>
          <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
        </ul>
      </section>
    </main>

    <footer>
      <p>Ví dụ về tăng cường lũy tiến trong HTML.</p>
    </footer>
  </body>
</html>
~~~

### 10.1. File `/assets/search-enhancement.js` (tùy chọn)

~~~js
const query = document.getElementById("search-query");
const count = document.getElementById("character-count");

if (query && count) {
  function updateCount() {
    const length = Array.from(query.value).length;

    count.textContent =
      "Đã nhập " + length + " ký tự.";
  }

  query.addEventListener("input", updateCount);
  updateCount();
}
~~~

- Dùng `textContent` để hiển thị văn bản, không parse dữ liệu người dùng bằng `innerHTML`.
- Không gọi `preventDefault()`: form vẫn submit gốc qua `action`/`method`.
- Đếm theo `Array.from()` là **số điểm mã Unicode**, không nhất thiết là số **grapheme clusters** mà người dùng nhìn là một ký tự. Nếu có giới hạn nghiệp vụ, cần định nghĩa đơn vị và kiểm thử.
- Không tự thêm live region công bố từng lần gõ vì có thể làm trình đọc màn hình thông báo dồn dập.
- Script `defer` có thể được tải trước body nhưng thực thi sau parse, khi các node mục tiêu đã tồn tại.

### 10.2. Vì sao trang này bền vững?

| Nếu lỗi xảy ra | Nội dung/hành vi vẫn còn | Điều gì mất? |
| --- | --- | --- |
| JS chậm hoặc 404 | H1, nav, form GET, link danh mục, details. | Bộ đếm ký tự tăng cường. |
| CSS bị vô hiệu hóa | HTML native, label, form, link và thứ tự đọc. | Kiểu bố cục và style tùy chỉnh. |
| Hình ảnh không tải (nếu bổ sung) | Văn bản thay thế và phần thông tin HTML khác. | Hình ảnh thực tế. |
| Backend `GET /tim-kiem` lỗi | Người dùng còn link danh mục và nội dung hướng dẫn. | Chức năng tìm kết quả; phải có phản hồi lỗi server rõ. |

**Các URL minh họa cần route thực**; HTML không tự sinh kết quả tìm kiếm. Biểu mẫu có thể gửi HTTP request chưa đồng nghĩa nghiệp vụ đã thành công.

### 10.3. Inline CSS là lựa chọn minh họa, không phải quy tắc luôn dùng

Đoạn `<style>` nhỏ để bài mẫu dùng được mà không cần một file CSS ngoài. Trong sản phẩm:

- Stylesheet có thể được cache độc lập giữa nhiều trang.
- Chỉ cân nhắc inline **CSS thật sự quan trọng** nếu việc đo cho thấy lợi ích.
- CSP có thể hạn chế inline styles; cần nonce/hash hoặc nguồn/style architecture phù hợp.
- Dù inline CSS, vẫn có thể có script, font/ảnh hoặc main thread làm paint chậm.

### 10.4. Dữ liệu quan trọng phải có trong HTML, không chỉ CSS hoặc JS

Không chỉ dùng CSS `::before`/`::after` để chèn chữ “bắt buộc” cho form, vì khi CSS lỗi thông tin biến mất. Đặt rõ ngay trong markup:

~~~html
<label for="contact-email">
  Email liên hệ (bắt buộc)
</label>
<input
  id="contact-email"
  name="email"
  type="email"
  required>
~~~

Bộ đếm JS không nên thay thế nhãn hoặc mô tả trường. Tên truy cập của input đến từ label, mô tả bổ sung có thể đến từ `aria-describedby` theo cách đúng ngữ nghĩa.

## 11. DevTools: tìm CSS hay JavaScript đang gây chậm

### 11.1. Network

Quy trình:

1. Mở DevTools → **Network**.
2. Bật **Disable cache** trong lúc DevTools mở.
3. Tải lại trang, lọc **Doc**, **CSS**, **JS**, **Img**, **Font**.
4. Chọn document chính, kiểm tra response headers, `responseStart` và `responseEnd`.
5. Xem stylesheet nào tải chậm hoặc bị lỗi; kiểm tra `@import`, request nối tiếp.
6. Xem script trong HTML có `async`, `defer`, `type="module"` hay không.
7. So thời điểm request JS **kết thúc tải** với thời điểm script **thực thi** trong Performance.
8. Kiểm tra 404, CORS, CSP, MIME type, SRI và tải tài nguyên trùng.
9. Dùng network throttling và lặp lại trong điều kiện cache khác.
10. Ghi **kết quả quan sát**, không suy số đo từ kích thước file đơn thuần.

**Lưu ý:** preload scanner có thể phát hiện CSS, script, image trước khi parser tạo DOM node tương ứng. **Request start không có nghĩa script đã chạy**.

### 11.2. Performance

Trong Performance panel:

- Ghi lại một lần tải trang.
- Tìm nhãn tương đương **Parse HTML**, **Evaluate Script**, **Recalculate Style**, **Layout**, **Paint/Composite**, **FCP/LCP**.
- Quan sát khoảng chờ của parser có trùng script đồng bộ không.
- Tìm main-thread long tasks khi JS chạy.
- Kiểm tra CLS hoặc Layout Shift khi font/ảnh/section đến muộn.
- So thí nghiệm CSS chậm giữa classic script và defer script.

Tên sự kiện tùy trình duyệt và phiên bản. Không dùng một screenshot Performance để khẳng định mọi browser đều giống nhau.

### 11.3. Elements, Computed và Accessibility

Nếu người dùng chưa thấy nội dung:

- **Elements:** DOM đã có `<h1>`, `<main>`, form hay chưa?
- **Computed:** có CSS `display:none`, `visibility:hidden`, `opacity:0`, clipping hoặc overlay không?
- **Styles:** stylesheet nào cung cấp rule thắng cascade? CSS đã được áp dụng chưa?
- **Accessibility Tree:** heading, nhãn input, link và trạng thái điều khiển có xuất hiện như kỳ vọng không?
- **Console:** lỗi JS, CSP, asset bị từ chối, node `null` hoặc exception trước khi hoàn tất startup?

Một heading có trong DOM nhưng chưa paint là vấn đề khác một heading **chưa được parser tạo**.

### 11.4. Đo mốc Navigation Timing

~~~js
const nav = performance.getEntriesByType("navigation")[0];

if (nav) {
  console.table({
    responseStart: nav.responseStart,
    responseEnd: nav.responseEnd,
    domInteractive: nav.domInteractive,
    domContentLoadedEventStart:
      nav.domContentLoadedEventStart,
    domContentLoadedEventEnd:
      nav.domContentLoadedEventEnd,
    loadEventEnd: nav.loadEventEnd
  });
}
~~~

Các mốc tính từ time origin của navigation, thường là mili giây. `domInteractive` **không phải thời điểm browser tạo node đầu tiên**, mà là mốc HTML parser hoàn tất theo cơ chế readiness.

### 11.5. Quan sát Paint Timing khi browser hỗ trợ

~~~js
for (const entry of performance.getEntriesByType("paint")) {
  console.log(entry.name, entry.startTime);
}
~~~

Có thể xuất hiện `first-paint`, `first-contentful-paint` tùy API và môi trường. FCP khác DCL và load. Không thấy entry **không có nghĩa** trang chắc chắn chưa từng paint; cần kiểm tra hỗ trợ và công cụ.

### 11.6. Đánh giá nguyên nhân thay vì chỉ nhìn FCP

Nếu FCP chậm, có thể do:

- TTFB/HTML ban đầu chậm.
- CSS render-blocking tải chậm.
- Script chặn parser trước nội dung quan trọng.
- JS main thread nặng khiến render không có cơ hội.
- Browser đang tính style/layout quá nhiều.
- Font đang bị chờ hoặc nội dung bị ẩn.
- Tài nguyên quan trọng được phát hiện muộn qua CSS/JS.

Không đủ để chỉ biết `window.load` muộn rồi kết luận CSS là thủ phạm.

## 12. Khi CSS hoặc JavaScript lỗi: chẩn đoán và fallback

### 12.1. CSS lỗi mạng hoặc 404

Nếu `site.css` không tải:

- Browser có thể sử dụng **kiểu mặc định** sau khi điều kiện chặn được giải quyết.
- Heading, label, link, form, table native vẫn có ngữ nghĩa nếu HTML đúng.
- Thông tin không được đặt duy nhất trong CSS generated content.
- Đừng ẩn toàn `body` chờ class do JS gỡ; lỗi JS sẽ khiến trang có thể trống mãi.

### 12.2. Script 404 hoặc bị CSP chặn

Nếu `app.js` không tải, các chức năng native như link, form submit, `<details>`, native validation vẫn có thể dùng. Nhưng:

~~~html
<button type="button" id="fake-submit">
  Gửi đăng ký
</button>
~~~

Một nút `type="button"` **không tự gửi form** nếu handler JS bị lỗi. Khi có thể, dùng:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Backend vẫn phải kiểm tra và xử lý POST. Chức năng gửi request khác với xác nhận đăng ký thành công.

### 12.3. CSS có nhưng node bị ẩn

Nguyên nhân có thể là:

- `display:none`, `visibility:hidden` hoặc `opacity:0`.
- Chữ trùng màu nền, tương phản kém.
- Overlay phủ node.
- Font web chưa sẵn sàng và chính sách hiển thị làm chữ tạm ẩn.
- JS thêm class ẩn nhưng không xóa.
- Node bị đặt ngoài viewport hoặc clipping.

Dùng Elements/Computed/Performance, không chỉ Network.

### 12.4. Script tải xong nhưng parser vẫn chậm

Tải JS đã xong chưa chứng minh **đã thực thi**. Có thể script chờ stylesheet phù hợp. Hoặc sau khi script chạy, nó tạo long task làm main thread không thể phản hồi tương tác/paint.

### 12.5. CSS chậm và DCL chậm: kiểm tra phụ thuộc

Hỏi theo thứ tự:

1. HTML parser đã nhận đủ HTML chưa?
2. Có classic script trước body không?
3. Có deferred/module script đang đợi stylesheet không?
4. Có CSS `@import` kéo dài không?
5. Có script chạy lâu sau khi CSS đã tới không?

Đây là cách tìm quan hệ nhân–quả thay vì gộp mọi chậm trễ vào “CSS chặn trang”.

## 13. Tối ưu đường găng một cách có cơ sở

### 13.1. Giảm tài nguyên quan trọng không cần thiết

- Giữ CSS thiết yếu cho nội dung đầu trang và giảm CSS không dùng.
- Hạn chế chuỗi `@import` sâu đối với CSS quan trọng.
- Dùng cache và chia CSS có lý do; không tách thành quá nhiều request nhỏ.
- Cân nhắc inline một lượng CSS critical khi **đã đo hiệu quả**, đồng thời lưu ý CSP/cache.
- Loại script đồng bộ không thiết yếu đứng trước nội dung quan trọng.
- Tối ưu CPU work của JS, không chỉ download size.
- Dùng `<img>` native cho ảnh có nghĩa, khai báo kích thước và thứ tự hợp lý.
- Chọn font-display có fallback đọc được và giảm CLS.

### 13.2. Không chuyển tất cả script sang `async`

Nếu `page.js` cần `library.js`:

~~~html
<!-- Dễ sai vì không bảo đảm thứ tự -->
<script async src="/library.js"></script>
<script async src="/page.js"></script>
~~~

Thay bằng:

~~~html
<script defer src="/library.js"></script>
<script defer src="/page.js"></script>
~~~

Hoặc dùng JavaScript module thật:

~~~html
<script type="module" src="/page.js"></script>
~~~

Với `/page.js`:

~~~js
import { initialize } from "./library.js";

initialize();
~~~

`import` làm dependency rõ ràng. File phải tồn tại và được server phục vụ MIME/CORS đúng quy tắc.

### 13.3. `preload` chỉ khi có bằng chứng phát hiện muộn

~~~html
<link
  rel="preload"
  href="/fonts/site.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
~~~

Preload font có thể hữu ích khi font quan trọng được phát hiện muộn qua CSS. Ngược lại, preload tài nguyên đã được parser phát hiện sớm có thể không lợi. Phải khớp URL, loại resource, CORS và mode để tránh tải trùng.

**`rel="preload"` không phải `rel="stylesheet"`**. Chỉ preload file CSS sẽ không tự áp dụng kiểu.

### 13.4. Không làm cả trang phụ thuộc class “JS đã sẵn sàng”

Mẫu dễ gây hại:

~~~html
<html class="waiting-for-js">
  <head>
    <style>
      .waiting-for-js body {
        visibility: hidden;
      }
    </style>
  </head>
  <body>
    <h1>Nội dung thực đã có nhưng bị ẩn</h1>
  </body>
</html>
~~~

Nếu script gỡ class thất bại, trang có thể ẩn vô thời hạn. Trừ khi có yêu cầu đặc biệt và fallback vững chắc, không làm việc **đọc nội dung đã có** phụ thuộc một JS startup hook chỉ để tránh FOUC.

### 13.5. Giữ khả năng tiếp cận khi tối ưu

- Nhãn input là `<label>` thật, không chỉ CSS pseudo-element.
- Có focus indicator khi Tab/Shift+Tab.
- Các trạng thái lỗi được thông báo bằng văn bản, không chỉ màu.
- CSS/JS tải muộn không tự chuyển focus khi người dùng đang thao tác.
- Không thay cả form/hydrate theo cách mất dữ liệu đang nhập.
- Nội dung động quan trọng có cách thông báo được kiểm thử, tránh live region quá ồn.
- Không lấy chỉ số FCP thấp làm bằng chứng trang đã **hoạt động tốt với bàn phím**.

## 14. Bảo mật khi dùng script và stylesheet ngoài

### 14.1. CSP chặn inline/ngoại nguồn

Content Security Policy có thể giới hạn nguồn CSS, JS, inline handler và các resource. Khi CSP chặn script:

- Không phá HTML native.
- Không tắt hẳn CSP chỉ để cho script chạy.
- Dùng tệp JS được phép hoặc nonce/hash thật theo cấu hình dự án.
- Không đặt chức năng gửi form chỉ trong một inline `onclick` có thể bị chặn.

CSP không tự bảo đảm chống XSS nếu ứng dụng vẫn chèn dữ liệu không tin cậy sai ngữ cảnh.

### 14.2. SRI kiểm tra nội dung, không tăng tốc script

~~~html
<script
  defer
  src="https://cdn.example.org/lib.js"
  integrity="sha384-HASH_BASE64_THUC_TE"
  crossorigin="anonymous"></script>
~~~

Giá trị hash trong ví dụ là **placeholder**, không phải hash dùng được. Nếu hash không khớp, browser có thể từ chối script dù tải thành công. `defer` chỉ đổi thời điểm chạy, **không bỏ kiểm tra toàn vẹn**. Cross-origin script với SRI còn cần CORS thích hợp.

### 14.3. `textContent` thay `innerHTML` với dữ liệu không tin cậy

~~~js
const output = document.getElementById("preview");
const value = new URLSearchParams(location.search).get("q") || "";

if (output) {
  output.textContent = value;
}
~~~

Dữ liệu người dùng được hiển thị như **text**, không parse thành markup. Không dùng `output.innerHTML = value` cho dữ liệu không tin cậy; việc script tải theo `async` hay `defer` **không làm cho cách chèn HTML nguy hiểm trở nên an toàn**.

### 14.4. Không coi DOM là nơi bảo vệ bí mật

Các giá trị trong HTML, dataset, hidden input, inline JS hoặc DOM đều có thể bị người dùng kiểm tra/sửa. Backend phải xác thực dữ liệu, trạng thái phiên và quyền. Một `input disabled` hoặc JS validation không thay server-side validation.

## 15. Checklist kiểm thử và bảng chẩn đoán

### 15.1. Các dấu hiệu cần phân biệt

| Hiện tượng | Nguyên nhân có thể | Phương pháp kiểm chứng |
| --- | --- | --- |
| Màn hình trắng nhưng DOM có `h1` | CSS render-blocking, CSS ẩn node hoặc main thread chưa paint. | Elements/Computed/Performance. |
| DOM chưa có `main` | Parser chờ classic script hoặc HTML chưa tới. | Network document + Performance Parse HTML. |
| CSS chậm và DCL chậm | Script đồng bộ hoặc defer/module đang đợi CSS. | Thứ tự HTML, waterfall và execution timing. |
| `async` script báo node null | Chạy trước khi DOM mục tiêu có. | Dùng defer/readyState. |
| Hai script async lỗi thứ tự | Không có đảm bảo thứ tự chạy. | Dùng defer có thứ tự hoặc module dependency. |
| CSS 404, trang còn nội dung | HTML native bền vững. | Tắt CSS, thử Tab và đọc nội dung. |
| JS 404, nút không làm gì | Nút phụ thuộc handler JS. | Dùng link/form submit native nếu phù hợp. |
| Chữ đổi font/chớp | Font tải muộn, FOIT/FOUT. | Network Font, Performance, font-display. |
| Ảnh đầu trang xuất hiện muộn | Phát hiện qua CSS/JS, lazy sai chỗ hoặc ưu tiên tải. | Network + LCP. |
| Nội dung bị đẩy khi ảnh tới | Không dự trữ kích thước/kiểu thay đổi. | width/height, Layout Shift. |
| Load muộn nhưng form hoạt động | Ảnh/iframe/tài nguyên còn tải. | Không đợi load nếu chỉ cần DOM. |
| Preload không có hiệu quả | Tài nguyên đã sớm được phát hiện hoặc sai thông số. | Initiator/Priority và request trùng. |
| JS tải nhanh nhưng UI giật | Execution dài/long task trên main thread. | Performance main thread. |
| CSS `@import` nối tiếp | Phụ thuộc được phát hiện sau khi CSS cha có. | Network dependency/waterfall. |
| `media="print"` vẫn request | Không render-blocking trên màn hình không có nghĩa không fetch. | Xem Network Priority/Media. |
| Nội dung biến thành HTML lạ | JS đưa text không tin cậy vào `innerHTML`. | Đổi sang textContent/DOM API an toàn. |

### 15.2. Danh sách tự kiểm trước khi xuất bản

- HTML có `doctype`, `lang`, `charset`, `viewport`, `title` hợp lệ?
- Nội dung chính có `main`, `h1`, heading hierarchy, link và label thật?
- Có classic script đứng trước nội dung quan trọng mà không cần thiết không?
- CSS render-blocking có lớn, chậm hoặc phụ thuộc `@import` sâu?
- Có defer/module script đợi CSS, làm DCL muộn?
- Script nào cần thứ tự; script nào thật sự có thể chạy async?
- CSS có ẩn body cho đến khi JS chạy không?
- Font có fallback, ảnh có `alt`/kích thước và chiến lược tải hợp lý?
- Form hoạt động bằng native submit khi JS bị chặn, với backend thật?
- Có kiểm thử keyboard, focus, Accessibility Tree?
- Có đo FCP/LCP/CLS và mốc DCL/load trên môi trường mục tiêu?
- Có thử cache rỗng, mạng chậm, asset lỗi, CSP/SRI từ chối?
- Có tránh dữ liệu không tin cậy trong `innerHTML`/URL không kiểm tra?

## 16. Bài tập thực hành

### Bài 1 — CSS chặn gì?

Cho:

~~~html
<head>
  <link rel="stylesheet" href="/slow.css">
</head>
<body>
  <h1>Tiêu đề</h1>
</body>
~~~

Trả lời: (1) HTML parser có thể tạo h1 trước khi CSS xong không? (2) Người dùng nhất thiết thấy h1 ngay không? (3) Dùng panel nào để so DOM với paint? (4) Vì sao không nói “CSS luôn chặn parser”?

### Bài 2 — Chuỗi phụ thuộc CSS–script

~~~html
<head>
  <link rel="stylesheet" href="/slow.css">
  <script src="/classic.js"></script>
</head>
<body>
  <p id="later">Đoạn sau script</p>
</body>
~~~

Giả sử CSS chậm, script bình thường không async/defer. Hãy nêu điều kiện để parser tạo `#later` và phân biệt tác động render với parser.

### Bài 3 — Chọn cơ chế script

Website có `library.js` phải chạy trước `page.js`, `page.js` cần DOM đầy đủ, `analytics.js` độc lập, `app.js` dùng import ES module. Viết các thẻ `<script>` thích hợp và giải thích DCL đợi những loại nào.

### Bài 4 — Thứ tự DOM trong inline script

~~~html
<h1 id="before">Trước</h1>
<script>
  console.log(
    Boolean(document.getElementById("before")),
    Boolean(document.getElementById("after"))
  );
</script>
<p id="after">Sau</p>
~~~

Dự đoán kết quả. Nếu byte `<p>` đã có trong network buffer thì kết quả thay đổi không? Nếu chuyển code sang external defer trong head, điều gì khác?

### Bài 5 — Phân biệt các mốc

Một lượt tải có số liệu **giả định**:

~~~text
responseStart = 120 ms
CSS hoàn tất = 800 ms
FCP = 850 ms
parser hoàn tất = 900 ms
deferred JS hoàn tất = 1100 ms
DOMContentLoaded = 1120 ms
LCP = 1500 ms
window load = 1900 ms
~~~

Trả lời: FCP có trước DCL không? FCP có chứng minh form đã hoạt động tốt không? LCP đo điều gì? Vì sao load đến muộn? Có thể khẳng định CSS là nguyên nhân duy nhất của FCP chậm không?

### Bài 6 — Media và `@import`

~~~html
<link rel="stylesheet" href="/screen.css" media="screen">
<link rel="stylesheet" href="/print.css" media="print">
~~~

`screen.css`:

~~~css
@import url("/tokens.css");
@import url("/layout.css");
body { font-family: system-ui, sans-serif; }
~~~

Hãy giải thích render-blocking trên màn hình, khả năng fetch print CSS và phụ thuộc import. Đề xuất một hướng giảm critical path.

### Bài 7 — Preload không tự áp dụng CSS

~~~html
<link rel="preload" href="/site.css" as="style">
~~~

Vì sao chỉ có thẻ này không làm trang nhận CSS? Khi nào font preload có ích? Vì sao `as="font"`, `crossorigin`, URL và cache mode cần khớp?

### Bài 8 — Trang vẫn dùng được khi JS lỗi

Từ:

~~~html
<div id="search"></div>
<script src="/render-search.js"></script>
~~~

Hãy thay bằng HTML có form GET với label, input `name="q"`, nút submit và link danh mục. JS chỉ được phép tăng cường. Nêu giả định backend.

### Bài 9 — Ảnh LCP, font và layout shift

Đề xuất `<img>` cho ảnh nội dung đầu trang với `alt` và kích thước, cân nhắc `loading="lazy"`/`fetchpriority`, thêm font fallback qua `@font-face` và nêu lý do đổi font có thể gây layout shift.

### Bài 10 — Chẩn đoán DevTools

Dữ liệu giả định: HTML response xong nhanh; `main.css` tải hai giây; `classic.js` tải xong ở 0,4 giây; parser tạm dừng trước `<main>` đến sau hai giây. Đề xuất một thứ tự HTML có thể gây hiện tượng. Script có cần tải hai giây không?

### Bài 11 — CSP và SRI

Script từ CDN có hash SRI sai. Điều gì xảy ra? `defer` có giải quyết hash sai không? Nếu CSP chặn inline JS, form HTML native phải có những thành phần nào để người dùng vẫn gửi được?

### Bài 12 — Thiết kế và đo

Tạo trang “Đăng ký nhận bài học” gồm HTML có nghĩa, form POST email, link điều hướng, CSS cơ bản, JS tùy chọn dùng defer, một ảnh nếu có `alt`/dimensions. Lập bảng đo Network/Performance gồm response, FCP, DCL, load; đánh dấu “chưa đo” cho ô chưa thử. Kiểm tra CSS/JS lỗi và bàn phím.

## 17. Gợi ý tự đối chiếu

<details>
<summary>Mở đáp án tham khảo cho 12 bài</summary>

**Bài 1:** HTML parser thường có thể tạo h1 dù CSS còn tải; first paint có thể đợi stylesheet matching. So Elements (DOM) với Performance (paint) và Network (CSS). CSS thường render-blocking, không phải trực tiếp parser-blocking.

**Bài 2:** Classic script là parser-blocking và có thể đợi stylesheet đã parse trước nó. CSS chậm → script chưa chạy → parser chưa tạo `#later`. CSS cũng có thể trực tiếp trì hoãn render.

**Bài 3 — Một phương án:**

~~~html
<script defer src="/library.js"></script>
<script defer src="/page.js"></script>
<script async src="/analytics.js"></script>
<script type="module" src="/app.js"></script>
~~~

Deferred classic scripts chạy theo thứ tự thích hợp sau parse. Analytics độc lập có thể async, thứ tự không được bảo đảm. Module mặc định defer và quản lý import graph. DCL đợi defer/module không-async liên quan.

**Bài 4:** Thường `true false` tại inline script vì parser chưa xử lý `#after`. Byte trong network buffer không làm node xuất hiện. Với external defer chạy sau parse, thường `true true`.

**Bài 5:** FCP 850 ms trước DCL 1120 ms. FCP không chứng minh mọi tính năng/handler đều sẵn sàng hoặc form đã được server xử lý. LCP là mốc phần tử nội dung lớn được vẽ theo quy tắc metric. Load có thể đợi ảnh/script/iframe khác. Muốn biết CSS có phải nút thắt duy nhất phải xem Performance.

**Bài 6:** `screen.css` phù hợp media và thường render-blocking đầu trang; `print.css` có thể được tải nhưng thường không chặn render trên màn hình. `@import` tạo dependency phát hiện trong CSS; giảm import sâu hoặc tổ chức các `<link>` độc lập khi hợp lý.

**Bài 7:** `preload` chỉ gợi ý tải sớm, không đưa resource vào CSSOM của trang. Cần `rel="stylesheet"`/cơ chế áp dụng CSS thích hợp. Preload font hữu ích khi font quan trọng được phát hiện muộn; cần đúng URL, `as="font"`, `crossorigin` và kiểu request để tránh fetch trùng.

**Bài 8 — Khung đúng:**

~~~html
<main>
  <h1>Tìm bài học</h1>
  <p>Nhập từ khóa hoặc duyệt danh mục.</p>

  <form action="/tim-kiem" method="get">
    <label for="query">Từ khóa</label>
    <input id="query" name="q" type="search" required>
    <button type="submit">Tìm kiếm</button>
  </form>

  <p><a href="/danh-muc">Duyệt danh mục</a></p>
</main>
<script defer src="/search-enhancement.js"></script>
~~~

Cần backend `GET /tim-kiem` và trang `/danh-muc` thật. Không đặt toàn bộ tìm kiếm vào JS.

**Bài 9 — Một phương án:**

~~~html
<figure>
  <img
    src="/images/cover.webp"
    alt="Bìa tài liệu học HTML"
    width="1200"
    height="600">
  <figcaption>Khóa học HTML căn bản.</figcaption>
</figure>
~~~

Khai báo dimensions giữ tỷ lệ, tránh lazy cho ảnh LCP đầu trang. Với web font có thể dùng `font-display: swap` hoặc `optional` tùy mục tiêu; metric font dự phòng khác font mới có thể tạo layout shift.

**Bài 10:** Classic `script` có thể ở sau stylesheet trong head. Nó tải xong sớm nhưng **đợi CSS mới chạy**, khiến parser chờ trước main. Kiểm tra HTML order, Network waterfall và Performance script execution. Không cần script tự tải mất hai giây.

**Bài 11:** SRI sai có thể khiến browser từ chối tài nguyên; defer không vượt qua xác minh hash. CSP chặn inline JS có thể làm enhancement mất, nhưng link/form native vẫn có thể đọc/gửi. Ví dụ:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
<a href="/huong-dan">Đọc hướng dẫn</a>
~~~

**Bài 12:** Đáp án đạt khi HTML có h1, label, form và liên kết thật; JS không làm điều kiện duy nhất để dùng; đo Network/Performance và có bảng số liệu thật hoặc “chưa đo”; CSS/JS bị chặn không khiến nội dung chính biến mất. Backend cần có route và xác thực nếu muốn khẳng định đăng ký thành công.

</details>

## 18. Ghi nhớ

- HTML parser tạo DOM; CSS tạo quy tắc kiểu/CSSOM và tham gia style/layout/paint; JavaScript có thể thay đổi hoặc trì hoãn quá trình.
- Stylesheet matching ở `<head>` thường **render-blocking**, nhưng **không đồng nghĩa** CSS luôn trực tiếp chặn HTML parser.
- Classic script parser-inserted không `async`/`defer` thường **parser-blocking**; nếu script đợi stylesheet trước nó, CSS có thể **gián tiếp chặn parser**.
- `defer` dành cho classic external script chạy sau parse, giữ thứ tự; `async` cho script độc lập, không bảo đảm thứ tự; module mặc định hoạt động gần defer và có dependency graph.
- `DOMContentLoaded` đợi parser và deferred/module scripts thích hợp; **không đợi CSS trực tiếp**, nhưng có thể bị CSS làm chậm qua script. `load` đợi thêm tài nguyên, không phải first paint.
- `readyState` có `loading`, `interactive`, `complete`; `interactive` chưa chắc deferred setup đã hoàn tất.
- **FCP** đo nội dung đầu được vẽ, **LCP** đo nội dung lớn phù hợp, **CLS** đo thay đổi bố cục theo quy tắc, còn **INP** đo phản hồi tương tác. Không dùng một mốc thay tất cả.
- CSS `@import` có thể tạo dependency, `media` quyết định tính phù hợp; `preload` chỉ gợi ý tải sớm, **không tự áp dụng CSS**.
- Font có `font-display`, ảnh có `width`/`height`, `loading` và `fetchpriority`; phải đo chứ không preload/lazy tất cả.
- HTML có h1, label, link, form và nội dung cốt lõi phải **dùng được khi CSS/JS lỗi**; JS là lớp tăng cường khi tính năng cho phép.
- Phối hợp **Network + Performance + Elements/Computed + Accessibility** để phân biệt DOM chưa có, render bị chặn, main thread bận, CSS ẩn và font/ảnh chậm.
- Tối ưu hiệu năng phải giữ khả năng tiếp cận, keyboard/focus, CSP/SRI và xác thực server; nội dung đã paint không chứng minh nghiệp vụ đã hoàn tất.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The link element](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element)
- [WHATWG HTML Living Standard — The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element)
- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [WHATWG HTML Living Standard — Document readiness](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness)
- [MDN — link HTML element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link)
- [MDN — script HTML element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script)
- [MDN — DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event)
- [MDN — Window load event](https://developer.mozilla.org/en-US/docs/Web/API/Window/load_event)
- [MDN — Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState)
- [MDN — PerformanceNavigationTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming)
- [MDN — PerformancePaintTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformancePaintTiming)
- [MDN — font-display](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face/font-display)
- [MDN — CSS @import](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@import)
- [MDN — fetchpriority](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority)
- [MDN — HTML performance](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Performance/HTML)
- [web.dev — Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading)
- [web.dev — Resource hints](https://web.dev/learn/performance/resource-hints)
- [web.dev — Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp)
- [web.dev — Cumulative Layout Shift](https://web.dev/articles/cls)
- [W3C WAI — Page Structure](https://www.w3.org/WAI/tutorials/page-structure/)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)


