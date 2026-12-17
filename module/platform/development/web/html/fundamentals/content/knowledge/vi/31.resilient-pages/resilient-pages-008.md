# Kiểm tra với mạng chậm, tài nguyên bị chặn và JavaScript lỗi

**Chương:** Trang chịu lỗi  
**Học phần:** WEB_HTML

Một trang bài học HTML mở rất nhanh trên máy của người phát triển: font đẹp, ảnh hiện đủ, nút tương tác hoạt động, danh sách bài học tải từ API. Nhưng người học dùng kết nối yếu lại thấy màn hình trắng; khi CDN lỗi, chữ không đọc được; khi JavaScript báo lỗi, nút “Bắt đầu học” không phản hồi. Nếu chỉ thử trang trên máy có mạng tốt, rất khó phát hiện các tình huống này.

Mục tiêu của một **trang chịu lỗi** (*resilient page*) không phải cam kết mọi dịch vụ luôn hoạt động, mà là **giữ phần giá trị cốt lõi có thể hiểu, có thể thao tác và có thông báo đúng khi từng tài nguyên hoặc chức năng gặp vấn đề**.

Ví dụ, hai cách tổ chức sau có trải nghiệm khi JavaScript lỗi rất khác nhau.

Cách phụ thuộc hoàn toàn vào JavaScript:

```html
<body>
  <div id="app"></div>
  <script src="/assets/app.js"></script>
</body>
```

Nếu `app.js` không được tải hoặc lỗi trước khi tạo giao diện, nội dung chính có thể không xuất hiện.

Cách đưa nội dung thiết yếu vào HTML trước:

```html
<body>
  <main>
    <h1>Học HTML ngữ nghĩa</h1>
    <p>Đọc bài học và thực hành với các phần tử HTML.</p>
    <a href="/bai-hoc/dau-tien">Mở bài học đầu tiên</a>
  </main>

  <script src="/assets/enhance.js" defer></script>
</body>
```

Nếu script tăng cường gặp lỗi, heading, đoạn văn và liên kết vẫn có trong DOM. Người học có thể đọc và đi tới bài học nếu máy chủ vẫn phục vụ được URL đó. Đây là một ví dụ của **progressive enhancement**: HTML cung cấp đường đi cốt lõi, CSS làm rõ trình bày, JavaScript bổ sung chức năng khi sẵn sàng.

Bài học này hướng dẫn **kiểm tra có hệ thống** ba nhóm sự cố: mạng chậm, tài nguyên bị chặn và lỗi thực thi JavaScript. Người học sẽ dùng DevTools để tạo điều kiện thử nghiệm, xem bằng chứng, sửa nguyên nhân và chạy kiểm thử lại. Các ví dụ dùng tiếng Việt, gắn với phạm vi WEB_HTML: cấu trúc trang đúng ngữ nghĩa, metadata, liên kết, bảng, biểu mẫu, đa phương tiện, cách trình duyệt parse HTML thành DOM và tải tài nguyên.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tải tài liệu HTML, tải CSS/ảnh/font/script, parsing, xây DOM, render và thực thi JavaScript.
2. Giải thích sự khác nhau giữa **mạng chậm**, **mạng mất kết nối**, **HTTP error**, **request bị chặn**, **JavaScript bị tắt**, **syntax error**, **runtime error** và **lỗi API**.
3. Thiết lập thử nghiệm DevTools có thể lặp lại: Network throttling, Disable cache, Request Blocking, Offline và Disable JavaScript khi trình duyệt hỗ trợ.
4. Dùng Network, Console, Elements, Accessibility và Performance để tìm nguyên nhân thay vì đoán.
5. Kiểm tra heading, điều hướng, bảng, form, hình ảnh và widget có còn **đọc/dùng được** khi tài nguyên hỏng.
6. Viết HTML giúp liên kết, `<details>/<summary>` và biểu mẫu phù hợp hoạt động **không cần JavaScript**.
7. Chỉ đưa điều khiển phụ thuộc JavaScript vào trạng thái tương tác **sau khi handler cần thiết đã sẵn sàng**.
8. Thiết kế trạng thái loading, empty, error và retry rõ ràng cho dữ liệu tải từ API.
9. Phân biệt `<noscript>` với cơ chế dự phòng khi một file JavaScript được phép chạy nhưng tải lỗi hoặc ném exception.
10. Xây dựng và chạy bộ kiểm thử theo kịch bản, gồm các phép thử bàn phím, màn hình hẹp, công nghệ hỗ trợ và trường hợp cache/service worker.
11. Đánh giá đúng giới hạn: trang có HTML ngữ nghĩa không tự bảo đảm **hoạt động offline** hoặc **submit form thành công** khi không có máy chủ.
12. Ghi báo cáo lỗi có thể tái tạo, đề xuất sửa và xác minh kết quả sau khi sửa.

---

## 1. Thế nào là “trang chịu lỗi”?

Một trang chịu lỗi là trang được thiết kế để **sự cố một thành phần không phá hủy toàn bộ trải nghiệm**, trong giới hạn chức năng mà trang có thể hỗ trợ.

Câu hỏi trọng tâm không chỉ là:

> Trang có chạy khi mạng tốt không?

Mà còn là:

> Nếu ảnh lỗi, nội dung còn hiểu được không? Nếu CSS không tải, người đọc còn tìm được liên kết không? Nếu JavaScript lỗi, phần bài học HTML có biến mất không? Nếu API không phản hồi, người dùng có được báo lỗi và có cách thử lại không?

### 1.1. Ba lớp để kiểm tra

| Lớp | Chức năng | Mất lớp đó thì điều gì nên còn? |
| --- | --- | --- |
| **HTML** | Ngữ nghĩa, cấu trúc, văn bản, liên kết, form, nội dung thay thế | Đây là nền tảng; nếu chính HTML không được tải và không có bản offline, trang không thể bảo đảm xuất hiện. |
| **CSS** | Bố cục, màu sắc, font, các trạng thái hiển thị | Heading, văn bản, cấu trúc, liên kết native và thứ tự đọc hợp lý. |
| **JavaScript** | Tương tác nâng cao, dữ liệu động, cập nhật DOM | Nội dung cốt lõi có sẵn trong HTML, đường điều hướng và chức năng HTML native có thể sử dụng. |

Thiết kế này không yêu cầu mọi ứng dụng đều có chức năng đầy đủ mà không JavaScript. Một trình biên tập phức tạp có thể thực sự cần JS. Nhưng ngay cả vậy, ứng dụng nên **nói rõ chức năng nào chưa khả dụng** thay vì để người dùng trước một màn hình trống.

### 1.2. Ba mức kết quả kiểm thử

- **Hoạt động bình thường:** nội dung và chức năng chính đáp ứng.
- **Suy giảm có kiểm soát:** một chức năng phụ không hoạt động nhưng nội dung cốt lõi vẫn dùng được và có thông báo phù hợp.
- **Thất bại gây bế tắc:** không đọc được nội dung chính, không biết lỗi gì, không có đường thoát hoặc điều khiển trông hoạt động nhưng không phản hồi.

Ví dụ: không tải được ảnh trang trí nhưng vẫn thấy văn bản là **suy giảm có kiểm soát**. Một trang học kiến thức chỉ có `#app` rỗng khi script lỗi là **thất bại gây bế tắc** nếu mục tiêu tối thiểu là đọc bài.

### 1.3. Khả năng chịu lỗi không đồng nghĩa hoạt động offline hoàn toàn

Nếu người dùng **reload một URL chưa được cache khi thiết bị offline**, trình duyệt có thể không nhận được HTML. Không thể sửa điều này chỉ bằng `alt`, CSS fallback hoặc script `defer`.

Muốn hỗ trợ offline navigation cần chiến lược khác, thường gồm cache, service worker hoặc phân phối nội dung cục bộ; những cơ chế đó có điều kiện riêng và cần kiểm thử. Bài này tập trung vào **tính chịu lỗi của một trang HTML được mở** cùng các tài nguyên/phần tăng cường của nó.

---

## 2. Bản đồ chuỗi tải trang và những điểm có thể hỏng

Một mô hình khái quát:

```text
Người dùng mở URL
        |
        v
Kết nối / DNS / TLS / HTTP
        |
        v
Máy chủ trả HTML
        |
        v
HTML parser tạo DOM
        |
        +----> CSS tải / parse / áp dụng
        |
        +----> Ảnh, font, media tải khi cần
        |
        +----> Script tải / parse / thực thi
        |                 |
        |                 +----> có thể gọi API dữ liệu
        |                 +----> có thể thay đổi DOM
        |
        v
Người dùng đọc và tương tác
```

Mỗi bước có thể gặp lỗi **khác loại**.

### 2.1. Bảng phân loại sự cố

| Sự cố | Dấu hiệu | Kiểm tra chính |
| --- | --- | --- |
| Kết nối chậm | Request hoàn tất nhưng mất nhiều thời gian | Network waterfall, throttling |
| Offline | Request mạng mới không thể tới máy chủ nếu không được phục vụ từ cache/offline | Network → Offline, reload |
| Tài nguyên trả `404` | URL không tồn tại | Network → Status/Response |
| Server trả `500` | Lỗi phía máy chủ | Network → Status/Response |
| Request bị chặn | Resource không tải dù URL có thể hợp lệ | Request Blocking, Console/Network |
| CSP chặn script/style | Trình duyệt từ chối theo chính sách bảo mật | Console, response header CSP |
| Module bị chặn bởi CORS/MIME | Module không được tải/thực thi như mong muốn | Console, Network headers |
| JavaScript bị tắt | Script không chạy theo cấu hình trình duyệt | Disable JavaScript rồi reload |
| JavaScript syntax error | File không được parse thành chương trình hợp lệ | Console/Sources |
| Runtime exception | Code bắt đầu chạy nhưng lỗi tại một thao tác | Console stack trace, debugger |
| `fetch()` thất bại | API không phản hồi, CORS/network, hoặc HTTP lỗi không được xử lý | Network, Console, logic xử lý `response.ok` |
| Ảnh không tải | Hình trống/broken image | Network, alt, layout |
| Font không tải | Font fallback hoặc chữ hiển thị khác | Network/Computed, `font-display` |
| CSS không tải | Trang trở về style mặc định hoặc bố cục thay đổi | Network/Elements/Computed |

### 2.2. Thời điểm xảy ra lỗi quan trọng

Có ít nhất ba mốc khác nhau:

1. **Trước khi HTML được tải:** có thể không có trang nào để dự phòng.
2. **Sau khi HTML đã tới, trước khi tài nguyên phụ hoàn tất:** HTML có thể vẫn hiển thị và có tương tác native.
3. **Sau khi JS đã khởi tạo, khi người dùng thao tác:** một lỗi trong handler hoặc request có thể làm chức năng cụ thể thất bại.

Đừng kiểm tra chỉ một khoảnh khắc ngay sau khi bấm Reload; còn phải thử sau khi thao tác, tải dữ liệu hoặc mở vùng nội dung.

---

## 3. Chuẩn bị môi trường kiểm thử

Đối với bài thực hành, nên dùng một trình duyệt desktop có **Developer Tools** như Chrome, Edge hoặc Firefox. Tên chức năng và vị trí menu khác nhau giữa các trình duyệt/phiên bản.

### 3.1. Những bảng DevTools cần dùng

| Công cụ | Câu hỏi cần trả lời |
| --- | --- |
| **Network** | URL nào được yêu cầu? Trạng thái HTTP? Tải bao lâu? Có bị chặn/cache không? |
| **Console** | Có lỗi parse, exception, CSP/CORS, promise rejection hay cảnh báo không? |
| **Elements / Inspector** | HTML parser và JavaScript đã tạo DOM nào? Node nào bị ẩn/xóa/thay thế? |
| **Sources / Debugger** | Dòng JavaScript nào gây lỗi? Call stack ra sao? |
| **Performance** | Thời gian tải, render, long tasks, thời điểm tương tác bị chậm? |
| **Accessibility** | Tên, vai trò, trạng thái của nội dung/điều khiển có được công bố đúng? |

### 3.2. Quy trình tải lại đáng tin cậy

