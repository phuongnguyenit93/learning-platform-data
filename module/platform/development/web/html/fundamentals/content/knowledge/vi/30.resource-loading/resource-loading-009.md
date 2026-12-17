# Integrity và kiểm tra nội dung tài nguyên ngoài

Trong chương **Tải tài nguyên** của **WEB_HTML**, một trang HTML thường không chỉ gồm nội dung do chính website lưu trữ. Trang có thể tham chiếu đến JavaScript, stylesheet hoặc tài nguyên khác từ CDN, nhà cung cấp thư viện, nền tảng phân tích và các hệ thống phân phối nội dung. Nhờ vậy, website tận dụng được hạ tầng và các tệp đã được chuẩn bị sẵn; tuy nhiên, trang đang **đặt niềm tin vào nội dung mà một hệ thống khác trả về**.

Giả sử website tải một script từ CDN. Khi đường dẫn còn hoạt động, trình duyệt vẫn có thể nhận phản hồi HTTP thành công, nhưng **nội dung script có thể đã bị thay đổi** so với phiên bản mà đội phát triển duyệt trước đó. Thay đổi có thể do cập nhật nhầm, triển khai không đồng nhất, tệp bị sửa trên CDN hoặc sự cố chuỗi cung ứng. Với JavaScript, tác động không chỉ là “giao diện khác một chút”: mã tải về có thể thực thi với quyền của trang nếu được trình duyệt cho phép.

**Subresource Integrity (SRI)** là một cơ chế cho phép tài liệu HTML chỉ định **dấu vân tay mật mã** (*cryptographic digest*) mà tài nguyên tải về phải khớp. Trình duyệt kiểm tra nội dung và **từ chối sử dụng tài nguyên nếu không khớp**. Đây là một lớp phòng vệ mạnh đối với những tệp đã được xác định rõ phiên bản, nhưng **không phải cơ chế chứng minh một thư viện an toàn tuyệt đối** và cũng không thay thế kiểm tra nguồn gốc, cấu hình CORS, chính sách bảo mật hoặc phương án dự phòng.

Bài học sẽ hướng dẫn từ mô hình đe dọa đến cú pháp `integrity`, cách tạo giá trị bằng tệp thực tế, phối hợp `crossorigin`/CORS, chẩn đoán bằng DevTools, quản lý phiên bản, kiểm tra nội dung tài nguyên ngoài và thiết kế HTML vẫn **có ngữ nghĩa, dễ tiếp cận và hữu ích khi tài nguyên ngoài không tải được**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **tài nguyên ngoài**, CDN và rủi ro chuỗi cung ứng khi HTML tham chiếu script hoặc stylesheet từ origin khác.
2. Nêu đúng cơ chế của **Subresource Integrity** và giới hạn: hash kiểm tra tính khớp nội dung, không đánh giá mã có đáng tin hoặc vô hại hay không.
3. Viết `integrity="sha384-..."` trên `<script src>` và `<link rel="stylesheet">` với giá trị hash **được tạo từ tệp đã xác minh**.
4. Phân biệt **SHA-256**, **SHA-384**, **SHA-512**, cách biểu diễn **Base64**, và vì sao không thể dùng chuỗi hash giả hoặc mã hex làm SRI metadata.
5. Hiểu quy tắc kiểm tra khi có nhiều digest cùng thuật toán hoặc khác thuật toán.
6. Cấu hình `crossorigin="anonymous"` và yêu cầu **CORS** đối với tài nguyên cross-origin có SRI; không nhầm chúng với quyền thực thi script.
7. Tạo và kiểm tra SRI ở bước build/release từ đúng bytes được phân phối, không tính hash từ phản hồi không tin cậy ngay lúc chạy rồi tự chấp nhận.
8. Chẩn đoán lỗi hash mismatch, CORS, URL, MIME, CSP, content negotiation và cache bằng Network/Console.
9. Thiết kế fallback: nội dung HTML chính và liên kết/form quan trọng không phụ thuộc hoàn toàn vào script CDN.
10. Xây dựng quy trình cập nhật version, hash và kiểm thử staging/production với cả kịch bản CDN bị chặn hoặc chậm.
11. Phân biệt SRI với **HTTPS/TLS**, **Content Security Policy (CSP)**, chính sách referer và chính sách integrity ở cấp HTTP.
12. Kiểm tra chất lượng tài nguyên ngoài qua nguồn gốc, bản phát hành, quyền sử dụng, hành vi runtime và mức ảnh hưởng đến khả năng tiếp cận.

## 2. Tài nguyên ngoài là gì và vì sao cần kiểm tra?

**Origin** trên web được xác định chủ yếu bởi **scheme, hostname và port**. Hai URL ở hai subdomain khác nhau thường là **khác origin**, ngay cả khi cùng một tổ chức quản lý.

Ví dụ tài liệu:

```text
Trang HTML:
https://learning.example.org/khoa-hoc/html

Tài nguyên cùng origin:
https://learning.example.org/assets/site.css

Tài nguyên khác origin:
https://cdn.example.net/libs/ui/4.2.0/ui.min.js
https://static.vendor.example/assets/theme.css
```

Một trang có thể tải script ngoài theo cách rất đơn giản:

```html
<script src="https://cdn.example.net/libs/ui/4.2.0/ui.min.js"
        defer></script>
```

Hoặc stylesheet:

```html
<link rel="stylesheet"
      href="https://static.vendor.example/assets/theme.css">
```

**Các URL trên chỉ minh họa cấu trúc**, không phải tài nguyên được xác minh hoặc được bảo đảm tồn tại.

### 2.1. Các tình huống rủi ro

| Tình huống | Điều có thể xảy ra | SRI giải quyết được phần nào? |
|---|---|---|
| CDN trả nhầm phiên bản file | Tệp JS/CSS không còn giống bản phát hành đã kiểm tra. | Có, nếu hash được ghim đúng bản đã duyệt và trình duyệt hỗ trợ. |
| Một tệp trên CDN bị sửa trái phép | Nội dung khác bytes mà trang đã kỳ vọng. | Có thể chặn tệp đã bị đổi; không giúp xác minh nội dung gốc đã tốt. |
| URL `latest` thay đổi hằng ngày | Bản cập nhật làm hash cũ không khớp, tính năng bị chặn. | SRI chặn thay đổi; phải sửa **chiến lược ghim version**, không bỏ hash cho tiện. |
| Nhà phát triển đã tin một script độc hại từ đầu | Hash được tính từ chính script độc hại ấy. | **Không**: bytes vẫn đúng với hash. Cần đánh giá thư viện/nguồn gốc. |
| Trang HTML gốc bị kẻ tấn công sửa cùng hash | Kẻ tấn công đổi cả URL hoặc `integrity`. | **Không** bảo vệ khỏi việc chính tài liệu tin cậy bị thay đổi. |
| Tài nguyên tải thất bại vì CORS | Browser không có phản hồi đọc được để kiểm tra SRI. | SRI không tự cấp quyền CORS; phải sửa cấu hình phía máy chủ. |
| CSS/JS bị CDN chặn hoặc mạng chậm | Tài nguyên không đến hoặc đến muộn. | SRI **không** làm tài nguyên tải nhanh hơn; cần HTML dự phòng. |
| Một font/ảnh từ bên thứ ba bị lỗi | Giao diện có thể thiếu glyph/ảnh. | `integrity` trên script/link không tự bảo vệ mọi font, img, video hoặc API. |

SRI hữu ích nhất khi bạn đã biết **chính xác nội dung tệp đáng tin cậy cần được sử dụng**, có thể tạo hash trong pipeline phát hành và **không chấp nhận file bị thay đổi ngoài quy trình**.

### 2.2. Khái niệm “kiểm tra nội dung” rộng hơn hash

Trước khi cho một thư viện ngoài xuất hiện trên website, nhóm phát triển còn cần cân nhắc:

- **Nguồn gốc:** thư viện thuộc dự án/nhà cung cấp nào, bản phát hành nào?
- **Chất lượng:** mã đã được kiểm tra, thử nghiệm, đánh giá rủi ro bảo mật chưa?
- **Giấy phép và điều kiện sử dụng:** có phù hợp với dự án không?
- **Phạm vi quyền:** script có cần chạy trong origin của trang, hay có thể cô lập trong iframe hoặc loại bỏ?
- **Phụ thuộc:** có nạp thêm script động, import module, request đến các bên thứ ba hay không?
- **Khả năng phục hồi:** khi CDN lỗi, nội dung/form/liên kết chính có còn hoạt động?
- **Theo dõi phát hành:** có biết khi nào phiên bản và nội dung đổi không?

SRI **kiểm tra một thuộc tính rất cụ thể: bytes tài nguyên có khớp digest đã được tin cậy từ trước không**. Nó là một phần của kiểm soát chuỗi cung ứng, không phải toàn bộ quy trình.

## 3. SRI hoạt động ở thời điểm nào?

Luồng khái niệm:

```text
1. Đội phát triển xác nhận một tệp JS/CSS đã được duyệt.
                 |
                 v
2. Tạo hash (ví dụ SHA-384) từ bytes của tệp đó.
                 |
                 v
3. Phát hành HTML chứa URL version-pinned + integrity hash.
                 |
                 v
4. Trình duyệt thấy <script> hoặc <link> có integrity.
                 |
                 v
5. Browser tải response theo quy tắc fetch/CORS phù hợp.
                 |
                 v
6. Browser tính digest của nội dung tài nguyên.
                 |
          +------+------+
          |             |
          v             v
       Khớp hash      Không khớp hash
          |             |
          v             v
      Có thể dùng     Chặn tài nguyên
      nếu các điều    như lỗi tải, không
      kiện khác đạt   thực thi/áp dụng
```

**Lưu ý:** “khớp SRI” chỉ là **một điều kiện**. Trình duyệt vẫn có thể từ chối tài nguyên vì CSP, CORS, MIME, network error, sandbox hoặc những chính sách khác.

### 3.1. Thuật toán, digest và biểu diễn

Một giá trị integrity có dạng:

```text
integrity="<thuật-toán>-<base64-của-digest>"
```

Ví dụ về cấu trúc:

```text
sha384-<BASE64_DIGEST_THUC_TE>
```

**Dòng trên là placeholder minh họa, không phải giá trị dùng được**. Trong HTML thực, không bao gồm dấu `<`/`>` hoặc chữ placeholder; phải thay bằng digest Base64 thật từ file đã xác nhận.

Các thuật toán được hỗ trợ phổ biến cho SRI:

