# Kiểm tra quyền, nội dung và giới hạn dung lượng ở phía máy chủ

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích vì sao kiểm tra `accept`, `required` hay JavaScript trong trình duyệt **không đủ** để bảo vệ một chức năng tải tệp lên máy chủ.
2. Phân biệt **xác thực danh tính** (authentication) với **kiểm tra quyền** (authorization) đối với thao tác tải lên, xem, tải xuống, thay thế và xóa tệp.
3. Thiết kế chính sách nhận tệp có **định dạng cho phép**, **số tệp**, **dung lượng từng tệp**, **tổng dung lượng**, **kích thước request** và **hạn mức lưu trữ**.
4. Hiểu vì sao tên tệp, phần mở rộng, thuộc tính MIME do client gửi và `Content-Length` đều **không phải bằng chứng tin cậy** về nội dung hoặc kích thước thực tế.
5. Mô tả quy trình xử lý tải lên theo hướng an toàn: từ kiểm tra quyền và đọc luồng dữ liệu có giới hạn đến xác minh nội dung, cách ly/kiểm tra, lưu trữ và trả kết quả.
6. Trình bày một biểu mẫu HTML tải tệp có nhãn và thông báo lỗi dễ tiếp cận, giữ được cách gửi cơ bản khi JavaScript tải chậm hoặc không chạy.
7. Lập danh sách kiểm thử cho trường hợp hợp lệ và bị từ chối, đồng thời giải thích trách nhiệm tiếp tục kiểm tra ở phía server.

Đây là bài trong chương **Tệp và kết quả biểu mẫu** của module **WEB_HTML**. Mục tiêu của module là xây dựng HTML có ngữ nghĩa, dễ tiếp cận và hiểu cách trình duyệt phân tích tài liệu, tạo DOM, tải tài nguyên để trang vẫn sử dụng được trong điều kiện mạng chậm hoặc có lỗi. Với biểu mẫu có tệp đính kèm, HTML giúp người dùng **chọn và gửi tệp**; nhưng quyết định một tệp có **được phép tiếp nhận, lưu và cung cấp lại** phải thuộc về phía máy chủ.

## 1. Tại sao chức năng tải tệp cần kiểm tra ở server?

Giả sử một nền tảng học tập cho học viên nộp bài:

- Chỉ học viên đã đăng nhập và **thuộc lớp** mới được nộp bài cho lớp đó.
- Bài nộp nhận tối đa **2 tệp**, gồm **PNG, JPEG hoặc PDF**.
- Mỗi tệp không quá **5 MiB**; tổng kích thước nội dung các tệp không quá **8 MiB**.
- Tệp được giữ **riêng tư**: chỉ người nộp và người hướng dẫn có quyền mới được xem.
- Hệ thống không chấp nhận một tệp chỉ vì tên của nó kết thúc bằng `.pdf`.

HTML có thể hỗ trợ chọn tệp:

~~~html
<input
  type="file"
  name="attachments"
  accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
  multiple
  required>
~~~

Tuy nhiên, đoạn mã ấy **không chứng minh** rằng:

1. Người gửi đã đăng nhập.
2. Người gửi có quyền nộp bài cho lớp/học phần trong URL.
3. Tệp thật sự là PNG, JPEG hay PDF.
4. Người gửi chỉ gửi tối đa 2 tệp.
5. Tệp không vượt giới hạn dung lượng.
6. Nội dung tệp an toàn để giải mã, lưu hoặc hiển thị.
7. Người gửi có quyền xem lại tệp sau khi tải lên.

Người dùng có thể sửa HTML trong DevTools hoặc gửi HTTP request bằng một chương trình khác, hoàn toàn không đi qua form mà bạn xây dựng. **Mọi đầu vào qua mạng đều phải được coi là dữ liệu chưa đáng tin cậy**.

### Hai lớp kiểm tra có mục tiêu khác nhau

| Kiểm tra | Đặt ở đâu? | Mục đích | Có bảo vệ server một mình không? |
| --- | --- | --- | --- |
| `accept` trên input file | HTML ở client | Gợi ý định dạng được phép chọn trong giao diện. | Không. |
| `required` | HTML ở client | Nhắc người dùng chọn tệp trước khi gửi. | Không. |
| JavaScript đọc `File.size` | Client | Thông báo sớm khi tệp quá lớn. | Không. |
| Kiểm tra phiên/đăng nhập | Server | Biết ai thực hiện yêu cầu. | Có, nhưng chưa đủ kiểm tra quyền. |
| Kiểm tra quyền theo tài nguyên | Server | Chỉ người được phép mới được tải lên hoặc truy cập bài nộp. | Là kiểm soát bắt buộc. |
| Giới hạn byte trong lúc đọc luồng tải lên | Server và hạ tầng | Ngăn xử lý tệp hoặc request vượt ngưỡng. | Là kiểm soát bắt buộc. |
| Nhận diện, phân tích nội dung thực | Server | Phát hiện dữ liệu không đúng loại, hỏng hoặc nguy hiểm theo chính sách. | Là kiểm soát cần thiết, tùy loại tệp. |
| Kiểm tra trước khi phát lại/tải xuống | Server | Ngăn người không có quyền lấy tệp riêng tư. | Là kiểm soát bắt buộc. |

**Nguyên tắc xuyên suốt:** Client có thể giúp người dùng tránh lỗi; server phải **tự đưa ra quyết định cuối cùng**.

## 2. Form HTML gửi tệp: cần gì và không làm được gì?

Một biểu mẫu tải tệp đơn giản, có ngữ nghĩa:

~~~html
<form
  action="/assignments/42/submissions"
  method="post"
  enctype="multipart/form-data">

  <h2>Nộp bài thực hành HTML</h2>

  <p id="attachment-rules">
    Chọn tối đa 2 tệp PNG, JPEG hoặc PDF.
    Mỗi tệp tối đa 5 MiB; tổng tối đa 8 MiB.
  </p>

  <label for="attachments">Tệp bài nộp</label>
  <input
    id="attachments"
    type="file"
    name="attachments"
    accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
    multiple
    required
    aria-describedby="attachment-rules">

  <button type="submit">Gửi bài nộp</button>
</form>
~~~

Ý nghĩa:

- `method="post"`: gửi dữ liệu trong request POST, thay vì gắn dữ liệu tệp vào query string.
- `enctype="multipart/form-data"`: định dạng mã hóa biểu mẫu phù hợp để gửi tệp; server cần bộ phân tích multipart tương ứng.
- `name="attachments"`: tên trường để server nhận phần dữ liệu tệp; khi có nhiều tệp, các phần trong multipart có thể dùng chung tên trường này.
- `multiple`: cho phép người dùng chọn nhiều tệp, **không đặt giới hạn là 2**.
- `accept`: gợi ý bộ chọn tệp lọc loại tệp; **không xác nhận loại thật**.
- `required`: yêu cầu chọn giá trị theo kiểm tra HTML phía client; **không xác nhận server đã nhận tệp hợp lệ**.
- `aria-describedby` nối phần hướng dẫn với điều khiển, giúp người dùng biết giới hạn trước khi chọn tệp.
- `action`: URL được **máy chủ** dùng để tiếp nhận, kiểm tra và xử lý; đây chỉ là endpoint minh họa, chưa có dịch vụ thật trong bài.

Không có một thuộc tính HTML chuẩn kiểu `max-file-size="5MiB"` trên `<input type="file">` để bắt buộc server từ chối tệp quá lớn. Các ràng buộc về dung lượng và số tệp **phải được thực thi phía server**.

### Luồng dữ liệu tổng quát

~~~text
Người dùng chọn tệp trên trình duyệt
         │
         ▼
HTML + (tùy chọn) JavaScript kiểm tra để hỗ trợ người dùng
         │
         ▼
