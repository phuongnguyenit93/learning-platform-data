# Referrer policy và dữ liệu có thể lộ qua URL

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện và hiểu cách trình duyệt phân tích tài liệu thành DOM, tải tài nguyên và tiếp tục phục vụ người dùng khi mạng chậm hoặc có lỗi. Bên cạnh việc một trang **có hoạt động được không**, một câu hỏi bảo mật quan trọng là: **khi người dùng mở liên kết hoặc trang tải tài nguyên từ một website khác, thông tin của URL hiện tại có bị truyền theo request hay không?**

Ở chương **Ranh giới bảo mật**, bài học **“Referrer policy và dữ liệu có thể lộ qua URL”** tập trung vào cơ chế **`Referer` HTTP request header** và **`Referrer-Policy`**. Một URL không chỉ xác định đường đi; đường dẫn và tham số truy vấn của nó đôi khi còn chứa email, mã đơn hàng, bộ lọc cá nhân, mã xác nhận hoặc các token nhạy cảm. Trình duyệt có thể gửi một phần URL của trang nguồn như **referrer** cho đích nhận request. Nếu tác giả không hiểu ranh giới **cùng origin**, **khác origin** và **HTTPS → HTTP**, dữ liệu có thể đến bên nhận ngoài dự kiến.

**Nguyên tắc xuyên suốt:** chính sách referrer là **cơ chế giảm thông tin URL trang nguồn được tiết lộ qua một số request**, **không phải** cách hợp thức hóa việc đặt dữ liệu bí mật trong URL, không chặn tất cả kênh rò rỉ và không thay thế HTTPS, xác thực, phân quyền hoặc bảo vệ dữ liệu phía server.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **URL đích**, **URL trang nguồn** và **`Referer` request header**.
2. Chỉ ra sự khác nhau giữa **origin**, **đường dẫn**, **query string**, **fragment**, **username/password trong URL** và dữ liệu form.
3. Giải thích mặc định phổ biến của trình duyệt hiện đại: `strict-origin-when-cross-origin`.
4. Dự đoán referrer gửi đi khi **cùng origin**, **khác origin HTTPS** và **đi từ HTTPS xuống HTTP**.
5. So sánh chính xác tám giá trị chính sách `no-referrer`, `no-referrer-when-downgrade`, `origin`, `origin-when-cross-origin`, `same-origin`, `strict-origin`, `strict-origin-when-cross-origin` và `unsafe-url`.
6. Áp dụng chính sách qua **HTTP response header**, `<meta name="referrer">`, thuộc tính `referrerpolicy` trên phần tử phù hợp và `rel="noreferrer"` của liên kết.
7. Phân biệt `noreferrer`, `noopener`, `target="_blank"`, `referrerpolicy` và các header như `Origin`, `Location`.
8. Nhận diện những cách dữ liệu trong URL vẫn lộ qua **log, lịch sử, bookmark, chia sẻ liên kết, phân tích truy cập, redirect và bên nhận URL đích** kể cả khi chính sách referrer hạn chế.
9. Thiết kế đường đi an toàn hơn cho **form**, **liên kết ra ngoài**, **password reset/magic link**, **OAuth callback** và route cá nhân.
10. Kiểm tra bằng **DevTools → Network** với dữ liệu mô phỏng, kiểm thử trang tải chậm/lỗi và hoàn thành bài thực hành có đáp án.

## 2. Một URL chứa những gì?

Xét địa chỉ **giả định** (tên miền `example.test` chỉ dùng để minh họa, không cần truy cập):

```text
https://portal.example.test:443/ho-so/123?tab=orders&email=an%40example.test#payment
└─ scheme ───────── origin ────────┘ └ path ┘ └── query ───────────┘ └ fragment
```

Cấu trúc:

| Thành phần | Ví dụ | Ghi chú bảo mật |
| --- | --- | --- |
| **Scheme** | `https` | Phân biệt HTTP và HTTPS; ảnh hưởng chính sách downgrade. |
| **Host** | `portal.example.test` | Một phần origin; là thông tin có thể được chia sẻ dưới dạng origin. |
| **Port** | `443` | Port là một phần của origin; port mặc định có thể không được ghi trong URL tuần tự hóa. |
| **Path** | `/ho-so/123` | Có thể chứa mã hồ sơ, ID đối tượng hoặc token nếu thiết kế kém. |
| **Query** | `tab=orders&email=an%40example.test` | Dễ chứa bộ lọc, dữ liệu cá nhân hoặc bí mật do ứng dụng gắn nhầm. |
| **Fragment** | `#payment` | Thường được browser dùng phía client để xác định phần tài liệu; **không được gửi trong HTTP request target hay `Referer`**. |

**Origin** của một URL là bộ ba **scheme + host + port**, không bao gồm path, query hay fragment. Các ví dụ:

```text
https://portal.example.test/account
https://portal.example.test/settings
→ Cùng origin nếu scheme, host và port hiệu dụng giống nhau.

https://portal.example.test/account
https://api.example.test/account
→ Khác origin do host khác nhau.

https://portal.example.test/account
http://portal.example.test/account
→ Khác origin do scheme khác nhau.

https://portal.example.test/account
https://portal.example.test:8443/account
→ Khác origin do port khác nhau.
```

### 2.1. “Cùng website” chưa chắc cùng origin

Hai hostname `portal.example.test` và `static.example.test` có thể cùng một tổ chức quản lý, nhưng **khác origin**. Một CDN riêng, dịch vụ analytics, iframe thanh toán hoặc API subdomain cũng có thể nhận request **cross-origin**.

Hãy phân tích **origin thực** thay vì suy ra từ logo hoặc tên thương hiệu. Đây là một ranh giới cơ bản của web security.

### 2.2. Fragment không nằm trong request HTTP, nhưng không phải kho bí mật

Với URL:

```text
https://portal.example.test/page?view=list#private-code
```

HTTP request tới server chứa đường dẫn/query liên quan; **fragment `#private-code` không phải một phần HTTP request target**. Nó cũng không được gửi đi trong giá trị `Referer` theo quy tắc referrer thông thường.

Tuy nhiên, fragment vẫn có thể:

- Xuất hiện trong **thanh địa chỉ** và trong nội dung liên kết được sao chép/chia sẻ.
- Được **JavaScript trên trang đọc qua `location.hash`**.
- Bị ghi lại bởi mã phân tích/extension/script do ứng dụng hoặc bên thứ ba chạy nếu chúng chủ động thu thập.
- Tồn tại trong lịch sử/ứng dụng đồng bộ hoặc các kênh phía client tùy môi trường.

Vì thế **không đặt token bí mật vào fragment rồi coi đó là một cơ chế bảo mật**. Việc không tự động gửi fragment trong `Referer` chỉ loại bỏ **một** đường lộ.

### 2.3. Percent-encoding không phải mã hóa bí mật

```text
email=an%40example.test
```

`%40` là cách biểu diễn ký tự `@` trong URL. Người nhận vẫn có thể giải mã ra email. Tương tự, Base64 hoặc dạng escape không được coi là cơ chế che giấu dữ liệu khỏi người có URL.

## 3. `Referer`: URL của nơi phát sinh request

Tên HTTP header được viết lịch sử là **`Referer`** (thiếu một chữ `r` so với từ tiếng Anh *referrer*). Trong khi đó:

- **`Referer`**: tên header **request** mà server đích có thể nhận.
- **`Referrer-Policy`**: tên header **response** điều khiển chính sách tiết lộ referrer.
- **`referrerpolicy`**: tên thuộc tính HTML trên một số phần tử.
- **`document.referrer`**: thuộc tính DOM thể hiện địa chỉ nguồn điều hướng theo điều kiện áp dụng, **không phải** bản ghi của mọi header request.

Đừng tự sửa tên header thành `Referrer` khi viết request thủ công hoặc kiểm tra Network.

### 3.1. Ví dụ mở một liên kết

Người dùng đang ở:

```text
https://portal.example.test/khoa-hoc?topic=html#overview
```

và bấm:

```html
<a href="https://docs.example.test/huong-dan">
  Đọc tài liệu tham khảo
</a>
```

Browser điều hướng tới **URL đích** `https://docs.example.test/huong-dan`. Trong điều kiện áp dụng, request tới đích có thể mang header `Referer` chứa **một phần URL nguồn**, phụ thuộc `Referrer-Policy`.

**URL đích và referrer khác nhau:**

```http
GET /huong-dan HTTP/1.1
Host: docs.example.test
Referer: https://portal.example.test/
```

Đoạn request là **minh họa**, không phải kết quả Network thật. Với mặc định phổ biến `strict-origin-when-cross-origin` và điều hướng HTTPS sang HTTPS **khác origin**, chỉ **origin nguồn** được gửi, không phải `/khoa-hoc?topic=html` hoặc `#overview`.

### 3.2. Referrer không chỉ xuất hiện khi nhấn link

Tùy tài nguyên và cơ chế tải, referrer có thể liên quan các request do trang tạo:

- Người dùng điều hướng qua `<a href>` hoặc `<area href>`.
- Browser tải `<img src>`, `<script src>`, stylesheet từ `<link rel="stylesheet">`.
- Một `<iframe src>` điều hướng tới tài liệu nhúng.
- Ứng dụng gọi `fetch()`/XHR theo điều kiện và chính sách của request.
- CSS yêu cầu ảnh/font hoặc tài nguyên khác trong những bối cảnh có chính sách referrer liên quan.

**Không phải mọi request đều buộc có header này.** Trình duyệt có thể không có referrer, chính sách có thể chặn, chế độ duyệt và các quy tắc trình duyệt có thể can thiệp.

### 3.3. Vì sao referrer có ích?

Referrer từng được dùng cho:

- Biết một lượt điều hướng đến từ đâu.
- Thống kê nguồn traffic ở mức nào đó.
- Một số phép kiểm tra bổ sung phía server.
- Phân tích lỗi/điều hướng trong ứng dụng.

Tuy nhiên **`Referer` không phải nguồn xác thực danh tính hoặc quyền truy cập đáng tin**. Header có thể **vắng mặt**, bị hạn chế hoặc được tạo khác trong các client không phải trình duyệt. Không dùng nó làm biện pháp duy nhất chống CSRF hay bảo vệ endpoint.

## 4. Mặc định phổ biến: `strict-origin-when-cross-origin`

Trong các trình duyệt hiện đại, chính sách referrer mặc định thường là **`strict-origin-when-cross-origin`** nếu ứng dụng không cấu hình một chính sách khác. Giá trị này phân biệt ba trường hợp:

1. **Cùng origin:** gửi URL nguồn đầy đủ ở dạng dùng cho referrer, có path và query.
2. **Khác origin nhưng không downgrade bảo mật:** chỉ gửi **origin** của nguồn.
3. **Đi từ HTTPS sang HTTP:** **không gửi referrer**.

Điều này vừa giữ một số thông tin hữu ích khi điều hướng **trong cùng origin**, vừa hạn chế lộ path/query cho website khác.

### 4.1. Bảng quan sát với nguồn có query nhạy cảm

Giả định nguồn:

```text
https://portal.example.test/ho-so?view=private&student=AN-01#section-2
```

| Đích request | Quan hệ | Giá trị `Referer` dự kiến dưới mặc định |
| --- | --- | --- |
| `https://portal.example.test/support` | Cùng origin | `https://portal.example.test/ho-so?view=private&student=AN-01` |
| `https://cdn.example.test/image.webp` | Khác origin, HTTPS → HTTPS | `https://portal.example.test/` |
| `https://other.example.test/article` | Khác origin, HTTPS → HTTPS | `https://portal.example.test/` |
| `http://other.example.test/article` | HTTPS → HTTP | Không gửi `Referer` |

Fragment `#section-2` không xuất hiện trong các giá trị referrer. Đối với ví dụ HTTPS/port mặc định, origin thường được tuần tự hóa là `https://portal.example.test/`.

**Điểm dễ bỏ qua:** Mặc định **có thể gửi nguyên query trong cùng origin**. Nếu truy cập path `/reset?token=...` rồi yêu cầu một ảnh CSS/JS trong cùng origin, URL chứa token **có thể bị truyền trong `Referer` cho request nội bộ**. Điều này vẫn cần kiểm soát log, phân quyền và việc lưu trữ dữ liệu phía server.

### 4.2. HTTP → HTTPS không phải downgrade

Nếu nguồn ở `http://portal.example.test/page?topic=html` và đích ở `https://docs.example.test/`, đó không phải **HTTPS → HTTP downgrade**. Dưới `strict-origin-when-cross-origin`, với khác origin, referrer có thể là origin `http://portal.example.test/`. Đừng viết quy tắc sai “hễ HTTP tham gia thì luôn không có Referer”.

### 4.3. Mặc định không phải hợp đồng cho mọi trình duyệt

Chính sách mặc định và mức hỗ trợ phụ thuộc môi trường, phiên bản và cấu hình quyền riêng tư. Website cần mức bảo vệ cụ thể nên **chủ động đặt chính sách phù hợp**, không chỉ đoán rằng mọi user agent đều có cùng mặc định.

Nếu trình duyệt áp chính sách chặt hơn do bảo vệ người dùng, ứng dụng cũng phải **hoạt động khi `Referer` không được gửi**.

## 5. Tám chính sách referrer quan trọng

Các giá trị dưới đây cần được đọc theo ba cột: **cùng origin**, **khác origin không downgrade**, và **HTTPS → HTTP**. “URL đầy đủ” ở bảng này là **URL dùng làm referrer sau khi loại bỏ fragment/userinfo theo quy tắc**; không phải raw bytes của thanh địa chỉ.