| Tiền tố | Thuật toán | Kích thước digest | Cách dùng |
|---|---|---:|---|
| `sha256-` | SHA-256 | 256 bit | Hợp lệ và vẫn được hỗ trợ. |
| `sha384-` | SHA-384 | 384 bit | Lựa chọn phổ biến cho tài nguyên phiên bản cố định. |
| `sha512-` | SHA-512 | 512 bit | Hợp lệ, digest dài hơn. |

Một digest SHA-384 có 48 byte, khi Base64 hóa thường là **64 ký tự**. Không dán chuỗi hex 96 ký tự của SHA-384 vào `integrity` rồi giả định trình duyệt tự chuyển đổi; định dạng yêu cầu **Base64**.

### 3.2. Hash là dấu vân tay của **nội dung**, không phải URL

Hai tệp có cùng tên/URL nhưng khác một dấu cách, dòng mới, ký tự mã nguồn hoặc comment sẽ tạo digest khác với xác suất áp đảo. Ngược lại, việc đổi tên file nhưng giữ **bytes y hệt** sẽ giữ cùng digest.

Điều quan trọng:

- Đừng tính hash từ **chuỗi URL**.
- Đừng tính hash từ tên package hoặc số phiên bản.
- Đừng tính hash của file ở môi trường local nếu CDN thực tế trả **một file đã bị minify/biến đổi khác**.
- Đừng bỏ hash sau khi thấy nó gây lỗi; cần xác minh **tệp và quy trình phát hành**.
- Hash phải được lấy từ **đúng nội dung tài nguyên được phát hành** đã được duyệt.

HTTP `Content-Encoding` như gzip/br là một phần của cơ chế vận chuyển. Tránh tự so sánh bừa hash của gói nén khác với asset gốc; công cụ build và trình duyệt cần được đối chiếu theo quy tắc xử lý body nội dung của Fetch/SRI. Trong thực hành, hãy tạo SRI từ **tệp JS/CSS đã build để phân phối** và kiểm thử URL thật trong browser.

### 3.3. SRI không xác nhận “an toàn về mặt ý nghĩa”

Một file JS có thể chứa logic ghi nhận dữ liệu quá mức, gọi request tới domain không mong muốn hoặc thay đổi giao diện gây nhầm lẫn, nhưng vẫn có digest hợp lệ. SRI sẽ cho phép file đó nếu bytes khớp. Do đó, trước khi ghim hash cần **đánh giá nội dung được ghim**, không chỉ tính hash tự động rồi đưa lên production.

## 4. Cú pháp `integrity` với `<script>` và `<link>`

### 4.1. Script phiên bản cố định

Ví dụ cấu trúc HTML:

```html
<script
  src="https://cdn.example.net/lib/4.2.0/ui.min.js"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"
  referrerpolicy="no-referrer"
  defer></script>
```

Đây **chỉ là mẫu**, không thể xác minh thực tế trước khi thay hash. Thuộc tính:

- `src` trỏ tới file script cụ thể.
- `integrity` chứa digest mong đợi.
- `crossorigin="anonymous"` yêu cầu CORS cho tài nguyên cross-origin theo ngữ cảnh tương ứng, thường không gửi credential cross-origin.
- `referrerpolicy="no-referrer"` hạn chế gửi thông tin `Referer` đến bên thứ ba.
- `defer` cho script classic tải ngoài giúp trì hoãn thực thi đến sau khi HTML được parse; nó **không** làm script có SRI bảo mật hơn.

### 4.2. Stylesheet ngoài

```html
<link
  rel="stylesheet"
  href="https://cdn.example.net/lib/4.2.0/ui.min.css"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"
  referrerpolicy="no-referrer">
```

Nếu hash không khớp, trình duyệt không áp dụng stylesheet ấy. Nội dung HTML vẫn có thể xuất hiện với kiểu mặc định hoặc CSS khác.

**Đừng dùng một hash JS cho CSS** hoặc ngược lại: mỗi digest phải được tính từ bytes của **chính tệp được tải**.

### 4.3. Cùng origin có cần `crossorigin`?

Tệp cùng origin cũng có thể dùng SRI:

```html
<script src="/assets/app-v1.js"
        integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
        defer></script>
```

Trình duyệt có quyền đọc response same-origin để kiểm tra hash, nên **không có yêu cầu CORS cross-origin** như với CDN khác origin. Có thể khai báo `crossorigin="anonymous"` nếu cấu hình thống nhất, nhưng không nên nói rằng cùng-origin bắt buộc phải cấp `Access-Control-Allow-Origin`.

### 4.4. SRI còn liên quan một số kiểu `<link>` nạp trước

Tài liệu web hiện đại cũng mô tả SRI cho:

- `<link rel="stylesheet">`.
- `<link rel="preload">` với các loại tài nguyên được hỗ trợ trong ngữ cảnh tải.
- `<link rel="modulepreload">`.

Ví dụ minh họa phần preload cho script **cần được xác minh cả ở khai báo preload và nơi sử dụng thực tế**:

```html
<link
  rel="preload"
  href="/assets/dashboard-v2.js"
  as="script"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous">

<script
  src="/assets/dashboard-v2.js"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"
  defer></script>
```

Sự phối hợp URL, mode/CORS, `as` và hash giúp trình duyệt có khả năng tái sử dụng kết quả preload hợp lệ thay vì tải không khớp ngữ cảnh. Việc thêm preload **không tự cải thiện hiệu năng trong mọi trang**; cần đo bằng Network/Performance và xem mức hỗ trợ trình duyệt mục tiêu.

**Phạm vi quan trọng:** không nên suy ra rằng chỉ cần đặt `integrity` cho một script module đầu vào là **mọi module import động/bản phụ thuộc trong graph đều được ghim tự động**. Hãy kiểm soát toàn bộ các request và chuỗi phụ thuộc theo cách build/runtime thực sự hoạt động.

## 5. CORS và `crossorigin`: hai cơ chế phối hợp, không thay thế nhau

### 5.1. Vì sao cross-origin SRI cần CORS?

Khi trang tải một tài nguyên từ origin khác bằng chế độ `no-cors`, response có thể ở trạng thái **opaque** đối với luồng kiểm tra phù hợp. Trình duyệt không thể sử dụng response opaque đó để hoàn thành xác minh SRI theo quy tắc áp dụng cho cross-origin subresource.

Vì vậy, với script/stylesheet cross-origin có `integrity`, bạn cần:

1. Cấu hình phần tử HTML dùng **CORS request mode**, thường với `crossorigin="anonymous"`.
2. Máy chủ/CDN trả **CORS response header** cho phép origin của trang tải tài nguyên.
3. Hash nội dung phải **khớp** với digest đã khai báo.

```html
<script
  src="https://cdn.example.net/ui/4.2.0/ui.min.js"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"></script>
```

Ví dụ response phổ biến cho file công khai:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=31536000, immutable
```

`Access-Control-Allow-Origin: *` có thể phù hợp với tài nguyên CDN công khai dùng yêu cầu **không có credential**. Đây là ví dụ cấu hình, không phải bộ header bắt buộc mọi CDN phải trả y hệt.

### 5.2. `anonymous` và `use-credentials`

| Giá trị | Ý nghĩa thực dụng | Lưu ý |
|---|---|---|
| `crossorigin="anonymous"` | Tải theo CORS, thường không gửi credential đến origin khác. | Phù hợp đa số script/CSS công khai ở CDN. |
| `crossorigin="use-credentials"` | Yêu cầu CORS kèm credentials. | Server cần trả origin cụ thể, `Access-Control-Allow-Credentials: true`; không dùng wildcard `*` cho phản hồi credentialed. |
| **Không có `crossorigin`** | Một số loại subresource classic có thể dùng `no-cors` mặc định. | Với cross-origin SRI, cấu hình thiếu có thể làm request bị chặn vì không kiểm tra được. |

Trong tài liệu học nhập môn, **chọn `anonymous` cho CDN công khai** thường đơn giản và an toàn hơn so với yêu cầu cookie từ bên thứ ba. Không bật `use-credentials` chỉ để “thử sửa lỗi SRI”, vì nó thay đổi cách gửi thông tin nhận dạng và cần CORS tương ứng.

### 5.3. Không nhầm CORS với SRI

- **CORS** trả lời: response từ origin khác có được sử dụng trong chế độ request này không?
- **SRI** trả lời: nội dung được trả về có **khớp digest tin cậy đã khai báo** không?

Một CDN có thể cấu hình CORS đúng nhưng tệp **sai hash**; browser vẫn chặn SRI. Ngược lại, bytes có hash đúng nhưng thiếu CORS phù hợp thì browser vẫn có thể **không sử dụng** tài nguyên.

### 5.4. `referrerpolicy` và quyền riêng tư

`referrerpolicy="no-referrer"` trên `script` hoặc `link` yêu cầu không gửi header `Referer` cho request ấy, tùy ngữ cảnh. Đây là lớp bảo vệ **thông tin URL trang nguồn**, không phải cơ chế kiểm tra bytes.

```html
<link
  rel="stylesheet"
  href="https://static.vendor.example/theme-v3.css"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"
  referrerpolicy="no-referrer">
```

Không có một thuộc tính đơn lẻ thay thế cả ba mục tiêu: **CORS** cho cơ chế request, **SRI** cho nội dung, **referrer policy** cho hạn chế thông tin giới thiệu.

## 6. Nhiều hash trong cùng `integrity`

Giá trị `integrity` có thể chứa **nhiều token** phân tách bằng khoảng trắng. Điều này hữu ích khi một URL có thể trả về **một trong một vài bản được phê duyệt trước**, nhưng cần hiểu quy tắc lựa chọn thuật toán.

### 6.1. Hai hash của cùng thuật toán

Ví dụ dạng:

```html
<script
  src="/assets/app-versioned.js"
  integrity="sha384-BASE64_CUA_BAN_A sha384-BASE64_CUA_BAN_B"
  defer></script>
```

**Đây là placeholder**, không phải hash hợp lệ để chạy. Nếu cả hai token đều dùng SHA-384 và có digest Base64 thật, trình duyệt có thể cho phép response khớp **một trong các digest đã liệt kê**.

Tình huống này chỉ phù hợp khi **cả bản A và B đều đã được kiểm tra và được phép phát hành**. Đừng đưa hash của một bản chưa xem xét vào danh sách chỉ để hết lỗi.

### 6.2. Khác thuật toán: chọn loại mạnh nhất hiện có

Giả sử:

```html
<script
  src="/assets/app.js"
  integrity="sha256-BASE64_CUA_A sha384-BASE64_CUA_B"
  defer></script>
