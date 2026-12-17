# Liên kết email, điện thoại và các giao thức phù hợp

> **Chương:** Liên kết và URL  
> **Trọng tâm:** Dùng phần tử `<a>` và thuộc tính `href` để tạo đường liên hệ bằng email, điện thoại hoặc ứng dụng phù hợp. Hiểu cách URL chỉ định loại hành động, cách mã hóa nội dung, giới hạn hỗ trợ của thiết bị và phương án dự phòng khi ứng dụng xử lý không có sẵn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **liên kết HTML**, **URL**, **scheme** của URL và ứng dụng xử lý liên kết.
2. Tạo liên kết email với `mailto:` và liên kết gọi điện với `tel:` bằng `<a href="...">`.
3. Giải thích cách điền sẵn tiêu đề hoặc nội dung thư, mã hóa ký tự trong URL và viết dấu `&amp;` trong thuộc tính HTML.
4. Biết khi nào có thể dùng `sms:` hoặc `https:`, đồng thời nhận ra giới hạn của các scheme khác.
5. Viết số điện thoại ở dạng có thể hiểu được bằng mắt và đặt URI `tel:` nhất quán theo định dạng quốc tế khi thích hợp.
6. Thiết kế nội dung liên hệ dễ hiểu với bàn phím và công nghệ hỗ trợ, đồng thời vẫn hữu dụng khi ứng dụng email, gọi điện, JavaScript hoặc CSS không hoạt động.
7. Kiểm tra và sửa những lỗi thường gặp về liên kết email, số điện thoại, mã hóa URI và lựa chọn scheme.

## 1. Phần tử liên kết HTML đưa người dùng đến đâu?

Phần tử `<a>` có thuộc tính `href` tạo **siêu liên kết** (*hyperlink*). Giá trị `href` là một địa chỉ hoặc tham chiếu chỉ đích mà trình duyệt sẽ xử lý khi người dùng kích hoạt liên kết.

~~~html
<a href="/tai-lieu/html">Đọc tài liệu HTML</a>
<a href="https://example.org/lien-he">Xem trang liên hệ</a>
<a href="mailto:hotro@example.com">Gửi email hỗ trợ</a>
<a href="tel:+12025550123">Gọi +1 202-555-0123</a>
~~~

Tuy cùng dùng `<a>`, các liên kết trên có thể dẫn tới những hành vi khác nhau:

| Giá trị `href` | Loại đích | Hành vi thường gặp |
| --- | --- | --- |
| `/tai-lieu/html` | Đường dẫn tương đối theo gốc website | Trình duyệt mở một trang hoặc tài nguyên trong website hiện tại. |
| `https://example.org/lien-he` | URL tuyệt đối dùng `https:` | Trình duyệt truy cập tài nguyên qua HTTPS. |
| `mailto:hotro@example.com` | URI email dùng `mailto:` | Hệ thống có thể mở ứng dụng soạn thư hoặc trình xử lý email đã đăng ký. |
| `tel:+12025550123` | URI số điện thoại dùng `tel:` | Hệ thống có thể mở ứng dụng gọi điện hoặc trình quay số. |

**Scheme** là phần đầu của URL/URI, nằm trước dấu hai chấm `:`. Ví dụ `https:`, `mailto:` và `tel:` là các scheme khác nhau. Chúng không nhất thiết là các **giao thức truyền dữ liệu mạng** giống nhau: `https:` gắn với việc truy cập web, còn `mailto:` và `tel:` biểu thị thông tin/hành động để hệ thống xử lý.

Trong bài này, dùng từ “giao thức” theo cách gọi thông dụng khi nói về tiền tố liên kết, nhưng cần hiểu chính xác đó là **URL scheme**. Không phải mọi scheme đều yêu cầu một kết nối mạng tại thời điểm kích hoạt; cũng không phải mọi thiết bị đều có ứng dụng xử lý từng scheme.

### 1.1. Khi nào `<a>` là liên kết thực?

~~~html
<!-- Liên kết có đích, có thể điều hướng. -->
<a href="/lien-he">Trang liên hệ</a>

<!-- Chỉ có tên phần tử a, chưa phải liên kết điều hướng. -->
<a>Trang liên hệ</a>
~~~

Trong ví dụ thứ hai, `<a>` không có `href` nên không có hành vi liên kết điều hướng như ví dụ đầu. Việc dùng CSS để tô xanh và gạch dưới văn bản không tự tạo ra khả năng kích hoạt liên kết bằng bàn phím.

Nếu mục đích **đi đến tài nguyên hoặc mở trình xử lý liên kết**, chọn `<a href="...">`. Nếu mục đích là **thực hiện hành động trong giao diện hiện tại** (ví dụ mở một hộp thoại nội bộ), thường chọn `<button>` cùng hành vi tương ứng.

## 2. Liên kết email với `mailto:`

Scheme `mailto:` dùng để thể hiện địa chỉ email và một số thông tin có thể được điền sẵn khi mở ứng dụng soạn thư.

### 2.1. Cú pháp đơn giản nhất

~~~html
<p>
  Email hỗ trợ:
  <a href="mailto:hotro@example.com">hotro@example.com</a>
</p>
~~~

Khi người dùng kích hoạt liên kết, trình duyệt thường chuyển yêu cầu đến ứng dụng email được cấu hình trên hệ thống, hoặc một trình xử lý email dựa trên web nếu đã được đăng ký.

**Liên kết `mailto:` không tự gửi email.** Nó chỉ yêu cầu mở trải nghiệm soạn thư; người dùng vẫn phải kiểm tra, xác nhận và gửi thư bằng ứng dụng tương ứng.