HTTP POST multipart/form-data
         │
         ▼
Proxy / web server / lớp nhận request
         │
         ▼
Ứng dụng server: xác thực → xác quyền → giới hạn byte
         │
         ▼
Kiểm tra nội dung và chính sách → cách ly/quét nếu cần
         │
         ▼
Lưu trữ riêng tư + metadata → phản hồi trạng thái
~~~

Đây là sơ đồ **trách nhiệm**, không phải cam kết mọi server đều thực hiện đúng một thứ tự cố định trong code. Điểm cốt lõi là **không công khai hoặc tin tệp trước khi đã vượt qua những kiểm tra cần thiết**.

## 3. Xác thực danh tính không đồng nghĩa có quyền tải lên

Giả sử URL nhận tệp:

~~~text
POST /assignments/42/submissions
~~~

Máy chủ phải xác định:

1. **Ai đang gửi?** Ví dụ học viên có phiên đăng nhập hợp lệ.
2. **Bài tập 42 thuộc lớp nào?** Đây là dữ liệu server cần lấy từ hệ thống quản lý học tập.
3. **Học viên có thuộc lớp ấy không?**
4. **Bài tập có đang cho phép nộp?** Có thể đã hết hạn hoặc bị khóa.
5. **Học viên còn được nộp thêm hay thay thế bài không?** Có thể giới hạn số lượt nộp.
6. **Người gửi có đủ quota** để tiếp nhận tệp mới không?

### Authentication và authorization

| Bước | Câu hỏi | Ví dụ kết quả |
| --- | --- | --- |
| **Authentication** | Người gửi là ai? | “Đây là tài khoản học viên A.” |
| **Authorization** | A có được làm thao tác này với tài nguyên 42 không? | “A đang học lớp của bài 42 và bài đang mở.” |

Một học viên đã đăng nhập **không tự động có quyền** nộp bài cho bất kỳ `assignmentId` nào hoặc xem tệp của một học viên khác.

### Đừng tin mã tài nguyên hoặc vai trò gửi từ client

~~~html
<!-- Hidden input không tạo dữ liệu đáng tin -->
<input type="hidden" name="assignmentId" value="42">
<input type="hidden" name="role" value="student">
~~~

Người dùng có thể sửa cả hai trường. Tương tự, thay `/assignments/42/...` thành `/assignments/43/...` không tạo quyền nộp bài 43.

Máy chủ phải:

- Xác định danh tính dựa trên cơ chế đăng nhập phía server đã kiểm tra.
- Tra cứu bài tập, lớp học và quan hệ học viên trên cơ sở dữ liệu **đáng tin cậy**.
- Kiểm tra quyền cho **đúng đối tượng và đúng hành động**.
- Mặc định **từ chối** khi thiếu bằng chứng quyền hoặc tài nguyên không hợp lệ.

Đây cũng là cách ngăn lỗi **Broken Object Level Authorization (BOLA)** hoặc truy cập trực tiếp đối tượng trái phép, thường xảy ra khi ứng dụng kiểm tra “đã đăng nhập” nhưng bỏ qua “có quyền với tệp cụ thể này”.

### Kiểm tra quyền không chỉ ở lúc tải lên

Một tệp riêng tư phải được kiểm tra ở mọi thao tác có thể làm lộ hoặc thay đổi nó:

| Hành động | Quyền cần xem xét |
| --- | --- |
| Tải lên | Học viên được phép nộp vào bài tập này. |
| Xem trước | Người dùng được xem đúng tệp này. |
| Tải xuống | Người dùng có quyền lấy nội dung tệp. |
| Thay thế | Người dùng được sửa bài nộp trong trạng thái hiện tại. |
| Xóa | Người dùng được xóa hoặc thu hồi tệp theo quy tắc ứng dụng. |
| Người hướng dẫn chấm bài | Người hướng dẫn thực sự phụ trách lớp/bài nộp. |

**Không dùng URL khó đoán làm cơ chế phân quyền duy nhất.** ID ngẫu nhiên hoặc đường dẫn dài có ích ở những mục tiêu khác, nhưng không thay thế kiểm tra quyền tại server.

## 4. Chính sách dung lượng: không chỉ có một con số “tối đa”

Trong tình huống xuyên suốt, quy tắc là:

| Giới hạn | Giá trị minh họa |
| --- | ---: |
| Số tệp trong một lần gửi | 2 |
| Kích thước tối đa mỗi tệp | 5 MiB |
| Tổng byte **nội dung các tệp** | 8 MiB |
| Loại tệp | PNG, JPEG, PDF |
| Quota lưu trữ tài khoản | Tùy quy định sản phẩm; không tự suy từ giới hạn request |

**MiB** là đơn vị nhị phân:

~~~text
1 MiB = 1.048.576 byte
5 MiB = 5.242.880 byte
8 MiB = 8.388.608 byte
~~~

Đừng nhầm **5 MiB** với **5.000.000 byte**. Khi server và UI dùng giới hạn, nên có cùng cách tính và cách mô tả cho người dùng.

### 4.1. Mỗi tệp và tổng tệp là hai giới hạn độc lập

| Tình huống | Số tệp | Kích thước từng tệp | Tổng | Kết quả theo chính sách ví dụ |
| --- | ---: | --- | ---: | --- |
| A | 1 | 4 MiB | 4 MiB | Đạt **giới hạn dung lượng**. |
| B | 2 | 4 MiB + 4 MiB | 8 MiB | Đạt giới hạn dung lượng, nếu từng tệp hợp lệ. |
| C | 2 | 5 MiB + 3 MiB | 8 MiB | Đạt giới hạn dung lượng. |
| D | 2 | 5 MiB + 4 MiB | 9 MiB | **Không đạt tổng 8 MiB**. |
| E | 1 | 6 MiB | 6 MiB | **Không đạt 5 MiB/tệp**. |
| F | 3 | 2 MiB + 2 MiB + 2 MiB | 6 MiB | **Không đạt số tệp tối đa 2**. |

Các kết quả “đạt” chỉ là **đạt giới hạn số lượng/dung lượng**, chưa phải chấp nhận cuối cùng. Máy chủ vẫn phải xác quyền, kiểm tra loại và nội dung thực, quota và chính sách khác.

### 4.2. Dung lượng request không trùng tổng dung lượng tệp

Với `multipart/form-data`, body HTTP còn chứa:

- Ranh giới các phần (multipart boundaries).
- Header mô tả từng phần, tên trường và tên tệp do client gửi.
- Trường văn bản khác trong form.
- Các byte bao gói cần thiết của định dạng multipart.

Vì vậy:

~~~text
Kích thước HTTP request body
  = tổng nội dung tệp
  + metadata và phần bao gói multipart
  + những trường khác
~~~

Một upload có tổng nội dung tệp **đúng 8 MiB** thường có HTTP request body **lớn hơn 8 MiB**. Nếu đặt giới hạn body toàn request cũng chính xác 8 MiB, có thể vô tình từ chối một lần gửi hợp lệ về mặt dung lượng tệp.

Nên cấu hình **nhiều lớp giới hạn có chủ đích**:

1. Giới hạn kích thước request ở reverse proxy/web server để bảo vệ hạ tầng.
2. Giới hạn riêng từng tệp ở bộ phân tích/streaming upload.
3. Giới hạn tổng byte của **nội dung tệp**.
4. Giới hạn số phần/tệp và kích thước trường văn bản.
5. Giới hạn quota tài khoản/lớp/dự án và số lần gửi nếu phù hợp.

Giới hạn request body cần dự trù overhead hợp lý nhưng vẫn chặn đầu vào quá lớn; không được vì có overhead mà bỏ hẳn giới hạn tổng byte.

### 4.3. Không tin hoàn toàn Content-Length

Header `Content-Length` có thể hữu ích để **từ chối sớm** một yêu cầu rõ ràng quá lớn, nhưng:

- Không phải mọi phương thức truyền request đều có `Content-Length` theo cùng cách.
- Header do phía gửi cung cấp không thay cho **đếm byte thực tế đã nhận**.
- Một request có body hợp lệ về kích thước tổng vẫn có thể có **một tệp quá lớn** hoặc **quá nhiều phần nhỏ**.

Máy chủ cần sử dụng cơ chế đọc luồng/bộ phân tích có **giới hạn byte thực thi** và dừng xử lý khi vượt giới hạn, kể cả khi không biết trước kích thước.

### 4.4. Giới hạn không chỉ theo số byte nén

Một ảnh nhỏ về dung lượng tệp có thể giải mã thành ảnh có kích thước pixel rất lớn, tiêu tốn bộ nhớ khi xử lý. Một tệp nén nhỏ có thể chứa dữ liệu bung nén khổng lồ.

Vì vậy, tùy loại dữ liệu, cần bổ sung:

- Giới hạn chiều rộng, chiều cao và số pixel của ảnh.
- Giới hạn số trang hoặc độ phức tạp của tài liệu khi hệ thống trích xuất/hiển thị.
- Giới hạn số tệp bên trong archive, kích thước sau giải nén, độ sâu thư mục và thời gian xử lý.
- Giới hạn thời gian và tài nguyên CPU/bộ nhớ cho trình quét hoặc chuyển đổi.

Các giới hạn **sau giải mã** không thay thế giới hạn byte tải lên; chúng bảo vệ một giai đoạn xử lý khác.

## 5. Kiểm tra nội dung: đuôi tệp và MIME không phải bằng chứng

Giả sử client gửi một tệp tên:

~~~text
report.pdf
~~~

Nhìn tên không đủ để kết luận nội dung là PDF. Tương tự, một phần multipart có thể khai báo:

~~~text
Content-Type: application/pdf
~~~

Giá trị này cũng thường đến từ client và có thể bị giả mạo hoặc không chính xác. Thuộc tính `File.type` của JavaScript không được xem là một chứng cứ độc lập về nội dung tệp.

### Các lớp kiểm tra loại tệp

| Lớp | Dữ liệu xem xét | Mức độ tin cậy và giới hạn |
| --- | --- | --- |
| 1. Tên tệp/phần mở rộng | `.png`, `.jpg`, `.pdf` | Hữu ích để phát hiện lỗi thông thường; người dùng có thể đổi tên. |
| 2. MIME do client khai báo | `image/png`, `application/pdf` | Là thông tin **gợi ý**, có thể sai hoặc bị giả. |
| 3. Dấu hiệu định dạng ở byte đầu | Chữ ký/header định dạng | Có thể loại bớt tệp sai loại; **không đủ** chứng minh toàn tệp hợp lệ/an toàn. |
| 4. Parser/decoder phù hợp | Cấu trúc PNG/JPEG/PDF thực tế | Xác nhận khả năng đọc định dạng theo chính sách; cần thư viện cập nhật và giới hạn tài nguyên. |
| 5. Quét hoặc xử lý an toàn | Quét mã độc, tái mã hóa ảnh, cách ly | Bổ sung kiểm soát cho định dạng/ngữ cảnh có rủi ro; không đảm bảo loại bỏ mọi nguy cơ. |

**Không xây chính sách “đuôi đúng là đủ”** và cũng không khẳng định “có magic bytes đúng thì tệp chắc chắn an toàn”. Một số tệp có cấu trúc hợp lệ nhưng chứa nội dung nhúng nguy hiểm, dữ liệu bị lỗi ở phần sâu hoặc khai thác lỗ hổng của trình phân tích.

### 5.1. Danh sách cho phép (allowlist)

Ví dụ quy định sản phẩm chỉ nhận:

~~~text
PNG  → image/png
JPEG → image/jpeg
PDF  → application/pdf
~~~

Máy chủ kiểm tra ứng viên theo allowlist, sau đó **xác minh bằng việc phân tích nội dung thực** theo chính sách từng loại.

Allowlist dễ kiểm soát hơn cách chỉ cấm một danh sách dài các định dạng “xấu”, vì luôn có những định dạng mới hoặc cách viết phần mở rộng khác nhau.

### 5.2. Cẩn trọng với định dạng có nội dung chủ động

Một tệp SVG là văn bản XML có thể chứa nội dung chủ động và tương tác với môi trường trình duyệt nếu được phục vụ không an toàn. File HTML cũng có thể thực thi script; tài liệu văn phòng hoặc PDF có thể chứa cấu trúc nhúng/phức tạp.

Nếu mục đích chỉ là ảnh minh họa và PDF bài nộp:

- Không tự động cho phép thêm SVG/HTML chỉ vì chúng “cũng hiển thị được”.
- Không phục vụ tệp người dùng tải lên như nội dung web có toàn quyền chạy script trên origin chính.
- Với ảnh, cân nhắc dùng decoder an toàn rồi **tái mã hóa** sang định dạng được kiểm soát, đồng thời giới hạn pixel và xử lý metadata.
- Với tài liệu cần xem trước, cân nhắc cách ly hoặc chuyển đổi trong môi trường có giới hạn; việc chỉ đổi đuôi tệp **không** làm nội dung an toàn.

Chính sách cụ thể phụ thuộc sản phẩm, mức nhạy cảm của dữ liệu và khả năng vận hành. Không có một thao tác duy nhất bảo đảm mọi tệp “sạch tuyệt đối”.

## 6. Tên tệp và đường dẫn: đừng dùng dữ liệu người dùng làm vị trí lưu

Trình duyệt có thể gửi một tên tệp do người dùng cung cấp. Tên này là **metadata không đáng tin**, không phải đường dẫn lưu trữ mà server phải chấp nhận.

### Cách làm không nên

~~~text
storage_path = "/public/uploads/" + client_filename
save_file(storage_path)
~~~

Vấn đề có thể phát sinh:

- Tên tệp chứa ký tự đường dẫn hoặc chuỗi đặc biệt, gây rủi ro traversal nếu nối chuỗi thiếu kiểm soát.
- Hai người tải lên tệp trùng tên có thể ghi đè nhau.
- Tên tệp lộ dữ liệu cá nhân hoặc nội dung nội bộ.
- Lưu trực tiếp dưới thư mục công khai có thể cho người ngoài truy cập không cần phân quyền.
- Phần mở rộng do client đặt có thể khiến hệ thống phân phát tệp dưới kiểu nội dung không mong muốn.

### Cách làm phù hợp hơn

1. Tạo một **ID tệp riêng ở server**, độc lập tên gốc.
2. Lưu nội dung vào nơi **không tự động được web server công khai** hoặc kho đối tượng có cấu hình riêng tư.
3. Lưu metadata trong cơ sở dữ liệu: ID, người sở hữu, bài tập, kích thước, loại đã xác minh, trạng thái kiểm tra, thời điểm, tên hiển thị đã làm sạch nếu cần.
4. Khi trả tệp, tra cứu metadata và **kiểm tra quyền theo tài nguyên**.
5. Không cho tên gốc ảnh hưởng đến đường dẫn thật hoặc câu lệnh hệ thống.
6. Thiết lập cơ chế dọn dữ liệu tạm và tệp bị từ chối.

Ví dụ metadata nội bộ:

~~~text
file_id           = f_01XYZ...
assignment_id     = 42
owner_user_id     = [ID từ phiên đăng nhập đã kiểm tra]
storage_key       = private/submissions/f_01XYZ...
original_name     = bài-làm.pdf
verified_type     = application/pdf
size_bytes        = 734003
scan_status       = approved
~~~

