# CORS, crossorigin và yêu cầu của các loại tài nguyên

Một trang HTML thường tải nhiều tài nguyên ngoài chính tài liệu: ảnh, CSS, font chữ, JavaScript, âm thanh, video và dữ liệu API. Chúng có thể ở cùng máy chủ hoặc ở một miền khác. Khi tải từ nơi khác, người phát triển thường gặp những câu hỏi:

- Vì sao ảnh từ một máy chủ khác **hiển thị bình thường** nhưng khi vẽ ảnh vào `<canvas>` lại không thể đọc pixel?
- Vì sao `<script src="...">` dạng cổ điển có thể chạy, còn `<script type="module">` trỏ tới cùng nơi lại báo lỗi **CORS**?
- Vì sao stylesheet bên ngoài được áp dụng nhưng lệnh đọc `sheet.cssRules` ném `SecurityError`?
- Vì sao font web không hiển thị mặc dù URL font mở trực tiếp được trong tab mới?
- Vì sao thêm `crossorigin="anonymous"` khiến một hình ảnh **ngừng tải** thay vì “sửa” sự cố?
- Khi nào trình duyệt gửi `OPTIONS` trước một yêu cầu và ai phải cấu hình `Access-Control-Allow-Origin`?

Để trả lời, cần phân biệt **khả năng đưa tài nguyên vào trang** với **quyền cho JavaScript đọc dữ liệu tài nguyên đó**. Hai việc này không phải lúc nào cũng có cùng chính sách.

Bài thuộc chương **Tải tài nguyên** của module **WEB_HTML**. Trọng tâm là viết HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cơ chế trình duyệt phân tích DOM và tải tài nguyên, đồng thời thiết kế giao diện vẫn dùng được khi mạng chậm, bị chặn yêu cầu hoặc tài nguyên trả lỗi.

Sau bài này, bạn có thể:

1. Giải thích **same-origin policy (SOP)**, CORS, request mode, credentials và phản hồi *opaque*.
2. Dùng `crossorigin="anonymous"` và `crossorigin="use-credentials"` đúng ngữ cảnh; hiểu việc **không viết thuộc tính** có thể khác với giá trị rỗng.
3. Phân biệt chính sách tải **ảnh, video/audio, script cổ điển, module script, stylesheet, font, fetch, preload** và những loại tải không tương đương CORS.
4. Đọc các HTTP header như `Origin`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` và `Vary: Origin`.
5. Hiểu lúc nào có **CORS preflight** và vì sao không thể “bật CORS” bằng một HTML attribute trên client.
6. Chẩn đoán lỗi bằng Network/Console của DevTools: phân biệt CORS với 404, MIME, CSP, CORP, mixed content, cookie và server.
7. Thiết kế đường dự phòng cho tài nguyên bên thứ ba để nội dung, form và liên kết quan trọng vẫn sử dụng được.

## 1. Trước hết, CORS không có nghĩa “mọi tài nguyên khác domain đều bị chặn”

**Same-origin policy** bảo vệ dữ liệu giữa những nguồn (*origin*) khác nhau. Tuy nhiên, nền tảng web từ lâu cho phép **nhúng** nhiều tài nguyên khác origin, chẳng hạn:

~~~html
<img src="https://static.example.org/images/lesson.png"
     alt="Sơ đồ cấu trúc một trang HTML">

<link rel="stylesheet"
      href="https://static.example.org/css/site.css">

<script src="https://static.example.org/js/legacy-widget.js"
        defer></script>
~~~

Các URL trên chỉ là **địa chỉ minh họa**, không bảo đảm có tệp thật. Nếu server cung cấp đúng tài nguyên và các chính sách bảo mật khác không chặn, một trang tại `https://learn.example.org` có thể **sử dụng** các tài nguyên đó theo quy tắc của từng loại.

Nhưng JavaScript của `https://learn.example.org` **không mặc nhiên được đọc phản hồi HTTP tùy ý** từ `https://static.example.org` hoặc `https://api.example.org`:

~~~javascript
fetch("https://api.example.org/private-data");
~~~

Với request cross-origin qua Fetch API, trình duyệt cần kiểm tra **CORS** trước khi cho JavaScript truy cập response. Nếu server không đồng ý, tác vụ có thể bị chặn ở phía script, dù request đã được gửi.

**Định nghĩa thực dụng:**

> CORS (*Cross-Origin Resource Sharing*) là cơ chế dựa trên HTTP header cho phép một origin chia sẻ response với một origin khác trong những trường hợp được quy định; trình duyệt thực thi kiểm tra ấy.

CORS **không phải** hệ thống xác thực, không tự cấp quyền truy cập người dùng, không mã hóa dữ liệu và không thay thế kiểm tra backend.

## 2. Xác định origin: scheme + host + port

Hai URL **same-origin** khi cùng **scheme**, **host** và **port hiệu lực**.

Giả sử trang chính là:

~~~text
https://learn.example.org:443/course/html
~~~

| Tài nguyên | Quan hệ với trang chính | Lý do |
| --- | --- | --- |
| `https://learn.example.org/course/css` | **Same-origin** | Cùng HTTPS, host và cổng 443 mặc định. |
| `https://learn.example.org:443/assets/a.png` | **Same-origin** | Viết rõ cổng mặc định vẫn là 443. |
| `http://learn.example.org/course/html` | **Cross-origin** | Khác scheme HTTP/HTTPS. |
| `https://api.example.org/lessons` | **Cross-origin** | Khác host. |
| `https://learn.example.org:8443/api` | **Cross-origin** | Khác port 443/8443. |
| `https://other.example.net/home` | **Cross-origin** | Khác host và site. |

### Cross-origin không đồng nghĩa cross-site

`learn.example.org` và `api.example.org` có thể là **same-site** theo quy tắc site (còn xét scheme trong mô hình *schemeful same-site*), nhưng vẫn là **cross-origin** do khác host. CORS đánh giá **origin**, trong khi cookie `SameSite` có quy tắc **site** khác.

Vì vậy, câu “hai subdomain cùng công ty” **không giúp trình duyệt bỏ qua CORS**.

### Mã JavaScript không tự quyết định origin nguồn phản hồi

Nếu trang chạy tại `https://learn.example.org`, mã `fetch("https://api.example.org")` không trở thành same-origin chỉ vì cả hai server do cùng nhóm phát triển quản lý. Cần server API **trả HTTP header CORS hợp lệ** hoặc thiết kế backend same-origin proxy phù hợp.

### Thử bằng `location.origin`

~~~javascript
console.log(location.origin);

const url = new URL("https://api.example.org/lessons");
console.log(url.origin);
console.log(url.origin === location.origin);
~~~

`location.origin` là nguồn của tài liệu hiện tại. Kết quả Boolean chỉ nói **same-origin hay không**, **không** nói server kia có cho phép CORS, có yêu cầu đăng nhập hay có trả dữ liệu hợp lệ.

### `file://` và môi trường local

Trang mở trực tiếp bằng `file://` có thể gặp xử lý origin đặc biệt/opaque tùy trình duyệt. CORS, module script hoặc `fetch()` cục bộ có thể hoạt động khác so với một trang phục vụ qua HTTP. Khi học tài nguyên web, nên thử trên **HTTP server phát triển** có origin rõ; đừng dùng hành vi `file://` làm chuẩn cho ứng dụng triển khai thật.

## 3. Một request: tải để hiển thị khác với tải để JavaScript đọc

Trong mô hình Fetch của trình duyệt, các khái niệm cốt lõi gồm:

- **Request mode**: `cors`, `no-cors`, `same-origin` hoặc `navigate` trong những ngữ cảnh tương ứng.
- **Credentials mode**: các quy tắc về gửi cookie, HTTP authentication và chứng chỉ TLS client.
- **Response type**: response JavaScript được phép quan sát (ví dụ `basic`, `cors`, `opaque`) hay bị chặn.
- **Destination**: tài nguyên phục vụ `image`, `script`, `style`, `font`, `video`, `audio`, `document`…; browser áp dụng các chính sách phù hợp.

Với một số tài nguyên nhúng cổ điển, browser có thể tải ở chế độ `no-cors`, **vẫn hiển thị/chạy được**, nhưng JavaScript không được đọc nội dung phản hồi theo cách tùy ý. Với `fetch()` cross-origin thông thường, browser dùng kiểm tra CORS để quyết định liệu response có thể đến được script.

### Bảng nguyên tắc theo loại tài nguyên

| Cách dùng | Mô hình thông thường khi cross-origin | Hệ quả chính |
| --- | --- | --- |
| `<img src>` không `crossorigin` | Có thể tải bằng `no-cors`. | Ảnh có thể hiển thị; dùng làm nguồn canvas có thể **taint** canvas. |
| `<img crossorigin="anonymous">` | CORS-enabled, không gửi credentials cross-origin. | Cần response CORS hợp lệ; nếu được, canvas có thể đọc pixel. |
| `<script src>` **classic** không `crossorigin` | Có thể tải `no-cors` để thực thi script. | Vẫn có thể chạy; thông tin lỗi cross-origin có thể bị hạn chế. |
| `<script type="module">` | Module graph được tải với **CORS**. | Cross-origin module cần header CORS hợp lệ. |
| `<link rel="stylesheet">` không `crossorigin` | Có thể tải CSS cross-origin mà không cho phép đọc quy tắc. | CSS có thể áp dụng, `cssRules` có thể bị chặn. |
| `@font-face` lấy font cross-origin | Font fetch theo CORS. | Server font phải cho phép origin sử dụng font. |
| `fetch("https://...")` | Mặc định `mode: "cors"`. | Script chỉ đọc response sau kiểm tra CORS thành công. |
| `<audio>`/`<video>` không `crossorigin` | Có thể tải phát media cross-origin theo chính sách media. | Phát được không đồng nghĩa đọc pixel/âm thanh tùy ý. |
| `<a href>` điều hướng trang | Navigation, **không tương đương `fetch()`**. | Có thể điều hướng cross-origin, nhưng script của trang cũ không được đọc DOM trang đích. |

Bảng này cố ý dùng “thông thường” vì mỗi loại tài nguyên còn chịu **CSP, MIME, CORP/COEP, redirects, cookies, caching, browser policies** và đặc tính API. Không suy từ bảng rằng mọi URL cross-origin đều được phép tải mà không có kiểm tra nào khác.

## 4. Thuộc tính `crossorigin` thực sự làm gì?

`crossorigin` là một **CORS settings attribute** được hỗ trợ trên một số phần tử tải tài nguyên như `img`, `audio`, `video`, `script` và `link` cho những loại link phù hợp.

Ví dụ:

~~~html
<img src="https://static.example.org/diagram.png"
     crossorigin="anonymous"
     alt="Sơ đồ HTML và DOM">
~~~

Nó không có nghĩa “hãy bỏ qua CORS”. Trái lại, nó thường **yêu cầu tải với CORS** để trình duyệt có thể sử dụng tài nguyên theo các quy tắc cho phép, ví dụ đọc pixel canvas hay chi tiết lỗi script. Máy chủ tài nguyên **phải trả header CORS phù hợp**.

### Các trạng thái quan trọng

| Trên phần tử | Ý nghĩa khi phần tử hỗ trợ CORS settings |
| --- | --- |
| **Không có `crossorigin`** | Thường là **No CORS state** cho classic subresource; nhiều loại dùng `no-cors`. Riêng module script và một số mục đích khác vẫn có quy tắc CORS riêng. |
| `crossorigin` | Thuộc tính có mặt và rỗng: thường tương đương **anonymous**. |
| `crossorigin=""` | **anonymous**. |
| `crossorigin="anonymous"` | Bật CORS, credentials thường ở chế độ `same-origin`: **không gửi credentials đến cross-origin**. |
| `crossorigin="use-credentials"` | Bật CORS với credentials mode `include`, cho phép gửi credentials đến cross-origin nếu các chính sách cookie/bảo mật khác cho phép. |

`crossorigin="anonymous"` **không tự xóa cookie trong trình duyệt** và không cấm cookie same-origin; nó chỉ điều chỉnh **credentials mode cho yêu cầu tương ứng**.

`crossorigin="use-credentials"` không bảo đảm cookie sẽ được gửi: cookie còn bị ràng buộc bởi domain/path, `Secure`, `SameSite`, chính sách chặn third-party cookies và các cơ chế bảo mật khác.

### Đừng dùng tùy tiện trên mọi tag

~~~html
<!-- Có ý nghĩa rõ trong việc tải ảnh với CORS -->
<img src="https://static.example.org/a.png"
     crossorigin="anonymous"
     alt="Ảnh minh họa">

<!-- Không có tác dụng biến iframe thành tài nguyên đọc tự do -->
<iframe src="https://other.example.org/page"
        title="Ví dụ trang bên ngoài"></iframe>
~~~

Một iframe cross-origin vẫn có **browsing context** và chịu same-origin policy cho việc truy cập DOM giữa hai trang. Đặt một thuộc tính lạ `crossorigin` lên iframe không phải cách cấp quyền đọc nội dung iframe. Nếu hai trang cần trao đổi, cân nhắc `postMessage()` với kiểm tra origin/source và chính sách của tài liệu nhúng.

### Thêm `crossorigin` có thể khiến tài nguyên ngừng tải

~~~html
<!-- Có thể hiển thị bằng no-cors khi server cho nhúng -->
<img src="https://static.example.org/photo.jpg"
     alt="Ảnh khóa học">

<!-- Bây giờ yêu cầu CORS; nếu thiếu ACAO có thể lỗi tải -->
<img src="https://static.example.org/photo.jpg"
     crossorigin="anonymous"
     alt="Ảnh khóa học">
~~~

**Không sửa một ảnh đang hiển thị bình thường bằng cách thêm `crossorigin` nếu không có nhu cầu CORS thực sự.** Để làm ảnh thành nguồn canvas có thể đọc, bạn còn cần cấu hình **server trả CORS**.

## 5. Header server: `Access-Control-Allow-Origin` là sự cho phép, không phải lệnh của trang

