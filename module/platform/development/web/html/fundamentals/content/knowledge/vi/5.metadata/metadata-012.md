# Đối chiếu meta http-equiv và chỉ thị robots trong HTML với các trường tương ứng của HTTP

Một tài liệu HTML không chỉ có tiêu đề và nội dung hiển thị. Trình duyệt còn cần biết kiểu dữ liệu, bộ mã ký tự, quy tắc tải tài nguyên và đôi khi cả cách điều hướng sang địa chỉ khác. Trong khi đó, công cụ tìm kiếm cần biết có được lập chỉ mục trang hay theo các liên kết trên trang hay không. Những thông tin này có thể xuất hiện trong **phần `head` của HTML**, trong **các trường header của phản hồi HTTP**, hoặc ở cả hai nơi.

Bài học thuộc chương **Metadata** của **WEB_HTML**. Trọng tâm là phân biệt đúng chức năng và phạm vi của `<meta http-equiv="...">`, `<meta name="robots">` và các header HTTP tương ứng. Điều này giúp xây dựng trang đúng ngữ nghĩa, dễ tiếp cận và hoạt động ổn định ngay cả khi quá trình tải hoặc phân tích tài liệu gặp chậm trễ.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích sự khác biệt giữa **HTTP response header** và **siêu dữ liệu được khai báo trong HTML**.
- Phân biệt cách dùng `http-equiv` cho mã hóa ký tự, chuyển hướng theo thời gian và chính sách bảo mật nội dung (`Content-Security-Policy`).
- Nhận biết trường hợp cần dùng header HTTP thật, đặc biệt với `Content-Type`, `Location`, `Cache-Control`, `Content-Security-Policy` và `X-Robots-Tag`.
- So sánh `<meta name="robots">` với header `X-Robots-Tag`; hiểu `noindex`, `nofollow` và giới hạn của các chỉ thị dành cho bot.
- Đọc phản hồi trong **Network** của công cụ phát triển và đối chiếu với phần `head` trong **Elements** hoặc **View Source**.
- Chọn cách triển khai thích hợp cho một trang HTML, một tệp PDF và một đường dẫn cần chuyển hướng.

## 2. Hai lớp thông tin: HTTP trước, HTML sau

Khi người dùng mở một URL qua HTTP(S), trình duyệt thường làm việc với phản hồi gồm **status**, **header** và **body**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: public, max-age=300
Content-Security-Policy: default-src 'self'; object-src 'none'

<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Chương trình đọc sách</title>
  </head>
  <body>
    <h1>Chương trình đọc sách</h1>
  </body>
</html>
~~~

Đây là **sơ đồ phản hồi HTTP minh họa**, không phải tệp `.html` để lưu nguyên cả phần header. Trong triển khai thực, máy chủ hoặc hạ tầng phân phối trả status và header; phần body mới là tài liệu HTML.

Quá trình xử lý có thể hình dung:

1. Trình duyệt nhận **mã trạng thái** và **các header HTTP**. Chẳng hạn `Content-Type` giúp xác định cách xử lý body, còn chính sách bảo mật gửi qua HTTP có thể áp dụng ngay từ đầu.
2. Nếu phản hồi là HTML, bộ phân tích HTML đọc các byte của body và xây dựng cây DOM. Những phần tử `meta` trong `head` được xử lý khi trình duyệt gặp chúng.
3. Trang được hiển thị theo cấu trúc DOM và các quy tắc trình bày; một số tài nguyên có thể được yêu cầu tải ngay trong quá trình phân tích HTML.
4. Bot tìm kiếm có thể đọc cả header lẫn nội dung HTML nếu nó truy cập được URL và hỗ trợ các chỉ thị tương ứng.

**Hệ quả quan trọng:** một phần tử `meta` xuất hiện **trong body của phản hồi** không tự sửa được status hoặc header đã gửi trước đó. Những khả năng mà HTML cho phép qua `http-equiv` là một **tập giới hạn**, không phải cơ chế thay thế bất kỳ header HTTP nào.

### So sánh nhanh

| Khía cạnh | Header của phản hồi HTTP | Phần tử `meta` trong HTML |
| --- | --- | --- |
| Nằm ở đâu? | Phần header của phản hồi do máy chủ/hạ tầng gửi. | Trong `<head>` của tài liệu HTML. |
| Được biết khi nào? | Trước khi đọc và phân tích body. | Khi bộ phân tích đi tới phần tử `meta`. |
| Phạm vi tài nguyên | Áp dụng tùy header cho HTML, PDF, ảnh, tài nguyên khác. | Chỉ có trong tài liệu HTML nơi khai báo; không cấu hình trực tiếp phản hồi của tệp PDF/ảnh. |
| Có thể đặt mã HTTP 301/404? | Có, bằng status của phản hồi. | Không. |
| Có thể tác động đến trình duyệt? | Có, theo ngữ nghĩa từng trường. | Có, nhưng chỉ với những `http-equiv` được hỗ trợ và trong giới hạn riêng. |
| Có thể chỉ dẫn bot lập chỉ mục? | Có, ví dụ `X-Robots-Tag`. | Có, ví dụ `meta name="robots"` trên trang HTML. |
| Có cần quyền cấu hình máy chủ? | Thường cần quyền cấu hình server/CDN/hosting. | Có thể sửa trực tiếp trong tệp HTML nếu kiểm soát nội dung trang. |

