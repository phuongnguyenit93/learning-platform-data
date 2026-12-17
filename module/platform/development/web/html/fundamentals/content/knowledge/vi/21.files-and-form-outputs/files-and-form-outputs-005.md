# Thông tin kích thước, loại tệp và hướng dẫn trước khi tải

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **tải tệp lên** (*upload*) và **tải tệp xuống** (*download*), đồng thời trình bày đúng thông tin người dùng cần biết **trước** khi thao tác.
- Viết hướng dẫn dễ tìm và dễ hiểu về **định dạng chấp nhận, số lượng, giới hạn dung lượng, mục đích và cách chọn tệp**.
- Tạo biểu mẫu tải lên có `<input type="file">`, `<label>`, `<form method="post" enctype="multipart/form-data">`, `accept`, `multiple` và `required` khi phù hợp.
- Hiểu rằng `accept` **chỉ là gợi ý cho bộ chọn tệp**, không phải biện pháp xác thực, và HTML **không có** thuộc tính chuẩn `max-size` để tự chặn tệp lớn.
- Dùng File API (`input.files`, `File.name`, `File.size`, `File.type`) để xem thông tin trước khi gửi khi JavaScript có sẵn, nhưng không coi dữ liệu phía khách là đáng tin cậy.
- Phân biệt **đuôi tệp, MIME type, nội dung tệp thực** và cách biểu diễn kích thước **B, kB, MB, KiB, MiB**.
- Cung cấp thông báo lỗi có thể tiếp cận, giữ lại nội dung văn bản khi tải lên thất bại và xử lý đúng khi phải chọn lại tệp.
- Thiết kế liên kết tải xuống có **tên tài liệu, định dạng, kích thước, ngôn ngữ hoặc yêu cầu phần mềm** khi hữu ích, không để người dùng tải một tài nguyên lớn mà không được báo trước.
- Kiểm thử chức năng khi mạng chậm, CSS/JavaScript không tải, tệp vượt giới hạn, tệp giả định dạng và máy chủ trả lỗi.

Bài nằm trong chương **Tệp và kết quả biểu mẫu** của module **WEB_HTML**. Mục tiêu chung của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi kết nối chậm hoặc gặp lỗi. Ở đây, **hướng dẫn bằng văn bản HTML phải có trước thao tác**, còn kiểm tra JavaScript chỉ là lớp hỗ trợ.

## 1. “Trước khi tải” nghĩa là gì trong giao diện web?

Trong giao diện tiếng Việt, từ “tải” dễ gây nhầm:

| Thao tác | Hướng di chuyển tệp | Điều người dùng nên biết trước |
| --- | --- | --- |
| **Tải lên** (*upload*) | Thiết bị người dùng → máy chủ | Định dạng chấp nhận, giới hạn mỗi tệp/tổng tệp, số lượng, dữ liệu sẽ được gửi cho ai, cách xử lý khi lỗi. |
| **Tải xuống** (*download*) | Máy chủ → thiết bị người dùng | Tên tài liệu, định dạng, kích thước ước tính/đã xác minh, nội dung, ngôn ngữ, yêu cầu phần mềm khi cần. |

Bài này tập trung vào **trường nhập tệp của biểu mẫu** và kết quả gửi, đồng thời có mục riêng về liên kết tải xuống. Hai trường hợp có chung nguyên tắc:

> **Thông tin cần thiết phải được thể hiện trước khi người dùng kích hoạt thao tác**, bằng văn bản thông thường và nhãn dễ hiểu; không chỉ thông báo sau khi thao tác thất bại.

Ví dụ chưa tốt:

~~~html
<label for="upload-unknown">Chọn tệp</label>
<input id="upload-unknown" name="attachment" type="file">
<button type="submit">Gửi</button>
~~~

Người dùng không biết có được gửi PDF hay ảnh, một hay nhiều tệp, giới hạn dung lượng bao nhiêu, và điều gì xảy ra sau khi gửi. Hơn nữa, đoạn trên chưa có `<form>` nên không phải một ví dụ gửi đầy đủ.

Ví dụ tốt hơn:

~~~html
<p>
  Nộp bản bài làm. Chấp nhận PDF, PNG hoặc JPG.
  Chọn tối đa 3 tệp; mỗi tệp không quá 5 MiB
  và tổng dung lượng không quá 10 MiB.
</p>

<form action="/bai-tap/nop" method="post" enctype="multipart/form-data">
  <label for="exercise-files">Chọn tệp bài làm (bắt buộc)</label>
  <input
    id="exercise-files"
    name="attachments"
    type="file"
    accept=".pdf,application/pdf,.png,image/png,.jpg,.jpeg,image/jpeg"
    multiple
    required>

  <button type="submit">Nộp bài làm</button>
</form>
~~~

Đây là **quy tắc nghiệp vụ minh họa** của bài: tối đa 3 tệp, mỗi tệp tối đa 5 MiB, tổng tối đa 10 MiB. Ứng dụng thực tế phải dùng số liệu của chính hệ thống và kiểm tra các giới hạn ấy trên máy chủ; HTML không tự thực thi các giới hạn số lượng/dung lượng.

## 2. Hướng dẫn tải lên cần nói rõ những gì?

Một mô tả chất lượng thường trả lời các câu hỏi:

1. **Tải lên để làm gì?** Ảnh đại diện, bài làm, chứng từ hay tài liệu tham khảo?
2. **Chấp nhận định dạng nào?** Ghi tên dễ hiểu và, khi cần, đuôi tệp: PDF (`.pdf`), PNG (`.png`), JPEG (`.jpg`/`.jpeg`).
3. **Giới hạn mỗi tệp là bao nhiêu?** Ví dụ “tối đa 5 MiB/tệp”.
4. **Tối đa bao nhiêu tệp?** Ví dụ “tối đa 3 tệp”.
5. **Giới hạn tổng là bao nhiêu?** Nếu có, nói rõ “tối đa 10 MiB cho cả lần nộp”.
6. **Trường này bắt buộc hay tùy chọn?** Đừng chỉ thể hiện bằng một biểu tượng hoặc màu đỏ.
7. **Người dùng cần chuẩn bị gì?** Ví dụ “đảm bảo trang PDF có thể đọc được, không đặt mật khẩu cho PDF” nếu đó thực sự là quy định.
8. **Sau khi gửi sẽ xảy ra gì?** Ví dụ “hệ thống kiểm tra rồi hiển thị mã biên nhận”.
9. **Tệp sẽ được xử lý/chia sẻ ra sao?** Với dữ liệu nhạy cảm, nên có lời giải thích quyền riêng tư và liên kết chính sách phù hợp.
10. **Có phương án khác khi không tải lên được?** Liên hệ bộ phận hỗ trợ, hoặc một kênh thay thế hợp lệ nếu sản phẩm có cung cấp.

### Ví dụ hướng dẫn ngay trước trường nhập

~~~html
<section aria-labelledby="upload-title">
  <h2 id="upload-title">Nộp bài tập HTML</h2>
  <p id="upload-instructions">
    Chấp nhận tệp PDF, PNG, JPG hoặc JPEG.
    Tối đa 3 tệp; mỗi tệp không quá 5 MiB,
    tổng dung lượng không quá 10 MiB.
    Không gửi mật khẩu hoặc thông tin cá nhân không cần thiết.
  </p>

  <form action="/bai-tap/nop" method="post" enctype="multipart/form-data">
    <label for="assignment-files">
      Tệp bài làm (bắt buộc)
    </label>

    <input
      id="assignment-files"
      name="attachments"
      type="file"
      accept=".pdf,application/pdf,.png,image/png,.jpg,.jpeg,image/jpeg"
      multiple
      required
      aria-describedby="upload-instructions">

    <button type="submit">Nộp bài</button>
  </form>
</section>
~~~

`aria-describedby` liên kết lời hướng dẫn với điều khiển để công nghệ hỗ trợ có thể công bố khi focus. Không vì đã có thuộc tính này mà giấu phần hướng dẫn bằng CSS: **người nhìn màn hình cũng cần đọc được**.

### Nên nói “5 MB” hay “5 MiB”?