Khi `https://learn.example.org` yêu cầu dữ liệu từ `https://api.example.org`, browser có thể gửi:

~~~http
GET /public-lessons HTTP/1.1
Host: api.example.org
Origin: https://learn.example.org
Accept: application/json
~~~

Nếu API muốn cho phép origin này **đọc response**, server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://learn.example.org
Vary: Origin

{"count":3}
~~~

Header **`Access-Control-Allow-Origin` (ACAO)** trong *response từ tài nguyên* là cơ sở cho phép CORS. Nếu API có chính sách whitelist theo `Origin`, thêm `Vary: Origin` để cache biết rằng response có thể khác theo origin yêu cầu.

### Trường hợp tài nguyên công khai, không credentials

~~~http
Access-Control-Allow-Origin: *
~~~

Ký tự `*` có thể phù hợp cho **tài nguyên công khai** được yêu cầu **không có credentials cross-origin**. Nó **không cho phép** browser đọc response của credentialed request có credentials mode `include`.

### Trường hợp có credentials

Ví dụ response credentialed được cho phép:

~~~http
Access-Control-Allow-Origin: https://learn.example.org
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Server phải trả **một origin cụ thể được cho phép** (không phải `*`) và `Access-Control-Allow-Credentials: true` khi response được yêu cầu với credentials mode `include`.

Nếu request dùng credentials mode `include` mà response là:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

thì **không hợp lệ cho việc chia sẻ response đó** với browser: `*` và credentialed CORS không kết hợp theo cách này.

### Những header khác có vai trò riêng

| Header | Dùng để |
| --- | --- |
| `Origin` | Browser cho biết origin của ngữ cảnh yêu cầu khi áp dụng; server có thể so whitelist. |
| `Access-Control-Allow-Origin` | Cho phép một origin cụ thể hoặc `*` khi hợp lệ. |
| `Access-Control-Allow-Credentials` | Cho phép browser công khai response của request có credentials mode `include`, khi các điều kiện khác hợp lệ. |
| `Access-Control-Allow-Methods` | Nêu method được cho phép trong **preflight response**. |
| `Access-Control-Allow-Headers` | Nêu request header được cho phép trong **preflight response**. |
| `Access-Control-Max-Age` | Kiểm soát thời gian browser có thể cache kết quả preflight, chịu giới hạn triển khai. |
| `Access-Control-Expose-Headers` | Chỉ rõ những response header bổ sung mà JavaScript được đọc sau CORS thành công. |
| `Vary: Origin` | Hướng dẫn HTTP cache phân biệt response khi ACAO thay đổi theo Origin. |

**Không đặt `Access-Control-Allow-Origin` trong HTML, thẻ `meta`, JavaScript fetch request header hay CSS để “mở CORS”.** Đây là response header do **server tài nguyên** hoặc lớp proxy/CDN được ủy quyền kiểm soát.

### Không phản chiếu mọi Origin kèm credentials

Một cấu hình máy chủ kiểu “đọc mọi `Origin` rồi trả lại nguyên vẹn, kèm `Access-Control-Allow-Credentials: true`” có thể mở quyền đọc dữ liệu cho các website ngoài ý muốn. Server phải so **danh sách origin được phép**, xác thực người dùng, kiểm tra quyền và tránh chia sẻ dữ liệu riêng tư với mọi origin.

### Giá trị `null` không có nghĩa tin cậy

Một số ngữ cảnh như sandboxed document hoặc origin opaque có thể gửi `Origin: null`. Không nên coi `null` là “không có origin, vậy an toàn” và tự động cho phép dữ liệu nhạy cảm. Whitelist cần được xây theo mô hình đe dọa của hệ thống.

## 6. CORS preflight: khi nào browser hỏi trước?

Một số yêu cầu CORS được xem là **không thuộc nhóm CORS-safelisted/simple request**. Khi đó trình duyệt thường gửi **preflight request bằng phương thức `OPTIONS`** để hỏi server trước khi gửi request chính.

Những yếu tố thường kích hoạt preflight gồm:

- Method như `PUT`, `PATCH`, `DELETE` thay vì các method safelisted thông thường.
- Request header tự đặt **không safelisted**, ví dụ `X-Lesson-Token` hoặc `Authorization`.
- `Content-Type: application/json` được đặt cho request POST (khác các content type safelisted).

### Ví dụ fetch POST JSON cross-origin

~~~javascript
const response = await fetch(
  "https://api.example.org/registrations",
  {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Client-Version": "web-1"
    },
    body: JSON.stringify({ lessonId: 12 })
  }
);
~~~

Trong điều kiện thông thường, request này cần preflight vì `application/json` và `X-Client-Version` không thuộc nhóm request header safelisted cho CORS.

### Bước 1 — Preflight

~~~http
OPTIONS /registrations HTTP/1.1
Host: api.example.org
Origin: https://learn.example.org
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-client-version
~~~

Server có thể trả:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://learn.example.org
Access-Control-Allow-Methods: POST, GET
Access-Control-Allow-Headers: content-type, x-client-version
Access-Control-Max-Age: 600
Vary: Origin
~~~

### Bước 2 — Request chính

Khi preflight được chấp nhận, browser gửi POST chính. **Response POST cũng cần CORS headers phù hợp** để JavaScript được đọc kết quả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://learn.example.org
Vary: Origin

{"ok":true}
~~~

Nếu preflight thất bại, browser thường **không gửi request chính**. Nhưng nếu một request CORS **không yêu cầu preflight**, request chính có thể đã tới server dù browser sau đó **không cho JavaScript đọc response**.

### “Simple request” không có nghĩa mọi POST đều không preflight

Một yêu cầu CORS thường không preflight khi method thuộc `GET`, `HEAD` hoặc `POST` và chỉ sử dụng các request header/`Content-Type` safelisted theo quy định. Ví dụ các content type safelisted gồm:

~~~text
application/x-www-form-urlencoded
multipart/form-data
text/plain
~~~

Đây là **phân loại kỹ thuật của CORS**, không đánh giá yêu cầu có an toàn về mặt nghiệp vụ. Một POST đơn giản vẫn có thể **thay đổi dữ liệu server**, do đó máy chủ vẫn phải kiểm tra xác thực/ủy quyền và chống CSRF khi phù hợp.

### HTML form native khác fetch JSON

~~~html
<form action="https://api.example.org/register" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
~~~

Đây là **form navigation/submission của HTML**, không tự trở thành một JavaScript `fetch()` cross-origin được CORS cho phép. Browser có thể điều hướng tới trang kết quả theo quy tắc form, và các cơ chế khác như CSP `form-action`, cookie policy và CSRF áp dụng riêng.

Nếu thay bằng `fetch()` để lấy JSON ngay trong trang, phải xét **Fetch/CORS**, preflight, credentials, cấu trúc response và trạng thái lỗi một cách tường minh.

## 7. `fetch()`: mode `cors`, `no-cors` và response *opaque*

### Fetch cross-origin mặc định

~~~javascript
try {
  const response = await fetch(
    "https://api.example.org/public-lessons"
  );

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const data = await response.json();
  console.log(data);
} catch (error) {
  console.error("Không đọc được dữ liệu:", error);
}
~~~

`fetch()` mặc định dùng `mode: "cors"` và `credentials: "same-origin"`. Khi cross-origin, JavaScript chỉ đọc được response sau khi **CORS pass**. Nếu server không cho phép, fetch thường **reject với lỗi kiểu TypeError**, nhưng nhiều lỗi mạng khác cũng có thể cho kết quả tương tự; phải xem Network/Console để biết nguyên nhân.

### Chọn `mode: "no-cors"` không phải cách vượt CORS

~~~javascript
const response = await fetch(
  "https://static.example.org/data.json",
  { mode: "no-cors" }
);

console.log(response.type);   // Thường "opaque"
console.log(response.status); // 0 trên opaque response
~~~

Với cross-origin `no-cors`, JavaScript có thể nhận một **opaque filtered response**:

- Không được đọc body JSON.
- Không đọc được các response header như response bình thường.
- `status` có thể là `0` và `ok` là false.
- Không thể dùng `response.json()` để lấy dữ liệu thực.

Mục đích của `no-cors` **không phải** cho phép JavaScript đọc dữ liệu đã bị SOP bảo vệ. Chế độ này hữu ích cho một số request không đòi hỏi đọc response, ví dụ trong ngữ cảnh Service Worker/cache theo mô hình phù hợp.

### Một lỗi logic hay gặp

~~~javascript
// Sai tư duy:
// fetch(url, { mode: "no-cors" }).then(r => r.json())
~~~

Đặt `mode: "no-cors"` có thể làm thông báo CORS trong Console biến mất trong một số tình huống, nhưng **dữ liệu vẫn không được công khai cho script**. Đây không phải giải pháp cho một API JSON.

### Khi HTTP trả 404 hoặc 500

Nếu **CORS pass** và server trả status HTTP lỗi, lời gọi `fetch()` thường **resolve thành Response** với `response.ok === false`. Nó **không tự reject** chỉ vì HTTP 404 hay 500. Hãy kiểm tra status, content type, và thông điệp từ server. Nếu CORS không pass, JavaScript có thể không thấy status thật dù Network cho biết server đã trả response.

### Credentials với fetch

~~~javascript
const response = await fetch(
  "https://api.example.org/account",
  {
    mode: "cors",
    credentials: "include"
  }
);
~~~

Khi credentials mode là `include`, server cần **ACAO là origin cụ thể** và **`Access-Control-Allow-Credentials: true`** trong response phù hợp. Ngay cả vậy, cookies vẫn có thể bị chính sách SameSite/third-party cookie chặn; CORS không ép browser gửi cookie.

## 8. Ảnh `<img>`: hiển thị được không đồng nghĩa canvas đọc được

### Trường hợp một: chỉ hiển thị ảnh

~~~html
<figure>
  <img src="https://images.example.org/html-structure.png"
       alt="Sơ đồ các phần head và body của tài liệu HTML"
       width="640"
       height="360">
  <figcaption>Hai phần chính của tài liệu HTML.</figcaption>
</figure>
~~~

Với một hình ảnh cross-origin công khai và không bị các chính sách khác chặn, browser có thể tải/vẽ ảnh mà **không cần server trả `Access-Control-Allow-Origin`**. Nó có thể sử dụng `no-cors`, nhưng JavaScript của trang **không vì thế được phép đọc nội dung ảnh**.

Đây là điểm khác với `fetch("https://images.example.org/html-structure.png")`, nơi bạn chủ động yêu cầu đọc response bằng JavaScript và phải qua kiểm tra Fetch/CORS.

### Trường hợp hai: vẽ ảnh lên canvas rồi đọc pixel

~~~html
<img id="source-image"
     src="https://images.example.org/html-structure.png"
     crossorigin="anonymous"
     alt="Sơ đồ cấu trúc HTML"
     width="640"
     height="360">

<canvas id="preview" width="640" height="360">
  Bản xem trước sơ đồ cấu trúc HTML.
</canvas>
~~~

~~~javascript
const image = document.querySelector("#source-image");
const canvas = document.querySelector("#preview");

if (image instanceof HTMLImageElement && canvas) {
  image.addEventListener("load", () => {
    const context = canvas.getContext("2d");
    if (!context) return;

    context.drawImage(image, 0, 0, canvas.width, canvas.height);

    try {
      const pixels = context.getImageData(0, 0, 1, 1);
      console.log("Pixel đầu tiên:", [...pixels.data]);
    } catch (error) {
      console.error("Không thể đọc pixel canvas:", error);
    }
  });
}
~~~

Để **đọc pixel canvas** mà ảnh lấy từ origin khác:

1. Yêu cầu ảnh cần được thực hiện theo **CORS**; ở đây `crossorigin="anonymous"`.
2. Server ảnh trả `Access-Control-Allow-Origin` phù hợp, ví dụ `*` cho ảnh công khai không credentials.
3. Ảnh tải và giải mã thành công, rồi mới vẽ.
4. Canvas chưa bị **taint** bởi một nguồn cross-origin không CORS khác.

Nếu vẽ một ảnh cross-origin tải không CORS vào canvas, canvas thường bị đặt trạng thái **không origin-clean**. Các lệnh như `getImageData()`, `toDataURL()` hoặc `toBlob()` có thể báo `SecurityError`/không cho xuất dữ liệu. Cơ chế này ngăn JavaScript đọc thông tin hình ảnh mà origin khác không đồng ý chia sẻ.

**Vẽ được lên canvas không chứng minh canvas có thể xuất dữ liệu.**

### Đặt `crossOrigin` trước `src` khi tạo ảnh bằng JS

~~~javascript
const image = new Image();

// Thiết lập chính sách yêu cầu TRƯỚC khi đặt URL:
image.crossOrigin = "anonymous";
image.src = "https://images.example.org/html-structure.png";

image.addEventListener("load", () => {
  console.log("Ảnh đã tải với chính sách yêu cầu được thiết lập.");
});

image.addEventListener("error", () => {
  console.error("Không tải được ảnh; kiểm tra URL, Network và CORS.");
});
~~~

Nếu đặt `src` trước và đổi `crossOrigin` sau, request có thể đã bắt đầu ở chế độ không mong muốn; đổi thuộc tính có thể kích hoạt tải lại tùy browser/trạng thái. **Chọn chính sách từ đầu**.

### Khi nào không thêm `crossorigin`?

Nếu mục đích chỉ là **hiển thị ảnh trong bài học** và không cần JavaScript đọc pixel hay dùng nguồn trong một API đòi CORS, hãy cân nhắc giữ `<img src>` thông thường. Thêm `crossorigin` mà server không trả CORS hợp lệ có thể khiến ảnh **không hiện**.

### Hình ảnh không tải vẫn cần fallback

~~~html
<figure>
  <img src="https://images.example.org/learning-path.png"
       alt="Lộ trình học gồm: HTML cơ bản, CSS, JavaScript và tiếp cận web"
       width="600"
       height="320">
  <figcaption>Lộ trình học phát triển web.</figcaption>
</figure>