## 3. Hiểu đúng thuộc tính http-equiv

Cấu trúc chung của một phần tử:

~~~html
<meta http-equiv="refresh" content="10; url=/chuong-trinh-moi">
~~~

`http-equiv` xác định một loại chỉ dẫn xử lý tài liệu; `content` cung cấp giá trị cho chỉ dẫn đó. Dù tên có nghĩa gần với “tương đương HTTP”, **không phải mọi tên header đều có thể đặt trong `http-equiv`**. Trình duyệt chỉ xử lý các chỉ dẫn được HTML định nghĩa và nó hỗ trợ. Việc tự đặt tên header vào `http-equiv` không khiến máy chủ gửi header ấy.

### 3.1. Mã hóa ký tự: `charset` và `Content-Type`

Với tài liệu HTML hiện đại, cách khai báo thường dùng là:

~~~html
<head>
  <meta charset="utf-8">
  <title>Trang tiếng Việt</title>
</head>
~~~

Trong phản hồi HTTP, trường có liên quan là:

~~~http
Content-Type: text/html; charset=UTF-8
~~~

Một cú pháp khai báo mã hóa kiểu cũ trong HTML là:

~~~html
<meta http-equiv="content-type" content="text/html; charset=utf-8">
~~~

Với HTML mới, nên dùng **`<meta charset="utf-8">`** vì ngắn gọn và rõ nghĩa. Khai báo mã hóa phải xuất hiện sớm trong tài liệu (theo yêu cầu HTML, trong 1.024 byte đầu) để quá trình xác định mã hóa được thuận lợi. Đồng thời, tệp phải **thực sự được lưu bằng UTF-8**; khai báo không thể tự chuyển đổi byte đã lưu bằng mã hóa khác.

Cần phân biệt hai việc:

- **`Content-Type` trong HTTP** nói loại nội dung của phản hồi là gì (ví dụ `text/html` hoặc `application/pdf`) và có thể cung cấp `charset`.
- **`meta charset` trong HTML** cung cấp khai báo mã hóa từ bên trong tài liệu; nó không biến một phản hồi `text/plain` thành phản hồi `text/html` và không thay thế cấu hình MIME type ở máy chủ.

Nếu hai nơi công bố mã hóa mâu thuẫn, trình duyệt có quy tắc xác định mã hóa theo các tín hiệu khác nhau; kết quả không nên được dự đoán bằng cảm tính. **Thực hành an toàn là thống nhất mã hóa thực tế của tệp, khai báo HTML và header HTTP**.

### 3.2. Chuyển hướng hoặc tải lại: `refresh` so với status và `Location`

Ví dụ chuyển trang sau 10 giây:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta http-equiv="refresh" content="10; url=/chuong-trinh-moi">
    <title>Trang chương trình đã chuyển</title>
  </head>
  <body>
    <main>
      <h1>Chương trình đã chuyển sang trang mới</h1>
      <p>Bạn sẽ được chuyển sau khoảng 10 giây.</p>
      <p><a href="/chuong-trinh-moi">Mở chương trình mới ngay</a></p>
    </main>
  </body>
</html>
~~~

Ở đây, `refresh` yêu cầu trình duyệt điều hướng sau một khoảng thời gian. Trang HTML ban đầu vẫn có thể nhận HTTP status **`200 OK`**. Cơ chế này không công bố rằng URL cũ đã chuyển vĩnh viễn và không tự phát sinh status `301` hay `302`.

Nếu URL cũ đã chuyển vĩnh viễn, cách thích hợp thường là phản hồi HTTP:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /chuong-trinh-moi
~~~

Nếu chỉ chuyển tạm thời và muốn giữ phương thức HTTP khi chuyển tiếp trong ngữ cảnh phù hợp, máy chủ có thể dùng `307 Temporary Redirect` cùng `Location`. Việc chọn `301`, `302`, `303`, `307` hay `308` tùy ý nghĩa chuyển hướng và cách cần xử lý phương thức yêu cầu, chứ không chỉ dựa trên tốc độ chuyển trang.

