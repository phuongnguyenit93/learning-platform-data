# Placeholder và lý do cần nhãn tồn tại độc lập

Trong chương **Thiết kế dữ liệu nhập** của **WEB_HTML**, một biểu mẫu thường có các ô với dòng chữ mờ như “ten@vidu.vn”, “Nhập từ khóa” hoặc “Ví dụ: 12”. Đó là **placeholder**: một gợi ý ngắn trong vùng nhập liệu. Nó có thể giúp người dùng hình dung định dạng hoặc ví dụ đầu vào, nhưng **không phải tên ổn định của điều khiển**. Nếu chỉ đặt placeholder mà bỏ nhãn, người dùng có thể không còn biết ô nhập yêu cầu gì sau khi đã điền dữ liệu, và công nghệ hỗ trợ có thể không xác định được tên trường một cách đáng tin cậy.

HTML cho phép tạo biểu mẫu **đúng ngữ nghĩa, dễ tiếp cận** bằng cách dùng `<label>` và quan hệ `for`–`id`. Người dùng vẫn hiểu chức năng ô nhập khi CSS không tải, mạng chậm hoặc JavaScript bị lỗi. Bài học tập trung vào việc sử dụng placeholder **đúng vai trò gợi ý**, trong khi nhãn tồn tại độc lập và luôn có thể nhận biết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa và giới hạn của `placeholder` trên các điều khiển nhập liệu.
- Phân biệt **nhãn điều khiển**, **gợi ý đầu vào**, **giá trị đang nhập**, **mô tả bổ sung** và **thông báo lỗi**.
- Tạo nhãn tường minh với `<label for="...">` trỏ đến `id` duy nhất của điều khiển.
- Viết placeholder hữu ích mà không lặp máy móc tên trường hoặc thay thế nhãn.
- Dùng `aria-describedby` để liên hệ hướng dẫn dài, quy tắc định dạng và thông báo lỗi.
- Kiểm tra tên truy cập bằng DOM, Developer Tools, bàn phím và thử nghiệm tắt CSS/JavaScript.
- Thiết kế ví dụ HTML có thể gửi dữ liệu và giữ được thông tin quan trọng khi trang tải chậm.

## 2. Placeholder là gì và không phải là gì?

Thuộc tính `placeholder` đặt một **gợi ý ngắn** bên trong một số điều khiển nhập văn bản, thường chỉ hiển thị khi điều khiển chưa có giá trị.

```html
<input type="email" placeholder="ten@vidu.vn">
```

Người dùng nhìn thấy ví dụ `ten@vidu.vn` trong ô. Tuy nhiên:

- Đây **không phải một giá trị đã nhập** và không tự trở thành dữ liệu gửi đi.
- Đây **không phải tên trường** bảo đảm được trình đọc màn hình công bố như nhãn.
- Đây **không phải điều kiện xác thực**: trình duyệt không kết luận địa chỉ email hợp lệ chỉ vì nó giống placeholder.
- Đây **không phải hướng dẫn luôn nhìn thấy được**: khi nhập dữ liệu, gợi ý có thể biến mất khỏi vùng nhập.
- Đây **không thay thế** `name`, `id`, `autocomplete` hoặc thuộc tính `required`.

Ví dụ đúng với nhãn độc lập:

```html
<label for="email-lien-he">Địa chỉ email liên hệ</label>
<input
  id="email-lien-he"
  name="contactEmail"
  type="email"
  autocomplete="email"
  placeholder="ten@vidu.vn"
  required>
```

**“Địa chỉ email liên hệ”** là nhãn giải thích trường cần nhập gì; **“ten@vidu.vn”** chỉ là ví dụ về định dạng. Nếu người dùng nhập `an@example.org`, nhãn vẫn còn trong HTML và trên giao diện nếu không bị CSS che đi.

### 2.1. Các loại điều khiển liên quan

`placeholder` thường được dùng với `<textarea>` và các `<input>` phù hợp với nhập văn bản, chẳng hạn `type="text"`, `search`, `email`, `url`, `tel` và `password`. Với một số kiểu input khác, khả năng và cách hỗ trợ placeholder có thể khác; **không nên cho rằng mọi điều khiển biểu mẫu đều có placeholder**.

Ví dụ `<textarea>`:

```html
<label for="mo-ta">Mô tả vấn đề</label>
<textarea
  id="mo-ta"
  name="description"
  rows="5"
  placeholder="Ví dụ: Không tìm thấy nút gửi trong biểu mẫu."></textarea>
```

`<select>` **không có thuộc tính `placeholder` tương đương dành cho cách hiển thị mặc định**. Với select chọn một giá trị, người ta thường dùng option lời nhắc có `value=""`, nhưng vẫn cần nhãn:

```html
<label for="chu-de">Chủ đề hỗ trợ</label>
<select id="chu-de" name="topic" required>
  <option value="" selected>-- Chọn chủ đề --</option>
  <option value="html">HTML</option>
  <option value="forms">Biểu mẫu</option>
</select>
```

Dòng “-- Chọn chủ đề --” là một **option lời nhắc**, không thay thế nhãn “Chủ đề hỗ trợ”. Trên các điều khiển ngày/giờ có giao diện chọn riêng, hãy dựa vào label và hướng dẫn định dạng thay vì kỳ vọng placeholder luôn hiện đúng trên mọi thiết bị.

## 3. Vì sao nhãn phải tồn tại độc lập?

### 3.1. Placeholder có thể biến mất khi nhập

Hãy hình dung một biểu mẫu có ba ô, chỉ chứa những placeholder “Họ tên”, “Email” và “Mã học viên”. Người dùng gõ dữ liệu vào cả ba ô, sau đó quay lại kiểm tra. Nếu các dòng gợi ý đã biến mất, họ có thể phải **xóa dữ liệu đang nhập** hoặc đoán xem ô nào yêu cầu thông tin gì.

Khi dùng nhãn tường minh, giao diện vẫn có:

