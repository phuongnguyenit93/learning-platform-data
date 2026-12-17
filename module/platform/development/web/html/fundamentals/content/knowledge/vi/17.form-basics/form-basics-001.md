# `form`, `action`, `method` và vòng đời gửi dữ liệu

> **Chương:** Nền tảng biểu mẫu  
> **Trọng tâm:** Hiểu phần tử `<form>` như một cơ chế HTML để thu thập, kiểm tra và gửi dữ liệu từ người dùng. Biết xác định đích gửi qua `action`, cách gửi qua `method` và những bước từ lúc người dùng nhập thông tin đến khi trang nhận kết quả từ máy chủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích trách nhiệm của `<form>`, `action`, `method` và các điều khiển biểu mẫu.
2. Tạo biểu mẫu tìm kiếm bằng GET và biểu mẫu đăng ký bằng POST, dùng URL minh họa và tên trường phù hợp.
3. Mô tả vòng đời gửi dữ liệu: nhập liệu → kiểm tra ràng buộc → xác định nút gửi → tạo tập dữ liệu → mã hóa → gửi yêu cầu → nhận phản hồi.
4. Phân biệt `name` với `id`, hiểu vì sao trường có `name` mới thường được đưa vào tập dữ liệu gửi.
5. Giải thích vai trò của `enctype`, `submit`, `reset`, `required`, `disabled`, `readonly` và các thuộc tính ghi đè trên nút gửi.
6. Nhận biết giới hạn của kiểm tra dữ liệu phía trình duyệt và trách nhiệm của máy chủ về xác thực, lưu trữ, phản hồi, bảo mật.
7. Thiết kế biểu mẫu dễ tiếp cận, còn dùng được khi CSS hoặc JavaScript tải chậm hay gặp lỗi.
8. Tự kiểm tra kết quả gửi bằng DevTools, sửa lỗi cú pháp và thực hành luồng gửi có phản hồi thành công hoặc thất bại.

## 1. Biểu mẫu HTML làm nhiệm vụ gì?

Một website học HTML có thể cần hai chức năng:

- **Tìm kiếm bài học:** người dùng nhập từ khóa; trang mở danh sách kết quả tương ứng.
- **Đăng ký nhận tài liệu:** người dùng nhập tên và email; hệ thống tiếp nhận dữ liệu và thông báo kết quả.

Cả hai đều có thể dùng `<form>`, nhưng **mục đích và yêu cầu truyền dữ liệu khác nhau**.

Ví dụ tối giản:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search">
  <button type="submit">Tìm bài học</button>
</form>
~~~

Phân tích:

| Thành phần | Ý nghĩa |
| --- | --- |
| `<form>` | Tạo phạm vi biểu mẫu và liên hệ các điều khiển để gửi dữ liệu. |
| `action="/tim-kiem"` | URL đích mà trình duyệt gửi biểu mẫu đến. |
| `method="get"` | Chọn phương thức gửi theo cơ chế biểu mẫu GET. |
| `<label for="tu-khoa">` | Cung cấp tên dễ hiểu cho ô nhập có `id="tu-khoa"`. |
| `<input name="q">` | Điều khiển chứa giá trị tìm kiếm, được biểu diễn bởi tên trường `q` khi gửi. |
| `<button type="submit">` | Nút yêu cầu trình duyệt gửi biểu mẫu. |

Nếu người dùng nhập `html co ban` rồi kích hoạt nút, trình duyệt có thể điều hướng tới URL tương tự:

~~~text
/tim-kiem?q=html+co+ban
~~~

Đây là kết quả của cơ chế gửi biểu mẫu GET thông thường. **Máy chủ phải có chức năng xử lý đường dẫn `/tim-kiem`** để trả về kết quả thực. Bản thân HTML không tìm kiếm cơ sở dữ liệu, không lưu email và không tự tạo thông báo thành công.

### 1.1. Ba lớp trách nhiệm

| Lớp | Thường chịu trách nhiệm |
| --- | --- |
| **HTML** | Cấu trúc, tên trường, nhãn, ràng buộc đầu vào cơ bản, đích và cách gửi. |
| **Trình duyệt** | Phân tích DOM, cho nhập liệu, kiểm tra ràng buộc, xây dựng yêu cầu và điều hướng/nhận phản hồi. |
| **Máy chủ** | Phân tích dữ liệu nhận, kiểm tra và phân quyền, áp dụng quy tắc nghiệp vụ, lưu/tra cứu dữ liệu, trả kết quả. |

JavaScript **có thể** tăng cường trải nghiệm ở lớp trình duyệt, nhưng không bắt buộc để một biểu mẫu HTML cơ bản có thể gửi yêu cầu tới máy chủ.

## 2. `<form>` xác định phạm vi biểu mẫu

Phần tử `<form>` chứa nội dung biểu mẫu, bao gồm điều khiển, nhãn và thông tin giải thích. Phần tử này không phải một hình chữ nhật chỉ dùng cho CSS; nó có **hành vi gửi dữ liệu** theo chuẩn HTML.

~~~html
<main>
  <h1>Đăng ký nhận tài liệu HTML</h1>

  <form action="/dang-ky" method="post">
    <p>Điền thông tin để nhận tài liệu học tập.</p>

    <div>
      <label for="ho-ten">Họ và tên</label>
      <input
        id="ho-ten"
        name="hoTen"
        type="text"
        autocomplete="name"
        required>
    </div>

    <div>
      <label for="email">Email</label>
      <input
        id="email"
        name="email"
        type="email"
        autocomplete="email"
        required>
    </div>

    <button type="submit">Gửi đăng ký</button>
  </form>
</main>
~~~

Các đoạn `<p>`, `<div>` và `<label>` giúp người dùng hiểu và bố trí nội dung; hai `<input>` nhận dữ liệu; nút `submit` kích hoạt quá trình gửi.

**Không lồng một `<form>` bên trong một `<form>` khác.** HTML không cho phép biểu mẫu lồng nhau; trình phân tích cú pháp có thể sửa DOM khiến điều khiển thuộc biểu mẫu khác với dự kiến.

Nếu có hai nghiệp vụ độc lập (ví dụ tìm kiếm và đăng ký) trên cùng trang, hãy dùng **hai biểu mẫu riêng biệt**:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tim">Tìm bài học</label>
  <input id="tim" name="q" type="search">
  <button type="submit">Tìm</button>
</form>

<form action="/dang-ky" method="post">
  <label for="email-dang-ky">Email đăng ký</label>
  <input id="email-dang-ky" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Hai biểu mẫu có URL đích và mục đích xử lý riêng. Không nên dùng cùng một biểu mẫu lớn rồi cố suy đoán người dùng đang muốn làm thao tác nào nếu có thể phân chia rõ ngay trong HTML.

### 2.1. Có thể liên kết điều khiển nằm ngoài `<form>` không?

Một số điều khiển hỗ trợ thuộc tính `form` trỏ tới `id` của biểu mẫu. Ví dụ:

~~~html
<form id="dang-ky-tai-lieu" action="/dang-ky" method="post">
  <label for="email-ngoai">Email</label>
  <input id="email-ngoai" name="email" type="email" required>
</form>

<button type="submit" form="dang-ky-tai-lieu">
  Gửi đăng ký
</button>
~~~

Nút nằm ngoài phần tử `<form>` trong DOM nhưng được liên kết với biểu mẫu qua `form="dang-ky-tai-lieu"`. Điều này hữu ích với một số bố cục phức tạp. Khi mới học, **ưu tiên đặt điều khiển ngay trong biểu mẫu** để dễ theo dõi quan hệ.

## 3. Thuộc tính `action`: gửi đến URL nào?

`action` xác định URL đích khi người dùng gửi biểu mẫu theo cách thông thường.

~~~html
<form action="/dang-ky" method="post">
  ...
</form>
~~~

Đích có thể viết bằng:

| Giá trị | Cách hiểu |
| --- | --- |
| `/dang-ky` | Đường dẫn từ gốc của website hiện tại. |
| `xu-ly.html` | Đường dẫn tương đối, được phân giải theo URL cơ sở của tài liệu. |
| `https://example.org/submit` | URL tuyệt đối, chỉ rõ scheme và host. |

Nếu không khai báo `action`, hành vi gửi biểu mẫu thông thường sử dụng URL của tài liệu hiện tại (chịu các quy tắc URL và biểu mẫu liên quan). Việc thiếu `action` không có nghĩa “không gửi dữ liệu”; nếu trang không có xử lý tương ứng, người dùng vẫn có thể nhận trang lỗi hoặc một kết quả không mong muốn.

### 3.1. `action` không phải một tên hàm JavaScript

~~~html
<!-- Sai ý định nếu mong gọi một hàm JavaScript tên xuLyForm. -->
<form action="xuLyForm" method="post">
  ...
