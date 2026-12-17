# Modulepreload, preconnect và các gợi ý tải phù hợp

Một trang HTML có thể viết đúng ngữ nghĩa nhưng vẫn phản hồi chậm nếu trình duyệt chỉ phát hiện tài nguyên quan trọng khi đã phân tích sâu vào tài liệu hoặc sau khi JavaScript chạy. Ví dụ: một module JavaScript quan trọng được phát hiện khi parser đọc tới `<script type="module">`; một module phụ thuộc chỉ được phát hiện khi trình duyệt xử lý các lệnh `import`; ảnh đầu trang nằm trong CSS; còn font hoặc hình ảnh đến từ một máy chủ khác, khiến trình duyệt phải bắt đầu quá trình kết nối mới.

HTML có những **gợi ý tải tài nguyên (resource hints)** giúp trình duyệt chuẩn bị công việc sớm hơn:

- `<link rel="modulepreload">` báo trước một **module JavaScript** cần tải, có thể xử lý trước và đưa vào cơ chế quản lý module của trình duyệt.
- `<link rel="preconnect">` báo trước một **origin** sẽ cần kết nối, để trình duyệt có thể chuẩn bị DNS, transport và bảo mật kết nối.
- `<link rel="dns-prefetch">` gợi ý phân giải tên miền trước, nhẹ hơn preconnect.
- `<link rel="preload">` báo trước một **tài nguyên cụ thể** như ảnh, font hoặc CSS có khả năng được dùng sớm.
- `<link rel="prefetch">` gợi ý lấy trước tài nguyên có thể cần **trong một lần điều hướng về sau**.

Điểm quan trọng nhất: **gợi ý tải không phải mệnh lệnh buộc trình duyệt phải tăng tốc**. Trình duyệt vẫn cân nhắc mức ưu tiên, kết nối, bộ nhớ đệm, chính sách dữ liệu, quyền truy cập, mức độ quan trọng thực tế và tài nguyên đang tranh băng thông. Đặt mọi loại hint vào `<head>` một cách máy móc có thể làm trang **chậm hơn**, tải thừa hoặc tạo yêu cầu lặp.

Bài này thuộc chương **Tải tài nguyên** của module **WEB_HTML**. Module hướng đến việc xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc xảy ra lỗi. Vì vậy, các ví dụ không chỉ tối ưu mạng mà còn giữ **nội dung nền tảng có ích nếu hint bị bỏ qua, module lỗi, font không tải hoặc tài nguyên ngoài không sẵn sàng**.

Sau bài học, bạn có thể:

1. Phân biệt **phân giải DNS**, **mở kết nối**, **tải tài nguyên**, **xử lý module** và **thực thi script**.
2. Dùng đúng `modulepreload` cho module JavaScript thay vì nhầm nó với `preload as="script"`.
3. Dùng `preconnect` cho một số origin quan trọng, hiểu lúc nào nên chỉ dùng `dns-prefetch`.
4. So sánh `preload`, `prefetch`, `fetchpriority` và các cơ chế trì hoãn tải như `loading="lazy"`.
5. Hiểu mối liên hệ giữa `crossorigin`, CORS, kiểu request và khả năng tái sử dụng tài nguyên đã tải.
6. Ưu tiên nội dung nhìn thấy ban đầu, tránh tải trước quá nhiều tài nguyên không cần thiết.
7. Đo kết quả bằng Network, Performance và điều kiện mạng thử nghiệm thay vì dựa vào cảm giác.
8. Thiết kế HTML ngữ nghĩa, có `alt`, kích thước ảnh, đường điều hướng và fallback khi JavaScript hoặc mạng không hoạt động.

## 1. Tải trang là một chuỗi công việc, không phải một yêu cầu duy nhất

Trình duyệt nhận tài liệu HTML qua mạng rồi phân tích, tạo DOM, tìm các tài nguyên được khai báo và tiếp tục tải những gì cần thiết. Tài nguyên có thể được phát hiện từ nhiều nơi:

- `<link rel="stylesheet">` trong phần `head`.
- `<img src="...">` nằm trong nội dung trang.
- `<script src="...">` hoặc `<script type="module">`.
- `url(...)` bên trong CSS.
- `import` trong module JavaScript hoặc `import()` gọi khi người dùng thao tác.
- Request do JavaScript tạo bằng `fetch()`.
- Font từ khai báo `@font-face` trong CSS.

Một sơ đồ khái quát:

```text
Yêu cầu tải trang
       |
       v
Nhận HTML ban đầu -> phân tích, tạo DOM
       |
       +--> Thấy link stylesheet -> tìm và tải CSS
       |                              |
       |                              +--> Phát hiện font/ảnh nền
       |
       +--> Thấy script module -> tải entry module
       |                           |
       |                           +--> Phát hiện các module phụ thuộc
       |
       +--> Thấy img -> yêu cầu ảnh phù hợp
       |
       +--> Script chạy -> có thể fetch dữ liệu hoặc import module động
       |
       v
Tạo bố cục, vẽ nội dung, tiếp tục cập nhật khi tài nguyên đến
```

Nếu một tài nguyên quan trọng chỉ được phát hiện ở giai đoạn muộn, trình duyệt có thể phải **chờ thêm một chuỗi phụ thuộc** trước khi tải nó.

### 1.1. Những bước mạng thường gặp

Với tài nguyên trên một origin khác, trình duyệt có thể phải:

1. **Phân giải DNS** để tìm địa chỉ máy chủ.
2. **Thiết lập kết nối mạng** theo giao thức phù hợp, chẳng hạn TCP/TLS hoặc QUIC/TLS cho những giao thức HTTP tương ứng.
3. **Gửi yêu cầu HTTP** tới tài nguyên.
4. **Nhận phản hồi**, kiểm tra chính sách bảo mật, có thể giải nén và đưa vào cache.
5. **Xử lý tài nguyên**: parse CSS, decode ảnh, parse/compile module hoặc sử dụng font.

Không phải yêu cầu nào cũng thực hiện đủ các bước từ đầu. Kết nối đã mở có thể được tái sử dụng; DNS hoặc nội dung có thể nằm trong bộ nhớ đệm; trình duyệt có thể áp chính sách giới hạn khác nhau.

### 1.2. Gợi ý nào can thiệp ở bước nào?

| Gợi ý/cơ chế | Bước chính được tác động | Có tự sử dụng tài nguyên trên trang không? |
| --- | --- | --- |
| `dns-prefetch` | DNS cho một hostname | Không. |
| `preconnect` | Chuẩn bị kết nối đến một origin | Không tải file cụ thể. |
| `preload` | Bắt đầu tải một tài nguyên cụ thể | Không tự áp CSS/chạy script chỉ vì preload. |
| `modulepreload` | Tải và chuẩn bị một JavaScript module | Không tự thực thi module. |
| `prefetch` | Có thể tải trước tài nguyên cho lần dùng tương lai | Không tự điều hướng hay kích hoạt tài nguyên. |
| `fetchpriority` | Gợi ý thứ tự ưu tiên cho request phù hợp | Không thay thế URL hay tạo nội dung. |
| `loading="lazy"` | Cho phép trì hoãn tải ảnh/iframe trong điều kiện phù hợp | Tài nguyên được dùng khi cần, không phải hint tải sớm. |

**Cách lựa chọn tốt bắt đầu từ nút thắt thực tế**: đang chậm vì phải mở kết nối mới, vì phát hiện file muộn, vì module phụ thuộc, hay vì tải quá nhiều tài nguyên phụ?

## 2. modulepreload là gì và khác script type="module" thế nào?

Cú pháp cơ bản:

```html
<head>
  <link rel="modulepreload" href="/assets/lesson-ui.js">
</head>
```

`modulepreload` cho trình duyệt biết rằng `/assets/lesson-ui.js` là một **JavaScript module** có thể cần sớm. Trình duyệt hỗ trợ có thể tải, parse, compile và đưa module vào **module map** để được tái sử dụng khi một module script hoặc lệnh `import` thực sự cần đến nó.

Trong khi đó:

```html
<script type="module" src="/assets/app.js"></script>
```

là một **module script được dùng để thực thi**: trình duyệt tải và đánh giá module entry theo các quy tắc của module script, đồng thời xử lý những phụ thuộc của nó.

**Khác biệt cốt lõi:**

- `modulepreload` = **chuẩn bị module**.
- `script type="module"` = **sử dụng/thực thi module entry**.
- `import` hoặc `import()` = **khai báo/yêu cầu module phụ thuộc**.

Một `link rel="modulepreload"` đứng riêng **không làm chương trình bên trong module tự chạy**.

