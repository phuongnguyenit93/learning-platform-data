# Chọn điều khiển theo ý nghĩa dữ liệu thay vì chỉ theo bàn phím mong muốn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn phần tử và thuộc tính biểu mẫu theo **ý nghĩa dữ liệu**, thay vì chỉ theo kiểu bàn phím mà điện thoại có thể hiển thị.
- Phân biệt `type`, `inputmode`, `autocomplete` và các ràng buộc như `required`, `min`, `max`, `step`, `minlength`, `maxlength` và `pattern`.
- Nhận biết sự khác nhau giữa **số dùng để tính toán** và **chuỗi ký tự trông giống số**, chẳng hạn mã bưu chính, số điện thoại, mã phòng hoặc mã đặt lịch.
- Chọn `input`, `textarea`, `select`, nhóm `radio` và `checkbox` phù hợp với loại câu trả lời.
- Tạo nhãn, hướng dẫn, nhóm câu hỏi và thông báo lỗi để người dùng bàn phím, công nghệ hỗ trợ hoặc thiết bị di động đều sử dụng được.
- Hiểu rằng trình duyệt quyết định giao diện bàn phím và công cụ nhập thực tế; không thể đảm bảo một bố cục bàn phím chỉ bằng HTML.
- Giữ biểu mẫu hữu ích khi JavaScript không tải hoặc mạng chậm, đồng thời hiểu vì sao máy chủ vẫn phải kiểm tra lại mọi dữ liệu được gửi.

## 1. Đặt đúng câu hỏi trước khi chọn điều khiển

Giả sử một trang cho thuê yêu cầu người dùng nhập các thông tin sau:

- Họ tên người thuê.
- Số điện thoại liên hệ.
- Mã bưu chính.
- Số người dự kiến ở.
- Ngày mong muốn chuyển vào.
- Khu vực cần tìm phòng.
- Nội dung ghi chú.

Trên điện thoại, một số trường có thể đều khiến bạn muốn hiển thị **bàn phím số**. Nhưng điều đó **không có nghĩa tất cả đều là dữ liệu kiểu số**:

| Dữ liệu | Bản chất | Có thực hiện phép toán trên giá trị không? |
| --- | --- | --- |
| Số người ở | Số lượng nguyên | Có: so sánh giới hạn, tính sức chứa. |
| Số điện thoại | Định danh liên hệ, có thể có dấu `+`, khoảng trắng và số 0 đầu | Không cộng/trừ như một số. |
| Mã bưu chính | Mã định danh, có thể có số 0 đầu hoặc chữ tùy quốc gia | Không dùng để tính toán. |
| Mã phòng `P-0012` | Mã tra cứu | Không dùng để tính toán. |
| Giá thuê | Số tiền có đơn vị và quy tắc làm tròn | Có, nhưng cần quy tắc tiền tệ và đơn vị rõ. |
| Ngày chuyển vào | Ngày lịch | Có quy tắc ngày, không phải một chuỗi chữ số tùy ý. |
| Khu vực tìm phòng | Một lựa chọn từ tập giá trị được phép | Thường chọn từ danh sách thay vì gõ mã. |

**Nguyên tắc:** trước tiên hãy hỏi *“Người dùng đang cung cấp loại thông tin nào?”*, sau đó mới hỏi *“Điều khiển nào giúp họ nhập thông tin ấy nhanh và ít sai hơn?”*.

Nếu chọn `type="number"` cho số điện thoại chỉ vì muốn bàn phím số, bạn đang thay đổi **ý nghĩa và hành vi** của điều khiển. Trình duyệt có thể coi giá trị là số, không phù hợp với dấu `+`, khoảng trắng hoặc số 0 đầu. Đó là lỗi mô hình hóa dữ liệu, không đơn thuần là vấn đề giao diện.

## 2. Ba lớp khác nhau: ý nghĩa, cách nhập và kiểm tra

Một ô nhập có thể có những thuộc tính phục vụ mục đích riêng:

```html
<label for="ma-buu-chinh">Mã bưu chính</label>
<input
  id="ma-buu-chinh"
  name="ma_buu_chinh"
  type="text"
  inputmode="numeric"
  autocomplete="postal-code"
>
```

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `type` | Xác định **loại điều khiển/dữ liệu** và những hành vi gốc của trình duyệt. | `text`, `email`, `tel`, `number`, `date`. |
| `inputmode` | Gợi ý **kiểu bàn phím nhập** trên thiết bị hỗ trợ. | `numeric`, `decimal`, `tel`, `email`. |
| `autocomplete` | Gợi ý **loại thông tin có thể điền sẵn** từ trình duyệt hoặc trình quản lý dữ liệu. | `name`, `email`, `tel`, `postal-code`. |
| `name` | Tên trường khi gửi dữ liệu biểu mẫu. | `ma_buu_chinh`. |
| `id` và `label for` | Liên kết nhãn hiển thị với điều khiển. | `for="ma-buu-chinh"`. |
| Thuộc tính ràng buộc | Giúp kiểm tra dữ liệu **ngay phía trình duyệt**. | `required`, `pattern`, `min`, `max`. |

Trong ví dụ, `type="text"` giữ mã bưu chính như một chuỗi; `inputmode="numeric"` chỉ **gợi ý bàn phím số** nếu khu vực hỗ trợ chỉ dùng chữ số; `autocomplete="postal-code"` nói với trình duyệt đây là mã bưu chính. Máy chủ vẫn phải kiểm tra quy tắc mã bưu chính cho quốc gia/khu vực liên quan.

### `inputmode` không phải `type`

`inputmode` là một thuộc tính toàn cục cho nội dung có thể chỉnh sửa, thường dùng với `input` hoặc `textarea`. Nó không biến `input type="text"` thành `type="number"`, không tự kiểm tra số và không giới hạn tuyệt đối những ký tự người dùng có thể nhập.

```html
<!-- Vẫn là giá trị văn bản, dù có gợi ý bàn phím số -->
<input type="text" inputmode="numeric" name="ma_dinh_danh">
```

Người dùng vẫn có thể dán một chuỗi, dùng bàn phím phần cứng, công nghệ hỗ trợ hoặc gửi request không thông qua trang. Chỉ dựa vào `inputmode="numeric"` để tin dữ liệu đã là số là sai.

### `autocomplete` không phải bộ kiểm tra dữ liệu

`autocomplete="email"` giúp trình duyệt gợi ý điền địa chỉ email, nhưng không đảm bảo email được điền là hiện hành hay đã được xác minh. `autocomplete="tel"` giúp điền thông tin liên hệ, nhưng cũng không chứng minh người gửi sở hữu số điện thoại đó.

Giá trị `autocomplete` nên phản ánh mục đích dữ liệu. Không dùng `autocomplete="tel"` cho mã đơn hàng chỉ vì mã cũng có chữ số.

## 3. Bảng quyết định nhanh theo ý nghĩa dữ liệu

Đây là **gợi ý xuất phát**, không phải quy tắc cứng cho mọi quốc gia hoặc mọi nghiệp vụ:

| Người dùng cần nhập | Điều khiển thường phù hợp | Thuộc tính bổ sung cân nhắc | Lý do |
| --- | --- | --- | --- |
| Họ tên | `input type="text"` | `autocomplete="name"` | Dữ liệu văn bản có thể chứa dấu, khoảng trắng. |
| Email liên hệ | `input type="email"` | `autocomplete="email"` | Ngữ nghĩa email và kiểm tra cú pháp cơ bản. |
| Số điện thoại | `input type="tel"` | `autocomplete="tel"` | Định danh liên hệ, không phải số để tính toán. |
| Website cá nhân | `input type="url"` | `autocomplete="url"` | URL với kiểm tra cú pháp cơ bản. |
| Từ khóa tìm phòng | `input type="search"` | `enterkeyhint="search"` khi phù hợp | Trường tìm kiếm, có thể có hành vi UI riêng. |
| Mã bưu chính chủ yếu bằng số | `input type="text"` | `inputmode="numeric" autocomplete="postal-code"` | Giữ số 0 đầu và tính chất mã. |
| Mã căn `P-0012` | `input type="text"` | Có thể dùng `autocapitalize="off"` khi phù hợp | Mã gồm chữ, dấu và số. |
| Số người ở | `input type="number"` | `min`, `max`, `step="1"` | Số lượng có giới hạn và có thể tính toán. |
| Số tiền | `number` hoặc `text` tùy định dạng nhập | `step` hoặc `inputmode="decimal"` | Giá trị định lượng nhưng có quy tắc tiền tệ/locale. |
| Ngày chuyển vào | `input type="date"` | `min`, `max` nếu có quy tắc | Ngày lịch thực. |
| Giờ hẹn | `input type="time"` hoặc `select` | Giới hạn khung giờ thực tế | Thời điểm trong ngày hoặc tập ca hẹn. |
| Một khu vực trong danh sách hữu hạn | `select` hoặc nhóm `radio` | `required` và nhãn rõ | Lựa chọn trong tập giá trị. |
| Nhiều tiện ích quan tâm | Nhóm `checkbox` | `fieldset`, `legend` | Có thể chọn đồng thời nhiều giá trị. |
| Ghi chú nhiều dòng | `textarea` | `rows`, `maxlength` | Nội dung có thể gồm câu và đoạn. |
| Mật khẩu | `input type="password"` | `autocomplete="new-password"` hoặc `current-password` | Che cách trình bày khi nhập; không bảo mật kết nối thay HTTPS. |
| Tệp ảnh hiện trạng | `input type="file"` | `accept`, `multiple` nếu được phép | Chọn tệp, cần xử lý và kiểm tra ở server. |

Chỉ chọn `type` từ hình dáng bàn phím là bỏ qua bản chất của dữ liệu. Một điều khiển tốt phải phù hợp **kiểu thông tin, bộ quy tắc nhập, mô hình thao tác và khả năng tiếp cận**.

## 4. Số lượng để tính toán khác mã có chữ số

### Số lượng: dùng `type="number"` khi thật sự là số

Ví dụ giới hạn số người tới xem phòng:

```html
<label for="so-nguoi">Số người đến xem phòng</label>
<input
  id="so-nguoi"
  name="so_nguoi"
  type="number"
  min="1"
  max="5"
  step="1"
  required
>
```

`type="number"` phù hợp vì:

- Giá trị mang nghĩa **số lượng** và cần nằm trong khoảng 1–5.
- `min`/`max` hỗ trợ giới hạn ở trình duyệt.
- `step="1"` thể hiện yêu cầu số nguyên theo bước hợp lệ.
- Trình duyệt có thể hiển thị bộ tăng/giảm số hoặc bàn phím nhập phù hợp, tùy nền tảng.

Nhưng một số trình duyệt có thể cho phép nhập các ký tự liên quan đến cú pháp số như dấu trừ, dấu thập phân hoặc `e` trong lúc người dùng nhập. **Việc có thể gõ một ký tự không có nghĩa form sẽ coi toàn bộ giá trị là hợp lệ khi gửi**. Máy chủ phải xác nhận đó là số nguyên trong khoảng được phép, không tin kiểm tra HTML.

### Mã định danh: giữ ở dạng chuỗi

Ví dụ số phòng, mã đặt lịch hoặc mã bưu chính:

```html
<label for="ma-phong">Mã phòng</label>
<input
  id="ma-phong"
  name="ma_phong"
  type="text"
  value="P-0012"
  autocapitalize="off"
  spellcheck="false"
>

<label for="ma-buu-chinh">Mã bưu chính</label>
<input
  id="ma-buu-chinh"
  name="ma_buu_chinh"
  type="text"
  inputmode="numeric"
  autocomplete="postal-code"
>
```

Mã `0012` và số `12` **không nhất thiết là cùng một mã**. Nếu đưa mã vào điều khiển số rồi chuyển thành số học, số 0 đầu có thể bị mất trong quá trình xử lý. Một mã có thể chứa chữ cái, dấu gạch nối hoặc số 0 đầu; phép cộng/trừ không mang ý nghĩa.

Với mã bưu chính, nhiều quốc gia sử dụng cả chữ cái và chữ số. Nếu dịch vụ chỉ nhắm một khu vực có mã toàn số thì `inputmode="numeric"` có thể thuận tiện; nếu chấp nhận mã quốc tế, `inputmode="text"` hoặc không khai báo sẽ tránh gây khó khi nhập chữ. **Không chọn bàn phím số rồi vô tình làm mã của một quốc gia khác khó nhập**.

### Số điện thoại: `tel`, không phải `number`

```html
<label for="dien-thoai">Số điện thoại liên hệ</label>
<input
  id="dien-thoai"
  name="dien_thoai"
  type="tel"
  autocomplete="tel"
  placeholder="Ví dụ: +84 9xx xxx xxx"
>
```

`type="tel"` thể hiện **ý nghĩa số điện thoại**, thường khiến thiết bị di động gợi ý bàn phím phù hợp với số điện thoại. Khác với `type="email"`, `type="tel"` **không tự xác thực một định dạng điện thoại toàn cầu duy nhất**: quy ước số điện thoại khác nhau theo quốc gia, cách nhập có thể chứa dấu `+`, khoảng trắng, dấu ngoặc hoặc dấu gạch nối.

Máy chủ phải áp dụng quy tắc đúng với hệ thống: chẳng hạn chấp nhận mã quốc gia, chuẩn hóa có kiểm soát và xác minh số nếu nghiệp vụ đòi hỏi. **Không dùng `type="number"`** cho số điện thoại vì số điện thoại là chuỗi định danh, không phải con số dùng để tính toán.

### Tiền thuê và dữ liệu thập phân

Giá thuê có bản chất định lượng nhưng cách nhập có thể khác nhau theo quốc gia: `5.500.000`, `5500000` hoặc số có phần thập phân.

Nếu ứng dụng chấp nhận **số nguyên đồng Việt Nam** không có dấu phân nhóm:

```html
<label for="ngan-sach">Ngân sách tối đa (đồng/tháng)</label>
<input
  id="ngan-sach"
  name="ngan_sach"
  type="number"
  min="0"
  step="1"
  placeholder="Ví dụ: 5500000"
>
```

Nếu thiết kế yêu cầu người dùng nhập **chuỗi tiền có định dạng địa phương** rồi parse theo quy tắc riêng, có thể dùng `type="text" inputmode="decimal"` kèm hướng dẫn:

```html
<label for="gia-tri">Số tiền (theo định dạng được hướng dẫn)</label>
<p id="goi-y-so-tien">
  Nhập số tiền bằng chữ số; dấu thập phân và đơn vị
  phải theo hướng dẫn của biểu mẫu.
</p>
<input
  id="gia-tri"
  name="gia_tri"
  type="text"
  inputmode="decimal"
  aria-describedby="goi-y-so-tien"
>
```

Khi đó, **đầu vào vẫn là chuỗi**; `inputmode="decimal"` chỉ gợi ý bàn phím cho phép nhập số thập phân. Ứng dụng phải phân tích và kiểm tra giá trị nhất quán ở máy chủ. Không tự xử lý `5.500.000` bằng cách lấy dấu chấm đầu tiên làm dấu thập phân, và không dùng số dấu phẩy động không phù hợp để tính tiền mà không xét độ chính xác.

## 5. Các kiểu cho email, URL, tìm kiếm và mật khẩu

### Email: ý nghĩa liên hệ và kiểm tra cú pháp cơ bản

```html
<label for="email">Email nhận xác nhận</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  maxlength="254"
  required
>
```

`type="email"` có thể hỗ trợ kiểm tra cú pháp và gợi ý bàn phím có dấu `@` trên thiết bị phù hợp. Nhưng kiểm tra cú pháp **không chứng minh hộp thư tồn tại hoặc người gửi sở hữu hộp thư**. Nếu hệ thống cần xác nhận email, phải có quy trình ở máy chủ, ví dụ gửi liên kết hoặc mã xác minh phù hợp.

