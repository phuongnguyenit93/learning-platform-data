# Vai trò của CSP và security header bên ngoài phạm vi markup đơn thuần

Trong chương **Ranh giới bảo mật** của **WEB_HTML**, một tài liệu HTML đúng cấu trúc và dễ tiếp cận vẫn chưa đồng nghĩa với một ứng dụng web an toàn. HTML cung cấp phần tử, thuộc tính, liên kết, biểu mẫu, tài nguyên đa phương tiện và cơ sở để trình duyệt dựng DOM. Tuy nhiên, quyết định **nguồn script nào được chạy, tài liệu có được nhúng trong iframe của website khác, kết nối có buộc dùng HTTPS, cookie phiên có được gửi/đọc hay không** thường nằm ở **HTTP response headers, cấu hình server, chính sách của trình duyệt và ứng dụng** — vượt ra ngoài việc viết thẻ cho đúng.

Ví dụ, một trang có `<form method="post">` và `<button type="submit">` hợp lệ nhưng vẫn cần xử lý xác thực, phân quyền và CSRF ở server. Một nút dùng `addEventListener()` an toàn hơn lắp ghép code từ chuỗi không đáng tin, song không thể tự kiểm soát mọi script bên thứ ba. Một trang dùng `<iframe title="...">` đúng về khả năng tiếp cận vẫn có thể bị kẻ khác **nhúng trang của chính bạn** để thực hiện clickjacking nếu server không đặt chính sách chống framing.

**Content Security Policy (CSP)** là một cơ chế quan trọng để trình duyệt áp dụng các giới hạn do **máy chủ của tài liệu** công bố, đặc biệt về tải và thực thi mã, tài nguyên và một số hành vi điều hướng/nhúng. Cùng với CSP, các security header như `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` và nhóm chính sách cross-origin tạo thành những lớp kiểm soát khác nhau. Chúng **bổ sung cho HTML ngữ nghĩa và kiểm tra dữ liệu**, không biến markup không an toàn thành an toàn tuyệt đối.

Bài này giải thích ranh giới trách nhiệm giữa HTML, HTTP và trình duyệt; đưa ra cú pháp, ví dụ cấu hình, các lỗi triển khai thường gặp và phương pháp kiểm thử trong DevTools. Các ví dụ URL, endpoint và tên miền `example.*` trong bài là **minh họa**, không phải dịch vụ đã triển khai. Phạm vi bài là **WEB_HTML**: hiểu cách tài liệu nhận chính sách bảo mật từ môi trường phân phối và vẫn hữu ích khi JavaScript, CSS hoặc mạng tải chậm/bị chặn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML markup**, **HTTP response headers**, **server-side validation** và **chính sách trình duyệt**, không gán nhầm khả năng bảo vệ cho thẻ HTML.
2. Giải thích CSP là một lớp **giảm thiểu tác động của XSS và kiểm soát tài nguyên**, không thay thế encode dữ liệu, sanitize nội dung phù hợp, xác thực hay phân quyền.
3. Đọc và viết các directive CSP quan trọng: `default-src`, `script-src`, `style-src`, `img-src`, `connect-src`, `font-src`, `frame-src`, `frame-ancestors`, `base-uri`, `form-action` và `object-src`.
4. Phân biệt CSP qua **HTTP header** với `<meta http-equiv="Content-Security-Policy">`, đặc biệt những giới hạn mà meta **không hỗ trợ**.
5. Hiểu cách dùng **nonce**, **hash**, `'strict-dynamic'`, và vì sao thường cần tránh `'unsafe-inline'` hoặc `'unsafe-eval'`.
6. Biết cách triển khai thử nghiệm `Content-Security-Policy-Report-Only`, hiểu quyền riêng tư và giới hạn của violation reports.
7. Phân biệt vai trò của HTTPS/HSTS, MIME + `nosniff`, Referrer-Policy, X-Frame-Options, Permissions-Policy, CORS, CORP, COOP, COEP, cookie `Secure`/`HttpOnly`/`SameSite` và SRI.
8. Chỉ ra những gì **không thể giải quyết chỉ bằng HTML**, như chính sách chống nhúng trang, HSTS, cookie HttpOnly hay header gửi trước khi parser chạy.
9. Dùng Network/Console và công cụ xem response để tìm nguyên nhân **CSP violation** mà không vô hiệu hóa hàng loạt lớp bảo vệ.
10. Thiết kế tài liệu HTML ngữ nghĩa, form/link native và trải nghiệm có phương án dự phòng khi script hoặc stylesheet ngoài bị chính sách chặn.

## 2. Ranh giới: HTML nguồn khác HTTP response và trạng thái bảo mật của browser

Một yêu cầu tải trang thường có chuỗi xử lý:

```text
Người dùng mở URL
       |
       v
Trình duyệt và mạng: URL, HTTPS, TLS, redirect, cookie...
       |
       v
HTTP response từ server/CDN/reverse proxy
  ├── Status: 200/302/403/...
  ├── Headers: Content-Type, CSP, HSTS, Set-Cookie...
  └── Body: bytes của tài liệu HTML
       |
       v
Trình duyệt áp dụng các chính sách và parse HTML
  ├── Tokenizer/tree builder -> DOM
  ├── Tải script/CSS/image/font/frame theo chính sách
  ├── Áp CSP, CORS, MIME checks, cookie rules, ...
  └── Layout, accessibility tree, sự kiện người dùng
       |
       v
Ứng dụng xử lý điều hướng/form/API
       |
       v
Server: xác thực, phân quyền, kiểm tra dữ liệu, CSRF...
```

### 2.1. Cái gì nằm ở đâu?

| Thành phần | Ví dụ | Phạm vi chính |
|---|---|---|
| **HTML markup** | `<label for>`, `<form action>`, `<a href>`, `<iframe title>` | Ngữ nghĩa, nội dung, liên kết, cấu trúc và hành vi native. |
| **HTTP response header** | `Content-Security-Policy`, `Strict-Transport-Security` | Chính sách mà browser nhận khi tải response. |
| **HTTP request header** | `Origin`, `Cookie`, `Sec-Fetch-*` | Thông tin ngữ cảnh request gửi đến server; server có thể dùng để quyết định. |
| **Cookie attributes phía server** | `Set-Cookie: ...; Secure; HttpOnly; SameSite=Lax` | Ràng buộc lưu/gửi cookie, hạn chế truy cập từ JS. |
| **Ứng dụng server** | Xác thực phiên, phân quyền, CSRF token, kiểm tra đầu vào | Quyết định nghiệp vụ và quyền truy cập, không thể tin mỗi HTML. |
| **Bảo vệ trình duyệt** | Same-origin policy, CSP, CORS, sandbox iframe | Thực thi những giới hạn theo chuẩn/ngữ cảnh. |
| **Build/release** | Ghim thư viện, SRI, kiểm tra bundle | Quản trị tài nguyên và rủi ro chuỗi cung ứng. |

**Không phải mọi header là chính sách bảo mật**; `Content-Type` trước hết mô tả loại dữ liệu, `Cache-Control` điều khiển cache. Nhưng chúng có thể góp phần vào độ an toàn của hệ thống khi kết hợp với các header và hành vi browser khác.

### 2.2. Ví dụ: cùng một HTML, khác chính sách phản hồi

HTML trong body:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Danh sách bài học</title>
  <script src="/assets/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Danh sách bài học</h1>
    <p>Nội dung cơ bản vẫn có trong HTML.</p>
  </main>
</body>
</html>
```

Response A:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'

<!DOCTYPE html>
<html lang="vi">...</html>
```

Response B:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'none'; script-src 'none'; object-src 'none'; frame-ancestors 'none'

<!DOCTYPE html>
<html lang="vi">...</html>
```

**Cùng body HTML**, nhưng response B chặn thực thi script qua chính sách `script-src 'none'`. Nội dung heading và đoạn văn vẫn được parser tạo thành DOM; tính năng dựa vào JS có thể không chạy. Đây là lý do muốn chẩn đoán hiện tượng “script không chạy” phải kiểm tra **response headers**, không chỉ file HTML.

## 3. CSP là gì và không phải là gì?

**Content Security Policy** là một tập chỉ thị mà trang/web server công bố để browser quyết định những nguồn tài nguyên, cách thực thi mã và một số hành vi nào được phép. CSP thường được dùng như **lớp phòng vệ bổ sung (defense in depth)** trước các cuộc tấn công chèn mã như **Cross-Site Scripting (XSS)**.

Một XSS có thể xuất hiện khi ứng dụng chèn đầu vào không tin cậy như HTML/JS một cách không an toàn:

```js
// Tránh dùng với dữ liệu không tin cậy:
results.innerHTML = "<p>" + userInput + "</p>";
```

Cách phù hợp khi chỉ cần hiển thị văn bản:

```js
const p = document.createElement("p");
p.textContent = userInput;
results.replaceChildren(p);
```

Nếu ứng dụng vẫn có lỗi chèn markup, một CSP được thiết kế tốt có thể giúp **ngăn nhiều dạng JavaScript không được cho phép chạy**, nhưng không bảo đảm chặn tất cả XSS hoặc hành vi nguy hiểm. Ví dụ, mã độc nằm trong một script mà CSP đã tin cậy/cho phép có thể vẫn chạy.

### 3.1. CSP giảm rủi ro, không thay xử lý dữ liệu

CSP **không thay thế**:

- Escape/encode dữ liệu đúng **ngữ cảnh** khi server render HTML, attribute, URL hoặc JS.
- Sanitize HTML bằng giải pháp phù hợp nếu nghiệp vụ thực sự cho phép HTML do người dùng cung cấp.
- Validation đầu vào và kiểm tra nghiệp vụ phía server.
- Xác thực phiên, phân quyền cho từng tài nguyên/hành động.
- Bảo vệ CSRF cho những thao tác làm thay đổi trạng thái.
- Bảo vệ khỏi lộ bí mật, mã độc được đưa vào bundle đã cho phép, hoặc các lỗi logic nghiệp vụ.
- Kiểm thử các browser mục tiêu và cập nhật thư viện.

Không nói “đã có CSP thì có thể dùng `innerHTML` với mọi dữ liệu” hoặc “chỉ cần CSP là hết XSS”. Đó là hiểu sai ranh giới.

### 3.2. `'self'` và `'none'` là nguồn/giá trị chính sách, không phải thuộc tính HTML

`'self'` trong CSP khớp origin của tài liệu theo quy tắc source matching; `'none'` chỉ ra không có nguồn được cho phép ở directive đó. Dấu nháy đơn là **một phần cú pháp bắt buộc của keyword**, không phải cách viết trang trí.

Ví dụ:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'
```

- Theo mặc định, nhiều loại tài nguyên được giới hạn tới same-origin nếu directive chuyên biệt không ghi đè.
- Plugin/object được cấm bởi `object-src 'none'`.
- Điều này **không** nói rằng toàn bộ hành động form, framing hoặc cookie đã được bảo vệ; các vấn đề đó có cơ chế/directive riêng.

## 4. Vì sao header CSP khác `<meta http-equiv="Content-Security-Policy">`?

Có hai cách giao chính sách phổ biến cần phân biệt.

### 4.1. CSP qua response header: lựa chọn đầy đủ hơn

Server, reverse proxy hoặc nền tảng hosting có thể trả:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

Browser nhận header **khi xử lý response**, trước khi parse body HTML tương ứng. Cách này thích hợp để:

- Áp chính sách cho tài liệu ngay từ đầu.
- Dùng các directive không hỗ trợ qua meta, đặc biệt `frame-ancestors`, `sandbox` và các directive báo cáo.
- Gửi `Content-Security-Policy-Report-Only` trong giai đoạn thử nghiệm.
- Quản lý chính sách tập trung ở server/proxy/CDN và không lệ thuộc vào việc tác giả đặt meta ở vị trí nào trong body.

### 4.2. CSP qua meta chỉ hỗ trợ một tập con

HTML có thể chứa:

```html
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'self'; script-src 'self'; object-src 'none'">
  <title>Ví dụ CSP qua meta</title>
</head>
```

Meta-delivered policy có thể hữu ích khi **không kiểm soát được response headers**, nhưng có các giới hạn quan trọng:

1. **Không hỗ trợ `frame-ancestors`, `sandbox`, `report-uri` hoặc CSP Report-Only qua meta.** `report-to` cũng không phải phương án báo cáo thay thế bằng meta.
2. Chính sách chỉ được thực thi từ khi trình duyệt **xử lý meta**, không áp ngược cho những script/link/response đã được xử lý trước nó.
3. Nội dung `<meta>` phải được đặt **sớm trong `head`** nếu dùng, nhưng vị trí sớm **không khắc phục** các giới hạn thuộc loại directive.
4. Không thể dùng meta để thiết lập mọi HTTP security header; ví dụ meta `http-equiv="Strict-Transport-Security"` không tạo HSTS hợp lệ.
5. Chỉnh `meta.content` bằng JS sau khi đã parse **không phải cách thay chính sách đã áp dụng**.

Theo chuẩn CSP3, những chỉ thị `frame-ancestors`, `sandbox` và báo cáo cần cơ chế giao header phù hợp, không dùng meta như cách thay thế. Với các nội dung phải bảo vệ từ thời điểm tải response, **ưu tiên response header**.

### 4.3. Ví dụ cố tình sai

```html
<!-- Không có tác dụng chống iframe bằng CSP qua meta: -->
<meta http-equiv="Content-Security-Policy"
      content="frame-ancestors 'none'">

<!-- Không tạo HSTS cho site: -->
<meta http-equiv="Strict-Transport-Security"
      content="max-age=31536000">
```

Hai đoạn trên **không thay thế**:

```http
Content-Security-Policy: frame-ancestors 'none'
Strict-Transport-Security: max-age=31536000
```

Browser phải nhận chúng từ response HTTPS/server thích hợp.

### 4.4. Nếu vừa có header CSP vừa có meta CSP?

Browser áp dụng **các chính sách đang có**. Thông thường, việc giao nhiều CSP enforcement sẽ khiến request phải đáp ứng **tất cả những chính sách áp dụng**, không phải “meta mới ghi đè header cũ để nới lỏng”.

Do đó, đừng sửa CSP bằng cách thêm một meta rộng hơn khi server đang chặn. Hãy kiểm tra **toàn bộ CSP headers và meta**. Nhiều chính sách riêng rẽ có thể giao nhau và trở nên quá hạn chế.

## 5. Bản đồ các directive CSP quan trọng

Một CSP thường chứa nhiều directive, phân cách bằng dấu chấm phẩy `;`:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

### 5.1. Nhóm kiểm soát tải tài nguyên

| Directive | Kiểm soát chủ yếu | Ví dụ |
|---|---|---|
| `default-src` | Nguồn mặc định cho nhiều **fetch directive** không được chỉ định riêng. | `default-src 'self'` |
| `script-src` | Nguồn và một số cách thực thi JavaScript. | `script-src 'self'` |
| `script-src-elem` | Quy tắc cho script từ phần tử `script` (khi có). | `script-src-elem 'self'` |
| `script-src-attr` | Các inline event handler như `onclick`. | `script-src-attr 'none'` |
| `style-src` | Nguồn CSS và một số cách dùng inline style. | `style-src 'self'` |
| `img-src` | Nguồn ảnh. | `img-src 'self' data:` (chỉ khi cần data URI). |
| `font-src` | Nguồn font. | `font-src 'self'` |
| `connect-src` | Một số request kết nối như fetch/XHR/WebSocket/EventSource. | `connect-src 'self' https://api.example.org` |
| `media-src` | Audio/video tải bởi phần tử media. | `media-src 'self'` |
| `frame-src` | Những frame mà **trang này tải/nhúng**. | `frame-src https://video.example.org` |
| `worker-src` | Nguồn worker/service worker/shared worker ở các ngữ cảnh áp dụng. | `worker-src 'self'` |
| `object-src` | Plugin/object/embed. | `object-src 'none'` |

Các chỉ thị chuyên biệt `script-src-elem`/`script-src-attr` có quy tắc fallback riêng; không tự suy ra rằng chỉ cần đổi `script-src` là luôn ghi đè một directive chuyên biệt đã có.

### 5.2. Nhóm hạn chế hành vi/tài liệu

| Directive | Câu hỏi bảo mật | Điều cần nhớ |
|---|---|---|
| `base-uri` | `<base href>` có thể trỏ về nguồn nào? | Ngăn `base` bị chèn/sửa để đổi cách giải URL tương đối. |
| `form-action` | Form được phép gửi tới địa chỉ nào? | Không thuộc nhóm `default-src` fallback; nên khai báo riêng. |
| `frame-ancestors` | **Ai được phép nhúng trang này** vào frame? | Phải dùng HTTP header; không hỗ trợ qua meta. |
| `sandbox` | Áp các hạn chế sandbox theo chính sách response. | Không được giao qua meta CSP. |
| `upgrade-insecure-requests` | Yêu cầu nâng cấp các URL tài nguyên không an toàn theo quy tắc. | Không thay cấu hình HTTPS/HSTS, cần thử URL thật. |
| `report-to` / `report-uri` | Gửi báo cáo vi phạm chính sách. | Thuộc cơ chế báo cáo qua header; cần endpoint và bảo vệ dữ liệu. |

**Phân biệt rất quan trọng:** `frame-src` và `frame-ancestors` giải quyết **hai chiều khác nhau**:

- `frame-src`: tài liệu của **bạn được nhúng cái gì**?
- `frame-ancestors`: **ai được phép nhúng tài liệu của bạn**?

Không dùng `frame-src 'none'` để kết luận trang đã chống clickjacking do người khác nhúng.

### 5.3. `default-src` không có hiệu lực bao trùm mọi directive

```http
Content-Security-Policy: default-src 'none'
```

Dòng này rất hạn chế **nhiều nguồn tài nguyên**, nhưng **không tự đặt** `frame-ancestors 'none'`, `base-uri 'none'` hoặc `form-action 'none'`. Cần thêm directive riêng nếu chính sách yêu cầu.

Đây là lỗi nhận thức phổ biến khi đội phát triển nghĩ “đã `default-src 'none'` là toàn bộ tài liệu bị khóa”.

### 5.4. Chính sách phải phản ánh tài nguyên thực

Nếu trang thực tế dùng script từ `/assets/app.js`, CSS từ `/assets/site.css`, ảnh từ cùng origin và gửi form về `/dang-ky`, một chính sách khởi đầu tương đối hạn chế là:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

Nhưng nếu HTML có `<script>...</script>` nội tuyến hoặc `<style>...</style>` nội tuyến thì những phần đó có thể bị chặn. **Không chép header mẫu vào production mà chưa kiểm kê script/CSS, API, font, frame, form và tích hợp thực tế.**

## 6. CSP và JavaScript: inline handler, nonce, hash và giới hạn

### 6.1. Inline event handler là một vấn đề bảo mật và bảo trì

Mẫu tránh dùng:

```html
<button type="button" onclick="saveDraft()">
  Lưu nháp
</button>
```

Một CSP giới hạn script inline thường **chặn** handler `onclick` như trên. Cách tổ chức mã rõ hơn:

```html
<button id="save-draft" type="button">
  Lưu nháp
</button>
<script src="/assets/app.js" defer></script>
```

Trong file JS cùng origin:

```js
const button = document.getElementById("save-draft");

button?.addEventListener("click", () => {
  // Xử lý lưu nháp theo nghiệp vụ thực tế.
  // Chỉ thông báo thành công sau kết quả đáng tin cậy.
});
```

Với `script-src 'self'`, file JS cùng origin có thể được cho phép nếu không bị các điều kiện khác chặn. Nội dung HTML native vẫn rõ ràng; nút không được coi là “đã lưu” khi chưa có logic thành công.

Không chuyển từ `onclick` sang `href="javascript:..."`. Nó vẫn trộn code vào thuộc tính URL và có thể bị CSP chặn.

### 6.2. Nonce: token ngẫu nhiên cho từng response

Nếu trang cần script inline, CSP có thể cho phép **một số script được gắn nonce** thay vì mở toàn bộ inline script.

Header minh họa:

```http
Content-Security-Policy: default-src 'self'; script-src 'nonce-GIA_TRI_NGAU_NHIEN_PER_RESPONSE'; object-src 'none'; base-uri 'self'
```

HTML tương ứng:

```html
<script nonce="GIA_TRI_NGAU_NHIEN_PER_RESPONSE">
  document.documentElement.dataset.ready = "yes";
</script>
```

Cặp placeholder trên **không phải cấu hình production**. Một nonce thích hợp:

1. Được tạo bằng **bộ sinh số ngẫu nhiên mật mã** ở server.
2. Có entropy đủ lớn, ví dụ **ít nhất 128 bit**.
3. **Đổi với mỗi HTTP response** (không tái dùng một nonce cố định cho mọi trang/lần tải).
4. Được đặt nhất quán vào **CSP response header** và thẻ script/style được cho phép trong **chính response đó**.
5. Không coi nonce là bí mật chống lại script đã được phép thực thi, và không chèn dữ liệu không đáng tin vào nội dung script đã có nonce.

Nonce là cơ chế **ủy quyền thực thi theo từng response**, khác với session token hoặc CSRF token. Không dùng một giá trị hardcoded chung chỉ vì dễ cache HTML.

### 6.3. Hash: phù hợp với mã inline tĩnh, bất biến

Một hash-source CSP có thể dùng với nội dung script inline tĩnh:

```http
Content-Security-Policy: script-src 'sha256-BASE64_DIGEST_DUNG'
```

Hash ở đây tính từ **nội dung inline script thực tế** theo quy tắc của CSP, không phải hash của `src` hay tên file. Dấu cách và xuống dòng có thể làm digest đổi. Một thay đổi nhỏ trong script inline đòi hỏi cập nhật hash.

**Phân biệt CSP hash với SRI:** CSP hash là biểu thức chính sách cho những cách dùng script/style tương ứng; **SRI `integrity`** được đặt trên phần tử tải tài nguyên và kiểm tra body tài nguyên ngoài. Chúng có thể kết hợp, nhưng **không tự thay thế nhau**.

### 6.4. `'strict-dynamic'` không có nghĩa “cho phép mọi script bên ngoài”

Với một CSP dựa trên nonce/hash đủ mạnh, `'strict-dynamic'` có thể truyền độ tin cậy từ một **root script được cho phép** tới các script mà nó nạp **một cách động** theo những quy tắc của CSP3:

```http
Content-Security-Policy: script-src 'nonce-MOI_RESPONSE_MOT_NONCE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
```

Điểm cần nhớ:

- `'strict-dynamic'` làm thay đổi ý nghĩa của host allowlist, `'self'` và một số keyword trong CSP3. Không chỉ đơn giản thêm nó vào chính sách cũ rồi cho rằng mọi URL allowlist vẫn hoạt động như trước.
- Root script có nonce/hash được phép cần được **đánh giá kỹ**, vì mã ấy có thể nạp thêm script.
- Không dùng `'strict-dynamic'` như biện pháp thay thế kiểm tra dependency hoặc nguồn tải.
- Cần thử với các browser mục tiêu vì chi tiết hỗ trợ CSP3 có thể khác.

### 6.5. Vì sao tránh `'unsafe-inline'` và `'unsafe-eval'`?

```http
# Minh họa CHÍNH SÁCH YẾU, không khuyến nghị:
Content-Security-Policy: script-src 'self' 'unsafe-inline' 'unsafe-eval'
```

- `'unsafe-inline'` cho phép nhiều dạng mã nội tuyến mà CSP muốn hạn chế, làm giảm khả năng chống XSS.
- `'unsafe-eval'` mở đường cho các cơ chế diễn giải chuỗi thành mã như `eval()` theo ngữ cảnh và giảm an toàn.
- Nếu thư viện yêu cầu các keyword này, hãy điều tra cách refactor, thay thư viện hoặc xây lại pipeline, thay vì mặc định nới chính sách cho cả site.

CSP nghiêm ngặt giúp **giảm rủi ro**, không bảo đảm một script root đã được cấp nonce không bao giờ có lỗi.

## 7. Ví dụ trọn luồng: HTTP header CSP với HTML có thể sử dụng

Giả sử server trả tài liệu dưới HTTPS, với tài nguyên JS/CSS cùng origin. HTML ở đây không sử dụng inline script, inline style hoặc event handler HTML. Điều này giúp cấu hình CSP đơn giản và dễ kiểm tra.

### 7.1. Phản hồi HTTP minh họa

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
Referrer-Policy: strict-origin-when-cross-origin
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000