```

Nếu có token SHA-256 và SHA-384 hợp lệ, browser **chọn nhóm của thuật toán mạnh nhất** (ở đây là SHA-384) để kiểm tra; không dùng SHA-256 như “phương án dự phòng” khi SHA-384 không khớp.

Quy tắc sức mạnh trong các thuật toán được hỗ trợ hiện nay:

```text
SHA-512 > SHA-384 > SHA-256
```

Kết quả:

- Nhiều hash **cùng thuật toán mạnh nhất**: khớp bất kỳ hash nào trong nhóm ấy có thể được chấp nhận.
- Hash ở **thuật toán yếu hơn** không làm fallback cho hash mạnh hơn không khớp.
- Một token không hợp lệ hoặc chưa được hỗ trợ không nên được xem là lớp bảo vệ hữu ích.

Thông thường **một hash SHA-384 của đúng file version-pinned** là đủ, đơn giản hơn nhiều hash không cần thiết.

## 7. Tạo digest từ đúng bytes đã duyệt

SRI chỉ đáng tin khi giá trị hash được tạo từ **tệp tốt đã được xác minh ở giai đoạn build/release**. Không dùng cách “trình duyệt tải được gì thì lấy hash của chính thứ đó rồi tin rằng nó đúng”.

### 7.1. OpenSSL trên macOS/Linux hoặc môi trường có OpenSSL

Đối với tệp đã build:

```bash
openssl dgst -sha384 -binary dist/assets/ui.min.js |
  openssl base64 -A
```

Lệnh xuất **phần Base64 của digest**. Sau đó thêm tiền tố `sha384-` vào trước phần kết quả:

```text
sha384-<BASE64_DO_LENH_TRA_VE>
```

Ví dụ lệnh in cả tiền tố:

```bash
printf 'sha384-%s\n' "$(
  openssl dgst -sha384 -binary dist/assets/ui.min.js |
  openssl base64 -A
)"
```

Chỉ sao chép kết quả **thực sự được tạo trên máy của bạn** vào HTML. Không sao chép chuỗi placeholder.

### 7.2. Node.js để gắn vào pipeline build

Một script Node.js chạy ở **giai đoạn build**, không phải trong browser lúc trang mở:

```js
// scripts/print-sri.mjs
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";

const file = process.argv[2];

if (!file) {
  console.error("Cách dùng: node print-sri.mjs <duong-dan-file>");
  process.exitCode = 1;
} else {
  const bytes = await readFile(file);
  const digest = createHash("sha384")
    .update(bytes)
    .digest("base64");

  console.log("sha384-" + digest);
}
```

Cách chạy:

```bash
node scripts/print-sri.mjs dist/assets/ui.min.js
node scripts/print-sri.mjs dist/assets/ui.min.css
```

Hai tệp thường cho **hai digest khác nhau**. Nếu build lại JS/CSS và nội dung đổi, phải tính lại digest. Không tính một lần rồi dùng cho tất cả version.

### 7.3. PowerShell trên Windows

Với PowerShell 5.1, có thể tạo digest từ đúng bytes của file:

```powershell
$file = "dist/assets/ui.min.js"
$bytes = [System.IO.File]::ReadAllBytes(
  (Resolve-Path -LiteralPath $file).Path
)
$sha384 = [System.Security.Cryptography.SHA384]::Create()

try {
  $hash = $sha384.ComputeHash($bytes)
  "sha384-" + [System.Convert]::ToBase64String($hash)
}
finally {
  $sha384.Dispose()
}
```

Đừng nhầm lệnh `Get-FileHash -Algorithm SHA384` (thường trả **hex**) với chuỗi SRI cần **Base64**. Nếu chỉ có output hex, bạn phải chuyển từ **digest bytes** sang Base64, không Base64 hóa các **ký tự hex** rồi giả định hai giá trị tương đương.

### 7.4. Pipeline phát hành nên làm gì?

Quy trình đề xuất:

1. Ghim phiên bản thư viện/phụ thuộc trong lockfile hoặc artifact manifest.
2. Xác minh nguồn phát hành, license và những kiểm tra bảo mật cần thiết.
3. Build/minify/generate các tệp cuối cùng.
4. Tính SRI từ **artifact đã chốt**, không phải source trước minify.
5. Ghi URL version-pinned và hash tương ứng vào HTML/template.
6. Kiểm tra asset **thực sự được CDN trả** có khớp digest.
7. Kiểm thử DevTools với response hợp lệ và response cố ý bị thay đổi.
8. Phát hành HTML và asset phối hợp; tránh HTML cũ trỏ đến asset mới bị thay nội dung.
9. Có khả năng rollback **cả cặp URL–hash–artifact** về phiên bản đã xác minh.

Nếu deploy qua nhiều vùng CDN, cần đảm bảo bản của cùng URL **bất biến** hoặc mọi biến thể được chấp nhận đều là **phiên bản đã duyệt**. Hash thường hiệu quả hơn khi URL chứa version rõ ràng hoặc content hash.

## 8. Ghim version và kiểm tra nội dung từ bên thứ ba

SRI rất phù hợp với **immutable asset**: URL chỉ đến một bản đã chốt.

### 8.1. URL `latest` là một mối rủi ro vận hành

Ví dụ không nên dùng cho một file cần tính bất biến:

```html
<script src="https://cdn.example.net/lib/latest/ui.min.js"></script>
```

Ngay cả khi bạn thêm SRI hôm nay, ngày mai `latest` có thể trả một bản khác, làm trình duyệt chặn. Cách sửa **không phải bỏ SRI**, mà là dùng URL trỏ vào version cụ thể:

```html
<script
  src="https://cdn.example.net/lib/4.2.0/ui.min.js"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  crossorigin="anonymous"
  defer></script>
```

**Lưu ý:** URL có số phiên bản **không tự bảo đảm bất biến** nếu nhà cung cấp vẫn ghi đè nội dung tại đường dẫn ấy. Cần kiểm tra cam kết phân phối và thực tế của nhà cung cấp.

### 8.2. Nội dung được kiểm tra gồm gì?

Trước khi đưa script ngoài vào website:

- Tải **đúng bản phát hành** từ nguồn đáng tin.
- Kiểm tra package metadata, repository/tag, changelog và artifact nếu quy trình có.
- Xác định **file minified nào** sẽ được browser tải.
- Đối chiếu digest với thông tin từ kênh phát hành đáng tin nếu có.
- Đánh giá các request/script **phụ** mà file có thể nạp sau khi chạy.
- Xem nội dung có tác động đến form, sự kiện bàn phím, dữ liệu nhạy cảm hoặc giao diện quan trọng không.
- Đánh giá quyền riêng tư, license và sự cần thiết của dependency.
- Ghi lại cách xử lý khi CDN hoặc thư viện không còn truy cập được.

Không đánh giá file chỉ bằng việc “nó đến từ hostname lớn” hoặc “nó có hash”. Hash là **cam kết với bytes** mà nhóm phát triển chọn, chứ không tự đánh giá mã đó.

### 8.3. Không khởi tạo niềm tin bằng chính tài nguyên đang nghi ngờ

Một quy trình sai về bản chất:

```text
Website tải script từ nguồn bất kỳ ở runtime
     ↓
Tính hash của script vừa tải
     ↓
Cho phép thực thi vì hash vừa tính chắc chắn khớp
```

Cách đó **không có giá trị xác minh độc lập**: nếu tệp đã bị thay, bạn đang chấp nhận chính tệp bị thay. Hash SRI phải được trang **kỳ vọng trước khi request hoàn tất**, từ một artifact tin cậy đã kiểm tra tại build/release.

## 9. Lỗi SRI và cách trình duyệt phản ứng

### 9.1. Hash mismatch: fail closed

Giả sử HTML chờ digest của bản A nhưng CDN trả bản B:

```text
HTML muốn: ui.min.js bản A
Digest công bố: hash(A)
Response thực tế: ui.min.js bản B
Digest trình duyệt: hash(B)
hash(A) != hash(B)
→ Browser không dùng script như tải thành công thông thường
```

Tài nguyên có thể xuất hiện trong Network với một response HTTP đã nhận, nhưng **bị chặn ở bước kiểm tra tính toàn vẹn**; chỉ nhìn HTTP 200 **không chứng minh script đã được thực thi**.

Với stylesheet, browser không áp dụng CSS bị chặn. Với script, browser không thực thi script không vượt kiểm tra. Bạn có thể thấy lỗi trong Console và sự kiện `error` trên phần tử, tùy môi trường.

### 9.2. Lỗi SRI, CORS và HTTP khác nhau

| Dấu hiệu | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| Lỗi integrity/hash trong Console | File tải về không khớp hash khai báo. | Tính lại digest từ artifact đúng; kiểm tra URL/version/content. |
| CORS error | CDN không cho phép origin hoặc thiếu `crossorigin` phù hợp. | Kiểm tra Request Mode và `Access-Control-Allow-Origin`. |
| 404 hoặc 5xx | URL sai, asset chưa deploy, CDN lỗi. | Kiểm tra status HTTP và đường dẫn. |
| Response 200 nhưng script không chạy | Có thể bị SRI, CSP, MIME, CORS hoặc nguyên nhân khác chặn. | Xem Console, headers và timing. |
| Stylesheet không có hiệu lực | Có thể SRI mismatch, CORS, MIME, CSP, selector sai hoặc CSS bị ghi đè. | Kiểm tra request và sheet/Rules trong Elements. |
| Chỉ một số khu vực lỗi sau deploy | Edge CDN có thể trả các bản khác nhau hoặc cache chưa đồng bộ. | So sánh URL và bytes/digest theo khu vực. |
| JS/CSS tải chậm | Network/CDN hoặc thứ tự tải ảnh hưởng render. | Network waterfall, throttling, kiểm tra fallback. |

### 9.3. Không “chữa cháy” bằng cách xóa integrity

Nếu kiểm tra thất bại vì tệp bất ngờ đổi, việc **bỏ `integrity`** làm mất chính lớp phòng vệ được thiết kế để chặn nội dung không xác minh.

Thay vào đó:

1. Tìm nguyên nhân file đổi: build, CDN, redirect, cache, tối ưu hóa động hay sự cố.
2. Đối chiếu bytes với artifact đã được duyệt.
3. Nếu artifact mới được chấp thuận, cập nhật **cặp URL–hash** theo quy trình.
4. Nếu không được chấp thuận, rollback/phục hồi asset cũ.
5. Kiểm tra mọi khu vực CDN có đang trả nội dung nhất quán.
6. Thử lại trong browser mục tiêu và xem cả Console/Network.

Một ứng dụng đúng kiến trúc phải **chịu được tình huống script ngoài bị chặn**, thay vì bắt buộc cho phép nội dung không kiểm tra được để người dùng tiếp tục thao tác cơ bản.

## 10. DevTools: kiểm tra nội dung tài nguyên thật được dùng

### 10.1. Quy trình từng bước

1. Mở trang trong browser cần kiểm thử và bật Developer Tools.
2. Vào **Network**, tải lại để thu request.
3. Lọc **JS** hoặc **CSS**, chọn tài nguyên ngoài.
4. Xác nhận URL thực, origin, redirect, mã HTTP và thời gian tải.
5. Trong **Headers**, xem CORS response headers, `Content-Type`, `Content-Encoding` và cache headers khi có.
6. Trong **Elements**, chọn phần tử `script`/`link` để kiểm tra `integrity`, `crossorigin`, `referrerpolicy`.
7. Trong **Console**, tìm lỗi SRI, CORS, CSP hoặc MIME.
8. Xác nhận script thật sự thực thi hoặc CSS thật sự được áp dụng **chỉ sau khi kiểm tra các lỗi tải**.
9. Thử thay đổi bytes của asset trong môi trường staging để xác minh browser **từ chối** nội dung không khớp.
10. Thử mạng chậm hoặc CDN bị chặn để xem HTML có còn nội dung và thao tác thiết yếu không.

### 10.2. Dùng DOM để xem metadata đang khai báo

```js
const externalAssets = [
  ...document.querySelectorAll(
    'script[src], link[rel="stylesheet"][href]'
  )
];

