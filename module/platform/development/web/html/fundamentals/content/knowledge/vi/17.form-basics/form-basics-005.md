# `label`, `for`, `id` và tạo tên truy cập cho điều khiển

Trong chương **Nền tảng biểu mẫu** của **WEB_HTML**, biểu mẫu không chỉ cần ô nhập và nút gửi: người dùng phải biết **mỗi điều khiển dùng để nhập hoặc lựa chọn thông tin gì**. Nhãn nhìn thấy được giúp người đọc hiểu biểu mẫu; **tên truy cập** (*accessible name*) giúp công nghệ hỗ trợ như trình đọc màn hình nhận diện điều khiển. HTML cung cấp phần tử `<label>` cùng cặp thuộc tính `for` và `id` để tạo mối liên hệ này một cách trực tiếp, bền vững.

Việc đặt nhãn đúng còn giúp người dùng nhấp vào chữ nhãn để focus ô nhập hoặc chọn checkbox/radio. Khi CSS, JavaScript hoặc mạng hoạt động không ổn định, ngữ nghĩa HTML vẫn tồn tại trong DOM; người dùng vẫn có thể hiểu, điền và gửi biểu mẫu cơ bản nếu máy chủ hỗ trợ. Bài này tập trung vào **liên kết nhãn với điều khiển** và các phương án đặt tên truy cập theo mục đích, thay vì chỉ thiết kế một biểu mẫu đẹp mắt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mối quan hệ giữa `<label>`, `for` và `id`.
- Tạo tên truy cập rõ nghĩa cho `<input>`, `<select>`, `<textarea>`, checkbox và radio.
- Phân biệt `id` với `name` và `placeholder`; tránh coi chúng là các cách đặt nhãn tương đương.
- Dùng `<fieldset>`/`<legend>` để đặt tên cho nhóm điều khiển có liên quan.
- Biết khi nào cân nhắc `aria-label`, `aria-labelledby` và `aria-describedby`.
- Kiểm tra quan hệ label/control, focus bàn phím, tên truy cập và thông báo lỗi bằng Developer Tools.

## 2. Nguyên tắc: điều khiển phải có tên dễ hiểu

Khi gặp một ô nhập, người dùng cần trả lời được câu hỏi: **“Tôi cần điền gì vào đây?”**. Với người nhìn thấy trang, câu trả lời thường nằm trong dòng chữ “Họ và tên”, “Địa chỉ email” hoặc “Ghi chú”. Với trình đọc màn hình, dòng chữ đó cần có quan hệ ngữ nghĩa với điều khiển để có thể được đọc cùng điều khiển khi nó nhận focus.

Một ví dụ ngắn:

```html
<form action="/dang-ky" method="post">
  <label for="email">Địa chỉ email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi đăng ký</button>
</form>
```

Điểm quan trọng:

1. `<label>` chứa **chữ nhãn nhìn thấy**: “Địa chỉ email”.
2. `for="email"` trên label chỉ tới phần tử có `id="email"`.
3. `<input>` trở thành **điều khiển được gắn nhãn**, không chỉ là một ô trống.
4. `name="email"` dùng làm **tên trường khi gửi dữ liệu**; nó không thay cho nhãn.
5. `type="email"` biểu thị kiểu dữ liệu mong đợi và có thể hỗ trợ kiểm tra định dạng; nó không tự giải thích ý nghĩa kinh doanh của trường.
6. `required` đánh dấu trường bắt buộc, nhưng không thay cho tên điều khiển hoặc hướng dẫn nhập.

Khi người dùng nhấp vào chữ “Địa chỉ email”, trình duyệt thường focus ô nhập tương ứng. Đối với checkbox hoặc radio, thao tác nhấp lên nhãn cũng có thể kích hoạt lựa chọn. Vùng có thể nhấp lớn hơn giúp tương tác thuận tiện hơn, đặc biệt trên thiết bị cảm ứng.

## 3. Liên kết tường minh bằng `for` và `id`

Cách phổ biến và dễ bảo trì nhất là đặt `for` trên `<label>` bằng đúng giá trị `id` của điều khiển:

```html
<label for="ho-ten">Họ và tên</label>
<input id="ho-ten" name="fullName" type="text">

<label for="so-dien-thoai">Số điện thoại</label>
<input id="so-dien-thoai" name="phone" type="tel">
```

Với cú pháp này:

- Giá trị của `for` và `id` phải **khớp chính xác**, kể cả chữ hoa/chữ thường.
- `id` phải **duy nhất trong tài liệu**; không dùng cùng một id cho hai ô nhập khác nhau.
- Label phải tham chiếu đến một **điều khiển cho phép gắn nhãn** (*labelable element*) phù hợp; không trỏ đến một `<div>` trang trí chỉ vì div có id.
- Nhãn có thể đứng trước hoặc sau điều khiển trong HTML, miễn quan hệ được xác định đúng; tuy nhiên bố cục nên nhất quán và dễ đọc.

