# multipart/form-data và tên trường tải lên

Khi điền biểu mẫu HTML, người dùng thường gửi các giá trị ngắn như họ tên, email hoặc số lượng. Nhưng khi biểu mẫu cho phép **đính kèm ảnh, hồ sơ PDF hay nhiều tài liệu**, trình duyệt cần gửi cả **nội dung tệp**, không chỉ tên tệp. Đây là lý do chúng ta cần hiểu `multipart/form-data` và cách đặt `name` cho trường tải lên.

Một biểu mẫu tải tệp hoạt động đúng cần trả lời bốn câu hỏi:

1. **Trình duyệt gửi dữ liệu như thế nào?** Thuộc tính `enctype="multipart/form-data"` yêu cầu cách mã hóa thích hợp cho biểu mẫu gửi bằng `POST`.
2. **Máy chủ biết tệp thuộc trường nào?** Thuộc tính `name` của `input type="file"` trở thành tên của một phần (*part*) trong request.
3. **Người dùng có biết cần chọn gì và kết quả ra sao?** Nhãn, mô tả loại tệp/giới hạn dung lượng, thông báo lỗi và xác nhận máy chủ phải rõ ràng.
4. **Nếu JavaScript hoặc tải mạng gặp lỗi thì sao?** HTML phải giữ được cơ chế gửi cơ bản, còn máy chủ phải xác thực và xử lý tệp an toàn.

Bài học thuộc chương **Tệp và kết quả biểu mẫu** của module **WEB_HTML**: xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích DOM và tải/gửi tài nguyên để trang vẫn sử dụng được trong điều kiện mạng chậm hoặc lỗi. Trọng tâm là **cấu trúc dữ liệu gửi lên** và **tên trường của tệp**; các yêu cầu xử lý tệp ở máy chủ được trình bày như những giới hạn bảo mật bắt buộc cần ghi nhớ.

Sau bài học, bạn có thể:

- Viết biểu mẫu HTML tải một hoặc nhiều tệp với `method="post"` và `enctype="multipart/form-data"`.
- Phân biệt `id`, `name`, `value`, `files` và tên tệp `filename` trong từng phần của HTTP request.
- Giải thích cấu trúc `multipart/form-data`, `boundary` và các phần dữ liệu dạng text/file.
- Chọn cách đặt tên trường hợp lý cho một tệp, nhiều tệp và nhiều nhóm tệp.
- Dùng `accept`, `multiple`, `required`, `label` và `aria-describedby` đúng mục đích.
- Sử dụng `FormData`/`fetch()` mà không tự làm sai header `Content-Type`.
- Thiết kế phản hồi lỗi và xác nhận phía máy chủ, kể cả khi JS không hoạt động, và kiểm thử các tình huống tải tệp lỗi.

## 1. Biểu mẫu thông thường và biểu mẫu có tệp khác nhau ở đâu?

Một biểu mẫu chỉ có trường chữ:

~~~html
<form action="/lien-he" method="post">
  <label for="contact-name">Họ và tên</label>
  <input id="contact-name" name="full_name" required>

  <button type="submit">Gửi thông tin</button>
</form>
~~~

Nếu không đặt `enctype`, cách mã hóa mặc định cho biểu mẫu `POST` là **`application/x-www-form-urlencoded`**. Các cặp tên–giá trị được biểu diễn dạng văn bản đã mã hóa, phù hợp với dữ liệu thông thường.

Ví dụ ý tưởng dữ liệu sau khi mã hóa:

~~~text
full_name=Nguyen+An
~~~

Chuỗi trên chỉ minh họa một giá trị không dấu; dữ liệu Unicode thực tế còn được mã hóa theo quy tắc URL encoding. Nhưng nếu người dùng chọn tệp PDF, chỉ chuyển tên tệp thành chuỗi **không phải gửi cả nội dung PDF**.

Vì vậy, đối với biểu mẫu chứa `input type="file"`, chúng ta dùng:

~~~html
<form action="/tai-ho-so" method="post"
      enctype="multipart/form-data">
  <label for="document">Tệp hồ sơ (PDF)</label>
  <input id="document"
         type="file"
         name="document"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Gửi hồ sơ</button>
</form>
~~~

Ở đây, **`multipart/form-data`** cho phép trình duyệt đóng gói **nhiều phần riêng biệt** trong cùng một request: có thể có trường chữ, một tệp hoặc nhiều tệp. Dữ liệu nhị phân của tệp được đưa vào phần tương ứng thay vì chỉ gửi một đường dẫn đến máy người dùng.

### Ba cách mã hóa thường gặp

| `enctype` | Cách dùng | Có phù hợp với tệp tải lên qua form không? |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Mặc định cho form POST thông thường, dữ liệu tên–giá trị văn bản. | **Không nên dùng** để chuyển nội dung file input. |
| `multipart/form-data` | Nhiều phần, mỗi phần có thông tin riêng; dùng cho file và dữ liệu văn bản kèm theo. | **Có, là lựa chọn chuẩn** khi upload qua form. |
| `text/plain` | Dạng văn bản đơn giản, chủ yếu có giá trị minh họa/debug; không phải format tích hợp đáng tin cậy. | **Không phù hợp** cho upload thực tế. |

`enctype` có tác dụng đối với cách gửi **`POST` bằng biểu mẫu**. Đặt `enctype="multipart/form-data"` trên form `GET` **không làm request GET tải lên nội dung tệp theo cách POST multipart**. Với thao tác tải tệp lên máy chủ, hãy khai báo cả **`method="post"`**.

## 2. Mẫu HTML chuẩn: tải một tệp cùng dữ liệu mô tả

Ví dụ một học viên gửi bài tập PDF kèm tiêu đề:

~~~html
<section aria-labelledby="upload-title">
  <h2 id="upload-title">Nộp bài tập HTML</h2>
  <p>
    Chọn một tệp PDF tối đa 5 MiB.
    Không tải lên tài liệu chứa thông tin cá nhân không cần thiết.
  </p>

  <form action="/nop-bai" method="post"
        enctype="multipart/form-data">
    <div>
      <label for="assignment-title">Tên bài tập</label>
      <input id="assignment-title"
             name="assignment_title"
             type="text"
             required>
    </div>

    <div>
      <label for="assignment-file">Tệp bài tập (PDF)</label>
      <input id="assignment-file"
             name="assignment_file"
             type="file"
             accept=".pdf,application/pdf"
             aria-describedby="file-hint"
             required>
      <p id="file-hint">
        Chọn một tệp .pdf tối đa 5 MiB. Sau khi chọn,
        bấm “Nộp bài tập” để gửi.
      </p>
    </div>

    <button type="submit">Nộp bài tập</button>
  </form>
</section>
~~~

Những thuộc tính cần chú ý:

- `action="/nop-bai"`: URL **máy chủ nhận request**, không phải nơi trình duyệt tự lưu tệp; tuyến này cần được triển khai thật.
- `method="post"`: gửi dữ liệu bằng HTTP POST.
- `enctype="multipart/form-data"`: yêu cầu trình duyệt đóng gói các phần của biểu mẫu đúng định dạng tải tệp.
- `name="assignment_title"`: tên trường văn bản phía máy chủ.
- `name="assignment_file"`: **tên trường file upload** phía máy chủ.
- `id`/`for`: liên kết nhãn với điều khiển, **không quyết định tên dữ liệu gửi**.
- `accept`: gợi ý loại tệp có thể chọn; **không thay thế kiểm tra định dạng tệp ở server**.
- `required`: hỗ trợ kiểm tra có lựa chọn tệp theo cơ chế browser; máy chủ vẫn phải kiểm tra.
- `aria-describedby="file-hint"`: gắn mô tả loại tệp và dung lượng với điều khiển cho công nghệ hỗ trợ.

Giới hạn **5 MiB** trong lời hướng dẫn là **quy tắc nghiệp vụ giả định**. HTML không có thuộc tính phổ quát `max-file-size` để tự kiểm tra dung lượng tệp. Máy chủ phải thực thi giới hạn; JavaScript có thể hỗ trợ cảnh báo sớm.

**Chọn tệp chưa có nghĩa là đã tải lên.** Thông thường, người dùng cần kích hoạt nút nộp để trình duyệt gửi request. Sau đó, máy chủ xử lý và phản hồi; không được hiện “Nộp thành công” ngay khi sự kiện `change` của input file xảy ra.

## 3. `name` của file input là khóa để máy chủ nhận đúng tệp

Xét phần tử:

~~~html
<label for="cv">Hồ sơ cá nhân (PDF)</label>
<input id="cv"
       type="file"
       name="cv_file"
       accept=".pdf,application/pdf">
~~~

Ba tên có vai trò khác nhau:

| Thành phần | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| `id` | `cv` | Nhận diện phần tử trong DOM; liên kết với `label for="cv"`. |
| `name` | `cv_file` | **Tên trường** mà trình duyệt gửi lên máy chủ; máy chủ tìm tệp theo khóa này. |
| Tên tệp người dùng chọn | `ho-so.pdf` | Thông tin tên tệp trong metadata của phần dữ liệu tệp, thường ở tham số `filename`. |

Nếu người dùng chọn `ho-so.pdf`, phần tệp trong request sẽ mang tên trường **`cv_file`**, chứ không tự đổi thành `ho-so.pdf`.

### Khi thiếu `name`

~~~html
<!-- Có nhãn, có id, người dùng chọn được file, nhưng thiếu name -->
<label for="proof">Minh chứng</label>
<input id="proof" type="file" accept=".pdf">
~~~

Với cơ chế gửi biểu mẫu thông thường, một điều khiển **không có `name`** không tạo cặp trường có tên trong dữ liệu biểu mẫu, nên máy chủ **không nhận được tệp qua trường mong đợi**. Có `id` không thay thế `name`.

Sửa lại:

~~~html
<label for="proof">Minh chứng (PDF)</label>
<input id="proof"
       type="file"
       name="proof_file"
       accept=".pdf">
~~~

### Một `name` tốt cần đáp ứng điều gì?

- Có ý nghĩa nghiệp vụ: `profile_photo`, `supporting_document`, `attachments`.
- Khớp với tên field mà **máy chủ mong đợi**, kể cả chữ hoa/thường nếu framework phân biệt.
- Không bị thay đổi tùy tiện giữa HTML, JavaScript và mã server.
- Không chứa thông tin cá nhân như email hay mã truy cập nếu không cần.
- Nếu có nhiều nhóm file, đặt tên khác nhau, ví dụ `identity_document` và `assignment_file`, để server kiểm tra **quy tắc riêng**.

HTML không bắt buộc mọi name phải kết thúc bằng `_file` hoặc `[]`. Đây là **quy ước ứng dụng**, không phải cú pháp tải tệp bắt buộc.

## 4. Cấu trúc `multipart/form-data` trong HTTP request

Tên *multipart* nghĩa là phần thân request gồm nhiều **part**. Mỗi part có các header riêng và dữ liệu của nó. Trình duyệt dùng một chuỗi ngăn cách gọi là **boundary** để phân tách các part.

Ví dụ minh họa khái niệm với form chứa `assignment_title` và `assignment_file`:

~~~http
POST /nop-bai HTTP/1.1
Host: hoc.example.org
Content-Type: multipart/form-data; boundary=DemoBoundary123

--DemoBoundary123
Content-Disposition: form-data; name="assignment_title"

Bài thực hành số 1
--DemoBoundary123
Content-Disposition: form-data; name="assignment_file"; filename="bai-tap.pdf"
Content-Type: application/pdf

[các byte thực của tệp PDF]
--DemoBoundary123--
~~~

Đây là **mô hình được giản lược để đọc**, không phải raw request có thể sao chép nguyên vào máy chủ: HTTP thật dùng cách xuống dòng `CRLF` giữa header/boundary, trình duyệt có thể thêm header khác, chuỗi boundary được tạo động và phần `[các byte thực của tệp PDF]` đại diện cho dữ liệu nhị phân chứ không phải chữ gửi đi.

Các thành phần quan trọng:

| Thành phần | Ý nghĩa |
| --- | --- |
| `Content-Type: multipart/form-data; boundary=DemoBoundary123` | Header cấp request nói rằng body có nhiều part và cho biết chuỗi phân cách. |
| `--DemoBoundary123` | Dấu mở đầu một part, có tiền tố `--`. |
| `Content-Disposition: form-data; name="assignment_title"` | Part có tên trường `assignment_title`. |
| Nội dung `Bài thực hành số 1` | Giá trị của trường text. |
| `name="assignment_file"; filename="bai-tap.pdf"` | Part thuộc trường tệp `assignment_file`, tên tệp phía người dùng là metadata `filename`. |
| `Content-Type: application/pdf` trong part | Kiểu media được khai báo cho phần tệp; **không phải bằng chứng an toàn**. |
| `--DemoBoundary123--` | Dấu kết thúc multipart body. |

**Boundary không phải một “header tùy ý” có thể thiếu.** Máy chủ phải biết đúng chuỗi boundary được dùng trong body để phân tích các part. Trình duyệt tự tạo chuỗi này khi gửi form hoặc khi `fetch()` gửi `FormData`.

### Tại sao chỉ gửi `filename` là không đủ?

Nếu chỉ gửi văn bản `ho-so.pdf`, máy chủ biết **tên** nhưng chưa có **nội dung PDF**. Part upload cần dữ liệu tệp thực. Ngược lại, server có thể nhận một part có `filename` nhưng nội dung rỗng hoặc lỗi; **có metadata không đảm bảo file hợp lệ**.

## 5. Đặt tên trường khi có nhiều tệp

Có hai nhu cầu thường gặp:

1. **Một trường được phép chọn nhiều tệp** của cùng một loại.
2. **Nhiều trường tệp khác nhau** có mục đích và quy tắc riêng.

### Cách A: một input chọn nhiều tệp

~~~html
<form action="/gui-anh" method="post"
      enctype="multipart/form-data">
  <label for="gallery-photos">Ảnh minh họa (tối đa 3 ảnh)</label>
  <input id="gallery-photos"
         name="photos"
         type="file"
         accept="image/png,image/jpeg"
         multiple
         aria-describedby="gallery-help">
  <p id="gallery-help">
    Chọn tối đa 3 tệp PNG/JPEG, mỗi tệp không quá 5 MiB.
  </p>
  <button type="submit">Gửi ảnh</button>
</form>
~~~

`multiple` cho phép người dùng **chọn nhiều tệp** trong một điều khiển, nếu trình duyệt và giao diện hệ điều hành hỗ trợ. Đối với multipart, **nhiều part tệp có thể mang cùng `name="photos"`**, mỗi part mang `filename` riêng. Máy chủ phải đọc **tập các tệp** dưới tên field ấy, không chỉ lấy phần đầu.

Ví dụ khái niệm:

~~~text
name="photos"; filename="anh-1.jpg"  → dữ liệu tệp thứ nhất
name="photos"; filename="anh-2.png"  → dữ liệu tệp thứ hai
name="photos"; filename="anh-3.jpg"  → dữ liệu tệp thứ ba
~~~

Thuộc tính `multiple` **không đặt giới hạn 3 tệp hoặc 5 MiB**. Lời gợi ý trong ví dụ là quy tắc nghiệp vụ, phải được kiểm tra ở server; có thể thêm kiểm tra JavaScript để người dùng biết sớm.

### Có bắt buộc viết `name="photos[]"` không?

Không. Trong HTML/HTTP multipart, `photos[]` chỉ là **một chuỗi tên field** giống như `photos`. Một số framework phía server quy ước tên kết thúc bằng `[]` để nhận một mảng, số khác hỗ trợ lặp cùng tên mà không cần hậu tố.

~~~html
<!-- Hợp lệ nếu backend mong đợi trường "photos" -->
<input type="file" name="photos" multiple>

<!-- Cũng hợp lệ nếu backend quy ước trường "photos[]" -->
<input type="file" name="photos[]" multiple>
~~~

Trình duyệt **không tự chuyển tên `photos[]` thành mảng JSON**. Nó gửi các part multipart theo tên đã khai báo. Cách parse mảng thuộc về framework hoặc mã máy chủ.

**Nguyên tắc:** chọn tên theo hợp đồng server, kiểm tra thực tế với hai tệp, không thêm `[]` theo thói quen nếu backend không dùng quy ước ấy.

### Cách B: nhiều input với mục đích khác nhau

~~~html
<form action="/xac-minh" method="post"
      enctype="multipart/form-data">
  <label for="student-card">Ảnh thẻ học viên</label>
  <input id="student-card"
         name="student_card"
         type="file"
         accept="image/png,image/jpeg"
         required>

  <label for="consent-document">Văn bản đồng ý (PDF)</label>
  <input id="consent-document"
         name="consent_document"
         type="file"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Gửi hồ sơ xác minh</button>
</form>
~~~

Hai field `student_card` và `consent_document` dùng các quy tắc khác nhau: loại ảnh và PDF. Nếu đặt cùng `name`, server có thể khó biết file nào đáp ứng yêu cầu nào. Chúng cần tên field **riêng, có ngữ nghĩa nghiệp vụ**.

## 6. `accept`, `multiple` và `required` là hỗ trợ nhập liệu, không phải bảo vệ máy chủ

Các thuộc tính của file input:

| Thuộc tính | Ví dụ | Tác dụng | Điều không đảm bảo |
| --- | --- | --- | --- |
| `accept` | `accept=".pdf,application/pdf"` | Gợi ý loại tệp có thể chọn trong hộp chọn file. | Không ngăn mọi cách chọn tệp khác hoặc đổi đuôi tệp. |
| `multiple` | `multiple` | Cho phép chọn nhiều file từ một input. | Không giới hạn số file. |
| `required` | `required` | Hỗ trợ yêu cầu người dùng chọn file. | Không xác thực nội dung hoặc chất lượng file. |
| `name` | `name="document"` | Đặt tên trường gửi đến máy chủ. | Không phải tên file và không xác thực quyền upload. |
| `id` | `id="document-upload"` | Liên kết với `label` và dùng trong DOM. | Không quyết định tên part multipart. |
| `disabled` | `disabled` | Vô hiệu hóa điều khiển. | File không được gửi qua điều khiển disabled theo cơ chế form thông thường. |

### `accept` có thể dùng extension và MIME type

~~~html
<label for="avatar">Ảnh hồ sơ</label>
<input id="avatar"
       name="avatar"
       type="file"
       accept="image/png,image/jpeg,.jpg,.jpeg,.png">
~~~

Hoặc một nhóm loại ảnh:

~~~html
<label for="reference-images">Ảnh tham khảo</label>
<input id="reference-images"
       name="reference_images"
       type="file"
       accept="image/*"
       multiple>
~~~

`image/*` có thể cho phép chọn nhiều loại ảnh hơn hai định dạng PNG/JPEG. Nếu server **chỉ hỗ trợ PNG và JPEG**, việc viết `accept="image/*"` có thể tạo kỳ vọng sai; hãy đưa gợi ý gần với định dạng thật được xử lý.

**Một tệp tên `report.pdf` không chắc chứa PDF thật**, và header MIME part `application/pdf` có thể không đáng tin. Máy chủ phải đánh giá thực tế theo quy tắc: loại tệp được phép, cấu trúc/định dạng, kích thước và mục đích sử dụng.

### `required` và trường có nhiều tệp

~~~html
<label for="images">Ít nhất một ảnh</label>
<input id="images" name="images"
       type="file" accept="image/png,image/jpeg"
       multiple required>
~~~

`required` ở đây biểu thị người dùng phải **chọn ít nhất một tệp** khi kiểm tra native. Nó không có nghĩa “chọn tối thiểu hai” hoặc “chính xác ba” tệp. Nếu nghiệp vụ cần **2–5 tệp**, phải kiểm tra số lượng ở server và có thể cảnh báo sớm bằng JS.

### Không có thuộc tính HTML chuẩn `max-size` cho file

Các mẫu như:

~~~html
<!-- Không phải quy tắc giới hạn file size chuẩn -->
<input type="file" name="document" max="5242880">
<input type="file" name="document" data-max-size="5242880">
~~~

không biến `max` hoặc `data-max-size` thành giới hạn upload native. `max` có ý nghĩa với các loại đầu vào số/ngày phù hợp, **không thực thi dung lượng file**. `data-*` chỉ là dữ liệu riêng mà script có thể đọc; nó không tự xác thực.

## 7. `value` và `files`: trình duyệt không gửi đường dẫn trên máy người dùng

Với file input:

~~~html
<label for="exercise-file">Chọn tệp bài tập</label>
<input id="exercise-file"
       type="file"
       name="exercise_file"
       accept=".pdf">
~~~

JavaScript có thể đọc:

~~~javascript
const input = document.querySelector("#exercise-file");

if (input) {
  console.log(input.value);
  console.log(input.files);
}
~~~

`input.value` không nên được hiểu là **đường dẫn tệp thật của người dùng**. Vì quyền riêng tư, một số trình duyệt biểu diễn giá trị tương tự `C:\fakepath\bai-tap.pdf`. Đây là một đường dẫn giả có tính tương thích lịch sử, không phải đường dẫn có thể mở từ máy chủ.

`input.files` là một **`FileList`** biểu diễn các file được chọn mà trình duyệt cấp cho trang, thường có thuộc tính:

| Thuộc tính đối tượng `File` | Ý nghĩa |
| --- | --- |
| `file.name` | Tên tệp do môi trường cung cấp, ví dụ `bai-tap.pdf`. |
| `file.size` | Kích thước dữ liệu, tính theo **byte**. |
| `file.type` | MIME type được môi trường báo, có thể rỗng hoặc không chính xác. |
| `file.lastModified` | Dấu thời gian sửa đổi do môi trường cung cấp khi có. |

~~~javascript
const upload = document.querySelector("#exercise-file");

if (upload?.files?.length) {
  const file = upload.files[0];

  console.log("Tên:", file.name);
  console.log("Dung lượng byte:", file.size);
  console.log("Kiểu báo cáo:", file.type);
}
~~~

Không cần và không nên tìm cách truy cập đường dẫn đầy đủ trên máy người dùng để upload. Trình duyệt giữ quyền truy cập vào nội dung File đã chọn và gửi các byte khi biểu mẫu được submit đúng cách.

### Không thể tự đặt file bằng chuỗi tùy ý vào `value`

~~~javascript
// Không phải cách nạp một file từ ổ đĩa người dùng:
// document.querySelector('input[type="file"]').value =
//   "C:\\Users\\someone\\secret.pdf";
~~~

Các trình duyệt hiện đại giới hạn việc gán một đường dẫn không rỗng vào file input vì bảo mật. Mã có thể **xóa lựa chọn** bằng cách gán chuỗi rỗng trong những trường hợp phù hợp, nhưng không được tự ý chọn một file riêng tư bất kỳ trên thiết bị.

**Cần phân biệt:** `File` là dữ liệu phía browser được người dùng chọn hoặc được tạo trong ngữ cảnh được phép; `filename` gửi trong HTTP request là metadata. Máy chủ không nên lấy `filename` làm đường dẫn lưu tệp một cách mù quáng.

## 8. `FormData`: đọc tên trường và tệp trong JavaScript

Nếu biểu mẫu đã có `name` đầy đủ, `FormData` có thể thu thập các trường thành những cặp tên–giá trị:

~~~html
<form id="upload-form" action="/nop-bai" method="post"
      enctype="multipart/form-data">
  <label for="assignment">Tên bài tập</label>
  <input id="assignment" name="assignment_title" required>

  <label for="assignment-pdf">Tệp PDF</label>
  <input id="assignment-pdf" name="assignment_file"
         type="file" accept=".pdf" required>

  <button type="submit">Nộp bài</button>
</form>
~~~

~~~javascript
const form = document.querySelector("#upload-form");

if (form) {
  const data = new FormData(form);

  console.log(data.get("assignment_title")); // Chuỗi
  console.log(data.get("assignment_file"));  // File hoặc dữ liệu tương ứng

  for (const [name, value] of data.entries()) {
    if (value instanceof File) {
      console.log(name, value.name, value.size);
    } else {
      console.log(name, value);
    }
  }
}
~~~

Ví dụ log ở trên có ý nghĩa sau khi người dùng **đã chọn file và điền biểu mẫu**. Nếu chạy trong Console ngay khi chưa chọn file, bạn có thể thấy giá trị rỗng hoặc một đối tượng File biểu thị lựa chọn trống theo hành vi hiện hành; **không được coi sự tồn tại của một entry là bằng chứng đã chọn tệp thực**. Hãy kiểm tra `input.files.length` và kiểm tra tiếp ở máy chủ.

### `FormData.get()` và `FormData.getAll()`

Với một trường đơn:

~~~javascript
const title = data.get("assignment_title");
const file = data.get("assignment_file");
~~~

Với một trường có nhiều tệp cùng tên:

~~~javascript
const photos = data.getAll("photos");

for (const photo of photos) {
  if (photo instanceof File && photo.name !== "") {
    console.log(photo.name, photo.size);
  }
}
~~~

`get()` lấy **giá trị đầu tiên** của tên field; `getAll()` lấy **mọi giá trị** có tên đó. Điều này quan trọng khi `multiple` hoặc nhiều điều khiển cùng `name` tạo nhiều part.

### `append()` khác `set()`

~~~javascript
const data = new FormData();

data.append("photos", fileA);
data.append("photos", fileB);
// Có hai entry "photos" nếu fileA/fileB là File hợp lệ.

data.set("description", "Ảnh minh họa bài học");
// set thay thế các entry cùng tên bằng một giá trị.
~~~

`append()` có thể thêm **nhiều entry cùng tên**, phù hợp với nhiều tệp; `set()` sẽ **thay thế** các entry khác cùng tên. Đừng dùng `set("photos", file)` lặp trong một vòng rồi nghĩ máy chủ sẽ nhận đủ mọi file.

`fileA` và `fileB` trong ví dụ là **biến minh họa**, giả định ứng dụng đã có hai đối tượng `File` thực sự; đoạn mã không tự tạo hoặc lấy tệp từ thiết bị.

## 9. Gửi bằng `fetch()`: đừng tự đặt `Content-Type` khi body là `FormData`

Điểm dễ nhầm nhất:

~~~javascript
const form = document.querySelector("#upload-form");

if (form) {
  const data = new FormData(form);

  fetch(form.action, {
    method: "POST",
    body: data
  });
}
~~~