<p>
  Lộ trình bằng văn bản:
  HTML cơ bản → CSS → JavaScript → Khả năng tiếp cận.
</p>
~~~

`alt` phải phù hợp **nội dung cần truyền trong ngữ cảnh**, không chỉ ghi “hình ảnh”. Kích thước `width`/`height` giúp browser dự tính tỷ lệ và giảm layout shift. Khi tài nguyên lỗi hoặc tải chậm, văn bản HTML còn cho người học hiểu thứ tự cần thực hiện.

## 9. `<audio>` và `<video>`: phát được khác với đọc dữ liệu media

Ví dụ phát video với điều khiển gốc:

~~~html
<video controls
       preload="metadata"
       width="640"
       poster="/images/video-poster.jpg">
  <source src="https://media.example.org/html-intro.webm"
          type="video/webm">
  <source src="https://media.example.org/html-intro.mp4"
          type="video/mp4">
  <p>
    Không phát được video.
    <a href="/transcripts/html-intro.html">Đọc bản chép lời.</a>
  </p>
</video>

<p>
  <a href="/transcripts/html-intro.html">
    Bản chép lời nội dung video
  </a>
</p>
~~~

Media cross-origin có thể **phát trong phần tử media** theo chính sách tải phù hợp mà không cần JavaScript được quyền đọc byte của response. Nhưng có những thao tác như **vẽ frame video lên canvas rồi đọc pixel** cần một nguồn origin-clean theo quy tắc tương ứng.

### `crossorigin` trên media

~~~html
<video controls
       crossorigin="anonymous"
       width="640">
  <source src="https://media.example.org/lesson.mp4"
          type="video/mp4">
</video>
~~~

Với `crossorigin="anonymous"`, yêu cầu tải media được thực hiện theo CORS; server media phải cho phép origin bằng HTTP response header phù hợp. Nếu server không hỗ trợ CORS, video có thể **không tải** dù bản không có `crossorigin` vẫn phát được.

`crossorigin="use-credentials"` có ý nghĩa tương tự như với ảnh, nhưng cần response ACAO **không wildcard**, `ACAC: true` và chính sách cookies/credentials hợp lệ.

### Media và nguồn phân đoạn/redirect

Trong triển khai streaming thực tế, trình phát có thể yêu cầu manifest, các phân đoạn, ảnh poster hoặc tệp phụ ở **nhiều URL và origin**. Khi JavaScript player dùng `fetch()`/XHR hoặc các API phát streaming, các yêu cầu riêng đó cũng cần thỏa chính sách CORS/MIME/bảo mật phù hợp; không thể chỉ cấu hình CORS cho URL manifest đầu tiên rồi mặc định mọi phân đoạn sẽ hoạt động.

### Phụ đề `<track>`

~~~html
<video controls width="640">
  <source src="/media/lesson.mp4" type="video/mp4">
  <track kind="captions"
         src="/captions/lesson-vi.vtt"
         srclang="vi"
         label="Tiếng Việt"
         default>
</video>
~~~

Tệp WebVTT và URL của `track` có quy tắc tải riêng; với phụ đề cross-origin, cần kiểm tra yêu cầu CORS và tính tương thích giữa track, media element và server. **Không dùng `crossorigin` thay cho `kind`, `srclang`, `label`** và không bỏ phụ đề chỉ để hết lỗi tải.

### Thiết kế khi media lỗi

Đừng đặt tất cả kiến thức bắt buộc **duy nhất trong video**. Với bài học, hãy cung cấp bản chép lời, hướng dẫn chính bằng HTML, phụ đề khi cần và liên kết tải/tài liệu thay thế. `controls` native cho phép người dùng phát/tạm dừng khi không có JavaScript tùy biến.

## 10. Script cổ điển và module script: khác nhau quan trọng nhất

### Classic script cross-origin

~~~html
<script src="https://scripts.example.org/legacy.js"
        defer></script>
~~~

Với script **classic** thông thường và không có `crossorigin`, browser có thể tải cross-origin bằng `no-cors` rồi **thực thi JavaScript** nếu các kiểm tra khác cho phép. Nhưng vì tài nguyên không được chia sẻ theo CORS, thông tin lỗi script cross-origin có thể bị **giảm chi tiết** cho mã giám sát lỗi, ví dụ thông điệp “Script error.” thiếu stack.

Khi cần CORS để có thông tin lỗi đầy đủ theo ngữ cảnh:

~~~html
<script src="https://scripts.example.org/legacy.js"
        crossorigin="anonymous"
        defer></script>
~~~

Server script lúc này phải trả ACAO phù hợp. Nếu không, script có thể bị **chặn tải/thực thi**, chứ không tự động được phép đọc lỗi.

### Module script bắt buộc theo CORS cho cross-origin

~~~html
<script type="module"
        src="https://modules.example.org/app.js"></script>
~~~

Module scripts được tải bằng cơ chế CORS cho **module graph**, kể cả khi không ghi `crossorigin`. Một module cross-origin cần server trả ACAO đúng; nếu không, browser có thể báo lỗi CORS và từ chối chạy module.

Điểm dễ nhầm:

~~~html
<!-- Classic script có thể tải cross-origin mà không có ACAO -->
<script src="https://scripts.example.org/legacy.js"></script>

<!-- Module cross-origin cần CORS cho module graph -->
<script type="module"
        src="https://modules.example.org/app.js"></script>
~~~

`crossorigin="anonymous"` trên module không phải “bật CORS từ trạng thái tắt”, vì **module vốn đã dùng CORS**. Thuộc tính còn tham gia điều khiển **credentials mode** và hành vi tải liên quan.

### Import phụ cũng phải tải được

~~~javascript
// app.js là module
import { formatLesson } from "./format.js";

console.log(formatLesson("HTML"));
~~~

Mỗi tài nguyên trong **module graph** có URL tương ứng; module nhập từ origin khác cũng phải qua kiểm tra CORS phù hợp. Đường import tương đối được giải quyết theo URL module chứa nó, không mặc nhiên theo URL tài liệu HTML.

### MIME type của module cũng quan trọng

Module script có kiểm tra **MIME nghiêm ngặt**. Nếu server trả HTML trang lỗi với `Content-Type: text/html` thay vì JavaScript, browser có thể từ chối chạy dù CORS đúng. Đây là **lỗi loại dữ liệu**, không được sửa bằng cách thêm ACAO.

### `async`, `defer` không phải CORS

~~~html
<script src="/js/classic.js" defer></script>
<script type="module" src="/js/module.js"></script>
~~~

`defer` trên classic script bên ngoài và cơ chế trì hoãn mặc định của module có ảnh hưởng tới **thời điểm chạy tương đối với HTML parser**. Chúng **không cấp quyền CORS**. `async` cũng là cơ chế lịch chạy, không phải cách vượt hạn chế nguồn.

## 11. Stylesheet: CSS áp dụng được nhưng `cssRules` không đọc được

Trang HTML có thể sử dụng stylesheet cross-origin:

~~~html
<link rel="stylesheet"
      href="https://styles.example.org/lesson.css">
~~~

Trong nhiều ngữ cảnh, browser có thể tải và **áp dụng CSS** từ origin khác mà không đòi response cho JavaScript quyền đọc stylesheet.

Nhưng nếu script thử:

~~~javascript
for (const sheet of document.styleSheets) {
  try {
    console.log(sheet.href, sheet.cssRules.length);
  } catch (error) {
    console.warn("Không được đọc cssRules:", sheet.href, error.name);
  }
}
~~~

Một stylesheet cross-origin được tải kiểu không origin-clean có thể gây `SecurityError` khi đọc `cssRules`. Điều này **không có nghĩa CSS không được vẽ**. Browser có thể áp dụng CSS mà **không cho script đọc mã CSS**.

### Khi thực sự cần CSSOM truy cập cross-origin

~~~html
<link rel="stylesheet"
      href="https://styles.example.org/lesson.css"
      crossorigin="anonymous">
~~~

Khi `link rel="stylesheet"` được tải theo CORS và server stylesheet cho phép origin, các quy tắc truy cập CSSOM có thể được thực hiện theo những điều kiện liên quan. Nếu server **không trả ACAO**, stylesheet có thể **không còn tải được** ở chế độ này.

**Đừng thêm `crossorigin` chỉ vì trang dùng CSS từ CDN.** Nếu mục đích duy nhất là dùng style, hãy cân nhắc chính sách no-cors thông thường, caching, CSP, integrity và đường fallback.

### CORS không cho phép mã đọc tài liệu chứa CSS

Ngay cả khi đọc được CSSOM của stylesheet đã được CORS cho phép, điều đó **không mở quyền đọc DOM của iframe cross-origin**. Mỗi cơ chế có mục đích và phạm vi riêng.

### `@import` và tài nguyên tham chiếu trong CSS

~~~css
@import url("https://styles.example.org/components.css");

.banner {
  background-image: url("https://images.example.org/banner.png");
}
~~~

CSS có thể kéo theo các yêu cầu tài nguyên riêng, với **request destination, MIME và chính sách tương ứng**. Không mặc định rằng tải stylesheet thành công chứng minh mọi ảnh nền hoặc font nằm trong nó đều tải được.

## 12. Font web: cross-origin thường cần CORS dù CSS đã tải được

Đây là một trong những lỗi CORS phổ biến:

~~~css
@font-face {
  font-family: "Lesson Sans";
  src: url("https://fonts.example.org/lesson-sans.woff2")
       format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
~~~

Khi stylesheet tham chiếu một font cross-origin, **font request phải tuân theo CORS**. Server lưu font cần trả ACAO phù hợp; với font công khai không dùng credentials cross-origin, thường có thể dùng:

~~~http
Access-Control-Allow-Origin: *
Content-Type: font/woff2
~~~

Đừng suy rằng “CSS từ CDN đã áp dụng được, vậy mọi font từ CDN cũng được phép”. Font có yêu cầu CORS riêng.

### Khi font thất bại, nội dung vẫn phải đọc được

~~~css
body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
~~~

Font fallback `system-ui, sans-serif` giúp văn bản có thể được vẽ ngay cả khi tải font lỗi hoặc chậm. `font-display: swap` cho phép văn bản hiển thị bằng fallback trong khi font web được tải theo hành vi tương ứng; nó **không thay thế CORS**, không bảo đảm font sẽ thành công.

### Không dùng font icon làm phương tiện duy nhất truyền ý nghĩa

Nếu một ký tự font icon tạo ra nút “Xóa” mà font lỗi khiến icon biến mất, người dùng có thể không biết nút làm gì. Hãy giữ văn bản tên nút hoặc accessible name phù hợp và đường hiển thị dự phòng:

~~~html
<button type="button">
  <span aria-hidden="true">×</span>
  Xóa mục
</button>
~~~

Font chữ là tài nguyên trình bày. **Nội dung và hành vi cơ bản phải sống được khi font lỗi.**

## 13. Preload: tải trước đúng *mode* để tránh tải lại

`<link rel="preload">` báo cho browser biết một tài nguyên quan trọng sẽ được dùng về sau. Preload phải **phù hợp với loại tài nguyên và chính sách request thực**; không phải cứ preload URL là browser sẽ sử dụng đúng response.

### Preload font: có `as="font"` và `crossorigin`

~~~html
<link rel="preload"
      href="/fonts/lesson-sans.woff2"
      as="font"
      type="font/woff2"
      crossorigin>
~~~

Khi preload font, nên khai báo `crossorigin` (kể cả URL **cùng origin**) để request mode/credentials phù hợp với request font thực. Nếu preload font theo chế độ không khớp với việc CSS sau đó yêu cầu font, browser có thể phải **tải lại**, làm chậm trang và lãng phí băng thông.

### Preload ảnh có CORS và phần tử ảnh

~~~html
<link rel="preload"
      as="image"
      href="https://images.example.org/diagram.png"
      crossorigin="anonymous">
~~~

Ảnh sử dụng sau đó:

~~~html
<img src="https://images.example.org/diagram.png"
     crossorigin="anonymous"
     alt="Sơ đồ tài liệu HTML">
~~~

Để preload được tái sử dụng thuận lợi, cần khớp **URL, destination, mode, credentials** và những yếu tố cache/request liên quan. Nếu preload ảnh với CORS nhưng `img` không có `crossorigin`, hoặc ngược lại, có thể phát sinh **hai request**.

### Preload stylesheet và module

~~~html
<link rel="preload"
      href="/css/above-the-fold.css"
      as="style">
<link rel="stylesheet" href="/css/above-the-fold.css">
~~~

Với module script, dùng **`modulepreload`** khi thích hợp:

~~~html
<link rel="modulepreload" href="/js/app.js">
<script type="module" src="/js/app.js"></script>
~~~

`modulepreload` dùng cơ chế tải dành cho module, gồm các quy tắc CORS tương ứng. `crossorigin` nếu có ảnh hưởng đến credentials mode theo các quy tắc của loại link; nó không biến module cross-origin thành script miễn CORS.

**Đừng preload tất cả tài nguyên.** Nếu tài nguyên không được dùng ngay, preload có thể cạnh tranh băng thông với HTML/CSS/ảnh chính và làm trang chậm hơn. Đo qua Network/Performance thay vì dùng preload như mẹo chữa mọi lỗi tải.

### `as` không phải header CORS

~~~html
<link rel="preload"
      as="font"
      href="https://fonts.example.org/font.woff2"
      crossorigin>
~~~

`as="font"` nói **loại tài nguyên/destination** và có ảnh hưởng đến chính sách/tái sử dụng request; `crossorigin` yêu cầu chế độ CORS/credentials; **ACAO do server trả**. Ba phần này không thể hoán đổi vai trò.

## 14. CORS không phải CSP, CORP, COEP, SRI hay MIME

Một tài nguyên có thể bị chặn vì **nhiều lý do khác nhau**. Đừng gắn nhãn CORS cho mọi dòng đỏ trong Console.

| Cơ chế | Câu hỏi nó giải quyết |
| --- | --- |
| **CORS** | Origin đang yêu cầu có được **chia sẻ response** theo chính sách CORS không? |
| **CSP — Content Security Policy** | Tài liệu có cho phép tải script/style/img/font/connect/frame từ nguồn này không? |
| **CORP — Cross-Origin-Resource-Policy** | Server tài nguyên có cho phép một số kiểu **nhúng tài nguyên theo no-cors** từ nơi khác không? |
| **COEP — Cross-Origin-Embedder-Policy** | Tài liệu có yêu cầu tài nguyên nhúng cross-origin thỏa CORS/CORP để tạo môi trường cô lập hơn không? |
| **SRI — Subresource Integrity** | Bytes của script/stylesheet có khớp hash toàn vẹn mà trang mong đợi không? |
| **MIME/type check** | Response có loại nội dung đúng với script/module/style/font/media không? |
| **Mixed content** | Trang HTTPS có đang yêu cầu tài nguyên HTTP bị chặn/nâng cấp theo chính sách browser không? |
| **SOP iframe** | Script của một trang có được đọc DOM của trang trong iframe khác origin không? |

### Ví dụ CSP chặn script, không phải CORS

~~~http
Content-Security-Policy: script-src 'self'
~~~

Một script từ `https://scripts.example.org` có thể bị **CSP chặn** dù server script trả ACAO hợp lệ. Muốn sửa cần xem chính sách `script-src` phù hợp, không chỉ đổi `crossorigin`.

### Ví dụ CORP bảo vệ tài nguyên

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

Một ảnh cross-origin được nhúng bằng `no-cors` có thể bị **CORP chặn** theo chính sách tài nguyên. Đây là cơ chế khác với việc CORS quyết định JavaScript có quyền đọc response. Nếu app bật COEP yêu cầu cô lập, cần thiết kế tài nguyên bên thứ ba phù hợp với CORP/CORS.

### SRI đi kèm CORS nhưng không thay thế CORS

Trong một `<script>` hoặc `<link rel="stylesheet">` có thể dùng thuộc tính `integrity` với **digest thật** của nội dung phát hành, ví dụ theo thuật toán `sha384` và dữ liệu hash mã hóa Base64. Không nên viết một hash giả vào ví dụ HTML rồi để người học tưởng nó tải được: SRI yêu cầu **bytes phản hồi khớp chính xác digest**. Khi dùng SRI cho tài nguyên cross-origin, cần bảo đảm response đủ điều kiện CORS, thường thông qua `crossorigin="anonymous"` và header ACAO phù hợp; **hash đúng không làm bỏ qua CORS**. Nếu hash sai, tài nguyên có thể bị chặn dù CORS đúng.

### MIME khác CORS

Một URL `/app.js` trả `Content-Type: text/html` do máy chủ chuyển tới trang lỗi có thể làm **module** thất bại vì MIME. Thêm ACAO không biến HTML thành JavaScript; phải sửa **response body/status/content type** và đường dẫn backend.

## 15. CORS không phải đăng nhập, phân quyền hay chống CSRF

Giả sử một API trả danh sách bài học đã mua:

~~~text
GET https://api.example.org/my-lessons
~~~

API này cần **xác thực người dùng** và kiểm tra người đó được quyền xem bài nào. Dù browser có thể gửi cookie và dù response CORS được cho phép, backend vẫn phải tự xét quyền đọc dữ liệu.

### Ba câu hỏi tách biệt

1. **Người gửi là ai?** Cookie phiên, token hoặc cơ chế xác thực tương ứng.
2. **Người đó được phép làm gì?** Kiểm tra quyền trên máy chủ, không tin tham số URL do client gửi.
3. **Trang có origin khác được phép đọc response không?** CORS.

CORS giải quyết câu hỏi **thứ ba**, không tự giải quyết hai câu trước.

### Credentials và cookie

~~~javascript
const response = await fetch(
  "https://api.example.org/my-lessons",
  {
    mode: "cors",
    credentials: "include"
  }
);
~~~

Nếu yêu cầu credentials được phép và cookie hợp lệ theo chính sách browser, nó có thể được gửi. Nhưng:

- Cookie `SameSite=Lax` hoặc `Strict` có thể không được gửi trong những bối cảnh cross-site thích hợp.
- Cookie `SameSite=None` thường yêu cầu `Secure`, và chính sách chặn third-party cookies vẫn có thể tác động.
- Cookies có phạm vi `Domain`/`Path` và ngày hết hạn riêng.
- `HttpOnly` ngăn JavaScript đọc cookie qua `document.cookie`, **không** làm cookie không thể được browser gửi trong request hợp lệ.
- `Access-Control-Allow-Credentials: true` **không bảo đảm cookie tồn tại** hoặc được gửi.

**Cross-origin** và **cross-site** phải được đánh giá riêng. Hai subdomain có thể cross-origin nhưng cùng site; một domain khác site còn chịu các quy tắc cookie khác.

### Preflight không thay thế chống CSRF

Một số request đơn giản, chẳng hạn POST với content type safelisted, có thể **được gửi tới server mà không có preflight**. Trang tấn công không nhất thiết được **đọc response**, nhưng request thay đổi dữ liệu có thể đã xảy ra.

Với thao tác ghi như đổi email, đăng ký khóa học, xóa tài khoản, máy chủ cần **bảo vệ CSRF theo mô hình xác thực của ứng dụng**, kiểm tra origin/referer hoặc token phù hợp, SameSite và các cơ chế khác khi cần. **CORS không phải bộ lọc mọi request cross-origin**.

### Token trong URL không an toàn hơn nhờ CORS

~~~html
<!-- Không đưa thông tin xác thực/bí mật vào URL tài nguyên công khai -->
<img src="https://images.example.org/private.png?secret=token-value"
     alt="Ảnh minh họa">
~~~

Một token trong URL có thể xuất hiện trong log, lịch sử, bộ nhớ đệm, công cụ giám sát hoặc bị tiết lộ theo những đường khác. CORS không mã hóa hay ẩn URL. Dùng thiết kế xác thực và URL truy cập có thời hạn/quyền hạn phù hợp với nhu cầu, đồng thời tránh đặt bí mật trong ví dụ học hoặc mã nguồn.

## 16. `crossorigin` khác `referrerpolicy`, `integrity` và `fetchpriority`

Cùng một phần tử tải tài nguyên có thể mang nhiều thuộc tính. Chúng điều khiển **những vấn đề khác nhau**.

~~~html
<img
  src="https://images.example.org/course-diagram.png"
  crossorigin="anonymous"
  referrerpolicy="strict-origin-when-cross-origin"
  fetchpriority="high"
  alt="Sơ đồ quá trình trình duyệt tải tài nguyên"
  width="800"
  height="450">
~~~

| Thuộc tính | Vai trò |
| --- | --- |
| `src`/`href` | Chọn URL tài nguyên. |
| `crossorigin` | Chọn chế độ yêu cầu CORS/credentials khi loại phần tử hỗ trợ. |
| `referrerpolicy` | Điều khiển lượng thông tin URL trang nguồn được gửi trong header `Referer` khi áp dụng. |
| `integrity` | Kiểm tra hash toàn vẹn của tài nguyên được tải, áp dụng với loại phần tử hỗ trợ. |
| `fetchpriority` | Gợi ý ưu tiên tải tài nguyên; **không phải lệnh bắt buộc** và không cấp quyền CORS. |
| `loading="lazy"` | Trì hoãn một số tài nguyên như ảnh/iframe tới khi cần theo quy tắc trình duyệt. |
| `type`/`as` | Gợi ý/khai báo loại tài nguyên và đích sử dụng trong các phần tử tương ứng. |

### CORS và Referrer Policy là hai khái niệm riêng

Request có thể gửi:

~~~http
Origin: https://learn.example.org
Referer: https://learn.example.org/course/html
~~~

`Origin` biểu thị **origin** phục vụ kiểm tra CORS và những cơ chế liên quan, không có phần đường dẫn. `Referer` (tên header lịch sử cố ý thiếu chữ “r”) có thể chứa URL hoặc chỉ origin tùy **Referrer Policy**.

`referrerpolicy="no-referrer"` không xóa `Origin` của CORS request và **không thay thế `Access-Control-Allow-Origin`**. Ngược lại, `crossorigin` không tự che IP, URL tài nguyên, cookie hay thông tin header Referer.

### Ưu tiên tải không phải quyền bảo mật

Một ảnh có `fetchpriority="high"` nhưng server không trả ACAO khi bạn yêu cầu CORS vẫn sẽ **thất bại kiểm tra CORS**. Trình duyệt không “ưu tiên vượt bảo mật” chỉ vì tài nguyên quan trọng.

## 17. Redirect, CDN và cache: CORS phải đúng với response cuối cùng

Một URL ảnh/API có thể chuyển hướng:

~~~text
https://api.example.org/data
   |
   | 302 Redirect
   v
https://cdn.example.net/data.json
~~~

Việc redirect có thể làm yêu cầu đi qua **origin khác**, thay đổi yêu cầu cookie, URL được nạp và những ràng buộc CORS/Fetch liên quan. Hãy kiểm tra **cả chuỗi redirect và response cuối** trong Network, không chỉ header của URL khởi đầu.

### Một tình huống lỗi phổ biến

1. Tệp JavaScript module ở CDN A trả ACAO đúng.
2. CDN A redirect sang một URL storage B.
3. Response thực từ B thiếu ACAO, trả sai MIME hoặc bị chặn bởi CORP/COEP.
4. Module vẫn không tải dù nhìn response đầu tiên thấy header CORS hợp lệ.

Không suy rằng “cấu hình CORS ở A” chắc chắn sẽ điều khiển response mà browser nhận từ B.

### CORS và caching

Nếu server API trả `Access-Control-Allow-Origin` khác nhau theo origin request, nên trả:

~~~http
Access-Control-Allow-Origin: https://learn.example.org
Vary: Origin
~~~

Nếu cache không phân biệt theo `Origin`, nó có thể phục vụ response ACAO dành cho một origin khác, làm yêu cầu bị chặn hoặc gây rủi ro khi thiết kế cache/ủy quyền sai.

`Access-Control-Max-Age` trên preflight response điều khiển cache riêng của **kết quả preflight** theo quy tắc/browser limit. Nó **không bằng** HTTP `Cache-Control` của dữ liệu API; hai cơ chế cache phải được xem riêng.

### CDN và domain tài nguyên bên thứ ba

Khi một tài nguyên được tải từ CDN bên ngoài:

- Xác định tài nguyên thực nằm ở URL/origin nào sau redirect.
- Xác định CDN có trả ACAO theo **file type** hoặc đường dẫn riêng không.
- Không cấu hình `Access-Control-Allow-Credentials: true` rộng chỉ để “sửa lỗi font”.
- Phân biệt tệp công khai với API hoặc nội dung riêng tư.
- Với tài nguyên bắt buộc, cân nhắc một **bản sao same-origin hợp pháp**, máy chủ proxy được quản lý hoặc fallback HTML/native theo nhu cầu.

Đừng dùng một “public CORS proxy” không kiểm soát để đưa thông tin riêng tư đi qua dịch vụ ngoài.

## 18. Chẩn đoán bằng DevTools: đừng đoán chỉ từ dòng lỗi đỏ

Khi tài nguyên không tải hoặc JavaScript không đọc được response, mở **Developer Tools → Network**, chọn request và kiểm tra:

1. **Request URL/Initiator/Type:** URL thật, loại image/script/font/fetch, thành phần nào đã yêu cầu.
2. **Status:** 200, 201, 204, 302, 401, 403, 404, 500, hoặc trạng thái browser hiển thị `(blocked:cors)`/lỗi mạng tùy tình huống.
3. **Request Headers:** `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` trong preflight, cookie/authorization khi phù hợp.
4. **Response Headers:** `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Content-Type`, `Vary`, CSP/CORP headers.
5. **Request Method:** có một `OPTIONS` trước `POST`/`PUT` không?
6. **Redirect chain:** sau 301/302/307/308, request cuối đến đâu?
7. **Console error:** browser nói cụ thể bị CORS, MIME, CSP, integrity, CORP, mixed content hay lỗi kết nối?
8. **Application/Storage:** kiểm tra chính sách cookie khi có credentials, không tự công khai token/session của người dùng.
9. **Performance/Timing:** request tải chậm, bị queue, cache hay gặp preflight lặp?
10. **Disable cache/throttle:** thử lại có kiểm soát và không lặp thao tác ghi dữ liệu thật.

### Nhận diện các loại sự cố

| Quan sát | Khả năng cao | Cách điều tra |
| --- | --- | --- |
| Console báo thiếu ACAO trên `fetch()` | Server chưa cho phép origin hoặc response redirect cuối không đúng CORS. | Xem `Origin` và response ACAO. |
| `OPTIONS` trả 403/404, POST không xuất hiện | Preflight thất bại. | Kiểm tra route OPTIONS, allow-methods/headers/origin. |
| `fetch()` nhận HTTP 404 nhưng có thể đọc `response.status` | CORS đã pass; **lỗi URL/tài nguyên**. | Kiểm tra endpoint, response body, server logs. |
| Module script báo MIME type `text/html` | Server trả HTML thay JS. | Xem response body, Content-Type và redirect. |
| Ảnh hiển thị nhưng `getImageData()` ném `SecurityError` | Canvas tainted do nguồn không CORS. | Kiểm tra chế độ ảnh lúc tải và mọi nguồn đã vẽ. |
| CSS áp dụng nhưng `cssRules` bị `SecurityError` | Stylesheet cross-origin không origin-clean. | Xem cách tải stylesheet và CORS nếu thật sự cần đọc CSSOM. |
| Font fallback luôn hiện, console báo CORS | Font cross-origin thiếu ACAO/URL lỗi. | Xem request destination font, ACAO, MIME và file thật. |
| Script bị `script-src` chặn | CSP không cho nguồn script. | Xem CSP của document, không đổ cho ACAO. |
| Tài nguyên bị `Cross-Origin-Resource-Policy` chặn | CORP/COEP hoặc no-cors embedding policy. | Xem response CORP và chính sách tài liệu. |
| Request HTTPS nạp HTTP bị chặn | Mixed content. | Dùng HTTPS phù hợp, không sửa bằng CORS. |

### Tình huống: request đã tới server nhưng `fetch()` vẫn reject

Giả sử API trả `200` nhưng **không có ACAO** cho browser origin. DevTools Network có thể cho thấy request và response; JavaScript nhận **lỗi CORS**, không được đọc nội dung.

Điểm quan trọng với thao tác ghi: **một CORS error không chứng minh server chưa xử lý POST**. Không tự động gửi lại thanh toán/đăng ký chỉ vì JS không thấy response; dùng kiểm tra trạng thái nghiệp vụ, mã idempotency hoặc quy trình tránh trùng nếu cần.

### Tình huống: không thấy request chính

Nếu thấy `OPTIONS` nhưng không có POST, lỗi có thể nằm ở preflight. Tuy nhiên, không phải mọi request thiếu POST đều do CORS: script có thể không chạy, CSP chặn connect, điều kiện validation không thỏa hoặc trình duyệt hủy request. Hãy đọc **Console và Network** theo chuỗi đầy đủ.

### Tình huống: header đúng nhưng script vẫn không được đọc

Hãy kiểm tra có yêu cầu **credentials mode include** không; trong trường hợp đó ACAO phải là origin cụ thể và server phải trả ACAC true. Nếu ACAO đã đúng mà `fetch()` vẫn reject, có thể do lỗi mạng, redirect, CSP, giấy chứng nhận TLS, response không có quyền truy cập, hoặc lý do khác. Đừng giả định **thấy ACAO là đủ để tất cả API hoạt động**.

## 19. Sơ đồ quyết định: có cần `crossorigin` không?

~~~text
Trang cần một tài nguyên
       |
       v
Có phải JavaScript cần đọc response/pixel/stylesheet
hoặc loại tài nguyên bắt buộc dùng CORS?
       |
   +---+----+
   |        |
  Không     Có
   |        |
   v        v
Tải theo    Loại nào?
quy tắc      |
nhúng        +--> fetch/API:
thông thường |    server phải cho phép CORS
   |         |
   |         +--> module/Font:
   |         |    CORS bắt buộc theo loại
   |         |
   |         +--> img/media để đọc canvas:
   |         |    crossorigin + server ACAO
   |         |
   |         +--> classic script/CSSOM:
   |              crossorigin nếu thật sự cần
   |
   +-------------------------+
                             |
                             v
               Có credentials cross-origin?
                     /            \
                   Không          Có
                    |             |
                    v             v
               anonymous       use-credentials /
               ACAO * hoặc     credentials include
               origin cụ thể   ACAO origin cụ thể
                               ACAC true
                    \             /
                     \           /
                      v         v
              Kiểm tra response, CSP/MIME,
              redirect, cache, fallback
~~~

Đây là **sơ đồ chọn chính sách**, không phải thuật toán browser thực thi. Trong thực tế, loại request và tính chất API quyết định mode/credentials mặc định; ví dụ **module script và font** có yêu cầu CORS dù bạn không viết `crossorigin` trên thẻ nào.

### Quy tắc gọn

**Chỉ có HTML client thì bạn không thể tự cấp ACAO cho một API khác origin.** Khi cần CORS và bạn không quản lý server/CDN trả tài nguyên, hãy xin cấu hình từ chủ server, sử dụng API đã được phép, hoặc thiết kế một đường same-origin/fallback hợp pháp. Không tìm cách bypass SOP bằng `no-cors` hay cách đọc DOM iframe ngoài origin.

## 20. Các loại tài nguyên không thể quy về một công tắc CORS chung

Để tránh học sai theo một câu “cross-origin thì thêm crossorigin”, hãy so sánh từng trường hợp:

| Tài nguyên/ngữ cảnh | Có thể dùng mặc định cross-origin? | Khi nào cần CORS để dùng đúng? | Điều cần kiểm tra thêm |
| --- | --- | --- | --- |
| Ảnh hiển thị qua `img` | Thường **có** ở chế độ không CORS. | Khi đọc pixel, canvas, hoặc API yêu cầu nguồn origin-clean. | `alt`, kích thước, URL, CSP `img-src`, CORP. |
| Video/audio phát bằng media element | Thường **có** khi server/bộ mã hỗ trợ. | Khi sử dụng media làm nguồn đọc/ghi dữ liệu mà origin-clean là điều kiện. | Codecs, MIME, range requests, subtitles, media-src, fallback. |
| Classic script | Có thể **chạy** không cần ACAO ở chế độ no-cors. | Khi dùng CORS-enabled script, cần báo lỗi chi tiết hoặc SRI cross-origin. | CSP `script-src`, MIME, integrity, `defer`/`async`. |
| Module script | Cross-origin cần **CORS**. | Luôn kiểm tra CORS khi module graph vượt origin. | MIME JavaScript, import graph, script-src, credentials. |
| Stylesheet | Thường áp dụng được cross-origin. | Khi muốn script truy cập CSSOM/rules, hoặc chế độ CORS được yêu cầu. | CSP `style-src`, MIME, `@import`, font/ảnh phụ. |
| Font qua `@font-face` | Cross-origin phải qua CORS. | Theo cơ chế tải font; không có `crossorigin` viết trong CSS. | ACAO, font format, URL tương đối, font fallback. |
| `fetch()` lấy JSON | Mặc định chế độ cors khi cross-origin. | Cần server CORS cho script đọc response. | Status, JSON/MIME, authorization, content-type, cache. |
| Preload font | Cần mode/credentials khớp với font fetch. | Thường đặt `crossorigin` trên `link rel="preload" as="font"`. | `type`, URL match, có thật sự dùng font không. |
| `modulepreload` | Dùng chế độ tải module/CORS. | CORS cho module/import cross-origin. | Credential mode, URL, hiệu năng thực. |
| Trang trong `iframe` | Có thể nhúng nếu chính sách cho phép. | Không có thuộc tính crossorigin để mở quyền DOM cross-origin. | SOP, CSP `frame-ancestors`/`frame-src`, sandbox, X-Frame-Options. |
| Liên kết `<a>` | Điều hướng cross-origin thường được phép. | Không dùng CORS chỉ để mở trang khác. | `rel="noopener"` khi mở tab mới, Referrer Policy, an toàn URL. |
| Form native submit | Có thể điều hướng/gửi theo quy tắc HTML. | Không tự thành fetch API; có quy tắc riêng. | `action`, `method`, CSP form-action, CSRF, server validation. |

**Quan sát:** HTML là lớp khai báo **mục đích sử dụng tài nguyên**, còn browser căn cứ loại resource, HTTP headers và nhiều chính sách để quyết định cách nạp. Không có một giá trị `crossorigin` duy nhất áp dụng hợp lý cho mọi phần tử.

## 21. Trang mẫu: giữ nội dung chính khi CSS, script, API hoặc ảnh không tải

Giả sử trang học tập tại `https://learn.example.org` dùng một stylesheet cùng origin, một ảnh ngoài origin và module cùng origin để tải thêm **danh sách bài nổi bật** từ API cross-origin (nếu server cho phép).

### HTML nền tảng

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thư viện bài học HTML</title>
    <link rel="stylesheet" href="/css/site.css">
    <script type="module" src="/js/enhance.js"></script>
  </head>
  <body>
    <main>
      <h1>Thư viện bài học HTML</h1>
      <p>Chọn nội dung để bắt đầu học.</p>

      <figure>
        <img src="https://images.example.org/html-path.png"
             alt="Lộ trình: HTML cơ bản, bảng, biểu mẫu và khả năng tiếp cận"
             width="640"
             height="360">
        <figcaption>Lộ trình kiến thức nền tảng.</figcaption>
      </figure>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm bài học</h2>
        <form action="/tim-bai" method="get">
          <label for="query">Từ khóa</label>
          <input id="query" name="q" type="search" required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>

      <section aria-labelledby="lessons-title">
        <h2 id="lessons-title">Bài học có sẵn</h2>
        <ul>
          <li><a href="/html/co-ban">HTML cơ bản</a></li>
          <li><a href="/html/bang">Bảng dữ liệu</a></li>
          <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
        </ul>
      </section>

      <section aria-labelledby="featured-title">
        <h2 id="featured-title">Bài nổi bật từ API</h2>
        <button id="load-featured" type="button">
          Tải thêm bài nổi bật
        </button>
        <p id="featured-status" role="status"></p>
        <ul id="featured-list" hidden></ul>
      </section>
    </main>
  </body>
</html>
~~~

Trong tài liệu này:

- **Nội dung chính, h1/h2, danh sách và liên kết** đã có trong HTML nguồn.
- **Form GET** có `action`/`name`/`label`/`submit` đúng, có thể gửi khi JS không tải.
- **Ảnh ngoài origin** chỉ nhằm hiển thị; không cần `crossorigin` nếu không đọc pixel. Có `alt` và một danh sách lộ trình văn bản ở bên dưới để truyền kiến thức khi ảnh lỗi.
- CSS không giữ thông tin bắt buộc duy nhất. Nếu CSS thất bại, browser vẫn render HTML có cấu trúc.
- Module script cùng origin chỉ nâng cao phần “bài nổi bật”; nếu module không tải, các bài học đã có vẫn dùng được.
- `role="status"` có sẵn để công bố kết quả fetch; không cần đưa focus tới thông báo.

### JavaScript trong `/js/enhance.js`

~~~javascript
const loadButton = document.querySelector("#load-featured");
const status = document.querySelector("#featured-status");
const list = document.querySelector("#featured-list");

if (loadButton && status && list) {
  let busy = false;

  loadButton.addEventListener("click", async () => {
    if (busy) return;
    busy = true;
    loadButton.disabled = true;
    status.textContent = "Đang tải danh sách bài nổi bật…";

    try {
      const response = await fetch(
        "https://api.example.org/featured-lessons",
        {
          mode: "cors",
          credentials: "omit"
        }
      );

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const data = await response.json();
      if (!Array.isArray(data.lessons)) {
        throw new Error("Dữ liệu bài học không hợp lệ.");
      }

      const fragment = document.createDocumentFragment();
      let validCount = 0;

      for (const item of data.lessons) {
        if (
          !item ||
          typeof item.title !== "string" ||
          typeof item.href !== "string"
        ) {
          continue;
        }

        // Ví dụ chỉ cho phép liên kết bài học cùng origin.
        const url = new URL(item.href, location.origin);
        if (url.origin !== location.origin) continue;

        const li = document.createElement("li");
        const a = document.createElement("a");
        a.href = url.href;
        a.textContent = item.title; // Không chèn HTML từ API.
        li.append(a);
        fragment.append(li);
        validCount++;
      }

      list.replaceChildren(fragment);
      list.hidden = validCount === 0;
      status.textContent = validCount === 0
        ? "Không có bài nổi bật mới."
        : "Đã tải " + validCount + " bài nổi bật.";
    } catch (error) {
      console.error("Không tải được API bài nổi bật:", error);
      status.textContent =
        "Chưa tải được bài nổi bật. " +
        "Bạn vẫn có thể chọn các bài học có sẵn ở trên.";
    } finally {
      busy = false;
      loadButton.disabled = false;
    }
  });
}
~~~

### CORS cho API của ví dụ

Nếu API trả nội dung công khai, không cần credentials, response có thể cho phép:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://learn.example.org
Vary: Origin

{"lessons":[{"title":"Nội dung nhúng","href":"/html/nhung"}]}
~~~

Nếu server không gửi ACAO hợp lệ, `fetch()` không công khai dữ liệu cho script; vùng trạng thái có thể hiển thị thông báo lỗi, còn **danh sách HTML nền tảng vẫn hoạt động**.

Lưu ý các địa chỉ `example.org` cùng URL `/js/enhance.js`, `/tim-bai`, `/html/...` đều là **minh họa**; người học cần server và tệp thực khi chạy. Mẫu không tự tạo một API hay route.

### Tại sao không thử đọc API bằng `no-cors`?

Vì trang cần **đọc JSON để tạo danh sách**, `no-cors` có thể đưa về response opaque mà script không đọc body. Thiết kế đúng là **máy chủ API cho phép CORS**, hoặc server same-origin hợp pháp cung cấp dữ liệu tương đương. Chế độ lỗi vẫn phải có nội dung hữu ích.

## 22. Tối ưu tải tài nguyên mà không nhầm với cấp quyền CORS

CORS trả lời câu hỏi **có được chia sẻ response hay không**, không trực tiếp quyết định tài nguyên có **tải nhanh** không. Các công cụ tối ưu có nhiệm vụ riêng:

| Công cụ | Mục tiêu chính | Có thay CORS không? |
| --- | --- | --- |
| `loading="lazy"` trên ảnh/iframe | Trì hoãn tải tài nguyên xa viewport. | **Không.** |
| `decoding="async"` trên `img` | Gợi ý cách giải mã ảnh để giảm tác động hiển thị. | **Không.** |
| `fetchpriority="high"` | Gợi ý ưu tiên tải một tài nguyên quan trọng. | **Không.** |
| `rel="preload"` | Khai báo tài nguyên sẽ được sử dụng sớm; cần đúng `as`/CORS mode. | **Không.** |
| `rel="preconnect"` | Gợi ý chuẩn bị kết nối tới origin từ trước. | **Không.** |
| `srcset`/`sizes` | Giúp browser chọn ảnh phù hợp kích thước/mật độ điểm ảnh. | **Không.** |
| `font-display` | Quy định cách hiển thị văn bản trong khi đợi font. | **Không.** |
| `Cache-Control`/HTTP caching | Cho phép tái sử dụng response theo điều kiện cache. | **Không.** |

### Ảnh ưu tiên khác ảnh tải lười

~~~html
<!-- Ảnh chính gần đầu trang: không tự động làm lazy -->
<img src="/images/course-overview.webp"
     width="960"
     height="540"
     fetchpriority="high"
     alt="Tổng quan các phần của trang học HTML">

<!-- Ảnh phía dưới: có thể tải lười -->
<img src="/images/next-lesson.webp"
     width="640"
     height="360"
     loading="lazy"
     alt="Sơ đồ chủ đề tiếp theo">
~~~

Các thuộc tính này giúp browser đưa ra quyết định tải, nhưng nó vẫn áp dụng SOP/CORS/CSP/MIME/other policy như bình thường.

### Preconnect không cho phép đọc response

~~~html
<link rel="preconnect"
      href="https://api.example.org"
      crossorigin>
~~~

`preconnect` có thể chuẩn bị DNS/TCP/TLS theo những điều kiện browser chọn. Nó **không gửi `Access-Control-Allow-Origin`**, không xác thực người dùng và không bảo đảm `fetch()` sau đó được phép đọc dữ liệu. Khi dùng `crossorigin` với preconnect, ý nghĩa liên quan tới đặc điểm kết nối/credentials được yêu cầu; không thể đồng nhất hoàn toàn với chính sách của một response API.

### Không bỏ qua text fallback chỉ vì có preload

Dù tài nguyên đã preload, người dùng vẫn có thể gặp lỗi mạng, ngắt kết nối, MIME không hợp lệ hoặc chính sách bảo mật chặn nó. Với tài liệu học tập, **nội dung chính luôn cần biểu diễn bằng HTML có ngữ nghĩa**.

## 23. Checklist kiểm thử theo loại tài nguyên

### Ảnh và canvas

1. Ảnh có tải được từ URL thực và có `alt` đúng ngữ cảnh không?
2. Nếu chỉ hiển thị, có cần `crossorigin` thật không?
3. Nếu dùng canvas: source có CORS request và ACAO phù hợp không?
4. Canvas có được vẽ thêm bất kỳ ảnh/video **không origin-clean** nào khác không?
5. Khi ảnh lỗi, trang có văn bản mô tả/đường thay thế không?
6. Có khai báo kích thước hoặc khung tỷ lệ để giảm layout shift không?

### Video/audio/captions

1. Phần tử có `controls` native hoặc điều khiển tùy chỉnh sử dụng được bằng bàn phím không?
2. `source` có `type`/codecs phù hợp với browser không?
3. Nếu media source được đọc qua canvas/Web Audio/API khác, có yêu cầu CORS tương ứng không?
4. Phụ đề WebVTT cross-origin có được tải theo quy tắc track/CORS liên quan không?
5. Media streaming có chuyển origin qua manifest/segment/redirect không?
6. Có bản chép lời hoặc nội dung HTML tương đương khi media lỗi không?

### Script

1. Script là **classic** hay **module**?
2. Với module cross-origin, response của từng module import có ACAO không?
3. Response có đúng `Content-Type` JavaScript không hay thực ra là HTML trang lỗi?
4. `script-src` của CSP có cho phép tài nguyên đó không?
5. Nếu dùng `integrity`, hash có khớp phiên bản tệp thực không?
6. Nếu script là tăng cường, khi script thất bại **nội dung và form gốc** còn hoạt động không?

### Stylesheet và font

1. CSS có đang được áp dụng không? Kiểm tra Computed, không chỉ lệnh đọc `cssRules`.
2. Nếu mã cần đọc CSSOM remote, stylesheet có được tải theo CORS không?
3. Font `@font-face` cross-origin có ACAO riêng đúng không?
4. URL font có trả tệp WOFF2 thật với MIME hợp lý không?
5. Nếu dùng preload font, request preload có `as="font"`, `type`, `crossorigin` và URL khớp font CSS không?
6. CSS/font lỗi có khiến nội dung mất nghĩa hoặc nút icon-only biến mất không?

### API và credentials

1. Xác nhận **origin tài liệu** và **origin API**, không nhầm site với origin.
2. Trong Network, có `Origin` request và ACAO response đúng không?
3. Có `OPTIONS` preflight? Nếu có, method và custom headers được server cho phép chưa?
4. Request có `credentials:"include"` không? Nếu có, ACAO explicit và ACAC true chưa?
5. Cookie có hợp lệ theo SameSite/Secure/Domain/path/chính sách browser không?
6. Response HTTP lỗi nhưng **CORS pass** có được ứng dụng xử lý bằng `response.ok` không?
7. Khi CORS fail, ứng dụng có tránh tự tuyên bố server chưa nhận request ghi dữ liệu không?
8. Server có validation, authorization và CSRF/idempotency khi phù hợp không?

### Mạng chậm, tài nguyên lỗi và khả năng tiếp cận

1. Thử chặn tải CSS: heading, list, form, link còn dùng được không?
2. Thử chặn JavaScript: có trang HTML nền tảng hoặc form submit native không?
3. Thử chặn ảnh: `alt`/caption có truyền đủ ý nghĩa không?
4. Thử chặn font: fallback font có đọc rõ, không mất icon chứa nghĩa không?
5. Thử chặn API: có thông báo bằng chữ và nội dung khác để học tiếp không?
6. Thử chỉ dùng bàn phím và screen reader: khi tài nguyên thất bại, thông báo có đúng role/focus, không phát giả “thành công” không?
7. Tắt cache, throttle mạng, mô phỏng redirect có kiểm soát; xem request nào thật sự lỗi.

## 24. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| “Khác subdomain nhưng cùng công ty nên same-origin.” | Origin xét scheme, host, port. | So `new URL(url).origin` với `location.origin`. |
| “Thêm `crossorigin` là vượt CORS.” | Thêm attribute thường **bật kiểm tra CORS** cho request. | Cần ACAO do server tài nguyên trả. |
| “`crossorigin=""` là tắt CORS.” | Thuộc tính rỗng thường là anonymous. | Phân biệt **vắng mặt** với **có mặt, rỗng**. |
| “`use-credentials` luôn gửi được cookie.” | Cookie còn có SameSite, Secure, browser policy. | Kiểm tra request credentials và cookie policy riêng. |
| “ACAO `*` với ACAC true cho mọi cookie.” | Wildcard không hợp lệ cho credentialed CORS response. | Dùng origin cụ thể được whitelist và ACAC true. |
| “Đặt ACAO trong request header là bật CORS.” | ACAO là **response header do server trả**. | Sửa server/CDN/proxy được quản lý. |
| “`no-cors` cho fetch đọc JSON bị chặn.” | Cross-origin opaque response không đọc body. | API CORS hợp lệ hoặc đường same-origin. |
| “CORS error nghĩa request chưa tới server.” | Request đơn giản có thể đã được xử lý. | Xem Network/server log, tránh retry ghi dữ liệu mù. |
| “Preflight là phản hồi chính.” | OPTIONS kiểm tra quyền trước, actual request vẫn phải CORS pass. | Cấu hình cả OPTIONS và response của method thật. |
| “Tất cả POST đều cần preflight.” | Một số POST safelisted không preflight. | Kiểm tra method, header và Content-Type. |
| “Preflight thành công nghĩa API cho phép bất kỳ người dùng.” | CORS không xác thực/ủy quyền. | Server phải kiểm tra auth và dữ liệu. |
| “Ảnh hiện được thì canvas đọc pixel được.” | Ảnh no-cors cross-origin có thể taint canvas. | CORS-enabled image + ACAO + kiểm tra mọi nguồn canvas. |
| “Chỉ thêm crossorigin trên ảnh là sửa được canvas.” | Server ảnh có thể chưa trả ACAO. | Thống nhất cả client mode và server header. |
| “Font không cần CORS vì CSS đã tải.” | Font fetch có yêu cầu CORS riêng. | Trả ACAO phù hợp trên response font. |
| “Classic và module script đều tải giống nhau.” | Module graph dùng CORS, MIME nghiêm ngặt. | Kiểm tra loại script/import và headers. |
| “CSS hiển thị thì chắc đọc được `cssRules`.” | Cross-origin CSS có thể không origin-clean. | Chỉ yêu cầu CORS nếu cần CSSOM, xử lý SecurityError. |
| “`integrity` hợp lệ thì bỏ qua CORS.” | SRI và CORS là hai cơ chế độc lập. | Hash thật + CORS khi cần, kiểm tra response. |
| “CSP chặn script thì thêm ACAO.” | CSP thuộc policy của tài liệu. | Sửa chính sách script-src phù hợp. |
| “Response `text/html` chạy được như module.” | Module có strict MIME check. | Server phải trả JavaScript đúng MIME. |
| “Preload font không cần `crossorigin` nếu same-origin.” | Mode/credentials của preload có thể không khớp font fetch. | Preload font với `crossorigin` theo hướng dẫn. |
| “Preload mọi URL sẽ làm trang nhanh.” | Tài nguyên không cần có thể cạnh tranh băng thông. | Chỉ preload tài nguyên thiết yếu, đo thực tế. |
| “`referrerpolicy` là cách bỏ `Origin` CORS.” | Referer và Origin là hai header khác nhau. | Thiết kế Referrer Policy riêng. |
| “CORS đã cho phép thì iframe đọc DOM được.” | SOP với browsing context vẫn có quy tắc riêng. | Dùng `postMessage` được kiểm tra hoặc thiết kế same-origin. |
| “Cache luôn an toàn khi phản chiếu ACAO theo Origin.” | Thiếu `Vary: Origin` có thể phục vụ ACAO sai. | Whitelist và cấu hình cache đúng. |
| “Có CORS thì không cần chống CSRF.” | CORS không chặn mọi request side effect. | Server áp dụng CSRF/auth theo mô hình. |
| “Không tải được ảnh/video thì người học chịu.” | Nội dung có thể bị mất hoàn toàn. | Có `alt`, captions, transcript và HTML fallback. |

## 25. Bài tập thực hành

Trước khi xem lời giải, hãy **dự đoán request mode, response cần có và hành vi khi lỗi**. Với các tình huống liên quan đến server, chỉ coi các endpoint ở `example.org` là giả định học tập; chúng không cung cấp dịch vụ thật.

### Bài 1 — Origin nào giống nhau?

Trang học đang chạy tại:

~~~text
https://learn.example.org/course/html
~~~

Hãy đánh dấu **same-origin** hoặc **cross-origin** với từng URL:

1. `https://learn.example.org/assets/logo.svg`
2. `https://learn.example.org:443/assets/logo.svg`
3. `http://learn.example.org/assets/logo.svg`
4. `https://api.example.org/lessons`
5. `https://learn.example.org:8443/api`
6. `https://learn.example.org/course/css?x=1`

Vì sao số 4 có thể **same-site** nhưng vẫn **cross-origin**? JavaScript có được đọc response số 4 chỉ vì cùng tổ chức quản lý không?

### Bài 2 — Vắng thuộc tính khác với giá trị rỗng

So sánh:

~~~html
<img id="a"
     src="https://images.example.org/a.png"
     alt="Ảnh A">

<img id="b"
     src="https://images.example.org/b.png"
     crossorigin
     alt="Ảnh B">

<img id="c"
     src="https://images.example.org/c.png"
     crossorigin="anonymous"
     alt="Ảnh C">

<img id="d"
     src="https://images.example.org/d.png"
     crossorigin="use-credentials"
     alt="Ảnh D">
~~~

Trả lời:

1. Ảnh nào có thể tải bằng `no-cors` để hiển thị mà không yêu cầu ACAO?
2. Ảnh nào yêu cầu response CORS hợp lệ nếu origin khác?
3. Trường hợp nào không gửi credentials cross-origin? Trường hợp nào dùng credentials mode include?
4. Nếu server chỉ trả `Access-Control-Allow-Origin: *`, ảnh nào có thể đáp ứng CORS khi không có ràng buộc khác?
5. Vì sao thêm `crossorigin=""` vào một ảnh đang hiển thị có thể làm nó ngừng tải?

### Bài 3 — Chọn response ACAO/ACAC

Giả sử trang tại `https://learn.example.org` yêu cầu API tại `https://api.example.org`.

Xem các response:

~~~http
# Response A
Access-Control-Allow-Origin: *
~~~

~~~http
# Response B
Access-Control-Allow-Origin: https://learn.example.org
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

~~~http
# Response C
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Hãy giải thích response nào phù hợp với:

1. `fetch(url)` để đọc API công khai, không gửi credentials cross-origin.
2. `fetch(url, { credentials: "include" })`, giả sử cookie được browser cho gửi.
3. Tại sao C không hợp lệ cho credentialed CORS.
4. Vì sao B vẫn **không chứng minh** người dùng được phép xem nội dung riêng tư.

### Bài 4 — Dự đoán preflight

Đoạn mã:

~~~javascript
const result = await fetch(
  "https://api.example.org/lessons/18",
  {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "X-Request-Source": "course-site"
    },
    body: JSON.stringify({ title: "Bài HTML mới" })
  }
);
~~~

