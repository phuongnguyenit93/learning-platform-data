# GET, POST và lựa chọn theo mục đích thao tác

Một ô tìm kiếm và một biểu mẫu đăng ký tài khoản có thể đều sử dụng phần tử `<form>`, nhãn `<label>`, trường `<input>` và nút `<button>`. Tuy nhiên, **mục đích của hai thao tác khác nhau**:

- Khi tìm kiếm tài liệu, người dùng muốn **lấy kết quả** dựa trên từ khóa và có thể chia sẻ địa chỉ trang kết quả.
- Khi gửi yêu cầu đăng ký, người dùng muốn **tạo một yêu cầu xử lý**; máy chủ có thể lưu thông tin, tạo tài khoản hoặc phát sinh thay đổi trạng thái.

Trong HTML, thuộc tính `method` của `<form>` giúp chọn phương thức gửi dữ liệu tới đích `action`. Hai giá trị quan trọng nhất là **`get`** và **`post`**.

```html
<!-- Truy vấn dữ liệu: dùng GET -->
<form action="/tai-lieu" method="get">
  <label for="tu-khoa">Tìm tài liệu</label>
  <input id="tu-khoa" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>

<!-- Gửi yêu cầu tạo dữ liệu: dùng POST -->
<form action="/dang-ky" method="post">
  <label for="email">Email đăng ký</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi đăng ký</button>
</form>
```

Hai biểu mẫu này có giao diện gần giống nhau nhưng cách gửi dữ liệu và **ngữ nghĩa HTTP** khác nhau. Chọn đúng phương thức không phải chỉ để “đưa dữ liệu lên URL hay giấu trong body”; nó còn tác động đến **đánh dấu trang, lịch sử trình duyệt, làm mới trang, lưu bộ lọc, an toàn dữ liệu và cách máy chủ xử lý yêu cầu**.

Bài thuộc chương **Nền tảng biểu mẫu**, mô-đun **WEB_HTML**. Nội dung nhấn mạnh HTML có ngữ nghĩa, dễ tiếp cận, trình duyệt phân tích biểu mẫu thành DOM và cách các chức năng cốt lõi vẫn dùng được khi JavaScript tải chậm hoặc gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `action`, `method`, `name` và nút `submit` trong một biểu mẫu.
2. Phân biệt **GET dùng để truy xuất tài nguyên** với **POST dùng để gửi dữ liệu cho quá trình xử lý** theo mục đích thao tác.
3. Nhận biết vị trí dữ liệu biểu mẫu: **query string** với GET và **request body** với POST trong quá trình gửi biểu mẫu thông thường.
4. Chọn phương thức phù hợp cho tìm kiếm, lọc, phân trang, đăng ký, đăng nhập, lưu dữ liệu và tải tệp lên.
5. Hiểu vì sao POST không tự mã hóa dữ liệu, và vì sao cả GET lẫn POST đều cần HTTPS khi truyền dữ liệu cần bảo vệ.
6. Viết biểu mẫu dễ tiếp cận với `label`, `fieldset`, `legend`, loại input thích hợp và thông báo lỗi rõ ràng.
7. Hiểu những điều khiển nào được gửi, quy tắc mã hóa dữ liệu và các trường hợp `disabled`, `readonly`, checkbox, nút gửi.
8. Giải thích phương án **POST/Redirect/GET**, xác thực ở máy chủ và những cơ chế giảm rủi ro CSRF hoặc gửi trùng.
9. Tự xây dựng, kiểm tra hai biểu mẫu GET/POST không bắt buộc phải có JavaScript.

## 2. Khung cơ bản của một biểu mẫu HTML

Một biểu mẫu thường gồm:

- `<form>`: nhóm các điều khiển và xác định cách gửi yêu cầu.
- `action`: URL đích nhận yêu cầu.
- `method`: phương thức gửi, thường là `get` hoặc `post`.
- `<label>`: tên có ý nghĩa cho điều khiển.
- `<input>`, `<select>`, `<textarea>`: nơi nhập hoặc chọn dữ liệu.
- `name`: tên trường được dùng khi tạo dữ liệu gửi.
- `<button type="submit">`: kích hoạt việc gửi biểu mẫu.

Ví dụ:

```html
<form action="/tai-lieu" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" value="html">
  <button type="submit">Tìm kiếm</button>
</form>
```

Luồng đơn giản:

```text
Người dùng nhập hoặc chọn dữ liệu
              |
              v
Kích hoạt nút gửi biểu mẫu
              |
              v
Trình duyệt thu thập các trường được gửi
              |
              v
Tạo yêu cầu theo action + method + enctype
              |
              v
Máy chủ nhận, kiểm tra và xử lý
              |
              v
Trả về HTML / chuyển hướng / phản hồi lỗi
```

**Lưu ý:** chỉ viết HTML không tự tạo một máy chủ xử lý ở `/tai-lieu` hay `/dang-ky`. Các đường dẫn trong bài là ví dụ; ứng dụng triển khai phải có endpoint tương ứng và quy tắc xử lý phù hợp.

### `id` và `name` khác nhau

```html
<label for="email-dang-ky">Email</label>
<input id="email-dang-ky"
       name="email"
       type="email"
       required>
```

`id="email-dang-ky"` cho phép `label for` trỏ đúng điều khiển và cho phép dùng selector trong DOM. `name="email"` xác định **tên khóa dữ liệu được gửi** cho máy chủ. Nếu có `id` nhưng không có `name`, điều khiển có thể hiển thị và được gắn nhãn đúng nhưng **giá trị của nó thường không trở thành một cặp tên–giá trị trong biểu mẫu khi gửi**.

Đặt tên `name` thống nhất với phía máy chủ. Đừng giả định trình duyệt tự gửi mọi trường chỉ vì chúng xuất hiện trong DOM.

## 3. GET: lấy nội dung dựa trên tham số, không yêu cầu thay đổi trạng thái

`GET` là một phương thức HTTP có ngữ nghĩa **an toàn (*safe*)**: yêu cầu nhằm đọc hoặc lấy một biểu diễn của tài nguyên, không yêu cầu máy chủ tạo ra một thay đổi có ý nghĩa do người dùng khởi phát như xóa dữ liệu, chuyển tiền hoặc đặt hàng.

Ví dụ các thao tác thường hợp với GET:

- Tìm bài học theo từ khóa.
- Lọc danh sách theo chủ đề.
- Chọn trang số 2 của kết quả.
- Xem chi tiết một sản phẩm.
- Mở lại bảng thống kê có tham số thời gian.
- Truy cập một phần nội dung được xác định bởi URL.

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="tu-khoa">Tìm bài học HTML</label>
  <input id="tu-khoa" name="q" type="search" value="bieu mau">
  <button type="submit">Tìm</button>