| Chính sách | Cùng origin | Khác origin không downgrade | HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Không gửi | Không gửi | Không gửi |
| `no-referrer-when-downgrade` | URL đầy đủ | URL đầy đủ | Không gửi |
| `origin` | Chỉ origin | Chỉ origin | Chỉ origin |
| `origin-when-cross-origin` | URL đầy đủ | Chỉ origin | Chỉ origin |
| `same-origin` | URL đầy đủ | Không gửi | Không gửi |
| `strict-origin` | Chỉ origin | Chỉ origin | Không gửi |
| `strict-origin-when-cross-origin` | URL đầy đủ | Chỉ origin | Không gửi |
| `unsafe-url` | URL đầy đủ | URL đầy đủ | URL đầy đủ |

Trong bảng:

- **Không gửi** = giá trị `Referer` không được gửi theo chính sách trong tình huống đó.
- **Chỉ origin** = scheme + host + port hiệu dụng, không path/query.
- **URL đầy đủ** = có path/query, **không bao gồm fragment/userinfo**.
- **HTTPS → HTTP** là trường hợp downgrade; về bản chất đây là request **khác origin** do scheme đã thay đổi.

### 5.1. `no-referrer` — không gửi URL nguồn

```http
Referrer-Policy: no-referrer
```

Với chính sách này, request thuộc phạm vi áp dụng không gửi header `Referer`, kể cả điều hướng **trong cùng origin**.

Phù hợp khi tính riêng tư của URL nguồn được ưu tiên cao hoặc khi trang chứa đường dẫn/query nhạy cảm cần hạn chế thêm việc lộ qua header.

Giới hạn: URL hiện tại vẫn có thể xuất hiện ở **log server của chính request ban đầu**, lịch sử trình duyệt, bookmark, nội dung chia sẻ, analytics hoặc các nguồn khác.

### 5.2. `same-origin` — chỉ chia sẻ referrer trong origin

```http
Referrer-Policy: same-origin
```

Điều hướng/tải tài nguyên cùng origin có thể gửi URL nguồn đầy đủ; đi **khác origin** không gửi referrer. Đây là lựa chọn đáng cân nhắc khi trang vẫn cần dữ liệu nguồn nội bộ nhưng không muốn truyền thông tin nguồn cho website khác.

Điểm cần nhớ: **same-origin không ẩn query khỏi các request cùng origin**, vì vậy không được coi là bảo vệ hoàn chỉnh cho token trong URL.

### 5.3. `strict-origin` — chỉ origin, không downgrade

```http
Referrer-Policy: strict-origin
```

Chỉ chia sẻ origin khi điều kiện an toàn cho phép; không gửi referrer từ HTTPS xuống HTTP. So với mặc định `strict-origin-when-cross-origin`, nó còn **giảm chi tiết trên request cùng origin** từ URL đầy đủ xuống origin.

### 5.4. `strict-origin-when-cross-origin` — mặc định cân bằng

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Thường phù hợp làm baseline cho nhiều website: giữ referrer đầy đủ trong origin, chỉ origin cho request sang origin khác không downgrade, không gửi khi đi HTTPS → HTTP.

Nhưng nếu **toàn bộ path/query trên một trang cần giữ kín ngay cả đối với log/tài nguyên nội bộ**, cân nhắc chính sách chặt hơn và, quan trọng nhất, **thiết kế lại URL**.

### 5.5. `origin` và `origin-when-cross-origin` — cẩn thận downgrade

`origin` luôn có thể gửi **origin**, kể cả khi đi từ HTTPS xuống HTTP. `origin-when-cross-origin` giữ URL đầy đủ cùng origin, gửi origin khi khác origin và **không tự chặn downgrade** như các giá trị có chữ `strict`.

Điều đó có thể làm lộ tên origin trên một kết nối HTTP không mã hóa. Nếu bảo vệ dữ liệu khi downgrade là ưu tiên, cần hiểu khác biệt trước khi chọn.

### 5.6. `no-referrer-when-downgrade` — hạn chế đối với cross-origin

```http
Referrer-Policy: no-referrer-when-downgrade
```

Chính sách này có thể gửi **path và query** của nguồn sang **website HTTPS khác**. Do đó, nó **kém bảo vệ quyền riêng tư hơn** mặc định hiện đại trong trường hợp HTTPS → HTTPS khác origin.

Không chọn chỉ vì tên chứa cụm “no-referrer”: nó chỉ chặn trong tình huống downgrade.

### 5.7. `unsafe-url` — nguy cơ rò path/query

```http
Referrer-Policy: unsafe-url
```

Giá trị này cho phép gửi URL nguồn đầy đủ (trừ fragment/userinfo theo quy tắc) sang origin khác, **kể cả HTTPS → HTTP**. Đặc biệt nguy hiểm nếu URL chứa mã đặt lại mật khẩu, email hoặc định danh nhạy cảm.

**Không dùng `unsafe-url` chỉ để lấy thêm dữ liệu analytics** khi không có đánh giá rõ ràng về quyền riêng tư và hậu quả rò rỉ.

### 5.8. Chọn chính sách theo mức tối thiểu phải tiết lộ

| Mục tiêu | Giá trị thường đáng cân nhắc | Điều kiện kèm theo |
| --- | --- | --- |
| Không phát tán URL nguồn qua referrer | `no-referrer` | Vẫn không đặt bí mật trong URL; kiểm thử hệ thống phụ thuộc referrer. |
| Chỉ cho referrer đầy đủ trong ứng dụng cùng origin | `same-origin` | Hiểu rằng log nội bộ vẫn có thể nhận path/query. |
| Chỉ cho biết origin nguồn, trừ downgrade | `strict-origin` | Chấp nhận website nhận được tên origin. |
| Cân bằng thông thường | `strict-origin-when-cross-origin` | Kiểm tra endpoint nhạy cảm cùng origin. |
| Bắt buộc chia sẻ nhiều dữ liệu cross-origin | Cần thiết kế yêu cầu rất kỹ; tránh `unsafe-url` | Ưu tiên truyền dữ liệu có chủ đích qua API an toàn, không lấy từ URL nguồn. |

**Không có một chính sách “tốt nhất cho mọi hệ thống”.** Website cần đánh giá URL thực tế, yêu cầu sản phẩm, dịch vụ ngoài, logging và khả năng dùng của người dùng.

## 6. Cấu hình qua HTTP response header

Khi server trả về tài liệu HTML, nó có thể chỉ định chính sách ở **HTTP response header**:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin

<!doctype html>
<html lang="vi">
  ...
</html>
```

Đây là **minh họa một response**, không phải nguyên một file HTML phải chép vào `index.html`. Header ở bên ngoài body HTML, do server hoặc tầng phân phối tài nguyên thiết lập.

### 6.1. Lợi ích của response header

- Có thể áp chính sách **ngay từ response**, thay vì đợi parser đọc đến một `meta` nào đó.
- Có thể cấu hình nhất quán cho nhóm route/trang phù hợp.
- Có thể áp cho những response/tài nguyên không phải tài liệu HTML theo những quy tắc liên quan.
- Dễ quan sát chính sách mà server gửi ở **DevTools → Network → Response Headers**.

**Lưu ý:** Một header trên trang gốc không phải lời hứa rằng mọi tài liệu được nhúng sau đó sẽ kế thừa chính xác chính sách ấy. Tài liệu trong iframe hoặc các response khác có ngữ cảnh/chính sách riêng; phải kiểm tra ở đúng phạm vi.

### 6.2. Ví dụ lựa chọn mức giảm tiết lộ

Trường hợp website tài liệu thông thường, có thể chủ động chọn:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Trường hợp trang nhạy cảm về nguồn điều hướng, có thể chọn:

```http
Referrer-Policy: no-referrer
```

Nhưng **đặt chính sách ở server không tự xóa query đã xuất hiện trong request URL**. Server vẫn đã nhận URL đích của request ban đầu, còn các tầng log/tracing trước ứng dụng có thể đã ghi nó.

### 6.3. Chính sách cần được kiểm tra cùng response thật

Một website có thể có:

- Reverse proxy/CDN đặt header.
- Server ứng dụng đặt header.
- Middleware bảo mật hoặc quy tắc theo route.
- Response 200, 302, 404 hoặc các luồng lỗi khác nhau.

Nếu trang nhạy cảm bị chuyển hướng qua nhiều response, **đừng chỉ kiểm tra header ở trang cuối** rồi mặc định toàn bộ chuỗi đều được bảo vệ. Xem từng bước trong Network và thiết kế chính sách ở **response phù hợp trước khi request nhạy cảm phát sinh**.

## 7. Cấu hình trong HTML bằng `<meta name="referrer">`

Một tài liệu HTML có thể khai báo:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta
      name="referrer"
      content="strict-origin-when-cross-origin">
    <title>Tài liệu HTML</title>
  </head>
  <body>
    <h1>Tài liệu HTML</h1>
    <p>Nội dung bài học.</p>
  </body>
</html>
```

Ở đây:

- `name="referrer"` là loại metadata.
- `content="strict-origin-when-cross-origin"` là giá trị policy.
- Thuộc tính này nói về **mức thông tin URL nguồn được gửi**, không tạo thẻ `<a>` hay thay chức năng điều hướng.

### 7.1. `meta` cần xuất hiện đủ sớm

Một `meta` chỉ có tác dụng sau khi nó đã được parser xử lý theo quy tắc áp dụng. Nếu tài liệu **đã bắt đầu tải ảnh/script/link trước khi parser tới `meta`**, không nên giả định các request sớm ấy được điều khiển hồi tố bởi chính sách khai báo muộn.

**Thực hành tốt:** nếu dùng `meta name="referrer"`, đặt nó gần đầu `head`; với yêu cầu cần chính sách ngay từ response, ưu tiên **HTTP `Referrer-Policy` header** từ server.

### 7.2. Không nhầm `name="referrer"` và `http-equiv`

Đoạn này là dạng metadata HTML:

```html
<meta name="referrer" content="no-referrer">
```

Nó **không phải** một HTTP response header thật. Đừng suy luận rằng thêm một thẻ `meta` tương ứng với việc server đã gửi:

```http
Referrer-Policy: no-referrer
```

Muốn xác minh response header, vào **Network → Headers**; muốn xem metadata đã được parser nhận, vào **Elements**.

### 7.3. Không dựa vào việc gộp nhiều chính sách mâu thuẫn

Ví dụ cấu hình khó đọc:

```html
<meta name="referrer" content="no-referrer">
<!-- Một thư viện khác chèn thêm metadata referrer khác: không nên. -->
<meta name="referrer" content="unsafe-url">
```

Khi có nhiều nguồn cấu hình hoặc metadata mâu thuẫn, thời điểm áp dụng và quy tắc xử lý có thể phức tạp. Không biến “trình duyệt tự chọn chính sách chặt nhất” thành giả định. Thiết kế **một chính sách nhất quán**, kiểm tra actual outgoing requests và tránh để thư viện tự thay policy ngoài ý định.

## 8. Chính sách theo từng phần tử với `referrerpolicy`

Đôi khi trang có baseline bình thường nhưng một **request cụ thể** cần bảo vệ mạnh hơn. Những phần tử có hỗ trợ thuộc tính `referrerpolicy` cho phép đặt gợi ý chính sách ở mức yêu cầu tài nguyên/điều hướng.

### 8.1. Liên kết ra ngoài

```html
<a
  href="https://docs.example.test/huong-dan"
  referrerpolicy="no-referrer">
  Đọc hướng dẫn ngoài website
</a>
```

Nếu browser hỗ trợ và áp dụng đúng, **request điều hướng do link này tạo** không gửi `Referer` từ trang nguồn.

Nó **không** làm ẩn URL đích với `docs.example.test`; nơi nhận request vẫn biết người dùng đang truy cập **đường dẫn đích**.

### 8.2. Ảnh ngoài origin

```html
<figure>
  <img
    src="https://images.example.test/diagram-html.webp"
    referrerpolicy="no-referrer"
    width="800"
    height="450"
    alt="Sơ đồ html có hai nhánh head và body">
  <figcaption>
    Cấu trúc cơ bản của một tài liệu HTML.
  </figcaption>
</figure>
```

Thuộc tính trên `img` ảnh hưởng tới request tải ảnh trong phạm vi áp dụng, **không** khiến ảnh có quyền truy cập ít dữ liệu hơn khi chính nó được hiển thị hay xử lý ở ứng dụng.

Nếu server ảnh có cơ chế “hotlink protection” dựa vào `Referer`, việc bỏ header có thể khiến request **bị từ chối**. Vì vậy cần thử chức năng thực tế trước khi dùng chính sách quá chặt cho tài nguyên ngoài.

### 8.3. Script ngoài và stylesheet

```html
<link
  rel="stylesheet"
  href="https://static.example.test/lesson.css"
  referrerpolicy="no-referrer">

<script
  defer
  src="https://static.example.test/lesson-ui.js"
  referrerpolicy="no-referrer"></script>
```

`referrerpolicy` ở `link` và `script` có thể kiểm soát thông tin referrer đối với **request tương ứng**. Nhưng nếu script từ bên thứ ba **thực thi trong ngữ cảnh trang** thì nó vẫn có thể truy cập các API/DOM mà JavaScript chạy trên trang được phép truy cập.

**Điểm cực kỳ quan trọng:** đặt `referrerpolicy="no-referrer"` lên `script` **không** ngăn code của script sau khi tải đọc:

```js
console.log(window.location.href);
```

Nếu bạn không tin nhà cung cấp script, **giải pháp là không cấp quyền thực thi script đó trong trang**, hoặc thiết kế cách nhúng/cô lập phù hợp; không phải chỉ giấu `Referer` của request tải file.

### 8.4. Iframe: chính sách request nhúng không phải sandbox

```html
<iframe
  src="https://videos.example.test/embed/lesson-01"
  title="Video minh họa cấu trúc HTML"
  referrerpolicy="no-referrer"
  loading="lazy"></iframe>
```

Ở đây `referrerpolicy` có thể hạn chế referrer của **request điều hướng iframe**. Nó không:

- Thay cho cơ chế **same-origin policy** hoặc `sandbox`.
- Giới hạn toàn bộ cookie mà bên nhận có thể dùng theo chính sách cookie.
- Ngăn bên nhận biết URL `/embed/lesson-01` được yêu cầu.
- Tự đặt chính sách cho **mọi request phát sinh về sau từ tài liệu trong iframe**.
- Tự bảo đảm video chạy tốt hoặc không theo dõi người xem.

Iframe nhúng là một **ranh giới bảo mật và riêng tư riêng**, cần cân nhắc nguồn, sandbox, permissions, cookies và thông báo người dùng khi phù hợp.

### 8.5. Thuộc tính trên link không đổi chính sách cả trang

```html
<a
  href="https://docs.example.test/"
  referrerpolicy="no-referrer">
  Hướng dẫn ngoài
</a>

<img
  src="https://images.example.test/cover.webp"
  alt="Ảnh bìa bài học">
```

Link thứ nhất có chính sách riêng cho request của nó. Nó **không tự làm request ảnh thứ hai có `no-referrer`**. Muốn bảo vệ ở cấp tài liệu, dùng chính sách tài liệu; muốn chỉ tác động tới một request, dùng thuộc tính đúng chỗ.

## 9. `rel="noreferrer"`, `rel="noopener"` và tab mới

Liên kết HTML còn có cơ chế:

```html
<a
  href="https://docs.example.test/"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu tham khảo ở tab mới
</a>
```

Hai giá trị trong `rel` có mục đích riêng:

| Giá trị | Mục đích |
| --- | --- |
| `noreferrer` | Yêu cầu không gửi thông tin referrer cho điều hướng do liên kết tạo; trong HTML hiện đại còn có quan hệ với hành vi `noopener`. |
| `noopener` | Ngăn tài liệu được mở có quyền truy cập `window.opener` của cửa sổ nguồn theo cơ chế áp dụng. |
| `target="_blank"` | Yêu cầu mở một ngữ cảnh duyệt mới/tab mới, không phải một chính sách referrer. |

Trong các trình duyệt hiện đại, liên kết `target="_blank"` có những bảo vệ `noopener` mặc định theo đặc tả, nhưng **không suy từ đó rằng referrer cũng bị xóa**. Khi cần tuyên bố rõ cả hai ý định, viết `rel="noopener noreferrer"` và kiểm thử.

### 9.1. `noopener` không phải `noreferrer`

```html
<a href="https://docs.example.test/" rel="noopener">
  Đọc tài liệu
</a>
```

`noopener` nhằm xử lý quan hệ giữa cửa sổ mở và cửa sổ nguồn; nó **không tự đặt `Referrer-Policy: no-referrer`**. Nếu bạn cần không gửi URL nguồn, dùng `noreferrer` hoặc `referrerpolicy="no-referrer"` theo yêu cầu.

### 9.2. `noreferrer` khác với việc ẩn URL đích

Xem:

```html
<a
  href="https://docs.example.test/learn?email=an%40example.test"
  rel="noreferrer">
  Xem tài liệu
</a>
```

Ngay cả khi không có `Referer`, **URL đích vẫn là `/learn?email=...`**. Server ở `docs.example.test` vẫn nhận đường dẫn/query đó. Đây là lỗi **đưa dữ liệu vào URL đích**, không phải lỗi referrer.

Sửa bằng một link không chứa dữ liệu cá nhân nếu không có lý do và sự cho phép rõ ràng để chia sẻ:

```html
<a
  href="https://docs.example.test/learn"
  rel="noreferrer">
  Xem tài liệu
</a>
```

### 9.3. Không dùng tab mới để “chữa” lộ referrer

Mở tab mới hay cùng tab là vấn đề điều hướng và trải nghiệm người dùng. Một liên kết mở tab mới **vẫn là một request**; nếu không có chính sách hạn chế, nó có thể có referrer. Đừng tự động thêm `target="_blank"` chỉ để đạt mục tiêu riêng tư.

### 9.4. `referrerpolicy` và `rel=noreferrer`: chọn cách rõ ràng

Hai cách sau có thể diễn đạt ý định hạn chế referrer của một liên kết:

```html
<a href="https://docs.example.test/" referrerpolicy="no-referrer">
  Tài liệu
</a>

<a href="https://docs.example.test/" rel="noreferrer">
  Tài liệu khác
</a>
```

Với link mở tab mới, nếu cần thêm chống truy cập opener, có thể khai báo rõ `rel="noopener noreferrer"`. Tránh chất chồng nhiều cơ chế mâu thuẫn mà không kiểm thử policy hiệu dụng.

## 10. Request subresource và script bên thứ ba: hai lớp tiết lộ

Giả sử một trang có:

```html
<script src="https://analytics.example.test/tracker.js"></script>
<img
  src="https://images.example.test/banner.webp"
  alt="">
```

Có ít nhất **hai ranh giới riêng**:

1. **Lúc request tài nguyên:** browser có thể gửi header `Referer` tới origin đích theo chính sách.
2. **Sau khi tài nguyên được xử lý:** ví dụ JavaScript đã tải từ origin khác có thể **chạy như script của tài liệu** và đọc nhiều dữ liệu DOM/URL của trang theo quyền của script.

`referrerpolicy="no-referrer"` hoặc header `Referrer-Policy: no-referrer` giúp hạn chế **ranh giới (1)**. Nó **không giải quyết toàn bộ ranh giới (2)**.

### 10.1. Request script không có referrer ≠ script không biết trang hiện tại

```html
<script
  src="https://analytics.example.test/tracker.js"
  referrerpolicy="no-referrer"></script>
```

Nếu code trong `tracker.js` tự thu thập:

```js
// Mã minh họa hành vi có thể có; không nên thu thập dữ liệu
// nhạy cảm của người dùng khi chưa có cơ sở pháp lý/chính sách rõ.
const currentPage = window.location.href;
```

thì thuộc tính `referrerpolicy` của request tải file **không làm `location.href` biến mất**. Bảo vệ ứng dụng phải xét **mọi script có quyền thực thi**, tránh URL mang bí mật và giới hạn tích hợp bên thứ ba.

### 10.2. Ảnh và video ngoài origin cũng là request

Một ảnh ngoài website có thể cho server ảnh biết ít nhất:

- URL ảnh được yêu cầu.
- Thời điểm request, thông tin mạng và những header khác do browser gửi theo quy tắc.
- Một phần referrer nếu chính sách cho phép.

`no-referrer` chỉ xử lý **một header**, không khiến request trở nên “ẩn danh”. Tương tự, video/iframe nhúng có hệ quả về cookies, tracking và tương tác người dùng riêng.

### 10.3. CSP, CORS và referrer policy là ba việc khác nhau

| Cơ chế | Mục tiêu chính |
| --- | --- |
| **Referrer policy** | Giới hạn thông tin URL nguồn được gửi như referrer. |
| **Content Security Policy (CSP)** | Hạn chế nguồn/tác vụ nội dung được phép theo chính sách; có thể hỗ trợ giảm XSS và tích hợp không mong muốn. |
| **Cross-Origin Resource Sharing (CORS)** | Quy định những phản hồi cross-origin mà JavaScript được phép đọc trong các điều kiện áp dụng. |
| **Same-Origin Policy** | Một số giới hạn nền tảng giữa các origin đối với dữ liệu và đối tượng. |
| **Permissions Policy/iframe sandbox** | Giới hạn một số tính năng/quyền hoặc hành vi của tài liệu nhúng theo ngữ cảnh. |

**Không dùng chính sách referrer để thay CORS/CSP**, cũng không dùng CORS để “giấu `Referer`”. Chúng giải quyết các lớp khác nhau trong kiến trúc web.

## 11. URL có thể lộ qua những kênh nào ngoài `Referer`?

Nếu một địa chỉ có dạng:

```text
https://portal.example.test/account?email=an%40example.test&view=private
```

chính sách `no-referrer` có thể chặn header `Referer` được tạo từ tài liệu này, nhưng **không xóa URL hoặc thông tin trên URL**. Hãy nghĩ theo **vòng đời đầy đủ của địa chỉ**.

| Kênh | Dữ liệu nào có thể lộ? | Referrer-Policy có xử lý trực tiếp không? |
| --- | --- | --- |
| **Request tới server đích** | Path và query của **chính URL được yêu cầu**. | **Không.** Đây là URL đích, không phải header referrer. |
| **Reverse proxy, server log, APM/tracing** | Đường dẫn/query của request khi hệ thống ghi log; đôi khi có header khác. | **Không xóa** URL đích đã nhận; có thể giảm một header trong những request sau. |
| **Browser history** | Địa chỉ đã điều hướng, có thể gồm path/query/fragment. | Không trực tiếp. |
| **Bookmark và đồng bộ** | URL được lưu và đồng bộ theo tính năng người dùng dùng. | Không trực tiếp. |
| **Sao chép/chia sẻ link, email/chat** | Toàn bộ URL được người dùng/ứng dụng chia sẻ. | Không trực tiếp. |
| **Screenshot/ghi màn hình** | Nội dung URL đang hiển thị trên thanh địa chỉ. | Không trực tiếp. |
| **JavaScript trên trang** | `location.href`, query và fragment trong quyền truy cập phù hợp. | Không hạn chế riêng việc đọc URL bằng script đã chạy. |
| **Third-party analytics** | Thông số mà SDK tự thu thập, chẳng hạn page URL, nếu được cấu hình như vậy. | Không tự vô hiệu hóa việc gửi URL qua API khác. |
| **`Referer` header của request tiếp theo** | URL nguồn đầy đủ, origin hoặc không gì tùy policy. | **Có, đây là phạm vi chính.** |
| **`href` tới website khác có query** | URL đích cùng các query mà tác giả đã gắn vào link. | Không giấu được query do chính đích nhận. |
| **URL fragment** | Không nằm trong HTTP request target/`Referer` nhưng có thể lộ ở client. | Chặn referrer không giải quyết các kênh client. |

### 11.1. URL đích và referrer phải được xử lý riêng

So sánh hai lỗi:

**Lỗi A — URL nguồn nhạy cảm:**

```text
Nguồn: https://portal.example.test/reset?code=SAMPLE-ONCE-01
Đích:  https://docs.example.test/help
```

Một chính sách như `no-referrer` có thể giúp **không gửi đường dẫn/query nguồn qua `Referer`** cho request điều hướng.

**Lỗi B — URL đích tự chứa thông tin nhạy cảm:**

```text
Nguồn: https://portal.example.test/help
Đích:  https://docs.example.test/support?code=SAMPLE-ONCE-01
```

Ở lỗi B, server `docs.example.test` nhận `code` trực tiếp trong URL đích, **kể cả khi `Referer` hoàn toàn bị chặn**.

Các mã `SAMPLE-ONCE-01` ở đây **chỉ là chuỗi ví dụ giả lập**, không phải token xác thực thật.

### 11.2. HTTPS giải quyết được gì?

HTTPS bảo vệ **tính bí mật và toàn vẹn của trao đổi trên đường truyền** theo mô hình TLS giữa client và endpoint được kết nối. Nó **không ngăn chính endpoint** nhìn thấy path/query URL request, cũng không xóa URL khỏi lịch sử người dùng hoặc log của những tầng dịch vụ được phép xử lý traffic.

**Không đúng:** “Đã dùng HTTPS thì đưa mật khẩu, access token hoặc email vào query là an toàn.”

**Đúng hơn:** Dùng HTTPS là cần thiết, đồng thời **tránh đưa bí mật vào URL**, giảm log nhạy cảm, giới hạn token và áp dụng chính sách referrer phù hợp.

### 11.3. Mã định danh công khai và dữ liệu bí mật không giống nhau

Một URL:

```text
https://portal.example.test/khoa-hoc/html-co-ban
```

thường chứa slug công khai hợp lý. Một URL khác:

```text
https://portal.example.test/ho-so/123?access_token=SAMPLE-SECRET-01
```

đã trộn đường dẫn đối tượng với một bí mật truy cập. **Không phải mọi query đều nhạy cảm**, nhưng bất kỳ dữ liệu nào mà người không được phép biết **không nên tự do đọc hoặc chia sẻ** cần được xem xét cẩn trọng trước khi đưa vào URL.

### 11.4. Log và dữ liệu giám sát cần được thiết kế riêng

Cách giảm rủi ro thực hành:

- Tránh đưa token/mật khẩu/khóa API vào path/query.
- Với URL bắt buộc có mã ngắn hạn, thiết kế **lọc/redact** query nhạy cảm trong access log và APM.
- Hạn chế quyền xem log, thời gian lưu và nơi chia sẻ log.
- Không đưa full `location.href` tùy tiện vào analytics hoặc error reporting.
- Với dữ liệu cần audit, ghi **event ID hoặc thông tin không nhạy cảm** thay vì raw credential.
- Tránh ghi nguyên request body chứa mật khẩu/token nếu không có mục đích bảo mật/chính sách phù hợp.

Referrer policy **chỉ là một hàng rào trong chuỗi này**.

## 12. Thiết kế URL và biểu mẫu: khi nào dùng GET, khi nào dùng POST?

Một trang HTML có thể gửi form bằng `GET` hoặc `POST`. Đừng xem hai phương thức giống nhau về cách biểu diễn dữ liệu:

### 12.1. GET phù hợp với tìm kiếm không nhạy cảm

```html
<form action="/khoa-hoc" method="get">
  <label for="topic">Chủ đề</label>
  <select id="topic" name="topic">
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </select>
  <button type="submit">Lọc khóa học</button>
</form>
```

Với GET, browser thường tạo URL dạng:

```text
https://portal.example.test/khoa-hoc?topic=html
```

Đây là dữ liệu **không nhạy cảm** và việc bookmark/chia sẻ truy vấn có thể có ích. Dù vậy, query có thể xuất hiện trong log, history và referrer cùng origin theo mặc định.