### 2.1. Ví dụ có module phụ thuộc

Giả sử ứng dụng có hai file:

```text
/assets/app.js
/assets/lesson-ui.js
```

Nội dung `/assets/app.js`:

```javascript
import { initLessonUI } from "./lesson-ui.js";

initLessonUI();
```

Nội dung `/assets/lesson-ui.js`:

```javascript
export function initLessonUI() {
  const button = document.getElementById("show-help");
  const message = document.getElementById("help-message");

  if (!button || !message) return;

  button.addEventListener("click", () => {
    message.textContent = "Hãy dùng HTML ngữ nghĩa.";
  });

  button.hidden = false;
}
```

HTML tương ứng:

```html
<head>
  <link rel="modulepreload" href="/assets/lesson-ui.js">
  <script type="module" src="/assets/app.js"></script>
</head>
<body>
  <main>
    <h1>Bài học HTML</h1>
    <p>HTML cơ bản vẫn đọc được khi script không chạy.</p>
    <button id="show-help" type="button" hidden>
      Hiện mẹo HTML
    </button>
    <p id="help-message" role="status"></p>
  </main>
</body>
```

Khi trình duyệt hỗ trợ và các URL tồn tại:

1. Parser phát hiện hint cho `lesson-ui.js` trong phần `head`.
2. Trình duyệt có cơ hội tải và chuẩn bị module phụ thuộc này sớm.
3. Module entry `app.js` được tải và phụ thuộc `lesson-ui.js` được giải quyết.
4. Nếu module đã preload **phù hợp URL và thông số request**, trình duyệt có thể sử dụng module đã chuẩn bị thay vì tải lại theo cách không cần thiết.
5. Việc `initLessonUI()` chạy đến từ `app.js`, **không phải do link modulepreload tự gọi hàm**.

Đây là **ví dụ ba tệp được trình bày trong cùng bài học**, không phải cam kết `/assets/app.js` và `/assets/lesson-ui.js` đã tồn tại trên hệ thống của bạn. Muốn chạy thử, phải cung cấp hai file JS ở đúng đường dẫn và phục vụ trang qua máy chủ thích hợp.

### 2.2. Có cần preload entry module hay không?

Bạn có thể viết:

```html
<link rel="modulepreload" href="/assets/app.js">
<script type="module" src="/assets/app.js"></script>
```

Nhưng nếu cả hai dòng nằm gần nhau ngay trong `head`, entry module **vốn đã được trình duyệt phát hiện rất sớm** từ `script type="module"`. Modulepreload cùng URL có thể mang lại **ít lợi ích**, thậm chí làm cấu hình phức tạp không cần thiết.

Hint thường đáng cân nhắc hơn khi:

- Một module phụ thuộc quan trọng chỉ được phát hiện **sau khi tải/parse entry module**.
- Module được sử dụng rất sớm nhưng lời gọi import xuất hiện ở giai đoạn khác.
- Phân tích hiệu năng cho thấy có một **chuỗi chờ tài nguyên** mà việc biết module trước có thể rút ngắn.

Không preload tất cả module chỉ vì ứng dụng có nhiều file.

## 3. modulepreload và preload as="script" không tương đương

Hai khai báo sau nhìn giống nhau nhưng **không phải cùng cơ chế**:

```html
<!-- Dành cho JavaScript module. -->
<link rel="modulepreload" href="/assets/module.js">

<!-- Gợi ý tải resource theo loại script nói chung. -->
<link rel="preload" href="/assets/classic-script.js" as="script">
```

`preload as="script"` yêu cầu tải một tài nguyên thuộc loại script, nhưng **không có mục đích đưa một JavaScript module vào module map theo cơ chế modulepreload**. Khi cần tải module trước, nên chọn `modulepreload`.

| Tiêu chí | `rel="modulepreload"` | `rel="preload" as="script"` |
| --- | --- | --- |
| Đối tượng nhắm tới | JavaScript module | Tài nguyên script theo fetch destination được khai báo |
| Có hiểu ngữ cảnh module? | **Có** | Không thay thế cơ chế modulepreload |
| Có thể chuẩn bị module vào module map? | **Có** | Không phải mục tiêu của preload thông thường |
| Có tự chạy mã? | Không | Không |
| Có cần script/import sau đó để dùng? | Có | Có |
| Dùng thích hợp khi | Module cần sớm, đặc biệt phụ thuộc quan trọng | Tình huống tải script thông thường có lợi ích được đo |

Nếu hai link khác loại cùng trỏ vào một module, trình duyệt có thể không thể tái sử dụng chúng theo cách bạn kỳ vọng. **Không đặt cả hai loại hint cho cùng một file một cách tùy tiện.**

### 3.1. Module graph và các phụ thuộc gián tiếp

Một module có thể import nhiều module khác:

```javascript
// app.js
import "./navigation.js";
import "./lesson-list.js";
import "./metrics.js";
```

Theo đặc tả và cách triển khai, trình duyệt có thể chọn tải trước **một số phụ thuộc** khi xử lý modulepreload, nhưng **không nên giả định mọi trình duyệt đều tải trước toàn bộ cây module ở cùng thời điểm và cùng độ sâu**.

Nếu đo Network thấy một phụ thuộc thiết yếu vẫn bị phát hiện muộn, cân nhắc hint riêng:

```html
<link rel="modulepreload" href="/assets/lesson-list.js">
```

Tuy nhiên, **không tự động preload mọi nhánh của module graph**. Có những module chỉ dành cho trang quản trị, dialog hiếm mở hoặc tính năng chỉ chạy khi người dùng yêu cầu; tải trước chúng có thể tranh băng thông với nội dung đang hiển thị.

### 3.2. import() động và nguy cơ tải thừa

```javascript
const helpButton = document.getElementById("open-advanced-help");

helpButton?.addEventListener("click", async () => {
  const module = await import("/assets/advanced-help.js");
  module.openAdvancedHelp();
});
```

Nếu người dùng hiếm khi mở phần trợ giúp nâng cao, **không nhất thiết nên modulepreload** file đó ngay từ đầu. Hint có thể khiến toàn bộ người dùng tải một module mà nhiều người không sử dụng.

Nếu dữ liệu đo cho biết phần trợ giúp thường được mở ngay sau khi trang xuất hiện và là chức năng trọng yếu, preload mới có thể đáng cân nhắc. **Quyết định dựa trên xác suất sử dụng, kích thước module và kết quả đo.**

## 4. CORS, credentials và điều kiện tái sử dụng module

JavaScript module được tải với các quy tắc CORS tương ứng. Khi module nằm trên **origin khác**, máy chủ tài nguyên phải phản hồi phù hợp để trình duyệt cho phép sử dụng.

Ví dụ:

```html
<link
  rel="modulepreload"
  href="https://static.example.test/js/lesson-ui.js"
  crossorigin="anonymous">
```

Các hostname `example.test` trong bài này chỉ là **minh họa**, không phải địa chỉ được cam kết tồn tại. Muốn dùng thật, phải chọn domain của hệ thống và cấu hình CORS hợp lệ.

### 4.1. crossorigin ảnh hưởng đến gì?

Thuộc tính `crossorigin` liên quan tới **cách xử lý CORS và chế độ gửi thông tin xác thực (credentials)** của request được hỗ trợ.

Với module scripts, cơ chế tải thường yêu cầu CORS khi lấy module khác origin. Ở mức thực hành:

- Mặc định và chế độ `anonymous` thường sử dụng **same-origin credentials mode** cho module: có thể gửi credentials tới cùng origin khi phù hợp, không gửi credentials cross-origin theo chế độ đó.
- `crossorigin="use-credentials"` yêu cầu chế độ có thể bao gồm credentials ở cross-origin, với các ràng buộc CORS/server tương ứng.
- Sự phù hợp giữa **URL, loại tài nguyên và các tùy chọn request** quan trọng để tránh tải trước nhưng không sử dụng được kết quả.

**Không thêm `use-credentials` chỉ vì muốn “tải nhanh hơn”.** Nó là quyết định liên quan đến xác thực, quyền riêng tư và cấu hình máy chủ, không phải nút tăng tốc.

### 4.2. Tải trước không vượt qua CORS

```html
<link rel="modulepreload"
      href="https://static.example.test/js/app.js"
      crossorigin>
```

Nếu máy chủ không cấp quyền CORS phù hợp, module có thể bị trình duyệt chặn. `modulepreload` **không vượt qua chính sách cùng nguồn, CORS, CSP hoặc quyền truy cập**.