console.table(externalAssets.map(element => ({
  tag: element.tagName.toLowerCase(),
  url: element.src || element.href,
  integrity: element.integrity || "(không có)",
  crossorigin: element.crossOrigin || "(không có)",
  referrerPolicy: element.referrerPolicy || "(mặc định)"
})));
```

Đây là **bước kiểm kê HTML DOM**, không chứng minh hash đúng hay file đã được trình duyệt sử dụng thành công. Các tài nguyên được tải bằng API khác, CSS `url()` hoặc script bên thứ ba nạp tiếp có thể không xuất hiện trong selector này.

### 10.3. Kiểm tra một request có được sử dụng không

Có thể theo dõi sự kiện lỗi/tải của script hoặc link **nếu listener được gắn trước khi sự kiện xảy ra**:

```html
<script>
  function assetLoaded() {
    console.log("Sự kiện load từ phần tử tài nguyên.");
  }

  function assetFailed() {
    console.warn("Tài nguyên không dùng được; kiểm tra Network/Console.");
  }
</script>

<script
  src="/assets/ui-v1.js"
  integrity="sha384-THAY_BANG_DIGEST_BASE64_THAT"
  onload="assetLoaded()"
  onerror="assetFailed()"
  defer></script>
```

Đoạn này **chỉ minh họa sự kiện**; hash phải được thay bằng giá trị thật và file phải tồn tại. `load` không chứng minh mã thư viện **an toàn**, cũng không bảo đảm mọi chức năng runtime đều đã hoạt động. `error` là tín hiệu tải thất bại, không xác định duy nhất do SRI hay CORS.

Trong production, ưu tiên gắn listener từ code được quản lý thay vì inline handler nếu CSP và kiến trúc yêu cầu. Không hiển thị riêng thông điệp kỹ thuật về “hash SHA-384 không khớp” cho người dùng cuối; họ cần **một cách tiếp tục sử dụng hoặc hướng thử lại rõ ràng**.

### 10.4. Kịch bản có cache và redirect

- **Cache:** một tài nguyên lấy từ cache vẫn phải được sử dụng theo quy tắc bảo mật hiện hành; không nên kết luận rằng cache tự bỏ qua SRI. Kiểm tra cả lần tải mới, cache hit và sau deploy.
- **Redirect:** URL ban đầu có thể dẫn tới tài nguyên khác. Đừng chỉ xem `src` ở Elements; kiểm tra final URL/response trong Network và các điều kiện CORS/chính sách liên quan.
- **Tối ưu hóa ở CDN:** nếu CDN sửa **nội dung logic** của JS/CSS sau khi hash được tạo, kết quả có thể không khớp. Không bật “tự biến đổi script/CSS” mà không phối hợp artifact và digest.
- **Các biến thể response:** content negotiation, query string hoặc deployment nhiều cụm có thể làm cùng URL trả các bytes khác nhau. Chỉ sử dụng nhiều hash khi **mọi biến thể đã được phê duyệt trước**.


## 11. Thực hành đầy đủ: website có SRI và phương án dự phòng

Bài thực hành này dùng **một trang HTML độc lập về cấu trúc** cùng hai tài nguyên tĩnh do người học tự tạo. Trang vẫn cung cấp tài liệu, tiêu đề, liên kết và hướng dẫn khi script hoặc stylesheet **không tải được**. Script chỉ bổ sung chức năng mở một khu vực chi tiết.

**Lưu ý:** cần tạo đủ các file được mô tả và **thay placeholder bằng SRI digest thật** trước khi mong đợi script/CSS tải thành công. Mẫu được thiết kế để không phụ thuộc vào bất kỳ URL CDN giả nào.

### 11.1. Cấu trúc ba file cần tạo trong môi trường thử nghiệm

```text
sri-lab/
├── index.html
└── assets/
    ├── extra-v1.js
    └── theme-v1.css
```

Hãy viết nội dung vào các file đúng tên và giữ encoding UTF-8. Nếu dùng công cụ định dạng tự động, **hãy tính hash sau lần định dạng cuối cùng**, vì thay đổi bytes sẽ làm digest thay đổi.

### 11.2. `assets/extra-v1.js`: bổ sung chức năng, không thay nội dung chính

```js
(() => {
  const button = document.getElementById("show-extra");
  const detail = document.getElementById("extra");
  const status = document.getElementById("asset-status");

  if (!button || !detail || !status) return;

  button.hidden = false;

  button.addEventListener("click", () => {
    detail.hidden = false;
    button.hidden = true;
    status.textContent = "Đã mở phần giải thích bổ sung.";
  });

  status.textContent = "Tiện ích mở rộng đã sẵn sàng.";
})();
```

Script không gửi request và không đụng vào form hay dữ liệu nhạy cảm. Nó chỉ mở thêm một khu vực đã có sẵn trong HTML.

Khi script **bị SRI chặn**, nút `show-extra` tiếp tục ẩn. Người dùng vẫn đọc được phần giải thích cơ bản và các liên kết tài liệu. Đó là chủ ý: không có một nút hiển thị mà không hoạt động.

### 11.3. `assets/theme-v1.css`: trang trí bổ sung

```css
.resource-note {
  border-inline-start: 0.3rem solid #315d8b;
  padding-inline-start: 0.75rem;
  background: #f5f8fc;
}
```

Nếu stylesheet bị chặn, trang vẫn đọc được bằng CSS cơ bản khai báo trực tiếp trong HTML. Không đặt mọi quy tắc về focus, sự hiện diện của nội dung hoặc thứ tự đọc vào một CSS ngoài không có fallback.

### 11.4. Tính hai hash từ file đã tạo

Dùng mã Node.js ở mục 7.2 để in hash:

```bash
node scripts/print-sri.mjs assets/extra-v1.js
node scripts/print-sri.mjs assets/theme-v1.css
```

**Điều kiện:** bạn đã tạo `scripts/print-sri.mjs` theo ví dụ mục 7.2 trong thư mục thực hành, hoặc dùng PowerShell/OpenSSL ở mục 7 với đường dẫn tương ứng. Không tự sinh hash bằng cách Base64 hóa tên tệp.

Sau khi chạy, bạn có hai chuỗi dạng:

```text
JS:  sha384-<DIGEST_BASE64_THUC_TE_CUA_EXTRA_V1_JS>
CSS: sha384-<DIGEST_BASE64_THUC_TE_CUA_THEME_V1_CSS>
```

Đây chỉ là **sơ đồ giá trị kết quả**, không phải digest. Khi thay trong `index.html`, chỉ giữ chuỗi thật `sha384-...`.

### 11.5. `index.html`: trang chính và vị trí ghim SRI

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML khi tài nguyên ngoài không tải</title>

  <style>
    body {
      font: 1rem/1.55 system-ui, sans-serif;
      color: #162338;
      background: #fff;
      margin: 0;
    }

    main {
      max-width: 46rem;
      margin-inline: auto;
      padding: 1rem;
    }

    a {
      color: #134a86;
    }

    a:focus-visible,
    button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    button {
      font: inherit;
      padding: 0.65rem 1rem;
    }
  </style>

  <!-- Thay bằng hash SHA-384 của assets/theme-v1.css -->
  <link
    rel="stylesheet"
    href="./assets/theme-v1.css"
    integrity="sha384-THAY_BANG_HASH_CSS_THAT">
</head>
<body>
  <main>
    <h1>Kiểm tra nội dung tài nguyên ngoài</h1>

    <p class="resource-note">
      Đây là nội dung HTML quan trọng: người dùng vẫn đọc
      được ngay cả khi script và stylesheet bổ sung lỗi.
    </p>

    <nav aria-label="Mục lục bài thực hành">
      <ul>
        <li><a href="#content">Nội dung chính</a></li>
        <li><a href="#reference">Tài liệu tham khảo</a></li>
      </ul>
    </nav>

    <section id="content" aria-labelledby="content-heading">
      <h2 id="content-heading">Nội dung chính</h2>
      <p>
        SRI giúp trình duyệt từ chối tài nguyên có nội dung
        không khớp với hash mà trang khai báo.
      </p>

      <button id="show-extra" type="button" hidden>
        Mở giải thích bổ sung
      </button>

      <div id="extra" hidden>
        <h3>Giải thích bổ sung</h3>
        <p>
          Cần tạo hash từ bản phát hành đã xác minh,
          ghim URL và kiểm thử cả trường hợp hash sai.
        </p>
      </div>
    </section>

    <p id="asset-status" role="status">
      Nội dung chính đã sẵn sàng.
      Tiện ích bổ sung có thể không tải được.
    </p>

    <section id="reference"
             aria-labelledby="reference-heading">
      <h2 id="reference-heading">Tài liệu tham khảo</h2>
      <p>
        <a href="https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Subresource_Integrity">
          Hướng dẫn SRI trên MDN
        </a>
      </p>
    </section>
  </main>

  <!-- Thay bằng hash SHA-384 của assets/extra-v1.js -->
  <script
    src="./assets/extra-v1.js"
    integrity="sha384-THAY_BANG_HASH_JS_THAT"
    defer></script>
</body>
</html>
```