Những giá trị trên chỉ minh họa mô hình dữ liệu; không phải schema bắt buộc cho mọi sản phẩm. Tên tệp gốc nếu được lưu hoặc hiển thị cũng phải xử lý như **văn bản người dùng**, không đưa trực tiếp vào HTML hoặc header HTTP chưa escape/encode.

## 7. Quy trình kiểm tra phía server theo nhiều lớp

Một pipeline an toàn cần có cơ chế từ chối sớm, giới hạn chi phí và không công khai nội dung trước khi hoàn thành kiểm tra.

~~~text
HTTP multipart request
       │
       ▼
Xác thực phiên / token và kiểm tra CSRF nếu dùng cơ chế phiên phù hợp
       │
       ▼
Xác quyền đối tượng, trạng thái bài nộp, quota
       │
       ▼
Kiểm tra tổng request và đọc luồng với giới hạn byte, số tệp, số phần
       │
       ▼
Tạo tệp tạm / vùng cách ly riêng tư, không thể truy cập trực tiếp
       │
       ▼
Xác minh định dạng + parse/giải mã có giới hạn
       │
       ▼
Quét/chuyển đổi theo chính sách; từ chối hoặc chờ duyệt nếu cần
       │
       ▼
Lưu file ID + metadata; kiểm tra consistency và trạng thái
       │
       ▼
Trả kết quả an toàn cho người dùng
~~~

### 7.1. Pseudocode diễn tả trách nhiệm

Đoạn sau là **mã giả mô tả logic**, không phải chương trình chạy được hoặc thư viện xử lý upload có sẵn. Server thật phải sử dụng bộ phân tích multipart đáng tin cậy, hỗ trợ streaming/giới hạn và các hàm quản lý storage cụ thể.

~~~text
handle_post_submission(request, assignment_id):
    user = authenticate_request(request)
    if user is None:
        reject(401, "Bạn cần đăng nhập.")

    assignment = database.find_assignment(assignment_id)
    if assignment is None:
        reject(404, "Không tìm thấy bài tập.")

    if not can_submit(user, assignment):
        reject(403, "Bạn không được nộp bài ở đây.")

    if not assignment.is_open_for_submission:
        reject(403, "Bài tập hiện không nhận bài nộp.")

    if not can_reserve_storage_quota(user, assignment):
        reject(403, "Đã vượt hạn mức lưu trữ.")

    files = parse_multipart_stream(
        request,
        max_file_count=2,
        max_each_file_bytes=5 * 1024 * 1024,
        max_total_file_bytes=8 * 1024 * 1024,
        max_text_field_bytes=SMALL_LIMIT,
        max_part_count=SMALL_LIMIT,
        temp_storage=PRIVATE_QUARANTINE
    )

    if files is invalid or not (1 <= count(files) <= 2):
        reject_with_cleanup(400, "Danh sách tệp không hợp lệ.")

    for each file in files:
        if not verify_allowed_format_and_parse_safely(file):
            reject_with_cleanup(415, "Định dạng tệp không được hỗ trợ.")

        if additional_security_review_required(file):
            mark_as_pending_review(file)

    persist_verified_metadata_and_private_objects(
        owner=user,
        assignment=assignment,
        files=files
    )

    return_success_or_pending_review_without_public_file_paths()
~~~

**Bổ sung bắt buộc khi triển khai thật:**

- Bộ đọc request phải dừng kịp thời khi quá giới hạn, kể cả khi request không có `Content-Length` đáng tin.
- Mọi nhánh lỗi phải xử lý dữ liệu tạm, quota đã giữ chỗ và tài nguyên dở dang.
- Nếu có xử lý bất đồng bộ, tệp đang chờ kiểm tra **chưa được cấp quyền xem công khai**.
- Việc xác quyền và quota có thể cần kiểm tra lại khi hoàn tất để tránh thay đổi trạng thái trong lúc xử lý.
- Cần bảo vệ trước yêu cầu song song vượt quota (đặt chỗ hoặc giao dịch phù hợp), không chỉ đọc tổng quota một lần rồi tin rằng nó không thay đổi.
- Tên lỗi trả người dùng không nên làm lộ thông tin nội bộ về quyền của tài khoản khác, đường dẫn lưu trữ hay cấu hình máy chủ.

### 7.2. Vì sao cần streaming hoặc cơ chế có giới hạn?

Một cách không nên:

~~~text
all_bytes = read_entire_request_into_memory_without_limit()
if length(all_bytes) > LIMIT:
    reject()
~~~

Ở đây server đã phải **đọc toàn bộ dữ liệu vào bộ nhớ** trước khi từ chối, nên một request lớn có thể gây áp lực tài nguyên.

Thay vào đó, xử lý theo luồng với bộ đếm byte và giới hạn:

~~~text
received = 0
for each chunk from incoming_file_stream:
    received += byte_length(chunk)
    if received > MAX_PER_FILE:
        abort_stream_and_cleanup()
    else:
        write_chunk_to_private_temp_storage(chunk)
~~~

Mã giả chỉ minh họa ý tưởng: một parser multipart thực tế còn cần **đếm byte tổng, số tệp, số phần, giới hạn trường và timeout**, không được chỉ đếm riêng từng luồng tệp.

## 8. Xử lý tệp trước khi cho phép xem lại

Một upload “được nhận request” chưa đồng nghĩa đã **được duyệt để phục vụ người dùng**.

### Trạng thái nên được mô hình hóa rõ

~~~text
receiving → quarantined → scanning → approved
                  │             │
                  └── rejected ◄─┘
~~~

Tùy loại dữ liệu và quy mô, sản phẩm có thể quét ngay trong request hoặc đưa tệp vào hàng đợi xử lý an toàn. Nếu chờ quét:

- Phản hồi người dùng cần nói rõ **“Đã nhận tệp, đang kiểm tra”**.
- Không tuyên bố **“Tệp đã an toàn và được xuất bản”** khi còn ở trạng thái pending.
- Tệp tạm không được đọc/tải xuống bằng một đường dẫn công khai.
- Trường hợp quét lỗi hoặc quá thời gian phải có chính sách retry, từ chối hoặc dọn tệp, không “mặc định duyệt” vì timeout.
- Cần có theo dõi và kiểm soát tài nguyên cho bộ quét/chuyển đổi.

**Không có chương trình quét nào bảo đảm phát hiện mọi nội dung độc hại.** Kiểm tra trước phục vụ, cách ly, giới hạn loại và áp dụng bản vá vẫn cần được duy trì cùng nhau.

### Phục vụ tệp và header HTTP

Khi người dùng **được phép tải xuống** một tệp riêng tư, server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="submission.pdf"
X-Content-Type-Options: nosniff
~~~

Đây là **ví dụ một phần** của response, không phải bộ header áp dụng nguyên xi cho mọi định dạng. Các header cần được chọn dựa trên loại tệp đã kiểm tra và mục đích phục vụ:

- `Content-Type` phải phản ánh loại đã xác minh, không đơn thuần lặp lại MIME do client gửi.
- `Content-Disposition: attachment` đề nghị trình duyệt tải về thay vì hiển thị nội dung trực tiếp; tên tệp phải được mã hóa/chuẩn hóa đúng và không đưa chuỗi nguy hiểm vào header.
- `X-Content-Type-Options: nosniff` giúp giảm một số rủi ro liên quan tới suy đoán MIME trong trình duyệt.
- Với nội dung cần hiển thị inline, phải xem xét loại tệp, chính sách origin, CSP/sandbox và khả năng thực thi nội dung chủ động.

Không coi `attachment` hoặc `nosniff` là **thay thế** cho phân quyền, kiểm tra nội dung hay vệ sinh dữ liệu.

### Không dùng thư mục công khai làm nơi lưu mặc định