```text
+--------------------------------------------+
| Họ và tên                                  |  <- label còn nhìn thấy
| [ Nguyễn An                              ] |
|                                            |
| Email liên hệ                              |  <- label còn nhìn thấy
| [ an@example.org                         ] |
+--------------------------------------------+
```

Nhãn tồn tại **bên ngoài nội dung đang thay đổi của ô nhập**, nên người dùng có thể đọc lại sau khi đã điền. Điều này đặc biệt hữu ích với biểu mẫu dài, dữ liệu phức tạp, biểu mẫu có lỗi hoặc người dùng cần tạm dừng rồi tiếp tục.

### 3.2. Placeholder thường có kiểu chữ khác biệt hoặc độ tương phản thấp

Nhiều trình duyệt và bộ giao diện hiển thị placeholder bằng màu nhạt để phân biệt với dữ liệu người dùng nhập. Nếu sử dụng nó làm **thông tin duy nhất xác định ô nhập**, người dùng nhìn kém hoặc sử dụng chế độ tương phản khác có thể khó đọc.

Có thể dùng CSS tăng khả năng đọc gợi ý, nhưng việc làm chữ đậm hơn **không biến placeholder thành nhãn**:

```css
input::placeholder,
textarea::placeholder {
  color: #586273;
  opacity: 1;
}
```

Nội dung nhãn phải có mặt trong HTML và không bị giấu đi chỉ vì đã chỉnh màu placeholder.

### 3.3. Người dùng công nghệ hỗ trợ cần tên điều khiển

Trình đọc màn hình cần có khả năng thông báo đại ý **“Địa chỉ email liên hệ, ô nhập”** khi người dùng focus vào trường email. Tên này nên đến từ mối liên kết HTML như `<label>` hoặc cơ chế đặt tên truy cập phù hợp.

Một số trình duyệt/công nghệ hỗ trợ **có thể dùng placeholder làm tên dự phòng** trong vài tình huống. Tuy vậy, việc đó không ổn định giữa các môi trường và không cung cấp nhãn nhìn thấy cho người dùng. Đừng thiết kế biểu mẫu dựa vào cơ chế dự phòng này.

### 3.4. Người dùng điều khiển bằng giọng nói cần biết tên hiển thị

Một người sử dụng điều khiển giọng nói có thể ra lệnh tương ứng với **nhãn đang thấy** để chọn ô. Nếu tên truy cập chỉ đến từ `aria-label` ẩn và khác với từ ngữ nhìn thấy trên trang, hoặc chỉ có placeholder biến mất khi nhập, thao tác sẽ kém dễ đoán hơn.

Vì thế, đặt nhãn **rõ nghĩa, ổn định và nhất quán với tên truy cập** là lựa chọn tốt cho nhiều cách tương tác chứ không chỉ cho trình đọc màn hình.

### 3.5. Nhấp vào nhãn có tác dụng tương tác

Một label được liên kết đúng có thể chuyển focus tới ô nhập hoặc kích hoạt checkbox/radio tương ứng khi người dùng nhấp vào chữ nhãn:

```html
<input id="nhan-tin" name="updates" type="checkbox" value="yes">
<label for="nhan-tin">Tôi muốn nhận thông báo khóa học</label>
```

Placeholder không tạo vùng nhấp ngoài điều khiển và **không thay thế được mối liên kết label–control** này.

## 4. Tạo nhãn đúng bằng `<label>`, `for` và `id`

Cách dễ đọc và dễ kiểm tra nhất là dùng **liên kết tường minh**:

```html
<label for="ma-hoc-vien">Mã học viên</label>
<input
  id="ma-hoc-vien"
  name="studentCode"
  type="text"
  placeholder="Ví dụ: HV2048">
```

Ở đây:

1. `<label>` chứa nhãn hiển thị “Mã học viên”.
2. Thuộc tính `for="ma-hoc-vien"` trỏ tới phần tử có `id="ma-hoc-vien"`.
3. `name="studentCode"` là **khóa gửi dữ liệu** khi biểu mẫu được submit.
4. Placeholder “Ví dụ: HV2048” hướng dẫn về **dạng giá trị**; nó không phải tên của trường.
5. `id` phải duy nhất trong tài liệu; nếu nhiều phần tử trùng id, liên kết nhãn có thể bị sai.

### 4.1. Nhãn và điều khiển có thể đứng khác vị trí

```html
<div class="truong">
  <input id="so-dien-thoai" name="phone" type="tel"
         placeholder="+84 9xx xxx xxx">
  <label for="so-dien-thoai">Số điện thoại liên hệ</label>
</div>
```

HTML vẫn có thể liên kết nhãn dù label đứng **sau input**. Tuy nhiên, về trình bày nên đặt nhãn ở vị trí dễ tìm, nhất quán; nhãn thường ở phía trên hoặc cạnh ô nhập. Thuộc tính `for` không cần bằng `name`; nó phải khớp `id`.

### 4.2. Có thể đặt input trực tiếp trong label

```html
<label>
  Từ khóa tìm kiếm
  <input name="q" type="search" placeholder="Ví dụ: semantic HTML">
</label>
```

Đây là cách **liên kết ngầm định**: label chứa trực tiếp điều khiển cần gắn nhãn. Đừng đặt **hai điều khiển nhập** trong cùng một label rồi mong mỗi điều khiển nhận tên riêng. Với form nhiều trường hoặc các thành phần tái sử dụng, cách dùng `for` và `id` tường minh thường dễ bảo trì hơn.

### 4.3. Tên trường và nhãn có thể khác nhau

```html
<label for="contact-email">Email nhận kết quả</label>
<input
  id="contact-email"
  name="resultEmail"
  type="email"
  placeholder="ten@vidu.vn">
```

Ba chuỗi phục vụ ba mục đích:

| Thành phần | Giá trị trong ví dụ | Vai trò |
|---|---|---|
| Label | “Email nhận kết quả” | Tên hiển thị và tên truy cập của điều khiển. |
| `id` | `contact-email` | Định danh phần tử; được `for` tham chiếu. |
| `name` | `resultEmail` | Tên trường gửi về server. |
| `placeholder` | `ten@vidu.vn` | Gợi ý định dạng. |