**Cách đọc ví dụ:**

- `lang="vi"`, heading, nav và các liên kết có ý nghĩa ngay khi HTML được parse.
- CSS cơ bản giữ chữ đọc được và focus rõ ràng; stylesheet ngoài chỉ thêm trang trí.
- Nút `show-extra` bị `hidden` lúc đầu, nên không tạo điều khiển không hoạt động khi JS bị chặn.
- Script thật sự tải và chạy mới mở nút; người dùng bấm nút thì vùng `extra` xuất hiện.
- `p#asset-status` tồn tại sẵn với `role="status"`, để thông báo ngắn khi script chạy.
- Hash của JS và CSS được ghim **riêng**, không dùng chung.
- Các đường dẫn `./assets/...` là **cùng origin**, nên bài thực hành này không cần cấu hình CORS CDN. Muốn thử CORS cần chuyển sang một origin thử nghiệm khác và cấu hình server.

### 11.6. Chạy trang bằng một HTTP server tĩnh

Nếu máy có Python, người học có thể mở terminal trong thư mục `sri-lab`:

```bash
python -m http.server 8000
```

Mở `http://localhost:8000/` hoặc `http://localhost:8000/index.html`. Đây là **lệnh thực hành người học tự chạy**, không phải bước tác giả tài liệu đã thực thi.

Dùng một HTTP server để DevTools dễ thể hiện request, status và URL, thay vì dựa vào hành vi `file://` có thể khác nhau giữa trình duyệt.

### 11.7. Hai thí nghiệm cần thực hiện

**Thí nghiệm A — Hash đúng**

1. Tính đúng hai hash sau khi tạo file.
2. Thay placeholder trong `index.html`.
3. Tải lại trang với DevTools mở.
4. Xác nhận stylesheet bổ sung được áp dụng cho `.resource-note`.
5. Xác nhận nút “Mở giải thích bổ sung” xuất hiện và hoạt động.
6. Tab tới nút, nhấn Enter/Space để thử bàn phím.
7. Đọc thông báo status và kiểm tra không có lỗi SRI trong Console.

**Thí nghiệm B — Hash sai**

1. Giữ nguyên HTML và hash đã ghim.
2. Sửa một ký tự trong `assets/extra-v1.js` sau khi hash được tạo.
3. Tải lại trang; cần bảo đảm browser thấy asset đã thay (kiểm tra cache/disable cache trong môi trường dev).
4. Quan sát Console/Network; script phải không được dùng như một bản có SRI hợp lệ.
5. Nút nâng cao không xuất hiện; **nội dung chính vẫn đọc được**.
6. Khôi phục asset đúng hoặc cập nhật cả URL/hash sau một quy trình xác minh, không bỏ integrity chỉ để demo hoạt động.

Có thể làm thử tương tự với CSS: thay một ký tự của `theme-v1.css` làm stylesheet không khớp hash, nhưng HTML và CSS nền vẫn hỗ trợ việc đọc.

### 11.8. Vì sao đây là ví dụ tốt về tải tài nguyên có khả năng phục hồi?

SRI chọn **fail closed** với tài nguyên sai nội dung. Nhưng người dùng không nên bị mất toàn bộ bài học chỉ vì một tiện ích nâng cao bị chặn. Thiết kế ưu tiên **HTML có ngữ nghĩa từ đầu**, CSS nền đủ dùng và script chỉ cải thiện tương tác là mô hình gần với *progressive enhancement*.

Không hiểu nhầm rằng **mọi sản phẩm phức tạp** đều có thể hoạt động hoàn chỉnh khi không có JavaScript. Điều quan trọng là **khả năng cốt lõi, thông tin lỗi và đường tiếp tục** phải được thiết kế rõ ràng theo nhu cầu ứng dụng.

## 12. Khi tài nguyên ngoài thất bại: kiểm thử khả năng tiếp cận

Một stylesheet không tải không chỉ làm “mất màu”. Nếu CSS là cách duy nhất để hiển thị focus hoặc làm nội dung vừa màn hình, người dùng bàn phím có thể bị ảnh hưởng.

Một script không tải không chỉ làm “mất hiệu ứng”. Nếu website chỉ dùng script ấy để dựng form, menu, nhãn hoặc thông báo lỗi, người dùng có thể không tiếp tục thao tác được.

### 12.1. Các nguyên tắc thiết kế có khả năng phục hồi

- **Đưa nội dung quan trọng vào HTML ban đầu** khi có thể.
- Dùng `<a href>` thật cho điều hướng; không làm link chỉ bằng handler JS nếu không cần.
- Dùng `<form>` với `action`/`method` đúng nếu cần fallback server.
- Dùng `<button>` cho hành động; nếu action chỉ có sau khi script tải, **ẩn hoặc vô hiệu đúng nghĩa** cho tới khi script sẵn sàng.
- Dùng `<details>`/`<summary>` cho disclosure đơn giản nếu phù hợp, thay vì lệ thuộc thư viện ngoài.
- Bảo đảm CSS thiết yếu cho focus, nội dung không bị che và tương phản không chỉ tồn tại ở một stylesheet CDN.
- Hiển thị lỗi bằng **văn bản dễ hiểu**, không chỉ icon hoặc màu đỏ.
- Không báo “Đã lưu”, “Đã gửi” hay “Đã tải xong” trước xác nhận cần thiết.

### 12.2. Phân biệt tài nguyên thiết yếu và nâng cao

| Tài nguyên | Nếu bị SRI chặn | Thiết kế ưu tiên |
|---|---|---|
| JS tạo hiệu ứng trang trí | Hiệu ứng không có. | Nội dung và điều khiển vẫn hoạt động. |
| JS lọc danh sách cục bộ | Bộ lọc không chạy. | Danh sách gốc vẫn hiển thị; form lọc chỉ hiện khi JS sẵn sàng hoặc dùng GET server. |
| JS xử lý submit duy nhất | Người dùng có thể không gửi form. | Cân nhắc `form action/method` xử lý ở server và validate phía server. |
| CSS trang trí ngoài | Mất một phần kiểu dáng. | CSS nền và HTML giữ nội dung đọc được. |
| CSS định vị/form quan trọng | Bố cục có thể hỏng nếu không có fallback. | Tối giản phụ thuộc, tự host hoặc bảo đảm bộ CSS tối thiểu. |
| Font ngoài | Font fallback được dùng. | Khai báo font fallback, kiểm thử glyph/chiều cao. |
| Analytics script | Mất dữ liệu đo lường. | Không khóa tác vụ người dùng vì script analytics. |

### 12.3. Kiểm thử bằng bàn phím và công nghệ hỗ trợ

Khi chủ động làm script ngoài thất bại:

1. Tải lại trang.
2. Dùng Tab/Shift+Tab đi qua các link/form có sẵn.
3. Nhấn Enter/Space trên điều khiển phù hợp.
4. Kiểm tra focus **nhìn thấy** và không nằm dưới overlay vô dụng.
5. Xác nhận heading, landmark, label, list và bảng vẫn đúng ngữ nghĩa.
6. Với trình đọc màn hình, kiểm tra nội dung không bị biến mất chỉ vì JS thiếu.
7. Ghi nhận những chức năng nâng cao không sẵn sàng bằng trạng thái dễ hiểu.
8. Nếu là form quan trọng, thử **đường xử lý server thực tế**; không kết luận đạt chỉ từ HTML trông đúng.

**Không** dùng `aria-hidden="true"` để che cả vùng quan trọng khi script chưa tải, rồi hy vọng script sẽ luôn mở lại. Tài liệu nền nên cung cấp ngữ nghĩa hữu ích ngay từ đầu.

## 13. HTTPS, CSP và SRI: ba lớp có nhiệm vụ khác nhau

### 13.1. So sánh vai trò

| Cơ chế | Mục tiêu chính | Có thay SRI không? |
|---|---|---|
| **HTTPS/TLS** | Bảo vệ kênh truyền, xác thực kết nối tới máy chủ theo mô hình TLS. | Không: nguồn ngoài bị xâm nhập vẫn có thể trả nội dung sai qua HTTPS hợp lệ. |
| **SRI** | Chỉ chấp nhận tài nguyên có bytes khớp digest đã khai báo. | Bảo vệ tính khớp nội dung của tài nguyên được chỉ định, không đánh giá mã tốt/xấu. |
| **CORS** | Quy định browser được phép dùng response cross-origin trong request mode phù hợp. | Không: CORS cho phép origin, không ghim bytes. |
| **CSP** | Hạn chế nguồn và kiểu thực thi/chèn nội dung theo chính sách. | Không: cho phép domain không bảo đảm mọi bytes từ domain ấy đúng. |
| **Referrer-Policy** | Giảm tiết lộ thông tin URL trang nguồn qua Referer. | Không: liên quan quyền riêng tư, không phải checksum. |
| **Pin version và kiểm tra dependency** | Xác định bản phát hành cần dùng và quản lý thay đổi. | Bổ sung quan trọng, không thay kiểm tra browser trước khi dùng. |

Cách suy nghĩ đúng là **phòng vệ theo lớp**: không dùng một công cụ để thay nhiệm vụ của các công cụ khác.

### 13.2. CSP vẫn có giá trị khi đã dùng SRI