Hãy:

1. Giải thích vì sao browser thường gửi `OPTIONS`.
2. Viết các header chính của preflight.
3. Nêu những response header cần có để server cho phép origin, method và request headers.
4. Nếu `OPTIONS` trả 404, browser có gửi PATCH chính không?
5. Nếu PATCH chính trả 200 nhưng thiếu ACAO, JavaScript có đọc được JSON không?
6. Nêu vì sao **không nên tự retry** PATCH chỉ vì lỗi CORS ở response chính.

### Bài 5 — `no-cors` có đọc được JSON không?

Một người đề xuất sửa lỗi fetch bằng:

~~~javascript
const response = await fetch(
  "https://api.example.org/data",
  { mode: "no-cors" }
);

const data = await response.json();
console.log(data);
~~~

Hãy chỉ ra:

1. Response type thường gặp khi cross-origin no-cors.
2. Status/body/header mà JavaScript có đọc được không?
3. Vì sao `no-cors` không phải “bật CORS”?
4. Hai phương án hợp lệ để lấy dữ liệu JSON cross-origin phục vụ trang.

### Bài 6 — Ảnh hiển thị nhưng canvas không đọc được

Cho:

~~~html
<img id="remote-photo"
     src="https://images.example.org/photo.jpg"
     alt="Cảnh học nhóm">
