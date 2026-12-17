# `inputmode`, `enterkeyhint` và hỗ trợ nhập trên thiết bị di động

Trên điện thoại, việc điền biểu mẫu có thể khó hơn trên máy tính: màn hình nhỏ, bàn phím ảo chiếm nhiều không gian và người dùng phải chuyển giữa các kiểu bàn phím để nhập chữ, số hoặc ký hiệu. Một ô “Mã xác minh gồm sáu chữ số” mà cứ mở bàn phím chữ sẽ khiến thao tác chậm hơn. Một ô tìm kiếm có phím Enter hiển thị “Xuống dòng” thay vì “Tìm kiếm” cũng khiến người dùng không chắc phải làm gì.

HTML có hai thuộc tính giúp **gợi ý trải nghiệm nhập** cho bàn phím ảo:

- **`inputmode`**: gợi ý loại bàn phím ảo phù hợp với nội dung người dùng chuẩn bị nhập.
- **`enterkeyhint`**: gợi ý nhãn hoặc biểu tượng hành động của phím Enter trên bàn phím ảo, như “Tìm kiếm”, “Tiếp”, “Gửi”.

Bài thuộc chương **Thiết kế dữ liệu nhập** trong module **WEB_HTML**. Mục tiêu không phải ép một hệ điều hành vẽ bàn phím theo một mẫu duy nhất, mà là xây dựng biểu mẫu **đúng ngữ nghĩa, dễ tiếp cận, có dữ liệu hợp lệ và vẫn dùng được khi CSS/JavaScript chậm hoặc lỗi**.

Sau bài học, bạn có thể:

1. Phân biệt vai trò của `type`, `inputmode`, `enterkeyhint`, `autocomplete` và các thuộc tính kiểm tra dữ liệu.
2. Chọn `inputmode` phù hợp cho số lượng, mã số, số điện thoại, email, URL, ô tìm kiếm và văn bản tự do.
3. Chọn `enterkeyhint` theo luồng nhập mà **không nhầm gợi ý bàn phím với hành động thật**.
4. Viết biểu mẫu di động có nhãn rõ ràng, nút submit thật và phương án sửa lỗi dễ hiểu.
5. Quan sát thuộc tính trong DOM, kiểm tra trên thiết bị và xử lý sự khác biệt giữa các trình duyệt.

## 1. Ba câu hỏi khác nhau khi thiết kế một ô nhập

Khi tạo một trường biểu mẫu, cần trả lời riêng ba câu hỏi:

| Câu hỏi | Cơ chế HTML chính | Ví dụ |
| --- | --- | --- |
| **Dữ liệu có ý nghĩa gì?** | `type`, `name`, `label` và cấu trúc biểu mẫu | `type="email"` cho địa chỉ email. |
| **Nên gợi ý bàn phím nào?** | `inputmode` | `inputmode="numeric"` cho mã gồm chữ số. |
| **Phím Enter nên gợi ý hành động gì?** | `enterkeyhint` | `enterkeyhint="search"` cho ô tìm kiếm. |

Ví dụ:

```html
<label for="email">Địa chỉ email</label>
<input
  id="email"
  name="email"
  type="email"
  inputmode="email"
  autocomplete="email"
  enterkeyhint="next"
  required
>
```

Trong đoạn mã này:

- `type="email"` mô tả loại dữ liệu và kích hoạt kiểm tra cú pháp email ở mức trình duyệt.
- `inputmode="email"` gợi ý bố cục bàn phím tiện nhập ký tự như `@`.
- `autocomplete="email"` gợi ý mục đích trường để trình duyệt có thể hỗ trợ điền thông tin đã biết, theo cài đặt và quyền của người dùng.
- `enterkeyhint="next"` gợi ý phím Enter mang ý nghĩa “Tiếp”.
- `required` cho biết người dùng không được bỏ trống trường khi gửi biểu mẫu qua cơ chế kiểm tra chuẩn.

**Không thuộc tính nào ở đây bảo đảm địa chỉ email tồn tại hoặc đã được xác minh.** Máy chủ vẫn phải kiểm tra dữ liệu và triển khai cơ chế xác minh email nếu nghiệp vụ yêu cầu.

## 2. `inputmode` là gợi ý, không phải bộ lọc ký tự

`inputmode` là một **thuộc tính toàn cục** (*global attribute*) của HTML. Nó có thể xuất hiện trên các điều khiển nhập và những vùng có thể chỉnh sửa phù hợp.

Ví dụ:

```html
<label for="ma-xac-minh">Mã xác minh gồm 6 chữ số</label>
<input
  id="ma-xac-minh"
  name="ma-xac-minh"
  type="text"
  inputmode="numeric"
>
```

Trên nhiều điện thoại, trình duyệt có thể mở bàn phím số. Tuy nhiên:

- Bàn phím thực sự xuất hiện còn phụ thuộc **trình duyệt, hệ điều hành, bộ gõ, cài đặt trợ năng và phần cứng**.
- Người dùng vẫn có thể nhập hoặc dán các ký tự khác, dùng bàn phím vật lý hoặc dùng công nghệ hỗ trợ.
- `inputmode="numeric"` **không tự kiểm tra** rằng dữ liệu chỉ gồm chữ số.
- `inputmode` **không thay đổi kiểu dữ liệu HTML** của phần tử. Trường `type="text"` vẫn là trường văn bản.
- Một ứng dụng không nên chỉ dựa vào bố cục bàn phím để quyết định dữ liệu đầu vào là hợp lệ.

Nếu cần kiểm tra đúng sáu chữ số ASCII, có thể thêm một ràng buộc HTML như `pattern="[0-9]{6}"` và vẫn kiểm tra trên máy chủ:

```html
<input
  type="text"
  name="ma"
  inputmode="numeric"
  maxlength="6"
  pattern="[0-9]{6}"
  title="Nhập đúng 6 chữ số từ 0 đến 9"
  required
>
```

`pattern` kiểm tra mẫu giá trị khi cần đánh giá tính hợp lệ; `maxlength` giới hạn chiều dài văn bản theo quy tắc áp dụng của input. Chúng là **các cơ chế khác nhau**, không phải chức năng của `inputmode`.

## 3. Các giá trị `inputmode` cần biết

HTML định nghĩa những giá trị gợi ý bàn phím phổ biến:

| Giá trị | Kiểu nhập được gợi ý | Tình huống phù hợp | Điểm cần nhớ |
| --- | --- | --- | --- |
| `none` | Không hiển thị bàn phím ảo tiêu chuẩn, nếu môi trường hỗ trợ cách xử lý đó. | Giao diện nhập chuyên dụng có lý do rõ ràng. | Có thể khiến người dùng không nhập được nếu thiếu bàn phím thay thế dễ tiếp cận. |
| `text` | Bàn phím văn bản thông thường. | Họ tên, tên khóa học, ghi chú. | Thường là lựa chọn mặc định cho trường văn bản. |
| `decimal` | Bàn phím thuận tiện nhập số thập phân, có thể có dấu phân cách thập phân theo locale. | Số đo hoặc lượng có phần thập phân. | Không bảo đảm có mọi dấu `-`, `.` hoặc `,` trên mọi thiết bị. |
| `numeric` | Bàn phím chủ yếu gồm các chữ số. | Mã xác minh, PIN, mã chỉ có chữ số. | Không bảo đảm nhập được dấu âm hoặc ký tự chữ. |
| `tel` | Bàn phím dùng cho số điện thoại. | Trường số điện thoại. | Có thể gợi ý thêm `+`, `*`, `#` tùy thiết bị. |
| `search` | Bàn phím phục vụ nhập truy vấn tìm kiếm. | Tìm tên bài học hoặc tài liệu. | Không tự gửi form hoặc thực hiện tìm kiếm. |
| `email` | Bàn phím thuận tiện nhập địa chỉ email. | Email liên hệ, email đăng nhập. | Không xác minh email có thật. |
| `url` | Bàn phím thuận tiện nhập địa chỉ web. | URL website, URL tài liệu. | Không thay thế `type="url"` hoặc kiểm tra máy chủ. |

Có thể dùng:

```html
<input type="text" inputmode="text">
<input type="text" inputmode="numeric">
<input type="text" inputmode="decimal">
<input type="tel" inputmode="tel">
<input type="email" inputmode="email">
<input type="url" inputmode="url">
<input type="search" inputmode="search">
```

Những ví dụ này minh họa cú pháp, **chưa phải biểu mẫu hoàn chỉnh** vì mỗi ô nhập thực tế cần nhãn có ý nghĩa và các thuộc tính khác phù hợp.

Đừng suy diễn rằng `inputmode="numeric"` luôn cho bàn phím chỉ có đúng mười phím số; thiết bị có thể cho phép chuyển bàn phím, dán văn bản hoặc dùng phương thức nhập khác.

## 4. `type` và `inputmode` không thay thế nhau

Đây là khác biệt quan trọng nhất của bài học.

**`type`** xác định ý nghĩa và hành vi của một loại input: trình duyệt có thể kiểm tra cú pháp, hỗ trợ tăng/giảm số, áp dụng ràng buộc hoặc cung cấp giao diện riêng tùy loại.

**`inputmode`** chủ yếu cung cấp **gợi ý phương thức nhập**, đặc biệt với bàn phím ảo.

So sánh:

```html
<!-- Dữ liệu dạng văn bản gồm các chữ số -->
<input type="text" inputmode="numeric" name="ma-don">

<!-- Dữ liệu là một số lượng dùng trong tính toán -->
<input type="number" name="so-luong" min="1" step="1">
```

Hai trường này có thể mở bàn phím tương tự trên một số điện thoại nhưng **không giống nhau về ngữ nghĩa và cách kiểm tra**.

| Tiêu chí | `type="text" inputmode="numeric"` | `type="number"` |
| --- | --- | --- |
| Dữ liệu được xem là | Chuỗi văn bản. | Giá trị số theo quy tắc của input number. |
| Số 0 ở đầu | Có thể giữ nguyên trong chuỗi. | Không phù hợp nếu `00123` phải được bảo toàn như định danh. |
| `maxlength` | Có hiệu lực trên loại text theo quy tắc áp dụng. | Không phải cơ chế giới hạn số chữ số phù hợp cho number. |
| `pattern` | Có thể dùng để kiểm tra chuỗi. | Không áp dụng như trên input text. |
| `min`/`max`/`step` | Không tạo ràng buộc số học cho text. | Có thể dùng cho số lượng, ngưỡng và bước tăng. |
| Trải nghiệm UI | Ô văn bản có gợi ý bàn phím số. | Có thể có cơ chế tăng/giảm số và xử lý giá trị số. |

Ví dụ **mã học viên** `007412` không phải số lượng `7412`. Nếu các số 0 đầu mã mang ý nghĩa, giữ `type="text"`:

```html
<label for="ma-hoc-vien">Mã học viên (6 chữ số)</label>
<input
  id="ma-hoc-vien"
  name="ma-hoc-vien"
  type="text"
  inputmode="numeric"
  autocomplete="off"
  maxlength="6"
  pattern="[0-9]{6}"
  title="Mã gồm đúng 6 chữ số"
  required
>
```

Ngược lại, số lượng chỗ đăng ký là **giá trị số**:

```html
<label for="so-cho">Số chỗ đăng ký</label>
<input
  id="so-cho"
  name="so-cho"
  type="number"
  min="1"
  max="10"
  step="1"
  required
>
```

Không nên thêm `inputmode` để che lấp việc đã chọn sai `type`; hãy xác định bản chất dữ liệu trước.

## 5. Mã số, mã bưu chính và dữ liệu chứa chữ số

Nhiều giá trị nhìn “giống số” nhưng thực chất là **định danh hoặc mã**, không dùng cho phép cộng/trừ. Ví dụ:

- Mã bưu chính.
- Mã xác minh một lần.
- Mã khách hàng hoặc mã bài học.
- Mã thẻ hoặc số định danh lưu dưới dạng chuỗi.
- Số căn hộ khi mã có thể chứa ký tự đặc biệt.

Những giá trị này thường phù hợp với `type="text"`. Chọn `inputmode` theo **tập ký tự được phép trong dữ liệu thực tế**, không chỉ theo một ví dụ.

Ví dụ giả định ứng dụng chỉ phục vụ một địa bàn nơi mã bưu chính được định nghĩa gồm **năm chữ số ASCII**:

```html
<label for="ma-buu-chinh">Mã bưu chính (5 chữ số)</label>
<input
  id="ma-buu-chinh"
  type="text"
  name="ma-buu-chinh"
  inputmode="numeric"
  autocomplete="postal-code"
  maxlength="5"
  pattern="[0-9]{5}"
>
```

Mẫu này **không nên sao chép nguyên vẹn cho mọi quốc gia**: nhiều hệ thống mã bưu chính có cả chữ cái, khoảng trắng hoặc độ dài khác nhau. Nếu chấp nhận các giá trị đó, `inputmode="text"` có thể dễ sử dụng hơn và `pattern` phải phản ánh đúng quy tắc nghiệp vụ.

Đối với mã thẻ hoặc các định danh nhạy cảm, không lấy một regex đơn giản làm cơ chế bảo mật; kiểm tra ở máy chủ, giới hạn xử lý dữ liệu, dùng HTTPS và giảm lưu trữ không cần thiết.

### Dấu âm và ký tự đặc biệt

Nếu dữ liệu được phép có dấu âm (`-12`) hoặc ký hiệu `+`, `numeric` có thể không cung cấp phím thuận tiện trên một số bàn phím ảo. Hãy kiểm tra thiết bị mục tiêu; đừng chọn gợi ý bàn phím khiến người dùng không thể nhập một giá trị hợp lệ.

## 6. Số thập phân và vấn đề dấu phân cách