### 12.2. Không gửi mật khẩu hoặc thông tin nhạy cảm bằng GET

Phản ví dụ:

```html
<!-- Không dùng cho mật khẩu. -->
<form action="/dang-nhap" method="get">
  <label for="username">Tài khoản</label>
  <input id="username" name="username">
  <label for="password">Mật khẩu</label>
  <input id="password" name="password" type="password">
  <button type="submit">Đăng nhập</button>
</form>
```

Với GET, dữ liệu có thể được đưa vào query URL, ví dụ một giá trị mật khẩu giả định:

```text
/dang-nhap?username=student&password=DEMO-PASSWORD-NOT-REAL
```

Thuộc tính `type="password"` chỉ ảnh hưởng cách nhập/hiển thị ký tự trong trường; nó **không ngăn dữ liệu bị đưa vào URL khi dùng GET**.

### 12.3. POST là lựa chọn phù hợp hơn cho thông tin nhạy cảm trong form

```html
<form action="/dang-nhap" method="post">
  <label for="login-username">Tài khoản</label>
  <input
    id="login-username"
    name="username"
    autocomplete="username"
    required>

  <label for="login-password">Mật khẩu</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required>

  <button type="submit">Đăng nhập</button>
</form>
```

Với POST chuẩn HTML, dữ liệu form thường nằm trong **request body**, thay vì tự trở thành query URL vì phương thức GET. Điều này giúp **tránh một số kênh lộ từ URL**.

Nhưng **POST không tự mã hóa dữ liệu**, không đảm bảo bảo mật khi không có HTTPS và không thay kiểm tra phía server:

- Bắt buộc dùng HTTPS cho xác thực thực tế.
- Server xác minh danh tính, phiên, quyền và dữ liệu.
- CSRF protection/SameSite/cookie policy cần được thiết kế tùy luồng.
- Request body vẫn có thể bị log nếu hệ thống ghi sai.
- Redirect sau submit và thông báo lỗi không được đính kèm password/token vào `Location`.

### 12.4. Không tự gắn dữ liệu nhạy cảm vào `action`

Ngay cả khi form dùng POST, **URL đích** vẫn có thể chứa query do tác giả viết:

```html
<!-- Kém: URL action vẫn mang dữ liệu cá nhân giả định. -->
<form
  action="/dang-ky?email=an%40example.test"
  method="post">
  <button type="submit">Gửi</button>
</form>
```

Sửa thành:

```html
<form action="/dang-ky" method="post">
  <label for="signup-email">Email</label>
  <input
    id="signup-email"
    name="email"
    type="email"
    autocomplete="email"
    required>
  <button type="submit">Gửi</button>
</form>
```

Chọn POST không có nghĩa mọi URL trong trang đều tự được làm sạch; **đường dẫn request và `action` vẫn phải thiết kế có chủ đích**.

## 13. Password reset và magic link: trường hợp URL token khó tránh hoàn toàn

Một số luồng xác nhận tài khoản sử dụng liên kết được gửi qua email, ví dụ:

```text
https://portal.example.test/dat-lai-mat-khau?token=DEMO-RESET-ONLY
```

Token ở đây là **giá trị giả định để học**, không phải token có quyền thật. Ở nhiều hệ thống, token trong link là một dạng **bearer credential**: ai sở hữu link hợp lệ có thể thực hiện một bước của luồng xác nhận theo điều kiện server. Vì vậy, mức bảo vệ phải cao hơn một URL tìm kiếm thông thường.

### 13.1. Những rủi ro cần xét

1. Link được chia sẻ hoặc chuyển tiếp email.
2. URL xuất hiện trong lịch sử, bookmark, screenshot hoặc browser sync.
3. Request ban đầu với query token xuất hiện trong proxy/server log.
4. Trang xác nhận tải script, ảnh hoặc iframe ngoài origin, có nguy cơ truyền referrer nếu policy cho phép.
5. Bất kỳ script được phép chạy trên trang có thể đọc `location.href`.
6. Token có thể bị sử dụng nhiều lần, hết hạn không đúng hoặc không bị vô hiệu hóa sau thao tác.
7. Công cụ xem trước link/email scanner có thể truy cập link trước người dùng thật; ứng dụng cần hiểu hành vi đó.

### 13.2. Những biện pháp phù hợp

- Dùng token **ngẫu nhiên khó đoán**, **ngắn hạn**, **một lần sử dụng** theo thiết kế nghiệp vụ.
- Hạn chế ý nghĩa token: không dùng chung làm access token lâu dài của toàn ứng dụng.
- Kiểm tra token, thời gian hết hạn và trạng thái tiêu thụ **phía server**.
- Tránh ghi raw token trong log; nếu lưu token để xác minh, cân nhắc lưu một dạng băm phù hợp và bảo vệ dữ liệu lưu trữ.
- Đặt chính sách chặt, ví dụ `Referrer-Policy: no-referrer`, ngay trên response nhạy cảm; tránh tài nguyên ngoài không cần thiết.
- Ưu tiên trang xác nhận có nội dung HTML tối thiểu và bước **xác nhận bằng hành động có chủ đích**, thay vì tự động thực hiện tác vụ nguy hiểm chỉ vì một URL bị các bộ quét link mở.
- Sau khi xác minh/tiêu thụ token, chuyển người dùng tới **URL sạch** không còn chứa token.
- Không gửi token lại qua query của link trợ giúp, analytics, redirect hoặc tải tài nguyên khác.

### 13.3. Minh họa response và trang xác nhận

Response khi người dùng truy cập link một lần:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store
```

Và body có thể trình bày **bằng HTML gốc**:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Xác nhận đặt lại mật khẩu</title>
  </head>
  <body>
    <main>
      <h1>Xác nhận đặt lại mật khẩu</h1>
      <p>
        Nếu bạn vừa yêu cầu đặt lại mật khẩu,
        hãy tiếp tục theo hướng dẫn bảo mật.
      </p>
      <p>
        Nếu không thực hiện yêu cầu này,
        bạn có thể đóng trang.
      </p>
    </main>
  </body>
</html>
```

Đây là **ví dụ về cách trình bày response bảo mật**, không phải triển khai đầy đủ luồng đặt lại mật khẩu. Server phải xác minh token và tạo bước tiếp theo; **không hiển thị lại token trong HTML**. Một HTTP response dùng `no-store` có thể giảm một số kênh lưu cache nhưng **không xóa lịch sử, proxy log hoặc mọi bản sao URL**.

### 13.4. Vì sao không đủ nếu chỉ dùng `no-referrer`?

Ngay khi người dùng mở link:

```http
GET /dat-lai-mat-khau?token=DEMO-RESET-ONLY HTTP/1.1
Host: portal.example.test
```

Server **đã nhận query token trong request target**. `Referrer-Policy: no-referrer` của response **không xóa dữ liệu đó khỏi request vừa tới**, cũng không sửa những log đã được tạo.

Chính sách chỉ giúp hạn chế **referrer của những request phát sinh theo phạm vi áp dụng về sau**. Đây là lý do yêu cầu **token short-lived, one-time, log redaction và URL sạch** vẫn quan trọng.

### 13.5. Trang “sạch URL” không phải phép xóa dữ liệu lịch sử tuyệt đối

Sau khi xác minh token, server có thể chuyển hướng tới:

```http
HTTP/1.1 303 See Other
Location: /tai-khoan/hoan-tat
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`303 See Other` và URL mới là ví dụ minh họa **luồng chuyển sang trang kết quả sạch sau một thao tác phù hợp**. Chi tiết bước submit/redirect phụ thuộc thiết kế xác thực; không áp dụng máy móc cho GET link token mà không cân nhắc các bot/link-preview.

URL cuối không chứa token giúp giảm nguy cơ **chia sẻ lại token**, nhưng **URL ban đầu vẫn có thể đã xuất hiện trong lịch sử hoặc hệ thống log**. Trạng thái token phải được kiểm soát từ server, không chỉ từ thanh địa chỉ.

## 14. OAuth callback và mã xác nhận: trường hợp ranh giới nhiều bên

Một số luồng đăng nhập dùng Authorization Code Flow có callback minh họa:

```text
https://portal.example.test/oauth/callback?code=DEMO-AUTH-CODE&state=DEMO-STATE
```

Các giá trị là **giả định**, không dùng để đăng nhập thật. Mã `code` và `state` có ý nghĩa bảo mật trong giao thức; không nên coi chúng như thông tin thống kê công khai.

### 14.1. Những chặng cần bảo vệ

1. User agent điều hướng từ nhà cung cấp định danh về redirect URI đã đăng ký.
2. Ứng dụng nhận callback với `code`/`state`.
3. Ứng dụng xác minh `state`/ngữ cảnh phiên phù hợp và thực hiện **code exchange** với các kiểm tra của giao thức (ví dụ PKCE cho public clients).
4. Ứng dụng lập phiên theo cách an toàn.
5. Người dùng được chuyển tới URL sạch, không chứa mã callback.

**Không tự tạo giao thức OAuth** chỉ bằng cách kiểm tra có query `code`. Cần dùng triển khai/thư viện phù hợp với chuẩn và yêu cầu bảo mật của môi trường.

### 14.2. Referrer policy ở callback giúp gì?

`Referrer-Policy: no-referrer` có thể giúp **không để URL callback đi theo `Referer`** khi trang callback tạo request khác trong phạm vi áp dụng. Tuy nhiên:

- Server nhận callback **đã thấy URL đích** có `code`/`state`.
- Script chạy trên trang callback có thể đọc query nếu URL chưa được làm sạch.
- Analytics tự thu thập page URL vẫn có thể truyền mã qua API riêng.
- Redirect/JS có thể phát sinh request trước khi app thực sự loại bỏ code.

Vì vậy **xử lý callback sớm, giới hạn third-party assets, làm sạch URL, bảo vệ token và logging** vẫn cần thiết.

### 14.3. Đừng nhầm auth code và access token

Authorization code là **một mã dùng để trao đổi trong luồng xác thực**, được thiết kế có giới hạn; access token có mục đích khác và không nên được đặt tùy tiện vào URL. Dùng Authorization Code Flow với PKCE khi thích hợp giúp tránh những thiết kế truyền access token trực tiếp qua URL phía trình duyệt.

Referrer policy là **một lớp giảm lộ URL**, không thay `state`, PKCE, xác minh redirect URI, token handling hoặc kiểm tra phiên.

### 14.4. Ví dụ phản ứng sai

```html
<!-- Sai về thiết kế nếu callback query chứa mã nhạy cảm
     rồi tác giả truyền nguyên query sang website ngoài. -->
<a
  href="https://help.example.test/faq?code=DEMO-AUTH-CODE"
  rel="noreferrer">
  Trợ giúp đăng nhập
</a>
```

`rel="noreferrer"` chỉ chặn referrer, **không giấu `code` trong URL đích**. Hãy dùng:

```html
<a
  href="https://help.example.test/faq"
  rel="noreferrer">
  Trợ giúp đăng nhập
</a>
```

Trong sản phẩm thật, nội dung trợ giúp và thông báo lỗi không nên yêu cầu người dùng chia sẻ raw auth code để nhận hỗ trợ.

## 15. SPA, URL sạch và `history.replaceState()`: có ích nhưng không phải phép đảo ngược thời gian

Trong ứng dụng một trang (*single-page application*), code có thể đọc query rồi đổi URL hiển thị mà không điều hướng tải lại:

```js
const url = new URL(window.location.href);
const source = url.searchParams.get("source");

// Ví dụ chỉ làm sạch tham số chiến dịch không nhạy cảm;
// không dùng để "bảo vệ" raw token sau khi đã lộ.
if (source) {
  url.searchParams.delete("source");
  history.replaceState(history.state, "", url);
}
```

Ví dụ xóa tham số `source` dạng tracking thông thường khỏi URL hiện tại trong lịch sử của entry hiện hành, khi thao tác được phép. Điều này hữu ích để giảm việc người dùng vô tình **sao chép lại tham số**.

### 15.1. `replaceState()` không xóa request đã xảy ra

Nếu user điều hướng tới:

```text
https://portal.example.test/reset?token=DEMO-ONLY
```

browser đã phát request tới server với URL đó **trước khi JavaScript của trang được tải và chạy**. Sau đó gọi `history.replaceState()` không thể xóa:

- Request đã đến server/proxy.
- Log đã được ghi trước thao tác.
- Dữ liệu đã được analytics/script gửi đi.
- Những bản sao URL đã xuất hiện ở kênh khác.

Với token nhạy cảm, ưu tiên **thiết kế xử lý phía server**, không dựa vào “JS chạy thật nhanh để giấu URL”.

### 15.2. Xóa URL muộn sau khi tải tài nguyên vẫn có thể quá trễ

Giả sử trang:

```html
<head>
  <script src="https://analytics.example.test/tracker.js"></script>
</head>
<body>
  <script>
    history.replaceState(null, "", "/tai-khoan");
  </script>
</body>
```

Tài nguyên bên thứ ba được yêu cầu, thậm chí có thể được thực thi, **trước** đoạn `replaceState()`. Nếu policy cho phép hoặc script tự đọc URL, dữ liệu có thể đã bị tiết lộ.

Đừng xem việc thanh địa chỉ trông sạch sau tải là chứng cứ “không có rò rỉ”.

### 15.3. Điều hướng tới URL sạch bằng server tốt hơn trong nhiều luồng

Trong một luồng xác thực hợp lệ:

1. Server nhận request và kiểm tra token theo đúng quy tắc.
2. Không phát HTML chứa token sang một trang có analytics/script ngoài.
3. Server xử lý/ghi nhận trạng thái cần thiết.
4. Chuyển hướng tới URL không có credential khi phù hợp.
5. Trang đích chỉ hiển thị thông tin/công cụ cần thiết.

Thiết kế cụ thể phải tránh **tác dụng phụ không mong muốn do link preview/scanner** và bảo vệ chống CSRF/hành vi tự động theo yêu cầu tác vụ. Không nên dùng một redirect đơn giản như lời hứa “mọi token đã hoàn toàn biến mất khỏi mọi nơi”.

## 16. Redirect, iframe và referrer qua nhiều bước

Một luồng điều hướng có thể:

```text
https://portal.example.test/start
   ↓ liên kết