Ví dụ minh họa một chính sách CSP tương đối hạn chế:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
```

CSP trên cho phép những nguồn script/style được khai báo và giới hạn một số nguồn khác. Đây là **ví dụ về khung chính sách**, chưa đầy đủ cho mọi ứng dụng, và phải được kiểm thử theo cấu trúc site thật. Khi dùng CSP, cần quan tâm thêm inline script/style, nonce/hash CSP, frame policy, reporting và các request khác.

Một script **khớp SRI** vẫn có thể bị CSP chặn nếu nguồn hoặc cách thực thi không được cho phép. Ngược lại, script được CSP cho phép theo hostname **không tự có digest đúng**.

### 13.3. SRI không bảo vệ mọi mã chạy trên trang

Một script bên thứ ba đã được ghim vẫn có thể:

- Tự tạo và tải script khác ở runtime.
- `import()` các module khác theo code của nó.
- Gửi dữ liệu hoặc tạo request đến dịch vụ bên ngoài trong phạm vi chính sách browser cho phép.
- Sửa DOM, đọc dữ liệu hiển thị và ảnh hưởng sự kiện.
- Chứa một lỗi hoặc mã nguy hiểm từ chính bản đã ghim.

Vì vậy, cần kiểm tra **cả phụ thuộc và hành vi runtime**, hạn chế quyền khi có thể, sử dụng CSP phù hợp và loại bỏ script không cần thiết. Đặc biệt với dữ liệu nhạy cảm, nên xem xét **không cho script không cần thiết chạy trong origin của trang**.

## 14. Integrity-Policy ở cấp HTTP và mức hỗ trợ

Các trình duyệt hiện đại đang có những cơ chế **Integrity-Policy** và **Integrity-Policy-Report-Only** để yêu cầu hoặc báo cáo về những request tài nguyên nhất định **thiếu metadata integrity** hoặc sử dụng chế độ tải không phù hợp.

Ví dụ theo tài liệu MDN:

```http
Integrity-Policy-Report-Only: blocked-destinations=(script)
```

Sau giai đoạn kiểm kê và xử lý, một cấu hình enforcement có thể có dạng:

```http
Integrity-Policy: blocked-destinations=(script)
```

Có thể kết hợp **Reporting API/Reporting-Endpoints** để thu thập báo cáo, tùy trình duyệt và cấu hình server.

### 14.1. Đây không phải lựa chọn mặc định cho mọi site

Tại thời điểm bài viết, hỗ trợ Integrity-Policy **không đồng đều trên tất cả trình duyệt và phiên bản**. Không nên xây tính an toàn duy nhất dựa vào việc trình duyệt nào cũng thực thi header này. Trước triển khai:

1. Tra cứu khả năng hỗ trợ của **các browser thực tế người dùng đang dùng**.
2. Kiểm thử `Report-Only` nếu được hỗ trợ.
3. Rà soát script cross-origin không có SRI và `no-cors`.
4. Phối hợp hash và CORS trên các asset.
5. Bật enforcement theo từng giai đoạn và quan sát báo cáo.
6. Giữ SRI trực tiếp trên script/link cần thiết ngay cả khi có chính sách cấp HTTP.

**Không nhầm Integrity-Policy với CSP.** Chúng có mục đích khác nhau, dù đều góp phần bảo vệ việc tải tài nguyên.

### 14.2. Không lẫn khái niệm với hash CSP

Một chuỗi `sha384-...` có thể xuất hiện trong nhiều cơ chế bảo mật, nhưng **ngữ cảnh và cú pháp sử dụng khác nhau**:

- `integrity="sha384-..."` nằm trên phần tử tải subresource và dùng để đối chiếu body tài nguyên.
- CSP có thể dùng **hash source expressions** để kiểm soát một số nội dung script/style theo chính sách, nhưng không phải cứ chép nguyên `integrity` sang CSP là mọi thứ tự động hoạt động.
- `Integrity-Policy` là header quy định yêu cầu về metadata cho một số loại request, không phải danh sách digest cụ thể của từng URL.

Đừng nhập nhằng các cơ chế chỉ vì cùng có chữ **integrity** hoặc chữ **hash**.

## 15. Những tài nguyên nào không tự được bảo vệ bằng `integrity` trên script/link?

SRI trong HTML được dùng phổ biến với `script` và một số loại `link` được chuẩn hóa, **không phải thuộc tính có thể thêm vào mọi thẻ rồi chắc chắn có hiệu lực**.

### 15.1. Không giả định `img`, `iframe`, `video` đều dùng `integrity` như script

Ví dụ **không nên coi là một chính sách SRI đã được triển khai**:

```html
<!-- Không giả định browser kiểm tra integrity trên img -->
<img src="https://images.example.net/photo.jpg"
     integrity="sha384-... "
     alt="Ảnh minh họa">
```

Không thể kết luận ảnh đã được kiểm tra chỉ vì markup chứa một thuộc tính trông giống SRI. Cần xem phần tử, ngữ cảnh và khả năng hỗ trợ theo chuẩn hiện hành.

Đối với ảnh, font, video và tài nguyên khác:

- Ưu tiên nguồn đáng tin, URL và chính sách cache hợp lý.
- Có `alt`, caption, fallback font hoặc thông báo khi tài nguyên thiếu.
- Dùng những cơ chế bảo mật/kiểm tra thích hợp với **kiểu request thực tế**.
- Không tự quảng bá một thuộc tính không được browser thực thi thành lớp phòng vệ.

### 15.2. `fetch()` và ứng dụng JS không phải tự động dùng hash từ HTML

Một request `fetch("/api/data")` không được bảo vệ chỉ vì một `script` khác của trang có `integrity`. Fetch có các tuỳ chọn và cơ chế kiểm tra riêng tùy API/chuẩn và hỗ trợ; mục tiêu của bài là **SRI khai báo trực tiếp trong HTML**.

Nếu dữ liệu JSON quan trọng, cần kiểm soát server, HTTPS, xác thực, phân quyền và validation nội dung ở tầng ứng dụng phù hợp. SRI của script ngoài **không xác minh tính đúng đắn của dữ liệu API**.

### 15.3. Runtime import và dependency graph

Nếu một script đầu vào được bảo vệ bằng SRI nhưng nó thực hiện import các module khác, **đừng tự suy ra** toàn bộ graph đã được kiểm tra theo cùng digest. Quản lý dependency, content-addressed artifact, build manifest và CSP cần bao phủ các request thật.

Đây là lý do kiểm tra **Network sau khi tải** quan trọng: file được ghi trong HTML có thể không phải tài nguyên duy nhất mà ứng dụng sử dụng.

## 16. Quy trình phát hành và audit tài nguyên ngoài

Một nhóm có thể xây quy trình kiểm tra ở ba thời điểm:

### 16.1. Trước khi chấp thuận thư viện

- Kiểm tra nguồn phát hành, chủ sở hữu, mã nguồn hoặc artifact được công bố.
- Xem license, nhu cầu thực tế và độ nhạy cảm của dữ liệu mà script có thể tiếp cận.
- Ghim phiên bản và kiểm tra phụ thuộc nếu có.
- Xem thay đổi phiên bản, thông báo bảo mật và chức năng bất thường.
- Xác định các trường hợp ứng dụng hoạt động khi **bỏ tài nguyên ngoài**.

### 16.2. Trong build/release

- Build tài nguyên final; chốt encoding, minifier và file bytes.
- Tạo SHA-384 Base64 digest tự động, đưa vào manifest/template.
- Ghim URL immutable; không phát hành `latest` cùng hash cố định mà không có cam kết bất biến.
- Kiểm tra rằng hash tính từ artifact cuối **khớp** dữ liệu URL thực tế dự kiến.
- Kiểm tra những tài nguyên sử dụng origin khác đã có CORS phù hợp.
- Kiểm tra cấu hình CSP, referrer policy và khả năng rollback.
- Chạy kịch bản hash sai để chắc chắn trình duyệt **chặn**, không dùng file bất ngờ.

### 16.3. Trong staging/production

- Mở DevTools, xác nhận file đã được áp dụng/thực thi và không có lỗi tải.
- Quan sát 404, 5xx, CORS, SRI, CSP và ảnh hưởng của cache.
- Kiểm tra nhiều trình duyệt/môi trường quan trọng.
- Thử **throttling** và chặn host CDN trong môi trường kiểm thử.
- Xác nhận form/link/heading/nhãn không biến mất khi asset ngoài thất bại.
- Theo dõi lỗi client và báo cáo chính sách nếu hệ thống hỗ trợ.
- Khi cập nhật, **phát hành cặp artifact–URL–hash** và rollback có kiểm soát.

Một lỗi đáng chú ý là **chỉ kiểm thử trang sau khi JS tải đầy đủ trên mạng nhanh**. Người dùng mạng chậm có thể nhìn thấy HTML trước, tương tác với form sớm và gặp tình trạng nút chưa sẵn sàng. Hãy thử **thời điểm trước khi script nâng cao có hiệu lực**.

## 17. Sơ đồ chẩn đoán khi script hoặc CSS không hoạt động

```text
Tài nguyên ngoài không hoạt động
                |
                v
Mở Network: request có được gửi không?
        |                         |
       Không                     Có
        |                         |
        v                         v
Kiểm tra CSP, URL,         HTTP response có thành công?
parser, lazy/preload           |              |
hoặc thứ tự tải               Không            Có
                              |              |
                              v              v
                       404/5xx, DNS,    Kiểm tra Console
                       connection       SRI/CORS/CSP/MIME
                                             |
                                             v
                                   Có integrity mismatch?
                                        |          |
                                      Có          Không
                                        |          |
                                        v          v
                                So bytes/hash,   Kiểm tra CORS,
                                version, CDN,    MIME, CSP, lỗi
                                cache/redirect   runtime khác
                                             |
                                             v
                          Tài nguyên đã được dùng thành công?
                                             |
                                      +------+------+
                                      |             |
                                     Có             Không
                                      |             |
                                      v             v
                                Kiểm tra lỗi    Khắc phục
                                code/runtime    nguyên nhân
                                      |             |
                                      +------+------+
                                             |
                                             v
                           Kiểm thử fallback + bàn phím
                           + accessibility + mạng chậm