Giả sử người dùng nhập chiều dài của một vật thể, chẳng hạn `1.75` mét hoặc biểu diễn theo locale bằng dấu phẩy.

Một cách dùng với dữ liệu số lượng thật:

```html
<label for="chieu-dai">Chiều dài (m)</label>
<input
  id="chieu-dai"
  name="chieu-dai"
  type="number"
  min="0"
  step="any"
  inputmode="decimal"
  required
>
```

Trong ví dụ:

- `type="number"` thể hiện đây là **giá trị số**, không phải mã.
- `min="0"` từ chối giá trị âm theo ràng buộc thông thường.
- `step="any"` cho phép các bước thập phân không bị giới hạn theo một bước tăng cụ thể.
- `inputmode="decimal"` gợi ý bàn phím có khả năng nhập phần thập phân.

**Đừng hứa bàn phím sẽ luôn có dấu chấm.** Hệ điều hành hoặc locale có thể hiển thị dấu phân cách khác, và cách `type="number"` tiếp nhận, hiển thị hoặc chuẩn hóa dữ liệu có thể khác tùy môi trường.

Nếu ứng dụng cần nhận chuỗi thập phân với quy tắc định dạng riêng, có thể chọn `type="text" inputmode="decimal"` rồi phân tích dữ liệu có kiểm soát:

```html
<label for="so-do">Số đo (ví dụ: 1,75)</label>
<input
  id="so-do"
  name="so-do"
  type="text"
  inputmode="decimal"
  autocomplete="off"
>
```

Trường text không tự áp dụng luật `min`, `max`, `step` của number. Khi chọn cách này, ứng dụng cần định nghĩa rõ dấu thập phân được chấp nhận, xử lý nhập sai và xác thực ở máy chủ. Không dùng mẫu `[0-9]+` một cách máy móc cho số đo có thể chứa dấu thập phân hoặc dấu âm.

## 7. Số điện thoại: `type="tel"` và `inputmode="tel"`

Số điện thoại **không phải số lượng để tính toán**. Nó có thể bắt đầu bằng số 0, dấu `+`, chứa khoảng trắng hoặc mã quốc gia, nên `type="number"` thường không phù hợp.

```html
<label for="dien-thoai">Số điện thoại liên hệ</label>
<input
  id="dien-thoai"
  name="dien-thoai"
  type="tel"
  inputmode="tel"
  autocomplete="tel"
  enterkeyhint="next"
  required
>
```

Ở đây:

- `type="tel"` mô tả đúng mục đích của trường.
- `inputmode="tel"` gợi ý bàn phím thuận tiện nhập số điện thoại.
- `autocomplete="tel"` giúp trình duyệt nhận biết thông tin liên hệ có thể điền theo ngữ cảnh và quyền của người dùng.
- `enterkeyhint="next"` gợi ý người dùng còn một bước nhập phía sau.

Điểm cần nhớ: `type="tel"` **không tự xác thực cú pháp số điện thoại theo mọi quốc gia**. Nếu cần định dạng cụ thể, hãy nêu ví dụ nhập rõ ràng và xác thực hợp lệ ở cả giao diện lẫn máy chủ. Đừng dùng `maxlength="10"` trên mọi số điện thoại quốc tế chỉ vì một quốc gia có số nội địa dài 10 chữ số.

Ví dụ hướng dẫn cho người dùng:

```html
<label for="so-lien-he">Số điện thoại</label>
<p id="goi-y-dien-thoai">
  Có thể nhập số kèm mã quốc gia, ví dụ +84 901 234 567.
</p>
<input
  id="so-lien-he"
  name="so-lien-he"
  type="tel"
  inputmode="tel"
  autocomplete="tel"
  aria-describedby="goi-y-dien-thoai"
>
```

Mã ở đây chỉ minh họa **cú pháp của một số điện thoại**, không phải số liên hệ thực tế của dịch vụ.

## 8. Email, URL và tìm kiếm

Một số loại input đã có ý nghĩa HTML tương ứng. `inputmode` vẫn có thể được khai báo để làm rõ gợi ý bàn phím, nhưng đừng coi nó là phần thay thế `type`.

### Địa chỉ email

```html
<label for="email-lien-he">Email liên hệ</label>
<input
  id="email-lien-he"
  name="email"
  type="email"
  inputmode="email"
  autocomplete="email"
  enterkeyhint="next"
  required
>
```

Trình duyệt có thể hỗ trợ bàn phím chứa dấu `@` và kiểm tra cú pháp email cơ bản. Tuy nhiên, **không có gì bảo đảm email tồn tại hoặc thuộc về người gửi** nếu chỉ dùng HTML.

### Địa chỉ website

```html
<label for="website">Website cá nhân (nếu có)</label>
<input
  id="website"
  name="website"
  type="url"
  inputmode="url"
  autocomplete="url"
  placeholder="https://example.org"
>
```

`type="url"` có quy tắc kiểm tra URL, còn `inputmode="url"` gợi ý cách nhập thuận tiện. Nếu ứng dụng chấp nhận cả tên miền không có giao thức rồi tự hoàn thiện, hãy thiết kế quy tắc chuyển đổi và phản hồi rõ ràng; đừng tuyên bố `inputmode` sẽ tự bổ sung `https://`.

### Trường tìm kiếm

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="tu-khoa">Tìm bài học HTML</label>
  <input
    id="tu-khoa"
    name="q"
    type="search"
    inputmode="search"
    enterkeyhint="search"
    required
  >
  <button type="submit">Tìm kiếm</button>
</form>
```

Trong ví dụ:

- `type="search"` nêu vai trò truy vấn và có thể khiến trình duyệt cung cấp giao diện phù hợp.
- `inputmode="search"` gợi ý kiểu nhập truy vấn.
- `enterkeyhint="search"` gợi ý phím Enter hiển thị hành động tìm kiếm.
- `<button type="submit">` vẫn là nút gửi **thật**, có nhãn rõ ràng.

Khi nhấn nút gửi, trình duyệt có thể điều hướng đến `/tim-kiem?q=...` theo quy tắc biểu mẫu GET, giả sử endpoint tồn tại. Kết quả tìm kiếm và việc xử lý truy vấn là trách nhiệm của máy chủ/ứng dụng, không phải của `enterkeyhint`.

## 9. Mã xác minh một lần (OTP): tối ưu nhập nhưng không giảm bảo mật

Một ô mã xác minh gồm sáu chữ số thường là ví dụ điển hình cho `inputmode="numeric"`:

```html
<form action="/xac-minh" method="post">
  <label for="ma-otp">Mã xác minh (6 chữ số)</label>
  <input
    id="ma-otp"
    name="ma-otp"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    maxlength="6"
    pattern="[0-9]{6}"
    title="Nhập đúng 6 chữ số"
    enterkeyhint="done"
    required
  >
  <button type="submit">Xác minh</button>