https://go.example.test/track
   ↓ 302/303 redirect
https://docs.example.test/article
```

**Không chỉ một request duy nhất tồn tại.** Mỗi chặng có URL đích, chính sách áp dụng và có thể có những response header riêng. Khi request đầu mang dữ liệu trong URL đích của `go.example.test`, chính sách referrer của `portal.example.test` **không thể lấy lại query đã tới `go.example.test`**.

### 16.1. Redirect không phải biện pháp tự động xóa dấu vết

Nếu response chứa:

```http
HTTP/1.1 302 Found
Location: https://docs.example.test/article?email=an%40example.test
```

thì request tiếp theo vẫn yêu cầu **URL đích có email trong query**. Cho dù referrer bị hạn chế, bên nhận URL vẫn thấy query. Vì vậy hãy **không đính kèm dữ liệu cá nhân vào `Location`** khi không thật sự cần và không có cơ sở bảo vệ.

### 16.2. Chính sách của response trung gian có thể quan trọng

Trong luồng redirect, chính sách referrer hiệu dụng có thể bị tác động bởi những response và bối cảnh điều hướng theo thuật toán browser. Cách kiểm chứng đáng tin:

1. Mở **Network** và bật **Preserve log**.
2. Quan sát từng request/response trong chuỗi.
3. Xem **Request Headers**, **Response Headers** và header `Location`.
4. Ghi xem referrer nào thực sự được gửi ở **mỗi chặng**.
5. Dùng dữ liệu giả, không thử raw token thật trên máy hoặc dịch vụ ngoài.

Đừng đưa ra kết luận tuyệt đối từ mỗi URL cuối cùng đang nằm trên thanh địa chỉ.

### 16.3. Policy của request iframe và tài liệu trong iframe

`<iframe referrerpolicy="no-referrer">` giúp kiểm soát referrer của request điều hướng iframe trong phạm vi thuộc tính. Sau khi tài liệu iframe được tải, những request nó khởi tạo có thể chịu **chính sách và ngữ cảnh của tài liệu đó**, không đơn giản chịu mọi quy tắc của parent.

Khi nhúng tài liệu bên ngoài, kiểm tra ít nhất:

- Origin và độ tin cậy của nội dung nhúng.
- `sandbox`/permissions phù hợp nếu có.
- Những request do iframe tự tạo.
- Chính sách cookie và điều kiện xác thực.
- Dữ liệu cá nhân có bị chèn vào URL `src` không.

**Không đặt `referrerpolicy="no-referrer"` lên iframe rồi kết luận iframe không thể thu thập dữ liệu người dùng.**

## 17. Ví dụ trang HTML hoàn chỉnh: tài liệu khóa học có link ngoài hạn chế referrer

Ví dụ này hướng tới **progressive enhancement**: nội dung, điều hướng và biểu mẫu vẫn có trong HTML, không cần JavaScript để trình bày, và chính sách referrer có thể được cấu hình chủ động.

**Giả định:** Các tên miền `portal.example.test`, `docs.example.test`, `images.example.test` là đích **minh họa**, không phải dịch vụ có thật. Để thử request, cần thay bằng **endpoint thử nghiệm do bạn kiểm soát**. Các route nội bộ `/khoa-hoc`, `/tim-kiem`, `/dang-ky` cũng cần backend trong hệ thống thật.

### 17.1. Response header khuyến nghị theo bối cảnh minh họa

Nếu ứng dụng kiểm soát server, có thể gửi:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Lý do: tài liệu học chủ yếu dùng URL nội bộ không chứa bí mật, vẫn giữ khả năng điều hướng cùng origin và hạn chế path/query sang origin khác. Với trang reset/login nhạy cảm hơn, có thể cấu hình `no-referrer` riêng theo đánh giá.

### 17.2. Tài liệu HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <meta
      name="referrer"
      content="strict-origin-when-cross-origin">
    <title>Khóa HTML cơ bản — Tài liệu học</title>

    <style>
      body {
        max-width: 52rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }
      .note {
        border-inline-start: 4px solid #155e75;
        padding-inline-start: 1rem;
      }
      img {
        max-width: 100%;
        height: auto;
      }
      :where(a, button, input, select):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#main">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main id="main" tabindex="-1">
      <h1>Khóa HTML cơ bản</h1>

      <p>
        Học cách xây dựng tài liệu HTML có ngữ nghĩa,
        biểu mẫu dễ dùng và tài nguyên tải bền vững.
      </p>

      <section aria-labelledby="references-title">
        <h2 id="references-title">Tài liệu tham khảo</h2>

        <p>
          <a href="/khoa-hoc/html">
            Xem giáo trình nội bộ
          </a>.
        </p>

        <p>
          <a
            href="https://docs.example.test/huong-dan"
            referrerpolicy="no-referrer"
            rel="noopener">
            Xem tài liệu ngoài website
          </a>.
        </p>

        <figure>
          <img
            src="https://images.example.test/dom.webp"
            referrerpolicy="no-referrer"
            width="800"
            height="450"
            alt="Sơ đồ html chứa head và body">
          <figcaption>
            Minh họa cấu trúc cây tài liệu HTML.
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm khóa học</h2>
        <form action="/tim-kiem" method="get">
          <label for="topic">Chủ đề</label>
          <select id="topic" name="topic">
            <option value="html">HTML</option>
            <option value="css">CSS</option>
          </select>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>

      <section aria-labelledby="registration-title">
        <h2 id="registration-title">Đăng ký tài liệu</h2>
        <p class="note">
          Email đăng ký được gửi bằng POST, không đưa vào
          query của URL điều hướng.
        </p>
        <form action="/dang-ky" method="post">
          <label for="contact-email">Email liên hệ</label>
          <input
            id="contact-email"
            name="email"
            type="email"
            autocomplete="email"
            required>
          <button type="submit">Đăng ký</button>
        </form>
      </section>

      <footer>
        <p>
          Không chia sẻ URL chứa mã đăng nhập hoặc
          token xác nhận.
        </p>
      </footer>
    </main>
  </body>
</html>
```

### 17.3. Phân tích từng quyết định

| Chi tiết | Vai trò và ranh giới |
| --- | --- |
| `meta name="referrer"` | Đặt baseline ở cấp tài liệu khi parser xử lý metadata; response header phù hợp nên có ở server thật. |
| Link `/khoa-hoc/html` | Điều hướng nội bộ thông thường, không chứa dữ liệu cá nhân. |
| Link `docs.example.test` với `referrerpolicy="no-referrer"` | Không gửi URL nguồn qua referrer của request link theo điều kiện áp dụng. |
| `rel="noopener"` ở link ngoài | Làm rõ ý định hạn chế quan hệ opener trong ngữ cảnh có liên quan, không thay `no-referrer`. |
| Ảnh ngoài với `referrerpolicy="no-referrer"` | Hạn chế referrer của request ảnh; vẫn có `alt` khi không tải. |
| Form tìm kiếm `GET` | Query `topic=html` là dữ liệu không nhạy cảm, có thể bookmark/chia sẻ. |
| Form email `POST` | Email được gửi trong body của POST HTML thông thường, không tự đặt vào query vì dùng GET. |
| Không có JS để render phần chính | Nếu script bị chặn/lỗi, nội dung/link/form vẫn có trong HTML. |

### 17.4. Lưu ý về hình ảnh và tài nguyên tải chậm

Nếu ảnh `dom.webp` không tải, `alt` và `figcaption` vẫn cung cấp bối cảnh. `referrerpolicy` **không làm ảnh tải nhanh hơn**, không kiểm soát ưu tiên mạng và không xử lý lỗi HTTP 404.

Để tối ưu tốc độ, cần các kỹ thuật tải tài nguyên riêng. Referrer policy thuộc **lớp tiết lộ thông tin**, không phải `fetchpriority`/`loading`.

### 17.5. Vì sao ví dụ không đặt query token trong link?

Một link ra ngoài:

```html
<!-- Không làm như sau với credential thực. -->
<a href="https://docs.example.test/?token=DEMO-SECRET">
  Tài liệu
</a>
```

sẽ đưa token cho **URL đích** dù bạn đặt `rel=noreferrer`. Đó là lý do ví dụ chính **không mang thông tin nhạy cảm trong `href`**.

### 17.6. Nếu response header và meta khác nhau?

Trong ứng dụng thật, nếu server đặt một policy và HTML chứa `meta` với policy khác, cần xác định **chính sách hiệu dụng ở thời điểm các request khởi phát**. Đừng coi đây là cách cấu hình bền vững. Ví dụ chính lặp cùng một ý định để minh họa hai cách cấu hình; sản phẩm có thể chọn header làm nguồn cấu hình trung tâm và tránh trùng lặp metadata không cần thiết.

## 18. Kiểm thử `Referer` bằng DevTools với dữ liệu giả

Không cần (và không nên) dùng token thật để học. Chỉ kiểm thử trên **localhost hoặc domain thử nghiệm có quyền kiểm soát**, với URL giả lập không nhạy cảm.

### 18.1. Một kịch bản ba trường hợp

Giả sử trang nguồn bạn quản lý có:

```text
https://portal.example.test/demo?mode=practice&student=DEMO-01#exercise
```

Bạn cấu hình `Referrer-Policy: strict-origin-when-cross-origin` và tạo ba link:

```html
<nav aria-label="Thử nghiệm referrer">
  <a href="https://portal.example.test/receive">
    Đích cùng origin
  </a>
  <a href="https://docs.example.test/receive">
    Đích HTTPS khác origin
  </a>
  <a href="http://docs.example.test/receive">
    Đích HTTP khác origin
  </a>
</nav>
```

Kết quả dự kiến theo mặc định (giả định browser áp đúng chính sách, request thực sự được gửi):

| Đích | `Referer` dự kiến |
| --- | --- |
| HTTPS cùng origin | `https://portal.example.test/demo?mode=practice&student=DEMO-01` |
| HTTPS khác origin | `https://portal.example.test/` |
| HTTP khác origin | Không gửi header `Referer` |

**Không sử dụng `example.test` làm endpoint thật cho thí nghiệm nếu bạn chưa triển khai hoặc cấu hình DNS/host phù hợp.** Bảng chỉ giải thích kết quả theo thuật toán; khi thử cần thay bằng origin thử nghiệm bạn sở hữu.

### 18.2. Các bước trong DevTools

1. Mở trang thử nghiệm được phục vụ bởi server có HTTPS khi cần phân biệt downgrade.
2. Mở **DevTools → Network** và bật **Preserve log** để giữ request qua điều hướng.
3. Chọn link tương ứng và xem request tới đích.
4. Trong **Request Headers**, tìm **`Referer`**; nếu không có, ghi “không gửi” thay vì suy ra giá trị rỗng.
5. Trong response nguồn, kiểm tra **`Referrer-Policy`** có thực sự được server gửi hay không.
6. Trong **Elements**, xác nhận `meta name="referrer"` đã xuất hiện trước tài nguyên sớm khi dùng cách metadata.
7. Thử đổi policy trong **môi trường thử** giữa `no-referrer`, `same-origin`, `strict-origin` và `strict-origin-when-cross-origin`.
8. So sánh **request thực**, không chỉ nhìn URL trên thanh địa chỉ hoặc `document.referrer`.
9. Thử link có `referrerpolicy="no-referrer"` và so sánh với link không có thuộc tính.
10. Ghi cả các trường hợp **redirect** hoặc **trình duyệt chặn mixed content/HTTP**; request không được gửi thì không thể quan sát một `Referer` từ request ấy.

### 18.3. Thử với subresource

Tạo trang HTML thử:

```html
<img
  src="https://images.example.test/test-image.webp"
  referrerpolicy="no-referrer"
  width="200"
  height="100"
  alt="Ảnh thử nghiệm">
```

Trên server ảnh do bạn kiểm soát, xem request có `Referer` không. Hoặc xem trong Network của browser. **Đừng dùng website ngoài không thuộc quyền quản lý để giả làm một endpoint thu thập token.**

Nếu ảnh server yêu cầu referrer để cho hotlink, policy `no-referrer` có thể làm ảnh lỗi tải; cần ghi nhận như một **phụ thuộc ứng dụng cần xử lý**, không nên tắt bảo vệ một cách mù quáng.

### 18.4. `document.referrer` không thay kiểm tra Network

Ở một trang đã mở từ link, bạn có thể thử:

```js
console.log(document.referrer);
```

Giá trị này phản ánh nguồn điều hướng theo chính sách/bối cảnh mà browser cung cấp, **không phải một log đầy đủ của tất cả request ảnh, script hoặc fetch do tài liệu tạo**. Để xác minh `Referer` của một request tài nguyên cụ thể, xem **Request Headers của chính request ấy**.

### 18.5. Không kiểm thử bằng việc đưa token thật lên URL

Nếu muốn xác minh path/query có bị tiết lộ, dùng chuỗi giả:

```text
?student=DEMO-01&mode=practice
```

Không dùng:

- Password thật.
- Mã xác minh email đang có hiệu lực.
- Password-reset token hoặc magic link thật.
- Access token/session ID.
- Thông tin cá nhân của người dùng thực.

Nội dung giả lập là đủ để học cấu trúc header và ranh giới tiết lộ.