Đừng viết `type="text" inputmode="email"` chỉ để có bàn phím email nếu dữ liệu thực sự là email: bạn sẽ không nhận được đầy đủ ngữ nghĩa/constraint validation mà `type="email"` cung cấp.

### URL: chọn `url` nếu yêu cầu địa chỉ web

```html
<label for="trang-ca-nhan">Website giới thiệu (không bắt buộc)</label>
<input
  id="trang-ca-nhan"
  name="website"
  type="url"
  autocomplete="url"
  placeholder="https://example.org"
>
```

`type="url"` phù hợp với địa chỉ URL; trình duyệt có thể kiểm tra cú pháp URL ở mức cơ bản và gợi ý bàn phím thuận tiện. Không lấy một URL hợp cú pháp làm bằng chứng nguồn đích an toàn. Nếu backend truy cập URL do người dùng gửi, cần kiểm soát nguồn, giao thức, địa chỉ nội bộ và rủi ro **Server-Side Request Forgery (SSRF)** theo thiết kế hệ thống.

### Tìm kiếm: `search` diễn đạt mục đích khác với `text` chung

```html
<form action="/tim-phong" method="get" role="search">
  <label for="tu-khoa">Từ khóa tìm phòng</label>
  <input
    id="tu-khoa"
    name="q"
    type="search"
    enterkeyhint="search"
  >
  <button type="submit">Tìm phòng</button>
</form>
```

`type="search"` diễn đạt đây là truy vấn tìm kiếm; trình duyệt có thể hiển thị tính năng xóa nhanh hoặc điều chỉnh bàn phím. `enterkeyhint="search"` gợi ý nhãn của phím thực hiện trên bàn phím ảo, **không tự tạo chức năng tìm kiếm**. Liên kết của form vẫn cần `action` và backend thực sự xử lý tham số `q`.

### Mật khẩu: ngữ nghĩa bảo mật và nhập liệu

```html
<label for="mat-khau">Mật khẩu hiện tại</label>
<input
  id="mat-khau"
  name="mat_khau"
  type="password"
  autocomplete="current-password"
  required
>
```

`type="password"` giúp che các ký tự trên màn hình, không có nghĩa giá trị được bảo vệ trong quá trình truyền nếu trang không dùng HTTPS. Với đăng ký hoặc đổi mật khẩu, `autocomplete="new-password"` có thể giúp trình quản lý mật khẩu tạo/lưu giá trị mới.

Đừng đặt `type="text"` chỉ vì muốn người dùng nhìn rõ mật khẩu trong một trường thông thường. Nếu cần tùy chọn hiển thị mật khẩu, có thể thêm điều khiển riêng với nhãn và trạng thái rõ, nhưng phải bảo đảm mật khẩu không vô tình được tiết lộ và việc dùng form không phụ thuộc hoàn toàn vào JavaScript.

### Mã xác minh một lần (OTP)

Mã xác minh thường là **chuỗi** dù chỉ có chữ số, và có thể bắt đầu bằng `0`:

```html
<label for="ma-xac-minh">Mã xác minh 6 chữ số</label>
<input
  id="ma-xac-minh"
  name="ma_xac_minh"
  type="text"
  inputmode="numeric"
  autocomplete="one-time-code"
  pattern="[0-9]{6}"
  maxlength="6"
  required
>
```

`inputmode="numeric"` gợi ý bàn phím số; `pattern="[0-9]{6}"` biểu thị yêu cầu đúng sáu chữ số ASCII trong ví dụ; `maxlength` hạn chế độ dài ở trình duyệt; `autocomplete="one-time-code"` có thể hỗ trợ điền mã theo cơ chế của thiết bị. Máy chủ vẫn phải kiểm tra mã, thời hạn, số lần thử và phiên liên quan.

**Không coi OTP là số học và không lưu/so sánh sau khi ép sang số.** Mã `004251` phải giữ nguyên sáu ký tự. Khi dịch vụ hỗ trợ OTP có cả chữ, phải thay đổi `inputmode` và `pattern` cho phù hợp; đừng áp dụng bài mẫu sáu chữ số cho mọi hệ thống.

## 6. Ngày, giờ và thời gian: chọn ý nghĩa trước giao diện

Một ngày chuyển vào khác với một số gồm tám chữ số. Nếu muốn chọn **ngày lịch**:

```html
<label for="ngay-chuyen">Ngày dự kiến chuyển vào</label>
<input
  id="ngay-chuyen"
  name="ngay_chuyen"
  type="date"
  required
>
```

`type="date"` cho trình duyệt biết giá trị là ngày. Trình duyệt có thể cung cấp bộ chọn lịch, một giao diện nhập khác, hoặc hỗ trợ khác nhau tùy hệ điều hành. **Không tự tạo ra bàn phím số** bằng `inputmode="numeric"` rồi mong nó tự kiểm tra ngày hợp lệ.

Các loại thời gian cần phân biệt:

| Dữ liệu | Điều khiển có thể dùng | Cần hiểu |
| --- | --- | --- |
| Ngày chuyển vào | `type="date"` | Ngày lịch, giá trị biểu mẫu thường theo dạng `YYYY-MM-DD`. |
| Giờ mong muốn | `type="time"` | Giờ trong ngày, không tự gắn múi giờ. |
| Ngày và giờ tại địa phương | `type="datetime-local"` | Không tự chứa thông tin múi giờ. |
| Khung giờ chỉ có “Sáng/Chiều” | `select` hoặc nhóm `radio` | Lựa chọn nghiệp vụ, không phải một thời điểm chính xác. |
| Tháng thanh toán | `type="month"` nếu phù hợp | Không tương đương một ngày bất kỳ. |

Ví dụ chọn một ca hẹn trong tập cho phép:

```html
<label for="ca-xem">Khung giờ xem phòng</label>
<select id="ca-xem" name="ca_xem" required>
  <option value="">Chọn khung giờ</option>
  <option value="sang">Buổi sáng</option>
  <option value="chieu">Buổi chiều</option>
</select>
```

Trong trường hợp này, `type="time"` có thể cho phép người dùng nhập những giờ mà bên cho thuê **không hỗ trợ**. Lựa chọn từ danh sách phù hợp hơn bản chất dữ liệu: đây là **ca phục vụ đã định nghĩa**, không phải giờ tùy ý.

Giới hạn `min`/`max` trên trường ngày có thể giúp trình duyệt phản hồi sớm, nhưng lịch có thể thay đổi sau khi trang được mở. Máy chủ phải kiểm tra ngày có thật, múi giờ kinh doanh, thời điểm còn được đặt và khả năng nhận lịch tại lúc xử lý.

## 7. Một lựa chọn, nhiều lựa chọn hay nội dung tự do?

Không phải câu hỏi nào cũng nên dùng `input type="text"`. Cách nhập phù hợp còn phụ thuộc **cấu trúc câu trả lời**.

### Một lựa chọn trong tập nhỏ: radio

```html
<fieldset>
  <legend>Hình thức liên hệ mong muốn</legend>

  <label>
    <input type="radio" name="lien_he" value="email" required>
    Qua email
  </label>

  <label>
    <input type="radio" name="lien_he" value="dien-thoai">
    Qua điện thoại
  </label>
</fieldset>
```

Hai radio dùng cùng `name="lien_he"` nên tạo thành **một nhóm chọn một**. `fieldset`/`legend` truyền đạt câu hỏi chung. Dùng radio khi người dùng cần thấy nhanh các lựa chọn ít và loại trừ nhau.

### Một lựa chọn trong tập dài: select

```html
<label for="khu-vuc">Khu vực muốn thuê</label>
<select id="khu-vuc" name="khu_vuc" required>
  <option value="">Chọn khu vực</option>
  <option value="quan-3">Quận 3</option>
  <option value="quan-7">Quận 7</option>
  <option value="thu-duc">Thủ Đức</option>
</select>
```