Nếu tệp được ghi vào một thư mục mà máy chủ tĩnh tự phục vụ công khai, người biết URL có thể lấy tệp mà **không đi qua logic phân quyền**. Với bài nộp riêng tư, hãy dùng private storage hoặc cổng tải xuống bắt buộc kiểm tra quyền. Nếu hệ thống dùng đường dẫn tải xuống có chữ ký tạm thời, phải giới hạn phạm vi, thời hạn và quy trình cấp chữ ký; một URL có chữ ký cũng là một dạng thông tin cấp quyền cần được bảo vệ.

## 9. Bảo vệ chức năng nhận tệp khỏi lạm dụng

Ngoài các giới hạn tệp, server còn cần tính tới:

### 9.1. CSRF khi dùng phiên đăng nhập bằng cookie

Nếu chức năng dựa vào cookie được trình duyệt tự gửi kèm, cần cân nhắc kiểm soát **Cross-Site Request Forgery (CSRF)** thích hợp: token chống CSRF do server quản lý, cấu hình cookie như `SameSite`, kiểm tra Origin/Referer phù hợp và các lớp bảo vệ khác.

**Không** cho rằng `method="post"` hoặc `enctype="multipart/form-data"` tự bảo vệ trước CSRF. Cũng không được đặt một “mã bí mật server” cố định trong HTML rồi coi đó là bằng chứng an toàn.

### 9.2. Giới hạn tần suất và hạn mức

Một người có quyền tải lên vẫn có thể gửi quá nhiều yêu cầu, gây tốn dung lượng hoặc thời gian quét. Tùy ứng dụng, cần xét:

- Giới hạn số request theo tài khoản, IP hoặc khóa phù hợp.
- Quota lưu trữ theo người dùng/lớp.
- Giới hạn số tác vụ scan/chuyển đổi đồng thời.
- Thời hạn lưu tệp tạm, trạng thái pending và tệp mồ côi.
- Giám sát lỗi và dung lượng, log đủ để kiểm tra nhưng không ghi nội dung nhạy cảm.

Các ngưỡng phải dựa trên nghiệp vụ và hạ tầng thực tế, không lấy máy móc ngưỡng ví dụ của bài làm quy định chung.

### 9.3. Bảo vệ kho lưu trữ

Đối với tệp riêng tư:

- Chỉ tiến trình phù hợp được phép đọc/ghi vùng storage.
- Không lưu tệp ở vị trí thực thi mã ứng dụng.
- Sao lưu và xóa theo chính sách lưu giữ dữ liệu.
- Bảo vệ metadata và đường dẫn truy cập trước lỗi cấu hình quyền.
- Mã hóa khi truyền (HTTPS) và các biện pháp bảo vệ dữ liệu lưu trữ theo mức nhạy cảm.

Đừng bỏ qua dữ liệu ở đường đi **tải xuống**: một tệp đã được phép nộp vẫn phải được kiểm tra quyền mỗi khi được truy cập.

## 10. JavaScript phía client: hỗ trợ trải nghiệm, không thay thế server

Một đoạn JavaScript có thể đọc số tệp và dung lượng trước khi người dùng nhấn Gửi. Ví dụ dưới đây dùng **cùng chính sách minh họa**:

~~~html
<form id="upload" action="/assignments/42/submissions"
      method="post" enctype="multipart/form-data">
  <label for="files">Đính kèm bài làm</label>
  <p id="rules">
    Tối đa 2 tệp PNG, JPEG hoặc PDF.
    Mỗi tệp tối đa 5 MiB, tổng tối đa 8 MiB.
  </p>
  <input
    id="files"
    name="attachments"
    type="file"
    multiple
    accept=".png,.jpg,.jpeg,.pdf"
    required
    aria-describedby="rules">

  <p id="selection-status" role="status"></p>
  <button type="submit">Nộp bài</button>
</form>
~~~

~~~js
const uploadForm = document.getElementById("upload");
const fileInput = document.getElementById("files");
const status = document.getElementById("selection-status");

const MiB = 1024 * 1024;
const maxFiles = 2;
const maxFileBytes = 5 * MiB;
const maxTotalBytes = 8 * MiB;

function inspectSelection() {
  const files = Array.from(fileInput.files ?? []);
  const total = files.reduce((sum, file) => sum + file.size, 0);
  const overSized = files.some((file) => file.size > maxFileBytes);

  if (files.length === 0) {
    return { ok: false, message: "Hãy chọn ít nhất một tệp." };
  }
  if (files.length > maxFiles) {
    return { ok: false, message: "Chỉ được chọn tối đa 2 tệp." };
  }
  if (overSized) {
    return { ok: false, message: "Có tệp vượt quá 5 MiB." };
  }
  if (total > maxTotalBytes) {
    return { ok: false, message: "Tổng dung lượng vượt quá 8 MiB." };
  }
  return { ok: true, message: "Dung lượng đã đạt kiểm tra sơ bộ." };
}

fileInput.addEventListener("change", () => {
  status.textContent = inspectSelection().message;
});

uploadForm.addEventListener("submit", (event) => {
  const result = inspectSelection();
  status.textContent = result.message;
  if (!result.ok) {
    event.preventDefault();
  }
});
~~~

Đoạn mã:

1. Hỗ trợ người dùng **biết lỗi sớm** trước khi chờ mạng tải.
2. Không có `event.preventDefault()` nếu dung lượng và số lượng đạt kiểm tra sơ bộ, nên biểu mẫu vẫn gửi HTTP theo cơ chế HTML.
3. **Không tự xác minh** loại tệp bằng MIME hoặc đọc nội dung; mục tiêu là minh họa chính xác kiểm tra số lượng/dung lượng ở client.
4. Không thay đổi thực tế rằng client có thể bị sửa hoặc bỏ qua hoàn toàn.
5. Nếu JavaScript không chạy, HTML vẫn có nút submit; lúc đó **server phải thực thi lại mọi giới hạn**.

Các thông báo cần phản ánh **kiểm tra sơ bộ**, không tuyên bố “Tệp hợp lệ và an toàn” trước khi server xác minh.

### Những giới hạn của cách kiểm tra client

- `File.size` mô tả kích thước mà trình duyệt báo cho tệp đã chọn; đó là dữ liệu **phía client**.
- JavaScript ở trình duyệt không thể kiểm tra một HTTP request do chương trình khác gửi trực tiếp.
- Không thể dựa vào `accept` để chống việc đổi phần mở rộng tệp.
- Khi người dùng có thể chọn cùng lúc nhiều tệp, trình duyệt có thể chỉ gợi ý bộ chọn; giới hạn số tệp và kích thước **vẫn là trách nhiệm server**.

## 11. Phản hồi server: phân biệt “đã nhận”, “bị từ chối” và “đã duyệt”

Một biểu mẫu HTML thuần có thể tải lại trang hoặc điều hướng tới trang kết quả sau khi gửi. Máy chủ cần trả **thông báo có nghĩa**, không phải chỉ một mã HTTP khó hiểu.

### Ví dụ các trạng thái HTTP thường gặp

| Mã | Tình huống có thể dùng | Thông báo thân thiện |
| --- | --- | --- |
| `201 Created` | Bài nộp/tệp đã được tạo và đủ điều kiện ghi nhận theo chính sách. | “Đã nhận bài nộp.” |
| `202 Accepted` | Yêu cầu đã được tiếp nhận nhưng quét/xử lý còn chờ. | “Đã nhận tệp; hệ thống đang kiểm tra.” |
| `400 Bad Request` | Multipart sai cấu trúc hoặc thiếu trường cần thiết. | “Không đọc được dữ liệu gửi.” |
| `401 Unauthorized` | Chưa đăng nhập/xác thực hợp lệ. | “Bạn cần đăng nhập để nộp bài.” |
| `403 Forbidden` | Đã xác định người dùng nhưng không được phép làm thao tác. | “Bạn không có quyền nộp bài này.” |
| `404 Not Found` | Tài nguyên không tồn tại hoặc chính sách chọn không tiết lộ sự tồn tại. | “Không tìm thấy bài tập.” |
| `413 Content Too Large` | Dữ liệu request vượt giới hạn nhận của server/hạ tầng. | “Tệp hoặc tổng dữ liệu tải lên vượt giới hạn.” |
| `415 Unsupported Media Type` | Nội dung tệp hoặc loại media không được hệ thống hỗ trợ theo cách dùng mã này. | “Định dạng tệp không được chấp nhận.” |
| `422 Unprocessable Content` | Dữ liệu có cấu trúc hợp lệ nhưng không đáp ứng quy tắc nghiệp vụ. | “Số tệp hoặc thông tin bài nộp chưa hợp lệ.” |
| `429 Too Many Requests` | Gửi quá nhanh/quá nhiều lần. | “Bạn đã gửi quá nhiều lần; hãy thử lại sau.” |