Khi `body` là `FormData`, trình duyệt tự đóng gói request theo `multipart/form-data` **và tự tạo boundary**. Bạn không cần tự dựng body nhị phân.

### Sai: cố định header multipart mà không có boundary phù hợp

~~~javascript
// Tránh cách này khi body là FormData:
fetch("/nop-bai", {
  method: "POST",
  headers: {
    "Content-Type": "multipart/form-data"
  },
  body: new FormData(form)
});
~~~

Header trên thiếu tham số `boundary` thực tế do trình duyệt tạo cho body. Máy chủ có thể không phân tích được các part. **Đừng tự đặt `Content-Type`** khi gửi FormData bằng `fetch()` hoặc `XMLHttpRequest` theo cách thông thường; để browser lo phần đó.

Đúng hơn:

~~~javascript
fetch("/nop-bai", {
  method: "POST",
  headers: {
    Accept: "application/json"
  },
  body: new FormData(form),
  credentials: "same-origin"
});
~~~

`Accept` nói về **định dạng phản hồi mong muốn** từ máy chủ, không thay thế `Content-Type` của request. `credentials: "same-origin"` dùng quy tắc credential của request cùng origin, không tự cung cấp xác thực hoặc token CSRF.

### `FormData` không phụ thuộc `enctype` của form trong JS

Khi bạn tự tạo `new FormData(form)` rồi gửi bằng `fetch()`, browser sẽ tạo multipart cho `FormData` ngay cả khi HTML form quên `enctype`. Tuy nhiên, **đừng dùng sự thật đó để bỏ `enctype="multipart/form-data"`**: nếu JavaScript không tải, người dùng sẽ quay về luồng submit HTML gốc, và file upload cần `enctype` đúng.

Vì vậy, để progressive enhancement:

~~~html
<form action="/nop-bai"
      method="post"
      enctype="multipart/form-data">
  <!-- Các trường, file input có name, nút submit -->
</form>
~~~

Sau đó **tùy chọn** gắn listener `submit` để thực hiện `fetch()`. Cần xử lý kết quả mạng và máy chủ, không tự báo thành công ngay sau lời gọi.

## 10. Ví dụ nâng cao có phản hồi chờ, thành công và lỗi

Giả sử máy chủ `POST /nop-bai` hỗ trợ **hai cách phản hồi**:

- Với form HTML gốc: trả trang lỗi hoặc redirect đến trang xác nhận.
- Với JavaScript gửi `Accept: application/json`: trả JSON với status phù hợp.

Hợp đồng JSON **do ứng dụng giả định**, không phải HTML tự định nghĩa:

~~~json
{
  "ok": true,
  "message": "Tệp bài tập đã được ghi nhận."
}
~~~

Khi lỗi dữ liệu, ví dụ HTTP 422:

~~~json
{
  "ok": false,
  "message": "Tệp phải là PDF và không lớn hơn 5 MiB."
}
~~~

### HTML vẫn gửi được nếu script lỗi

~~~html
<form id="student-upload"
      action="/nop-bai"
      method="post"
      enctype="multipart/form-data">
  <label for="student-assignment">Tên bài tập</label>
  <input id="student-assignment"
         name="assignment_title"
         type="text"
         required>

  <label for="student-file">Tệp PDF cần nộp</label>
  <input id="student-file"
         name="assignment_file"
         type="file"
         accept=".pdf,application/pdf"
         aria-describedby="student-file-rule"
         required>
  <p id="student-file-rule">Chọn PDF tối đa 5 MiB.</p>

  <button type="submit" id="student-upload-button">
    Nộp bài tập
  </button>
</form>

<p id="upload-status" role="status"></p>
~~~

### Script tăng cường, không phá luồng native

~~~javascript
const form = document.querySelector("#student-upload");
const fileInput = document.querySelector("#student-file");
const button = document.querySelector("#student-upload-button");
const status = document.querySelector("#upload-status");

if (form && fileInput && button && status && typeof fetch === "function") {
  let inFlight = false;
  const maxBytes = 5 * 1024 * 1024;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (inFlight) return;

    const file = fileInput.files?.[0];
    if (!file || file.name === "") {
      status.textContent = "Hãy chọn một tệp PDF trước khi nộp.";
      return;
    }

    if (file.size > maxBytes) {
      status.textContent = "Tệp vượt quá giới hạn 5 MiB.";
      return;
    }

    // Lấy dữ liệu trước khi thay đổi trạng thái các điều khiển.
    const body = new FormData(form);
    inFlight = true;
    button.setAttribute("aria-disabled", "true");
    status.textContent = "Đang gửi tệp bài tập…";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body,
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });

      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error("Định dạng phản hồi không đúng hợp đồng.");
      }

      const result = await response.json();
      if (response.ok && result?.ok === true) {
        status.textContent = "Tệp bài tập đã được ghi nhận.";
        return;
      }

      if (response.status === 413) {
        status.textContent =
          "Tệp hoặc tổng dữ liệu gửi vượt giới hạn máy chủ.";
      } else if (response.status === 415) {
        status.textContent =
          "Định dạng tệp chưa được hỗ trợ. Hãy chọn PDF hợp lệ.";
      } else if (response.status === 422) {
        status.textContent =
          typeof result?.message === "string"
            ? result.message
            : "Hãy kiểm tra lại tệp và thông tin đã nhập.";
      } else {
        status.textContent =
          "Chưa thể hoàn tất. Hãy kiểm tra trạng thái trước khi thử lại.";
      }
    } catch (error) {
      console.error("Không nhận được xác nhận:", error);
      status.textContent =
        "Chưa nhận được xác nhận đáng tin cậy. " +
        "Hãy kiểm tra trạng thái nộp bài trước khi thử lại.";
    } finally {
      inFlight = false;
      button.removeAttribute("aria-disabled");
    }
  });
}
~~~

Đây là ví dụ **minh họa luồng**, có một input file và giả định server trả JSON đúng hợp đồng. Nếu server trả trang HTML khi lỗi 413 ngay từ reverse proxy, mã sẽ đi vào nhánh không nhận được JSON và không thể biết chắc tác vụ đã được xử lý hay chưa; cần cấu hình phản hồi thống nhất và có trang kiểm tra trạng thái cho sản phẩm thật.

### Vì sao không gọi “Đã nộp” ngay khi bắt đầu `fetch()`?

Vì `fetch()` có thể nhận HTTP 413, 415, 422, 500 hoặc bị ngắt kết nối. Với các API thông thường, `fetch()` **không tự reject chỉ vì HTTP status là 4xx/5xx**; phải kiểm tra `response.ok`/`response.status` và dữ liệu phản hồi theo hợp đồng.

Lỗi mạng còn có một điểm tinh tế: request có thể **đã tới máy chủ**, nhưng response bị mất. Trong tình huống đó, client chỉ biết **chưa nhận được xác nhận**, không thể chắc chắn tệp chưa được ghi nhận. Không tự động retry vô hạn khiến hệ thống có nhiều bản ghi trùng.

### Chặn gửi trùng phía client không thay thế máy chủ

Biến `inFlight` giảm việc gửi hai request đồng thời trong cùng một giao diện. `aria-disabled` thông báo trạng thái cho công nghệ hỗ trợ, nhưng **không tự chặn click**; đoạn mã chặn dựa vào `inFlight`. Nếu bạn dùng `disabled` trên nút, hãy kiểm thử focus và đừng vô hiệu hóa input tệp trước khi tạo `FormData`, vì điều khiển disabled không đóng góp giá trị vào biểu mẫu.

Máy chủ vẫn phải kiểm tra trùng hoặc dùng khóa idempotency khi nghiệp vụ yêu cầu, nhất là với tài liệu chỉ được nộp một lần.

## 11. Kiểm tra file size và type bằng JavaScript chỉ là bước hỗ trợ

Trước khi tải, bạn có thể xem danh sách tệp đã chọn:

~~~javascript
const photos = document.querySelector("#gallery-photos");
const maxBytes = 5 * 1024 * 1024; // 5 MiB
const allowedTypes = new Set(["image/png", "image/jpeg"]);

if (photos) {
  photos.addEventListener("change", () => {
    const chosen = [...photos.files];

    if (chosen.length > 3) {
      console.warn("Chỉ được chọn tối đa 3 ảnh.");
    }

    for (const file of chosen) {
      if (file.size > maxBytes) {
        console.warn("Tệp quá lớn:", file.name);
      }

      if (!allowedTypes.has(file.type)) {
        console.warn("Kiểu tệp không phù hợp:", file.name);
      }
    }
  });
}
~~~

Ví dụ này chỉ **ghi log kỹ thuật** để minh họa; trong sản phẩm cần hiển thị thông báo bằng HTML dễ nhìn, liên kết với trường và, nếu cần, ngăn gửi ở client. Dù có kiểm tra client đầy đủ:

- `file.type` có thể rỗng hoặc không phản ánh nội dung thực.
- Tệp có thể bị đổi tên hoặc được tạo thủ công.
- Script có thể bị tắt hoặc request có thể được gửi trực tiếp.
- Giới hạn dung lượng ở server vẫn cần được áp dụng trong quá trình nhận dữ liệu, **trước khi làm cạn tài nguyên**.

**5 MiB = 5 × 1024 × 1024 = 5.242.880 byte** theo định nghĩa MiB. Nếu tổ chức ghi giới hạn “5 MB” theo hệ thập phân, con số byte có thể khác; hãy dùng một quy tắc nhất quán giữa giao diện và máy chủ.

### Thông báo trạng thái file phải rõ

| Tình huống | Thông báo phù hợp |
| --- | --- |
| Chưa chọn file | “Hãy chọn tệp PDF cần nộp.” |
| File quá lớn | “Tệp vượt quá 5 MiB. Hãy chọn tệp nhỏ hơn.” |
| Sai định dạng | “Chỉ chấp nhận PDF. Hãy chọn một tệp PDF hợp lệ.” |
| Đang gửi | “Đang gửi tệp bài tập…” |
| Đã được server tiếp nhận | “Tệp đã được ghi nhận.” khi đúng trạng thái xử lý. |
| Đang kiểm tra/duyệt ở server | “Tệp đã được tiếp nhận để kiểm tra, chưa hoàn tất xử lý.” |
| Không nhận được response | “Chưa nhận được xác nhận. Hãy kiểm tra tình trạng trước khi gửi lại.” |

Đừng nói **“Tệp an toàn”** chỉ vì extension hoặc MIME khớp. Nếu hệ thống quét virus hoặc kiểm tra hồ sơ sau upload, “đã tiếp nhận” và “đã chấp thuận” là **hai trạng thái khác nhau**.

## 12. Máy chủ phải xử lý dữ liệu multipart theo đúng tên field

Trình duyệt gửi request; máy chủ là nơi:

1. **Phân tích multipart body** theo boundary.
2. Lấy trường văn bản như `assignment_title` từ các part.
3. Lấy file dưới tên field như `assignment_file`.
4. Kiểm tra sự hiện diện, số lượng, kích thước, loại tệp và cấu trúc nội dung.
5. Kiểm tra người gửi có quyền upload cho bài học/đơn hàng/tài khoản tương ứng không.
6. Lưu tệp an toàn, tạo tên lưu nội bộ phù hợp và lưu metadata đáng tin cần thiết.
7. Trả kết quả chính xác: đã lưu, đang xử lý, bị từ chối hoặc lỗi.

Ví dụ hợp đồng dạng văn bản:

~~~text
POST /nop-bai
Content-Type: multipart/form-data; boundary=...

Các trường server mong đợi:
- assignment_title: một chuỗi không rỗng, giới hạn độ dài.
- assignment_file: một tệp PDF, tối đa 5 MiB.

Kết quả ví dụ:
- 201: bài và tệp đã được ghi nhận.
- 422: thiếu hoặc sai trường / nội dung không hợp lệ.
- 413: vượt giới hạn kích thước request.
- 415: kiểu dữ liệu yêu cầu không được hỗ trợ trong hợp đồng.
- 500/503: sự cố xử lý phía server.
~~~

**HTTP status trong ví dụ là lựa chọn của hợp đồng ứng dụng**, không có quy tắc rằng mọi server phải dùng 422 cho mọi lỗi file. Một số máy chủ hoặc proxy có thể từ chối request quá lớn trước khi mã ứng dụng có cơ hội đọc field. Vì vậy, phải thiết kế cả thông báo chung và cấu hình tầng hạ tầng.

### Tên field sai: server không tìm thấy tệp dù người dùng đã chọn

HTML:

~~~html
<input type="file" name="document_upload">
~~~

Server lại mong:

~~~text
assignment_file
~~~

Kết quả: trình duyệt gửi part dưới `document_upload`, còn server tìm `assignment_file` nên có thể báo thiếu tệp. Không sửa bằng cách đổi `id`; phải thống nhất **`name` trong HTML với tên field được server parse**.

### Đừng tin tên file để tạo đường dẫn lưu

Tên tệp và các thông tin part là **dữ liệu do client cung cấp**, có thể không đáng tin. Máy chủ không nên dùng trực tiếp `filename` để tạo đường dẫn, cho phép ghi đè tệp hệ thống hoặc cho tải về dưới tên/kiểu không an toàn.

Cách xử lý an toàn thường bao gồm:

- Tạo **định danh lưu trữ riêng** thay vì dùng thẳng tên tệp người dùng.
- Chuẩn hóa và giới hạn metadata tên tệp, không tin đường dẫn có trong tên.
- Giới hạn số lượng, kích thước từng tệp và kích thước tổng request.
- Kiểm tra định dạng bằng parser/đặc trưng nội dung tin cậy, không dựa duy nhất vào extension/MIME.
- Quét hoặc xử lý nội dung theo mức rủi ro và yêu cầu hệ thống, nhất là file có thể chứa macro hoặc nội dung hoạt động.
- Lưu ngoài nơi thực thi mã hoặc thư mục công khai khi phù hợp; chỉ trả file qua cơ chế kiểm tra quyền và header an toàn.
- Giới hạn quyền người dùng và quản lý vòng đời tệp: lưu, đổi, xóa, hết hạn.

Đây là **nguyên tắc thiết kế**; việc triển khai thật phụ thuộc backend, hệ thống lưu trữ và chính sách bảo mật. HTML client không thể thực thi thay những quy tắc này.

## 13. Quyền riêng tư của người dùng khi tải file

Một tệp có thể chứa:

- Họ tên, số điện thoại, địa chỉ, mã học viên.
- Metadata từ ảnh: thời điểm chụp, thông tin thiết bị hoặc vị trí khi có.
- Thông tin nội bộ, tài liệu chưa công bố.
- Nội dung không phù hợp với mục đích nhận tệp.

Vì vậy, giao diện nên:

1. **Nói rõ mục đích**: “Chọn tệp bài tập PDF” thay vì “Upload file” chung chung.
2. **Chỉ yêu cầu dữ liệu cần thiết**; không thu thập ảnh giấy tờ khi chỉ cần bài tập HTML.
3. **Thông báo loại tệp, số lượng, dung lượng** trước khi người dùng chọn.
4. **Dùng HTTPS** để bảo vệ đường truyền; POST không tự mã hóa dữ liệu.
5. **Không đưa tên tệp hoặc dữ liệu nhạy cảm vào thông điệp công khai, URL hoặc log không kiểm soát**.
6. **Giữ khả năng hủy lựa chọn/sửa trước khi submit** và thông báo trung thực sau khi gửi.

Trình duyệt không được tự lấy tệp từ máy người dùng mà họ chưa chọn thông qua file input chuẩn. Tuy vậy, khi người dùng đã chọn tệp và submit, dữ liệu có thể được gửi đến server; hãy đảm bảo họ hiểu hành động đó.

### Không lưu thông tin xác thực trong tên trường

Không viết kiểu:

~~~html
<!-- Không nên nhét token hoặc dữ liệu riêng vào name -->
<input type="file"
       name="document_token_SECRET_VALUE">
~~~

`name` chỉ cần là **khóa nghiệp vụ** như `document` hoặc `attachment`. Xác thực/ủy quyền phải được thiết kế riêng theo cơ chế an toàn, không dựa vào việc người dùng không biết tên field.

## 14. Kết quả upload: không chỉ có “thành công” và “thất bại”

Máy chủ có thể xử lý tệp theo nhiều giai đoạn. Một tệp đã nhận có thể vẫn đang được kiểm tra định dạng, quét hoặc chờ duyệt.

| Trạng thái máy chủ | Thông điệp nên dùng |
| --- | --- |
| Đã lưu bản ghi và tệp thành công | “Tệp bài tập đã được ghi nhận.” |
| Đã nhận nhưng chờ quét/xử lý | “Tệp đã được tiếp nhận và đang được kiểm tra.” |
| Tệp sai loại hoặc cấu trúc | “Tệp không đáp ứng định dạng yêu cầu. Hãy chọn PDF hợp lệ.” |
| Tệp vượt kích thước | “Tệp vượt quá giới hạn. Vui lòng chọn tệp nhỏ hơn.” |
| Người dùng không có quyền | “Bạn không có quyền nộp tệp cho bài học này.” nếu phù hợp. |
| Mất kết nối trước khi có phản hồi | “Chưa nhận được xác nhận. Hãy kiểm tra lịch sử nộp bài trước khi gửi lại.” |

### Trang xác nhận không cần JavaScript

Sau khi xử lý thành công, server có thể trả trang xác nhận:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đã ghi nhận bài tập</title>
  </head>
  <body>
    <main>
      <h1>Bài tập đã được ghi nhận</h1>
      <p>Hệ thống đã tiếp nhận hồ sơ theo yêu cầu của bạn.</p>
      <p>
        <a href="/tai-khoan/bai-tap">
          Xem danh sách bài tập đã nộp
        </a>
      </p>
    </main>
  </body>
