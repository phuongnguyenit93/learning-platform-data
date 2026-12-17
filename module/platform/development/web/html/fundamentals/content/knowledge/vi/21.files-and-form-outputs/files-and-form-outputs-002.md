# accept như gợi ý lựa chọn thay vì bảo đảm tính hợp lệ của tệp

Một biểu mẫu nộp bài tập có thể yêu cầu ảnh PNG/JPEG; một biểu mẫu gửi hồ sơ có thể yêu cầu PDF. HTML cung cấp thuộc tính `accept` trên `<input type="file">` để **gợi ý những loại tệp mà người dùng nên chọn**. Khi mở hộp chọn tệp, trình duyệt và hệ điều hành có thể dùng gợi ý đó để lọc danh sách tệp hoặc điều chỉnh giao diện chọn ảnh, video, âm thanh.

Tuy nhiên, **`accept` không phải một cơ chế xác thực nội dung tệp**. Người dùng có thể thay đổi bộ lọc trong hộp chọn, kéo thả tệp qua giao diện riêng, hoặc gửi yêu cầu HTTP được tạo ngoài trang. Tệp được đặt tên `anh.png` cũng chưa chắc chứa dữ liệu ảnh PNG hợp lệ. Một hệ thống tải tệp lên cần phân biệt **gợi ý ở giao diện**, **kiểm tra sơ bộ trong trình duyệt** và **kiểm tra bắt buộc tại máy chủ**.

Bài này thuộc chương **Tệp và kết quả biểu mẫu** của module **WEB_HTML**. Module hướng tới tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời giúp hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi kết nối chậm hoặc gặp lỗi. Trọng tâm ở đây là **cách dùng `accept` đúng vai trò, gửi tệp an toàn và cung cấp kết quả dễ hiểu khi quá trình tải lên thất bại**.

Sau bài học, bạn có thể:

- Viết `<input type="file" accept="...">` với phần mở rộng, MIME type hoặc nhóm wildcard phù hợp.
- Giải thích tại sao bộ lọc trong file picker **không bảo đảm** rằng tệp được chọn có định dạng hợp lệ.
- Kết hợp đúng `accept`, `required`, `multiple`, `name`, `method="post"` và `enctype="multipart/form-data"`.
- Dùng File API để kiểm tra sơ bộ dung lượng, tên hoặc MIME tại trình duyệt **mà không tin các giá trị đó như chứng cứ bảo mật**.
- Mô tả quy trình kiểm tra phía máy chủ đối với loại tệp, kích thước, nội dung, quyền truy cập, lưu trữ và xử lý kết quả.
- Thiết kế biểu mẫu tải tệp có nhãn, hướng dẫn, thông báo lỗi và đường hoạt động cơ bản khi JavaScript hoặc tài nguyên ngoài trang gặp lỗi.
- Thử các tình huống như đổi phần mở rộng, chọn sai định dạng, mạng gián đoạn hoặc máy chủ từ chối tệp.

## 1. Input file là điều khiển chọn tệp, không phải công cụ xác thực

Mẫu đơn giản nhất:

```html
<form action="/nop-anh" method="post" enctype="multipart/form-data">
  <label for="anh-minh-hoa">Chọn ảnh minh họa</label>
  <input
    id="anh-minh-hoa"
    name="image"
    type="file"
    accept="image/png,image/jpeg"
    required
  >
  <button type="submit">Tải ảnh lên</button>
</form>
```

Ý nghĩa của từng thành phần:

- `<input type="file">` tạo điều khiển để người dùng chọn một hoặc nhiều tệp từ thiết bị, tùy cấu hình.
- `accept="image/png,image/jpeg"` cho trình duyệt biết biểu mẫu **mong muốn tệp PNG hoặc JPEG**.
- `id` kết nối input với `<label for>`; người dùng có thể chọn nhãn để đưa focus hoặc kích hoạt điều khiển, tùy môi trường.
- `name="image"` là tên trường dùng khi trình duyệt xây dựng dữ liệu gửi tới máy chủ.
- `required` yêu cầu người dùng chọn tệp trước lượt gửi có kiểm tra ràng buộc của trình duyệt.
- `method="post"` và `enctype="multipart/form-data"` phù hợp với luồng gửi tệp qua biểu mẫu HTML thông thường.
- Nút `type="submit"` gửi biểu mẫu. Việc gửi thành công còn phụ thuộc endpoint, mạng và máy chủ xử lý.

**Đường dẫn `/nop-anh` chỉ là ví dụ.** Để mã thực sự tải được ảnh lên, ứng dụng phải triển khai một endpoint nhận tệp, kiểm tra và trả phản hồi. Một trang HTML đơn lẻ không thể xác nhận ảnh đã được lưu an toàn trên máy chủ.

### 1.1. Vì sao trình duyệt không được tự chọn tệp trên máy người dùng?

Vì lý do quyền riêng tư và bảo mật, trang web không được tùy ý đọc mọi tệp trên ổ đĩa. Người dùng phải chọn hoặc cấp quyền truy cập tệp theo một cơ chế trình duyệt hỗ trợ. Thuộc tính `accept` chỉ giúp điều hướng việc **chọn loại tệp**, không cấp thêm quyền đọc thư mục và không cho trang web đọc nội dung bất kỳ tệp nào trên thiết bị.

### 1.2. type="file" khác input văn bản ở đâu?

Với `<input type="text">`, `value` thể hiện chuỗi người dùng nhập. Với `<input type="file">`, thông tin cần dùng nằm trong danh sách tệp `files` khi có lựa chọn. Thuộc tính `value` không phải một đường dẫn thật đáng tin cậy trên thiết bị; nhiều trình duyệt hiển thị tiền tố giả như `C:\fakepath\` vì lý do riêng tư.

Không tạo đường dẫn tệp từ `input.value` hoặc gửi đường dẫn này như chứng cứ rằng tệp tồn tại. Trình duyệt không cho script tự ý đặt một đường dẫn tùy chọn vào file input để đọc tệp của người dùng.

## 2. Cú pháp accept: phần mở rộng, MIME và wildcard

`accept` nhận một **danh sách các đặc tả loại tệp**, phân tách bằng dấu phẩy. Những dạng quan trọng gồm:

1. **Phần mở rộng tệp**, bắt đầu bằng dấu chấm, ví dụ `.pdf`, `.png`, `.jpg`.
2. **MIME type cụ thể**, ví dụ `application/pdf`, `image/png`, `image/jpeg`, `audio/mpeg`.
3. **Nhóm wildcard chuyên biệt**, như `image/*`, `audio/*`, `video/*`.

Ví dụ:

```html
<!-- Chỉ gợi ý chọn tệp PDF. -->
<input type="file" accept=".pdf">

<!-- Gợi ý dựa trên MIME PDF. -->
<input type="file" accept="application/pdf">

<!-- Kết hợp phần mở rộng với MIME. -->
<input type="file" accept=".pdf,application/pdf">

<!-- Chỉ mong ảnh PNG hoặc JPEG. -->
<input type="file" accept=".png,.jpg,.jpeg,image/png,image/jpeg">

<!-- Gợi ý mọi loại ảnh mà môi trường chọn tệp nhận diện. -->
<input type="file" accept="image/*">

<!-- Gợi ý âm thanh hoặc video. -->
<input type="file" accept="audio/*,video/*">
```

Cú pháp gợi nhớ:

```text
accept="<loại-1>,<loại-2>,<loại-3>"

<loại> có thể là:
  .pdf
  .png
  image/png
  application/pdf
  image/*
  audio/*
  video/*
```

Mỗi phần là một **đặc tả loại tệp mong muốn**. Giá trị được liệt kê bằng dấu phẩy, **không** phải một danh sách token ngăn bởi khoảng trắng như thuộc tính `autocomplete`.

### 2.1. Bảng chọn giá trị theo yêu cầu

| Mục tiêu giao diện | Giá trị accept minh họa | Ghi chú |
| --- | --- | --- |
| Chỉ nhận PDF | `.pdf,application/pdf` | Đủ rõ cho hướng dẫn người dùng; vẫn kiểm tra nội dung ở server. |
| Chỉ nhận PNG và JPEG | `.png,.jpg,.jpeg,image/png,image/jpeg` | Gồm hai phần mở rộng phổ biến của JPEG. |
| Cho phép ảnh nói chung | `image/*` | Có thể bao gồm định dạng mà hệ thống chưa xử lý được, như HEIC hoặc SVG tùy môi trường. |
| Chỉ nhận tệp MP3 | `.mp3,audio/mpeg` | MIME không chứng minh codec và dữ liệu thực. |
| Chỉ nhận video MP4 | `.mp4,video/mp4` | MP4 là container; codec trong tệp có thể khác nhau. |
| Chấp nhận tệp .doc hoặc .docx | `.doc,.docx,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document` | Ví dụ định dạng tài liệu phổ biến, cần kiểm tra phù hợp với hệ thống. |
| Âm thanh nói chung | `audio/*` | Gợi ý rộng, không đồng nghĩa server hỗ trợ mọi định dạng âm thanh. |

Không có giá trị `accept` chung hoàn hảo cho mọi ứng dụng. Danh sách phải khớp với **những định dạng mà máy chủ thật sự xử lý và lưu trữ được**.

### 2.2. Có phải chỉ cần đổi phần mở rộng thành .pdf?

Không. Đổi tên tệp `ghi-chu.txt` thành `ghi-chu.pdf` **không biến nội dung văn bản thuần thành cấu trúc tài liệu PDF hợp lệ**. Bộ lọc hộp chọn có thể dựa vào tên tệp hoặc thông tin loại do hệ điều hành cung cấp, nhưng nội dung tệp vẫn như cũ.

Tương tự, một tệp tên `anh.jpg` có thể chứa dữ liệu không phải JPEG. Vì vậy, danh sách phần mở rộng trong `accept` chỉ là **gợi ý phù hợp ở giao diện chọn**.

### 2.3. Không tự bịa cú pháp wildcard

Những giá trị sau **không nên dùng** như thể chúng là cú pháp chuẩn của HTML:

```html
<!-- Không phải danh sách hợp lệ cho mọi loại tệp. -->
<input type="file" accept="*/*">