```

**Đừng chẩn đoán bằng một dấu hiệu duy nhất.** Ví dụ request HTTP 200 có thể vẫn không được dùng do SRI mismatch; còn `onerror` không cho biết chắc chắn là lỗi hash.

## 18. Ma trận kiểm thử nội dung và SRI

| Mã | Điều kiện | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| I01 | Hash SHA-384 đúng, cùng origin | Tải lab mục 11 | JS/CSS bổ sung được dùng. |
| I02 | JS bị sửa một ký tự | Giữ hash cũ, tải lại | Script sai hash bị chặn; HTML chính vẫn đọc được. |
| I03 | CSS bị sửa một ký tự | Giữ hash cũ, tải lại | CSS ngoài bị chặn; CSS nền giữ chữ và focus. |
| I04 | Hash ghi bằng hex | Thay digest Base64 bằng hex | Không coi đây là metadata hash đúng. |
| I05 | Không có asset | Đổi URL tới file 404 | Có lỗi tải; giao diện có phương án dự phòng. |
| I06 | Cross-origin, CORS đúng | Dùng crossorigin anonymous và header hợp lệ | Nếu hash khớp và chính sách khác cho phép, asset dùng được. |
| I07 | Cross-origin, CORS thiếu | Bỏ header CORS hoặc sai mode | Asset không được dùng thành công theo yêu cầu SRI. |
| I08 | Hash A và hash B cùng SHA-384 | Dùng một trong hai bản đã duyệt | Bản khớp bất kỳ digest cho phép được dùng. |
| I09 | SHA-256 A, SHA-384 B | Server trả A nhưng không khớp B | Không fallback sang hash SHA-256 yếu hơn. |
| I10 | URL `latest` đổi nội dung | Giữ hash cũ | Tài nguyên mới bị chặn; cần quy trình version. |
| I11 | HTML cũ/cache mới | Kiểm thử sau deploy/rollback | URL và hash nhất quán theo version. |
| I12 | JS SRI đúng nhưng CSP chặn | Thử chính sách không cho phép nguồn | Tài nguyên vẫn bị chặn bởi CSP. |
| I13 | HTTPS đúng, file CDN bị đổi | Kiểm tra SRI | HTTPS không thay thế hash kiểm tra bytes. |
| I14 | Script được ghim có runtime import | Kiểm tra Network | Ghi nhận các dependency phát sinh; không mặc định được bảo vệ. |
| I15 | Không JavaScript | Tắt JS, mở demo | Heading, nội dung và link vẫn có. |
| I16 | CSS ngoài bị chặn | Dùng Tab, phóng to trang | Focus và văn bản thiết yếu vẫn dễ dùng. |
| I17 | Mạng chậm | Throttling script CDN | Không hiện nút giả hoạt động trước khi JS sẵn sàng. |
| I18 | Dùng trình đọc màn hình | Đọc status, link, heading | Nội dung chính có tên/vai trò phù hợp. |
| I19 | Script báo tải thành công nhưng logic lỗi | Xem Console/runtime | Phân biệt lỗi chạy code với lỗi SRI. |
| I20 | Response khác theo vùng CDN | So bytes/headers ở môi trường kiểm thử | Phát hiện drift, không bỏ SRI tùy tiện. |

Ma trận là **kịch bản để kiểm thử**, không phải tuyên bố đã chạy thành công. Với những trường hợp cần server/CDN hoặc nhiều trình duyệt, ghi **“chưa kiểm chứng”** nếu chưa có môi trường thật.


## 19. Bài tập thực hành

### Bài 1 — Phân tích rủi ro khi tải script từ CDN

Một website học trực tuyến dùng:

```html
<script src="https://cdn.example.net/lib/latest/lesson-ui.js"></script>
```

Hãy trả lời:

1. Có ít nhất **ba rủi ro** nào khi dùng `latest` không có integrity?
2. Vì sao HTTPS **không** chứng minh file từ CDN chưa bị thay đổi ngoài ý định của đội phát triển?
3. Viết lại mẫu `script` với URL version cụ thể và các thuộc tính SRI/CORS/referrer phù hợp.
4. Những bước nào cần hoàn thành **trước khi điền hash thật**?
5. Nếu nhà cung cấp cập nhật file cùng URL, nhóm phát triển nên làm gì thay vì bỏ integrity?

### Bài 2 — Tạo SRI từ file đã build

Giả sử bản build có hai tệp:

```text
dist/assets/app.min.js
dist/assets/site.min.css
```

Yêu cầu:

1. Viết lệnh OpenSSL hoặc Node.js hoặc PowerShell để lấy **SHA-384 Base64** cho từng tệp.
2. Giải thích vì sao không dùng kết quả SHA-384 **hex** trực tiếp.
3. Viết hai phần tử HTML sử dụng `integrity` đúng nơi.
4. Nêu điều gì xảy ra nếu CSS được minify lại **sau** khi bạn đã tính digest.
5. Giải thích tại sao việc tạo hash tại runtime **từ phản hồi CDN chưa xác minh** không phải kiểm tra độc lập.

### Bài 3 — Chẩn đoán cross-origin SRI không chạy

Trang `https://learning.example.org` tải:

```html
<script
  src="https://cdn.example.net/ui/4.2.0/ui.min.js"
  integrity="sha384-DIGEST_BASE64_DA_XAC_MINH"
  defer></script>
```

Giả sử digest thật đã đúng, nhưng Console báo lỗi liên quan CORS/SRI.

1. Nêu thuộc tính HTML còn thiếu.
2. Cho biết một CORS response header thường phù hợp với asset CDN công khai.
3. Giải thích vì sao chỉ thêm header phía server **chưa đủ** nếu request vẫn theo mode không phù hợp.
4. Nếu dùng `use-credentials`, tại sao wildcard `Access-Control-Allow-Origin: *` không phù hợp?
5. Vì sao không nên bật credentials chỉ để thử cho lỗi biến mất?

### Bài 4 — Quy tắc nhiều digest

Có ba phiên bản file:

- A: được duyệt, hash SHA-256 là `A256`.
- B: được duyệt, hash SHA-384 là `B384`.
- C: chưa được duyệt.

Xét metadata giả định:

```text
integrity="sha256-A256 sha384-B384"
```

**Các ký hiệu A256/B384 chỉ là tên giả, không phải digest hợp lệ.**

Hãy trả lời:

1. Khi có SHA-256 và SHA-384, trình duyệt ưu tiên nhóm thuật toán nào?
2. Nếu response là bản A nhưng không có digest SHA-384 phù hợp, A có được chấp nhận nhờ SHA-256 không?
3. Nếu muốn cho phép A và B sau khi **cả hai đã được duyệt**, nên tổ chức metadata như thế nào?
4. Vì sao không thêm hash của C chỉ để giảm lỗi deploy?
5. Khi nào giữ **một** hash cho một URL immutable lại dễ quản lý hơn?

### Bài 5 — Kịch bản hash sai nhưng HTTP 200

Một deployment mới trả:

```text
Request:  GET /assets/app-v1.js
Status:   200 OK
Console:  Subresource Integrity check failed
Behavior: Nút "Mở công cụ" không xuất hiện
```

Yêu cầu:

1. Giải thích vì sao mã HTTP 200 không chứng minh script đã chạy.
2. Đề xuất **sáu bước** chẩn đoán từ HTML đến CDN/response.
3. Nêu khi nào cần rollback bản cũ.
4. Giải thích vì sao bỏ thuộc tính `integrity` là lựa chọn nguy hiểm.
5. Nêu phương án để nội dung HTML vẫn có giá trị với người dùng khi tiện ích bị chặn.

### Bài 6 — Thiết kế fallback không có JavaScript

Giả sử trang hiển thị danh sách bài học nhưng bộ lọc chỉ hoạt động khi tải được `search-enhancement.js` từ CDN.

Hãy viết HTML/CSS hoặc mô tả thiết kế để:

1. Danh sách bài học và link thật **có ngay trong HTML ban đầu**.
2. Form/nút lọc chỉ xuất hiện khi script đã gắn handler thành công, hoặc dùng form GET với server xử lý.
3. Nếu CDN lỗi, người dùng vẫn Tab/Enter để mở bài học.
4. Có heading và nhãn điều khiển phù hợp.
5. Thông báo trạng thái không được tuyên bố “Đã tải” khi script bị chặn.

### Bài 7 — Phân biệt SRI với những cơ chế khác

Điền cơ chế phù hợp nhất vào từng tình huống, có thể cần nhiều cơ chế:

| Tình huống | Cơ chế cần chọn |
|---|---|
| Muốn mã hóa và bảo vệ kết nối HTTP đến server. | ? |
| Muốn chặn script CDN có bytes khác bản đã duyệt. | ? |
| Muốn hạn chế danh sách origin được phép tải script. | ? |
| Muốn response cross-origin có thể được kiểm tra bằng SRI. | ? |
| Muốn hạn chế tiết lộ URL đầy đủ trong Referer. | ? |
| Muốn biết thư viện ngoài đã được duyệt, không chứa chức năng không mong muốn. | ? |

Giải thích vì sao **không cơ chế nào** trong nhóm này hoàn toàn thay thế quy trình kiểm tra mã và dependency.

### Bài 8 — Thực hành kiểm thử từ bài lab

Dùng bộ ba file ở mục 11:

1. Tạo file đúng nội dung và tính hash SHA-384.
2. Điền hash thật vào `index.html`.
3. Mở qua một HTTP server tĩnh, quan sát script và CSS áp dụng.
4. Sửa một ký tự trong `extra-v1.js` mà không sửa HTML.
5. Tải lại với cache được kiểm soát và ghi kết quả Network/Console.
6. Xác nhận nút nâng cao không xuất hiện nhưng link HTML vẫn dùng được.
7. Khôi phục file đúng; thử tiếp trường hợp thay CSS.
8. Tắt JavaScript, dùng Tab/Enter để kiểm tra nội dung gốc.
9. Nếu có trình đọc màn hình, kiểm tra heading, link và status.

Báo cáo phải có **môi trường, các bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng**. Không ghi “đạt” nếu bạn chưa tạo file và chạy trình duyệt.

### Bài 9 — Audit trước khi đưa tài nguyên ngoài vào production

Một thư viện JS đã được ghim hash nhưng:

- Nó tự tải thêm ba script từ các origin khác.
- Bản phát hành chỉ có tài liệu sơ lược.
- Có một API cần truy cập dữ liệu người dùng.
- Khi CDN chậm, màn hình form chính không xuất hiện.
- CSP đang cho phép rất nhiều origin bằng wildcard.

Hãy nêu:

1. Ít nhất **năm câu hỏi audit** cần trả lời trước release.
2. Vì sao SRI của file đầu vào **không đủ** để đánh giá cả ba script phụ?
3. Một thay đổi kiến trúc giúp form chính vẫn dùng được khi CDN chậm.
4. Hai kiểm thử accessibility quan trọng.
5. Khi nào cần cân nhắc bỏ dependency hoặc cô lập nó khỏi origin chính?

### Bài 10 — Lập kế hoạch phát hành và rollback

Nhóm có bản `2.0.0` của `ui.min.js` đang chạy ổn định. Họ muốn phát hành bản `2.1.0`.

Hãy xây kế hoạch gồm:

1. Kiểm tra nguồn gốc và nội dung `2.1.0`.
2. Tạo artifact và hash mới.
3. Cập nhật URL/html manifest.
4. Kiểm tra CORS/CSP và nhiều edge CDN.
5. Kiểm thử hash đúng, hash sai và CDN không có mạng.
6. Định nghĩa một quy trình rollback **cả HTML và asset/hash**.
7. Nêu vì sao không ghi đè `/ui/2.0.0/ui.min.js` bằng bytes của `2.1.0`.