<canvas id="canvas" width="400" height="300"></canvas>
~~~

Mã JS:

~~~javascript
const img = document.querySelector("#remote-photo");
const canvas = document.querySelector("#canvas");
const ctx = canvas.getContext("2d");

img.addEventListener("load", () => {
  ctx.drawImage(img, 0, 0);
  console.log(ctx.getImageData(0, 0, 1, 1));
});
~~~

1. Vì sao ảnh có thể **hiển thị** nhưng `getImageData` báo `SecurityError`?
2. Viết lại HTML/JS với `crossorigin="anonymous"` hoặc `image.crossOrigin` đúng thời điểm.
3. Server ảnh cần trả header gì?
4. Nếu đã vẽ một nguồn không origin-clean khác vào canvas, chỉ sửa ảnh này có đủ không?
5. Cần cung cấp thông tin gì để trang vẫn hữu ích khi ảnh không tải?

### Bài 7 — Classic script khác module script

Giả sử cả hai URL đều thuộc origin khác trang:

~~~html
<script src="https://scripts.example.org/legacy.js"></script>
<script type="module"
        src="https://modules.example.org/app.js"></script>
~~~

Trả lời:

1. Script nào có thể chạy trong trường hợp không có ACAO (nếu CSP/MIME cho phép)?
2. Script nào cần CORS cho graph module?
3. Thêm `crossorigin="anonymous"` vào classic script có ý nghĩa gì?
4. Nếu module trả `Content-Type: text/html` dù ACAO đúng, vì sao vẫn lỗi?
5. Trong module có import tới `https://other.example.net/util.js`, origin nào phải cho phép CORS?