Đây là **gợi ý ánh xạ**, không phải quy định mọi lỗi upload đều phải có một mã cố định. Chính sách API cần nhất quán, đặc biệt khi proxy và ứng dụng cùng có thể trả lỗi. Không để thông báo khẳng định đã thành công khi backend chỉ nhận request vào hàng đợi.

### Progressive enhancement: form hoạt động khi script không tải

Giả sử form:

~~~html
<form action="/assignments/42/submissions"
      method="post"
      enctype="multipart/form-data">
  <label for="work-file">Tệp bài làm</label>
  <input id="work-file" type="file" name="attachments" required>
  <button type="submit">Nộp bài</button>
</form>
~~~

Nếu máy chủ xử lý endpoint thật, người dùng có thể nộp bằng **HTTP form submission bản địa** mà không cần mã JavaScript.

Khi thất bại, server nên dựng một trang kết quả có heading, thông báo lỗi và hướng xử lý, ví dụ:

~~~html
<main>
  <h1>Chưa thể nhận bài nộp</h1>
  <p>
    Tệp vượt giới hạn 5 MiB.
    Hãy chọn tệp nhỏ hơn rồi gửi lại.
  </p>
  <a href="/assignments/42">Quay lại trang nộp bài</a>
</main>
~~~

Lưu ý: Trình duyệt **không cho phép ứng dụng tự phục hồi chính xác danh sách tệp trong input file** sau khi điều hướng như với một số trường văn bản. Khi cần gửi lại, hãy giải thích rõ người dùng có thể phải chọn tệp lại. Không cố tự gán đường dẫn tệp trên máy người dùng vào `<input type="file">`.

## 12. Kiểm tra quyền khi tải xuống hoặc xem trước

Upload an toàn mới giải quyết **đường vào**. Đường ra cần được bảo vệ tương tự.

Ví dụ endpoint tải xuống:

~~~text
GET /submissions/708/files/f_01XYZ
~~~

Server cần:

1. Xác thực người yêu cầu.
2. Tra cứu tệp theo ID nội bộ và trạng thái `approved` nếu chính sách yêu cầu.
3. Kiểm tra người đó có quyền xem **bài nộp 708** và **tệp f_01XYZ** hay không.
4. Nếu có quyền, đọc từ private storage và phục vụ bằng kiểu nội dung/headers phù hợp.
5. Nếu không có quyền, từ chối; không gửi metadata nhạy cảm hoặc đường dẫn lưu trữ thật.

**Không** làm:

~~~text
GET /uploads/private/f_01XYZ.pdf
→ web server luôn trả nội dung mà không cần kiểm tra quyền
~~~

Chỉ cần một URL trực tiếp bỏ qua xác quyền là toàn bộ quy trình xác quyền tại endpoint upload trở nên không đủ cho yêu cầu bảo mật dữ liệu.

### Một người có quyền tải lên chưa chắc có quyền tải về mọi tệp

Ví dụ người hướng dẫn có thể xem bài của lớp mình, nhưng không được xem bài của lớp khác. Một học viên có thể xem lại bài của bản thân nhưng không được xem bài của học viên khác. Phân quyền phải theo **tài nguyên cụ thể**, không chỉ theo tên vai trò chung “teacher” hoặc “student”.

## 13. Mô hình kiểm thử: trường hợp thường, biên và bị từ chối

Để kiểm tra chức năng một cách có hệ thống, chuẩn bị **tệp thử nghiệm do nhóm tự tạo**, không sử dụng dữ liệu riêng tư hoặc tệp độc hại thật.

### 13.1. Ma trận kiểm thử server

| Tình huống | Điều phải được kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Học viên được phép, một PNG 1 MiB hợp lệ | Xác thực, quyền, loại, dung lượng | Được nhận theo trạng thái duyệt phù hợp. |
| Học viên được phép, hai tệp 4 MiB + 4 MiB hợp lệ | Tổng đúng 8 MiB | Không bị từ chối chỉ vì vượt **tổng dung lượng tệp**. |
| Một tệp 5 MiB hợp lệ | Đúng giới hạn từng tệp | Không bị từ chối chỉ vì bằng đúng 5 MiB. |
| Một tệp 5 MiB + 1 byte | Giới hạn riêng tệp | Bị từ chối. |
| Hai tệp 5 MiB + 4 MiB | Tổng vượt 8 MiB | Bị từ chối. |
| Ba tệp nhỏ | Số lượng vượt 2 | Bị từ chối. |
| Đổi tên tệp văn bản thành `.pdf` | Phân tích nội dung thật | Không được chấp nhận như PDF chỉ vì tên đuôi. |
| MIME khai báo không khớp nội dung | Không tin client | Kiểm tra theo nội dung và chính sách định dạng. |
| Người dùng chưa đăng nhập | Authentication | Bị từ chối. |
| Học viên không thuộc lớp có bài tập 42 | Authorization | Bị từ chối. |
| Bài tập đã đóng | Trạng thái nghiệp vụ | Bị từ chối. |
| Người khác thử tải tệp riêng tư đã duyệt | Quyền ở endpoint tải xuống | Bị từ chối. |
| Không có `Content-Length` hoặc nhận dữ liệu theo luồng | Bộ đếm byte thực tế | Vẫn áp dụng giới hạn. |
| Request có nhiều phần văn bản rất lớn | Giới hạn số phần/trường | Bị từ chối theo chính sách. |
| Hai upload song song gần hết quota | Tính nhất quán quota | Không thể vượt quota do tranh chấp. |
| Quét thất bại hoặc timeout | Trạng thái pending/quarantine | Không vô tình công khai tệp chưa duyệt. |

**Phân biệt trong kiểm thử:** Một tệp có kích thước đúng 5 MiB nhưng nhiều phần bao gói multipart có thể khiến **request body** lớn hơn 5 MiB; kiểm tra cần xác định chính xác tầng nào đang từ chối, tránh ghi nhầm “tệp quá lớn”.

### 13.2. Kiểm tra phía trình duyệt

1. Mở biểu mẫu bằng trình duyệt và thử chọn một tệp hợp lệ.
2. Quan sát nhãn, thông tin định dạng, số lượng và dung lượng giới hạn.
3. Dùng **Tab** để focus vào input file và nút gửi; kiểm tra thông báo có thể hiểu được mà không phụ thuộc màu sắc.
4. Chọn nhiều tệp; kiểm tra thông báo client nếu có JavaScript.
5. Tắt JavaScript: biểu mẫu vẫn có nút gửi và server vẫn **tự kiểm tra**.
6. Tắt CSS: hướng dẫn, nhãn và nút vẫn ở thứ tự đọc hợp lý.
7. Giả lập kết nối chậm: người dùng có biết đang tải lên và liệu request thành công hay thất bại không?
8. Khi server từ chối, thông báo có nói rõ cách sửa: giảm dung lượng, đổi loại tệp hoặc đăng nhập không?

### 13.3. DevTools và Network