Khi thấy lỗi module, mở **Console và Network** để kiểm tra origin, redirect, response headers, trạng thái và loại MIME. Module JavaScript cần được phục vụ bằng **MIME type JavaScript phù hợp**; một trang lỗi HTML trả cho URL `.js` không phải module hợp lệ chỉ vì status có thể là 200.

### 4.3. Nhất quán đường dẫn

Hai đường dẫn nhìn tương tự vẫn có thể là request khác nhau:

```html
<link rel="modulepreload" href="/assets/ui.js?v=1">
<script type="module" src="/assets/ui.js?v=2"></script>
```

Khác query string nghĩa là URL khác. Preload `v=1` không chuẩn bị đúng module `v=2`.

Tương tự, khác scheme, hostname, path hoặc tùy chọn request có thể làm hint không được tái sử dụng như mong muốn. Trong ứng dụng dùng build tool, hãy lấy URL preload từ **manifest phiên bản build hiện tại**, thay vì gõ thủ công tên file đã đổi hash.

## 5. preconnect: chuẩn bị kết nối đến một origin quan trọng

`preconnect` không nhắm tới một file cụ thể. Nó nhắm tới **origin** — tổ hợp scheme, hostname và port — mà trang có khả năng sẽ sử dụng.

```html
<head>
  <link rel="preconnect" href="https://media.example.test">
</head>
```

Mục tiêu là cho trình duyệt có cơ hội thực hiện **DNS và chuẩn bị kết nối transport/bảo mật** trước khi request thực sự đến, giúp giảm một phần độ trễ nếu sau đó trang cần tài nguyên ở origin ấy.

Ví dụ trang có ảnh tải từ một máy chủ media:

```html
<head>
  <link rel="preconnect" href="https://media.example.test">
</head>
<body>
  <img
    src="https://media.example.test/images/html-overview.webp"
    alt="Sơ đồ mô tả thành phần head và body của tài liệu HTML."
    width="800"
    height="450">
</body>
```

Ở ví dụ này, link preconnect có thể giúp chuẩn bị trước **kết nối tới media.example.test**. Nó **không tự tải** `html-overview.webp`. Request ảnh vẫn đến từ `<img>`.

### 5.1. Đặt ở phần head để hint được thấy sớm

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <link rel="preconnect" href="https://media.example.test">
  <title>Tài liệu HTML</title>
</head>
<body>
  <!-- Nội dung trang. -->
</body>
</html>
```

Trình duyệt cần **phát hiện hint trước tài nguyên thực sự** để có cơ hội tiết kiệm thời gian. Nếu preconnect được script thêm **sau khi ảnh đã tải xong**, giá trị gần như không còn.

### 5.2. Vì sao không preconnect tới mọi domain?

Mở kết nối có chi phí:

- DNS và handshake vẫn tiêu thụ công việc mạng, CPU hoặc năng lượng.
- Kết nối không sử dụng có thể chiếm tài nguyên trình duyệt.
- Một trang có quá nhiều origin có thể làm trình duyệt phân tán tài nguyên.
- Một số kết nối có thể hết hạn hoặc không được tái sử dụng khi tài nguyên thực cần.
- Trình duyệt có thể bỏ qua hint vì chính sách mạng/quyền riêng tư hoặc vì đã có kết nối thích hợp.

**Chỉ cân nhắc preconnect cho số ít origin quan trọng, có xác suất sử dụng cao và cần sớm.** Các origin khác có thể chỉ cần `dns-prefetch` hoặc không cần hint nào.

### 5.3. Preconnect tới origin của chính tài liệu thường ít giá trị

Trình duyệt đã kết nối tới máy chủ để nhận tài liệu HTML. Vì vậy, thêm `preconnect` tới **cùng origin của document** thường có ít lợi ích hơn so với một origin mới, đặc biệt khi kết nối đã sẵn sàng và có thể tái sử dụng.

Tuy nhiên, thực tế còn phụ thuộc giao thức, phân vùng cache/kết nối và hệ thống phân phối. Không đánh giá chỉ bằng quy tắc cứng; hãy nhìn **Network Timing** và đo tải thực.

### 5.4. crossorigin với preconnect

Một ví dụ thường gặp là **font tải khác origin**, với request font có chế độ kết nối/CORS cần phù hợp:

```html
<link
  rel="preconnect"
  href="https://fonts-static.example.test"
  crossorigin>
```

Thuộc tính `crossorigin` có thể ảnh hưởng đến **nhóm kết nối mà trình duyệt chuẩn bị**. Nếu đặc điểm request thực tế khác với hint, kết nối được chuẩn bị có thể không tái sử dụng như kỳ vọng.

Với font cross-origin, `crossorigin` thường quan trọng. Trong ứng dụng thật, xem request font, CORS và nơi font được phục vụ; đừng thêm attributes theo mẫu mà không xác định luồng tải.

## 6. dns-prefetch: phân giải tên miền trước, không mở toàn bộ kết nối

Khi chỉ muốn gợi ý phân giải DNS trước, dùng:

```html
<link rel="dns-prefetch" href="//analytics.example.test">
```

`dns-prefetch` có phạm vi **hẹp hơn preconnect**: nó gợi ý DNS lookup, không yêu cầu sẵn toàn bộ kết nối HTTP/TLS. Vì ít công việc hơn, đây có thể là lựa chọn cho một origin **có khả năng được dùng nhưng không phải trọng yếu ngay đầu trang**.

| Tiêu chí | `dns-prefetch` | `preconnect` |
| --- | --- | --- |
| Phân giải tên miền | Có thể | Có thể |
| Chuẩn bị kết nối transport/TLS | Không phải mục tiêu | Có thể |
| Tải một file cụ thể | Không | Không |
| Chi phí chuẩn bị | Thường nhẹ hơn | Có thể cao hơn |
| Thích hợp khi | Origin có thể cần, chưa chắc cần ngay | Origin quan trọng, có khả năng dùng sớm |

### 6.1. Có nên dùng cả hai cho cùng một origin?

Trong một số cấu hình, tác giả đặt cả `preconnect` và `dns-prefetch` cho **cùng hostname** như một phương án tương thích với môi trường hỗ trợ khác nhau:

```html
<link rel="preconnect" href="https://media.example.test">
<link rel="dns-prefetch" href="//media.example.test">
```

Đây không phải điều **bắt buộc**. Trên trình duyệt đã hỗ trợ và thực hiện preconnect, việc thêm dns-prefetch có thể không mang lại lợi ích. Hãy kiểm tra khả năng hỗ trợ mục tiêu và kết quả Network, tránh sao chép thêm nhiều hint chỉ vì thấy trong một ví dụ cũ.

### 6.2. Không nhắm đường dẫn file bằng dns-prefetch

```html
<!-- Ý định sai: dns-prefetch không phải tải file JavaScript. -->
<link rel="dns-prefetch" href="/assets/app.js">
```

Một DNS hint phải gắn với **hostname/origin phù hợp**, không phải một đường dẫn tài nguyên cụ thể mà bạn muốn tải. Để chuẩn bị một JS module, dùng `modulepreload`; để chuẩn bị file không phải module, cân nhắc `preload` với `as` đúng.

## 7. preload: tải trước một tài nguyên cụ thể

`preload` khác `preconnect` ở chỗ nó yêu cầu trình duyệt **bắt đầu tải một resource cụ thể**, với một **fetch destination** được khai báo bởi `as`.

Ví dụ ảnh chính của trang được phát hiện muộn vì URL nằm trong CSS:

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-html.webp"
  fetchpriority="high">
```

Ví dụ font quan trọng:

```html
<link
  rel="preload"
  as="font"
  type="font/woff2"
  href="/fonts/site-text.woff2"
  crossorigin>
```

Mục tiêu là để file sẵn sàng **trước khi parser hoặc CSS phát hiện cách sử dụng bình thường**.

### 7.1. Preload không đồng nghĩa render

```html
<link rel="preload" as="style" href="/styles/article.css">
```

Dòng trên **chỉ báo tải trước stylesheet**. Nó không tự áp CSS lên trang. Khi cần áp stylesheet, vẫn phải có cơ chế tiêu thụ như:

```html
<link rel="stylesheet" href="/styles/article.css">
```

Nhưng nếu link stylesheet đã được parser thấy sớm ngay trong `head`, **thêm một preload cho chính file ấy có thể vô ích**. Hãy tránh dùng hai request “cho chắc” nếu không có nút thắt phát hiện muộn.

### 7.2. as quyết định kiểu request và tái sử dụng