</form>
```

Vì sao dùng các thuộc tính này?

| Thuộc tính | Vai trò trong ví dụ |
| --- | --- |
| `type="text"` | Giữ nguyên mã như **chuỗi**, bao gồm cả số 0 ở đầu. |
| `inputmode="numeric"` | Gợi ý bàn phím số. |
| `autocomplete="one-time-code"` | Cho trình duyệt biết trường dành cho mã sử dụng một lần; một số môi trường có thể hỗ trợ điền từ nguồn thích hợp. |
| `maxlength="6"` | Hạn chế chiều dài văn bản nhập theo quy tắc áp dụng. |
| `pattern="[0-9]{6}"` | Kiểm tra chuỗi có đúng sáu chữ số ASCII. |
| `enterkeyhint="done"` | Gợi ý phím Enter mang ý nghĩa hoàn tất nhập. |
| `required` | Không cho bỏ trống theo cơ chế kiểm tra biểu mẫu. |

**Không nên hứa rằng `autocomplete="one-time-code"` sẽ tự đọc SMS trên mọi điện thoại.** Khả năng gợi ý hoặc điền mã phụ thuộc trình duyệt, hệ điều hành và cơ chế cấp quyền.

Về bảo mật:

1. Mã OTP phải được kiểm tra **trên máy chủ**, kèm thời hạn sử dụng và quy tắc hạn chế thử sai phù hợp.
2. Không ghi mã thực vào console, nhật ký công khai hoặc URL truy vấn.
3. Không dùng `pattern` như cơ chế chứng minh mã là thật hay chưa hết hạn.
4. Không tự động gửi form chỉ vì người dùng vừa nhập đủ sáu ký tự, trừ khi thiết kế đã được cân nhắc rõ ràng; một nút “Xác minh” vẫn giúp người dùng kiểm tra và chủ động gửi.
5. Nếu hệ thống cho phép dán hoặc dùng tính năng điền mã của thiết bị, đừng cố chặn những hành vi đó không cần thiết.

Một ô nhập mã duy nhất có nhãn rõ ràng thường dễ tương tác hơn sáu ô riêng đòi tự quản lý focus và thao tác xóa; chỉ chia thành nhiều ô khi có nhu cầu thực sự và đã giải quyết đầy đủ bàn phím, dán mã và công nghệ hỗ trợ.

## 10. `enterkeyhint` là gì?

`enterkeyhint` cũng là **thuộc tính toàn cục** trong HTML. Nó gợi ý cách trình duyệt/hệ điều hành hiển thị **phím Enter hoặc phím hành động tương đương** trên bàn phím ảo.

Ví dụ:

```html
<label for="ten">Họ và tên</label>
<input id="ten" name="ten" type="text" enterkeyhint="next">

<label for="ghi-chu">Ghi chú</label>
<input id="ghi-chu" name="ghi-chu" type="text" enterkeyhint="done">
```

Trên một thiết bị hỗ trợ, phím hành động trong ô “Họ và tên” có thể gợi ý “Tiếp”, còn ô “Ghi chú” có thể gợi ý “Xong”.

**Nhưng `enterkeyhint` không phải một sự kiện hay lệnh điều hướng.** Chỉ thêm `enterkeyhint="next"` không bảo đảm khi nhấn Enter, focus sẽ tự chuyển sang ô tiếp theo. Tương tự, `enterkeyhint="send"` không thay thế nút gửi hoặc tự tạo yêu cầu mạng.

Trình duyệt có quyền quyết định cách hiển thị dựa trên bàn phím, hệ điều hành, loại điều khiển và ngữ cảnh. Trên bàn phím vật lý, bạn thường không nhìn thấy sự thay đổi này.

## 11. Các giá trị `enterkeyhint` và ý định tương ứng

| Giá trị | Gợi ý trên phím Enter | Tình huống có thể phù hợp |
| --- | --- | --- |
| `enter` | Enter/xuống dòng hoặc hành động Enter chung. | Vùng nhập văn bản theo ngữ cảnh. |
| `done` | Hoàn tất/Xong. | Trường nhập cuối cùng hoặc kết thúc việc gõ. |
| `go` | Đi đến/Chuyển tới. | Nhập địa chỉ hoặc đường dẫn cần điều hướng. |
| `next` | Tiếp. | Có trường nhập kế tiếp trong luồng. |
| `previous` | Trước. | Luồng có hành động chuyển về trường trước. |
| `search` | Tìm kiếm. | Ô tìm kiếm. |
| `send` | Gửi. | Tin nhắn hoặc nội dung dự kiến được gửi. |

Các tên trên là giá trị **chuẩn trong markup**. Chữ hoặc biểu tượng hiển thị có thể khác nhau theo ngôn ngữ hệ điều hành hoặc bộ gõ; không nên hứa chính xác sẽ xuất hiện chữ tiếng Việt “Tìm kiếm” hay biểu tượng kính lúp trên mọi máy.

Ví dụ:

```html
<input type="search" enterkeyhint="search">
<input type="url" enterkeyhint="go">
<input type="text" enterkeyhint="next">
<textarea enterkeyhint="enter"></textarea>
```

Khi dùng trong biểu mẫu thật, tất cả các trường vẫn cần **nhãn** và nút hành động phù hợp. `enterkeyhint` chỉ bổ sung gợi ý phím cho hệ thống nhập liệu.

### Khi nào không cần `enterkeyhint`?

Nếu trình duyệt đã chọn nhãn phím phù hợp theo loại input hoặc ngữ cảnh, bạn có thể **bỏ thuộc tính này**. Không cần ghi `enterkeyhint` cho mọi trường chỉ vì trình duyệt hỗ trợ.

Mục tiêu là làm hành vi dễ dự đoán, không phải kiểm soát mọi chi tiết giao diện bàn phím.

## 12. Gợi ý phím Enter khác với hành vi Enter thực tế

Đây là điểm dễ gây lỗi giao diện nhất.

Giả sử có hai trường:

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ tên</label>
  <input
    id="ho-ten"
    name="ho-ten"
    type="text"
    enterkeyhint="next"
    required
  >

  <label for="email-dang-ky">Email</label>
  <input
    id="email-dang-ky"
    name="email"
    type="email"
    enterkeyhint="done"
    required
  >

  <button type="submit">Đăng ký</button>
</form>
```

Hai gợi ý `next` và `done` **không tự tạo quy trình chuyển focus bắt buộc**. Khi người dùng nhấn phím tương ứng, hành vi còn phụ thuộc trình duyệt, loại input và thiết lập hệ điều hành.

Trong một số biểu mẫu, nhấn Enter trong trường văn bản có thể kích hoạt **gửi biểu mẫu ngầm** (*implicit submission*) theo quy tắc của trình duyệt. Trong ngữ cảnh khác, bàn phím ảo có thể chuyển focus hoặc đóng bàn phím.

Vì vậy:

- **Không dựa vào `enterkeyhint="next"` để bảo đảm chuyển focus**.
- **Không dựa vào `enterkeyhint="done"` để bảo đảm submit**.
- Luôn có nút `<button type="submit">` rõ ràng cho hành động gửi.
- Nếu cần hành vi đặc biệt, thiết kế và lập trình nó có kiểm tra tính hợp lệ, xử lý bàn phím, thứ tự focus và công nghệ hỗ trợ.
- Không chặn phím Enter trên toàn bộ form chỉ để ngăn submit mà không cân nhắc người dùng bàn phím.

Trong biểu mẫu cơ bản, **cơ chế điều hướng và submit chuẩn của HTML** thường là lựa chọn đơn giản, dễ bảo trì và đáng tin hơn một script tự chuyển focus liên tục.

## 13. `enterkeyhint="send"` trong vùng nhập tin nhắn

Một vùng soạn tin nhắn có thể dùng `<textarea>` vì người dùng đôi khi cần nhập nhiều dòng:

```html
<form action="/gui-tin" method="post">
  <label for="noi-dung-tin">Nội dung tin nhắn</label>
  <textarea
    id="noi-dung-tin"
    name="noi-dung-tin"
    rows="4"
    inputmode="text"
    enterkeyhint="enter"
    required
  ></textarea>
  <button type="submit">Gửi tin nhắn</button>
</form>
```

Ở ví dụ này, phím Enter nên hỗ trợ **xuống dòng** khi người dùng nhập nội dung nhiều dòng; nút Gửi mới là hành động gửi tường minh.

Nếu sản phẩm muốn Enter có ý nghĩa “Gửi” và dùng `enterkeyhint="send"`:

```html
<textarea
  name="tin-nhan"
  rows="3"
  enterkeyhint="send"
></textarea>
```

thì **chỉ đổi gợi ý nhãn phím chưa cài đặt hành vi gửi tin**. Đồng thời, hành vi mặc định của textarea trên nhiều môi trường là nhập xuống dòng. Ứng dụng muốn “Enter để gửi, Shift+Enter để xuống dòng” cần triển khai và kiểm tra riêng, kèm cách gửi bằng nút dễ nhận biết và không xung đột với bộ gõ tiếng Việt.

Đối với một trang học HTML thông thường, ưu tiên hành vi nhập nhiều dòng chuẩn của `<textarea>` và nút submit riêng. Chỉ tạo hành vi đặc biệt khi có yêu cầu sản phẩm rõ ràng.

## 14. `autocomplete` và `autocapitalize`: hỗ trợ chứ không thay thế

Bên cạnh gợi ý bàn phím, trình duyệt có thể hỗ trợ người dùng bằng **tự điền thông tin** và quy tắc viết hoa phù hợp.

Ví dụ:

```html
<label for="ten-lien-he">Họ và tên</label>
<input
  id="ten-lien-he"
  name="ten-lien-he"
  type="text"
  autocomplete="name"
  autocapitalize="words"
  inputmode="text"
  enterkeyhint="next"
>

<label for="email-nguoi-hoc">Email</label>
<input
  id="email-nguoi-hoc"
  name="email"
  type="email"
  autocomplete="email"
  autocapitalize="none"
  inputmode="email"
  enterkeyhint="next"
>
```

Các thuộc tính có chức năng khác nhau:

| Thuộc tính | Mục đích | Không nên kỳ vọng |
| --- | --- | --- |
| `autocomplete` | Gợi ý mục đích trường để trình duyệt có thể tự điền dữ liệu phù hợp. | Không đảm bảo dữ liệu luôn sẵn có hoặc đúng hiện tại. |
| `autocapitalize` | Gợi ý cách tự viết hoa khi nhập văn bản trên thiết bị hỗ trợ. | Không tự chuẩn hóa toàn bộ dữ liệu phía máy chủ. |
| `inputmode` | Gợi ý bàn phím nhập. | Không quyết định giá trị hợp lệ. |
| `enterkeyhint` | Gợi ý nhãn phím hành động. | Không bảo đảm sự kiện submit hoặc focus. |

Với mã số hoặc email, tự viết hoa có thể gây khó chịu, nên có thể cân nhắc `autocapitalize="none"`. Với tên người, `autocapitalize="words"` có thể hữu ích nhưng vẫn phải để người dùng tự sửa theo tên thật của họ.

**Autofill không phải xác thực.** Người dùng có thể lưu thông tin cũ, nhập sai hoặc từ chối tự điền. Không được bỏ qua ràng buộc phía máy chủ chỉ vì dữ liệu đến từ cơ chế autocomplete của trình duyệt.

### Trình duyệt có thể không tuân theo mọi gợi ý

Một số trình duyệt/hệ điều hành có chính sách riêng đối với `autocomplete="off"`, nhất là ở trường đăng nhập. Không nên dùng “off” như biện pháp bảo mật hoặc lời hứa rằng dữ liệu nhạy cảm sẽ không được lưu ở bất kỳ đâu. Thiết kế cần tập trung vào quyền truy cập, truyền tải bảo mật, thời hạn dữ liệu và xác thực đúng cách.

## 15. Hỗ trợ người dùng di động khi nhập sai

Gợi ý bàn phím tốt nhưng một form vẫn có thể khó dùng nếu lỗi khó hiểu hoặc người dùng mất dữ liệu đã nhập.

Ví dụ mã xác minh có lời dẫn và cảnh báo kiểm tra hợp lý:

```html
<form action="/xac-minh" method="post">
  <label for="ma-xac-thuc">Mã xác thực</label>
  <p id="huong-dan-ma">Nhập 6 chữ số được gửi cho bạn.</p>

  <input
    id="ma-xac-thuc"
    name="ma"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    maxlength="6"
    pattern="[0-9]{6}"
    required
    aria-describedby="huong-dan-ma"
    enterkeyhint="done"
  >

  <button type="submit">Xác minh mã</button>
</form>
```

Điều nên đảm bảo:

1. **Nhãn hiển thị**: người dùng thấy rõ trường đang nhập gì, kể cả sau khi gõ. `placeholder` không thay cho `<label>`.
2. **Hướng dẫn định dạng**: nói rõ số chữ số, dấu được phép và cách sửa nếu sai.
3. **Phản hồi lỗi có ý nghĩa**: “Mã phải gồm đúng 6 chữ số” dễ hiểu hơn “Giá trị không hợp lệ”.
4. **Đừng xóa dữ liệu không cần thiết**: khi phát hiện lỗi ở trường khác, không nên làm mất mọi thông tin người dùng đã nhập nếu có thể giữ an toàn.
5. **Cho phép dán và dùng công nghệ hỗ trợ**: không chặn dán chỉ để ép gõ lại.
6. **Nút hành động đủ rõ**: “Xác minh mã” tốt hơn “OK” nếu không rõ ngữ cảnh.
7. **Khả năng phóng to và cuộn**: nội dung, nhãn, nút phải sử dụng được trên màn hình hẹp với bàn phím đang mở.

Ràng buộc `pattern` giúp trình duyệt phát hiện sai cú pháp ở mức đơn giản, nhưng ứng dụng vẫn cần xử lý lỗi từ máy chủ (ví dụ mã hết hạn) theo cách rõ ràng và an toàn.