</form>
~~~

Giá trị trên được hiểu như một **đường dẫn URL tương đối**, không phải lời gọi một hàm tên `xuLyForm`.

Nếu cần xử lý ở máy chủ, dùng URL mà máy chủ thực sự cung cấp. Nếu cần hành vi JavaScript, đăng ký sự kiện `submit` để **bổ sung** hoặc có chủ đích thay đổi quá trình gửi, nhưng vẫn giữ nguyên tắc có phương án dự phòng cho chức năng thiết yếu.

### 3.2. URL minh họa cần có dịch vụ xử lý thật

Các đường dẫn như `/dang-ky`, `/tim-kiem` trong bài là ví dụ cú pháp. Chúng **không tự hoạt động** khi mở tệp HTML độc lập bằng `file://` hoặc khi máy chủ chưa triển khai endpoint tương ứng.

Để kiểm thử vòng đời hoàn chỉnh, cần một máy chủ có tuyến xử lý phù hợp, ví dụ nhận GET tại `/tim-kiem` và POST tại `/dang-ky`, kiểm tra trường dữ liệu rồi trả phản hồi.

## 4. Thuộc tính `method`: GET, POST và trường hợp đặc biệt

Với biểu mẫu HTML thường dùng để làm việc với máy chủ qua HTTP(S), hai phương thức phổ biến là **GET** và **POST**.

### 4.1. `method="get"`: dữ liệu thường xuất hiện trong URL

~~~html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm bài học</label>
  <input id="q" name="q" type="search" value="HTML co ban">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Khi gửi, trình duyệt thường tạo URL theo dạng:

~~~text
/tim-kiem?q=HTML+co+ban
~~~

Dữ liệu biểu mẫu được mã hóa vào phần truy vấn của URL. Dấu cách thường trở thành ký tự `+` trong cơ chế `application/x-www-form-urlencoded`.

**GET phù hợp khi thao tác chủ yếu nhằm truy xuất thông tin**, không tạo thay đổi nghiệp vụ quan trọng, ví dụ tìm kiếm, lọc hoặc phân trang.

Ưu điểm:

- Người dùng có thể sao chép hoặc chia sẻ URL có điều kiện tìm kiếm.
- Có thể đánh dấu trang (*bookmark*) hoặc sử dụng lịch sử trình duyệt.
- Phù hợp với các yêu cầu đọc dữ liệu được thiết kế theo ngữ nghĩa HTTP.

Hạn chế:

- Giá trị truy vấn có thể xuất hiện trong thanh địa chỉ, lịch sử, nhật ký hệ thống và những nơi URL được ghi lại.
- URL có giới hạn kích thước theo trình duyệt/hạ tầng; không phù hợp cho dữ liệu lớn hoặc tải tệp.
- **Không dùng GET để gửi mật khẩu, mã truy cập hay dữ liệu nhạy cảm không nên hiện trong URL.**

### 4.2. `method="post"`: gửi dữ liệu trong phần thân yêu cầu

~~~html
<form action="/dang-ky" method="post">
  <label for="ten-hoc-vien">Họ tên</label>
  <input id="ten-hoc-vien" name="hoTen" required>

  <label for="thu-dien-tu">Email</label>
  <input id="thu-dien-tu" name="email" type="email" required>

  <button type="submit">Đăng ký</button>
</form>
~~~

Với cách mã hóa mặc định, trình duyệt có thể gửi yêu cầu có nội dung khái quát:

~~~http
POST /dang-ky HTTP/1.1
Host: example.org
Content-Type: application/x-www-form-urlencoded

hoTen=Lan&email=lan%40example.org
~~~

Đây là **ví dụ minh họa cấu trúc yêu cầu**, không phải bản ghi đầy đủ mọi header và byte của một yêu cầu thực tế. Dữ liệu xuất hiện trong phần thân yêu cầu (*request body*) thay vì trực tiếp trong query URL.

**POST không đồng nghĩa với mã hóa hoặc bảo mật.** Nếu dùng HTTP không có TLS, dữ liệu vẫn có thể bị quan sát trên đường truyền. Với biểu mẫu gửi thông tin cá nhân, dùng HTTPS và các biện pháp bảo vệ khác là cần thiết.

POST thường phù hợp với thao tác gửi dữ liệu để hệ thống xử lý hoặc thay đổi trạng thái, chẳng hạn đăng ký, tạo bản ghi, gửi yêu cầu hỗ trợ. Máy chủ vẫn phải xác định rõ quyền truy cập và tính hợp lệ của thao tác.

### 4.3. So sánh GET và POST

| Tiêu chí | GET | POST |
| --- | --- | --- |
| Vị trí dữ liệu biểu mẫu mặc định | Query của URL | Phần thân yêu cầu |
| Tình huống điển hình | Tìm kiếm, lọc, mở kết quả | Gửi đăng ký, tạo yêu cầu, thay đổi dữ liệu |
| URL kết quả có thể chia sẻ tiêu chí nhập không? | Thường có | Không tự biểu diễn dữ liệu body trong URL |
| Có phù hợp với dữ liệu nhạy cảm không? | Không nên đặt trong query | Tốt hơn về việc tránh hiển thị trên URL, nhưng vẫn cần HTTPS và bảo mật máy chủ |
| Có nên tạo thay đổi trạng thái quan trọng không? | Không | Thường có thể, nếu máy chủ thiết kế đúng |
| Có hỗ trợ tải tệp từ biểu mẫu HTML thông thường? | Không phù hợp | Dùng POST với `multipart/form-data` khi cần |

**Quy tắc chọn nhanh:** nếu người dùng chỉ muốn **xem một kết quả có thể liên kết lại**, cân nhắc GET. Nếu người dùng muốn **gửi dữ liệu để hệ thống xử lý/lưu/thay đổi**, cân nhắc POST. Không chọn POST chỉ vì nghĩ dữ liệu sẽ tự an toàn.

### 4.4. Giá trị mặc định và `method="dialog"`

Nếu bỏ `method`, phương thức gửi biểu mẫu HTTP thông thường mặc định là **GET**:

~~~html
<form action="/tim-kiem">
  <input name="q" aria-label="Từ khóa">
  <button type="submit">Tìm</button>
</form>
~~~

Ngoài GET và POST, HTML có `method="dialog"` dùng trong ngữ cảnh `<dialog>`:

~~~html
<dialog id="xac-nhan">
  <form method="dialog">
    <p>Bạn có muốn đóng cửa sổ này không?</p>
    <button type="submit" value="dong">Đóng</button>
  </form>
</dialog>
~~~

Khi biểu mẫu `method="dialog"` được gửi trong hộp thoại phù hợp, nó có thể đóng dialog và cập nhật trạng thái liên quan, **không tạo yêu cầu gửi dữ liệu HTTP tới máy chủ như GET/POST**. Muốn thử tương tác thật, dialog cần được mở bằng cơ chế thích hợp, chẳng hạn `showModal()` qua JavaScript hoặc các tính năng HTML liên quan được trình duyệt hỗ trợ.

Không dùng `method="put"` hoặc `method="delete"` với kỳ vọng biểu mẫu HTML chuẩn sẽ tự phát yêu cầu HTTP PUT/DELETE. Tập giá trị được HTML hỗ trợ trực tiếp cho `method` không bao gồm các phương thức đó; nếu ứng dụng cần API PUT/DELETE, cần thiết kế lớp xử lý riêng.

## 5. `name` quyết định tên trường khi gửi, `id` giúp liên kết với nhãn

Đây là một trong những nhầm lẫn phổ biến nhất với biểu mẫu:

~~~html
<label for="email">Email</label>
<input id="email" name="emailLienHe" type="email">
~~~

- `id="email"` định danh phần tử trong tài liệu; `<label for="email">` dùng `id` này để liên kết nhãn với ô nhập.
- `name="emailLienHe"` tạo **tên của dữ liệu gửi**.
- `type="email"` gợi ý kiểu đầu vào và kích hoạt ràng buộc định dạng email phù hợp.

Nếu ô nhập có giá trị `lan@example.org`, phần dữ liệu tương ứng thường là:

~~~text
emailLienHe=lan%40example.org
~~~

**Có `id` mà không có `name` thường không đủ để dữ liệu trường xuất hiện khi gửi.**

~~~html
<!-- Có nhãn hợp lệ nhưng thiếu name để gửi dữ liệu. -->
<label for="ho">Họ tên</label>
<input id="ho" value="Lan">
~~~

Một biểu mẫu chứa điều khiển trên có thể điều hướng khi gửi, nhưng giá trị `Lan` không tự trở thành cặp dữ liệu có tên. Muốn gửi, thêm `name` phù hợp:

~~~html
<label for="ho">Họ tên</label>
<input id="ho" name="hoTen" value="Lan">
~~~

### 5.1. Các điều khiển được đưa vào tập dữ liệu như thế nào?

Trình duyệt xây dựng tập các mục dữ liệu biểu mẫu dựa trên điều khiển có **form owner** phù hợp, trạng thái được phép gửi và những quy tắc riêng theo loại điều khiển.

| Điều khiển / trạng thái | Hành vi gửi thường gặp |
| --- | --- |
| `<input name="hoTen" value="Lan">` | Gửi cặp `hoTen=Lan`. |
| `<input id="hoTen" value="Lan">` không có `name` | Không tạo mục dữ liệu mang tên trường từ điều khiển này. |
| `<input type="checkbox" name="dongY" value="yes" checked>` | Gửi `dongY=yes` khi được chọn. |
| Checkbox chưa chọn | Không gửi mục dữ liệu cho checkbox đó. |
| Checkbox được chọn nhưng không có `value` | Thường gửi giá trị mặc định `on`. |
| `<input disabled name="ma" value="A1">` | Không gửi giá trị của điều khiển bị disabled. |
| `<input readonly name="ma" value="A1">` trên loại input hỗ trợ readonly | Thường vẫn được gửi nếu không bị disabled. |
| `<input type="hidden" name="khoaHoc" value="HTML">` | Thường được gửi, dù không hiển thị như ô nhập. |
| `<textarea name="ghiChu">...` | Gửi nội dung văn bản theo quy tắc biểu mẫu. |
| `<button type="button">` | Không kích hoạt gửi chỉ vì được nhấn. |

Đừng nhầm `hidden` (không hiển thị) với `disabled` (vô hiệu hóa điều khiển). Một trường không nhìn thấy không tự động bị loại khỏi tập dữ liệu gửi.

### 5.2. Checkbox và radio

~~~html
<fieldset>
  <legend>Hình thức nhận tài liệu</legend>

  <label>
    <input type="radio" name="dinhDang" value="pdf" checked>
    PDF
  </label>
  <label>
    <input type="radio" name="dinhDang" value="html">
    HTML
  </label>
</fieldset>

<label>
  <input type="checkbox" name="nhanTin" value="yes">
  Tôi muốn nhận thông tin khóa học qua email
</label>
~~~

Hai radio có **cùng `name="dinhDang"`** nên thuộc một nhóm lựa chọn; khi gửi, radio được chọn cung cấp giá trị tương ứng. Checkbox `nhanTin` chỉ xuất hiện trong dữ liệu nếu đang được chọn. Máy chủ không được hiểu “không có trường” là đã nhận được sự đồng ý.

Với nhiều checkbox cùng tên, tập dữ liệu có thể chứa **nhiều mục trùng tên**. Máy chủ phải biết cách đọc nhiều giá trị; không thể mặc định chỉ có một giá trị cho mọi tên trường.

### 5.3. Danh sách chọn

~~~html
<label for="cap-do">Trình độ HTML</label>
<select id="cap-do" name="capDo">
  <option value="co-ban">Cơ bản</option>
  <option value="trung-cap">Trung cấp</option>
</select>
~~~

`<select>` là điều khiển biểu mẫu; `<option>` cung cấp lựa chọn; `value` định nghĩa dữ liệu gửi cho phương án được chọn. Không cần dùng JavaScript chỉ để tạo một danh sách chọn cơ bản.

## 6. Vòng đời gửi dữ liệu của biểu mẫu

Hãy xem một lần gửi POST thông thường theo các giai đoạn:

~~~text
Người dùng mở trang HTML
          |
          v
Trình duyệt tạo DOM và hiển thị form
          |
          v
Người dùng nhập hoặc chọn dữ liệu
          |
          v
Kích hoạt nút submit / hành vi gửi phù hợp
          |
          v
Kiểm tra ràng buộc của trình duyệt (nếu áp dụng)
          |
     +----+-----+
     |          |
   Không hợp lệ  Hợp lệ
     |          |
  Báo lỗi        v
  và không    Xác định form, submitter và tập dữ liệu gửi
  gửi bình       |
  thường        v
             Mã hóa và tạo yêu cầu theo action/method/enctype
                |
                v
          Máy chủ xử lý (nếu gửi qua HTTP)
                |
                v
          Phản hồi: kết quả, lỗi hoặc chuyển hướng
                |
                v
          Trình duyệt trình bày kết quả / điều hướng
~~~

Sơ đồ mô tả **luồng thường gặp**, không phải tất cả nhánh có thể của thuật toán HTML. Ví dụ `method="dialog"` không gửi yêu cầu HTTP, JavaScript có thể chủ đích can thiệp vào sự kiện, và các lỗi mạng có thể xảy ra trước khi nhận phản hồi.

### Bước 1 — Phân tích HTML thành DOM

Trình duyệt đọc mã nguồn, tạo phần tử `<form>`, các nhãn và điều khiển. Các giá trị thuộc tính `action`, `method`, `name`, `type` được lưu trong DOM.

Tài liệu có sẵn biểu mẫu như:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

có thể cung cấp cấu trúc và hành vi gửi ngay cả khi stylesheet hoặc script tăng cường không tải. Máy chủ vẫn phải có tuyến xử lý thực.

### Bước 2 — Người dùng điền thông tin

Người dùng có thể nhập bằng bàn phím, thao tác chọn, sử dụng tính năng tự điền hoặc công nghệ hỗ trợ. Tên nhãn, kiểu điều khiển và các ràng buộc giúp việc nhập dễ hiểu hơn.

Đây là lý do không nên dùng `placeholder` thay `<label>`. Placeholder có thể biến mất khi nhập, còn nhãn vẫn cho biết trường chứa thông tin gì.

### Bước 3 — Gửi biểu mẫu được yêu cầu

Thông thường việc gửi được kích hoạt bởi:

- Nhấn nút `<button type="submit">`.
- Nhấn điều khiển `<input type="submit">`.
- Một số hành vi gửi bằng phím Enter theo quy tắc biểu mẫu và loại điều khiển.
- JavaScript gọi `form.requestSubmit()` với các điều kiện phù hợp.

Không nên coi mọi trường hợp nhấn Enter đều có cùng một hành vi trên mọi cấu trúc biểu mẫu. Thiết kế nút gửi có tên rõ và kiểm thử thực tế.

### Bước 4 — Kiểm tra tính hợp lệ ở trình duyệt

Nếu biểu mẫu có các ràng buộc HTML được áp dụng, trình duyệt kiểm tra chúng trước khi gửi bình thường:

~~~html
<input type="email" name="email" required>
~~~

Điều kiện này có thể ngăn gửi khi ô trống hoặc văn bản không phù hợp với dạng địa chỉ email cơ bản. Nếu không hợp lệ, trình duyệt có thể hiển thị thông báo và đưa focus đến trường liên quan.

**Không được coi kiểm tra của trình duyệt là kiểm tra bảo mật.** Người dùng hoặc một chương trình khác có thể gửi yêu cầu trực tiếp mà không đi qua UI HTML. Máy chủ phải kiểm tra lại tất cả dữ liệu.

### Bước 5 — Xác định dữ liệu gửi và mã hóa

Trình duyệt tìm các điều khiển thuộc biểu mẫu, xét trạng thái và tên trường, rồi tạo tập các mục dữ liệu. Với cách mã hóa mặc định cho GET/POST, các ký tự đặc biệt trong tên và giá trị được mã hóa theo quy tắc biểu mẫu, ví dụ dấu cách thành `+`, ký tự `@` thành `%40`.

### Bước 6 — Gửi yêu cầu đến đích

Trình duyệt tạo yêu cầu theo `method` và `action`. Với GET, dữ liệu thường nằm trong URL. Với POST mã hóa form thông thường, dữ liệu nằm trong body.

Trong trường hợp `multipart/form-data`, dữ liệu được chia thành các phần theo ranh giới do trình duyệt tạo, thích hợp cho tệp và nhiều loại trường.

### Bước 7 — Máy chủ xử lý

Máy chủ nhận dữ liệu, kiểm tra tính đầy đủ và hợp lệ, phân quyền, thực hiện nghiệp vụ và trả về phản hồi. Ví dụ:

- Yêu cầu tìm kiếm → trả trang kết quả tìm kiếm.
- Đăng ký hợp lệ → lưu đăng ký, trả trang hoặc chuyển hướng đến trang xác nhận.
- Email không hợp lệ theo quy tắc hệ thống → trả lại lỗi có thể hiểu được.

HTML **không thể bảo đảm** dữ liệu đã được lưu thành công chỉ vì người dùng nhấp nút gửi hoặc trình duyệt phát một request.