1. Mở DevTools **trước khi reload**.
2. Trong Network, bật ghi request nếu cần.
3. Đặt điều kiện mạng mong muốn.
4. Xác định chính sách cache thử nghiệm.
5. Reload.
6. Chờ trạng thái cần đo hoặc thực hiện thao tác tương ứng.
7. Ghi kết quả về giao diện **và** Console/Network.
8. Lặp lại nhiều lần để tránh kết luận từ một lượt nhiễu.

### 3.3. Cache có thể che giấu sự cố

Nếu `app.js` đã có trong bộ nhớ đệm, việc mô phỏng mạng chậm có thể ít ảnh hưởng hơn vì trình duyệt dùng bản cache.

Nhiều DevTools có tùy chọn **Disable cache** khi đang mở DevTools. Dùng tùy chọn này khi muốn kiểm tra lần tải mới theo kịch bản; sau đó thử lại với cache bật để hiểu tình huống người dùng quay lại trang.

Lưu ý:

- `304 Not Modified` là một phản hồi xác thực cache bình thường, không mặc định là lỗi.
- Dòng request “from memory cache” hoặc “from disk cache” không đồng nghĩa request vừa tải toàn bộ qua mạng.
- **Service worker** có thể phục vụ response từ cache hoặc tạo hành vi điều hướng đặc biệt; Disable cache không nhất thiết mô phỏng chính xác mọi trường hợp có service worker.

### 3.4. Tránh thử trực tiếp trên hệ thống dữ liệu thật

Tự do chặn CSS hoặc script trong môi trường kiểm thử là hợp lý; nhưng không nên bấm form thanh toán, đặt hàng hoặc xóa dữ liệu trên production chỉ để “xem lỗi”.

Nếu phải kiểm thử sản phẩm thực, dùng tài khoản/tài nguyên thử và các thao tác không gây hậu quả ngoài ý muốn.

---

## 4. Kiểm tra mạng chậm: đo cái gì?

Mạng chậm không có nghĩa mọi request thất bại; phần lớn chỉ **đến muộn**. Vì vậy, một trang chịu lỗi phải hữu ích **trong lúc còn đang tải**, không chỉ khi mọi tài nguyên đã hoàn thành.

### 4.1. Thiết lập Network throttling

Trong DevTools Network hoặc công cụ tương đương:

1. Chọn cấu hình mạng chậm có sẵn hoặc tự thiết lập thông số độ trễ và băng thông.
2. Tắt cache trong lần đo cold-load nếu mục tiêu là quan sát tải từ đầu.
3. Reload.
4. Theo dõi thứ tự Document, CSS, Script, Img, Font và Fetch/XHR.
5. Ghi mốc xuất hiện nội dung có ích.
6. Lặp lại với một cấu hình mạng khác.

Tên các cấu hình “Slow 3G”, “Fast 3G”, “Regular 4G” có thể thay đổi theo công cụ. **Ghi rõ thông số hoặc tên cấu hình** thay vì chỉ nói “mạng chậm”.

### 4.2. HTML có hiển thị trước khi JS xong không?

Giả sử trang viết:

```html
<main>
  <h1>Học HTML</h1>
  <p>Bài học có thể đọc ngay từ HTML.</p>
</main>

<script src="/assets/enhance.js" defer></script>
```

Khi JS tải chậm, văn bản vẫn có thể được browser parse và trình bày; script `defer` không chặn HTML parsing giống script classic parser-blocking thường gặp ở head.

Nhưng sự xuất hiện của nội dung còn phụ thuộc CSS, rendering và những điều kiện khác. Vì thế **hãy đo thời điểm thực sự xuất hiện**, không giả định chỉ từ một thuộc tính `defer`.

### 4.3. Nội dung chậm và giao diện trống là hai vấn đề khác nhau

Trong Network, một request ảnh có thể mất nhiều giây. Câu hỏi tiếp theo là:

- Trong những giây đó, người dùng có đọc được heading không?
- Phần ảnh có chừa khoảng kích thước để tránh layout shift không?
- Có nội dung thay thế nếu ảnh quan trọng không tải được không?
- Form và liên kết có sẵn để dùng không?
- Nút JS-only có xuất hiện khi chức năng chưa sẵn sàng không?

Một chỉ số hiệu năng tốt không thay thế kiểm thử **khả năng hoàn thành tác vụ**.

### 4.4. CSS tải muộn có thể làm hiển thị chậm

Stylesheet có thể nằm trên critical rendering path. Nếu CSS quan trọng tải chậm, trình duyệt có thể trì hoãn việc hiển thị để tránh flash bố cục chưa có style.

Kiểm tra CSS request trước khi kết luận lỗi chỉ do JavaScript. Preload script không làm stylesheet nhỏ hơn hoặc server trả CSS nhanh hơn.

### 4.5. CPU chậm khác với mạng chậm

Một script 800 KB có thể tải xong nhưng mất thời gian parse và thực thi trên thiết bị yếu. Network throttling **không mô phỏng đầy đủ** CPU yếu.

Nếu DevTools có CPU throttling/Performance, hãy thử thêm. Một trang có script nặng trên main thread vẫn có thể giật khi mọi tài nguyên đã tải.

### 4.6. Kết quả cần ghi

Một mẫu ghi chép:

| Quan sát | Mạng bình thường | Mạng chậm | Kết luận sơ bộ |
| --- | --- | --- | --- |
| Heading đầu trang xuất hiện | Sớm | Sớm hoặc trễ vừa | HTML có được gửi sẵn không? |
| Link mở bài hoạt động | Có | Có trong khi ảnh còn tải? | Đường điều hướng native |
| Ảnh chủ đạo | Hiển thị | Đến muộn | Cần `alt`, kích thước, tối ưu ảnh |
| Font riêng | Có | Đến muộn | Có fallback font không? |
| Nút nâng cao bằng JS | Có | Có sau khi handler sẵn sàng | Không hiển thị nút bấm vô dụng |
| Lỗi Console | Không | Có/không | Tìm nguyên nhân nếu có |

Không cần tự bịa mốc thời gian cụ thể. Hãy ghi **số đo thật từ phiên thử**.

---

## 5. Kiểm tra request bị chặn: khác với mạng chậm

**Request Blocking** trong DevTools (khi trình duyệt hỗ trợ) cho phép mô phỏng một tài nguyên **không thể tải**, thường theo URL hoặc mẫu URL.

Điều này khác với chỉ throttle mạng:

- **Mạng chậm:** request vẫn có thể hoàn tất.
- **Request bị chặn:** browser không nhận được tài nguyên qua đường tải được chọn.
- **Offline:** tất cả request mới tới mạng đều có thể thất bại trừ khi có cache/service worker hoặc nguồn dữ liệu khác.

### 5.1. Chặn stylesheet

Giả sử:

```html
<link rel="stylesheet" href="./styles.css">
```

Chặn `styles.css`, reload rồi kiểm tra:

- Heading có còn phân cấp đúng bằng `<h1>`, `<h2>` không?
- Văn bản còn đọc được không?
- Có thông tin chỉ biểu đạt bằng màu sắc không?
- Liên kết có còn nhận biết là liên kết không?
- Form có `<label>` và thông báo không phụ thuộc CSS pseudo-element không?
- Thứ tự DOM có hợp lý khi layout CSS mất đi không?
- Nội dung có dùng `display:none` hay CSS để che giấu thông tin quan trọng không?

Nếu CSS không tải, **style mặc định của trình duyệt** sẽ được áp dụng; không nên đánh giá chỉ bằng vẻ đẹp. Cần đánh giá **nội dung và khả năng sử dụng**.

### 5.2. Chặn file JavaScript chính

```html
<script src="./enhance.js" defer></script>
```

Khi chặn `enhance.js`:

- Mã trong file không chạy.
- DOM do HTML parser tạo vẫn có, trừ khi phụ thuộc logic khác.
- Những phần tử được JS tạo hoặc mở khóa có thể không xuất hiện.
- Link và `<details>` native vẫn có thể hoạt động.
- `<noscript>` **không nhất thiết xuất hiện** vì JavaScript vẫn **được bật**, chỉ một request file thất bại.

Đây là tình huống quan trọng để phân biệt với **Disable JavaScript**.

### 5.3. Chặn ảnh

```html
<img
  src="./assets/cay-dom.svg"
  alt="Sơ đồ: Document gồm html, head và body; body chứa main."
  width="640"
  height="280"
>
```

Khi ảnh lỗi, `alt` giúp mô tả mục đích nội dung hình trong nhiều môi trường, đồng thời các đoạn văn xung quanh cần đủ để hiểu bài.

Không viết:

```html
<img src="./assets/cay-dom.svg" alt="hình">
```

nếu hình chứa nội dung cần học; “hình” không giải thích thông tin quan trọng.

### 5.4. Chặn font web

Nếu CSS có:

```css
body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

khi font riêng không tải, browser vẫn có thể dùng font hệ thống. Hãy kiểm tra font fallback có hỗ trợ **tiếng Việt có dấu**, dấu câu và ký tự đặc biệt cần thiết.

Preload font không giúp ích nếu URL font thực sự bị chặn; cần có fallback.

### 5.5. Chặn API hoặc tài nguyên dữ liệu

Nếu script gọi:

```js
fetch("/api/lessons")
```

mà API bị chặn, ứng dụng phải xử lý trạng thái không lấy được dữ liệu, không chỉ giữ spinner mãi.

Đừng kiểm tra bằng cách chặn cả HTML document rồi mong script có thể báo “API lỗi” — khi tài liệu chính chưa tới, code của trang có thể **không chạy để hiển thị lỗi**.

### 5.6. Kiểm tra đúng request đã bị chặn

Sau khi thêm quy tắc chặn, reload và xem:

- Tên URL.
- Trạng thái/thông báo request tương ứng.
- Có redirect làm URL thực khác dự đoán không?
- Có tài nguyên lấy từ cache hoặc service worker không?
- Trang có đang dùng một bundle chứa tên file đã được hash khác không?

Không kết luận một phép thử “đã chặn CSS” nếu thực tế browser vẫn tải một stylesheet khác đang cung cấp toàn bộ style.

---

## 6. Disable JavaScript không giống JavaScript bị lỗi

Ba tình huống này cần **ba phép thử riêng**.

### 6.1. JavaScript bị tắt

Trình duyệt được cấu hình để **không chạy JS**. Đây là bài kiểm thử khả năng dùng HTML native.

Ví dụ:

```html
<details>
  <summary>Định nghĩa DOM</summary>
  <p>DOM là mô hình đối tượng của tài liệu.</p>
</details>
```

Với môi trường hỗ trợ, `<details>` hoạt động không cần script.

Một form có `action` và `method` phù hợp cũng có thể submit theo HTML nếu server có endpoint.

### 6.2. JavaScript được bật nhưng file bị lỗi tải

Ví dụ:

```html
<script src="./enhance.js" defer></script>
```

`enhance.js` không tải do request bị chặn/404. JavaScript **vẫn được cho phép** trên trang. Vì thế:

```html
<noscript>
  <p>Bật JavaScript để dùng tính năng bổ sung.</p>
</noscript>
```

thường **không xuất hiện** trong tình huống chỉ file `enhance.js` hỏng.

`<noscript>` không phải hệ thống bắt lỗi runtime/network của từng script.

### 6.3. File được tải nhưng có syntax error

Ví dụ tệp `enhance.js`:

```js
const button = document.querySelector("#mark");
// Một đoạn mã bị lỗi cú pháp ở đây sẽ làm file không parse được.
```

Nếu thực sự có syntax error trong một classic script, script đó có thể không thực thi các câu lệnh trong file như dự kiến. Console thường thông báo `SyntaxError` kèm vị trí.

Không thể sửa syntax error bằng việc thêm `defer` hoặc `async`; cần sửa **mã JavaScript**.

### 6.4. File được tải và chạy một phần rồi ném runtime error

```js
console.log("Đã chạy bước 1");

