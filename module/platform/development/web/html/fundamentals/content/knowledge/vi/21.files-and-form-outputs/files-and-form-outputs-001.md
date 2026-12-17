# `input file`, `multiple` và lựa chọn tệp

Trong chương **Tệp và kết quả biểu mẫu** của học phần **WEB_HTML**, chúng ta học cách để người dùng **chọn một hoặc nhiều tệp từ thiết bị** bằng phần tử `<input type="file">`. Tệp có thể là ảnh minh họa, tài liệu PDF, bài tập hoặc tệp nhật ký lỗi mà người dùng chủ động muốn gửi cho hệ thống. Khi xây dựng giao diện, cần phân biệt ba giai đoạn: **chọn tệp**, **kiểm tra tệp** và **tải tệp lên máy chủ**. Chọn xong không đồng nghĩa với việc máy chủ đã nhận hay lưu thành công.

HTML cung cấp những cơ chế nền tảng như `type="file"`, `multiple`, `accept`, `required`, `name` và `enctype="multipart/form-data"`. Trình duyệt hỗ trợ bộ chọn tệp và tạo dữ liệu biểu mẫu. JavaScript có thể bổ sung danh sách tệp đã chọn hoặc cảnh báo dung lượng, nhưng **không được thay thế kiểm tra tin cậy trên máy chủ**. Giao diện vẫn cần có nhãn, hướng dẫn và nút gửi thật để người dùng thao tác bằng bàn phím, kể cả khi CSS hoặc JavaScript tải chậm.

Sau bài học, bạn có thể:

- Tạo một điều khiển chọn tệp có nhãn, tên dữ liệu và hướng dẫn dễ hiểu.
- Dùng thuộc tính `multiple` cho nhiều tệp và hiểu cách các tệp cùng tên trường xuất hiện trong dữ liệu gửi.
- Dùng `accept` để gợi ý định dạng thích hợp mà **không nhầm nó với biện pháp bảo mật**.
- Kết hợp `method="post"` và `enctype="multipart/form-data"` để tải nội dung tệp qua biểu mẫu HTML.
- Dùng `files`, `FileList`, `File` và `FormData` để xem trước thông tin tệp được chọn.
- Phân biệt `required`, `disabled`, thiếu `name`, không có tệp và tệp có kích thước 0 byte.
- Thiết kế thông báo lỗi, tiến trình và phản hồi phù hợp, đồng thời biết những kiểm tra phải đặt trên máy chủ.

## 1. Chọn tệp không đồng nghĩa với tải tệp lên

Xét giao diện nhận bài tập:

```html
<form action="/nop-bai" method="post" enctype="multipart/form-data">
  <label for="bai-tap">Chọn bài tập PDF</label>
  <input id="bai-tap"
         type="file"
         name="bai-tap"
         accept=".pdf,application/pdf"
         required>

  <button type="submit">Nộp bài</button>
</form>
```

Đây là một biểu mẫu HTML hợp lệ về mặt cấu trúc, nhưng đường dẫn `/nop-bai` là **endpoint minh họa**. Muốn nộp bài thật, máy chủ phải có chức năng nhận, kiểm tra và lưu tệp.

Phân biệt:

| Giai đoạn | Điều xảy ra | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Chọn tệp** | Người dùng mở bộ chọn và chọn tệp; trình duyệt cập nhật danh sách tệp của điều khiển. | Chưa chắc có yêu cầu mạng nào gửi nội dung tệp. |
| **Kiểm tra ở trình duyệt** | HTML và/hoặc JavaScript kiểm tra các điều kiện có thể biết trước. | Không xác minh được chắc chắn tệp an toàn, hợp lệ hay được phép lưu. |
| **Gửi biểu mẫu** | Trình duyệt mã hóa dữ liệu và gửi yêu cầu tới URL đích. | Yêu cầu có thể lỗi mạng, bị từ chối hoặc không được lưu. |
| **Máy chủ xử lý** | Máy chủ nhận tệp, xác minh chính sách và lưu nếu hợp lệ. | Chỉ khi có phản hồi phù hợp mới nên báo hoàn tất cho người dùng. |

`input type="file"` **không tự động tải lên tệp ngay lúc người dùng chọn**. Với biểu mẫu HTML thông thường, việc tải lên xảy ra khi người dùng kích hoạt nút gửi và trình duyệt gửi yêu cầu. Một ứng dụng dùng JavaScript có thể thiết kế tải lên sớm hơn, nhưng đó là **luồng riêng** cần được thông báo rõ.

## 2. Cú pháp nền tảng của `input type="file"`

Ví dụ tối thiểu có nhãn:

```html
<label for="anh-minh-hoa">Ảnh minh họa</label>
<input id="anh-minh-hoa" name="anh-minh-hoa" type="file">
```

| Phần tử/thuộc tính | Chức năng |
| --- | --- |
| `type="file"` | Chuyển `input` thành điều khiển lựa chọn tệp. |
| `id` | Định danh duy nhất trong tài liệu, kết nối với nhãn `label for`. |
| `name` | Đặt tên trường trong dữ liệu biểu mẫu gửi đi. |
| `accept` | Gợi ý định dạng tệp cần hiển thị/cho chọn trong bộ chọn tệp. |
| `multiple` | Cho phép chọn **nhiều tệp** trong cùng một lần lựa chọn, tùy bộ chọn của hệ điều hành. |
| `required` | Yêu cầu có tệp được chọn trước khi lần gửi thông thường vượt qua kiểm tra HTML. |
| `disabled` | Vô hiệu hóa điều khiển và loại nó khỏi danh sách dữ liệu gửi. |
| `form` | Liên kết điều khiển với một phần tử form có `id` tương ứng, kể cả khi nằm ngoài form. |

Một số thuộc tính quen thuộc của input văn bản **không có ý nghĩa tương đương** ở file input. Chẳng hạn, `readonly`, `minlength`, `maxlength`, `pattern` không phải công cụ chuẩn để giới hạn tên, nội dung hay kích thước tệp của `input type="file"`. Không thể đặt giới hạn dung lượng 5 MB bằng cách viết `maxlength="5"`.

### `id` không thay cho `name`

```html
<!-- Có nhãn và có ID, nhưng thiếu tên trường để gửi -->
<label for="tep-a">Tệp A</label>
<input id="tep-a" type="file">
```

Đoạn trên cho phép người dùng chọn tệp nhưng **thiếu `name`**, nên điều khiển không đóng góp mục có tên vào dữ liệu gửi của form theo cơ chế thông thường.

Đúng hơn:

```html
<label for="tep-a">Tệp A</label>
<input id="tep-a" name="tep-a" type="file">
```

`id` phục vụ liên kết nhãn và DOM; `name` phục vụ xây dựng dữ liệu gửi. Hai thuộc tính có thể trùng chuỗi nhưng **không thay thế chức năng của nhau**.

### Một điều khiển tệp luôn là `input`, không phải `textarea`

```html
<!-- Không tạo bộ chọn tệp -->
<textarea type="file" name="tai-lieu"></textarea>
```

`textarea` nhận văn bản nhiều dòng, không nhận tệp. Muốn chọn file, dùng đúng `<input type="file">`.

## 3. `multiple`: chọn nhiều tệp bằng một điều khiển

Không có `multiple`:

```html
<label for="anh-dai-dien">Ảnh đại diện</label>
<input id="anh-dai-dien"
       type="file"
       name="anh-dai-dien"
       accept="image/*">
```

Điều khiển hướng tới việc chọn **một tệp**. Khi có `multiple`:

```html
<label for="cac-anh">Chọn các ảnh minh họa</label>
<input id="cac-anh"
       type="file"
       name="cac-anh"
       accept=".png,.jpg,.jpeg,image/webp"
       multiple>
```