## 16. `inputmode` trên `textarea` và vùng `contenteditable`

Vì `inputmode` và `enterkeyhint` là thuộc tính toàn cục, chúng không bị giới hạn ở `<input>`.

Ví dụ `<textarea>`:

```html
<label for="ghi-chu">Ghi chú cho giảng viên</label>
<textarea
  id="ghi-chu"
  name="ghi-chu"
  rows="5"
  inputmode="text"
  enterkeyhint="enter"
></textarea>
```

Ví dụ một vùng có thể chỉnh sửa trực tiếp:

```html
<div
  contenteditable="true"
  role="textbox"
  aria-label="Nội dung ghi chú thử nghiệm"
  inputmode="text"
  enterkeyhint="done"
></div>
```

Phần tử `contenteditable` có thể nhận focus và cho phép sửa văn bản theo cơ chế trình duyệt, nhưng **không phải một trường biểu mẫu được submit tự động** như `<input>` có `name`. Muốn lưu nội dung, ứng dụng phải thiết kế cách trích xuất, xử lý và gửi dữ liệu riêng.

Ngoài ra, tạo một vùng soạn thảo tùy biến đòi hỏi xử lý phức tạp về selection, phím tắt, nhập liệu bằng bộ gõ tiếng Việt, công nghệ hỗ trợ và ngăn chèn markup không mong muốn. Nếu chỉ cần người dùng nhập một đoạn văn, **`<textarea>` thường phù hợp hơn**.

`inputmode="none"` đôi khi được dùng cho giao diện bàn phím tùy chỉnh, nhưng cần thận trọng. Nếu hệ điều hành không hiện bàn phím ảo và ứng dụng không cung cấp phương pháp nhập tương đương, người dùng có thể bị chặn hoàn toàn. Đừng chọn `none` chỉ để ngăn người dùng sửa giá trị; với giá trị không thể chỉnh sửa, hãy dùng cơ chế HTML/ngữ nghĩa phù hợp.

## 17. Thiết kế cho mạng chậm và khi JavaScript không hoạt động

`inputmode` và `enterkeyhint` là **thuộc tính HTML**. Trình duyệt có thể áp dụng chúng khi biểu mẫu được phân tích, không yêu cầu một thư viện JavaScript để chọn bàn phím.

Ví dụ form có thể hoạt động không cần script:

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="tim-bai">Tìm bài học</label>
  <input
    id="tim-bai"
    type="search"
    name="q"
    inputmode="search"
    enterkeyhint="search"
    required
  >
  <button type="submit">Tìm</button>
</form>
```

Ngay cả khi CSS chưa tải, vẫn có nhãn, ô tìm kiếm và nút gửi. Nếu JavaScript không chạy, trình duyệt vẫn có thể thực hiện submit chuẩn tới `/tim-kiem` khi endpoint hoạt động.

Để giảm rủi ro khi mạng chậm:

- Đưa các trường thiết yếu và nhãn vào **HTML ban đầu**, thay vì chỉ tạo chúng sau một yêu cầu API.
- Không yêu cầu script tải xong mới được nhập văn bản nếu không thực sự cần.
- Nếu biểu mẫu cần gửi qua JavaScript, có phương án xử lý lỗi và cân nhắc khả năng gửi HTML chuẩn theo kiến trúc hệ thống.
- Tránh mỗi lần gõ lại gọi API rồi khiến focus biến mất hoặc giá trị bị ghi đè.
- Nếu cần xác thực từ máy chủ, phân biệt rõ lỗi kết nối với lỗi dữ liệu, và cho phép người dùng thử lại hợp lý.
- Giữ nút submit là một điều khiển thật; `enterkeyhint` không thay thế hành động gửi.

Trong các biểu mẫu gửi dữ liệu nhạy cảm, phải sử dụng HTTPS và các biện pháp bảo mật thích hợp. Gợi ý bàn phím không ảnh hưởng đến mức độ bảo mật của đường truyền.

## 18. Kiểm tra thuộc tính bằng DOM và Developer Tools

Trình duyệt tạo nút DOM từ các input. Có thể kiểm tra giá trị của hai gợi ý ngay trong Console.

HTML:

```html
<input
  id="ma-nhap"
  type="text"
  name="ma-nhap"
  inputmode="numeric"
  enterkeyhint="done"
  autocomplete="off"
>
```

JavaScript:

```javascript
const input = document.querySelector("#ma-nhap");

input.getAttribute("inputmode");
// "numeric"

input.inputMode;
// "numeric"

input.getAttribute("enterkeyhint");
// "done"

input.enterKeyHint;
// "done"

input.type;
// "text"
```

Đọc `input.inputMode` và `input.enterKeyHint` cho biết các thuộc tính được phản ánh trong DOM như thế nào. Nhưng **DOM hiển thị đúng giá trị không bảo đảm bàn phím ảo sẽ vẽ đúng như bạn dự đoán**.

Khi gỡ lỗi:

1. Kiểm tra phần tử thật trong tab Elements; có đúng `type`, `inputmode`, `enterkeyhint`?
2. Kiểm tra input có bị `disabled`, `readonly` hoặc nằm trong khu vực không cho focus không?
3. Kiểm tra nhãn `for` và `id` có khớp không.
4. Thử trên **thiết bị di động thật**, hoặc ít nhất là trình duyệt di động đại diện. Chế độ giả lập kích thước viewport trên desktop không luôn tái tạo bàn phím ảo thật.
5. Quan sát gợi ý bàn phím có cản trở nhập dấu, mã vùng, ký tự đặc biệt hợp lệ hay không.
6. Thử bàn phím vật lý, công nghệ hỗ trợ và thao tác dán văn bản.
7. Thử phím Enter và nút submit riêng, ghi nhận thực tế của cả hai.

Nếu một giá trị `inputmode` không được môi trường hỗ trợ, trình duyệt có thể dùng cách nhập mặc định. Vì vậy, nội dung và kiểm tra dữ liệu phải luôn đúng kể cả khi gợi ý không tạo khác biệt trực quan.

## 19. Trường hợp thực tế: biểu mẫu tìm khóa học và nhận tư vấn

Giả sử một website học HTML có hai tác vụ: **tìm khóa học** và **gửi yêu cầu tư vấn**.

### Form tìm kiếm

```html
<form action="/khoa-hoc/tim-kiem" method="get" role="search">
  <label for="tim-khoa">Tên khóa học cần tìm</label>
  <input
    id="tim-khoa"
    name="q"
    type="search"
    inputmode="search"
    enterkeyhint="search"
    autocomplete="off"
    required
  >
  <button type="submit">Tìm khóa học</button>