Tên miền `example.com` là tên miền dành cho ví dụ tài liệu. Địa chỉ `hotro@example.com` trong bài này chỉ minh họa cú pháp, không phải một hộp thư hỗ trợ đang hoạt động.

### 2.2. Điền sẵn tiêu đề và nội dung

Bạn có thể đưa các trường như `subject` và `body` vào phần truy vấn của URI:

~~~html
<a href="mailto:hotro@example.com?subject=Tu%20van%20HTML&amp;body=Xin%20chao">
  Soạn email hỏi về khóa HTML
</a>
~~~

Khi tài khoản email và trình xử lý được thiết lập phù hợp, ứng dụng có thể mở một thư nháp gửi đến `hotro@example.com` với:

- **Tiêu đề:** `Tu van HTML`.
- **Nội dung khởi tạo:** `Xin chao`.

Trong mã nguồn:

1. Ký tự `?` bắt đầu phần truy vấn của URI.
2. `subject=...` chỉ giá trị tiêu đề.
3. `&amp;` trong HTML biểu diễn dấu `&`, dùng để ngăn cách các tham số.
4. `%20` biểu thị khoảng trắng trong URL theo cơ chế percent-encoding.

**Điểm rất quan trọng:** `&amp;` là cách viết dấu `&` **trong mã HTML**; sau khi trình duyệt phân tích thuộc tính, giá trị thực của `href` chứa ký tự `&`. Không nên nhầm việc mã hóa ký tự HTML với việc percent-encode các ký tự bên trong URI.

### 2.3. Vì sao cần mã hóa ký tự?

Khi đặt dấu cách, dấu tiếng Việt và các ký tự đặc biệt vào query của `mailto:`, cần mã hóa phù hợp để chúng không bị hiểu thành dấu phân cách hoặc thành ký tự không hợp lệ của URI.

Ví dụ một tiêu đề “Tư vấn HTML” chứa khoảng trắng và ký tự tiếng Việt. Khi được mã hóa UTF-8 theo percent-encoding, nó có thể xuất hiện dưới dạng:

~~~text
T%C6%B0%20v%E1%BA%A5n%20HTML
~~~

Với nội dung được tạo động trong JavaScript, có thể dùng `encodeURIComponent()` cho **từng giá trị**:

~~~js
const email = "hotro@example.com";
const tieuDe = "Tư vấn HTML";
const noiDung = "Xin chào, tôi muốn hỏi về lịch học.";

const href =
  "mailto:" + email +
  "?subject=" + encodeURIComponent(tieuDe) +
  "&body=" + encodeURIComponent(noiDung);

console.log(href);
// Bắt đầu bằng:
// mailto:hotro@example.com?subject=T%C6%B0%20v%E1%BA%A5n%20HTML&body=...
~~~

Sau đó, chỉ khi phù hợp với hành vi trang, có thể gán URI cho `href` của liên kết:

~~~html
<a id="email-khoa-hoc" href="mailto:hotro@example.com">
  Soạn email hỏi về khóa học
</a>
~~~

~~~js
const linkEmail = document.getElementById("email-khoa-hoc");
if (linkEmail) {
  linkEmail.href = href;
}
~~~

Với địa chỉ và nội dung **tĩnh**, viết `href` trực tiếp trong HTML sẽ đơn giản hơn và vẫn dùng được khi JavaScript không tải. Với giá trị động, `encodeURIComponent()` giúp tránh làm hỏng cấu trúc URI.

Không dùng `encodeURIComponent()` cho **toàn bộ URI đã lắp ghép**, vì làm như vậy sẽ mã hóa cả dấu `:`, `?`, `&` cần thiết để phân tách các thành phần. Đồng thời, địa chỉ email được nhập từ dữ liệu không tin cậy cần được kiểm tra trước khi ghép vào URI.

### 2.4. Các tham số khác và giới hạn thực tế

Ngoài `subject` và `body`, cú pháp `mailto:` có thể biểu diễn một số trường thông tin email như `cc` trong những trường hợp phù hợp:

~~~html
<a href="mailto:hotro@example.com?cc:khong-hop-le">
  Ví dụ sai cú pháp truy vấn
</a>
~~~

Dòng trên **không phải** mẫu nên sử dụng: sau `?`, tham số phải có dạng tên–giá trị; ví dụ đúng là:

~~~html
<a href="mailto:hotro@example.com?cc=giaovien@example.com&amp;subject=Lich%20hoc">
  Soạn email gửi hỗ trợ và đồng gửi giáo viên
</a>
~~~

Tuy nhiên, mức hỗ trợ các trường điền sẵn khác nhau theo ứng dụng. Không nên coi nội dung trong `mailto:` là đã được người dùng chấp nhận hoặc đã gửi thành công. Đặc biệt, **không dùng `mailto:` để tự động chuyển dữ liệu nhạy cảm** vào nội dung thư nháp; các ứng dụng, tiện ích và màn hình xác nhận có thể hiển thị nội dung này.

Một URI `mailto:` có nhiều người nhận cũng cần đúng định dạng địa chỉ và quy tắc mã hóa; đối với nội dung công khai, một địa chỉ hỗ trợ rõ ràng thường dễ kiểm tra hơn.

### 2.5. Khi người dùng không có ứng dụng email mặc định

Trên một số máy tính, thiết bị hoặc cấu hình trình duyệt, không có ứng dụng nào đăng ký xử lý `mailto:`. Khi đó liên kết có thể không mở được trình soạn thư, có thể hiện thông báo chọn ứng dụng hoặc dẫn đến một trải nghiệm khác.

Vì vậy, nên **hiển thị địa chỉ email thành văn bản có thể đọc/sao chép**, đồng thời cung cấp cách liên hệ qua website nếu có:

~~~html
<p>
  Gửi thư đến
  <a href="mailto:hotro@example.com">hotro@example.com</a>.
</p>
<p>
  Nếu thiết bị không mở được ứng dụng email,
  bạn có thể <a href="/lien-he">sử dụng biểu mẫu liên hệ</a>.
</p>
~~~

Đường dẫn `/lien-he` là ví dụ: website thực tế phải có trang hoặc tuyến xử lý tương ứng. Biểu mẫu trên web cần có máy chủ xử lý dữ liệu; chỉ tạo một thẻ `<form>` không tự gửi email cho người quản trị.

## 3. Liên kết điện thoại với `tel:`

Scheme `tel:` biểu diễn một số điện thoại. Đây là cách dùng phổ biến khi người dùng có thể gọi tới một số liên hệ:

~~~html
<p>
  Điện thoại:
  <a href="tel:+12025550123">+1 202-555-0123</a>
</p>
~~~

Số `+1 202-555-0123` thuộc dải số minh họa được dành riêng trong Kế hoạch đánh số Bắc Mỹ. Nó **chỉ dùng làm ví dụ**; khi xây dựng website thực tế, thay bằng số điện thoại đã xác minh của tổ chức.

**`tel:` không tự thực hiện cuộc gọi.** Nó cung cấp số và yêu cầu ứng dụng/thiết bị xử lý liên kết. Một số điện thoại di động có thể mở màn hình quay số và yêu cầu xác nhận; máy tính có thể yêu cầu chọn ứng dụng gọi; có thiết bị không xử lý được scheme này.

### 3.1. Nên dùng định dạng số nào trong URI?

Khi biết số liên hệ quốc tế, nên dùng dạng số toàn cầu có mã quốc gia:

~~~text
tel:+12025550123
~~~

Trong ví dụ:

- `tel:` là scheme.
- `+1` là mã quốc gia.
- Phần còn lại là số điện thoại theo kế hoạch đánh số tương ứng.

Định dạng số điện thoại quốc tế thường dựa trên cách biểu diễn **E.164**, gồm dấu `+` rồi các chữ số của mã quốc gia và số thuê bao. URI `tel:` theo RFC 3966 có các quy tắc riêng và cũng hỗ trợ một số tham số khác; không phải tất cả chuỗi có vẻ là số đều là địa chỉ liên hệ hợp lệ.

**Hiển thị và `href` có thể khác nhau về khoảng trắng** để người dùng dễ đọc, miễn là cùng chỉ một số:

~~~html
<a href="tel:+12025550123">Gọi +1 202-555-0123</a>
~~~

Các dấu cách và dấu gạch ở văn bản hiển thị giúp đọc số; `href` chứa phiên bản dễ xử lý. Không đưa chữ mô tả như “Gọi” hoặc “SĐT” vào URI, vì đó không phải một phần của số.

### 3.2. Số điện thoại địa phương và mã quốc gia

Đối với số điện thoại Việt Nam, mã quốc gia là `+84`. Khi chuyển một số di động từ dạng nội địa sang dạng quốc tế, thông thường bỏ số `0` đầu theo kế hoạch đánh số tương ứng rồi thêm `+84`. Tuy nhiên, cần kiểm tra **số thực tế và loại số** trước khi chuyển, nhất là số đặc biệt, số ngắn hoặc tổng đài doanh nghiệp.

Không tự động biến mọi chuỗi bắt đầu bằng `0` thành số `+84` hợp lệ. Nếu số cần ngữ cảnh nội hạt, RFC 3966 còn có cơ chế `phone-context`; với website công khai cho người dùng ở nhiều khu vực, dùng số toàn cầu đúng chuẩn khi có thể thường rõ ràng hơn.

### 3.3. Máy nhánh, số tổng đài và thông số mở rộng

URI `tel:` cho phép biểu diễn máy nhánh bằng tham số như `;ext=`:

~~~html
<a href="tel:+12025550123;ext=42">
  Gọi +1 202-555-0123, máy nhánh 42
</a>
~~~

Tuy nhiên, **khả năng hỗ trợ tham số máy nhánh khác nhau giữa ứng dụng**. Hãy hiển thị máy nhánh bằng văn bản để người dùng có thể tự nhập nếu ứng dụng gọi điện bỏ qua tham số:

~~~html
<p>
  Tổng đài:
  <a href="tel:+12025550123">+1 202-555-0123</a>,
  máy nhánh 42.
</p>
~~~

Mẫu thứ hai thường dễ sử dụng hơn khi bạn không biết người dùng có thiết bị hoặc trình gọi điện nào.

### 3.4. Không dùng liên kết gọi điện để che giấu hành động

Tên liên kết cần thể hiện đúng mục đích:

~~~html
<!-- Tên rõ: người dùng biết sẽ mở trình gọi tới số nào. -->
<a href="tel:+12025550123">Gọi hỗ trợ: +1 202-555-0123</a>

<!-- Tên mơ hồ; không nên dùng khi đứng độc lập. -->
<a href="tel:+12025550123">Nhấn vào đây</a>
~~~

Không đặt một số hiển thị khác số trong `href`. Điều đó gây nhầm lẫn, có thể làm người dùng gọi sai nơi và làm giảm niềm tin đối với trang.

## 4. `sms:` và những scheme khác

Ngoài email và gọi điện, một số thiết bị còn hỗ trợ liên kết mở ứng dụng nhắn tin. Chúng hữu ích trong đúng ngữ cảnh, nhưng cần hiểu giới hạn.

### 4.1. Liên kết tin nhắn SMS với `sms:`

Ví dụ:

~~~html
<a href="sms:+12025550123">
  Soạn tin nhắn tới +1 202-555-0123