Việc đặt cùng một giá trị cho `id` và `name` là **được phép**, nhưng không bắt buộc. Cần phân biệt mục đích để tránh tạo nhãn sai hoặc gửi sai khóa dữ liệu.

## 5. Phân biệt placeholder, nhãn, giá trị, hướng dẫn và lỗi

Một ô nhập có thể liên quan đến nhiều loại văn bản. Không nên cố nhồi tất cả vào placeholder.

| Loại thông tin | Câu hỏi nó trả lời | Cách thể hiện phù hợp |
|---|---|---|
| **Tên trường** | Tôi đang nhập thông tin gì? | `<label>` với `for`/`id`. |
| **Ví dụ ngắn** | Một giá trị có dạng như thế nào? | `placeholder` nếu hữu ích. |
| **Quy tắc bắt buộc** | Có giới hạn độ dài, cách viết hoặc yêu cầu nào? | Văn bản hướng dẫn **luôn hiển thị**, có thể liên kết bằng `aria-describedby`. |
| **Giá trị hiện tại** | Người dùng đã điền gì? | Giá trị của điều khiển, không phải placeholder. |
| **Thông báo lỗi** | Giá trị nào sai và cần sửa gì? | Văn bản lỗi gắn với trường; có thể dùng `aria-invalid`, `aria-describedby`. |
| **Tên khóa dữ liệu** | Server nhận giá trị dưới tên nào? | `name` trên điều khiển. |
| **Gợi ý tự điền** | Trình duyệt có thể lấy thông tin tương ứng từ đâu? | `autocomplete` thích hợp. |

### 5.1. Gợi ý ngắn ở placeholder, quy tắc dài ở mô tả

```html
<label for="ma-don">Mã đơn hàng</label>
<input
  id="ma-don"
  name="orderCode"
  type="text"
  placeholder="Ví dụ: DH-2048"
  aria-describedby="huong-dan-ma-don"
  required>
<p id="huong-dan-ma-don">
  Mã bắt đầu bằng “DH-” và tiếp theo là bốn chữ số;
  bạn có thể tìm mã trong email xác nhận.
</p>
```

Phân vai:

- **Nhãn**: “Mã đơn hàng”.
- **Placeholder**: một ví dụ ngắn.
- **Mô tả**: quy tắc và nơi tìm thông tin.
- `aria-describedby`: liên kết phần mô tả với ô nhập để công nghệ hỗ trợ có thêm ngữ cảnh.

Khi bắt đầu gõ, placeholder có thể biến mất nhưng nhãn và quy tắc vẫn còn.

### 5.2. Placeholder khác giá trị mặc định

```html
<label for="so-luong">Số lượng vé</label>
<input
  id="so-luong"
  name="quantity"
  type="number"
  min="1"
  value="2">
```

`value="2"` tạo **giá trị mặc định** có thể được gửi đi nếu người dùng không chỉnh sửa. Nó khác hoàn toàn placeholder “Ví dụ: 2”, vốn **không được xem là dữ liệu đã nhập**. Nếu không có ý định đặt trước số lượng, không nên đặt `value` chỉ để mô phỏng ví dụ.

Với `<textarea>`, giá trị mặc định có thể nằm **giữa thẻ mở và đóng**, trong khi gợi ý nằm ở thuộc tính `placeholder`:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea
  id="ghi-chu"
  name="note"
  placeholder="Ví dụ: Tôi muốn được tư vấn thêm."></textarea>
```

Không điền câu ví dụ giữa hai thẻ textarea nếu bạn **không muốn câu đó trở thành dữ liệu ban đầu** của người dùng.

## 6. Cách viết placeholder hữu ích

Placeholder phát huy tác dụng tốt nhất khi cung cấp **ví dụ cụ thể, ngắn, không lặp nguyên nhãn**.

| Tên trường (label) | Placeholder phù hợp | Placeholder ít hữu ích |
|---|---|---|
| Email liên hệ | `ten@vidu.vn` | `Nhập email` |
| Mã đơn hàng | `Ví dụ: DH-2048` | `Mã đơn hàng` |
| Từ khóa tìm kiếm | `Ví dụ: bảng dữ liệu HTML` | `Tìm kiếm` |
| Đường dẫn website | `https://example.org` | `URL` |
| Số điện thoại liên hệ | `Ví dụ: +84 912 345 678` | `Số điện thoại` |
| Mô tả sự cố | `Ví dụ: Không thể gửi biểu mẫu.` | `Mô tả sự cố` |

Đây là **gợi ý viết nội dung**, không phải quy tắc tuyệt đối. Với một trường quá hiển nhiên hoặc không có ví dụ ngắn hữu ích, **có thể không cần placeholder**. Điều quan trọng là label vẫn mô tả đúng mục đích.

### 6.1. Cẩn trọng với gợi ý định dạng cứng

Một placeholder `"DD/MM/YYYY"` có thể không phù hợp với giao diện ngày tháng gốc của trình duyệt, nhất là khi `type="date"` sử dụng bộ chọn ngày hoặc cách hiển thị theo ngôn ngữ/hệ điều hành. Nếu định dạng là yêu cầu nghiệp vụ cần nhớ, hãy **viết hướng dẫn ngoài ô nhập** và kiểm tra giá trị phía server.

Tương tự, `type="tel"` không tự bảo đảm số điện thoại khớp định dạng quốc gia; ví dụ trong placeholder chỉ giúp hình dung. Nếu có điều kiện định dạng, hãy giải thích bằng chữ và dùng kiểm tra phù hợp ở client/server.

### 6.2. Không đặt thông tin quan trọng chỉ trong placeholder

Ví dụ chưa phù hợp:

```html
<label for="mat-khau">Mật khẩu</label>
<input
  id="mat-khau"
  name="password"
  type="password"
  placeholder="Ít nhất 12 ký tự, có chữ và số, không dùng lại mật khẩu">
```