### Bước 8 — Nhận phản hồi hoặc xử lý lỗi

Trình duyệt có thể hiển thị tài liệu trả về, làm theo phản hồi chuyển hướng hoặc hiển thị lỗi mạng. Với một thao tác POST tạo bản ghi thành công, máy chủ thường có thể dùng mẫu **Post/Redirect/Get (PRG)**: xử lý POST xong rồi chuyển hướng người dùng sang trang GET thông báo kết quả.

~~~text
POST /dang-ky
     |
     v
Máy chủ xác minh và lưu đăng ký
     |
     v
303 See Other
Location: /dang-ky/thanh-cong
     |
     v
GET /dang-ky/thanh-cong
~~~

Mẫu PRG giúp người dùng tải lại trang xác nhận mà không vô tình gửi lại POST theo luồng điều hướng thông thường. Tuy nhiên, với các nghiệp vụ quan trọng, máy chủ vẫn cần cơ chế chống thao tác lặp và xử lý trùng dữ liệu phù hợp; PRG **không thay thế** các biện pháp đó.

## 7. Cách mã hóa biểu mẫu bằng `enctype`

Thuộc tính `enctype` chọn **kiểu mã hóa dữ liệu** cho việc gửi biểu mẫu POST.

| Giá trị | Tình huống sử dụng | Đặc điểm |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Biểu mẫu văn bản thông thường; mặc định phổ biến | Tên và giá trị được mã hóa thành chuỗi cặp dữ liệu. |
| `multipart/form-data` | Tải tệp hoặc gửi các phần dữ liệu có nội dung khác nhau | Dữ liệu được chia thành từng phần, có ranh giới phân tách. |
| `text/plain` | Chủ yếu cho tình huống thử nghiệm/chẩn đoán đặc biệt | Không nên chọn làm định dạng gửi thông thường của ứng dụng web. |

### 7.1. Gửi văn bản thông thường

~~~html
<form action="/dang-ky" method="post">
  <label for="email-1">Email</label>
  <input id="email-1" name="email" type="email">
  <button type="submit">Gửi</button>
</form>
~~~

Nếu không khai báo `enctype`, với POST thông thường, trình duyệt dùng `application/x-www-form-urlencoded`. Máy chủ phải biết cách đọc kiểu dữ liệu đó.

### 7.2. Tải tệp bằng `multipart/form-data`

~~~html
<form
  action="/nop-bai"
  method="post"
  enctype="multipart/form-data">

  <label for="ho-ten-nop">Tên học viên</label>
  <input id="ho-ten-nop" name="hoTen" required>

  <label for="bai-nop">Chọn tệp bài tập HTML</label>
  <input
    id="bai-nop"
    name="baiNop"
    type="file"
    accept=".html,text/html"
    required>

  <button type="submit">Nộp bài</button>
</form>
~~~

`method="post"` và `enctype="multipart/form-data"` là lựa chọn thông dụng để gửi dữ liệu tệp. Trình duyệt tự tạo ranh giới (*boundary*) của multipart; **không tự điền một header Content-Type không đầy đủ bằng JavaScript** nếu đang để trình duyệt tạo biểu mẫu multipart.

Thuộc tính `accept` giúp gợi ý kiểu tệp người dùng chọn, **không bảo đảm tệp thực sự an toàn hoặc đúng định dạng**. Máy chủ phải kiểm tra loại nội dung, kích thước, quyền truy cập và cách lưu tệp.

### 7.3. Khi nào cần cân nhắc dung lượng dữ liệu?

Một chuỗi tìm kiếm ngắn phù hợp với GET. Một tệp ảnh hoặc tệp HTML đính kèm cần phương án POST thích hợp. Nếu biểu mẫu gửi dữ liệu lớn, máy chủ và hạ tầng cần giới hạn kích thước yêu cầu, xử lý lỗi và phản hồi rõ ràng.

Đừng dùng GET để gửi toàn bộ văn bản dài chỉ vì thấy tiện sao chép URL. Các giới hạn thực tế của URL và quy định bảo mật có thể khiến cách đó không phù hợp.

## 8. Nút gửi, nút thường và nút đặt lại

Trong biểu mẫu, `<button>` **mặc định có thể mang hành vi submit** nếu không chỉ định `type` phù hợp. Đây là nguyên nhân của nhiều lỗi “bấm nút mở hướng dẫn mà form bị gửi”.

~~~html
<form action="/dang-ky" method="post">
  <label for="ma-hoc">Mã học viên</label>
  <input id="ma-hoc" name="maHocVien">

  <button type="submit">Gửi đăng ký</button>
  <button type="reset">Xóa thay đổi</button>
  <button type="button" id="mo-huong-dan">Xem hướng dẫn</button>
</form>
~~~

| Nút | Hành vi mặc định |
| --- | --- |
| `type="submit"` | Yêu cầu gửi biểu mẫu. |
| `type="reset"` | Đưa các điều khiển về giá trị mặc định của chúng, không phải tự gửi biểu mẫu. |
| `type="button"` | Không có hành vi gửi form mặc định; cần script nếu muốn tương tác riêng. |

Nút `reset` có thể khiến người dùng vô tình mất nội dung vừa nhập, vì vậy không nên thêm nó một cách máy móc vào mọi biểu mẫu.

### 8.1. Nhiều nút gửi với mục đích khác nhau

~~~html
<form action="/bai-viet" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="tieuDe" required>

  <button type="submit" name="hanhDong" value="luu-nhap">
    Lưu nháp
  </button>

  <button type="submit" name="hanhDong" value="dang">
    Đăng bài
  </button>
</form>
~~~

Nút **submitter** được dùng để gửi có thể đóng góp cặp dữ liệu riêng, ví dụ `hanhDong=luu-nhap` hoặc `hanhDong=dang`. Máy chủ phải xác minh quyền và trạng thái hợp lệ trước khi thực hiện thao tác tương ứng.

### 8.2. Nút gửi có thể ghi đè cấu hình biểu mẫu

HTML hỗ trợ một số thuộc tính trên nút submit để ghi đè thuộc tính của `<form>`:

| Trên nút gửi | Ghi đè hành vi của |
| --- | --- |
| `formaction` | `action` |
| `formmethod` | `method` |
| `formenctype` | `enctype` |
| `formtarget` | `target` |
| `formnovalidate` | Bỏ qua kiểm tra ràng buộc của biểu mẫu khi gửi qua nút đó |

~~~html
<form action="/dang-bai" method="post">
  <label for="noi-dung">Nội dung bài</label>
  <textarea id="noi-dung" name="noiDung" required></textarea>

  <button type="submit">Đăng bài</button>

  <button
    type="submit"
    formaction="/luu-nhap"
    formnovalidate>
    Lưu nháp
  </button>
</form>
~~~

Với nút “Lưu nháp”, thao tác gửi có thể đi tới `/luu-nhap` và bỏ qua các ràng buộc kiểm tra của trình duyệt trong lần gửi đó. Đây là **bỏ qua kiểm tra phía trình duyệt**, không phải cho phép máy chủ tiếp nhận dữ liệu tùy ý không cần xác minh.

## 9. Kiểm tra đầu vào: HTML hỗ trợ nhưng không thay thế máy chủ

Các thuộc tính thông dụng:

~~~html
<form action="/dang-ky" method="post">
  <label for="ten">Họ tên (bắt buộc)</label>
  <input id="ten" name="hoTen" required minlength="2" maxlength="80">

  <label for="email">Email (bắt buộc)</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Gửi</button>
</form>
~~~

| Thuộc tính | Vai trò |
| --- | --- |
| `required` | Yêu cầu có giá trị phù hợp trước khi gửi theo cơ chế kiểm tra thông thường. |
| `type="email"` | Áp dụng hành vi và kiểm tra định dạng email cơ bản; không xác minh hộp thư tồn tại. |
| `minlength` / `maxlength` | Đưa ra giới hạn độ dài theo quy tắc của kiểu điều khiển. |
| `min` / `max` / `step` | Hữu ích với một số đầu vào số/ngày/giờ. |
| `pattern` | Áp dụng một mẫu ký tự cho một số loại input hỗ trợ. |
| `novalidate` trên `<form>` | Bỏ qua kiểm tra ràng buộc tự động của trình duyệt khi gửi. |

### 9.1. Nếu dữ liệu không hợp lệ thì chuyện gì xảy ra?

Trong luồng gửi biểu mẫu thông thường, trình duyệt thực hiện kiểm tra ràng buộc **trước** khi phát sự kiện `submit`. Nếu có điều khiển không hợp lệ và không bỏ qua kiểm tra, biểu mẫu thường **không được gửi**, và sự kiện `submit` thông thường không diễn ra. Các điều khiển không hợp lệ có thể phát sự kiện `invalid` và trình duyệt cung cấp phản hồi cho người dùng.

