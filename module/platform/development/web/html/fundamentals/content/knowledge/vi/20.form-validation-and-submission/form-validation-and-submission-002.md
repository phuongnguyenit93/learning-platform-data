# Thông báo yêu cầu, gợi ý và liên kết với `aria-describedby`

Một biểu mẫu đăng ký học HTML có ô nhập mật khẩu với hướng dẫn “Tối thiểu 12 ký tự”, ô email với thông báo “Bắt buộc”, và nút “Gửi đăng ký”. Nếu chỉ đặt tất cả hướng dẫn trong `placeholder`, văn bản có thể biến mất khi người dùng gõ. Nếu thông báo “Email không hợp lệ” chỉ xuất hiện bằng màu đỏ hoặc chỉ nằm xa ô nhập, người dùng có thể không biết phải sửa trường nào, nhất là khi sử dụng trình đọc màn hình.

HTML cung cấp những cơ chế bổ trợ nhau: `<label>` đặt tên cho điều khiển, văn bản HTML giải thích cách nhập, các thuộc tính như `required` hoặc `type="email"` thực hiện kiểm tra cơ bản, và **`aria-describedby` liên kết một hay nhiều đoạn mô tả với điều khiển** để công nghệ hỗ trợ có thể cung cấp thêm ngữ cảnh. Khi xảy ra lỗi, ứng dụng có thể cập nhật mô tả và trạng thái `aria-invalid` mà không phải thay toàn bộ cấu trúc biểu mẫu.

Bài thuộc chương **Xác thực và gửi biểu mẫu** trong module **WEB_HTML**. Mục tiêu là viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi tải chậm, thiếu CSS hoặc JavaScript gặp lỗi. Những ví dụ bên dưới phân biệt rõ **tên trường**, **yêu cầu bắt buộc**, **gợi ý nhập** và **thông báo lỗi**, đồng thời chỉ ra đâu là khả năng tích hợp của trình duyệt và đâu là trách nhiệm của ứng dụng/máy chủ.

Sau bài học, bạn có thể:

1. Viết nhãn và mô tả rõ ràng cho từng trường nhập dữ liệu.
2. Sử dụng `aria-describedby` với một hoặc nhiều ID tham chiếu đúng.
3. Phân biệt `required` với `aria-required`, `aria-invalid` và nội dung thông báo lỗi.
4. Kết hợp kiểm tra ràng buộc HTML với thông báo lỗi dễ hiểu, không chỉ dựa vào màu hoặc `placeholder`.
5. Tạo lỗi động hoặc lỗi trả từ máy chủ mà vẫn giữ dữ liệu và liên kết đến trường cần sửa.
6. Kiểm tra bằng DOM, bàn phím, công nghệ hỗ trợ và môi trường không có JavaScript.

## 1. Bốn lớp thông tin của một trường biểu mẫu

Một ô nhập tốt thường trả lời bốn câu hỏi khác nhau:

| Lớp thông tin | Người dùng cần biết | Cách biểu diễn phổ biến |
| --- | --- | --- |
| **Nhãn** | “Tôi đang nhập thông tin gì?” | `<label for="...">` hoặc cơ chế đặt tên truy cập phù hợp. |
| **Yêu cầu** | “Trường này bắt buộc hay tùy chọn? Có giới hạn nào?” | Chữ “(bắt buộc)”, `required`, `minlength`, `pattern`, `min`, `max`… |
| **Gợi ý/mô tả** | “Tôi nên nhập theo định dạng nào? Thông tin này dùng làm gì?” | `<p id="...">` liên kết bằng `aria-describedby`. |
| **Thông báo lỗi** | “Giá trị nào sai, vì sao sai và phải sửa thế nào?” | Văn bản gần trường, trạng thái `aria-invalid`, liên kết mô tả và/hoặc tóm tắt lỗi. |

Ví dụ:

```html
<label for="mat-khau">
  Mật khẩu <span>(bắt buộc)</span>
</label>
<p id="goi-y-mat-khau">
  Dùng ít nhất 12 ký tự. Không dùng lại mật khẩu của tài khoản khác.
</p>
<input
  id="mat-khau"
  name="mat-khau"
  type="password"
  minlength="12"
  required
  aria-describedby="goi-y-mat-khau"
>
```

Trong ví dụ:

- `<label>` tạo tên “Mật khẩu (bắt buộc)” có thể nhìn thấy.
- `<p>` chứa hướng dẫn, không bị ẩn khi người dùng nhập.
- `aria-describedby` trên input **tham chiếu ID** của đoạn hướng dẫn.
- `minlength="12"` và `required` cho trình duyệt cơ sở kiểm tra điều kiện.
- Chưa có lỗi nào nên chưa cần đánh dấu `aria-invalid="true"`.

**Không nên đánh dấu mọi trường là không hợp lệ ngay từ lúc trang mở.** Cần phân biệt “trường có yêu cầu” với “trường đã được kiểm tra và không đạt”.

## 2. Nhãn, mô tả và `placeholder` không giống nhau

So sánh ba cách cung cấp thông tin:

```html
<!-- Có nhãn và mô tả: phù hợp -->
<label for="email-a">Email liên hệ</label>
<p id="goi-y-email-a">Chúng tôi gửi xác nhận đăng ký đến địa chỉ này.</p>
<input
  id="email-a"
  name="email"
  type="email"
  aria-describedby="goi-y-email-a"
>

<!-- Thiếu nhãn: không nên -->
<input
  type="email"
  name="email"
  placeholder="Email liên hệ"
>

<!-- Nhãn mơ hồ: nên viết cụ thể hơn -->
<label for="gia-tri">Thông tin</label>
<input id="gia-tri" name="email" type="email">
```

`placeholder` chỉ là văn bản gợi ý nằm trong vùng nhập; trong nhiều trường hợp nó biến mất khi người dùng bắt đầu gõ. Nó có thể khó đọc do độ tương phản, và không nên thay cho **nhãn hiển thị**.

`<label>` là **tên của điều khiển**, còn `aria-describedby` là **thông tin mô tả bổ sung**. Công nghệ hỗ trợ có thể công bố tên, trạng thái và mô tả theo trình tự phụ thuộc sản phẩm, trình duyệt và cài đặt; không nên hứa mọi trình đọc màn hình đều đọc chính xác cùng một câu theo cùng một thứ tự.

### Hai cách tạo nhãn HTML

Cách dùng `for`/`id`:

```html
<label for="ho-ten">Họ và tên</label>
<input id="ho-ten" name="ho-ten" type="text">
```

Cách bọc input bằng label:

```html
<label>
  Họ và tên
  <input name="ho-ten" type="text">
</label>
```

Cả hai đều có thể tạo nhãn truy cập đúng. Với nhiều đoạn hướng dẫn và thông báo lỗi độc lập, dùng `id` riêng cho input thường giúp mã dễ quản lý hơn.

## 3. Cách `aria-describedby` hoạt động

`aria-describedby` là một thuộc tính ARIA nhận **danh sách ID được phân tách bằng khoảng trắng**. Các ID đó trỏ tới phần tử trong cùng tài liệu/cây DOM phù hợp mà tác giả muốn dùng làm **mô tả truy cập** của đối tượng.

Cú pháp cơ bản:

```html
<label for="ten-tai-khoan">Tên tài khoản</label>
<p id="mo-ta-ten">
  Dùng từ 4 đến 20 ký tự, không chứa khoảng trắng.
</p>
<input
  id="ten-tai-khoan"
  name="ten-tai-khoan"
  type="text"
  minlength="4"
  maxlength="20"
  aria-describedby="mo-ta-ten"
>
```