<!-- Không phải cách liệt kê chuẩn bằng dấu chấm phẩy. -->
<input type="file" accept=".png;.jpg">

<!-- Không phải cách viết MIME dạng mở rộng trực tiếp. -->
<input type="file" accept="png,jpg">

<!-- Không dùng các token tùy ý. -->
<input type="file" accept="photo,document">
```

Nếu muốn **không lọc theo loại**, thường chỉ cần **bỏ thuộc tính `accept`**. Nếu muốn chọn nhiều loại cụ thể, liệt kê những phần mở rộng hoặc MIME chuẩn tương ứng, phân tách bằng dấu phẩy.

### 2.4. Giá trị trùng lặp hoặc quá rộng

Một danh sách có các mục chồng lấn không làm quy trình bảo mật chặt hơn. Chẳng hạn:

```html
<input type="file"
       accept="image/*,image/png,.png">
```

`image/*` đã gợi ý một nhóm ảnh rộng, nên bổ sung `image/png` không **giới hạn nhóm đó lại**. Đây vẫn là danh sách gợi ý **cho phép chọn theo bất kỳ đặc tả phù hợp nào**, không phải phép giao “chỉ PNG”. Nếu máy chủ chỉ hỗ trợ PNG, hãy dùng danh sách chặt như `.png,image/png` và kiểm tra thực tế ở server.

## 3. accept là gợi ý file picker, không phải ràng buộc hợp lệ

Sự khác biệt quan trọng:

```text
Người viết HTML khai báo accept
              |
              v
Trình duyệt/hệ điều hành dùng làm GỢI Ý CHỌN TỆP
              |
              v
Người dùng có thể chọn một tệp
              |
              v
Trình duyệt có thể gửi dữ liệu tệp nếu form được gửi
              |
              v
MÁY CHỦ phải xác thực nội dung và quyền xử lý tệp
```

`accept` **không** có nghĩa "trình duyệt sẽ bảo đảm chỉ gửi ảnh hợp lệ". Những lý do chính:

- **Bộ lọc có thể được thay đổi:** một số hộp chọn tệp có tùy chọn hiển thị tất cả tệp hoặc cho người dùng vượt bộ lọc.
- **Trình duyệt và hệ điều hành khác nhau:** MIME/đuôi tệp được nhận diện khác nhau, nhất là trên thiết bị di động hoặc trình quản lý tệp riêng.
- **Kéo thả hoặc giao diện tùy biến:** file input không phải bộ lọc đáng tin cậy cho mọi đường đưa tệp vào ứng dụng.
- **Dữ liệu có thể bị giả mạo:** một người dùng hoặc chương trình có thể gửi yêu cầu HTTP trực tiếp, không đi qua hộp chọn của trang.
- **Tên tệp và MIME metadata có thể sai:** file `anh.png` không nhất thiết chứa PNG, và `File.type` có thể trống hoặc không phản ánh nội dung.
- **Tệp có cấu trúc hỏng hoặc chứa nội dung nguy hiểm:** ngay cả khi nhận diện đúng nhóm định dạng, file vẫn cần được kiểm tra khả năng xử lý và an toàn trước khi dùng.

### 3.1. accept không tham gia constraint validation như required

Xét đoạn HTML:

```html
<form action="/upload" method="post" enctype="multipart/form-data">
  <label for="pdf-only">Tệp PDF</label>
  <input id="pdf-only"
         name="document"
         type="file"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Gửi tệp</button>
</form>
```

Nếu không chọn tệp, `required` có thể khiến trình duyệt chặn gửi và thông báo cần chọn tệp. Nhưng nếu người dùng **chọn được một tệp sai loại** dù `accept` yêu cầu PDF, thì riêng thuộc tính `accept` **không tạo ra quy tắc constraint validation bắt buộc** tương tự `typeMismatch` cho email.

Vì thế:

- `required` có thể kiểm tra **đã có tệp được chọn chưa**.
- `accept` giúp **gợi ý định dạng khi chọn tệp**.
- Kiểm tra tệp thực sự đúng định dạng/giới hạn/phù hợp chính sách vẫn phải làm **ở server**.

Đừng nghĩ `input.checkValidity()` trả `true` nghĩa là tệp đã được kiểm tra chữ ký nội dung, độ lớn hoặc an toàn. API kiểm tra ràng buộc HTML không làm việc đó.

### 3.2. formnovalidate và novalidate cũng không xác thực file

Một biểu mẫu tải tệp có thể dùng `novalidate` hoặc nút gửi có `formnovalidate` để bỏ qua kiểm tra ràng buộc native trong lượt gửi. Điều đó có thể ảnh hưởng kiểm tra `required`, nhưng **không biến `accept` thành bộ xác thực tệp**, cũng không miễn trách nhiệm kiểm tra ở máy chủ.

Với form chỉ có hành động “Tải lên”, thông thường không cần tắt kiểm tra HTML. Với luồng lưu nháp chưa cần tệp, có thể có lý do áp dụng `formnovalidate` cho một nút riêng, nhưng máy chủ vẫn phải phân biệt hành động và kiểm tra những tệp đã nhận.

## 4. accept, multiple, required, capture và những giới hạn khác

Các thuộc tính thường dùng chung với file input nhưng giải quyết **những vấn đề khác nhau**:

| Thuộc tính | Mục đích | Không làm được |
| --- | --- | --- |
| `accept` | Gợi ý loại tệp nên chọn. | Không xác thực nội dung hoặc bảo vệ máy chủ. |
| `multiple` | Cho phép chọn nhiều tệp khi trình duyệt hỗ trợ. | Không giới hạn số lượng tệp được phép xử lý ở server. |
| `required` | Yêu cầu phải chọn tệp nếu kiểm tra native được áp dụng. | Không kiểm tra MIME, chữ ký nội dung hay dung lượng. |
| `capture` | Gợi ý dùng nguồn ghi hình/ghi âm trên một số thiết bị di động trong tình huống phù hợp. | Không bắt buộc camera hoặc microphone xuất hiện trên mọi thiết bị. |
| `name` | Đặt khóa trường được gửi cùng form. | Không xác định tệp có đúng loại. |
| `disabled` | Vô hiệu hóa điều khiển; thông thường không gửi trường này. | Không phải biện pháp kiểm soát quyền truy cập máy chủ. |
| `enctype` trên form | Chọn cách mã hóa dữ liệu biểu mẫu để truyền, đặc biệt multipart cho tệp. | Không kiểm tra nội dung tệp. |

### 4.1. Chọn nhiều ảnh bằng multiple

```html
<form action="/album" method="post" enctype="multipart/form-data">
  <label for="anh-album">Chọn tối đa 4 ảnh PNG/JPEG</label>
  <p id="album-help">
    Mỗi ảnh không quá 5 MiB. Chỉ nhận PNG và JPEG.
  </p>

  <input
    id="anh-album"
    name="photos"
    type="file"
    accept=".png,.jpg,.jpeg,image/png,image/jpeg"
    multiple
    aria-describedby="album-help"
    required
  >

  <button type="submit">Gửi ảnh</button>
</form>
```

`multiple` cho phép chọn nhiều tệp, **không giới hạn ở bốn tệp**. Giới hạn “tối đa 4” và “mỗi ảnh 5 MiB” trong đoạn hướng dẫn **chưa được HTML tự thực thi**. Máy chủ phải giới hạn số tệp, dung lượng từng tệp và tổng dung lượng yêu cầu. Có thể thêm kiểm tra sơ bộ bằng JavaScript để báo lỗi sớm, nhưng không được dựa duy nhất vào script.

Cùng một `name="photos"` có thể xuất hiện ở nhiều phần tệp trong yêu cầu multipart. Server framework phải được cấu hình để nhận **một danh sách tệp** theo khóa đó; cú pháp dữ liệu phía máy chủ phụ thuộc framework.

### 4.2. capture khi muốn dùng camera hoặc microphone

```html
<label for="anh-camera">Chụp hoặc chọn ảnh bài thực hành</label>
<input
  id="anh-camera"
  type="file"
  name="photo"
  accept="image/*"
  capture="environment">
```

Ở những môi trường hỗ trợ, `capture="environment"` có thể gợi ý dùng camera hướng ra ngoài; `capture="user"` thường gợi ý camera hướng về người dùng. Nhưng hành vi **không đồng nhất trên mọi thiết bị** và có thể vẫn cho phép chọn tệp có sẵn. Nó không phải quyền truy cập camera vô điều kiện và không bảo đảm ảnh gửi lên đúng định dạng máy chủ mong muốn.

Nếu server chỉ nhận JPEG, `accept="image/*"` có thể quá rộng. Thiết bị có thể tạo HEIC/HEIF hoặc định dạng khác. Cần thiết kế chuyển đổi hợp lệ khi cần hoặc nêu hướng dẫn rõ rằng hệ thống chỉ hỗ trợ một số loại.

### 4.3. size, maxlength và giới hạn dung lượng

Thuộc tính HTML `size` của một số loại input nói về **kích thước trình bày**, không phải dung lượng tệp. `maxlength` không phải công cụ giới hạn số byte của file input. Không có thuộc tính `accept` nào cho phép đặt “tối đa 5 MB” một cách an toàn.

Giới hạn dung lượng là một quy tắc **ứng dụng và máy chủ**. Dùng File API để kiểm tra sơ bộ ở client có thể giúp người dùng nhận biết lỗi sớm, nhưng server vẫn phải áp giới hạn.

## 5. Mẫu biểu mẫu gửi tệp: multipart/form-data và HTTPS

Để gửi file qua cơ chế HTML form thông thường, một cấu trúc phổ biến:

```html
<form
  action="/upload-assignment"
  method="post"
  enctype="multipart/form-data"
>
  <label for="student-id">Mã học viên</label>
  <input
    id="student-id"
    name="student_id"
    type="text"
    required
  >

  <label for="assignment-file">Tệp bài tập PDF</label>
  <p id="assignment-help">
    Chọn tệp .pdf, dung lượng tối đa 10 MiB.
  </p>
  <input
    id="assignment-file"
    name="assignment"
    type="file"
    accept=".pdf,application/pdf"
    aria-describedby="assignment-help"
    required
  >

  <button type="submit">Nộp bài</button>
</form>
```

Ba điểm không được nhầm:

1. `method="post"` chọn phương thức HTTP để gửi dữ liệu trong thân yêu cầu thay vì sử dụng URL query theo cách GET thông thường.
2. `enctype="multipart/form-data"` yêu cầu đóng gói dữ liệu biểu mẫu thành các **phần (parts)**, trong đó có thể chứa nội dung byte của tệp.
3. `accept=".pdf,application/pdf"` chỉ là gợi ý chọn PDF. Nó **không tác động vào nội dung byte** hoặc xác thực rằng tệp đúng loại.

`multipart/form-data` **không phải mã hóa bảo mật**. Muốn bảo vệ dữ liệu khi truyền qua mạng, website cần được phục vụ và gửi yêu cầu qua **HTTPS/TLS**. POST + multipart có thể gửi trên HTTP không mã hóa nếu ứng dụng cấu hình sai; đừng đánh đồng với kết nối an toàn.

### 5.1. Khái niệm multipart request

Một yêu cầu multipart có thể có hình thức minh họa:

```http
POST /upload-assignment HTTP/1.1
Host: hoc-html.example
Content-Type: multipart/form-data; boundary=----exampleBoundary

------exampleBoundary
Content-Disposition: form-data; name="student_id"

SV001
------exampleBoundary
Content-Disposition: form-data; name="assignment"; filename="bai-tap.pdf"
Content-Type: application/pdf

<du-lieu-nhi-phan-cua-tep>
------exampleBoundary--
```

Đây là **sơ đồ minh họa**, không phải một request chính xác để copy gửi lên server. Phần `boundary` được trình duyệt tạo; dữ liệu file thật là byte, không phải chuỗi `<du-lieu-nhi-phan-cua-tep>`.

Lưu ý `Content-Type: application/pdf` bên trong part có thể được lấy từ metadata loại tệp và **không phải bằng chứng an toàn**. Máy chủ phải kiểm tra nội dung theo quy tắc của ứng dụng.

### 5.2. Cái gì được gửi khi thiếu name?

```html
<!-- Có thể chọn tệp nhưng không có tên trường để gửi thông thường. -->
<input type="file" id="file-without-name" accept=".pdf">
```

Trong form bình thường, điều khiển thiếu `name` sẽ không được đưa vào danh sách cặp tên–giá trị được gửi. Điều đó không liên quan tới mức độ hợp lệ của file. Nếu server chờ trường `attachment`, phải dùng `name="attachment"` đúng giao ước endpoint.

## 6. MIME type và phần mở rộng không chứng minh nội dung

Ba nguồn thông tin thường gặp:

- **Tên tệp và phần mở rộng:** ví dụ `bao-cao.pdf`.
- **MIME type do client khai báo:** `File.type` trong JavaScript hoặc header của phần tệp trong multipart.
- **Nội dung byte thật:** cấu trúc dữ liệu mà một bộ giải mã/parsing tương ứng có thể hiểu.

Những nguồn này **có thể khác nhau**.

Ví dụ:

| Tên tệp | MIME do client báo | Nội dung thật (giả định) | Kết luận |
| --- | --- | --- | --- |
| `hinh.png` | `image/png` | PNG hợp lệ | Có thể là ứng viên phù hợp, vẫn cần kiểm tra chính sách/kích thước. |
| `hinh.png` | `image/png` | Văn bản thuần | Không phải PNG hợp lệ dù đuôi/MIME có vẻ đúng. |
| `tai-lieu.pdf` | Rỗng | PDF hợp lệ | Không thể kết luận sai chỉ vì MIME client trống; server kiểm tra nội dung. |
| `hinh.jpg` | `image/jpeg` | JPEG hỏng | Cần phát hiện lỗi khi phân tích/giải mã. |
| `logo.svg` | `image/svg+xml` | SVG có nội dung hoạt động không được phép | Có thể bị từ chối theo chính sách an toàn dù vẫn là một loại ảnh. |
| `hinh.heic` | `image/heic` | Ảnh HEIC hợp lệ | Có thể không thuộc các định dạng server hỗ trợ. |

Một hệ thống chỉ hỗ trợ PNG/JPEG cần xác định **tệp có thực sự là PNG/JPEG có cấu trúc hợp lệ và đáp ứng các giới hạn**. Chỉ so sánh phần mở rộng với `.jpg` hoặc đọc `File.type` là chưa đủ.

### 6.1. Kiểm tra “magic bytes” đã đủ chưa?

Một số định dạng có dấu hiệu nhận diện ở đầu tệp; server có thể dùng chữ ký byte để phát hiện sai loại cơ bản. Tuy nhiên, một tệp có phần mở đầu trông phù hợp **chưa chắc toàn bộ cấu trúc là hợp lệ**, không bị cố tình tạo để khai thác lỗi parser, hoặc chỉ chứa nội dung được phép.

Vì vậy, kiểm tra mạnh hơn có thể cần:

1. Danh sách định dạng được phép (**allowlist**) theo nghiệp vụ.
2. Nhận diện thực tế bằng nội dung, không tin metadata client.
3. Phân tích/giải mã bởi thư viện đã được cập nhật và cấu hình an toàn.
4. Giới hạn kích thước byte, kích thước ảnh, số trang, số tệp, độ sâu cấu trúc hoặc tài nguyên xử lý tùy định dạng.
5. Quét/kiểm duyệt bổ sung, cách ly tệp và xử lý bất đồng bộ nếu mô hình rủi ro yêu cầu.
6. Cấu hình cách lưu và phục vụ lại tệp phù hợp.

**Không có một phép kiểm tra đơn lẻ nào bảo đảm mọi tệp đều an toàn.** Phải thiết kế theo loại dữ liệu thực mà ứng dụng nhận.

## 7. Trách nhiệm kiểm tra bắt buộc ở máy chủ

Giả sử máy chủ chỉ nhận **một ảnh PNG hoặc JPEG tối đa 5 MiB** cho bài tập. HTML có thể gợi ý:

```html
<input
  type="file"
  name="image"
  accept=".png,.jpg,.jpeg,image/png,image/jpeg"
  required>
```

Máy chủ cần thực hiện nhiều việc **ngoài HTML**:

| Nhóm kiểm tra | Ví dụ |
| --- | --- |
| Quyền | Người dùng đã đăng nhập, có quyền nộp bài cho đúng khóa học? |
| Cấu trúc yêu cầu | Có đúng một tệp trong trường `image`? |
| Dung lượng | Tệp không vượt 5 MiB; tổng request không vượt hạn mức. |
| Định dạng | Nội dung thực được xác định và phân tích là PNG hoặc JPEG phù hợp. |
| Giới hạn xử lý | Kích thước pixel không quá lớn, tránh ảnh gây tiêu thụ bộ nhớ bất thường. |
| Nội dung không được phép | Từ chối tệp sai loại, hỏng, hoặc rủi ro không được chính sách chấp nhận. |
| Tên tệp | Không dùng tên file do người dùng gửi như đường dẫn lưu trực tiếp. |
| Lưu trữ | Dùng định danh lưu trữ do server tạo; quyền truy cập rõ ràng. |
| Phục vụ lại | Header phản hồi và quyền truy cập phù hợp; không thực thi nội dung tải lên như mã máy chủ. |
| Kết quả | Trả thông báo thành công khi lưu xong hoặc lỗi cụ thể khi từ chối. |

### 7.1. Giả mã luồng nhận ảnh

```text
POST /nop-anh

1. Kiểm tra phiên, quyền nộp bài, bảo vệ yêu cầu.
2. Giới hạn kích thước toàn request trước khi đọc hết dữ liệu.
3. Đọc đúng trường "image", kiểm tra số lượng tệp.
4. Kiểm tra dung lượng từng tệp: tối đa 5 MiB.
5. Kiểm tra định dạng bằng nội dung và bộ giải mã an toàn:
      - PNG được chấp nhận?
      - JPEG được chấp nhận?
      - Tệp hỏng hoặc sai định dạng?
6. Kiểm tra kích thước pixel, chính sách metadata, nội dung cấm khi áp dụng.
7. Lưu tệp ở khu vực phù hợp bằng ID/tên server tạo.
8. Ghi metadata cần thiết, không tin tên/loại do client báo.
9. Trả phản hồi đã lưu hoặc lỗi rõ ràng.
```

Đây là **giả mã học tập**, không phải backend triển khai sẵn. Những kiểm soát cụ thể phụ thuộc mức độ nhạy cảm của dữ liệu, định dạng và môi trường vận hành.

### 7.2. Tại sao không dùng tên file gốc làm đường dẫn lưu?

Tên do client cung cấp là dữ liệu **không đáng tin cậy**. Nếu server dùng trực tiếp tên này trong đường dẫn hoặc URL, có thể gặp đè file, ký tự đặc biệt, nhầm đường dẫn, trùng tên hoặc lỗ hổng xử lý tên/đường dẫn.

Cách an toàn hơn là tạo **ID lưu trữ riêng** và chỉ giữ tên gốc như metadata hiển thị sau khi kiểm soát/escape phù hợp. Không dùng tên gốc để quyết định thư mục, quyền truy cập hay phần mở rộng có thể thực thi trên máy chủ.

### 7.3. Các loại tệp “hợp lệ” vẫn có thể rủi ro

- SVG là dạng XML có thể chứa liên kết/nội dung hoạt động và có nguy cơ khi nhúng hoặc phục vụ trong bối cảnh không phù hợp.
- Tài liệu văn phòng có thể có macro hoặc các thành phần hoạt động tùy định dạng và cách người dùng mở.
- Tệp nén có thể mở rộng thành lượng dữ liệu rất lớn so với kích thước nén.
- Ảnh có thể rất lớn theo pixel dù dung lượng nén nhỏ, khiến giải mã tốn CPU/RAM.
- PDF có thể chứa tính năng tương tác hoặc nội dung mà môi trường xem cần xử lý thận trọng.

Máy chủ nên có **chính sách cho từng định dạng**, không mở rộng `accept="image/*"` chỉ vì tên gọi “ảnh” nghe có vẻ an toàn.

### 7.4. HTTPS, chống giả mạo yêu cầu và quyền riêng tư

HTTPS bảo vệ dữ liệu khi truyền qua kết nối được thiết lập đúng. Nó không kiểm tra file hợp lệ và không tự ngăn người dùng tải tệp nguy hiểm. Máy chủ còn phải áp dụng bảo vệ phiên, quyền truy cập, chống giả mạo yêu cầu khi phù hợp, giới hạn tốc độ và theo dõi lỗi không làm lộ dữ liệu nhạy cảm.

Tệp tải lên có thể chứa thông tin riêng tư: ảnh kèm metadata địa điểm, tài liệu có tác giả, bản quét căn cước, nội dung nội bộ. Chỉ yêu cầu những tệp cần thiết; xem xét loại bỏ metadata không cần thiết khi sản phẩm có lý do rõ ràng và đã thông báo phù hợp.

## 8. Kiểm tra sơ bộ trong trình duyệt bằng File API

JavaScript có thể sử dụng `HTMLInputElement.files` để xem những tệp **người dùng đã chọn**. Mỗi phần tử `File` có thông tin như:

- `name`: tên tệp do môi trường chọn tệp cung cấp.
- `size`: kích thước tính bằng byte.
- `type`: chuỗi MIME do môi trường cung cấp, **có thể rỗng, sai hoặc quá tổng quát**.
- `lastModified`: dấu thời gian sửa đổi khi có thông tin.

Ví dụ chẩn đoán **không đọc nội dung file**:

```javascript
const input = document.querySelector('input[type="file"]');

if (input) {
  input.addEventListener("change", () => {
    for (const file of input.files) {
      console.log({
        name: file.name,
        bytes: file.size,
        reportedType: file.type
      });
    }
  });
}
```

Đoạn mã chỉ để học File API. **Không ghi log tên file nhạy cảm trong sản phẩm thật**; tên file cũng có thể chứa thông tin cá nhân.

### 8.1. Kiểm tra dung lượng để báo lỗi sớm

Ví dụ file ảnh tối đa 5 MiB:

```html
<form id="upload-form"
      action="/upload-photo"
      method="post"
      enctype="multipart/form-data">

  <label for="upload-photo">Ảnh bài học</label>
  <p id="upload-hint">
    Chỉ chọn PNG hoặc JPEG; mỗi tệp tối đa 5 MiB.
  </p>

  <input id="upload-photo"
         name="photo"
         type="file"
         accept=".png,.jpg,.jpeg,image/png,image/jpeg"
         aria-describedby="upload-hint upload-error"
         required>

  <p id="upload-error" aria-live="polite"></p>
  <button type="submit">Gửi ảnh</button>
</form>
```

Đoạn script bổ sung:

```javascript
const form = document.getElementById("upload-form");
const input = document.getElementById("upload-photo");
const errorMessage = document.getElementById("upload-error");

const MAX_SIZE = 5 * 1024 * 1024; // 5 MiB

if (form && input && errorMessage) {
  input.addEventListener("change", () => {
    errorMessage.textContent = "";
    input.removeAttribute("aria-invalid");
  });

  form.addEventListener("submit", (event) => {
    const file = input.files?.[0];

    // required được HTML kiểm tra nếu trình duyệt hỗ trợ.
    // Server vẫn phải xử lý trường hợp không có file.
    if (!file) return;

    if (file.size > MAX_SIZE) {
      event.preventDefault();
      errorMessage.textContent =
        "Ảnh vượt 5 MiB. Hãy chọn tệp nhỏ hơn.";
      input.setAttribute("aria-invalid", "true");
      input.focus();
    }
  });
}
```

Giải thích:

1. HTML form có đầy đủ `action`, `method`, `enctype`, nên **vẫn có thể gửi khi JavaScript bị tắt**.
2. Khi script hoạt động, người dùng có thể nhận cảnh báo dung lượng **trước khi tải file lớn lên mạng**.
3. Khi chọn tệp khác, thông báo lỗi cũ được xóa và trạng thái lỗi được cập nhật.
4. Nếu vượt giới hạn, `event.preventDefault()` chặn lượt gửi mặc định của form và thông báo bằng chữ.
5. `aria-invalid` chỉ được đặt khi đã phát hiện lỗi; `aria-describedby` liên kết ô với hướng dẫn và vùng thông báo.
6. Máy chủ **phải tự kiểm tra lại cùng giới hạn**, vì người dùng có thể tắt/sửa JavaScript hoặc gửi HTTP trực tiếp.

**Quan trọng:** Đoạn JS này **chỉ kiểm tra dung lượng**, chưa tự xác thực PNG/JPEG. Nếu thêm kiểm tra `File.type` hoặc đuôi tệp, đó vẫn chỉ là **kiểm tra sơ bộ**; không được coi là xác thực nội dung hoặc bảo mật.

### 8.2. So sánh dung lượng: MB và MiB

Một số giao diện ghi “5 MB” nhưng mã so sánh `5 * 1024 * 1024`. Hai cách tính có thể khác:

- **5 MB** theo thập phân = 5.000.000 byte.
- **5 MiB** theo nhị phân = 5 × 1.048.576 = **5.242.880 byte**.

Nếu bài thực hành dùng 5 MiB, cả thông báo người dùng, client và máy chủ cần thống nhất giá trị **5.242.880 byte**. Không kiểm tra bằng số này rồi nói “5 MB” như thể hoàn toàn giống nhau.

### 8.3. Kiểm tra File.type có ích ở mức nào?

```javascript
const file = document.querySelector('input[type="file"]')?.files?.[0];

if (file) {
  console.log("MIME do trình duyệt cung cấp:", file.type);
}
```

Kết quả `image/png`, `image/jpeg` hoặc chuỗi rỗng là **metadata ở phía client**, không phải bằng chứng file an toàn. Có thể dùng thông tin này để hiển thị gợi ý “Tệp được chọn có vẻ không đúng loại”; nhưng máy chủ vẫn cần đọc và kiểm tra nội dung theo định dạng được phép.

Đừng xây dựng logic “Nếu `file.type === 'image/png'` thì luôn lưu tệp không cần kiểm tra” — đây là lỗi thiết kế nghiêm trọng.

## 9. Gửi tệp bằng FormData và fetch: tùy chọn nâng cao

HTML form gửi tệp thông thường không cần JavaScript. Nếu sản phẩm cần hiển thị tiến trình, cập nhật một phần giao diện hoặc kiểm soát kết quả mà không chuyển trang, có thể dùng `FormData` và yêu cầu mạng do script tạo.

Ví dụ minh họa:

```javascript
const form = document.querySelector("#upload-form");

form?.addEventListener("submit", async (event) => {
  // Chỉ sử dụng mẫu này khi đã có thiết kế xử lý thành công/lỗi.
  event.preventDefault();

  const payload = new FormData(form);

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: payload
    });

    if (!response.ok) {
      throw new Error("Máy chủ từ chối hoặc chưa nhận tệp.");
    }

    // Cần xử lý phản hồi thực tế trước khi báo hoàn tất cho người dùng.
    console.log("Request được server phản hồi thành công.");
  } catch (error) {
    console.error("Không hoàn tất upload:", error);
  }
});
```

Đây chỉ là một ví dụ **minh họa API**, chưa có giao diện trạng thái, xử lý phản hồi nghiệp vụ hay phương án retry hoàn chỉnh. Không thêm script đó nguyên xi vào form mẫu ở mục 8 nếu chưa thiết kế rõ luồng; cả hai đoạn đều gắn listener `submit` và có mục đích riêng.

### 9.1. Không tự đặt header Content-Type khi gửi FormData

Khi `body` là `FormData`, **trình duyệt cần tự thiết lập** `Content-Type: multipart/form-data` cùng tham số `boundary` phù hợp.

Không nên làm:

```javascript
// SAI trong luồng gửi FormData thông thường:
fetch("/upload", {
  method: "POST",
  headers: { "Content-Type": "multipart/form-data" },
  body: new FormData(document.querySelector("form"))
});
```

Đặt header thủ công mà **không có boundary đúng** có thể khiến máy chủ không phân tích được dữ liệu multipart. Hãy để trình duyệt tự sinh header cần thiết.

### 9.2. Fetch không tự giải quyết lỗi mạng hoặc kiểm tra tệp

- Một request hoàn tất về mặt HTTP không đồng nghĩa tệp đã được **xử lý và chấp nhận** theo nghiệp vụ. Đọc response theo giao ước endpoint.
- `fetch()` có thể nhận phản hồi 400/413/415/422 mà **không tự ném exception chỉ vì HTTP status là lỗi**; cần kiểm tra `response.ok` hoặc `response.status`.
- Khi mạng gián đoạn, một lần retry không chắc biết request đầu đã được server nhận/lưu chưa; backend cần xử lý idempotency khi nghiệp vụ cần tránh trùng.
- Khi script lỗi, nếu ứng dụng chỉ dùng fetch mà không có form HTML/đường dự phòng, người dùng có thể không nộp được bài. **Progressive enhancement** giúp giảm phụ thuộc này.

## 10. Trả kết quả và thông báo lỗi cho người dùng

Một hệ thống tải tệp lên cần **phản hồi rõ sau khi máy chủ xử lý**. Không thể kết luận “Tệp hợp lệ” chỉ vì file picker cho phép chọn, hoặc “Đã tải lên thành công” chỉ vì người dùng nhấn nút.

Ví dụ các loại kết quả:

| Tình huống | Phản hồi có thể dùng | Điều cần làm ở giao diện |
| --- | --- | --- |
| Tệp được lưu thành công | HTTP 200/201/303 tùy thiết kế | Chỉ thông báo thành công sau khi xác nhận nghiệp vụ. |
| Không có file bắt buộc | HTTP 400/422 trong API phù hợp | Nêu rõ cần chọn tệp và kết nối lỗi với trường. |
| Dung lượng vượt giới hạn | HTTP 413 hoặc lỗi ứng dụng phù hợp | Nêu giới hạn theo đơn vị chính xác và cách sửa. |
| Sai loại/nội dung tệp | HTTP 415 hoặc lỗi nghiệp vụ phù hợp | Nêu những định dạng được chấp nhận. |
| Người dùng không có quyền | HTTP 401/403 tùy trường hợp | Thông báo phù hợp, không tiết lộ dữ liệu nhạy cảm. |
| Máy chủ tạm lỗi | HTTP 5xx | Không báo thành công; hướng dẫn thử lại an toàn. |
| Mạng mất giữa lúc gửi | Có thể không nhận được phản hồi | Không tự cho rằng thất bại hoàn toàn hoặc thành công; cho phép kiểm tra trạng thái. |

Các mã HTTP trong bảng là **gợi ý thiết kế**, không phải mỗi trường hợp chỉ có đúng một mã. Endpoint thực cần có hợp đồng phản hồi rõ cho client và người dùng.

### 10.1. Trang phản hồi HTML khi tệp không được chấp nhận

Máy chủ có thể trả lại biểu mẫu cùng thông báo bằng chữ:

```html
<main>
  <h1>Nộp tài liệu</h1>
  <p role="alert">
    Chưa thể nhận tệp. Hệ thống chỉ hỗ trợ PDF không quá 10 MiB.
  </p>

  <form action="/nop-tai-lieu" method="post"
        enctype="multipart/form-data">

    <label for="document-error">Chọn tệp PDF</label>
    <p id="document-hint">
      Định dạng PDF, tối đa 10 MiB.
    </p>

    <input
      id="document-error"
      name="document"
      type="file"
      accept=".pdf,application/pdf"
      aria-describedby="document-hint document-error-text"
      aria-invalid="true"
      required>

    <p id="document-error-text">
      Tệp vừa gửi không đáp ứng định dạng hoặc dung lượng cho phép.
      Hãy chọn lại một tệp phù hợp.
    </p>

    <button type="submit">Thử gửi lại</button>
  </form>
</main>
```

Điểm cần nhớ:

- Lỗi được viết **bằng văn bản**, không chỉ tô đỏ viền.
- `aria-describedby` kết nối trường với hướng dẫn và lỗi.
- `aria-invalid="true"` phù hợp **khi trường đã được xác định không hợp lệ**, không cần đặt sẵn cho mọi lần mở trang.
- Không nhúng toàn bộ đường dẫn file trên máy người dùng hoặc nội dung file vào thông báo lỗi.
- Trình duyệt thông thường **không cho server tự điền lại file input** khi form đã bị gửi lỗi. Người dùng thường phải chọn lại tệp; nên thông báo điều đó rõ.
- Nếu trang mới được tải sau phản hồi POST, `role="alert"` không bảo đảm mọi công nghệ hỗ trợ sẽ tự đọc. Cần tiêu đề/trạng thái rõ và kiểm tra bằng trình đọc màn hình.

### 10.2. Đừng làm lộ tên file hoặc nội dung nhạy cảm

Tên file có thể chứa họ tên, mã học viên, số hồ sơ hoặc thông tin nội bộ. Không ghi toàn bộ danh sách tên tệp vào analytics, URL hoặc thông báo lỗi công khai. Nếu ứng dụng cho người dùng xem tên tệp, hãy hiển thị qua cơ chế escape văn bản, không chèn như HTML chưa được lọc.

Không trả lại nội dung tệp vừa nộp như một đoạn HTML trong trang lỗi. Với tệp tải lên, **an toàn khi xử lý và khi phục vụ lại** là các vấn đề riêng.

## 11. Khi ảnh hoặc tài liệu được xem trước

Một ứng dụng có thể hiển thị ảnh xem trước sau khi người dùng chọn file. Điều này giúp xác nhận **đã chọn đúng ảnh muốn gửi**, nhưng bản xem trước không chứng minh file an toàn cho server.

Ví dụ đơn giản:

```html
<label for="preview-input">Chọn ảnh để xem trước</label>
<input id="preview-input"
       type="file"
       name="photo"
       accept=".png,.jpg,.jpeg,image/png,image/jpeg">

<img id="preview-image"
     alt="Bản xem trước ảnh đã chọn"
     hidden>
```

```javascript
const input = document.getElementById("preview-input");
const img = document.getElementById("preview-image");

let currentUrl = null;

input?.addEventListener("change", () => {
  if (currentUrl) {
    URL.revokeObjectURL(currentUrl);
    currentUrl = null;
  }

  if (img) {
    img.hidden = true;
    img.removeAttribute("src");
  }

  const file = input.files?.[0];
  if (!file || !img) return;

  // Đây chỉ là gợi ý hiển thị; không phải validation bảo mật.
  if (!["image/png", "image/jpeg"].includes(file.type)) return;

  currentUrl = URL.createObjectURL(file);
  img.src = currentUrl;
  img.hidden = false;
});
```

Ghi chú:

- `URL.createObjectURL(file)` tạo URL cục bộ tạm để trình duyệt hiển thị tài nguyên được chọn mà không cần upload trước.
- Khi thay ảnh, gọi `URL.revokeObjectURL()` để giải phóng URL cũ; khi thành phần bị hủy cũng cần dọn dẹp phù hợp.
- `File.type` có thể rỗng hoặc sai; ví dụ chỉ chọn một số MIME để thử preview, **không xác thực file**.
- Khi ảnh tải lỗi, phần tử `<img>` có thể không hiển thị nội dung mong đợi; cần cơ chế thông báo rõ khi sản phẩm có preview.
- Không tự động tải lên chỉ vì người dùng chọn tệp nếu luồng sản phẩm yêu cầu người dùng xem lại và xác nhận trước.
- Với SVG, tài liệu HTML hoặc PDF, không tùy tiện nhúng nội dung chưa tin cậy vào DOM; chính sách hiển thị và an toàn phải được thiết kế riêng.

Nếu hệ thống không cần preview, **không bắt buộc phải thêm JavaScript**. Form HTML với nhãn, accept và phản hồi từ máy chủ là nền tảng đơn giản hơn.

## 12. Khả năng tiếp cận: nhãn, hướng dẫn và lỗi

File input thường do trình duyệt hoặc hệ điều hành thể hiện với nút chọn tệp và vùng hiển thị tên tệp. Hãy để người dùng hiểu **phải chọn loại gì, tối đa bao nhiêu, chọn được mấy tệp và hành động nào sẽ gửi**.

### 12.1. Không dùng placeholder thay nhãn

File input không giống ô văn bản có placeholder. Cách đặt tên phù hợp:

```html
<label for="cv-file">Tệp hồ sơ PDF</label>
<p id="cv-file-info">
  Chỉ nhận PDF, dung lượng tối đa 10 MiB.
</p>
<input
  id="cv-file"
  name="cv"
  type="file"
  accept=".pdf,application/pdf"
  aria-describedby="cv-file-info"
  required>
```

Người dùng có thể đọc nhãn, xem hướng dẫn và dùng bàn phím mở điều khiển chọn tệp theo cách trình duyệt hỗ trợ. Chỉ ghi “Chọn file” mà không nêu mục đích và giới hạn sẽ khiến người dùng không biết tệp nào phù hợp.

### 12.2. Khi có nhiều khu vực tải tệp

Dùng `<fieldset>` và `<legend>` nếu nhiều trường tải lên thuộc một nhóm:

```html
<fieldset>
  <legend>Tài liệu bổ sung</legend>

  <label for="student-card">Ảnh thẻ học viên (PNG/JPEG)</label>
  <input
    id="student-card"
    name="student_card"
    type="file"
    accept=".png,.jpg,.jpeg,image/png,image/jpeg">

  <label for="student-letter">Giấy xác nhận (PDF)</label>
  <input
    id="student-letter"
    name="student_letter"
    type="file"
    accept=".pdf,application/pdf">
</fieldset>
```

Không dùng hai trường cùng `id`; `for` của mỗi label phải trỏ tới đúng input. `name` cần phản ánh giao ước dữ liệu với máy chủ, không nhất thiết trùng `id`.

### 12.3. Không tạo nút file giả mà mất bàn phím

Một số giao diện giấu file input và dùng `<div>` hoặc `<span>` có sự kiện click để mở file picker. Nếu không thiết kế đúng, người dùng bàn phím, công nghệ hỗ trợ hoặc người tắt JavaScript sẽ **không thể chọn tệp**.

Ưu tiên file input native với nhãn thật. Nếu cần giao diện tùy biến, hãy bảo đảm có một điều khiển có thể focus và kích hoạt bằng bàn phím, tên truy cập rõ ràng và phương án HTML khi script lỗi. Không dùng `display:none` cho input rồi mong nó vẫn xuất hiện trong thứ tự Tab thông thường.

### 12.4. Thông báo về upload và tiến trình

Nút “Tải lên” không chứng minh quá trình tải đã xong. Khi có tiến trình dài, giao diện có thể cần trạng thái đang tải, phần trăm hoặc cách hủy. Nếu xây JavaScript riêng, dùng nội dung bằng chữ và API tiếp cận phù hợp; thông báo thành công chỉ sau **phản hồi đáng tin cậy của server**.

Không ghi trạng thái “Ảnh hợp lệ” ngay khi `accept` cho phép người dùng chọn tệp. Có thể nói “Đã chọn 1 tệp; đang chờ tải lên” để phân biệt lựa chọn ở client với xác nhận ở server.

## 13. Trang HTML đầy đủ: nộp tài liệu PDF có gợi ý đúng

Ví dụ sau trình bày form nộp tệp PDF **không phụ thuộc JavaScript để hoạt động cơ bản**. CSS được đặt ngay trong trang để dễ thử. Máy chủ `/nop-bai` chỉ là endpoint giả định, cần triển khai thực tế.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Nộp bài tập HTML bằng một tệp PDF.">
  <title>Nộp bài tập HTML</title>

  <style>
    body {
      max-width: 44rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    label {
      display: block;
      margin-top: 1rem;
    }

    input, textarea, button {
      font: inherit;
      max-width: 100%;
      box-sizing: border-box;
    }

    input[type="text"], textarea {
      display: block;
      width: 100%;
      padding: 0.5rem;
    }

    button {
      padding: 0.6rem 1rem;
      margin-top: 1rem;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Các bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Nộp bài thực hành HTML</h1>
    <p>
      Hãy nộp một tệp PDF chứa nội dung bài thực hành.
      Hệ thống chỉ hỗ trợ PDF tối đa 10 MiB.
    </p>

    <form action="/nop-bai"
          method="post"
          enctype="multipart/form-data">

      <fieldset>
        <legend>Thông tin bài nộp</legend>

        <label for="learner-name">Họ và tên</label>
        <input id="learner-name"
               name="learner"
               type="text"
               autocomplete="name"
               required>

        <label for="assignment-title">Tên bài tập</label>
        <input id="assignment-title"
               name="title"
               type="text"
               required>

        <label for="assignment-note">Ghi chú (không bắt buộc)</label>
        <textarea id="assignment-note"
                  name="note"
                  rows="3"></textarea>

        <label for="assignment-pdf">Tệp bài tập PDF</label>
        <p id="pdf-help">
          Chọn một tệp .pdf, tối đa 10 MiB.
          Bộ lọc lựa chọn không thay kiểm tra ở máy chủ.
        </p>
        <input id="assignment-pdf"
               name="assignment"
               type="file"
               accept=".pdf,application/pdf"
               aria-describedby="pdf-help"
               required>
      </fieldset>

      <button type="submit">Nộp bài</button>
    </form>

    <section aria-labelledby="when-error">
      <h2 id="when-error">Nếu nộp bài không thành công</h2>
      <p>
        Hãy kiểm tra định dạng, dung lượng và kết nối.
        Đừng coi tệp đã lưu nếu chưa có xác nhận từ hệ thống.
      </p>
      <p>
        <a href="/ho-tro">Đọc hướng dẫn xử lý lỗi tải lên</a>
      </p>
    </section>
  </main>
</body>
</html>
```

Những điểm cần hiểu:

1. `accept=".pdf,application/pdf"` là gợi ý chọn PDF, **không bảo đảm file PDF hợp lệ**.
2. `required` giúp chặn gửi khi chưa chọn tệp trong những lượt gửi dùng constraint validation.
3. `method="post"` và `enctype="multipart/form-data"` cho phép gửi byte tệp theo form chuẩn.
4. `autocomplete="name"` hỗ trợ việc điền tên nhưng không liên quan xác thực file.
5. `<label>`, `<fieldset>`, `<legend>` và `aria-describedby` giúp biểu mẫu rõ nghĩa với người dùng và công nghệ hỗ trợ.
6. HTML có sẵn nội dung chính; **không cần JavaScript** để hiển thị hoặc gửi yêu cầu.
7. `/nop-bai` và `/ho-tro` là đường dẫn minh họa. Server phải triển khai nộp tệp, kiểm tra PDF/10 MiB, quyền, phản hồi thành công/lỗi và trang hỗ trợ.
8. Khi CSS không tải, cấu trúc biểu mẫu vẫn tồn tại và điều khiển native vẫn có thể dùng. Khi server lỗi, form có thể gửi nhưng không được báo “đã nộp” cho tới khi có kết quả đáng tin cậy.

## 14. Kiểm thử thực tế trong trình duyệt và trên máy chủ

Không thể xác nhận tính đúng của `accept` chỉ bằng cách thấy hộp chọn đã lọc tệp. Cần thử cả **giao diện, yêu cầu HTTP, kiểm tra server và thông báo lỗi**.

### 14.1. Ma trận kiểm thử tối thiểu

| Ca | Dữ liệu hoặc điều kiện | Điều cần xác minh |
| --- | --- | --- |
| A | Không chọn tệp, nhấn gửi | `required` có thể chặn trước khi gửi nếu không bỏ validation. |
| B | Chọn PDF hợp lệ trong giới hạn | Server kiểm tra, lưu và trả xác nhận đúng. |
| C | Chọn ảnh PNG trong form chỉ chấp nhận PDF | Picker có thể lọc, nhưng nếu tệp lọt qua, **server phải từ chối**. |
| D | Đổi tên file văn bản `.txt` thành `.pdf` | Server không được tin tên; phải nhận diện/từ chối nội dung sai. |
| E | PDF có phần mở rộng đúng nhưng cấu trúc hỏng | Server xử lý lỗi parsing, không lưu/hiển thị như PDF an toàn. |
| F | Tệp vượt 10 MiB | Kiểm tra giới hạn ở server; client JS chỉ bổ sung báo sớm. |
| G | Dùng `multiple` và chọn quá số lượng | Server phải tự kiểm tra số file; multiple không giới hạn số lượng. |
| H | Tắt JavaScript | Form cơ bản vẫn hiển thị và có thể gửi tới endpoint. |
| I | Tắt CSS | Nhãn, hướng dẫn và thứ tự các điều khiển vẫn dễ hiểu. |
| J | Ngắt kết nối hoặc server trả 5xx | Không báo tải thành công; người dùng có hướng thử lại. |
| K | Gửi multipart giả mạo trực tiếp ngoài trang | Server kiểm tra format, size và quyền **độc lập với accept**. |
| L | Dùng điện thoại có ảnh HEIC với `accept="image/*"` | Server xác định có hỗ trợ HEIC hay không; UX không hứa hỗ trợ mọi loại ảnh. |
| M | Người dùng chỉ thao tác bằng bàn phím | Mở được picker, chọn tệp, gửi và tiếp cận thông báo lỗi. |

### 14.2. Kế hoạch với Developer Tools

1. **Elements:** xem file input có `type="file"`, `accept`, `name`, nhãn và đoạn trợ giúp đúng.
2. **Chọn tệp thử:** dùng các tệp **không nhạy cảm** có loại/size đã biết. Không chụp màn hình chứa thông tin của người thật.
3. **Kiểm tra File API:** đọc `files.length`, `size`, `type` để hiểu dữ liệu client; không coi các giá trị này là kết luận hợp lệ.
4. **Network:** xem request là POST, `Content-Type` có `multipart/form-data` cùng boundary, và phản hồi server có hợp đồng rõ.
5. **Thử bỏ qua file picker:** dùng công cụ kiểm thử backend hoặc request giả lập để bảo đảm server từ chối file sai dù không đi qua HTML.
6. **Mạng chậm:** giả lập mạng chậm; quan sát thời gian chờ, thông báo đang tải và kết quả cuối.
7. **Máy chủ lỗi:** kiểm tra phản hồi 413, 415, 4xx hoặc 5xx theo thiết kế, không tự khẳng định lưu thành công.
8. **Tắt JavaScript:** xác minh input, nhãn và submit vẫn dùng được.
9. **Bàn phím/trình đọc màn hình:** kiểm tra tên trường, hướng dẫn định dạng, thông báo lỗi, focus sau lỗi.
10. **Màn hình hẹp:** bảo đảm nút chọn tệp, tên tệp và nút gửi không bị cắt hoặc che.

### 14.3. Phân biệt lỗi chọn tệp và lỗi server

Nếu hộp chọn không hiển thị một tệp, có thể do **bộ lọc, thông tin loại tệp của hệ điều hành hoặc chính sách môi trường**. Nếu tệp đã được chọn nhưng server trả lỗi, có thể do **nội dung không hợp lệ, kích thước vượt giới hạn, thiếu quyền hoặc lỗi hệ thống**.

Hai tình huống khác nhau nên có thông báo khác nhau. Không trả mọi lỗi dưới tên chung “Sai định dạng” vì người dùng sẽ không biết cần đổi file, kiểm tra quyền hay thử lại sau.

## 15. Lỗi thường gặp

| Sai lầm | Vì sao chưa đúng | Hướng sửa |
| --- | --- | --- |
| Cho rằng `accept=".pdf"` bảo đảm file gửi lên là PDF | File picker chỉ được gợi ý lọc tên/loại. | Server kiểm tra nội dung và cấu trúc PDF. |
| Cho rằng `required` kiểm tra định dạng tệp | Nó chủ yếu yêu cầu có lựa chọn, không xác thực byte. | Giữ required nếu cần, thêm kiểm tra server. |
| Tin tuyệt đối `File.type` hoặc MIME của part | Metadata có thể sai, rỗng hoặc bị giả mạo. | Kiểm tra nội dung và xử lý an toàn ở server. |
| Chỉ so sánh đuôi `.png` | Đổi tên không biến file thành ảnh. | Dùng allowlist + nhận diện/giải mã thực tế. |
| Dùng `accept="image/*"` khi chỉ hỗ trợ JPEG | Gợi ý quá rộng, dễ chọn tệp không hỗ trợ. | Ghi rõ JPEG, kiểm tra khi upload. |
| Đặt `multiple` rồi nghĩ chỉ tối đa 3 file | Multiple không đặt giới hạn số lượng. | Kiểm tra số tệp ở server và báo trước bằng chữ. |
| Dùng `size` hoặc `maxlength` để giới hạn byte | Không phải thuộc tính kiểm soát dung lượng upload. | So sánh File.size ở client và giới hạn request ở server. |
| Gửi file bằng form thiếu `enctype="multipart/form-data"` | Dữ liệu tệp không được đóng gói đúng như endpoint mong đợi. | Dùng multipart/form-data trong form POST. |
| Tự đặt `Content-Type: multipart/form-data` khi dùng fetch + FormData | Có thể thiếu boundary đúng. | Để trình duyệt thiết lập Content-Type. |
| Đọc `input.value` như đường dẫn thực | Giá trị có thể là đường dẫn giả và không đáng tin. | Dùng `input.files` để xem File được chọn. |
| Dùng tên file do client gửi làm đường lưu trực tiếp | Có thể đè file, nhầm đường dẫn hoặc gây lỗi bảo mật. | Server tạo ID/tên lưu riêng. |
| Xem preview thành công là file an toàn | Preview chỉ chứng minh trình duyệt có thể hiển thị trong hoàn cảnh đó. | Kiểm tra định dạng/chính sách ở server. |
| Ghi ảnh hoặc tên file nhạy cảm vào log | Có thể lộ thông tin cá nhân. | Lọc log, chỉ thu thông tin cần thiết. |
| Hiển thị “Đã tải lên” ngay khi người dùng chọn tệp | Chưa có request hoặc xác nhận lưu. | Phân biệt “Đã chọn” với “Đã lưu thành công”. |
| Dùng input ẩn hoàn toàn và nút giả chỉ nhận click | Người dùng bàn phím hoặc không có JS có thể không chọn được. | Dùng input native và label có thể tiếp cận. |
| Không có đường thử lại khi server lỗi | Người dùng dễ mất bài hoặc không biết kết quả. | Trả lỗi rõ, hỗ trợ kiểm tra trạng thái và retry an toàn. |

## 16. Bài thực hành: chọn ảnh đúng định dạng và kiểm tra upload

**Bối cảnh:** Website học HTML có biểu mẫu nộp **tối đa hai ảnh** minh họa cho bài “Cấu trúc DOM”. Yêu cầu giả định:

- Chấp nhận ảnh **PNG hoặc JPEG**; không nhận WebP, SVG, GIF hoặc HEIC.
- Mỗi ảnh tối đa **5 MiB = 5.242.880 byte**.
- Tổng số tệp: **tối thiểu 1, tối đa 2**.
- Người học phải có quyền nộp bài. Endpoint là `POST /nop-anh-dom`.
- Sau khi tải, hệ thống trả thông báo đã lưu hoặc lỗi rõ ràng.
- Không dùng ảnh thật của người khác hoặc dữ liệu nhận diện cá nhân trong bài kiểm thử.

### Phần A — Viết HTML

1. Tạo trang HTML đầy đủ gồm `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>`, `<h1>` và đoạn mô tả.
2. Tạo `<form action="/nop-anh-dom" method="post" enctype="multipart/form-data">`.
3. Tạo file input có label, `id`, `name="images"`, `type="file"`, `required` và `multiple`.
4. Dùng `accept=".png,.jpg,.jpeg,image/png,image/jpeg"` để **gợi ý lựa chọn**.
5. Viết hướng dẫn “Chọn từ một đến hai ảnh PNG/JPEG, mỗi ảnh tối đa 5 MiB”, nối với input bằng `aria-describedby`.
6. Thêm nút `<button type="submit">Nộp ảnh</button>`.
7. Không ghi `novalidate` nếu không có lý do cụ thể; giữ luồng gửi cơ bản hoạt động khi JavaScript tắt.

### Phần B — Kiểm tra sơ bộ bằng JavaScript (tùy chọn)

1. Đọc `input.files` khi người dùng chọn tệp.
2. Kiểm tra có **1–2 tệp**; nếu hơn hai, báo lỗi trước khi gửi.
3. So sánh `File.size` của **mỗi tệp** với **5.242.880 byte**.
4. Có thể dùng `File.type` hoặc phần mở rộng để đưa ra gợi ý sớm khi sai loại, nhưng ghi rõ đây **không phải xác thực đáng tin cậy**.
5. Khi có lỗi, hiển thị văn bản gần trường và chặn lượt gửi ở client; khi người dùng chọn lại, xóa lỗi cũ.
6. Khi tắt JavaScript, form HTML vẫn cho phép nhập và gửi; **máy chủ phải tự kiểm tra đủ các giới hạn**.

### Phần C — Thiết kế kiểm tra ở server

Viết giả mã xử lý `POST /nop-anh-dom`:

- Xác thực người nộp và quyền nộp bài.
- Giới hạn toàn yêu cầu và kiểm tra có đúng **1–2 file** trong trường `images`.
- Mỗi file tối đa **5.242.880 byte**.
- Nhận diện dữ liệu thực; chấp nhận **chỉ PNG/JPEG hợp lệ**, có cấu trúc đọc được, trong giới hạn tài nguyên xử lý.
- Không tin tên file, MIME từ client hoặc việc file picker từng lọc đúng.
- Lưu bằng ID do server tạo, quyền truy cập rõ; không thực thi/nhúng lại tệp một cách không an toàn.
- Chỉ trả xác nhận “Đã lưu” sau khi lưu thực sự thành công; khi lỗi, nêu cách sửa.

### Phần D — Thử các tình huống

1. Không chọn file: quan sát `required`.
2. Chọn một ảnh PNG hợp lệ dưới giới hạn: kiểm tra luồng thành công giả định.
3. Chọn hai ảnh JPEG, mỗi ảnh 5 MiB hoặc nhỏ hơn: kiểm tra số lượng và server.
4. Chọn ba ảnh: phải bị từ chối theo quy tắc ứng dụng dù `multiple` cho phép chọn.
5. Chọn file văn bản đổi đuôi thành `.png`: máy chủ phải từ chối.
6. Chọn một tệp 5.242.881 byte: vượt **1 byte** so với giới hạn, phải bị từ chối.
7. Thử ảnh WebP khi picker có tùy chọn “Tất cả tệp”: máy chủ phải từ chối vì định dạng ngoài allowlist.
8. Tắt JavaScript và CSS: kiểm tra form vẫn có nhãn, hướng dẫn, nút và khả năng gửi.
9. Ngắt kết nối khi tải: không tự kết luận đã lưu; đưa ra đường thử lại hoặc kiểm tra trạng thái.

### Mẫu HTML để đối chiếu

```html
<form action="/nop-anh-dom"
      method="post"
      enctype="multipart/form-data">
  <label for="dom-images">Ảnh minh họa cấu trúc DOM</label>
  <p id="dom-images-help">
    Chọn 1–2 ảnh PNG/JPEG, mỗi ảnh tối đa 5 MiB.
  </p>

  <input id="dom-images"
         name="images"
         type="file"
         accept=".png,.jpg,.jpeg,image/png,image/jpeg"
         multiple
         required
         aria-describedby="dom-images-help">

  <button type="submit">Nộp ảnh</button>
</form>
```

**Mẫu HTML này chưa tự giới hạn được số file, dung lượng hoặc loại dữ liệu thực.** Cần JavaScript nếu muốn báo sớm ở client và **bắt buộc** có server xác thực tất cả điều kiện.

### Câu hỏi tự kiểm tra

1. `accept=".pdf,application/pdf"` có đảm bảo tệp đã chọn là PDF hợp lệ không?
2. Vì sao `accept="image/*"` có thể không phù hợp nếu hệ thống chỉ hỗ trợ PNG/JPEG?
3. Có thể dùng `required` để từ chối một tệp JPEG quá lớn không?
4. MIME trong `File.type` có thể rỗng hoặc không đúng nội dung thật không?
5. Tại sao tệp tên `anh.png` vẫn có thể là một file không phải ảnh?
6. `multiple` có đặt giới hạn tối đa hai tệp không?
7. Điều kiện HTML nào cần có để một form tải byte file qua POST theo cách thông thường?
8. Vì sao không nên tự đặt `Content-Type` khi gửi `FormData` bằng `fetch`?
9. Khi nào mới được nói “Tệp đã tải lên thành công”?
10. Nếu JavaScript bị tắt nhưng HTML file input vẫn hoạt động, ai chịu trách nhiệm từ chối file sai loại?
11. Nếu tệp đúng cấu trúc PNG nhưng quá lớn theo pixel hoặc bị hỏng ở phần dữ liệu, máy chủ có nên nhận không?
12. Trường hợp người dùng dùng bàn phím và công nghệ hỗ trợ cần những thành phần nào ngoài accept?

**Đối chiếu nhanh:** (1) Không, chỉ gợi ý file picker. (2) Wildcard có thể gồm loại không được server hỗ trợ. (3) Không; required kiểm tra có tệp, không kiểm tra dung lượng. (4) Có. (5) Đuôi chỉ là tên, không đảm bảo byte. (6) Không. (7) `method="post"` và `enctype="multipart/form-data"`, endpoint nhận tệp. (8) Browser cần sinh boundary phù hợp. (9) Sau khi server chấp nhận và xác nhận lưu thành công. (10) Máy chủ. (11) Không nếu không đáp ứng điều kiện cấu trúc/tài nguyên an toàn. (12) Label, hướng dẫn, trường focus được, lỗi bằng chữ và luồng gửi dễ dùng.

## 17. Ghi nhớ

- `accept` trên `<input type="file">` là **gợi ý chọn loại tệp**, không phải bộ xác thực định dạng, nội dung hoặc bảo mật.
- Liệt kê **phần mở rộng**, **MIME type** hoặc `image/*`/`audio/*`/`video/*` phù hợp; các mục cách nhau bằng dấu phẩy. Gợi ý phải khớp những định dạng mà **server thực sự hỗ trợ**.
- `required` kiểm tra có tệp được chọn; `multiple` cho phép chọn nhiều; `capture` gợi ý nguồn ghi trên một số thiết bị. **Không thuộc tính nào trong đó thay việc kiểm tra số lượng, kích thước và nội dung tệp tại server.**
- Với form HTML gửi file, dùng `method="post"`, `enctype="multipart/form-data"` và HTTPS khi triển khai. Nếu dùng `fetch` với `FormData`, để trình duyệt thiết lập `Content-Type` có boundary.
- Thông tin client như `name`, `File.type` và phần mở rộng **có thể bị giả mạo hoặc sai**. Máy chủ cần nhận diện/kiểm tra nội dung, áp giới hạn tài nguyên, xác thực quyền và lưu/hiển thị tệp an toàn.
- Một biểu mẫu tốt có **label, hướng dẫn loại/size, thông báo lỗi bằng chữ và đường gửi HTML cơ bản** khi JavaScript/CSS hoặc mạng gặp sự cố. Chỉ xác nhận **đã lưu thành công** sau phản hồi đáng tin cậy của máy chủ.