</a>
~~~

Trong những ứng dụng hỗ trợ cú pháp tương ứng, có thể điền sẵn nội dung tin:

~~~html
<a href="sms:+12025550123?body=Xin%20chao">
  Soạn SMS hỏi thông tin
</a>
~~~

`sms:` được đặc tả cho URI SMS, nhưng **hành vi và mức hỗ trợ khác nhau giữa hệ điều hành, trình duyệt và ứng dụng nhắn tin**. Trên máy tính để bàn không có trình nhắn tin được liên kết, người dùng có thể không mở được ứng dụng nào.

Giống `mailto:`, một liên kết `sms:` **không có nghĩa tin nhắn đã gửi**. Người dùng thường phải xem, xác nhận và thực hiện bước gửi trong ứng dụng. SMS có thể phát sinh chi phí tùy nhà mạng và gói cước; với website liên hệ, nên hiển thị rõ kênh giao tiếp mà liên kết sẽ mở.

### 4.2. `https:` dùng để liên hệ qua trang web

Một URL `https:` phù hợp khi người dùng cần:

- Mở **biểu mẫu liên hệ** trên website.
- Đọc hướng dẫn hỗ trợ hoặc thông tin về các kênh chăm sóc khách hàng.
- Đến một dịch vụ web mà người dùng có thể truy cập bằng trình duyệt.

~~~html
<p>
  <a href="https://example.org/lien-he">
    Mở trang liên hệ trên website
  </a>
</p>
~~~

Nếu trang liên hệ thuộc cùng website, có thể dùng đường dẫn tương đối theo gốc:

~~~html
<a href="/lien-he">Mở biểu mẫu liên hệ</a>
~~~

Đường dẫn không có scheme như `/lien-he` sẽ được trình duyệt phân giải dựa trên URL cơ sở của tài liệu. Khi trang có thể được phục vụ ở nhiều môi trường, đường dẫn tương đối phù hợp giúp giảm việc gắn chặt vào một tên miền cố định.

**Ưu tiên HTTPS** đối với trang liên hệ nhận dữ liệu người dùng. HTTPS giúp bảo vệ quá trình trao đổi dữ liệu trên đường truyền, nhưng website vẫn cần xác thực đầu vào, quản lý dữ liệu và bảo mật phía máy chủ.

### 4.3. Các scheme khác: dùng theo nhu cầu, không đoán khả năng hỗ trợ

| Scheme | Mục đích chung | Ghi chú thực hành |
| --- | --- | --- |
| `https:` | Truy cập tài nguyên web | Phù hợp làm đích web công khai, nhất là trang xử lý dữ liệu. |
| `http:` | Truy cập web không có TLS | Có thể gặp ở hệ thống cũ; tránh cho trang thu thập dữ liệu nhạy cảm. |
| `mailto:` | Mở trình soạn email | Phụ thuộc trình xử lý email của người dùng. |
| `tel:` | Mở trình gọi tới số điện thoại | Không bảo đảm cuộc gọi tự thực hiện. |
| `sms:` | Mở trình soạn SMS | Hỗ trợ tùy thiết bị/ứng dụng. |
| `geo:` | Biểu diễn tọa độ địa lý | Chỉ cân nhắc khi thiết bị có ứng dụng phù hợp; trang bản đồ HTTPS có thể là phương án dễ truy cập hơn. |
| `ftp:` | Truy cập tài nguyên FTP theo quy ước cũ | Nhiều trình duyệt hiện đại không còn hỗ trợ trực tiếp; không phải lựa chọn cho trang liên hệ phổ thông. |
| `javascript:` | Thực thi mã JavaScript khi kích hoạt liên kết trong một số ngữ cảnh | Không dùng để xây dựng liên kết điều hướng hoặc thay `<button>`; gây rủi ro và giảm khả năng tiếp cận. |

Các scheme dành riêng cho ứng dụng của bên thứ ba có thể thay đổi hoặc bị hệ điều hành từ chối. Chỉ dùng nếu có tài liệu từ nhà cung cấp, đã kiểm thử trên thiết bị mục tiêu và có đường dự phòng.

## 5. Đọc và viết URL chính xác

### 5.1. Phân biệt các thành phần

Ví dụ URL web:

~~~text
https://example.org/lien-he?kenh=email#bieu-mau
~~~

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Scheme | `https` | Cách xử lý URL. |
| Host | `example.org` | Máy chủ/miền đích. |
| Path | `/lien-he` | Đường dẫn tài nguyên trên server. |
| Query | `?kenh=email` | Dữ liệu bổ sung cho tài nguyên. |
| Fragment | `#bieu-mau` | Vị trí hoặc phần nội dung trong tài liệu đích. |

Với `mailto:` và `tel:`, phần sau dấu hai chấm có cú pháp riêng theo từng scheme; không nên giả định nó luôn có host và path như URL HTTPS.

Ví dụ:

~~~text
mailto:hotro@example.com?subject=Tu%20van
tel:+12025550123
sms:+12025550123?body=Xin%20chao
~~~

### 5.2. Dấu `&` trong HTML và percent-encoding

Đây là hai loại mã hóa phục vụ hai tầng cú pháp:

| Ký hiệu | Nằm ở tầng nào | Chức năng |
| --- | --- | --- |
| `&amp;` | Mã nguồn HTML | Viết ký tự `&` bên trong giá trị thuộc tính. |
| `%20` | URI | Biểu diễn khoảng trắng. |
| `%26` | URI | Biểu diễn ký tự `&` như **dữ liệu**, không phải dấu ngăn cách tham số. |
| `%23` | URI | Biểu diễn ký tự `#` như dữ liệu. |
| `%0D%0A` | URI | Biểu diễn cặp xuống dòng CRLF trong dữ liệu URI, khi ngữ cảnh cho phép. |