### 3.1. Vì sao `id` phải duy nhất?

Một biểu mẫu có hai điều khiển cùng `id` dễ gây lỗi:

```html
<!-- Sai: hai input có cùng id -->
<label for="thong-tin">Họ tên</label>
<input id="thong-tin" name="hoTen">

<label for="thong-tin">Email</label>
<input id="thong-tin" name="email">
```

Hai label cùng trỏ đến một giá trị `id` nhưng không thể xác định **một-một** hai ô như mong đợi. Trình duyệt có thể liên kết chúng với phần tử phù hợp đầu tiên, trong khi ô còn lại không nhận được tên đúng; mã chọn DOM bằng `getElementById` cũng dễ trả kết quả không như dự tính.

Sửa lại:

```html
<label for="ho-ten">Họ tên</label>
<input id="ho-ten" name="hoTen">

<label for="email-dang-ky">Email</label>
<input id="email-dang-ky" name="email" type="email">
```

Khi biểu mẫu gồm nhiều thành phần được tái sử dụng, hãy tạo id riêng cho **mỗi bản sao**. Không sao chép cùng một chuỗi id cho hàng loạt trường rồi kỳ vọng các nhãn vẫn hoạt động đúng.

### 3.2. `id`, `name` và `placeholder` khác nhau ra sao?

| Thuộc tính | Vai trò | Ví dụ |
|---|---|---|
| `id` | Định danh phần tử trong tài liệu; dùng cho `for`, CSS, fragment và API DOM. | `id="email"` |
| `name` | Xác định tên trường để thu thập/gửi dữ liệu biểu mẫu khi điều khiển đủ điều kiện. | `name="contact_email"` |
| `placeholder` | Gợi ý ngắn bên trong ô nhập khi phù hợp; thường biến mất khi nhập. | `placeholder="ten@vidu.vn"` |
| `type` | Khai báo loại điều khiển hoặc kiểu dữ liệu mong đợi. | `type="email"` |
| `autocomplete` | Gợi ý mục đích dữ liệu cho tính năng tự điền. | `autocomplete="email"` |

Ví dụ có đủ các thuộc tính:

```html
<label for="email-lien-he">Email liên hệ</label>
<input
  id="email-lien-he"
  name="contact_email"
  type="email"
  autocomplete="email"
  placeholder="ten@vidu.vn"
  required>
```

Ở đây, nhãn vẫn là “Email liên hệ” ngay cả khi `name` khác `id`. Tên trường gửi đi là `contact_email`, còn văn bản gợi ý nhập là `ten@vidu.vn`.

**Không dùng `placeholder` làm nhãn duy nhất.** Placeholder có thể biến mất khi người dùng bắt đầu nhập, độ tương phản có thể thấp, và nó không tạo một nhãn nhìn thấy ổn định cho việc xem lại dữ liệu. Một số trình duyệt/công nghệ hỗ trợ có thể dùng placeholder làm tên dự phòng trong vài tình huống, nhưng đó không phải thiết kế nhãn nên dựa vào.

## 4. Nhãn bao trực tiếp điều khiển: liên kết ngầm định

Ngoài cách dùng `for`/`id`, HTML cho phép đặt một điều khiển cho phép gắn nhãn **bên trong** phần tử `<label>`:

```html
<label>
  Họ và tên
  <input name="fullName" type="text">
</label>

<label>
  <input name="receiveNews" type="checkbox">
  Nhận bản tin hằng tháng
</label>
```

Đây là **liên kết ngầm định** (*implicit association*): label chứa điều khiển nên không cần `for` để liên kết chúng. Tuy nhiên, cách liên kết tường minh thường thuận tiện hơn khi label và input phải nằm ở những vùng HTML khác nhau hoặc khi hệ thống sinh giao diện theo thành phần.

### 4.1. Không đặt hai điều khiển trong một label

```html
<!-- Không phù hợp: một label chứa hai điều khiển nhập -->
<label>
  Họ tên và email
  <input name="fullName">
  <input name="email" type="email">
</label>
```

Một label không nên chứa nhiều điều khiển được gắn nhãn. Hãy tạo **một label riêng cho mỗi ô**, hoặc dùng một nhóm điều khiển có `<fieldset>`/`<legend>` khi chúng phục vụ cùng một câu hỏi:

```html
<label for="ho-ten">Họ và tên</label>
<input id="ho-ten" name="fullName">

<label for="email">Email</label>
<input id="email" name="email" type="email">
```

Đừng đặt các thành phần tương tác không liên quan, chẳng hạn liên kết điều hướng hoặc nút khác, **bên trong label** chỉ để tạo bố cục: nhấp vào nhãn có cơ chế kích hoạt riêng và những tương tác lồng như vậy dễ gây nhầm lẫn.

### 4.2. Có thể có nhiều nhãn cho một điều khiển?