Người dùng có thể chọn **nhiều tệp** trong cùng một điều khiển, ví dụ `hinh-1.png` và `hinh-2.webp`. Trình duyệt/hệ điều hành quyết định cách mở bộ chọn và thao tác chọn nhiều; trên máy tính có thể có phím chọn bổ sung, còn trên điện thoại giao diện khác.

`multiple` là **thuộc tính boolean**:

```html
<!-- Cả hai đều bật chọn nhiều -->
<input type="file" name="anh" multiple>
<input type="file" name="anh" multiple="false">
```

Trong HTML, chỉ cần thuộc tính `multiple` **xuất hiện** là đã bật, ngay cả khi chuỗi giá trị viết là `"false"`. Muốn chỉ chọn một tệp, **bỏ thuộc tính**.

### `multiple` không có nghĩa là “bắt buộc ít nhất hai tệp”

So sánh:

```html
<input type="file" name="minh-chung" multiple>
```

Cho phép chọn nhiều tệp, nhưng vẫn có thể không chọn tệp nào vì điều khiển tùy chọn.

```html
<input type="file" name="minh-chung" multiple required>
```

Yêu cầu **ít nhất một tệp** theo kiểm tra bắt buộc thông thường; nó **không tự yêu cầu đúng hai tệp** hay tối thiểu hai tệp. Nếu nghiệp vụ muốn từ 2 đến 5 tệp, phải kiểm tra số lượng qua chương trình khi cần phản hồi sớm và **xác minh lại trên máy chủ**.

### Có thể chọn thêm tệp nhiều lần không?

Với điều khiển file gốc, khi người dùng mở lại bộ chọn và chọn một tập tệp khác, danh sách mới thường **thay thế** danh sách chọn trước. Không nên giả định lần chọn sau tự động cộng thêm vào tập trước. Nếu sản phẩm cần chức năng **“Thêm tệp” tích lũy qua nhiều lần**, đó là luồng ứng dụng cần quản lý danh sách riêng và kiểm tra kết quả cuối cùng.

Người dùng có thể chọn hai tệp trùng tên nhưng nằm ở các thư mục khác nhau, hoặc có thể chọn lại cùng một tệp trong các lần chọn khác nhau tùy bộ chọn. **Tên tệp không phải định danh duy nhất** để kết luận hai tệp có cùng nội dung.

## 4. `accept`: gợi ý định dạng tệp phù hợp

Thuộc tính `accept` giúp bộ chọn tệp ưu tiên hoặc lọc định dạng tương ứng với yêu cầu của form. Các giá trị thường dùng gồm **phần mở rộng** (bắt đầu bằng dấu chấm), **MIME type** hoặc nhóm MIME có ký tự đại diện.

Ví dụ:

```html
<!-- PDF -->
<input type="file" name="bao-cao"
       accept=".pdf,application/pdf">

<!-- Ảnh PNG, JPEG và WebP -->
<input type="file" name="anh"
       accept=".png,.jpg,.jpeg,image/png,image/jpeg,image/webp">

<!-- Các loại hình ảnh được môi trường hỗ trợ -->
<input type="file" name="anh-bat-ky" accept="image/*">

<!-- Các loại âm thanh -->
<input type="file" name="ghi-am" accept="audio/*">

<!-- Các loại video -->
<input type="file" name="doan-phim" accept="video/*">
```

| Cách khai báo | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Phần mở rộng | `.pdf`, `.png`, `.jpg` | Gợi ý tên tệp có phần mở rộng tương ứng. |
| MIME type cụ thể | `application/pdf`, `image/jpeg` | Gợi ý loại nội dung tương ứng. |
| Nhóm MIME | `image/*`, `audio/*`, `video/*` | Gợi ý mọi định dạng thuộc nhóm được bộ chọn hỗ trợ. |
| Kết hợp nhiều giá trị | `.pdf,image/png,image/jpeg` | Danh sách các lựa chọn cho phép, ngăn cách bằng dấu phẩy. |

### `accept` không phải cơ chế chặn tuyệt đối

**`accept` chỉ là gợi ý cho bộ chọn tệp, không phải xác thực bảo mật.** Một số bộ chọn cho phép chuyển sang xem tất cả tệp; ứng dụng hoặc người dùng cũng có thể tạo yêu cầu HTTP không thông qua giao diện. Vì vậy không thể xem một tệp được chọn từ ô `accept="image/*"` là chắc chắn ảnh hợp lệ.

Đặc biệt:

- **Phần mở rộng có thể bị đổi tên**: `du-lieu.txt` có thể được đổi thành `du-lieu.png` mà nội dung không trở thành PNG.
- **MIME type do trình duyệt báo không phải chứng cứ tin cậy**: `File.type` có thể rỗng, sai hoặc dựa trên thông tin của hệ điều hành.
- **Tệp đúng định dạng vẫn có thể không an toàn** hoặc không phù hợp quy tắc ứng dụng.

Máy chủ phải xác minh nội dung thực tế, kích thước, loại tệp cho phép và chính sách bảo mật, **không chỉ tin tên tệp, `accept` hay header từ client**.

### Có cần cả MIME và phần mở rộng?

Trong một số môi trường, dùng cả MIME và phần mở rộng giúp bộ chọn nhận diện tệp tốt hơn. Ví dụ `.jpg,.jpeg,image/jpeg` thường rõ ràng hơn chỉ `.jpg`. Dù vậy, không có bảo đảm tất cả thiết bị diễn giải danh sách `accept` giống nhau; cần kiểm thử trên những nền tảng mà người dùng thực tế sử dụng.

### `capture` trên thiết bị có camera

Khi form cần ảnh chụp mới, có thể dùng:

```html
<label for="anh-chung-minh">Ảnh minh họa hiện trường</label>
<input id="anh-chung-minh"
       type="file"
       name="anh-chung-minh"
       accept="image/*"
       capture="environment">
```

Trên **một số** thiết bị di động, `capture="environment"` gợi ý dùng camera phía sau. Đây là hành vi phụ thuộc thiết bị, trình duyệt và quyền truy cập; **không phải mệnh lệnh bắt buộc mở camera**. Nếu yêu cầu phải chọn ảnh đã có sẵn, đừng mặc định `capture` sẽ luôn cho mọi người cách sử dụng phù hợp. Chỉ yêu cầu quyền và loại tệp thực sự cần thiết.

## 5. `required`, `disabled` và các trường hợp không có tệp

```html
<label for="ho-so">Hồ sơ (bắt buộc)</label>
<input id="ho-so"
       type="file"
       name="ho-so"
       accept=".pdf"
       required>
```

Với `required`, nếu người dùng chưa chọn tệp thì biểu mẫu gửi thông thường có thể bị trình duyệt chặn bằng constraint validation.

Nếu trường không bắt buộc:

```html
<label for="anh-phu">Ảnh bổ sung (không bắt buộc)</label>
<input id="anh-phu" type="file" name="anh-phu">
```

Không chọn ảnh **không làm form sai** chỉ vì điều khiển này tồn tại. Tuy nhiên, cần phân biệt **trạng thái chưa chọn** với **dữ liệu multipart thực tế**.

### Một chi tiết dễ nhầm khi không chọn tệp

Đừng luôn dự đoán rằng trường `file` không có lựa chọn sẽ **biến mất hoàn toàn khỏi FormData**. Theo thuật toán dựng dữ liệu biểu mẫu của HTML, một file input đủ điều kiện nhưng không có tệp có thể đóng góp một mục `File` rỗng với tên tệp rỗng. Một số API máy chủ/framework thể hiện trường hợp này theo cách khác nhau.

Do đó, khi xác định **người dùng thật sự chọn tệp hay chưa**, hãy kiểm tra `input.files.length` ở trình duyệt và kiểm tra **tên tệp, nội dung và trạng thái tải lên** ở máy chủ. **Không chỉ dựa vào việc tồn tại khóa tên trường** trong request.