| Tiêu chí | `meta http-equiv="refresh"` | HTTP `3xx` + `Location` |
| --- | --- | --- |
| Thực hiện ở đâu? | Trình duyệt xử lý chỉ dẫn trong HTML. | Máy khách xử lý status và header phản hồi. |
| Có thể có độ trễ? | Có, ví dụ 10 giây; cũng có thể đặt 0 giây. | Thường chuyển ngay theo giao thức. |
| Thể hiện chuyển hướng vĩnh viễn/tạm thời? | Không thể hiện bằng mã trạng thái HTTP. | Có thể chọn status phù hợp. |
| Có cần máy chủ trả trang HTML? | Có, trình duyệt phải đọc được chỉ dẫn trong trang. | Không cần trang trung gian có `meta`. |
| Rủi ro trải nghiệm | Tự chuyển bất ngờ có thể làm gián đoạn việc đọc và hỗ trợ tiếp cận. | Thường rõ nghĩa hơn cho URL đã chuyển. |

Một số hệ thống còn có header `Refresh`, nhưng không nên coi nó là cơ chế thay thế chuẩn cho status `3xx` và `Location`. Đối với trang cần tự tải lại nội dung, hãy cân nhắc tác động tới người dùng đang đọc, nhập liệu hoặc dùng trình đọc màn hình. Nếu buộc phải dùng chuyển hướng theo thời gian, đặt thời gian hợp lý, giải thích trước và cung cấp **liên kết HTML trực tiếp** để người dùng chủ động đi đến đích.

### 3.3. Chính sách bảo mật nội dung: `Content-Security-Policy`

Máy chủ có thể gửi:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

Trong một số trường hợp, HTML cũng có thể khai báo CSP qua:

~~~html
<head>
  <meta charset="utf-8">
  <meta
    http-equiv="Content-Security-Policy"
    content="default-src 'self'; object-src 'none'"
  >
  <title>Trang có CSP</title>
</head>
~~~

Trong các ví dụ trên, `default-src 'self'` thiết lập chính sách mặc định chỉ cho tải tài nguyên từ cùng nguồn gốc ở những loại tài nguyên dùng chỉ dẫn dự phòng này; `object-src 'none'` ngăn tải nội dung qua một số cơ chế nhúng kiểu `object`. Đây chỉ là ví dụ tối thiểu, không phải chính sách bảo mật đầy đủ cho mọi ứng dụng.

Cần biết các giới hạn quan trọng của CSP dạng `meta`:

1. **Thời điểm áp dụng:** chính sách dạng `meta` có hiệu lực từ khi trình duyệt xử lý phần tử đó; những yêu cầu tài nguyên đã xảy ra trước đó không được áp dụng hồi tố. Vì vậy, nếu sử dụng, đặt phần tử sớm trong `head`.
2. **Một số chỉ dẫn không dùng được:** chẳng hạn `frame-ancestors` và `sandbox` không được cung cấp qua CSP dạng `meta`. Nếu muốn kiểm soát trang có được nhúng trong iframe hay không, hãy cấu hình CSP **qua HTTP header**.
3. **Chế độ chỉ báo không thực thi:** `Content-Security-Policy-Report-Only` cần được gửi dưới dạng header phản hồi; không thể có cùng hành vi chỉ báo bằng `meta http-equiv`. Cơ chế báo cáo vi phạm cũng bị hạn chế trong CSP dạng `meta`.
4. **Nhiều chính sách:** nếu cả header và phần tử `meta` cùng đặt CSP, trình duyệt có thể thực thi đồng thời những chính sách hợp lệ; một chính sách nới lỏng ở nơi này không tự vô hiệu chính sách nghiêm ngặt ở nơi kia.

**Lựa chọn thực tế:** dùng header CSP của server/CDN nếu có quyền cấu hình. CSP qua `meta` có thể là giải pháp giới hạn cho một trang HTML tĩnh, nhưng phải kiểm tra phạm vi bảo vệ thực tế.

### 3.4. Những header không thể thay thế bằng meta http-equiv

Các đoạn sau **không phải cách đáng tin cậy hoặc hợp lệ** để cấu hình những hành vi HTTP mà tên chúng gợi ý:

~~~html
<!-- KHÔNG dùng để cấu hình cache HTTP -->
<meta http-equiv="Cache-Control" content="no-store">

<!-- KHÔNG thay thế header chống nhúng trang -->
<meta http-equiv="X-Frame-Options" content="DENY">

<!-- KHÔNG dùng để thiết lập cookie bằng phản hồi HTTP -->
<meta http-equiv="Set-Cookie" content="token=abc">

<!-- KHÔNG biến response thành chuyển hướng 301 -->
<meta http-equiv="Location" content="/duong-dan-moi">
~~~