`as` không chỉ là chú thích cho người đọc mã. Nó ảnh hưởng đến **fetch destination, chính sách tải, mức ưu tiên và khả năng tái sử dụng** theo cách trình duyệt xử lý.

| Resource | Giá trị as điển hình |
| --- | --- |
| Ảnh | `image` |
| CSS | `style` |
| Font | `font` |
| Script thông thường | `script` |

Với module JavaScript, ưu tiên **`rel="modulepreload"`** thay vì cố thay bằng preload as=script.

Khi `as`, URL, CORS/credentials hoặc các đặc điểm request không khớp với cách resource được dùng thật, browser có thể **không tái sử dụng** bản preload theo kỳ vọng. Kết quả có thể là cảnh báo “preloaded but not used” hoặc tải thừa.

### 7.3. Preload font: chú ý CORS và font thực sự sử dụng

Một ví dụ gồm CSS dùng font và preload:

```html
<head>
  <link
    rel="preload"
    href="/fonts/body.woff2"
    as="font"
    type="font/woff2"
    crossorigin>

  <style>
    @font-face {
      font-family: "BodyExample";
      src: url("/fonts/body.woff2") format("woff2");
      font-display: swap;
    }

    body {
      font-family: "BodyExample", system-ui, sans-serif;
    }
  </style>
</head>
```

Điều kiện:

- URL font preload và URL trong `@font-face` phải trỏ tới **cùng tài nguyên thích hợp**.
- Font phải có khả năng được sử dụng sớm và thực sự cần; không preload mọi font weight hoặc chữ không xuất hiện.
- Thuộc tính `crossorigin` thường cần thiết với preload font để phù hợp cơ chế fetch font và tránh tải lặp.
- `font-display: swap` là chính sách hiển thị font: ưu tiên hiển thị nội dung bằng font dự phòng trong lúc font web chưa sẵn sàng, thay vì bắt người dùng đợi chữ.
- Nếu font không tải, nội dung vẫn cần dễ đọc với font dự phòng.

Chỉ preload font của phần nội dung thực sự quan trọng; quá nhiều font preload có thể tranh băng thông với CSS và hình ảnh đầu trang.

## 8. prefetch: chuẩn bị có suy đoán cho lần sử dụng sau

`prefetch` thường dành cho những tài nguyên **có khả năng được cần trong một lần điều hướng hoặc công việc về sau**, với mức ưu tiên thấp hơn những tài nguyên thiết yếu của trang hiện tại.

```html
<link rel="prefetch" href="/bai-hoc/tiep-theo.html">
```

Một trang học HTML có thể cân nhắc prefetch bài tiếp theo nếu:

- Người học rất có khả năng nhấn “Bài tiếp theo”.
- Trang hiện tại đã tải xong các tài nguyên cần thiết.
- Tài nguyên tương lai không quá lớn.
- Chính sách mạng và quyền riêng tư cho phép.

**Không coi prefetch là cam kết** rằng lần điều hướng sau sẽ dùng được cache: trình duyệt có thể bỏ qua hint, giới hạn bộ nhớ đệm, phân vùng cache, hoặc kiểm tra lại phản hồi theo chính sách.

### 8.1. Không prefetched mọi trang trong một menu

Nếu một trang liệt kê 100 bài, prefetch cả 100 tài liệu có thể:

- Tải dữ liệu người dùng không bao giờ cần.
- Tranh băng thông với trang đang đọc.
- Gây chi phí cho mạng di động hoặc chế độ tiết kiệm dữ liệu.
- Làm tăng số request và gánh nặng máy chủ.

Chỉ prefetch khi có **khả năng điều hướng hợp lý và bằng chứng đo được**.

### 8.2. prefetch không giống preload

| Phân biệt | `preload` | `prefetch` |
| --- | --- | --- |
| Thời điểm mong dùng | **Trong trang hiện tại, tương đối sớm** | **Sau này**, thường ở điều hướng tiếp theo |
| Mức độ quan trọng kỳ vọng | Có thể cao nếu được chọn đúng | Đầu cơ, ít cấp bách |
| Kiểu tài nguyên | Cần `as` phù hợp | Tùy loại gợi ý và chính sách triển khai |
| Rủi ro khi dùng quá mức | Tranh băng thông trang hiện tại | Tải tài nguyên không được sử dụng |
| Có bảo đảm dùng được? | Không | Không |

Không sử dụng `prefetch` cho ảnh hero đang cần để render trang hiện tại. Cũng không sử dụng `preload` cho một trang người dùng **có thể** mở vào ngày mai.

## 9. fetchpriority là gợi ý ưu tiên, không phải công cụ tải trước

`fetchpriority` cho trình duyệt một **gợi ý về tầm quan trọng tương đối** của request được hỗ trợ.

Ví dụ hình chính:

```html
<img
  src="/images/hero-html.webp"
  alt="Minh họa trình duyệt phân tích HTML thành cây DOM."
  width="960"
  height="540"
  loading="eager"
  fetchpriority="high">
```

Ví dụ một ảnh trang trí xa phần đầu trang:

```html
<img
  src="/images/extra-decoration.webp"
  alt=""
  width="640"
  height="360"
  loading="lazy"
  fetchpriority="low">
```

Đây là **gợi ý**, không phải mệnh lệnh bắt buộc. Browser sẽ cân nhắc thêm các mức ưu tiên và điều kiện mạng khác.

### 9.1. Đừng đánh dấu high cho mọi resource

Nếu mọi ảnh, script, font đều được gán `fetchpriority="high"`, các hint mất khả năng **phân biệt tầm quan trọng**. Tài nguyên nằm ngoài vùng nhìn hoặc chỉ dùng khi người dùng bấm một tính năng phụ không nên tranh ưu tiên với nội dung quan trọng ngay đầu trang.

### 9.2. loading=lazy là cơ chế khác

`loading="lazy"` gợi ý trì hoãn tải ảnh hoặc iframe trong các điều kiện phù hợp, đặc biệt khi tài nguyên chưa gần vùng nhìn. Nó **không thay thế** preconnect hay preload.

Với **ảnh quan trọng ngay khi mở trang** và ảnh có thể là Largest Contentful Paint (LCP), không nên mặc định áp `loading="lazy"`. Với ảnh nằm sâu phía dưới, lazy loading thường đáng cân nhắc.

### 9.3. Khi nào preload ảnh LCP?

Nếu ảnh LCP đã có `<img src>` gần đầu HTML, trình duyệt thường phát hiện nó sớm. Có thể ưu tiên đúng bằng `fetchpriority` trên `img` khi phù hợp, **không tự động cần preload**.

Preload đáng cân nhắc hơn khi:

- URL ảnh chỉ được phát hiện muộn trong CSS.
- Một script/hydration mới đưa URL ảnh vào DOM.
- Network waterfall cho thấy request ảnh bắt đầu quá muộn vì đường khám phá dài.

Nhưng nếu ảnh còn phụ thuộc responsive sources, viewport hoặc điều kiện khác, preload sai URL có thể khiến browser tải **ảnh không cần thiết**. Cần quan sát request thực và thiết kế responsive preload phù hợp với môi trường.

## 10. So sánh nhanh toàn bộ các gợi ý tải

| Kỹ thuật | Mục tiêu | Ví dụ | Lỗi điển hình |
| --- | --- | --- | --- |
| `modulepreload` | Chuẩn bị JavaScript module | `rel="modulepreload" href="/js/ui.js"` | Preload module không bao giờ được import. |
| `preconnect` | Chuẩn bị kết nối tới origin | `rel="preconnect" href="https://cdn.example.test"` | Preconnect quá nhiều origin. |
| `dns-prefetch` | Chuẩn bị DNS cho hostname | `rel="dns-prefetch" href="//cdn.example.test"` | Nhầm thành tải file cụ thể. |
| `preload` | Tải sớm một resource sẽ dùng trong trang này | `rel="preload" as="image" href="/hero.webp"` | Sai `as`, CORS, hoặc không dùng resource. |
| `prefetch` | Dự đoán nhu cầu tài nguyên tương lai | `rel="prefetch" href="/next.html"` | Prefetch hàng loạt tài nguyên không dùng. |
| `fetchpriority` | Gợi ý ưu tiên request | `fetchpriority="high"` trên ảnh chính | High cho mọi request. |
| `loading="lazy"` | Hoãn tải ảnh/iframe phù hợp | `<img loading="lazy">` | Dùng lazy cho ảnh quan trọng đầu trang. |

### 10.1. Một câu hỏi quyết định trước khi dùng hint