### Bài 8 — CSS áp dụng nhưng `cssRules` bị SecurityError

Trang:

~~~html
<link rel="stylesheet"
      href="https://styles.example.org/theme.css">
~~~

JS:

~~~javascript
for (const sheet of document.styleSheets) {
  console.log(sheet.cssRules.length);
}
~~~

1. Vì sao style có thể **được áp dụng** nhưng `cssRules` không được đọc?
2. Nếu thật sự cần đọc stylesheet rules bằng script, thay link thành gì và server cần trả gì?
3. Có nên thêm `crossorigin` cho mọi link stylesheet chỉ để “tránh lỗi” không?
4. Cách kiểm tra stylesheet có tác dụng lên giao diện mà không cần `cssRules` là gì?

### Bài 9 — Font CORS và preload khớp request

Cho:

~~~css
@font-face {
  font-family: "Course";
  src: url("https://fonts.example.org/course.woff2") format("woff2");
  font-display: swap;
}

body { font-family: "Course", system-ui, sans-serif; }
~~~

Người học thấy font fallback mãi, DevTools báo CORS.

1. Tại sao stylesheet có thể tải mà font riêng vẫn bị CORS?
2. Server font công khai cần header gì?
3. Viết `<link rel="preload">` cho font nếu thật sự dùng sớm.
4. Vì sao preload font nên mang `crossorigin` ngay cả khi font ở cùng origin?
5. Khi font không tải, thông tin quan trọng nào **không nên phụ thuộc vào glyph/font icon**?

### Bài 10 — Media, phụ đề và bản chép lời

Một bài học chỉ có:

~~~html
<video autoplay
       src="https://media.example.org/lesson.mp4"></video>
~~~

Hãy cải thiện để:

- Người dùng có nút phát/dừng.
- Có ít nhất hai `source` với `type` phù hợp khi ứng dụng cung cấp định dạng đó.
- Có track phụ đề tiếng Việt ở một URL thực của ứng dụng.
- Có một liên kết bản chép lời HTML bên ngoài video.
- Nêu khi nào cần `crossorigin` trên video, thay vì thêm vào vô điều kiện.
- Giải thích rằng CORS không tự giải quyết codec, MIME hay phụ đề bị lỗi.

### Bài 11 — Phân biệt CORS và chính sách khác

Ghép mỗi sự cố với cơ chế cần điều tra:

1. Console báo `Refused to load the script because it violates script-src`.
2. Module được tải với header ACAO đúng nhưng bị từ chối do MIME `text/html`.
3. Canvas đã vẽ ảnh cross-origin no-cors, không đọc pixel được.
4. Tài nguyên trả `Cross-Origin-Resource-Policy: same-origin` rồi bị chặn khi nhúng.
5. JavaScript nạp một classic script với `integrity` nhưng bytes không khớp digest.
6. Trang HTTPS cố tải URL HTTP không an toàn.
7. Một iframe cross-origin hiển thị nhưng script cha không đọc được `iframe.contentDocument`.

Tại sao thêm ACAO **không phải** lời giải chung cho cả bảy?

### Bài 12 — Tính đúng và an toàn với credentials

Người phát triển viết:

~~~javascript
fetch("https://api.example.org/my-lessons", {
  credentials: "include"
});
~~~

Server phản hồi:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Hãy:

1. Chỉ ra lỗi CORS.
2. Viết response header đúng cho origin `https://learn.example.org`.
3. Nêu hai lý do cookie vẫn có thể không được gửi.
4. Giải thích vì sao CORS pass không đủ để trả danh sách bài người dùng được quyền học.
5. Nêu một nguy cơ CSRF nếu máy chủ xem CORS là hàng rào bảo mật duy nhất.

### Bài 13 — Điều tra redirect và preflight

Một `fetch()` POST JSON từ `learn.example.org` đến `api.example.org`:

- Network có `OPTIONS` thành công.
- Request POST được gửi.
- POST redirect sang `storage.example.net`.
- Response cuối thiếu ACAO, hoặc trả trang HTML lỗi.

Hãy nêu:

1. Vì sao preflight thành công **không chứng minh** JavaScript sẽ đọc được response cuối?
2. Cần xem những request/response nào trong Network?
3. Nếu POST là thao tác đăng ký, tại sao không thể suy “đăng ký chưa xảy ra” từ CORS error?
4. Cách sửa server/CDN hợp lệ là gì?
5. Phương án thông báo cho người dùng nếu client chưa nhận được kết quả đáng tin?

### Bài 14 — Thiết kế trang học chịu lỗi tài nguyên

Thiết kế HTML tối thiểu cho trang khóa học có:

- `<!doctype html>`, `html lang="vi"`, `head` với charset, viewport, title.
- `main`, `h1`, một đoạn giới thiệu và ít nhất hai liên kết bài học **trong HTML nguồn**.
- Ảnh ngoài origin có `alt`, `width`, `height`; không cần `crossorigin` vì chỉ để hiển thị.
- Một form GET tìm bài học có `action`, `name="q"`, `label` và nút submit.
- Module script cùng origin có thể làm tính năng bổ sung; nội dung chính **không phụ thuộc script**.
- Khi API CORS lỗi, hiển thị thông báo bằng chữ và vẫn giữ liên kết HTML hiện có.
- Khi CSS, ảnh, font hoặc JS thất bại, trang vẫn có lối học/tra cứu bằng keyboard.

Giải thích **những lớp** (HTML/CSSOM/render/accessibility/Fetch) chịu trách nhiệm cho từng phần và nêu ít nhất sáu ca kiểm thử.

## 26. Đáp án tự đối chiếu

### Bài 1 — Xác định origin

| URL | Đáp án | Giải thích |
| --- | --- | --- |
| 1 | Same-origin | `https` + `learn.example.org` + 443 mặc định. |
| 2 | Same-origin | Cổng 443 được viết rõ, nhưng vẫn là cổng HTTPS mặc định. |
| 3 | Cross-origin | `http` khác `https`. |
| 4 | Cross-origin | `api.example.org` khác host `learn.example.org`. |
| 5 | Cross-origin | Cổng 8443 khác cổng 443. |
| 6 | Same-origin | Đường dẫn/query không quyết định origin. |

Hai host `learn.example.org` và `api.example.org` có thể nằm cùng một site theo định nghĩa site thích hợp, nhưng không cùng **origin**. Việc cùng chủ sở hữu không tự cấp quyền đọc response; API phải cho phép CORS nếu script từ trang học cần đọc.

### Bài 2 — `crossorigin` vắng mặt hoặc có mặt

| Ảnh | Chính sách yêu cầu thường gặp | Yêu cầu ACAO nếu cross-origin? |
| --- | --- | --- |
| A | Không có `crossorigin`; thường tải ảnh dạng `no-cors`. | Không cần chỉ để **hiển thị ảnh** trong điều kiện nhúng thông thường. |
| B | Thuộc tính hiện diện và rỗng → **anonymous**. | **Có** vì yêu cầu CORS. |
| C | **anonymous**. | **Có** vì yêu cầu CORS. |
| D | **use-credentials**. | **Có**, cần ACAO origin cụ thể + ACAC true. |

B và C có credentials mode `same-origin`, nghĩa là cross-origin request **không gửi credentials**. D dùng `include`; cookie thực sự có gửi hay không còn phụ thuộc chính sách cookie. Server chỉ trả ACAO `*` phù hợp với B/C khi không credentials cross-origin và không có trở ngại khác; không đủ cho D.

Nếu A đang hiển thị bằng no-cors nhưng được đổi thành B, browser chuyển sang **CORS-enabled request**; nếu server không trả ACAO, ảnh có thể **không tải**, thay vì “được quyền hơn”.

### Bài 3 — ACAO và ACAC

1. Với API công khai không credentials cross-origin, **A** hoặc **B** có thể cho phép đọc response khi request/phản hồi phù hợp.
2. Với `credentials:"include"`, **B** là dạng phù hợp cho `https://learn.example.org`; API còn phải xác thực/ủy quyền dữ liệu.
3. **C** không cho phép browser công khai response của credentialed CORS request: wildcard ACAO không dùng được với credentials mode include, dù ACAC true.
4. **B** chỉ cho biết origin trang học được phép nhận response từ góc độ CORS. Người dùng vẫn phải xác thực, được cấp quyền đối với bài học, và server phải tránh lộ dữ liệu qua API.

Khi server trả ACAO theo một danh sách origin cho phép, `Vary: Origin` giúp cache phân biệt response theo `Origin`.

### Bài 4 — Preflight PATCH JSON

Yêu cầu cần preflight vì method `PATCH` không safelisted; đồng thời request có `Content-Type: application/json` và `X-Request-Source` không safelisted.

Preflight khái quát:

~~~http
OPTIONS /lessons/18 HTTP/1.1
Host: api.example.org
Origin: https://learn.example.org
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-request-source
~~~

Server có thể cho phép:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://learn.example.org
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: content-type, x-request-source
Vary: Origin
~~~

Nếu OPTIONS thất bại hoặc không cấp phép, browser thường **không gửi PATCH chính**. Nếu PATCH được gửi rồi trả 200 nhưng response cuối thiếu ACAO, JavaScript **không được đọc response**. PATCH có thể đã thay đổi dữ liệu server, nên **không retry mù**. Để tránh cập nhật trùng hoặc ghi đè, dùng quy trình kiểm tra trạng thái/idempotency/versioning theo nghiệp vụ.

### Bài 5 — Response opaque

Với cross-origin `fetch({mode:"no-cors"})`, response thường có `type:"opaque"`, `status:0`, không cho JavaScript đọc body/header. `response.json()` **không lấy được JSON thật**. Đổi request mode không thay chính sách chia sẻ của server.

Hai hướng đúng:

1. **API server/CDN cho phép CORS** bằng ACAO phù hợp, client gọi `fetch()` ở `mode:"cors"` rồi đọc JSON sau khi pass.
2. **Máy chủ same-origin được quản lý** nhận/truy xuất dữ liệu từ nguồn bên ngoài theo hợp đồng hợp pháp rồi trả về trong origin của ứng dụng; backend vẫn phải xác thực, giới hạn dữ liệu và bảo vệ an toàn.

Không dùng proxy CORS công cộng để xử lý dữ liệu riêng tư và không tìm cách đọc body của opaque response bằng các mẹo client.

### Bài 6 — Ảnh và canvas

Ảnh A có thể được tải no-cors để hiển thị. Khi đưa pixel của ảnh cross-origin không được CORS cho phép lên canvas, canvas bị **taint**, làm `getImageData()` hoặc xuất nội dung canvas bị chặn.

HTML phù hợp nếu cần đọc canvas:

~~~html
<img id="remote-photo"
     src="https://images.example.org/photo.jpg"
     crossorigin="anonymous"
     alt="Một nhóm học viên đang thảo luận bài HTML"
     width="400"
     height="300">

<canvas id="canvas" width="400" height="300">
  Hình nhóm học viên thảo luận về HTML.
</canvas>
~~~

Server ảnh công khai có thể trả:

~~~http
Access-Control-Allow-Origin: *
~~~

Nếu tạo ảnh bằng JavaScript, dùng:

~~~javascript
const image = new Image();
image.crossOrigin = "anonymous";
image.src = "https://images.example.org/photo.jpg";
~~~

Thiết lập `crossOrigin` **trước** `src`. Đừng nghĩ sửa một ảnh là đủ nếu canvas đã bị vẽ bởi một ảnh/video khác không origin-clean; cần tạo canvas sạch và tải các nguồn đúng chính sách. Nếu ảnh không tải, `alt`, caption và mô tả bằng chữ trong HTML vẫn cần truyền đạt ý nghĩa nội dung.

### Bài 7 — Classic script và module

1. **Classic script** không `crossorigin` có thể tải no-cors rồi chạy nếu chính sách khác cho phép, dù server không có ACAO.
2. **Module script** cross-origin dùng CORS cho module graph nên cần ACAO trên response phù hợp.
3. Thêm `crossorigin="anonymous"` vào classic script yêu cầu CORS và có thể giúp việc cung cấp **chi tiết lỗi JavaScript** theo ngữ cảnh, nhưng nếu server thiếu ACAO, script có thể bị chặn.
4. Module yêu cầu response có **MIME JavaScript hợp lệ**; `text/html` có thể là trang lỗi, nên ACAO đúng vẫn không đủ.
5. Nếu `app.js` import `https://other.example.net/util.js`, server ở `other.example.net` cũng phải cho phép CORS đối với yêu cầu module đó. Mỗi URL trong graph có origin/response riêng.