`select` giới hạn các lựa chọn được trình bày và tiết kiệm không gian khi có nhiều mục. Nhưng danh sách có quá nhiều giá trị có thể khó duyệt; khi đó nên cân nhắc tìm kiếm có gợi ý hoặc mô hình chọn khác, đồng thời kiểm tra khả năng tiếp cận.

### Nhiều lựa chọn độc lập: checkbox

```html
<fieldset>
  <legend>Tiện ích bạn quan tâm</legend>

  <label>
    <input type="checkbox" name="tien_ich" value="wifi">
    Wi-Fi
  </label>

  <label>
    <input type="checkbox" name="tien_ich" value="bai-xe">
    Chỗ để xe
  </label>

  <label>
    <input type="checkbox" name="tien_ich" value="may-lanh">
    Máy lạnh
  </label>
</fieldset>
```

Các checkbox cho phép **chọn đồng thời nhiều tiện ích**. Trường lặp tên `tien_ich` có thể tạo nhiều cặp tên–giá trị trong dữ liệu gửi; máy chủ phải xử lý theo quy tắc danh sách.

Đừng dùng radio để hỏi “Những tiện ích nào bạn quan tâm?” nếu người dùng cần chọn nhiều. Ngược lại, đừng dùng ba checkbox cho ba lựa chọn “Email / Điện thoại / Không liên hệ” nếu câu hỏi thực chất chỉ cho phép một phương án.

### Nhiều dòng: textarea

```html
<label for="ghi-chu">Ghi chú cho người cho thuê</label>
<textarea
  id="ghi-chu"
  name="ghi_chu"
  rows="4"
  maxlength="500"
></textarea>
```

`textarea` phù hợp với câu trả lời dài, có thể chứa nhiều dòng. `rows` gợi ý chiều cao ban đầu, **không phải giới hạn số dòng**. `maxlength` có thể giới hạn độ dài theo quy tắc trình duyệt, nhưng backend vẫn cần giới hạn dữ liệu gửi lên.

Nếu người dùng chỉ nhập tên phòng ngắn hoặc một mã, không cần dùng `textarea` chỉ để hiển thị ô lớn.

## 8. `inputmode`: các gợi ý bàn phím và điều cần tránh

Giá trị thường gặp của `inputmode`:

| Giá trị | Ý định | Ví dụ thích hợp |
| --- | --- | --- |
| `text` | Bàn phím nhập văn bản thông thường. | Mã có cả chữ và số. |
| `numeric` | Bàn phím thiên về chữ số. | OTP toàn số, mã bưu chính chỉ số. |
| `decimal` | Bàn phím có thao tác nhập số thập phân. | Số đo hoặc giá trị thập phân lưu dưới dạng văn bản. |
| `tel` | Bàn phím nhập kiểu điện thoại. | Một trường chuỗi cần nhập dạng số điện thoại. |
| `email` | Bàn phím hỗ trợ email. | Địa chỉ email trên thiết bị hỗ trợ. |
| `url` | Bàn phím hỗ trợ URL. | Trường URL. |
| `search` | Bàn phím phục vụ truy vấn tìm kiếm. | Từ khóa tìm kiếm. |
| `none` | Gợi ý không hiển thị bàn phím ảo. | Chỉ khi có cơ chế nhập khác thực sự dùng được. |

**Quan trọng:** danh sách trên là gợi ý cho user agent, không phải quy tắc bắt buộc. Bàn phím thật do trình duyệt, hệ điều hành, ngôn ngữ, cài đặt, thiết bị nhập và công nghệ hỗ trợ quyết định.

Ví dụ nhập chuỗi mã chỉ có sáu chữ số:

```html
<label for="ma-don">Mã đơn gồm 6 chữ số</label>
<input
  id="ma-don"
  name="ma_don"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  maxlength="6"
  required
>
```

`type="text"` giữ nguyên số 0 đầu. `inputmode="numeric"` gợi ý bàn phím thuận tiện. `pattern` giúp trình duyệt kiểm tra đúng sáu chữ số ASCII khi áp dụng; không phải một cơ chế bảo mật. Backend kiểm tra và đối chiếu mã với dữ liệu thật.

### Không dùng `inputmode="none"` để ngăn người dùng sửa dữ liệu

`inputmode="none"` có thể ẩn bàn phím ảo trên một số thiết bị. Nhưng nó **không** đặt điều khiển thành chỉ đọc, không ngăn dán dữ liệu, không ngăn bàn phím phần cứng và có thể cản trở người dùng nếu họ không có cách nhập thay thế.

Nếu thông tin không thể sửa, cần thiết kế đúng trạng thái: văn bản chỉ để đọc, `readonly` nếu phù hợp hoặc một điều khiển bị vô hiệu hóa theo ý nghĩa thật. Đừng dùng gợi ý bàn phím như một cơ chế kiểm soát quyền hay xác thực.

### `enterkeyhint` cũng chỉ là gợi ý

`enterkeyhint="next"` hoặc `enterkeyhint="search"` có thể gợi ý nhãn phím hành động của bàn phím ảo. Nó **không tự chuyển focus** hoặc gọi endpoint tìm kiếm. Muốn gửi form, hãy dùng `form` có `action`/`method` và nút `type="submit"`.

## 9. Nhãn, hướng dẫn và hỗ trợ tiếp cận

Chọn đúng `type` nhưng không có nhãn là một biểu mẫu chưa hoàn chỉnh. Người dùng cần biết **phải nhập gì**, **vì sao cần nhập** và **làm sao sửa khi sai**.

### Dùng `label` gắn với `id`

```html
<label for="email-lien-he">Email liên hệ</label>
<input
  id="email-lien-he"
  name="email"
  type="email"
  autocomplete="email"
>
```

Kích hoạt nhãn có thể đưa focus tới điều khiển liên quan; công nghệ hỗ trợ có thể dùng nhãn để công bố mục đích trường. **`id` dùng cho liên kết nhãn, còn `name` dùng cho dữ liệu gửi đi**. Đừng chỉ có `name` rồi cho rằng người dùng đã có tên trường dễ hiểu.

### Placeholder không thay thế nhãn

```html
<!-- Không nên chỉ có placeholder -->
<input type="tel" placeholder="Số điện thoại">
```

Khi người dùng bắt đầu nhập, placeholder có thể biến mất. Một số người khó ghi nhớ mục đích trường hoặc phân biệt dữ liệu mẫu với giá trị đã nhập. Đặt `label` nhìn thấy được; dùng placeholder **chỉ để bổ sung ví dụ** khi có ích.

```html
<label for="so-dien-thoai">Số điện thoại liên hệ</label>
<p id="goi-y-dien-thoai">
  Có thể nhập kèm mã quốc gia, ví dụ +84 ...
</p>
<input
  id="so-dien-thoai"
  name="so_dien_thoai"
  type="tel"
  autocomplete="tel"
  aria-describedby="goi-y-dien-thoai"
>
```

`aria-describedby` gắn hướng dẫn bằng văn bản với trường. Nếu có lỗi khi xử lý, có thể bổ sung ID thông báo lỗi vào cùng thuộc tính. Không cần dùng ARIA nếu HTML gốc đã diễn đạt đủ thông tin; ưu tiên `label`, `fieldset`, `legend` trước.

### Câu hỏi theo nhóm phải có tiêu đề nhóm

```html
<fieldset>
  <legend>Bạn muốn nhận phản hồi bằng cách nào?</legend>
  <label><input type="radio" name="kenh" value="email"> Email</label>
  <label><input type="radio" name="kenh" value="tel"> Điện thoại</label>
</fieldset>
```