Nếu hệ thống quy định tối đa `5 * 1024 * 1024` byte, nên ghi rõ **5 MiB** hoặc giải thích theo quy ước dùng trong ứng dụng. Đừng hiển thị “5 MB” nếu backend lại dùng giới hạn MiB mà không nói rõ cách hiểu, vì hai đơn vị khác nhau.

| Đơn vị | Giá trị tính theo byte | Ghi chú |
| --- | ---: | --- |
| 1 B | 1 byte | Đơn vị đo kích thước tệp. |
| 1 kB | 1.000 byte | Tiền tố thập phân. |
| 1 MB | 1.000.000 byte | Tiền tố thập phân. |
| 1 KiB | 1.024 byte | Tiền tố nhị phân. |
| 1 MiB | 1.048.576 byte | Tiền tố nhị phân. |
| **5 MiB** | **5.242.880 byte** | Giới hạn mỗi tệp trong ví dụ bài học. |
| **10 MiB** | **10.485.760 byte** | Giới hạn tổng trong ví dụ bài học. |

Ví dụ một tệp `5.200.000` byte có kích thước khoảng **4,96 MiB**, nhỏ hơn giới hạn 5 MiB. Một tệp `5.300.000` byte có kích thước khoảng **5,05 MiB**, vượt giới hạn.

Máy chủ nên kiểm tra bằng **byte nguyên** theo giới hạn đã công bố để tránh sai lệch do làm tròn trong giao diện.

## 3. `<input type="file">` và các thuộc tính quan trọng

Cấu trúc ngắn nhất có thể gửi tệp:

~~~html
<form action="/upload" method="post" enctype="multipart/form-data">
  <label for="document">Tài liệu PDF (bắt buộc)</label>
  <p id="document-hint">Chọn một tệp PDF, tối đa 5 MiB.</p>

  <input
    id="document"
    name="document"
    type="file"
    accept=".pdf,application/pdf"
    aria-describedby="document-hint"
    required>

  <button type="submit">Gửi tài liệu</button>
</form>
~~~

### Phân tích các thuộc tính

| Thuộc tính/phần tử | Vai trò | Điều không nên hiểu nhầm |
| --- | --- | --- |
| `type="file"` | Tạo điều khiển để người dùng chọn tệp từ thiết bị. | Không tự động gửi tệp ngay khi chọn nếu chưa có hành vi gửi khác. |
| `name="document"` | Tên trường trong dữ liệu gửi. | `id` không thay `name`. |
| `<label for="document">` | Tên dễ hiểu của điều khiển. | `placeholder` không thay nhãn; file input không dùng placeholder như ô văn bản. |
| `accept=".pdf,application/pdf"` | Gợi ý bộ chọn ưu tiên tệp PDF. | **Không xác thực** loại tệp một cách an toàn. |
| `multiple` | Cho phép chọn nhiều tệp nếu được hỗ trợ. | **Không giới hạn số lượng** tối đa. |
| `required` | Yêu cầu có lựa chọn tệp khi áp dụng kiểm tra HTML gốc. | Không kiểm tra giới hạn byte hoặc nội dung tệp. |
| `method="post"` | Gửi yêu cầu POST. | Chỉ có POST chưa đủ để tải byte của tệp đúng dạng. |
| `enctype="multipart/form-data"` | Định dạng yêu cầu phù hợp để gửi nội dung tệp. | Backend cần parser hỗ trợ multipart; không tự lưu tệp. |
| `aria-describedby` | Liên kết mô tả và hướng dẫn với trường. | Không thay `<label>`. |
| `<button type="submit">` | Gửi biểu mẫu qua hành vi gốc. | `type="button"` không tự gửi form. |

### Một tệp hay nhiều tệp?

Một tệp:

~~~html
<input
  id="resume"
  name="resume"
  type="file"
  accept=".pdf,application/pdf">
~~~

Nhiều tệp:

~~~html
<input
  id="attachments"
  name="attachments"
  type="file"
  accept=".pdf,application/pdf,.png,image/png"
  multiple>
~~~

Với `multiple`, máy chủ có thể nhận **nhiều phần tệp mang cùng tên trường** `attachments`. Parser của backend phải xử lý danh sách thay vì chỉ lấy tệp đầu tiên.

**Không có thuộc tính HTML chuẩn như `maxfiles="3"` hoặc `max-size="5242880"` để bảo đảm các giới hạn đó.** Có thể trình bày thông tin trước khi tải, tăng cường kiểm tra bằng JS và **bắt buộc kiểm tra lại ở server**.

### `accept` hỗ trợ tên đuôi, MIME và nhóm loại

Một số cách ghi:

~~~html
<!-- Chỉ PDF: kết hợp đuôi tệp và MIME -->
<input type="file" accept=".pdf,application/pdf">

<!-- Ảnh JPEG và PNG -->
<input type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png">

<!-- Mọi ảnh: phạm vi rộng, nếu ứng dụng thật sự chấp nhận -->
<input type="file" accept="image/*">

<!-- Mọi âm thanh, nếu được ứng dụng hỗ trợ -->
<input type="file" accept="audio/*">

<!-- Mọi video, nếu được ứng dụng hỗ trợ -->
<input type="file" accept="video/*">
~~~

Danh sách `accept` phân tách bằng **dấu phẩy**, khác với `headers` trong bảng HTML. Trình duyệt có thể hiển thị giao diện lọc tệp khác nhau, và người dùng vẫn có thể chọn một tệp không đúng dạng qua bộ chọn hoặc gửi request thủ công. Do đó **nội dung được gửi phải được xác thực thực tế ở máy chủ**.

## 4. Đuôi tệp, MIME và nội dung thật không phải một thứ

Giả sử người dùng có tệp tên `bai-lam.pdf`. Ba lớp thông tin:

1. **Đuôi tên** `.pdf` cho biết cách đặt tên, có thể bị đổi dễ dàng.
2. **MIME type** như `application/pdf` mô tả loại tài nguyên. Phía client có thể suy ra từ hệ thống/đuôi hoặc trả chuỗi rỗng; không phải chứng cứ không thể giả mạo.
3. **Nội dung thực tế của tệp** có cấu trúc định dạng riêng mà máy chủ phải kiểm tra.

| Loại tệp ứng dụng chấp nhận | Đuôi thông dụng | MIME thông dụng | Có thể kiểm tra thêm ở server |
| --- | --- | --- | --- |
| PDF | `.pdf` | `application/pdf` | Cấu trúc PDF hợp lệ, số trang, nội dung/metadata theo chính sách. |
| PNG | `.png` | `image/png` | Chữ ký, cấu trúc PNG, kích thước ảnh và khả năng giải mã. |
| JPEG | `.jpg`, `.jpeg` | `image/jpeg` | Chữ ký/cấu trúc ảnh và khả năng giải mã. |

Ví dụ ai đó đổi tên `virus.exe` thành `bai-lam.pdf` không làm nội dung thật trở thành PDF. Ngược lại, một tệp PDF thật có thể bị trình duyệt báo `File.type=""` nếu hệ thống không xác định được loại; đó chưa đủ để kết luận tệp nguy hiểm.

Máy chủ phải có **danh sách cho phép (allowlist)**, kiểm tra kích thước, loại nội dung thật (ví dụ chữ ký/giải mã phù hợp), làm sạch/kiểm tra bảo mật theo rủi ro, tên lưu trữ an toàn và vị trí lưu phù hợp. Không dùng `accept` hoặc `File.type` làm rào chắn bảo mật duy nhất.

### Ví dụ phân biệt

~~~text
Tên tệp: bao-cao.pdf
Đuôi tệp: .pdf
File.type trên một thiết bị: application/pdf
Nội dung thật: phải kiểm tra trên máy chủ

Tên tệp: anh-dai-dien.jpg
Đuôi tệp: .jpg
File.type có thể là image/jpeg hoặc rỗng tùy môi trường
Nội dung thật: không suy ra chắc chắn chỉ từ tên
~~~

Khi công bố cho người dùng, ưu tiên **cách gọi dễ hiểu “PDF, PNG, JPG”**. Khi thiết kế phần xử lý, sử dụng thêm MIME và kiểm tra cấu trúc thực.