</form>
```

Một URL kết quả điển hình:

```text
/tim-kiem?q=bieu+mau
```

Ở đây `q` là tên trường, còn `bieu+mau` biểu diễn chuỗi “bieu mau” theo quy tắc mã hóa biểu mẫu kiểu URL. Dấu cách thường được mã hóa thành `+` trong `application/x-www-form-urlencoded`.

### Vì sao GET thích hợp cho tìm kiếm?

**URL có thể biểu diễn trạng thái truy vấn.** Người dùng có thể:

- Lưu dấu trang kết quả.
- Sao chép và chia sẻ URL truy vấn.
- Quay lại kết quả bằng Back/Forward.
- Tải lại trang mà không phải thực hiện một thao tác tạo dữ liệu mới.
- Mở trực tiếp kết quả trong tab khác.

Để các lợi ích đó hoạt động đúng, **máy chủ phải đọc tham số trên URL và dựng lại trang tương ứng**. Chỉ đổi `method` sang `get` không tự triển khai chức năng tìm kiếm.

### GET có thể gây ra bất kỳ thay đổi nào không?

Khi máy chủ xử lý GET, nó vẫn có thể thực hiện các việc phụ như ghi log truy cập, cập nhật bộ đếm kỹ thuật hoặc làm nóng cache. Nhưng người dùng **không được yêu cầu một thay đổi trạng thái quan trọng** chỉ bằng thao tác GET.

Ví dụ không phù hợp:

```html
<!-- Không dùng GET cho hành động xóa -->
<form action="/tai-khoan/xoa" method="get">
  <button type="submit">Xóa tài khoản</button>
</form>
```

Các liên kết, trình thu thập dữ liệu, trình tải trước và trình duyệt có thể gửi GET trong những tình huống không tương đương với ý định xác nhận một thao tác phá hủy. Máy chủ cũng phải tuân theo ngữ nghĩa của phương thức: không tạo hoặc xóa dữ liệu chỉ vì nhận một yêu cầu GET.

## 4. POST: gửi dữ liệu để máy chủ xử lý

`POST` dùng để gửi một phần dữ liệu tới tài nguyên đích nhằm **được xử lý theo quy tắc của máy chủ**. Trong ứng dụng web thông thường, nó phù hợp với những thao tác tạo mới, thay đổi trạng thái hoặc gửi một yêu cầu cần xử lý.

Ví dụ:

- Gửi biểu mẫu đăng ký tài khoản.
- Đăng nhập (thiết lập phiên xác thực).
- Gửi bình luận.
- Tạo đơn hàng.
- Lưu thay đổi hồ sơ.
- Gửi yêu cầu hỗ trợ.
- Tải tệp lên máy chủ.
- Yêu cầu xóa dữ liệu sau khi có xác thực và xác nhận thích hợp.

```html
<form action="/ho-tro/gui" method="post">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" name="hoTen" autocomplete="name" required>

  <label for="noi-dung">Nội dung yêu cầu</label>
  <textarea id="noi-dung" name="noiDung" rows="5" required></textarea>

  <button type="submit">Gửi yêu cầu hỗ trợ</button>
</form>
```

Khi trình duyệt gửi biểu mẫu POST thông thường, dữ liệu được đặt trong **request body**, thay vì đưa tất cả giá trị điều khiển vào query string do biểu mẫu tạo ra.

### POST có tự làm dữ liệu bí mật trở nên an toàn không?

**Không.** POST không phải thuật toán mã hóa, cũng không chứng minh rằng người gửi là người dùng hợp lệ. Giá trị biểu mẫu vẫn có thể được nhìn thấy trong DevTools, phía máy chủ nhận yêu cầu, những hệ thống trung gian có quyền truy cập phù hợp, hoặc mã độc trên thiết bị người dùng.

Bảo mật khi truyền dữ liệu cần **HTTPS/TLS**. Đối với mật khẩu hoặc thông tin nhạy cảm:

- Không đặt chúng trong query string hoặc fragment.
- Sử dụng POST qua HTTPS khi gửi biểu mẫu thích hợp.
- Áp dụng xác thực, phân quyền, quản lý phiên và kiểm tra phía máy chủ.
- Không ghi dữ liệu nhạy cảm vào log hoặc thông báo lỗi không cần thiết.
- Sử dụng các biện pháp chống CSRF cho thao tác đổi trạng thái khi xác thực dựa trên cookie.

### POST có luôn tạo dữ liệu mới không?

Không nhất thiết. Một endpoint POST có thể chạy tính toán, gửi một yêu cầu xử lý hoặc thực hiện nhiều loại tác vụ khác mà không tạo bản ghi mới. Nhưng nếu mục tiêu là **chỉ đọc tài nguyên với trạng thái có thể chia sẻ**, GET thường phù hợp và thuận tiện hơn.

POST cũng **không được bảo đảm là idempotent** theo ngữ nghĩa HTTP. Gửi lại cùng một yêu cầu POST có thể tạo hai bản ghi nếu ứng dụng không xử lý trùng. Điều này cần được thiết kế ở máy chủ, không chỉ dựa vào HTML.

## 5. So sánh GET và POST theo mục đích

| Tiêu chí | GET | POST |
| --- | --- | --- |
| Mục đích HTTP điển hình | Truy xuất dữ liệu hoặc biểu diễn tài nguyên | Gửi nội dung để máy chủ xử lý |
| Ngữ nghĩa an toàn (*safe*) | Có, khi endpoint triển khai đúng | Không mặc định an toàn |
| Nơi dữ liệu biểu mẫu được gửi theo cơ chế HTML thông thường | Query string trong URL | Request body |
| URL kết quả dễ chia sẻ cùng bộ lọc | Có | Thường không đủ để tái tạo request POST |
| Thuận tiện để bookmark truy vấn | Có | Cần một URL kết quả riêng nếu muốn bookmark |
| Thích hợp cho thao tác tạo/xóa/sửa dữ liệu | Không | Thường có |
| Đưa mật khẩu trong các giá trị biểu mẫu | Không phù hợp | Có thể dùng qua HTTPS và bảo vệ máy chủ phù hợp |
| Có thể bị gửi trùng khi tải lại | Không gây thao tác đổi trạng thái nếu endpoint tuân thủ safe | Có nguy cơ gửi lại một thao tác đổi trạng thái |
| Khả năng được cache | Tùy chính sách và phản hồi, GET thường thuận lợi hơn | Phụ thuộc quy tắc HTTP, không nên coi luôn không cache |
| HTTPS cần thiết cho dữ liệu cần bảo vệ | Có | Có |

**Lựa chọn nhanh:** hỏi “Người dùng đang **xem/lọc/tìm** hay đang **gửi yêu cầu thay đổi**?”. Nếu chỉ đọc, bắt đầu từ GET. Nếu tạo, sửa, xóa hoặc gửi nội dung cần xử lý, bắt đầu từ POST.

Đừng chọn POST chỉ vì dữ liệu “dài” hoặc GET chỉ vì biểu mẫu “đơn giản”. Kích thước dữ liệu, tính nhạy cảm, khả năng chia sẻ và ngữ nghĩa thao tác đều là yếu tố cần xem xét; **mục đích HTTP vẫn là tiêu chí chính**.

## 6. GET đặt dữ liệu ở query string như thế nào?

Giả sử trang tìm tài liệu có hai điều khiển:

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" value="html">

  <label for="chu-de">Chủ đề</label>
  <select id="chu-de" name="chuDe">
    <option value="">Tất cả</option>
    <option value="forms" selected>Biểu mẫu</option>
    <option value="tables">Bảng</option>
  </select>

  <button type="submit">Lọc tài liệu</button>
</form>
```

Một URL kết quả:

```text
/tai-lieu?q=html&chuDe=forms
```

Trong đó:

- `?` mở đầu query string.
- `q=html` là cặp tên – giá trị thứ nhất.
- `&` phân tách các cặp.
- `chuDe=forms` là cặp thứ hai.
- Giá trị `forms` được lấy từ `value` của `option` được chọn; không nhất thiết là chữ hiển thị “Biểu mẫu”.

Cách tạo URL và mã hóa dữ liệu theo quy tắc của trình duyệt, với trường và nút gửi phù hợp. Khi viết URL có nhiều tham số **bên trong thuộc tính HTML**, cần viết ký tự `&` thành `&amp;`:

```html
<a href="/tai-lieu?q=html&amp;chuDe=forms">Xem tài liệu về biểu mẫu</a>
```

Ở thanh địa chỉ, URL thực tế vẫn có ký tự phân tách `&`, không phải chuỗi `&amp;`.

### Mã hóa ký tự tiếng Việt

Người dùng có thể tìm “biểu mẫu”. Trình duyệt phải mã hóa giá trị để nó phù hợp với URL. Không tự ghép chuỗi bằng cách chèn nguyên các dấu cách hoặc ký tự đặc biệt vào `href`. Với HTML form GET, trình duyệt thực hiện phần lớn việc mã hóa.

Có thể hình dung:

```text
Giá trị nhập: "biểu mẫu"
Dữ liệu URL: các byte UTF-8 được percent-encode phù hợp
```

Không cần học thuộc mọi byte UTF-8 để viết một biểu mẫu GET đúng. Điều quan trọng là máy chủ và ứng dụng **giải mã theo cùng quy ước**, hiển thị lại giá trị đúng và không coi query string đã được xác thực.

### Query string không đồng nghĩa với “an toàn để lưu mọi dữ liệu”

URL có thể được lưu vào lịch sử trình duyệt, log máy chủ, công cụ quan sát hệ thống, clipboard khi chia sẻ, và đôi khi xuất hiện trong thông tin referrer tùy chính sách. Do đó **không đưa mật khẩu, token truy cập, số bí mật hoặc dữ liệu nhạy cảm khác vào query string**.

Ngay cả khi GET chạy qua HTTPS, các rủi ro **lưu trữ và chia sẻ URL** vẫn tồn tại. HTTPS bảo vệ nội dung yêu cầu trên đường truyền với các giới hạn của mô hình TLS, chứ không ngăn người dùng hoặc ứng dụng nhìn thấy URL ở đầu cuối.

## 7. POST đưa dữ liệu vào request body như thế nào?

Biểu mẫu POST điển hình:

```html
<form action="/lien-he" method="post">
  <label for="ten">Họ tên</label>
  <input id="ten" name="name" value="An" required>

  <label for="tin-nhan">Tin nhắn</label>
  <textarea id="tin-nhan" name="message" required>Xin chào</textarea>

  <button type="submit">Gửi tin nhắn</button>
</form>
```

Với phương thức POST và cách mã hóa mặc định `application/x-www-form-urlencoded`, phần body có thể tương đương:

```text
name=An&message=Xin+ch%C3%A0o
```

Cấu trúc truyền đi có thể khái quát:

```text
POST /lien-he HTTP/1.1
Content-Type: application/x-www-form-urlencoded

name=An&message=Xin+ch%C3%A0o
```

Đây là **minh họa logic của yêu cầu**, không phải bản ghi giao thức đầy đủ. Trình duyệt tự xử lý các header và cơ chế mạng; bạn không phải tự viết `Content-Type` hay body khi dùng form HTML thông thường.

**Quan trọng:** URL đích POST **vẫn có thể chứa query string** nếu `action` đã chứa query hoặc ứng dụng thiết kế như vậy. POST không có nghĩa là một request tuyệt đối không có tham số URL; điều khác biệt là **các giá trị của biểu mẫu được gửi theo cơ chế POST trong body**.

### POST không tự sinh JSON

Một biểu mẫu HTML POST mặc định dùng `application/x-www-form-urlencoded`, không phải JSON. Nếu API yêu cầu `application/json`, ứng dụng cần một cơ chế khác như JavaScript `fetch()` gửi JSON, hoặc endpoint phải hỗ trợ kiểu dữ liệu do form gốc gửi.

Khi muốn form hoạt động không cần JavaScript, máy chủ nên hỗ trợ cơ chế POST của trình duyệt hoặc cung cấp một phương án phù hợp.

## 8. `enctype`: định dạng dữ liệu biểu mẫu khi gửi

`enctype` điều khiển cách dữ liệu biểu mẫu POST được mã hóa. Ba giá trị thường được HTML hỗ trợ là:

| Giá trị | Mục đích | Ghi chú |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Mặc định, phù hợp nhiều biểu mẫu nhập văn bản | Tạo các cặp tên–giá trị được mã hóa |
| `multipart/form-data` | Gửi tệp cùng dữ liệu biểu mẫu | Có các phần riêng cho trường và tệp; trình duyệt tạo boundary |
| `text/plain` | Dạng văn bản đơn giản, ít phù hợp sản phẩm thật | Không nên chọn để xử lý biểu mẫu thông thường vì tính diễn giải và bảo mật không tương đương cơ chế chuẩn |

Ví dụ tải tệp lên:

```html
<form action="/tai-lieu/tai-len"
      method="post"
      enctype="multipart/form-data">

  <label for="ten-tai-lieu">Tên tài liệu</label>
  <input id="ten-tai-lieu"
         name="title"
         required>

  <label for="tep">Chọn tệp PDF</label>
  <input id="tep"
         name="document"
         type="file"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Tải tài liệu lên</button>
</form>
```

Những điểm cần kiểm tra:

1. `type="file"` cho phép người dùng chọn tệp trong giao diện trình duyệt.
2. `method="post"` phù hợp với yêu cầu tải tệp để máy chủ xử lý.
3. `enctype="multipart/form-data"` cần thiết để gửi nội dung tệp đúng cách bằng form HTML.
4. `accept` giúp gợi ý loại tệp trong giao diện nhưng **không bảo đảm tệp hợp lệ**; máy chủ phải kiểm tra loại tệp thực, kích thước, nội dung và quyền tải lên.
5. Máy chủ cần giới hạn dung lượng, tên tệp, định dạng và xử lý tệp theo quy tắc an toàn.

Đừng tự đặt header `Content-Type: multipart/form-data` khi gửi `FormData` qua `fetch()` mà không quản lý boundary; với cơ chế trình duyệt tạo `FormData`, thường nên để trình duyệt tự gắn header chứa boundary phù hợp. Trong một form HTML gốc, trình duyệt đã xử lý việc này.

## 9. Những trường nào thật sự được gửi?

Trình duyệt không gửi “mọi thứ trên trang”. Khi nộp một form, nó thu thập các **điều khiển tham gia gửi biểu mẫu** theo quy tắc của HTML.

```html
<form action="/kiem-tra" method="get">
  <label for="ma">Mã khóa học</label>
  <input id="ma" name="courseId" value="HTML-101" readonly>

  <label for="ghi-chu">Ghi chú nội bộ</label>
  <input id="ghi-chu" name="note" value="Tam-thoi" disabled>

  <label>
    <input type="checkbox" name="notify" value="yes" checked>
    Nhận thông báo
  </label>

  <input type="hidden" name="source" value="lesson-page">

  <button type="submit" name="action" value="preview">
    Xem trước
  </button>
</form>
```

Nếu người dùng kích hoạt nút “Xem trước”, dữ liệu gửi có thể gồm:

```text
courseId=HTML-101&notify=yes&source=lesson-page&action=preview
```

Tại sao?

- `courseId` có `name` và `readonly`, nên giá trị **vẫn được gửi**.
- `note` bị `disabled`, nên không tham gia dữ liệu gửi.
- Checkbox `notify` được đánh dấu `checked` nên được gửi; nếu bỏ chọn, thường không có cặp `notify=yes`.
- `input type="hidden"` được gửi nếu đáp ứng điều kiện bình thường; nó **không phải thông tin bí mật**, chỉ không hiển thị thành trường điều khiển.
- Nút submit được kích hoạt có thể gửi cặp `action=preview` khi có `name` và `value`.

### `name` cần thiết, `id` không thay thế được

```html
<form action="/vi-du" method="get">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" value="Lan">
  <button type="submit">Gửi</button>
</form>
```

Trường nhập hiển thị “Lan”, nhưng **thiếu `name`**, nên không tạo cặp tên–giá trị cho trường đó trong dữ liệu gửi. Sửa:

```html
<input id="ho-ten" name="fullName" value="Lan">
```

### Nhóm radio và checkbox

```html
<form action="/tai-lieu" method="get">
  <fieldset>
    <legend>Mức độ bài học</legend>

    <label>
      <input type="radio" name="level" value="basic" checked>
      Cơ bản
    </label>

    <label>
      <input type="radio" name="level" value="advanced">
      Nâng cao
    </label>
  </fieldset>

  <label>
    <input type="checkbox" name="withExercises" value="1" checked>
    Có bài tập thực hành
  </label>

  <button type="submit">Lọc</button>
</form>
```

Hai radio có cùng `name="level"` nên thuộc một nhóm chọn; thường chỉ lựa chọn được đánh dấu được gửi. Checkbox chỉ gửi cặp dữ liệu khi được đánh dấu. Máy chủ phải có quy tắc xử lý khi một trường **vắng mặt** vì người dùng không chọn.

## 10. Ví dụ đầy đủ A: tìm và lọc tài liệu bằng GET

Một trang học HTML có thể cho người học tìm bài theo từ khóa và chủ đề. Form GET giúp trạng thái này tồn tại trên URL, người dùng có thể bookmark và quay lại sau.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm tài liệu HTML</title>
</head>
<body>
  <main>
    <h1>Tìm tài liệu học HTML</h1>

    <form action="/tai-lieu" method="get" role="search">
      <label for="tu-khoa">Từ khóa</label>
      <input id="tu-khoa"
             name="q"
             type="search"
             value="html"
             autocomplete="off">

      <label for="chu-de">Chủ đề</label>
      <select id="chu-de" name="chuDe">
        <option value="">Tất cả</option>
        <option value="forms" selected>Biểu mẫu</option>
        <option value="tables">Bảng</option>
        <option value="media">Đa phương tiện</option>
      </select>

      <button type="submit">Tìm tài liệu</button>
    </form>

    <section aria-labelledby="ket-qua-title">
      <h2 id="ket-qua-title">Kết quả lọc</h2>
      <p>Đang xem bài học chủ đề biểu mẫu có từ khóa “html”.</p>
      <ul>
        <li><a href="/tai-lieu/nhan-bieu-mau">Nhãn trong biểu mẫu HTML</a></li>
        <li><a href="/tai-lieu/method-get-post">GET và POST trong HTML</a></li>
      </ul>
    </section>

    <nav aria-label="Các trang kết quả">
      <a href="/tai-lieu?q=html&amp;chuDe=forms&amp;page=2">
        Trang kết quả tiếp theo
      </a>
    </nav>
  </main>
</body>
</html>
```

**Vì sao cách này hợp lý?**

1. `method="get"` mô tả yêu cầu tìm/đọc, không yêu cầu máy chủ thay đổi dữ liệu.
2. Các trường có `name` để trở thành tham số truy vấn.
3. `label` và `select` tạo giao diện dễ hiểu, sử dụng được bằng bàn phím.
4. `role="search"` nhận diện vùng tìm kiếm khi phù hợp.
5. Liên kết sang trang 2 **giữ nguyên `q=html` và `chuDe=forms`**, nên không làm mất ngữ cảnh lọc.
6. Các kết quả là liên kết HTML thực sự, không cần JavaScript mới hoạt động.

**Lưu ý triển khai:** Mã HTML minh họa một trang mà máy chủ đã render từ query hiện tại. Trong ứng dụng thật, máy chủ phải kiểm tra `q`, `chuDe` và `page`; tạo kết quả phù hợp; đặt `value` và `selected` theo trạng thái thực. Chỉ viết HTML tĩnh như trên **không tạo chức năng tìm kiếm động**.

## 11. Ví dụ đầy đủ B: gửi đăng ký bằng POST

Đăng ký học là một yêu cầu có thể **tạo bản ghi** hoặc gửi yêu cầu cần xử lý. Vì vậy POST phù hợp hơn GET.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký khóa học HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký khóa học HTML</h1>

    <form action="/dang-ky-khoa-hoc" method="post">
      <p>Các trường có dấu * là bắt buộc.</p>

      <div>
        <label for="ho-ten">Họ và tên *</label>
        <input id="ho-ten"
               name="fullName"
               autocomplete="name"
               required>
      </div>

      <div>
        <label for="email">Email *</label>
        <input id="email"
               name="email"
               type="email"
               autocomplete="email"
               required>
      </div>

      <fieldset>
        <legend>Hình thức học</legend>

        <label>
          <input type="radio"
                 name="format"
                 value="online"
                 checked>
          Trực tuyến
        </label>

        <label>
          <input type="radio"
                 name="format"
                 value="onsite">
          Trực tiếp
        </label>
      </fieldset>

      <label>
        <input type="checkbox"
               name="agree"
               value="yes"
               required>
        Tôi xác nhận thông tin đăng ký là đúng.
      </label>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Những lưu ý:

- `method="post"` thể hiện mục đích gửi dữ liệu để được xử lý.
- `autocomplete` hỗ trợ người dùng điền thông tin quen thuộc.
- `label` được nối đúng bằng `for`/`id`; nhấp tên trường cũng có thể kích hoạt điều khiển.
- `fieldset` và `legend` nhóm các lựa chọn hình thức học.
- `required` và `type="email"` hỗ trợ kiểm tra nhập liệu trên trình duyệt; **không thay thế kiểm tra phía máy chủ**.
- Checkbox xác nhận chỉ được gửi nếu chọn, nên phía máy chủ vẫn phải kiểm tra điều kiện thật.
- HTML không cần JavaScript để gửi biểu mẫu tới endpoint, miễn endpoint được triển khai.

### Trạng thái phản hồi sau POST

Máy chủ nên cung cấp phản hồi rõ ràng:

- **Thành công:** thông báo kết quả thực, có mã hoặc đường xem đăng ký khi cần.
- **Dữ liệu không hợp lệ:** giải thích lỗi gắn với trường và giữ lại dữ liệu phù hợp để người dùng sửa.
- **Lỗi mạng/máy chủ:** tránh báo thành công khi chưa xử lý; cung cấp hướng kiểm tra hoặc thử lại.
- **Gửi trùng:** xử lý để không tạo các bản đăng ký ngoài ý muốn.

Một trang thành công có thể có HTML đơn giản:

```html
<main>
  <h1>Đã nhận yêu cầu đăng ký</h1>
  <p>Yêu cầu của bạn đã được ghi nhận.</p>
  <p><a href="/khoa-hoc">Xem các khóa học khác</a></p>