Nếu muốn kiểm soát cache, cấu hình header như `Cache-Control: no-store`; nếu muốn bảo vệ việc nhúng trang, dùng CSP `frame-ancestors` qua HTTP; nếu muốn thiết lập cookie, dùng `Set-Cookie` hợp lệ từ máy chủ. Các cơ chế này có điều kiện và chính sách riêng, cần cấu hình ở nơi phát phản hồi. Tương tự, quy tắc CORS cần header HTTP thích hợp; không đặt vào `meta` trong HTML.

## 4. Chỉ thị robots trong HTML và header X-Robots-Tag

**Robots** là nhóm chỉ thị dành cho các trình thu thập dữ liệu và công cụ tìm kiếm có hỗ trợ. Chúng không điều khiển cách trình duyệt thông thường trình bày nội dung, không ngăn người dùng mở URL và không thay thế xác thực truy cập.

### 4.1. robots meta trong HTML

Một trang không muốn được đưa vào chỉ mục tìm kiếm có thể khai báo:

~~~html
<head>
  <meta charset="utf-8">
  <title>Bản nháp lịch sinh hoạt</title>
  <meta name="robots" content="noindex, nofollow">
</head>
~~~

Ý nghĩa phổ biến:

| Chỉ thị | Tác dụng mong muốn | Lưu ý |
| --- | --- | --- |
| `noindex` | Yêu cầu bot hỗ trợ không đưa trang vào chỉ mục tìm kiếm. | Bot phải truy cập được trang và đọc được chỉ thị; không phải cơ chế ẩn trang khỏi mọi người. |
| `nofollow` | Yêu cầu bot hỗ trợ không theo liên kết trên trang. | Việc thực thi và cách diễn giải có thể khác nhau theo công cụ; ở một số hệ thống đây là tín hiệu/gợi ý. |
| `index` | Cho phép lập chỉ mục theo chính sách của bot. | Không bảo đảm trang sẽ được lập chỉ mục; nhiều bot mặc định có thể lập chỉ mục dù không ghi `index`. |
| `follow` | Cho phép xem xét theo các liên kết theo chính sách của bot. | Không buộc bot phải truy cập mọi liên kết. |
| `nosnippet` | Yêu cầu không hiển thị đoạn trích nội dung trong kết quả, với bot hỗ trợ. | Phạm vi hỗ trợ và cách hiển thị cụ thể tùy công cụ tìm kiếm. |

Trong hầu hết tình huống, không cần khai báo `index, follow` chỉ để khẳng định trang công khai. Nếu muốn hạn chế chỉ mục, dùng chỉ thị có chủ đích và kiểm tra bot mục tiêu có hỗ trợ hay không.

Một số bot hỗ trợ tên riêng trong thuộc tính `name`, ví dụ:

~~~html
<meta name="robots" content="noindex">
<meta name="googlebot" content="nofollow">
~~~

Ở đây `robots` hướng đến nhóm bot nhận diện chỉ thị tổng quát; `googlebot` là tên nhắm tới bot cụ thể. Không nên dựa vào tên bot riêng nếu chưa kiểm tra tài liệu của dịch vụ đó; các công cụ tìm kiếm không bắt buộc hỗ trợ cùng một tập chỉ thị.

### 4.2. Header X-Robots-Tag trong phản hồi HTTP

Máy chủ có thể gửi chỉ thị tương tự:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Robots-Tag: noindex, nofollow
~~~

Điểm khác biệt nổi bật là header này có thể gắn với **phản hồi của nhiều loại tài nguyên**, kể cả tài liệu không phải HTML:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex
~~~

Phản hồi thứ hai là tệp PDF minh họa. Không thể chèn `<meta name="robots">` trong phần `head` của PDF như với tài liệu HTML; nếu muốn yêu cầu bot không lập chỉ mục tệp PDF, **`X-Robots-Tag` là lựa chọn phù hợp** trong các máy tìm kiếm có hỗ trợ.

Một số máy tìm kiếm còn hỗ trợ dạng nhắm đến bot bằng cú pháp header riêng, chẳng hạn:

~~~http
X-Robots-Tag: googlebot: noindex
~~~

Chỉ thị này có ý nghĩa với bot hiểu cú pháp `googlebot`, không có nghĩa mọi bot khác cũng xử lý giống nhau.

### 4.3. Bảng đối chiếu robots meta và X-Robots-Tag