Phân biệt:

| Tình huống | Ý nghĩa |
| --- | --- |
| `input.files.length === 0` | Người dùng chưa có tệp nào được chọn trong điều khiển. |
| Có một `File` với `size === 0` và **tên tệp thật** | Có thể người dùng đã chọn một tệp rỗng 0 byte. |
| Có mục multipart với `filename=""` | Có thể là biểu diễn của điều khiển chưa chọn tệp, không được coi là tệp hợp lệ chỉ vì phần request tồn tại. |
| Có tệp đã chọn nhưng form không gửi được | Có thể do validation, kết nối, kích thước request hoặc lỗi máy chủ; không kết luận đã lưu. |

**Tệp 0 byte không tự động đồng nghĩa với “không chọn tệp”.** Có những tệp rỗng hợp lệ về mặt hệ thống tệp; ứng dụng có thể từ chối theo quy tắc riêng nếu nội dung bắt buộc khác rỗng.

### Điều khiển `disabled`

```html
<input type="file" name="tai-lieu" disabled>
```

`disabled` làm điều khiển không tương tác và **không đóng góp dữ liệu khi gửi form**, kể cả nếu trước đó từng có tệp được chọn. Trạng thái disabled cũng có thể đến từ `<fieldset disabled>` chứa input, theo các quy tắc của HTML.

Đừng coi `disabled` là một công cụ kiểm soát quyền tải lên ở máy chủ. Người dùng hoặc chương trình khác có thể tạo request thủ công; máy chủ vẫn phải xác thực quyền tải lên cho từng người dùng.

### `readonly` không có tác dụng như với trường văn bản

```html
<!-- Không khóa bộ chọn tệp bằng readonly -->
<input type="file" name="tai-lieu" readonly>
```

`readonly` không phải trạng thái chỉ đọc có tác dụng cho file input như ở `input type=text` hoặc `textarea`. Muốn ngăn người dùng chọn tệp theo HTML, dùng `disabled` khi phù hợp; nếu chỉ cần thông báo tệp đã nộp, hãy cân nhắc dùng **văn bản và liên kết mô tả trạng thái** thay vì một bộ chọn bị khóa.

## 6. Tải nội dung tệp bằng `multipart/form-data`

Đối với một biểu mẫu HTML tải nội dung tệp lên máy chủ, mẫu thường dùng là:

```html
<form action="/tai-len"
      method="post"
      enctype="multipart/form-data">
  <label for="tep">Tệp cần gửi</label>
  <input id="tep" type="file" name="tep">

  <button type="submit">Tải lên</button>
</form>
```

Ba thuộc tính có vai trò khác nhau:

| Thuộc tính | Nhiệm vụ |
| --- | --- |
| `action="/tai-len"` | Xác định URL đích nhận dữ liệu biểu mẫu. |
| `method="post"` | Gửi dữ liệu trong phần thân của yêu cầu HTTP, phù hợp cho việc tải lên tệp. |
| `enctype="multipart/form-data"` | Mã hóa các mục dữ liệu thành nhiều phần, bao gồm phần dữ liệu tệp. |

Nếu quên `enctype`, giá trị mặc định `application/x-www-form-urlencoded` **không phải lựa chọn để tải nội dung nhị phân của tệp theo biểu mẫu HTML**. Với file input, trình duyệt có thể đưa thông tin tên tệp vào biểu diễn dạng chuỗi, không tương đương gửi toàn bộ byte tệp. Một request GET lại đặt dữ liệu vào URL nên càng không phải cách thiết kế tải tệp lên thông thường.

### Một yêu cầu multipart trông như thế nào?

Giả sử biểu mẫu có trường văn bản và một tệp `bai-tap.pdf`:

```html
<form action="/nop-bai" method="post"
      enctype="multipart/form-data">
  <label for="ten-bai">Tên bài</label>
  <input id="ten-bai" name="ten-bai" value="Bài 1">

  <label for="tep-pdf">Tệp PDF</label>
  <input id="tep-pdf" name="tep-pdf" type="file"
         accept=".pdf,application/pdf">

  <button type="submit">Nộp bài</button>
</form>
```

Về mặt khái niệm, request có các **phần** riêng:

```text
POST /nop-bai HTTP/1.1
Content-Type: multipart/form-data; boundary=----exampleBoundary

------exampleBoundary
Content-Disposition: form-data; name="ten-bai"

Bài 1
------exampleBoundary
Content-Disposition: form-data; name="tep-pdf"; filename="bai-tap.pdf"
Content-Type: application/pdf

[các byte của tệp PDF]
------exampleBoundary--
```

Mẫu trên **chỉ minh họa cấu trúc**, không phải một request đã được tạo hoặc byte tệp PDF thật. Chuỗi boundary do trình duyệt tạo theo quy tắc mã hóa, không phải giá trị mà tác giả HTML cần tự đặt.

Trình duyệt thường chịu trách nhiệm định dạng các phần multipart. Nếu tải tệp qua JavaScript bằng `fetch` và `FormData`, **không tự thiết lập header `Content-Type: multipart/form-data` thiếu boundary**, vì điều đó có thể làm máy chủ không phân tích được các phần.

Ví dụ đúng về mặt ý tưởng:

```js
const form = document.querySelector("#mau-tai-len");
const data = new FormData(form);

// Để trình duyệt tự đặt Content-Type kèm boundary.
fetch(form.action, {
  method: "POST",
  body: data
});
```

Đây là **ví dụ nâng cao**, không phải yêu cầu bắt buộc để tải tệp. Muốn dùng thực tế cần xử lý `response`, lỗi mạng, trạng thái tải và bảo mật; khi làm biểu mẫu HTML gốc, trình duyệt tự gửi multipart mà không cần `fetch`.

## 7. Hai tệp với một `name`: danh sách mục, không phải một chuỗi

Một file input có `multiple` có thể tạo **nhiều mục cùng tên** trong danh sách dữ liệu gửi.

```html
<form action="/tai-len" method="post"
      enctype="multipart/form-data">
  <label for="minh-hoa">Các ảnh minh họa</label>
  <input id="minh-hoa"
         type="file"
         name="minh-hoa"
         accept="image/*"
         multiple>
  <button type="submit">Gửi ảnh</button>
</form>
```

Giả sử chọn hai tệp `a.png` và `b.webp`. Về mặt khái niệm, dữ liệu gồm:

```text
minh-hoa = [File a.png]
minh-hoa = [File b.webp]
```

Không có quy tắc HTML mặc định tự nối chúng thành:

```text
minh-hoa = "a.png,b.webp"
```

Và `multiple` **không yêu cầu tên trường phải viết `minh-hoa[]`**. Một số framework máy chủ dùng hậu tố `[]` làm quy ước để phân tích mảng, nhưng đó là **quy ước framework**, không phải điều kiện của phần tử file trong HTML.

Khi đọc multipart ở máy chủ, phải dùng cơ chế có thể nhận **nhiều tệp cho cùng một tên trường**. Nếu backend chỉ lấy mục đầu tiên, các tệp còn lại có thể bị bỏ sót.

### Hai input khác nhau cùng tên cũng có thể tạo nhiều mục

```html
<label for="mat-truoc">Ảnh mặt trước</label>
<input id="mat-truoc" type="file" name="anh">

<label for="mat-sau">Ảnh mặt sau</label>
<input id="mat-sau" type="file" name="anh">
```

Khi cả hai có tệp được chọn, kết quả có thể có **hai mục `anh`**. Nếu ứng dụng cần phân biệt vai trò của từng tệp, đặt hai tên khác nhau như `anh-truoc` và `anh-sau` sẽ rõ ràng hơn. Không dùng một điều khiển `multiple` khi người dùng cần biết chính xác **tệp nào thuộc vị trí nào**.