const button = document.querySelector("#khong-ton-tai");
button.addEventListener("click", () => {});
```

Bước đầu đã chạy. Sau đó `button` là `null`, truy cập `.addEventListener` ném lỗi.

Các câu lệnh tiếp theo trong **luồng thực thi bị lỗi** có thể không chạy. Tuy nhiên, lỗi không có nghĩa trình duyệt sẽ dừng **mọi JavaScript khác** trên trang mãi mãi; các script/event handler độc lập khác vẫn có thể chạy.

### 6.5. Một lỗi trong click handler có thể khác lỗi lúc khởi tạo

```js
button.addEventListener("click", () => {
  throw new Error("Lỗi minh họa trong handler");
});
```

Trang có thể tải và nút xuất hiện bình thường, nhưng chỉ khi người dùng click, lỗi mới phát sinh. Vì vậy **chỉ reload và nhìn Console một lần là chưa đủ**.

Cần kiểm thử cả các hành động của người dùng.

### 6.6. Bảng phân biệt

| Tình huống | JS được bật? | Tệp JS có tải? | `<noscript>` có thể xuất hiện? | Cách kiểm tra |
| --- | --- | --- | --- | --- |
| Disable JavaScript | Không | Việc nạp/thực thi tùy trình duyệt, nhưng JS không chạy | Có theo điều kiện HTML | Reload, Elements |
| Block `enhance.js` | Có | Không | Thường không | Network, Console |
| SyntaxError trong `enhance.js` | Có | Có | Không | Console, Sources |
| Runtime exception khi khởi tạo | Có | Có | Không | Console stack trace |
| Exception khi click | Có | Có | Không | Thử click, Console |

---

## 7. Thiết kế HTML làm nền tảng: progressive enhancement

Một trang không nhất thiết phải hoạt động **mọi chức năng** khi JS mất. Nhưng mỗi chức năng nên có chiến lược rõ:

- Tác vụ **có thể dùng HTML native** → nên cung cấp HTML native.
- Tác vụ **bắt buộc có JS** → chỉ hiển thị/khả dụng khi ứng dụng đã sẵn sàng, hoặc có thông báo giới hạn.
- Dữ liệu **cần máy chủ** → không hứa kết quả khi server/offline lỗi; cần thông báo và cách xử lý.

### 7.1. Liên kết phải là liên kết thật

Tốt:

```html
<a href="/bai-hoc/html">Mở bài học HTML</a>
```

Không tốt nếu chỉ dùng script để mô phỏng điều hướng:

```html
<div onclick="location.href='/bai-hoc/html'">
  Mở bài học HTML
</div>
```

`<a href>` có ngữ nghĩa `link`, người dùng có thể Tab/Enter và có URL thật ngay cả khi JS không chạy.

Nếu đích là một trang khác, hành vi điều hướng vẫn phụ thuộc **URL đích có thể truy cập**, nhưng bản thân liên kết không cần JavaScript.

### 7.2. Tác vụ form có đường gửi native

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa bài học</label>

  <input
    id="tu-khoa"
    name="q"
    type="search"
    required
  >

  <button type="submit">Tìm</button>
</form>
```

Nếu máy chủ triển khai `GET /tim-kiem` đúng cách, form có thể gửi khi JavaScript không hoạt động.

Lưu ý: HTML này **không tự tạo backend tìm kiếm**. Nếu `/tim-kiem` không tồn tại, form vẫn có thể gửi request nhưng không thể bảo đảm kết quả. Phải kiểm thử cả máy chủ/đường mạng.

### 7.3. Accordion đơn giản dùng `<details>`

```html
<details>
  <summary>Cách trình duyệt tạo DOM</summary>
  <p>Trình duyệt phân tích HTML để xây cây DOM.</p>
</details>
```

Không cần thay bằng một `<div role="button">` và handler click phức tạp khi nhu cầu chỉ là mở/đóng phần nội dung đơn giản.

### 7.4. Bảng dữ liệu giữ cấu trúc HTML thật

```html
<table>
  <caption>Tiến độ học tập</caption>

  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>Hoàn thành</td>
    </tr>
  </tbody>
</table>
```

Nếu JS xử lý lọc bảng gặp lỗi, người dùng vẫn có thể **đọc bảng ban đầu** nếu HTML chứa dữ liệu quan trọng.

### 7.5. Điều khiển JS-only không nên “giả có chức năng”

Ví dụ:

```html
<button type="button" id="nut-danh-dau" hidden>
  Đánh dấu đã đọc
</button>
```

Script tăng cường:

```js
const nut = document.querySelector("#nut-danh-dau");

if (nut) {
  nut.addEventListener("click", () => {
    console.log("Đánh dấu trong trang hiện tại");
  });

  nut.hidden = false;
}
```

Nếu file script không được tải hoặc lỗi trước khi gắn handler, nút **vẫn ẩn**. Người học không bị một nút “Đánh dấu” không thể thực hiện tác vụ đánh lừa.

Dĩ nhiên, nếu lỗi xảy ra **sau khi đã hiện nút**, cần kiểm thử và xử lý riêng. Đây là một biện pháp cơ bản, không phải bảo đảm mọi lỗi JavaScript đã được phục hồi.

---

## 8. Trạng thái tải dữ liệu: loading, success, empty, error

Tài nguyên được tải qua `fetch()` không có cùng hành vi như một hình ảnh hoặc stylesheet. Ứng dụng phải quyết định **hiển thị trạng thái nào**.

### 8.1. Bốn trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Gợi ý thông báo |
| --- | --- | --- |
| **Loading** | Đang chờ dữ liệu | “Đang tải bài học bổ sung…” |
| **Success** | Đã có dữ liệu hợp lệ | Hiển thị danh sách và số mục phù hợp |
| **Empty** | Request thành công nhưng không có bản ghi | “Chưa có bài học nào.” |
| **Error** | Không lấy được dữ liệu, response lỗi hoặc dữ liệu sai | “Không tải được bài học bổ sung. Thử lại.” |

Một spinner vô hạn không phải phương án xử lý lỗi tốt.

### 8.2. `fetch()` cần kiểm tra cả `response.ok`

Một sai lầm:

```js
fetch("/api/lessons")
  .then((response) => response.json());
```

`fetch()` có thể **resolve** dù server trả một HTTP status như `404` hoặc `500`; cần kiểm tra `response.ok` nếu những status đó là lỗi với ứng dụng.

```js
async function taiBaiHoc() {
  const response = await fetch("/api/lessons");

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  return response.json();
}
```

Nếu lỗi kết nối/CORS xảy ra, `fetch()` có thể reject trước khi có một `Response` thông thường. Xử lý hai tình huống trong nhánh `catch` phù hợp.

### 8.3. Mẫu có trạng thái lỗi và thử lại

HTML:

```html
<section aria-labelledby="bai-hoc-moi">
  <h2 id="bai-hoc-moi">Bài học mới</h2>

  <p id="thong-bao" role="status">
    Danh sách cốt lõi vẫn có trong trang.
  </p>

  <button type="button" id="nut-tai-moi" hidden>
    Tải bài học mới
  </button>

  <ul id="danh-sach-moi"></ul>
</section>
```

JavaScript minh họa, giả sử API `/api/lessons` có trả JSON là **mảng các đối tượng `{title: string}`**:

```js
const nutTai = document.querySelector("#nut-tai-moi");
const thongBao = document.querySelector("#thong-bao");
const danhSach = document.querySelector("#danh-sach-moi");

async function taiBaiHocMoi() {
  nutTai.disabled = true;
  thongBao.textContent = "Đang tải bài học mới…";

  try {
    const response = await fetch("/api/lessons");

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();

    if (!Array.isArray(data)) {
      throw new Error("Cấu trúc dữ liệu không hợp lệ");
    }

    danhSach.replaceChildren();

    if (data.length === 0) {
      thongBao.textContent = "Chưa có bài học mới.";
      return;
    }

    for (const item of data) {
      if (!item || typeof item.title !== "string") continue;

      const li = document.createElement("li");
      li.textContent = item.title;
      danhSach.append(li);
    }

    thongBao.textContent = "Đã cập nhật danh sách.";
  } catch (error) {
    console.error("Lỗi tải bài học bổ sung:", error);

    thongBao.textContent =
      "Không tải được bài học bổ sung. Bạn có thể thử lại.";
  } finally {
    nutTai.disabled = false;
  }
}

if (nutTai && thongBao && danhSach) {
  nutTai.addEventListener("click", taiBaiHocMoi);
  nutTai.hidden = false;
}
```

Đây là ví dụ về **cấu trúc xử lý lỗi**, không phải chương trình đầy đủ cho một endpoint đã tồn tại. Khi đưa vào sản phẩm, cần kiểm tra dữ liệu chặt chẽ hơn, tránh hiển thị sai trạng thái khi mọi item bị loại và cân nhắc việc giữ danh sách cũ trong lúc request mới thất bại.

### 8.4. Không dùng `innerHTML` với văn bản trả từ API thiếu kiểm soát

Không nên:

```js
danhSach.innerHTML = data.map((item) =>
  `<li>${item.title}</li>`
).join("");
```

nếu dữ liệu chưa được tin cậy/làm sạch phù hợp. Đoạn `title` có thể chứa HTML ngoài mong muốn. Với dữ liệu văn bản, dùng `textContent`.

### 8.5. Không tạo nút “Thử lại” khi thực tế không có cách thử lại

Nếu backend cố tình cấm truy cập hoặc người dùng thiếu quyền, lặp lại một request vô hạn không giải quyết vấn đề. Thông báo nên phân biệt lỗi tạm thời và lỗi cần hành động khác nếu ứng dụng có đủ thông tin.

---

## 9. Quản lý loading và timeout một cách có trách nhiệm

### 9.1. Không dùng timeout cố định để đoán DOM đã sẵn sàng

Sai ý định:

```js
setTimeout(() => {
  document.querySelector("#panel").textContent = "Sẵn sàng";
}, 1000);
```

Đặt một giây không đảm bảo `<panel>` có thật, script khác đã chạy hoặc API đã trả.

Khi cần DOM, dùng `defer`, module hoặc `DOMContentLoaded` theo đúng lịch; khi cần dữ liệu API, đợi **promise của request**.

### 9.2. Timeout cho request là câu chuyện khác

Có thể muốn giới hạn thời gian chờ một request tự nguyện của người dùng. Ví dụ:

```js
async function taiDuLieuVoiGioiHan() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  try {
    const response = await fetch("/api/lessons", {
      signal: controller.signal
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return await response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}
```

Hàm minh họa việc hủy request đang đợi khi quá thời gian, nhưng không tự quyết định thông báo UX. Code gọi hàm phải `catch` lỗi, phân biệt trạng thái khi cần và cập nhật giao diện.

Đừng xem 8 giây là một chuẩn chung cho mọi ứng dụng, mọi mạng. Thời gian chờ phải xuất phát từ mục tiêu trải nghiệm và dịch vụ thực tế.

### 9.3. Phải quan tâm request cũ về sau request mới

Người dùng bấm “Lọc” nhiều lần. Request A có thể chậm, request B về sớm; nếu A về sau và ghi đè kết quả B, giao diện hiển thị dữ liệu lỗi thời.

Có thể dùng `AbortController`, ID phiên request hoặc cơ chế quản lý state phù hợp. Đây không phải lỗi HTML parser, nhưng là một kiểu lỗi xuất hiện rõ khi **mạng chậm**.

### 9.4. Không khóa người dùng bằng loading vô tận

Một ví dụ yếu:

```html
<p>Đang tải…</p>
```

và script không bao giờ cập nhật khi request fail.

Một giao diện tốt phải có **nhánh lỗi** với văn bản rõ và cách xử lý hợp lý: thử lại, dùng dữ liệu cũ, mở tài liệu tĩnh hoặc quay về trang trước.

---

## 10. CSS bị lỗi: kiểm tra ngữ nghĩa và thứ tự đọc

Khi stylesheet không tải, trình duyệt thường vẫn có **user-agent stylesheet** để trình bày HTML. Trang có thể kém đẹp nhưng vẫn phải đọc được.

### 10.1. Dùng heading thật

Nên:

```html
<h1>Học HTML</h1>
<h2>Liên kết</h2>
<h3>Đường dẫn tương đối</h3>
```

Không nên chỉ dựa vào lớp CSS để mô phỏng heading:

```html
<div class="chu-rat-lon">Học HTML</div>
```

Nếu CSS lỗi, div không có ngữ nghĩa heading và trình đọc màn hình không có thông tin cấu trúc tương ứng.

### 10.2. Không truyền thông tin chỉ bằng màu

Ví dụ yếu:

```html
<p class="mau-do">Trạng thái</p>
```

Nếu “đỏ = lỗi” chỉ do CSS quyết định, khi CSS bị chặn người dùng có thể mất toàn bộ ý nghĩa.

Tốt hơn:

```html
<p role="status">
  Lỗi: Không tải được danh sách bài học bổ sung.
</p>
```

Thông điệp **bằng chữ** còn hiểu được khi style biến mất.

### 10.3. Không dùng CSS để tạo nội dung bắt buộc

```css
.nhan::before {
  content: "Bắt buộc";
}
```

Đây không nên là cách **duy nhất** truyền đạt yêu cầu nhập liệu. Nếu CSS không tải hoặc công nghệ hỗ trợ xử lý generated content khác nhau, người dùng có thể không biết phải điền trường đó.

Với form, đặt nhãn và hướng dẫn thật trong HTML, dùng `required` và mô tả phù hợp.

### 10.4. Thứ tự DOM quyết định thứ tự đọc nền tảng

CSS Flexbox/Grid có thể đảo vị trí hiển thị:

```css
.layout {
  display: flex;
  flex-direction: row-reverse;
}
```

Nhưng thứ tự DOM và thứ tự focus thông thường không tự thay đổi để khớp với vị trí thị giác mới. Khi CSS lỗi, cấu trúc quay về thứ tự nguồn.

Hãy tổ chức HTML với **thứ tự logic**, không phụ thuộc đảo chiều bằng CSS để nội dung mới có nghĩa.

### 10.5. Kiểm tra bàn phím trong trạng thái CSS lỗi

Dùng `Tab`/`Shift+Tab`, `Enter`, `Space` để kiểm tra link, button, checkbox và `<details>`.

Nếu CSS custom focus indicator không tải, trình duyệt thường cung cấp cơ chế hiển thị focus mặc định. Đừng dùng CSS xóa outline mà không cung cấp một thay thế có thể nhìn thấy.

---

## 11. Ảnh, media và font bị lỗi

### 11.1. Ảnh mang thông tin cần `alt` đúng

```html
<figure>
  <img
    src="./assets/cay-dom.svg"
    alt="Sơ đồ: document chứa html; html có head và body; body có main."
    width="640"
    height="280"
  >

  <figcaption>
    Cấu trúc tài liệu HTML gồm phần head và body.
  </figcaption>
</figure>
```

Nếu hình không tải, `alt` cung cấp văn bản thay thế cho người dùng trong các ngữ cảnh hỗ trợ; nội dung chú thích và đoạn giải thích riêng giúp giữ ý nghĩa học thuật.

### 11.2. Ảnh trang trí dùng `alt=""`

```html
<img
  src="./assets/hoa-van.svg"
  alt=""
  width="120"
  height="60"
>
```

Nếu ảnh chỉ là trang trí, `alt=""` giúp tránh công nghệ hỗ trợ đọc một mô tả vô nghĩa.

Đừng dùng `alt=""` với ảnh duy nhất chứa **sơ đồ cần học**.

### 11.3. Có kích thước để giữ bố cục ổn định

```html
<img
  src="./assets/cay-dom.svg"
  alt="Sơ đồ cây DOM"
  width="640"
  height="280"
>
```

`width`/`height` giúp trình duyệt dự trù tỷ lệ vùng ảnh. Nếu mạng chậm, trang ít bị dịch chuyển bố cục hơn.

### 11.4. Video cần đường thay thế khi phù hợp

```html
<video controls preload="metadata">
  <source src="./media/huong-dan.webm" type="video/webm">
  <source src="./media/huong-dan.mp4" type="video/mp4">

  Trình duyệt không hỗ trợ phát video tại đây.
  <a href="./media/huong-dan.mp4">Mở tệp video</a>.
</video>
```

Văn bản fallback bên trong `<video>` chủ yếu giúp trong môi trường **không hỗ trợ phần tử video**; nó không bảo đảm xuất hiện khi mọi source media đều lỗi nhưng phần tử video vẫn được hỗ trợ.

Vì vậy, với nội dung học tập quan trọng, nên có **mô tả/tóm tắt hoặc transcript bằng HTML bên ngoài video**, và cân nhắc một liên kết tải/mở file ở vị trí phù hợp nếu URL có thật. Nếu các URL video đều bị chặn, link tới cùng URL cũng có thể không hoạt động.

### 11.5. Font fallback và nội dung tiếng Việt

```css
body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

Với font riêng tải lỗi, trình duyệt có thể dùng font hệ thống. Cần kiểm tra thực tế việc hiển thị dấu tiếng Việt, ký hiệu kỹ thuật và bố cục khi font thay đổi.

`font-display` cũng ảnh hưởng cách font được hiển thị trước khi sẵn sàng, nhưng không thay thế danh sách fallback.

---

## 12. Khả năng tiếp cận khi gặp lỗi

Một trang có HTML trong DOM không có nghĩa người dùng công nghệ hỗ trợ sẽ hiểu đầy đủ những thay đổi trạng thái.

### 12.1. Thông báo trạng thái bằng văn bản

```html
<p id="ket-qua-tai" role="status">
  Danh sách bài học có sẵn bên dưới.
</p>
```

Khi script cập nhật:

```js
document.querySelector("#ket-qua-tai").textContent =
  "Không tải được dữ liệu bổ sung. Vui lòng thử lại.";
```

`role="status"` có thể giúp công nghệ hỗ trợ thông báo những thay đổi không khẩn cấp mà không ép chuyển focus. Mức độ thông báo thực tế còn phụ thuộc công nghệ hỗ trợ; cần kiểm thử, không coi đây là bảo đảm tuyệt đối.

### 12.2. Thông báo lỗi khẩn cấp cần cân nhắc

Với lỗi quan trọng liên quan tác vụ đang thực hiện, có thể dùng cơ chế live region hoặc quản lý focus phù hợp. Nhưng **đừng dùng `role="alert"` cho mọi dòng log**: thông báo quá nhiều gây nhiễu cho người dùng.

### 12.3. Không phá focus khi xử lý lỗi

Nếu form đang được focus mà code thay toàn bộ vùng HTML:

```js
main.innerHTML = "...";
```

nó có thể xóa node đang focus và mất nội dung người dùng đã nhập.

Khi chỉ cần thay thông báo trạng thái, hãy cập nhật **phần tử thông báo**, giữ các control đang dùng.

### 12.4. Trạng thái disabled và retry

Trong lúc tải dữ liệu:

```js
button.disabled = true;
```

có thể giúp tránh request lặp; sau khi hoàn tất hoặc thất bại:

```js
button.disabled = false;
```

Nhưng cần cân nhắc rằng button disabled thường không focus được theo hành vi native. Khi giao diện phức tạp hơn, quản lý focus và thông báo phải được thiết kế theo tác vụ. Không để nút vĩnh viễn disabled vì một nhánh lỗi thiếu `finally`.

### 12.5. Không dùng `aria-hidden` để “xóa lỗi”

Ẩn thông báo lỗi khỏi accessibility tree:

```html
<p aria-hidden="true">Không tải được dữ liệu</p>
```

có thể làm người dùng công nghệ hỗ trợ không biết vì sao chức năng thất bại. Hãy công bố lỗi bằng văn bản có thể đọc, đúng mức độ ưu tiên.

---

## 13. Bài thực hành hoàn chỉnh: một trang chịu lỗi có thể thử được

Tạo cấu trúc sau:

```text
demo-trang-chiu-loi/
├── index.html
├── styles.css
├── enhance.js
└── assets/
    └── cay-dom.svg
```

Mục tiêu:

- Nội dung cốt lõi nằm trong **HTML**.
- CSS chỉ nâng cấp trình bày.
- Ảnh minh họa có `alt` và có phần giải thích bằng chữ.
- `<details>` và link trong cùng trang hoạt động không cần JS.
- Nút “Đánh dấu đã đọc” là **tính năng bổ sung**, được ẩn cho đến khi script gắn handler.
- Có thể cố ý gây **runtime error lúc khởi tạo** qua query parameter `?demoFault=throw`.
- Có thể gây **runtime error trong click handler** qua `?demoFault=click`.
- Có thể chặn `styles.css`, `enhance.js`, `cay-dom.svg` để kiểm tra fallback.
- Không cần API, đăng nhập hoặc máy chủ ghi dữ liệu để thử bài mẫu.

**Lưu ý:** Cấu hình gây lỗi bằng query parameter chỉ để học cách kiểm thử. Không đưa những “công tắc gây lỗi” tương tự vào sản phẩm thật nếu chưa có cơ chế bảo vệ môi trường thử nghiệm.

### 13.1. Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>Thực hành trang chịu lỗi – WEB_HTML</title>
  <meta
    name="description"
    content="Thử trang HTML khi mạng chậm, ảnh/CSS/script lỗi và JavaScript lỗi."
  >

  <link rel="stylesheet" href="./styles.css">
  <script src="./enhance.js" defer></script>
</head>

<body>
  <a href="#noi-dung" class="skip-link">
    Bỏ qua điều hướng
  </a>

  <header>
    <p>Học phần WEB_HTML</p>

    <nav aria-label="Điều hướng bài thực hành">
      <ul>
        <li><a href="#muc-tieu">Mục tiêu</a></li>
        <li><a href="#so-do">Sơ đồ</a></li>
        <li><a href="#bai-hoc">Bài học</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Trang vẫn hữu ích khi tài nguyên gặp lỗi</h1>

    <p>
      Văn bản này nằm trực tiếp trong HTML.
      Nó không cần JavaScript để xuất hiện.
    </p>

    <section id="muc-tieu">
      <h2>Mục tiêu</h2>

      <ul>
        <li>Đọc được nội dung khi CSS lỗi.</li>
        <li>Hiểu sơ đồ khi ảnh không tải.</li>
        <li>Điều hướng bằng liên kết HTML thật.</li>
        <li>Không để nút nâng cao đánh lừa người đọc khi JS lỗi.</li>
      </ul>
    </section>

    <section id="so-do">
      <h2>Sơ đồ cấu trúc DOM</h2>

      <figure>
        <img
          src="./assets/cay-dom.svg"
          alt="Sơ đồ: Document chứa html; html chứa head và body; body chứa main."
          width="640"
          height="280"
        >

        <figcaption>
          Cây DOM có document, html, head, body và main.
        </figcaption>
      </figure>

      <p>
        Nội dung cần nhớ: phần tử html là gốc tài liệu;
        head chứa metadata; body chứa phần nội dung
        mà người dùng đọc và tương tác.
      </p>
    </section>

    <section id="bai-hoc">
      <h2>Bài học có sẵn</h2>

      <ol>
        <li>Viết HTML có cấu trúc.</li>
        <li>Đặt tên và mô tả cho điều khiển.</li>
        <li>Kiểm tra mạng chậm, CSS/JS/ảnh lỗi.</li>
      </ol>

      <details>
        <summary>Nếu JavaScript không hoạt động thì sao?</summary>

        <p>
          Nội dung, liên kết và phần mở rộng này
          vẫn sử dụng cơ chế HTML native.
        </p>
      </details>

      <p>
        <a href="#muc-tieu">
          Quay lại mục tiêu của bài
        </a>
      </p>
    </section>

    <section aria-labelledby="tinh-nang-title">
      <h2 id="tinh-nang-title">Tính năng bổ sung</h2>

      <p>
        Nút dưới đây chỉ xuất hiện khi mã JavaScript
        đã gắn handler thành công.
      </p>

      <button
        type="button"
        id="nut-danh-dau"
        aria-pressed="false"
        hidden
      >
        Đánh dấu đã đọc
      </button>

      <p id="thong-bao" role="status">
        Nội dung bài học đã sẵn sàng để đọc.
      </p>

      <noscript>
        <p>
          JavaScript đang bị tắt hoặc không được hỗ trợ.
          Bạn vẫn có thể đọc bài và dùng liên kết.
        </p>
      </noscript>
    </section>
  </main>

  <footer>
    <p>
      Bài thực hành không gửi dữ liệu,
      không lưu trạng thái lên máy chủ.
    </p>
  </footer>
</body>
</html>
```