| Tiêu chí | HTML `<meta name="robots">` | HTTP `X-Robots-Tag` |
| --- | --- | --- |
| Cách đặt | Trong `head` của HTML. | Trong header phản hồi của URL. |
| Loại tài nguyên | Trang HTML mà bot có thể đọc nội dung. | Trang HTML và tài nguyên khác như PDF/ảnh, nếu bot hỗ trợ. |
| Thời điểm nhận | Khi bot phân tích HTML. | Khi bot nhận phản hồi HTTP. |
| Có yêu cầu quyền sửa HTML? | Có. | Không nhất thiết; cần quyền cấu hình phản hồi HTTP. |
| Có thể nhắm bot riêng? | Có, qua `name` do bot hỗ trợ. | Có, qua cú pháp header do bot hỗ trợ. |
| Có ngăn người lạ tải trang? | Không. | Không. |
| Có bảo đảm công cụ tìm kiếm tuân theo? | Không; tùy bot và việc truy cập. | Không; tùy bot và việc truy cập. |

**Nếu đồng thời có hai nơi khai báo:** bot có thể đọc nhiều chỉ thị và cách giải quyết xung đột phụ thuộc từng công cụ tìm kiếm. Nhiều công cụ áp dụng hạn chế chặt hơn khi gặp `noindex` cùng các chỉ thị cho phép, nhưng không nên giả định một quy tắc ưu tiên chung cho mọi bot. Để dễ vận hành, duy trì các chỉ thị **nhất quán giữa HTML và HTTP** trên cùng URL.

### 4.4. Robots không giống robots.txt, cũng không phải quyền truy cập

Một tệp `robots.txt` có thể thông báo đường dẫn bot được phép hoặc không được phép thu thập theo quy tắc bot hỗ trợ. Ví dụ minh họa:

~~~text
User-agent: *
Disallow: /ban-nhap/
~~~

Lệnh `Disallow` hạn chế việc **crawl**, còn `noindex` yêu cầu không đưa tài nguyên vào **chỉ mục**. Chúng giải quyết hai việc khác nhau. Nếu bot bị chặn truy cập `/ban-nhap/` bằng `robots.txt`, nó có thể **không xem được** thẻ `meta name="robots" content="noindex"` hay header `X-Robots-Tag` trên trang ấy. Vì vậy, đừng dựa vào việc kết hợp chặn crawl và `noindex` mà không kiểm tra cơ chế của công cụ tìm kiếm.

Một URL riêng tư phải được bảo vệ bằng **xác thực và phân quyền ở máy chủ**, hoặc không được xuất bản. `robots.txt`, `noindex` và `nofollow` không phải giải pháp kiểm soát truy cập và không bảo vệ thông tin nhạy cảm.

Ngoài ra, `rel="nofollow"` trên **một liên kết** là một tín hiệu khác với `nofollow` áp dụng ở cấp trang:

~~~html
<a href="https://example.test/tai-lieu" rel="nofollow">
  Tài liệu tham khảo ngoài
</a>
~~~

Cần chọn cơ chế ở đúng phạm vi mong muốn, đồng thời xem tài liệu của từng công cụ tìm kiếm để biết cách các chỉ thị được xử lý.

## 5. Quy tắc chọn nơi khai báo theo tình huống

| Nhu cầu | Nên đặt ở đâu? | Vì sao? |
| --- | --- | --- |
| Khai báo văn bản HTML bằng UTF-8 | Lưu tệp UTF-8; khai báo `meta charset="utf-8"`, đồng bộ với HTTP `Content-Type`. | Tránh nhầm bộ mã; MIME type vẫn do phản hồi HTTP xác định. |
| Đặt mô tả trang trong HTML | `<meta name="description" ...>`. | Là siêu dữ liệu mô tả; không phải HTTP response header thay thế. |
| Tự động điều hướng từ URL cũ đã đổi | HTTP status `3xx` + `Location`. | Thể hiện rõ ý nghĩa chuyển hướng ở cấp giao thức. |
| Có thông báo chuyển trang cần người đọc nhìn thấy | Nội dung HTML và liên kết trực tiếp; `refresh` chỉ khi thật sự cần. | Người dùng vẫn có lựa chọn ngay cả khi tự chuyển hướng không hoạt động. |
| Giới hạn nguồn tải script, ảnh, tài nguyên | Header `Content-Security-Policy`. | Áp dụng từ đầu, phạm vi chỉ thị đầy đủ hơn CSP dạng `meta`. |
| Không cho trang được nhúng bởi nguồn khác | Header CSP có `frame-ancestors`. | Chỉ thị này không áp dụng qua CSP dạng `meta`. |
| Điều khiển cache của phản hồi | HTTP `Cache-Control`. | Chỉ dẫn cache là trách nhiệm của phản hồi HTTP. |
| Yêu cầu không lập chỉ mục một trang HTML đơn lẻ | `meta name="robots" content="noindex"` hoặc header `X-Robots-Tag`. | Cả hai có thể được bot hỗ trợ; chọn theo khả năng quản trị. |
| Yêu cầu không lập chỉ mục PDF hoặc ảnh | Header `X-Robots-Tag: noindex`. | Tài nguyên không có `head` HTML để đặt robots meta. |
| Bảo vệ trang chỉ dành cho thành viên | Kiểm tra đăng nhập và quyền truy cập phía máy chủ. | Robots chỉ đưa tín hiệu cho bot, không bảo vệ dữ liệu. |