## 19. Bảng lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Vì sao sai/nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| “`Referer` viết đúng phải là `Referrer`.” | Tên header request lịch sử là `Referer`. | Phân biệt `Referer`, `Referrer-Policy` và `referrerpolicy`. |
| “Referrer chứa URL đích.” | Referrer mô tả **nguồn**; URL đích nằm ở request target. | Kiểm tra hai trường riêng. |
| “Có HTTPS nên query không bao giờ lộ.” | Server/proxy, history, JS và analytics vẫn có thể biết URL. | Tránh bí mật trong query; kiểm soát log và phiên. |
| “Fragment luôn an toàn để chứa mật khẩu.” | Fragment không đi trong request HTTP nhưng có thể bị JS/lịch sử/chia sẻ thấy. | Không dùng fragment làm kho bí mật. |
| “`%40` che giấu email.” | Percent-encoding có thể giải mã ngược. | Không coi encoding là mã hóa bí mật. |
| “Cùng tên miền chính là same-origin.” | Scheme/host/port phải khớp; subdomain khác có thể khác origin. | So sánh origin thật. |
| “Mặc định luôn gửi toàn bộ URL ra website khác.” | `strict-origin-when-cross-origin` hiện đại thường chỉ gửi origin khi HTTPS → HTTPS khác origin. | Xem policy hiệu dụng và browser cụ thể. |
| “Mặc định không bao giờ gửi query.” | Cùng origin thường gửi path/query theo mặc định. | Đặc biệt kiểm soát route/token nhạy cảm cùng origin. |
| “`strict-origin-when-cross-origin` không gửi gì ra origin khác.” | Nó thường gửi **origin** khi không downgrade. | Nếu không muốn lộ cả origin, dùng `no-referrer`/`same-origin` phù hợp. |
| “`origin` tự chặn HTTPS → HTTP.” | `origin` có thể gửi origin khi downgrade. | Dùng giá trị `strict` nếu muốn chặn downgrade. |
| “`no-referrer-when-downgrade` không gửi gì cross-origin.” | HTTPS → HTTPS khác origin có thể nhận **full path/query**. | Tránh nếu không cần tiết lộ nhiều thông tin. |
| “`unsafe-url` chỉ gửi origin.” | Nó có thể gửi URL nguồn đầy đủ, cả khi downgrade. | Tránh cho trang có dữ liệu nhạy cảm. |
| “Chỉ cần thêm `no-referrer` là token trong URL biến mất.” | Request URL đích, history/log và các kênh khác vẫn có. | Thiết kế URL/token an toàn ngay từ đầu. |
| “`meta` ở cuối `body` sẽ sửa mọi request đã khởi phát.” | Policy không có hiệu lực hồi tố cho request trước lúc xử lý. | Đặt meta sớm; ưu tiên response header khi cần. |
| “`referrerpolicy` trên một link tác động cả trang.” | Nó nhắm tới request của phần tử phù hợp. | Dùng policy tài liệu cho yêu cầu toàn trang. |
| “`rel=noopener` sẽ xóa `Referer`.” | `noopener` quản lý quan hệ cửa sổ, không phải referrer. | Dùng `noreferrer` hoặc `referrerpolicy=no-referrer` nếu cần. |
| “`target=_blank` chắc chắn không gửi referrer.” | Tab mới và referrer là hai khái niệm. | Đặt chính sách referrer chủ động. |
| “`rel=noreferrer` giấu được query trong `href`.” | Server đích nhận chính query của URL đích. | Không đưa dữ liệu nhạy cảm vào URL đích. |
| “`referrerpolicy=no-referrer` trên script làm script không thể đọc URL.” | Script chạy trong trang có thể đọc `location.href`. | Chỉ tích hợp script tin cậy, kiểm soát CSP và dữ liệu trang. |
| “`referrerpolicy` trên iframe là sandbox.” | Không thay giới hạn origin, sandbox, cookies và quyền. | Thiết kế nhúng độc lập. |
| “CORS là cách chặn referrer.” | CORS xử lý quyền đọc response cross-origin trong các điều kiện. | Cấu hình từng cơ chế đúng mục tiêu. |
| “`Referer` có mặt nghĩa request hợp lệ.” | Header có thể vắng mặt/khác nhau, không xác thực user. | Kiểm tra phiên, quyền, CSRF bằng cơ chế phù hợp. |
| “Dùng POST thì mọi dữ liệu tự an toàn.” | POST cần HTTPS/server checks, có thể bị log; `action` vẫn có query. | Kết hợp HTTPS, xác thực, kiểm tra và không log nhạy cảm. |
| “Đặt `type=password` là không thể lộ mật khẩu trong GET URL.” | Type điều khiển hiển thị, không đổi phương thức submit. | Dùng POST qua HTTPS và bảo vệ phía server. |
| “OAuth code là dữ liệu analytics được phép chia sẻ.” | Code/state liên quan bảo mật xác thực. | Xử lý callback an toàn, dùng state/PKCE và làm sạch URL. |
| “Reset token có `no-referrer` nên có thể dùng mãi.” | Token vẫn có thể lộ qua email/history/log/chia sẻ. | Giới hạn hạn dùng, một lần, kiểm tra server. |
| “`replaceState` xóa token khỏi log đã ghi.” | Nó thay URL ở trình duyệt, không đảo ngược request/log đã xảy ra. | Xử lý server và redaction ngay từ đầu. |
| “Redirect sạch URL nghĩa chưa từng có dữ liệu nhạy cảm được truyền.” | Request ban đầu đã chứa query; các chặng giữa có thể đã nhận nó. | Xem toàn chuỗi request/response. |
| “`document.referrer` chính là referrer của mọi request tải ảnh.” | Thuộc tính DOM không phải log Network của tất cả request. | Xem Request Headers từng tài nguyên. |
| “Đã thấy ảnh tải được nên policy chắc chắn đúng.” | Ảnh có thể tải bất chấp referrer khác kỳ vọng. | Kiểm tra `Referer` thực, không suy từ giao diện. |
| “Referrer policy có thể bảo đảm không bị theo dõi.” | Request đích, cookie và dữ liệu do script gửi vẫn tồn tại. | Xem toàn bộ kiến trúc quyền riêng tư. |

### 19.1. Kiểm tra đúng ranh giới trước khi thay chính sách

Với một URL có vẻ nhạy cảm, hãy lần lượt hỏi:

1. Đây là **URL của request hiện tại** hay là **URL nguồn của request tiếp theo**?
2. Dữ liệu nằm ở **path, query, fragment, request body hay cookie**?
3. Request đi **same-origin**, **cross-origin HTTPS** hay **HTTPS → HTTP**?
4. Policy nào đang áp dụng tại đúng thời điểm?
5. Có script ngoài, iframe, redirect, log hoặc analytics nào **đọc URL theo đường khác**?
6. Có thể **loại dữ liệu nhạy cảm khỏi URL** thay vì chỉ giảm referrer không?

Thứ tự suy luận này giúp chọn giải pháp **đúng nguyên nhân**, tránh sửa một header để che một URL đích vốn đã chứa dữ liệu không nên truyền.

## 20. Bài thực hành: phân tích rò rỉ URL trong cổng học tập

### 20.1. Bối cảnh và dữ kiện

Một cổng học tập **giả định** cung cấp khóa WEB_HTML, biểu mẫu tìm kiếm và trang xác nhận tài khoản. Nhóm phát triển muốn kiểm soát thông tin có thể lộ khi người dùng đi từ portal sang hệ thống tài liệu hoặc khi trang tải ảnh từ CDN.

**Nguồn giả định:**

```text
https://school.example.test/learn?student=DEMO-07&topic=html#lesson-3
```

**Các đích giả định:**

| Mã | URL đích | Ghi chú |
| --- | --- | --- |
| A | `https://school.example.test/print` | Cùng origin với nguồn. |
| B | `https://assets.example.test/icon.svg` | Khác origin, HTTPS → HTTPS. |
| C | `https://docs.example.test/guide` | Khác origin, HTTPS → HTTPS. |
| D | `http://docs.example.test/guide` | Khác origin, HTTPS → HTTP. |
| E | `https://school.example.test:8443/preview` | Khác origin vì port khác. |

`DEMO-07` là **dữ liệu mô phỏng**, không phải mã học viên thật. `#lesson-3` là fragment. Không có yêu cầu truy cập mạng thật tới `example.test`; mọi câu là bài tính từ quy tắc chính sách.

### 20.2. Phần A — Dự đoán `Referer`

Giả sử user agent hỗ trợ đúng chính sách được nêu và request thực sự được gửi.

1. Với `strict-origin-when-cross-origin`, viết `Referer` dự kiến cho cả **A, B, C, D và E**.
2. Giá trị `#lesson-3` có xuất hiện trong `Referer` không? Vì sao?
3. Với `no-referrer`, request nào trong A–E còn `Referer`?
4. Với `same-origin`, request nào nhận **URL nguồn đầy đủ**, request nào không nhận gì?
5. Với `strict-origin`, so sánh A và B. A có còn nhận path/query nguồn không?
6. Với `origin-when-cross-origin`, D (HTTPS → HTTP) có thể nhận dữ liệu gì?
7. Với `no-referrer-when-downgrade`, C có thể nhận **path/query** nguồn không?
8. Với `unsafe-url`, D có thể nhận referrer nào? Điều này nguy hiểm gì?
9. Nếu đích là `https://school.example.test:8443/preview`, có được coi cùng origin vì host giống không?
10. Nếu nguồn là `http://school.example.test/page?x=1` còn đích `https://docs.example.test/guide`, dưới `strict-origin-when-cross-origin` có phải downgrade không?

### 20.3. Phần B — Sửa HTML của một trang học

Mã ban đầu:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>WEB_HTML — Học viên</title>
  </head>
  <body>
    <main>
      <h1>Khóa WEB_HTML</h1>

      <a
        href="https://docs.example.test/help?email=an%40example.test"
        target="_blank">
        Trợ giúp ngoài
      </a>

      <img
        src="https://images.example.test/intro.webp"
        alt="Sơ đồ html gồm head và body">

      <form action="/dang-nhap" method="get">
        <label for="email">Email</label>
        <input id="email" name="email" type="email">

        <label for="password">Mật khẩu</label>
        <input id="password" name="password" type="password">

        <button type="submit">Đăng nhập</button>
      </form>
    </main>
  </body>
</html>
```

**Nhiệm vụ:**

11. Chỉ ra **ít nhất ba rủi ro hoặc điểm cần chỉnh** trong trang.
12. Đặt metadata referrer phù hợp gần đầu `head` và giải thích nó có điểm yếu nào so với header từ server.
13. Sửa link ra ngoài để **không gửi email qua URL đích** và có chính sách hạn chế referrer.
14. Thêm `referrerpolicy` phù hợp lên ảnh ngoài origin; giải thích vì sao `alt` vẫn cần.
15. Chuyển form đăng nhập thành một biểu mẫu phù hợp với **POST**, giữ nhãn nhìn thấy và không đưa mật khẩu vào URL.
16. Nếu có backend, bạn muốn server trả `Referrer-Policy` theo kiểu nào trên trang xác nhận tài khoản nhạy cảm?
17. Tại sao không nên thay POST bằng GET rồi thêm `<meta name="referrer" content="no-referrer">` và xem như đã bảo vệ mật khẩu?

### 20.4. Phần C — Hai lỗi không thể sửa bằng `noreferrer`

**Trường hợp C1:**

```html
<a
  href="https://help.example.test/contact?token=DEMO-RESET-CODE"
  rel="noreferrer">
  Nhờ trợ giúp
</a>
```

**Trường hợp C2:**

```html
<script
  src="https://analytics.example.test/tracker.js"
  referrerpolicy="no-referrer"></script>
```

Giả định `tracker.js` có quyền thực thi trên trang và tự đọc `window.location.href`.

18. Trong C1, website hỗ trợ nhận gì? `noreferrer` có ngăn token đến URL đích không?
19. Trong C2, vì sao thuộc tính `referrerpolicy` không đảm bảo script không biết URL hiện tại?
20. Đề xuất **hai biện pháp bổ sung** cho mỗi trường hợp, không chỉ đổi tên policy.

### 20.5. Phần D — Password reset, callback và URL sạch

Giả định người dùng mở:

```text
https://school.example.test/reset?token=DEMO-ONCE-17
```

Trang có `Referrer-Policy: no-referrer`, rồi JavaScript chạy:

```js
history.replaceState(null, "", "/tai-khoan");
```

21. Request ban đầu tới `/reset` có còn chứa token không?
22. `replaceState()` có xóa token khỏi access log đã được server ghi không?
23. Nếu script analytics chạy **trước** `replaceState()` và tự gửi `location.href`, referrer policy có giải quyết không?
24. Nêu ít nhất **bốn yêu cầu** cho một luồng reset/magic-link đáng tin.
25. Trong OAuth callback có `code` và `state`, tại sao không được đưa nguyên URL callback vào link trợ giúp hoặc analytics?
26. Nếu một website chuyển người dùng sang URL sạch bằng redirect, đã đủ bằng chứng rằng mọi kênh lộ token được loại bỏ chưa?

### 20.6. Phần E — Kiểm thử và giải thích quyết định

27. Chỉ ra các tab DevTools để phân biệt **Response Headers** chứa `Referrer-Policy` với **Request Headers** chứa `Referer`.
28. Vì sao cần **Preserve log** khi trang điều hướng nhiều bước?
29. Có thể dùng `document.referrer` thay cho việc xem tất cả request không?
30. Để kiểm tra policy, dùng mã mô phỏng hay token thật? Vì sao?
31. Nếu một ảnh ngoài không tải khi dùng `referrerpolicy="no-referrer"`, bạn sẽ điều tra điều gì?
32. Một hệ thống chỉ xác nhận đăng nhập hợp lệ khi `Referer` có một giá trị cố định; thiết kế này có ổn không?

## 21. Lời giải bài thực hành

### 21.1. Lời giải A — Bảng `strict-origin-when-cross-origin`

Nguồn:

```text
https://school.example.test/learn?student=DEMO-07&topic=html#lesson-3
```

**Câu 1:**

| Đích | `Referer` dự kiến | Lý do |
| --- | --- | --- |
| A — cùng origin HTTPS | `https://school.example.test/learn?student=DEMO-07&topic=html` | Cùng origin: path/query được giữ, fragment bị bỏ. |
| B — assets khác origin HTTPS | `https://school.example.test/` | Khác origin, không downgrade: chỉ origin. |
| C — docs khác origin HTTPS | `https://school.example.test/` | Khác origin, không downgrade: chỉ origin. |
| D — docs HTTP | Không gửi | HTTPS → HTTP downgrade. |
| E — cùng host, port 8443 | `https://school.example.test/` | Port khác nên khác origin, HTTPS → HTTPS. |