## 5. `FileList` và các trường thông tin có thể xem trước khi tải lên

Khi người dùng chọn tệp, `HTMLInputElement.files` cung cấp một `FileList` chứa những đối tượng `File` đã được chọn, **khi JavaScript được phép chạy**:

~~~html
<label for="check-file">Chọn tệp để xem thông tin</label>
<input id="check-file" name="attachment" type="file">

<script>
  const input = document.getElementById("check-file");

  input.addEventListener("change", () => {
    const files = input.files;
    if (!files || files.length === 0) {
      console.log("Chưa chọn tệp.");
      return;
    }

    const file = files[0];

    console.log("Tên:", file.name);
    console.log("Dung lượng theo byte:", file.size);
    console.log("MIME do môi trường cung cấp:", file.type);
    console.log("Thời điểm sửa đổi:", file.lastModified);
  });
</script>
~~~

Các thuộc tính:

| Thuộc tính/API | Thông tin nhận được | Lưu ý |
| --- | --- | --- |
| `input.files` | Danh sách tệp đã chọn. | Không tương đương `input.value`; nên dùng khi cần đọc metadata. |
| `File.name` | Tên tệp, không phải đường dẫn máy thật. | Không dùng làm tên file lưu trực tiếp trên máy chủ. |
| `File.size` | Dung lượng tính bằng **byte**. | Phù hợp kiểm tra giới hạn phía client, nhưng dữ liệu vẫn có thể bị giả mạo khi gửi request. |
| `File.type` | MIME do trình duyệt/môi trường cung cấp, có thể là chuỗi rỗng. | Không dùng như bằng chứng bảo mật. |
| `File.lastModified` | Mốc sửa đổi file do môi trường báo, tính bằng mili giây từ Unix epoch. | Không phải bằng chứng tệp được tạo vào thời điểm đó. |

### Không đọc đường dẫn thật từ `input.value`

Vì lý do quyền riêng tư, trình duyệt không cho trang web tùy ý lấy đường dẫn hệ thống của tệp người dùng. Giá trị `input.value` trên một số trình duyệt có thể chứa chuỗi giả như:

~~~text
C:\fakepath\bai-lam.pdf
~~~

Đây **không phải đường dẫn thực** để ứng dụng tự mở tệp trên ổ đĩa. Đừng viết mã dựa trên `C:\fakepath`, đừng yêu cầu người dùng sao chép đường dẫn cục bộ và đừng cố đặt `input.value` thành đường dẫn bất kỳ để tự chọn tệp thay họ.

**Người dùng chủ động chọn tệp** qua giao diện được trình duyệt hỗ trợ. Script có thể đọc metadata và nội dung tệp đã được chọn trong phạm vi API cho phép, không thể liệt kê tùy ý toàn bộ hệ thống tệp.

### Thời điểm nào cần hiển thị thông tin?

Để người dùng hiểu rõ trước khi gửi:

- **Trước khi chọn:** hiển thị quy tắc định dạng, số lượng và giới hạn kích thước.
- **Sau khi chọn, trước khi nhấn Gửi:** nếu có JS, hiển thị tên, dung lượng, loại tệp được nhận diện và các lỗi dự kiến.
- **Sau khi gửi:** máy chủ xác nhận có chấp nhận và đã lưu/ghi nhận tệp hay chưa.

Một phép kiểm tra phía client không thay được phản hồi phía server.

## 6. Thông báo dễ tiếp cận: từ hướng dẫn tới phản hồi lỗi

Hướng dẫn của W3C WAI về biểu mẫu khuyến nghị đưa **hướng dẫn tổng thể trước form** khi phù hợp và gắn **hướng dẫn từng trường** với điều khiển, vì người dùng trình đọc màn hình có thể duyệt trong chế độ biểu mẫu và bỏ sót văn bản không liên kết.

### 6.1. Nhãn nói mục đích; mô tả nói giới hạn

~~~html
<h2>Nộp tệp bài làm</h2>

<p>
  Hãy chuẩn bị tệp PDF, PNG hoặc JPG.
  Chọn tối đa 3 tệp; mỗi tệp không quá 5 MiB,
  tổng các tệp không quá 10 MiB.
</p>

<form action="/bai-tap/nop" method="post" enctype="multipart/form-data">
  <label for="files-a11y">Tệp bài làm (bắt buộc)</label>
  <p id="files-help">
    Định dạng: PDF, PNG, JPG/JPEG.
    Tối đa 3 tệp; mỗi tệp ≤ 5 MiB, tổng ≤ 10 MiB.
  </p>

  <input
    id="files-a11y"
    name="attachments"
    type="file"
    accept=".pdf,application/pdf,.png,image/png,.jpg,.jpeg,image/jpeg"
    multiple
    required
    aria-describedby="files-help">

  <button type="submit">Gửi bài làm</button>
</form>
~~~

Đừng chỉ ghi “Chọn tệp hợp lệ” hoặc “Dung lượng vừa phải”. Cần đưa ra con số và định dạng **trước khi người dùng phải chọn**.

### 6.2. Khi server từ chối tệp

Nếu một tệp vượt dung lượng, trang phản hồi cần nêu:

- **Tệp nào** có lỗi, ví dụ “`ban-ve.png`: 6,2 MiB”.
- **Quy tắc nào** bị vi phạm, ví dụ “mỗi tệp tối đa 5 MiB”.
- **Cách sửa**, ví dụ giảm dung lượng/chọn tệp khác.
- **Trường cần thao tác**, có nhãn và liên kết mô tả.
- **Dữ liệu văn bản đã nhập** được giữ lại khi an toàn.

Ví dụ phản hồi server đã xử lý:

~~~html
<main>
  <h1>Chưa thể nộp bài</h1>

  <section aria-labelledby="error-heading">
    <h2 id="error-heading">Cần chọn lại tệp</h2>
    <p>
      <a href="#files-retry">
        Tệp ban-ve.png vượt giới hạn 5 MiB.
      </a>
    </p>
  </section>

  <form action="/bai-tap/nop" method="post" enctype="multipart/form-data">
    <label for="student-name-retry">Họ tên</label>
    <input
      id="student-name-retry"
      name="student_name"
      value="Lê An"
      required>

    <label for="files-retry">Chọn lại tệp bài làm</label>
    <p id="files-error-retry">
      Chỉ PDF, PNG, JPG/JPEG; tối đa 3 tệp,
      mỗi tệp ≤ 5 MiB, tổng ≤ 10 MiB.
      Tệp ban-ve.png trước đó quá lớn.
    </p>
    <input
      id="files-retry"
      name="attachments"
      type="file"
      accept=".pdf,application/pdf,.png,image/png,.jpg,.jpeg,image/jpeg"
      multiple
      required
      aria-invalid="true"
      aria-describedby="files-error-retry">

    <button type="submit">Nộp lại</button>
  </form>
</main>
~~~

Điểm quan trọng: **không thể dựa vào việc máy chủ tự điền lại một tệp vào file input**. Vì lý do bảo mật, HTML không cho tác giả tự đặt một đường dẫn tệp cục bộ bất kỳ để chọn lại tệp của người dùng. Nếu quy trình hỗ trợ nộp nhiều tệp qua nhiều bước, server có thể giữ các tệp **đã tải lên thành công** ở trạng thái tạm và cho người dùng xem/chọn chúng, tránh yêu cầu nộp lại không cần thiết; nhưng cần quản lý vòng đời và quyền truy cập.

Dữ liệu văn bản khác như họ tên và ghi chú có thể được giữ bằng giá trị đã được escape đúng ngữ cảnh, giảm gánh nặng nhập lại.

### 6.3. Không chỉ dùng màu đỏ hoặc icon cảnh báo

Ví dụ chưa đủ:

~~~html
<p style="color: red">!</p>
~~~

Cần văn bản cụ thể như “Tệp PDF dài 8 MiB, vượt mức 5 MiB; vui lòng chọn tệp nhỏ hơn” và kết nối tới trường khi phù hợp. Màu có thể hỗ trợ nhận biết, nhưng **không là kênh thông tin duy nhất**.