Hãy hỏi: **“Trình duyệt đã biết địa chỉ tài nguyên và có thể yêu cầu nó đúng thời điểm chưa?”**

- Chưa biết origin cần kết nối → cân nhắc `preconnect` nếu trọng yếu.
- Chưa biết hostname sớm → cân nhắc `dns-prefetch` nếu chỉ cần DNS.
- Chưa biết một JavaScript module sớm → cân nhắc `modulepreload`.
- Chưa biết ảnh/font/CSS quan trọng sớm → cân nhắc `preload` đúng loại.
- Sắp điều hướng tới tài nguyên khác → cân nhắc `prefetch`.
- Đã có request nhưng ưu tiên thấp → đo rồi cân nhắc `fetchpriority`.
- Ảnh/iframe nằm xa vùng nhìn → cân nhắc `loading="lazy"`.

**Nếu trình duyệt đã tìm thấy resource sớm và đang tải hợp lý, đôi khi tốt nhất là không thêm hint.**

## 11. Đặt resource hints ở đâu trong HTML?

Các link hint thường được đặt trong `<head>` để trình duyệt phát hiện trước khi tới nội dung sử dụng:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML – Tải tài nguyên</title>

  <!-- Tới origin chắc chắn cần sớm. -->
  <link rel="preconnect" href="https://media.example.test">

  <!-- Module phụ thuộc quan trọng. -->
  <link rel="modulepreload" href="/assets/lesson-ui.js">

  <!-- Chỉ dùng khi đã xác định ảnh được phát hiện muộn. -->
  <!--
  <link rel="preload" as="image" href="/images/hero.webp">
  -->

  <link rel="stylesheet" href="/assets/site.css">
  <script type="module" src="/assets/app.js"></script>
</head>
<body>
  <main>
    <h1>Nội dung chính vẫn phải có trong HTML</h1>
    <p>Người học có thể đọc thông tin ngay cả khi script lỗi.</p>
  </main>
</body>
</html>
```

**Lưu ý mẫu:** Các tài nguyên `/assets/site.css`, `/assets/app.js`, `/assets/lesson-ui.js` và hostname `media.example.test` đều là **đường dẫn minh họa**. Để thử Network đúng nghĩa, bạn phải triển khai tài nguyên thật. Không nên copy nguyên ví dụ vào môi trường sản xuất với URL chưa tồn tại, vì sẽ tạo request lỗi.

### 11.1. Link sớm nhưng thực sự có dùng

Một hint đặt đầu `head` có ích **chỉ khi tài nguyên phù hợp và được sử dụng**. Nếu browser tải module nhưng chức năng bị bỏ qua, bạn có thể đã trả giá cho một request thừa.

### 11.2. Đừng tách hint khỏi phiên bản tài nguyên

Khi dùng bundler sinh file có hash, ví dụ:

```text
/assets/app-a12b.js
/assets/lesson-ui-93ac.js
```

Hint phải trỏ tới **file của cùng build** với module thực tế. Không dùng một đường dẫn cũ trong `modulepreload` và đường dẫn mới trong `import`.

### 11.3. Các URL trong CSS có thể bị phát hiện muộn

Một ảnh nền chỉ được khai báo trong stylesheet có thể bị phát hiện muộn hơn một `img` có `src` trực tiếp trong HTML. Tuy nhiên, nếu ảnh là nội dung có ý nghĩa, **không nên chuyển nó vào CSS chỉ để minh họa preload**: `<img alt>` là lựa chọn ngữ nghĩa tốt hơn trong nhiều tình huống.

## 12. Khả năng tiếp cận và hoạt động khi tải chậm

Gợi ý tải là tối ưu **kênh phân phối tài nguyên**; chúng không làm một trang thiếu ngữ nghĩa trở nên dễ tiếp cận. Một hình ảnh tải rất nhanh nhưng thiếu `alt`, một nút module tải nhanh nhưng không có tên, hoặc một trang trắng chờ JavaScript vẫn là trải nghiệm kém.

### 12.1. HTML nền tảng phải có nội dung

```html
<main>
  <h1>Tài liệu về HTML</h1>
  <p>HTML mô tả cấu trúc và ý nghĩa của nội dung.</p>

  <nav aria-label="Các chủ đề">
    <a href="/html/cau-truc">Cấu trúc trang</a>
    <a href="/html/anh">Hình ảnh</a>
    <a href="/html/bieu-mau">Biểu mẫu</a>
  </nav>

  <button id="open-quiz" type="button" hidden>
    Mở bài tập tương tác
  </button>
</main>
```

Nếu module JS tải lỗi, các liên kết và đoạn văn vẫn có giá trị. Nút phụ thuộc script được **ẩn trước khi script khởi tạo**, chỉ hiển thị sau khi handler đã gắn.

### 12.2. Một nút không được bật nhờ hint

```html
<link rel="modulepreload" href="/assets/quiz.js">
```

Dòng trên **không làm nút quiz hoạt động**. Phải có script thật sử dụng module và gắn hành vi. Nếu module bị chặn bởi CORS, MIME hoặc mạng, cần để lại nội dung và đường dùng phù hợp thay vì nút vô dụng.

### 12.3. Ảnh quan trọng vẫn cần alt và kích thước

```html
<img
  src="/images/html-dom.webp"
  alt="Sơ đồ: phần tử html chứa head và body; body chứa main."
  width="900"
  height="500"
  loading="eager">
```

`alt` giúp truyền tải ý nghĩa khi hình không hiển thị hoặc khi dùng công nghệ hỗ trợ. `width`/`height` giúp trình duyệt dự đoán tỉ lệ/khoảng dành chỗ, giảm chuyển động bố cục khi ảnh tải chậm.

### 12.4. Font dự phòng và khả năng đọc

```css
body {
  font-family: "SiteFont", system-ui, sans-serif;
}
```

Font web thất bại không nên làm nội dung biến mất. Dùng font dự phòng hợp lý và `font-display` tương ứng nếu dùng `@font-face`. Khi thêm preload font, hãy cân nhắc chi phí request với lợi ích đọc nội dung sớm, đặc biệt trên mạng di động.

### 12.5. Không nhầm tải nhanh với focus đúng

Một module được preload sớm có thể tạo dialog, menu hoặc form. Khi giao diện động xuất hiện, vẫn phải kiểm tra:

- Heading và landmarks có cấu trúc hợp lý.
- Nút có tên và dùng được bằng Tab/Enter/Space.
- Focus có chuyển/khôi phục đúng khi mở và đóng dialog.
- Thông báo lỗi/status được trình đọc màn hình công bố đúng lúc.
- Nội dung không bị xóa hoặc thay thế đột ngột khi module tải xong.

Tối ưu network và bảo đảm khả năng tiếp cận là **hai nhóm yêu cầu phải thực hiện song song**.

## 13. Ví dụ theo ba tệp: modulepreload có ích nhưng nội dung vẫn bền vững

Giả sử một trang khóa học có phần tóm tắt hiển thị từ HTML và nút “Đánh dấu đã học” được nâng cấp bằng JavaScript module. Trình duyệt có cơ hội chuẩn bị một module phụ thuộc sớm; nếu script lỗi, người học vẫn đọc được nội dung và dùng liên kết đến danh sách bài.

Để chạy ví dụ đầy đủ, **tạo đúng ba tệp tương ứng trong môi trường thử**. Đây là ví dụ mã trong bài học, không phải yêu cầu tạo thêm tệp vào bộ dữ liệu bài học hiện tại.

### 13.1. Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Ví dụ modulepreload và nội dung HTML bền vững.">
  <title>Tải JavaScript module hợp lý – WEB_HTML</title>

  <!-- Chuẩn bị sớm module phụ thuộc thực sự được import. -->
  <link rel="modulepreload" href="./lesson-ui.js">

  <!-- Module entry; modulepreload KHÔNG tự thực thi lesson-ui.js. -->
  <script type="module" src="./app.js"></script>

  <style>
    body {
      max-width: 46rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }

    button {
      font: inherit;
      padding: 0.55rem 0.9rem;
    }

    a:focus-visible, button:focus-visible {
      outline: 3px solid #1762a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <p>Thư viện học HTML</p>
  </header>

  <main id="noi-dung">
    <h1>Cấu trúc trang HTML</h1>
    <p>
      Heading, landmark, liên kết và nhãn biểu mẫu
      giúp diễn đạt ý nghĩa của tài liệu.
    </p>

    <ul>
      <li>Tiêu đề chính nên mô tả nội dung.</li>
      <li>Liên kết cần có tên rõ ràng.</li>
      <li>Form nên dùng label cho điều khiển.</li>
    </ul>

    <button id="mark-learned" type="button" hidden>
      Đánh dấu đã học trong phiên hiện tại
    </button>
    <p id="learning-status" role="status"></p>

    <p>
      <a href="./lessons.html">Xem các bài học khác</a>
    </p>
  </main>
</body>
</html>
```