## 8. Đọc danh sách đã chọn bằng `FileList` và `File`

Trình duyệt cung cấp thuộc tính DOM `.files` của file input, thường là một đối tượng `FileList`. Các phần tử trong danh sách là đối tượng `File` chứa metadata và quyền truy cập vào dữ liệu tệp mà người dùng đã chọn.

```html
<label for="tai-lieu-thu">Chọn tài liệu</label>
<input id="tai-lieu-thu"
       type="file"
       name="tai-lieu"
       multiple
       accept=".pdf,.png,.jpg,.jpeg">
```

```js
const input = document.querySelector("#tai-lieu-thu");

input.addEventListener("change", () => {
  const files = input.files;
  console.log("Số tệp đã chọn:", files.length);

  for (const file of files) {
    console.log({
      name: file.name,
      size: file.size,
      type: file.type,
      lastModified: file.lastModified
    });
  }
});
```

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `input.files` | `FileList` của các tệp hiện được chọn. |
| `files.length` | **Số lượng tệp** được chọn; bằng 0 khi chưa chọn. |
| `file.name` | Tên tệp, thường không bao gồm đường dẫn thư mục thực. |
| `file.size` | Kích thước tệp tính bằng **byte**. |
| `file.type` | Chuỗi MIME type mà trình duyệt báo, có thể rỗng hoặc không đáng tin cậy để xác thực. |
| `file.lastModified` | Thời điểm sửa gần nhất do môi trường cung cấp, không phải bằng chứng xác thực lịch sử tệp. |

`FileList` không phải một chuỗi và không phải một tệp duy nhất. Để chuyển thành mảng cho xử lý giao diện:

```js
const arr = Array.from(input.files);
console.log(arr.map((file) => file.name));
```

Không sử dụng `file.name`, `file.type` hoặc `file.lastModified` như bằng chứng tệp đáng tin. Những giá trị này chỉ hỗ trợ giao diện và dự đoán ban đầu.

### `input.value` không phải đường dẫn thật và không đọc được byte tệp

```js
console.log(input.value);
```

Với file input, `.value` có thể chứa một chuỗi như:

```text
C:\fakepath\bai-tap.pdf
```

Đây là **đường dẫn giả** mang tính tương thích, không phải đường dẫn thật đến tệp trên máy người dùng. Nó cũng không phải nội dung của tệp. Để làm việc với các tệp được chọn, dùng `input.files` và các API liên quan tới `File`, chứ không cố mở đường dẫn từ `value`.

Vì lý do bảo mật, ứng dụng **không được tùy ý điền một đường dẫn tệp có sẵn trên máy người dùng** để buộc trình duyệt gửi tệp mà họ không chủ động chọn. Gán một chuỗi không rỗng vào `input.value` không phải cách hợp lệ để chọn tệp. Khi muốn xóa lựa chọn, mã có thể dùng:

```js
input.value = "";
```

hoặc dùng `form.reset()` nếu muốn đặt lại toàn bộ điều khiển theo trạng thái mặc định. Hãy xác nhận với người dùng trước khi xóa lựa chọn đã mất công thực hiện.

### Chọn nhiều tệp và sự kiện `change`

Khi bộ chọn thay đổi lựa chọn, sự kiện `change` giúp cập nhật giao diện. Tuy nhiên, hành vi kích hoạt `change` khi chọn **lại đúng một tập tệp y hệt** có thể khác nhau; không thiết kế quy trình quan trọng chỉ dựa vào giả định rằng mỗi lần đóng bộ chọn đều có `change`.

## 9. `FormData`: xem những tệp sẽ tham gia biểu mẫu

Với một form có `id`:

```html
<form id="form-tai-lieu" action="/tai-len"
      method="post" enctype="multipart/form-data">
  <label for="cac-tep">Các tệp đính kèm</label>
  <input id="cac-tep" name="cac-tep"
         type="file" multiple>
  <button type="submit">Gửi tệp</button>
</form>
```

Mở DevTools Console để xem dữ liệu:

```js
const form = document.querySelector("#form-tai-lieu");
const data = new FormData(form);

for (const [name, value] of data.entries()) {
  if (value instanceof File) {
    console.log(name, value.name, value.size, value.type);
  } else {
    console.log(name, value);
  }
}
```

Nếu người dùng chọn hai tệp trong `cac-tep`, các mục có cùng tên xuất hiện riêng:

```js
const files = data.getAll("cac-tep");
console.log(files.map((item) => item.name));
```

`getAll()` lấy tất cả mục cùng tên. `get()` chỉ trả **mục đầu tiên** tương ứng nên có thể bỏ sót dữ liệu khi `multiple` được dùng.

**Lưu ý khi không chọn tệp:** như đã giải thích, `FormData` có thể chứa mục `File` rỗng tương ứng một file input không có lựa chọn. Vì vậy khi kiểm tra trạng thái lựa chọn thực tế của người dùng, ưu tiên `input.files.length`, không chỉ `data.has("cac-tep")` hoặc `getAll("cac-tep").length`.

`FormData(form)` không tự hiểu rằng một nút submit cụ thể đã được kích hoạt. Khi xử lý nút gửi có `name=value`, dùng sự kiện `submit` và `event.submitter` hoặc `FormData(form, submitter)` trong môi trường hỗ trợ nếu cần xây dựng chính xác dữ liệu của lần gửi. Chi tiết này độc lập với việc chọn tệp.

## 10. Kiểm tra dung lượng, số lượng và định dạng: phía trình duyệt chỉ là lớp hỗ trợ

Không có một thuộc tính HTML gốc chuẩn kiểu `maxsize="5000000"` để bảo đảm file input chỉ nhận tệp dưới 5 MB. `accept` không giới hạn dung lượng; `multiple` không quy định tối thiểu/tối đa bao nhiêu tệp; `maxlength` không giới hạn kích thước file.

Giả sử sản phẩm yêu cầu:

- Chọn tối đa **3 tệp**.
- Mỗi tệp tối đa **5 MiB**, tức `5 × 1024 × 1024 = 5.242.880 byte`.
- Chỉ nhận PDF hoặc PNG.

Hướng dẫn hiển thị trước bộ chọn:

```html
<label for="tep-minh-chung">Tệp minh chứng</label>
<p id="quy-tac-tep">
  Tối đa 3 tệp; mỗi tệp không quá 5 MiB.
  Định dạng PDF hoặc PNG.
</p>
<input id="tep-minh-chung"
       name="tep-minh-chung"
       type="file"
       multiple
       accept=".pdf,.png,application/pdf,image/png"
       aria-describedby="quy-tac-tep">
```

**MiB** khác **MB** trong một số cách công bố dung lượng: `5 MiB = 5 × 1.048.576 byte`, còn `5 MB` theo hệ thập phân thường là `5.000.000 byte`. Hãy công bố đơn vị nhất quán với cách chương trình kiểm tra.

Một lớp kiểm tra JavaScript có thể báo lỗi sớm khi người dùng thay đổi lựa chọn:

```html
<p id="loi-tep" hidden></p>
```

```js
const input = document.querySelector("#tep-minh-chung");
const loi = document.querySelector("#loi-tep");
const MAX_COUNT = 3;
const MAX_BYTES = 5 * 1024 * 1024;
const allowed = new Set(["application/pdf", "image/png"]);

function kiemTraTep() {
  const files = Array.from(input.files);
  const errors = [];

  if (files.length > MAX_COUNT) {
    errors.push("Chỉ được chọn tối đa 3 tệp.");
  }

  for (const file of files) {
    if (file.size > MAX_BYTES) {
      errors.push(file.name + ": vượt quá 5 MiB.");
    }
    if (!allowed.has(file.type)) {
      errors.push(file.name + ": định dạng không được hỗ trợ.");
    }
  }

  loi.textContent = errors.join(" ");
  loi.hidden = errors.length === 0;
  input.setCustomValidity(
    errors.length ? "Hãy kiểm tra lại các tệp đã chọn." : ""
  );
}

input.addEventListener("change", kiemTraTep);
```