### 13.2. Tệp `styles.css`

```css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
  max-width: 56rem;
  margin: 0 auto;
  padding: 1.5rem;
  color: #172334;
  background: #fff;
}

header,
footer {
  border-block: 1px solid #a4acb7;
  padding-block: 1rem;
}

nav ul {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  padding-inline-start: 1.5rem;
}

section {
  margin-block: 2rem;
}

img {
  display: block;
  max-width: 100%;
  height: auto;
  border: 1px solid #a4acb7;
}

button {
  font: inherit;
  padding: 0.5rem 0.9rem;
  cursor: pointer;
}

button[aria-pressed="true"] {
  border: 3px solid currentColor;
}

:where(a, button, summary):focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

.skip-link {
  display: inline-block;
  margin-block-end: 1rem;
}
```

Khi CSS không tải, HTML vẫn cung cấp heading, danh sách, ảnh có `alt`, link, button native và `<details>`. Không có thông tin bắt buộc nào được tạo chỉ bằng CSS `content`.

### 13.3. Tệp `enhance.js`

```js
const faultMode = new URLSearchParams(location.search)
  .get("demoFault");

console.log("enhance.js đã bắt đầu", {
  readyState: document.readyState,
  faultMode
});

if (faultMode === "throw") {
  throw new Error(
    "Lỗi minh họa: script thất bại trước khi khởi tạo"
  );
}

const nut = document.querySelector("#nut-danh-dau");
const thongBao = document.querySelector("#thong-bao");

if (nut && thongBao) {
  nut.addEventListener("click", () => {
    if (faultMode === "click") {
      throw new Error(
        "Lỗi minh họa: lỗi runtime trong click handler"
      );
    }

    const daDoc = nut.getAttribute("aria-pressed") === "true";
    const trangThaiMoi = !daDoc;

    nut.setAttribute("aria-pressed", String(trangThaiMoi));

    thongBao.textContent = trangThaiMoi
      ? "Đã đánh dấu đã đọc trong trang hiện tại."
      : "Đã bỏ dấu đã đọc trong trang hiện tại.";
  });

  // Chỉ cho hiện điều khiển khi handler đã được gắn.
  nut.hidden = false;
}
```

Giải thích:

- Script được đưa vào `<head>` với `defer`, nên HTML đã được parser tạo khi nó thực thi theo lịch của deferred classic script.
- Ở chế độ thường, nút chỉ hiện **sau** khi đã gắn handler.
- `?demoFault=throw` khiến script ném lỗi **trước khi** gắn handler; nút vẫn ẩn.
- `?demoFault=click` khiến nút vẫn được hiển thị vì handler đã gắn, nhưng **khi bấm nút sẽ có exception**; trạng thái không được cập nhật. Tình huống này cố ý minh họa rằng **chỉ kiểm thử khi tải trang là chưa đủ**.
- Phần link, heading, danh sách và `<details>` không phụ thuộc nút.
- `aria-pressed` mô tả trạng thái của toggle button, không tự lưu dữ liệu. Trạng thái này chỉ tồn tại trong phiên hiển thị trang hiện tại.

### 13.4. Tệp `assets/cay-dom.svg`

```xml
<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 640 280"
  width="640"
  height="280"
  role="img"
  aria-labelledby="tieu-de"
>
  <title id="tieu-de">Cây cấu trúc tài liệu HTML</title>

  <rect width="640" height="280" fill="#f4f7fb"/>

  <g
    fill="#173d65"
    font-family="sans-serif"
    font-size="19"
    text-anchor="middle"
  >
    <text x="320" y="42">Document</text>
    <text x="320" y="106">html</text>
    <text x="200" y="174">head</text>
    <text x="440" y="174">body</text>
    <text x="440" y="248">main</text>
  </g>

  <g stroke="#476b8d" stroke-width="3" fill="none">
    <path d="M320 55 V82"/>
    <path d="M320 120 V140 H200 V152"/>
    <path d="M320 140 H440 V152"/>
    <path d="M440 188 V222"/>
  </g>
</svg>
```

Trong HTML, `<img alt>` là tên thay thế cho hình; bên trong SVG còn có `<title>` hỗ trợ những ngữ cảnh sử dụng SVG trực tiếp. Không cần biến toàn bộ thông tin trong sơ đồ thành dữ kiện duy nhất tồn tại trong ảnh: HTML còn có đoạn văn giải thích riêng.

### 13.5. Cách chạy

Lưu bốn tệp đúng cấu trúc. Mở qua một **máy chủ HTTP cục bộ** bạn có sẵn trong môi trường phát triển để mô phỏng tải request, dùng Network và kiểm tra URL. Không cần một backend API cho bài mẫu.

Có thể mở tệp HTML trực tiếp bằng `file://` để xem nội dung, nhưng **throttling, request blocking, cache và hành vi mạng** có thể không đại diện cho một trang HTTP. Nên dùng HTTP local khi làm các phép thử về mạng.

Nếu muốn thử các chế độ lỗi runtime, truy cập:

```text
http://localhost:<cong>/index.html
http://localhost:<cong>/index.html?demoFault=throw
http://localhost:<cong>/index.html?demoFault=click
```

`<cong>` là placeholder của cổng HTTP server bạn thực sự dùng; không phải URL có thể mở nguyên văn. Thay bằng số cổng thực tế.

### 13.6. Kết quả mong đợi khi bình thường

- Heading và nội dung xuất hiện.
- Ảnh SVG hiển thị.
- Link trong trang nhảy tới vùng tương ứng.
- `<details>` mở/đóng bằng tương tác native.
- Nút “Đánh dấu đã đọc” xuất hiện sau khi `enhance.js` gắn handler.
- Nhấn nút đổi `aria-pressed` giữa `true`/`false` và cập nhật dòng `role="status"`.
- Không có lỗi trong Console từ logic bài mẫu.

### 13.7. Kết quả mong đợi khi chặn stylesheet

- Trang mất bố cục/kiểu chữ tùy chỉnh.
- HTML, heading, link, `<details>` và danh sách vẫn có.
- Script vẫn có thể hoạt động nếu không bị chặn.
- Bàn phím vẫn có thể đến link/nút theo khả năng native.
- Không có thông tin học thuật chỉ tồn tại trong màu nền hoặc border.

### 13.8. Kết quả mong đợi khi chặn ảnh SVG

- Ảnh không được hiển thị đầy đủ.
- Văn bản `alt`, figcaption và đoạn giải thích vẫn giúp hiểu sơ đồ.
- Bố cục có kích thước ảnh được khai báo, dù cách browser hiển thị hình lỗi có thể khác nhau.
- Không có script nào bắt buộc ảnh phải tải mới cho đọc nội dung.

### 13.9. Kết quả mong đợi khi chặn `enhance.js`

- Không có nút JS-only hiện ra (vì `hidden` vẫn có).
- Nội dung HTML còn đầy đủ.
- Link và details vẫn hoạt động.
- `<noscript>` thường **không hiện**, vì JavaScript vẫn được bật nhưng request file lỗi.
- Network/Console cung cấp bằng chứng request hỏng.

### 13.10. Kết quả mong đợi khi Disable JavaScript

Tắt JavaScript trong DevTools rồi **reload**:

- Heading, đoạn văn, ảnh/danh sách và link vẫn có.
- `<details>` vẫn hoạt động.
- Nút JS-only không hiện.
- `<noscript>` có thể hiển thị theo điều kiện HTML.
- Nếu ngay trước đó JS đã chạy, việc chỉ tắt JS **mà không reload** không xóa những node/thuộc tính mà JS đã thay đổi.

### 13.11. Kết quả với `?demoFault=throw`

- Console báo lỗi có chủ đích khi script chạy.
- Nút vẫn ẩn vì lỗi xảy ra trước khởi tạo.
- Nội dung HTML cốt lõi vẫn có.
- `<noscript>` không tự xuất hiện chỉ vì runtime error.

### 13.12. Kết quả với `?demoFault=click`

- Nút có thể xuất hiện khi trang tải.
- Khi nhấn nút, Console báo exception từ handler.
- `aria-pressed` và thông báo không đổi qua nhánh thành công.
- Các link và `<details>` độc lập vẫn dùng được.

Bài học: **điều khiển đã xuất hiện không đồng nghĩa mọi thao tác của nó đều hoạt động**. Phải kiểm tra cả hành vi sau khi trang tải.

---

## 14. Tổ chức các phép thử có thể lặp lại

### 14.1. Ma trận điều kiện

Chạy từng điều kiện độc lập, không trộn tất cả từ lần đầu.

| Mã | Điều kiện | Cách tạo | Điều cần xác nhận |
| --- | --- | --- | --- |
| R-01 | Bình thường | HTTP local, không chặn | HTML + CSS + JS + ảnh hoạt động |
| R-02 | Mạng chậm | Network throttling | Nội dung HTML cốt lõi có thể đọc trong lúc tài nguyên chờ |
| R-03 | CSS bị chặn | Chặn `styles.css`, reload | Cấu trúc và link còn dùng được |
| R-04 | JS bị chặn | Chặn `enhance.js`, reload | Nút nâng cao ẩn, nội dung chính còn |
| R-05 | Ảnh bị chặn | Chặn `cay-dom.svg`, reload | Alt/caption/văn bản giải thích còn |
| R-06 | JS bị tắt | Disable JavaScript, reload | HTML native hoạt động; `noscript` phù hợp |
| R-07 | Runtime error khởi tạo | `?demoFault=throw` | Console có lỗi, nút ẩn, bài vẫn đọc |
| R-08 | Runtime error khi tương tác | `?demoFault=click`, nhấn nút | Console báo lỗi, không phá nội dung khác |
| R-09 | Tab/Enter với link | Dùng bàn phím | Di chuyển giữa section thành công |
| R-10 | Tab/Space với nút | Dùng bàn phím khi JS bình thường | Toggle được trạng thái/nhãn thông báo |
| R-11 | Details không JS | Disable JS, thao tác summary | Mở/đóng vẫn hoạt động |
| R-12 | Zoom lớn | Zoom 200% trở lên, kiểm tra thủ công | Không mất nội dung và đường điều hướng |
| R-13 | Màn hình hẹp | Responsive mode | Văn bản/ảnh co hợp lý, không che nút |
| R-14 | Lỗi HTTP tài nguyên | URL sai hoặc request block | Network/Console chỉ rõ request có vấn đề |
| R-15 | Cache bật/tắt | Hai lượt có điều kiện ghi rõ | Không nhầm cache với tài nguyên luôn hoạt động |
| R-16 | Offline sau khi trang đã tải | Chuyển Offline sau khi trang sẵn sàng | Nội dung đang có vẫn đọc được, nhưng link mới cần mạng có thể lỗi |
| R-17 | Offline rồi reload | Khi không có offline caching | Không tự hứa HTML chính sẽ tải được |
| R-18 | Accessibility | Dùng Accessibility pane/screen reader | Tên link, heading, button và trạng thái phù hợp |
| R-19 | Script thực thi muộn | Throttle `enhance.js` | Không hiện nút JS-only trước khi handler được gắn |
| R-20 | Lặp kiểm thử độc lập | Tắt chặn, đặt lại network, reload | Xác nhận lỗi không phải do cấu hình thử nghiệm còn tồn tại |

### 14.2. Ghi cả bằng chứng kỹ thuật và trải nghiệm

Một báo cáo tốt không chỉ ghi:

> “Trang bị lỗi.”

Mà ghi:

- **Môi trường:** trình duyệt, viewport, network throttle, cache và trạng thái service worker nếu có.
- **Tái tạo:** chặn URL nào hoặc truy cập query parameter nào.
- **Kết quả thực tế:** link biến mất hay chỉ CSS mất? Nút ẩn hay có nhưng không hoạt động?
- **Bằng chứng:** Network status, Console error, ảnh chụp Elements hoặc sơ đồ DOM.
- **Kết quả mong đợi:** nội dung nào cần được giữ.
- **Đánh giá tác động:** người dùng có hoàn thành tác vụ không?
- **Sửa đổi đề xuất:** markup, tải tài nguyên, error handling hoặc phương án fallback.