<!DOCTYPE html>
<html lang="vi">
...
</html>
```

Đây là **ví dụ thiết kế**, không phải đoạn response đã được phục vụ từ server thật. Với HSTS cần hiểu giới hạn và yêu cầu HTTPS ở mục 11.

### 7.2. HTML tách code ra khỏi markup

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học HTML và security header</title>
  <link rel="stylesheet" href="/assets/site.css">
  <script src="/assets/enhance.js" defer></script>
</head>
<body>
  <main>
    <h1>Kiểm tra biểu mẫu</h1>
    <p>Thông tin cơ bản vẫn hiển thị khi JavaScript không tải.</p>

    <form action="/dang-ky" method="post">
      <label for="email">Email liên hệ</label>
      <input id="email"
             name="email"
             type="email"
             autocomplete="email"
             required>

      <button type="submit">Gửi đăng ký</button>
    </form>

    <details>
      <summary>Hướng dẫn nhập email</summary>
      <p>Nhập email có thể nhận thư phản hồi.</p>
    </details>
  </main>
</body>
</html>
```

Điểm tích cực:

- `lang="vi"`, heading, label, form và nút submit là HTML ngữ nghĩa.
- Script/CSS được đưa ra file; dễ áp `script-src 'self'` và `style-src 'self'` mà không cần `'unsafe-inline'`.
- `<details>`/`<summary>` có hành vi disclosure native phù hợp.
- Form có cấu trúc native và trường email có validation cơ bản.
- Nếu JS tải chậm, phần HTML vẫn đọc được; **gửi form thành công chỉ khi server thực sự xử lý `POST /dang-ky`**, không thể suy ra từ markup.
- CSP trên response **không tự tạo bảo vệ CSRF** hoặc quy trình xác nhận mail; server vẫn chịu trách nhiệm.

### 7.3. Một ví dụ server tạo nonce: minh họa không dùng nonce cố định

Sau đây là ví dụ **Node.js built-in HTTP server** để minh họa mối liên hệ giữa **response header và HTML trong cùng response**. Đây không phải server production hoàn chỉnh: chưa có router, session, CSRF, cache/CDN, TLS termination hay hệ thống log thích hợp.

```js
// demo-server.mjs
import { createServer } from "node:http";
import { randomBytes } from "node:crypto";

createServer((request, response) => {
  if (request.url !== "/") {
    response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("Không tìm thấy");
    return;
  }

  const nonce = randomBytes(16).toString("base64");

  const csp = [
    "default-src 'self'",
    "script-src 'nonce-" + nonce + "'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'"
  ].join("; ");

  const html = [
    "<!DOCTYPE html>",
    '<html lang="vi"><head><meta charset="utf-8">',
    "<title>Ví dụ nonce CSP</title></head><body>",
    "<main><h1>Trang có CSP nonce</h1>",
    '<button id="demo" type="button">Kiểm tra</button>',
    '<p id="message">Chưa bấm nút.</p>',
    "</main>",
    '<script nonce="' + nonce + '">',
    'document.getElementById("demo").addEventListener("click", () => {',
    '  document.getElementById("message").textContent = "Đã bấm nút.";',
    "});",
    "</script>",
    "</body></html>"
  ].join("");

  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Content-Security-Policy": csp,
    "X-Content-Type-Options": "nosniff"
  });
  response.end(html);
}).listen(8080);
```

Chạy trong môi trường có Node.js:

```bash
node demo-server.mjs
```

Mở `http://localhost:8080/` trong trình duyệt thử nghiệm. Dùng Network → Document → Response Headers xác nhận `script-src 'nonce-...'`; ở tab Elements, script tương ứng có thuộc tính nonce. Để xem giá trị nonce trong DOM khi debug, có thể kiểm tra **property `script.nonce`**; trình duyệt có thể che nonce khỏi `getAttribute("nonce")` như một phần hành vi hạn chế nonce. Không đưa nonce vào URL hoặc log ứng dụng production vô cớ.

**Vì sao ví dụ đúng về nguyên lý?** Nonce được tạo mới mỗi response, cùng một giá trị đi vào CSP header và script trong HTML. **Vì sao vẫn chưa production?** Nó chạy HTTP cục bộ, thiếu các biện pháp bảo mật khác và chỉ để học cách truyền chính sách.

## 8. Clickjacking và nhúng: `frame-ancestors` khác `<iframe>`

### 8.1. Hai hướng nhúng khác nhau

Một trang của bạn có thể chủ động nhúng tài liệu khác:

```html
<iframe
  src="https://video.example.org/tutorial"
  title="Video minh họa kiến thức HTML"
  loading="lazy"></iframe>
```

Đây là trường hợp **trang của bạn là bên nhúng**. `frame-src` trong CSP và `sandbox`/`allow` trên iframe ảnh hưởng khả năng tải/quyền của nội dung được nhúng.

Nhưng **người khác nhúng chính trang của bạn** lại là hướng ngược: ví dụ kẻ xấu đặt trang đăng ký của bạn trong một iframe bị phủ các lớp giao diện đánh lừa người dùng. Để hạn chế việc đó, response của **trang của bạn** cần:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Nó yêu cầu browser không cho tài liệu được nhúng bởi ancestor frame. Nếu site có nhu cầu được nhúng bởi một origin nhất định, có thể lập danh sách nguồn được phép thay vì `'none'`, nhưng phải xác minh luồng thật.

### 8.2. `X-Frame-Options` và `frame-ancestors`

Một header cũ hơn:

```http
X-Frame-Options: DENY
```

Có thể dùng `SAMEORIGIN` khi cần cùng origin nhúng. CSP `frame-ancestors` linh hoạt hơn và được ưu tiên trong mô hình chính sách hiện đại. Việc dùng cả hai có thể phục vụ một số môi trường cũ nếu giá trị được **phối hợp nhất quán**, nhưng không nên coi `ALLOW-FROM` là một giải pháp tương thích phổ quát.

**Không đặt `X-Frame-Options` bằng `<meta http-equiv>`**; browser không coi meta là header chống nhúng hữu hiệu.

### 8.3. Thuộc tính iframe vẫn có vai trò riêng

```html
<iframe
  src="https://widgets.example.org/report"
  title="Bảng báo cáo bên ngoài"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  loading="lazy"></iframe>
```

Trong ví dụ:

- `title` cung cấp tên truy cập cho frame.
- `sandbox` đặt giới hạn cho nội dung frame theo các token được cho phép.
- `referrerpolicy` điều khiển mức thông tin Referer gửi theo request.
- `loading="lazy"` ảnh hưởng thời điểm tải, **không** phải cơ chế sandbox.
- Chính sách bảo mật của trang **bị nhúng** có thể chặn framing dù trang cha cho phép.

Không cấp cùng lúc `allow-scripts` và `allow-same-origin` cho nội dung cùng origin một cách tùy tiện; tùy ngữ cảnh, tổ hợp này có thể làm suy yếu sandbox đáng kể. Nếu không kiểm soát nội dung nhúng, cần đánh giá mô hình tin cậy và dùng nguồn riêng biệt phù hợp.

## 9. `form-action` và `base-uri`: bảo vệ hành vi HTML khỏi đích ngoài ý muốn

### 9.1. `form-action` bảo vệ đích submit

Form native:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Server có thể đặt:

```http
Content-Security-Policy: form-action 'self'
```

Directive `form-action 'self'` giới hạn đích mà form được phép gửi tới same-origin theo chính sách CSP. Đây là **lớp chống chuyển hướng submit** khi markup bị thay theo hướng không mong muốn.

Nhưng `form-action` **không**:

- Xác thực rằng người dùng có quyền đăng ký.
- Kiểm tra định dạng/dữ liệu ở server.
- Bảo đảm CSRF token hợp lệ.
- Giới hạn mọi `fetch()`/XHR; các request này thuộc những directive khác như `connect-src`.
- Tự mã hóa nội dung form; kết nối an toàn vẫn cần HTTPS.

Vì `form-action` **không kế thừa `default-src`**, cần cấu hình nó riêng khi có yêu cầu giới hạn đích gửi.

### 9.2. `base-uri` hạn chế thay đổi cách phân giải URL tương đối

`<base href>` thay đổi base URL dùng để giải các URL tương đối trong HTML:

```html
<head>
  <base href="https://cdn.example.org/docs/">
</head>
<body>
  <a href="guide.html">Hướng dẫn</a>
</body>
```

Khi được cho phép, `guide.html` có thể trỏ theo base mới. Nếu một attacker chèn hoặc làm thay đổi `base` trong tài liệu, nhiều link và request tương đối có thể trỏ đến nơi khác với ý định.

CSP:

```http
Content-Security-Policy: base-uri 'self'
```

giới hạn giá trị base URL theo nguồn cho phép. Nếu ứng dụng **không bao giờ cần `<base>`**, có thể cân nhắc `base-uri 'none'`.

`base-uri` **không tự ngăn script chèn `href` tuyệt đối mới vào link**, không thay validation URL và không chứng minh mọi điều hướng đều đáng tin.

### 9.3. Ngữ nghĩa HTML và ranh giới thực thi phối hợp

Một `label` tốt, thứ tự focus hợp lý và nút submit rõ tên giúp **người dùng hiểu thao tác**. CSP `form-action` giúp giới hạn **đích gửi**. Server authentication/authorization/CSRF kiểm soát **quyền và tính hợp lệ của thao tác**. Ba lớp giải quyết **ba bài toán khác nhau**.

## 10. Report-Only: triển khai CSP mà không làm hỏng site ngay lập tức

Nếu gắn một CSP nghiêm ngặt lên một site cũ chứa nhiều inline event handler, thư viện ngoài hoặc request API, trình duyệt có thể chặn chúng, khiến người dùng không hoàn thành tác vụ. Để chuẩn bị triển khai, server có thể dùng:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Ở chế độ **Report-Only**, những vi phạm thuộc chính sách thử nghiệm thường được **ghi nhận/báo cáo** mà chính sách thử không chặn request hoặc script. Tuy nhiên, nếu response đồng thời có **một CSP enforcement khác**, enforcement đó **vẫn chặn** các vi phạm của chính nó.

### 10.1. Quy trình triển khai an toàn

1. **Kiểm kê** mọi script, CSS, image, font, API, iframe, worker và đích submit.
2. Xác định chính sách đích dựa trên **nhu cầu thật**, tránh host wildcard không cần thiết.
3. Gửi `Content-Security-Policy-Report-Only` để quan sát trên môi trường phù hợp.
4. Ghi nhận violation theo browser, tính năng và route; phân biệt lỗi ứng dụng với extension.
5. Sửa markup/code: bỏ `onclick`, `eval()` không cần thiết, gom script vào file hoặc dùng nonce/hash.
6. Kiểm thử thủ công các tác vụ: đăng nhập, đăng ký, thanh toán, form, trình đọc màn hình, tải chậm.
7. Chuyển sang `Content-Security-Policy` enforcement theo giai đoạn có quan sát và đường rollback.
8. Giữ báo cáo/kiểm thử khi thêm dependency hoặc thay build pipeline.

Report-Only **không phải bảo vệ production** cho những điều đang chỉ được báo cáo. Nó là công cụ **chuẩn bị và giám sát**, không phải bằng chứng site đã được khóa an toàn.

### 10.2. Báo cáo violation cần endpoint và chính sách dữ liệu

Một ví dụ header ở môi trường có hỗ trợ Reporting API:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.org/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-to csp-endpoint
```

`Reporting-Endpoints` khai báo endpoint nhận report; `report-to` trong CSP liên kết tên endpoint. Mức hỗ trợ và định dạng report có thể khác browser; một số hệ thống vẫn dùng `report-uri` để tương thích theo ngữ cảnh.

**Không gửi dữ liệu riêng tư vào hệ thống báo cáo mà không có kiểm soát**: report có thể chứa URL tài nguyên/trang và một số thông tin về hành vi. Cần giới hạn thu thập, bảo vệ endpoint, kiểm soát lưu trữ và cân nhắc trường hợp thông báo được tạo bởi extension hoặc nội dung ngoài ứng dụng.

### 10.3. Không có “Report-Only meta CSP”

Đoạn sau **không hoạt động như một CSP Report-Only hợp lệ**:

```html
<meta http-equiv="Content-Security-Policy-Report-Only"
      content="script-src 'self'">