Đây là **mã kiểm tra hỗ trợ người dùng**, không phải bộ xác thực định dạng đủ tin cậy:

1. `file.type` có thể rỗng dù tệp thật thuộc loại được cho phép; người dùng có thể nhận cảnh báo chưa chính xác. Có thể bổ sung thông báo hướng dẫn hoặc cơ chế kiểm tra phù hợp hơn theo sản phẩm.
2. `File.size` do trình duyệt cung cấp có ích để báo sớm, nhưng máy chủ vẫn phải đo kích thước tệp thực nhận.
3. `setCustomValidity` tạo trạng thái lỗi để constraint validation có thể chặn gửi trong trình duyệt. Khi không còn lỗi, **phải xóa bằng chuỗi rỗng**.
4. Nếu ứng dụng thay đổi lựa chọn bằng cơ chế khác, cần chạy lại kiểm tra; không dựa vào một sự kiện duy nhất trong mọi tình huống.
5. Khi JavaScript bị tắt, ví dụ không còn kiểm tra 3 tệp/5 MiB ở client. **Máy chủ là nơi bắt buộc thực thi mọi giới hạn**.

Trong một form hoàn chỉnh, nên gọi lại `kiemTraTep()` trong luồng gửi nâng cao khi cần, và liên kết đoạn lỗi với file input bằng `aria-describedby` hoặc cơ chế thông báo lỗi tương ứng. Không đặt `novalidate` cứng trong HTML chỉ để phụ thuộc vào script xử lý tệp; nếu script lỗi, người dùng cần giữ được kiểm tra `required` gốc.

## 11. Khả năng truy cập: tên trường, hướng dẫn và thông báo lỗi

Một bộ chọn tệp hoạt động được với chuột nhưng thiếu nhãn vẫn gây khó khăn cho người dùng trình đọc màn hình hoặc người chỉ dùng bàn phím.

Ví dụ:

```html
<label for="anh-bai-lam">Ảnh đính kèm bài làm (không bắt buộc)</label>
<p id="huong-dan-anh">
  Chọn tối đa 3 ảnh PNG hoặc JPEG, mỗi tệp dưới 5 MiB.
  Bạn có thể dùng nút chọn tệp của trình duyệt.
</p>
<input
  id="anh-bai-lam"
  name="anh-bai-lam"
  type="file"
  multiple
  accept=".png,.jpg,.jpeg,image/png,image/jpeg"
  aria-describedby="huong-dan-anh">
```

Điểm cần có:

- **`label` thật** mô tả vai trò điều khiển, nối bằng `for` và `id`.
- **Hướng dẫn nhìn thấy được** nêu định dạng, giới hạn số lượng/dung lượng và tính bắt buộc nếu có.
- `aria-describedby` cho phép công nghệ hỗ trợ liên hệ phần hướng dẫn với file input.
- **Nút gửi form** có tên rõ nghĩa như “Gửi bài và tệp đính kèm”, thay vì một biểu tượng đơn độc không có tên.
- Khi có lỗi, dùng **văn bản** gần điều khiển và `aria-invalid="true"` khi thích hợp; không chỉ đổi viền đỏ.

### Thông báo khi người dùng chọn tệp

Trình duyệt có thể hiển thị tên tệp hoặc số tệp được chọn, nhưng nội dung giao diện native khác nhau giữa các môi trường. Nếu thiết kế yêu cầu phản hồi rõ hơn, có thể thêm một danh sách bằng HTML và cập nhật bằng JavaScript:

```html
<label for="tep-danh-sach">Chọn tệp bài tập</label>
<input id="tep-danh-sach" type="file" name="bai-tap"
       multiple aria-describedby="mo-ta-tap-tep">
<p id="mo-ta-tap-tep">Có thể chọn nhiều tệp.</p>
<p id="trang-thai-tep">Chưa chọn tệp.</p>
<ul id="danh-sach-tep"></ul>
```

```js
const input = document.querySelector("#tep-danh-sach");
const status = document.querySelector("#trang-thai-tep");
const list = document.querySelector("#danh-sach-tep");

input.addEventListener("change", () => {
  const files = Array.from(input.files);
  status.textContent = files.length
    ? "Đã chọn " + files.length + " tệp."
    : "Chưa chọn tệp.";

  list.replaceChildren();
  for (const file of files) {
    const item = document.createElement("li");
    item.textContent = file.name;
    list.append(item);
  }
});
```

Vì tên tệp là dữ liệu không đáng tin, sử dụng **`textContent` thay vì ghép vào `innerHTML`**. Đừng dùng việc liệt kê tên tệp để khẳng định tải lên thành công; đó chỉ là **trạng thái đã chọn**.

Không nhất thiết đặt `role="alert"` cho mọi thay đổi tên tệp, vì có thể gây thông báo lặp với bộ chọn gốc. Hãy kiểm tra cách công nghệ hỗ trợ công bố số tệp đã chọn và chỉ bổ sung live region khi thực sự có ích.

### Khi kiểm tra phát hiện lỗi

```html
<label for="tep-bi-loi">Tệp minh chứng (bắt buộc)</label>
<p id="goi-y-loi-tep">Tệp PDF hoặc PNG, tối đa 5 MiB.</p>
<p id="thong-bao-loi-tep">
  Lỗi: Tệp đã chọn vượt quá giới hạn 5 MiB.
</p>
<input id="tep-bi-loi"
       name="minh-chung"
       type="file"
       accept=".pdf,.png"
       required
       aria-invalid="true"
       aria-describedby="goi-y-loi-tep thong-bao-loi-tep">
```

Mẫu này minh họa **trạng thái lỗi đã được xác minh**. Đừng gắn `aria-invalid="true"` ngay khi form vừa mở; khi người dùng đã chọn lại tệp hợp lệ, ứng dụng cần xóa hoặc cập nhật thông báo lỗi và thuộc tính này.

Với form nhiều trường, có thể thêm **tổng hợp lỗi** gần đầu form và liên kết tới `#tep-bi-loi`; phần tổng hợp giúp người dùng phát hiện còn lỗi ở đâu, nhưng không thay thế thông báo ngay cạnh file input.

## 12. Không thể điền lại tệp đã chọn sau khi gửi thất bại

Một đặc điểm bảo mật quan trọng của file input là ứng dụng không thể tự điền một **đường dẫn tệp thật bất kỳ** để buộc trình duyệt truy cập tệp của người dùng. Khi máy chủ trả về trang form mới sau lỗi, điều khiển tệp thường **không thể tự khôi phục lựa chọn cũ** bằng cách điền một `value` thông thường.

Giả sử người dùng điền tiêu đề và chọn PDF, sau đó gửi form nhưng nội dung tiêu đề bị từ chối:

1. Máy chủ có thể giữ lại **tiêu đề** đã nhập nếu không nhạy cảm, sau khi escape đúng.
2. Máy chủ cần báo **tại sao tiêu đề bị từ chối**.
3. Nếu tệp chưa được lưu ở trạng thái có kiểm soát, giao diện cần yêu cầu người dùng **chọn lại tệp**.
4. Nếu máy chủ đã lưu tệp tạm hợp lệ và chính sách cho phép tái sử dụng, ứng dụng có thể hiển thị **tên tệp đã nhận an toàn** và một cách xác nhận hoặc xóa tệp thông qua **mã tham chiếu do máy chủ cấp**, thay vì giả vờ đã điền file input.