<details>
<summary>Gợi ý đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Rủi ro gồm URL thay đổi không báo trước, thư viện bị sửa trên CDN, lỗi phối hợp deploy và phụ thuộc vào nhà cung cấp. Dùng URL version-pinned, `integrity="sha384-..."` với **digest thật**, `crossorigin="anonymous"` cho cross-origin, referrer policy phù hợp. Trước khi ghi hash phải kiểm tra nguồn và tệp phát hành; khi cần nâng phiên bản phải cập nhật URL/hash **theo quy trình**, không bỏ hash.

**Bài 2:** Có thể dùng Node.js:

```bash
node scripts/print-sri.mjs dist/assets/app.min.js
node scripts/print-sri.mjs dist/assets/site.min.css
```

Kết quả cần ở dạng `sha384-` cộng **Base64 của digest bytes**. Một bản minify khác có thể cho hash khác; digest phải tính sau build. Chèn vào `<script src integrity>` và `<link rel="stylesheet" href integrity>`. Tính hash từ response CDN tại runtime rồi tự cho phép không xác minh độc lập.

**Bài 3:** Thêm `crossorigin="anonymous"` và cấu hình server cho CORS, ví dụ `Access-Control-Allow-Origin: *` khi asset công khai/không credential. Nếu request vẫn ở mode không đọc được response thì không đạt SRI. Khi dùng credentials phải cấu hình origin cụ thể và header credentials phù hợp; không dùng wildcard `*`. Không yêu cầu cookie ngoài nếu không cần.

**Bài 4:** Khi có SHA-256 và SHA-384 hợp lệ, trình duyệt dùng **nhóm SHA-384**; A không fallback nhờ SHA-256. Nếu A/B đều được duyệt, có thể tính **SHA-384 cho cả A và B** rồi liệt kê hai digest cùng thuật toán. Không ghim C chưa duyệt. Một URL immutable → một hash thường dễ kiểm toán hơn.

**Bài 5:** HTTP 200 là phản hồi network, không chứng minh script đã qua SRI/CSP hay chạy thành công. Chẩn đoán: so URL, response thật, digest local, CORS, CSP/MIME, phiên bản/cache/redirect và phát hành nhiều edge. Khi file lạ/chưa duyệt, cần rollback về artifact đã tin cậy. Không xóa `integrity` để bỏ điều kiện kiểm tra. Nội dung chính phải nằm trong HTML hoặc có phương án server/native.

**Bài 6:** Render sẵn `h1`, `ul`/`li`/`a[href]` và các nội dung bắt buộc. Nếu dùng JS-only filter, ban đầu giữ form ẩn rồi **chỉ hiện khi listener đã gắn**; nếu muốn không-JS filter, dùng form GET với action tới endpoint server thật. Không chỉ tô một `div` giống link/nút. Live status chỉ báo khi việc tải/xử lý thực sự thành công.

**Bài 7:** HTTPS/TLS cho bảo vệ kênh; SRI cho bytes; CSP cho nguồn; CORS + `crossorigin` cho kiểm tra cross-origin; referrer policy cho thông tin Referer; audit mã/nguồn/phiên bản/dependency cho chất lượng và phạm vi quyền. Các lớp bổ sung cho nhau.

**Bài 8:** Không có “đáp án screenshot” cố định. Phải ghi rõ trình duyệt, status Network, Console và cách kiểm soát cache. Khi script sửa khác bytes đã ghim, nó không được thực thi hợp lệ; nội dung nền vẫn có. Khi JS tắt, mục lục và các link fragment vẫn hoạt động; nút nâng cao không hiện.

**Bài 9:** SRI file đầu vào không tự xác minh script phụ được tải sau. Cần kiểm tra dependency graph, các origin request, dữ liệu truy cập, CSP, license, hành vi/khả năng phục hồi. Form chính nên dùng HTML native và không chờ script analytics/tiện ích ngoài để xuất hiện. Kiểm tra bàn phím và tên truy cập khi dependency lỗi; cân nhắc loại bỏ/cô lập thư viện không cần thiết hoặc có mức quyền quá rộng.

**Bài 10:** Artifact mới phải được duyệt và có URL/hash mới; kiểm thử CORS/CSP, hash đúng/sai, lỗi CDN, rollback đồng bộ. Không ghi đè bytes của version cũ vì HTML đang cache với hash cũ sẽ **từ chối bản đã bị thay**. Giữ khả năng chạy và rollback các version đã phát hành trong thời gian cần thiết.

</details>

## 20. Checklist bàn giao tài nguyên ngoài

### 20.1. Checklist cấu trúc HTML

- [ ] Trang có `<!DOCTYPE html>`, `<html lang>`, `<head>`, title và nội dung chính đúng ngữ nghĩa.
- [ ] Link điều hướng dùng `a[href]` thật; nút hành động dùng `button`; biểu mẫu có `label`.
- [ ] Script/stylesheet ngoài được khai báo bằng đúng phần tử `script` hoặc `link` thích hợp.
- [ ] Tệp được ghim theo version bất biến, không phụ thuộc `latest` có thể đổi ngoài dự đoán.
- [ ] Mỗi tài nguyên cần SRI có `integrity` chứa **digest thật** từ đúng artifact được duyệt.
- [ ] Với cross-origin SRI, `crossorigin` và CORS response được kiểm tra.
- [ ] Chính sách referrer phù hợp nếu gửi request tới origin bên thứ ba.
- [ ] Không coi `integrity` trên ảnh/iframe là cơ chế thay thế SRI script/link nếu browser không hỗ trợ ngữ cảnh đó.

### 20.2. Checklist bảo mật và vận hành

- [ ] Đã xác minh nguồn thư viện, version, license và những rủi ro bảo mật cần thiết.
- [ ] Đã kiểm tra script có tải thêm phụ thuộc hoặc request tới origin khác không.
- [ ] Hash được tạo **sau bước build cuối**, không phải từ source chưa minify.
- [ ] Không tự tính hash từ response chưa tin cậy lúc chạy rồi lập tức chấp nhận nó.
- [ ] Có kiểm thử để chứng minh hash sai sẽ bị browser chặn.
- [ ] Không xóa integrity chỉ vì deploy lỗi; có khả năng xác minh và rollback.
- [ ] Cặp URL–hash–asset được quản lý cùng phiên bản phát hành.
- [ ] Đã rà soát CSP, HTTPS và các response header cần thiết; không coi một lớp thay thế các lớp còn lại.
- [ ] Đã kiểm tra CDN ở môi trường production/staging thực, gồm response, redirects, cache, content negotiation và edge khác nhau nếu có.
- [ ] Nếu dùng Integrity-Policy, đã kiểm tra browser support và phương án báo cáo/triển khai từng giai đoạn.

### 20.3. Checklist khả năng phục hồi và accessibility

- [ ] HTML ban đầu đã có nội dung thiết yếu, heading, form/links và hướng dẫn có nghĩa.
- [ ] Khi JS bị chặn, không có nút trông hoạt động nhưng thực tế không có handler.
- [ ] Khi stylesheet ngoài lỗi, chữ chính và chỉ báo focus vẫn đọc được.
- [ ] Điều hướng bằng bàn phím không phụ thuộc hoàn toàn vào script CDN.
- [ ] Không thông báo thành công cho tác vụ server trước khi nhận xác nhận cần thiết.
- [ ] Có thông báo lỗi ngắn gọn, dễ hiểu cho người dùng khi chức năng nâng cao không sẵn sàng.
- [ ] Đã thử mạng chậm, CDN 404, SRI mismatch, CSS lỗi và JS tắt.
- [ ] Đã kiểm tra Accessibility Tree và trình đọc màn hình ở môi trường mục tiêu nếu có.
- [ ] Form quan trọng có fallback hoặc đường phục hồi đáng tin cậy theo nghiệp vụ.
- [ ] Báo cáo kiểm thử ghi **kết quả thực tế**, không chỉ mô tả ý định.

## 21. Ghi nhớ và tài liệu tham khảo

- **SRI kiểm tra nội dung tệp bằng cryptographic hash.** Nó không tự xác nhận thư viện an toàn, không đánh giá license, không rà soát dependency và không bảo vệ được tài liệu HTML nếu cả HTML/hash đã bị kẻ tấn công sửa.
- Với HTML, dùng `integrity` cho `<script>` hoặc `<link>` ở các loại tải được hỗ trợ. Mẫu phổ biến là `sha384-` cộng digest Base64 thật.
- **Hash phải được tạo trước từ artifact đáng tin** ở bước build/release, không dựa vào phản hồi mạng không tin cậy tại runtime.
- Với nhiều hash, browser dùng **nhóm thuật toán mạnh nhất**; nhiều digest cùng nhóm có thể cho phép những bản đã được duyệt trước.
- **Tài nguyên cross-origin có SRI cần CORS phù hợp**; thường dùng `crossorigin="anonymous"` và header cho phép origin truy cập.
- Khi hash không khớp, trình duyệt **từ chối dùng tài nguyên**. HTTP 200 không có nghĩa JS đã thực thi hoặc CSS đã áp dụng.
- **Pin URL theo version**, kiểm soát CDN và rollback theo cặp URL–hash–asset; đừng bỏ integrity khi lỗi deploy.
- HTTPS, CSP, CORS và referrer policy **bổ sung** cho SRI, không thay thế nhiệm vụ của nhau.
- Kiểm tra **nội dung bên thứ ba và các request phát sinh** là công việc riêng, vì SRI trên một script không tự bảo vệ mọi phụ thuộc động.
- Thiết kế HTML ngữ nghĩa có nội dung nền để trang **vẫn sử dụng hữu ích khi JS/CSS ngoài bị chặn, tải chậm hoặc lỗi**.

Tài liệu tham khảo chính thức:

- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Subresource_Integrity)
- [HTML Standard — The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element)
- [HTML Standard — The link element](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element)
- [W3C — Subresource Integrity](https://www.w3.org/TR/SRI/)
- [MDN — HTML integrity attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/integrity)
- [MDN — HTML crossorigin attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/crossorigin)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
- [MDN — Integrity-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Integrity-Policy)
- [MDN — Integrity-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Integrity-Policy-Report-Only)
- [Chrome for Developers — Secure external subresources with SRI, CORS, and Referrer Policy](https://developer.chrome.com/docs/modern-web-guidance/guides/security/secure-external-subresources)
- [W3C WAI — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)