### 13.2. Tệp app.js

```javascript
import { prepareLearningControl } from "./lesson-ui.js";

prepareLearningControl();
```

### 13.3. Tệp lesson-ui.js

```javascript
export function prepareLearningControl() {
  const button = document.getElementById("mark-learned");
  const status = document.getElementById("learning-status");

  if (!button || !status) return;

  button.addEventListener("click", () => {
    status.textContent =
      "Đã đánh dấu trong giao diện hiện tại; " +
      "chưa ghi dữ liệu lên máy chủ.";
  });

  // Chỉ hiện nút sau khi phần xử lý đã được gắn.
  button.hidden = false;
}
```

### 13.4. Điều xảy ra khi tải trang

1. Parser nhìn thấy `modulepreload` và có thể chuẩn bị `lesson-ui.js`.
2. `script type="module"` tải/đánh giá `app.js`, module này import `lesson-ui.js`.
3. Nếu module phụ thuộc được chuẩn bị phù hợp, trình duyệt có thể sử dụng kết quả preload.
4. `app.js` gọi `prepareLearningControl()`.
5. Nút “Đánh dấu đã học” chỉ hiện khi handler click đã được gắn.
6. Khi nhấn nút, cập nhật vùng `role="status"`; **không có request lưu server**, nên thông báo cố ý không tuyên bố đã lưu.
7. Nếu module bị chặn hoặc không chạy, nút vẫn ẩn; `h1`, đoạn văn, danh sách và liên kết vẫn có trong HTML.

**Quan trọng:** Liên kết `./lessons.html` chỉ có tác dụng nếu tệp đích được triển khai thật. Khi đưa vào sản phẩm, cần cung cấp trang liên quan hoặc thay bằng URL hợp lệ. JavaScript module thường cần được thử qua HTTP server phù hợp, không dựa vào mọi trình duyệt cho phép import module qua `file://`.

### 13.5. Thử có và không có modulepreload

Trong DevTools Network:

- Lượt A: dùng đúng mã có `<link rel="modulepreload">`.
- Lượt B: xóa **chỉ dòng modulepreload**, giữ script và HTML khác như cũ.
- Tải lại dưới cùng điều kiện cache/mạng, ghi thời điểm bắt đầu request `lesson-ui.js`, thời gian chờ module entry và thời điểm nút sẵn sàng.
- So sánh nhiều lượt; tránh kết luận từ một lần duy nhất.

Nếu module nhỏ, cùng máy chủ, được import ngay khi tải entry, chênh lệch có thể rất nhỏ hoặc không đo được. **Không coi việc “đã thêm hint” là bằng chứng tăng tốc.**

## 14. Mẫu riêng cho preconnect tới ảnh từ origin bên ngoài

Khi dùng origin ảnh riêng, trang có thể khai báo:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ preconnect</title>

  <link rel="preconnect" href="https://media.example.test">
</head>
<body>
  <main>
    <h1>Minh họa HTML</h1>

    <p>
      Sơ đồ bên dưới diễn giải cấu trúc HTML.
      Nếu ảnh không tải được, văn bản vẫn có ý nghĩa.
    </p>

    <img
      src="https://media.example.test/diagrams/html-structure.webp"
      width="800"
      height="450"
      alt="Sơ đồ: phần tử html bao gồm head và body.">

    <p>
      HTML cung cấp ngữ nghĩa để trình duyệt
      xây dựng cây tài liệu và hiển thị nội dung.
    </p>
  </main>
</body>
</html>
```

**Đây là minh họa cấu trúc, không phải ví dụ có sẵn ảnh thực.** Khi thử, cần thay bằng hostname và URL ảnh mà bạn kiểm soát. Nếu URL không tồn tại, `preconnect` không thể làm ảnh hiển thị được.

### 14.1. Nếu ảnh đã được phát hiện sớm thì sao?

Trong mẫu này, `img` đã nằm ngay trong HTML. Tùy khoảng cách giữa link preconnect và request ảnh, lợi ích có thể nhỏ. Nếu ảnh thuộc **same-origin** hoặc kết nối đã có, preconnect có thể không giúp gì.

Chỉ giữ hint khi Network Timing cho thấy có độ trễ kết nối thực tế và các thử nghiệm lặp lại chứng minh lợi ích.

### 14.2. Đừng nhầm preconnect với preload ảnh

```html
<!-- Chỉ chuẩn bị kết nối tới origin. -->
<link rel="preconnect" href="https://media.example.test">

<!-- Gợi ý tải file ảnh cụ thể. -->
<link rel="preload"
      as="image"
      href="https://media.example.test/diagrams/html-structure.webp">