Ví dụ giả sử nội dung gửi thư có câu “HTML & CSS”. Dấu `&` trong **nội dung thư** cần mã hóa thành `%26`, trong khi dấu `&` **ngăn cách hai tham số** của URI phải được viết là `&amp;` trong mã HTML:

~~~html
<a href="mailto:hotro@example.com?subject=HTML%20%26%20CSS&amp;body=Xin%20chao">
  Soạn thư về HTML &amp; CSS
</a>
~~~

Văn bản hiển thị của liên kết chứa dấu `&` bình thường; HTML entity `&amp;` giúp biểu diễn ký tự đó trong mã nguồn.

### 5.3. Không gắn dữ liệu nhạy cảm vào liên kết

URL có thể xuất hiện trong lịch sử, nhật ký, trình xử lý ứng dụng hoặc được sao chép. Không đưa mật khẩu, mã truy cập, số định danh bí mật hoặc nội dung riêng tư nhạy cảm vào `href` dưới dạng query hay nội dung thư điền sẵn.

Đối với biểu mẫu liên hệ thu thập dữ liệu cá nhân, nên dùng ứng dụng web HTTPS với cơ chế gửi và xử lý phù hợp. Một liên kết `mailto:` không thay thế cho quy trình lưu hồ sơ hoặc xác nhận gửi của hệ thống.

## 6. Khả năng tiếp cận: người dùng cần biết liên kết làm gì

Một liên kết tốt giúp người đọc hiểu **đích hoặc hành động dự kiến** chỉ từ tên liên kết và ngữ cảnh gần nó.

### 6.1. Tên liên kết cụ thể

~~~html
<!-- Tốt: nêu hành động và đích. -->
<a href="mailto:hotro@example.com">Gửi email tới bộ phận hỗ trợ</a>
<a href="tel:+12025550123">Gọi hỗ trợ: +1 202-555-0123</a>
<a href="/lien-he">Mở biểu mẫu liên hệ trực tuyến</a>

<!-- Kém rõ: nhiều liên kết giống tên nhưng có hành động khác nhau. -->
<a href="mailto:hotro@example.com">Bấm vào đây</a>
<a href="tel:+12025550123">Bấm vào đây</a>
~~~

Với tên rõ, người dùng trình đọc màn hình có thể duyệt danh sách liên kết và hiểu liên kết nào mở email, liên kết nào mở ứng dụng gọi điện.

### 6.2. Phần tử đúng có hành vi bàn phím mặc định

`<a href="...">` hỗ trợ người dùng nhấn Tab để đến liên kết và Enter để kích hoạt trong những trình duyệt thông thường.

~~~html
<!-- Có ngữ nghĩa và thao tác bàn phím sẵn. -->
<a href="mailto:hotro@example.com">Gửi email</a>

<!-- Không phù hợp: cần tự thêm điều khiển bàn phím/ngữ nghĩa. -->
<span onclick="moEmail()">Gửi email</span>
~~~

Tạo liên kết thật bằng HTML còn giúp hành vi cơ bản tồn tại khi JavaScript chưa tải hoặc không chạy.

### 6.3. Giữ địa chỉ liên hệ dưới dạng có thể đọc và sao chép

Nếu liên kết `mailto:` hoặc `tel:` mở không thành công, người dùng vẫn cần đọc được địa chỉ email hoặc số điện thoại để nhập thủ công.

~~~html
<address>
  <p>
    Email:
    <a href="mailto:hotro@example.com">hotro@example.com</a>
  </p>
  <p>
    Điện thoại:
    <a href="tel:+12025550123">+1 202-555-0123</a>
    (số minh họa)
  </p>
</address>
~~~

Phần tử `<address>` dùng cho **thông tin liên hệ** của bài viết hoặc tài liệu gần nhất. Nó không phải phần tử dùng để định dạng mọi chuỗi địa chỉ đường phố nói chung.

### 6.4. Không chỉ dùng một biểu tượng thiếu tên

~~~html
<!-- Khó hiểu nếu chỉ có ký tự hình ảnh trang trí. -->
<a href="mailto:hotro@example.com">✉</a>

<!-- Dễ hiểu: có văn bản tên liên kết. -->
<a href="mailto:hotro@example.com">
  <span aria-hidden="true">✉</span>
  Gửi email hỗ trợ
</a>
~~~

Ở ví dụ tốt, biểu tượng chỉ trang trí nên được ẩn khỏi công nghệ hỗ trợ; văn bản “Gửi email hỗ trợ” là tên liên kết. Không cần thêm `aria-label` khi văn bản hiển thị đã rõ ràng.

### 6.5. Không tự ép mở tab mới cho ứng dụng bên ngoài

`target="_blank"` chủ yếu liên quan đến ngữ cảnh duyệt của trình duyệt. Với `mailto:` hoặc `tel:`, hành vi còn do trình xử lý bên ngoài quyết định; thêm `target="_blank"` không bảo đảm một trải nghiệm tốt hơn và có thể gây tab trống hoặc hành vi bất ngờ.

Với liên kết `https:` mở tab mới theo quyết định thiết kế, nên thông báo cho người dùng biết và áp dụng biện pháp bảo vệ ngữ cảnh như `rel="noopener"` khi phù hợp. Không phải mọi liên kết đều cần mở tab mới.

## 7. Khi ứng dụng hoặc tài nguyên tải chậm, liên kết còn hoạt động thế nào?

HTML cho phép trình duyệt nhận biết liên kết ngay trong quá trình phân tích tài liệu thành DOM. Một liên kết `<a href="...">` tĩnh không cần JavaScript để tồn tại hoặc có thể được kích hoạt.