Ví dụ, một ô `type="email" required` đang trống có thể bị trình duyệt yêu cầu điền trước khi gửi.

Không nên chỉ phụ thuộc thông báo mặc định. Với quy trình thực tế, đặc biệt khi máy chủ từ chối dữ liệu, cần thông báo lỗi **bằng văn bản dễ hiểu**, gắn với trường tương ứng và không làm người dùng mất nội dung vừa nhập.

### 9.2. Kiểm tra phía máy chủ là bắt buộc

Máy chủ cần kiểm tra lại:

- Các trường có mặt và đúng kiểu dự kiến hay không.
- Độ dài và định dạng có hợp lệ theo nghiệp vụ hay không.
- Người gửi có quyền thực hiện thao tác không.
- Dữ liệu có trùng lặp hoặc gây thay đổi trái phép không.
- Dữ liệu có thể được lưu, hiển thị hoặc xuất ra an toàn không.

Không được tin một giá trị chỉ vì biểu mẫu HTML đặt `readonly`, `hidden` hoặc có kiểm tra `required`. Những trạng thái này không ngăn người dùng hoặc chương trình bên ngoài tạo một HTTP request khác.

### 9.3. Thông báo lỗi nên dễ tiếp cận

~~~html
<div role="alert" id="loi-email">
  Email chưa được chấp nhận. Hãy kiểm tra lại địa chỉ.
</div>

<label for="email-sua">Email</label>
<input
  id="email-sua"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="loi-email"
  value="lan@example.org">
~~~

Ví dụ này biểu diễn **trạng thái đang có lỗi** do hệ thống đã xác định. Khi không có lỗi, không nên để thông báo và `aria-invalid="true"` tồn tại vô điều kiện. Trong trang thật, máy chủ hoặc JavaScript phải quyết định khi nào hiển thị lỗi và bảo đảm văn bản phản hồi chính xác.

Nếu máy chủ trả lại trang có lỗi, cố gắng giữ những giá trị không nhạy cảm người dùng đã nhập; tránh điền lại mật khẩu hoặc các dữ liệu nhạy cảm.

## 10. Vòng đời gửi với và không có JavaScript

### 10.1. Không có JavaScript

Với biểu mẫu:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tim-bai">Tìm bài học</label>
  <input id="tim-bai" name="q" type="search" required>
  <button type="submit">Tìm</button>
</form>
~~~

trình duyệt có thể thực hiện quy trình cơ bản từ nhập liệu đến gửi GET mà không cần script. CSS không tải thì biểu mẫu có thể trông đơn giản hơn, nhưng nhãn, ô nhập và nút vẫn có chức năng chuẩn.

Đây là nền tảng quan trọng để trang học HTML **vẫn hữu dụng khi tài nguyên tải chậm hoặc gặp lỗi**.

### 10.2. Dùng JavaScript để bổ sung, không phá hỏng hành vi mặc định

JavaScript có thể quan sát sự kiện `submit`:

~~~html
<form id="tim-kiem" action="/tim-kiem" method="get">
  <label for="q-js">Từ khóa</label>
  <input id="q-js" name="q" required>
  <button type="submit">Tìm kiếm</button>
</form>

<script>
  const form = document.getElementById("tim-kiem");

  form.addEventListener("submit", (event) => {
    // Quan sát lần gửi: không cản hành vi HTML mặc định.
    console.log("Biểu mẫu được gửi:", event.submitter);
  });
</script>
~~~

Hàm trên **không gọi `preventDefault()`**, nên biểu mẫu vẫn gửi theo cơ chế trình duyệt. Nếu script không tải, biểu mẫu vẫn hoạt động cơ bản.

### 10.3. Khi nào `preventDefault()` trở thành rủi ro?

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  // Nếu phần xử lý gửi dữ liệu phía dưới lỗi,
  // trình duyệt sẽ không tự quay lại cơ chế gửi form mặc định.
  guiBangJavaScript();
});
~~~

Khi gọi `event.preventDefault()`, mã đã chủ động chặn hành vi gửi mặc định. Nếu logic gọi API hoặc xử lý phản hồi bị lỗi, người dùng có thể **không biết dữ liệu đã gửi thành công hay chưa**.

Chỉ chặn mặc định khi có lý do rõ ràng và đã triển khai đầy đủ:

- Hiển thị trạng thái đang gửi và kết quả hoặc lỗi.
- Ngăn gửi lặp không chủ ý theo cách phù hợp.
- Xử lý mất mạng, timeout và lỗi từ máy chủ.
- Giữ phản hồi dễ hiểu với người dùng bàn phím và công nghệ hỗ trợ.
- Có cơ chế dự phòng hoặc lối khôi phục nếu JavaScript không khả dụng.

### 10.4. `requestSubmit()` khác `submit()`

Với mã điều khiển một biểu mẫu qua DOM:

~~~js
const form = document.querySelector("form");

// Hành vi gần với kích hoạt nút gửi:
form.requestSubmit();
~~~

`requestSubmit()` đi qua cơ chế gửi biểu mẫu chuẩn, bao gồm kiểm tra ràng buộc và sự kiện `submit` trong những trường hợp phù hợp. Trong khi đó, lời gọi `form.submit()` theo API cũ **bỏ qua kiểm tra ràng buộc và không phát sự kiện `submit` thông thường**.

Do đó, nếu muốn yêu cầu gửi theo luồng chuẩn và cần tích hợp với các xử lý biểu mẫu, ưu tiên `requestSubmit()` khi trình duyệt hỗ trợ.

## 11. Bảo mật và riêng tư trong vòng đời biểu mẫu

### 11.1. Không nhầm POST với HTTPS

`method="post"` quyết định **cách gửi dữ liệu**, không tự mã hóa đường truyền. Để bảo vệ dữ liệu đang truyền, dùng HTTPS và cấu hình máy chủ đáng tin cậy.

Ví dụ:

~~~html
<form action="https://example.org/dang-ky" method="post">
  ...
</form>
~~~

Đây là URL minh họa. Khi triển khai, cần dùng tên miền thực có chứng chỉ HTTPS và tuyến xử lý phù hợp. Không gửi dữ liệu cá nhân tới những URL không được kiểm chứng.

### 11.2. Tránh đưa thông tin bí mật vào query GET

URL có thể xuất hiện trong lịch sử, nhật ký, công cụ phân tích và có thể được chia sẻ. Đừng đưa mật khẩu, token bí mật hoặc nội dung nhạy cảm vào giá trị của biểu mẫu GET.

POST giúp tránh biểu diễn dữ liệu body ngay trong URL, nhưng **không ngăn dữ liệu bị ghi lại ở phía máy chủ hoặc bởi các công cụ có quyền truy cập**. Cần chính sách lưu trữ, giới hạn truy cập và xử lý dữ liệu phù hợp.

### 11.3. Bảo vệ thao tác thay đổi trạng thái

Máy chủ cần giải quyết những nguy cơ như:

- **CSRF**: yêu cầu thay đổi trạng thái bị tạo từ bối cảnh không mong muốn; cần biện pháp bảo vệ tương ứng (ví dụ token CSRF và chính sách cookie thích hợp).
- **Gửi lặp**: người dùng nhấn nhiều lần hoặc tải lại; cần thiết kế xử lý trùng lặp và tính idempotent khi thích hợp.
- **Đầu vào không tin cậy**: phải xác thực, giới hạn kích thước và escape theo đúng ngữ cảnh khi hiển thị lại.
- **Lạm dụng biểu mẫu**: giới hạn tốc độ, phân quyền và các cơ chế phòng vệ khác theo mức độ rủi ro.

Một trường `<input type="hidden">` có thể chứa token do hệ thống cung cấp nhưng **không biến token thành bí mật đối với người sử dụng trang**. Máy chủ phải xác minh giá trị thực và không dựa vào việc trường bị ẩn để cấp quyền.

### 11.4. Không lấy HTML validation thay cho quyền truy cập

Ngay cả khi một nút bị `disabled`, người dùng hoặc một công cụ HTTP vẫn có thể gửi request trực tiếp. Máy chủ phải kiểm tra quyền dựa trên trạng thái đáng tin cậy ở phía máy chủ, không dựa trên màu nút hay trạng thái HTML.

## 12. Khả năng tiếp cận và phản hồi sau khi gửi

Biểu mẫu dễ sử dụng cần có cấu trúc rõ ràng:

1. **Tên trang và hướng dẫn:** cho biết mục tiêu biểu mẫu và những thông tin cần điền.
2. **Nhãn:** dùng `<label>` gắn với điều khiển qua `for`/`id` hoặc bọc điều khiển đúng cách.
3. **Nhóm liên quan:** `<fieldset>` và `<legend>` cho các radio/checkbox cùng câu hỏi.
4. **Nút gửi rõ nghĩa:** “Đăng ký nhận tài liệu”, không chỉ “OK”.
5. **Thông báo kết quả:** lỗi và thành công bằng chữ, không chỉ bằng màu.
6. **Thứ tự bàn phím:** các điều khiển theo thứ tự DOM hợp lý, focus nhìn thấy được.
7. **Khôi phục sau lỗi:** không bắt người dùng nhập lại tất cả thông tin nếu lỗi có thể sửa từng trường.

Ví dụ nhóm chọn:

~~~html
<fieldset>
  <legend>Bạn muốn nhận tài liệu ở định dạng nào?</legend>

  <label>
    <input type="radio" name="dinhDang" value="pdf" checked>
    PDF
  </label>

  <label>
    <input type="radio" name="dinhDang" value="html">
    HTML
  </label>
</fieldset>
~~~

`<legend>` giúp người dùng hiểu **câu hỏi chung** của nhóm radio. Các phần tử `<label>` giúp từng lựa chọn có tên.

### 12.1. Khi nhận phản hồi từ máy chủ

Giả sử máy chủ phản hồi “Email này đã đăng ký”. Phản hồi nên:

- Hiển thị một tiêu đề hoặc thông báo lỗi rõ ràng.
- Xác định trường liên quan.
- Giữ dữ liệu không nhạy cảm người dùng đã nhập khi phù hợp.
- Cung cấp đường quay lại để sửa.
- Không sử dụng duy nhất màu đỏ hoặc một biểu tượng để truyền đạt lỗi.

Với trang mới được trả về bằng điều hướng HTML bình thường, người dùng và công nghệ hỗ trợ có thể đọc nội dung phản hồi. Với phản hồi được cập nhật tại chỗ bằng JavaScript, cần cân nhắc vùng thông báo trạng thái thích hợp, ví dụ `role="status"` hoặc `aria-live` theo ngữ cảnh.

## 13. Ví dụ hoàn chỉnh: hai biểu mẫu trên một trang học HTML