HTML cho phép **nhiều label trỏ đến cùng một điều khiển** trong một số trường hợp, nhưng người dùng có thể nghe tên được ghép từ các nhãn và kết quả khó đoán nếu nội dung lặp thừa. Với biểu mẫu thông thường, chọn **một nhãn chính rõ ràng**, còn hướng dẫn dài hoặc lời giải thích lỗi nên dùng mô tả riêng qua `aria-describedby` nếu cần.

## 5. Ví dụ theo từng loại điều khiển

### 5.1. Ô nhập một dòng và ô nhập nhiều dòng

```html
<div>
  <label for="tieu-de">Tiêu đề bài viết</label>
  <input id="tieu-de" name="title" type="text" required>
</div>

<div>
  <label for="noi-dung">Nội dung bài viết</label>
  <textarea id="noi-dung" name="body" rows="5"></textarea>
</div>
```

`<textarea>` cũng là điều khiển có thể gắn nhãn: dùng `for` và `id` như với `<input>`. Không phải vì textarea hiển thị nhiều dòng mà cần một cơ chế đặt tên riêng.

### 5.2. Danh sách lựa chọn `<select>`

```html
<label for="chu-de">Chủ đề cần hỗ trợ</label>
<select id="chu-de" name="topic" required>
  <option value="">-- Chọn chủ đề --</option>
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="forms">Biểu mẫu</option>
</select>
```

Nhãn “Chủ đề cần hỗ trợ” cho biết **trường đang yêu cầu gì**. Văn bản trong `<option>` là các lựa chọn của trường, **không phải nhãn thay thế** cho select.

### 5.3. Checkbox: nhãn giúp tăng vùng kích hoạt

```html
<input id="nhan-ban-tin" name="newsletter" type="checkbox" value="yes">
<label for="nhan-ban-tin">Tôi muốn nhận bản tin cập nhật khóa học</label>
```

Khi nhấp vào câu “Tôi muốn nhận bản tin…”, trình duyệt có thể thay đổi trạng thái checkbox. Điều này hữu ích trên màn hình cảm ứng hoặc khi ô vuông rất nhỏ.

Không dùng chỉ một ký hiệu “✓” làm nhãn. Người dùng cần biết **chọn ô này có ý nghĩa gì**, không chỉ biết nó là một checkbox.

### 5.4. Radio: mỗi lựa chọn có nhãn riêng

```html
<fieldset>
  <legend>Hình thức học mong muốn</legend>

  <div>
    <input id="hoc-truc-tiep" name="studyMode" type="radio" value="offline">
    <label for="hoc-truc-tiep">Học trực tiếp</label>
  </div>

  <div>
    <input id="hoc-truc-tuyen" name="studyMode" type="radio" value="online">
    <label for="hoc-truc-tuyen">Học trực tuyến</label>
  </div>
</fieldset>
```

Hai radio dùng chung `name="studyMode"` để thuộc **cùng một nhóm lựa chọn loại trừ nhau**, nhưng có `id` khác nhau để gắn với **hai label riêng**. `<legend>` mô tả câu hỏi chung. Nếu chỉ có các nhãn “Trực tiếp” và “Trực tuyến” mà thiếu ngữ cảnh, người dùng có thể không biết đang chọn kiểu học, kiểu kiểm tra hay kiểu liên hệ.

### 5.5. Điều khiển tải tệp

```html
<label for="tep-dinh-kem">Tệp đính kèm (PDF hoặc ảnh)</label>
<input
  id="tep-dinh-kem"
  name="attachment"
  type="file"
  accept=".pdf,image/*">
```

`accept` gợi ý loại tệp được chấp nhận trong giao diện chọn tệp, nhưng không phải cơ chế bảo mật; máy chủ vẫn phải kiểm tra loại, kích thước và tính hợp lệ của tệp nhận được.

### 5.6. Nút cần tên hành động, không cần label gượng ép

```html
<button type="submit">Gửi yêu cầu hỗ trợ</button>
<button type="reset">Nhập lại</button>
```

Với `<button>` chứa chữ, văn bản trong nút thường đã tạo **tên truy cập**. Không cần thêm `<label for="...">` như với ô nhập. Tương tự, `<input type="submit" value="Gửi yêu cầu">` dùng `value` để đặt nhãn nút. Dùng đúng loại `type` để tránh gửi form ngoài ý muốn.

`<input type="hidden">` không phải ô nhập tương tác cho người dùng và không được gắn nhãn theo cách thông thường. Trường ẩn cũng **không phải** nơi đặt thông tin mà người dùng cần đọc để hiểu biểu mẫu.

## 6. Tên truy cập, mô tả và nhóm điều khiển: ba tầng khác nhau

Một giao diện biểu mẫu dễ hiểu thường có ba tầng thông tin:

| Tầng | Trả lời câu hỏi | HTML thường dùng |
|---|---|---|
| **Tên điều khiển** (*accessible name*) | “Đây là trường gì?” | `<label for="...">`, văn bản trong `<button>`, đôi khi `aria-label` hoặc `aria-labelledby`. |
| **Mô tả bổ sung** (*accessible description*) | “Tôi cần nhập theo quy tắc nào?” | Văn bản giúp đỡ liên kết bằng `aria-describedby`. |
| **Tên nhóm** | “Những lựa chọn này trả lời câu hỏi nào?” | `<fieldset>` và `<legend>`. |

Ví dụ nhãn + hướng dẫn:

```html
<label for="mat-khau">Mật khẩu</label>
<input
  id="mat-khau"
  name="password"
  type="password"
  minlength="12"
  autocomplete="new-password"
  aria-describedby="goi-y-mat-khau"
  required>
<p id="goi-y-mat-khau">
  Dùng ít nhất 12 ký tự. Không sử dụng lại mật khẩu ở dịch vụ khác.
</p>
```

Ở đây:

- Tên điều khiển: **“Mật khẩu”** từ `<label>`.
- Mô tả bổ sung: hướng dẫn từ `<p id="goi-y-mat-khau">` thông qua `aria-describedby`.
- `minlength="12"` hỗ trợ kiểm tra độ dài ở trình duyệt; máy chủ vẫn phải thực hiện kiểm tra riêng.

Không cần nhét toàn bộ câu hướng dẫn vào label. Chia tên và mô tả hợp lý giúp tên điều khiển ngắn và nhất quán, còn thông tin chi tiết vẫn được công nghệ hỗ trợ liên hệ.

### 6.1. `aria-labelledby` dùng khi tên đã xuất hiện ở chỗ khác

Đôi khi một phần tử có chữ hiển thị đóng vai trò tiêu đề cho điều khiển nhưng cấu trúc không thuận lợi để dùng `<label>`. `aria-labelledby` có thể tham chiếu tới **id của một hoặc nhiều phần tử chứa văn bản** để tạo tên truy cập, khi phần tử đích hỗ trợ quy tắc đặt tên đó.

Ví dụ minh họa:

```html
<p id="tim-kiem-nhan">Tìm trong tài liệu HTML</p>
<input
  id="o-tim-kiem"
  name="q"
  type="search"
  aria-labelledby="tim-kiem-nhan">
```

Cách này có thể tạo tên truy cập từ dòng chữ bên ngoài, nhưng **với ô nhập thông thường, label tường minh vẫn nên là lựa chọn đầu tiên** vì nó còn hỗ trợ cơ chế nhấp vào nhãn để focus trường. Dùng ARIA khi có lý do cấu trúc cụ thể, không phải chỉ vì cú pháp có vẻ ngắn hơn.

### 6.2. `aria-label` cho điều khiển không có nhãn nhìn thấy?

Ví dụ một nút chỉ hiển thị biểu tượng đóng:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <span aria-hidden="true">×</span>
</button>
```

Ở đây `aria-label` tạo **tên hành động** mà biểu tượng “×” không thể diễn đạt đủ rõ cho mọi người dùng. Nút này vẫn cần logic đóng hộp thoại; `aria-label` **chỉ đặt tên, không tạo hành vi**.

Với ô nhập thông thường, không nên mặc định thay nhãn nhìn thấy bằng `aria-label`: người sử dụng điều khiển bằng giọng nói, người cần đọc hướng dẫn tại chỗ và người có khó khăn về ghi nhớ có thể cần chữ nhãn thật trên màn hình.

### 6.3. Thứ tự ưu tiên khi có nhiều tên

Trong các cơ chế tính accessible name, `aria-labelledby` và `aria-label` có thể được ưu tiên hơn nguồn nhãn HTML ở những trường hợp phù hợp. Vì thế, những tên **mâu thuẫn** sẽ gây khó hiểu:

```html
<!-- Nên tránh: tên thấy trên trang khác với tên từ ARIA -->
<label for="ho-ten">Họ và tên</label>
<input id="ho-ten" name="fullName" aria-label="Địa chỉ email">
```

Không cố dùng nhiều cơ chế đặt tên cho “chắc chắn hơn”. Hãy dùng nhãn HTML đúng quan hệ, thêm mô tả khi cần, và kiểm tra **accessible name thực tế** trong Developer Tools. ARIA có thể thay đổi cách công nghệ hỗ trợ gọi điều khiển nhưng không tự sửa cấu trúc form sai.

## 7. Lỗi nhập, trường bắt buộc và thông báo rõ ràng

Tên điều khiển chỉ trả lời **đây là trường gì**. Khi có quy tắc nhập hoặc lỗi, cần thêm hướng dẫn và phản hồi đủ rõ để người dùng sửa.

### 7.1. Trường bắt buộc

```html
<label for="dia-chi-email">Email (bắt buộc)</label>
<input
  id="dia-chi-email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

`required` giúp trình duyệt biết trường bắt buộc; cụm “(bắt buộc)” giúp **người nhìn thấy trang** biết điều đó ngay cả khi họ không quan sát biểu tượng trạng thái. Có thể dùng dấu sao nếu có chú giải rõ ràng, nhưng tránh chỉ dùng màu đỏ hoặc ký hiệu không giải thích.