Người dùng có thể duyệt từng radio và vẫn biết câu hỏi chung. Với checkbox tương tự, `legend` nêu ý nghĩa nhóm. Nếu chỉ đổi các ô radio thành những nút CSS đẹp mắt nhưng không giữ trạng thái và nhãn đúng, giao diện có thể khó thao tác bằng bàn phím/trình đọc màn hình.

### Lỗi cần diễn đạt bằng văn bản

```html
<label for="ma-otp">Mã xác minh</label>
<input
  id="ma-otp"
  name="ma_otp"
  type="text"
  inputmode="numeric"
  aria-invalid="true"
  aria-describedby="loi-ma-otp"
  required
>
<p id="loi-ma-otp">Mã chưa đúng hoặc đã hết hạn. Hãy thử mã mới.</p>
```

`aria-invalid="true"` chỉ dùng khi trường đang có lỗi. Thông báo lỗi phải phản ánh quy tắc thực tế; không chỉ tô viền đỏ hoặc hiển thị dấu chấm than. Khi dùng kiểm tra từ máy chủ, phải trả lại form và hướng dẫn để người dùng sửa được, không phụ thuộc duy nhất vào JavaScript.

## 10. Trình duyệt xử lý nhập liệu, gửi dữ liệu và tạo DOM

Trình duyệt phân tích HTML để tạo DOM và tạo các điều khiển biểu mẫu tương ứng. Dựa trên `type`, nó cung cấp những hành vi gốc như:

- Kiểu nhập hoặc bộ chọn ngày, giờ, số.
- Một số quy tắc kiểm tra hợp lệ.
- Cách hiển thị bàn phím ảo trên thiết bị phù hợp.
- Khả năng điền tự động tùy thuộc `autocomplete` và cài đặt người dùng.
- Tham gia vào quy trình gửi biểu mẫu.

Những hoạt động này **không đồng nhất trên mọi trình duyệt**. Một trường `type="date"` có thể mở lịch trên thiết bị này và có giao diện nhập khác trên thiết bị khác. Một trường `inputmode="numeric"` có thể không thay đổi bàn phím phần cứng.

Khi form gửi, trình duyệt xây dựng dữ liệu từ các điều khiển có `name` theo quy tắc *successful controls*. Không phải mọi thứ trên màn hình đều được gửi:

```html
<form action="/vi-du" method="get">
  <label for="ma">Mã phòng</label>
  <input id="ma" name="ma_phong" type="text" value="P-0012">

  <label for="khach">Số khách</label>
  <input id="khach" name="so_khach" type="number"
         min="1" max="5" step="1" value="2">

  <input id="khong-name" value="Không có name">

  <button type="submit">Tìm</button>
</form>
```

Trong trường hợp bình thường, URL gửi có thể giống:

```text
/vi-du?ma_phong=P-0012&so_khach=2
```

Trường `khong-name` không có `name` nên không tham gia với tên trường. Các checkbox chưa chọn thường không gửi cặp tên–giá trị; các trường `disabled` cũng thường không được gửi. Máy chủ phải kiểm tra dữ liệu nhận được, không tự giả định mọi trường đã xuất hiện đủ.

### Không nhầm thông tin được nhập với thông tin đáng tin

Ngay cả khi trình duyệt kiểm tra `required`, `type="email"` hoặc `pattern`, request có thể được tạo ngoài giao diện hoặc sửa bằng công cụ khác. **Máy chủ phải kiểm tra mọi dữ liệu**: kiểu, độ dài, phạm vi, danh sách cho phép, mã định danh, quyền truy cập và các quy tắc nghiệp vụ.

Ví dụ `input type="hidden" name="gia_thue" value="5000000"` không phải nguồn đáng tin cho số tiền phải thanh toán. Giá hợp lệ cần được lấy từ dữ liệu do máy chủ quản lý. `inputmode`, `autocomplete` và `readonly` cũng không phải cơ chế bảo mật.

## 11. Ví dụ hoàn chỉnh: biểu mẫu tìm phòng và đăng ký tư vấn