Khi người dùng bắt đầu nhập, toàn bộ quy tắc có thể biến mất. Cách phù hợp hơn:

```html
<label for="mat-khau">Mật khẩu</label>
<input
  id="mat-khau"
  name="password"
  type="password"
  autocomplete="new-password"
  minlength="12"
  aria-describedby="quy-tac-mat-khau"
  required>
<p id="quy-tac-mat-khau">
  Dùng ít nhất 12 ký tự. Không sử dụng lại mật khẩu
  ở dịch vụ khác.
</p>
```

Mô tả được giữ ngoài trường nhập; trình duyệt có thể hỗ trợ kiểm tra `minlength`, nhưng server vẫn phải kiểm tra quy tắc thực tế. Không nên chỉ dựa vào placeholder hoặc JavaScript để bảo vệ dữ liệu nhạy cảm.

### 6.3. Không điền dữ liệu nhạy cảm vào ví dụ

Placeholder phải là ví dụ **giả định, không mang bí mật**. Không đặt số tài khoản, mã xác thực, mật khẩu hoặc thông tin cá nhân có thật vào placeholder của trang mẫu. Những ví dụ công khai như `ten@vidu.vn` chỉ minh họa hình thức và không đại diện một địa chỉ người dùng thực.

## 7. Tên truy cập và nguyên tắc “nhãn hiện diện trong tên”

### 7.1. Tên truy cập (*accessible name*) thường đến từ label

```html
<label for="tim-bai-hoc">Tìm bài học HTML</label>
<input
  id="tim-bai-hoc"
  name="q"
  type="search"
  placeholder="Ví dụ: hình ảnh thích ứng">
```

Người dùng trình đọc màn hình có thể nhận được tên của ô là **“Tìm bài học HTML”** và biết nó là ô tìm kiếm. Placeholder có thể được công bố như thông tin bổ sung tùy công nghệ hỗ trợ, nhưng **không phải nguồn đặt tên chính nên dựa vào**.

### 7.2. `aria-label` không phải cách thay nhãn nhìn thấy một cách máy móc

```html
<!-- Không tối ưu: người nhìn thấy không có nhãn ổn định -->
<input
  type="search"
  name="q"
  aria-label="Tìm bài học HTML"
  placeholder="Tìm bài học HTML">
```

Đoạn mã trên có thể cung cấp accessible name, nhưng người nhìn thấy chỉ có placeholder; khi nhập, lời nhắc biến mất. Với ô nhập thông thường, nên có label **hiển thị**:

```html
<label for="tim-kiem">Tìm bài học HTML</label>
<input
  id="tim-kiem"
  name="q"
  type="search"
  placeholder="Ví dụ: phần tử form">
```

Các trường hợp điều khiển chỉ có biểu tượng có thể cần cơ chế tên như `aria-label`; điều đó **không làm cho placeholder trở thành nhãn** của input.

### 7.3. Tên truy cập không nên mâu thuẫn với nhãn hiển thị

```html
<!-- Tránh đặt tên trái ngược nhau -->
<label for="ho-ten">Họ và tên</label>
<input
  id="ho-ten"
  name="fullName"
  aria-label="Địa chỉ email"
  placeholder="Nguyễn An">
```

Nếu cơ chế tính tên ưu tiên `aria-label`, công nghệ hỗ trợ có thể gọi ô đó là “Địa chỉ email”, khác với nhãn nhìn thấy “Họ và tên”. Điều này gây nhầm lẫn, đặc biệt với điều khiển bằng giọng nói. Khi label tường minh đã phù hợp, **không cần thêm ARIA để đặt lại tên**.

Nếu phải dùng `aria-labelledby`, hãy đảm bảo văn bản được tham chiếu thực sự mô tả điều khiển và thống nhất với nhãn hiển thị. Khi cần hướng dẫn thêm, dùng `aria-describedby` thay vì thay đổi tên.

### 7.4. `title` trên input cũng không thay label

```html
<!-- Không nên chỉ dựa vào title -->
<input
  type="email"
  name="email"
  title="Email liên hệ"
  placeholder="ten@vidu.vn">
```

Tooltip từ thuộc tính `title` không phải nhãn nhìn thấy ổn định, có thể khó truy cập trên thiết bị cảm ứng hoặc khi dùng bàn phím. Thiết kế nên dùng label thật cùng hướng dẫn trong nội dung HTML.

## 8. Placeholder và xác thực dữ liệu: hai trách nhiệm riêng

Placeholder không kiểm tra dữ liệu. Các thuộc tính khác mới tham gia vào ràng buộc nhập:
 
| Thành phần | Chức năng | Không thay được điều gì? |
|---|---|---|
| `type="email"` | Gợi ý cách nhập và hỗ trợ kiểm tra cú pháp địa chỉ email. | Không cho biết trường email được dùng để làm gì. |
| `required` | Đánh dấu trường phải có giá trị theo quy tắc kiểm tra của trình duyệt. | Không tạo tên hoặc giải thích định dạng. |
| `minlength`, `maxlength` | Giới hạn độ dài phù hợp cho một số điều khiển. | Không tạo hướng dẫn luôn hiển thị. |
| `pattern` | Hỗ trợ kiểm tra mẫu đối với các kiểu input thích hợp. | Không tự giải thích mẫu cho người dùng. |
| `autocomplete` | Cung cấp gợi ý tự điền theo loại dữ liệu. | Không thay nhãn hoặc xác thực server. |
| `placeholder` | Hiển thị ví dụ ngắn khi phù hợp. | Không đặt tên ổn định và không tự kiểm tra đầu vào. |

### 8.1. Hiển thị lỗi bằng văn bản, không dựa vào màu hoặc placeholder

Khi đã xác định một trường email không hợp lệ, có thể trình bày:

```html
<label for="email-loi">Email nhận thông báo</label>
<input
  id="email-loi"
  name="email"
  type="email"
  value="khong-dung-dinh-dang"
  placeholder="ten@vidu.vn"
  aria-invalid="true"
  aria-describedby="loi-email">
<p id="loi-email">
  Email chưa đúng định dạng. Hãy nhập địa chỉ như ten@vidu.vn.
</p>
```

Nhãn tiếp tục cho biết đây là trường “Email nhận thông báo”; dòng lỗi nói rõ **điều gì sai và cách sửa**. Khi người dùng sửa đúng, ứng dụng cần cập nhật hoặc loại bỏ trạng thái và thông báo lỗi. `aria-invalid="true"` nên dùng khi đã xác định trường sai, không gắn cho mọi trường ngay khi trang vừa tải.

Không thay placeholder thành “Bạn nhập sai!” rồi xóa label: nếu người dùng tiếp tục gõ, thông báo lại có thể biến mất. Bản chất lỗi là thông tin cần được trình bày **bên ngoài vùng nhập**.

### 8.2. Kiểm tra ở server vẫn bắt buộc

Biểu mẫu HTML có thể hỗ trợ người dùng sửa lỗi trước khi gửi, nhưng dữ liệu gửi tới server có thể bị sửa bởi chương trình hoặc yêu cầu ngoài trình duyệt. Vì vậy, các quy tắc cần thiết phải được **kiểm tra lại phía server**. Placeholder không có vai trò xác thực hoặc bảo mật.

## 9. CSS và mẫu nhãn “nổi” (*floating label*)

Một số thiết kế đặt chữ nhãn trong vùng nhập lúc đầu rồi di chuyển lên trên khi ô nhận focus hoặc có giá trị. Đây là **mẫu giao diện**, không phải lý do bỏ phần tử label.

### 9.1. Giữ label thực trong DOM

Ví dụ căn bản có nhãn luôn hiển thị:

```html
<div class="field">
  <label for="ho-ten-css">Họ và tên</label>
  <input
    id="ho-ten-css"
    name="fullName"
    type="text"
    placeholder="Ví dụ: Nguyễn An">
</div>
```

```css
.field {
  display: grid;
  gap: 0.35rem;
  max-width: 28rem;
}

.field label {
  font-weight: 600;
}

.field input {
  box-sizing: border-box;
  width: 100%;
  padding: 0.65rem;
  font: inherit;
}

.field input::placeholder {
  color: #586273;
  opacity: 1;
}

.field input:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
```

CSS có thể thay đổi màu, kích thước và khoảng cách, nhưng **tên trường ở trong label**. Nếu tắt stylesheet, label và input vẫn xuất hiện theo thứ tự logic.

### 9.2. `::placeholder` và `:placeholder-shown` khác nhau

- `::placeholder` là pseudo-element để tạo kiểu cho **văn bản placeholder**.
- `:placeholder-shown` là pseudo-class chọn điều khiển **đang hiển thị placeholder** theo điều kiện của trình duyệt.

Ví dụ:

```css
input::placeholder {
  font-style: italic;
}

input:placeholder-shown {
  border-style: dashed;
}
```

Các quy tắc trên chỉ đổi **cách trình bày/trạng thái hình thức**. Chúng không tạo accessible name, không thay `required` và không cho biết giá trị đã được server chấp nhận hay chưa.

Nếu áp dụng floating label, tránh những lỗi:

1. Label biến mất hoàn toàn khi ô có dữ liệu, khiến người dùng không đọc lại được tên trường.
2. Label bị che bởi ký tự nhập hoặc placeholder, gây chồng chữ.
3. Vị trí label chỉ thay đổi khi JavaScript chạy, còn nếu JavaScript lỗi thì không còn nhãn.
4. Chỉ dùng pseudo-element CSS `::before` để “vẽ” nhãn, không có label HTML thật.
5. Khi người dùng tăng zoom hoặc đổi kích thước chữ, nhãn bị cắt.

Mẫu giao diện có thể phức tạp, nhưng nguyên tắc vẫn đơn giản: **ngữ nghĩa label phải tồn tại độc lập, ổn định và được kiểm thử khi CSS/JS không sẵn sàng**.

## 10. Ví dụ hoàn chỉnh: biểu mẫu yêu cầu hỗ trợ HTML

Mẫu sau sử dụng placeholder **chỉ khi cần ví dụ ngắn**. Tên trường và hướng dẫn quan trọng đều nằm trong HTML, nên nội dung vẫn hiểu được khi tài nguyên CSS/JavaScript gặp lỗi. Đường dẫn `/ho-tro/gui-yeu-cau` là URL minh họa: để gửi thành công, server phải triển khai endpoint tương ứng.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi yêu cầu hỗ trợ HTML</title>
  <style>
    main {
      max-width: 42rem;
      margin-inline: auto;
      padding: 1rem;
    }
    .field {
      display: grid;
      gap: 0.35rem;
      margin-block: 1rem;
    }
    label {
      font-weight: 600;
    }
    input, textarea, select, button {
      font: inherit;
    }
    input, textarea, select {
      box-sizing: border-box;
      max-width: 100%;
      width: 100%;
      padding: 0.6rem;
    }
    input::placeholder,
    textarea::placeholder {
      color: #586273;
      opacity: 1;
    }
    :focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 2px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Gửi yêu cầu hỗ trợ HTML</h1>
    <p>Những trường có chữ “bắt buộc” cần được điền trước khi gửi.</p>

    <form action="/ho-tro/gui-yeu-cau" method="post">
      <div class="field">
        <label for="hoten">Họ và tên (bắt buộc)</label>
        <input
          id="hoten"
          name="fullName"
          type="text"
          autocomplete="name"
          placeholder="Ví dụ: Nguyễn An"
          required>
      </div>

      <div class="field">
        <label for="email">Email liên hệ (bắt buộc)</label>
        <input
          id="email"
          name="email"
          type="email"
          autocomplete="email"
          placeholder="ten@vidu.vn"
          required>
      </div>

      <div class="field">
        <label for="ma-bai">Mã bài học (nếu có)</label>
        <input
          id="ma-bai"
          name="lessonCode"
          type="text"
          placeholder="Ví dụ: HTML-005"
          aria-describedby="huong-dan-ma-bai">
        <p id="huong-dan-ma-bai">
          Bạn có thể tìm mã ở đầu trang bài học;
          bỏ trống nếu câu hỏi không thuộc một bài cụ thể.
        </p>
      </div>

      <div class="field">
        <label for="chu-de">Chủ đề hỗ trợ (bắt buộc)</label>
        <select id="chu-de" name="topic" required>
          <option value="" selected>-- Chọn chủ đề --</option>
          <option value="semantic">HTML ngữ nghĩa</option>
          <option value="forms">Biểu mẫu HTML</option>
          <option value="images">Hình ảnh HTML</option>
        </select>
      </div>

      <div class="field">
        <label for="mo-ta">Mô tả câu hỏi (bắt buộc)</label>
        <textarea
          id="mo-ta"
          name="question"
          rows="6"
          required
          placeholder="Ví dụ: Nhãn của ô email không được đọc khi dùng trình đọc màn hình."
          aria-describedby="huong-dan-mo-ta"></textarea>
        <p id="huong-dan-mo-ta">
          Nêu thao tác bạn đã thử, kết quả mong đợi và
          điều thực tế xảy ra. Không gửi mật khẩu hoặc mã xác thực.
        </p>
      </div>

      <button type="submit">Gửi yêu cầu hỗ trợ</button>
    </form>
  </main>