### 7.2. Liên kết lỗi với điều khiển

Giả sử server hoặc mã kiểm tra xác định email chưa đúng. Trạng thái lỗi có thể được thể hiện bằng văn bản rõ ràng:

```html
<label for="email-nhan-ho-so">Email nhận hồ sơ</label>
<input
  id="email-nhan-ho-so"
  name="email"
  type="email"
  value="sai-dinh-dang"
  aria-invalid="true"
  aria-describedby="loi-email">
<p id="loi-email">Email chưa hợp lệ. Ví dụ: ten@vidu.vn.</p>
```

`aria-invalid="true"` nói rằng giá trị hiện tại đã được xác định **không hợp lệ**, còn `aria-describedby` giúp liên kết lời giải thích. Không gắn `aria-invalid="true"` trước khi kiểm tra nếu trường chưa thực sự bị đánh giá là sai. Khi lỗi được sửa, ứng dụng cần cập nhật trạng thái và thông báo tương ứng.

Nếu trường có **hướng dẫn thường trực** và **thông báo lỗi**, `aria-describedby` có thể tham chiếu nhiều id, cách nhau bằng khoảng trắng:

```html
<label for="ma-hoc-vien">Mã học viên</label>
<input
  id="ma-hoc-vien"
  name="studentCode"
  aria-invalid="true"
  aria-describedby="goi-y-ma loi-ma">
<p id="goi-y-ma">Mã gồm 6 chữ số.</p>
<p id="loi-ma">Bạn đã nhập 5 chữ số. Hãy kiểm tra lại.</p>
```

Tên điều khiển vẫn là **“Mã học viên”**; hai đoạn văn là **mô tả bổ sung**. Việc liên kết với lỗi không đồng nghĩa trình đọc màn hình sẽ luôn thông báo lỗi **ngay lập tức khi nó xuất hiện**; với kiểm tra động, ứng dụng còn cần cân nhắc quản lý focus hoặc thông báo trạng thái thích hợp.

## 8. Ví dụ hoàn chỉnh: biểu mẫu đăng ký buổi học HTML

Ví dụ sau kết hợp nhãn tường minh, nhóm radio, checkbox, hướng dẫn và nút submit. HTML có thể gửi biểu mẫu ngay cả khi không có JavaScript, **nếu server cung cấp endpoint** `/dang-ky-buoi-hoc` và xử lý yêu cầu POST.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký buổi học HTML</title>
  <style>
    form {
      max-width: 36rem;
    }
    .truong {
      margin-block: 1rem;
    }
    label {
      display: inline-block;
      margin-bottom: 0.25rem;
    }
    input:not([type="radio"]):not([type="checkbox"]),
    select, textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.5rem;
    }
    :focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký buổi học HTML</h1>
    <p>Điền các trường sau để đăng ký tham gia.</p>

    <form action="/dang-ky-buoi-hoc" method="post">
      <div class="truong">
        <label for="dang-ky-ho-ten">Họ và tên (bắt buộc)</label>
        <input
          id="dang-ky-ho-ten"
          name="fullName"
          type="text"
          autocomplete="name"
          required>
      </div>

      <div class="truong">
        <label for="dang-ky-email">Email (bắt buộc)</label>
        <input
          id="dang-ky-email"
          name="email"
          type="email"
          autocomplete="email"
          aria-describedby="goi-y-email"
          required>
        <p id="goi-y-email">
          Chúng tôi sử dụng email để gửi thông tin tham gia buổi học.
        </p>
      </div>

      <div class="truong">
        <label for="dang-ky-chu-de">Chủ đề quan tâm</label>
        <select id="dang-ky-chu-de" name="topic">
          <option value="semantic">HTML ngữ nghĩa</option>
          <option value="forms">Biểu mẫu HTML</option>
          <option value="images">Hình ảnh và nội dung thay thế</option>
        </select>
      </div>

      <fieldset class="truong">
        <legend>Hình thức tham gia (bắt buộc)</legend>
        <div>
          <input
            id="tham-gia-truc-tuyen"
            name="attendance"
            type="radio"
            value="online"
            required>
          <label for="tham-gia-truc-tuyen">Trực tuyến</label>
        </div>
        <div>
          <input
            id="tham-gia-truc-tiep"
            name="attendance"
            type="radio"
            value="onsite">
          <label for="tham-gia-truc-tiep">Trực tiếp</label>
        </div>
      </fieldset>

      <div class="truong">
        <label for="dang-ky-ghi-chu">Ghi chú cho giảng viên</label>
        <textarea
          id="dang-ky-ghi-chu"
          name="note"
          rows="4"
          aria-describedby="goi-y-ghi-chu"></textarea>
        <p id="goi-y-ghi-chu">
          Có thể bỏ trống nếu không có câu hỏi trước buổi học.
        </p>
      </div>

      <div class="truong">
        <input
          id="nhan-thong-bao"
          name="updates"
          type="checkbox"
          value="yes">
        <label for="nhan-thong-bao">
          Tôi muốn nhận thông báo về các buổi học tiếp theo
        </label>
      </div>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Điều cần quan sát:

1. Mỗi ô nhập và select/textarea có **id riêng**, label dùng `for` khớp id.
2. `name` là khóa gửi dữ liệu cho server; id được dùng để nối với nhãn.
3. Nhóm radio có **legend chung** và **label riêng cho từng lựa chọn**. Các radio dùng chung `name="attendance"` để chọn một trong hai.
4. Checkbox có nhãn mô tả rõ ý nghĩa; chọn nó **không phải** điều kiện bắt buộc cho việc gửi biểu mẫu.
5. Các văn bản hướng dẫn được hiển thị thật và liên kết với điều khiển bằng `aria-describedby`.
6. Nút submit có tên từ nội dung chữ “Gửi đăng ký”.
7. Dù CSS không tải được, nội dung biểu mẫu và quan hệ nhãn–điều khiển vẫn tồn tại. Tệp HTML **không tự tạo server**; endpoint POST và xác thực dữ liệu đầu vào phải do ứng dụng cung cấp.

Đối với dữ liệu cá nhân, ứng dụng thực tế cũng cần bảo vệ đường truyền bằng HTTPS, xử lý dữ liệu phù hợp và không dựa riêng vào kiểm tra `required` hay `type="email"` ở trình duyệt.

## 9. Kiểm tra nhãn và tên truy cập trong trình duyệt

### 9.1. Kiểm tra bằng bàn phím và thao tác nhãn

1. Dùng `Tab` để chuyển qua ô nhập và nút; xác nhận thứ tự focus hợp lý.
2. Bấm vào chữ của từng label: ô nhập tương ứng thường nhận focus, checkbox/radio được kích hoạt phù hợp.
3. Thử `Space` trên checkbox và radio; thử các phím mũi tên trong nhóm radio khi được hỗ trợ theo quy ước trình duyệt.
4. Nhập dữ liệu chưa hợp lệ vào trường email để kiểm tra phản hồi; lưu ý thông báo mặc định của trình duyệt có thể khác nhau.
5. Tắt CSS và JavaScript: nhãn, legend, hướng dẫn và nút submit vẫn có thể hiểu được bằng HTML.

Việc chỉ nhìn thấy label trên màn hình **không chứng minh** nó đã được liên kết đúng với input. Cần kiểm tra tên của điều khiển trong **Accessibility Tree** hoặc thao tác nhấp vào label.

### 9.2. Kiểm tra DOM bằng Console

Giả sử đang mở ví dụ ở mục 8:

```js
const input = document.getElementById("dang-ky-email");

console.log("ID:", input.id);
console.log("Name dùng khi submit:", input.name);
console.log("Số label liên kết:", input.labels?.length);
console.log(
  "Văn bản nhãn:",
  [...(input.labels ?? [])].map(label => label.textContent.trim())
);
console.log(
  "Mô tả bổ sung:",
  input.getAttribute("aria-describedby")
);
```

Thuộc tính `labels` của một số phần tử biểu mẫu cho biết danh sách các `<label>` được liên kết với chúng. Với email trong ví dụ, mong đợi **một label** có chữ “Email (bắt buộc)”.

Để phát hiện id bị trùng trong tài liệu:

```js
const ids = [...document.querySelectorAll("[id]")]
  .map(element => element.id);

const duplicatedIds = [...new Set(
  ids.filter((id, index) => ids.indexOf(id) !== index)
)];

console.log("ID trùng:", duplicatedIds);
```

Kết quả `[]` là điều mong đợi. Đoạn mã chỉ kiểm tra trùng id; **không** chứng minh mọi điều khiển đã có tên truy cập đúng.

### 9.3. Kiểm tra Accessibility Tree

Mở **Developer Tools → Elements/Accessibility** (tên tab thay đổi theo trình duyệt), chọn điều khiển và xem:

- **Role:** ví dụ textbox, checkbox, radio, combobox hoặc button.
- **Name:** phải mô tả trường, ví dụ “Email (bắt buộc)”.
- **Description:** có thể chứa lời hướng dẫn được liên kết từ `aria-describedby`.
- **State:** ví dụ checked, required, invalid hoặc disabled tùy điều khiển và thời điểm.

Nếu **Name** đang là “ten@vidu.vn” lấy từ placeholder hoặc rỗng, đó là dấu hiệu cần xem lại cách đặt nhãn. Nếu trường “Họ và tên” lại có Name “Email”, hãy tìm id trùng, `for` sai hoặc thuộc tính ARIA đặt tên mâu thuẫn.