Tuyệt đối không coi một trường hidden chứa tên tệp cũ là bằng chứng người dùng còn quyền sử dụng một tệp nào đó trên máy chủ. Mã tham chiếu tạm phải được gắn quyền, thời hạn, kiểm tra toàn vẹn và quy trình làm sạch thích hợp.

### Khi mạng chậm hoặc tải lên lỗi

Một số kết nối gửi dữ liệu rất chậm. Giao diện nên:

- Nói rõ **tệp đã chọn**, **đang gửi**, **đã nhận** và **đã lưu thành công** là các trạng thái khác nhau.
- Không tự báo thành công khi người dùng mới chỉ nhấn nút hoặc khi request chưa có phản hồi xác nhận.
- Có hướng dẫn thử lại khi lỗi mạng; tránh làm mất dữ liệu văn bản không nhạy cảm đã nhập.
- Không phát sinh nhiều yêu cầu tải lên trùng nếu người dùng nhấn nút liên tục; có thể vô hiệu hóa tạm thời nút gửi khi đang gửi **nếu có cơ chế mở lại khi thất bại**.
- Giữ thông tin quan trọng bằng chữ, không chỉ dùng một thanh tiến độ không có tên hoặc không có giá trị.

HTML form gốc không có thanh tiến độ tải lên chi tiết tự động cho ứng dụng. Nếu xây dựng tiến độ bằng JavaScript, nên phản ánh trạng thái bằng text và, khi có số liệu đáng tin, dùng phần tử `<progress>` hoặc mẫu truy cập được thích hợp; không tự nhận “100% đã lưu” chỉ vì client đã gửi xong các byte.

## 13. Bảo mật và quyền riêng tư khi nhận tệp

File upload là điểm nhận dữ liệu đáng chú ý vì người dùng gửi **nội dung có cấu trúc mà máy chủ có thể xử lý hoặc phân phối lại**. Những quy tắc tối thiểu cần đặt ở backend:

1. **Chỉ nhận loại tệp được cho phép:** không tin `accept`, `File.type`, phần mở rộng hay MIME header do client khai báo; kiểm tra cấu trúc/chữ ký tệp và cách giải mã theo chính sách.
2. **Kiểm tra dung lượng thực tế:** giới hạn kích thước từng tệp, tổng dung lượng request, số tệp và quota lưu trữ; từ chối an toàn khi vượt ngưỡng.
3. **Không tin tên tệp làm đường dẫn:** loại bỏ nguy cơ traversal như `../`, ký tự đặc biệt và trùng tên; cấp tên lưu trữ do máy chủ quản lý.
4. **Kiểm soát quyền:** xác thực người dùng khi cần, xác định ai được tải lên, xem, xóa hoặc tải xuống từng tệp.
5. **Bảo vệ tệp khi phân phối lại:** tránh phục vụ nội dung có thể chạy script hoặc tài nguyên nguy hiểm trong ngữ cảnh quyền cao; dùng `Content-Type`, `Content-Disposition` và chính sách bảo vệ phù hợp.
6. **Quét và xử lý tệp theo rủi ro:** với hệ thống tiếp nhận tệp không tin cậy, cân nhắc quét mã độc, giới hạn số trang/tài nguyên, giải nén an toàn, phân tích trong môi trường cách ly khi phù hợp.
7. **Giữ riêng tư:** chỉ yêu cầu loại tệp cần thiết, thông báo mục đích và thời gian lưu, bảo vệ tệp riêng tư, có quy trình xóa theo chính sách.
8. **Trả lỗi có thể sửa:** “Tệp vượt giới hạn 5 MiB” hoặc “Chỉ hỗ trợ PDF/PNG”, không tiết lộ đường dẫn máy chủ hay thông tin nhạy cảm trong stack trace.

Đối với ảnh chứa thông tin cá nhân, vị trí GPS có thể nằm trong metadata EXIF. Tùy mục tiêu ứng dụng, hãy có chính sách xử lý metadata và thông báo minh bạch cho người gửi.

Phản hồi máy chủ cần xác định rõ tệp nào thành công/tệp nào bị từ chối. **Không coi trạng thái HTTP thành công đơn giản là bằng chứng nội dung đã được xử lý đúng**, nếu ứng dụng còn bước quét hoặc xử lý bất đồng bộ; hãy công bố trạng thái trung thực theo quy trình thật.

## 14. Ví dụ trang HTML hoàn chỉnh: gửi nhiều tệp đính kèm