</main>
```

Chỉ hiển thị thông báo đó **sau khi máy chủ thật sự xác nhận** yêu cầu theo quy tắc của hệ thống.

## 12. POST/Redirect/GET: tránh nộp lại khi làm mới trang

Một vấn đề thường gặp: người dùng gửi POST thành công, trình duyệt hiển thị trang kết quả ngay từ phản hồi POST, rồi người dùng nhấn Reload. Trình duyệt có thể cảnh báo hoặc yêu cầu gửi lại dữ liệu; với đơn hàng hoặc đăng ký, việc gửi lại có thể gây hậu quả.

Mẫu **POST/Redirect/GET (PRG)** tách thao tác đổi trạng thái khỏi trang kết quả:

```text
[1] Trình duyệt gửi POST /dang-ky
             |
             v
[2] Máy chủ kiểm tra và lưu hợp lệ
             |
             v
[3] Máy chủ trả 303 See Other
    Location: /dang-ky/ket-qua/123
             |
             v
[4] Trình duyệt gửi GET /dang-ky/ket-qua/123
             |
             v
[5] Trang kết quả có URL để mở lại / reload
```

Trạng thái HTTP `303 See Other` phù hợp khi muốn trình duyệt chuyển sang một URL **GET** để xem kết quả sau POST.

Lợi ích:

- Làm mới trang kết quả thường tải lại GET, không gửi lại POST.
- Người dùng có một URL có thể xem lại kết quả, nếu quyền và dữ liệu cho phép.
- Trạng thái thành công rõ ràng hơn.

Nhưng PRG **không tự chống được mọi yêu cầu trùng**. Nếu người dùng bấm gửi hai lần trước khi phản hồi hoặc mạng thử lại, ứng dụng vẫn có thể nhận hai POST. Với thao tác quan trọng như thanh toán, máy chủ cần thêm cơ chế phát hiện trùng hoặc khóa idempotency theo thiết kế thích hợp.

### Phân biệt 303 và 307

`303` yêu cầu chuyển hướng để lấy kết quả bằng GET trong trường hợp phù hợp. `307 Temporary Redirect` giữ phương thức và body khi chuyển hướng, nên **không phải phương án thay thế mặc định** cho PRG sau một POST cần được chuyển thành GET.

## 13. Bảo mật: GET/POST không thay thế HTTPS, xác thực và CSRF

Cần phân biệt ba nhóm vấn đề:

| Vấn đề | Điều cần làm | Vì sao chỉ chọn POST chưa đủ |
| --- | --- | --- |
| Bảo vệ dữ liệu khi truyền | HTTPS/TLS | POST không tự mã hóa body. |
| Kiểm tra người dùng và quyền thao tác | Xác thực, phân quyền ở máy chủ | Một request có thể bị giả mạo hoặc sửa tham số. |
| Ngăn yêu cầu giả mạo từ website khác (CSRF) | Token chống CSRF, SameSite cookie, kiểm tra Origin/Referer hoặc cơ chế phòng vệ thích hợp | POST có thể được kích hoạt xuyên website trong những điều kiện nhất định. |
| Ngăn gửi hai lần | Xử lý trùng, khóa giao dịch, idempotency key khi phù hợp | POST không mặc định idempotent. |
| Ngăn dữ liệu sai và tệp nguy hiểm | Kiểm tra/chuẩn hóa phía máy chủ | Trường HTML và `accept` có thể bị bỏ qua. |

### Ví dụ một trường token CSRF

```html
<form action="/ho-so/cap-nhat" method="post">
  <input type="hidden"
         name="csrfToken"
         value="GIA_TRI_TOKEN_DO_MAY_CHU_CAP">

  <label for="ten-hien-thi">Tên hiển thị</label>
  <input id="ten-hien-thi"
         name="displayName"
         required>

  <button type="submit">Lưu thay đổi</button>
</form>
```

Chuỗi `GIA_TRI_TOKEN_DO_MAY_CHU_CAP` là **chỗ minh họa**, không phải một token an toàn thật. Ứng dụng phải phát hành và kiểm tra token theo cơ chế máy chủ phù hợp với phiên và nguy cơ của hệ thống. Không được dùng nguyên giá trị mẫu trong sản phẩm.

Dữ liệu từ `input type="hidden"` vẫn có thể bị người dùng sửa. Nó hữu ích để **gửi thông tin không cần hiển thị**, nhưng không dùng để bảo vệ bí mật hoặc thay cho phân quyền.

### Không dùng GET cho thao tác phá hủy

```html
<!-- Không phù hợp: GET có thể bị tải tự động hoặc truy cập ngoài ý định -->
<a href="/tai-khoan/xoa?id=42">Xóa tài khoản</a>
```

Thay vào đó, một thao tác có tác động nên dùng một quy trình POST có xác thực, phân quyền và bảo vệ phù hợp:

```html
<form action="/tai-khoan/xoa" method="post">
  <!-- Token chống CSRF phải được máy chủ sinh và kiểm tra thực tế. -->
  <input type="hidden" name="csrfToken"
         value="GIA_TRI_TOKEN_DO_MAY_CHU_CAP">

  <p>Thao tác này có thể xóa dữ liệu tài khoản.</p>
  <button type="submit">Xác nhận yêu cầu xóa</button>
</form>
```

Một nút xác nhận ở giao diện **không đủ** nếu người dùng không có quyền thao tác; máy chủ phải kiểm tra quyền trước khi xử lý.

## 14. Kiểm tra ở trình duyệt và kiểm tra ở máy chủ

HTML có sẵn một số hỗ trợ kiểm tra biểu mẫu:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email"
         type="email"
         name="email"
         required>

  <label for="so-luong">Số lượng</label>
  <input id="so-luong"
         type="number"
         name="quantity"
         min="1"
         max="10"
         required>

  <button type="submit">Gửi</button>
</form>
```

Trình duyệt có thể chặn gửi form khi trường bắt buộc chưa được điền hoặc email có dạng không phù hợp. Những kiểm tra này cải thiện trải nghiệm, nhưng:

- Người dùng có thể gửi HTTP request bằng cách khác mà không chạy kiểm tra của trình duyệt.
- Mã HTML có thể bị sửa trong DevTools.
- `type="number"` không bảo đảm người gửi phải cung cấp số nguyên hợp lệ theo quy tắc nghiệp vụ.
- Dữ liệu dù đúng định dạng vẫn có thể không được phép theo quyền hoặc trạng thái hiện tại.
- Trình duyệt không thể quyết định thay các quy tắc nghiệp vụ như “lớp đã đủ người” hoặc “email đã đăng ký”.

**Vì vậy máy chủ phải kiểm tra lại toàn bộ dữ liệu có thể nhận được.** Khi có lỗi, trang nên chỉ ra trường liên quan, cung cấp cách sửa và tránh làm mất những giá trị người dùng đã điền khi phù hợp.

### Thông báo lỗi dễ tiếp cận