```

Muốn thử chính sách **không chặn**, cần cấu hình **HTTP response header Report-Only** tương ứng. Meta-delivered CSP là cơ chế giới hạn có áp dụng, không phải một cách bật reporting thụ động thay thế.

### 10.4. Console không phải bằng chứng đầy đủ

Một số vi phạm có thể được báo cáo/hiển thị khác nhau giữa trình duyệt và cấu hình. Không chỉ dựa vào câu “Console sạch” để kết luận trang an toàn. Cần kiểm tra response headers, các luồng sản phẩm, tình huống với nội dung không tin cậy và bài kiểm thử bảo mật phù hợp.


## 11. Những HTTP security header quan trọng khác ngoài CSP

CSP được nhắc nhiều khi nói về XSS, nhưng nó không đảm nhiệm mọi ranh giới bảo mật. Tùy ứng dụng, các response header khác giải quyết những vấn đề khác nhau.

### 11.1. Bảng phân biệt trách nhiệm

| Header | Mục tiêu chủ yếu | Ví dụ minh họa | Giới hạn đáng nhớ |
|---|---|---|---|
| `Strict-Transport-Security` (HSTS) | Yêu cầu browser ưu tiên/ép HTTPS cho hostname sau khi chính sách hợp lệ được ghi nhớ. | `max-age=31536000` | Không thay TLS, không khắc phục lần truy cập đầu trên HTTP trước khi có chính sách, không có hiệu lực khi chỉ đặt qua meta. |
| `X-Content-Type-Options` | Hạn chế MIME sniffing, đặc biệt có tác động với script/style. | `nosniff` | Không thay `Content-Type` đúng hoặc kiểm tra nội dung tải về. |
| `Referrer-Policy` | Quy định thông tin `Referer` có thể gửi khi điều hướng/request. | `strict-origin-when-cross-origin` | Không ẩn URL khỏi thanh địa chỉ, lịch sử hoặc server nhận request. |
| `X-Frame-Options` | Hạn chế trang bị nhúng vào frame. | `DENY` | Cơ chế cũ; `frame-ancestors` linh hoạt hơn, không hỗ trợ hiệu quả qua meta. |
| `Permissions-Policy` | Hạn chế khả năng sử dụng một số tính năng browser. | `geolocation=(), camera=()` | Không thay hộp thoại cấp quyền hoặc xác thực ứng dụng. |
| `Cross-Origin-Opener-Policy` (COOP) | Điều khiển cách document nằm trong browsing context group với các cửa sổ khác. | `same-origin` | Có thể ảnh hưởng luồng popup/login; không phải chính sách CORS. |
| `Cross-Origin-Embedder-Policy` (COEP) | Kiểm soát việc nhúng các tài nguyên cross-origin, đặc biệt request `no-cors`. | `require-corp` | Có thể chặn ảnh/script/iframe của bên thứ ba nếu chưa cấu hình phù hợp. |
| `Cross-Origin-Resource-Policy` (CORP) | Tài nguyên trả lời điều kiện được embed cross-origin trong một số kiểu request `no-cors`. | `same-origin` | Không phải header cho phép JavaScript đọc response như CORS. |
| `Access-Control-Allow-Origin` | Cấp quyền CORS cho request đọc cross-origin phù hợp. | `https://app.example.org` | Không phải “tường lửa chặn mọi request”; server vẫn phải xác thực/phân quyền. |
| `Set-Cookie` với thuộc tính bảo mật | Ràng buộc cookie phiên: truyền qua HTTPS, JS đọc được hay không, gửi cross-site khi nào. | `Secure; HttpOnly; SameSite=Lax` | Không chống mọi XSS/CSRF hoặc lỗi quản lý phiên. |

Không nên sao chép **mọi header có tên “security”** vào mọi site mà không kiểm thử. Chẳng hạn, COEP nghiêm ngặt có thể làm hỏng tài nguyên nhúng ngoài; HSTS áp quá rộng cho subdomain chưa có HTTPS có thể gây lỗi truy cập; Permissions-Policy thiếu tính năng cần dùng có thể làm widget không hoạt động.

### 11.2. HSTS: không thể tạo bằng một thẻ HTML

Ví dụ response **được gửi qua HTTPS hợp lệ**:

```http
Strict-Transport-Security: max-age=31536000
```

Browser hỗ trợ HSTS ghi nhớ yêu cầu HTTPS theo thời gian `max-age` sau khi nhận chính sách hợp lệ qua HTTPS. Các truy cập sau đến hostname tương ứng có thể được nâng lên HTTPS theo quy tắc HSTS.

Một chính sách có thể thêm:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Nhưng `includeSubDomains` chỉ nên dùng khi **mọi subdomain liên quan đã thực sự có HTTPS đúng**. Preload HSTS là quyết định vận hành lớn hơn, đòi hỏi điều kiện và kế hoạch riêng; không thêm `preload` chỉ vì thấy trên checklist.

**Giới hạn:** HSTS chỉ được xử lý khi đến từ **HTTPS hợp lệ** theo quy tắc trình duyệt; một header HSTS trên phản hồi HTTP không tự biến kết nối HTTP đó thành an toàn. Cần HTTPS/TLS đúng, redirect HTTP→HTTPS thích hợp và quản lý chứng chỉ.

### 11.3. `X-Content-Type-Options: nosniff` và MIME

Ví dụ:

```http
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
```

`nosniff` hạn chế việc browser tự suy đoán nội dung trái với MIME được khai báo. Với script/stylesheet, trình duyệt có thể từ chối dùng response không có kiểu MIME phù hợp khi chính sách áp dụng.

Nếu server trả CSS nhưng header:

```http
Content-Type: text/html
X-Content-Type-Options: nosniff
```

trình duyệt có thể chặn việc áp dụng stylesheet, dù CSS trong body “trông giống CSS”. Cách sửa là **trả đúng Content-Type** và kiểm tra response, không bỏ `nosniff` để che cấu hình sai.

`nosniff` **không phải antivirus** và không kiểm tra hash hay độ an toàn logic của mã.

### 11.4. Referrer-Policy và quyền riêng tư

Ví dụ:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Chính sách này nhằm cân bằng việc gửi thông tin nguồn giới thiệu tùy cùng/cross-origin và bảo mật kết nối. Với yêu cầu hạn chế mạnh hơn:

```http
Referrer-Policy: no-referrer
```

Không có giá trị tốt nhất cho mọi site. Việc không gửi referrer có thể ảnh hưởng phân tích điều hướng hoặc các tích hợp cần thông tin đó; nhưng gửi URL đầy đủ cho bên thứ ba có thể làm lộ thông số URL nhạy cảm.

Một phần tử HTML cũng có `referrerpolicy` trong một số ngữ cảnh:

```html
<a href="https://docs.example.org/"
   referrerpolicy="no-referrer">
  Mở tài liệu tham khảo
</a>
```

Thuộc tính này **không thay** chính sách mặc định cấp tài liệu/server, và không có nghĩa dữ liệu bí mật có thể đặt thoải mái trong URL.

### 11.5. Permissions-Policy giới hạn khả năng dùng API

Ví dụ response:

```http
Permissions-Policy: geolocation=(), camera=(), microphone=()
```

Ý nghĩa thường gặp: không cho tài liệu sử dụng các tính năng nêu trên theo chính sách. Nhưng tính năng được hỗ trợ, cú pháp/allowlist và hành vi browser có thể thay đổi theo phiên bản. Cần kiểm tra nhu cầu thực tế.

Nếu trang có một nút “Bật vị trí” nhưng `geolocation=()` đang cấm, JavaScript có thể không được phép dùng API dù người dùng đã nhấn nút. Đừng chỉ kiểm tra onclick; hãy đọc **response header và lỗi quyền**.

Đối với iframe, thuộc tính `allow` có thể tham gia **phân quyền tính năng trong frame**, nhưng không thể nới rộng một quyền đã bị chính sách ở cấp cha/header cấm. Phân biệt `allow` cho feature policy với `sandbox` áp hạn chế cho frame.

### 11.6. Đừng dùng header lỗi thời làm cảm giác an toàn giả

`X-XSS-Protection` từng được các browser cũ dùng cho bộ lọc XSS; nó **không phải cơ chế bảo vệ XSS hiện đại đáng tin**, và có thể gây tác dụng phụ trong những môi trường cũ. Giải pháp chính vẫn là **output encoding**, kiểm soát dữ liệu, CSP phù hợp, và kiểm thử bảo mật.

Không coi việc liệt kê nhiều header trong scanner là một chứng chỉ “site an toàn”. Một trang có mọi header vẫn có thể bị lỗi phân quyền, SQL injection, CSRF hoặc lộ dữ liệu.

## 12. Cookie phiên: `Set-Cookie` và ranh giới không nằm trong markup

Một tài liệu HTML có thể chứa một form đăng nhập:

```html
<form action="/dang-nhap" method="post">
  <label for="username">Tài khoản</label>
  <input id="username" name="username" autocomplete="username" required>

  <label for="password">Mật khẩu</label>
  <input id="password"
         name="password"
         type="password"
         autocomplete="current-password"
         required>

  <button type="submit">Đăng nhập</button>
</form>
```

Những thuộc tính HTML này góp phần làm form **rõ tên, dễ dùng và giúp quản lý nhập liệu**. Nhưng quyền truy cập phiên **do server** và chính sách cookie kiểm soát.

### 12.1. Ví dụ cookie được trả từ server

```http
Set-Cookie: __Host-session=OPAQUE_SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Giải thích:

- `Secure` yêu cầu chỉ gửi cookie qua kết nối an toàn theo quy tắc cookie; không thay việc triển khai HTTPS đúng.
- `HttpOnly` hạn chế JavaScript truy cập cookie qua `document.cookie`; **không** có nghĩa XSS hết nguy hiểm, vì script độc có thể thực hiện các hành động khác trong origin và request có thể vẫn gửi cookie.
- `SameSite=Lax` hạn chế một số trường hợp gửi cookie cross-site; không thay hoàn toàn biện pháp CSRF của server.
- `Path=/` chỉ phạm vi đường dẫn.
- Prefix `__Host-` có các yêu cầu như `Secure`, `Path=/` và **không dùng Domain**, giúp hạn chế một số rủi ro cookie scope trong browser hỗ trợ.

**Giá trị cookie ở đây chỉ là ký hiệu**, không dùng nó làm token thật. Không đưa session ID vào HTML template, log công khai hoặc URL chỉ vì tiện debug.

### 12.2. Vì sao HTML không thể tự đặt `HttpOnly`?

Một script có thể dùng `document.cookie` để tạo một số cookie không có `HttpOnly`, nhưng JavaScript không có quyền tạo thuộc tính bảo vệ `HttpOnly` đúng nghĩa như server qua `Set-Cookie`. Một thẻ `<meta>` hoặc `<input type="hidden">` cũng không thể tạo bảo vệ ấy.

**Ranh giới tin cậy:** quyết định phiên, quyền truy cập và cookie bảo vệ phải được thiết kế ở **server/HTTP**, không chỉ dựa vào JavaScript hoặc cấu trúc form.

### 12.3. CSRF vẫn cần được đánh giá theo thao tác

`SameSite`, `Origin`/`Referer` checks, token CSRF và các ràng buộc xác thực là những lớp có thể được kết hợp tùy mô hình ứng dụng. Với yêu cầu thay đổi trạng thái, **server phải quyết định request có được phép hay không**.

Một form có `action="/chuyen-tien"` hợp lệ không tự được bảo vệ khỏi CSRF vì đã có CSP. `form-action 'self'` chủ yếu giới hạn đích của **form được khởi tạo trong tài liệu đã nhận CSP**, không thể ép mọi trang độc hại trên internet ngừng gửi request đến server của bạn.

## 13. Cross-origin: CORS khác CORP, COOP và COEP

Các cơ chế này dễ bị nhầm vì đều liên quan “cross-origin”. Nhưng chúng đặt **các ranh giới khác nhau**.

### 13.1. CORS: response có được truy cập ở chế độ CORS?

Ví dụ một ứng dụng ở `https://app.example.org` gọi API khác origin `https://api.example.org`.

Request có thể chứa:

```http
Origin: https://app.example.org
```

Response API có thể trả:

```http
Access-Control-Allow-Origin: https://app.example.org
Vary: Origin
```

CORS giúp browser quyết định JS trong origin của trang có được **đọc response** của request cross-origin theo quy tắc hay không. Nó **không phải cơ chế xác thực người dùng** và cũng không bảo đảm server từ chối mọi request bị browser chặn đọc.

Quan trọng:

- Với credentialed CORS request, cần cấu hình `Access-Control-Allow-Credentials` và origin cụ thể theo quy tắc; wildcard `*` không dùng cho phản hồi credentialed.
- Server vẫn phải kiểm tra phiên, quyền và dữ liệu; đừng dựa vào `Origin` như thay thế duy nhất cho authorization.
- `connect-src` trong CSP có thể ngăn trình duyệt của **trang đã nhận CSP** gửi một số loại kết nối; CORS quyết định quyền đọc response khi cross-origin.
- Có những request “simple” có thể được **gửi đi** dù script không được đọc response; không xem lỗi CORS là bằng chứng server chưa nhận request.

### 13.2. CORP: giới hạn ai được embed tài nguyên trong một số ngữ cảnh

Một response ảnh/script/style công khai hoặc riêng có thể khai báo:

```http
Cross-Origin-Resource-Policy: same-origin
```

Các lựa chọn thường gặp gồm `same-origin`, `same-site` hoặc `cross-origin` theo quy tắc của header. CORP đặc biệt có tác dụng với **request `no-cors`** và cách browser cho phép đưa response vào tài liệu ở origin khác.

- `same-origin` hạn chế việc nhúng theo cùng origin ở những ngữ cảnh áp dụng.
- `cross-origin` nêu tài nguyên có thể được embed cross-origin trong các kiểu request tương ứng.
- CORP **không cho JavaScript đọc response** như CORS, và không thay xác thực cho API.

Đối với tài nguyên nhạy cảm chỉ được dùng nội bộ, CORP có thể là một lớp phòng vệ; nhưng nó **không thay** quy tắc từ chối request trái quyền trên server.

### 13.3. COEP: chính sách về việc nhúng tài nguyên của trang

Ví dụ tài liệu HTML trả:

```http
Cross-Origin-Embedder-Policy: require-corp
```

Khi đó các tài nguyên cross-origin tải theo `no-cors` phải đáp ứng yêu cầu thích hợp, thường thông qua CORP hoặc cách tải cho phép CORS theo ngữ cảnh. **Không** suy ra một ảnh hay script bên thứ ba sẽ tiếp tục hiển thị chỉ vì trước kia URL tải được.

Một website sử dụng ảnh từ nhiều CDN cần kiểm kê và phối hợp với nhà cung cấp trước khi bật COEP nghiêm ngặt. Bật mà không thử có thể gây **mất ảnh, font, script hoặc widget**, ảnh hưởng cả giao diện và khả năng tiếp cận.

### 13.4. COOP: cách trang tương tác với cửa sổ khác

Ví dụ:

```http
Cross-Origin-Opener-Policy: same-origin
```

COOP giúp cô lập ngữ cảnh mở cửa sổ/cửa sổ được mở theo chính sách browser. Việc bật có thể ảnh hưởng các luồng popup như đăng nhập liên kết, thanh toán hoặc cửa sổ giao tiếp với origin khác. Không dùng như một “checkbox bật mọi lúc” mà không thử sản phẩm.

### 13.5. Cross-origin isolation là tổ hợp chính sách có điều kiện

Đối với một số tính năng nhạy cảm của trình duyệt, ứng dụng có thể cần đáp ứng **cross-origin isolation**, thường liên quan một cấu hình COOP và COEP phù hợp, đồng thời giải quyết các yêu cầu resource/iframe tương ứng. Không có một header lẻ bảo đảm môi trường đạt trạng thái ấy cho mọi trang.

Trước khi dùng tính năng phụ thuộc cross-origin isolation, cần kiểm tra:

- Tài liệu được phục vụ qua môi trường bảo mật phù hợp.
- COOP/COEP trên **đúng response**.
- Các ảnh, font, script, frame và worker cross-origin có header hoặc mode phù hợp.
- Tính năng popup/SSO không bị ảnh hưởng ngoài dự kiến.
- Browser mục tiêu và trạng thái `window.crossOriginIsolated` khi có liên quan.

### 13.6. Bảng ghi nhớ bốn cơ chế cross-origin

| Cơ chế | Câu hỏi chính |
|---|---|
| **CORS** | Script trong origin A có được **đọc response** origin B theo mode CORS? |
| **CORP** | Response của B có được **embed qua một số request `no-cors`** ở A? |
| **COEP** | Tài liệu A có yêu cầu tài nguyên cross-origin được **cho phép rõ ràng** để embed? |
| **COOP** | Cửa sổ của tài liệu A được **nhóm/cô lập khỏi cửa sổ khác** ra sao? |

Nếu một tài nguyên ngoài bị chặn, mở Network/Console để xác định đúng cơ chế đang chặn. **Đừng “sửa CORS” khi lỗi thực ra đến từ COEP hoặc CSP.**

## 14. CSP và Subresource Integrity (SRI) bổ sung nhau

Một script ngoài có thể được khai báo:

```html
<script
  src="https://cdn.example.net/library/4.2.0/library.min.js"
  integrity="sha384-THAY_BANG_HASH_BASE64_THAT"
  crossorigin="anonymous"
  defer></script>
```

**Đây là mẫu cú pháp; hash placeholder phải được thay bằng digest thật từ file đã kiểm tra** trước khi dùng.

- **CSP** có thể giới hạn nguồn script, cách thực thi và những nguồn mà mã trang được phép tải.
- **SRI** kiểm tra nội dung file có **khớp digest đã ghim** không.
- **CORS** tạo điều kiện để browser có response cross-origin phù hợp cho việc kiểm tra SRI.
- **HTTPS** bảo vệ kênh truyền trong giới hạn mô hình TLS.
- **Đánh giá thư viện** kiểm tra nội dung, license, dependency và hành vi có đáng tin không.

Một CSP cho phép toàn bộ `https://cdn.example.net` **không chứng minh mọi script của CDN đúng nội dung**. Một hash SRI khớp cũng **không chứng minh code an toàn** nếu file ban đầu đã chứa logic không mong muốn.

### 14.1. CSP header phải cho phép nguồn được sử dụng

Ví dụ:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
```

Một script ở CDN có thể được phép về nguồn theo CSP này, **nhưng vẫn bị SRI chặn** nếu hash không khớp. Ngược lại, file khớp SRI nhưng CSP không cho phép nguồn có thể vẫn bị chặn.

**Lưu ý:** nếu chuyển sang CSP nonce/hash kèm `'strict-dynamic'`, ý nghĩa allowlist nguồn thay đổi trong browser hỗ trợ CSP3; không thể áp trực tiếp quy tắc hostname của ví dụ đơn giản cho mọi cấu hình strict-dynamic.

### 14.2. SRI không tự bảo vệ toàn bộ dependency graph

Nếu file library đã ghim chạy code nạp thêm script hoặc request API, những tài nguyên phát sinh không tự được kiểm tra bằng digest của **file đầu vào**. Đội phát triển cần kiểm tra **Network/runtime**, khóa dependency, CSP phù hợp và kiểm soát các nguồn khác.

Một ứng dụng dùng dữ liệu người dùng nhạy cảm nên cân nhắc giảm tối đa script bên thứ ba chạy trong origin chính, ngay cả khi những script đó đều có hash hợp lệ.

## 15. Ranh giới HTML vẫn có vai trò: `sandbox`, `referrerpolicy`, `rel` và ngữ nghĩa

Việc nhiều biện pháp bảo vệ nằm ở HTTP không có nghĩa HTML “không liên quan bảo mật”. Một số thuộc tính HTML góp phần áp giới hạn **ở cấp phần tử**, nhưng chúng không thay chính sách cấp phản hồi/server.

### 15.1. Iframe title, sandbox, allow và referrerpolicy

```html
<iframe
  src="https://widgets.example.net/help"
  title="Hướng dẫn bên ngoài"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  loading="lazy"></iframe>
```

- `title` giúp người dùng công nghệ hỗ trợ nhận biết nội dung frame; không phải security header.
- `sandbox` áp giới hạn cho nội dung frame theo token được cho phép.
- `allow` (nếu dùng) có thể tham gia ủy quyền một số tính năng browser cho frame.
- `referrerpolicy` hạn chế thông tin Referer trong request tương ứng.
- `loading="lazy"` chỉ hướng dẫn thời điểm tải, không phải biện pháp hạn chế quyền.
- Response của trang **bị nhúng** vẫn có thể từ chối framing bằng `frame-ancestors`.

Đừng dùng iframe như một hàng rào bảo mật tuyệt đối nếu bạn cấp nhiều quyền, đặt nó cùng origin hoặc cho phép các tương tác nguy hiểm. Cần xét tổ hợp sandbox tokens và origin thực tế.

### 15.2. Liên kết mở cửa sổ khác

```html
<a
  href="https://docs.example.org/security"
  target="_blank"
  rel="noopener noreferrer">
  Tài liệu bảo mật (mở tab mới)
</a>
```

- `noopener` ngăn trang mới truy cập cửa sổ mở qua `window.opener` ở ngữ cảnh áp dụng.
- `noreferrer` hạn chế gửi thông tin Referer và có hiệu ứng tương ứng tới opener.
- Nói trước **“mở tab mới”** giúp giảm bất ngờ cho người dùng.

Các trình duyệt hiện đại thường có hành vi noopener mặc định với `target="_blank"` trong những trường hợp phổ biến, nhưng dùng thuộc tính rõ ràng vẫn giúp truyền đạt ý định và tăng độ dễ kiểm tra. Đây **không phải thay thế COOP** ở cấp tài liệu.

### 15.3. HTML giúp ngăn lỗi thiết kế, không quyết định authorization

```html
<form action="/xoa-tai-khoan" method="post">
  <button type="submit">Xóa tài khoản</button>