Ví dụ sau mô tả **hai nghiệp vụ độc lập**: tìm bài học qua GET và đăng ký tài liệu qua POST. Nội dung chính không cần JavaScript và vẫn rõ ràng khi CSS bị lỗi.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Tìm bài học HTML và đăng ký nhận tài liệu thực hành.">
    <title>Tìm bài học và nhận tài liệu HTML</title>
    <style>
      body {
        max-width: 48rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      .truong {
        margin-block: 0.9rem;
      }

      label {
        display: block;
        margin-block-end: 0.25rem;
      }

      input {
        max-width: 100%;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/bai-hoc">Danh sách bài học</a>
      </nav>
    </header>

    <main>
      <h1>Tìm bài học và nhận tài liệu HTML</h1>
      <p>
        Bạn có thể tìm bài học ngay hoặc đăng ký nhận
        tài liệu qua email.
      </p>

      <section aria-labelledby="tim-kiem-heading">
        <h2 id="tim-kiem-heading">Tìm bài học</h2>
        <form action="/tim-kiem" method="get">
          <div class="truong">
            <label for="tu-khoa">Từ khóa</label>
            <input
              id="tu-khoa"
              name="q"
              type="search"
              required>
          </div>
          <button type="submit">Tìm bài học</button>
        </form>
      </section>

      <section aria-labelledby="dang-ky-heading">
        <h2 id="dang-ky-heading">Đăng ký nhận tài liệu</h2>
        <form action="/dang-ky" method="post">
          <div class="truong">
            <label for="ho-ten">Họ và tên</label>
            <input
              id="ho-ten"
              name="hoTen"
              type="text"
              autocomplete="name"
              required>
          </div>

          <div class="truong">
            <label for="email">Email nhận tài liệu</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required>
          </div>

          <fieldset>
            <legend>Định dạng tài liệu</legend>
            <label>
              <input
                type="radio"
                name="dinhDang"
                value="pdf"
                checked>
              PDF
            </label>
            <label>
              <input
                type="radio"
                name="dinhDang"
                value="html">
              HTML
            </label>
          </fieldset>

          <div class="truong">
            <label>
              <input
                type="checkbox"
                name="nhanBanTin"
                value="yes">
              Tôi muốn nhận thêm bản tin về khóa học
            </label>
          </div>

          <button type="submit">Gửi đăng ký</button>
        </form>
      </section>
    </main>

    <footer>
      <p>Thông tin chung của nền tảng học tập.</p>
    </footer>
  </body>
</html>
~~~

**Phân tích:**

- Tìm kiếm bằng GET vì mục đích là truy vấn dữ liệu, URL kết quả có thể chia sẻ khi máy chủ hỗ trợ.
- Đăng ký bằng POST vì máy chủ cần xử lý thông tin và có thể tạo bản ghi mới.
- Hai biểu mẫu độc lập nên không lồng nhau.
- Mọi trường cần gửi đều có `name`. Các `id` riêng giúp nhãn liên kết đúng.
- Nhóm radio có tên chung `dinhDang` và được mô tả bằng `fieldset`/`legend`.
- Checkbox nhận bản tin **không tự được chọn**; máy chủ chỉ xử lý đồng ý nếu nhận giá trị tương ứng và thỏa điều kiện nghiệp vụ.
- Các nhãn, nút, heading có ngữ nghĩa giúp trang dễ dùng bằng bàn phím hoặc công nghệ hỗ trợ.
- Nếu JavaScript không chạy, hai biểu mẫu vẫn có thể gửi theo hành vi trình duyệt, **với điều kiện máy chủ thực sự triển khai `/tim-kiem` và `/dang-ky`**.

### 13.1. Phản hồi máy chủ dự kiến

Một hệ thống thật có thể triển khai:

| Yêu cầu | Xử lý cần có | Phản hồi phù hợp |
| --- | --- | --- |
| GET `/tim-kiem?q=html` | Truy vấn dữ liệu được phép và xử lý từ khóa | Trang kết quả tìm kiếm hoặc trạng thái không có kết quả. |
| POST `/dang-ky` hợp lệ | Kiểm tra, lưu đăng ký, xử lý chống trùng | Chuyển hướng đến trang xác nhận hoặc trả thông báo thành công rõ ràng. |
| POST `/dang-ky` không hợp lệ | Xác minh email, trường bắt buộc và quy tắc hệ thống | Trả trang lỗi có hướng dẫn sửa, giữ dữ liệu không nhạy cảm khi phù hợp. |
| POST bị lỗi mạng | Có thể request không tới máy chủ hoặc đã được xử lý nhưng phản hồi không về | Cần thông báo và cơ chế kiểm tra/tránh gửi trùng, không tự khẳng định thất bại hay thành công. |

Điểm cuối cùng đặc biệt quan trọng: khi mạng lỗi, **việc không thấy phản hồi không chứng minh máy chủ chưa nhận dữ liệu**. Với nghiệp vụ có hậu quả thật, ứng dụng cần xử lý khả năng yêu cầu đã được nhận nhưng phản hồi bị mất.

## 14. Kiểm thử vòng đời gửi biểu mẫu

### 14.1. Kiểm tra bằng DevTools Network

1. Mở trang tại một máy chủ thử nghiệm có endpoint thực.
2. Mở DevTools → Network và bật giữ nhật ký nếu cần quan sát điều hướng.
3. Điền từ khóa vào biểu mẫu GET, gửi và xem URL của request.
4. Điền tên/email vào biểu mẫu POST, gửi và quan sát Request Method, URL, Request Headers và Payload.
5. Xác nhận tên trường được gửi là `name` (không phải `id`).
6. Thử checkbox chưa chọn, sau đó chọn để so sánh tập dữ liệu.
7. Thử một trường `disabled` và so sánh với `readonly` trên điều khiển hỗ trợ.
8. Kiểm tra mã phản hồi, điều hướng hoặc chuyển hướng, nội dung thành công/lỗi từ máy chủ.
9. Tắt JavaScript rồi tải lại; thử cả hai biểu mẫu và xác định chức năng cơ bản còn hoạt động hay không.
10. Chặn CSS rồi thử thao tác bàn phím, nhãn, thứ tự focus và khả năng nhận biết trạng thái.

Không thử với tài khoản thật hoặc dữ liệu nhạy cảm trong môi trường phát triển không được bảo vệ. Trên màn hình Network, nội dung POST có thể hiện rõ với người đang kiểm tra trình duyệt của mình; điều đó là bình thường và **không có nghĩa POST đã mã hóa dữ liệu ở cấp ứng dụng**.

### 14.2. Ma trận kiểm thử gợi ý

| Mã | Điều kiện | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| FORM-01 | GET bình thường | Tìm `html co ban` | Request tới endpoint GET có `q=html+co+ban`. |
| FORM-02 | POST bình thường | Gửi tên và email hợp lệ | Request POST có các trường theo tên đúng. |
| FORM-03 | Trường `required` trống | Nhấn Submit | Trình duyệt chặn gửi bình thường và báo cần nhập. |
| FORM-04 | Email sai định dạng | Nhấn Submit | Ràng buộc email cơ bản được áp dụng. |
| FORM-05 | Checkbox chưa chọn | Gửi POST | Checkbox không tạo mục dữ liệu. |
| FORM-06 | Trường bị `disabled` | Gửi POST | Trường bị disabled không được gửi. |
| FORM-07 | Nhiều nút submit | Chọn lưu nháp | Nút và thuộc tính ghi đè áp dụng đúng. |
| FORM-08 | Không có JavaScript | Gửi GET hoặc POST | Trình duyệt vẫn gửi theo cơ chế HTML nếu endpoint tồn tại. |
| FORM-09 | Không có CSS | Tab qua form, gửi | Nhãn, trường và nút còn rõ ràng, dùng được. |
| FORM-10 | Máy chủ trả lỗi xác thực | Gửi dữ liệu không được phép | Lỗi dễ hiểu, có hướng sửa; không mất dữ liệu không nhạy cảm vô cớ. |
| FORM-11 | Mạng bị gián đoạn | Gửi đăng ký | Không khẳng định đã thành công khi thiếu phản hồi; có đường khôi phục. |
| FORM-12 | Tải tệp | Chọn tệp rồi gửi | POST với `multipart/form-data` và máy chủ xử lý đúng tệp. |

**Lưu ý về kiểm thử FORM-01:** cách mã hóa chính xác phụ thuộc dữ liệu nhập và quy tắc URL biểu mẫu; ví dụ `html co ban` dùng chữ ASCII để dễ đối chiếu. Với tiếng Việt có dấu, dữ liệu thường phải được mã hóa dưới dạng byte UTF-8 theo quy tắc liên quan, rồi kiểm tra xem máy chủ giải mã đúng không.

### 14.3. Công cụ JavaScript quan sát dữ liệu form

Trong môi trường kiểm thử, có thể quan sát các trường bằng `FormData`:

~~~js
const form = document.querySelector("form");

if (form) {
  const data = new FormData(form);

  for (const [name, value] of data.entries()) {
    console.log(name, value);
  }
}
~~~

Mã trên thu thập các mục dữ liệu theo quy tắc `FormData` cho form hiện tại. Nếu muốn mô phỏng chính xác tập dữ liệu khi một **nút submit có tên** được kích hoạt, cần xét submitter tương ứng; hàm `new FormData(form)` không tự biết nút nào người dùng đã nhấn trong một lần submit khác.

Đây chỉ là công cụ chẩn đoán. Nó **không thay thế** bước kiểm tra request thật trong Network và không tự gửi dữ liệu tới máy chủ.

## 15. Những lỗi thường gặp và cách sửa

### Lỗi A — Thiếu `name`, chỉ có `id`

~~~html
<!-- Ô nhập có nhãn nhưng giá trị không được gửi theo tên trường. -->
<form action="/dang-ky" method="post">
  <label for="email-a">Email</label>
  <input id="email-a" type="email">
  <button type="submit">Gửi</button>
</form>
~~~

Sửa:

~~~html
<input id="email-a" name="email" type="email">
~~~

### Lỗi B — Dùng GET để gửi mật khẩu

~~~html
<!-- Không phù hợp: password có thể xuất hiện trong query URL. -->
<form action="/dang-nhap" method="get">
  <input name="matKhau" type="password">
  <button type="submit">Đăng nhập</button>
</form>
~~~

Sửa bằng POST qua HTTPS và cơ chế xác thực máy chủ thích hợp. `type="password"` chỉ thay cách hiển thị khi nhập, **không làm dữ liệu an toàn khi đặt trong URL**.

### Lỗi C — Quên `type="button"` cho nút thao tác phụ

~~~html
<form action="/dang-ky" method="post">
  <button id="huong-dan">Xem hướng dẫn</button>
</form>
~~~

Nút ở trong biểu mẫu có thể mặc định là nút gửi. Sửa:

~~~html
<button id="huong-dan" type="button">Xem hướng dẫn</button>
~~~

Nếu chức năng này cần JavaScript, nên bảo đảm nội dung hướng dẫn thiết yếu có sẵn trong HTML hoặc có phương án không phụ thuộc script.

### Lỗi D — Đặt biểu mẫu lồng nhau

~~~html
<!-- Không hợp lệ: form con nằm trong form cha. -->
<form action="/dang-ky" method="post">
  <input name="email">
  <form action="/tim-kiem" method="get">
    <input name="q">
  </form>
</form>
~~~

Sửa thành hai biểu mẫu ngang hàng, mỗi biểu mẫu có mục đích, URL và nút gửi riêng.

### Lỗi E — Dùng JavaScript mà không có đường gửi dự phòng

~~~html
<!-- Nếu đây là toàn bộ giao diện gửi, người dùng phụ thuộc script. -->
<div id="form-container"></div>
<script src="/assets/form-app.js"></script>
~~~

Nếu script lỗi, người dùng có thể không nhìn thấy trường nhập nào. Đối với nghiệp vụ cốt lõi, cung cấp HTML form ở trạng thái ban đầu hoặc cơ chế render từ máy chủ phù hợp, rồi tăng cường trải nghiệm sau.

### Lỗi F — Tưởng rằng `readonly` làm trường bị loại khỏi dữ liệu gửi

~~~html
<form action="/dang-ky" method="post">
  <input name="maKhoaHoc" value="WEB_HTML" readonly>
  <button type="submit">Gửi</button>
</form>
~~~

Giá trị `maKhoaHoc` **thường vẫn được gửi**. Nếu không muốn gửi, phải thiết kế lại tập dữ liệu/điều khiển phù hợp; `readonly` không phải cơ chế loại trừ. Máy chủ vẫn phải xác minh mã khóa học thay vì tin dữ liệu từ trình duyệt.

### Lỗi G — Hiển thị “Thành công” ngay sau khi nhấn Submit

~~~js
document.querySelector("button").addEventListener("click", () => {
  console.log("Đăng ký thành công!");
});
~~~

Nhấn nút không chứng minh request đã đến máy chủ hoặc được xử lý. Thông báo thành công phải dựa trên **kết quả xử lý đáng tin cậy**, không chỉ trên một sự kiện click.

### Lỗi H — Dùng `enctype="multipart/form-data"` nhưng không có xử lý tệp

~~~html
<form action="/nop-bai" method="post" enctype="multipart/form-data">
  <input type="file" name="baiNop">
  <button type="submit">Nộp bài</button>
</form>
~~~

Mã HTML có thể gửi dữ liệu tệp, nhưng máy chủ phải giới hạn kích thước, kiểm tra loại tệp thực, quyền truy cập, nơi lưu và phản hồi lỗi. `multipart/form-data` **không tự xử lý hay lưu tệp**.

## 16. Bài tập thực hành

### Bài A — Phân biệt GET và POST

Cho ba nghiệp vụ:

1. Người dùng tìm kiếm một bài học theo từ khóa và muốn chia sẻ URL kết quả.
2. Người dùng đăng ký nhận tài liệu qua email.
3. Người dùng nộp một tệp bài tập HTML lên máy chủ.

Hãy chọn `method`, `action` và `enctype` phù hợp cho từng trường hợp. Giải thích vì sao không nên mặc định dùng GET cho mọi dữ liệu.

### Bài B — Dự đoán tập dữ liệu

Giả sử biểu mẫu:

~~~html
<form action="/dang-ky" method="post">
  <label for="ten-b">Tên</label>
  <input id="ten-b" name="hoTen" value="Lan">

  <label for="email-b">Email</label>
  <input id="email-b" value="lan@example.org">

  <label>
    <input type="checkbox" name="banTin" value="yes">
    Nhận bản tin
  </label>

  <input type="hidden" name="maKhoaHoc" value="HTML01">
  <input name="maNoiBo" value="A1" disabled>

  <button type="submit">Gửi</button>
</form>
~~~

Checkbox đang **chưa chọn**. Hãy liệt kê các cặp tên–giá trị thường được gửi; giải thích vì sao email, `banTin` và `maNoiBo` không có trong tập dữ liệu. Sau đó cho biết điều gì thay đổi nếu checkbox được chọn.

### Bài C — Sửa biểu mẫu không đúng ngữ nghĩa

~~~html
<form action="dangKy" method="get">
  <div>Email học viên</div>
  <input id="email" type="email">
  <button>Đăng ký</button>
  <button onclick="moHuongDan()">Hướng dẫn</button>
</form>
~~~

Giả sử đây là biểu mẫu đăng ký nhận tài liệu, máy chủ được thiết kế nhận POST ở đường dẫn `/dang-ky`.

Hãy sửa:

- Phương thức và đường dẫn gửi.
- Nhãn liên kết đúng với ô nhập.
- Thuộc tính `name` và ràng buộc phù hợp.
- Kiểu nút gửi/nút hướng dẫn, tránh gửi nhầm.
- Một phương án để người dùng vẫn đọc được hướng dẫn nếu script không hoạt động.

### Bài D — Dự đoán vòng đời gửi

Biểu mẫu đăng ký yêu cầu `<input type="email" required>`. Hãy mô tả:

1. Điều gì thường xảy ra nếu ô trống và người dùng nhấn Submit?
2. Khi dữ liệu hợp lệ ở trình duyệt, đó đã là bằng chứng email hợp lệ với nghiệp vụ và được máy chủ lưu chưa?
3. Nếu máy chủ trả mã lỗi và trang giải thích email đã được đăng ký, UI nên phản hồi thế nào?
4. Nếu mạng mất sau khi trình duyệt gửi POST, có thể khẳng định máy chủ chưa nhận được dữ liệu không?
5. Mẫu PRG giúp giải quyết trường hợp tải lại trang xác nhận ra sao?

### Bài E — Thử các nút gửi

Viết một form POST có hai nút:

- “Lưu nháp” gửi tới `/luu-nhap` và bỏ qua kiểm tra `required` ở trình duyệt.
- “Đăng bài” gửi tới `/dang-bai` và kiểm tra `required` bình thường.

Hãy dùng `formaction` và `formnovalidate` trên nút phù hợp, không tạo hai `<form>` lồng nhau.

### Đáp án tự đối chiếu

<details>
<summary>Mở sau khi bạn đã tự làm bài</summary>

**Bài A:**

1. Tìm kiếm → `action="/tim-kiem" method="get"`, không cần `enctype` đặc biệt.
2. Đăng ký → `action="/dang-ky" method="post"`, cách mã hóa mặc định đủ cho các trường văn bản thông thường.
3. Nộp tệp → `action="/nop-bai" method="post" enctype="multipart/form-data"`. Trong mọi trường hợp, máy chủ phải có tuyến và xử lý phù hợp.

**Bài B:** Khi checkbox chưa chọn, tập dữ liệu thông thường gồm `hoTen=Lan` và `maKhoaHoc=HTML01`. Trường email thiếu `name` nên không được gửi; checkbox chưa chọn nên không có mục `banTin`; `maNoiBo` bị `disabled` nên không gửi. Khi chọn checkbox, thêm `banTin=yes`.

**Bài C — Một đáp án:**

~~~html
<main>
  <h1>Đăng ký nhận tài liệu</h1>
  <p id="huong-dan">
    Nhập địa chỉ email để nhận hướng dẫn học HTML.
  </p>

  <form action="/dang-ky" method="post">
    <label for="email">Email học viên</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      aria-describedby="huong-dan"
      required>
    <button type="submit">Đăng ký</button>
  </form>
</main>
~~~

Hướng dẫn đã có sẵn, không cần nút JavaScript riêng. Nếu muốn thêm nút mở hướng dẫn như một tương tác tăng cường, dùng `type="button"` và chỉ hiển thị nó sau khi có xử lý thích hợp. Máy chủ vẫn phải kiểm tra email và xử lý đăng ký.

**Bài D:** (1) Trình duyệt thường chặn gửi bình thường và yêu cầu điền email. (2) Chưa: kiểm tra HTML chỉ là lớp cơ bản; máy chủ có thể từ chối địa chỉ hoặc nghiệp vụ. (3) Thông báo lỗi rõ, gắn trường liên quan, giữ email để sửa. (4) Không thể khẳng định; request có thể đã được xử lý nhưng phản hồi thất lạc. (5) Sau POST thành công, chuyển đến trang GET xác nhận để việc refresh không mặc định gửi lại POST.

**Bài E — Một cách làm:**

~~~html
<form action="/dang-bai" method="post">
  <label for="tieu-de-bai">Tiêu đề</label>
  <input id="tieu-de-bai" name="tieuDe" required>

  <label for="noi-dung-bai">Nội dung</label>
  <textarea id="noi-dung-bai" name="noiDung" required></textarea>

  <button
    type="submit"
    formaction="/luu-nhap"
    formnovalidate>
    Lưu nháp
  </button>

  <button type="submit">Đăng bài</button>
</form>
~~~

Nút “Lưu nháp” ghi đè URL và bỏ qua kiểm tra ràng buộc phía trình duyệt. Nút “Đăng bài” dùng cấu hình form bình thường. Máy chủ cần xác minh quyền và quy tắc tương ứng cho hai thao tác.

</details>

## 17. Câu hỏi tự kiểm tra

1. `<form>` và `action` giải quyết hai nhiệm vụ khác nhau như thế nào?
2. Nếu bỏ `method`, biểu mẫu HTTP thông thường dùng phương thức nào?
3. Vì sao GET phù hợp với tìm kiếm nhưng không phù hợp để gửi mật khẩu?
4. POST có tự mã hóa dữ liệu qua mạng không? Cần thêm điều kiện gì?
5. Khác biệt giữa `name` và `id` trong một ô nhập biểu mẫu là gì?
6. Vì sao một checkbox chưa chọn thường không xuất hiện trong dữ liệu gửi?
7. `readonly` và `disabled` khác nhau thế nào khi gửi biểu mẫu?
8. Trình duyệt kiểm tra `required` thường diễn ra trước hay sau sự kiện `submit`?
9. Vì sao `type="button"` quan trọng cho nút phụ trong form?
10. Thuộc tính nào cho phép một nút gửi chuyển đến URL khác với `action` của form?
11. Khi tải tệp, vì sao thường dùng POST và `multipart/form-data`?
12. `form.requestSubmit()` khác `form.submit()` ở điểm nào?
13. Máy chủ cần làm gì sau khi nhận dữ liệu, ngoài việc tin kiểm tra của trình duyệt?
14. Mẫu Post/Redirect/Get giúp ích cho vòng đời gửi như thế nào?
15. Nếu mạng bị lỗi sau khi nhấn gửi, có thể kết luận dữ liệu chưa được lưu không?
16. Điều gì giúp một biểu mẫu còn dùng được khi CSS hoặc JavaScript chưa tải?

## 18. Ghi nhớ và checklist

**`<form>`** là phạm vi thu thập và gửi dữ liệu; **`action`** chỉ URL nhận; **`method`** chỉ cách gửi. Với GET, dữ liệu thường đi vào query của URL; với POST, dữ liệu thông thường nằm trong body của request. Các điều khiển cần **`name`** để tham gia dữ liệu gửi; `id` giúp liên kết nhãn và xác định phần tử.

Trước khi hoàn thành một biểu mẫu, hãy kiểm tra:

- Biểu mẫu có mục đích rõ và không bị lồng trong form khác không?
- `action` có trỏ tới endpoint thật, được máy chủ hỗ trợ không?
- `method` đã phản ánh đúng tính chất tìm kiếm hay xử lý/thay đổi dữ liệu chưa?
- Các trường cần gửi có `name`, nhãn và kiểu dữ liệu phù hợp chưa?
- Nút gửi có `type="submit"`, nút phụ có `type="button"` khi cần chưa?
- Checkbox, radio, `disabled`, `readonly` và `hidden` được xử lý theo đúng quy tắc dữ liệu chưa?
- Khi có tệp, đã dùng `multipart/form-data` và có cơ chế kiểm tra tệp phía máy chủ chưa?
- Máy chủ có xác thực dữ liệu, phân quyền, bảo vệ thao tác và trả phản hồi dễ hiểu không?
- Với thông tin cá nhân, đã dùng HTTPS và tránh đưa dữ liệu nhạy cảm vào GET chưa?
- Khi CSS không tải hoặc JavaScript lỗi, người dùng vẫn đọc nhãn, nhập liệu và gửi form cơ bản được không?
- Khi lỗi mạng hoặc gửi trùng, hệ thống có phương án thông báo và xử lý trạng thái không?

Hiểu đúng vòng đời từ HTML, trình duyệt tới máy chủ giúp xây dựng các biểu mẫu có ngữ nghĩa, dễ tiếp cận và hoạt động ổn định ngay cả khi tài nguyên bổ trợ tải chậm hoặc bị lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — The form element](https://html.spec.whatwg.org/multipage/forms.html#the-form-element)
- [HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission)
- [MDN — The form element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form)
- [MDN — The button element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation)
- [MDN — HTMLFormElement.requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