```html
<form action="/dang-ky" method="post">
  <p id="loi-email">Vui lòng nhập địa chỉ email đúng định dạng.</p>

  <label for="email">Email</label>
  <input id="email"
         type="email"
         name="email"
         value="abc"
         aria-invalid="true"
         aria-describedby="loi-email"
         required>

  <button type="submit">Gửi lại</button>
</form>
```

Ví dụ mô tả trạng thái **máy chủ đã phát hiện lỗi và render lại form**. `aria-invalid="true"` cho biết trường có lỗi; `aria-describedby` liên kết lỗi với trường nhập. Không gắn `aria-invalid="true"` cho mọi trường ngay từ đầu nếu chúng chưa có lỗi.

Khi lỗi xuất hiện trên trang dài, có thể thêm tóm tắt lỗi ở đầu form và quản lý vị trí tiêu điểm khi cần; phải kiểm tra thực tế với bàn phím và trình đọc màn hình.

## 15. `action`, `method` và giá trị mặc định cần biết

Nếu không ghi `method`, phương thức gửi form theo mặc định của HTML là **GET**. Điều đó hữu ích cho vài trường hợp đơn giản nhưng có thể tạo sai sót khi tác giả quên chỉ định phương thức cho biểu mẫu có dữ liệu nhạy cảm.

```html
<!-- Mặc định là GET: không nên để thiếu method cho thao tác đăng ký -->
<form action="/dang-ky">
  <label for="email">Email</label>
  <input id="email" name="email" type="email">
  <button type="submit">Gửi</button>
</form>
```

Nên viết rõ:

```html
<form action="/dang-ky" method="post">
  <!-- Các trường đăng ký -->
</form>
```

`action` xác định URL đích nhận yêu cầu. Nếu không cung cấp `action`, form có thể gửi về URL tài liệu hiện tại theo quy tắc của HTML. Dù điều đó đôi khi hữu ích, với biểu mẫu của một bài học nên chỉ định đích rõ ràng để người đọc hiểu hành vi.

### `method="dialog"` không phải một phương thức HTTP

HTML còn có cơ chế `method="dialog"` dùng với biểu mẫu trong một hộp thoại `<dialog>` để đóng hộp thoại theo hành vi thích hợp. Đây **không phải** yêu cầu GET hay POST gửi tới máy chủ.

```html
<dialog id="hop-thoai">
  <form method="dialog">
    <p>Bạn đã xem thông tin trợ giúp.</p>
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

Trong bài này, trọng tâm là các biểu mẫu gửi dữ liệu qua HTTP. Không nhầm `dialog` với phương thức truyền dữ liệu cho máy chủ.

## 16. Nhiều nút gửi và thuộc tính ghi đè

Một form có thể có nhiều nút gửi. HTML hỗ trợ các thuộc tính trên nút như `formaction`, `formmethod` và `formenctype` để ghi đè cấu hình của form cho một lần gửi cụ thể.

Ví dụ một form có hai cách xử lý POST:

```html
<form action="/bai-viet/luu" method="post">
  <label for="tieu-de">Tiêu đề bài viết</label>
  <input id="tieu-de"
         name="title"
         required>

  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung" name="body" rows="6" required></textarea>

  <button type="submit"
          name="intent"
          value="draft">
    Lưu bản nháp
  </button>

  <button type="submit"
          name="intent"
          value="publish">
    Gửi yêu cầu xuất bản
  </button>
</form>
```

Ở đây cả hai nút đều dùng POST. Máy chủ có thể xem `intent` để xác định yêu cầu cần xử lý; vẫn phải **kiểm tra quyền và trạng thái xuất bản**. Không chỉ dựa vào `intent="publish"` để cho phép bất kỳ ai xuất bản.

Ví dụ ghi đè đích:

```html
<form action="/bai-viet/luu" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <button type="submit">Lưu</button>
  <button type="submit" formaction="/bai-viet/gui-duyet">
    Gửi duyệt
  </button>
</form>
```

`formaction` đổi endpoint cho nút được kích hoạt. `formmethod` có thể đổi phương thức, nhưng **cẩn trọng không tạo nút GET gửi một form chứa mật khẩu hoặc dữ liệu nhạy cảm**. Nếu có hai nhiệm vụ hoàn toàn khác nhau, đôi khi hai form riêng sẽ rõ ràng và an toàn hơn.

## 17. Tải chậm, gửi thất bại và thiết kế không phụ thuộc JavaScript

Một biểu mẫu HTML gốc có thể hoạt động khi JavaScript không tải:

```html
<form action="/phan-hoi" method="post">
  <label for="phan-hoi">Ý kiến của bạn</label>
  <textarea id="phan-hoi"
            name="message"
            rows="4"
            required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Trình duyệt vẫn có thể thu thập các trường và gửi POST tới endpoint. Phía máy chủ cần trả về HTML có ý nghĩa cho thành công hoặc lỗi. Điều này là **progressive enhancement**: HTML cơ bản hoạt động trước; JavaScript, nếu có, chỉ nâng cấp trải nghiệm.

### Tránh trạng thái “đang gửi” gây hiểu nhầm

Nếu ứng dụng dùng JavaScript để hiển thị spinner, không được thông báo “Đã gửi thành công” chỉ vì người dùng bấm nút. Cần đợi phản hồi thực của máy chủ và phân biệt:

- Đang gửi.
- Thành công.
- Không hợp lệ.
- Lỗi kết nối.
- Kết quả không rõ ràng (ví dụ mất kết nối sau khi máy chủ có thể đã nhận request).

Trường hợp kết quả không rõ ràng cần **cơ chế tra cứu trạng thái** hoặc chống gửi trùng cho thao tác quan trọng. Đừng chỉ khuyên người dùng bấm lại vô hạn khi mỗi lần bấm có thể tạo một đơn hàng mới.

### Nút submit và khả năng bàn phím

Dùng `<button type="submit">` thay vì một `div` có xử lý click. Nút HTML gốc có khả năng tương tác bàn phím, vai trò và cơ chế gửi form phù hợp. Giữ dấu hiệu focus rõ, tên nút diễn đạt kết quả, và sử dụng `label` cho trường nhập.

## 18. Các tình huống chọn GET hay POST

| Yêu cầu | Phương thức khuyến nghị | Giải thích |
| --- | --- | --- |
| Tìm kiếm tài liệu theo từ khóa | GET | Truy vấn không đổi dữ liệu; URL có thể chia sẻ. |
| Lọc bài theo chủ đề | GET | Bộ lọc phù hợp với query string. |
| Chuyển tới trang kết quả số 3 | GET | Chỉ đọc trang khác của tập kết quả. |
| Xem chi tiết bài viết | GET | Truy xuất tài nguyên. |
| Gửi biểu mẫu liên hệ | POST | Gửi nội dung cho máy chủ xử lý. |
| Tạo tài khoản | POST | Có thể tạo dữ liệu và phiên làm việc. |
| Đăng nhập | POST | Xử lý thông tin xác thực; không đặt mật khẩu trên URL. |
| Lưu thay đổi hồ sơ | POST | Yêu cầu cập nhật trạng thái. |
| Gửi bài tập | POST | Tạo hoặc thay đổi bài nộp. |
| Tải tệp lên | POST với `multipart/form-data` | Gửi nội dung tệp trong body. |
| Yêu cầu xóa bản ghi | POST trong form HTML, với bảo vệ phù hợp | Không dùng GET cho thao tác phá hủy. |
| Xem báo cáo theo khoảng ngày | GET nếu chỉ đọc | Các tham số chọn báo cáo có thể chia sẻ. |

