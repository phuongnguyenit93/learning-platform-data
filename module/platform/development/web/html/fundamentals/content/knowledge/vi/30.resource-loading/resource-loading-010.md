# Quan sát network waterfall, cache và thời gian chờ tài nguyên

Một trang HTML có thể chỉ dài vài kilobyte nhưng vẫn hiện chậm. Trình duyệt phải nhận tài liệu, phân tích HTML, phát hiện các tài nguyên như CSS, ảnh, font và JavaScript, quyết định thứ tự tải, chờ phản hồi mạng, đọc bộ nhớ đệm, rồi phối hợp việc tải với xây dựng DOM và hiển thị. Chỉ nhìn dòng chữ “trang mất 3 giây” không đủ để biết **3 giây ấy đã được sử dụng ở đâu**.

Ví dụ, bạn mở một trang học HTML và thấy:

- Tài liệu HTML bắt đầu tải ngay nhưng chờ máy chủ phản hồi khá lâu.
- Tệp CSS quan trọng chỉ bắt đầu tải sau khi HTML đã được nhận đến đoạn khai báo `<link>`.
- Ảnh lớn tải từ mạng trong khi ảnh đầu trang đáng lẽ cần được ưu tiên.
- Một tệp JavaScript có trạng thái `(from memory cache)` nhưng việc thực thi vẫn khiến trang giật.
- Lần tải lại thứ hai nhanh hơn lần đầu vì nhiều phản hồi đã được cache.

**Network waterfall** trong DevTools biến những hiện tượng này thành các thanh thời gian, trạng thái, kích thước và quan hệ nhân–quả để bạn quan sát. Khi kết hợp waterfall với **HTTP cache**, **Resource Timing** và các mốc hiển thị, bạn có thể phân biệt vấn đề ở máy chủ, mạng, thứ tự phát hiện tài nguyên, cache hay CPU.

Bài thuộc chương **Tải tài nguyên** của học phần **WEB_HTML**. Mục tiêu của WEB_HTML là viết tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên để nội dung vẫn hữu ích khi mạng chậm hoặc gặp lỗi. Vì vậy, bài không chỉ dạy cách đọc biểu đồ: chúng ta còn thiết kế HTML giúp trình duyệt **phát hiện nội dung quan trọng sớm**, đo việc cache có thực sự làm giảm request hay không, và kiểm tra rằng giao diện không bị khóa bởi CSS/JavaScript/ảnh.

> **Nguyên tắc:** Hãy phân biệt **thời điểm một request bắt đầu**, **thời gian request chờ**, **thời gian tải dữ liệu**, **thời gian xử lý tài nguyên trên CPU** và **thời điểm người dùng nhìn thấy nội dung**. Một thanh waterfall dài chưa chắc là nút thắt cần sửa, còn một tệp được cache không bảo đảm trang hiển thị nhanh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mở DevTools → **Network**, giữ log và tái hiện một lần tải trang có kiểm soát.
2. Giải thích các cột **Name, Status, Type, Initiator, Size, Time, Priority, Waterfall**.
3. Phân biệt những pha được DevTools hiển thị như **Queueing, Stalled, DNS Lookup, Initial connection, SSL, Request sent, Waiting (TTFB), Content Download**.
4. Đọc một request dài mà không đánh đồng **TTFB cao** với **tải body chậm**.
5. Nhận biết tài nguyên nào nằm trên **đường tới nội dung đầu tiên** và tài nguyên nào chỉ tải phụ.
6. Phân tích quan hệ `HTML → CSS → font`, `HTML → JavaScript → fetch` và `HTML → ảnh`.
7. Giải thích `Cache-Control`, `ETag`, `Last-Modified`, `304 Not Modified`, cache bộ nhớ, cache đĩa và bộ nhớ đệm do Service Worker quản lý.
8. Thiết kế thử nghiệm so sánh **cold cache**, **warm cache**, reload thường, hard reload và chế độ **Disable cache**.
9. Dùng tab **Timing**, **Headers**, **Initiator**, **Response** và **Performance** để đặt giả thuyết đúng.
10. Phân biệt tải từ cache với việc tài nguyên đã được **parse, execute, layout** hay hiển thị xong.
11. Đọc các mốc `DOMContentLoaded`, `load`, TTFB và LCP mà không gộp chúng thành một chỉ số.
12. Dùng `performance.getEntriesByType("resource")` và `performance.getEntriesByType("navigation")` để quan sát bổ sung.
13. Nhận diện cơ hội tối ưu HTML: `preload`, `preconnect`, thứ tự stylesheet, `defer`, `async`, `loading="lazy"`, kích thước ảnh và nội dung HTML có sẵn.
14. Tính thời gian yêu cầu và mức tiết kiệm của cache trên dữ kiện giả định, tránh cộng những pha chồng lấp.
15. Kiểm thử trên mạng chậm, máy yếu, bàn phím và khi một tài nguyên phụ bị lỗi.
16. Đề xuất cải tiến dựa trên **đo trước – thay đổi – đo lại**, không tối ưu chỉ vì một cột trong Network trông bất thường.

## 2. Mô hình tư duy: trang, request, xử lý và hiển thị

Một hành trình điều hướng điển hình:

```text
Người dùng mở /bai-hoc/html
           │
           ▼
[Navigation request: HTML]
  DNS/connection/TLS khi cần
  Request sent → chờ response → nhận HTML
           │
           ▼
[HTML parser tạo DOM dần]
  ├── <link rel="stylesheet"> → request CSS
  │                                └── CSS @font-face → request font khi cần
  ├── <script ...>            → request JS
  │                                └── JS có thể tạo fetch/ảnh khác
  └── <img ...>               → request ảnh
           │
           ▼
[CSSOM + JS + layout + paint + accessibility tree]
           │
           ▼
Người dùng nhìn thấy và thao tác với trang
```

Các hoạt động trên **không nhất thiết nối đuôi nhau**. Trình duyệt thường tải nhiều request đồng thời, quét HTML để phát hiện URL sớm, ưu tiên một số loại tài nguyên và chạy script ở những thời điểm được quy định.

### 2.1. Bốn câu hỏi khác nhau

| Câu hỏi | Công cụ/dữ liệu phù hợp |
| --- | --- |
| URL nào đã được yêu cầu? | Network → Request list |
| Request mất thời gian ở pha nào? | Network → Timing |
| Việc tải tài nguyên có chặn parse hoặc render không? | Initiator, DOM, Performance trace, mã HTML |
| Khi nào người dùng thấy nội dung có ích? | Performance/Web Vitals như LCP và kiểm thử thực tế |

Một request ảnh mất 1,5 giây **không tự chứng minh** trang có LCP 1,5 giây. Nếu ảnh nằm cuối trang và lazy-load hợp lý, người dùng có thể nhìn thấy nội dung chính trước đó.

### 2.2. Waterfall không phải sơ đồ toàn bộ CPU

Thanh Network thể hiện hoạt động request và một số pha của mạng/cache, không phải toàn bộ thời gian JavaScript biên dịch, thực thi, xử lý style, layout và paint.

Nếu HTML và JS đã tải xong nhưng màn hình vẫn đứng yên, cần xem **Performance** để tìm long task, rendering hoặc công việc khởi tạo ứng dụng.

## 3. Mở Network đúng cách trước khi đưa ra kết luận

Trong những DevTools phổ biến như Chrome/Edge, dùng các bước sau:

1. Mở trang cần kiểm tra.
2. Mở DevTools bằng phím tắt hoặc menu trình duyệt.
3. Chọn tab **Network**.
4. Bật ghi log nếu công cụ đang tạm dừng ghi.
5. Nếu muốn giữ request qua điều hướng, bật **Preserve log**.
6. Xác định trạng thái **Disable cache** đang bật hay tắt; ghi lại vào biên bản.
7. Xóa log nếu muốn một lượt đo sạch, rồi **reload** trang.
8. Chờ đến mốc mình muốn đo và quan sát danh sách request.
9. Chọn request đáng chú ý, mở tab **Timing** và **Headers**.
10. Nếu cần, chuyển sang **Performance** để nhìn công việc main thread.

Tên cột và vị trí tùy chọn có thể thay đổi theo phiên bản trình duyệt. Bài dùng tên phổ biến trên Chromium; nguyên tắc áp dụng cả khi UI khác một chút.

### 3.1. Tại sao phải mở DevTools trước khi reload?

Nếu mở Network **sau khi** trang đã tải xong, những request trước đó có thể không còn trong log được ghi của phiên DevTools hiện tại. Bạn sẽ nhìn thiếu những request quan trọng nhất, nhất là HTML, CSS và JS đầu trang.

### 3.2. Tại sao cần ghi trạng thái “Disable cache”?

Trong Chrome DevTools, tùy chọn **Disable cache** thường khiến HTTP cache của trình duyệt không được dùng cho thử nghiệm **khi DevTools đang mở**. Nó giúp tái hiện một số hành vi gần với tải lạnh hơn, nhưng không đồng nghĩa:

- Máy đã xóa toàn bộ dữ liệu cache vĩnh viễn.
- Connection/DNS/TLS cũng luôn mới.
- CDN, reverse proxy hoặc server cache bị vô hiệu hóa.
- Service Worker và Cache Storage không thể tham gia.
- Mọi lần reload là trải nghiệm lần đầu của người dùng mới.

Muốn kết luận đúng, cần ghi **chế độ cache đang dùng** và các tầng cache có thể ảnh hưởng.

### 3.3. Tại sao “Preserve log” hữu ích?

Nếu một link dẫn tới trang khác, Network thường thay danh sách theo điều hướng. Bật Preserve log để xem request của **trang nguồn và trang đích** trong cùng phiên quan sát.

Nhưng lúc đó log có nhiều request từ nhiều tài liệu. Cần biết request thuộc điều hướng nào, không lấy tổng toàn log làm chi phí của riêng trang mới.

## 4. Hiểu các cột thường gặp của Network

| Cột | Ý nghĩa chính | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Name** | Tên URL/tài nguyên | Tệp nào được yêu cầu? |
| **Status** | HTTP status hoặc trạng thái lỗi/cache | Request 200, 304, 404 hay bị chặn? |
| **Type** | Loại tài nguyên theo công cụ | Document, stylesheet, script, image, font, fetch... |
| **Initiator** | Nguồn khởi tạo request | Parser, script, preload, redirect hay yêu cầu khác? |
| **Size** | Dữ liệu chuyển trên mạng hoặc trạng thái cache | Tệp có tải body hay dùng cache? |
| **Time** | Thời lượng request được đo | Yêu cầu này kéo dài bao lâu? |
| **Priority** | Ưu tiên tài nguyên trong trình duyệt | Tài nguyên quan trọng có bị xếp thấp? |
| **Waterfall** | Vị trí và các pha trên trục thời gian | Request bắt đầu lúc nào, chờ/tải bao lâu? |

### 4.1. Status 200 không tự nói “không dùng cache”

HTTP `200 OK` có thể là phản hồi lấy từ mạng, từ cache bộ nhớ/đĩa, từ Service Worker hoặc một tầng cache khác. Phải xem đồng thời **Size**, **Headers**, thông tin nguồn response và chế độ thử nghiệm.

### 4.2. Status 304 không mang full response body

`304 Not Modified` là kết quả **kiểm tra lại** bản lưu khi client gửi điều kiện phù hợp. Nó thường cho biết **có network round trip** tới nơi xác thực, nhưng browser có thể dùng lại body đã lưu.

Do đó, `304` tiết kiệm **byte body**, không bảo đảm loại bỏ hoàn toàn thời gian mạng.

### 4.3. Một request 0 B không nhất thiết là cache hit

Hiển thị `0 B` có thể liên quan cache, request bị hủy, tài nguyên không có body, cross-origin timing restriction hoặc cách công cụ biểu diễn một nguồn khác. Hãy kiểm tra request cụ thể thay vì chỉ dựa vào một con số.

## 5. Đọc waterfall: chiều ngang và thứ tự