Tuy nhiên, **kích hoạt liên kết** và **hoàn thành mục tiêu bên ngoài** là hai bước khác nhau:

| Tình huống | Điều HTML có thể cung cấp | Điều HTML không thể bảo đảm |
| --- | --- | --- |
| CSS tải chậm | Tên liên kết, `href` và thứ tự đọc vẫn có mặt. | Giao diện được trình bày đúng thiết kế lúc chưa có CSS. |
| JavaScript lỗi | Liên kết tĩnh vẫn có hành vi điều hướng mặc định. | Những tính năng phụ thuộc JS vẫn hoạt động. |
| Không có ứng dụng email | Người dùng có thể đọc/sao chép địa chỉ email. | `mailto:` mở được trình soạn thư. |
| Không có ứng dụng gọi điện | Người dùng có thể đọc/sao chép số điện thoại. | `tel:` tự quay số hoặc kết nối được cuộc gọi. |
| Trình duyệt không xử lý `sms:` | Người dùng có thể dùng cách liên hệ khác nếu được cung cấp. | `sms:` sẽ hoạt động trên mọi thiết bị. |
| Không có mạng khi truy cập `https:` | Link vẫn có địa chỉ, có thể thử mở lại về sau. | Website đích sẽ truy cập được khi mất kết nối. |

Do đó, đối với thông tin liên hệ quan trọng, nên có **ít nhất một kênh dễ sử dụng mà không phụ thuộc trình xử lý đặc biệt**, ví dụ địa chỉ email nhìn thấy rõ và trang liên hệ HTTPS của website.

Mỗi liên kết cần hướng tới mục tiêu thật. Đừng tạo nút “Liên hệ” bằng JavaScript rồi chỉ thêm `href` khi script tải xong nếu có thể đưa URI hợp lệ ngay vào mã HTML.

## 8. Ví dụ hoàn chỉnh: trang liên hệ dễ tiếp cận

Trang minh họa dưới đây cho phép người dùng đọc thông tin liên hệ, mở email, gọi điện hoặc đi đến biểu mẫu website. Không cần JavaScript.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Các kênh liên hệ hỗ trợ học viên khóa HTML.">
    <title>Liên hệ hỗ trợ học viên</title>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main>
      <h1>Liên hệ hỗ trợ học viên</h1>
      <p>Chọn kênh thuận tiện để hỏi về tài liệu và lịch học.</p>

      <section aria-labelledby="lien-he">
        <h2 id="lien-he">Thông tin liên hệ</h2>

        <address>
          <p>
            Email:
            <a href="mailto:hotro@example.com">hotro@example.com</a>
          </p>
          <p>
            Điện thoại:
            <a href="tel:+12025550123">+1 202-555-0123</a>
            (số minh họa)
          </p>
        </address>

        <p>
          <a href="mailto:hotro@example.com?subject=Hoi%20ve%20khoa%20HTML">
            Soạn email hỏi về khóa HTML
          </a>
        </p>
      </section>

      <section aria-labelledby="lien-he-web">
        <h2 id="lien-he-web">Liên hệ qua website</h2>
        <p>
          Nếu thiết bị không mở được ứng dụng email hoặc gọi điện,
          bạn có thể <a href="/lien-he">mở biểu mẫu liên hệ</a>.
        </p>
      </section>
    </main>

    <footer>
      <p>Thông tin chung của nền tảng học tập.</p>
    </footer>
  </body>
</html>
~~~

**Những chi tiết có chủ đích:**

1. `<main>` chứa mục tiêu chính của trang, `<h1>` đặt tên nội dung, còn các nhóm `<section>` có tiêu đề dễ hiểu.
2. `<address>` gom thông tin liên hệ; các đường email và số điện thoại đều **hiển thị trong văn bản**.
3. `mailto:` và `tel:` đặt trực tiếp trong `href` nên không phụ thuộc JavaScript.
4. Liên kết `/lien-he` là phương án qua web khi ứng dụng xử lý scheme đặc biệt không có sẵn. Website phải thực sự triển khai trang đó.
5. Địa chỉ `example.com` và số `+1 202-555-0123` đều là dữ liệu **minh họa**, cần thay bằng kênh đã xác minh trước khi đưa vào sản phẩm thật.
6. Nếu CSS tải chậm hoặc bị lỗi, tiêu đề, đoạn văn và liên kết vẫn xuất hiện theo cách trình bày HTML mặc định.

### Tùy chọn: dẫn đến biểu mẫu có sẵn

Nếu muốn người dùng gửi thông tin mà không cần mở ứng dụng email, có thể cung cấp một biểu mẫu HTML:

~~~html
<form action="/lien-he" method="post">
  <div>
    <label for="ho-ten">Họ và tên</label>
    <input id="ho-ten" name="hoTen" autocomplete="name" required>
  </div>
  <div>
    <label for="email">Email trả lời</label>
    <input id="email" name="email" type="email"
           autocomplete="email" required>
  </div>
  <div>
    <label for="noi-dung">Nội dung liên hệ</label>
    <textarea id="noi-dung" name="noiDung" required></textarea>
  </div>
  <button type="submit">Gửi yêu cầu hỗ trợ</button>
</form>
~~~

Biểu mẫu hoạt động như một kênh gửi khác với `mailto:`: trình duyệt gửi dữ liệu theo phương thức HTTP POST tới máy chủ. **Máy chủ phải có tuyến `/lien-he` và cơ chế xử lý, kiểm tra đầu vào, thông báo kết quả phù hợp.** Mẫu trên không tự gửi thư khi chạy như một tệp HTML độc lập.

## 9. Những lỗi thường gặp và cách sửa