```

Hai dòng giải quyết **hai bước khác nhau**. Không nhất thiết dùng cả hai; preload ảnh đúng URL có thể đã khiến trình duyệt cần kết nối tới origin đó, và preconnect riêng có thể thừa. Hãy đo tác dụng của mỗi thay đổi độc lập.

## 15. Đo bằng DevTools: không đo thì chưa biết hint có ích

Trình duyệt quyết định cách thực hiện resource hints. Để đánh giá, cần quan sát **request thật**, không chỉ đọc HTML.

### 15.1. Thiết lập một phép thử có thể lặp lại

1. Mở trang trong một trình duyệt mục tiêu, bật DevTools.
2. Chuyển tới **Network** và bật ghi request.
3. Thử với một cấu hình cache đã biết, ví dụ lần tải đầu sau khi xóa cache phù hợp hoặc dùng chế độ Disable cache khi DevTools đang mở. Ghi rõ bạn dùng cách nào.
4. Chọn chế độ Network throttling phù hợp để mô phỏng mạng chậm, nhưng lưu ý mô phỏng không thay thế đo trên thiết bị thật.
5. Tải lại trang; lưu thời gian bắt đầu request, loại request, initiator, priority và timing nếu công cụ hiển thị.
6. Dùng **Performance** để xem các mốc liên quan khi cần, như Largest Contentful Paint (LCP).
7. Lặp lại với đúng **một thay đổi hint**, giữ nguyên các biến quan trọng khác.
8. Thử nhiều lượt và chú ý biến động do cache, kết nối, CPU, server, ưu tiên browser và network.

### 15.2. Với modulepreload, cần nhìn gì?

- `lesson-ui.js` bắt đầu request **trước hay sau** `app.js`?
- Có **một request được sử dụng lại** hay xuất hiện request thừa do URL/tùy chọn request không khớp?
- Module có bị lỗi CORS, MIME hoặc CSP không?
- Có nhận được cảnh báo tài nguyên preload **không được sử dụng** không?
- Việc import/module evaluation có xảy ra sớm hơn trong các lượt đo không?
- Người dùng có nhìn thấy/điều khiển được nội dung quan trọng sớm hơn hay chỉ chuyển thời điểm tải một JS không thiết yếu?

**Mục tiêu là trải nghiệm và tác vụ thực**, không phải chỉ làm request bắt đầu sớm hơn trên biểu đồ.

### 15.3. Với preconnect, cần nhìn gì?

- Origin được gợi ý có thực sự cần trong quá trình tải trang không?
- Request đầu tiên tới origin đó phải trả giá cho DNS/TCP/TLS hoặc QUIC/TLS bao nhiêu?
- Khi có hint, phần thiết lập kết nối đã hoàn thành trước request thực chưa?
- Trình duyệt đã có sẵn kết nối rồi hay hint tạo một kết nối không sử dụng?
- Trong các lượt tải lặp lại, có giảm độ trễ cho tài nguyên quan trọng không?

Trong Network Timing, các thành phần như **DNS Lookup**, **Initial connection** và **SSL** có thể giúp chẩn đoán, nhưng cách hiển thị và sự có mặt của chúng tùy trình duyệt, cache và kết nối. Không phải mỗi request đều có một lần DNS/handshake riêng.

### 15.4. Với preload, cần nhìn gì?

- Tài nguyên có được dùng thật trong trang không?
- Tài nguyên có đến **trước khi browser thực sự cần** nó không?
- Có request lặp hoặc cảnh báo “preloaded but not used” không?
- Ảnh/font quan trọng có cải thiện khả năng hiển thị, hay hint làm chậm CSS/HTML khác?
- Nếu có responsive image, browser có tải đúng biến thể không?

### 15.5. Số byte transferSize không phải bằng chứng duy nhất

Một request được lấy từ cache có thể hiển thị kích thước truyền mạng khác với kích thước tài nguyên. Resource Timing API còn chịu giới hạn thông tin cross-origin nếu server không có header cho phép timing tương ứng. Vì vậy, **đừng kết luận preload giảm toàn bộ dữ liệu chỉ từ một số 0 trong cột transfer size**.

## 16. Các tình huống chọn hint và cách giải quyết

| Tình huống | Cân nhắc | Vì sao |
| --- | --- | --- |
| Module phụ thuộc quan trọng bị phát hiện sau module entry | `modulepreload` cho URL phụ thuộc | Giảm độ trễ khám phá module khi thật sự có lợi. |
| Module chỉ chạy khi người dùng bấm một tính năng hiếm | Thường **không preload ngay** | Tránh tải thừa cho người không dùng. |
| Font quan trọng tải từ CDN khác origin | `preconnect` tới font origin, hoặc `preload as="font"` nếu thật sự cần sớm | Hai hint giải quyết bước khác nhau; chọn theo waterfall. |
| Analytics không quan trọng ngay khi trang xuất hiện | Có thể `dns-prefetch` hoặc không hint | Tránh preconnect/tải quá sớm tài nguyên phụ. |
| Ảnh hero nằm trong CSS và bị phát hiện muộn | Cân nhắc `preload as="image"` | Tải sớm ảnh quan trọng khi URL biết trước. |
| Ảnh hero đã có img ngay đầu HTML | Thường không cần preload thêm; cân nhắc `fetchpriority` sau khi đo | Browser đã phát hiện URL sớm. |
| Ảnh sâu dưới bài học | `loading="lazy"` | Tránh tải ảnh chưa cần trong viewport. |
| Học viên gần như chắc chắn mở bài tiếp theo | Cân nhắc `prefetch` | Có thể giảm chờ cho điều hướng tiếp theo. |
| Trang có nhiều origin nhưng chỉ một origin chứa nội dung quan trọng | Chỉ `preconnect` origin quan trọng | Giảm kết nối thừa. |
| Tệp JS bị 404 hoặc sai MIME | Sửa URL/response trước | Hint không thể sửa một tài nguyên không hợp lệ. |
| API bắt đăng nhập nhưng chưa có quyền | Thiết kế quyền/CORS/credentials đúng | Hint không bỏ qua bảo mật. |

## 17. Lỗi thường gặp khi dùng resource hints

| Lỗi | Hệ quả có thể có | Cách sửa |
| --- | --- | --- |
| Viết `rel="modulepreload"` rồi tưởng script đã chạy | Nút vẫn không có hành vi. | Có `script type="module"` hoặc lệnh import sử dụng module. |
| Dùng `preload as="script"` thay modulepreload | Không đi đúng cơ chế chuẩn bị module. | Dùng modulepreload cho JavaScript modules. |
| Modulepreload mọi file trong graph | Tải module không dùng, tranh băng thông. | Chọn phụ thuộc quan trọng từ số liệu đo. |
| URL preload và import khác query/hash | Không tái sử dụng module như mong muốn. | Khớp URL phiên bản build. |
| Module cross-origin thiếu CORS | Module bị chặn dù tải được bytes. | Cấu hình server, headers, credentials đúng. |
| Thêm `use-credentials` để “tăng tốc” | Thay đổi hành vi credentials, có thể lỗi/vi phạm chính sách. | Chỉ dùng khi quy trình xác thực yêu cầu. |
| Preconnect tới hàng chục origin | Lãng phí tài nguyên/kết nối. | Chỉ số ít origin quan trọng. |
| Preconnect tới origin không bao giờ dùng | Kết nối không mang lại lợi ích. | Xóa hint không cần. |
| Nhầm dns-prefetch với tải file | File không được chuẩn bị sớm. | Chọn preconnect/preload/modulepreload tùy mục tiêu. |
| Dùng preload mà thiếu `as` phù hợp | Request không khớp loại resource, cache/priority có thể sai. | Khai báo `as` chính xác. |
| Preload font thiếu cấu hình CORS phù hợp | Có thể tải lặp hoặc bị chặn. | Khớp URL và request mode, dùng crossorigin phù hợp. |
| Preload CSS rồi nghĩ CSS tự áp | Không có stylesheet thực để sử dụng. | Dùng `rel="stylesheet"` đúng lúc. |
| Preload mọi ảnh | Tải thừa, ảnh chính có thể chậm hơn. | Ưu tiên ảnh thật sự cần sớm. |
| Prefetch mọi bài trong menu | Dùng dữ liệu và cache vào trang không mở. | Chỉ dự đoán một số điều hướng có khả năng cao. |
| Đặt `fetchpriority="high"` trên mọi tài nguyên | Không phân biệt được ưu tiên. | Ưu tiên có chọn lọc theo mức ảnh hưởng. |
| Gắn `loading="lazy"` cho ảnh quan trọng đầu trang | Có thể trì hoãn LCP. | Dùng eager/để mặc định phù hợp cho ảnh quan trọng. |
| Chỉ nhìn một lần tải có cache nóng | Kết luận sai về hiệu quả hint. | Đo nhiều lượt, ghi cache và điều kiện mạng. |
| Dùng hint tới URL không tồn tại | Request lỗi và tăng công việc. | Kiểm tra triển khai tài nguyên trước. |
| Tối ưu JS nhưng trang không có HTML nền tảng | Lỗi script làm trang trắng. | Progressive enhancement/SSR phù hợp. |
| Bỏ alt, label và focus vì “trang tải nhanh” | Tính tiếp cận vẫn kém. | Dùng HTML ngữ nghĩa và kiểm thử hỗ trợ. |

## 18. Bài thực hành: chọn hint cho một trang học HTML

**Bối cảnh thực hành:** Một website có trang bài học `/bai-hoc/semantic-html`. Dữ kiện đều giả định, không phải hệ thống thực:

| Tài nguyên | Đường dẫn minh họa | Vai trò | Thời điểm cần |
| --- | --- | --- | --- |
| HTML chính | `/bai-hoc/semantic-html` | Tiêu đề, nội dung, liên kết nền tảng | Ngay khi mở trang |
| CSS chính | `/assets/site.css` | Kiểu dáng cơ bản | Rất sớm |
| Module entry | `/assets/app.js` | Kết nối hành vi tương tác | Sớm |
| Module phụ thuộc | `/assets/lesson-controls.js` | Nút điều khiển cần ngay | Sau khi app.js import |
| Module tùy chọn | `/assets/advanced-exercise.js` | Bài tập nâng cao ít người mở | Chỉ sau thao tác |
| Ảnh đầu trang | `/images/html-hero.webp` | Minh họa nội dung chính | Sớm, trong viewport |
| Ảnh cuối trang | `/images/footer-chart.webp` | Minh họa phần phụ | Khi cuộn tới cuối |
| Font quan trọng | `/fonts/body.woff2` | Font bài học | Nếu CSS thực sự sử dụng |
| Ảnh từ origin ngoài | `https://media.example.test/diagram.webp` | Sơ đồ có ý nghĩa | Sớm, cần kết nối tới origin mới |
| Trang tiếp theo | `/bai-hoc/html-forms` | Điều hướng sau khi đọc xong | Có thể trong lần điều hướng sau |

### Phần A — Phân loại theo mục đích

1. Xác định tài nguyên nào cần **ngay trong trang hiện tại** và tài nguyên nào chỉ có khả năng dùng về sau.
2. Chọn **một module phụ thuộc** đáng cân nhắc `modulepreload`; giải thích vì sao không preload module nâng cao theo mặc định.
3. Chọn origin đáng cân nhắc `preconnect`. Giải thích vì sao preconnect không tải file ảnh thực.
4. Với font quan trọng, quyết định có cần `preload as="font"` hay chỉ cần để CSS tải bình thường. Nêu thông tin phải đo trước.
5. Với ảnh đầu trang, quyết định preload có cần thiết không nếu `img src` đã xuất hiện sớm. Cân nhắc `fetchpriority` nếu đo cho thấy ảnh quan trọng bị ưu tiên thấp.
6. Với ảnh cuối trang, thử `loading="lazy"`; không thêm preload mặc định.
7. Với trang tiếp theo, cân nhắc `prefetch` nếu tỷ lệ chuyển trang cao và chính sách mạng cho phép.
8. Nêu tối thiểu ba trường hợp nên **không thêm hint**.

### Phần B — Viết HTML đúng ngữ nghĩa