**Ghi chú về API:** HTTP còn có các phương thức như PUT, PATCH, DELETE. Nhưng form HTML truyền thống không hỗ trợ trực tiếp các giá trị này cho thuộc tính `method` khi gửi theo cơ chế thông thường. Nếu ứng dụng chỉ dùng form HTML gốc để thay đổi/xóa, POST kết hợp định tuyến và kiểm tra máy chủ là lựa chọn phổ biến. API và JavaScript có thể dùng những phương thức khác theo thiết kế, nhưng không cần chuyển toàn bộ bài học cơ bản sang API để hiểu GET/POST.

## 19. Những lỗi thường gặp

### Lỗi 1: Dùng GET để xóa hoặc lưu dữ liệu

```html
<!-- Sai mục đích HTTP -->
<form action="/tai-khoan/xoa" method="get">
  <button type="submit">Xóa tài khoản</button>
</form>
```

**Sửa:** dùng POST cho yêu cầu thay đổi, kết hợp kiểm tra xác thực, phân quyền, bảo vệ CSRF và xác nhận cần thiết ở phía máy chủ.

### Lỗi 2: Đăng nhập nhưng quên `method="post"`

```html
<!-- Mặc định GET có thể đưa password vào query string -->
<form action="/dang-nhap">
  <input type="password" name="password">
  <button type="submit">Đăng nhập</button>
</form>
```

**Sửa:** chỉ định `method="post"`, dùng HTTPS, có nhãn cho trường và triển khai xác thực phù hợp. Không gửi thông tin xác thực trong URL.

### Lỗi 3: Dùng POST cho bộ lọc cần bookmark, không có URL kết quả

```html
<form action="/tai-lieu" method="post">
  <input name="q" value="html">
  <button type="submit">Tìm</button>
</form>
```

Nếu đây chỉ là tìm kiếm công khai, GET thường hợp hơn:

```html
<form action="/tai-lieu" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" value="html">
  <button type="submit">Tìm</button>
</form>
```

### Lỗi 4: Trường có `id` nhưng thiếu `name`

```html
<label for="q">Từ khóa</label>
<input id="q" value="html">
```

Điều khiển có nhãn nhưng không cung cấp tên dữ liệu. **Sửa:** thêm `name="q"`.

### Lỗi 5: Dùng `disabled` cho trường cần được gửi

```html
<!-- Trường disabled không được gửi -->
<input name="courseId" value="HTML-101" disabled>
```

Nếu mục đích là hiển thị giá trị không cho sửa **nhưng vẫn gửi**, `readonly` có thể phù hợp với loại input hỗ trợ:

```html
<input name="courseId" value="HTML-101" readonly>
```

Tuy nhiên, máy chủ vẫn phải xác định người dùng có quyền thao tác với khóa học đó, không tin vào `courseId` chỉ vì nó readonly hoặc hidden.

### Lỗi 6: Tải tệp bằng POST nhưng thiếu `multipart/form-data`

```html
<!-- Không phù hợp cho gửi tệp qua form thông thường -->
<form action="/upload" method="post">
  <input type="file" name="document">
  <button type="submit">Gửi</button>
</form>
```

**Sửa:** thêm `enctype="multipart/form-data"` và kiểm tra tệp ở máy chủ.

### Lỗi 7: Coi POST là bảo mật đủ

POST vẫn có thể bị gửi giả, bị lặp, chứa dữ liệu không hợp lệ hoặc bị đọc nếu kết nối không được bảo vệ. **Sửa:** HTTPS, xác thực, phân quyền, bảo vệ CSRF, kiểm tra dữ liệu, log an toàn và quản lý trùng.

### Lỗi 8: Cứ gặp lỗi mạng là gửi lại ngay

Yêu cầu POST có thể đã được máy chủ xử lý trước khi kết nối mất. Nếu hệ thống tạo bản ghi mỗi lần, gửi lại có thể gây trùng. **Sửa:** thiết kế idempotency hoặc cách kiểm tra trạng thái khi thao tác có tác động cao, và giải thích kết quả cho người dùng.

### Lỗi 9: Chỉ xử lý form bằng JavaScript, không có endpoint hữu ích

```html
<!-- Nếu JS không tải, nút không có hành vi gửi -->
<form>
  <input name="q">
  <button type="button" id="search">Tìm</button>
</form>
```

Nếu mục tiêu là tìm kiếm có thể hoạt động bằng HTML gốc, hãy dùng:

```html
<form action="/tai-lieu" method="get">
  <label for="search-q">Từ khóa</label>
  <input id="search-q" name="q">
  <button type="submit">Tìm</button>
</form>
```

## 20. Bài thực hành: chọn phương thức đúng cho trang khóa học

**Bối cảnh:** Một website khóa học HTML có hai tác vụ.

**Tác vụ A — Tìm bài học:**

- Người dùng nhập từ khóa `html`.
- Chọn chủ đề `forms`.
- Muốn lưu được đường dẫn kết quả để tiếp tục đọc sau.
- Không tạo hoặc sửa bản ghi trên máy chủ.

**Tác vụ B — Gửi yêu cầu tư vấn:**

- Người dùng nhập họ tên `Nguyễn An`.
- Nhập email `an@example.org`.
- Gửi một yêu cầu để máy chủ lưu và phản hồi.
- Dữ liệu không nên được đưa vào URL truy vấn do form tạo ra.

Đoạn HTML ban đầu cố tình chọn sai:

```html
<section>
  <h2>Tìm bài học</h2>
  <form action="/tai-lieu" method="post">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" value="html">

    <label for="chu-de">Chủ đề</label>
    <select id="chu-de" name="topic">
      <option value="forms" selected>Biểu mẫu</option>
      <option value="tables">Bảng</option>
    </select>

    <button type="submit">Tìm</button>
  </form>
</section>

<section>
  <h2>Yêu cầu tư vấn</h2>
  <form action="/tu-van" method="get">
    <label for="ten">Họ tên</label>
    <input id="ten" name="fullName" value="Nguyễn An">

    <label for="email">Email</label>
    <input id="email" name="email"
           value="an@example.org">

    <button type="submit">Gửi yêu cầu</button>
  </form>
</section>
```

**Yêu cầu:**

1. Chọn GET/POST phù hợp cho từng tác vụ, giải thích dựa trên **mục đích HTTP**.
2. Sửa `method` ở cả hai form.
3. Với tác vụ A, viết URL query dự kiến sau khi gửi; giải thích ý nghĩa của các cặp tên–giá trị.
4. Với tác vụ B, thêm loại input phù hợp cho email và thuộc tính `required` cho các trường cần điền.
5. Nêu tối thiểu **ba yêu cầu máy chủ** cần thực hiện cho form tư vấn.
6. Giải thích vì sao `method="post"` chưa đủ để bảo vệ dữ liệu hoặc ngăn gửi trùng.
7. Đề xuất một cách để người dùng xem trang kết quả sau POST mà không vô ý gửi lại yêu cầu khi làm mới.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

**Form GET cho tìm kiếm:**