Một mô hình minh họa thời gian tính từ lúc bắt đầu điều hướng:

```text
Thời gian (ms)  0    100   200   300   400   500   600   700   800
                |-----|-----|-----|-----|-----|-----|-----|-----|
document.html   [--- chờ HTML ---][nhận body]
site.css                     [--chờ--][body]
app.mjs                            [--- chờ JS ---][body]
hero.webp                                  [----- chờ ----][body------]
font.woff2                                          [chờ][body]
analytics.js                                                     [chờ][body]
```

Sơ đồ **không phải ảnh chụp DevTools thật** và không biểu diễn chính xác từng pha; nó chỉ nhấn mạnh: **những request chồng lên nhau**.

### 5.1. Độ dài thanh

Độ dài thường thể hiện tổng thời lượng của request trong hệ quy chiếu đang dùng. Một thanh dài đáng điều tra, nhưng cần xét:

- Nó có thuộc nội dung quan trọng đầu màn hình không?
- Nó bắt đầu muộn vì chưa được phát hiện?
- Nó đang chờ server hay đang tải nhiều byte?
- Nó có được ưu tiên thấp do nằm cuối trang?
- Người dùng có cần chờ nó để hoàn thành tác vụ không?

### 5.2. Vị trí bắt đầu

Một request **bắt đầu muộn** không nhất thiết “mạng chậm”. Nếu trình duyệt chỉ biết URL sau khi một script chạy, request sẽ bắt đầu muộn dù DNS và server rất nhanh.

### 5.3. Tổng thời gian trang không bằng tổng thời gian các request

Nếu ba request tải song song, mỗi request dài 500 ms, tổng cộng về mặt “request-ms” là 1.500 ms nhưng thời gian người dùng chờ có thể chỉ khoảng **500 ms cho nhóm ấy**, không phải 1.500 ms.

**Không cộng mọi cột Time để ra thời gian tải trang.** Cần xem trục thời gian tổng thể và chuỗi phụ thuộc quyết định mốc trải nghiệm.

## 6. Các pha Timing: nhìn đúng vị trí của thời gian chờ

Khi chọn một request rồi mở **Timing**, DevTools có thể chia quá trình thành các pha như:

```text
Request xếp hàng
    ↓
Queueing / Stalled
    ↓
DNS Lookup (khi cần)
    ↓
Initial connection (khi cần)
    └── SSL/TLS (nếu kết nối HTTPS mới)
    ↓
Request sent
    ↓
Waiting for server response (TTFB)
    ↓
Content Download
    ↓
Response hoàn tất
```

Không phải request nào cũng có **đủ mọi pha**. Connection có thể được tái sử dụng, DNS đã cache, service worker trả response, HTTP/2 hoặc HTTP/3 dùng cơ chế kết nối khác, hoặc request được lấy từ cache.

### 6.1. `Queueing`

Đây là khoảng request đã được hệ thống lên lịch nhưng chưa thể tiến hành ngay. Nguyên nhân có thể gồm:

- Ưu tiên tài nguyên thấp.
- Giới hạn scheduling.
- Trình duyệt đang phân bổ băng thông/kết nối cho những request khác.
- Những điều kiện nội bộ của network stack.

`Queueing` dài **không chứng minh server phản hồi chậm** vì request có thể chưa hề được gửi tới server.

### 6.2. `Stalled`

`Stalled` thường biểu diễn thời gian chờ trước khi request thực sự tiến đến bước mạng tiếp theo. Nó có thể gồm chờ kết nối, quản lý proxy/network stack hoặc công việc chuẩn bị liên quan.

Đừng chẩn đoán “server đang quá tải” chỉ từ Stalled.

### 6.3. `DNS Lookup`

Thời gian chuyển hostname thành địa chỉ IP khi cần.

DNS có thể rất ngắn hoặc không hiện riêng vì:

- Trình duyệt hoặc hệ thống đã cache kết quả.
- Kết nối đã có sẵn.
- Cấu hình proxy/HTTP version xử lý khác.
- DevTools không thể tách pha trong trường hợp cụ thể.

Nếu DNS cao với một origin bên thứ ba mới, cân nhắc tránh origin không cần thiết hoặc dùng gợi ý kết nối khi có lợi.

### 6.4. `Initial connection`

Thời gian tạo kết nối tới máy chủ/proxy theo giao thức áp dụng. Với HTTP/2 và HTTP/3, connection reuse/multiplexing ảnh hưởng cách thời gian được phân bổ.

Một request sử dụng kết nối đang có có thể **không phải trả lại toàn bộ chi phí handshake**.

### 6.5. `SSL` hoặc TLS

Thời gian thương lượng bảo mật kết nối HTTPS khi cần. Trong một số giao diện DevTools, SSL là **pha nằm trong** initial connection hoặc được thể hiện kèm connection setup.

**Không tự cộng Initial connection + SSL** nếu công cụ đã biểu diễn chúng như các khoảng chồng lấp. Việc cộng chồng pha dẫn đến kết luận sai.

### 6.6. `Request sent`

Thời gian gửi request (header và body nếu có) từ client. Với GET nhỏ, thời gian có thể rất ngắn. Với upload lớn, phần gửi body có thể đáng kể.

### 6.7. `Waiting (TTFB)`

**Time To First Byte** của response trong ngữ cảnh request được đo: từ khi đã gửi request đến lúc nhận byte/response đầu tiên theo công cụ.

TTFB cao có thể gồm:

- Độ trễ mạng đến server.
- Chờ xử lý ở reverse proxy, CDN hoặc ứng dụng.
- Truy vấn dữ liệu chậm.
- Server queueing.
- Những điều kiện truyền nhận khác.

Không thể chỉ từ con số TTFB kết luận “database chậm” hoặc “vị trí server xa”. Cần thêm thông tin server và mạng.

### 6.8. `Content Download`

Khoảng nhận phần dữ liệu response còn lại sau byte đầu.

Có thể dài vì:

- Body lớn.
- Băng thông thấp hoặc mất gói.
- Server truyền dữ liệu theo từng khối.
- Luồng streaming.
- Cạnh tranh mạng với các request khác.

Nếu body chỉ 5 KiB mà download rất lâu, hãy kiểm tra server streaming, mạng, connection và các giới hạn khác; đừng tự suy tài nguyên lớn.

## 7. Bài tập đọc Timing: cùng 500 ms nhưng nguyên nhân khác nhau

Giả sử ba request đều mất **500 ms** theo DevTools:

| Request | Waiting/TTFB | Download | Pha khác (đã tách phù hợp) | Nhận định ban đầu |
| --- | ---: | ---: | ---: | --- |
| A: `document` | 390 ms | 30 ms | 80 ms | Điều tra độ trễ trước byte đầu |
| B: `hero.webp` | 60 ms | 390 ms | 50 ms | Điều tra kích thước/đường truyền |
| C: `api.json` | 40 ms | 20 ms | 440 ms | Điều tra xếp hàng/kết nối/timing khác |

Các số là **dữ kiện giả định** và giả sử các pha trong cột cuối không bị đếm chồng.

### 7.1. A: TTFB cao

Hướng kiểm tra:

1. Server Timing hoặc log phía server nếu có.
2. CDN hit/miss.
3. Thời gian xử lý request.
4. Khoảng cách mạng và connection reuse.
5. Có redirect trước request chính không?

### 7.2. B: Download dài

Hướng kiểm tra:

1. Size chuyển trên mạng.
2. Định dạng ảnh, kích thước thực.
3. `srcset`/`sizes` có chọn ảnh quá lớn không?
4. Thiết bị có đang bị throttling không?
5. Có thể giảm byte hoặc dùng CDN phù hợp không?

### 7.3. C: Chờ trước khi gửi

Hướng kiểm tra:

1. Queueing hay Stalled chiếm phần lớn?
2. Priority có thấp không?
3. Origin có nhiều request cạnh tranh?
4. Browser có giới hạn kết nối hay đang dùng proxy không?
5. Request có được khởi tạo muộn do script không?

**Cùng tổng thời gian** nhưng cách tối ưu có thể hoàn toàn khác nhau.

## 8. Bắt đầu muộn vì chưa được phát hiện: khác với network chậm

Hãy xem HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang bài học</title>
  <script src="/scripts/start.js"></script>
</head>
<body>
  <main>
    <h1>Học HTML</h1>
    <img src="/images/hero.webp" alt="Minh họa bài học HTML">
  </main>
</body>
</html>
```

Classic script đồng bộ ở `head` có thể tạm dừng parser khi cần tải/thực thi. Trình duyệt có trình quét trước tài nguyên, nhưng **không nên trông chờ preload scanner giải quyết mọi chuỗi phụ thuộc**.

Nếu script lớn và chặn xử lý, trang có thể trễ dù ảnh hero có response rất nhanh.

### 8.1. Thứ tự phát hiện ảnh

- Ảnh trong HTML bằng `<img src>` thường có đường để parser hoặc speculative scanner phát hiện.
- Ảnh được chèn bằng JavaScript sau khi fetch dữ liệu có thể bị phát hiện **muộn hơn**.
- Ảnh nền CSS chỉ có thể biết sau khi CSS được lấy và phân tích hoặc khi quy tắc được áp dụng phù hợp.
- Font qua `@font-face` còn phụ thuộc stylesheet và việc font thực sự được dùng.

### 8.2. Câu hỏi chẩn đoán

Nếu ảnh LCP mất 2,4 giây nhưng request ảnh chỉ mất 180 ms, hãy xem:

> Vì sao browser chỉ bắt đầu request ảnh sau 1,9 giây?

Có thể cần cải thiện **resource discovery**, không phải nén thêm 10 KiB từ một ảnh đã khá nhỏ.

## 9. Cột Initiator: ai tạo ra request này?

Một request thường có đường khởi tạo:

| Initiator thường gặp | Ý nghĩa |
| --- | --- |
| **Parser** | HTML parser phát hiện URL trong thẻ |
| **Script** | JavaScript gọi `fetch`, chèn ảnh, import module... |
| **Redirect** | Response trước chuyển hướng tới URL mới |
| **Preload** | Gợi ý `preload`/`modulepreload` hoặc cơ chế tải sớm |
| **Other** | Trình duyệt/tính năng khác; cần kiểm tra theo ngữ cảnh |

### 9.1. Một chuỗi phụ thuộc cần quan sát

```text
index.html
   │
   ├── /styles/site.css
   │       └── /fonts/lesson.woff2
   │
   ├── /scripts/app.mjs
   │       └── fetch("/api/lessons")
   │                └── JavaScript thêm <img>
   │
   └── /images/logo.svg
```

Nếu `/api/lessons` chỉ bắt đầu sau khi `app.mjs` tải và chạy, đó là một **chuỗi phụ thuộc do ứng dụng tạo ra**.

Tối ưu một request ở cuối chuỗi có thể không đủ nếu phía trước nó còn nhiều nút thắt.

### 9.2. Sửa đúng lớp

Nếu thông tin danh sách bài học là nội dung quan trọng, cân nhắc render dữ liệu từ máy chủ trong HTML ban đầu thay vì buộc người dùng đợi `JS → fetch → tạo DOM` mới có chữ để đọc.

Đây là một lợi ích của HTML đúng ngữ nghĩa: nội dung gốc có thể xuất hiện sớm và vẫn dùng được khi script thất bại.

## 10. Priority: quan trọng với trải nghiệm, không phải thứ tự tuyệt đối

Trình duyệt lập lịch request theo nhiều tín hiệu: loại tài nguyên, vị trí, mức quan trọng cho hiển thị, `fetchpriority` và heuristic riêng.

### 10.1. Ví dụ ưu tiên ảnh LCP

```html
<img
  src="/images/hero.webp"
  alt="Sơ đồ các phần của tài liệu HTML"
  width="1200"
  height="640"
  fetchpriority="high">