</form>
```

HTML mô tả một thao tác và có thể hoạt động với bàn phím. Nhưng những điều sau phải do server giải quyết:

- Người gửi đã xác thực chưa?
- Có quyền xóa tài khoản này không?
- Có CSRF protection và xác nhận phù hợp không?
- Có ngăn gửi lặp và ghi log theo yêu cầu không?
- Có phản hồi lỗi an toàn, không làm lộ thông tin không?

`button` đúng ngữ nghĩa **không** làm chức năng tự an toàn. Ngược lại, security header tốt cũng **không** giúp người dùng nhập form nếu label, error và focus thiếu.

## 16. Ví dụ cấu hình response header trên web server: chỉ một tầng của hệ thống

Một phần cấu hình **Nginx minh họa** cho một trang HTML tĩnh có CSS/JS cùng origin và không dùng inline script/style:

```nginx
# Ví dụ cho server HTTPS đã được cấu hình TLS riêng.
server {
    listen 443 ssl;
    server_name learning.example.org;

    # ssl_certificate, ssl_certificate_key và root bị lược
    # bỏ vì phụ thuộc hạ tầng. Đây không phải config chạy ngay.

    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header X-Frame-Options "DENY" always;
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

**Không sao chép nguyên vào production**. Ví dụ còn thiếu TLS certificate/path, `root` hoặc proxy upstream, logic form, các `location` khác, lỗi trang, cache, response từ backend và các thuộc tính hỗ trợ của nền tảng.

### 16.1. Những câu hỏi cần kiểm tra sau khi thêm header

1. Header được thêm vào **response HTML chính**, hay chỉ asset JS/CSS?
2. Có reverse proxy/CDN phía trước **ghi đè, gộp hoặc xóa** header không?
3. Header có xuất hiện ở response 404/500 và các route cần thiết không?
4. Có cấu hình `location` trong Nginx thay đổi cách kế thừa `add_header` không? Cần kiểm tra **response thực tế** thay vì đoán từ một file config.
5. Có nhiều CSP enforcement cùng tồn tại và chặn tài nguyên do **giao của nhiều chính sách** không?
6. Header HSTS có thực sự được gửi qua HTTPS hợp lệ không?
7. Có subdomain hoặc tích hợp nào chưa đủ khả năng áp HSTS/COEP/CSP tương ứng không?
8. Có script/style inline đang bị chặn ngoài dự kiến không?
9. Các endpoint API, login popup, frame và form action có còn hoạt động theo nghiệp vụ không?
10. Có cơ chế rollback nếu một header nghiêm ngặt làm gián đoạn tác vụ quan trọng không?

### 16.2. Không gửi HSTS tùy tiện trên localhost hoặc môi trường dùng chung

HSTS liên quan tới hostname đã ghi nhớ và có thể làm thay đổi cách browser kết nối lâu dài. Trong môi trường phát triển, nên dùng hostname/test domain được quản lý và cấu hình rõ ràng, không tùy tiện bật `includeSubDomains`/`preload` trên tên miền thật chỉ để thử nhanh.

### 16.3. Header từ CDN và ứng dụng có thể xung đột

Một nền tảng hosting có thể tự thêm CSP, XFO hoặc header cache; backend cũng thêm CSP. Kết quả có thể là **nhiều giá trị/chính sách** chứ không phải “giá trị cuối thắng”. Để xác minh, cần xem **Network → Headers của response người dùng thực sự nhận**, không chỉ source code server.

## 17. DevTools và terminal: kiểm tra chính sách thật, không suy từ HTML

### 17.1. Dùng Network để xem response trước khi parser xử lý

Các bước:

1. Mở DevTools → **Network**.
2. Tải lại trang, chọn request loại **Document** của HTML chính.
3. Xem **Response Headers**: `Content-Security-Policy`, `Content-Security-Policy-Report-Only`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, các header cross-origin.
4. Xem **Response** để xác định HTML có script, inline event handler, iframe, form hoặc meta CSP.
5. Xem tab **Console**: lỗi CSP, CORS, COEP/CORP, MIME, SRI có thể chỉ ra nguyên nhân khác nhau.
6. Chọn request JS/CSS bị lỗi để xem URL, status, Response Headers, Request Mode khi có và loại tài nguyên.
7. Thử thao tác người dùng thực: Tab, nhập email, submit thử ở môi trường test, mở iframe/popup nếu ứng dụng có.
8. Kiểm tra lại sau deploy/CDN/redirect, không chỉ localhost.

**Điều cần tránh:** nhìn một đoạn `<meta http-equiv="Content-Security-Policy">` trong Elements rồi tin đó là **toàn bộ** chính sách trang.

### 17.2. Dùng `curl` để xem HTTP response headers

Trong shell có `curl`:

```bash
curl -sS -D - -o /dev/null https://learning.example.org/
```

- `-D -` in response headers ra stdout.
- `-o /dev/null` không in body.
- Lệnh ở trên thực hiện yêu cầu **GET** đến URL minh họa.

Có thể dùng:

```bash
curl -I https://learning.example.org/
```

nhưng `-I` gửi **HEAD**; một số server/proxy trả headers khác với GET. Khi điều tra lỗi trang người dùng thấy, **GET với `-D`** thường đại diện hơn. Trong PowerShell cũ, `curl` có thể là alias của cmdlet; dùng `curl.exe` khi bạn muốn gọi đúng chương trình curl đã cài.

Với redirect, cần kiểm tra **mỗi response trong chuỗi**, không chỉ response cuối cùng. Đừng gửi cookie/token thật vào lệnh chia sẻ công khai hoặc copy nguyên response có dữ liệu nhạy cảm vào ticket.

### 17.3. Kiểm tra chính sách header khác meta bằng ví dụ tối thiểu

Một trang HTML chỉ có:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm tra CSP</title>
</head>
<body>
  <h1>Kiểm thử CSP</h1>
  <script src="/assets/demo.js" defer></script>
</body>
</html>
```

Nếu response header là:

```http
Content-Security-Policy: default-src 'self'; script-src 'none'
```

script bị hạn chế ngay cả khi HTML **không có meta CSP**. Đây là bằng chứng đơn giản rằng header CSP nằm **ngoài body markup**. Nếu server bỏ hoặc thay chính sách ấy, hành vi tải script có thể đổi mà **không thay tệp HTML**.

### 17.4. Kiểm tra DOM hiện tại không cho biết toàn bộ headers

`document.querySelectorAll("meta[http-equiv]")` chỉ trả các meta trong DOM. Nó **không thể dùng để liệt kê CSP response headers**, HSTS hay `Set-Cookie` mà browser nhận ở tầng HTTP.

Để đọc header cần dùng Network, response từ công cụ HTTP hoặc log/config server. Không khuyến khích phát triển một JS trên trang tự xem toàn bộ bảo mật HTTP: một số header như `Set-Cookie` được bảo vệ, và mọi thông tin header không mặc nhiên có sẵn cho script.

## 18. Phân biệt lỗi do CSP với lỗi do CORS, MIME, SRI và code

Khi một nút không hoạt động hoặc CSS không áp dụng, nguyên nhân không nhất thiết là CSP.

| Dấu hiệu | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| Console báo **Refused to execute inline script** | CSP chặn inline script hoặc handler. | Xem directive `script-src`/`script-src-attr`, nonce/hash và code. |
| `<script src>` cùng origin bị chặn | CSP `script-src 'none'` hoặc policy khác. | Xem Document Response Headers và script request. |
| CSS inline không áp dụng | `style-src` đang chặn, hoặc CSS sai. | Xem Console và Computed styles. |
| Ảnh từ CDN không hiện | Có thể `img-src`, COEP/CORP, CORS-mode, 404 hoặc lỗi mạng. | Network, Console và headers của image response. |
| Request API báo CORS | API không cấp quyền cross-origin phù hợp. | Xem `Origin`/`Access-Control-Allow-Origin`, phương thức và credentials. |
| Script trả HTTP 200 nhưng không chạy | Có thể bị SRI, CSP, MIME hoặc lỗi runtime. | Console + Network, kiểm tra hash/MIME/chính sách. |
| Trang không được đặt trong iframe | Có thể `frame-ancestors` hoặc XFO trên **trang bị nhúng**. | Xem response của trang bị nhúng. |
| Geolocation không hoạt động | Có thể Permissions-Policy, quyền người dùng hoặc môi trường không an toàn. | Header, API exception và permission state. |
| Popup SSO không giao tiếp được với opener | Có thể COOP hoặc cơ chế popup của ứng dụng. | Kiểm tra COOP và luồng popup. |
| Bất kỳ POST nào cũng trả 403 | Có thể CSRF/authorization phía server, không nhất thiết CSP. | Xem request tới server, response và log phù hợp. |
| Browser nâng HTTP URL lên HTTPS | HSTS hoặc `upgrade-insecure-requests` tùy ngữ cảnh. | Xem HTTPS/HSTS và chính sách document. |
| Cookie đăng nhập không gửi | Cookie SameSite/Secure/Path/Domain, CORS credentials, chặn third-party cookie hoặc server. | Xem cookie attributes và request credentials đúng ngữ cảnh. |

### 18.1. Sơ đồ quyết định khi tài nguyên không tải

```text
Tính năng không hoạt động
          |
          v
HTML ban đầu có nội dung/ngữ nghĩa đúng không?
          |
          v
Network: request đến đúng URL chưa?
       |                 |
      Chưa               Rồi
       |                 |
       v                 v
URL, parser, CSP      HTTP response thành công?
thứ tự/lazy           |                  |
                    Không                Có
                      |                  |
                      v                  v
                   404/5xx/DNS       Console báo?
                                       |
                                +------+---------+
                                |                |
                              CSP             CORS/MIME/
                                |             SRI/COEP...
                                v                v
                         Đúng directive?    Đúng policy,
                         nonce/hash/host?   headers, bytes?
                                |                |
                                +-------+--------+
                                        |
                                        v
                               Script/CSS đã dùng?
                                        |
                               +--------+--------+
                               |                 |
                              Có                Không
                               |                 |
                               v                 v
                       Kiểm tra runtime    Sửa nguyên nhân,
                       code và dữ liệu     không tắt bảo vệ
                                        |
                                        v
                         Kiểm thử keyboard, form,
                         khả năng đọc khi JS lỗi
```

**Nguyên tắc điều tra:** lấy bằng chứng ở đúng lớp. Nếu lỗi từ header, đừng chỉ sửa markup; nếu lỗi từ server authorization, không nới CSP; nếu lỗi từ code runtime, không đổ lỗi cho security header khi tài nguyên đã tải thành công.

## 19. Tình huống tổng hợp: trang đăng ký có CDN, iframe và API

Giả sử website học trực tuyến có:

- Tài liệu HTML do server render với `lang="vi"`.
- Một form đăng ký khóa học, gửi POST về cùng origin.
- Script nâng cao tải từ `https://cdn.example.net`.
- CSS chính từ cùng origin.
- Một iframe video từ `https://video.example.org`.
- Một API ở `https://api.example.org` dùng cho tìm kiếm bài học.
- Không muốn trang đăng ký bị website khác nhúng.

### 19.1. Đề xuất chính sách CSP minh họa

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self'; img-src 'self'; connect-src 'self' https://api.example.org; frame-src https://video.example.org; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

**Đây là bước đầu để kiểm thử, không phải policy production chắc chắn đủ.** Cần xem script có nội tuyến không, CDN có tải phụ thuộc động không, API có WebSocket không, font/ảnh/video có nguồn phụ khác không, tích hợp login/analytics có bị ảnh hưởng không.

### 19.2. Mẫu HTML ngữ nghĩa

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký khóa học HTML</title>
  <link rel="stylesheet" href="/assets/main.css">
  <script src="https://cdn.example.net/ui/4.2.0/ui.min.js"
          integrity="sha384-THAY_BANG_HASH_BASE64_THAT"
          crossorigin="anonymous"
          defer></script>
</head>
<body>
  <main>
    <h1>Đăng ký khóa học HTML</h1>

    <form action="/dang-ky" method="post">
      <label for="email">Email liên hệ (bắt buộc)</label>
      <input id="email"
             name="email"
             type="email"
             autocomplete="email"
             required>

      <button type="submit">Gửi đăng ký</button>
    </form>

    <section aria-labelledby="video-title">
      <h2 id="video-title">Giới thiệu khóa học</h2>
      <iframe
        src="https://video.example.org/html-intro"
        title="Video giới thiệu khóa học HTML"
        loading="lazy"></iframe>
    </section>

    <p>
      <a href="/huong-dan-dang-ky">
        Hướng dẫn đăng ký bằng văn bản
      </a>
    </p>
  </main>
</body>
</html>
```

**Lưu ý:** ví dụ chỉ là mẫu cấu trúc, không thể chạy thành công nếu chưa có endpoint, asset và digest thật. Nếu server thực sự xử lý form cần thêm kiểm tra quyền và CSRF theo nghiệp vụ. Với iframe/video, kiểm tra **chính sách của chính trang video** và khả năng truy cập nội dung.

### 19.3. Kiểm thử từng ranh giới, không gộp nguyên nhân

| Hạng mục | Trách nhiệm chính | Kết quả mong đợi |
|---|---|---|
| Form có label và nút | HTML | Người dùng hiểu điều khiển và gửi bằng bàn phím. |
| POST /dang-ky được xử lý đúng | Server | Validation, quyền, CSRF và trạng thái đáp ứng yêu cầu. |
| Form không gửi tới website lạ | CSP `form-action` | Trình duyệt của tài liệu có CSP giới hạn đích submit. |
| CDN script đúng bytes | SRI + CORS + nguồn được CSP cho phép | Mã chỉ được dùng khi các điều kiện phù hợp. |
| API phản hồi được JS đọc | CSP `connect-src` + CORS + xác thực | Kết nối được phép và server cấp quyền đúng. |
| Video iframe được tải | CSP `frame-src` + chính sách trang video | Nội dung hiển thị hoặc có fallback văn bản. |
| Website khác không nhúng trang đăng ký | Response CSP `frame-ancestors` | Browser hỗ trợ từ chối framing. |
| CSS/script thất bại | HTML nền/progressive enhancement | Vẫn có heading, form native và hướng dẫn; không giả báo thành công. |
| Cookie phiên | Set-Cookie + HTTPS + server | Cookie quản lý theo scope và policy đúng. |

Một ứng dụng chỉ thật sự được đánh giá khi **thử cả luồng người dùng**, không chỉ khi một scanner nhìn thấy tên header.

## 20. Ma trận kiểm thử CSP và security headers

Bảng dưới đây là **kế hoạch kiểm thử**, không phải báo cáo đã chạy thành công. Mỗi kịch bản cần ghi **môi trường, URL/response thực tế, thao tác, kết quả quan sát và kết luận**.

| Mã | Điều kiện | Thao tác kiểm tra | Kết quả mong đợi |
|---|---|---|---|
| S01 | Trang có CSP header `script-src 'self'` | Tải script cùng origin. | Được phép về nguồn nếu không có chính sách khác cấm. |
| S02 | CSP `script-src 'none'` | Thử script cùng origin. | Browser chặn script dù URL hợp lệ. |
| S03 | Có `onclick` dưới CSP chặn inline | Bấm nút thử nghiệm. | Handler inline không thực thi; Console có thể báo violation. |
| S04 | Đổi sang `addEventListener()` trong file cùng origin | Bấm nút có handler ngoài. | Tác vụ chạy nếu JS được tải và các điều kiện khác cho phép. |
| S05 | Script inline được cấp nonce hợp lệ | Tải trang, kích hoạt nút. | Script có nonce đúng được cho phép. |
| S06 | Nonce trong HTML khác nonce của CSP response | Tải trang thử. | Script inline không được cho phép. |
| S07 | Nonce được hardcode qua nhiều response | So sánh hai request. | Phát hiện cấu hình nonce yếu; không chấp nhận làm thiết kế production. |
| S08 | CSP qua meta khai báo `frame-ancestors 'none'` | Dùng trang thử nhúng iframe. | Không coi meta là cơ chế chống framing. |
| S09 | CSP header `frame-ancestors 'none'` | Thử nhúng vào trang khác. | Browser hỗ trợ từ chối nhúng. |
| S10 | Chỉ đặt `frame-src 'none'` | Thử trang khác nhúng trang này. | Không kết luận đã chống clickjacking; xem `frame-ancestors`. |
| S11 | CSP `form-action 'self'` | Thử form đích cross-origin có kiểm soát. | Form submission bị hạn chế theo CSP. |
| S12 | CSP `default-src 'none'` nhưng thiếu `form-action` | Phân tích chính sách. | Không suy ra form bị cấm mọi đích. |
| S13 | CSP `base-uri 'none'` | Thử `<base>` trong fixture. | Base URL không được áp dụng ngoài chính sách. |
| S14 | Report-Only policy cấm script thử | Quan sát violation. | Báo cáo/cảnh báo nhưng không do policy thử chặn. |
| S15 | Có một enforcement CSP cùng Report-Only | Thử script vi phạm enforcement. | Enforcement vẫn có hiệu lực. |
| S16 | `X-Content-Type-Options: nosniff` và MIME script sai | Tải script test. | Browser từ chối dùng trong ngữ cảnh áp dụng. |
| S17 | HSTS qua HTTPS hợp lệ | Kiểm tra response HTTPS và điều kiện triển khai. | Browser xử lý theo HSTS khi hỗ trợ; không suy ra từ meta. |
| S18 | Cookie `HttpOnly` | Kiểm tra `document.cookie` trong môi trường test. | Cookie HttpOnly không được JS đọc trực tiếp qua API này. |
| S19 | Cookie `SameSite` | Thử luồng cross-site theo nghiệp vụ. | Cookie được gửi/không gửi theo ngữ cảnh và quy tắc, server vẫn kiểm tra CSRF. |
| S20 | CORS thiếu `Access-Control-Allow-Origin` hợp lệ | Gọi API từ origin khác. | JS có thể bị chặn đọc response; không kết luận server chưa nhận request. |
| S21 | COEP `require-corp` với ảnh CDN không opt-in | Mở trang test. | Có thể bị chặn theo chính sách; cần điều chỉnh resource/mode. |
| S22 | COOP `same-origin` với luồng popup | Thử SSO hoặc callback. | Xác nhận luồng popup vẫn tương thích hoặc phát hiện giới hạn. |
| S23 | Script CDN khớp CSP nhưng sai SRI | Tải script đã sửa bytes. | SRI vẫn chặn script sai nội dung. |
| S24 | HTML/CSS/JS bản chính được tải chậm | Throttling và tắt JS. | Heading, link và nội dung nền hữu ích; form chỉ hoạt động khi server hỗ trợ. |
| S25 | Header gửi từ backend và CDN khác nhau | Xem Document Response Headers production. | Phát hiện header bị thay/gộp/mất, không chỉ đọc cấu hình nguồn. |
| S26 | Có nhiều enforcement CSP | Tải tài nguyên chỉ hợp một policy. | Không được nới lỏng bởi policy khác; cần đáp ứng tất cả policy áp dụng. |
| S27 | Header Permissions-Policy chặn geolocation | Gọi API với luồng test. | Không lấy vị trí trái chính sách; UI có thông báo phù hợp. |
| S28 | Form lỗi xác thực/CSRF | Submit dữ liệu thử tới server test. | Phản hồi an toàn, không nhầm lỗi server với CSP. |

### 20.1. Tiêu chí đánh giá không chỉ là “có header”

Một kiểm thử tốt cần trả lời:

- Header nằm trên **đúng response HTML** hay trên một tài nguyên không liên quan?
- Browser có **thực thi hoặc báo cáo** đúng theo chế độ enforcement/Report-Only?
- Có ảnh hưởng tới **luồng chính**: login, form, tải nội dung, video, API, popup?
- Người dùng bàn phím và trình đọc màn hình có **nhận được thông báo và giữ được tác vụ**?
- Khi chính sách chặn một dependency, HTML có **fallback hợp lý**?
- Đã kiểm tra browser mục tiêu và môi trường có CDN/proxy không?
- Có cách khôi phục/rollback khi policy mới gây lỗi không?

Không tự đánh dấu “đạt” cho một header chỉ vì đã cấu hình nó ở Nginx. Bằng chứng phải đến từ **response và hành vi trong browser**.

## 21. Bài tập thực hành

### Bài 1 — Phân loại ranh giới bảo mật

Cho tám yêu cầu:

1. Input email có nhãn rõ ràng và dùng được bằng bàn phím.
2. Giới hạn nguồn script mà browser có thể thực thi.
3. Ngăn một website khác đặt trang thanh toán của bạn trong iframe.
4. Bảo đảm request POST chỉ được xử lý khi người dùng có quyền.
5. Tạo cookie phiên không đọc được bằng `document.cookie`.
6. Yêu cầu browser ưu tiên HTTPS cho các lần truy cập sau hostname.
7. Cho phép một SPA đọc JSON response từ API khác origin.
8. Giới hạn việc tài liệu sử dụng API camera.

Hãy phân loại **HTML**, **CSP header**, **server authorization**, **Set-Cookie**, **HSTS**, **CORS** hoặc **Permissions-Policy**. Giải thích vì sao không thể dùng duy nhất một thẻ `<meta>` để xử lý cả tám.

### Bài 2 — Sửa một CSP “có vẻ khóa mọi thứ”

Server trả:

```http
Content-Security-Policy: default-src 'none'
```

Ứng dụng cần:

- Script và CSS cùng origin, không dùng inline script/style.
- Ảnh cùng origin.
- Form chỉ gửi đến same-origin.
- Không được website khác nhúng.
- Không dùng `object` và không cần `base`.

Yêu cầu:

1. Viết lại CSP với các directive cần thiết.
2. Chỉ ra vì sao `default-src 'none'` **không tự đặt** `form-action`/`frame-ancestors`.
3. Nếu `script-src 'none'` vẫn còn trong một header khác thì sao?
4. Kể tên hai thao tác kiểm thử trong DevTools sau khi triển khai.

### Bài 3 — Tìm bẫy của CSP qua meta

HTML có:

```html
<head>
  <script src="/assets/early.js"></script>
  <meta http-equiv="Content-Security-Policy"
        content="script-src 'none'; frame-ancestors 'none'; report-uri /reports">
</head>
```

Hãy:

1. Giải thích vì sao meta có thể **không áp ngược** cho script trước nó.
2. Chỉ ra hai directive trong meta **không được hỗ trợ**.
3. Viết cách cấu hình ở **HTTP response headers** nếu cần chống framing và ghi nhận vi phạm.
4. Giải thích vì sao không thể viết `http-equiv="Content-Security-Policy-Report-Only"` để thử chính sách không chặn.
5. Nêu khi nào meta CSP vẫn có thể hữu ích và giới hạn còn lại.

### Bài 4 — Thay inline event và thiết kế nonce

Mẫu HTML:

```html
<button type="button" onclick="showNotice()">Hiển thị thông báo</button>
```

Yêu cầu:

1. Viết lại thành `button` có ID, logic `addEventListener()` trong file JS.
2. Đề xuất CSP có thể cho phép script cùng origin mà không dùng `'unsafe-inline'`.
3. Nếu nghiệp vụ cần một script inline, mô tả cách server tạo nonce **mỗi response**.
4. Vì sao nonce cố định trong HTML tĩnh không phải cách dùng nonce an toàn?
5. Vì sao `'unsafe-eval'` không phải lời giải mặc định nếu thư viện báo lỗi?

### Bài 5 — CSP, form và chống clickjacking

Một trang đăng ký có:

```html
<form action="https://partner.example.org/submit"
      method="post">
  <label for="code">Mã đăng ký</label>
  <input id="code" name="code">
  <button type="submit">Gửi</button>
</form>
```

Server đang gửi:

```http
Content-Security-Policy: default-src 'self'; form-action 'self'; frame-src 'none'
```

Trả lời:

1. Vì sao form đến partner có thể bị CSP chặn?
2. Nếu nghiệp vụ **đã phê duyệt** gửi form đến partner, cần thay directive nào?
3. `frame-src 'none'` có chống site khác nhúng **chính trang đăng ký** không?
4. Viết directive chống framing phù hợp nếu trang không được nhúng.
5. Server có còn phải kiểm tra quyền/CSRF sau khi form được cho phép gửi không?

### Bài 6 — Header bảo vệ truyền tải, MIME và cookie

Một phản hồi đăng nhập có:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: session=abc123; Path=/
```

Hãy đề xuất những thay đổi thích hợp khi chạy **trên HTTPS hợp lệ** và giải thích:

1. `Secure`, `HttpOnly` và `SameSite` có nhiệm vụ gì?
2. Khi nào nên cân nhắc prefix `__Host-`?
3. HSTS có bảo vệ lần truy cập đầu trên HTTP trước khi browser từng biết chính sách không?
4. `nosniff` giúp gì, và có thay được `Content-Type` đúng không?
5. Vì sao không gửi cookie phiên thật trong một log hoặc ví dụ công khai?

### Bài 7 — Phân biệt CORS, CORP, COEP và COOP

Một dashboard từ origin A:

- Gọi API JSON ở B.
- Nhúng ảnh từ C.
- Mở popup SSO ở D.
- Muốn đáp ứng điều kiện cross-origin isolation cho một tính năng đặc biệt.

Hãy:

1. Gán **CORS**, **CORP**, **COEP**, **COOP** vào đúng bài toán.
2. Nêu vì sao CORS không tự cấp quyền truy cập dữ liệu ở server.
3. Giải thích vì sao bật `COEP: require-corp` mà chưa kiểm tra tài nguyên C có thể làm ảnh biến mất.
4. Nêu vì sao `COOP: same-origin` cần được thử với popup SSO.
5. Đề xuất cách kiểm tra browser và Network/Console trước release.

### Bài 8 — SRI và CSP không thay nhau

Một script tải từ CDN có `integrity` hợp lệ, nhưng Console báo “Refused to load the script because of CSP”. Trong một lần khác, CSP cho phép CDN nhưng script bị chặn do **hash mismatch**.

Yêu cầu:

1. Chỉ ra hai nguyên nhân khác nhau.
2. Nêu cách xác minh hash thật đã được tạo từ bản phát hành đáng tin.
3. Nêu vai trò của `crossorigin="anonymous"` và CORS khi SRI dùng với CDN.
4. Giải thích vì sao không xóa CSP hoặc `integrity` chỉ để trang hết lỗi.
5. Nêu những gì SRI của entry script **không bảo vệ tự động**.

### Bài 9 — Điều tra lỗi sau khi thêm CSP

Sau rollout, người dùng phản ánh:

- CSS trong `<style>` không áp dụng.
- Nút có `onclick` không chạy.
- Form GET hoạt động nhưng form POST gửi sang partner bị chặn.
- Màn hình lỗi 404 lại **không có CSP header**.
- Nhóm phát triển tưởng đã bật Report-Only bằng `<meta>`.

Hãy viết **quy trình chẩn đoán tối thiểu tám bước**, phân biệt:

1. Lỗi do CSP/HTML.
2. Header từ server/CDN.
3. Thiếu hoặc sai phạm vi của `form-action`.
4. Cấu hình Report-Only.
5. Lỗi riêng ở Nginx/proxy hoặc response 404.

Không đưa ra giải pháp “thêm `'unsafe-inline'` cho mọi trang” làm lựa chọn mặc định.

### Bài 10 — Thiết kế fallback và ma trận kiểm thử

Thiết kế trang HTML giới thiệu khóa học có:

- Heading, liên kết tài liệu và form đăng ký.
- Script nâng cao từ CDN.
- Video trong iframe từ nhà cung cấp khác.
- CSS chính cùng origin.

Hãy:

1. Viết **mẫu HTML ngữ nghĩa** có label, button, tiêu đề iframe và một đoạn văn thay thế nội dung video khi nó không tải.
2. Đề xuất CSP với `script-src`, `style-src`, `frame-src`, `form-action`, `frame-ancestors`.
3. Nêu những header khác cần cân nhắc, tránh áp bừa COEP/HSTS chưa kiểm thử.
4. Viết bảng ít nhất 10 kịch bản: CSP đúng/sai, hash SRI sai, CDN không mạng, iframe bị chặn, tắt JS, tab/focus, input validation, server trả lỗi, header bị CDN xóa, popup nếu có.
5. Phân biệt **HTML còn đọc được** và **server có xử lý form thật hay không**.

<details>
<summary>Gợi ý đáp án và tự đối chiếu</summary>

**Bài 1:** (1) HTML ngữ nghĩa; (2) CSP header, đặc biệt `script-src`; (3) `frame-ancestors` hoặc XFO phù hợp; (4) server authorization; (5) `Set-Cookie; HttpOnly`; (6) HSTS trên HTTPS; (7) CORS response đúng mode và server kiểm soát quyền; (8) Permissions-Policy. Một meta không tạo toàn bộ các header/biện pháp ấy.

**Bài 2:** Một chính sách khởi đầu:

```http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
```

Đây là ví dụ cho yêu cầu đã nêu, không tự cho phép font/API/frame khác. `form-action` và `frame-ancestors` không fallback từ `default-src`. Nếu có **CSP enforcement khác** cấm script, policy thứ nhất không tự mở lại script ấy. Kiểm tra Document Response Headers và hành vi tải file/script.

**Bài 3:** Meta không áp ngược cho script được xử lý trước nó. `frame-ancestors` và `report-uri` không được giao bằng meta. Để chống framing:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Để thử một chính sách không chặn:

```http
Content-Security-Policy-Report-Only: script-src 'self'; object-src 'none'
```

Nếu cần **nhận report từ xa**, cấu hình thêm endpoint và reporting directive/header phù hợp. Meta CSP hữu ích cho một **tập directive hạn chế**, từ thời điểm browser xử lý meta, nhưng không thay header enforcement/reporting toàn diện.

**Bài 4:** Đổi:

```html
<button id="show-notice" type="button">
  Hiển thị thông báo
</button>
<script src="/assets/app.js" defer></script>
```

Trong file JS:

```js
document.getElementById("show-notice")?.addEventListener(
  "click",
  () => {
    // Cập nhật phần tử hiển thị thông báo ở đây.
  }
);
```

CSP có thể dùng `script-src 'self'`. Với inline script cần nonce ngẫu nhiên từ server, mỗi response một giá trị được chia sẻ giữa header và script phù hợp. `'unsafe-inline'`/`'unsafe-eval'` nới quyền, không tự giải quyết gốc lỗi.

**Bài 5:** Form đang gửi cross-origin, bị hạn chế bởi `form-action 'self'`. Nếu đích partner được phê duyệt, có thể thêm origin đó vào `form-action`, nhưng cần xác minh chính sách dữ liệu, HTTPS và nghiệp vụ; không thêm mọi domain tùy tiện. `frame-src 'none'` cấm **trang này nhúng frame**, không chống trang khác nhúng nó. Cần `frame-ancestors 'none'` ở response của trang đăng ký. Authorization/CSRF vẫn do server quyết định.

**Bài 6:** Một cấu hình cookie phiên thường cân nhắc:

```http
Set-Cookie: __Host-session=OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie prefix yêu cầu đúng các điều kiện scope/secure. HSTS chỉ được thiết lập hợp lệ qua HTTPS, không loại bỏ hoàn toàn vấn đề lần đầu nếu browser chưa có chính sách/preload. `nosniff` hạn chế MIME sniffing, **không** sửa response có Content-Type sai. Không chia sẻ cookie thật.

**Bài 7:** CORS để JS ở A đọc API B theo chính sách; CORP cho tài nguyên C quyết định có cho embedding trong ngữ cảnh `no-cors`; COEP của A đặt yêu cầu embed; COOP liên quan quan hệ cửa sổ/popup với D. Không cơ chế nào thay quyền API phía server. Test thực tế trên browser và tích hợp popup trước rollout.

**Bài 8:** Trường hợp thứ nhất là CSP không cho phép nguồn/cách thực thi; trường hợp thứ hai là SRI content digest mismatch. Kiểm tra cả **CSP response header, SRI digest, URL, CORS và bytes bản build**. SRI không xác nhận thư viện tốt và không tự bảo vệ mọi script mà entry script nạp sau khi chạy.

**Bài 9:** Quy trình gợi ý: xem Document Response Headers → xác định tất cả CSP policies → kiểm tra lỗi Console → tìm inline script/style/handler → refactor thành file/nonce/hash → rà soát `form-action` → kiểm tra endpoint partner đã duyệt → cấu hình Report-Only qua header → kiểm tra Nginx/CDN inheritance và response 404 → thử lại keyboard/form/JS failure. Không nới `'unsafe-inline'` vô điều kiện.

**Bài 10:** HTML cần có heading, label, button và link thay thế video; form có action/method đúng, nhưng **chỉ hoạt động thật khi server có endpoint**. CSP phải cho phép đúng script/css/frame/form và chống framing theo yêu cầu. Không bật COEP nghiêm ngặt khi chưa kiểm kê cross-origin resource. Mỗi ca kiểm thử phải có **kết quả quan sát**, không đánh dấu “đạt” nếu thiếu backend hoặc môi trường thử.

</details>

## 22. Checklist trước khi bàn giao một trang có security headers

### 22.1. Cấu trúc HTML và khả năng tiếp cận

- [ ] `<!DOCTYPE html>`, `<html lang>`, title, heading, landmark và thứ tự nội dung có ý nghĩa.
- [ ] Form có `label`, `action`, `method` và nút submit đúng; server xác thực/validate/CSRF phù hợp.
- [ ] Không dùng `onclick`, `javascript:` hoặc HTML string injection khi có thể tổ chức mã bằng API DOM và external scripts.
- [ ] Trang có nội dung đọc được và điều hướng bằng bàn phím khi JS tải chậm/bị CSP chặn.
- [ ] Iframe có `title`, quyền `sandbox`/`allow` tối thiểu phù hợp, và nội dung thay thế dễ tiếp cận khi cần.
- [ ] Nút chỉ hoạt động bằng JS không giả báo thành công khi JS chưa sẵn sàng.
- [ ] CSS/script bị chặn không làm mất toàn bộ thông tin quan trọng hoặc chỉ báo focus.

### 22.2. CSP và HTTP response

- [ ] CSP được giao bằng **HTTP response header** khi cần đầy đủ tính năng bảo vệ.
- [ ] Không dùng meta để thay `frame-ancestors`, `sandbox`, reporting hoặc Report-Only.
- [ ] `default-src` và từng fetch directive phản ánh **tài nguyên thật**.
- [ ] `form-action`, `base-uri`, `frame-ancestors` được xét **riêng**, không ỷ lại `default-src`.
- [ ] Không mặc định cho `'unsafe-inline'`/`'unsafe-eval'` để hết lỗi.
- [ ] Nếu dùng nonce, server tạo giá trị ngẫu nhiên đủ mạnh **mỗi response**, khớp header–HTML.
- [ ] Nếu dùng CSP hash, tính đúng bytes/nội dung tĩnh và cập nhật khi code đổi.
- [ ] Nếu dùng `'strict-dynamic'`, đã kiểm tra trusted root script, dependency và browser mục tiêu.
- [ ] Có lộ trình Report-Only → kiểm thử → enforcement → giám sát và rollback.
- [ ] Đã xem **Response Headers thực** qua browser/CDN, không chỉ cấu hình server.

### 22.3. Security headers bổ sung

- [ ] Site cần HTTPS có TLS/redirect đúng; HSTS chỉ áp khi **đã sẵn sàng** và được gửi qua HTTPS hợp lệ.
- [ ] `X-Content-Type-Options: nosniff` đi cùng `Content-Type` chính xác.
- [ ] Referrer-Policy được chọn theo yêu cầu quyền riêng tư và tích hợp.
- [ ] Nếu không cho nhúng, có `frame-ancestors` phù hợp; XFO được xét khi cần tương thích.
- [ ] Permissions-Policy không vô tình cấm tính năng cần dùng.
- [ ] COOP/COEP/CORP được xem xét theo **từng yêu cầu cross-origin**, không bật tự động.
- [ ] CORS được cấu hình cho API/tài nguyên phù hợp, nhưng **không dùng thay authorization**.
- [ ] Cookie phiên dùng `Secure`, `HttpOnly`, `SameSite` và scope đúng theo mô hình ứng dụng.
- [ ] Thư viện CDN được ghim version, xem xét SRI và đánh giá phụ thuộc/runtime.

### 22.4. Kiểm thử và vận hành

- [ ] Đã thử đường dẫn bình thường và response lỗi/redirect.
- [ ] Đã thử script inline, external script, CSS, iframe, API và form action có liên quan.
- [ ] Đã kiểm tra CSP Report-Only không bị nhầm với enforcement.
- [ ] Đã kiểm tra nhiều CSP headers có thể đồng thời tồn tại.
- [ ] Đã thử CDN bị chặn, hash SRI sai, mạng chậm và tắt JavaScript.
- [ ] Đã thử login popup/SSO trước khi siết COOP/COEP.
- [ ] Đã thử bàn phím, zoom, form lỗi và công nghệ hỗ trợ khi có thể.
- [ ] Có quy trình phát hành, quan sát CSP violations và rollback khi chính sách mới làm hỏng tác vụ.
- [ ] Báo cáo kiểm thử có **bằng chứng và giới hạn**, không chỉ đánh dấu “an toàn” vì một scanner liệt kê đủ header.

## 23. Ghi nhớ và tài liệu tham khảo

- **HTML là một phần của hệ thống web, không phải toàn bộ ranh giới bảo mật.** Trang đúng ngữ nghĩa vẫn cần cấu hình server, HTTP headers và xử lý dữ liệu theo nghiệp vụ.
- **CSP** giúp hạn chế nguồn/tập lệnh/tài nguyên và một số hành vi; là phòng vệ bổ sung trước XSS, không thay encode/sanitize dữ liệu hay server authorization.
- **HTTP CSP header khác meta CSP.** `frame-ancestors`, `sandbox` và cơ chế báo cáo/Report-Only không được thay bằng meta.
- `default-src` là fallback cho nhiều fetch directives, **không** tự đặt `form-action`, `base-uri` hoặc `frame-ancestors`.
- **Nonce/hash** có thể giúp hạn chế inline script; nonce phải được tạo **mới mỗi response**. Đừng dùng `'unsafe-inline'` như cách mặc định để ứng dụng cũ hoạt động.
- **HSTS** quản lý HTTPS sau khi browser ghi nhớ chính sách; **nosniff** hạn chế suy đoán MIME; **Referrer-Policy** quản lý thông tin giới thiệu; **Permissions-Policy** hạn chế tính năng browser.
- **CORS, CORP, COEP và COOP là bốn cơ chế khác nhau**. Không dùng lỗi cross-origin chung chung để nới mọi chính sách.
- **Cookie HttpOnly/Secure/SameSite** là chính sách HTTP/server, không thể được tạo đầy đủ bằng markup.
- **SRI** kiểm tra bytes của tài nguyên ngoài; CSP xác định nguồn/cách thực thi; cả hai không thay kiểm tra chất lượng thư viện.
- **Report-Only** giúp thử CSP mà không do policy thử chặn, nhưng không phải enforcement. Cần kiểm thử thật và quản lý báo cáo an toàn.
- **Chẩn đoán theo tầng:** response headers → CSP/CORS/MIME/SRI → script/runtime → nghiệp vụ server → trải nghiệm người dùng.
- Trang nên cung cấp **nội dung HTML có ngữ nghĩa, điều hướng/form native và fallback** khi script hoặc CSS tải chậm hoặc gặp lỗi.

Tài liệu tham khảo chính thức và hướng dẫn:

- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
- [MDN — Content Security Policy (CSP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — CSP: Practical implementation](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CSP)
- [MDN — Content-Security-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)
- [MDN — CSP script-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src)
- [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors)
- [MDN — CSP form-action](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/form-action)
- [MDN — CSP base-uri](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/base-uri)
- [MDN — Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options)
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options)
- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy)
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Subresource_Integrity)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)