</body>
</html>
```

### Phân tích ví dụ

- Mỗi trường có **label độc lập** và `id` duy nhất; placeholder chỉ minh họa định dạng hoặc một kiểu nội dung.
- `name` trên từng điều khiển quyết định khóa dữ liệu gửi về server, **không thay nhãn**.
- `autocomplete` hỗ trợ tự điền tên/email; `required` và `type="email"` hỗ trợ kiểm tra đầu vào phía trình duyệt.
- Các lời hướng dẫn dài như mã bài học và mô tả câu hỏi được đặt trong `<p>` với `aria-describedby`.
- `<select>` dùng **option lời nhắc**, không phải placeholder; vẫn có nhãn “Chủ đề hỗ trợ”.
- Nút `<button type="submit">` có tên hành động rõ ràng từ văn bản của nút.
- Trang không cần JavaScript để người dùng nhập và submit dữ liệu; **kết quả gửi** còn phụ thuộc vào endpoint và kiểm tra phía server.
- Dù CSS không tải được, thứ tự nhãn–điều khiển và hướng dẫn vẫn có thể đọc, chọn và thao tác nhờ HTML gốc.

### Ví dụ dữ liệu gửi đi

Giả sử người dùng nhập:

| Trường | Giá trị |
|---|---|
| Họ tên | Nguyễn An |
| Email | an@example.org |
| Mã bài học | HTML-005 |
| Chủ đề | Biểu mẫu HTML (giá trị `forms`) |
| Mô tả | Không tìm được nhãn của ô nhập. |

Form sẽ gửi các khóa như `fullName`, `email`, `lessonCode`, `topic`, `question`. **Không có giá trị placeholder nào tự được gửi**; nếu người dùng bỏ trống mã bài học, dữ liệu của trường đó là chuỗi rỗng trong một lần gửi thông thường, không phải `HTML-005`.

## 11. Kiểm tra bằng bàn phím, DOM và Accessibility Tree

### 11.1. Kiểm tra với bàn phím và giao diện

1. Nhấn `Tab` để di chuyển qua các ô và nút; xác nhận thứ tự phù hợp và focus được đánh dấu rõ.
2. Nhấp vào chữ “Email liên hệ”: ô email có nhận focus không? Nếu không, kiểm tra `for`/`id`.
3. Nhập địa chỉ email rồi quan sát: placeholder biến mất hoặc không còn xuất hiện trong vùng nhập, nhưng chữ **“Email liên hệ” vẫn phải nhìn thấy**.
4. Quay lại các trường đã điền để sửa: bạn có xác định được mỗi trường mà không cần xóa giá trị không?
5. Tăng mức zoom và kiểm tra thiết bị hẹp: nhãn, gợi ý, ô nhập và lỗi có bị đè lên nhau không?
6. Tắt CSS hoặc JavaScript: biểu mẫu có còn nhãn, hướng dẫn và chức năng gửi HTML cơ bản không?

### 11.2. Kiểm tra quan hệ label và input trong Console

Với ví dụ ở mục 10:

```js
const email = document.getElementById("email");

console.log("ID:", email.id);
console.log("Name gửi dữ liệu:", email.name);
console.log("Placeholder:", email.placeholder);
console.log("Giá trị thực tế:", email.value);
console.log(
  "Các label được liên kết:",
  [...(email.labels ?? [])].map(label => label.textContent.trim())
);
```

Nếu cấu trúc đúng, danh sách label của ô email sẽ chứa **“Email liên hệ (bắt buộc)”**. `email.placeholder` có thể là `ten@vidu.vn`, còn `email.value` sẽ là chuỗi người dùng thực sự nhập. Khi chưa nhập gì, `email.value` là chuỗi rỗng chứ không phải placeholder.

Để kiểm tra các phần tử trùng `id`:

```js
const ids = [...document.querySelectorAll("[id]")]
  .map(element => element.id);

const duplicated = [...new Set(
  ids.filter((id, index) => ids.indexOf(id) !== index)
)];

console.log("ID trùng:", duplicated);
```

Kết quả mong đợi là `[]`. Tuy nhiên, không trùng id **không có nghĩa** mọi trường đã có nhãn đúng; cần kiểm tra tiếp quan hệ `labels` và tên truy cập.

### 11.3. Phân biệt placeholder và giá trị qua FormData

```js
const form = document.querySelector("form");
const data = new FormData(form);