</form>
```

Ở đây, `type="search"`, `inputmode="search"` và `enterkeyhint="search"` cùng hướng đến một tác vụ dễ hiểu. Kết quả vẫn phụ thuộc việc endpoint thực sự xử lý truy vấn.

### Form yêu cầu tư vấn

```html
<form action="/tu-van" method="post">
  <h2>Yêu cầu tư vấn khóa HTML</h2>

  <div>
    <label for="ho-va-ten">Họ và tên</label>
    <input
      id="ho-va-ten"
      name="ho-va-ten"
      type="text"
      inputmode="text"
      autocomplete="name"
      autocapitalize="words"
      enterkeyhint="next"
      required
    >
  </div>

  <div>
    <label for="email-tu-van">Email</label>
    <input
      id="email-tu-van"
      name="email"
      type="email"
      inputmode="email"
      autocomplete="email"
      enterkeyhint="next"
      required
    >
  </div>

  <div>
    <label for="so-dien-thoai">Số điện thoại</label>
    <input
      id="so-dien-thoai"
      name="dien-thoai"
      type="tel"
      inputmode="tel"
      autocomplete="tel"
      enterkeyhint="next"
    >
  </div>

  <div>
    <label for="noi-dung">Nội dung cần tư vấn</label>
    <textarea
      id="noi-dung"
      name="noi-dung"
      rows="4"
      inputmode="text"
      enterkeyhint="enter"
      required
    ></textarea>
  </div>

  <button type="submit">Gửi yêu cầu tư vấn</button>
</form>
```

Thiết kế này cho thấy:

- Loại dữ liệu đúng trước, gợi ý bàn phím sau.
- Mỗi trường có nhãn hiển thị và tên gửi riêng.
- `enterkeyhint="next"` là gợi ý ở các ô ngắn, không thay thế thứ tự focus HTML.
- `<textarea>` giữ khả năng xuống dòng, nút gửi giúp người dùng chủ động submit.
- Trình duyệt có thể kiểm tra `required`, `type="email"` ở mức thích hợp; máy chủ vẫn phải xác thực dữ liệu nhận được.
- Nếu script bị chặn, hai form vẫn có cấu trúc và cách gửi chuẩn khi endpoint tồn tại.

Không nên biến mọi ô thành `type="text"` rồi chỉ đổi `inputmode`, vì như vậy sẽ bỏ qua ngữ nghĩa và khả năng kiểm tra tích hợp của những loại input như email hoặc url.

## 20. Lỗi thường gặp và cách sửa

| Lỗi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `inputmode="numeric"` và cho rằng không ai nhập được chữ. | Bàn phím chỉ là gợi ý; vẫn có dán hoặc phương thức nhập khác. | Thêm kiểm tra đúng dữ liệu, xác thực phía máy chủ. |
| Dùng `type="number"` cho OTP hoặc mã bưu chính có số 0 đầu. | Dữ liệu là **mã**, không phải số lượng. | Dùng `type="text" inputmode="numeric"` nếu mã chỉ gồm chữ số. |
| Chọn `inputmode="numeric"` cho số âm/thập phân hợp lệ. | Một số bàn phím có thể thiếu dấu cần thiết. | Chọn `decimal` khi phù hợp, kiểm tra thiết bị/locale và quy tắc dữ liệu. |
| Chọn `inputmode="numeric"` cho mã bưu chính có chữ. | Người dùng khó nhập ký tự hợp lệ. | Dùng `text` và kiểm tra đúng quốc gia/định dạng. |
| Dùng `type="number"` cho số điện thoại. | Không phù hợp với dấu `+`, số 0 đầu và cách viết quốc tế. | Dùng `type="tel" inputmode="tel"`. |
| Viết `enterkeyhint="next"` rồi nghĩ focus chắc chắn chuyển sang ô tiếp theo. | Thuộc tính không phải lệnh focus. | Giữ thứ tự DOM hợp lý; chỉ viết logic focus nếu thật sự cần. |
| Viết `enterkeyhint="send"` trên textarea rồi nghĩ tin sẽ tự gửi. | Chỉ là gợi ý phím. | Cung cấp nút submit hoặc chức năng gửi được cài đặt và kiểm thử. |
| Dùng `enterkeyhint="search"` nhưng không có hành động tìm kiếm. | Nhãn phím không tự tạo endpoint. | Dùng `<form>`, `name` và nút submit thật. |
| Chỉ dùng `placeholder` mà không có `<label>`. | Nhãn biến mất khi nhập, khó tiếp cận. | Có label hiển thị, placeholder chỉ bổ trợ. |
| Dùng `maxlength` để hạn chế chữ số trên `type="number"`. | Thuộc tính này không giải quyết độ dài kiểu number như text. | Chọn đúng kiểu dữ liệu và áp dụng ràng buộc phù hợp. |
| Ghi `pattern="[0-9]+"` cho mọi dữ liệu “có số”. | Có thể chặn dấu âm, phần thập phân, mã quốc tế hoặc ký tự hợp lệ. | Xác định đặc tả dữ liệu và locale trước. |
| Cho rằng `autocomplete="one-time-code"` bảo đảm lấy mã SMS. | Khả năng phụ thuộc môi trường và quyền. | Luôn cho nhập/dán thủ công, xác thực mã trên máy chủ. |
| Chặn dán mã OTP để buộc người dùng gõ. | Gây khó khăn không cần thiết, đặc biệt với công nghệ hỗ trợ. | Cho dán và tự điền khi phù hợp. |
| Chỉ thiết kế trên chế độ responsive của desktop. | Giả lập viewport không đồng nghĩa bàn phím ảo thật. | Kiểm tra trên thiết bị di động đại diện. |
| Phụ thuộc script để tạo mọi ô nhập. | Form không xuất hiện khi JavaScript lỗi. | Ưu tiên HTML ban đầu và cải thiện tiến bộ (*progressive enhancement*). |
| Xem `inputmode` là một cơ chế bảo mật. | Không kiểm soát được giá trị gửi hay quyền truy cập. | Kiểm tra backend, HTTPS, chính sách dữ liệu và xác thực thích hợp. |

## 21. Bài thực hành: chọn gợi ý nhập phù hợp

Giả sử một website học HTML có các trường sau. Các trường là ví dụ độc lập để đánh giá **ý nghĩa dữ liệu và trải nghiệm nhập**, không phải một giao dịch bắt buộc phải gửi cùng lúc.

| Trường | Yêu cầu dữ liệu | Hành vi mong muốn |
| --- | --- | --- |
| Mã xác minh | Đúng 6 chữ số ASCII; giữ số 0 đầu nếu có. | Gợi ý bàn phím số; phím hành động gợi ý hoàn tất. |
| Email đăng ký | Địa chỉ email. | Bàn phím thuận tiện nhập `@`; sau đó còn bước nhập khác. |
| Số điện thoại | Có thể có mã quốc gia `+`. | Bàn phím điện thoại. |
| Tìm bài học | Một chuỗi tìm kiếm. | Phím hành động gợi ý tìm kiếm; có nút Tìm. |
| Số chỗ học | Số nguyên từ 1 đến 20. | Ràng buộc số lượng đúng ngữ nghĩa. |
| Ghi chú | Có thể chứa nhiều dòng. | Nhập văn bản, cho phép xuống dòng. |

**Bài A — Mã xác minh:** Viết ô nhập có label, `type="text"`, `inputmode` phù hợp, `maxlength`, `pattern` và `autocomplete` dành cho mã một lần. Có nút submit.

**Bài B — Email:** Viết ô nhập email bắt buộc, có `autocomplete` và `enterkeyhint` phù hợp khi sau email còn một trường khác.

**Bài C — Số điện thoại:** Giải thích vì sao `type="number"` không phù hợp. Viết một ô có `type`, `inputmode` và `autocomplete` phù hợp.

**Bài D — Tìm kiếm:** Viết một form GET có ô truy vấn `name="q"` và nút tìm kiếm. `enterkeyhint="search"` có tự gửi form không?

**Bài E — Số lượng:** Chọn giữa `type="text" inputmode="numeric"` và `type="number" min="1" max="20" step="1"`. Giải thích lựa chọn.

**Bài F — Nhập nhiều dòng:** Viết textarea cho ghi chú. Nếu gắn `enterkeyhint="send"`, có chắc Enter sẽ gửi nội dung không?

**Bài G — Chẩn đoán:** Hai thiết bị di động hiển thị bàn phím khác nhau dù cùng `inputmode="decimal"`. Có phải HTML chắc chắn sai không? Cần kiểm tra điều gì?

### Đáp án tự đối chiếu

**Bài A:**

```html
<form action="/xac-minh" method="post">
  <label for="otp">Mã xác minh (6 chữ số)</label>
  <input
    id="otp"
    name="otp"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    maxlength="6"
    pattern="[0-9]{6}"
    enterkeyhint="done"
    required
  >
  <button type="submit">Xác minh</button>