## 7. Ví dụ hoàn chỉnh: form nộp bài không cần JavaScript

Đây là **một tài liệu HTML ví dụ** có thể hiển thị ngay, với chức năng gửi dựa trên HTML gốc. Giả định nghiệp vụ minh họa: chỉ chấp nhận PDF/PNG/JPEG, tối đa 3 tệp, mỗi tệp tối đa 5 MiB, tổng tối đa 10 MiB.

Các route `/bai-tap/nop`, `/huong-dan/dinh-dang` và `/ho-tro` là **đường dẫn minh họa**; ứng dụng thật phải triển khai backend hoặc thay bằng URL hợp lệ.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Nộp bài tập HTML</title>
    <link rel="stylesheet" href="/assets/upload.css">
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/bai-tap">Bài tập</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Nộp bài tập HTML</h1>

      <p>
        Trước khi nộp, hãy kiểm tra tệp mở được
        và không chứa mật khẩu hoặc dữ liệu cá nhân
        không cần thiết.
      </p>

      <section aria-labelledby="requirements-title">
        <h2 id="requirements-title">Quy định về tệp</h2>
        <ul>
          <li>Chấp nhận PDF, PNG, JPG/JPEG.</li>
          <li>Tối đa 3 tệp trong một lần nộp.</li>
          <li>Mỗi tệp không quá 5 MiB.</li>
          <li>Tổng các tệp không quá 10 MiB.</li>
        </ul>
      </section>

      <form
        action="/bai-tap/nop"
        method="post"
        enctype="multipart/form-data">

        <div>
          <label for="student-name">Họ và tên (bắt buộc)</label>
          <input
            id="student-name"
            name="student_name"
            type="text"
            autocomplete="name"
            required>
        </div>

        <div>
          <label for="assignment-note">Ghi chú (không bắt buộc)</label>
          <textarea
            id="assignment-note"
            name="note"
            rows="3"
            maxlength="500"></textarea>
        </div>

        <div>
          <label for="assignment-files">
            Chọn tệp bài làm (bắt buộc)
          </label>
          <p id="assignment-file-hint">
            Chọn PDF, PNG hoặc JPG/JPEG; tối đa 3 tệp.
            Mỗi tệp tối đa 5 MiB, tổng tối đa 10 MiB.
          </p>
          <input
            id="assignment-files"
            name="attachments"
            type="file"
            accept=".pdf,application/pdf,.png,image/png,.jpg,.jpeg,image/jpeg"
            multiple
            required
            aria-describedby="assignment-file-hint">
        </div>

        <button type="submit">Nộp bài làm</button>
      </form>

      <p>
        <a href="/huong-dan/dinh-dang">
          Hướng dẫn chuẩn bị tệp đúng định dạng
        </a>
      </p>

      <p>
        Nếu không chọn được tệp,
        <a href="/ho-tro">xem cách liên hệ hỗ trợ</a>.
      </p>
    </main>

    <footer>
      <p>Ví dụ cho người học WEB_HTML.</p>
    </footer>
  </body>
</html>
~~~

### Tại sao ví dụ này vẫn có ích khi CSS/JavaScript lỗi?

- Mô tả định dạng và giới hạn dung lượng nằm trong **HTML thật**, không phải thông báo do JS tạo sau.
- `<form action=... method=post enctype=multipart/form-data>` có thể gửi bằng hành vi gốc.
- `<input type="file">` vẫn cho phép người dùng chọn tệp theo cơ chế trình duyệt.
- `<label>` và `aria-describedby` nối tên và hướng dẫn của trường.
- Nút gửi là `type="submit"`, không cần `onclick`.
- Các liên kết hướng dẫn/hỗ trợ vẫn hiển thị khi stylesheet hoặc script không tải.

**Hạn chế phải nhớ:** trình duyệt **không tự chặn** quá 3 tệp hay quá 5/10 MiB chỉ từ văn bản HTML. Backend của `/bai-tap/nop` phải kiểm tra đầy đủ, nếu vi phạm thì trả lỗi dễ hiểu. Nếu route chưa tồn tại, form sẽ gửi yêu cầu nhưng không thể nộp bài hoàn chỉnh.

### CSS chỉ giúp trình bày

Ví dụ stylesheet bổ sung:

~~~css
body {
  max-width: 70rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

main {
  max-width: 46rem;
}

form > div {
  margin-block: 1rem;
}

label {
  display: block;
  font-weight: 600;
}

input,
textarea,
button {
  max-width: 100%;
  font: inherit;
}

input:focus-visible,
textarea:focus-visible,
button:focus-visible,
a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Khi CSS không tải, tiêu đề, giới hạn tệp, điều khiển và nút gửi vẫn theo thứ tự đọc hợp lý. Không giấu các quy định kích thước hoặc loại tệp **chỉ trong CSS `::before`/`::after`**.

## 8. Xem tên, loại và kích thước tệp ngay sau khi chọn bằng JavaScript

HTML gốc chỉ yêu cầu trình duyệt cho chọn tệp và gửi. Nếu muốn **hiển thị danh sách tệp và cảnh báo trước khi gửi**, có thể dùng JavaScript như một lớp **tăng cường lũy tiến**.

Trong ví dụ mục 7, thêm ngay sau `<input id="assignment-files">` hai phần tử:

~~~html
<p id="selected-summary" role="status">
  Sau khi chọn, bạn có thể kiểm tra danh sách tệp trước khi nộp.
  Máy chủ sẽ kiểm tra lại loại và dung lượng tệp.
</p>
<ul id="selected-file-list"></ul>
~~~

Sau đó thêm script ở cuối `<body>`:

~~~html
<script>
  const fileInput = document.getElementById("assignment-files");
  const summary = document.getElementById("selected-summary");
  const list = document.getElementById("selected-file-list");

  const maxCount = 3;
  const maxEach = 5 * 1024 * 1024;   // 5 MiB
  const maxTotal = 10 * 1024 * 1024; // 10 MiB

  // Chỉ kiểm tra sơ bộ phần mở rộng; server phải kiểm tra nội dung thật.
  const allowedExtension = /\.(pdf|png|jpe?g)$/i;

  const formatMiB = (bytes) =>
    (bytes / (1024 * 1024)).toFixed(2) + " MiB";

  function reviewSelectedFiles() {
    const files = Array.from(fileInput.files || []);
    const errors = [];

    list.replaceChildren();
    fileInput.setCustomValidity("");
    fileInput.removeAttribute("aria-invalid");

    if (files.length === 0) {
      summary.textContent = "Chưa chọn tệp nào.";
      return;
    }

    if (files.length > maxCount) {
      errors.push("Chỉ được chọn tối đa 3 tệp.");
    }

    let totalSize = 0;

    for (const file of files) {
      totalSize += file.size;

      const item = document.createElement("li");
      const typeInfo = file.type || "Không xác định";

      item.textContent =
        file.name +
        " — " + formatMiB(file.size) +
        " — MIME được báo: " + typeInfo;
      list.append(item);

      if (file.size > maxEach) {
        errors.push(
          "Tệp " + file.name + " vượt 5 MiB."
        );
      }

      if (!allowedExtension.test(file.name)) {
        errors.push(
          "Tệp " + file.name + " không có đuôi PDF, PNG hoặc JPG/JPEG."
        );
      }
    }

    if (totalSize > maxTotal) {
      errors.push(
        "Tổng dung lượng " + formatMiB(totalSize) +
        " vượt giới hạn 10 MiB."
      );
    }

    if (errors.length > 0) {
      fileInput.setCustomValidity(errors[0]);
      fileInput.setAttribute("aria-invalid", "true");

      summary.textContent =
        "Cần chọn lại tệp. " + errors.join(" ");
    } else {
      summary.textContent =
        "Đã chọn " + files.length +
        " tệp, tổng " + formatMiB(totalSize) +
        ". Các giới hạn sơ bộ phù hợp; " +
        "máy chủ vẫn phải kiểm tra lại.";
    }
  }

  fileInput.setAttribute(
    "aria-describedby",
    "assignment-file-hint selected-summary"
  );

  fileInput.addEventListener("change", reviewSelectedFiles);
</script>
~~~

### Đọc mã theo từng bước

1. Khi người dùng chọn tệp, sự kiện `change` chạy.
2. `fileInput.files` cung cấp `FileList`; `Array.from()` giúp duyệt bằng vòng `for...of`.
3. `file.size` tính bằng **byte**; so với `5 * 1024 * 1024` và cộng thành tổng.
4. `file.name` dùng để báo tên; **không ghi thẳng bằng `innerHTML`**. `textContent` giúp tránh phân tích tên tệp thành markup.
5. `file.type` được hiển thị như **thông tin do môi trường báo**, không dùng làm chứng cứ bảo mật.
6. Kiểm tra đuôi bằng regex chỉ giúp **cảnh báo sơ bộ**; tệp giả đuôi vẫn có thể vượt qua.
7. `setCustomValidity()` đặt thông báo lỗi theo cơ chế HTML Constraint Validation; nếu chuỗi lỗi không rỗng, trình duyệt có thể chặn gửi form thường.
8. `aria-invalid="true"` chỉ được đặt khi có lỗi; khi chọn lại, mã xóa trạng thái lỗi cũ.
9. `role="status"` hỗ trợ công bố một bản tóm tắt khi thay đổi. Đừng viết cơ chế liên tục đọc từng byte khi tệp đang được chọn.
10. Script **không gọi `preventDefault()`**: khi vượt qua kiểm tra phía client, người dùng vẫn gửi bằng form HTML và backend sẽ kiểm tra lại.

**Đừng xem đoạn JS này là bộ chống mã độc.** Tên và MIME vẫn có thể giả; nội dung tệp phải được xử lý an toàn tại máy chủ. Nếu JS không tải, người dùng vẫn đọc được quy định và gửi form bằng HTML; server là nơi bảo đảm giới hạn thật.

### Vì sao không dùng `File.type` làm tiêu chí chặn duy nhất?

`File.type` có thể là chuỗi rỗng hoặc loại MIME dự đoán chưa chính xác. Một tệp JPEG thật có thể không được hệ thống điền `image/jpeg`; một tệp đổi đuôi có thể được trình duyệt đoán thành loại hợp lệ. Vì thế:

- Dùng `accept` để hỗ trợ thao tác chọn.
- Dùng `File.size` để **phản hồi dung lượng nhanh**.
- Có thể kiểm tra đuôi/MIME để gợi ý, nhưng không coi chúng là xác nhận cuối.
- Dùng **parser và kiểm tra nội dung thật** trên server, theo danh sách cho phép.

### Nếu chọn 3 tệp nhưng một tệp quá lớn?

Ví dụ:

| Tệp | Kích thước | Đúng giới hạn mỗi tệp? |
| --- | ---: | --- |
| `bai-lam.pdf` | 4,0 MiB | Có. |
| `so-do.png` | 5,5 MiB | **Không**, vượt 5 MiB. |
| `minh-hoa.jpg` | 0,4 MiB | Có. |
| **Tổng** | **9,9 MiB** | Tổng đúng 10 MiB, nhưng cả lần nộp vẫn không hợp lệ vì một tệp vượt mức. |

Ngược lại, nếu ba tệp có kích thước lần lượt **4,0 + 4,0 + 3,0 = 11,0 MiB**, mỗi tệp đều dưới 5 MiB nhưng **tổng vượt 10 MiB**. Phải kiểm tra **cả giới hạn riêng lẻ lẫn tổng**.

## 9. Máy chủ xác thực gì trước khi chấp nhận tệp?

Trình duyệt gửi biểu mẫu `multipart/form-data` với một hoặc nhiều phần tệp. Mỗi phần thường chứa thông tin tên trường, tên tệp, kiểu MIME được khai báo và nội dung byte.

Sơ đồ:

~~~text
Người dùng chọn tệp
           │
           ▼
<form method=post enctype=multipart/form-data>
           │
           ▼
Browser tạo yêu cầu POST gồm các phần dữ liệu
           │
           ▼
Máy chủ/gateway nhận yêu cầu
           │
           ├── Kiểm tra giới hạn kích thước toàn request
           ├── Đọc và xác thực tên trường, số tệp
           ├── Kiểm tra byte mỗi tệp và tổng các tệp
           ├── Kiểm tra định dạng bằng nội dung thật
           ├── Kiểm tra an toàn theo loại tệp và nhu cầu
           ├── Xác thực phiên/quyền gửi
           └── Lưu tệp bằng định danh an toàn
                        │
                        ▼
                Phản hồi kết quả
                  ├── Thành công
                  └── Lỗi, nêu cách sửa
~~~

### Một quy trình kiểm tra phía server

Đây là **mã giả**, không phải chương trình backend đang chạy:

~~~text
POST /bai-tap/nop

1. Xác thực người gửi có quyền nộp bài.
2. Kiểm tra CSRF khi ứng dụng dùng phiên/cookie cần bảo vệ.
3. Kiểm tra Content-Type và parse multipart an toàn.
4. Tìm danh sách phần "attachments".
5. Nếu không có tệp: báo "Hãy chọn ít nhất một tệp".
6. Nếu hơn 3 tệp: báo "Tối đa 3 tệp".
7. Với từng tệp:
      đo kích thước byte thực nhận;
      nếu > 5.242.880 byte: từ chối tệp đó;
      kiểm tra loại/cấu trúc thật theo allowlist PDF/PNG/JPEG;
      kiểm tra các rủi ro liên quan như nội dung nguy hiểm.
8. Tính tổng byte các tệp;
      nếu > 10.485.760 byte: từ chối cả lần nộp.
9. Lưu dữ liệu ở nơi hạn chế quyền truy cập;
      đặt tên lưu độc lập với tên file người dùng gửi.
10. Trả trang xác nhận hoặc lỗi bằng HTML dễ hiểu.
~~~

Một lớp gateway/proxy có thể chặn request quá lớn bằng **HTTP `413 Content Too Large`** trước khi ứng dụng xử lý multipart. Vì vậy cần đồng bộ hạn mức **proxy, web server, framework và logic nghiệp vụ**. Không chỉ đặt giới hạn trong mã ứng dụng rồi bỏ qua cấu hình tầng mạng.

### Vì sao tên tệp phải được xử lý an toàn?

Tên do người dùng đặt có thể chứa:

- Ký tự đặc biệt, dấu nháy hoặc chuỗi trông giống markup.
- Tên tệp trùng nhau.
- Ký tự khó hiển thị hoặc khác biệt chữ hoa/thường.
- Thành phần đường dẫn giả mạo trong HTTP request.

Không dùng trực tiếp tên do client cung cấp làm đường dẫn lưu có quyền thực thi hoặc cho phép ghi đè tệp cũ. Hệ thống nên sinh tên/ID riêng, lưu tên gốc như metadata đã xử lý, escape khi hiển thị và phục vụ tệp từ vùng lưu trữ phù hợp.

### Không tự động tin MIME từ multipart

Header MIME do client gửi hoặc `File.type` không tự xác thực được nội dung. Hệ thống có thể cần kiểm tra chữ ký định dạng, giải mã an toàn và áp giới hạn kích thước ảnh, số trang PDF, độ sâu giải nén hoặc nguồn dữ liệu lồng nhau tùy chức năng. Với tệp nguy cơ cao, cân nhắc quét an toàn và quy trình xét duyệt. Không có một phép kiểm tra đơn lẻ nào bảo đảm loại bỏ mọi rủi ro.

### Phản hồi thành công phải nói chính xác trạng thái

Ví dụ trang kết quả:

~~~html
<main>
  <h1>Đã tiếp nhận bài làm</h1>

  <p>
    Hệ thống đã nhận 2 tệp để kiểm tra.
    Đây chưa phải xác nhận bài làm đã được chấm.
  </p>

  <ul>
    <li>bai-lam.pdf — 1,8 MiB.</li>
    <li>minh-hoa.png — 0,9 MiB.</li>
  </ul>

  <p>Mã biên nhận: BL-204.</p>

  <p>
    <a href="/bai-tap">Quay lại danh sách bài tập</a>
  </p>
</main>
~~~

Đây là **trang phản hồi minh họa**. Trong ứng dụng thật, tên, dung lượng, số lượng và mã biên nhận phải được render từ **kết quả server đã xác nhận**, không từ dữ liệu client tự báo.

Đừng viết “Đã lưu và quét an toàn 100%” khi hệ thống mới chỉ nhận request và đang xếp tệp vào hàng đợi. Phản hồi phải nêu **đã tiếp nhận**, **đang xử lý** hay **đã xử lý xong** một cách chính xác.

### Khi lỗi, có cần người dùng chọn lại tệp không?

File input thường **không được điền lại đường dẫn tệp cục bộ** từ HTML phản hồi. Nếu upload thất bại hoàn toàn, người dùng có thể phải chọn lại tệp trên thiết bị. Hãy giảm gánh nặng bằng cách:

- Giữ lại các trường văn bản đã nhập, nếu an toàn.
- Chỉ rõ tệp nào sai và sửa bằng cách nào.
- Nếu hệ thống đã tải lên thành công một số tệp, cân nhắc lưu tạm an toàn và **cho người dùng chọn những tệp ấy để tiếp tục** thay vì bắt nộp lại.
- Tránh thông báo mơ hồ “Gửi thất bại” không cho biết bước tiếp theo.

## 10. Thông tin cần hiển thị trước khi tải tệp xuống

Hướng dẫn trước khi tải **xuống** có nguyên tắc tương tự: giúp người dùng quyết định có muốn tải và chuẩn bị công cụ thích hợp hay không.

Ví dụ liên kết chưa rõ:

~~~html
<a href="/tai-lieu/huong-dan.pdf">Tải về</a>
~~~

Liên kết trên không cho biết tệp nào, định dạng gì hoặc có lớn không. Viết rõ hơn:

~~~html
<section aria-labelledby="download-title">
  <h2 id="download-title">Tài liệu tham khảo</h2>

  <p>
    Tệp hướng dẫn tự học HTML bằng tiếng Việt,
    định dạng PDF, kích thước khoảng 1,8 MB.
  </p>

  <p>
    <a
      href="/tai-lieu/huong-dan-html.pdf"
      download="huong-dan-html.pdf">
      Tải hướng dẫn HTML (PDF, khoảng 1,8 MB)
    </a>
  </p>

  <p>
    <a href="/tai-lieu/huong-dan-html">
      Đọc hướng dẫn trực tuyến bằng HTML
    </a>
  </p>
</section>
~~~

**Giả định:** “1,8 MB” ở ví dụ là dữ liệu minh họa; trước khi phát hành, nhà cung cấp tài liệu phải xác minh kích thước thực và cập nhật khi thay đổi tệp. Nếu sản phẩm dùng MiB, ghi đúng MiB. Một giá trị dự đoán không chính xác có thể khiến người dùng ngại tải hoặc tốn dữ liệu ngoài dự kiến.

### Những thông tin nên cân nhắc

| Thông tin | Khi nào hữu ích? | Ví dụ |
| --- | --- | --- |
| Tên và nội dung tệp | Gần như luôn luôn. | “Hướng dẫn HTML cơ bản”. |
| Định dạng | Khi mở bằng phần mềm riêng hoặc có nhiều lựa chọn. | “PDF”, “DOCX”, “ZIP”. |
| Kích thước | Đặc biệt với tệp lớn hoặc mạng di động. | “Khoảng 1,8 MB”. |
| Ngôn ngữ | Khi có bản đa ngôn ngữ. | “Tiếng Việt”. |
| Phiên bản/ngày cập nhật | Tài liệu thường thay đổi. | “Bản cập nhật tháng 12/2026” nếu thật sự đúng. |
| Cần phần mềm/thiết bị đặc biệt | Khi tệp không dễ mở ở mọi nơi. | “Cần phần mềm đọc định dạng CAD”, nếu đúng. |
| Lựa chọn thay thế | Khi có bản HTML dễ truy cập. | “Đọc nội dung trên web”. |

### Thuộc tính `download` không quyết định mọi thứ

`<a download>` **gợi ý** hành vi tải tệp và tên lưu. Nó không thay thế URL đúng hoặc phản hồi máy chủ. Hành vi thật phụ thuộc trình duyệt, chính sách và nguồn của tài nguyên.

Đáng chú ý:

- Thuộc tính `download` thường chỉ có hiệu lực với URL **cùng origin**, `blob:` và `data:`. Với liên kết sang origin khác, trình duyệt có thể bỏ qua thuộc tính này.
- Server có thể dùng HTTP `Content-Disposition: attachment` để yêu cầu tải thay vì hiển thị trực tiếp.
- `Content-Disposition` có thể ảnh hưởng tên tệp đề xuất; tên trong header có thể được ưu tiên hơn tên từ `download`.
- Trình duyệt/người dùng có thể quyết định mở trực tiếp, tải xuống hoặc hỏi nơi lưu.

Vì thế, không viết thông báo chắc chắn như “Tệp luôn được tải xuống ngay lập tức” khi hành vi còn do browser/server quyết định.

### Độ lớn của tệp tải xuống lấy ở đâu?

Khi công bố kích thước, nên lấy từ **metadata của tệp thật trên máy chủ hoặc quy trình phát hành**, không tự đoán từ đuôi tệp. Header HTTP `Content-Length` có thể cung cấp số byte của **phần thân truyền tải** trong tình huống phù hợp, nhưng có thể vắng mặt hoặc không đại diện trực tiếp cho dung lượng tệp ở mọi trường hợp (ví dụ nén nội dung hoặc truyền theo đoạn).

Với một tài liệu phục vụ nguyên vẹn, kích thước đã xác minh từ hệ thống lưu trữ thường rõ ràng hơn. Nếu tệp thay đổi, trang mô tả cũng phải thay đổi; đừng để người dùng thấy “2 MB” nhưng sau đó tải một gói lớn gấp nhiều lần.

## 11. Trình duyệt xử lý biểu mẫu tải tệp như thế nào?

Luồng tổng quát:

~~~text
HTML được tải và phân tích thành DOM
              │
              ▼
Trình duyệt hiển thị label, hướng dẫn và input file
              │
              ▼
Người dùng mở bộ chọn tệp
              │
              ├── accept có thể gợi ý/lọc loại tệp
              └── người dùng quyết định chọn tệp nào
              │
              ▼
FileList có các tệp được chọn
              │
              ├── nếu có JS: hiển thị metadata/cảnh báo sơ bộ
              └── nếu không JS: vẫn có form và nút gửi gốc
              │
              ▼
Người dùng kích hoạt submit
              │
              ▼
Trình duyệt tạo multipart/form-data
              │
              ▼
Máy chủ/proxy nhận và xác thực
              │
              ├── lỗi: trả HTML mô tả và hướng sửa
              └── thành công: trả kết quả hoặc chuyển hướng
~~~

Mô hình trên là để học, không phải lịch trình duy nhất của mọi trình duyệt. Ví dụ mobile có thể cung cấp thêm lựa chọn chụp ảnh trực tiếp, và trình duyệt có thể hỗ trợ nhiều cách chọn tệp khác nhau.

### Trước khi gửi có tệp nào được tải lên không?

Trong form HTML thông thường, **chọn tệp không tự gửi**; thao tác submit mới bắt đầu yêu cầu theo form. Nhưng ứng dụng có thể có JavaScript tự tải ngay khi chọn, nên phải phân biệt **cơ chế HTML gốc** với hành vi ứng dụng được lập trình thêm.

Nếu website triển khai tải tự động, cần nêu rõ thời điểm truyền tệp, cung cấp trạng thái đang gửi và cách hủy/sửa. Không khiến người dùng tưởng chỉ đang chọn tệp để xem trước khi ứng dụng thực sự đã truyền dữ liệu đi.

## 12. Kiểm thử thực tế khi tải chậm hoặc lỗi

### Quy trình kiểm tra

1. **Đọc hướng dẫn trước khi tương tác:** người dùng có biết loại, số lượng và kích thước giới hạn chưa?
2. **Kiểm tra nhãn:** `<label for>` có trùng `id` của file input? Hướng dẫn có được nối bằng `aria-describedby`?
3. **Chọn một tệp hợp lệ:** quan sát tên tệp và khả năng gửi.
4. **Chọn tệp quá lớn:** kiểm tra có cảnh báo phía client khi JS chạy, và chắc chắn bị chặn khi gửi tới server.
5. **Chọn tệp sai định dạng:** xem `accept` lọc như thế nào, đồng thời thử request kiểm tra phía server vì có thể vượt bộ chọn.
6. **Thử nhiều tệp:** 1, 3, 4 tệp; kiểm tra giới hạn số lượng và tổng byte.
7. **Tắt JavaScript rồi tải lại:** biểu mẫu HTML còn hoạt động, và server vẫn xác thực?
8. **Chặn CSS:** nhãn, hướng dẫn, bộ chọn và nút gửi còn theo thứ tự đọc hợp lý?
9. **Mở DevTools → Network:** xác nhận POST, Content-Type multipart, payload, mã phản hồi và lỗi truyền tải.
10. **Thử mạng chậm/ngắt:** người dùng có nhận biết trạng thái và có đường xử lý hợp lý khi request thất bại?
11. **Thử lỗi server:** 400/413/5xx hoặc lỗi nghiệp vụ; thông báo có đủ để sửa?
12. **Kiểm tra công nghệ hỗ trợ:** hướng dẫn, lỗi, danh sách tệp được chọn và nút gửi có thể được hiểu qua bàn phím/trình đọc màn hình?

### Bảng tình huống

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Trường hiện nhưng không gửi tệp | Thiếu `name`, form sai, không có file, thiếu `enctype`. | Xem DOM và Request Payload. |
| File picker cho chọn tệp không đúng loại | `accept` chỉ gợi ý, hoặc quá rộng. | Kiểm tra `accept` và xác thực server. |
| File lớn vẫn được chọn | HTML không có `max-size` gốc. | Giới hạn trên server, có thể bổ sung JS. |
| File bị từ chối dù `File.type` nhìn đúng | Nội dung thực không đúng, file hỏng hoặc luật server khác. | Xem chính sách và phản hồi server. |
| Tệp thật có `File.type=""` | Môi trường không cung cấp MIME. | Không dùng MIME client làm tiêu chí duy nhất. |
| Chọn 3 tệp nhưng server chỉ nhận 1 | Backend chỉ đọc một phần của trường nhiều tệp. | Kiểm tra các part cùng `name`. |
| Request bị `413` | Proxy/web server hoặc ứng dụng chặn kích thước. | Xem HTTP response và hạn mức request. |
| Đã gửi nhưng không có xác nhận | Route xử lý chưa trả trang kết quả, request lỗi hoặc đang chạy. | Network, log server, trạng thái đã lưu. |
| Trang lỗi làm mất ghi chú | Backend không render lại các trường văn bản. | Giữ các giá trị an toàn khi trả lỗi. |
| Link tải xuống mở trang thay vì tải | `download` không có hiệu lực, server gửi inline hoặc là URL khác origin. | Kiểm tra URL, header và browser. |
| Kích thước công bố không khớp | Metadata cũ, khác cách tính đơn vị hoặc nội dung thay đổi. | Đối chiếu tệp thực và cách biểu diễn B/MB/MiB. |
| Chỉ thấy icon đỏ, không hiểu lỗi | Thiếu thông báo bằng chữ hoặc không liên kết trường. | Thêm văn bản cụ thể và `aria-describedby`. |

## 13. Những lỗi cần tránh

**Lỗi 1 — Chỉ nói “Tải tệp lên” mà không công bố loại, số lượng hoặc dung lượng.** Người dùng phải đoán rồi thất bại sau khi gửi. Viết hướng dẫn trước file input.

**Lỗi 2 — Dùng `accept` như bộ lọc bảo mật tuyệt đối.** Nó chỉ hỗ trợ trình chọn; backend phải kiểm tra dữ liệu thật.

**Lỗi 3 — Viết `max-size="5MB"` rồi tưởng trình duyệt sẽ chặn.** HTML không có thuộc tính chuẩn để giới hạn dung lượng file input theo cách này. Dùng server validation và, khi cần, File API để cảnh báo.

**Lỗi 4 — Coi `size` trên input là giới hạn byte tệp.** Thuộc tính `size` nếu có ý nghĩa với loại input phù hợp chủ yếu liên quan kích thước hiển thị, không phải mức dung lượng file được phép.

**Lỗi 5 — Không dùng `enctype="multipart/form-data"` với form gửi byte tệp.** Server có thể không nhận nội dung file đúng như mong muốn.

**Lỗi 6 — Đặt `multiple` nhưng backend chỉ nhận một tệp.** Cần đọc đúng danh sách các phần có cùng tên trường và kiểm tra số lượng.

**Lỗi 7 — Dùng `File.type` hoặc tên tệp để khẳng định file thật sự an toàn.** MIME có thể rỗng/không đúng; đuôi tệp sửa được; kiểm tra nội dung và quy tắc bảo mật trên server.

**Lỗi 8 — Giả định 5 MB = 5 MiB.** Hai đơn vị dùng hệ số khác; công bố giới hạn và tính toán phải nhất quán.

**Lỗi 9 — Khi server báo lỗi thì xóa mọi dữ liệu người dùng đã nhập.** Giữ dữ liệu văn bản hợp lệ; giải thích rõ nếu phải chọn lại tệp.

**Lỗi 10 — Tự động chọn lại file bằng cách đặt `input.value` thành đường dẫn cục bộ.** Trình duyệt hạn chế để bảo vệ riêng tư; không thiết kế luồng dựa vào giả định này.

**Lỗi 11 — Chỉ hiển thị tên file đã chọn bằng `innerHTML`.** Tên do người dùng kiểm soát có thể chứa ký tự đặc biệt. Dùng `textContent` hoặc escape đầu ra.

**Lỗi 12 — Chỉ có nút tải xuống ghi “Tải về”.** Nên nêu tài liệu nào, định dạng và kích thước khi cần, đặc biệt với tệp lớn.

**Lỗi 13 — Công bố dung lượng tải xuống từ một con số chưa được xác minh.** Kiểm tra kích thước tệp phát hành và cập nhật mô tả.

**Lỗi 14 — Dựa hoàn toàn vào JavaScript để gửi.** Nếu script không chạy, người dùng mất thao tác nộp. Dùng form HTML thật, JS chỉ tăng cường.

**Lỗi 15 — Trả “Thành công” khi file mới chỉ đang chờ xử lý.** Phản hồi phải mô tả đúng trạng thái tiếp nhận, xử lý hoặc kiểm tra.

## 14. Thực hành

### Bài 1 — Viết hướng dẫn trước file input

Một ứng dụng nhận **1 tệp PDF**, tối đa **5 MiB**, không chấp nhận ảnh. Hãy tạo:

1. `<h2>` mô tả mục đích nộp tài liệu.
2. Đoạn hướng dẫn có định dạng, số lượng và dung lượng **trước** điều khiển.
3. `<form action="/nop-pdf" method="post" enctype="multipart/form-data">`.
4. `<label>`, `<input type="file">` có `name`, `accept`, `required` và `aria-describedby`.
5. Nút gửi thật, không phụ thuộc JavaScript.

Giải thích vì sao máy chủ vẫn phải kiểm tra 5 MiB và loại PDF.

### Bài 2 — Tính dung lượng và xác định tệp lỗi

Quy định của ứng dụng: tối đa **3 tệp**, mỗi tệp **5 MiB**, tổng **10 MiB**.

Một lần nộp có:

| Tệp | Dung lượng |
| --- | ---: |
| `a.pdf` | 4,0 MiB |
| `b.png` | 5,5 MiB |
| `c.jpg` | 0,4 MiB |

Hỏi: tổng dung lượng? Lần nộp hợp lệ không? Vì sao?

Lần khác có ba tệp: **4,0 MiB**, **4,0 MiB**, **3,0 MiB**. Hỏi giới hạn nào bị vi phạm?

### Bài 3 — Phân biệt tên, MIME và nội dung

Một tệp tên `tailieu.pdf` có `File.type="application/pdf"`. Người dùng có thể:

1. Đổi tên file thực thi thành `tailieu.pdf`.
2. Sửa request mà không qua bộ chọn tệp.
3. Gửi một PDF hỏng hoặc chứa nội dung nguy hiểm.

Hãy giải thích vì sao `accept=".pdf,application/pdf"` và `File.type` không bảo đảm an toàn. Nêu tối thiểu bốn kiểm tra phù hợp phía server.

### Bài 4 — Thêm metadata trước khi gửi

Dùng biểu mẫu mục 7, viết đoạn JS lắng nghe `change` và hiển thị:

- Tên từng tệp.
- Kích thước theo MiB.
- MIME nếu có hoặc “Không xác định”.
- Tổng dung lượng.
- Thông báo nếu số tệp vượt 3, mỗi tệp vượt 5 MiB hoặc tổng vượt 10 MiB.

Không dùng `innerHTML` với tên tệp; không thay hành vi gửi gốc bằng `fetch()`. Thử tắt JavaScript và giải thích những chức năng nào vẫn còn.

### Bài 5 — Tải xuống có thông tin trước

Một tài liệu hướng dẫn có các dữ kiện **giả định**:

~~~text
Tên: Hướng dẫn sử dụng biểu mẫu HTML
Định dạng: PDF
Ngôn ngữ: tiếng Việt
Kích thước đã xác minh: 2,4 MB
URL: /tai-lieu/huong-dan-bieu-mau.pdf
~~~

Hãy viết một mục HTML có:

1. Tiêu đề và mô tả ngắn.
2. Liên kết với tên dễ hiểu, định dạng và kích thước.
3. Có thể thêm `download` để gợi ý tải.
4. Một câu lưu ý về phần mềm cần thiết nếu sản phẩm có yêu cầu đặc biệt.

Vì sao `download` không bảo đảm mọi trình duyệt luôn tải file cùng một cách?

### Bài 6 — Thiết kế phản hồi khi tệp quá lớn

Giả sử server nhận tên người học **Lê An** và một tệp `bao-cao.pdf` có kích thước **6 MiB**, vượt giới hạn 5 MiB. Hãy viết HTML phản hồi sao cho:

- Nêu cụ thể file và giới hạn bị vượt.
- Có liên kết đến file input cần chọn lại.
- Giữ trường họ tên đã nhập.
- Dùng `aria-invalid`/`aria-describedby` hợp lý.
- Cho gửi lại bằng form không JavaScript.
- Không cố tự đặt `value` của file input bằng đường dẫn trên máy.

### Bài 7 — Kiểm thử không CSS/JavaScript

Lập bảng kiểm cho bốn trường hợp:

1. Chặn stylesheet của trang.
2. Chặn JavaScript.
3. Chọn tệp sai định dạng/vượt giới hạn.
4. Server trả `413` hoặc lỗi mạng.

Với mỗi trường hợp, nêu: hướng dẫn có còn đọc được không, input và nút submit còn dùng được không, backend cần kiểm tra gì và người dùng được hướng dẫn tiếp ra sao.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1 — Khung tham khảo:**

~~~html
<h2>Nộp tài liệu PDF</h2>
<p id="pdf-hint">
  Chọn 1 tệp PDF, kích thước không quá 5 MiB.
</p>

<form action="/nop-pdf" method="post" enctype="multipart/form-data">
  <label for="pdf-file">Tài liệu PDF (bắt buộc)</label>
  <input
    id="pdf-file"
    name="document"
    type="file"
    accept=".pdf,application/pdf"
    required
    aria-describedby="pdf-hint">
  <button type="submit">Nộp tài liệu</button>
</form>
~~~

Backend cần đọc đúng tệp, kiểm tra tối đa `5.242.880` byte, nội dung PDF hợp lệ và xử lý an toàn. `accept` chỉ là gợi ý bộ chọn.

**Bài 2:** Tổng đầu tiên là **9,9 MiB**; không hợp lệ vì tệp `b.png` **5,5 MiB** vượt hạn mức từng tệp. Lần thứ hai tổng là **11 MiB**, vượt giới hạn **10 MiB**, dù từng tệp không vượt 5 MiB.

**Bài 3:** Có thể giả mạo đuôi và MIME, gửi request thủ công hoặc gửi tệp hỏng. Server cần xác minh quyền, số tệp, kích thước, danh sách loại cho phép, cấu trúc/byte thực, quét/kiểm soát an toàn theo rủi ro và lưu file bằng tên an toàn.

**Bài 4:** Đọc `input.files`, `File.name`, `File.size`, `File.type`; cập nhật bằng `textContent` và thêm phần tử `li`. Giữ `<form>` với `method="post"`, `enctype` và nút submit; nếu script bị chặn, form vẫn gửi và server vẫn kiểm tra.

**Bài 5 — Một cách trình bày:**

~~~html
<section aria-labelledby="guide-title">
  <h2 id="guide-title">Hướng dẫn biểu mẫu HTML</h2>
  <p>Tài liệu tiếng Việt, định dạng PDF, 2,4 MB.</p>
  <a
    href="/tai-lieu/huong-dan-bieu-mau.pdf"
    download>
    Tải hướng dẫn biểu mẫu HTML (PDF, 2,4 MB)
  </a>
</section>
~~~

Thuộc tính `download` là gợi ý và phụ thuộc origin, header máy chủ, trình duyệt và cài đặt người dùng.

**Bài 6:** Giữ `value="Lê An"` trên trường tên sau khi backend escape đúng ngữ cảnh; báo “`bao-cao.pdf`: 6 MiB, tối đa 5 MiB”; chỉ ra file input và yêu cầu chọn lại. Không thể đặt đường dẫn tệp cục bộ vào file input từ HTML phản hồi.

**Bài 7:** Không CSS/JS, HTML vẫn chứa nhãn, hướng dẫn, nút gửi và biểu mẫu gốc. Nếu loại/kích thước sai, server phải chặn dù `accept`/JS không chạy. Với `413` hoặc lỗi mạng, giao diện cần nêu trạng thái thật và cách thử lại hoặc liên hệ hỗ trợ.

</details>

## Ghi nhớ

- Trước khi **tải lên**, nói rõ mục đích, định dạng chấp nhận, số lượng, giới hạn mỗi tệp/tổng và cách nộp. Trước khi **tải xuống**, nêu tên tài liệu, định dạng, kích thước đã xác minh và yêu cầu mở khi cần.
- Dùng `<form method="post" enctype="multipart/form-data">`, `<input type="file" name="...">`, nhãn và hướng dẫn có liên kết `aria-describedby`.
- `accept` là **gợi ý bộ chọn**, `multiple` cho phép nhiều tệp nhưng không giới hạn số lượng; HTML không có `max-size` chuẩn để chặn dung lượng tệp.
- `File.size` tính bằng byte; `File.type` có thể rỗng/không đáng tin; **đuôi, MIME và nội dung thật** là ba lớp khác nhau.
- JavaScript có thể hiển thị trước tên/dung lượng/lỗi và gọi `setCustomValidity()`, nhưng **máy chủ phải xác thực lại mọi giới hạn và nội dung**.
- Khi có lỗi, báo tệp nào và cách sửa; giữ dữ liệu văn bản hợp lệ và không cố điền lại đường dẫn tệp cục bộ vào file input.
- `download` không bảo đảm hành vi tải xuống giống nhau ở mọi trình duyệt; URL, header `Content-Disposition` và lựa chọn người dùng vẫn ảnh hưởng.
- Kiểm thử khi JS/CSS không tải, sai loại, vượt byte, nhiều tệp, lỗi `413` và mạng chậm. Nội dung HTML và phản hồi server phải đủ để người dùng hiểu và tiếp tục.

## Tài liệu tham khảo

- [WHATWG HTML Standard — File Upload state (type=file)](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file))
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [MDN — input type=file](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file)
- [MDN — HTMLInputElement.files](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/files)
- [MDN — File interface](https://developer.mozilla.org/en-US/docs/Web/API/File)
- [MDN — Constraint validation and file size](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation)
- [MDN — a: Download attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a#download)
- [MDN — Content-Disposition HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/)