## 6. Ví dụ minh họa: cùng một nội dung, ba kiểu phân phối

Giả sử một thư viện cộng đồng có trang giới thiệu sự kiện, một bản nháp chưa muốn được lập chỉ mục và một tệp PDF chương trình.

### Tình huống A — Trang HTML công khai có siêu dữ liệu

Tạo một tệp `index.html` bằng UTF-8:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Lịch đọc sách và cách tham gia tại thư viện cộng đồng."
    >
    <title>Lịch đọc sách - Thư viện cộng đồng</title>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>
    <header>
      <p><strong>Thư viện cộng đồng</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#lich">Lịch sinh hoạt</a></li>
          <li><a href="#tham-gia">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>
    <main id="noi-dung-chinh">
      <h1>Lịch đọc sách</h1>
      <section id="lich">
        <h2>Lịch sinh hoạt</h2>
        <p>Buổi đọc sách diễn ra lúc 9 giờ sáng thứ Bảy.</p>
      </section>
      <section id="tham-gia">
        <h2>Cách tham gia</h2>
        <p>Hãy đến thư viện và đăng ký tại quầy hướng dẫn.</p>
      </section>
    </main>
    <footer>
      <p>Nội dung minh họa phục vụ bài học HTML.</p>
    </footer>
  </body>
</html>
~~~

Trang có tiêu đề `title`, mô tả `description`, ngôn ngữ `lang="vi"`, nội dung ngữ nghĩa và các liên kết nội bộ. Không cần JavaScript hay CSS để đọc thông tin hoặc điều hướng. Vì không có chỉ thị `noindex`, nhiều công cụ tìm kiếm có thể xem xét lập chỉ mục **nếu chúng được phép crawl và thấy trang phù hợp**, nhưng điều đó không bảo đảm trang sẽ xuất hiện trong kết quả tìm kiếm.

Khi máy chủ phân phối tệp này, nên đảm bảo header mô tả đúng định dạng và mã hóa:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
~~~

**Quan trọng:** lưu tệp HTML không tự tạo ra dòng HTTP ở trên; hệ thống phân phối phải gửi phản hồi tương ứng.

### Tình huống B — Bản nháp HTML không muốn được lập chỉ mục

Ở trang bản nháp, có thể thêm trong `head`:

~~~html
<meta name="robots" content="noindex">
~~~

Hoặc cấu hình máy chủ trả về:

~~~http
X-Robots-Tag: noindex
~~~

Chỉ cần một cách được hỗ trợ cho mục tiêu lập chỉ mục, nhưng nếu dùng cả hai cần thống nhất. Bản nháp vẫn **mở được** với bất kỳ ai có URL nếu máy chủ cho phép truy cập. Nếu đó là bản nháp chứa thông tin riêng tư, phải hạn chế truy cập thật sự.

### Tình huống C — Tệp PDF không muốn được lập chỉ mục

Phản hồi cho tài nguyên `/tai-lieu/chuong-trinh.pdf` có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex
~~~

HTML `<meta name="robots">` trong một trang khác không tự áp dụng lên URL của tệp PDF này. Chỉ thị cho PDF cần được gửi trong **phản hồi của chính URL PDF**, và bot phải hỗ trợ header đó.

## 7. Kiểm tra và gỡ lỗi trong trình duyệt

### 7.1. Xem HTTP header và HTML ở hai nơi khác nhau

1. Mở trang qua một máy chủ HTTP(S) trong trình duyệt. Nếu chỉ mở bằng `file://`, bạn không có một phản hồi HTTP mạng để kiểm tra header.
2. Mở **Developer Tools → Network**; tải lại trang và chọn yêu cầu của **Document** tương ứng.
3. Xem **Status Code** và **Response Headers** để kiểm tra `Content-Type`, `Content-Security-Policy`, `X-Robots-Tag` hoặc `Location`.
4. Mở **Elements** hoặc **View Page Source** để xem `head` và các phần tử `meta`.
5. Đối chiếu: header HTTP xuất hiện trong Network, còn `meta` nằm trong mã HTML; đừng nhầm một dòng trong `head` với header thực sự mà máy chủ gửi.

Với yêu cầu chuyển hướng, tab Network có thể ghi lại phản hồi `3xx` và lần tải tiếp theo. Nếu chỉ có `meta refresh`, phản hồi ban đầu có thể vẫn là `200` trước khi trình duyệt chuyển trang.

### 7.2. Kiểm tra robots với bot tìm kiếm