### 14.3. Mỗi lần thử chỉ nên thay đổi một điều kiện

Nếu đồng thời:

- tắt JS;
- chặn CSS;
- bật Offline;
- xóa cache;
- đổi URL;

thì rất khó biết thất bại xuất phát từ đâu.

Hãy kiểm tra riêng từng tình huống, sau đó mới phối hợp **hai hoặc nhiều sự cố** để xem ứng dụng có chịu lỗi chồng lỗi không.

### 14.4. Dừng phép chặn sau khi kiểm tra

Quy tắc Request Blocking có thể được giữ khi bạn chuyển sang một trang khác hoặc reload lần sau. Nếu quên, người phát triển có thể tưởng một tài nguyên thật sự hỏng.

Trước khi báo lỗi hệ thống, hãy xác nhận:

- Quy tắc chặn đang bật hay tắt.
- Network đang Offline hay Online.
- Cache có đang bị vô hiệu hóa không.
- Thao tác reload có thật sự áp dụng trạng thái mới không.

---

## 15. Network và Console: tìm nguyên nhân từ dữ kiện

### 15.1. Kiểm tra Network waterfall

Các dấu hiệu:

- Request HTML chờ lâu → có thể là vấn đề máy chủ/kết nối.
- Stylesheet bắt đầu tải sớm nhưng mất nhiều thời gian → có thể trì hoãn render.
- Script ngoài trả 404/blocked → mã không đến browser.
- Ảnh trả 404 → phần hình không xuất hiện.
- API trả 500 → ứng dụng phải hiển thị trạng thái lỗi.
- Module không tải do CORS → Console thường có thông tin chính sách.

Không suy rằng một request xuất hiện cuối waterfall luôn là nguyên nhân chính; phải xét **quan hệ phụ thuộc và mức quan trọng**.

### 15.2. Phân biệt HTTP status

| Tình huống | Ý nghĩa thường gặp |
| --- | --- |
| `200` | Request thành công theo HTTP; vẫn có thể có lỗi nội dung/JS khi sử dụng. |
| `304` | Xác thực cache; không mặc định là lỗi. |
| `404` | URL không tìm thấy. |
| `403` | Không được cấp quyền truy cập theo server. |
| `500` | Server gặp lỗi nội bộ. |
| `(blocked)` hoặc `ERR_BLOCKED...` | Có thể do DevTools, CSP, extension, chính sách môi trường hoặc browser. |
| Network error khác | Cần xem cụ thể lỗi DNS/kết nối/timeout/CORS. |

**Không phải mọi request lỗi đều là cùng một nguyên nhân.** Ví dụ `CORS` có thể làm JavaScript không đọc được response dù server thực sự trả một response; cần xem chi tiết.

### 15.3. Console: đọc stack trace

Nếu Console báo:

```text
TypeError: Cannot read properties of null
```

hãy truy tìm:

1. File và dòng lỗi.
2. Selector nào trả `null`.
3. Phần tử đó có tồn tại trong DOM tại thời điểm script chạy không.
4. Script chạy quá sớm, node bị xóa hay ID viết sai?
5. Chỉ cần xử lý `null` an toàn hay cần sửa HTML/timing?

Không coi một `try/catch` bọc toàn ứng dụng là cách sửa tự động cho mọi lỗi. Cần hiểu nguyên nhân và đảm bảo chức năng thực sự hoạt động.

### 15.4. DevTools Elements: cấu trúc sau parser và script

HTML source có thể chứa:

```html
<button hidden id="nut-danh-dau">Đánh dấu đã đọc</button>
```

Elements khi script thành công có thể cho thấy `hidden` đã bị xóa. Khi script lỗi khởi tạo, `hidden` vẫn còn.

Đây là bằng chứng về **DOM state**.

Nếu phần tử thực sự bị JavaScript xóa, khác với việc nó tồn tại nhưng `hidden` hoặc CSS `display:none`.

### 15.5. Performance giúp phân biệt network và main-thread

Trong điều kiện chậm:

- File JS có thể tải chậm.
- Hoặc đã tải xong nhưng thực thi nặng làm giao diện không phản hồi.
- Hoặc CSS/ảnh render trễ dù HTML có sẵn.

Kiểm tra Network **và** Performance khi cần; `defer`/`async` không tự làm code CPU nặng trở nên nhẹ.

---

## 16. `DOMContentLoaded`, script lỗi và thời điểm khởi tạo

### 16.1. `defer` hỗ trợ truy cập DOM sau parsing

```html
<head>
  <script src="./enhance.js" defer></script>
</head>
<body>
  <button id="nut" type="button">Bấm</button>
</body>
```

Một classic script ngoài có `defer` được thực thi theo lịch sau khi HTML đã được parser xử lý, trước `DOMContentLoaded`, nếu file được tải/parse thành công.

Điều đó giảm nguy cơ script chạy trước khi button tồn tại.

### 16.2. `defer` không sửa được lỗi trong file

Nếu `enhance.js` chứa:

```js
throw new Error("Lỗi trong script");
```

thì `defer` chỉ ảnh hưởng thời điểm script bắt đầu chạy; nó **không chặn exception** hoặc tạo cơ chế fallback.

### 16.3. Script lỗi trước khởi tạo

Nếu code viết:

```js
const api = window.someLibrary.doSomething();

const nut = document.querySelector("#nut");
nut.addEventListener("click", handleClick);
```

và `window.someLibrary` chưa sẵn sàng, script có thể ném lỗi trước khi handler được gắn.

Sửa bằng cách:

- Đảm bảo thứ tự/phụ thuộc thư viện.
- Dùng import tường minh với module khi phù hợp.
- Kiểm tra sự tồn tại của phần phụ thuộc.
- Có trạng thái fallback nếu tính năng không sẵn sàng.

### 16.4. `DOMContentLoaded` không có nghĩa mọi tài nguyên đã xong

Sự kiện `DOMContentLoaded` được phát sau khi HTML được parse và các deferred/module scripts liên quan được xử lý theo quy tắc. Nó không trực tiếp chờ mọi ảnh tải xong.

Một widget cần dữ liệu API vẫn phải **đợi request dữ liệu**, không chỉ đợi DOMContentLoaded.

### 16.5. Cần phân biệt script bị chặn và code logic sai

Nếu Network xác nhận file script bị chặn/404, ưu tiên sửa **tải tài nguyên**.

Nếu Network trả mã script bình thường nhưng Console báo exception, ưu tiên sửa **logic hoặc thứ tự khởi tạo**.

Đừng thay `defer` thành `async` để “sửa” một bug runtime mà chưa hiểu; `async` có thể làm thứ tự thực thi còn khó dự đoán hơn.

---

## 17. Câu chuyện offline, cache và service worker

### 17.1. Offline **sau khi trang đã tải**

Nếu trang HTML, CSS, ảnh đã được tải và hiện trên màn hình, chuyển mạng sang Offline không tự xóa ngay DOM hiện tại. Người dùng vẫn có thể đọc nội dung đã nằm trong trang.

Nhưng khi click link dẫn tới trang chưa cache, request mới có thể thất bại.

### 17.2. Offline **trước khi điều hướng/reload**

Nếu browser cần request HTML mới nhưng không có mạng và không có nguồn offline, **tài liệu có thể không tải**. Bài kiểm tra này giúp xác định **đúng giới hạn** của sản phẩm.

Không ghi testcase mong đợi “trang vẫn hiện offline” khi dự án chưa có chiến lược offline rõ.

### 17.3. Service worker có thể làm thử nghiệm phức tạp

Một service worker đã cài trên origin có thể:

- Trả HTML, CSS hoặc JS từ cache.
- Trả một trang offline thay thế.
- Can thiệp vào request.
- Giữ phiên bản tài nguyên cũ trong một số tình huống.

Do đó, khi thử Request Blocking hoặc Offline:

1. Kiểm tra trang có service worker đang điều khiển không.
2. Ghi lại trạng thái cache/service worker.
3. Nếu cần, dùng môi trường thử sạch hoặc tính năng bypass service worker của DevTools phù hợp.
4. Không xóa dữ liệu website của người dùng thật tùy tiện chỉ để đo.

### 17.4. Không biến cache thành lời hứa sai

Một request đã thành công từ cache trong một lần thử **không chứng minh** nó luôn thành công khi offline. Cache có thể bị xóa, hết hạn hoặc khác chính sách.

Muốn cam kết offline phải có **thiết kế và kiểm thử riêng** cho URL, phiên bản cache, lỗi cài SW và cập nhật nội dung.

---

## 18. Kịch bản kiểm thử kết hợp

Sau khi từng tình huống đơn lẻ đã rõ, có thể kiểm tra lỗi kết hợp.

### 18.1. Mạng chậm + ảnh lỗi

Mục tiêu:

- Văn bản vẫn đến trước/không phải chờ ảnh.
- Kích thước ảnh được dự trù.
- Alt/caption đủ ý nghĩa.
- Không tạo layout shift nghiêm trọng.
- Link vẫn nhận focus và điều hướng.

### 18.2. CSS lỗi + JS thành công

Mục tiêu:

- Nút native vẫn dùng được.
- Trạng thái `aria-pressed` có thể được công bố.
- Nội dung không chỉ biểu thị trạng thái bằng màu.
- Thứ tự DOM, heading và link vẫn hợp lý.

### 18.3. JS lỗi + API không phản hồi

Nếu JS hỏng ngay khi khởi tạo, nhánh error của API trong **chính JS đó** có thể không chạy.

Do đó, nội dung HTML cốt lõi **không nên cần API và handler ấy** để tồn tại. Đây là một giới hạn thiết kế cần nhận diện ngay từ kiến trúc, không chỉ trong `catch`.

### 18.4. Mất mạng sau khi đang nhập form

Nếu form được gửi tới server mà mạng mất:

- Không nên tự xóa dữ liệu người dùng khỏi DOM trước khi biết kết quả.
- Cần thông báo lỗi phù hợp khi ứng dụng có thể phát hiện.
- Có thể cho thử lại theo thiết kế nghiệp vụ và ngữ cảnh dữ liệu.
- Không được tự hứa “dữ liệu đã gửi thành công” khi chưa có xác nhận từ server.

Đối với form gửi HTML native và điều hướng sang kết quả, khả năng giữ dữ liệu khi request thất bại có thể khác nhau theo trình duyệt. Hãy kiểm thử thực tế, đừng coi đó là bảo đảm.

### 18.5. Phân biệt chức năng cốt lõi với tính năng phụ

Một trang tài liệu có thể xác định:

| Tác vụ | Cốt lõi? | Phương án khi lỗi |
| --- | --- | --- |
| Đọc bài học | Có | HTML văn bản có sẵn từ server |
| Điều hướng tới chương khác | Có | `<a href>` thật |
| Xem bảng dữ liệu đã xuất bản | Có | Bảng trong HTML/SSR nếu khả thi |
| Mở giải thích ngắn | Có thể | `<details>` native |
| Đánh dấu yêu thích chỉ trong trang | Phụ | Ẩn nút cho đến khi JS sẵn sàng |
| Thống kê truy cập | Phụ | Không làm hỏng giao diện nếu script lỗi |
| Xem dữ liệu mới từ API | Tùy sản phẩm | Có trạng thái loading/error/empty và retry |
| Gửi đăng ký lên server | Quan trọng | Form native nếu có backend; báo lỗi nếu không thể xác nhận gửi |

Không có một bộ ưu tiên đúng cho mọi sản phẩm. Nhóm phát triển phải xác định **đường dùng tối thiểu cần bảo vệ**.

---

## 19. Những lỗi thường gặp