Giải thích:

1. Input có `id="ten-tai-khoan"` để nhãn `<label for>` trỏ đến.
2. Đoạn mô tả có `id="mo-ta-ten"`.
3. `aria-describedby="mo-ta-ten"` tham chiếu **ID đó**, không phải giá trị của `for` hay địa chỉ URL.
4. Trình duyệt và công nghệ hỗ trợ có thể đưa nội dung mô tả vào cách công bố thông tin bổ sung cho input.
5. `aria-describedby` **không thay đổi giá trị được gửi**, không tự đặt focus và không kiểm tra dữ liệu.

Không dùng dấu `#` trước ID trong thuộc tính này:

```html
<!-- Sai: # không phải một phần của ID được khai báo -->
<input aria-describedby="#mo-ta-ten">

<!-- Đúng: ID không có dấu # -->
<input aria-describedby="mo-ta-ten">
```

Không dùng tên class CSS thay cho ID, không trỏ đến một ID không tồn tại, và không tạo ID trùng lặp giữa các phần tử.

### Mối liên hệ với DOM

Nếu `aria-describedby` tham chiếu một ID không tồn tại, trình duyệt không tự tạo mô tả từ nội dung đó. Vì thế, việc kiểm tra HTML cuối cùng sau khi render là quan trọng, nhất là khi ứng dụng tạo các trường động.

## 4. Một điều khiển có thể có nhiều mô tả

Một trường có thể cần gợi ý định dạng và lưu ý bảo mật hoặc quyền riêng tư. Không cần ghép tất cả vào một đoạn dài nếu chúng phục vụ mục đích khác nhau.

```html
<label for="ten-hien-thi">Tên hiển thị (bắt buộc)</label>

<p id="huong-dan-ten">
  Dùng từ 3 đến 30 ký tự.
</p>

<p id="luu-y-ten">
  Tên này có thể xuất hiện trên trang hồ sơ công khai của bạn.
</p>

<input
  id="ten-hien-thi"
  name="ten-hien-thi"
  type="text"
  minlength="3"
  maxlength="30"
  required
  aria-describedby="huong-dan-ten luu-y-ten"
>
```

Ở đây, thuộc tính chứa **hai ID cách nhau bởi khoảng trắng**:

```text
aria-describedby="huong-dan-ten luu-y-ten"
```

Văn bản mô tả truy cập được tính từ các phần tử được tham chiếu theo quy tắc của nền tảng, thường theo **thứ tự ID đã liệt kê**. Nên đặt thông tin ngắn gọn, quan trọng trước; đừng lặp nguyên tên trường ở mọi đoạn.

Bảng kiểm nhanh:

| Cách viết | Kết quả dự kiến |
| --- | --- |
| `aria-describedby="a"` | Tham chiếu mô tả có ID `a`. |
| `aria-describedby="a b"` | Tham chiếu hai mô tả `a` và `b`. |
| `aria-describedby="a,b"` | Sai ý định nếu ID thật là `a` và `b`: dấu phẩy không phân tách ID. |
| `aria-describedby="#a"` | Sai ý định nếu ID khai báo là `a`. |
| `aria-describedby="khong-ton-tai"` | Không liên kết được mô tả tương ứng nếu không có ID đó. |

Không tạo một đoạn mô tả dài và lặp cho từng input khi có thể giải thích quy tắc chung của form một lần bằng văn bản hiển thị, rồi liên kết đúng phần gợi ý riêng cần thiết.

## 5. Thông báo yêu cầu bắt buộc: chữ và ràng buộc cùng cần thiết

Khi trường bắt buộc, người dùng cần biết **trước khi gửi**. Có thể đưa “(bắt buộc)” ngay vào label:

```html
<label for="email-dang-ky">Email (bắt buộc)</label>
<input
  id="email-dang-ky"
  name="email"
  type="email"
  autocomplete="email"
  required
>
```

Ở đây:

- `required` kích hoạt điều kiện không được bỏ trống trong kiểm tra biểu mẫu tích hợp.
- Chữ “(bắt buộc)” cho người dùng nhìn thấy yêu cầu.
- `type="email"` giúp kiểm tra cú pháp cơ bản theo quy tắc input email.
- `autocomplete="email"` hỗ trợ trình duyệt gợi ý dữ liệu; không thay thế kiểm tra.

Có thể đặt một hướng dẫn chung “Các trường có chữ bắt buộc phải được điền”, nhưng **mỗi trường** vẫn nên được nhận biết rõ ràng khi người dùng đi lần lượt qua biểu mẫu.

### `required` khác `aria-required`

| Thuộc tính | Trọng tâm | Có tự kích hoạt kiểm tra HTML? |
| --- | --- | --- |
| `required` | Ràng buộc HTML trên các điều khiển hỗ trợ; thường cũng được công bố là bắt buộc với công nghệ hỗ trợ. | **Có**, khi điều khiển tham gia constraint validation. |
| `aria-required="true"` | Trạng thái truy cập cho biết đối tượng được yêu cầu nhập. | **Không** tự tạo kiểm tra ràng buộc HTML. |

Với `<input>` chuẩn hỗ trợ `required`, **ưu tiên `required`**. Không thêm `aria-required="true"` theo thói quen nếu chỉ lặp lại cùng ý nghĩa và không có nhu cầu cụ thể.

Ví dụ chưa đủ để tạo kiểm tra native:

```html
<!-- Chỉ đặt ARIA: không tạo điều kiện valueMissing -->
<input type="text" aria-required="true">
```

Mặt khác, không phải tất cả loại input đều hỗ trợ `required` giống nhau. Ví dụ checkbox được yêu cầu phải chọn riêng, còn radio được kiểm tra theo quy tắc nhóm; `<fieldset required>` không có hiệu lực ràng buộc toàn nhóm theo mong đợi.

### Dấu sao có đủ không?

Một label chỉ ghi “Email *” có thể khiến người dùng không biết `*` nghĩa là gì. Nếu sử dụng dấu sao, hãy giải thích quy ước bằng văn bản rõ ràng; cách đơn giản hơn là ghi trực tiếp “(bắt buộc)”.

## 6. Gợi ý nhập dữ liệu nên hướng dẫn, không làm người dùng đoán

Một đoạn gợi ý tốt nói rõ **định dạng, độ dài, đơn vị hoặc lý do cần thông tin**, tùy trường.

Ví dụ:

```html
<label for="ma-hoc-vien">Mã học viên</label>
<p id="goi-y-ma">
  Nhập đúng 6 chữ số, kể cả số 0 ở đầu nếu có.
</p>
<input
  id="ma-hoc-vien"
  name="ma-hoc-vien"
  type="text"
  inputmode="numeric"
  maxlength="6"
  pattern="[0-9]{6}"
  aria-describedby="goi-y-ma"
  required
>
```

Tại sao dùng `type="text"`? Mã `001257` là **định danh**; nó không phải một số lượng. `type="number"` không phù hợp nếu cần giữ số 0 đầu. `inputmode="numeric"` chỉ gợi ý bàn phím số, không ngăn việc dán chữ. `pattern` và máy chủ vẫn phải kiểm tra giá trị.

Gợi ý hữu ích có thể thuộc một số loại:

| Loại gợi ý | Ví dụ nên viết |
| --- | --- |
| Định dạng | “Nhập đúng 6 chữ số từ 0 đến 9.” |
| Độ dài | “Tối thiểu 12 ký tự.” |
| Đơn vị | “Chiều cao tính bằng cm.” |
| Quyền riêng tư | “Chỉ dùng email để gửi xác nhận đăng ký.” |
| Giá trị hợp lệ | “Chọn ngày không sớm hơn hôm nay” nếu ràng buộc ngày thực sự được cập nhật đúng. |
| Tùy chọn | “Không bắt buộc; có thể để trống.” |

**Gợi ý không được mâu thuẫn với điều kiện kiểm tra.** Nếu `maxlength="20"` nhưng văn bản ghi “tối đa 30 ký tự”, người dùng không biết quy tắc nào là đúng. Hãy thống nhất trong HTML và trên máy chủ.

### Không dùng `title` làm kênh hướng dẫn duy nhất

Thuộc tính `title` có thể tạo tooltip ở một số môi trường, nhưng khó khám phá trên cảm ứng và không ổn định về cách công bố. Với điều kiện quan trọng, nên viết lời hướng dẫn **hiển thị trong trang** và liên kết bằng `aria-describedby` khi có ích.

## 7. Kiểm tra ràng buộc HTML có thể phát hiện những gì?

Trình duyệt có cơ chế **constraint validation** để kiểm tra một số điều kiện trước khi gửi form theo luồng tiêu chuẩn.

| Cơ chế | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `required` | `<input required>` | Trường không được để trống theo quy tắc loại điều khiển. |
| `type="email"` | `<input type="email">` | Kiểm tra dạng email cơ bản, **không xác minh hộp thư tồn tại**. |
| `type="url"` | `<input type="url">` | Kiểm tra cú pháp URL ở mức tương ứng. |
| `minlength`/`maxlength` | `<input minlength="4" maxlength="20">` | Ràng buộc độ dài với các loại input hỗ trợ. |
| `pattern` | `<input pattern="[0-9]{6}">` | Ràng buộc dạng chuỗi theo mẫu khi áp dụng. |
| `min`/`max`/`step` | `<input type="number" min="1" max="10" step="1">` | Ràng buộc khoảng giá trị hoặc bước số học. |

Lưu ý về `pattern`: trình duyệt dùng cơ chế so khớp mẫu cho **toàn bộ giá trị** theo các quy tắc của HTML. Cần viết pattern phù hợp với định dạng dữ liệu thực tế và kiểm tra trên các trình duyệt mục tiêu. Ví dụ `[0-9]{6}` nhận đúng sáu chữ số ASCII, nhưng không được áp dụng máy móc cho mọi mã quốc tế hoặc định danh có chữ.

Một form mẫu:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email (bắt buộc)</label>
  <p id="email-hint">Dùng địa chỉ có thể nhận thư xác nhận.</p>

  <input
    id="email"
    name="email"
    type="email"
    required
    autocomplete="email"
    aria-describedby="email-hint"
  >

  <button type="submit">Gửi đăng ký</button>
</form>
```

Nếu người dùng gửi khi email rỗng hoặc sai dạng, trình duyệt hỗ trợ constraint validation có thể ngăn submit và đưa ra phản hồi tích hợp. Nội dung/thứ tự thông báo native phụ thuộc trình duyệt và ngôn ngữ.

**Kiểm tra phía trình duyệt là lớp hỗ trợ trải nghiệm, không phải ranh giới tin cậy bảo mật.** Máy chủ phải kiểm tra dữ liệu nhận được, kể cả khi browser đã cho phép gửi.

## 8. Phân biệt yêu cầu ban đầu với lỗi đã phát hiện

Một lỗi thường gặp là hiển thị câu “Email không hợp lệ” ngay từ lần đầu tải trang, trong khi người dùng chưa nhập hoặc chưa thử gửi.

Bảng trạng thái hợp lý hơn:

| Trạng thái | Nội dung nên cho người dùng thấy |
| --- | --- |
| Trang mới mở | Nhãn, trạng thái bắt buộc, hướng dẫn cách nhập. |
| Đang nhập, chưa hoàn tất | Hướng dẫn vẫn còn; tránh cảnh báo liên tục cho mỗi ký tự nếu không cần. |
| Đã gửi nhưng sai | Thông báo lỗi **cụ thể**, liên kết với trường cần sửa. |
| Người dùng đã sửa thành hợp lệ | Xóa hoặc cập nhật lỗi cũ; không giữ “không hợp lệ” sai sự thật. |
| Máy chủ từ chối vì quy tắc nghiệp vụ | Giải thích lỗi thực tế từ server, có phương án sửa/thử lại thích hợp. |

Ví dụ một trường **chưa bị đánh giá là lỗi**:

```html
<label for="ten">Tên hiển thị (bắt buộc)</label>
<p id="ten-hint">Dùng ít nhất 3 ký tự.</p>
<input id="ten" name="ten"
       type="text" minlength="3" required
       aria-describedby="ten-hint">
```

Sau khi kiểm tra và phát hiện giá trị không đạt, ứng dụng có thể thêm thông báo, đánh dấu `aria-invalid="true"` và mở rộng `aria-describedby` như ở phần tiếp theo.

**`aria-invalid="true"` không phải nhãn “bắt buộc”.** Nó biểu thị rằng giá trị đang được coi là không hợp lệ trong ngữ cảnh kiểm tra. Không gắn nó vào mọi ô trống chưa tương tác chỉ để nhắc người dùng phải nhập.

## 9. `aria-invalid` và liên kết thông báo lỗi

Khi một ô bị phát hiện sai, có thể dùng `aria-invalid="true"` để biểu thị trạng thái và `aria-describedby` trỏ đến đoạn lỗi.

Ví dụ **trạng thái sau khi đã kiểm tra và có lỗi**:

```html
<label for="email-loi">
  Email (bắt buộc)
</label>

<p id="email-huong-dan">
  Nhập địa chỉ email dùng để nhận thông báo xác nhận.
</p>

<input
  id="email-loi"
  name="email"
  type="email"
  value="abc"
  required
  aria-invalid="true"
  aria-describedby="email-huong-dan email-thong-bao-loi"
>

<p id="email-thong-bao-loi">
  Email chưa đúng định dạng. Hãy nhập địa chỉ có phần tên và tên miền.
</p>
```

Các thuộc tính thực hiện nhiệm vụ riêng:

- `type="email"` và `required` tạo điều kiện kiểm tra của trình duyệt.
- `aria-invalid="true"` cho công nghệ hỗ trợ biết trường đang bị đánh dấu không hợp lệ.
- `aria-describedby="email-huong-dan email-thong-bao-loi"` liên kết **cả hướng dẫn lẫn lỗi** với trường.
- Đoạn văn lỗi **hiển thị rõ** để mọi người đọc được, không chỉ người dùng trình đọc màn hình.

`aria-invalid` **không tự ngăn form gửi**, không tạo thông báo lỗi tự động và không thay `required`. Nếu chỉ thêm `aria-invalid="true"` mà không có mô tả rõ ràng, người dùng có thể biết trường sai nhưng không biết phải sửa thế nào.

### Có nên dùng `aria-invalid="false"` khi chưa lỗi?

Bạn có thể bỏ thuộc tính này khi chưa có lỗi. Trong nhiều biểu mẫu, đó là cách đơn giản hơn so với gắn `aria-invalid="false"` cho mọi trường rồi phải quản lý trạng thái dư thừa. Khi người dùng sửa xong, hãy **gỡ trạng thái lỗi cũ** theo logic kiểm tra của ứng dụng.

## 10. `aria-errormessage` khác `aria-describedby`

Ngoài `aria-describedby`, ARIA còn có `aria-errormessage` để tham chiếu phần tử **chứa thông báo lỗi** khi đối tượng đang không hợp lệ.

Ví dụ:

```html
<label for="ma-bai">Mã bài học</label>
<p id="goi-y-ma-bai">Mã gồm 6 chữ số.</p>