Đây là một trang HTML đơn giản có thể lưu thành `index.html` để thử **chọn tệp, gửi theo form gốc và kiểm tra khả năng truy cập**. Endpoint `/gui-phan-hoi` là ví dụ; muốn upload thật cần có backend hỗ trợ multipart, kiểm tra và trả phản hồi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi phản hồi kèm tệp</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    label {
      display: block;
      font-weight: 600;
      margin-block-start: 1rem;
    }

    textarea, input, button { font: inherit; }

    textarea, input[type="file"] {
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.5rem;
    }

    textarea {
      min-height: 8rem;
      resize: vertical;
      border: 1px solid #777;
    }

    button {
      margin-block-start: 1rem;
      padding: 0.7rem 1rem;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Gửi phản hồi và tệp minh chứng</h1>
    <p>
      Chúng tôi cần mô tả vấn đề và tệp minh chứng nếu có.
      Không gửi mật khẩu, mã truy cập hoặc dữ liệu bí mật.
    </p>
  </header>

  <main>
    <form id="mau-tai-len"
          action="/gui-phan-hoi"
          method="post"
          enctype="multipart/form-data">

      <label for="noi-dung">Mô tả vấn đề (bắt buộc)</label>
      <p id="goi-y-noi-dung">
        Nêu các bước đã thử và kết quả thực tế.
        Tối thiểu 20 đơn vị độ dài.
      </p>
      <textarea id="noi-dung"
                name="noi-dung"
                rows="6"
                required
                minlength="20"
                aria-describedby="goi-y-noi-dung"></textarea>

      <label for="minh-chung">Tệp minh chứng (không bắt buộc)</label>
      <p id="goi-y-minh-chung">
        Có thể chọn nhiều tệp PDF hoặc PNG.
        Tối đa 3 tệp, mỗi tệp không quá 5 MiB.
        Nếu không có tệp, vẫn có thể gửi phần mô tả.
      </p>
      <input id="minh-chung"
             name="minh-chung"
             type="file"
             multiple
             accept=".pdf,.png,application/pdf,image/png"
             aria-describedby="goi-y-minh-chung">

      <button type="submit">Gửi phản hồi</button>
    </form>

    <section aria-labelledby="luu-y">
      <h2 id="luu-y">Lưu ý khi gửi</h2>
      <p>
        Việc chọn tệp chưa đồng nghĩa với tải lên thành công.
        Máy chủ phải xác minh loại tệp, số lượng, dung lượng,
        quyền truy cập và trả kết quả tiếp nhận.
      </p>
    </section>
  </main>
</body>
</html>
```

### Đọc trang mẫu theo hành vi thực tế

1. `<label>`, `<p>` và `aria-describedby` giúp người dùng hiểu yêu cầu trước khi mở bộ chọn.
2. `multiple` cho phép chọn nhiều, `accept` gợi ý PDF/PNG; **không có kiểm tra HTML gốc về số lượng tối đa 3 hoặc 5 MiB**, nên quy tắc ấy mới chỉ là hướng dẫn nếu chưa có server hoặc script.
3. `method="post"` và `enctype="multipart/form-data"` chuẩn bị việc truyền byte tệp khi người dùng gửi.
4. `name="minh-chung"` giữ cùng tên trường cho nhiều tệp; máy chủ cần nhận được danh sách tương ứng.
5. `textarea required minlength` giúp kiểm tra mô tả cơ bản; endpoint phải kiểm tra lại dữ liệu và tệp.
6. Không có JavaScript, người dùng vẫn chọn tệp, nhập mô tả và bấm nút gửi bằng HTML gốc.
7. Nếu CSS không tải, cấu trúc nhãn, hướng dẫn và nút vẫn tồn tại; nếu mạng không hoạt động, người dùng không nên được thông báo sai rằng tệp đã được lưu.

Nếu sản phẩm yêu cầu bảo đảm giới hạn 3 tệp/5 MiB **trước** khi gửi, có thể thêm mã kiểm tra từ phần 10. Nhưng **không đánh dấu form đã an toàn chỉ nhờ mã JavaScript**.

## 15. Những lỗi thường gặp và cách sửa

| Lỗi hoặc hiểu nhầm | Vì sao chưa đúng | Cách sửa |
| --- | --- | --- |
| Chọn tệp xong coi như đã nộp thành công | Chỉ có danh sách tệp ở client, chưa chắc máy chủ nhận. | Phân biệt trạng thái đã chọn, đang gửi, đã lưu. |
| Quên `name` trên file input | Trường không có tên dữ liệu để gửi. | Thêm `name` và kiểm tra backend đọc đúng tên. |
| Dùng `id` thay cho `name` | `id` chỉ phục vụ DOM/nhãn, không tạo tên mục dữ liệu. | Khai báo cả hai theo nhu cầu. |
| Quên `enctype="multipart/form-data"` | Yêu cầu thông thường không mang nội dung tệp như mong muốn. | Dùng POST và multipart cho form tải lên. |
| Dùng GET để upload tệp | GET không phải cơ chế tải byte tệp theo form thông thường. | Dùng POST multipart. |
| Viết `multiple="false"` để chỉ chọn một tệp | Thuộc tính boolean vẫn được bật. | Bỏ hẳn `multiple`. |
| Nghĩ `multiple required` bắt chọn ít nhất hai | `required` chỉ cần có lựa chọn khi áp dụng. | Kiểm tra số lượng riêng ở client/server. |
| Nghĩ `accept=".pdf"` bảo đảm tệp là PDF thật | Bộ chọn chỉ nhận gợi ý, tên tệp có thể giả mạo. | Kiểm tra cấu trúc và chính sách ở máy chủ. |
| Nghĩ `maxlength="5000000"` giới hạn tệp 5 MB | `maxlength` dành cho văn bản hỗ trợ, không phải byte tệp. | Đọc `File.size` để báo sớm và kiểm tra thực ở backend. |
| Dùng `input.value` để tìm đường dẫn thật | Trình duyệt có thể trả `C:\fakepath\...`; không phải vị trí thật. | Dùng `input.files` và API `File`. |
| Dùng `FormData.get()` để lấy mọi tệp `multiple` | Chỉ lấy mục đầu tiên. | Dùng `getAll()` hoặc lặp `entries()`. |
| Coi `FormData.has(name)` là chắc chắn có tệp đã chọn | Input file rỗng có thể vẫn tạo mục File rỗng. | Dùng `input.files.length` hoặc kiểm tra file multipart hợp lệ ở server. |
| Dùng `innerHTML` để liệt kê tên tệp | Tên tệp không đáng tin, có thể tạo nội dung HTML không mong muốn. | Dùng `textContent`. |
| Cố điền lại `input.value` bằng đường dẫn sau lỗi | Không thể tự chọn tùy ý tệp trên máy người dùng theo cách này. | Yêu cầu chọn lại hoặc dùng mã tham chiếu tệp đã lưu phía server. |
| Tự đặt `Content-Type: multipart/form-data` khi `fetch(FormData)` | Có thể thiếu boundary, làm máy chủ không phân tích được. | Để trình duyệt đặt header phù hợp. |
| Chỉ hiện lỗi bằng viền đỏ | Người dùng không biết điều kiện cần sửa, công nghệ hỗ trợ khó tiếp cận. | Hiện thông điệp văn bản gần trường và liên kết mô tả. |

## 16. Kiểm thử trong trình duyệt và DevTools

Một quy trình kiểm tra tối thiểu:

1. Mở trang, quan sát nhãn và hướng dẫn trước khi chọn tệp.
2. Dùng **Tab**, **Enter** hoặc **Space** theo điều khiển/hệ điều hành để mở bộ chọn; thử thao tác không dùng chuột.
3. Chọn một tệp; quan sát trạng thái native và thử `input.files.length`.
4. Với `multiple`, chọn hai tệp, kiểm tra cả hai xuất hiện qua `FileList` hoặc `FormData.getAll()`.
5. Bỏ chọn hết tệp rồi thử với `required`; xem native validation có chặn gửi không.
6. Thử tệp có phần mở rộng không khớp `accept` nếu bộ chọn cho phép; xác nhận ứng dụng **không** giả định file đã an toàn.
7. Thử một tệp 0 byte để phân biệt với trường hợp không chọn tệp.
8. Nếu có endpoint thử, trong Network kiểm tra request **POST**, `Content-Type: multipart/form-data; boundary=...`, tên các phần và trạng thái trả về.
9. Kiểm tra giới hạn thực tế của máy chủ với tệp quá lớn, quá nhiều tệp hoặc kiểu không được phép (chỉ trong môi trường thử có quyền).
10. Làm chậm mạng, ngắt kết nối trong lúc gửi và kiểm tra thông báo trạng thái/lỗi.
11. Tắt CSS và JavaScript: nhãn, hướng dẫn, nút gửi và validation cơ bản còn hoạt động không?
12. Thử trình đọc màn hình: tên điều khiển, hướng dẫn, trạng thái được chọn và thông báo lỗi có rõ ràng không?

### Mẫu lệnh quan sát

Với trang HTML hoàn chỉnh của bài:

```js
const input = document.querySelector("#minh-chung");
const form = document.querySelector("#mau-tai-len");

console.log("Tệp được chọn:", input.files.length);
console.table(
  Array.from(input.files).map((file) => ({
    name: file.name,
    bytes: file.size,
    type: file.type || "(không xác định)"
  }))
);

const data = new FormData(form);
console.log("Số mục cùng tên:", data.getAll("minh-chung").length);
```

Nếu chưa chọn tệp, **dòng cuối không phải bằng chứng chắc chắn đã chọn hay chưa**, như đã giải thích ở phần 5 và 9. Hãy nhìn `input.files.length` và kiểm tra dữ liệu thực khi cần.

Khi Network không cho thấy request nào vì `required` hoặc các điều kiện khác chưa hợp lệ, đó có thể là **hành vi chặn gửi đúng của trình duyệt**. Khi đã có request nhưng backend trả lỗi, phải phân biệt đó là vấn đề mạng, phân tích multipart, giới hạn dung lượng hay xác minh nội dung tệp.

## 17. Bài tập thực hành

### Bài 1: Tạo bộ chọn một tệp

Viết form có nhãn “Bài tập PDF (bắt buộc)”, file input chỉ cho chọn một tệp, gợi ý định dạng PDF, có `name="bai-tap"` và nút “Nộp bài”. Chọn phương thức và `enctype` phù hợp. Giải thích cần có gì ở phía máy chủ.

### Bài 2: `multiple` và dữ liệu cùng tên

```html
<input type="file" name="anh" accept="image/*" multiple>
```

Người dùng chọn `mot.png`, `hai.jpg` và `ba.webp`. Hãy dự đoán số mục tên `anh` trong dữ liệu biểu mẫu và giải thích vì sao `FormData.get("anh")` không đủ để xem toàn bộ.

### Bài 3: Sự khác biệt giữa `accept` và xác minh tệp

Một form có `accept=".pdf,application/pdf"`. Người dùng đổi tên một tệp văn bản thành `tai-lieu.pdf` và bộ chọn cho phép chọn tệp ấy. Hãy giải thích vì sao máy chủ vẫn phải kiểm tra nội dung và không được tin phần mở rộng.

### Bài 4: `required` và tệp rỗng

Một file input có `multiple required`. So sánh:

1. Không chọn tệp.
2. Chọn một tệp `rong.txt` có kích thước 0 byte.
3. Chọn hai tệp ảnh có nội dung.

Trường hợp nào thỏa `required` theo số lượng lựa chọn? Trường hợp nào vẫn có thể bị máy chủ từ chối theo chính sách?

### Bài 5: Tính giới hạn dung lượng

Quy định tệp tối đa `8 MiB`. Hãy tính số byte và viết điều kiện JavaScript dùng `file.size` để phát hiện tệp vượt giới hạn. Nêu nơi bắt buộc phải kiểm tra lại.

### Bài 6: Sửa form tải lên

```html
<form action="/gui" method="get">
  <input id="tep" type="file"
         accept=".png" multiple="false" maxlength="5000000">
  <button>Gửi</button>
</form>
```

Hãy chỉ ra các vấn đề về phương thức, `enctype`, `name`, lựa chọn một/nhiều tệp, giới hạn kích thước và nhãn. Viết đoạn HTML sửa đúng mục tiêu: một ảnh PNG, không bắt buộc.

### Bài 7: Kiểm thử với `FormData`

Cho form có `input type=file name="teps" multiple`. Người dùng đã chọn hai tệp. Hãy viết JavaScript đọc tên và kích thước từng `File` bằng hai cách: qua `input.files` và qua `new FormData(form).getAll("teps")`. Nêu điểm cần cẩn thận nếu chưa chọn tệp.

### Bài 8: Trả lỗi sau khi người dùng đã chọn tệp

Người dùng chọn một PDF và nhập mô tả, gửi lên máy chủ nhưng tiêu đề bị từ chối. Tại sao ứng dụng không nên tự điền `input type=file` bằng đường dẫn cũ? Hãy đề xuất cách trả lỗi, giữ dữ liệu không nhạy cảm và xử lý việc chọn lại hoặc tham chiếu tệp tạm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Ví dụ:

```html
<form action="/nop-bai" method="post"
      enctype="multipart/form-data">
  <label for="bai-tap">Bài tập PDF (bắt buộc)</label>
  <input id="bai-tap" name="bai-tap"
         type="file" accept=".pdf,application/pdf" required>
  <button type="submit">Nộp bài</button>
</form>
```

Máy chủ phải có endpoint `/nop-bai`, kiểm tra file PDF thực, dung lượng, quyền nộp, trạng thái lưu và trả phản hồi.

**Bài 2:** Có ba mục `anh`, mỗi mục chứa một `File` tương ứng. Dùng `getAll("anh")` để lấy tất cả; `get("anh")` chỉ lấy mục đầu.

**Bài 3:** `accept` chỉ gợi ý cho bộ chọn; đổi phần mở rộng không đổi dữ liệu của tệp. Backend cần kiểm tra cấu trúc PDF thực, dung lượng và chính sách an toàn.

**Bài 4:** (1) không thỏa `required`; (2) và (3) có lựa chọn nên có thể thỏa ràng buộc này. Tuy nhiên, (2) là tệp 0 byte và (3) có hai tệp nên cả hai vẫn cần kiểm tra loại, số lượng, dung lượng hoặc yêu cầu nội dung của máy chủ.

**Bài 5:** `8 × 1024 × 1024 = 8.388.608 byte`. Ví dụ:

```js
const MAX_BYTES = 8 * 1024 * 1024;
if (file.size > MAX_BYTES) {
  console.log("Tệp vượt quá giới hạn 8 MiB.");
}
```

Máy chủ phải đo và áp dụng lại giới hạn với dữ liệu thực nhận.

**Bài 6:** Form cần POST multipart, file input cần `name` và `label`; `multiple="false"` vẫn bật multiple; `maxlength` không giới hạn byte. Ví dụ:

```html
<form action="/gui" method="post"
      enctype="multipart/form-data">
  <label for="tep">Ảnh PNG (không bắt buộc)</label>
  <input id="tep" name="tep" type="file"
         accept=".png,image/png">
  <button type="submit">Gửi</button>
</form>
```

Giới hạn dung lượng cần được thông báo và kiểm tra tại máy chủ; JavaScript có thể giúp báo sớm.

**Bài 7:** Ví dụ:

```js
const input = document.querySelector('input[name="teps"]');
const form = input.form;

for (const file of input.files) {
  console.log(file.name, file.size);
}

for (const file of new FormData(form).getAll("teps")) {
  if (file instanceof File) console.log(file.name, file.size);
}
```

Nếu chưa chọn tệp, ưu tiên `input.files.length` để xác định số tệp thực sự được chọn, vì FormData có thể có một mục File rỗng.

**Bài 8:** Trình duyệt không cho tự điền đường dẫn file thực tùy ý do giới hạn bảo mật và quyền riêng tư. Cần thông báo lỗi tiêu đề gần trường và ở tổng hợp nếu phù hợp; giữ mô tả/tiêu đề không nhạy cảm sau khi escape, cho chọn lại file nếu chưa lưu, hoặc hiển thị tệp tạm đã nhận qua một tham chiếu có kiểm soát ở máy chủ.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)): phần tử file input, `multiple`, `accept`, danh sách tệp và quy tắc chọn tệp.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): quy tắc dựng dữ liệu biểu mẫu.
- [MDN — `<input type="file">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file): ví dụ và thuộc tính của file input.
- [MDN — `FileList`](https://developer.mozilla.org/en-US/docs/Web/API/FileList): danh sách tệp được chọn.
- [MDN — `File`](https://developer.mozilla.org/en-US/docs/Web/API/File): metadata và dữ liệu tệp trong trình duyệt.
- [MDN — `FormData`](https://developer.mozilla.org/en-US/docs/Web/API/FormData): cách xây dựng danh sách mục dữ liệu, `getAll` và gửi multipart.
- [W3C WAI — Forms](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và thông báo lỗi có thể tiếp cận.

## Ghi nhớ

- **`<input type="file">` cho người dùng chọn tệp**; thao tác chọn không có nghĩa tệp đã được tải lên hoặc lưu thành công.
- **`multiple` cho phép chọn nhiều tệp**, có thể tạo nhiều mục `name` giống nhau; nó không tự đặt số lượng tối thiểu/tối đa.
- **`accept` chỉ gợi ý định dạng**, không xác minh loại tệp thật. Mọi giới hạn số lượng, kích thước, cấu trúc và quyền phải được kiểm tra ở máy chủ.
- **Form tải lên dùng `method="post"` và `enctype="multipart/form-data"`** với `name` rõ ràng; để trình duyệt xử lý boundary.
- **`input.files` và `FileList`** cho biết tệp thực sự được chọn; `FormData.getAll()` có thể đọc nhiều mục cùng tên, nhưng phải cẩn thận với mục File rỗng khi chưa chọn tệp.
- **`required` yêu cầu có lựa chọn**, `disabled` loại điều khiển khỏi dữ liệu gửi, và `readonly` không dùng để khóa bộ chọn file như trường văn bản.
- Nhãn, hướng dẫn, thông báo lỗi và trạng thái gửi cần có bằng chữ và ngữ nghĩa HTML; không phụ thuộc hoàn toàn vào CSS, JavaScript hoặc thanh tiến độ.

Một biểu mẫu tải tệp tốt trong **WEB_HTML** không chỉ mở được hộp chọn file: nó giúp người dùng **biết phải chọn gì, giới hạn ra sao, tệp nào đã được chọn và khi nào hệ thống thật sự nhận thành công**. Khi cấu trúc HTML đúng ngữ nghĩa và backend xác minh đáng tin cậy, quy trình tải lên vẫn dễ hiểu và sử dụng được ngay cả trong điều kiện mạng chậm hoặc một tài nguyên gặp lỗi.