```html
<section>
  <h2>Tìm bài học</h2>

  <form action="/tai-lieu" method="get" role="search">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" type="search" value="html">

    <label for="chu-de">Chủ đề</label>
    <select id="chu-de" name="topic">
      <option value="forms" selected>Biểu mẫu</option>
      <option value="tables">Bảng</option>
    </select>

    <button type="submit">Tìm</button>
  </form>
</section>
```

Một URL kết quả:

```text
/tai-lieu?q=html&topic=forms
```

- `q=html` là từ khóa.
- `topic=forms` là chủ đề có mã `forms`.
- Máy chủ phải đọc tham số và render đúng kết quả; người dùng có thể bookmark URL này.

**Form POST cho tư vấn:**

```html
<section>
  <h2>Yêu cầu tư vấn</h2>

  <form action="/tu-van" method="post">
    <label for="ten">Họ tên</label>
    <input id="ten"
           name="fullName"
           value="Nguyễn An"
           autocomplete="name"
           required>

    <label for="email">Email</label>
    <input id="email"
           name="email"
           type="email"
           value="an@example.org"
           autocomplete="email"
           required>

    <button type="submit">Gửi yêu cầu</button>
  </form>
</section>
```

Máy chủ cần tối thiểu: kiểm tra dữ liệu và độ dài; xử lý quyền/chống lạm dụng theo bối cảnh; chống CSRF khi có phiên dựa vào cookie; giới hạn và xử lý gửi trùng; trả kết quả trung thực, không làm lộ dữ liệu nhạy cảm. Nếu yêu cầu được lưu thành công, mẫu **POST/Redirect/GET** với `303 See Other` có thể chuyển sang trang trạng thái GET để tải lại an toàn hơn.

POST không tự mã hóa nội dung: phải sử dụng HTTPS và cơ chế bảo mật máy chủ. Không thể kết luận yêu cầu đã gửi thành công chỉ vì trình duyệt đã rời trang.

</details>

## 21. Tự kiểm tra nhanh

Đọc từng câu và xác định đúng hay sai:

1. Một biểu mẫu tìm kiếm công khai có thể dùng GET để URL kết quả mang từ khóa.
2. POST tự bảo đảm rằng dữ liệu được mã hóa, kể cả khi website dùng HTTP không có TLS.
3. `name` là thuộc tính quan trọng để đưa một giá trị điều khiển vào dữ liệu gửi.
4. `disabled` và `readonly` luôn có cùng tác động đối với dữ liệu được gửi.
5. Khi dùng `multipart/form-data`, trình duyệt giúp xây dựng cấu trúc gửi tệp cho form POST.
6. Yêu cầu GET phù hợp để thực hiện thao tác xóa đơn hàng.
7. Form POST có thể được gửi lại; ứng dụng cần tính đến khả năng xử lý trùng.
8. Sau POST thành công, chuyển tới trang kết quả bằng GET có thể giảm rủi ro gửi lại khi Reload.
9. Nếu trình duyệt cho phép kiểm tra `type="email"`, máy chủ có thể bỏ hết phần xác thực dữ liệu.
10. Form HTML với `button type="submit"` và endpoint phù hợp có thể hoạt động ngay cả khi JavaScript không chạy.

**Đáp án:** 1 đúng; 2 sai; 3 đúng; 4 sai; 5 đúng; 6 sai; 7 đúng; 8 đúng; 9 sai; 10 đúng.

## 22. Danh sách kiểm tra triển khai

- [ ] Tôi đã xác định thao tác là **đọc/truy vấn** hay **tạo/sửa/xóa/gửi xử lý** trước khi chọn method?
- [ ] Form tìm kiếm hoặc lọc dùng GET khi trạng thái cần có URL có thể chia sẻ?
- [ ] Form tạo/sửa/xóa hoặc tải tệp dùng POST hay quy trình HTTP phù hợp, không biến GET thành thao tác phá hủy?
- [ ] `action` trỏ tới endpoint thật, `method` được ghi rõ?
- [ ] Mỗi trường cần gửi có `name` và nhãn `label` đúng?
- [ ] Các nhóm radio/checkbox có cấu trúc và hướng dẫn rõ nghĩa?
- [ ] Tôi hiểu trường `disabled` không được gửi và `readonly` không phải bảo vệ ở máy chủ?
- [ ] Nếu có tệp, form dùng `multipart/form-data` và máy chủ kiểm tra nội dung/giới hạn?
- [ ] Tôi tránh đưa mật khẩu, token hay dữ liệu nhạy cảm lên URL?
- [ ] HTTPS được dùng khi truyền dữ liệu cần bảo vệ?
- [ ] Máy chủ kiểm tra dữ liệu, quyền và chống CSRF theo mô hình xác thực?
- [ ] Với POST có tác động quan trọng, hệ thống xử lý gửi trùng hoặc có cơ chế truy vấn trạng thái?
- [ ] Sau POST thành công, tôi đã xem xét PRG và trang kết quả có ý nghĩa?
- [ ] Trường lỗi có thông báo rõ ràng và có thể dùng bằng bàn phím/công nghệ hỗ trợ?
- [ ] Nếu JavaScript hoặc CSS lỗi, form HTML vẫn có thể gửi đến endpoint và nhận phản hồi hữu ích?
- [ ] Tôi đã thử quan sát Network để xác minh GET đưa dữ liệu vào URL, POST gửi trong body theo cấu hình form?

## 23. Ghi nhớ

- **GET** dùng cho yêu cầu **đọc hoặc truy xuất**, phù hợp với tìm kiếm, lọc và phân trang; dữ liệu biểu mẫu thường nằm ở **query string** nên thuận tiện để bookmark và chia sẻ.
- **POST** dùng để **gửi dữ liệu cho máy chủ xử lý**, thường phù hợp với tạo, thay đổi, đăng ký, lưu hồ sơ và tải tệp lên; dữ liệu biểu mẫu được gửi trong **request body** theo mã hóa tương ứng.
- Chọn phương thức theo **mục đích thao tác và ngữ nghĩa HTTP**, không chỉ theo chuyện có nhìn thấy dữ liệu trong URL hay không.
- `action` xác định đích, `method` xác định cách gửi, `name` định danh giá trị; `label`, `fieldset` và `button type="submit"` giúp biểu mẫu có ngữ nghĩa và dễ tiếp cận.
- `POST` **không tự mã hóa dữ liệu, không tự ngăn CSRF, không tự xác thực quyền và không tự chống gửi trùng**. Phải dùng HTTPS cùng các biện pháp phía máy chủ phù hợp.
- Tải tệp bằng form cần `method="post"` và `enctype="multipart/form-data"`, đồng thời kiểm tra tệp phía máy chủ.
- Mẫu **POST/Redirect/GET** có thể giúp trang kết quả được làm mới bằng GET mà không vô ý gửi lại POST.
- HTML có thể cung cấp hành vi gửi form cốt lõi **không phụ thuộc JavaScript**; CSS/JS nên nâng cấp trải nghiệm chứ không làm mất chức năng khi tải chậm hoặc gặp lỗi.

**Tài liệu tham khảo:** [HTML Living Standard – Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm), [HTML Living Standard – The form element](https://html.spec.whatwg.org/multipage/forms.html#the-form-element), [MDN – form element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form), [MDN – HTTP GET method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/GET), [MDN – HTTP POST method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/POST), [MDN – Safe HTTP methods](https://developer.mozilla.org/en-US/docs/Glossary/Safe/HTTP), [OWASP – CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