| Lỗi | Vì sao có hại | Cách sửa |
| --- | --- | --- |
| Chỉ thử khi mạng nhanh | Bỏ qua trạng thái tải dở và race condition | Thử nhiều mức throttling, cache |
| Cho rằng request chậm = request lỗi | Hai hành vi khác nhau | Thử throttle và block riêng |
| Chặn cả Document để thử fallback JS | Không có HTML cho JS chạy | Chặn resource phụ riêng |
| Tắt JS mà không reload | DOM cũ do JS tạo vẫn tồn tại | Disable JavaScript rồi reload |
| Coi `<noscript>` là fallback cho 404 JS | JS vẫn bật khi một file lỗi | Thiết kế HTML cơ bản và trạng thái tăng cường |
| `#app` trống là toàn bộ nội dung | Nếu bundle lỗi, mất trang | SSR/HTML cốt lõi hoặc thông báo có ích |
| Link điều hướng chỉ qua `onclick` | Mất khả năng native khi JS lỗi | `<a href>` |
| Button JS-only luôn hiện từ đầu | Khi script lỗi, bấm vô dụng | Ẩn đến khi handler sẵn sàng |
| `defer` được coi là bắt mọi lỗi JS | Chỉ ảnh hưởng lịch chạy | Xử lý tải phụ thuộc, syntax/runtime |
| Không thử handler sau khi load | Lỗi tương tác không lộ | Click/keyboard, xem Console |
| Spinner không có nhánh lỗi | Người dùng chờ vô hạn | Có success/empty/error/retry |
| `fetch()` không kiểm tra `response.ok` | HTTP 404/500 có thể vẫn resolve | Kiểm tra status trước khi parse |
| `innerHTML` từ API không tin cậy | Có rủi ro XSS và DOM sai | Dùng `textContent` cho văn bản |
| Ảnh kiến thức không có alt | Mất nội dung nếu ảnh lỗi/công nghệ hỗ trợ | Alt đầy đủ và văn bản giải thích |
| Font không có fallback | Chữ có thể không hiển thị như dự kiến | Font stack và kiểm thử dấu tiếng Việt |
| CSS chứa toàn bộ thông báo lỗi | Khi CSS lỗi, mất ý nghĩa | Thông báo bằng HTML text |
| Chỉ dựa vào màu để chỉ lỗi | Người dùng khó nhận biết trạng thái | Text, nhãn, icon phụ trợ |
| JS thay toàn bộ main khi dữ liệu mới về | Có thể mất focus/nội dung cũ | Cập nhật vùng nhỏ, giữ HTML cốt lõi |
| Chọn Offline rồi tin mọi trang phải tải | Không có cache thì HTML không tới | Phân biệt offline reload và subresource block |
| Không ghi trạng thái cache/SW | Kết quả không tái tạo được | Ghi cache, SW, network và viewport |
| Chỉ xem Console, không xem Network | Không biết script tải lỗi hay runtime | Kết hợp hai công cụ |
| Chỉ xem Network, không thử bàn phím | “Tải được” không đồng nghĩa “dùng được” | Tab/Enter/Space và accessibility |
| Không reset Request Blocking | Phát hiện lỗi giả ở lần thử sau | Xóa/tắt quy tắc khi kết thúc |
| Ghi “đã gửi thành công” khi request thất bại | Sai trạng thái nghiệp vụ | Chỉ xác nhận sau khi server phản hồi hợp lệ |
| Chỉ đo một lượt | Dễ bị nhiễu cache/mạng | Lặp lại có kiểm soát |
| Thử trên dữ liệu production nhạy cảm | Có thể gây hậu quả thật | Dùng môi trường/tài khoản thử |

---

## 20. Bài tập thực hành

Hãy trả lời trước khi xem đáp án. Bài tập dựa vào HTML/JS đã học; những URL máy chủ chỉ mang tính minh họa nếu chưa có backend thật.

### Bài 1 — Mạng chậm khác gì request bị chặn?

Giải thích khác biệt giữa:

1. Tải `enhance.js` mất 5 giây nhưng cuối cùng thành công.
2. `enhance.js` trả 404.
3. JavaScript bị tắt trong browser.
4. `enhance.js` tải được nhưng ném lỗi lúc chạy.

Với mỗi tình huống, chọn tab DevTools chính để xác minh.

### Bài 2 — Sửa trang có `#app` trống

Trang hiện tại:

```html
<body>
  <div id="app"></div>
  <script src="./app.js"></script>
</body>
```

Khi script bị chặn, toàn bộ trang trắng. Hãy thiết kế lại một bản HTML tối thiểu có heading, đoạn văn và link tới bài học, rồi chỉ dùng JS để nâng cấp tính năng phụ.

### Bài 3 — Vì sao `<noscript>` không xuất hiện?

Một trang có:

```html
<script src="./enhance.js" defer></script>

<noscript>
  <p>JavaScript không hoạt động.</p>
</noscript>
```

Khi DevTools chặn request `enhance.js`, `<noscript>` vẫn không hiển thị. Đây có phải lỗi trình duyệt không? Vì sao?

### Bài 4 — Chặn CSS

Cho:

```html
<div class="big-heading">Mục tiêu học tập</div>
```

CSS định dạng chữ rất lớn, đậm. Khi chặn stylesheet, người dùng không còn thấy chữ giống heading. Hãy sửa HTML để cấu trúc heading vẫn đúng khi CSS lỗi.

### Bài 5 — Ảnh không tải

Cho:

```html
<img src="./assets/cay-dom.svg" alt="hình">
```

Sơ đồ chứa quan hệ document → html → head/body. Hãy viết lại để cung cấp thông tin phù hợp khi ảnh lỗi và ổn định bố cục.

### Bài 6 — Link phụ thuộc JS

Cho:

```html
<div id="di-bai" onclick="location.href='/bai-hoc/html'">
  Mở bài học HTML
</div>
```

Hãy thay bằng HTML có thể điều hướng bằng bàn phím và không cần JS. Nêu điều kiện để liên kết vẫn truy cập thành công trang đích.

### Bài 7 — Nút JS-only

Viết HTML và JavaScript tối thiểu cho nút “Đánh dấu đã đọc”, sao cho nút **không hiện ra khi file JS không tải** và chỉ được mở sau khi handler đã được gắn.

### Bài 8 — Lỗi runtime sau khi trang tải

Đoạn mã:

```js
nut.addEventListener("click", () => {
  throw new Error("Lỗi thử nghiệm");
});
```

Vì sao chỉ mở trang và quan sát Console có thể không phát hiện lỗi? Hãy liệt kê thao tác cần làm, kể cả bàn phím.

### Bài 9 — `fetch()` trả 500

Cho:

```js
const response = await fetch("/api/lessons");
const data = await response.json();
```

Nếu server trả HTTP 500, `fetch()` có luôn reject không? Hãy sửa code để nhận diện response không thành công.

### Bài 10 — Giữ thông báo khi API lỗi

Thiết kế HTML và pseudocode cho vùng “Bài học mới” có các trạng thái loading, empty, error. Nội dung bài học cốt lõi phải nằm ngoài vùng này và không bị xóa khi request thất bại.

### Bài 11 — Thử Offline

Phân biệt kết quả mong đợi:

1. Trang đã tải xong, sau đó bật Offline nhưng chưa điều hướng.
2. Bật Offline rồi reload một URL chưa có cache/offline fallback.
3. Bật Offline với một service worker đã được lập trình trả HTML cache.

Vì sao không nên ghi cùng một kỳ vọng cho cả ba?

### Bài 12 — Bài thực hành bốn tệp

Dùng dự án ở mục 13:

1. Chặn `styles.css` rồi reload: nội dung nào phải còn?
2. Chặn `enhance.js`: nút có được hiện không?
3. Vào `?demoFault=throw`: Console báo gì và nút thế nào?
4. Vào `?demoFault=click`: khi nào lỗi xuất hiện?
5. Chặn ảnh: người đọc hiểu sơ đồ bằng những nguồn nào?
6. Disable JS và reload: `<details>` có còn mở được không?

### Bài 13 — Bàn phím và công nghệ hỗ trợ

Lập ít nhất sáu phép thử nhằm xác minh khi CSS hoặc JS gặp lỗi, người dùng vẫn có thể tìm heading, Tab qua link, kích hoạt bằng Enter, mở `<details>` và hiểu lỗi khi API không tải.

### Bài 14 — Form và bảo đảm gửi dữ liệu

Một website có:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Nếu JS lỗi, form có thể gửi theo HTML native không? Nếu người dùng Offline, có thể chắc chắn dữ liệu được lưu không? Nêu các điều kiện cần.

### Bài 15 — Lỗi sau khi click

Một nút đã được gắn handler và hiện ra. Khi nhấn, script ném exception trước khi cập nhật giao diện. Hãy đề xuất cách báo lỗi và giữ phần nội dung khác không bị ảnh hưởng. Vì sao `hidden` lúc đầu chưa đủ cho trường hợp này?

### Bài 16 — Viết bug report

Hãy viết báo cáo ngắn cho tình huống: trên mobile, khi giả lập mạng chậm, ảnh hero tải muộn và script phân tích truy cập bị chặn; trang vẫn đọc được nhưng nút phụ chỉ hiện khi script chính chạy xong. Báo cáo phải nêu môi trường, bước tái tạo, kết quả thực tế, kết quả mong đợi và bằng chứng cần thu thập.

---

## 21. Đáp án tự đối chiếu

### Đáp án bài 1

1. **Tải chậm rồi thành công:** Network thể hiện request kéo dài; JS có thể thực thi muộn. Kiểm tra Network và Console sau khi tải.
2. **404:** Network báo status 404; script không chạy từ tài nguyên đó. Console có thể báo lỗi tải.
3. **Disable JS:** script không chạy do chính sách trình duyệt, không đồng nghĩa URL file hỏng. Tắt JS rồi reload, xem DOM và `<noscript>`.
4. **Runtime error:** file có thể trả 200, nhưng Console báo exception và stack trace. Không sửa bằng cách chỉ thay URL request.

### Đáp án bài 2

Ví dụ:

```html
<main>
  <h1>Học HTML</h1>
  <p>Khám phá cấu trúc tài liệu và cách tạo DOM.</p>
  <a href="/bai-hoc/html">Mở bài học HTML</a>

  <button id="nut-nang-cao" type="button" hidden>
    Mở tính năng nâng cao
  </button>
</main>

<script src="./app.js" defer></script>
```

Script chỉ xử lý nút nâng cao và bỏ `hidden` khi handler sẵn sàng. Khi script lỗi, nội dung và link vẫn có; URL đích phải được phục vụ đúng thì điều hướng mới thành công.

### Đáp án bài 3

Không phải lỗi trình duyệt. JavaScript vẫn **được bật**, chỉ file `enhance.js` không tải được. `<noscript>` không tự là một cơ chế bắt lỗi của từng request hoặc exception.

Cần thiết kế nội dung cốt lõi trong HTML và chỉ bật những điều khiển JS-only khi sẵn sàng.

### Đáp án bài 4

Dùng heading thật:

```html
<h2>Mục tiêu học tập</h2>
```

CSS có thể tăng cỡ chữ, nhưng **ngữ nghĩa heading** đến từ HTML.

### Đáp án bài 5

```html
<figure>
  <img
    src="./assets/cay-dom.svg"
    alt="Sơ đồ: Document chứa html; html gồm head và body."
    width="640"
    height="280"
  >
  <figcaption>Cấu trúc cơ bản của tài liệu HTML.</figcaption>
</figure>

<p>
  Trình duyệt tạo một cây DOM gồm html, head và body
  khi phân tích tài liệu HTML.
</p>
```

Có alt, kích thước và đoạn mô tả bằng văn bản.

### Đáp án bài 6

```html
<a href="/bai-hoc/html">Mở bài học HTML</a>
```

Liên kết có ngữ nghĩa link và hành vi Tab/Enter native. Khi có mạng, máy chủ phải cung cấp URL `/bai-hoc/html`; nếu offline và không cache, điều hướng mới vẫn có thể thất bại.

### Đáp án bài 7

HTML:

```html
<button
  id="da-doc"
  type="button"
  aria-pressed="false"
  hidden
>
  Đánh dấu đã đọc
</button>
```

JavaScript:

```js
const nut = document.querySelector("#da-doc");

if (nut) {
  nut.addEventListener("click", () => {
    const hienTai = nut.getAttribute("aria-pressed") === "true";
    nut.setAttribute("aria-pressed", String(!hienTai));
  });

  nut.hidden = false;
}
```