<input
  id="ma-bai"
  name="ma-bai"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  value="12A"
  aria-invalid="true"
  aria-describedby="goi-y-ma-bai"
  aria-errormessage="loi-ma-bai"
>

<p id="loi-ma-bai">Mã bài học phải có đúng 6 chữ số.</p>
```

Phân biệt:

| Thuộc tính | Mục đích | Thời điểm phù hợp |
| --- | --- | --- |
| `aria-describedby` | Liên kết mô tả bổ sung, có thể gồm **gợi ý và lỗi**. | Khi điều khiển cần thông tin mô tả. |
| `aria-errormessage` | Liên kết đến phần tử thông báo lỗi. | Khi đã có lỗi cần công bố; thường đi cùng `aria-invalid="true"`. |
| `aria-invalid` | Thể hiện trạng thái giá trị không hợp lệ. | Khi kiểm tra đã phát hiện lỗi. |

Không cần gắn **cùng một thông báo lỗi** vào cả `aria-describedby` và `aria-errormessage` chỉ theo thói quen: một số tổ hợp công nghệ hỗ trợ có thể công bố lặp. Khả năng hỗ trợ `aria-errormessage` không đồng nhất trong mọi trình duyệt/trình đọc màn hình; **một đoạn lỗi hiển thị rõ và liên kết bằng `aria-describedby`** là lựa chọn thực dụng cho nhiều biểu mẫu cơ bản.

Dù dùng thuộc tính nào, người dùng nhìn thấy trang vẫn cần thông báo lỗi bằng chữ và cách sửa. Đừng chỉ tạo trạng thái ARIA ẩn mà không có phản hồi giao diện.

## 11. Khi lỗi xuất hiện động, phải cập nhật cả mô tả và trạng thái

Trường hợp quan trọng là **lúc đầu không có lỗi**, sau khi người dùng gửi mới phát hiện lỗi. Nếu đặt ID lỗi vào `aria-describedby` ngay từ đầu và chỉ ẩn nội dung bằng `hidden`, cách tính mô tả từ phần tử được tham chiếu nhưng ẩn có thể không giống điều bạn suy đoán trong mọi tổ hợp công nghệ hỗ trợ. Cách dễ kiểm soát là **chỉ liên kết ID lỗi khi đang hiển thị lỗi**.

HTML ban đầu:

```html
<form id="form-tai-khoan" action="/dang-ky" method="post">
  <label for="email-nhap">Email (bắt buộc)</label>
  <p id="email-nhap-hint">Dùng địa chỉ có thể nhận thư.</p>

  <input
    id="email-nhap"
    name="email"
    type="email"
    required
    aria-describedby="email-nhap-hint"
  >

  <p id="email-nhap-error" hidden></p>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Một đoạn JavaScript bổ sung có thể khai báo lỗi khi trình duyệt phát hiện điều kiện không đạt:

```javascript
const email = document.querySelector("#email-nhap");
const error = document.querySelector("#email-nhap-error");

function hienLoiEmail() {
  if (email.validity.valueMissing) {
    error.textContent = "Hãy nhập email trước khi gửi.";
  } else if (email.validity.typeMismatch) {
    error.textContent = "Email chưa đúng định dạng. Hãy kiểm tra lại.";
  } else {
    error.textContent = "Email chưa hợp lệ. Hãy kiểm tra lại giá trị.";
  }

  error.hidden = false;
  email.setAttribute("aria-invalid", "true");
  email.setAttribute(
    "aria-describedby",
    "email-nhap-hint email-nhap-error"
  );
}

function xoaLoiEmail() {
  error.textContent = "";
  error.hidden = true;
  email.removeAttribute("aria-invalid");
  email.setAttribute("aria-describedby", "email-nhap-hint");
}

// Sự kiện invalid xảy ra tại điều khiển khi kiểm tra native thất bại.
email.addEventListener("invalid", hienLoiEmail);

// Nếu đã hiển thị lỗi, cập nhật theo giá trị đang được sửa.
email.addEventListener("input", () => {
  if (error.hidden) return;

  if (email.validity.valid) {
    xoaLoiEmail();
  } else {
    hienLoiEmail();
  }
});
```

Điểm chính của ví dụ:

1. **Trước khi có lỗi**, `aria-describedby` chỉ trỏ đến hướng dẫn.
2. Khi sự kiện `invalid` phát sinh, script cho đoạn lỗi xuất hiện, đổi `aria-invalid` và thêm ID lỗi vào mô tả.
3. Khi người dùng nhập lại và trường đạt điều kiện, script ẩn lỗi, gỡ trạng thái không hợp lệ và trả `aria-describedby` về gợi ý ban đầu.
4. Script **không tự chặn submit**; trình duyệt vẫn sử dụng kiểm tra ràng buộc tích hợp của input.
5. Nếu JavaScript lỗi, HTML vẫn có nhãn, hướng dẫn, `required`, `type="email"` và nút gửi. Trình duyệt có thể hiển thị thông báo native khi người dùng gửi dữ liệu chưa hợp lệ.

Đây là ví dụ tăng cường trải nghiệm một trường. Trong sản phẩm thật, có thể cần quản lý thời điểm thông báo, thời điểm focus và tổng hợp nhiều lỗi. Không nên làm giao diện “nhấp nháy lỗi” sau mỗi phím khi người dùng còn đang nhập.

### Sự kiện `invalid` có điểm gì cần biết?

Sự kiện `invalid` phát sinh trên điều khiển khi kiểm tra ràng buộc xác định nó không hợp lệ. Sự kiện này **không nổi bọt theo cách thông thường**, nên nếu muốn quan sát nhiều trường từ `<form>`, có thể đăng ký listener ở **giai đoạn capture**. Ví dụ trên gắn listener trực tiếp vào input nên không cần capture.

Nếu form có nhiều trường sai, trình duyệt có thể báo lỗi theo từng trường; công nghệ hỗ trợ không nhất thiết tự đọc toàn bộ các đoạn lỗi mới nếu chỉ có thay đổi DOM. Với form phức tạp, hãy thiết kế thêm tóm tắt lỗi hoặc quản lý focus phù hợp.

## 12. Khi máy chủ trả lỗi, vẫn có thể hiển thị không cần JavaScript

Kiểm tra phía trình duyệt chỉ là một lớp. Máy chủ có thể từ chối đăng ký vì email đã được sử dụng, mã hết hạn hoặc quy tắc nghiệp vụ không thỏa. Những lỗi này cần **được hiển thị khi trang phản hồi từ máy chủ**, không phụ thuộc vào JavaScript.

Ví dụ giả định **máy chủ đã xử lý một yêu cầu không thành công** và render lại đoạn HTML sau:

```html
<h1>Đăng ký chưa thành công</h1>
<p>Vui lòng sửa các thông tin được đánh dấu bên dưới.</p>

<form action="/dang-ky" method="post">
  <label for="email-may-chu">Email (bắt buộc)</label>

  <p id="email-may-chu-hint">
    Dùng email để nhận xác nhận đăng ký.
  </p>

  <input
    id="email-may-chu"
    name="email"
    type="email"
    value="ban@example.org"
    required
    aria-invalid="true"
    aria-describedby="email-may-chu-hint email-may-chu-error"
  >

  <p id="email-may-chu-error">
    Email này đã được đăng ký. Hãy dùng email khác hoặc đăng nhập.
  </p>

  <button type="submit">Gửi lại đăng ký</button>
</form>
```