### Bài 8 — Stylesheet và CSSOM

Stylesheet cross-origin không `crossorigin` thường có thể **được áp dụng cho rendering**, nhưng không nhất thiết **origin-clean** để JavaScript đọc `sheet.cssRules`. Vì vậy `SecurityError` không chứng minh stylesheet không hiển thị.

Nếu có nhu cầu hợp lệ đọc CSSOM remote:

~~~html
<link rel="stylesheet"
      href="https://styles.example.org/theme.css"
      crossorigin="anonymous">
~~~

Server stylesheet phải trả ACAO tương thích với origin trang. Nếu không, khi chuyển sang CORS-enabled request, stylesheet có thể không tải được. Không thêm `crossorigin` vào mọi stylesheet theo quán tính; nếu chỉ cần **CSS hiển thị**, hãy giữ chính sách tải phù hợp và ưu tiên kiểm tra tab **Computed/Styles** để biết rule đang tác dụng.

### Bài 9 — Font và preload

Font web qua `@font-face` được lấy với cơ chế **CORS** khi khác origin; việc stylesheet bên ngoài tải được không tự cho phép font. Với font công khai không credentials, server font có thể trả:

~~~http
Access-Control-Allow-Origin: *
Content-Type: font/woff2
~~~

Nếu font được dùng sớm và preload có lợi:

~~~html
<link rel="preload"
      as="font"
      href="https://fonts.example.org/course.woff2"
      type="font/woff2"
      crossorigin>
~~~

`crossorigin` giúp preload dùng request mode/credentials phù hợp với font fetch thực, kể cả khi URL font ở cùng origin. Nếu không khớp, browser có thể tải lại. `font-display: swap` và danh sách fallback bảo đảm chữ vẫn được vẽ khi font web lỗi. Nút và thông tin quan trọng **không được phụ thuộc một glyph icon không có văn bản/accessible name thay thế**.

### Bài 10 — Media với phụ đề và bản chép lời

Một cấu trúc thích hợp:

~~~html
<figure>
  <video controls
         preload="metadata"
         poster="/images/lesson-poster.jpg"
         width="640">
    <source src="/media/lesson.webm" type="video/webm">
    <source src="/media/lesson.mp4" type="video/mp4">
    <track kind="captions"
           src="/captions/lesson-vi.vtt"
           srclang="vi"
           label="Tiếng Việt"
           default>
    <p>
      Trình duyệt không phát được video.
      <a href="/transcripts/lesson.html">Đọc bản chép lời.</a>
    </p>
  </video>
  <figcaption>Giới thiệu về cấu trúc HTML.</figcaption>
</figure>

<p>
  <a href="/transcripts/lesson.html">
    Đọc bản chép lời đầy đủ của video
  </a>
</p>
~~~

Chỉ thêm `crossorigin="anonymous"` vào `video` khi ứng dụng thực sự cần **CORS-enabled media loading**, chẳng hạn dùng frame video trong canvas để đọc pixel, và server media có ACAO phù hợp. Nếu video chỉ cần phát, crossorigin không phải mặc định bắt buộc với mọi URL. CORS cũng không tự sửa sai codec, MIME, thiếu file `.vtt` hoặc chính sách media của browser.

### Bài 11 — Bảy sự cố, bảy hướng điều tra

| Tình huống | Cơ chế chính |
| --- | --- |
| 1 — `script-src` từ chối URL script | **Content Security Policy** của document. |
| 2 — Module trả `text/html` | **Strict MIME type checking**, server trả nhầm loại nội dung. |
| 3 — Canvas không đọc pixel sau ảnh cross-origin no-cors | **Origin-clean/CORS tainting** của canvas. |
| 4 — Server trả `Cross-Origin-Resource-Policy: same-origin` | **CORP/COEP/no-cors embedding policy** tùy ngữ cảnh. |
| 5 — `integrity` không khớp bytes | **Subresource Integrity**. |
| 6 — HTTPS tải tài nguyên HTTP không an toàn | **Mixed content**. |
| 7 — Cha không đọc được DOM iframe khác origin | **Same-origin policy giữa browsing contexts**. |

ACAO chỉ thuộc **CORS**, không ghi đè CSP, không sửa MIME sai, không làm hash SRI đúng, không biến HTTP thành HTTPS và không xóa quyền riêng biệt của SOP đối với iframe.

### Bài 12 — Credentials và quyền truy cập

Response gốc:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

không hợp lệ cho credentialed CORS response vì wildcard ACAO. Dạng phù hợp cho một origin đã được whitelist:

~~~http
Access-Control-Allow-Origin: https://learn.example.org
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Cookie vẫn có thể không gửi vì `SameSite`, `Secure`, domain/path, chính sách third-party cookie hoặc người dùng chưa có cookie. Dù cookie được gửi và CORS pass, server vẫn phải **xác thực phiên** và **kiểm tra từng bài học có thuộc quyền người đó** trước khi trả dữ liệu.

Một POST đơn giản có thể đến server mà không qua preflight; nếu server dùng cookie để xác thực mà không có bảo vệ CSRF thích hợp, trang khác có thể cố kích hoạt hành động không mong muốn. Không dùng CORS như hàng rào bảo vệ duy nhất cho thao tác ghi.

### Bài 13 — Redirect, preflight và request đã được xử lý

1. Preflight chỉ cấp phép **một request dự kiến**; actual response (và redirect chain theo quy tắc Fetch) vẫn cần vượt qua CORS/các chính sách liên quan.
2. Trong Network, xem OPTIONS đầu tiên, POST thật, từng 3xx, URL cuối, response headers của URL cuối, Content-Type và Console.
3. POST có thể **đã tới server và tạo đăng ký** trước khi client bị chặn đọc response; không thể suy từ lỗi CORS rằng chưa có tác vụ.
4. Cấu hình đúng ACAO/ACAC nếu cần ở các response liên quan; kiểm tra redirect có hợp lệ theo cơ chế Fetch, phản hồi JSON và MIME đúng, cache/`Vary: Origin` đúng. Nếu không cần redirect cho API, trả response API tại endpoint ổn định thường dễ chẩn đoán hơn.
5. Thông điệp người dùng nên là **“Chưa nhận được xác nhận đáng tin cậy. Hãy kiểm tra trạng thái đăng ký trước khi thử lại.”** Khi cần, backend dùng idempotency key hoặc mã theo dõi yêu cầu để tránh thao tác trùng.

### Bài 14 — Khung HTML chịu lỗi

Một lời giải ngắn:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa học HTML nền tảng</title>
    <link rel="stylesheet" href="/css/site.css">
    <script type="module" src="/js/optional.js"></script>
  </head>
  <body>
    <main>
      <h1>Khóa học HTML nền tảng</h1>
      <p>Học cấu trúc trang và cách trình duyệt tải tài nguyên.</p>

      <img src="https://images.example.org/html-path.png"
           width="600" height="320"
           alt="Lộ trình học: HTML, biểu mẫu, DOM và khả năng tiếp cận">

      <h2>Chọn bài học</h2>
      <ul>
        <li><a href="/html/co-ban">HTML cơ bản</a></li>
        <li><a href="/html/dom">DOM và trình duyệt</a></li>
      </ul>

      <h2>Tìm kiếm</h2>
      <form action="/tim-bai" method="get">
        <label for="search-answer">Từ khóa</label>
        <input id="search-answer"
               name="q"
               type="search"
               required>
        <button type="submit">Tìm bài học</button>
      </form>

      <p id="optional-status" role="status"></p>
    </main>
  </body>
</html>
~~~

Module `/js/optional.js` có thể, khi người dùng yêu cầu, gọi API CORS để tải bài nổi bật rồi cập nhật `#optional-status` bằng `textContent`. Nếu API không cho phép CORS, thông báo “Chưa tải được bài nổi bật; bạn vẫn có thể dùng các liên kết sẵn có” thay vì xóa danh sách nền tảng.

Phân lớp:

- **HTML/DOM:** heading, form, link, alt có nghĩa và hoạt động nền tảng.
- **CSSOM/render:** bố cục và kiểu chữ nâng cao; tải lỗi không làm mất nội dung HTML.
- **Accessibility:** heading, tên link, label của input, role button/status; không phụ thuộc ảnh hiển thị.
- **Fetch/CORS:** chỉ tính năng API bổ sung cần response ACAO; ảnh chỉ để hiển thị không cần CORS.
- **Máy chủ:** endpoint GET `/tim-bai` và các link phải trả tài liệu thật để fallback có hiệu lực.

Ít nhất sáu ca kiểm thử:

1. Tắt CSS: nội dung và liên kết vẫn đọc được.
2. Tắt JS: form GET vẫn gửi `q`, danh sách còn nguyên.
3. Chặn ảnh: `alt` mô tả đúng ý.
4. Chặn font: fallback vẫn dễ đọc.
5. Chặn API/ACAO: script hiển thị lỗi không làm mất dữ liệu nền tảng.
6. Tab/Enter: form và liên kết hoạt động bằng bàn phím.
7. Trình đọc màn hình: tên heading, link, input và status rõ.
8. Mạng chậm/redirect: UI không tuyên bố tải thành công khi chưa nhận response.
9. Đảm bảo `Content-Type` của module/script đúng và CSP cho nguồn hợp lệ.

## 27. Nguồn tham khảo kỹ thuật

Các quy tắc CORS, Fetch và tải tài nguyên có chi tiết ngoại lệ theo loại request, chính sách bảo mật và cập nhật browser. Khi xây ứng dụng thật, đối chiếu đặc tả và tài liệu nền tảng:

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): mô hình HTTP CORS, request mode, credentials, response và preflight.
- [WHATWG HTML Standard — CORS settings attributes](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#cors-settings-attributes): cách phần tử HTML diễn giải `crossorigin`.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ACAO/ACAC, preflight và ví dụ HTTP.
- [MDN — HTML crossorigin attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/crossorigin): `anonymous`/`use-credentials` trên các phần tử hỗ trợ.
- [MDN — Using cross-origin images in a canvas](https://developer.mozilla.org/en-US/docs/Web/HTML/How_to/CORS_enabled_image): hình ảnh CORS-enabled và canvas origin-clean.
- [MDN — JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): module loading, import graph và các hạn chế tải module.
- [MDN — CSSStyleSheet.cssRules](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleSheet/cssRules): đọc rules và hạn chế cross-origin.
- [MDN — Preloading content with rel=preload](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): `as`/`type`/`crossorigin`, đặc biệt preload font.
- [MDN — font-face](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face): định nghĩa font, format và fallback.
- [MDN — Request.mode](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode): `cors`, `no-cors` và những loại request.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): gửi credentials và xử lý cookie theo chính sách browser.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): kiểm tra hash và yêu cầu đối với tài nguyên cross-origin.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): giới hạn nguồn của script/style/img/font/connect và các loại tài nguyên khác.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): cơ chế CORP khác với CORS.

Các URL `example.org`, `/js/enhance.js`, `/css/site.css`, `/tim-bai` và đường dẫn API trong ví dụ đều được dùng để **giải thích cơ chế**. Muốn chạy thật, cần tệp/endpoint tồn tại, HTTPS phù hợp và server cấu hình response headers đúng. Không xem bài học này là một mẫu cấu hình security có thể sao chép nguyên xi cho mọi ứng dụng.

## Ghi nhớ

- **Same-origin** xét **scheme + host + port**. Hai subdomain cùng tổ chức vẫn có thể cross-origin; CORS và cookie SameSite giải quyết những câu hỏi khác nhau.
- **CORS không có nghĩa mọi tài nguyên ngoài origin đều bị chặn.** Ảnh/media/classic script/stylesheet có những cách nhúng không yêu cầu JavaScript đọc response; API fetch, module graph, font và canvas origin-clean có yêu cầu khác.
- **`crossorigin` không bỏ qua CORS.** Thuộc tính rỗng/`anonymous` yêu cầu CORS không gửi credentials cross-origin; `use-credentials` yêu cầu credentialed CORS. **Không viết thuộc tính** có thể khác hoàn toàn với viết thuộc tính rỗng.
- **ACAO do server tài nguyên trả**, không phải HTML/JS tự cấp quyền. Với credentials mode include, cần **origin cụ thể + ACAC true**, không dùng wildcard `*`; origin-specific responses nên xét `Vary: Origin`.
- **Preflight `OPTIONS`** xuất hiện khi request CORS không thuộc nhóm safelisted, như PATCH, JSON POST hoặc custom headers. Preflight pass không bảo đảm actual response đọc được; một request không preflight có thể **đã tới server trước khi CORS chặn JavaScript**.
- **`mode:"no-cors"` không cho đọc JSON**: cross-origin opaque response che body/header/status. Một canvas đã bị nguồn cross-origin không origin-clean làm taint cũng không cho đọc pixel.
- **Classic script khác module, stylesheet khác font, preload khác request cuối.** Module và font cross-origin cần CORS; preload font cần `crossorigin` để mode/credentials khớp; CSP, CORP/COEP, SRI, MIME và mixed content là những cơ chế riêng.
- **CORS không thay thế authentication, authorization hoặc CSRF protection.** Cookie có thể bị SameSite/third-party policy chặn dù ACAO đúng; nếu response một request ghi dữ liệu không đọc được, không tự khẳng định tác vụ chưa xảy ra.
- **Kiểm tra Network/Console theo chuỗi thực**: Origin, ACAO, credentials, OPTIONS, redirects, Content-Type, CSP/CORP, cache và response cuối. Đừng sửa lỗi tải bằng mẹo thay thuộc tính vô căn cứ.
- **Thiết kế bền vững:** đặt heading, danh sách liên kết, form native, `alt`, captions/transcript và nội dung chính trong HTML nguồn; chỉ dùng script/CORS cho tính năng cần thiết; thông báo lỗi bằng chữ và giữ đường thao tác khi CSS, JS, ảnh, font hoặc API không tải.