Với nhóm radio, hãy kiểm tra cả **tên nhóm từ `<legend>`** lẫn tên riêng của từng radio. Kết quả công nghệ hỗ trợ có thể khác nhau theo trình duyệt, sản phẩm và cấu hình; kết hợp kiểm tra tự động với sử dụng bàn phím và đọc thử khi có điều kiện.

## 10. Những lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
|---|---|---|
| Có chữ “Email” bên cạnh input nhưng không dùng label | Có thể không tạo tên truy cập và nhấp vào chữ không focus trường. | Dùng `<label for="email">` khớp `id="email"`. |
| `for` trỏ tới id không tồn tại hoặc sai chữ hoa/thường | Không hình thành đúng quan hệ nhãn–điều khiển. | Kiểm tra giá trị khớp và id tồn tại. |
| Hai input có cùng id | Nhãn, DOM và công nghệ hỗ trợ có thể liên kết sai. | Tạo id duy nhất cho từng điều khiển. |
| Dùng `name` thay cho `id` trong `for` | `for` không liên kết theo `name`. | Trỏ `for` tới `id`, giữ name phục vụ submit. |
| Chỉ dùng `placeholder` làm tên trường | Văn bản gợi ý biến mất và không tạo nhãn nhìn thấy ổn định. | Thêm label, dùng placeholder chỉ làm ví dụ ngắn khi phù hợp. |
| Chỉ dựa vào `aria-label` dù có chỗ đặt nhãn nhìn thấy | Người nhìn thấy trang và người dùng điều khiển giọng nói có thể thiếu thông tin chung. | Ưu tiên label HTML hiển thị. |
| Dùng `<label>` chứa hai ô nhập | Một nhãn không thể làm nhãn rõ ràng cho cả hai điều khiển. | Tạo label riêng hoặc nhóm bằng fieldset/legend. |
| Các radio có nhãn riêng nhưng không có câu hỏi chung | Người dùng khó hiểu nhóm lựa chọn. | Dùng `<fieldset>` và `<legend>`. |
| Dùng một id cho toàn bộ nhóm radio | Mất liên kết tường minh riêng cho từng lựa chọn. | Mỗi radio có id riêng, cùng name khi thuộc một nhóm. |
| Dùng `aria-describedby` làm tên duy nhất | Mô tả không tương đương accessible name. | Thêm label/accessible name và dùng describedby cho hướng dẫn. |
| Tên label khác hẳn `aria-label` | Có thể tạo tên truy cập mâu thuẫn với chữ trên màn hình. | Chọn một nguồn tên nhất quán; kiểm tra Accessibility Tree. |
| Nút có biểu tượng nhưng không có tên | Người dùng không biết nút làm gì. | Thêm chữ nhìn thấy hoặc `aria-label` khi cần. |
| Chỉ tô viền đỏ khi trường sai | Người dùng không nhận được nội dung lỗi. | Hiển thị lỗi bằng chữ, liên kết mô tả, cập nhật trạng thái. |
| Dữ liệu bị kiểm tra chỉ ở phía trình duyệt | Người gửi có thể bỏ qua kiểm tra và gửi dữ liệu không hợp lệ. | Luôn kiểm tra lại dữ liệu ở server. |

## 11. Bài tập thực hành

### Bài 1 — Viết nhãn và tên trường đúng

Hãy tạo biểu mẫu có ba trường: **Họ và tên**, **Email**, **Nội dung góp ý**. Yêu cầu:

1. Mỗi trường có một `id` duy nhất và một `<label for="...">` khớp.
2. Dùng `name` lần lượt là `fullName`, `email`, `feedback`.
3. Email dùng `type="email"` và `required`.
4. Nội dung góp ý dùng `<textarea>`.
5. Thêm nút `type="submit"` có chữ rõ nghĩa.

Giải thích vì sao `name="fullName"` không tự tạo nhãn “Họ và tên”.

### Bài 2 — Tìm lỗi trong mã HTML

Đoạn mã:

```html
<form action="/dang-ky" method="post">
  <label for="hoten">Họ và tên</label>
  <input id="ten" name="fullName" placeholder="Tên của bạn">

  <label for="thong-tin">Email</label>
  <input id="thong-tin" name="email" type="email">

  <label for="thong-tin">Số điện thoại</label>
  <input id="thong-tin" name="phone" type="tel">

  <button>Gửi</button>
</form>
```

Hãy chỉ ra ít nhất **ba lỗi/điểm cần cải thiện** liên quan đến nhãn, id, tên trường hoặc loại nút. Sửa thành biểu mẫu có quan hệ nhãn rõ ràng.

### Bài 3 — Nhóm radio và mô tả bổ sung

Tạo phần biểu mẫu hỏi **“Bạn muốn nhận tài liệu theo hình thức nào?”**, gồm hai lựa chọn **Email** và **Bản in**. Mỗi radio có nhãn riêng và cùng `name="delivery"`. Thêm trường email có lời hướng dẫn **“Chúng tôi sẽ gửi đường dẫn đến địa chỉ này.”** và liên kết lời hướng dẫn bằng `aria-describedby`. Giải thích vai trò của `<legend>` và `aria-describedby`.