Trình duyệt không thể tự xác nhận rằng bot tìm kiếm sẽ tuân theo `noindex`. Để đánh giá triển khai thật:

- Kiểm tra URL trang hoặc tài nguyên trả đúng `meta robots` hay `X-Robots-Tag`, không chỉ kiểm tra một bản sao tệp local.
- Đảm bảo bot mục tiêu có thể truy cập URL và đọc chỉ thị nếu bạn mong đợi `noindex` được tiếp nhận. Kiểm tra quy tắc `robots.txt`, xác thực và status phản hồi.
- Dùng công cụ kiểm tra URL hoặc báo cáo chỉ mục của công cụ tìm kiếm cụ thể khi có quyền truy cập. Việc xử lý và cập nhật chỉ mục có thể cần thời gian; không thể suy ra kết quả ngay chỉ từ việc sửa HTML.
- Kiểm tra bot có hỗ trợ chỉ thị hay không, đặc biệt với các biến thể như `nosnippet` hoặc chỉ thị nhắm bot riêng.

### 7.3. Bảng chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh hoặc sửa |
| --- | --- | --- |
| Viết `meta http-equiv="Cache-Control"` nhưng trình duyệt vẫn cache. | `meta` không thay thế header cache. | Xem `Cache-Control` trong Network; cấu hình server/CDN. |
| Có `meta http-equiv="Location"` nhưng không thấy status `301`. | HTML không thể đặt status HTTP. | Cấu hình phản hồi `3xx` + `Location` tại máy chủ. |
| Có CSP dạng `meta` nhưng quy tắc `frame-ancestors` không có tác dụng. | Chỉ thị đó không được áp dụng bằng CSP dạng `meta`. | Đặt trong header CSP. |
| Tệp PDF vẫn xuất hiện trong chỉ mục dù đã thêm robots meta ở trang liên kết. | robots meta của trang HTML không trực tiếp áp dụng cho URL PDF. | Đặt `X-Robots-Tag` trên phản hồi PDF. |
| `noindex` không được bot tiếp nhận. | Bot có thể không truy cập được URL, không hỗ trợ chỉ thị hoặc chưa xử lý lại trang. | Kiểm tra phản hồi thực tế, quyền crawl và công cụ kiểm tra URL của bot. |
| Khai báo UTF-8 nhưng tiếng Việt hiển thị sai. | Byte tệp, HTTP `charset` và khai báo HTML không thống nhất. | Lưu tệp UTF-8; đồng bộ `meta charset` với header HTTP. |
| Người dùng đang đọc bị đẩy sang trang khác. | `meta refresh` tự chuyển theo thời gian. | Ưu tiên chuyển hướng HTTP cho URL đổi; nếu cần trang trung gian, giải thích và cung cấp liên kết chủ động. |

## 8. Bài tập thực hành và tự đối chiếu

### Bài tập A — Chọn HTML meta hay HTTP header?

Với từng yêu cầu sau, hãy chọn nơi cần cấu hình và nêu lý do:

1. Một trang HTML tĩnh muốn khai báo bộ mã ký tự UTF-8.
2. URL `/lich-cu` đã chuyển vĩnh viễn sang `/lich-moi`.
3. Một PDF `/tai-lieu/lich.pdf` không được lập chỉ mục.
4. Một trang giới thiệu sự kiện cần gợi ý với bot rằng không nên lập chỉ mục.
5. Trang thành viên không được cho người chưa đăng nhập xem.
6. Máy chủ cần yêu cầu trình duyệt không lưu phản hồi chứa nội dung nhạy cảm vào cache.
7. Ứng dụng muốn ngăn website khác nhúng trang của nó trong iframe bằng CSP.

### Bài tập B — Phát hiện ba sai lầm

Đọc mã sau và chỉ ra ít nhất ba điểm hiểu sai:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-store">
    <meta http-equiv="Location" content="/trang-moi">
    <meta http-equiv="Content-Security-Policy"
          content="frame-ancestors 'none'">
    <meta name="robots" content="noindex">
    <title>Trang thử nghiệm</title>
  </head>
  <body>
    <h1>Trang thử nghiệm</h1>
    <p><a href="/trang-moi">Xem trang mới</a></p>
  </body>
</html>
~~~

Hỏi thêm: đoạn trên đã đủ để ngăn người khác truy cập URL chưa? Trang có tự trở thành phản hồi `301` không? Thuộc tính `robots` có làm mất khả năng đọc nội dung trong trình duyệt thông thường không?

### Bài tập C — Kiểm tra một phản hồi cụ thể

Giả sử trong **Network** bạn thấy:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Robots-Tag: noindex
Content-Security-Policy: default-src 'self'
~~~

Trong `head` của body HTML lại có:

~~~html
<meta charset="utf-8">
<meta name="robots" content="index, follow">
<meta http-equiv="refresh" content="5; url=/trang-moi">
~~~

Hãy trả lời:

1. Phản hồi ban đầu có status gì? `meta refresh` có làm nó thành `302` hay không?
2. Hai chỉ thị robots có nhất quán không? Bạn nên thay đổi điều gì?
3. CSP thuộc nơi nào? Nếu thêm một CSP dạng `meta` nới lỏng, nó có tự bỏ chính sách từ header không?
4. Người dùng có thể bấm một liên kết đến trang mới trước khi hết 5 giây không? Nếu chưa có liên kết, hãy đề xuất sửa phần `body`.

### Gợi ý tự đối chiếu

**Bài A:**

1. Khai báo `<meta charset="utf-8">` trong HTML và đảm bảo server trả `Content-Type: text/html; charset=UTF-8` nếu phân phối qua HTTP.
2. Dùng phản hồi HTTP `301 Moved Permanently` với `Location: /lich-moi`; đây là thay đổi vĩnh viễn.
3. Dùng `X-Robots-Tag: noindex` trên phản hồi của **chính tệp PDF**.
4. Dùng `<meta name="robots" content="noindex">` hoặc `X-Robots-Tag: noindex` trên phản hồi trang, tùy quyền quản trị.
5. Dùng xác thực và phân quyền phía máy chủ; robots không bảo vệ dữ liệu.
6. Dùng header `Cache-Control: no-store` ở phản hồi HTTP; cần xem xét chính sách cache toàn hệ thống.
7. Dùng header `Content-Security-Policy` với `frame-ancestors`; không dựa vào CSP dạng `meta`.

**Bài B:** `http-equiv="Cache-Control"` không cấu hình HTTP cache; `http-equiv="Location"` không đặt status chuyển hướng; CSP `frame-ancestors` không có hiệu lực khi chỉ đặt bằng `meta`. `meta name="robots" content="noindex"` chỉ hướng dẫn bot hỗ trợ, không chặn người dùng. Phản hồi chỉ có status `301` nếu máy chủ thực sự gửi status đó.

**Bài C:** Status là `200 OK`; `refresh` là hành vi điều hướng phía trình duyệt, không đổi status phản hồi. `index` trong HTML mâu thuẫn với `noindex` ở HTTP, nên chọn một mục tiêu nhất quán. CSP trong mẫu đến từ **HTTP header**; một `meta` nới lỏng không tự ghi đè chính sách đó. Nên thêm liên kết có văn bản mô tả rõ ràng tới `/trang-moi` để người dùng có thể đi ngay, kể cả khi không muốn chờ.

## 9. Ghi nhớ trước khi triển khai

- [ ] Tôi đã phân biệt **HTTP status/header** với các phần tử `meta` nằm trong **body HTML**.
- [ ] Tôi không dùng `http-equiv` như một cách đặt tùy ý `Cache-Control`, `Set-Cookie`, `X-Frame-Options`, `Location` hoặc các header CORS.
- [ ] Tôi dùng `meta charset` cho tài liệu HTML và đồng bộ với bộ mã thật và `Content-Type` do máy chủ trả.
- [ ] Tôi chọn status `3xx` + `Location` khi URL chuyển hướng thật, có cân nhắc trải nghiệm nếu dùng `refresh`.
- [ ] Tôi ưu tiên CSP qua HTTP và biết giới hạn của CSP dạng `meta`.
- [ ] Tôi biết `meta name="robots"` chỉ áp dụng ở trang HTML, còn `X-Robots-Tag` có thể áp dụng với PDF/ảnh.
- [ ] Tôi không xem `noindex`, `nofollow` hoặc `robots.txt` là cơ chế xác thực và bảo mật.
- [ ] Tôi đã kiểm tra **Network** để biết header thực tế, rồi đối chiếu với `head` và cách bot mục tiêu xử lý.
- [ ] Nội dung quan trọng và liên kết điều hướng vẫn dùng được nếu tài nguyên bổ sung tải chậm hoặc thất bại.

**Điểm cốt lõi:** `http-equiv` chỉ mô phỏng một số **chỉ dẫn xử lý tài liệu được HTML hỗ trợ**, còn các header HTTP có phạm vi áp dụng và thời điểm xử lý ở cấp phản hồi. `robots` trong HTML và `X-Robots-Tag` của HTTP cùng phục vụ nhu cầu hướng dẫn bot, nhưng khác về loại tài nguyên và cách triển khai. Chọn đúng nơi khai báo giúp trình duyệt, máy chủ và công cụ tìm kiếm nhận được thông tin phù hợp, đồng thời giữ tài liệu rõ nghĩa và dễ sử dụng.