</form>
```

Dữ liệu vẫn phải được xác thực trên máy chủ; `inputmode` không chặn dán ký tự sai.

**Bài B:**

```html
<label for="email">Email đăng ký</label>
<input
  id="email"
  name="email"
  type="email"
  inputmode="email"
  autocomplete="email"
  enterkeyhint="next"
  required
>
```

**Bài C:** Số điện thoại không phải số lượng; nó có thể có số 0 đầu và ký hiệu `+`. Một cách viết phù hợp:

```html
<label for="phone">Số điện thoại</label>
<input
  id="phone"
  name="phone"
  type="tel"
  inputmode="tel"
  autocomplete="tel"
>
```

**Bài D:**

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="query">Tìm bài học</label>
  <input
    id="query"
    name="q"
    type="search"
    inputmode="search"
    enterkeyhint="search"
    required
  >
  <button type="submit">Tìm</button>
</form>
```

`enterkeyhint="search"` chỉ gợi ý nhãn phím; nút submit và hành vi form mới tạo hành động gửi đúng ngữ nghĩa. Việc Enter có kích hoạt implicit submission còn phụ thuộc quy tắc trình duyệt và cấu trúc form.

**Bài E:** Chọn `type="number" min="1" max="20" step="1"` vì đây là số lượng dùng để đếm, có giới hạn số học. Có thể khai báo thêm gợi ý bàn phím nếu cần và đã thử trên thiết bị, nhưng không cần đổi `type` thành text chỉ để xuất hiện bàn phím số.

```html
<label for="so-cho">Số chỗ học (1–20)</label>
<input
  id="so-cho"
  name="so-cho"
  type="number"
  min="1"
  max="20"
  step="1"
  required
>
```

**Bài F:**

```html
<label for="note">Ghi chú</label>
<textarea
  id="note"
  name="note"
  rows="4"
  inputmode="text"
  enterkeyhint="enter"
></textarea>
```

`enterkeyhint="send"` **không tự tạo chức năng gửi**, và textarea vẫn cần hỗ trợ nhập nhiều dòng theo thiết kế.

**Bài G:** Không nhất thiết sai. `inputmode` là gợi ý, còn bàn phím thực phụ thuộc browser, OS, locale và phương thức nhập. Hãy kiểm tra giá trị HTML/DOM, thiết bị mục tiêu, khả năng nhập dấu thập phân và dữ liệu hợp lệ; dùng ràng buộc và thông báo đúng thay vì cố ép mọi bàn phím giống nhau.

## 22. Checklist trước khi xuất bản

- Đã chọn `type` theo **bản chất dữ liệu** (email, URL, số lượng, điện thoại, chuỗi mã) chưa?
- `inputmode` có giúp nhập đúng ký tự hợp lệ trên thiết bị mục tiêu mà không chặn dấu/ký tự cần thiết?
- Có phân biệt `inputmode` chỉ gợi ý bàn phím với `pattern`, `required`, `min`/`max` và xác thực trên máy chủ?
- Với mã gồm chữ số, có cần giữ số 0 đầu, độ dài cố định hoặc cho phép dấu `+`/`-`?
- Với số thập phân, đã xét dấu phân cách theo locale và cách trình duyệt xử lý `type="number"`?
- Với điện thoại, có dùng `type="tel"` thay vì `number` nếu dữ liệu là số liên hệ?
- `enterkeyhint` có mô tả hành động hợp lý mà không khiến người dùng tin rằng trình duyệt chắc chắn đổi focus hoặc submit?
- Mọi form có nhãn hiển thị, thông điệp hướng dẫn và **nút submit thật** khi cần gửi?
- Có dùng `autocomplete` đúng mục đích, không hứa tự điền hoặc xác thực tự động?
- Khi lỗi kiểm tra xảy ra, người dùng có được giữ dữ liệu nhập và nhận thông báo sửa lỗi cụ thể?
- Trường OTP có cho phép dán/tự điền hợp lệ, và kiểm tra mã trên máy chủ?
- Trên thiết bị di động thật, bàn phím ảo có hỗ trợ ký tự cần nhập, và phím Enter có hành vi chấp nhận được?
- Với bàn phím vật lý và công nghệ hỗ trợ, nhãn và thứ tự focus có rõ ràng không?
- Nếu CSS/JavaScript tải chậm hoặc thất bại, biểu mẫu HTML cơ bản vẫn đọc và gửi được khi endpoint hoạt động?
- Đã đọc lại dữ liệu gửi thực tế, kiểm tra an toàn và không phụ thuộc vào các gợi ý bàn phím như lớp bảo mật?

**Ghi nhớ:** `inputmode` gợi ý **kiểu bàn phím ảo**, `enterkeyhint` gợi ý **cách thể hiện phím Enter**. Cả hai giúp nhập liệu trên thiết bị di động thuận tiện hơn nhưng không tự kiểm tra dữ liệu, không bảo đảm chuyển focus và không thay thế hành động gửi. Hãy chọn `type` đúng ngữ nghĩa, dùng `autocomplete` và ràng buộc phù hợp, giữ nhãn/nút submit rõ ràng và xác thực dữ liệu trên máy chủ để biểu mẫu vẫn dễ tiếp cận và dùng được khi mạng chậm hoặc gặp lỗi.