console.log("Email trong dữ liệu form:", data.get("email"));
console.log("Mã bài học:", data.get("lessonCode"));
console.log("Tất cả cặp tên/giá trị:", [...data.entries()]);
```

`FormData` lấy dữ liệu từ điều khiển đủ điều kiện tại thời điểm kiểm tra, **không lấy placeholder làm giá trị mặc định**. Nếu người dùng chưa điền email, giá trị của trường là rỗng; việc form có được gửi thành công hay không còn chịu ràng buộc `required` và cách xử lý ở server. Khởi tạo FormData bằng JavaScript **không phải hành động submit**.

### 11.4. Accessibility Tree và trình đọc màn hình

Trong **Developer Tools → Elements/Accessibility** (tên có thể khác theo trình duyệt):

- Chọn ô email, kiểm tra **Role** thường là textbox và **Name** là “Email liên hệ (bắt buộc)”.
- Nếu có `aria-describedby`, kiểm tra **Description** chứa lời hướng dẫn đúng.
- Kiểm tra trạng thái `required` hoặc `invalid` khi phù hợp.
- Nếu tên truy cập đang trùng placeholder nhưng không có label, **đừng coi đó là kết quả đạt yêu cầu**; cần thêm nhãn nhìn thấy được.
- Khi có công nghệ hỗ trợ, thử nhập rồi quay lại trường để xác nhận tên vẫn có nghĩa và không bị lặp khó hiểu.

Cách công nghệ hỗ trợ công bố placeholder hay mô tả có thể khác nhau; vì thế hãy ưu tiên thiết kế HTML rõ nghĩa thay vì dựa vào một cách phát âm riêng của một phần mềm.

## 12. Những lỗi thường gặp

| Cách làm chưa phù hợp | Vì sao có vấn đề? | Hướng sửa |
|---|---|---|
| `<input placeholder="Email">` không có label | Gợi ý biến mất và không tạo tên truy cập ổn định. | Dùng `<label for="email">` khớp `id="email"`. |
| Chỉ thêm `aria-label` và không có chữ nhãn nhìn thấy | Người dùng nhìn, giọng nói hoặc cần xem lại thông tin có thể khó dùng. | Ưu tiên label hiển thị cho trường nhập thông thường. |
| `placeholder="Mật khẩu gồm 12 ký tự..."` là hướng dẫn duy nhất | Quy tắc có thể biến mất khi gõ. | Đặt quy tắc trong văn bản luôn hiển thị, liên kết `aria-describedby`. |
| `<label for="hoTen">` nhưng input có `id="hoten"` | Giá trị `for` và `id` không khớp. | Dùng một định danh chính xác, duy nhất. |
| Hai ô dùng chung `id` | Nhãn và script có thể kết nối sai điều khiển. | Tạo id riêng cho mỗi ô. |
| Dùng `name` thay `id` để kết nối label | `for` liên kết theo id, không theo name. | Giữ cả hai thuộc tính đúng vai trò. |
| Điền ví dụ vào `value` thay vì placeholder | Ví dụ trở thành dữ liệu mặc định có thể được gửi. | Dùng placeholder cho gợi ý, value chỉ khi muốn giá trị thật ban đầu. |
| Dùng `<select placeholder="...">` | Select không có cách dùng placeholder tương đương. | Dùng label và option lời nhắc phù hợp. |
| Placeholder chỉ ghi “Nhập email” giống hệt label | Không bổ sung thông tin. | Bỏ placeholder hoặc cho ví dụ như `ten@vidu.vn`. |
| Chỉ thay placeholder thành câu báo lỗi | Câu lỗi có thể biến mất lúc sửa dữ liệu. | Hiện lỗi bằng văn bản ngoài điều khiển, liên kết và cập nhật trạng thái. |
| Chỉ đổi màu placeholder để giải quyết accessibility | Màu tốt hơn vẫn không tạo nhãn hoặc tên truy cập. | Giữ label HTML và kiểm tra cả contrast. |
| CSS ẩn label khi có giá trị | Người dùng khó xác định trường đã điền. | Dùng label luôn hiện hoặc floating label được kiểm thử kỹ. |
| Dùng pseudo-element CSS làm nhãn duy nhất | Văn bản do CSS tạo không thay thế đáng tin cậy cấu trúc label. | Viết label trong HTML. |
| Dựa vào `title` tooltip thay label | Tooltip không nhìn thấy ổn định với mọi cách tương tác. | Dùng label và mô tả HTML. |
| Tin rằng placeholder kiểm tra dữ liệu | Không có tác dụng xác thực hoặc bảo mật. | Dùng thuộc tính ràng buộc phù hợp và kiểm tra server. |

## 13. Bài tập thực hành

### Bài 1 — Tạo nhãn độc lập

Hãy xây dựng biểu mẫu `GET /tim-kiem` với hai điều khiển:

1. **Từ khóa tìm kiếm**: `name="q"`, placeholder “Ví dụ: HTML ngữ nghĩa”.
2. **Mã bài học**: `name="lessonCode"`, placeholder “Ví dụ: HTML-005”.

Yêu cầu: cả hai trường có `id` riêng và `<label for>` khớp; thêm nút “Tìm kiếm”. Thử nhập và xóa giá trị rồi xác nhận nhãn không biến mất.

### Bài 2 — Chọn loại văn bản đúng

Với mỗi câu sau, quyết định nên đặt ở **label**, **placeholder**, **hướng dẫn bên ngoài** hay **thông báo lỗi**:

1. “Địa chỉ email liên hệ”.
2. “ten@vidu.vn”.
3. “Dùng địa chỉ email bạn có thể truy cập để nhận kết quả”.
4. “Email chưa đúng định dạng. Hãy kiểm tra lại”.
5. “Mã đơn hàng”.
6. “Ví dụ: DH-2048”.

Giải thích vì sao các câu (3) và (4) không nên là placeholder duy nhất.

### Bài 3 — Sửa lỗi biểu mẫu

Cho đoạn HTML:

```html
<form action="/dang-ky" method="post">
  <input
    id="contact"
    name="email"
    type="email"
    placeholder="Email của bạn">

  <label for="ma">Mã học viên</label>
  <input
    id="student-code"
    name="studentCode"
    placeholder="Mã phải gồm 6 chữ số">

  <textarea
    name="note"
    placeholder="Ghi chú cho giảng viên"></textarea>

  <button>Gửi</button>