Khi có server thử nghiệm:

1. Mở **DevTools → Network** trước khi nhấn nút gửi.
2. Tìm request POST đến endpoint đã cấu hình.
3. Xác nhận kiểu request là multipart và những trường có tên mong đợi.
4. Xem **status code** và phản hồi; không cần hiển thị nội dung tệp riêng tư trong báo cáo thử nghiệm.
5. So sánh một trường hợp hợp lệ với trường hợp bị từ chối do dung lượng hoặc quyền.
6. Nếu proxy trả `413` trước khi đến ứng dụng, kiểm tra cấu hình tầng nhận request; không khẳng định code nghiệp vụ đã chạy.
7. Kiểm tra log server có đủ thông tin chẩn đoán nhưng **không ghi token, mật khẩu, toàn bộ nội dung tệp hoặc dữ liệu nhạy cảm**.

Trong thực tế, tài khoản thử nghiệm phải được tạo đúng quyền; không dùng dữ liệu hay tài khoản của người khác để kiểm tra.

## 14. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao chưa đúng? | Cách xử lý |
| --- | --- | --- |
| “Input có `accept` nên server chỉ nhận PDF.” | `accept` chỉ gợi ý bộ chọn file phía client. | Server tự xác minh định dạng thật. |
| “JavaScript đã chặn tệp quá lớn.” | Request có thể được gửi không qua script. | Giới hạn byte trên server và hạ tầng. |
| Chỉ kiểm tra đã đăng nhập | Người dùng có thể thiếu quyền với bài tập cụ thể. | Xác quyền đối tượng và hành động. |
| Tin `assignmentId` hoặc `role` trong hidden input | Client sửa được. | Tra cứu quyền từ nguồn dữ liệu server. |
| Chỉ kiểm tra phần mở rộng `.pdf` | Tên có thể đổi và tệp có thể không hợp lệ. | Allowlist + nhận diện/parse thực tế. |
| Tin MIME khai báo trong multipart | MIME có thể do client tự đặt. | Xác minh nội dung. |
| Chỉ xem magic bytes | Header phù hợp không chứng minh tệp an toàn. | Parser có giới hạn và kiểm soát bổ sung theo loại. |
| Chỉ giới hạn mỗi tệp | Hai tệp hợp lệ riêng lẻ có thể vượt tổng cho phép. | Thêm tổng byte và số tệp. |
| Đặt HTTP body limit bằng chính tổng tệp | Multipart có overhead làm từ chối dữ liệu hợp lệ. | Đặt các giới hạn nhiều tầng có dự trù phù hợp. |
| Chỉ dựa vào `Content-Length` | Không thay thế việc đếm byte đã nhận. | Enforce giới hạn khi đọc luồng. |
| Đọc toàn bộ request vào RAM rồi mới từ chối | Tốn bộ nhớ trước khi kiểm tra. | Streaming/parser có giới hạn. |
| Không xét tệp nén hoặc ảnh có kích thước giải mã lớn | Có thể tiêu thụ nhiều CPU/RAM dù byte tải lên ít. | Giới hạn sau giải mã theo định dạng. |
| Nối `original_filename` vào đường dẫn công khai | Rủi ro tên bất thường, ghi đè và lộ tệp. | ID do server tạo, private storage, metadata riêng. |
| Quét đang chờ nhưng đã có URL xem công khai | Có thể phục vụ nội dung chưa được kiểm tra. | Cách ly và chỉ mở quyền khi đã được duyệt. |
| Không kiểm tra quyền ở endpoint tải xuống | Người khác biết URL có thể lấy tệp. | Xác quyền ở **mọi** đường truy cập nội dung. |
| Nghĩ `Content-Disposition: attachment` đủ an toàn | Header chỉ ảnh hưởng cách trình duyệt xử lý; không thay kiểm tra. | Kết hợp kiểm tra nội dung, quyền và chính sách phục vụ. |
| Gửi `201` khi đang chờ quét nhưng thông báo “đã xuất bản” | Trạng thái không trung thực với tiến trình. | Phân biệt accepted/pending/approved. |
| Quota không tính các request đồng thời | Hai upload cùng lúc có thể cùng vượt qua kiểm tra sơ bộ. | Đặt chỗ/kiểm soát nhất quán quota. |
| Ghi token và nội dung tệp vào log | Có thể làm lộ dữ liệu nhạy cảm. | Log metadata tối thiểu và áp dụng quyền truy cập log. |

## 15. Bài tập thực hành

### Bài 1: Phân loại kiểm tra client và server

Một nhóm phát triển đề xuất:

1. Đặt `accept=".pdf"` cho input file.
2. Dùng JavaScript từ chối tệp lớn hơn 5 MiB.
3. Kiểm tra người nộp thuộc lớp của bài tập trong database.
4. Phân tích byte tệp bằng parser PDF được giới hạn tài nguyên.
5. Chặn tổng dữ liệu tệp vượt 8 MiB ngay khi streaming.

**Yêu cầu:** Phân loại từng kiểm tra là hỗ trợ client hay bắt buộc phía server. Cho biết bước nào một mình vẫn chưa đủ.

### Bài 2: Giải bài toán dung lượng

Chính sách giả định: **tối đa 2 tệp**, **tối đa 5 MiB mỗi tệp**, **tổng tối đa 8 MiB**.

Với từng tổ hợp, hãy cho biết **đạt hay không đạt giới hạn số lượng/dung lượng**:

~~~text
A. 1 tệp 5 MiB
B. 2 tệp: 5 MiB và 3 MiB
C. 2 tệp: 4 MiB và 4,5 MiB
D. 1 tệp 5 MiB + 1 byte
E. 3 tệp: 1 MiB, 1 MiB, 1 MiB
~~~

Giải thích vì sao đạt giới hạn dung lượng **không có nghĩa tệp đã được chấp nhận cuối cùng**.

### Bài 3: Phát hiện lỗi phân quyền

Endpoint `GET /submissions/708/files/abc` chỉ kiểm tra rằng người gọi đã đăng nhập, rồi gửi nội dung tệp về trình duyệt.

**Yêu cầu:** Chỉ ra lỗ hổng logic, xác định những quan hệ nào server cần kiểm tra và nêu lý do một URL dài/khó đoán không thay thế được phân quyền.

### Bài 4: Phân biệt tên, MIME và nội dung

Người dùng gửi tệp `homework.pdf` với `Content-Type: application/pdf`. Bộ phân tích server nhận thấy nội dung thực **không phải cấu trúc PDF hợp lệ**.

**Yêu cầu:** Server có nên lưu như PDF để xem trước không? Hãy đề xuất phản hồi phù hợp và giải thích vì sao hai thông tin từ client không đủ.

### Bài 5: Thiết kế HTML tải bài nộp

**Yêu cầu:** Viết một biểu mẫu dùng `method="post"`, `enctype="multipart/form-data"`, input file có `name="attachments"`, nhãn, hướng dẫn giới hạn, `multiple`, `accept` cho PNG/JPEG/PDF và nút gửi. Không cần viết JavaScript. Chỉ rõ server phải kiểm tra những gì ngoài HTML.

### Bài 6: Phân biệt request body và tổng byte tệp

Một reverse proxy từ chối request lớn hơn **8 MiB**, trong khi nghiệp vụ cho phép **2 tệp, tổng 8 MiB**.

**Yêu cầu:** Giải thích tại sao hai tệp đúng tổng 8 MiB có thể bị từ chối bởi proxy. Nêu cách cấu hình kiểm soát nhiều tầng mà vẫn bảo vệ server.

### Bài 7: Viết kế hoạch kiểm thử

Hệ thống đang chờ quét tệp trong kho cách ly. **Yêu cầu:** Đưa ra ít nhất năm ca kiểm thử xoay quanh: xác quyền, số tệp, loại thật, dung lượng, quyền tải xuống và việc không công khai tệp chưa được duyệt.