**Câu 2:** Fragment `#lesson-3` **không xuất hiện** trong `Referer`. Nó là fragment của URL client, không thuộc phần referrer được gửi theo quy tắc thông thường.

**Câu 3:** `no-referrer` không gửi `Referer` cho **A, B, C, D hoặc E**.

**Câu 4:** `same-origin`: chỉ **A** nhận URL nguồn đầy đủ trừ fragment; **B, C, D, E** không nhận referrer.

**Câu 5:** `strict-origin`: cả **A và B** có thể nhận **`https://school.example.test/`**, không giữ path/query. A không còn nhận `/learn?student=...`.

**Câu 6:** `origin-when-cross-origin` có thể gửi **origin `https://school.example.test/`** tới đích D dù HTTPS → HTTP. Nó không có bảo vệ `strict` cho downgrade.

**Câu 7:** `no-referrer-when-downgrade` có thể gửi URL nguồn đầy đủ (trừ fragment) tới **C** vì đó là HTTPS → HTTPS, không downgrade. Chính sách này vì thế có rủi ro tiết lộ query xuyên origin.

**Câu 8:** `unsafe-url` có thể gửi:

```text
https://school.example.test/learn?student=DEMO-07&topic=html
```

tới D qua HTTP. Path/query nguồn bị tiết lộ, trong đó có mã người học giả định; nếu chứa token thật, hậu quả có thể nghiêm trọng hơn.

**Câu 9:** E **khác origin** dù host giống, vì port 8443 khác port hiệu dụng 443 của nguồn HTTPS.

**Câu 10:** HTTP → HTTPS **không phải downgrade**; dưới `strict-origin-when-cross-origin`, request khác origin có thể gửi `http://school.example.test/`.

### 21.2. Lời giải B — Sửa tài liệu HTML

**Câu 11:** Những lỗi chính:

1. Email cá nhân nằm trực tiếp trong **URL đích** của link ngoài.
2. Chưa định nghĩa chính sách referrer cụ thể ở trang trong ví dụ.
3. Link mở tab mới chưa thể hiện rõ ý định bảo vệ nguồn điều hướng/opener.
4. Ảnh ngoài origin không có chính sách theo phần tử nếu yêu cầu hạn chế referrer nghiêm ngặt.
5. Form đăng nhập dùng `GET`, có nguy cơ đưa email/mật khẩu vào URL.
6. Chưa thấy chính sách HTTPS, server session/validation/logging trong markup (những thứ cần backend cấu hình).

**Câu 12–15:** Một bản sửa hoàn chỉnh:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <meta name="referrer" content="no-referrer">
    <title>WEB_HTML — Học viên</title>
  </head>
  <body>
    <main>
      <h1>Khóa WEB_HTML</h1>

      <p>
        <a
          href="https://docs.example.test/help"
          target="_blank"
          rel="noopener noreferrer">
          Trợ giúp ngoài
        </a>
      </p>

      <figure>
        <img
          src="https://images.example.test/intro.webp"
          referrerpolicy="no-referrer"
          width="800"
          height="450"
          alt="Sơ đồ html gồm head và body">
        <figcaption>
          Cấu trúc HTML cơ bản.
        </figcaption>
      </figure>

      <form action="/dang-nhap" method="post">
        <label for="email">Email</label>
        <input
          id="email"
          name="email"
          type="email"
          autocomplete="username"
          required>

        <label for="password">Mật khẩu</label>
        <input
          id="password"
          name="password"
          type="password"
          autocomplete="current-password"
          required>

        <button type="submit">Đăng nhập</button>
      </form>
    </main>
  </body>
</html>
```

Giải thích:

- `meta name="referrer"` có vị trí sớm trong `head`.
- `href` chỉ chứa URL trang trợ giúp **không có email**.
- `noopener noreferrer` thể hiện ý định hạn chế opener và referrer của link mở tab mới.
- Ảnh có policy riêng và có `alt`; việc hình lỗi tải không làm mất toàn bộ thông tin.
- Form POST tránh đưa dữ liệu form vào query do dùng GET; backend vẫn phải dùng HTTPS, xác minh thông tin và phiên, tránh log raw credential.

**Câu 16:** Với trang xác nhận nhạy cảm, có thể chọn:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

Đó là **ví dụ chính sách cần đánh giá với ứng dụng thực**; không thay cơ chế token, HTTPS, server-side validation hoặc log sanitization.

**Câu 17:** `meta no-referrer` chỉ tác động **`Referer` của request liên quan**, không ngăn URL đích của form GET chứa `email`/`password`, lịch sử, log hoặc chia sẻ URL. POST qua HTTPS và các kiểm soát server là lựa chọn phù hợp hơn.

### 21.3. Lời giải C — Hai lỗi ngoài phạm vi `noreferrer`

**Câu 18:** `help.example.test` nhận request đích chứa `?token=DEMO-RESET-CODE`, vì query nằm trong `href`. `rel="noreferrer"` không che query của đích.

**Câu 19:** `referrerpolicy="no-referrer"` chỉ hạn chế header khi browser tải `tracker.js`. Khi script chạy trong trang và được phép đọc `window.location.href`, nó vẫn có thể biết URL hiện tại. Không coi policy referrer là sandbox cho JavaScript.

**Câu 20:** Một số biện pháp:

- **C1:** Bỏ query token khỏi URL link ngoài; dùng endpoint trợ giúp sạch, và server giới hạn tuổi thọ/hiệu lực token reset, không cho bên ngoài nhận credential.
- **C1:** Nếu cần gửi mã tham chiếu hỗ trợ, dùng **mã không nhạy cảm** được tạo riêng, không phải token có quyền xác thực.
- **C2:** Không chạy script của nhà cung cấp không tin cậy trong tài liệu mang dữ liệu nhạy cảm; chọn tích hợp/cô lập phù hợp và CSP theo chiến lược bảo mật.
- **C2:** Không lưu token nhạy cảm trong URL/DOM; tránh SDK thu thập `location.href` nguyên vẹn, giới hạn dữ liệu analytics bằng chính sách.

### 21.4. Lời giải D — Token và URL sạch

**Câu 21:** Có. Request ban đầu tới `/reset?token=DEMO-ONCE-17` chứa query token ở **URL đích**. `Referrer-Policy: no-referrer` không loại token khỏi request target.

**Câu 22:** Không. `history.replaceState()` không sửa log server/proxy đã tạo.

**Câu 23:** Không. Script có thể gửi URL bằng fetch/beacon/analytics riêng; referrer policy không chặn một ứng dụng chủ động truyền dữ liệu theo cách khác.

**Câu 24:** Ít nhất bốn yêu cầu:

1. Token khó đoán, ngắn hạn và dùng một lần.
2. Server xác minh token, thời hạn và trạng thái trước khi thực hiện tác vụ.
3. Không log raw token; giới hạn quyền truy cập và thời gian lưu dữ liệu.
4. Trang nhạy cảm có policy chặt, tránh bên thứ ba/tài nguyên không cần thiết.
5. Có URL sạch sau khi xử lý hợp lệ, không gửi token qua link khác/analytics.
6. Thiết kế luồng an toàn trước link preview/scanner và không thực hiện tác vụ nguy hiểm chỉ vì GET bị mở tự động.

**Câu 25:** OAuth `code`/`state` là tham số liên quan bảo mật/đối chiếu xác thực; đưa nguyên URL callback cho link ngoài hoặc analytics có thể phát tán chúng. Cần xử lý sớm và chuyển sang URL sạch, đồng thời dùng kiểm tra chuẩn như `state` và PKCE ở phạm vi phù hợp.

**Câu 26:** Chưa. Redirect sạch giảm nguy cơ lộ ở **URL tiếp theo**, nhưng request ban đầu, log, history, script chạy trước đó và những chặng trung gian có thể đã nhận thông tin.

### 21.5. Lời giải E — DevTools và bảo đảm phía server

**Câu 27:** Trong Network, xem **Response Headers** ở response tài liệu để thấy `Referrer-Policy`; xem **Request Headers** trên request link/ảnh/script để thấy `Referer` thực tế.

**Câu 28:** `Preserve log` giúp giữ lại request của các bước trung gian khi trang điều hướng/redirect, tránh chỉ thấy request trang cuối.

**Câu 29:** Không. `document.referrer` không thể thay một bản ghi Network của mọi request tài nguyên; nó chủ yếu cho biết nguồn điều hướng theo bối cảnh.

**Câu 30:** Dùng **mã mô phỏng**. Không có lý do đưa token đang hoạt động hoặc dữ liệu cá nhân thật vào endpoint thử, log hoặc screenshot chỉ để quan sát một header.

**Câu 31:** Kiểm tra server ảnh có hotlink protection/kiểm tra `Referer`, cấu hình auth/CORS theo tác vụ, URL và response status, cùng Network request thật. Nếu dịch vụ bắt buộc referrer, cần đánh giá thay nguồn/kiến trúc thay vì vội bỏ chính sách bảo mật cho toàn bộ trang.

**Câu 32:** Không ổn nếu xem `Referer` là yếu tố duy nhất quyết định cho phép đăng nhập. Header có thể vắng mặt hoặc không đáng tin trong mọi loại client; cần xác thực danh tính, phiên, quyền và CSRF controls phù hợp.

## 22. Phân biệt chính sách referrer với các header và API liên quan

Các tên sau rất giống nhau nhưng **không được hoán đổi**:

| Tên | Ở đâu? | Dùng cho việc gì? |
| --- | --- | --- |
| `Referer` | HTTP **request** header | Thông tin URL nguồn được gửi theo policy. |
| `Referrer-Policy` | HTTP **response** header | Chỉ định chính sách tiết lộ URL nguồn. |
| `referrerpolicy` | Thuộc tính HTML | Chính sách cho request từ phần tử hỗ trợ. |
| `<meta name="referrer">` | Metadata HTML | Đặt chính sách referrer ở phạm vi tài liệu sau khi được xử lý. |
| `rel="noreferrer"` | Thuộc tính `rel` trên link hỗ trợ | Không truyền referrer ở điều hướng liên quan. |
| `document.referrer` | Thuộc tính DOM | Nguồn điều hướng được browser cung cấp trong ngữ cảnh tài liệu. |
| `window.location.href` | Thuộc tính DOM | URL hiện tại của tài liệu, có thể bao gồm query/fragment; **không phải header request**. |
| `Origin` | HTTP request header trong các bối cảnh như CORS/một số phương thức | Origin liên quan tới request, dùng trong những kiểm tra nguồn theo đặc tả khác. |
| `Location` | HTTP response header redirect | URL mà user agent được hướng điều hướng tới, không phải giá trị referrer. |
| `RequestInit.referrerPolicy` | Tùy chọn cho `fetch()` trong JavaScript | Chọn chính sách referrer cho request fetch cụ thể. |

### 22.1. Header `Origin` không phải `Referer`

Trong một số yêu cầu như fetch cross-origin, browser có thể gửi:

```http
Origin: https://portal.example.test
```

Header `Origin` có mục đích theo các cơ chế như CORS; việc đặt `Referrer-Policy: no-referrer` **không đồng nghĩa header `Origin` cũng nhất thiết biến mất**. Cần xem mỗi header theo quy tắc riêng, không dựa vào việc cả hai có thể chứa một hostname.

Một server có thể dùng các tín hiệu `Origin`/`Referer` làm lớp kiểm tra **bổ sung** trong một số biện pháp bảo vệ request, nhưng không nên coi chúng là chứng cứ độc lập đủ để xác thực người dùng.

### 22.2. Thiết lập theo một request `fetch()`

Ví dụ ứng dụng cần gọi endpoint nội bộ nhưng không muốn gửi referrer của tài liệu vào chính request fetch:

```js
async function getPublicHelp() {
  const response = await fetch("/api/public-help", {
    method: "GET",
    referrerPolicy: "no-referrer"
  });

  if (!response.ok) {
    throw new Error("Không tải được thông tin trợ giúp");
  }

  return response.json();
}

getPublicHelp()
  .then((data) => console.log("Thông tin trợ giúp:", data))
  .catch((error) => console.error(error));