```

`fetchpriority="high"` là **gợi ý**, không buộc browser phải tải ảnh trước mọi thứ. Chỉ nên tăng ưu tiên cho tài nguyên đã xác định có ích cho nội dung quan trọng.

### 10.2. Tránh gắn high cho mọi ảnh

```html
<img src="/images/hero.webp" fetchpriority="high" alt="...">
<img src="/images/ad-1.webp" fetchpriority="high" alt="...">
<img src="/images/ad-2.webp" fetchpriority="high" alt="...">
```

Nếu mọi thứ đều được khai báo ưu tiên cao, bạn làm mất ý nghĩa của việc phân biệt. Những request không quan trọng có thể cạnh tranh với CSS/ảnh LCP.

### 10.3. Priority thấp không đồng nghĩa có lỗi

Một ảnh nằm rất xa dưới trang có thể được browser xếp ưu tiên thấp hoặc trì hoãn. Đây có thể là quyết định tốt cho trải nghiệm đầu trang.

Không cần “sửa” mọi request có Priority Low.

## 11. HTML là điểm xuất phát để phát hiện CSS và JavaScript

Xét:

```html
<head>
  <meta charset="utf-8">
  <link rel="stylesheet" href="/css/site.css">
  <script src="/js/legacy.js"></script>
</head>
```

Một stylesheet bình thường là tài nguyên quan trọng với rendering. Classic script đồng bộ có thể chặn HTML parser tại vị trí gặp nó. Khi stylesheet cần được tải trước khi script thực thi theo một số điều kiện, script còn có thể phải đợi stylesheet.

### 11.1. `defer` cho classic script cần DOM

```html
<script src="/js/app.js" defer></script>
```

`defer` trên classic script từ URL cho phép tải mà không chặn parser theo cách của classic script đồng bộ, và thực thi sau khi parsing hoàn tất theo những quy tắc liên quan.

Nếu script cần các phần tử trong body, cách này thường phù hợp hơn việc đặt classic script đồng bộ sớm không cần thiết.

### 11.2. `async` không bảo đảm thứ tự

```html
<script src="/js/analytics.js" async></script>
```

`async` phù hợp với script độc lập không phụ thuộc thứ tự của các script khác hoặc trạng thái đầy đủ của DOM. Script có thể thực thi khi tải xong, không bảo đảm body phía sau đã được phân tích hết.

### 11.3. Module script

```html
<script type="module" src="/js/app.mjs"></script>
```

Module script có mô hình tải, dependency và thực thi khác classic script. Với module phụ thuộc import, waterfall có thể cho thấy **module graph** và những request phát sinh theo việc phân giải imports.

Không suy “module đã tải xong” chỉ vì request entry module xong; còn dependency và công việc thực thi.

### 11.4. Những mốc dễ bị nhầm

- `DOMContentLoaded`: tài liệu đã được parser xử lý và những script thuộc quy tắc chờ liên quan đã thực thi; không mặc định đợi mọi ảnh.
- `load`: liên quan đến các tài nguyên mà tài liệu cần đợi để hoàn tất mốc tải; không đại diện cho mọi tác vụ JS tương lai.
- **LCP**: mốc vẽ phần tử nội dung lớn theo định nghĩa metric; không nhất thiết trùng với DOMContentLoaded hay load.

## 12. Chuỗi phụ thuộc CSS → font và `@import`

HTML:

```html
<link rel="stylesheet" href="/css/site.css">
```

CSS:

```css
@import url("./layout.css");