Nút không hiện nếu script không chạy được trước khi gắn handler.

### Đáp án bài 8

Lỗi nằm **trong click handler**, nên nó chỉ phát sinh khi sự kiện xảy ra. Phải:

1. Chờ trang tải.
2. Tab tới button.
3. Nhấn Enter hoặc Space.
4. Quan sát phản hồi và trạng thái.
5. Mở Console xem exception.
6. Kiểm tra ứng dụng còn điều hướng và đọc nội dung khác được không.

### Đáp án bài 9

`fetch()` không mặc định reject chỉ vì HTTP status là 500. Sửa:

```js
const response = await fetch("/api/lessons");

if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const data = await response.json();
```

Code gọi cần xử lý lỗi qua `try/catch` nếu muốn thông báo người dùng.

### Đáp án bài 10

HTML cốt lõi:

```html
<main>
  <h1>Học HTML</h1>
  <p>Nội dung chính đã được đưa vào trang.</p>

  <section aria-labelledby="bai-moi">
    <h2 id="bai-moi">Bài học mới</h2>
    <p id="trang-thai" role="status">
      Chưa yêu cầu dữ liệu bổ sung.
    </p>
    <ul id="danh-sach-moi"></ul>
  </section>
</main>
```

Pseudocode:

```text
Khi yêu cầu: hiển thị "Đang tải..."
Nếu HTTP không thành công: hiển thị "Không tải được..."
Nếu dữ liệu là danh sách rỗng: hiển thị "Chưa có bài..."
Nếu có dữ liệu: tạo <li> bằng textContent và cập nhật thông báo
Cuối request: mở lại nút thử lại nếu phù hợp
Không xóa <h1> và đoạn nội dung cốt lõi
```

### Đáp án bài 11

1. Trang đã tải: DOM và nội dung đã có thường vẫn đọc được khi chuyển Offline, nhưng request mới có thể thất bại.
2. Offline rồi reload URL chưa cache: browser có thể không lấy được HTML chính, không có trang để hiển thị.
3. Service worker hợp lệ có thể trả HTML cache/offline fallback, nhưng phụ thuộc chính sách cache và trạng thái SW.

Không dùng cùng kỳ vọng vì chúng có **nguồn tài liệu khác nhau** tại thời điểm cần tải.

### Đáp án bài 12

1. Chặn CSS: văn bản, heading, list, link, `<details>` phải còn về cấu trúc/ngữ nghĩa.
2. Chặn JS: nút đánh dấu vẫn `hidden`.
3. `?demoFault=throw`: Console báo lỗi khởi tạo có chủ đích; nút không hiện.
4. `?demoFault=click`: lỗi phát sinh **khi nhấn nút**.
5. Ảnh lỗi: alt/caption và đoạn văn giải thích giữ nội dung chính.
6. Disable JS rồi reload: `<details>` vẫn mở/đóng với browser hỗ trợ.

### Đáp án bài 13

Ví dụ checklist:

1. Dùng các phím điều hướng heading của trình đọc màn hình; kiểm tra h1/h2 rõ ràng.
2. Tab đến từng link; tên link cho biết đích.
3. Nhấn Enter trên link; fragment navigation hoạt động.
4. Mở `<details>` bằng bàn phím.
5. Disable JS rồi reload; HTML cốt lõi vẫn có.
6. Chặn CSS rồi reload; thứ tự đọc vẫn hợp lý.
7. Khi API lỗi, có thông báo bằng văn bản, không chỉ màu.
8. Không xóa node đang focus khi cập nhật thông báo.
9. Kiểm tra ảnh có alt phù hợp khi chặn request ảnh.

### Đáp án bài 14

Form HTML native có thể gửi request mà không cần JS khi browser hỗ trợ, máy chủ cung cấp endpoint, điều kiện mạng cho phép và dữ liệu đạt các ràng buộc HTML.

Nhưng **không thể bảo đảm server đã lưu** chỉ vì người dùng bấm Submit. Khi Offline, POST có thể thất bại; một ứng dụng cần thông báo/thiết kế riêng nếu muốn lưu tạm và gửi lại. Bảo mật, xác thực và validation phía server vẫn bắt buộc theo yêu cầu nghiệp vụ.

### Đáp án bài 15

Có thể:

- Kiểm tra điều kiện trước khi xử lý.
- Dùng `try/catch` quanh một thao tác có khả năng thất bại khi thích hợp.
- Cập nhật thông báo lỗi trong vùng text có thể đọc.
- Không xóa nội dung chính.
- Giữ/khôi phục trạng thái nút và focus hợp lý.
- Cung cấp retry nếu tác vụ thật sự có thể thử lại.

`hidden` lúc đầu chỉ chứng minh handler đã được gắn **ở thời điểm hiện nút**, không chứng minh handler sẽ không gặp lỗi về sau.

### Đáp án bài 16

Một báo cáo ví dụ:

```text
Tiêu đề: Mobile, mạng chậm – kiểm tra ảnh hero và script phụ bị chặn

Môi trường:
- Trình duyệt X, phiên bản Y
- Viewport mobile 390px
- Network throttling: cấu hình chậm đã ghi
- Cache: disabled trong DevTools
- Request Blocking: URL script analytics cụ thể

Bước tái tạo:
1. Mở DevTools, đặt viewport và throttling.
2. Chặn script analytics.
3. Reload trang.
4. Quan sát Network, Console và thao tác Tab/Enter.

Thực tế:
- Heading, nội dung và link vẫn dùng được.
- Ảnh hero xuất hiện muộn.
- Script analytics bị chặn.
- Nút phụ chỉ hiện sau khi script chính gắn handler.

Mong đợi:
- Tác vụ HTML cốt lõi không phụ thuộc script analytics.
- Nút phụ không hiển thị khi handler chưa sẵn sàng.
- Ảnh có alt/kích thước và không làm mất nội dung khi đến muộn.

Bằng chứng:
- Network waterfall và status của ảnh/script.
- Console lỗi tương ứng.
- Thời điểm nút được bỏ hidden trong Elements.
- Kết quả Tab/Enter, ảnh chụp viewport.
```

Không kết luận ảnh tải muộn là lỗi nếu chưa có yêu cầu tốc độ cụ thể và phép đo nhất quán; nó là dấu hiệu để phân tích hiệu năng.

---

## 22. Checklist trước khi phát hành trang

1. **Nội dung cốt lõi có nằm trong HTML/SSR không?** Không bắt người dùng đợi JS chỉ để đọc phần cơ bản nếu có thể tránh.
2. **Heading đúng cấp không?** Không dùng CSS thay ngữ nghĩa HTML.
3. **Điều hướng là `<a href>` thật không?** Có thể dùng Tab/Enter và có URL đích cụ thể.
4. **Form có label, name, method, action phù hợp không?** Endpoint server phải tồn tại để hoàn thành nghiệp vụ.
5. **Ảnh có alt và kích thước không?** Có mô tả bằng chữ nếu hình mang kiến thức.
6. **Font có fallback không?** Kiểm tra văn bản tiếng Việt.
7. **CSS bị chặn thì nội dung còn đọc được không?** Không chỉ dựa vào màu hoặc generated content.
8. **JavaScript bị tắt rồi reload thì sao?** Nội dung và HTML native vẫn hoạt động theo thiết kế.
9. **Script bị chặn nhưng JS vẫn bật thì sao?** Không nhầm với `<noscript>`.
10. **Syntax/runtime error có làm trang trắng không?** Kiểm tra fallback.
11. **Có thử lỗi trong click handler không?** Không chỉ mở trang và quan sát.
12. **Nút JS-only có được ẩn đến khi handler sẵn sàng không?** Tránh điều khiển vô dụng.
13. **API có loading/success/empty/error không?** Không spinner vô tận.
14. **`fetch()` có kiểm tra HTTP status không?** `response.ok` phù hợp.
15. **Lỗi API có được thông báo bằng văn bản không?** Thử lại nếu hợp lý.
16. **Có giữ dữ liệu người dùng khi tác vụ lỗi không?** Không phá form/focus tùy tiện.
17. **Có kiểm thử với Network throttling không?** Ghi rõ cấu hình, cache, viewport.
18. **Có chặn thử từng CSS/JS/ảnh/font không?** Mỗi tài nguyên một kịch bản.
19. **Có phân biệt Offline reload với subresource failure không?** Không hứa offline không có cache.
20. **Có service worker không?** Ghi trạng thái/bypass phù hợp khi chẩn đoán.
21. **Đã kiểm tra Console/Network cùng lúc chưa?** Tách lỗi tải khỏi lỗi runtime.
22. **Đã kiểm tra màn hình hẹp và zoom lớn chưa?** Không che nội dung hoặc focus.
23. **Đã thử bàn phím và công nghệ hỗ trợ chưa?** Tên, role, trạng thái và thứ tự đọc rõ ràng.
24. **Đã đặt lại các tùy chọn lỗi sau khi thử chưa?** Request Blocking, Offline, Disable JS, cache.
25. **Đã ghi báo cáo có thể tái tạo chưa?** Môi trường, bước, thực tế, mong đợi, bằng chứng.
26. **Đã kiểm thử lại sau khi sửa chưa?** Cùng điều kiện mạng và phép chặn ban đầu.
27. **Có xác nhận thành công nghiệp vụ từ server không?** Không báo “đã lưu” khi request không thành công.
28. **Có tránh mã kiểm thử gây lỗi tồn tại trong production không?** Gỡ công tắc lỗi trước khi phát hành.

---

## 23. Tài liệu tham khảo

- [MDN – Progressive enhancement](https://developer.mozilla.org/en-US/docs/Glossary/Progressive_Enhancement): tư duy triển khai chức năng cơ bản trước, tăng cường sau.
- [MDN – The `<noscript>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript): điều kiện hiển thị nội dung thay thế cho môi trường không chạy script.
- [MDN – The `<script>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): script ngoài, `defer`, `async` và thời điểm thực thi.
- [MDN – Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): request, response, lỗi mạng và `response.ok`.
- [MDN – `AbortController`](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): hủy các request có hỗ trợ signal.
- [MDN – The `<img>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): ảnh, văn bản thay thế và kích thước.
- [MDN – The `<details>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): chức năng mở rộng nội dung native.
- [MDN – Network Information API and performance documentation](https://developer.mozilla.org/en-US/docs/Web/Performance): tổng quan hiệu năng web và tài nguyên.
- [Chrome DevTools – Network panel](https://developer.chrome.com/docs/devtools/network/): quan sát request, cache, mô phỏng mạng và lỗi tài nguyên.
- [Chrome DevTools – Disable JavaScript](https://developer.chrome.com/docs/devtools/javascript/disable/): kiểm thử trang khi JavaScript bị tắt.
- [Chrome DevTools – Block network requests](https://developer.chrome.com/docs/devtools/network-request-blocking/): mô phỏng tài nguyên bị chặn.
- [W3C WAI – Easy Checks: A First Review of Web Accessibility](https://www.w3.org/WAI/test-evaluate/preliminary/): các kiểm tra sơ bộ về khả năng tiếp cận.
- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): cơ chế parse HTML, phần tử native và mô hình tải tài nguyên.

**Ghi nhớ cốt lõi:** Kiểm thử một trang HTML đáng tin cậy phải có **ít nhất ba kịch bản độc lập**: mạng chậm, tài nguyên bị chặn và JavaScript gặp lỗi khi thực thi. Hãy quan sát đồng thời **Network, Console, DOM và thao tác thật**, tắt JavaScript rồi reload để kiểm tra HTML native, và thử cả lỗi khi người dùng nhấn nút. HTML có ngữ nghĩa, liên kết thật, ảnh có văn bản thay thế, form với đường gửi phù hợp và điều khiển tăng cường chỉ mở khi sẵn sàng sẽ giúp người học tiếp tục sử dụng phần cốt lõi ngay cả khi CSS, ảnh, font hoặc JavaScript tải chậm hay gặp lỗi. Chỉ tuyên bố **offline hoặc gửi dữ liệu thành công** khi hệ thống thực sự có cơ chế hỗ trợ và đã được kiểm chứng.