</html>
~~~

Các URL ví dụ phải được triển khai thật. Nếu máy chủ chỉ tiếp nhận để quét sau, tiêu đề trang **không nên nói đã chấp thuận nội dung**. Chỉ hiển thị mã xác nhận hoặc đường tải nếu server thực sự cấp và đã bảo vệ quyền xem.

### POST/Redirect/GET sau upload

Một luồng phổ biến:

~~~text
Trình duyệt
  POST /nop-bai (multipart/form-data)
       |
       v
Máy chủ kiểm tra và ghi nhận tệp
       |
       v
HTTP 303 See Other
Location: /tai-khoan/bai-tap/ket-qua
       |
       v
Trình duyệt GET trang kết quả
~~~

Mô hình **POST/Redirect/GET (PRG)** giúp giảm nguy cơ submit lại tệp khi tải lại trang kết quả. Tuy vậy, **PRG không ngăn hai POST độc lập tới máy chủ**; cần ràng buộc nghiệp vụ hoặc idempotency khi một bài chỉ được phép nộp một lần.

## 15. Lỗi và tình huống mạng bất ổn khi tải tệp

Tệp có thể lớn, nên quá trình gửi có nhiều trạng thái người dùng cần biết:

| Tình huống | Điều client có thể biết | Hướng xử lý |
| --- | --- | --- |
| Chưa chọn tệp bắt buộc | Trình duyệt thấy input trống. | Yêu cầu chọn tệp; cung cấp nhãn và hướng dẫn. |
| Đã chọn nhưng chưa submit | Dữ liệu file nằm ở phía browser, chưa có xác nhận server. | Hiển thị file được chọn nếu cần, không nói đã upload. |
| Đang gửi qua mạng | Request chưa nhận kết quả cuối. | Thông báo “Đang gửi…”, tránh nhiều request đồng thời. |
| HTTP 413 từ server/proxy | Dữ liệu request quá lớn theo chính sách tầng nhận. | Thông báo giới hạn kích thước thật và cách chọn tệp khác. |
| HTTP 415 hoặc 422 | Tệp/giá trị bị từ chối theo hợp đồng backend. | Hiển thị lý do và cách sửa. |
| Server báo đã nhận để xử lý sau | Tệp có thể đang chờ quét hoặc xử lý. | Thông báo “Đã tiếp nhận, đang xử lý”. |
| HTTP 500/503 | Server có phản hồi lỗi. | Không báo thành công; có đường kiểm tra trạng thái. |
| Kết nối bị ngắt | Không có xác nhận đáng tin từ server. | Tránh khẳng định chưa upload; kiểm tra trạng thái trước khi thử lại. |

### `fetch()` không cung cấp sẵn phần trăm tiến độ upload theo cách đơn giản

Khi muốn hiển thị **phần trăm byte đã tải lên**, đừng tự tăng thanh progress theo thời gian rồi nói đó là phần trăm thật. Fetch API thông thường không cung cấp một cơ chế sự kiện upload progress tương đương `XMLHttpRequest.upload.onprogress` trong mọi môi trường. Nếu sản phẩm thật cần thông tin tiến độ upload, có thể dùng API phù hợp như XHR, kiến trúc upload theo phần/chunk hoặc tính năng do nền tảng cung cấp, với xử lý kiểm thử riêng.

**Tiến độ truyền byte chưa phải tiến độ xử lý ở server.** 100% dữ liệu đã được gửi không nghĩa tệp đã được quét, lưu, xét duyệt hoặc phản hồi thành công.

## 16. HTML vẫn dùng được khi CSS/JavaScript lỗi

Một biểu mẫu được viết đầy đủ bằng HTML có thể tiếp tục hoạt động mà không cần script:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Nộp bài tập HTML</title>
  </head>
  <body>
    <main>
      <h1>Nộp bài tập HTML</h1>
      <p>
        Chọn một tệp PDF tối đa 5 MiB.
        Không nộp thông tin cá nhân ngoài nội dung bài tập.
      </p>

      <form action="/nop-bai"
            method="post"
            enctype="multipart/form-data">
        <div>
          <label for="lesson-title">Tên bài tập</label>
          <input id="lesson-title"
                 name="assignment_title"
                 type="text"
                 required>
        </div>

        <div>
          <label for="lesson-file">Tệp bài tập (PDF)</label>
          <input id="lesson-file"
                 name="assignment_file"
                 type="file"
                 accept=".pdf,application/pdf"
                 aria-describedby="lesson-file-help"
                 required>
          <p id="lesson-file-help">
            Giới hạn một PDF, tối đa 5 MiB.
            Sau khi chọn, bấm “Nộp bài tập”.
          </p>
        </div>

        <button type="submit">Nộp bài tập</button>
      </form>
    </main>
  </body>
</html>
~~~

Phân tích theo từng điều kiện:

| Điều kiện | Điều còn hoạt động | Giới hạn cần hiểu |
| --- | --- | --- |
| CSS bị chặn | `main`, `h1`, `label`, `input`, `button` giữ ý nghĩa gốc. | Bố cục có thể không đẹp nhưng không mất trường tệp. |
| JavaScript không tải | Browser dùng `method="post"` và `enctype="multipart/form-data"` để gửi tệp. | Server phải xử lý multipart và trả trang HTML/redirect. |
| Mạng chậm | Người dùng vẫn đọc yêu cầu loại tệp/giới hạn từ HTML đã nhận. | Không hứa gửi xong nhanh hay không cần mạng. |
| Server từ chối tệp | Server có thể trả trang lỗi với lời giải thích. | Browser không tự tạo phản hồi lỗi nghiệp vụ. |
| Browser không hỗ trợ một tính năng nâng cao | File input và submit gốc vẫn là điểm xuất phát. | Có thể cần kiểm tra mức hỗ trợ của thiết bị/hộp chọn file. |

**Không phụ thuộc hoàn toàn vào JavaScript tạo input hoặc gửi dữ liệu** nếu nghiệp vụ có thể dùng biểu mẫu HTML chuẩn. Với ứng dụng một trang bắt buộc JS, vẫn cần thiết kế trạng thái lỗi mạng, giới hạn upload và khả năng tiếp cận; nhưng HTML form gốc là nền tảng tốt khi có thể áp dụng.

## 17. `formenctype`: trường hợp có nhiều nút gửi

Một số form có nhiều nút submit và cần cách xử lý khác nhau. HTML cho phép nút submit thay đổi một số thuộc tính của form:

~~~html
<form action="/nop-bai"
      method="post"
      enctype="multipart/form-data">
  <label for="upload-draft-file">Tệp bài tập</label>
  <input id="upload-draft-file"
         name="assignment_file"
         type="file">

  <button type="submit"
          name="action"
          value="submit">
    Nộp bài
  </button>
</form>
~~~

`formenctype` trên nút có thể **ghi đè `enctype` của form** cho lần gửi được kích hoạt bởi nút đó, khi phương thức gửi phù hợp:

~~~html
<button type="submit"
        formenctype="multipart/form-data">
  Gửi kèm tệp
</button>
~~~

Trong một form tải tệp thông thường, **đặt `enctype` trực tiếp trên `form`** như ví dụ chính rõ ràng và an toàn hơn cho người học. Chỉ sử dụng `formenctype` khi có nhu cầu gửi khác nhau thực sự, đồng thời kiểm tra rằng nút được kích hoạt và định dạng mà server mong đợi khớp nhau.

Ngoài `formenctype`, nút submit có thể có `formaction`/`formmethod` trong các trường hợp được hỗ trợ. Nếu JavaScript lấy `new FormData(form)` mà cần biết nút submit nào đã được kích hoạt, có thể xem xét `SubmitEvent.submitter` và các API FormData phù hợp; không mặc định mọi nút đều gửi đến cùng endpoint hoặc cùng nghiệp vụ.

## 18. Hướng dẫn kiểm tra bằng DevTools

### Bước 1: xem DOM

Mở **Developer Tools → Elements**, chọn form và input file:

- Form có đúng `action`, `method="post"` và `enctype="multipart/form-data"` không?
- File input có `name` chính xác theo hợp đồng backend không?
- `id`/`label for` có liên kết đúng không?
- Nếu dùng `multiple`, server có đọc mọi tệp cùng `name` không?
- `accept` và lời mô tả có đúng định dạng, số lượng, dung lượng thật mà server chấp nhận không?
- Không có trường nào bị `disabled` ngoài ý muốn khi submit?

### Bước 2: xem Network

Chọn một tệp **thử nghiệm không nhạy cảm**, submit rồi mở yêu cầu POST trong **Network**:

1. Request Method có phải `POST` không?
2. Request URL là endpoint mong đợi hay đang bị chuyển đến nơi khác?
3. Request Headers có `Content-Type: multipart/form-data; boundary=...` không?
4. Trong payload/form data, tên field có phải `assignment_file`/`photos` như thiết kế không?
5. Với nhiều tệp, có nhiều entry tương ứng hay chỉ có một?
6. Server trả HTTP status và thông báo gì? Có chuyển hướng 303 hay trả HTML/JSON?

Giao diện Network có thể hiển thị multipart dưới dạng bảng trường–giá trị hoặc dạng nguồn; không phải trình duyệt nào cũng hiển thị raw body giống nhau. **Đừng chia sẻ ảnh chụp Network có tài liệu, cookie, token hay dữ liệu riêng tư.**

### Bước 3: thử trường hợp lỗi

- Không chọn tệp bắt buộc rồi submit.
- Chọn file sai định dạng nếu UI cho phép; xác nhận server từ chối.
- Chọn file vượt giới hạn trong môi trường thử, không dùng tài liệu nhạy cảm.
- Chọn nhiều tệp và xác minh server không bỏ sót các part cùng tên.
- Dùng file tên có dấu tiếng Việt để phát hiện vấn đề xử lý encoding của backend.
- Giả lập mạng chậm rồi ngắt kết nối để xem thông báo **chưa nhận xác nhận**.
- Tắt JavaScript và CSS, thử upload lại; xác nhận server trả trang kết quả đọc được.
- Dùng Tab, Enter và trình đọc màn hình nếu có điều kiện để kiểm tra nhãn, hướng dẫn và lỗi.

### Bước 4: kiểm tra server

Không chỉ thấy request có tệp là đủ. Backend cần được kiểm tra:

- Không tin `filename`, extension hoặc `Content-Type` do client gửi.
- Không ghi file vượt giới hạn hoặc vượt quyền của người dùng.
- Không tạo nhiều bản ghi nếu tác vụ chỉ cho phép một lần mà request bị gửi lại.
- Không công khai file riêng tư sau upload.
- Trả thông báo an toàn, có thể xử lý, không lộ đường dẫn hệ thống hoặc stack trace.

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Có `input type="file"` nhưng form thiếu `enctype="multipart/form-data"`. | Luồng native POST không gửi dữ liệu file theo định dạng yêu cầu. | Đặt `enctype` đúng trên form. |
| Đặt `enctype` đúng nhưng `method="get"`. | GET không trở thành request upload multipart chuẩn. | Dùng POST cho upload. |
| Có `id` mà thiếu `name`. | Server không nhận field upload như mong đợi. | Đặt `name` đúng hợp đồng. |
| Dùng `name="avatar"` ở HTML nhưng server tìm `profile_photo`. | Backend báo thiếu tệp. | Thống nhất tên field. |
| Nghĩ `filename` cũng là tên field. | Nhầm metadata file với khóa part. | Phân biệt `name` và `filename`. |
| Viết `name="files[]"` rồi cho rằng HTML tự tạo mảng JSON. | Server có thể parse sai. | Theo quy ước framework hoặc xử lý nhiều part cùng tên. |
| Dùng `multiple` để giới hạn tối đa ba file. | Người dùng có thể chọn nhiều hơn ba. | Kiểm tra số lượng ở server và hỗ trợ bằng JS. |
| Dùng `accept=".pdf"` rồi tin file chắc là PDF an toàn. | Dễ bị bypass bằng đổi tên hoặc request thủ công. | Kiểm tra định dạng/nội dung thực ở server. |
| Dùng `max="5242880"` trên file input. | Không tạo giới hạn size native. | Kiểm tra `File.size` để báo sớm và chặn server-side. |
| Tự đặt `Content-Type: multipart/form-data` khi `fetch` gửi `FormData`. | Thiếu boundary khớp; server không parse được. | Để browser tạo header và boundary. |
| Dùng `data.set("files", file)` nhiều lần. | Chỉ còn giá trị cuối theo tên đó. | Dùng `append()` hoặc form multiple đúng. |
| Disable input trước `new FormData(form)`. | File bị loại khỏi dữ liệu biểu mẫu. | Lấy FormData trước hoặc đừng disable trường. |
| Đọc `input.value` rồi gửi chuỗi `C:\fakepath\...`. | Không gửi được nội dung file. | Dùng form POST multipart hoặc `File`/`FormData`. |
| Lưu file theo nguyên `filename` từ client. | Có thể gây ghi đè, đường dẫn nguy hiểm hoặc lộ dữ liệu. | Tạo tên lưu riêng, kiểm tra và giới hạn quyền. |
| Báo thành công ngay sau `change` hoặc `fetch()`. | Tệp có thể chưa được gửi hoặc server từ chối. | Chờ phản hồi đáng tin, phân biệt trạng thái. |
| Chỉ cho upload qua JavaScript, không có action/method. | JavaScript lỗi thì không nộp được. | Giữ form native và phản hồi HTML server. |
| Chỉ đổi màu viền để báo lỗi file. | Người dùng có thể không biết vì sao. | Có thông báo bằng chữ, gắn mô tả với trường. |

## 20. Bài tập thực hành

### Bài 1 — Hoàn thiện biểu mẫu một tệp

Viết HTML cho biểu mẫu nộp tài liệu PDF:

- `form action="/upload-document" method="post"`.
- Đúng `enctype` để gửi nội dung tệp.
- Trường văn bản `name="document_title"` có `label`.
- File input `id="document" name="document_file"`, gợi ý PDF, bắt buộc.
- Nút submit “Gửi tài liệu”.

Giải thích **`id`**, **`name`** và tên tệp người dùng chọn khác nhau ở đâu.

### Bài 2 — Phân tích HTTP multipart

Cho một request giản lược:

~~~http
Content-Type: multipart/form-data; boundary=TestBoundary

--TestBoundary
Content-Disposition: form-data; name="course"

HTML
--TestBoundary
Content-Disposition: form-data; name="attachment"; filename="lesson.pdf"
Content-Type: application/pdf

[byte PDF]
--TestBoundary--
~~~

Hãy xác định: (1) tên trường văn bản; (2) tên trường tệp; (3) tên tệp do client báo; (4) vai trò của boundary; (5) tại sao nội dung part file không phải chỉ là chuỗi “lesson.pdf”.

### Bài 3 — Một input nhiều tệp

Viết biểu mẫu cho phép chọn **nhiều ảnh PNG/JPEG** từ một `input type="file"` có `name="photos"` và nút gửi. Người dùng được hướng dẫn **tối đa ba ảnh, mỗi ảnh 5 MiB**.

Giải thích tại sao `multiple` không tự giới hạn số ảnh, và liệu server có thể nhận nhiều part cùng tên `photos` hay không.

### Bài 4 — `photos` so với `photos[]`

Giả sử backend A tìm các part cùng tên `photos`; backend B lại mong `photos[]` theo quy ước framework. Hãy nêu HTML name cần dùng với mỗi backend và giải thích tại sao ký tự `[]` không tự làm request biến thành JSON array.

### Bài 5 — Sửa lỗi `fetch()` với `FormData`

Cho:

~~~javascript
const form = document.querySelector("#upload-form");

fetch("/upload", {
  method: "POST",
  headers: { "Content-Type": "multipart/form-data" },
  body: new FormData(form)
});
~~~

Hãy chỉ ra lỗi chính và viết lại để trình duyệt tự tạo boundary. Nêu thêm vì sao cần xử lý `response.ok` và trạng thái mất kết nối.

### Bài 6 — Sửa biểu mẫu sai tên trường

~~~html
<form action="/nop-bai" method="get">
  <label for="file1">Tệp bài tập</label>
  <input id="file1" type="file" accept=".pdf">
  <button type="submit">Gửi</button>
</form>
~~~

Máy chủ mong đợi field `assignment_file` và chỉ cho phép PDF. Hãy nêu tối thiểu bốn điểm cần sửa/bổ sung và viết lại biểu mẫu sao cho **không cần JavaScript vẫn gửi được**.

### Bài 7 — Phân biệt metadata file và kiểm tra máy chủ

Một tệp có `file.name = "report.pdf"`, `file.type = "application/pdf"` và `file.size = 4_000_000` byte. Hệ thống cho upload PDF không quá **5 MiB**.

Trả lời:

1. Kích thước tệp có nằm dưới giới hạn không?
2. `file.type` và `.pdf` có chứng minh nội dung thật là PDF an toàn không?
3. Máy chủ nên kiểm tra tối thiểu những gì?
4. Có nên dùng thẳng `filename` để tạo đường dẫn lưu tệp không?

### Bài 8 — Luồng lỗi và phản hồi dễ tiếp cận

Hãy viết thông báo cho các tình huống: chưa chọn file, file quá lớn, server báo định dạng sai, đang gửi, đã ghi nhận, đã tiếp nhận để kiểm tra sau và không nhận được response do mạng ngắt.