### Lỗi A — Thiếu dấu hai chấm của scheme

~~~html
<!-- Sai: không phải URI email. -->
<a href="mailto.hotro@example.com">Gửi email</a>
~~~

Sửa:

~~~html
<a href="mailto:hotro@example.com">Gửi email</a>
~~~

Nếu thiếu `mailto:`, trình duyệt có thể hiểu chuỗi như một đường dẫn tương đối thay vì yêu cầu mở trình soạn email.

### Lỗi B — Dùng email làm đích web

~~~html
<!-- Sai ý định: không có scheme, trông như đường dẫn. -->
<a href="hotro@example.com">Liên hệ hỗ trợ</a>
~~~

Sửa:

~~~html
<a href="mailto:hotro@example.com">Liên hệ hỗ trợ qua email</a>
~~~

### Lỗi C — Viết `tel:` thành đường dẫn `https:`

~~~html
<!-- Sai: một tên miền web không phải số điện thoại. -->
<a href="https://+12025550123">Gọi hỗ trợ</a>
~~~

Sửa:

~~~html
<a href="tel:+12025550123">Gọi +1 202-555-0123</a>
~~~

### Lỗi D — Quên mã hóa nội dung truy vấn

~~~html
<!-- Có thể gây nhầm lẫn cho trình phân tích URI. -->
<a href="mailto:hotro@example.com?subject=HTML & CSS">
  Gửi email
</a>
~~~

Sửa:

~~~html
<a href="mailto:hotro@example.com?subject=HTML%20%26%20CSS">
  Gửi email hỏi về HTML &amp; CSS
</a>
~~~

Nếu có tham số thứ hai, dùng `&amp;` trong mã nguồn HTML để tách tham số:

~~~html
<a href="mailto:hotro@example.com?subject=HTML%20%26%20CSS&amp;body=Xin%20chao">
  Soạn email có tiêu đề và nội dung
</a>
~~~

### Lỗi E — Đánh đồng “mở trình soạn” với “đã gửi”

~~~html
<!-- Lời hứa sai: nhấp link không thể bảo đảm đã gửi thư. -->
<a href="mailto:hotro@example.com">Gửi xong yêu cầu hỗ trợ</a>
~~~

Sửa tên liên kết thành “Soạn email hỗ trợ” hoặc “Mở ứng dụng email”. Nếu cần **xác nhận gửi thành công**, phải sử dụng quy trình có phản hồi trạng thái thực tế từ ứng dụng hoặc máy chủ thích hợp; không thể suy ra thành công từ việc người dùng đã nhấp một liên kết `mailto:`.

### Lỗi F — Chỉ có biểu tượng và không có kênh dự phòng

~~~html
<!-- Tên mơ hồ, không có số/email dễ đọc. -->
<a href="tel:+12025550123">☎</a>
~~~

Sửa:

~~~html
<p>
  Gọi hỗ trợ:
  <a href="tel:+12025550123">+1 202-555-0123</a>
  (số minh họa).
</p>
<p>
  Hoặc gửi email đến
  <a href="mailto:hotro@example.com">hotro@example.com</a>.
</p>
~~~

## 10. Thực hành tự kiểm tra

### Bài A — Chọn scheme phù hợp

Với mỗi yêu cầu, hãy chọn giữa `https:`, `mailto:`, `tel:` và `sms:`, sau đó giải thích lựa chọn:

1. Người dùng muốn đọc trang hướng dẫn xử lý lỗi đăng nhập.
2. Người dùng muốn mở ứng dụng soạn email gửi đến bộ phận hỗ trợ.
3. Người dùng muốn gọi trực tiếp đến một số điện thoại đã xác minh.
4. Người dùng muốn soạn tin nhắn SMS, nếu thiết bị hỗ trợ.
5. Người dùng không có ứng dụng email và cần một biểu mẫu ngay trên website.

### Bài B — Sửa các liên kết

Đoạn HTML dưới đây có một số vấn đề:

~~~html
<p>
  Email:
  <a href="hotro@example.com">Bấm vào đây</a>
</p>
<p>
  Điện thoại:
  <a href="tel:+12025550123">Bấm vào đây</a>
</p>
<p>
  <a href="mailto:hotro@example.com?subject=HTML & CSS&body=Can tu van">
    Gửi thư đã hoàn tất
  </a>
</p>
~~~

Hãy sửa:

- Liên kết email sử dụng scheme phù hợp, có tên liên kết rõ và hiển thị địa chỉ có thể sao chép.
- Liên kết điện thoại hiển thị số phù hợp với `href`.
- Tiêu đề và nội dung thư được mã hóa đúng; dấu phân cách query được viết đúng trong mã HTML.
- Tên liên kết không khẳng định email đã được gửi.

### Bài C — Viết khối liên hệ tự chứa

Tạo một khối HTML cho trang học với các yêu cầu:

1. Có tiêu đề “Liên hệ học viên”.
2. Có email mẫu `hocvien@example.com` ở dạng liên kết `mailto:`.
3. Có số minh họa `+1 202-555-0123` ở dạng liên kết `tel:`.
4. Có liên kết tới trang `/lien-he` để người dùng sử dụng khi không có ứng dụng email hoặc gọi điện.
5. Nội dung vẫn sử dụng được khi JavaScript và CSS không hoạt động.

### Bài D — Phân tích giới hạn

Giả sử một người dùng nhấn liên kết `mailto:` nhưng không có ứng dụng email mặc định. Hãy trả lời:

1. Trình duyệt có bắt buộc phải gửi được email không?
2. Những thông tin nào cần được giữ dưới dạng văn bản để người dùng thao tác thủ công?
3. Có thể cung cấp kênh liên hệ nào khác?
4. Vì sao không nên thay thế toàn bộ các liên kết bằng một nút JavaScript mới xuất hiện sau khi tải trang?