@font-face {
  font-family: "LessonSans";
  src: url("/fonts/lesson-sans.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "LessonSans", system-ui, sans-serif;
}
```

Trong Network, `layout.css` có thể chỉ được phát hiện sau khi browser đọc `site.css`. Font cũng có thể bắt đầu tải khi stylesheet được phân tích và font được dùng.

### 12.1. CSS `@import` có thể thêm một tầng phụ thuộc

```text
HTML
 └── site.css
       └── layout.css
```

Nếu `layout.css` chứa những quy tắc cần cho giao diện đầu trang, chuỗi chờ có thể góp phần làm render muộn.

Khi phù hợp, cân nhắc gom hoặc khai báo stylesheet quan trọng trực tiếp trong HTML thay vì nhiều tầng `@import`.

### 12.2. Font chậm không nhất thiết phải làm chữ biến mất

`font-display: swap` cho phép hiển thị font dự phòng theo cơ chế hỗ trợ, thay vì người dùng phải chờ lâu mới thấy chữ.

Cần quan sát thêm **thay đổi bố cục và độ dễ đọc** khi font đổi. Mục tiêu là người dùng đọc được nội dung, không chỉ giảm một thanh waterfall.

### 12.3. Có nên preload mọi font?

Không. Preload font chỉ có ích khi đúng tệp sẽ được dùng sớm và thuộc đường quan trọng. Preload một biến thể không được dùng gây tải dư; preload nhiều font cũng cạnh tranh với CSS và ảnh.

## 13. Ảnh: thứ tự phát hiện, kích thước và tải lười

### 13.1. Khai báo kích thước để hạn chế layout shift

```html
<img
  src="/images/html-flow.webp"
  alt="Luồng từ HTML source đến DOM"
  width="960"
  height="540">
```

Kích thước `width`/`height` giúp browser biết tỉ lệ của khung hình trước khi ảnh tải xong. Tác dụng của chúng không phải làm ảnh tải nhanh hơn trực tiếp, mà giúp bố cục ổn định hơn.

### 13.2. Ảnh ngoài màn hình

```html
<img
  src="/images/example-later.webp"
  alt="Ví dụ cây DOM"
  width="640"
  height="360"
  loading="lazy">
```

Với ảnh dưới màn hình và không thiết yếu lúc đầu, `loading="lazy"` có thể giảm request sớm.

### 13.3. Không lazy-load ảnh LCP theo thói quen

Nếu ảnh hero lớn là nội dung quan trọng đầu trang, `loading="lazy"` có thể khiến browser trì hoãn request và làm LCP kém hơn.

Trước khi chỉnh, phải xác định **ảnh nào** là ứng viên LCP trên thiết bị và viewport cụ thể.

### 13.4. Responsive image

```html
<img
  src="/images/lesson-960.webp"
  srcset="
    /images/lesson-480.webp 480w,
    /images/lesson-960.webp 960w,
    /images/lesson-1440.webp 1440w"
  sizes="(max-width: 40rem) 100vw, 60rem"
  alt="Sơ đồ cấu trúc trang HTML"
  width="960"
  height="540">
```

`srcset`/`sizes` giúp browser chọn tệp theo nhu cầu hiển thị, mật độ điểm ảnh và những điều kiện liên quan. Kiểm tra trong Network để biết **biến thể nào đã được tải** thay vì chỉ đọc `src`.

### 13.5. Khi ảnh lỗi

Một ảnh có `alt` phù hợp vẫn cung cấp thông tin thay thế cơ bản. Nếu sơ đồ rất phức tạp, cần thêm mô tả bằng văn bản hoặc bảng tương đương; đừng trông chờ một chuỗi alt ngắn thay thế toàn bộ dữ liệu của sơ đồ.

## 14. `preload`, `preconnect` và `dns-prefetch`: giải quyết các nút thắt khác nhau

### 14.1. Preload tài nguyên phát hiện muộn

```html
<link
  rel="preload"
  as="image"
  href="/images/hero.webp">
```

Đây là gợi ý tải sớm một tài nguyên cụ thể. Nó có thể hữu ích khi ảnh LCP nằm trong CSS hoặc được browser phát hiện muộn.

Nhưng preload **không phải bảo đảm** và có rủi ro tải thừa nếu URL preload không khớp URL browser thực sự dùng.

### 14.2. Preconnect origin cần thiết

```html
<link rel="preconnect" href="https://fonts.example.org">
```

Gợi ý thiết lập kết nối sớm đến origin ấy khi browser quyết định phù hợp. Với origin bên ngoài, cần đánh giá CORS và thuộc tính `crossorigin` cho tài nguyên cụ thể để tránh chi phí kết nối không thể tái sử dụng như ý định.

### 14.3. DNS-prefetch

```html
<link rel="dns-prefetch" href="//fonts.example.org">
```

Gợi ý phân giải DNS sớm, không đồng nghĩa thiết lập đầy đủ kết nối TCP/TLS/QUIC.

### 14.4. Không “rải” mọi hint vào head

Mỗi gợi ý là một quyết định sử dụng tài nguyên. Nếu thêm preload cho mười ảnh, preconnect tới nhiều origin không cần thiết hoặc modulepreload cả đồ thị, bạn có thể tạo **mạng/CPU dư** ngay cả khi trang đầu vốn đã tải tốt.

### 14.5. Đọc lại waterfall sau thay đổi

Nếu bổ sung preload:

- Request có bắt đầu sớm hơn không?
- Có request **trùng** do sai URL, `crossorigin` hoặc `as` không?
- Ảnh thực sự quan trọng có được tải trước tài nguyên phụ không?
- LCP và tổng byte chuyển có tốt hơn không?

Không coi “bắt đầu request sớm hơn” là thành công nếu trang vẫn không nhanh hơn hoặc byte tăng không cần thiết.

## 15. HTTP cache: vì sao lần tải thứ hai có thể khác lần đầu?

**HTTP cache** giữ response đủ điều kiện để tái sử dụng thay vì tải body từ server ở mọi lần yêu cầu.

Mô hình:

```text
Browser cần /css/site.ab12.css
             │
             ▼
Có response trong HTTP cache?
       ┌─────┴─────┐
      Không        Có
       │            │
       ▼            ▼
   Request       Response còn
   qua mạng      fresh không?
                    │
               ┌────┴────┐
              Có        Không
               │          │
               ▼          ▼
            Dùng cache   Revalidate hoặc
                        request mới theo policy
                            │
                      ┌─────┴─────┐
                     304         200 mới
                      │             │
                      ▼             ▼
                   Dùng body     Lưu body mới
                   đã cache      khi được phép
```

Sơ đồ đơn giản hóa. Cache có thể có quy tắc bổ sung về `Vary`, phân vùng, request mode, policy, authenticated response, service worker và nhiều tầng proxy.

### 15.1. Cache hit có thể tiết kiệm gì?

- Byte phải tải qua mạng.
- Network round trip.
- Một phần độ trễ chờ server.
- Số request backend/CDN nếu cache được dùng.

### 15.2. Cache hit không tự tiết kiệm gì?

Cache **không tự loại** việc browser phải:

- Parse HTML, CSS hoặc JavaScript.
- Khởi tạo DOM.
- Chạy script.
- Tính style/layout.
- Decode ảnh khi cần.
- Vẽ nội dung.
- Xử lý sự kiện của ứng dụng.

Vì vậy, một trang mà tất cả JS đều `from disk cache` vẫn có thể chậm do JavaScript trên main thread quá nặng.

## 16. `Cache-Control`: nhìn từ response header

Một số chỉ thị thường gặp:

| Header/chỉ thị | Ý nghĩa khái quát |
| --- | --- |
| `Cache-Control: max-age=600` | Response có thời gian fresh được tính theo quy tắc cache, ở đây 600 giây |
| `Cache-Control: public` | Cho phép một số cache chia sẻ lưu response nếu các điều kiện khác phù hợp |
| `Cache-Control: private` | Dành cho cache riêng của người dùng, không dành cho shared cache theo quy tắc |
| `Cache-Control: no-cache` | Có thể lưu response, nhưng phải **revalidate trước khi tái sử dụng** |
| `Cache-Control: no-store` | Yêu cầu cache không lưu response theo chính sách tương ứng |
| `Cache-Control: immutable` | Gợi ý tài nguyên không đổi trong thời gian còn fresh |
| `Cache-Control: must-revalidate` | Hạn chế dùng response stale mà không xác thực lại |
| `Cache-Control: stale-while-revalidate=30` | Cho phép một số cơ chế dùng stale trong khoảng cho phép trong khi revalidate |

### 16.1. `no-cache` không có nghĩa “không lưu”

Tên dễ gây hiểu lầm:

```http
Cache-Control: no-cache
ETag: "lesson-page-v12"
```

Cache có thể lưu bản response nhưng **phải kiểm tra lại** trước khi dùng theo quy tắc. Kiểm tra lại có thể trả `304` và giúp tránh tải lại toàn bộ body.

### 16.2. `no-store` khác `no-cache`

```http
Cache-Control: no-store
```

Biểu thị yêu cầu không lưu response trong cache HTTP theo chính sách tương ứng. Nó thích hợp trong nhiều tình huống thông tin nhạy cảm hoặc yêu cầu không lưu, nhưng không thay đánh giá riêng tư/điều kiện cache khác.

### 16.3. `max-age` không phải một lời hứa tuyệt đối

Response có `max-age=600` không bảo đảm nó được giữ ít nhất 600 giây:

- Browser có thể loại vì thiếu dung lượng.
- Người dùng có thể xóa cache.
- Cache có thể phân vùng theo site/ngữ cảnh.
- Request/reload policy có thể yêu cầu revalidation.
- `Vary` hoặc điều kiện khác khiến bản lưu không khớp.

**Freshness** và **việc có một bản lưu khả dụng** là hai khái niệm khác nhau.

## 17. `ETag` và `Last-Modified`: revalidate có điều kiện

Giả sử server trả CSS:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: no-cache
ETag: "styles-v3"

body {
  font-family: system-ui;
}
```

Lần sau, browser có thể gửi:

```http
GET /css/site.css HTTP/1.1
If-None-Match: "styles-v3"
```

Nếu nội dung không thay đổi, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "styles-v3"
```

Client có thể dùng lại body CSS đã lưu.

### 17.1. Vì sao 304 không tương đương tải từ disk cache hoàn toàn?

Với 304:

- **Có request mạng** cần đi tới bên xác thực.
- Có thời gian chờ phản hồi.
- Body response đầy đủ thường không phải tải lại.
- Header có thể được cập nhật theo quy tắc.

Với một cache hit còn fresh được dùng trực tiếp, client có thể tránh network round trip hoàn toàn.

### 17.2. Last-Modified

Một cơ chế khác:

```http
Last-Modified: Tue, 10 Nov 2026 08:00:00 GMT
```

Request điều kiện:

```http
If-Modified-Since: Tue, 10 Nov 2026 08:00:00 GMT
```

Máy chủ có thể trả 304 khi tài nguyên không thay đổi theo điều kiện. `ETag` và `Last-Modified` là hai validator khác nhau; không tự suy rằng một cái luôn thay thế hoàn hảo cái kia.

### 17.3. Một lần reload có thể chủ động revalidate

Dù tài nguyên trước đó được lưu cache, thao tác reload trong trình duyệt có thể áp dụng chính sách kiểm tra lại khác navigation thông thường. Vì vậy, khi so sánh, hãy ghi rõ **mở trang bằng điều hướng mới hay bấm Reload/Hard Reload**.

## 18. Memory cache, disk cache và các tầng lưu trữ khác

DevTools có thể hiển thị:

```text
site.css      200   (from memory cache)
logo.svg      200   (from disk cache)
app.mjs       304   ...
api/data      200   (from ServiceWorker)
```

Cách biểu diễn chính xác tùy trình duyệt, phiên bản và ngữ cảnh.

### 18.1. Memory cache

Response có thể được giữ trong bộ nhớ của browser. Lấy từ memory cache thường nhanh, nhưng:

- Dữ liệu có thể bị loại khi thiếu bộ nhớ.
- Trạng thái có thể mất khi thay tab/quá trình.
- Không có cam kết tài nguyên luôn nằm trong RAM.

### 18.2. Disk cache

Browser có thể giữ response trên đĩa; tái sử dụng giúp tránh request đầy đủ qua mạng. Tuy nhiên, đọc đĩa, parse và sử dụng tài nguyên vẫn có chi phí.

### 18.3. Shared cache/CDN

CDN hoặc proxy có thể trả response nhanh do tài nguyên đã có ở máy chủ trung gian. Đối với browser, đây vẫn có thể là một **request qua mạng** tới CDN dù origin server không phải thực thi lại.

Phân biệt:

- **Browser cache hit**: client có thể không gửi request ra mạng.
- **CDN hit**: client vẫn có thể gửi request, nhưng CDN trả nhanh hơn origin.
- **Origin hit/miss**: trạng thái phía hệ thống server.

`Age` hoặc các header riêng của CDN có thể giúp điều tra, nhưng cách biểu diễn thay đổi theo nhà cung cấp.

### 18.4. Service Worker Cache Storage

Service Worker có thể chặn `fetch` trong phạm vi của nó rồi lấy response từ **Cache Storage** hoặc trả response tạo bởi script.

Đây **không giống** một cache HTTP truyền thống, dù Service Worker có thể phối hợp với HTTP cache.

### 18.5. Back/forward cache (bfcache)

Khi người dùng bấm Back, một tài liệu đôi khi được khôi phục nguyên trạng từ **bfcache**, bao gồm DOM và JavaScript state.

Đó **không phải** “mọi tài nguyên lấy từ disk cache rồi parse lại”. Với bfcache, trình duyệt có thể phục hồi cả trạng thái tài liệu đã tồn tại, nên mốc Network khác một lần navigation mới.

## 19. `Vary` và lý do cùng URL vẫn không trúng cache

Response:

```http
Vary: Accept-Encoding
```

cho biết một số đặc điểm của request có thể quyết định biến thể response được dùng. Cache cần so sánh những trường liên quan khi chọn bản lưu.

Ví dụ khác:

```http
Vary: Accept-Language
```

Nếu người dùng yêu cầu hai ngôn ngữ khác nhau, server có thể trả các bản khác nhau của cùng URL. Cache phải dùng bản phù hợp.

### 19.1. Đừng tùy tiện gắn `Vary: *`

`Vary: *` có hệ quả đặc biệt đối với tái sử dụng response; không phải giải pháp nên gắn vào mọi tài nguyên “để chắc chắn”.

### 19.2. Cache key không chỉ là tên tệp

Trong thực tế, cache key có thể bị ảnh hưởng bởi URL, phương thức, request headers được Vary chỉ định, chính sách cache partitioning và các điều kiện khác.

Đừng viết thuật toán ứng dụng “URL giống nhau thì chắc chắn cùng cache entry” nếu không xem chính sách phù hợp.

## 20. Cache HTML và cache asset có hash: chọn chính sách khác nhau

Một kiến trúc thường dùng:

```text
/
├── index.html
└── assets/
    ├── app.98af23.mjs
    ├── styles.4be712.css
    └── logo.f6a104.svg
```

### 20.1. HTML thay đổi thường xuyên

Một lựa chọn cho HTML cần kiểm tra cập nhật:

```http
Cache-Control: no-cache
ETag: "page-v17"
```

Nội dung có thể được lưu nhưng yêu cầu revalidation trước khi dùng, giúp nhận phiên bản mới theo chính sách.

### 20.2. Asset có tên hash theo nội dung

Nếu URL chỉ thay đổi khi nội dung thay đổi:

```http
Cache-Control: public, max-age=31536000, immutable
```

có thể hữu ích cho những asset công khai như CSS/JS/ảnh đã fingerprint.

**Điều kiện then chốt:** Khi nội dung thay đổi, **URL phải đổi**. Nếu server thay nội dung file mà vẫn giữ URL có cache dài và immutable, người dùng có thể bị kẹt với bản cũ.

### 20.3. Không áp dụng blindly cho nội dung cá nhân hóa

Phản hồi chứa dữ liệu tài khoản, hóa đơn, token hoặc dữ liệu nhạy cảm phải được xem xét chính sách riêng tư và cache cẩn thận. Không gắn `public` dài hạn chỉ vì thấy giảm network waterfall.

### 20.4. Cache chính sách không sửa HTML sai ngữ nghĩa

Một tệp CSS có cache tốt nhưng HTML chưa có `label` cho input hoặc ảnh quan trọng thiếu `alt` vẫn là trải nghiệm chưa đạt. Tối ưu cache phải đi cùng cấu trúc và accessibility.

## 21. Bài thử lạnh và ấm: thiết kế thí nghiệm tái lập

Mục tiêu: đo tệp CSS và ảnh được sử dụng thế nào giữa các lần tải.

### 21.1. Thiết lập

1. Dùng một URL thử ổn định qua HTTP/HTTPS.
2. Mở DevTools → Network.
3. Ghi trạng thái throttling.
4. Tắt Service Worker interception hoặc ghi rõ nó đang được dùng; đừng vô tình so sánh hai kiến trúc cache khác nhau.
5. Ghi trạng thái cookie/session.
6. Xác định các metric cần quan sát trước khi thử.
7. Không mở các tab khác đang tự động tải cùng tài nguyên nếu muốn giảm nhiễu.

### 21.2. Lượt A: cold-ish load

- Bật Disable cache khi DevTools đang mở hoặc dùng ngữ cảnh kiểm thử sạch theo nhu cầu.
- Reload trang.
- Ghi các request HTML, CSS, JS, ảnh; chú ý response và timing.

Gọi **cold-ish** vì DNS, connection reuse, CDN hoặc hệ thống vẫn có cache/tài nguyên ấm ở tầng khác.

### 21.3. Lượt B: warm load

- Tắt Disable cache.
- Tải trang một lần để các response có thể được lưu.
- Tạo lần điều hướng/reload thứ hai với cùng điều kiện mong muốn.
- Quan sát các tệp từ memory/disk cache và request 304 nếu có.

Đừng giả định “tắt Disable cache” tự làm cache ấm; cần **có một lượt tải hợp lệ để cache được lấp đầy**.

### 21.4. Lượt C: hard reload

Thử Hard Reload hoặc Empty Cache and Hard Reload nếu trình duyệt cung cấp. So sánh với Reload thường, nhưng ghi rõ loại thao tác vì chính sách cache có thể khác.

### 21.5. Bảng ghi số liệu

| Chỉ tiêu | A: cold-ish | B: warm | C: hard reload |
| --- | ---: | ---: | ---: |
| TTFB document | Ghi | Ghi | Ghi |
| Số request qua mạng | Ghi | Ghi | Ghi |
| Transfer bytes | Ghi | Ghi | Ghi |
| CSS lấy từ cache | Ghi | Ghi | Ghi |
| Ảnh lấy từ cache | Ghi | Ghi | Ghi |
| LCP | Ghi | Ghi | Ghi |
| Thời gian JS main thread | Ghi | Ghi | Ghi |

Chỉ so sánh khi cùng một trang và điều kiện đo hợp lý.

## 22. Một waterfall nhanh hơn có thể che giấu vấn đề gì?

### 22.1. Cached JS vẫn chạy nặng

Giả sử `app.mjs` trước đây tải 250 ms, lần sau từ cache 2 ms. Nhưng script thực thi 1,2 giây CPU. Network cải thiện mạnh, còn người dùng vẫn không tương tác được nhanh.

Cần Performance trace để nhìn main-thread blocking, long tasks và startup.

### 22.2. HTML được cache nhưng dữ liệu mới phải fetch

Một SPA có `index.html` cache tốt nhưng phần nội dung chỉ render sau request `/api/lessons`. Khi API chậm, người dùng có thể nhìn màn hình loading lâu.

Cần xem request API, chuỗi phụ thuộc và cân nhắc render HTML nền tảng từ server.

### 22.3. Ảnh tải nhanh nhưng decode/paint muộn

Ảnh có response hoàn tất sớm nhưng việc decode, kích thước ảnh hoặc tranh chấp CPU khiến hình xuất hiện muộn. Network không thể thay Performance/paint timing.

### 22.4. Ảnh không cần tải sớm lại chiếm băng thông

Những ảnh cuối trang không ảnh hưởng nội dung đầu tiên vẫn có thể cạnh tranh băng thông nếu tải eager. Đặt `loading="lazy"` phù hợp có thể giúp trang đầu mượt hơn dù tổng số request sau khi cuộn không đổi.

### 22.5. Font cache nhanh nhưng gây layout shift

Font từ cache không bảo đảm không có CLS. Kích thước fallback, cách tải và các đặc tính font vẫn ảnh hưởng bố cục.

## 23. Waterfall và critical path: tìm đường quyết định trải nghiệm

Giả sử:

```text
index.html   0–300 ms
site.css   250–520 ms
hero.webp  450–900 ms
ads.js     100–1.500 ms
```

Nếu ảnh hero là phần tử LCP và browser paint nó ở 1.050 ms, `ads.js` kéo dài tới 1.500 ms **không nhất thiết** nằm trên đường quyết định LCP. Nhưng nó vẫn có thể ảnh hưởng INP hoặc tương tác.

### 23.1. Vẽ chuỗi phụ thuộc thay vì chọn thanh dài nhất

Ví dụ:

```text
HTML document
   ├── CSS → render
   │
   ├── JS → data fetch → DOM của nội dung chính → render
   │
   └── image → decode → paint
```

Muốn sửa LCP, xác định **đường dẫn dữ liệu và công việc làm LCP chờ**. Không sửa request thứ ba chỉ vì nó dài nhất.

### 23.2. Hai dạng chậm khác nhau

- **Chậm do request tự lâu:** TTFB/downloading dài.
- **Chậm do dependency:** request bắt đầu trễ vì phải chờ thứ khác.

Một biện pháp như preload có thể giúp dạng thứ hai. Nén file hoặc tối ưu server có thể giúp dạng thứ nhất. Cả hai cần đo xác nhận.

## 24. Phân tích TTFB tài liệu và chuỗi redirect

Navigation request có thể đi qua:

```text
http://example.org
     ↓ 301/308
https://example.org
     ↓ 302
https://example.org/vi
     ↓ 200 HTML
```

Mỗi redirect có thể bổ sung request, độ trễ kết nối và xử lý server.

### 24.1. Nhìn đủ redirect chain

Bật Preserve log hoặc xem redirect trong Headers/Timing. Đừng chỉ xem request HTML cuối cùng và cho rằng “TTFB trang là 120 ms” nếu trước đó đã mất 400 ms qua redirects.

### 24.2. Tối ưu redirect có hiệu quả khi nào?

- Link nội bộ trỏ thẳng tới URL đích canonical.
- HTTP → HTTPS được xử lý hợp lý; người dùng thường cần truy cập trực tiếp HTTPS.
- Tránh nhiều lớp chuyển ngôn ngữ/đăng nhập không cần thiết trước khi hiển thị nội dung công khai.

### 24.3. Lưu ý bảo mật

Không bỏ HTTPS, xác thực hoặc kiểm tra quyền chỉ để giảm một lần redirect. Tối ưu phù hợp là **thiết kế URL/luồng an toàn và trực tiếp hơn**, không giảm bảo vệ cần thiết.

### 24.4. Server Timing

Máy chủ có thể gửi thông tin đo:

```http
Server-Timing: db;dur=45, app;dur=90
```

DevTools có thể hiển thị. Các giá trị được **server khai báo**, không phải browser tự biết chắc mọi công việc bên trong. Cần xác định metric đáng tin và cách ghi log phía server.

## 25. So sánh băng thông, kích thước nén và giải nén

Trong Network, bạn có thể thấy dữ liệu **Transferred** nhỏ hơn **Resource Size** hoặc kích thước nội dung sau giải nén.

Ví dụ một CSS:

- Kích thước thô: 180 KiB.
- Truyền nén: 40 KiB.
- Browser nhận, giải nén, parse để áp dụng.

### 25.1. Nén giảm byte, không xóa CPU

Gzip/Brotli có thể giảm dữ liệu tải. Nhưng browser vẫn cần giải nén và xử lý tài nguyên; với JavaScript lớn, parse/execute có thể tiếp tục là nút thắt.

### 25.2. Kiểm tra header

```http
Content-Encoding: br
Content-Type: text/css
```

`Content-Encoding` cho biết phản hồi được mã hóa/nén theo cách nào. Không suy rằng response không có header này **luôn** thiếu tối ưu trong mọi trường hợp; tài nguyên có thể đã nén ở định dạng như ảnh.

### 25.3. Hình ảnh không phải cứ gzip là tốt

Định dạng JPEG/PNG/WebP/AVIF có cơ chế nén riêng. Nên chọn định dạng và độ phân giải phù hợp thay vì áp dụng suy nghĩ “mọi tệp cần nén gzip thêm”.

### 25.4. Kích thước nội dung khác tải mạng

Nếu một tệp 400 KiB từ disk cache, kích thước tài nguyên vẫn có thể là 400 KiB nhưng byte truyền **cho lần tải hiện tại** gần như không có. Cần phân biệt hai số khi tính tiết kiệm.

## 26. Resource Timing API: quan sát bổ sung bằng JavaScript

DevTools thuận tiện cho điều tra thủ công. Nếu cần ghi nhận số liệu trên trình duyệt thử nghiệm, có thể dùng Performance Timeline.

### 26.1. Lấy các resource entry

```js
const resources = performance.getEntriesByType("resource");

for (const entry of resources) {
  console.log({
    name: entry.name,
    initiatorType: entry.initiatorType,
    startTime: entry.startTime,
    duration: entry.duration,
    transferSize: entry.transferSize,
    encodedBodySize: entry.encodedBodySize,
    decodedBodySize: entry.decodedBodySize
  });
}
```

Ý nghĩa khái quát:

- `startTime`: thời điểm entry bắt đầu so với time origin.
- `duration`: tổng khoảng thời gian của entry.
- `transferSize`: số byte truyền theo định nghĩa API, có thể bao gồm headers.
- `encodedBodySize`: kích thước body ở dạng mã hóa.
- `decodedBodySize`: kích thước body sau giải mã.

### 26.2. `transferSize === 0` có phải chắc chắn cache hit?

**Không.** Với tài nguyên cross-origin không có quyền công bố timing đầy đủ, các thuộc tính chi tiết có thể bị giới hạn và trả 0. Một số trạng thái hoặc API hỗ trợ khác cũng cần được xem xét.

Muốn kết luận cache hit, cần đối chiếu **origin, Timing-Allow-Origin, DevTools, response** và các điều kiện khác.

### 26.3. Resource Timing không bao gồm document navigation như resource thường

Để xem document navigation:

```js
const nav = performance.getEntriesByType("navigation")[0];

if (nav) {
  console.log({
    type: nav.type,
    duration: nav.duration,
    responseStart: nav.responseStart,
    responseEnd: nav.responseEnd,
    domContentLoadedEventEnd: nav.domContentLoadedEventEnd,
    loadEventEnd: nav.loadEventEnd
  });
}
```

Các giá trị tương đối với time origin theo định nghĩa Performance API. Khi cần tính TTFB, phải chọn đúng mốc và cân nhắc redirect/connection/service worker/prerender theo metric định sử dụng.

### 26.4. Phân tích pha trên ResourceTiming entry

```js
function summarizeResourceTiming(entry) {
  return {
    name: entry.name,
    lookupMs: Math.max(0, entry.domainLookupEnd - entry.domainLookupStart),
    connectMs: Math.max(0, entry.connectEnd - entry.connectStart),
    responseWaitMs: Math.max(0, entry.responseStart - entry.requestStart),
    downloadMs: Math.max(0, entry.responseEnd - entry.responseStart),
    totalMs: entry.duration
  };
}

const entries = performance.getEntriesByType("resource");

console.table(entries.map(summarizeResourceTiming));
```

**Hạn chế quan trọng:**

- `connectMs` có thể bao gồm việc thiết lập TLS trong cùng khoảng; không tự cộng thêm TLS vào tổng.
- `responseWaitMs` chỉ là một khoảng tính từ requestStart tới responseStart theo API, không thể dùng cho mọi mô hình server.
- Timing cross-origin có thể bị làm trống/giới hạn.
- Các pha **chồng nhau hoặc bằng 0**; bảng này không bảo đảm tổng các cột bằng `duration`.
- Với connection reuse, các mốc DNS/connect có thể không có ý nghĩa giống lần tạo kết nối mới.

### 26.5. Giới hạn bộ đệm và số liệu thực tế

Performance Timeline có giới hạn kích thước buffer. Một trang tải nhiều resource hoặc dùng API đo chuyên biệt cần quản lý buffer/observer phù hợp. Không mặc định `getEntriesByType("resource")` luôn chứa **mọi request đã từng xảy ra**.

### 26.6. Không ghi PII

URL tài nguyên có thể chứa query chứa email, token hoặc mã đơn hàng. Không gửi toàn bộ `entry.name` của trang sản xuất vào analytics nếu chưa có quy tắc xóa/ẩn thông tin nhạy cảm.

## 27. Cross-origin timing và `Timing-Allow-Origin`

Theo các chính sách bảo mật web, browser có thể hạn chế các thông số timing chi tiết của resource từ origin khác.

Máy chủ tài nguyên có thể cho phép công bố timing bằng header phù hợp:

```http
Timing-Allow-Origin: https://learn.example.org
```

Điều này liên quan **việc phơi bày số liệu timing** cho ứng dụng, không tự cho phép fetch tài nguyên tùy ý nếu CORS không đáp ứng.

### 27.1. CORS và Timing-Allow-Origin không cùng mục đích

- **CORS**: các quy tắc cho phép script đọc response cross-origin theo những điều kiện cụ thể.
- **Timing-Allow-Origin**: kiểm soát việc phơi bày các mốc Resource Timing chi tiết cho cross-origin resource.

Đừng chỉ gắn một header rồi cho rằng header kia không còn cần.

### 27.2. Bảo vệ dữ liệu

Không mở rộng `Timing-Allow-Origin: *` một cách tùy tiện cho nguồn nhạy cảm mà chưa đánh giá khả năng rò rỉ thông tin qua timing. Giữ chính sách nhất quán với mục tiêu bảo mật.

## 28. Service Worker: vì sao waterfall nhìn khác?

Một Service Worker có thể quản lý request:

```text
Trang yêu cầu /css/site.css
            │
            ▼
Service Worker fetch event
        ┌───┴───────────┐
        │               │
   Cache Storage     Network fetch
        │               │
        ▼               ▼
   Cached Response   Server Response
        └───────┬───────┘
                ▼
           Browser nhận
```

### 28.1. Không nhầm cache do SW với HTTP cache

Một response `from ServiceWorker` không cho biết:

- Nó chắc chắn từ cache đĩa của HTTP.
- Không có request backend.
- Nội dung luôn mới.
- Không có xử lý JavaScript trong SW.

SW có thể tự chọn cache-first, network-first, stale-while-revalidate hoặc một chiến lược khác.

### 28.2. Thử bypass SW có kiểm soát

DevTools có thể cung cấp **Bypass for network** trong mục Service Workers. Dùng để so sánh:

- Lượt có SW kiểm soát.
- Lượt bypass SW.
- Lượt Disable cache với SW vẫn hoạt động, nếu muốn hiểu sự khác nhau.

Ghi rõ mỗi lần thử. Không kết luận “bật Disable cache là tất cả cache đều bị bỏ qua”.

### 28.3. Offline là một tình huống kiểm thử khác

Nếu trang vẫn hiển thị offline, có thể do SW hoặc bfcache/khả năng hiển thị hiện có. Hãy kiểm tra chính sách lưu cache và nội dung offline rõ ràng, không đoán từ một lần bấm Back.

## 29. HAR: lưu waterfall để so sánh, nhưng có nguy cơ lộ dữ liệu

DevTools có thể cho phép **Export HAR** để lưu danh sách request, timing, headers và thông tin liên quan.

### 29.1. HAR có ích khi nào?

- So sánh hai lần tải trang.
- Gửi thông tin cho nhóm vận hành.
- Tái hiện chuỗi redirect.
- Xác minh phân bố thời gian chờ/tải của một nhóm request.
- Lưu dữ liệu thử nghiệm để phân tích.

### 29.2. Cẩn trọng với nội dung nhạy cảm

HAR có thể chứa:

- URL query chứa dữ liệu cá nhân.
- Headers như Authorization/cookie theo chế độ export.
- Form payload.
- Thông tin tài khoản hoặc response body.
- Đường dẫn nội bộ và metadata hệ thống.

**Không chia sẻ HAR thô lên kênh công khai**. Hãy xuất từ môi trường thử, dùng dữ liệu giả và loại bỏ bí mật trước khi gửi.

### 29.3. HAR không thay toàn bộ Performance trace

HAR chủ yếu mô tả hoạt động mạng; nó không cho bạn mọi long task, event handling, layout và paint của trang. Khi vấn đề nằm ở CPU, cần thu Performance trace thích hợp.

## 30. Bài toán tổng hợp: giảm thời gian chờ của một trang học

Giả sử nhóm đo một trang kiến thức HTML trên mạng hạn chế:

| Tài nguyên | Bắt đầu | Kết thúc | Nhận xét |
| --- | ---: | ---: | --- |
| `/lesson` HTML | 0 ms | 650 ms | TTFB 480 ms |
| `/css/site.css` | 580 ms | 880 ms | CSS cần cho đầu trang |
| `/js/app.mjs` | 620 ms | 1.050 ms | Khởi tạo giao diện |
| `/api/lesson-data` | 1.100 ms | 1.800 ms | Chỉ bắt đầu sau JS |
| `/images/hero.webp` | 1.850 ms | 2.350 ms | Ảnh tạo từ dữ liệu API |
| LCP đo được | — | 2.700 ms | Giả định kết quả đo |

### 30.1. Vấn đề chính

Dữ liệu cho thấy chuỗi:

```text
HTML → app.mjs → API → JS tạo ảnh hero → request hero → paint
```

Ảnh không chỉ có thời gian tải 500 ms, mà còn **được phát hiện rất muộn**.

### 30.2. Đề xuất dựa trên HTML

Nếu ảnh hero và tiêu đề có thể xác định từ server:

```html
<main>
  <h1>Tìm hiểu cấu trúc HTML</h1>
  <p>
    Các phần tử ngữ nghĩa giúp tài liệu có cấu trúc
    rõ ràng và dễ tiếp cận.
  </p>

  <img
    src="/images/hero.webp"
    width="960"
    height="540"
    fetchpriority="high"
    alt="Sơ đồ từ tài liệu HTML đến cây DOM">
</main>
```

Browser có thể phát hiện ảnh từ HTML sớm hơn, ngay cả khi JS chưa chạy.

### 30.3. Đề xuất với JS và CSS

- Nếu `app.mjs` không cần chặn parsing, dùng module/defer phù hợp.
- Kiểm tra CSS có các `@import` gây chuỗi phụ thuộc không.
- Giữ nội dung học tập trong HTML nguồn khi khả thi.
- Không gửi request API chỉ để lấy lại đoạn văn tĩnh đã biết tại server.
- Không tăng Priority High cho mọi ảnh không cần thiết.

### 30.4. TTFB HTML cao cũng cần điều tra

480 ms TTFB không tự nói nguyên nhân, nhưng đáng điều tra riêng:

- CDN cache hit/miss.
- Độ trễ máy chủ.
- Server Timing.
- Redirect.
- Network RTT.

### 30.5. Khi thay đổi, điều gì phải được đo?

- Ảnh có bắt đầu request sớm hơn không?
- LCP có giảm trong nhiều lần đo không?
- Tổng transfer bytes có tăng bất thường không?
- INP/CPU trang nguồn có bị ảnh hưởng không?
- Trang vẫn đọc và điều hướng được khi JS/API lỗi không?

Một tối ưu có ích phải cải thiện **trải nghiệm thật**, không chỉ làm biểu đồ gọn hơn.

## 31. Trang HTML mẫu: tải đúng tài nguyên nhưng vẫn dùng được khi mạng lỗi

Ví dụ sau có:

- Nội dung cốt lõi trong HTML.
- CSS tách tệp nhưng HTML vẫn có thứ tự đọc đúng nếu CSS không tải.
- Một ảnh có kích thước và alt.
- Một ảnh phụ dưới trang có `loading="lazy"`.
- Một script nâng cao dùng `defer`, không cần để đọc nội dung chính.
- Form có hành động máy chủ thực để gửi khi JS không chạy (URL minh họa phải được triển khai).

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học cách tải tài nguyên | WEB_HTML</title>
  <meta
    name="description"
    content="Ví dụ waterfall, cache và tài nguyên của trang HTML.">

  <link rel="stylesheet" href="/assets/lesson.4be712.css">
  <script src="/assets/lesson.98af23.js" defer></script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng bài học">
      <a href="/">Trang chủ</a>
      <a href="/html">HTML</a>
      <a href="/html/resource-loading">Tải tài nguyên</a>
    </nav>
  </header>

  <main id="main">
    <h1>Network waterfall và cache</h1>

    <p>
      Network cho biết tài nguyên nào được yêu cầu và
      mất thời gian ở các pha nào. Cache có thể giúp
      giảm lượng dữ liệu phải tải lại.
    </p>

    <figure>
      <img
        src="/images/network-phases.webp"
        width="960"
        height="540"
        alt="Sơ đồ các pha của một yêu cầu mạng">

      <figcaption>
        Một request có thể gồm DNS, kết nối,
        chờ phản hồi và tải nội dung.
      </figcaption>
    </figure>

    <section aria-labelledby="check-title">
      <h2 id="check-title">Tự kiểm tra</h2>

      <form action="/bai-tap/network" method="post">
        <fieldset>
          <legend>
            Pha nào đo thời gian chờ byte phản hồi đầu tiên?
          </legend>

          <label>
            <input
              type="radio"
              name="answer"
              value="ttfb"
              required>
            Waiting (TTFB)
          </label>

          <label>
            <input
              type="radio"
              name="answer"
              value="download">
            Content Download
          </label>
        </fieldset>

        <button type="submit">Gửi câu trả lời</button>
      </form>
    </section>

    <section aria-labelledby="more-title">
      <h2 id="more-title">Tài liệu nâng cao</h2>
      <p>
        <a href="/html/caching">
          Tìm hiểu thêm về HTTP cache
        </a>.
      </p>

      <img
        src="/images/cache-architecture.webp"
        loading="lazy"
        width="800"
        height="500"
        alt="Sơ đồ các tầng browser cache, CDN và origin server">
    </section>
  </main>

  <footer>
    <p>Nội dung học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 31.1. Ý nghĩa với waterfall

- Stylesheet `/assets/lesson.4be712.css` có URL fingerprint; khi triển khai đúng có thể cache dài.
- Script với `defer` được tải mà không chặn parser như classic script đồng bộ.
- Ảnh đầu trang là đường dẫn trực tiếp trong HTML, dễ được phát hiện.
- Ảnh bên dưới dùng lazy-loading để giảm tải sớm khi phù hợp.
- Form có thể gửi bằng cơ chế HTML gốc, không cần JavaScript khởi tạo.

### 31.2. Giới hạn của ví dụ

- Các URL tệp và endpoint là minh họa, website thật phải triển khai.
- Form POST cần xử lý ở server và kiểm tra dữ liệu/CSRF khi phù hợp.
- CSS file phải thực sự định dạng focus, bố cục, responsive và trạng thái thích hợp; HTML vẫn có thứ tự ngữ nghĩa nếu CSS mất.
- Ảnh alt ngắn chỉ tóm tắt sơ đồ; nếu sơ đồ chứa số liệu quan trọng, cần mô tả chi tiết bên cạnh.
- Cache header được quyết định bởi **response server**, không tự sinh chỉ vì tên file có hash.
- Không có cam kết trang này đạt LCP hoặc byte mục tiêu nào nếu chưa đo.

## 32. Quy trình chẩn đoán từng bước cho một trang chậm

<details>
<summary>12 bước kiểm tra từ triệu chứng đến kiểm chứng</summary>

1. **Mô tả triệu chứng**: nội dung đầu trang chậm, chuyển trang chậm, ảnh trễ, thao tác giật hay tải lại tốn mạng?
2. **Đặt metric**: TTFB, LCP, INP, tải byte, số request, thời gian hoàn tất thao tác.
3. **Ghi môi trường**: URL, trình duyệt, viewport, mạng, thiết bị, cache, service worker, login state.
4. **Thu waterfall sạch**: mở Network trước reload, lựa chọn Preserve log/Disable cache có chủ đích.
5. **Xem document**: status, redirect, TTFB, download; HTML có đến sớm không?
6. **Xem initiator**: tài nguyên quan trọng được parser tìm thấy hay do script/API tạo muộn?
7. **Xem timing**: wait, queue, connect hay download là vấn đề chính?
8. **Xem cache**: response lấy từ mạng, 304, memory/disk hay service worker?
9. **Xem priority và byte**: ảnh/CSS/JS có được ưu tiên hợp lý và tải đúng biến thể không?
10. **Xem Performance**: liệu CPU/JS/render mới là nguyên nhân sau khi mạng đã xong?
11. **Thay một giả thuyết**: ví dụ đưa ảnh LCP từ JS sang HTML, sửa cache policy hoặc bỏ redirect dư.
12. **Đo lại nhiều lần**: so với đối chứng, cold/warm, mạng chậm, bàn phím, tài nguyên lỗi; ghi cả lợi ích và tác dụng phụ.

</details>

### 32.1. Tại sao chỉ thay một giả thuyết mỗi lần?

Nếu cùng lúc nén ảnh, đổi cache policy, thêm preload và chuyển script sang defer, kết quả có thể tốt hơn nhưng khó biết **yếu tố nào gây ra cải thiện** hoặc cải thiện nào gây tác dụng phụ.

Với bài học và thử nghiệm nhỏ, thay đổi từng yếu tố cho phép giải thích rõ mối liên hệ.

### 32.2. Khi nào cần dữ liệu thực tế thay vì chỉ kiểm thử tại máy?

Các vấn đề ở mạng di động, thiết bị CPU yếu, quãng đường mạng hoặc cache tầng CDN có thể không tái hiện đúng trên một laptop. Khi tác động đến người dùng thật, nên có dữ liệu hiện trường (RUM) được thu thập hợp lệ và phân nhóm theo thiết bị/kết nối, bên cạnh lab measurements.

## 33. Những sai lầm dễ mắc khi đọc Network

**“Thanh dài nhất chắc chắn làm trang chậm nhất.”** Không. Cần xét critical path và mốc người dùng quan tâm.

**“Cộng mọi thời lượng request là ra load time.”** Không. Request thường chạy chồng lấp.

**“Waiting = database server chậm.”** Không đủ bằng chứng. Nó gồm nhiều loại độ trễ trước byte đầu.

**“Stalled = server không phản hồi.”** Không. Request có thể chưa được gửi.

**“DNS không hiện nghĩa là trang không dùng DNS.”** Không. Kết quả có thể đã cache hoặc kết nối được tái sử dụng.

**“SSL phải cộng thêm vào Initial connection.”** Không nếu một pha đã nằm trong pha kia. Cần xem cách DevTools đo.

**“200 luôn là tải mới từ mạng.”** Không. Có thể response từ cache.

**“304 là cache hit không có network.”** Không. Thường đã có request điều kiện qua mạng.

**“no-cache nghĩa là không lưu response.”** Sai. Nó liên quan revalidation; `no-store` mới mang ý nghĩa không lưu.

**“max-age=3600 bảo đảm browser giữ file đúng một giờ.”** Không. Cache có thể bị loại và chính sách khác có thể can thiệp.

**“from disk cache nghĩa là JavaScript không cần parse/execute.”** Không. Cache chủ yếu loại chi phí tải response.

**“Bật Disable cache loại bỏ cả Service Worker và CDN cache.”** Không.

**“Có cache hit thì chắc chắn người dùng thấy dữ liệu mới nhất.”** Không. Cần xem freshness/policy và tính chất nội dung.

**“Mọi CSS đều chặn parser HTML.”** Không nói như vậy. CSS có thể chặn rendering và ảnh hưởng script trong điều kiện liên quan; parser và rendering là các công việc khác nhau.

**“defer và async giống nhau vì cùng tải không đồng bộ.”** Sai. Thời điểm thực thi và thứ tự khác.

**“Tài nguyên tải xong là đã được hiển thị.”** Không. Decode, JS, layout và paint vẫn có thể diễn ra sau.

**“Thấy request image trong Network nghĩa là <img> đã có trong DOM.”** Không nhất thiết; browser có thể phát hiện URL qua preload scanner hoặc cơ chế khác.

**“Preload mọi ảnh làm trang luôn nhanh hơn.”** Không. Có thể tải thừa hoặc cạnh tranh với tài nguyên quan trọng.

**“Priority High giúp mọi request nhanh lên.”** Không. Băng thông/CPU có giới hạn, tăng ưu tiên một tài nguyên có thể làm tài nguyên khác chậm đi.

**“Hard reload phản ánh trải nghiệm người dùng bình thường.”** Không. Nó cố ý thay điều kiện cache.

**“Cache Storage và HTTP cache là một.”** Không. Service Worker có thể dùng Cache Storage riêng.

**“Bfcache là một lần tải mới bằng HTTP cache.”** Không. Có thể khôi phục trạng thái cả document.

**“transferSize bằng 0 chắc chắn là cache hit.”** Không. Resource Timing cross-origin có thể bị giới hạn.

**“LCP là lúc mọi ảnh và script đã tải.”** Không. Nó là metric về mốc paint nội dung lớn nhất theo định nghĩa, không phải tổng kết tất cả request.

**“Chỉ cần Network screenshot là có thể debug long task.”** Không. Cần Performance trace cho CPU/render.

**“HAR an toàn để chia sẻ vì chỉ có timing.”** Sai. HAR có thể chứa cookie, URL, header, payload hoặc dữ liệu cá nhân.

**“Tối ưu byte có thể thay thế HTML có ngữ nghĩa.”** Không. Khả năng đọc và thao tác vẫn cần heading, label, alt và đường sử dụng cơ bản.

## 34. Bài tập thực hành

### Bài 1: Đọc waterfall cơ bản

Cho ba request trên cùng trục thời gian:

| Request | Bắt đầu | Kết thúc |
| --- | ---: | ---: |
| HTML | 0 ms | 400 ms |
| CSS | 250 ms | 650 ms |
| Ảnh | 450 ms | 950 ms |

1. Thời lượng mỗi request là bao nhiêu?
2. Tổng thời lượng từng request cộng lại là bao nhiêu?
3. Từ 0 ms tới khi request cuối hoàn thành là bao nhiêu?
4. Vì sao không được coi tổng câu 2 là thời gian trang?

### Bài 2: TTFB và download

Request A có Waiting 420 ms, Download 35 ms, các pha khác 45 ms. Request B có Waiting 70 ms, Download 380 ms, các pha khác 50 ms.

Tính tổng trong **mô hình giả định các pha không chồng lấp** và nêu hướng điều tra khác nhau cho A/B.

### Bài 3: Phân biệt Cache-Control

Giải thích sự khác nhau giữa:

```http
Cache-Control: no-cache
```

và:

```http
Cache-Control: no-store
```

Tại sao cái đầu có thể dẫn tới 304?

### Bài 4: Conditional request

Server trả:

```http
ETag: "bundle-v5"
Cache-Control: no-cache
```

Viết request header client có thể gửi khi revalidate và status code server có thể trả nếu response không đổi. 304 giúp tiết kiệm cái gì và vẫn mất cái gì?

### Bài 5: Chọn ảnh hero

Một ảnh đầu trang tải muộn vì nó chỉ được tạo sau khi `fetch("/api/content")` hoàn tất. Hãy nêu hai cải tiến tại HTML/server và một rủi ro của việc preload URL không khớp biến thể ảnh thực tế.

### Bài 6: Cache experiment

Lập ba lượt thử:

1. Không dùng HTTP cache ở DevTools.
2. Warm cache.
3. Hard reload.

Nêu điều kiện phải ghi, hai chỉ số mạng và một chỉ số trải nghiệm phải quan sát.

### Bài 7: Các pha chồng lấp

DevTools báo:

- Initial connection: 100 ms.
- SSL: 65 ms, là một phần của Initial connection.
- Waiting: 180 ms.
- Download: 70 ms.
- Các pha khác không đáng kể.

Tổng thời gian theo mô hình này có phải `100 + 65 + 180 + 70 = 415 ms` không? Tại sao?

### Bài 8: 304 so với disk cache

So sánh một request CSS `304` với một request CSS `from disk cache` trong cùng điều kiện hợp lý. Cả hai còn phải làm việc gì trước khi CSS có tác dụng với trang?

### Bài 9: Service Worker

Một request API báo `from ServiceWorker`. Hãy nêu ít nhất ba khả năng Service Worker đã làm và một cách kiểm tra xem nó có đang trả response từ Cache Storage hay không.

### Bài 10: Resource Timing

Một resource entry có `startTime = 200` và `responseEnd = 900` (ms từ time origin). Hãy tính khoảng thời gian từ start đến responseEnd. Vì sao `transferSize === 0` không đủ để kết luận cache hit?

### Bài 11: Script ở `head`

Cho:

```html
<head>
  <script src="/js/app.js"></script>
</head>
<body>
  <h1>Trang bài học</h1>
</body>
```

Nếu script không cần thực thi trước khi parser tạo body, hãy nêu cách thay phù hợp, đồng thời giải thích vì sao `async` không phải thay thế tương đương trong mọi trường hợp.

### Bài 12: Redirect chain

Một lần điều hướng:

- Redirect A: 120 ms.
- Redirect B: 180 ms.
- Response document cuối: 400 ms.

Giả sử không có pha chồng lấp giữa các request tuần tự. Tổng thời gian từ đầu tới khi nhận xong document cuối là bao nhiêu? Vì sao chỉ đọc thời gian request cuối có thể gây nhầm?

### Bài 13: Byte tiết kiệm nhờ cache

Trang có ba asset:

| Asset | Chuyển khi cold | Chuyển khi warm |
| --- | ---: | ---: |
| CSS | 80 KiB | 0 KiB |
| JS | 350 KiB | 0 KiB |
| Ảnh | 600 KiB | 30 KiB |

Tính tổng cold, tổng warm và mức giảm byte. Nêu giả định khi dùng hai lượt này để báo cáo cải thiện.

### Bài 14: Tìm critical path

Trang có analytics.js tải xong ở 2.200 ms, hero.webp tải xong 1.100 ms, nhưng LCP xuất hiện 1.650 ms. Có được kết luận analytics.js gây ra LCP 1.650 ms chỉ vì thanh của nó dài nhất không? Cần xem thêm dữ liệu gì?

### Bài 15: Cache dài và fingerprint

Một file `/assets/app.js` có `Cache-Control: public,max-age=31536000,immutable` nhưng nội dung file thay đổi mỗi tuần mà URL không đổi.

Nêu rủi ro và sửa chính sách phát hành. Vì sao HTML thường cần chính sách khác?

### Bài 16: Bài tổng hợp theo bảng số liệu

Một trang có log giả định:

| Request | Initiator | Start | End | Size transferred |
| --- | --- | ---: | ---: | ---: |
| `/lesson` | navigation | 0 | 600 ms | 35 KiB |
| `/css/site.css` | parser | 530 | 920 ms | 55 KiB |
| `/js/app.mjs` | parser | 550 | 1.100 ms | 280 KiB |
| `/api/content` | script | 1.180 | 1.750 ms | 18 KiB |
| `/images/hero.webp` | script | 1.830 | 2.300 ms | 440 KiB |

1. Request nào bắt đầu muộn nhất và vì sao khả dĩ?
2. Tính thời lượng từng request.
3. Vẽ một chuỗi phụ thuộc khả dĩ.
4. Nêu ba cải tiến có thể kiểm thử.
5. Nêu hai điều cần đo ngoài Network để xác định cải thiện.

### Bài 17: Kiểm tra khả năng tiếp cận khi chặn ảnh/CSS/JS

Thiết kế một checklist tối thiểu sáu bước để xác định trang vẫn đọc và gửi biểu mẫu được khi:

- Ảnh lỗi.
- CSS lỗi.
- JavaScript lỗi.
- Mạng rất chậm.

### Bài 18: HAR và quyền riêng tư

Nhóm hỗ trợ yêu cầu HAR của trang đăng nhập sản xuất để điều tra redirect chậm. Hãy nêu nguy cơ khi chia sẻ và đề xuất một quy trình an toàn hơn.

## 35. Đáp án tham khảo

### Đáp án bài 1

Thời lượng:

- HTML: `400 - 0 = 400 ms`.
- CSS: `650 - 250 = 400 ms`.
- Ảnh: `950 - 450 = 500 ms`.

Tổng thời lượng từng request: `400 + 400 + 500 = 1.300 ms`.

Khoảng từ bắt đầu tới request cuối hoàn tất: **950 ms**.

Không được lấy 1.300 ms làm thời gian trang vì các request chồng lấp từ 250–400 ms và 450–650 ms, còn thời điểm trang hiển thị thực tế có thể khác mốc request cuối.

### Đáp án bài 2

Theo giả định các pha không chồng:

- A: `420 + 35 + 45 = 500 ms`.
- B: `70 + 380 + 50 = 500 ms`.

A nên điều tra **TTFB** và nguyên nhân chờ byte đầu: RTT, server/CDN và backend. B nên điều tra **body transfer**: byte, băng thông, nén, định dạng và streaming. Chưa thể kết luận cụ thể chỉ từ hai con số.

### Đáp án bài 3

`no-cache` cho phép lưu nhưng yêu cầu revalidation trước khi dùng; client có thể gửi conditional request bằng `If-None-Match`/`If-Modified-Since` rồi nhận 304 nếu không đổi.

`no-store` yêu cầu không lưu response theo chính sách. Hai chỉ thị không tương đương.

### Đáp án bài 4

Ví dụ:

```http
GET /assets/app.css HTTP/1.1
If-None-Match: "bundle-v5"
```

Nếu vẫn phù hợp, server có thể trả **304 Not Modified**. Client tiết kiệm tải lại **body CSS**, nhưng vẫn trả chi phí **request và network round trip** (trừ những ngoại lệ/điều kiện đặc biệt).

### Đáp án bài 5

Hai hướng cải tiến:

1. Render URL ảnh trực tiếp trong `<img src>` của HTML server để parser phát hiện sớm.
2. Nếu ảnh thực sự được dùng sớm nhưng phát hiện muộn, kiểm tra preload phù hợp hoặc điều chỉnh đường dẫn phụ thuộc dữ liệu.

Nếu preload một URL 960w trong khi `srcset` chọn bản 480w, browser có thể phải tải **hai biến thể**, gây byte thừa. Nên kiểm tra Network sau khi đổi.

### Đáp án bài 6

- Lượt A: bật Disable cache, reload, ghi “DevTools open”.
- Lượt B: tắt Disable cache, tạo điều kiện lấp đầy cache, sau đó điều hướng/reload thử đúng kiểu.
- Lượt C: dùng Hard Reload và ghi chi tiết hành động.

Ghi browser, viewport, mạng throttling, trạng thái Service Worker, login/cookie, URL và thời điểm.

Hai chỉ số mạng: transfer bytes và số request/revalidation (hoặc TTFB). Một chỉ số trải nghiệm: LCP hay thời gian tới nội dung hữu ích.

### Đáp án bài 7

Không. Vì SSL 65 ms đã nằm trong Initial connection 100 ms, tổng không thể cộng thêm cả hai.

Theo giả định không có pha khác, thời gian hợp lý là:

\[
100+180+70=350\text{ ms}
\]

**Không** phải 415 ms.

### Đáp án bài 8

Với 304, client đã gửi một conditional request qua mạng và dùng lại body lưu. Với disk cache hit còn fresh, thường có thể lấy body trực tiếp mà không cần revalidation trong request ấy.

Cả hai còn cần browser **đọc, parse và áp dụng CSS** để render trang; có thể cần layout/repaint.

### Đáp án bài 9

Service Worker có thể:

1. Trả response từ Cache Storage.
2. Gọi `fetch()` tới network rồi chuyển response.
3. Kết hợp trả cache trước và cập nhật network sau.
4. Tạo response tùy chỉnh.

Dùng DevTools → Application → Service Workers/Cache Storage, quan sát script SW và so sánh khi bypass SW trong môi trường test. Không suy từ nhãn `from ServiceWorker` rằng backend không nhận request.

### Đáp án bài 10

\[
900-200=700\text{ ms}
\]

`transferSize=0` có thể phản ánh cache nhưng cũng có thể do **giới hạn Resource Timing trên cross-origin** hoặc điều kiện khác; cần xem headers/Timing-Allow-Origin, Network và trạng thái cache.

### Đáp án bài 11

Có thể dùng:

```html
<head>
  <script src="/js/app.js" defer></script>
</head>
```

`defer` trên classic external script phù hợp khi cần DOM sau parsing theo các quy tắc thực thi. `async` có thể thực thi ngay khi tải xong, **không bảo đảm thứ tự hoặc DOM phía sau đã sẵn sàng**.

### Đáp án bài 12

Theo giả định tuần tự:

\[
120+180+400=700\text{ ms}
\]

Nếu chỉ nhìn request cuối **400 ms**, bạn bỏ qua **300 ms** redirect trước đó. Trong thực tế, kiểm tra chain và các mốc timing thay vì cộng sai những pha chồng lấp.

### Đáp án bài 13

Cold:

\[
80+350+600=1\,030\text{ KiB}
\]

Warm:

\[
0+0+30=30\text{ KiB}
\]

Giảm:

\[
1\,030-30=1\,000\text{ KiB}
\]

Tỷ lệ giảm:

\[
1\,000/1\,030\approx97.1\%
\]

Đây là giảm **byte chuyển cho ba asset trong bảng**, không đồng nghĩa trang toàn bộ nhanh hơn 97,1%. Phải giữ các điều kiện đo tương đương và kiểm tra xem có request khác thay đổi không.

### Đáp án bài 14

Không. Analytics kết thúc sau LCP chưa đủ chứng minh nó gây ra LCP. Cần xem:

- Hero có phải phần tử LCP thật không?
- Khi nào request hero bắt đầu và kết thúc?
- Có long task từ analytics trước thời điểm LCP không?
- CPU/render main thread có bị chặn không?
- CSS/font/layout có làm paint trễ không?
- Performance trace có thể hiện dependency không?

Một script có thể ảnh hưởng LCP qua CPU, nhưng phải có bằng chứng.

### Đáp án bài 15

Cache dài kèm immutable nhưng URL không đổi có thể khiến client giữ **bản JS cũ** sau khi server đã thay nội dung.

Nên:

1. Tạo tên asset có content hash như `app.98af23.js`.
2. Khi thay JS, thay URL trong HTML mới.
3. Chỉ dùng cache dài/immutable cho file thật sự bất biến theo URL.
4. Đặt HTML ở chính sách ngắn hoặc revalidation phù hợp để nhận tham chiếu tới asset mới.

### Đáp án bài 16

1. Request bắt đầu muộn nhất: `/images/hero.webp` ở 1.830 ms. Vì initiator là script, URL ảnh có thể chỉ xuất hiện sau JS/API.
2. Thời lượng:
   - HTML: `600 ms`.
   - CSS: `920 − 530 = 390 ms`.
   - JS: `1.100 − 550 = 550 ms`.
   - API: `1.750 − 1.180 = 570 ms`.
   - Hero: `2.300 − 1.830 = 470 ms`.
3. Chuỗi khả dĩ: HTML → JS → API → script chèn ảnh → ảnh.
4. Ba cải tiến:
   - Render nội dung/URL hero trong HTML nếu server biết.
   - Đo TTFB HTML và giảm chậm ở server/redirect nếu có.
   - Kiểm tra ảnh đúng kích thước/định dạng, `srcset` và mức ưu tiên.
5. Đo ngoài Network: LCP và main-thread CPU/INP; kiểm thử khi JS lỗi xem nội dung chính còn không.

### Đáp án bài 17

Checklist:

1. Chặn ảnh, kiểm tra alt và mô tả bằng chữ.
2. Chặn CSS, kiểm tra thứ tự DOM, heading, label và khả năng đọc.
3. Chặn JS, kiểm tra nội dung chính và liên kết vẫn có.
4. Kiểm tra form có `action`/`method` hoạt động với máy chủ.
5. Dùng Tab/Shift+Tab và Enter/Space qua các điều khiển.
6. Throttle mạng, kiểm tra nội dung đầu trang xuất hiện trước khi tài nguyên phụ hoàn tất.
7. Kiểm tra focus hiển thị và không có nút JS chết.
8. Dùng trình đọc màn hình trong môi trường hỗ trợ để kiểm tra tên, role và trạng thái.
9. Xác nhận máy chủ trả lỗi rõ khi submit thất bại.

### Đáp án bài 18

HAR có thể chứa URL, cookie, authorization headers, form payload, response và dữ liệu tài khoản. Không gửi HAR thô từ sản xuất cho người không có thẩm quyền hoặc lên kênh công khai.

Phương án an toàn:

1. Tái hiện trên môi trường thử với dữ liệu giả.
2. Nếu bắt buộc dùng production, xác định phạm vi request tối thiểu cần thu.
3. Dùng chế độ export đã loại bỏ thông tin nhạy cảm nếu có, kiểm tra thủ công các trường còn lại.
4. Ẩn cookie, token, ID, email, payload và query chứa bí mật.
5. Chia sẻ qua kênh nội bộ được kiểm soát và hạn chế thời gian lưu.
6. Nếu chưa thể bảo đảm loại bỏ bí mật, chỉ chia sẻ **số liệu tổng hợp/timing đã làm sạch**.

## 36. Checklist trước khi xuất bản và trước khi tối ưu

1. **Trang nguồn:** HTML có doctype, lang, title, heading và cấu trúc nội dung đúng?
2. **Tái lập:** đã ghi URL, trình duyệt, viewport, kết nối và trạng thái cache?
3. **Network:** DevTools mở trước reload, đủ log cần thiết?
4. **Preserve log:** đã bật khi cần theo dõi điều hướng/redirect?
5. **Disable cache:** đã ghi bật/tắt và ý nghĩa của nó?
6. **Request list:** đã xác định HTML, CSS, JS, ảnh, font, fetch và third-party requests?
7. **Waterfall:** đã xem request bắt đầu muộn hay bản thân request lâu?
8. **Queueing/Stalled:** không quy sai cho server khi chưa có bằng chứng?
9. **DNS/connect/TLS:** có phân biệt lần kết nối mới với reuse?
10. **Pha chồng lấp:** không cộng SSL hai lần nếu nằm trong Initial connection?
11. **TTFB:** đã kiểm tra response wait, redirects, CDN/server timing khi cần?
12. **Download:** đã so transferred vs content size, compression và streaming?
13. **Initiator:** biết parser, script, preload hay redirect gây request?
14. **Dependency:** biết tài nguyên nào phải chờ tài nguyên khác?
15. **Critical path:** đã xác định tài nguyên ảnh hưởng LCP/nội dung quan trọng?
16. **Priority:** không tăng high cho mọi request?
17. **CSS:** có tránh tầng `@import` không cần thiết và xử lý font phù hợp?
18. **JS:** có dùng defer/async/module theo phụ thuộc và thời điểm thực thi?
19. **Ảnh:** có `alt`, kích thước, `srcset`/`sizes` và lazy-loading đúng vị trí?
20. **Preload:** có tránh tải hai biến thể/trùng request và đo LCP sau đổi?
21. **Cache header:** đã kiểm tra Cache-Control, ETag, Last-Modified và Vary?
22. **304:** không coi revalidation là zero-network?
23. **No-cache/no-store:** có phân biệt lưu và kiểm tra lại?
24. **Fingerprint:** cache dài chỉ cho asset bất biến theo URL?
25. **Dữ liệu cá nhân:** không gắn `public` tùy tiện cho response riêng tư?
26. **Service Worker:** có biết SW có đang kiểm soát request không?
27. **CDN:** có phân biệt browser hit với CDN/server hit?
28. **bfcache:** không coi Back navigation luôn là một document request mới?
29. **Resource Timing:** có xét TAO, cache, buffer limit và zeroed fields?
30. **Cross-origin:** không suy response cho phép đọc từ một timing header?
31. **CPU:** đã xem Performance khi network xong mà trang vẫn chậm?
32. **DOMContentLoaded/load:** không đồng nhất với LCP/INP?
33. **Lab vs field:** có so sánh trên thiết bị/mạng thực tế đủ đại diện?
34. **Nhiều lần đo:** không kết luận chỉ từ một screenshot waterfall?
35. **Đo lại:** thay một giả thuyết rồi xác minh thay đổi tác động đúng metric?
36. **Bàn phím:** focus, Tab và phím kích hoạt hoạt động khi CSS/JS lỗi?
37. **Tương đương chữ:** nội dung hình ảnh quan trọng không chỉ nằm trong ảnh?
38. **Form:** có nhãn, action/method, validation và xử lý lỗi tại máy chủ?
39. **Nội dung sớm:** người dùng đọc được HTML nền tảng khi JS/API chậm?
40. **Dữ liệu đo:** không xuất HAR hoặc URL timing chứa bí mật ra ngoài?
41. **Hậu quả tối ưu:** tổng byte/CPU/bộ nhớ và hoạt động trang nguồn không xấu đi?
42. **Tài liệu hóa:** kết luận có chỉ ra bằng chứng Timing/Headers/Performance, không chỉ cảm giác?

## 37. Tài liệu tham khảo

- **Chrome for Developers — Inspect network activity:** https://developer.chrome.com/docs/devtools/network
- **Chrome for Developers — Network features reference:** https://developer.chrome.com/docs/devtools/network/reference
- **MDN — HTTP caching:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- **MDN — Cache-Control response header:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control
- **MDN — ETag response header:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag
- **MDN — Last-Modified header:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Last-Modified
- **MDN — PerformanceResourceTiming:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming
- **MDN — PerformanceNavigationTiming:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming
- **MDN — Timing-Allow-Origin:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Timing-Allow-Origin
- **MDN — HTML `<link>` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link
- **MDN — HTML `<script>` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script
- **MDN — Responsive images:** https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images
- **web.dev — Optimize Largest Contentful Paint:** https://web.dev/articles/optimize-lcp
- **web.dev — Back/forward cache:** https://web.dev/articles/bfcache

Tên một số tab/cột DevTools, chính sách tải ưu tiên và cách hiển thị cache có thể thay đổi giữa phiên bản và trình duyệt. Khi áp dụng vào sản phẩm thật, cần đối chiếu tài liệu công cụ hiện hành và kiểm tra trên tổ hợp thiết bị/người dùng mục tiêu. Các con số timing và kích thước trong bài **chỉ là dữ liệu luyện tập**, không phải benchmark hay giới hạn chính thức của nền tảng.

**Ghi nhớ:** Network waterfall cho biết **request nào bắt đầu khi nào, chờ ở đâu và tải bao nhiêu dữ liệu**; nó không tự nói toàn bộ công việc CPU hoặc thời điểm người dùng nhìn thấy trang. HTTP cache có thể giảm network, `304` giúp dùng lại body nhưng vẫn phải revalidate, còn memory/disk cache, CDN, Service Worker và bfcache là những cơ chế khác nhau. Hãy so sánh cold/warm có kiểm soát, xét cả `Initiator`, `Timing`, `Priority` và các mốc trải nghiệm, rồi sửa nguyên nhân thật: server wait, resource discovery, byte quá lớn, phụ thuộc JS/CSS hoặc chính sách cache. Cuối cùng, tối ưu phải giữ cấu trúc HTML có ngữ nghĩa và đường thao tác gốc để nội dung vẫn dễ đọc, dễ truy cập khi mạng chậm hoặc một tài nguyên phụ thất bại.