### Bài 4 — Kiểm chứng trong trình duyệt

Tạo biểu mẫu từ bài 1, sau đó:

1. Dùng `Tab` để đi qua các trường và nút.
2. Nhấp vào chữ nhãn, xem ô tương ứng có focus không.
3. Trong Console, kiểm tra `document.getElementById("email").labels` nếu dùng id `email`.
4. Mở Accessibility Tree, kiểm tra **Name** và khi có mô tả thì kiểm tra **Description**.
5. Tắt CSS và JavaScript rồi xem cấu trúc vẫn có thể hiểu và gửi form về server được không.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Một cách viết:

```html
<form action="/gop-y" method="post">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" name="fullName" type="text">

  <label for="email">Email (bắt buộc)</label>
  <input id="email" name="email" type="email" required>

  <label for="gop-y">Nội dung góp ý</label>
  <textarea id="gop-y" name="feedback"></textarea>

  <button type="submit">Gửi góp ý</button>
</form>
```

`name` là khóa gửi dữ liệu, không phải chữ nhãn của điều khiển.

**Bài 2:** `for="hoten"` không khớp `id="ten"`; hai input dùng trùng `id="thong-tin"`; label “Số điện thoại” bị liên kết sai; nên ghi `type="submit"` tường minh. Một cách sửa:

```html
<form action="/dang-ky" method="post">
  <label for="hoten">Họ và tên</label>
  <input id="hoten" name="fullName">

  <label for="email">Email</label>
  <input id="email" name="email" type="email">

  <label for="phone">Số điện thoại</label>
  <input id="phone" name="phone" type="tel">

  <button type="submit">Gửi đăng ký</button>
</form>
```

**Bài 3:** Một cách triển khai:

```html
<fieldset>
  <legend>Bạn muốn nhận tài liệu theo hình thức nào?</legend>
  <input id="nhan-email" name="delivery" type="radio" value="email">
  <label for="nhan-email">Email</label>

  <input id="nhan-ban-in" name="delivery" type="radio" value="print">
  <label for="nhan-ban-in">Bản in</label>
</fieldset>

<label for="dia-chi-email">Địa chỉ email</label>
<input
  id="dia-chi-email"
  name="email"
  type="email"
  aria-describedby="huong-dan-email">
<p id="huong-dan-email">
  Chúng tôi sẽ gửi đường dẫn đến địa chỉ này.
</p>
```

`<legend>` đặt tên cho **cả nhóm radio**, mỗi label đặt tên cho **một lựa chọn**, còn `aria-describedby` nối **hướng dẫn** với ô email. Trong sản phẩm thực, nếu người dùng chọn nhận bản in, logic biểu mẫu có thể yêu cầu địa chỉ nhận hàng thay vì email; đó là quy tắc nghiệp vụ bổ sung.

**Bài 4:** Một form đúng thường có `input.labels.length === 1` với mỗi input được gắn một label, focus chuyển đúng khi nhấp vào chữ nhãn, và Accessibility Tree hiển thị tên như “Email (bắt buộc)”. Form chỉ gửi thành công nếu URL `action` được server triển khai để xử lý.

</details>

## 12. Ghi nhớ và tài liệu tham khảo

- `<label for="x">` liên kết với **điều khiển có `id="x"`**. `id` phải duy nhất, và nhãn phải nói rõ người dùng cần nhập/chọn gì.
- `name` dùng khi **gửi dữ liệu biểu mẫu**; `placeholder` chỉ là gợi ý ngắn; cả hai **không thay thế label**.
- Có thể đặt điều khiển bên trong label để liên kết ngầm định, nhưng liên kết tường minh bằng `for`/`id` thường dễ kiểm tra và tái sử dụng.
- Dùng `<fieldset>`/`<legend>` để đặt tên cho nhóm lựa chọn, đặc biệt radio; từng lựa chọn vẫn cần nhãn riêng.
- `aria-describedby` bổ sung **mô tả**, không phải tên. Cân nhắc `aria-label`/`aria-labelledby` khi thật sự cần; ưu tiên nhãn HTML nhìn thấy được cho trường nhập thông thường.
- Kiểm tra quan hệ nhãn bằng thao tác click/focus, DOM và Accessibility Tree. Giữ HTML có nghĩa khi CSS/JavaScript hoặc mạng gặp lỗi, và luôn kiểm tra dữ liệu ở server.

Tài liệu tham khảo:

- [HTML Standard — The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element)
- [HTML Standard — The input element](https://html.spec.whatwg.org/multipage/input.html#the-input-element)
- [MDN — `<label>`: The Label element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/label)
- [W3C WAI — Labels](https://www.w3.org/WAI/tutorials/forms/labels/)
- [W3C WAI — Grouping controls](https://www.w3.org/WAI/tutorials/forms/grouping/)