<details>
<summary>Mở phần tự đối chiếu sau khi tự làm</summary>

**Bài A:** (1) `https:`; (2) `mailto:`; (3) `tel:`; (4) `sms:` với lưu ý về mức hỗ trợ; (5) `https:` hoặc đường dẫn tương đối trên website dẫn tới biểu mẫu được máy chủ xử lý.

**Bài B — Một cách sửa:**

~~~html
<p>
  Email:
  <a href="mailto:hotro@example.com">hotro@example.com</a>
</p>
<p>
  Điện thoại:
  <a href="tel:+12025550123">+1 202-555-0123</a>
  (số minh họa)
</p>
<p>
  <a href="mailto:hotro@example.com?subject=HTML%20%26%20CSS&amp;body=Can%20tu%20van">
    Soạn email hỏi về HTML và CSS
  </a>
</p>
~~~

**Bài C — Một cách làm:**

~~~html
<section aria-labelledby="lien-he-hoc-vien">
  <h2 id="lien-he-hoc-vien">Liên hệ học viên</h2>
  <address>
    <p>
      Email:
      <a href="mailto:hocvien@example.com">hocvien@example.com</a>
    </p>
    <p>
      Điện thoại:
      <a href="tel:+12025550123">+1 202-555-0123</a>
      (số minh họa)
    </p>
  </address>
  <p>
    Nếu không mở được ứng dụng liên hệ,
    <a href="/lien-he">xem biểu mẫu hỗ trợ trên web</a>.
  </p>
</section>
~~~

**Bài D:** `mailto:` chỉ đề nghị mở trình xử lý thư, không tự gửi. Nên hiện rõ email và số điện thoại để người dùng sao chép. Có thể cung cấp biểu mẫu HTTPS hoặc trang hỗ trợ trên web. Liên kết HTML tĩnh phù hợp giúp trang vẫn hoạt động cơ bản dù JavaScript chưa tải hoặc lỗi.

</details>

## 11. Câu hỏi tự đánh giá

1. Scheme của một URI nằm ở vị trí nào? Nó luôn tương đương một giao thức mạng không?
2. Khác biệt giữa `href="mailto:..."` và `href="https://..."` là gì?
3. Nhấp vào `mailto:` có bảo đảm người nhận đã nhận email không?
4. Vì sao nên hiển thị địa chỉ email thành văn bản bên trong hoặc cạnh liên kết?
5. Khi dùng `tel:`, tại sao cần phân biệt số hiển thị với số trong `href` nhưng vẫn phải bảo đảm chúng chỉ cùng một đích?
6. Dấu `&amp;` trong HTML khác gì với `%26` trong nội dung URI?
7. Khi điền sẵn `subject` có dấu tiếng Việt, cần xử lý điều gì?
8. Tại sao `sms:` không nên là kênh liên hệ duy nhất trên một website phục vụ nhiều loại thiết bị?
9. Vì sao một liên kết `javascript:` không phù hợp để thay thế liên kết điều hướng hoặc nút HTML?
10. Nếu muốn thu thập thông tin liên hệ có xác nhận và lưu trên hệ thống, nên dùng cấu trúc nào thay vì chỉ `mailto:`?

## 12. Ghi nhớ và checklist

Liên kết email dùng **`mailto:`**; liên kết số điện thoại dùng **`tel:`**; SMS có thể dùng **`sms:`** khi môi trường hỗ trợ; trang liên hệ trên web nên dùng **`https:`** hoặc đường dẫn tương đối phù hợp. Tất cả có thể được khai báo bằng phần tử **`<a href="...">`** với tên liên kết rõ ràng.

Trước khi đưa liên kết liên hệ vào website, hãy tự kiểm tra:

- Scheme có đúng mục đích sử dụng không? `mailto:` cho email, `tel:` cho số gọi, `https:` cho trang web?
- Giá trị `href` có cú pháp hợp lệ và đúng đích đã được xác minh không?
- Các thành phần truy vấn đã được percent-encode đúng chưa? Dấu `&` phân cách tham số đã được viết `&amp;` trong HTML chưa?
- Tên liên kết có giải thích đích hoặc hành động dự kiến không?
- Địa chỉ email/số điện thoại có thể đọc và sao chép nếu trình xử lý không hoạt động không?
- Có kênh thay thế phù hợp khi hệ điều hành không hỗ trợ scheme hoặc người dùng không thể dùng ứng dụng đó không?
- Nội dung và liên kết cơ bản có hoạt động khi tắt JavaScript hoặc CSS không?
- Có tránh đưa dữ liệu bí mật vào URL và tránh khẳng định hành động đã thành công khi chưa có xác nhận không?

Việc chọn đúng scheme và viết liên kết có ngữ nghĩa giúp tài liệu HTML dễ tiếp cận, duy trì khả năng liên hệ ở nhiều thiết bị và giảm lỗi khi ứng dụng bên ngoài không sẵn sàng.

### Tài liệu tham khảo

- [HTML Living Standard — The `a` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)
- [MDN — `<a>`: The Anchor element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [RFC 6068 — The 'mailto' URI Scheme](https://www.rfc-editor.org/rfc/rfc6068)
- [RFC 3966 — The tel URI for Telephone Numbers](https://www.rfc-editor.org/rfc/rfc3966)
- [RFC 5724 — URI Scheme for Global System for Mobile Communications (GSM) Short Message Service (SMS)](https://www.rfc-editor.org/rfc/rfc5724)
- [MDN — `encodeURIComponent()`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/encodeURIComponent)