Ví dụ dưới đây chọn điều khiển dựa vào **bản chất dữ liệu** và giữ HTML có thể sử dụng khi JavaScript không chạy. Đường dẫn `/yeu-cau-tu-van` chỉ là minh họa; máy chủ thật phải cung cấp endpoint, xác thực và bảo vệ yêu cầu phù hợp.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký tư vấn thuê phòng | Ví dụ</title>
    <style>
      body {
        font: 1rem/1.5 system-ui, sans-serif;
        max-width: 44rem;
        margin: 0 auto;
        padding: 1rem;
      }

      .nhom-truong {
        margin-block: 1rem;
      }

      .nhom-truong > label,
      .nhom-truong > input,
      .nhom-truong > select,
      .nhom-truong > textarea {
        display: block;
      }

      input,
      select,
      textarea,
      button {
        max-width: 100%;
        font: inherit;
      }

      input:focus-visible,
      select:focus-visible,
      textarea:focus-visible,
      button:focus-visible {
        outline: 3px solid #24639b;
        outline-offset: 2px;
      }
    </style>
  </head>

  <body>
    <header>
      <h1>Đăng ký tư vấn thuê phòng</h1>
      <p>
        Điền thông tin liên hệ và nhu cầu tìm phòng.
        Các mục đánh dấu bắt buộc cần được hoàn thành trước khi gửi.
      </p>
    </header>

    <main>
      <form action="/yeu-cau-tu-van" method="post">
        <!-- Trong hệ thống thật, server bổ sung cơ chế chống CSRF phù hợp. -->

        <div class="nhom-truong">
          <label for="ho-ten">Họ và tên (bắt buộc)</label>
          <input
            id="ho-ten"
            name="ho_ten"
            type="text"
            autocomplete="name"
            maxlength="100"
            required
          >
        </div>

        <div class="nhom-truong">
          <label for="email">Email liên hệ (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            maxlength="254"
            required
          >
        </div>

        <div class="nhom-truong">
          <label for="dien-thoai">Số điện thoại liên hệ</label>
          <input
            id="dien-thoai"
            name="dien_thoai"
            type="tel"
            autocomplete="tel"
          >
        </div>

        <div class="nhom-truong">
          <label for="ma-buu-chinh">Mã bưu chính (nếu có)</label>
          <p id="huong-dan-ma">
            Nhập mã theo địa chỉ của bạn; mã có thể bắt đầu bằng số 0.
          </p>
          <input
            id="ma-buu-chinh"
            name="ma_buu_chinh"
            type="text"
            autocomplete="postal-code"
            aria-describedby="huong-dan-ma"
          >
        </div>

        <div class="nhom-truong">
          <label for="so-nguoi">Số người dự kiến ở (bắt buộc)</label>
          <input
            id="so-nguoi"
            name="so_nguoi"
            type="number"
            min="1"
            max="8"
            step="1"
            required
          >
        </div>

        <div class="nhom-truong">
          <label for="ngay-chuyen">Ngày dự kiến chuyển vào</label>
          <input
            id="ngay-chuyen"
            name="ngay_chuyen"
            type="date"
          >
        </div>

        <div class="nhom-truong">
          <label for="khu-vuc">Khu vực quan tâm (bắt buộc)</label>
          <select id="khu-vuc" name="khu_vuc" required>
            <option value="">Chọn khu vực</option>
            <option value="quan-3">Quận 3</option>
            <option value="quan-7">Quận 7</option>
            <option value="thu-duc">Thủ Đức</option>
          </select>
        </div>

        <fieldset>
          <legend>Hình thức liên hệ mong muốn</legend>
          <label>
            <input type="radio" name="kenh_lien_he"
                   value="email" checked>
            Email
          </label>
          <label>
            <input type="radio" name="kenh_lien_he"
                   value="dien-thoai">
            Điện thoại
          </label>
        </fieldset>

        <fieldset>
          <legend>Tiện ích quan tâm (có thể chọn nhiều)</legend>
          <label>
            <input type="checkbox" name="tien_ich" value="wifi">
            Wi-Fi
          </label>
          <label>
            <input type="checkbox" name="tien_ich" value="cho-de-xe">
            Chỗ để xe
          </label>
          <label>
            <input type="checkbox" name="tien_ich" value="may-lanh">
            Máy lạnh
          </label>
        </fieldset>

        <div class="nhom-truong">
          <label for="ghi-chu">Ghi chú thêm</label>
          <textarea
            id="ghi-chu"
            name="ghi_chu"
            rows="4"
            maxlength="500"
          ></textarea>
        </div>

        <button type="submit">Gửi yêu cầu tư vấn</button>
      </form>
    </main>

    <footer>
      <p>Biểu mẫu và các đường dẫn chỉ dùng để minh họa kỹ thuật HTML.</p>
    </footer>
  </body>
</html>
```

### Phân tích các lựa chọn trong ví dụ

1. Họ tên là văn bản có dấu, dùng `type="text"` và `autocomplete="name"`; không dùng `pattern` chỉ chấp nhận chữ Latin không dấu.
2. Email dùng `type="email"` vì dữ liệu mang ý nghĩa địa chỉ email; `autocomplete="email"` hỗ trợ điền nhanh.
3. Số điện thoại dùng `type="tel"` vì có thể gồm mã quốc gia và số 0 đầu; không ép thành số học.
4. Mã bưu chính được giữ ở dạng `text`, vì mã định danh có thể bắt đầu bằng `0` hoặc chứa chữ theo quốc gia. Ví dụ **không ép `inputmode="numeric"`** khi chưa giới hạn quốc gia phục vụ.
5. Số người là số lượng nguyên với `min`, `max`, `step="1"`. Giá trị này cần được kiểm tra lại ở backend.
6. Ngày chuyển vào dùng `type="date"`, nhưng ngày có hợp lệ theo lịch kinh doanh còn phải được xác minh ở máy chủ.
7. Khu vực có tập lựa chọn hữu hạn nên dùng `select`. Máy chủ vẫn phải từ chối giá trị `khu_vuc` tự tạo ngoài danh sách hợp lệ.
8. Hình thức liên hệ là **một lựa chọn** nên dùng radio cùng `name`. Tiện ích là **nhiều lựa chọn** nên dùng checkbox và cho phép lặp `name="tien_ich"`.
9. Ghi chú dài dùng `textarea` thay vì ô text một dòng.
10. `label`, `fieldset`/`legend` và dấu focus giúp form rõ nghĩa khi dùng bàn phím hoặc công nghệ hỗ trợ.
11. `form action` và `method` cho phép gửi dữ liệu bằng HTML gốc. **Mã này không tự tạo backend**; endpoint thật phải triển khai validation, bảo vệ CSRF nếu áp dụng và phản hồi lỗi có thể đọc được.

## 12. Khi bàn phím thực tế khác điều bạn dự đoán

Đừng thiết kế quy trình chỉ chạy được với một bố cục bàn phím ảo cụ thể. Người dùng có thể:

- Mở trang trên desktop với bàn phím phần cứng.
- Sử dụng trình đọc màn hình hoặc nhập bằng giọng nói.
- Dán dữ liệu từ trình quản lý mật khẩu.
- Dùng bàn phím của hệ điều hành có bố cục khác.
- Tắt JavaScript hoặc có kết nối mạng chậm.
- Phóng to trang, đổi cỡ chữ và dùng chế độ tương phản cao.

**Bàn phím là phương tiện nhập, không phải hợp đồng dữ liệu.** Nếu một giá trị bắt buộc có chữ `+`, dấu `-` hoặc chữ cái, đừng cấu hình bàn phím chỉ cho số rồi buộc người dùng đi đường vòng để nhập đúng. Nếu trình duyệt không hỗ trợ gợi ý `inputmode`, trường phải vẫn dùng được bằng cơ chế nhập mặc định.

### Ví dụ dễ mắc lỗi khi “tối ưu bàn phím”

```html
<!-- Sai ý nghĩa: số điện thoại không phải một số để tính -->
<input type="number" name="dien_thoai">

<!-- Sai ý nghĩa: mã căn có thể có số 0 đầu và ký tự -->
<input type="number" name="ma_can">

<!-- Chỉ đổi bàn phím, chưa biểu đạt đúng kiểu email -->
<input type="text" inputmode="email" name="email">

<!-- Không có nhãn, người dùng khó hiểu cần nhập gì -->
<input type="text" inputmode="numeric" placeholder="Nhập số">
```

Các cách viết tốt hơn:

```html
<label for="so-tel">Số điện thoại</label>
<input id="so-tel" name="dien_thoai"
       type="tel" autocomplete="tel">

<label for="ma-can">Mã căn hộ</label>
<input id="ma-can" name="ma_can"
       type="text" autocapitalize="off" spellcheck="false">

<label for="email-dung">Email</label>
<input id="email-dung" name="email"
       type="email" autocomplete="email">
```

Tối ưu bàn phím chỉ là bước cuối. Kiểu dữ liệu, tên trường, nhãn và quy tắc gửi/kiểm tra vẫn là những quyết định quan trọng hơn.

## 13. Kiểm tra tính hợp lệ và phương án khi JavaScript/mạng lỗi

### Constraint validation là tiện ích ở trình duyệt

Giả sử trường số người:

```html
<input name="so_nguoi" type="number"
       min="1" max="8" step="1" required>
```

Trình duyệt có thể phát hiện giá trị rỗng, không phải số hoặc ngoài giới hạn và ngăn thao tác gửi chuẩn của form. Nhưng một request từ phần mềm khác vẫn có thể gửi `so_nguoi=999`. Backend phải kiểm tra:

- Giá trị có mặt và đúng một giá trị hay không.
- Có thể phân tích thành số nguyên hợp lệ không.
- Nằm trong khoảng đã cho phép ở thời điểm xử lý không.
- Có hợp lệ với trạng thái phòng và quy tắc kinh doanh hiện hành không.

Với mã bưu chính, mã phòng và OTP, kiểm tra chuỗi theo quy tắc tương ứng, **không** tự ép sang `Number` rồi để mất số 0 đầu. Với email và số điện thoại, quy tắc xác minh quyền sở hữu liên hệ là một bước riêng ngoài kiểm tra cú pháp.

### Lỗi phải gắn với trường, không chỉ tô màu

Khi máy chủ trả về form có lỗi:

```html
<h1>Chưa gửi được yêu cầu tư vấn</h1>
<p>Vui lòng kiểm tra lại số người dự kiến ở.</p>

<form action="/yeu-cau-tu-van" method="post">
  <!-- Các trường khác phải được dựng lại an toàn ở trang thật -->
  <label for="so-nguoi-loi">Số người dự kiến ở</label>
  <input
    id="so-nguoi-loi"
    name="so_nguoi"
    type="number"
    min="1"
    max="8"
    step="1"
    aria-invalid="true"
    aria-describedby="loi-so-nguoi"
    required
  >
  <p id="loi-so-nguoi">
    Số người phải là số nguyên từ 1 đến 8.
  </p>
  <button type="submit">Gửi lại</button>
</form>
```

`aria-invalid="true"` báo trường đang lỗi; `aria-describedby` tham chiếu tới thông báo bằng văn bản. Ví dụ rút gọn này không bao gồm toàn bộ form sản xuất. Trong thực tế, máy chủ cần dựng lại đầy đủ các trường, giữ dữ liệu không nhạy cảm phù hợp và escape mọi giá trị trước khi đưa lại vào HTML.

### Giữ nội dung cơ bản ngay trong HTML

Nếu toàn bộ form chỉ được tạo sau khi tải một thư viện JavaScript, mạng chậm hoặc lỗi script có thể khiến người dùng không thấy trường nào. Đối với form quan trọng, cân nhắc đưa nhãn, trường và nút gửi vào **HTML ban đầu**, rồi dùng JavaScript để tăng cường:

- Hiển thị gợi ý theo lựa chọn người dùng.
- Cập nhật lịch còn trống.
- Kiểm tra nhanh một số quy tắc.
- Cải thiện giao diện mà không thay cơ chế gửi cơ bản.

Khi ứng dụng cung cấp lựa chọn “Gửi bằng AJAX”, cần bảo đảm có phương án xử lý lỗi mạng, thông báo trạng thái và kiểm tra máy chủ như khi gửi form thông thường. **Không coi JS validation hoặc gợi ý bàn phím là lớp bảo mật.**

## 14. Kiểm thử trên nhiều thiết bị và cách nhập

Một lượt kiểm thử nên bao quát cả **ý nghĩa dữ liệu** và **trải nghiệm nhập**:

| Trường hợp | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Số điện thoại bắt đầu bằng `0` | Nhập rồi gửi qua form thử nghiệm | Giá trị được giữ nguyên như chuỗi, không mất số 0 đầu. |
| Số điện thoại có mã quốc gia | Nhập `+84 ...` | Trường cho phép kiểu ký tự thực tế; backend xử lý theo quy tắc. |
| Mã bưu chính có số 0 đầu | Nhập `00123` | Không ép thành `123`. |
| Mã căn có chữ và dấu | Nhập `P-0012` | Không bị chọn kiểu `number` sai. |
| Số người ngoài phạm vi | Thử `0`, `9`, `1.5` | Trình duyệt phản hồi sớm; backend cũng từ chối nếu nhận được request. |
| Email không đúng cú pháp | Nhập `abc` | `type="email"` cho phản hồi phù hợp khi kiểm tra. |
| OTP sáu chữ số | Nhập `004251` | Chuỗi giữ đủ sáu ký tự, bàn phím chỉ là gợi ý. |
| Khu vực không hợp lệ | Gửi giá trị không thuộc `option` bằng môi trường thử nghiệm | Máy chủ từ chối, không chỉ tin UI. |
| Ngày không tồn tại | Thử một ngày không hợp lệ qua request | Máy chủ từ chối dù có thể qua mặt date picker. |
| Bàn phím phần cứng | Tab, Shift+Tab, nhập, Enter | Không có chức năng nào phụ thuộc duy nhất bàn phím ảo. |
| Phóng to và chữ lớn | 200% hoặc 400% khi phù hợp | Nhãn, thông báo lỗi và điều khiển không bị che/cắt. |
| JavaScript bị tắt | Gửi form HTML tới endpoint thử nghiệm | Form vẫn gửi hoặc có đường làm tác vụ tương đương. |
| Mạng chậm | Thử tải trang và gửi dữ liệu | Người dùng biết trạng thái, không bị mất thông tin cơ bản. |

### Quy trình kiểm tra DevTools

1. Mở trang ở cả màn hình nhỏ và màn hình rộng; kiểm tra từng kiểu điều khiển, không chỉ nhìn màu sắc và bàn phím.
2. Trong DevTools → **Elements**, xác nhận `type`, `inputmode`, `autocomplete`, `name`, `id` và `label for` phù hợp.
3. Dùng bàn phím Tab/Enter để đi qua biểu mẫu; thử các nhóm radio và checkbox.
4. Bật chế độ thiết bị di động hoặc mở thiết bị thật: so sánh bàn phím và bộ chọn ngày. Chế độ giả lập desktop **không phải** bằng chứng bàn phím ảo thực tế sẽ giống hệt.
5. Trong DevTools → **Network**, quan sát request gửi form. Xác nhận trường `name` được gửi với giá trị đúng; mã có số 0 đầu được giữ nguyên.
6. Tắt JavaScript và tải lại; kiểm tra biểu mẫu, nhãn, nút gửi và thông báo lỗi phía máy chủ.
7. Nếu có trình đọc màn hình, kiểm tra tên trường, hướng dẫn, legend của nhóm và lỗi được công bố đúng.

Không cần cố buộc mọi thiết bị hiển thị cùng một giao diện. Một biểu mẫu bền vững là biểu mẫu **chấp nhận nhiều phương thức nhập** và vẫn giữ được đúng ý nghĩa của giá trị.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `type="number"` cho số điện thoại. | Số 0 đầu, dấu `+` và định dạng liên hệ không còn được biểu diễn phù hợp. | Dùng `type="tel"`. |
| Dùng `type="number"` cho mã bưu chính/OTP. | Có thể mất số 0 đầu hoặc bị đối xử như số học. | Dùng `text` và `inputmode="numeric"` khi khu vực/chính sách chỉ có chữ số. |
| Dùng `inputmode="email"` trên `type="text"` thay vì `type="email"` cho địa chỉ email. | Chỉ tối ưu bàn phím nhưng bỏ qua ngữ nghĩa/kiểm tra email gốc. | Dùng `type="email"`, `autocomplete="email"`. |
| Cho rằng `inputmode="numeric"` bảo đảm chỉ nhập số. | Vẫn có thể dán, dùng bàn phím khác hoặc gửi request trực tiếp. | Kiểm tra ràng buộc trình duyệt và ở máy chủ. |
| Dùng `inputmode="none"` để “khóa” trường. | Có thể cản trở nhập, không ngăn sửa dữ liệu thật. | Dùng mô hình chỉ đọc/trạng thái điều khiển đúng nghĩa. |
| Dùng `type="text"` với placeholder cho ngày hẹn. | Thiếu ngữ nghĩa ngày và kiểm tra ngày gốc nếu không có xử lý khác. | Dùng `date` khi phù hợp, hoặc giải pháp nhập ngày có hướng dẫn rõ. |
| Dùng `type="time"` khi chỉ có hai ca Sáng/Chiều. | Người dùng có thể chọn giờ tùy ý không tồn tại trong nghiệp vụ. | Dùng radio/select cho tập ca cho phép. |
| Dùng một ô text yêu cầu nhập nhiều tiện ích phân cách dấu phẩy. | Người dùng dễ viết khác chính tả, khó xử lý lựa chọn. | Dùng checkbox cho tập tiện ích có sẵn. |
| Dùng checkbox cho lựa chọn loại trừ nhau. | Có thể chọn nhiều câu trả lời mâu thuẫn. | Dùng radio với cùng `name`. |
| Dùng một dòng `input` cho ghi chú dài. | Khó nhìn, chỉnh sửa và nhập nhiều đoạn. | Dùng `textarea`. |
| Chỉ dùng placeholder, không có nhãn. | Khó hiểu mục đích trường khi placeholder biến mất. | Dùng `label` và hướng dẫn bổ sung. |
| Không dùng `fieldset`/`legend` cho nhóm radio/checkbox phức tạp. | Người dùng có thể mất ngữ cảnh câu hỏi chung. | Đặt tên nhóm rõ ràng. |
| Dùng `required` như cơ chế bảo mật. | Request không qua trình duyệt vẫn có thể bị sửa. | Kiểm tra dữ liệu và quyền ở máy chủ. |
| Cố tạo mẫu `pattern` cấm mọi ký tự có dấu trong tên người. | Người dùng tiếng Việt có thể bị từ chối oan. | Chỉ áp dụng ràng buộc có cơ sở nghiệp vụ rõ. |
| Lấy giá trị `input type="hidden"` làm giá thuê tin cậy. | Client có thể sửa giá. | Máy chủ tra cứu giá và quyền từ dữ liệu đáng tin. |
| Dùng kiểu bàn phím làm tiêu chí kiểm thử duy nhất. | Bỏ sót nhập bằng bàn phím phần cứng, dán dữ liệu, công nghệ hỗ trợ. | Kiểm thử đa phương thức và nhiều trình duyệt. |

## 16. Bài thực hành: chọn lại điều khiển cho form tìm phòng

Giả sử một trang thu thập các thông tin:

1. **Số điện thoại liên hệ:** có thể bắt đầu bằng `0` hoặc dùng mã quốc gia `+84`.
2. **Mã bưu chính:** trong bài tập này chỉ chấp nhận **đúng năm chữ số ASCII**, có thể bắt đầu bằng `0`.
3. **Số người dự kiến ở:** số nguyên từ **1 đến 6**.
4. **Email:** địa chỉ email liên hệ.
5. **Ngày dự kiến chuyển vào:** một ngày lịch, không phải một chuỗi số tùy ý.
6. **Khu vực:** chọn đúng một trong các giá trị `quan-3`, `quan-7`.
7. **Tiện ích:** có thể chọn đồng thời Wi-Fi và chỗ để xe.
8. **Ghi chú:** có thể gồm nhiều dòng.

Mã ban đầu đang có nhiều lựa chọn chưa phù hợp:

```html
<form action="/tu-van" method="post">
  <p>Số điện thoại</p>
  <input type="number" name="dien_thoai">

  <p>Mã bưu chính</p>
  <input type="number" name="ma_buu_chinh">

  <p>Số người ở</p>
  <input type="tel" name="so_nguoi">

  <p>Email</p>
  <input type="text" inputmode="email" name="email">

  <p>Ngày chuyển vào</p>
  <input type="text" inputmode="numeric" name="ngay_chuyen">

  <p>Khu vực</p>
  <input type="text" name="khu_vuc">

  <p>Tiện ích muốn có</p>
  <input type="text" name="tien_ich">

  <p>Ghi chú</p>
  <input type="text" name="ghi_chu">

  <button>Gửi</button>
</form>
```

### Yêu cầu

1. Nêu vì sao `type="number"` không đúng cho điện thoại và mã bưu chính, dù có thể hiện bàn phím số.
2. Sửa từng trường theo **bản chất dữ liệu**; dùng `inputmode="numeric"` chỉ nơi phù hợp.
3. Tạo `label for` và `id` đúng cho các trường.
4. Dùng `select` hoặc radio cho khu vực, checkbox cho tiện ích và `textarea` cho ghi chú.
5. Thêm ràng buộc HTML phù hợp cho số người và mã bưu chính.
6. Giải thích vì sao mã bưu chính `00123` phải giữ nguyên cả năm ký tự.
7. Nêu ít nhất ba điều máy chủ phải kiểm tra lại sau khi nhận request.

### Đáp án gợi ý

```html
<form action="/tu-van" method="post">
  <div>
    <label for="dien-thoai">Số điện thoại liên hệ</label>
    <input
      id="dien-thoai"
      name="dien_thoai"
      type="tel"
      autocomplete="tel"
      required
    >
  </div>

  <div>
    <label for="ma-buu-chinh">Mã bưu chính (5 chữ số)</label>
    <input
      id="ma-buu-chinh"
      name="ma_buu_chinh"
      type="text"
      inputmode="numeric"
      autocomplete="postal-code"
      pattern="[0-9]{5}"
      maxlength="5"
      required
    >
  </div>

  <div>
    <label for="so-nguoi">Số người ở (1–6)</label>
    <input
      id="so-nguoi"
      name="so_nguoi"
      type="number"
      min="1"
      max="6"
      step="1"
      required
    >
  </div>

  <div>
    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </div>

  <div>
    <label for="ngay-chuyen">Ngày dự kiến chuyển vào</label>
    <input
      id="ngay-chuyen"
      name="ngay_chuyen"
      type="date"
      required
    >
  </div>

  <div>
    <label for="khu-vuc">Khu vực</label>
    <select id="khu-vuc" name="khu_vuc" required>
      <option value="">Chọn khu vực</option>
      <option value="quan-3">Quận 3</option>
      <option value="quan-7">Quận 7</option>
    </select>
  </div>

  <fieldset>
    <legend>Tiện ích cần có (chọn nhiều nếu muốn)</legend>
    <label>
      <input type="checkbox" name="tien_ich" value="wifi">
      Wi-Fi
    </label>
    <label>
      <input type="checkbox" name="tien_ich" value="cho-de-xe">
      Chỗ để xe
    </label>
  </fieldset>

  <div>
    <label for="ghi-chu">Ghi chú thêm</label>
    <textarea id="ghi-chu" name="ghi_chu"
              rows="4" maxlength="500"></textarea>
  </div>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

**Giải thích:** `tel` giữ ý nghĩa điện thoại; mã bưu chính vẫn là chuỗi `text` nên `00123` không bị xem thành số `123`. Theo dữ kiện **riêng của bài tập**, mã có đúng năm chữ số nên dùng `pattern="[0-9]{5}"` và `maxlength="5"`. Trong sản phẩm hỗ trợ nhiều quốc gia, không tự động áp dụng ràng buộc này. `number` dành cho số người, `email` dành cho email, `date` dành cho ngày lịch. Các điều khiển lựa chọn và nội dung nhiều dòng được thay bằng cấu trúc phù hợp.

Máy chủ vẫn phải kiểm tra ít nhất: số người là số nguyên từ 1 đến 6; mã bưu chính khớp định dạng được phép; `khu_vuc` chỉ là `quan-3` hoặc `quan-7`; ngày là ngày hợp lệ theo lịch; số điện thoại và email đáp ứng chính sách liên hệ; các giá trị `tien_ich` chỉ thuộc danh sách cho phép. Nếu form thay đổi trạng thái hoặc dùng phiên, endpoint cần thêm các biện pháp bảo vệ phù hợp như CSRF và kiểm tra quyền.

### Tự kiểm tra

1. Đặt đáp án vào tài liệu HTML có `<!doctype html>`, `html lang="vi"`, `meta charset="utf-8"` và `meta name="viewport" content="width=device-width, initial-scale=1"`.
2. Thử mã bưu chính `00123`, số điện thoại bắt đầu bằng `0` và mã quốc gia `+84`. Kiểm tra các giá trị không bị ép thành số học.
3. Thử `so_nguoi=0`, `so_nguoi=7` và `so_nguoi=1.5` để xem trình duyệt kiểm tra theo `min`, `max`, `step`.
4. Thử nhập email sai, chọn cả hai tiện ích và nhập nhiều dòng vào `textarea`.
5. Dùng Tab/Shift+Tab và trình đọc màn hình nếu có để kiểm tra nhãn, trường, tập lựa chọn.
6. Mở DevTools → Network khi gửi tới **endpoint thử nghiệm có thật**; xác nhận cặp tên–giá trị của checkbox có thể lặp và mã `00123` còn nguyên.
7. Tắt JavaScript và tải lại; nếu máy chủ cung cấp endpoint, form phải vẫn có thể gửi theo cơ chế HTML thông thường. Nếu chỉ mở tệp tĩnh không có backend, bạn chỉ kiểm tra được giao diện và ràng buộc client.

## Ghi nhớ

- **Chọn theo ý nghĩa dữ liệu trước, tối ưu bàn phím sau.** `type` mô tả loại điều khiển; `inputmode` chỉ gợi ý bố cục bàn phím; `autocomplete` gợi ý thông tin có thể điền.
- **Số lượng** dùng để tính hoặc so sánh có thể phù hợp với `type="number"`. **Số điện thoại, mã bưu chính, OTP, mã căn** là chuỗi định danh, cần giữ đúng ký tự và số 0 đầu.
- `email`, `url`, `search`, `date`, `time`, `tel` và `password` có những ý nghĩa riêng; đừng thay chúng bằng `text` chỉ để kiểm soát bàn phím.
- Dùng `select` hoặc radio cho một lựa chọn trong tập có sẵn, checkbox cho nhiều lựa chọn và `textarea` cho văn bản nhiều dòng.
- `label`, `fieldset`, `legend`, hướng dẫn và thông báo lỗi rõ giúp biểu mẫu dễ tiếp cận; `required`/`pattern` hỗ trợ nhập đúng nhưng **mọi dữ liệu vẫn phải được máy chủ kiểm tra lại**.
- Giữ các trường quan trọng trong HTML và sử dụng `form action`/`method` thật để tác vụ còn đường hoạt động khi CSS, JavaScript hay mạng không ổn định.