</form>
```

Yêu cầu:

- Thêm nhãn thật cho email và textarea.
- Sửa `for`/`id` của mã học viên.
- Chuyển quy tắc “6 chữ số” ra văn bản hướng dẫn; có thể giữ một ví dụ ngắn trong placeholder.
- Bổ sung `type="submit"` tường minh cho nút.
- Giải thích tác động nếu CSS hoặc JavaScript không chạy.

### Bài 4 — Kiểm tra tên truy cập và dữ liệu gửi

Dùng biểu mẫu từ bài 1, sau đó:

1. Mở Elements và Accessibility Tree để kiểm tra **Name** của từng điều khiển.
2. Nhấp label để quan sát focus.
3. Dùng `document.querySelector("input").labels` để xem nhãn liên kết.
4. Dùng `new FormData(form).get("q")` khi ô từ khóa còn rỗng rồi khi đã nhập “HTML”.
5. Xác nhận placeholder **không tự biến thành giá trị gửi**.
6. Tắt CSS, thử zoom lớn và kiểm tra nhãn có còn rõ không.

### Bài 5 — Đánh giá mẫu nhãn nổi

Một giao diện đặt nhãn bằng CSS ở vị trí của placeholder, và **ẩn hoàn toàn nhãn sau khi có dữ liệu**. Hãy chỉ ra ít nhất ba vấn đề có thể xảy ra đối với người dùng cần sửa biểu mẫu, công nghệ hỗ trợ hoặc người dùng khi CSS tải lỗi. Đề xuất cách sửa mà vẫn giữ một `<label>` thật trong HTML.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Một cách viết:

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa tìm kiếm</label>
  <input
    id="tu-khoa"
    name="q"
    type="search"
    placeholder="Ví dụ: HTML ngữ nghĩa">

  <label for="ma-bai-hoc">Mã bài học</label>
  <input
    id="ma-bai-hoc"
    name="lessonCode"
    type="text"
    placeholder="Ví dụ: HTML-005">

  <button type="submit">Tìm kiếm</button>
</form>
```

**Bài 2:** (1) và (5) là **label**; (2) và (6) là **placeholder**; (3) là **hướng dẫn bên ngoài**; (4) là **thông báo lỗi bằng chữ**. Quy tắc và lỗi cần tồn tại khi người dùng nhập hoặc quay lại ô.

**Bài 3:** Ví dụ sửa:

```html
<form action="/dang-ky" method="post">
  <label for="contact">Email liên hệ</label>
  <input
    id="contact"
    name="email"
    type="email"
    placeholder="ten@vidu.vn">

  <label for="student-code">Mã học viên</label>
  <input
    id="student-code"
    name="studentCode"
    type="text"
    inputmode="numeric"
    placeholder="Ví dụ: 123456"
    aria-describedby="quy-tac-ma">
  <p id="quy-tac-ma">Mã học viên gồm 6 chữ số.</p>

  <label for="note">Ghi chú cho giảng viên</label>
  <textarea
    id="note"
    name="note"
    placeholder="Ví dụ: Tôi cần hỗ trợ phần biểu mẫu."></textarea>

  <button type="submit">Gửi</button>
</form>
```

`inputmode="numeric"` chỉ gợi ý bàn phím số trên thiết bị phù hợp, **không kiểm tra đủ sáu chữ số**. Server cần kiểm tra định dạng thật. Khi không có CSS/JS, nhãn và hướng dẫn vẫn có mặt.

**Bài 4:** Thuộc tính `labels` phải trả nhãn thực của ô. Nếu `q` chưa được nhập, `FormData.get("q")` thường là chuỗi rỗng; khi đã nhập “HTML”, nó là `HTML`. Placeholder không được coi là một giá trị.

**Bài 5:** Nhãn bị ẩn khiến người dùng không biết mình đang sửa trường nào; có thể làm mối liên hệ giữa tên nhìn thấy và tên truy cập khó xác định; hiệu ứng có thể chồng lấp khi zoom hoặc CSS lỗi. Hãy giữ label trong HTML, đảm bảo label luôn nhận biết được và kiểm tra bố cục trên thiết bị thực.

</details>

## 14. Ghi nhớ và tài liệu tham khảo

- `placeholder` là **gợi ý ngắn trong điều khiển**, thường xuất hiện khi chưa có giá trị; **không phải nhãn ổn định**.
- Mỗi điều khiển nhập cần **tên rõ nghĩa**. Với trường nhập thông thường, ưu tiên `<label for="...">` trỏ đến `id` duy nhất.
- `name` là tên khóa gửi dữ liệu; `value` là giá trị; `placeholder` **không tự gửi dữ liệu**.
- Hướng dẫn dài và quy tắc nhập cần hiển thị **ngoài ô nhập**; `aria-describedby` có thể liên kết hướng dẫn/lỗi với điều khiển.
- `::placeholder` và `:placeholder-shown` chỉ giúp tạo kiểu; không thay ngữ nghĩa HTML, xác thực hoặc tên truy cập.
- Khi dùng floating label, không làm mất khả năng nhận diện nhãn sau khi nhập. Kiểm tra bằng bàn phím, Accessibility Tree, tắt CSS/JS và đối chiếu dữ liệu gửi lên server.

Tài liệu tham khảo:

- [HTML Standard — The placeholder attribute](https://html.spec.whatwg.org/multipage/input.html#the-placeholder-attribute)
- [HTML Standard — The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element)
- [MDN — HTML attribute: placeholder](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/placeholder)
- [MDN — HTML label element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/label)
- [W3C WAI — Forms Tutorial: Labels](https://www.w3.org/WAI/tutorials/forms/labels/)
- [W3C WCAG 2.2 — Understanding Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html)