Lỗi này **không thể xác định chỉ bằng `type="email"`**: `ban@example.org` có thể đúng cú pháp, nhưng máy chủ biết nó đã được sử dụng. Đánh dấu `aria-invalid="true"` và hiện văn bản lỗi là phù hợp với trạng thái phản hồi.

Trong ứng dụng thực:

- Phải **escape dữ liệu người dùng trước khi chèn vào thuộc tính HTML** như `value`, tránh tạo markup ngoài ý muốn.
- Không render lại giá trị mật khẩu, OTP hoặc bí mật khác một cách thiếu kiểm soát.
- Kiểm tra tính hợp lệ và quyền truy cập **ở phía máy chủ**, không tin vào `required` hoặc script phía client như bảo vệ tuyệt đối.
- Khi có nhiều lỗi, giữ những giá trị không nhạy cảm đã nhập nếu an toàn để người dùng không phải bắt đầu lại.

## 13. Tóm tắt lỗi khi biểu mẫu có nhiều trường

Một form dài có thể có lỗi ở cả email, mã học viên và số điện thoại. Chỉ đặt thông báo cạnh từng trường có thể khiến người dùng ở cuối trang khó nhận ra **những phần nào cần sửa**.

Một tóm tắt lỗi ở đầu form có thể dẫn tới trường liên quan:

```html
<h1>Đăng ký khóa HTML</h1>

<section aria-labelledby="tieu-de-loi">
  <h2 id="tieu-de-loi">Có 2 thông tin cần sửa</h2>
  <p>Hãy sửa các trường dưới đây trước khi gửi lại.</p>
  <ul>
    <li>
      <a href="#email-dang-ky-loi">
        Email: nhập địa chỉ có định dạng hợp lệ.
      </a>
    </li>
    <li>
      <a href="#ma-hoc-vien-loi">
        Mã học viên: nhập đúng 6 chữ số.
      </a>
    </li>
  </ul>
</section>

<form action="/dang-ky" method="post">
  <label for="email-dang-ky-loi">Email (bắt buộc)</label>
  <p id="email-help">Dùng email để nhận thông báo.</p>

  <input
    id="email-dang-ky-loi"
    type="email"
    name="email"
    required
    value="abc"
    aria-invalid="true"
    aria-describedby="email-help email-error"
  >
  <p id="email-error">
    Email chưa đúng định dạng.
  </p>

  <label for="ma-hoc-vien-loi">Mã học viên (bắt buộc)</label>
  <p id="ma-help">Nhập 6 chữ số từ 0 đến 9.</p>

  <input
    id="ma-hoc-vien-loi"
    type="text"
    name="ma-hoc-vien"
    inputmode="numeric"
    pattern="[0-9]{6}"
    required
    value="12A"
    aria-invalid="true"
    aria-describedby="ma-help ma-error"
  >
  <p id="ma-error">
    Mã học viên phải có đúng 6 chữ số.
  </p>

  <button type="submit">Gửi lại</button>
</form>
```

Tóm tắt lỗi trả lời **“Có những lỗi nào?”**; lỗi cạnh trường trả lời **“Sửa giá trị này thế nào?”**. Cả hai bổ sung nhau.

Khi tóm tắt được **tạo động** sau một hành động submit, ứng dụng có thể đưa focus bàn phím đến heading hoặc vùng tóm tắt có `tabindex="-1"` theo một chiến lược quản lý focus được thiết kế và kiểm thử cẩn thận. Đừng vừa tự chuyển focus liên tục vừa bật nhiều vùng thông báo sống, vì có thể gây mất ngữ cảnh cho người dùng.

Nếu trang trả lỗi từ máy chủ bằng một lần tải trang mới, hãy đặt tóm tắt ở vị trí dễ nhận biết gần đầu biểu mẫu; không bắt buộc JavaScript mới hiển thị được lỗi.

## 14. Thông báo lỗi động và vùng sống ARIA

Một đoạn mô tả liên kết bằng `aria-describedby` có thể được người dùng công nghệ hỗ trợ nhận biết khi họ focus vào điều khiển. Tuy nhiên, **chỉ thay đổi nội dung của đoạn mô tả không bảo đảm trình đọc màn hình tự đọc ngay thay đổi đó**.

Với lỗi hoặc trạng thái được tạo động, có thể cân nhắc:

- `role="alert"` hoặc `aria-live="assertive"` cho một thông điệp quan trọng cần chú ý ngay.
- `role="status"` hoặc `aria-live="polite"` cho phản hồi trạng thái không cần ngắt lời.
- Quản lý focus có chủ đích tới trường lỗi hoặc tóm tắt lỗi sau thao tác submit.

Ví dụ một vùng thông báo **chỉ hiện khi có thông điệp**:

```html
<form id="form-thu" action="/dang-ky" method="post">
  <label for="email-thu">Email (bắt buộc)</label>
  <p id="email-thu-hint">Nhập địa chỉ email có thể nhận thư.</p>

  <input
    id="email-thu"
    type="email"
    name="email"
    required
    aria-describedby="email-thu-hint"
  >

  <button type="submit">Gửi</button>
  <p id="trang-thai-form" role="status" aria-live="polite"></p>
</form>
```

Một ứng dụng có thể cập nhật `textContent` của `trang-thai-form` sau khi nhận trạng thái lưu thành công hoặc thất bại từ máy chủ. Trong ví dụ HTML trên, chưa có script nên vùng trạng thái để trống và **không tự thông báo điều gì**.

Không thêm `role="alert"` vào mọi đoạn gợi ý từ lúc trang tải; điều này có thể tạo quá nhiều thông báo. Với lỗi nhập liệu, **thông báo rõ bên cạnh trường và cách đi tới trường** vẫn là nền tảng, còn live region là phần hỗ trợ khi thực sự cần cập nhật theo thời gian.

### Tránh thông báo trùng lặp

Nếu cùng một câu lỗi vừa được đọc qua `aria-describedby` khi focus, vừa được đưa vào `role="alert"`, một số môi trường có thể thông báo hai lần. Hãy kiểm tra ít nhất một tổ hợp trình duyệt và trình đọc màn hình đại diện, rồi tối ưu số lần công bố.

## 15. Mô tả trong nhóm radio và checkbox

Với radio/checkbox có **một câu hỏi chung**, hãy dùng `<fieldset>` và `<legend>` để đặt tên nhóm. `aria-describedby` có thể liên kết phần gợi ý hoặc thông báo lỗi chung cho **fieldset**, không cần lặp nguyên đoạn hướng dẫn ở từng lựa chọn.

```html
<form action="/dang-ky" method="post">
  <fieldset aria-describedby="hinh-thuc-hint">
    <legend>Hình thức học (bắt buộc, chọn một)</legend>

    <p id="hinh-thuc-hint">
      Chọn một hình thức để nhận lịch học phù hợp.
    </p>

    <label>
      <input type="radio"
             name="hinh-thuc"
             value="online"
             required>
      Trực tuyến
    </label>

    <label>
      <input type="radio"
             name="hinh-thuc"
             value="offline"
             required>
      Trực tiếp
    </label>
  </fieldset>

  <fieldset aria-describedby="tai-lieu-hint">
    <legend>Tài liệu bổ trợ (không bắt buộc)</legend>

    <p id="tai-lieu-hint">
      Có thể chọn nhiều loại tài liệu.
    </p>

    <label>
      <input type="checkbox" name="tai-lieu" value="slide">
      Slide
    </label>

    <label>
      <input type="checkbox" name="tai-lieu" value="bai-tap">
      Bài tập
    </label>
  </fieldset>

  <button type="submit">Đăng ký</button>
</form>
```