```

Ở đây `referrerPolicy` là **tùy chọn fetch** cho request được gọi từ JavaScript, không phải `<meta>` và cũng không làm sạch URL đích `/api/public-help`. Endpoint chỉ minh họa, không giả định đã tồn tại.

**Không cần viết JavaScript chỉ để đặt policy cho link HTML:** `<a referrerpolicy="no-referrer">` hoặc `rel="noreferrer"` là lựa chọn declarative phù hợp hơn cho hành vi điều hướng cơ bản.

### 22.3. Chính sách chặt có thể ảnh hưởng tích hợp cũ

Một server ảnh, anti-hotlink hoặc hệ thống đo nguồn traffic có thể **dựa vào `Referer`**. Khi thay toàn trang sang `no-referrer`, một số dịch vụ bên ngoài có thể không nhận dữ liệu như trước hoặc có hành vi khác:

- Thumbnail CDN có thể trả lỗi nếu nó yêu cầu referrer.
- Dashboard analytics nhận ít dữ liệu nguồn điều hướng hơn.
- Một lớp chống abuse cũ có thể đặt giả định quá mạnh về header.

**Không vì tính tương thích mà trả lại `unsafe-url` một cách mù quáng.** Cần đánh giá xem tích hợp có thể dùng cơ chế khác (link không chứa bí mật, API, token có phạm vi rõ, tiêu chuẩn xác thực phù hợp) hay nên bị thay thế.

### 22.4. Chính sách referrer không chống XSS

Nếu ứng dụng có lỗ hổng XSS và một đoạn script độc hại chạy được trong trang, nó có thể **đọc những giá trị DOM/URL mà script được phép truy cập** và truyền dữ liệu theo đường khác. `Referrer-Policy` không phải cơ chế chặn XSS.

Hãy kết hợp HTML an toàn (không ghép dữ liệu không tin cậy vào `innerHTML`), escaping/sanitization đúng ngữ cảnh, CSP thích hợp và các biện pháp bảo mật ứng dụng. Với dữ liệu bí mật, **đừng để nó nằm trong nơi mà script tùy ý có thể đọc** nếu không cần.

## 23. Checklist bảo vệ dữ liệu URL trước khi phát hành

### 23.1. Kiểm tra URL

```text
[ ] Path/query không chứa mật khẩu hoặc access token lâu dài.
[ ] Query của các link ngoài không chứa dữ liệu cá nhân không cần thiết.
[ ] Mã xác nhận/reset dùng một lần, ngắn hạn, server kiểm tra đầy đủ.
[ ] URL callback OAuth được xử lý và làm sạch theo luồng chuẩn.
[ ] Không xem percent-encoding hoặc fragment là cơ chế mã hóa bí mật.
[ ] Không vô tình ghi full location.href vào analytics/log.
[ ] Những request cần GET dùng dữ liệu có thể bookmark/chia sẻ an toàn.
[ ] Form nhạy cảm dùng POST qua HTTPS và server kiểm tra.
```

### 23.2. Kiểm tra chính sách

```text
[ ] Biết chính sách thực tế trên mỗi nhóm trang quan trọng.
[ ] Có Referrer-Policy response header ở nơi cần bảo vệ từ sớm.
[ ] Nếu dùng meta referrer, đặt trước các tài nguyên phát sinh request.
[ ] Không có policy mâu thuẫn do nhiều lớp tự chèn.
[ ] Với link ngoài nhạy cảm, đã cân nhắc noreferrer/no-referrer.
[ ] Nếu mở tab mới, đã cân nhắc noopener riêng với referrer.
[ ] Ảnh/iframe/script ngoài origin có policy phù hợp và đã thử chức năng.
[ ] Không dùng unsafe-url chỉ để lấy thêm dữ liệu analytics.
[ ] Hiểu same-origin vẫn có thể gửi query nội bộ.
[ ] Hiểu downgrade HTTPS -> HTTP dưới từng chính sách.
```

### 23.3. Kiểm tra bảo mật hệ thống

```text
[ ] Server không dùng Referer làm bằng chứng xác thực duy nhất.
[ ] Phiên, phân quyền, CSRF và cookie được thiết kế riêng.
[ ] Reverse proxy/APM/access log có chính sách lọc token nhạy cảm.
[ ] Trang reset/callback không tải bên thứ ba ngoài nhu cầu thiết yếu.
[ ] Script bên thứ ba được đánh giá quyền đọc DOM và URL.
[ ] Các redirect không đưa credential vào Location URL.
[ ] Đã xét link preview/scanner trong những luồng token qua email.
[ ] URL sạch sau xử lý không bị nhầm là đã xóa mọi log lịch sử.
[ ] HTTPS được dùng cho những request có dữ liệu nhạy cảm.
```

### 23.4. Kiểm thử thực tế

```text
[ ] DevTools Network hiển thị Referrer-Policy trên response đúng.
[ ] Đã xem Referer trong request cùng origin.
[ ] Đã xem Referer trong request khác origin HTTPS.
[ ] Đã thử tình huống HTTPS -> HTTP trong môi trường có kiểm soát.
[ ] Đã kiểm tra rel=noreferrer/referrerpolicy trên link cụ thể.
[ ] Đã kiểm tra request ảnh/script/iframe ngoài origin.
[ ] Đã bật Preserve log để kiểm tra redirect nhiều bước.
[ ] Đã dùng dữ liệu giả thay vì token/PII thật khi thử.
[ ] Đã thử trang khi ảnh/script/CSS lỗi hoặc tải chậm.
[ ] Heading, link, form có nhãn và nội dung cốt lõi vẫn dùng được.
```

## 24. Câu hỏi củng cố nhanh

**Câu 1.** Vì sao header request tên là `Referer`, còn policy tên `Referrer-Policy`?

**Đáp án:** `Referer` là cách viết lịch sử của tên HTTP request header; những API/thuộc tính chính sách dùng cách viết `referrer`. Khi kiểm tra request thật phải tìm đúng `Referer`.

**Câu 2.** Nguồn ở `https://a.example.test/path?code=DEMO#x`, điều hướng HTTPS sang `https://b.example.test` dưới mặc định hiện đại. Đích nhận gì?

**Đáp án:** Thường nhận origin `https://a.example.test/`, không nhận path/query hoặc fragment, nếu chính sách `strict-origin-when-cross-origin` áp dụng.

**Câu 3.** Cùng nguồn trên nhưng đích là `https://a.example.test/other` thì sao?

**Đáp án:** Cùng origin, chính sách mặc định thường gửi URL nguồn **có path/query, không fragment**. Đây là lý do không đặt bí mật vào query.

**Câu 4.** HTTPS → HTTP dưới `strict-origin` có gửi origin không?

**Đáp án:** Không, downgrade bị chặn. Nhưng dưới `origin`, origin có thể vẫn được gửi.

**Câu 5.** `no-referrer-when-downgrade` có giấu query khi HTTPS → HTTPS khác origin không?

**Đáp án:** Không. Nó có thể gửi full URL nguồn, trừ fragment/userinfo.

**Câu 6.** `rel="noopener"` có tương đương `rel="noreferrer"` không?

**Đáp án:** Không. `noopener` liên quan quyền opener; `noreferrer` kiểm soát việc gửi referrer của điều hướng và có quan hệ với noopener theo HTML hiện đại.

**Câu 7.** `target="_blank"` có bảo đảm không gửi `Referer`?

**Đáp án:** Không. Mở tab mới không phải một referrer policy.

**Câu 8.** `referrerpolicy="no-referrer"` trên ảnh có ngăn server ảnh biết URL của chính ảnh được tải không?

**Đáp án:** Không. Server đích vẫn biết URL tài nguyên được yêu cầu. Policy chỉ tác động thông tin URL nguồn.

**Câu 9.** Có nên dùng `document.referrer` để kiểm tra referrer của từng ảnh trên trang?

**Đáp án:** Không. Nó không phải log của toàn bộ request. Xem Request Headers của ảnh trong Network.

**Câu 10.** Vì sao HTTP `Referrer-Policy` header thường đáng tin cậy hơn một `meta` đặt muộn trong body để bảo vệ từ đầu?

**Đáp án:** Header có thể áp từ khi response được xử lý; metadata chỉ có tác dụng khi parser đã xử lý nó, không hồi tố request trước đó.

**Câu 11.** Một link có `rel="noreferrer"` nhưng `href` chứa `email=...`, bên nhận có thấy email không?

**Đáp án:** Có thể thấy, vì email là query của **URL đích**. Noreferrer không loại bỏ dữ liệu tác giả tự gửi sang URL đích.

**Câu 12.** Dùng `method="post"` có tự làm dữ liệu an toàn khi trang chạy HTTP không?

**Đáp án:** Không. POST không mã hóa request; cần HTTPS cùng xác thực, kiểm tra đầu vào và chính sách logging.

**Câu 13.** `type="password"` có ngăn form GET đưa mật khẩu vào query không?

**Đáp án:** Không. Nó chủ yếu điều khiển cách nhập/hiển thị trường, không đổi cách GET biểu diễn form data.

**Câu 14.** `Referrer-Policy: no-referrer` có loại token khỏi request `GET /reset?token=...` ban đầu không?

**Đáp án:** Không. Query token đã nằm trong **request target** đến server. Chính sách chỉ giới hạn referrer của các request liên quan.

**Câu 15.** Vì sao `history.replaceState()` không đủ bảo vệ auth code?

**Đáp án:** Nó thay URL hiện tại trong history entry nhưng không xóa request/log đã xảy ra hoặc dữ liệu đã được script gửi trước khi gọi.

**Câu 16.** Có thể xem fragment `#token=...` là nơi lưu bí mật an toàn không?

**Đáp án:** Không. Fragment không thuộc HTTP request target hoặc referrer, nhưng JavaScript có thể đọc `location.hash` và URL có thể bị chia sẻ/ghi lại phía client.

**Câu 17.** `Referrer-Policy` có khiến script ngoài không thể đọc `location.href` khi đã chạy không?

**Đáp án:** Không. Khi script thực thi trong trang, quyền truy cập URL/DOM được quyết định bởi những cơ chế khác; policy request không phải sandbox.

**Câu 18.** `Origin` và `Referer` có phải cùng một header không?

**Đáp án:** Không. `Origin` được dùng trong những cơ chế riêng như CORS, còn `Referer` cho biết thông tin trang nguồn tùy policy.

**Câu 19.** Có thể xác thực user chỉ bằng `Referer` đúng không?

**Đáp án:** Không. Header có thể bị thiếu/khác, không xác minh danh tính hoặc quyền. Cần xác thực/phiên/phân quyền phía server.

**Câu 20.** Với một trang chứa video nhúng, đặt `iframe referrerpolicy="no-referrer"` có bảo đảm bên nhận không thu thập dữ liệu khác không?

**Đáp án:** Không. Policy điều khiển thông tin referrer của request nhúng theo điều kiện áp dụng, không thay cookie, sandbox, permissions hoặc hành vi tài liệu nhúng.

## 25. Tài liệu tra cứu

- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/): định nghĩa các policy và cách tính referrer khi tạo request.
- [WHATWG HTML Living Standard — The `meta` element](https://html.spec.whatwg.org/multipage/semantics.html#the-meta-element): metadata HTML và các quy tắc áp dụng.
- [WHATWG HTML Living Standard — The `a` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element): liên kết, target và các thuộc tính liên quan.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): request, referrer/referrer policy và các ranh giới network.
- [MDN — Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): tám giá trị policy và cách đặt bằng header.
- [MDN — Referer HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): header URL nguồn của request.
- [MDN — HTML `referrerpolicy` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/referrerpolicy): cách dùng chính sách theo phần tử hỗ trợ.
- [MDN — `rel="noreferrer"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noreferrer): liên kết không gửi referrer.
- [MDN — `rel="noopener"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener): hạn chế quan hệ opener.
- [MDN — Document.referrer](https://developer.mozilla.org/en-US/docs/Web/API/Document/referrer): nguồn điều hướng được DOM phản ánh.
- [MDN — Location](https://developer.mozilla.org/en-US/docs/Web/API/Location): URL của tài liệu, path/query/fragment phía client.
- [MDN — History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState): thay URL của history entry hiện tại.
- [MDN — Request.referrerPolicy](https://developer.mozilla.org/en-US/docs/Web/API/Request/referrerPolicy): referrer policy trên request Fetch API.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): ranh giới scheme/host/port.
- [OWASP — Information exposure through query strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url): rủi ro đưa dữ liệu nhạy cảm vào URL.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): thiết kế token và luồng khôi phục mật khẩu.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ session identifiers và thông tin phiên.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): kiểm tra nguồn request không thay cơ chế chống CSRF đầy đủ.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): bảo vệ OAuth, redirect và các cơ chế xác minh liên quan.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html): PKCE.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và cấu trúc HTML; **không** tự chứng nhận chính sách referrer đang hoạt động.

## Ghi nhớ

**`Referer` là HTTP request header chứa thông tin về URL nguồn; `Referrer-Policy` và `referrerpolicy` quyết định lượng thông tin đó được phép tiết lộ.** Mặc định phổ biến `strict-origin-when-cross-origin` gửi URL nguồn có path/query khi **cùng origin**, gửi **chỉ origin** khi khác origin mà không downgrade, và **không gửi referrer** khi HTTPS → HTTP. Muốn kiểm soát chặt hơn, cần hiểu từng giá trị như `no-referrer`, `same-origin`, `strict-origin`; đừng vô tình chọn `unsafe-url` hoặc `no-referrer-when-downgrade` cho các trang có URL nhạy cảm.

**Referrer policy không xóa dữ liệu khỏi URL đích.** Query/path vẫn có thể xuất hiện trong request tới server, proxy log, lịch sử, link được chia sẻ hoặc analytics; fragment không nằm trong `Referer` nhưng có thể bị JavaScript đọc. `rel="noreferrer"` không che query nằm trong `href`; `referrerpolicy="no-referrer"` trên script không ngăn code đã chạy đọc `location.href`. Với password reset, magic link và OAuth callback, cần thiết kế token/luồng xử lý phía server, giới hạn tuổi thọ và quyền, làm sạch URL, không log bí mật và giảm tài nguyên bên thứ ba.

Hãy **ưu tiên không đưa dữ liệu nhạy cảm vào URL**, đặt policy từ response phù hợp, kiểm tra **Request Headers và Response Headers** bằng DevTools với dữ liệu giả, rồi thử link, subresource, redirect và trạng thái lỗi. Sau cùng, trang vẫn cần HTML có ngữ nghĩa: heading, nội dung chữ, ảnh có văn bản thay thế, liên kết và biểu mẫu có nhãn để người dùng hoàn thành tác vụ ngay cả khi tài nguyên tải chậm hoặc bị chặn.