Nêu cách kết hợp `label`, `aria-describedby`, `role="status"` và thông báo lỗi để cả người dùng bàn phím/trình đọc màn hình đều hiểu.

### Bài 9 — Trang hoàn chỉnh và thử không JavaScript

Tạo tài liệu HTML tiếng Việt với:

- `<!doctype html>`, `html lang="vi"`, `meta charset`, `title`.
- `main` và `h1` “Nộp bài thực hành HTML”.
- Form POST multipart đến `/nop-thuc-hanh`.
- Trường tiêu đề `name="title"` bắt buộc.
- File input `name="solution_file"`, gợi ý tệp PDF, bắt buộc, có nhãn/mô tả giới hạn **5 MiB**.
- Nút “Nộp bài”.
- Một đoạn giải thích rằng nộp thành công chỉ được xác nhận sau khi máy chủ phản hồi.

Giải thích điều gì còn hoạt động khi CSS và JS đều không tải, và server cần làm gì để hiển thị lỗi/kết quả.

### Đáp án tự đối chiếu

**Bài 1:**

~~~html
<form action="/upload-document" method="post"
      enctype="multipart/form-data">
  <label for="document-title">Tiêu đề tài liệu</label>
  <input id="document-title" name="document_title" required>

  <label for="document">Tệp tài liệu (PDF)</label>
  <input id="document"
         name="document_file"
         type="file"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Gửi tài liệu</button>
</form>
~~~

`id="document"` để nối nhãn/DOM; `name="document_file"` là tên field gửi trong part; tên file như `bao-cao.pdf` được browser đặt trong metadata `filename` của part file.

**Bài 2:** Trường văn bản là `course`; trường tệp là `attachment`; filename là `lesson.pdf`; `TestBoundary` phân tách các part. Nội dung part chứa **các byte của tệp PDF**, không chỉ tên file. Chuỗi `[byte PDF]` là placeholder trong tài liệu minh họa, không phải byte thật.

**Bài 3:**

~~~html
<form action="/gui-anh" method="post"
      enctype="multipart/form-data">
  <label for="photos-answer">Ảnh minh họa</label>
  <input id="photos-answer"
         name="photos"
         type="file"
         accept="image/png,image/jpeg"
         multiple
         aria-describedby="photos-rule">
  <p id="photos-rule">Tối đa 3 ảnh, mỗi ảnh không quá 5 MiB.</p>
  <button type="submit">Gửi ảnh</button>
</form>
~~~

`multiple` cho phép chọn nhiều file nhưng không giới hạn số lượng. Server có thể nhận nhiều part cùng field `photos` và phải kiểm tra tối đa ba ảnh, định dạng và dung lượng.

**Bài 4:** Backend A: `name="photos"`. Backend B: `name="photos[]"`. Hai tên đều hợp lệ trong HTML, là chuỗi chính xác của tham số `name` trong từng part. `[]` chỉ có ý nghĩa mảng nếu **backend tự quy ước và phân tích**; multipart không tự thành JSON.

**Bài 5:**

~~~javascript
const form = document.querySelector("#upload-form");

if (form) {
  fetch("/upload", {
    method: "POST",
    headers: { Accept: "application/json" },
    body: new FormData(form)
  }).then((response) => {
    if (!response.ok) {
      throw new Error("Máy chủ không chấp nhận yêu cầu.");
    }
    return response.json();
  }).then((result) => {
    console.log("Phản hồi cần xác minh theo hợp đồng:", result);
  }).catch(() => {
    console.log("Chưa nhận được xác nhận đáng tin cậy.");
  });
}
~~~

Không tự gán `Content-Type` với `FormData` vì browser cần thêm `boundary` khớp body. `response.ok` kiểm tra nhóm HTTP thành công; ứng dụng còn phải kiểm tra payload để biết tệp thật sự được ghi nhận, và xử lý network failure theo trạng thái chưa xác định.

**Bài 6:**

~~~html
<form action="/nop-bai" method="post"
      enctype="multipart/form-data">
  <label for="file1">Tệp bài tập (PDF)</label>
  <input id="file1"
         name="assignment_file"
         type="file"
         accept=".pdf,application/pdf"
         required>
  <p>Chỉ chọn tệp PDF theo giới hạn được thông báo.</p>
  <button type="submit">Nộp bài tập</button>
</form>
~~~

Các điểm sửa: `method="post"` thay GET; có `enctype="multipart/form-data"`; thêm `name="assignment_file"` đúng server; `required` khi cần; mô tả loại tệp/giới hạn; nút rõ nghĩa. `accept` chỉ là gợi ý; server vẫn phải kiểm tra PDF thật và quyền nộp.

**Bài 7:** **4.000.000 byte** nhỏ hơn **5.242.880 byte (5 MiB)**. Tuy nhiên, tên `report.pdf` và MIME `application/pdf` **không chứng minh** nội dung hợp lệ/an toàn. Server tối thiểu kiểm tra số lượng, kích thước, loại định dạng thực/cấu trúc, quyền upload và quy tắc lưu/đọc, cùng bảo vệ theo rủi ro của hệ thống. Không nên dùng thẳng `filename` làm đường dẫn lưu; tạo định danh/tên lưu nội bộ phù hợp.

**Bài 8:** Các thông báo ví dụ: “Hãy chọn tệp PDF”; “Tệp vượt 5 MiB, chọn tệp nhỏ hơn”; “Tệp không phải PDF hợp lệ”; “Đang gửi tệp…”; “Tệp đã được ghi nhận”; “Tệp đã được tiếp nhận và đang được kiểm tra”; “Chưa nhận được xác nhận. Kiểm tra lịch sử nộp bài trước khi gửi lại”. `label` đặt tên input; `aria-describedby` nối hướng dẫn và lỗi; `role="status"` hỗ trợ thông báo thay đổi; thông điệp phải **có chữ thật**, không chỉ màu sắc. Nếu lỗi được xác định, có thể thêm `aria-invalid="true"` cùng mô tả cụ thể.

**Bài 9:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Nộp bài thực hành HTML</title>
  </head>
  <body>
    <main>
      <h1>Nộp bài thực hành HTML</h1>
      <p>Chọn PDF bài làm tối đa 5 MiB rồi gửi để hệ thống xử lý.</p>

      <form action="/nop-thuc-hanh" method="post"
            enctype="multipart/form-data">
        <label for="solution-title">Tiêu đề bài làm</label>
        <input id="solution-title" name="title"
               type="text" required>

        <label for="solution-file">Tệp bài làm (PDF)</label>
        <input id="solution-file" name="solution_file"
               type="file"
               accept=".pdf,application/pdf"
               required
               aria-describedby="solution-hint">
        <p id="solution-hint">Chỉ một PDF tối đa 5 MiB.</p>

        <button type="submit">Nộp bài</button>
      </form>

      <p>
        Bài chỉ được xem là đã nộp khi máy chủ xác nhận tiếp nhận.
      </p>
    </main>
  </body>
</html>
~~~

Không có CSS/JS, người dùng vẫn thấy nhãn, chọn tệp và gửi bằng form gốc. Server phải phân tích multipart theo `name="title"` và `name="solution_file"`, kiểm tra dữ liệu và trả trang HTML lỗi/xác nhận hoặc redirect phù hợp.

## Ghi nhớ

- Muốn tải tệp lên bằng form HTML gốc, dùng **`method="post"` và `enctype="multipart/form-data"`**. Biểu mẫu thường chỉ có dữ liệu chữ có thể dùng kiểu mã hóa mặc định `application/x-www-form-urlencoded`.
- **`name` của file input là tên trường** mà máy chủ tìm kiếm; `id` phục vụ DOM/nhãn, còn `filename` là tên tệp do client báo trong metadata part. Ba giá trị này không thay thế nhau.
- Multipart gồm nhiều **part**, được phân cách bằng **boundary**. Khi gửi `FormData` với `fetch()`, **để trình duyệt tự tạo `Content-Type` và boundary**, không tự đặt header `multipart/form-data` thủ công.
- `multiple` cho phép nhiều file cùng tên field; hậu tố `[]` chỉ là **quy ước backend**. `accept`, `required` và kiểm tra JS giúp trải nghiệm tốt hơn nhưng không thay xác thực máy chủ.
- Đừng tin `filename`, extension hoặc MIME từ client để quyết định an toàn. Máy chủ phải kiểm tra **định dạng, kích thước, số lượng, quyền và cách lưu**.
- Phân biệt **đã chọn file**, **đang gửi**, **đã tiếp nhận**, **đang kiểm tra** và **đã xử lý xong**. Lỗi mạng có thể để lại kết quả chưa rõ; tránh báo thành công sớm hoặc gửi lại vô hạn.
- Để form có `action`, `method`, `enctype`, `name`, `label` và nút submit đầy đủ trong HTML gốc; khi CSS/JS không tải, người dùng vẫn có thể nộp tệp nếu mạng và server hoạt động.