### Bài 8: Phân tích phản hồi server

Người dùng gửi tệp qua form. Server chỉ mới lưu vào vùng cách ly và chuyển cho bộ quét bất đồng bộ.

**Yêu cầu:** Chọn cách diễn đạt phản hồi: “Đã xuất bản an toàn” hay “Đã nhận tệp, đang kiểm tra”? Khi nào có thể thông báo tệp sẵn sàng xem/tải về?

## 16. Tự đối chiếu bài tập

**Bài 1:** `accept` và JavaScript `File.size` là **hỗ trợ client**; bước tra quan hệ học viên–lớp, xác minh nội dung bằng parser có giới hạn và đếm byte streaming là **trách nhiệm phía server**. Không bước đơn lẻ nào đủ bảo vệ toàn bộ hệ thống: vừa cần quyền đúng, vừa cần loại/dung lượng hợp lệ, vừa cần lưu trữ và truy cập an toàn.

**Bài 2:**

| Ca | Kết quả theo số lượng và dung lượng | Lý do |
| --- | --- | --- |
| A | Đạt | 5 MiB bằng giới hạn từng tệp, tổng không vượt 8 MiB. |
| B | Đạt | 5 + 3 = 8 MiB, hai tệp. |
| C | Không đạt | 4 + 4,5 = 8,5 MiB, vượt tổng 8 MiB. |
| D | Không đạt | 5 MiB + 1 byte vượt giới hạn từng tệp. |
| E | Không đạt | Có 3 tệp, vượt tối đa 2. |

Tệp ở các ca đạt vẫn cần xác quyền, loại/định dạng hợp lệ, trạng thái bài tập và quota trước khi chấp nhận.

**Bài 3:** Kiểm tra “đã đăng nhập” không đủ; server cần bảo đảm người gọi có quyền xem **bài nộp 708** và **tệp abc** cụ thể, căn cứ chủ sở hữu hoặc quan hệ người hướng dẫn–lớp. ID khó đoán không thay thế kiểm tra tài nguyên; người khác có thể biết URL qua chia sẻ, log hoặc lỗi giao diện.

**Bài 4:** Không lưu và phục vụ như một PDF đã xác minh. Tên và MIME do client khai báo có thể sai hoặc bị sửa. Server nên từ chối với thông báo như “Tệp không phải PDF hợp lệ” hoặc “Định dạng không được hỗ trợ”; có thể dùng mã `415` hoặc mã lỗi được API quy định nhất quán.

**Bài 5 – một phương án:**

~~~html
<form action="/assignments/42/submissions"
      method="post" enctype="multipart/form-data">
  <p id="rules">Tối đa 2 tệp PNG/JPEG/PDF; mỗi tệp tối đa
    5 MiB, tổng tối đa 8 MiB.</p>
  <label for="work-files">Đính kèm bài làm</label>
  <input
    id="work-files"
    type="file"
    name="attachments"
    multiple
    required
    accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
    aria-describedby="rules">
  <button type="submit">Nộp bài</button>
</form>
~~~

Server vẫn cần xác thực, xác quyền bài tập, kiểm tra định dạng thực, số tệp/dung lượng, quota, xử lý tệp có giới hạn, lưu riêng tư và phân quyền khi tải xuống.

**Bài 6:** Multipart có overhead ngoài nội dung tệp, nên request body có thể lớn hơn 8 MiB dù tổng byte của các tệp bằng 8 MiB. Cần đặt **body limit của proxy** có dự trù hợp lý, đồng thời server phải enforce riêng **tối đa 5 MiB/tệp**, **8 MiB tổng tệp**, **2 tệp**, giới hạn số phần và trường văn bản; không được chỉ nới proxy rồi bỏ giới hạn ứng dụng.

**Bài 7:** Ví dụ: người không thuộc lớp bị từ chối; gửi 3 tệp bị từ chối; tệp văn bản đổi tên `.pdf` bị từ chối khi parse; tệp lớn hơn 5 MiB bị từ chối; 2 tệp tổng lớn hơn 8 MiB bị từ chối; người không có quyền tải xuống không lấy được nội dung; tệp đang chờ scan không có URL công khai. Có thể thêm ca upload song song gần hết quota và scan timeout.

**Bài 8:** Khi mới cách ly và quét, thông báo đúng là **“Đã nhận tệp, đang kiểm tra”**. Chỉ thông báo sẵn sàng theo chính sách khi tệp đã qua những kiểm tra bắt buộc và quyền truy cập được thiết lập đúng. Không hứa “an toàn tuyệt đối” kể cả khi tệp đã được duyệt.

## 17. Checklist trước khi triển khai

- [ ] Form có `method="post"`, `enctype="multipart/form-data"`, `name` trên input file và nhãn rõ ràng.
- [ ] Các giới hạn hiển thị cho người dùng **khớp với quy định server**, đơn vị MiB/MB được giải thích nhất quán.
- [ ] Không coi `accept`, `required` hay JavaScript là bằng chứng tệp hợp lệ.
- [ ] Xác thực người dùng và kiểm tra quyền theo **đúng tài nguyên, hành động và trạng thái**.
- [ ] Kiểm soát CSRF theo mô hình xác thực/phiên phù hợp.
- [ ] Có giới hạn byte request ở hạ tầng, giới hạn byte thực tế trong streaming/parser và thời gian nhận.
- [ ] Có giới hạn số tệp, dung lượng từng tệp, tổng dung lượng tệp, số multipart part, trường văn bản và quota.
- [ ] Phân tích loại tệp thực, không chỉ tin đuôi hoặc MIME do client khai báo.
- [ ] Có parser/decoder phù hợp, cập nhật và giới hạn tài nguyên theo định dạng.
- [ ] Nội dung cần kiểm tra thêm được cách ly, quét/chuyển đổi và chỉ duyệt đúng trạng thái.
- [ ] Không dùng tên tệp gốc để tạo đường dẫn lưu trữ công khai hoặc thực thi được.
- [ ] Có file ID do server tạo, metadata chính xác, private storage, dọn tệp tạm khi lỗi.
- [ ] Có kiểm soát nhất quán quota khi nhiều upload xảy ra đồng thời.
- [ ] Endpoint xem/tải xuống/thay thế/xóa đều **tự kiểm tra quyền**, không dựa vào URL khó đoán.
- [ ] Header HTTP trả tệp phản ánh loại đã xác minh; không trực tiếp dùng tên/loại từ client.
- [ ] Phản hồi phân biệt chưa nhận, bị từ chối, đang kiểm tra và đã duyệt; không báo thành công sớm.
- [ ] Có kiểm thử yêu cầu hợp lệ, vượt ngưỡng, sai loại, không có quyền, mạng lỗi, pending scan và tải xuống trái phép.
- [ ] Thông báo lỗi có thể hiểu bằng chữ và sử dụng được khi CSS hoặc JavaScript tải chậm hoặc không hoạt động.
- [ ] Không ghi dữ liệu bí mật hoặc nội dung tệp nhạy cảm vào log, Console hay báo cáo thử nghiệm.
- [ ] Server thực thi mọi kiểm tra cần thiết **dù request không xuất phát từ biểu mẫu HTML của ứng dụng**.

**Ghi nhớ:** HTML đưa ra giao diện chọn và gửi tệp; JavaScript giúp báo lỗi sớm; **máy chủ mới là nơi quyết định ai có quyền, tệp thực sự chứa gì và được nhận bao nhiêu dữ liệu**. Một tính năng tải tệp đáng tin cậy phải kiểm tra từ đầu vào đến nơi lưu trữ và đường tải xuống, đồng thời giữ trải nghiệm dễ hiểu khi mạng chậm hoặc tài nguyên gặp lỗi.