Hai nhóm thể hiện các quy tắc khác nhau:

- Radio dùng chung `name="hinh-thuc"` nên người dùng chỉ chọn một phương án trong cùng nhóm theo quy tắc HTML; `required` áp dụng kiểm tra nhóm radio.
- Checkbox có thể chọn nhiều; `required` trên từng checkbox **không phải cách yêu cầu “chọn ít nhất một trong nhóm”**.
- `<legend>` là **tên của cả nhóm**; `<label>` vẫn bắt buộc để đặt tên từng lựa chọn.
- `aria-describedby` trên fieldset bổ sung hướng dẫn cho nhóm; cách công nghệ hỗ trợ công bố mô tả nhóm có thể khác nhau theo môi trường.

Nếu kiểm tra nhóm phát hiện lỗi như “Hãy chọn một hình thức học”, hãy hiển thị thông báo bằng chữ gần nhóm và kết hợp chiến lược liên kết, trạng thái và focus phù hợp. Không thêm `aria-invalid` lên toàn bộ radio một cách tùy tiện nếu không có mô hình lỗi rõ ràng cho người dùng.

## 16. Link trợ giúp có thể bổ sung cho gợi ý trực tiếp

Một gợi ý ngắn có thể dẫn đến tài liệu hướng dẫn chi tiết, nhất là khi quy tắc nhập phức tạp:

```html
<label for="ma-chuong">Mã chương (bắt buộc)</label>

<p id="ma-chuong-hint">
  Mã gồm 3 chữ cái in hoa và 2 chữ số.
  <a href="/tro-giup/ma-chuong.html">
    Xem ví dụ đặt mã chương
  </a>.
</p>

<input
  id="ma-chuong"
  name="ma-chuong"
  type="text"
  pattern="[A-Z]{3}[0-9]{2}"
  required
  aria-describedby="ma-chuong-hint"
>
```

Trong ví dụ:

- Đoạn `<p>` chứa hướng dẫn ngắn và liên kết trợ giúp **thật**.
- `aria-describedby` có thể đưa phần văn bản mô tả vào thông tin của trường.
- Người dùng muốn đọc chi tiết có thể **Tab tới liên kết** và kích hoạt nó.
- Việc trình đọc màn hình công bố tên liên kết trong mô tả **không có nghĩa người dùng có thể kích hoạt liên kết ngay từ lời công bố mô tả**; phải giữ liên kết có thể điều hướng trong trang.

Nếu tài liệu trợ giúp rất quan trọng để điền form, không nên buộc người dùng mở trang khác chỉ để đọc một quy tắc ngắn như độ dài hoặc định dạng. Đưa yêu cầu thiết yếu trực tiếp cạnh trường, liên kết chỉ để bổ trợ.

## 17. Khi nào không cần `aria-describedby`?

Không phải mọi input đều cần mô tả bổ sung. Ví dụ:

```html
<label for="ten-bai">Tên bài học</label>
<input id="ten-bai" name="ten-bai" type="text">
```

Nếu ý nghĩa trường đã rõ, không có giới hạn hay hướng dẫn đáng nói, chỉ một label chính xác là đủ.

Hãy dùng `aria-describedby` khi có **thông tin bổ sung thực sự giúp người dùng nhập đúng**, ví dụ:

- Quy tắc về độ dài, đơn vị, định dạng.
- Chính sách sử dụng thông tin hoặc giải thích không quá dài.
- Thông điệp lỗi cụ thể.
- Lời dẫn riêng cho một nhóm radio/checkbox.

Không thêm một `aria-describedby` trỏ tới đoạn trống, ID không tồn tại hoặc mô tả lặp hoàn toàn nhãn. Thông tin dư thừa có thể làm việc điều hướng bằng công nghệ hỗ trợ trở nên dài và khó tập trung.

### Đừng nhầm với `aria-labelledby`

`aria-labelledby` được dùng để **đặt tên truy cập** từ các phần tử khác; `aria-describedby` dùng để **mô tả bổ sung**. Với input HTML thông thường, nên ưu tiên `<label>` hiển thị để đặt tên.

```html
<label for="ten-nguoi-hoc">Tên người học</label>
<p id="ten-nguoi-hoc-hint">Nhập tên bạn muốn hiển thị trên chứng nhận.</p>
<input
  id="ten-nguoi-hoc"
  name="ten-nguoi-hoc"
  aria-describedby="ten-nguoi-hoc-hint"
>
```

Không dùng `aria-label="Trường nhập"` để ghi đè một label có tên có ý nghĩa như “Tên người học”.

## 18. Nội dung ẩn, thứ tự mô tả và khả năng bảo trì

Một đoạn văn có ID có thể bị ẩn bằng `hidden` hoặc CSS. Theo cách tính tên/mô tả truy cập, **nội dung ẩn được tham chiếu trực tiếp có thể vẫn tham gia mô tả** trong những trường hợp nhất định. Vì vậy, không nên mặc định “ẩn bằng CSS” đồng nghĩa mọi công nghệ hỗ trợ sẽ bỏ qua lời nhắn đó.

Với gợi ý cần người dùng đọc, **giữ nó hiển thị**. Với lỗi chỉ nên xuất hiện sau khi kiểm tra, cách dễ hiểu là:

1. Ban đầu không có lỗi đang hoạt động; `aria-describedby` chỉ trỏ đến gợi ý.
2. Khi phát hiện lỗi, hiện đoạn văn lỗi và thêm ID vào `aria-describedby`.
3. Khi hết lỗi, gỡ ID lỗi và trạng thái `aria-invalid` phù hợp, rồi ẩn/xóa nội dung lỗi.
4. Không giữ đoạn “Email không hợp lệ” làm mô tả khi người dùng đã sửa đúng.

Ví dụ tên ID rõ ràng:

```html
<p id="email-hint">Hướng dẫn nhập email.</p>
<p id="email-error" hidden></p>
<input aria-describedby="email-hint">
```

Sau khi xảy ra lỗi, script có thể thay đổi thuộc tính của input thành:

```html
<input aria-invalid="true"
       aria-describedby="email-hint email-error">
```

Đây là minh họa **trạng thái sau khi cập nhật**, không phải hai input phải cùng xuất hiện trong DOM.

Một mẫu đặt tên như `email-hint`, `email-error` giúp dễ bảo trì hơn các ID mơ hồ `text1`, `text2`. Với nhiều instance của biểu mẫu trên cùng trang, vẫn cần bảo đảm ID thật sự **duy nhất**.

## 19. Kiểm tra bằng DOM, bàn phím và trình đọc màn hình

HTML ví dụ:

```html
<label for="ma-kiem-tra">Mã đăng ký</label>
<p id="ma-kiem-tra-hint">Nhập 6 chữ số.</p>
<input
  id="ma-kiem-tra"
  name="ma-kiem-tra"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  required
  aria-describedby="ma-kiem-tra-hint"
>
```

Trong Developer Tools có thể kiểm tra:

```javascript
const input = document.querySelector("#ma-kiem-tra");

input.getAttribute("aria-describedby");
// "ma-kiem-tra-hint"

document.getElementById("ma-kiem-tra-hint")?.textContent.trim();
// "Nhập 6 chữ số."

input.required;
// true

input.validity.valueMissing;
// true nếu đang rỗng và chưa có giá trị phù hợp

input.checkValidity();
// false nếu không đạt ràng buộc; có thể phát sinh sự kiện invalid

input.validationMessage;
// Thông báo native theo trình duyệt/ngôn ngữ, có thể khác nhau
```

`checkValidity()` **kiểm tra tính hợp lệ** và có thể phát sinh sự kiện `invalid` cho điều khiển không hợp lệ; nó không bảo đảm hiển thị hộp thoại giống khi người dùng gửi. `reportValidity()` có thể yêu cầu trình duyệt đưa phản hồi kiểm tra cho người dùng. Vì vậy, đừng chạy hai phương thức này liên tục trong một event `input` nếu không muốn người dùng bị ngắt khi đang gõ.

Quy trình kiểm tra thủ công:

1. **Không có CSS:** nhãn, hướng dẫn, yêu cầu bắt buộc, lỗi và nút submit có còn rõ ràng không?
2. **Không có JavaScript:** trình duyệt còn kiểm tra các ràng buộc native và gửi form khi hợp lệ không?
3. **Bàn phím:** Tab đến mỗi trường, sửa giá trị, kích hoạt nút gửi; có dấu hiệu focus dễ thấy không?
4. **Trình đọc màn hình:** khi focus vào trường, tên trường và phần mô tả có liên hệ hợp lý không?
5. **Thông báo lỗi:** sau khi gửi sai, có thấy đoạn lỗi, thuộc tính `aria-invalid` và mô tả trỏ đúng ID không?
6. **Sửa lỗi:** sau khi nhập đúng, cảnh báo cũ có biến mất không?
7. **Màn hình nhỏ:** bàn phím ảo có che thông báo lỗi hoặc nút gửi, và người dùng có thể cuộn đến nội dung đó không?
8. **Máy chủ trả lỗi:** trạng thái lỗi do server có được render và liên kết với trường mà không cần JavaScript không?

Đừng chỉ kiểm tra trong DevTools rằng một chuỗi ID tồn tại rồi kết luận toàn bộ trải nghiệm trợ năng đã đúng. Việc công bố mô tả và lỗi cần được kiểm thử bằng **thiết bị/phần mềm thực tế**.

## 20. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `placeholder` thay `<label>`. | Nhãn có thể biến mất khi nhập, khó đọc và khó tiếp cận. | Giữ `<label>` hiển thị. |
| Viết `aria-describedby="#goi-y"` khi ID là `goi-y`. | Tham chiếu không đúng ID. | Viết `aria-describedby="goi-y"`. |
| Dùng `aria-describedby="a,b"` cho hai ID `a` và `b`. | Chuỗi không được tách thành hai ID như ý định. | Viết `aria-describedby="a b"`. |
| Gán cùng `id` cho hướng dẫn của hai trường. | Tham chiếu có thể không rõ hoặc sai đối tượng. | Dùng ID duy nhất. |
| Chỉ có `aria-describedby` nhưng không có label. | Mô tả không thay được tên trường. | Thêm `<label>` chính xác. |
| Dùng `aria-required="true"` và nghĩ trình duyệt tự chặn submit. | ARIA không kích hoạt kiểm tra native. | Dùng `required` trên input hỗ trợ và kiểm tra server. |
| Hiện “Email không hợp lệ” ngay khi trang mở. | Người dùng bị báo lỗi trước khi có cơ hội nhập. | Hiển thị gợi ý ban đầu, chỉ báo lỗi sau thời điểm kiểm tra phù hợp. |
| Gắn `aria-invalid="true"` cho mọi ô trống. | Nhầm yêu cầu bắt buộc với trạng thái lỗi. | Chỉ đặt trạng thái lỗi sau khi thực sự phát hiện giá trị không hợp lệ. |
| Sau khi sửa xong vẫn giữ ID lỗi trong `aria-describedby`. | Công nghệ hỗ trợ có thể tiếp tục công bố lỗi cũ. | Gỡ ID lỗi và cập nhật nội dung/trạng thái. |
| Thông báo “Sai” hoặc chỉ đổi viền đỏ. | Không biết sai gì hoặc cách sửa. | Nêu cụ thể quy tắc và hành động cần làm. |
| Chỉ gửi thông báo lỗi qua `role="alert"` mà không có lỗi gần trường. | Người dùng có thể khó quay lại đúng trường. | Hiển thị lỗi gần input, có mô tả và tóm tắt khi cần. |
| Gắn cùng một lỗi vào cả `aria-describedby` và `aria-errormessage` tùy tiện. | Có nguy cơ đọc lặp ở một số môi trường. | Chọn chiến lược phù hợp và kiểm tra. |
| Gắn `role="alert"` lên mọi gợi ý tĩnh. | Quá nhiều thông báo gây nhiễu. | Dùng nội dung thường, chỉ công bố động khi cần. |
| Dựa hoàn toàn vào JS để tạo input, hint và lỗi. | Trang có thể không dùng được khi script lỗi. | Dùng HTML gốc và cải thiện tiến bộ. |
| Tin rằng kiểm tra client đủ an toàn. | Dữ liệu vẫn có thể bị sửa hoặc gửi không qua form. | Xác thực lại tại máy chủ và xử lý lỗi nghiệp vụ. |

## 21. Bài thực hành: mô tả yêu cầu và lỗi rõ ràng

Giả sử bạn xây dựng biểu mẫu đăng ký bài học WEB_HTML. Đề bài sử dụng dữ liệu **giả định**, không yêu cầu gọi máy chủ thật.

| Trường | Ràng buộc | Gợi ý cần hiển thị |
| --- | --- | --- |
| Email | Bắt buộc, đúng cú pháp email cơ bản | “Địa chỉ này dùng để nhận xác nhận đăng ký.” |
| Mã học viên | Bắt buộc, đúng 6 chữ số ASCII, có thể có số 0 đầu | “Giữ nguyên mọi số 0 ở đầu mã.” |
| Hình thức học | Bắt buộc chọn một trong “Trực tuyến” hoặc “Trực tiếp” | “Chọn một hình thức phù hợp.” |
| Ghi chú | Tùy chọn | “Có thể để trống nếu không có yêu cầu thêm.” |

**Bài A — Một mô tả:** Viết ô email có `<label>`, `type="email"`, `required`, đoạn gợi ý có `id` và `aria-describedby` trỏ đúng.

**Bài B — Nhiều mô tả:** Ô mã học viên cần hai đoạn: “Nhập đúng 6 chữ số” và “Giữ nguyên mọi số 0 ở đầu”. Viết `aria-describedby` để cả hai được liên kết.

**Bài C — Hiển thị lỗi:** Sau khi gửi, người dùng nhập email `abc`. Hãy viết trạng thái HTML có thông báo lỗi gần ô, `aria-invalid="true"` và `aria-describedby` chứa cả ID gợi ý và ID lỗi.

**Bài D — Phân biệt ràng buộc:** Một input chỉ có `aria-required="true"` nhưng không có `required`. Nó có tự bị kiểm tra `valueMissing` do `aria-required` không? Nêu cách sửa với input chuẩn.

**Bài E — Nhóm lựa chọn:** Viết nhóm radio “Hình thức học”, có `<fieldset>`, `<legend>`, `aria-describedby` trỏ tới gợi ý chung và `required` phù hợp.