1. Tạo tài liệu `<!doctype html>`, `<html lang="vi">`, `<head>`, `<title>`, `<main>` và `<h1>`.
2. Đặt link hint đã chọn trong `head` ở vị trí có thể được parser phát hiện sớm.
3. Khai báo `script type="module"` trỏ tới entry module thật; không coi modulepreload là thay thế.
4. Tạo ít nhất một liên kết bài học hoạt động bằng HTML ngay cả khi JavaScript không chạy.
5. Với ảnh nội dung, khai báo `alt` có ý nghĩa và `width`/`height`.
6. Tạo nút nâng cấp bằng JS, đặt `hidden` ban đầu rồi chỉ hiện sau khi handler được đăng ký.
7. Đảm bảo nhãn, heading và thứ tự Tab hợp lý.

### Phần C — Kiểm thử Network

1. Chuẩn bị những URL tài nguyên thật tương ứng trước khi đo.
2. Tải trang không có hint, ghi waterfall và thứ tự request.
3. Thêm chỉ `modulepreload`, thử lại nhiều lượt.
4. Ghi request `lesson-controls.js` có bắt đầu sớm hơn không; có bị tải lặp không.
5. Thêm riêng `preconnect` tới origin ảnh, thử lại; quan sát DNS/connection timing của request đầu tiên.
6. Thử preload ảnh hoặc font chỉ khi waterfall cho thấy tài nguyên bị phát hiện muộn.
7. Bật giả lập mạng chậm, tắt JavaScript và chặn một tệp tài nguyên; kiểm tra nội dung HTML cơ bản còn đọc được.
8. Ghi browser, phiên bản, trạng thái cache, CPU/network, số lượt đo và kết quả; không tuyên bố “nhanh hơn” khi chưa có bằng chứng.

### Phần D — So sánh các trường hợp sai

Hãy giải thích vì sao từng ví dụ dưới đây có thể không đúng:

```html
<!-- Preload toàn bộ module dù phần lớn không dùng. -->
<link rel="modulepreload" href="/assets/advanced-exercise.js">

<!-- Có hint nhưng không có script nào nhập/sử dụng module. -->
<link rel="modulepreload" href="/assets/never-used.js">

<!-- Chỉ preconnect, mong ảnh tự tải. -->
<link rel="preconnect" href="https://media.example.test">

<!-- Coi preload CSS là đã áp stylesheet. -->
<link rel="preload" href="/assets/site.css" as="style">

<!-- Tất cả ảnh đều được ưu tiên cao dù ở cuối trang. -->
<img src="/images/footer-chart.webp"
     alt="Biểu đồ bổ sung"
     width="640"
     height="360"
     fetchpriority="high">
```

**Tự đối chiếu:** Module tùy chọn có thể không cần khi người dùng không mở; module chưa được import chỉ tốn tải; preconnect không tải URL ảnh; preload CSS không áp stylesheet; fetchpriority cao cho ảnh cuối trang có thể tranh ưu tiên với nội dung trước mắt.

### Phần E — Câu hỏi tự kiểm tra

1. `modulepreload` có tự chạy module không?
2. Sự khác nhau cơ bản giữa `modulepreload` và `preload as="script"`?
3. Vì sao modulepreload một entry module nằm ngay cạnh `script type="module"` có thể ít ích lợi?
4. `preconnect` nhắm tới file hay origin?
5. `preconnect` chuẩn bị những công việc nào và không làm gì?
6. Khi nào `dns-prefetch` phù hợp hơn preconnect?
7. Vì sao không preconnect mọi hostname có trong ứng dụng?
8. `preload` khác `prefetch` ở thời điểm kỳ vọng sử dụng thế nào?
9. Vì sao preload font thường cần `crossorigin` phù hợp?
10. `fetchpriority="high"` có bảo đảm request luôn đứng đầu không?
11. Ảnh hero có nên dùng `loading="lazy"` theo mặc định không?
12. Với ảnh hero đã được phát hiện sớm qua `img`, có bắt buộc thêm preload không?
13. Cần kiểm tra những gì để phát hiện preload bị tải lặp hoặc không được dùng?
14. Tại sao sai MIME/CORS không thể sửa chỉ bằng thêm hint?
15. Khi JS không chạy, trang học HTML nên còn những gì?
16. Vì sao kết quả Network một lần có cache nóng không đủ để kết luận?
17. Khi có URL module hash khác nhau, điều gì xảy ra nếu preload không khớp import?
18. “Tài nguyên đã được preload” có tương đương “người dùng đã hoàn thành tác vụ” không?

**Đối chiếu nhanh:** (1) Không. (2) Modulepreload dùng cơ chế module/module map; preload as=script không thay thế việc chuẩn bị module. (3) Browser đã phát hiện entry sớm từ script. (4) Origin. (5) Có thể chuẩn bị DNS và kết nối transport/TLS, không tải file. (6) Khi chỉ muốn chuẩn bị DNS cho origin chưa chắc dùng sớm. (7) Tốn tài nguyên và nhiều kết nối thừa. (8) Preload cho trang hiện tại, prefetch cho nhu cầu tương lai. (9) Cần khớp cơ chế fetch/CORS để sử dụng lại request. (10) Không, chỉ là gợi ý. (11) Không nên với ảnh quan trọng đầu trang. (12) Không. (13) Waterfall, URL, initiator, CORS, loại request, cảnh báo và việc dùng thực tế. (14) Hint không bỏ qua chính sách/không tạo resource hợp lệ. (15) Nội dung, heading, liên kết và form native quan trọng. (16) Cache/connection/điều kiện mạng thay đổi. (17) Hint có thể không tái sử dụng được. (18) Không.

## 19. Ghi nhớ và vận dụng

- `modulepreload` **tải và chuẩn bị JavaScript module**, không tự thực thi. Nó hữu ích khi một module quan trọng có nguy cơ được phát hiện muộn; không nên preload mọi phụ thuộc hoặc module tùy chọn.
- `preconnect` **chuẩn bị kết nối tới một origin**, không tải file. `dns-prefetch` chỉ gợi ý DNS, nhẹ hơn và có thể phù hợp với origin ít cấp bách.
- `preload` **tải trước resource cụ thể dùng trong trang hiện tại** với `as` phù hợp; `prefetch` mang tính suy đoán cho nhu cầu tương lai.
- `fetchpriority` là **gợi ý ưu tiên**, còn `loading="lazy"` là cơ chế trì hoãn tải có điều kiện. Không dùng chúng để thay đổi thứ tự ưu tiên hàng loạt mà chưa đo.
- **URL, loại tài nguyên, CORS/credentials và phiên bản build phải khớp** với cách sử dụng thực; nếu không, preload có thể bị bỏ qua, lỗi hoặc tạo tải thừa.
- Gợi ý tải **không vượt qua CORS, CSP, quyền truy cập, lỗi MIME hoặc 404**, và không bảo đảm cải thiện chỉ số hiệu năng trong mọi trình duyệt.
- Luôn đo bằng **Network/Performance và điều kiện có thể tái hiện**; một hint đúng cú pháp chưa chứng minh là có lợi.
- Giữ **nội dung nền tảng trong HTML, ảnh có alt/kích thước, liên kết và form native, nút JS chỉ bật khi sẵn sàng**. Khi mạng, font hoặc script gặp lỗi, người học vẫn phải đọc và sử dụng được phần cốt lõi.

### Tài liệu tham khảo kỹ thuật

- [HTML Standard – Link types](https://html.spec.whatwg.org/multipage/links.html#linkTypes).
- [HTML Standard – modulepreload link type](https://html.spec.whatwg.org/multipage/links.html#link-type-modulepreload).
- [MDN – rel="modulepreload"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload).
- [MDN – rel="preconnect"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preconnect).
- [MDN – rel="preload"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload).
- [MDN – rel="prefetch"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/prefetch).
- [MDN – Global attribute fetchpriority](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority).
- [web.dev – Preload critical assets](https://web.dev/articles/preload-critical-assets).
- [web.dev – Resource hints](https://web.dev/learn/performance/resource-hints).

Trước khi thêm một hint, hãy trả lời **tài nguyên nào quan trọng, trình duyệt phát hiện nó khi nào và nút thắt nằm ở đâu**. Sau khi thêm, hãy đo lại, loại bỏ hint không có lợi và kiểm tra trải nghiệm khi tải chậm. Một trang WEB_HTML được xây dựng tốt phải vừa **nhanh trong điều kiện thuận lợi**, vừa **đúng ngữ nghĩa, dễ tiếp cận và còn dùng được khi tài nguyên gặp lỗi**.