**Bài F — Lỗi phía máy chủ:** Email đúng cú pháp nhưng đã tồn tại trong hệ thống. Có thể chỉ dựa vào `type="email"` để phát hiện không? Nêu cách render phản hồi khi server báo lỗi.

**Bài G — Tìm lỗi:** Đoạn sau có ít nhất ba vấn đề gì?

```html
<input type="email" placeholder="Email"
       aria-describedby="#email-help, #email-error"
       aria-required="true"
       aria-invalid="true">
<p id="email-help">Nhập email liên hệ.</p>
<p id="email-error">Email sai.</p>
```

Hãy tự giải trước khi mở phần đáp án.

### Đáp án tự đối chiếu

**Bài A:**

```html
<label for="email">Email (bắt buộc)</label>
<p id="email-help">Địa chỉ này dùng để nhận xác nhận đăng ký.</p>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required
  aria-describedby="email-help"
>
```

**Bài B:**

```html
<label for="ma-hoc-vien">Mã học viên (bắt buộc)</label>
<p id="ma-format">Nhập đúng 6 chữ số.</p>
<p id="ma-zero">Giữ nguyên mọi số 0 ở đầu mã.</p>
<input
  id="ma-hoc-vien"
  name="ma-hoc-vien"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  maxlength="6"
  required
  aria-describedby="ma-format ma-zero"
>
```

Hai ID được phân tách bằng khoảng trắng, không dùng dấu phẩy. `type="text"` giữ mã dạng chuỗi.

**Bài C:**

```html
<label for="email-co-loi">Email (bắt buộc)</label>
<p id="email-co-loi-help">Địa chỉ này dùng để nhận xác nhận đăng ký.</p>
<input
  id="email-co-loi"
  name="email"
  type="email"
  value="abc"
  required
  aria-invalid="true"
  aria-describedby="email-co-loi-help email-co-loi-message"
>
<p id="email-co-loi-message">
  Email chưa đúng định dạng. Hãy nhập địa chỉ có phần tên và tên miền.
</p>
```

Đây là trạng thái **sau khi đã phát hiện lỗi**, không phải giao diện ban đầu.

**Bài D:** Không. `aria-required="true"` thông báo trạng thái truy cập nhưng không tự tạo kiểm tra `valueMissing`. Với một `<input>` hỗ trợ thuộc tính, thêm `required` và thông báo “(bắt buộc)” bằng chữ, rồi kiểm tra lại phía máy chủ.

**Bài E:**

```html
<fieldset aria-describedby="hinh-thuc-help">
  <legend>Hình thức học (bắt buộc)</legend>
  <p id="hinh-thuc-help">Chọn một hình thức phù hợp.</p>

  <label>
    <input type="radio"
           name="hinh-thuc" value="online" required>
    Trực tuyến
  </label>
  <label>
    <input type="radio"
           name="hinh-thuc" value="offline" required>
    Trực tiếp
  </label>
</fieldset>
```

Tên nhóm nằm trong `<legend>`; nhãn riêng vẫn cần cho từng radio. Hai radio cùng `name` để tạo nhóm chọn một.

**Bài F:** Không. `type="email"` chỉ kiểm tra cú pháp email ở mức trình duyệt. Máy chủ phải kiểm tra trạng thái đăng ký thực tế, rồi render lại trường có `aria-invalid="true"`, một đoạn lỗi cụ thể và ID lỗi trong `aria-describedby`. Đồng thời giữ giá trị không nhạy cảm đã nhập khi an toàn và có hướng đăng nhập/đổi địa chỉ.

**Bài G:** Những vấn đề chính:

1. Không có `<label>`; `placeholder` không thay được nhãn.
2. `aria-describedby` đang dùng dấu `#` và dấu phẩy, thay vì danh sách ID ngăn bằng khoảng trắng.
3. Chỉ đặt `aria-required="true"` không kích hoạt ràng buộc `required` của input.
4. `aria-invalid="true"` và lời lỗi “Email sai” xuất hiện mà không có ngữ cảnh cho biết đã kiểm tra; nếu đây là trạng thái ban đầu thì không phù hợp.
5. Lỗi “Email sai” quá chung; nên nêu cách sửa cụ thể.

Một phiên bản ban đầu phù hợp:

```html
<label for="email-sua">Email (bắt buộc)</label>
<p id="email-sua-help">Nhập địa chỉ email dùng để liên hệ.</p>
<input
  id="email-sua"
  name="email"
  type="email"
  required
  aria-describedby="email-sua-help"
>
```

Nếu sau kiểm tra phát hiện lỗi, hiển thị đoạn lỗi thật và cập nhật thuộc tính tham chiếu theo ví dụ ở các phần trước.

## 22. Checklist trước khi xuất bản

- Mọi điều khiển quan trọng có **tên truy cập và nhãn hiển thị** rõ ràng không?
- Thông tin “bắt buộc” hoặc “tùy chọn” có được nói bằng chữ, không chỉ bằng màu hoặc dấu sao mơ hồ?
- `required`, `type`, `pattern`, `minlength` và các ràng buộc có thống nhất với gợi ý hiển thị không?
- Gợi ý có nêu định dạng, đơn vị, mục đích hoặc điều kiện cụ thể khi cần không?
- Mọi `aria-describedby` có tham chiếu **ID đang tồn tại, duy nhất**, không có `#` hoặc dấu phẩy dùng làm phân cách?
- Khi có nhiều ID, thứ tự mô tả có hợp lý và tránh thông tin lặp không?
- Trước khi người dùng bị kiểm tra, có tránh gắn `aria-invalid="true"` hoặc thông báo lỗi sai thời điểm không?
- Sau khi có lỗi, thông báo có hiện **bên cạnh đúng trường**, có hướng sửa và đã được liên kết trong `aria-describedby`?
- Khi lỗi được sửa, ứng dụng có gỡ trạng thái và thông điệp lỗi cũ không?
- Nếu dùng `aria-errormessage` hoặc live region, đã kiểm tra để tránh thông báo lặp, hỗ trợ không đồng đều và mất focus?
- Với nhiều lỗi, có tóm tắt hoặc đường dẫn giúp người dùng đến trường cần sửa khi cần không?
- Các nhóm radio/checkbox có `<fieldset>`, `<legend>`, nhãn riêng và gợi ý nhóm phù hợp không?
- Nếu máy chủ báo lỗi nghiệp vụ, thông báo có được render đúng mà không phụ thuộc JavaScript không?
- Khi chỉ có HTML, biểu mẫu vẫn có gợi ý, ràng buộc native, nút submit và liên kết trợ giúp hoạt động không?
- Đã thử bàn phím, màn hình nhỏ, tình huống mạng lỗi và ít nhất một tổ hợp trình duyệt–công nghệ hỗ trợ đại diện?
- Dữ liệu nhạy cảm có được xử lý/escape an toàn và mọi giá trị đều được xác thực lại phía máy chủ?

**Ghi nhớ:** `<label>` đặt **tên trường**, văn bản gợi ý giải thích **cách nhập**, `required` và các thuộc tính HTML hỗ trợ **kiểm tra ràng buộc**, còn `aria-describedby` nối **mô tả bổ sung** với điều khiển bằng ID. Khi có lỗi, hãy hiển thị thông điệp cụ thể, cập nhật `aria-invalid` và liên kết ID lỗi cho đúng thời điểm. Một biểu mẫu rõ yêu cầu, dễ sửa lỗi và có HTML nền tảng đầy đủ sẽ tiếp cận được với nhiều người dùng hơn và vẫn hữu ích khi CSS, JavaScript hoặc mạng gặp sự cố.
