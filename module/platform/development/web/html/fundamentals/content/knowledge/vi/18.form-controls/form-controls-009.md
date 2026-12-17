# `<datalist>`, gợi ý nhập và giới hạn phụ thuộc trình duyệt

**Chương:** Điều khiển biểu mẫu  
**Học phần:** WEB_HTML

Một trang đăng ký khóa học muốn giúp người học nhập tên công nghệ nhanh hơn. Khi họ gõ “ht”, trình duyệt có thể gợi ý “HTML”. Nếu họ cần ghi một công nghệ chưa có trong danh sách, liệu có được nhập tiếp không? Và nếu trên điện thoại danh sách gợi ý trông khác trên máy tính, đó có phải lỗi HTML?

Phần tử **`<datalist>`** giúp cung cấp **những giá trị được gợi ý** cho một số loại `<input>`. Nó không thay thế ô nhập, không tự tạo một hệ thống tìm kiếm từ máy chủ và **không giới hạn người dùng chỉ được chọn các giá trị đã liệt kê**.

```html
<label for="cong-nghe">Công nghệ muốn học</label>
<input
  id="cong-nghe"
  name="congNghe"
  list="goi-y-cong-nghe"
>

<datalist id="goi-y-cong-nghe">
  <option value="HTML"></option>
  <option value="CSS"></option>
  <option value="JavaScript"></option>
</datalist>
```

Trong môi trường hỗ trợ, người học có thể chọn một gợi ý hoặc gõ một giá trị khác, chẳng hạn `Web Components`. Các tùy chọn không tự động trở thành yêu cầu bắt buộc.

Bài học thuộc WEB_HTML: xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu thành DOM và tổ chức tải tài nguyên. Mục tiêu là giữ một **ô nhập HTML thật** hoạt động được khi JavaScript, CSS hoặc các thành phần giao diện bổ sung tải chậm hay lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liên kết `<input list="...">` với `<datalist id="...">` và các `<option value="...">`.
2. Giải thích đúng vai trò của `<input>`, `<datalist>`, `<option>`, `label`, `id`, `name` và `value`.
3. Phân biệt gợi ý nhập với việc **ràng buộc tập giá trị**, và biết khi nào phải chọn `<select>`.
4. Hiểu khác biệt giữa **`datalist`** và **`autocomplete`** của trình duyệt.
5. Nhận biết các giới hạn hỗ trợ theo **loại input, trình duyệt, thiết bị, phóng to, tương phản và trình đọc màn hình**.
6. Kết hợp `required`, `type`, `min`, `max`, `step` hoặc `pattern` mà không nhầm chúng với danh sách gợi ý.
7. Kiểm thử bằng bàn phím, DevTools và tình huống JavaScript không chạy, rồi chọn phương án thay thế phù hợp.

## 1. `<datalist>` giải quyết bài toán gì?

Ví dụ trang tìm bài học:

```html
<form action="/tim-kiem" method="get">
  <label for="chu-de">Chủ đề cần tìm</label>
  <input
    id="chu-de"
    name="chuDe"
    type="search"
    list="chu-de-goi-y"
  >

  <datalist id="chu-de-goi-y">
    <option value="Cấu trúc HTML"></option>
    <option value="Liên kết"></option>
    <option value="Biểu mẫu"></option>
    <option value="Bảng dữ liệu"></option>
  </datalist>

  <button type="submit">Tìm bài học</button>
</form>
```

Ở đây có **hai công việc**:

- `<input type="search">` nhận văn bản và có `name="chuDe"` để gửi dữ liệu.
- `<datalist>` cung cấp những giá trị có thể **gợi ý** trong lúc người dùng tương tác với input.

Trang `/tim-kiem` phải tồn tại ở phía máy chủ nếu muốn có kết quả tìm kiếm thực sự. `<datalist>` chỉ hỗ trợ **nhập liệu**, không tự lọc cơ sở dữ liệu, gửi request hay hiển thị kết quả.

Nếu người dùng nhập `Thẻ ngữ nghĩa` không có trong danh sách, trường vẫn có thể chấp nhận giá trị đó, miễn nó không vi phạm những ràng buộc khác của input. Đây là đặc điểm cốt lõi khiến `<datalist>` thích hợp cho tình huống **vừa gợi ý, vừa cho phép câu trả lời mới**.

### 1.1. Nhận diện các thành phần

| Thành phần | Vai trò |
| --- | --- |
| `<label for="chu-de">` | Nhãn đọc được, liên kết với ô nhập qua `id`. |
| `<input id="chu-de">` | Điều khiển mà người dùng gõ hoặc chọn giá trị. |
| `name="chuDe"` | Tên trường gửi cho máy chủ. |
| `list="chu-de-goi-y"` | Tham chiếu tới danh sách gợi ý. |
| `<datalist id="chu-de-goi-y">` | Chứa các phương án gợi ý. |
| `<option value="Biểu mẫu">` | Một giá trị có thể được chọn để điền vào input. |
| `<button type="submit">` | Kích hoạt gửi biểu mẫu. |

**Hai cặp quan hệ khác nhau:**

```text
label[for="chu-de"]  ──────> input[id="chu-de"]
input[list="chu-de-goi-y"] ─> datalist[id="chu-de-goi-y"]
```

Đừng nhầm `id` của input với `id` của datalist. Chúng **phải là những định danh khác nhau** trong cùng tài liệu.

### 1.2. `<datalist>` không phải điều khiển nhập độc lập

Chỉ viết:

```html
<datalist id="mau">
  <option value="HTML"></option>
  <option value="CSS"></option>
</datalist>
```

thì **chưa có ô nhập để người dùng tương tác**. Cần một `<input>` phù hợp tham chiếu danh sách:

```html
<label for="mon-hoc">Môn học</label>
<input id="mon-hoc" name="monHoc" list="mau">
```

Người dùng tập trung vào **input**, không phải đi vào từng `<option>` của datalist như những trường HTML độc lập.

## 2. Cú pháp chuẩn và quan hệ bằng `id`

Một ví dụ đầy đủ, tối giản:

```html
<label for="ngon-ngu">Ngôn ngữ lập trình</label>
<input
  id="ngon-ngu"
  name="ngonNgu"
  type="text"
  list="danh-sach-ngon-ngu"
>

<datalist id="danh-sach-ngon-ngu">
  <option value="JavaScript"></option>
  <option value="TypeScript"></option>
  <option value="Python"></option>
</datalist>
```

Các quy tắc nên ghi nhớ:

1. Giá trị `list` trên `<input>` phải trùng chính xác với `id` của `<datalist>` **trong cùng cây DOM phù hợp**.
2. `id` phải duy nhất, không được có nhiều phần tử cùng `id`.
3. Mỗi `<option>` nên khai báo `value` rõ ràng để người học biết dữ liệu nào được điền.
4. `<datalist>` không có thuộc tính `name` để gửi như một trường biểu mẫu; **giá trị nằm ở input**.
5. Không cần JavaScript để cung cấp các gợi ý tĩnh trên trình duyệt có hỗ trợ.

### 2.1. Sai `list` thì điều gì xảy ra?

```html
<input id="khoa" name="khoa" list="goi-y-khoa">

<datalist id="danh-sach-khoa">
  <option value="HTML"></option>
</datalist>
```

`list="goi-y-khoa"` không trùng `id="danh-sach-khoa"`, nên input **không nhận được nguồn gợi ý như dự kiến**.

Sửa:

```html
<input id="khoa" name="khoa" list="danh-sach-khoa">

<datalist id="danh-sach-khoa">
  <option value="HTML"></option>
</datalist>
```

Giá trị ID có phân biệt chữ hoa/chữ thường. Nên áp dụng quy ước tên đơn giản, chữ thường không dấu và gạch ngang để dễ duy trì.

### 2.2. `list` không trỏ tới URL

Khác với liên kết có `href="#id"`, thuộc tính `list` nhận **ID trực tiếp**, không có dấu `#`:

```html
<!-- Đúng -->
<input list="goi-y">

<!-- Sai kỳ vọng: không dùng cú pháp fragment -->
<input list="#goi-y">
```

Mặc dù cả hai đều liên quan một định danh, quy tắc cú pháp của chúng **khác nhau**.

### 2.3. Không tự vượt qua ranh giới Shadow DOM

Theo mô hình HTML hiện đại, nguồn gợi ý của `list` được tìm theo **cùng cây DOM (same tree)**. Nếu input nằm trong một shadow root còn datalist ở ngoài, chỉ trùng chuỗi `id` chưa chắc làm chúng liên kết.

Trong ứng dụng dùng Web Components, đặt input và datalist trong cùng cây thích hợp hoặc thiết kế giao diện theo cơ chế của thành phần đó. Đây không phải vấn đề CSS: nó liên quan cách DOM được tổ chức.

## 3. `<option value>` quyết định giá trị được chọn

`<option>` trong datalist có thể có `value` và thông tin nhãn phụ:

```html
<label for="chu-de-ma">Mã chủ đề</label>
<input id="chu-de-ma" name="maChuDe" list="goi-y-ma">

<datalist id="goi-y-ma">
  <option value="html" label="Nền tảng HTML"></option>
  <option value="css" label="Thiết kế CSS"></option>
  <option value="js" label="JavaScript"></option>
</datalist>
```

Nếu người dùng chọn gợi ý mang `value="html"`, **giá trị input được điền là `html`**, không phải chuỗi `Nền tảng HTML`. Trên các trình duyệt khác nhau, nhãn từ `label` hoặc nội dung của option có thể được hiển thị khác nhau, hoặc kết hợp cùng `value`.

Đừng giả định danh sách xổ xuống **luôn** trình bày hai cột “mã – mô tả” hoặc sẽ sử dụng cách hiển thị giống nhau trên Chrome, Firefox, Safari và các thiết bị di động.

### 3.1. Nhãn gợi ý và giá trị gửi là hai việc khác nhau

Ví dụ:

```html
<datalist id="goi-y-nhom">
  <option value="web" label="Lập trình web"></option>
  <option value="mobile" label="Ứng dụng di động"></option>
</datalist>
```

Bảng ý nghĩa:

| Option | Giá trị thực của input khi chọn | Nhãn hỗ trợ hiển thị |
| --- | --- | --- |
| `value="web"` | `web` | `Lập trình web` |
| `value="mobile"` | `mobile` | `Ứng dụng di động` |

Nếu bạn muốn dữ liệu **phải là mã** `web` hoặc `mobile`, nhưng đồng thời người dùng **không được nhập giá trị khác**, `<datalist>` **không đủ để bảo đảm** điều kiện đó. Với một tập hữu hạn bắt buộc, thường nên dùng `<select>`.

### 3.2. Nội dung giữa thẻ `<option>`

Một cách viết khác:

```html
<datalist id="goi-y-ma">
  <option value="html">Nền tảng HTML</option>
  <option value="css">Thiết kế CSS</option>
</datalist>
```

Trình duyệt có thể dùng văn bản giữa thẻ làm nhãn gợi ý hoặc hiển thị kèm `value`, tùy môi trường. Không dựa vào nội dung đó để thay đổi **giá trị được điền**; khi chọn, giá trị chính vẫn là `value`.

Để tránh nhầm lẫn, tài liệu và bài kiểm thử nên phân biệt **“người dùng thấy gì trong popup?”** với **“input.value là gì?”**.

### 3.3. Gợi ý trùng và tùy chọn không hợp lệ

Nên tránh nhiều option có cùng `value` nhưng nhãn khác nhau: người dùng có thể thấy các gợi ý khó phân biệt và ứng dụng không biết họ định chọn “bản ghi nào” chỉ từ `input.value`.

Các phương án `disabled`, rỗng hoặc không tương thích với kiểu input có thể bị loại khỏi tập gợi ý theo quy tắc xử lý. Hãy cung cấp danh sách rõ ràng, hợp lệ, không dựa vào những mục bị vô hiệu hóa như lời giải thích cho người dùng.

## 4. `<datalist>` khác `<select>` như thế nào?

Đây là quyết định thiết kế quan trọng nhất.

**`<datalist>` = gợi ý cho ô nhập.** Người dùng có thể nhập một chuỗi khác với mọi option nếu nó vẫn thỏa những ràng buộc của input.

**`<select>` = lựa chọn từ các option của điều khiển.** Người dùng chọn một phương án được cung cấp (hoặc trạng thái chưa chọn, nếu thiết kế có), chứ không tự nhập một giá trị tùy ý như ô văn bản.

### 4.1. Dùng `<datalist>` khi cho phép câu trả lời mới

```html
<label for="cong-cu">Công cụ đang sử dụng</label>
<input
  id="cong-cu"
  name="congCu"
  list="cong-cu-pho-bien"
>

<datalist id="cong-cu-pho-bien">
  <option value="VS Code"></option>
  <option value="WebStorm"></option>
  <option value="Vim"></option>
</datalist>
```

Người dùng có thể nhập `Neovim` hoặc một công cụ khác. Nếu nghiệp vụ **cần ghi nhận công cụ mới**, đây là hành vi hợp lý.

### 4.2. Dùng `<select>` khi chỉ được chọn từ danh mục

```html
<label for="cap-do">Cấp độ khóa học</label>
<select id="cap-do" name="capDo" required>
  <option value="">-- Chọn cấp độ --</option>
  <option value="co-ban">Cơ bản</option>
  <option value="trung-cap">Trung cấp</option>
  <option value="nang-cao">Nâng cao</option>
</select>
```

Ở đây hệ thống chỉ có **ba cấp độ hợp lệ**. Điều khiển `<select>` là lựa chọn tự nhiên vì người dùng không cần tự tạo cấp độ mới.

### 4.3. Bảng quyết định

| Tiêu chí | `<input list>` + `<datalist>` | `<select>` |
| --- | --- | --- |
| Có thể nhập giá trị chưa có trong option? | **Có**, nếu thỏa quy tắc input | **Không**, theo danh mục của select |
| Thành phần có focus và gửi dữ liệu | `<input>` | `<select>` |
| Hỗ trợ gợi ý khi gõ | Phụ thuộc trình duyệt và loại input | Có hành vi chọn danh sách gốc; không phải cùng mô hình gợi ý |
| Hình thức popup | Tùy trình duyệt, khó tùy biến | Điều khiển gốc của trình duyệt, cũng có giới hạn tạo kiểu |
| Nghiệp vụ có tập mã bắt buộc | Không tự bảo đảm | Thường phù hợp hơn |
| Ghi nhận một tên mới tự do | Phù hợp | Không phù hợp nếu không có option mới |
| Hỗ trợ bàn phím/trình đọc màn hình | Cần kiểm thử kỹ theo tổ hợp | Cũng cần kiểm thử nhưng là điều khiển chọn gốc có mục đích rõ |

**Nguyên tắc:** Nếu yêu cầu là “chọn một trong ba mã **và không được nhập khác**”, hãy chọn `<select>`. Nếu yêu cầu là “gợi ý vài tên phổ biến nhưng cho phép tên khác”, chọn `<datalist>`.

### 4.4. Khi nào cân nhắc một combobox tùy biến?

Một ứng dụng có thể cần kết quả tìm kiếm bất đồng bộ, gợi ý có nhóm, mô tả dài hoặc danh sách rất lớn. `<datalist>` không cung cấp đầy đủ giao diện tùy biến đó. Một combobox tùy biến có thể đáp ứng, nhưng phải triển khai và kiểm tra **quản lý focus, phím mũi tên, Enter, Escape, tên truy cập, trạng thái mở/đóng và thông báo tùy chọn**.

Đừng tự gắn `role="combobox"` và `aria-expanded` lên một input dùng datalist rồi coi như đã có một widget tùy biến hoàn chỉnh. Ưu tiên điều khiển gốc khi chúng đáp ứng được nhu cầu.

## 5. `datalist` không thay thế ràng buộc hợp lệ

Giả sử bạn cho nhập năm kinh nghiệm:

```html
<label for="kinh-nghiem">Số năm kinh nghiệm</label>
<input
  id="kinh-nghiem"
  name="soNam"
  type="number"
  min="0"
  max="20"
  step="1"
  list="goi-y-so-nam"
>

<datalist id="goi-y-so-nam">
  <option value="0"></option>
  <option value="1"></option>
  <option value="3"></option>
  <option value="5"></option>
</datalist>
```

Các giá trị `0`, `1`, `3`, `5` chỉ là **gợi ý**. Người dùng có thể nhập `7` và giá trị đó vẫn có thể hợp lệ vì nằm trong phạm vi `0..20` và theo bước `1`. Giá trị `25` không hợp lệ vì vượt `max="20"`, **không phải** vì không có trong datalist.

### 5.1. Các ràng buộc do input quyết định

| Thuộc tính hoặc kiểu input | Tác dụng | Có buộc giá trị thuộc datalist không? |
| --- | --- | --- |
| `required` | Yêu cầu có giá trị nếu điều khiển hỗ trợ | Không |
| `type="email"` | Kiểm tra cú pháp email theo cơ chế của input | Không |
| `type="url"` | Kiểm tra cú pháp URL | Không |
| `min`, `max`, `step` | Giới hạn/độ chia cho các kiểu dữ liệu hỗ trợ | Không |
| `minlength`, `maxlength` | Ràng buộc độ dài cho kiểu hỗ trợ | Không |
| `pattern` | Mẫu kiểm tra giá trị cho những kiểu input hỗ trợ | Không tự biến gợi ý thành danh mục |
| `<datalist>` | Cung cấp giá trị gợi ý | **Không** |

Đừng nhầm việc một giá trị không xuất hiện trong popup với việc nó sẽ bị từ chối khi gửi form.

### 5.2. Ví dụ về `pattern`

```html
<label for="ma-chu-de">Mã chủ đề</label>
<input
  id="ma-chu-de"
  name="maChuDe"
  list="goi-y-ma-chu-de"
  pattern="HTML|CSS|JS"
  title="Nhập HTML, CSS hoặc JS"
  required
>

<datalist id="goi-y-ma-chu-de">
  <option value="HTML"></option>
  <option value="CSS"></option>
  <option value="JS"></option>
</datalist>
```

`pattern` mới đưa ra **ràng buộc về chuỗi** trong ví dụ; `<datalist>` chỉ cho gợi ý. Tuy nhiên, khi danh mục cố định chỉ có ba lựa chọn, `<select>` đơn giản hơn và ít khả năng gây nhầm lẫn. Trình duyệt có thể bỏ qua điều kiện kiểm tra khi form được gửi theo những cơ chế đặc biệt, và người dùng có thể gửi yêu cầu HTTP ngoài giao diện: máy chủ vẫn phải xác minh.

`title` ở đây giúp giải thích quy tắc `pattern`, không thay thế `<label>` hoặc hướng dẫn hiển thị thường xuyên khi chúng cần thiết.

### 5.3. Giá trị phải được kiểm tra ở máy chủ

Nếu ứng dụng có danh sách mã được chấp nhận, đừng coi sự có mặt của `<option>` là biện pháp ngăn gửi dữ liệu khác. Máy chủ cần quyết định:

- Có chấp nhận tên mới không?
- Nếu chỉ chấp nhận mã có sẵn, mã nào hợp lệ?
- Giá trị có vượt giới hạn độ dài hoặc chứa nội dung nguy hiểm không?
- Có cần chuẩn hóa chữ hoa/chữ thường hoặc khoảng trắng không?

Việc kiểm tra phía máy chủ phải nhất quán với thông báo trong giao diện. Nếu cho phép nhập tự do, đừng thông báo sai rằng người dùng “bắt buộc phải chọn gợi ý”.

## 6. `datalist` và `autocomplete` của trình duyệt

Có hai nguồn gợi ý dễ bị nhầm:

1. **Danh sách tác giả cung cấp** bằng `<datalist>`.
2. **Tính năng tự điền/autocomplete của trình duyệt**, có thể dựa trên lịch sử, thông tin hồ sơ hoặc dữ liệu mà người dùng cho phép.

Ví dụ:

```html
<label for="thanh-pho">Thành phố</label>
<input
  id="thanh-pho"
  name="thanhPho"
  autocomplete="address-level2"
  list="thanh-pho-goi-y"
>

<datalist id="thanh-pho-goi-y">
  <option value="Hà Nội"></option>
  <option value="Đà Nẵng"></option>
  <option value="Huế"></option>
</datalist>
```

Ở đây:

- `list="thanh-pho-goi-y"` liên kết đến **những lựa chọn do tài liệu HTML khai báo**.
- `autocomplete="address-level2"` là **gợi ý mục đích trường cho cơ chế tự điền** của trình duyệt, không phải nguồn dữ liệu của datalist.

Tùy trình duyệt và cài đặt, người dùng có thể thấy những gợi ý khác ngoài option của datalist. Không thể dự đoán một cách tuyệt đối số mục, thứ tự hay cách trình bày của popup.

### 6.1. `autocomplete="off"` không phải công tắc datalist

Nếu bạn ghi:

```html
<input
  id="ten"
  name="ten"
  list="ten-goi-y"
  autocomplete="off"
>
```

điều đó **không có nghĩa** bạn đã xóa các `<option>` trong datalist hay bảo đảm trình duyệt không hiển thị mọi loại gợi ý. Các trình duyệt có thể có hành vi tự điền khác nhau theo loại trường và chính sách người dùng.

Không nên dùng `autocomplete="off"` tùy tiện để che các gợi ý hữu ích, nhất là ở biểu mẫu cần trải nghiệm nhanh và dễ tiếp cận.

### 6.2. `placeholder` cũng không thay nhãn

```html
<!-- Thiếu nhãn nhìn thấy -->
<input list="goi-y" placeholder="Nhập chủ đề">
```

Dòng placeholder có thể biến mất khi người dùng gõ và không thay thế một nhãn đúng ngữ nghĩa. Nên viết:

```html
<label for="chu-de">Chủ đề cần tìm</label>
<input
  id="chu-de"
  name="chuDe"
  list="goi-y"
  placeholder="Ví dụ: Biểu mẫu"
>
```

Ở đây `<label>` mô tả trường, còn `placeholder` chỉ là ví dụ tùy chọn.

## 7. Những loại `<input>` có thể dùng `list`

Không phải mọi kiểu `<input>` đều hỗ trợ thuộc tính `list`. Theo mô hình HTML, các kiểu phù hợp gồm nhóm văn bản/giá trị và một số điều khiển đặc biệt:

| Nhóm | Kiểu thường gặp | Cách gợi ý có thể xuất hiện |
| --- | --- | --- |
| Văn bản | `text`, `search`, `tel`, `url`, `email` | Popup lựa chọn, cách lọc và hiển thị tùy trình duyệt |
| Số | `number` | Các giá trị số gợi ý; vẫn chịu `min`, `max`, `step` |
| Ngày và giờ | `date`, `month`, `week`, `time`, `datetime-local` | Có thể tích hợp với bộ chọn ngày/giờ; mức hỗ trợ thay đổi |
| Thanh trượt | `range` | Có thể xuất hiện các vạch đánh dấu (*ticks*) |
| Chọn màu | `color` | Có thể xuất hiện bảng màu gợi ý |

Các kiểu **không sử dụng `list` theo cách này** gồm `password`, `hidden`, `checkbox`, `radio`, `file` và các kiểu nút. `<textarea>` và `<select>` cũng không dùng thuộc tính `list` để nối với datalist.

**Quan trọng:** Một kiểu input được phép sử dụng `list` theo đặc tả **không đồng nghĩa** mọi trình duyệt đều hiển thị chính xác cùng một giao diện hoặc hỗ trợ đầy đủ trên mọi nền tảng.

### 7.1. Text và search: trường hợp cơ bản nhất

```html
<label for="tu-khoa">Từ khóa</label>
<input
  id="tu-khoa"
  name="q"
  type="search"
  list="goi-y-tim-kiem"
>

<datalist id="goi-y-tim-kiem">
  <option value="semantic HTML"></option>
  <option value="form controls"></option>
  <option value="responsive images"></option>
</datalist>
```

Trình duyệt có thể hiển thị một danh sách xổ xuống và lọc theo phần đã gõ; cách kích hoạt hoặc sắp xếp không nên được coi là bảo đảm giữa mọi môi trường.

### 7.2. `type="email"`

```html
<label for="lien-he">Email liên hệ</label>
<input
  id="lien-he"
  name="email"
  type="email"
  list="email-goi-y"
>

<datalist id="email-goi-y">
  <option value="hocvien@example.org"></option>
  <option value="giaovien@example.org"></option>
</datalist>
```

Người dùng vẫn có thể nhập địa chỉ khác có cú pháp hợp lệ; danh sách không giới hạn họ vào hai email. Trình duyệt quyết định cách phối hợp gợi ý với kiểm tra `type="email"`.

### 7.3. `type="number"`

```html
<label for="so-buoi">Số buổi muốn học</label>
<input
  id="so-buoi"
  name="soBuoi"
  type="number"
  min="1"
  max="20"
  step="1"
  list="goi-y-so-buoi"
>

<datalist id="goi-y-so-buoi">
  <option value="4"></option>
  <option value="8"></option>
  <option value="12"></option>
</datalist>
```

Giá trị `6` vẫn có thể hợp lệ. Không suy ra người dùng chỉ được chọn `4`, `8`, `12`. Một option có giá trị không thể dùng cho kiểu số có thể không xuất hiện như gợi ý.

### 7.4. Ngày và giờ

```html
<label for="gio-hoc">Giờ học dự kiến</label>
<input
  id="gio-hoc"
  name="gioHoc"
  type="time"
  list="gio-pho-bien"
>

<datalist id="gio-pho-bien">
  <option value="08:00"></option>
  <option value="13:30"></option>
  <option value="19:00"></option>
</datalist>
```

Định dạng giá trị phải phù hợp với kiểu `time`. Tùy trình duyệt, gợi ý có thể tích hợp vào UI chọn giờ hoặc không xuất hiện theo cách giống `<input type="text">`. Nếu cần một danh sách giờ cố định có trải nghiệm nhất quán, cân nhắc `<select>`.

### 7.5. `type="range"`: vạch chia là một hình thức gợi ý

```html
<label for="muc-do">Mức độ tự tin (0–100)</label>
<input
  id="muc-do"
  name="mucDo"
  type="range"
  min="0"
  max="100"
  step="10"
  list="moc-muc-do"
>

<datalist id="moc-muc-do">
  <option value="0" label="Bắt đầu"></option>
  <option value="50" label="Trung bình"></option>
  <option value="100" label="Thành thạo"></option>
</datalist>
```

Một số trình duyệt có thể hiển thị vạch tại `0`, `50`, `100`, nhưng **không phải trình duyệt nào cũng hiển thị văn bản nhãn** cạnh các vạch. Người dùng vẫn có thể chọn các giá trị khác tuân theo `min`, `max`, `step`; datalist không biến thanh trượt thành ba lựa chọn rời rạc.

Nếu giá trị hiện tại cần được đọc rõ, bạn có thể cung cấp thêm `<output>` được cập nhật bằng JavaScript, với cách diễn đạt dự phòng khi JavaScript chưa chạy. Không dựa hoàn toàn vào nhãn của các vạch datalist.

### 7.6. `type="color"`: bảng màu gợi ý

```html
<label for="mau-chu-de">Màu chủ đề</label>
<input
  id="mau-chu-de"
  name="mauChuDe"
  type="color"
  list="mau-goi-y"
  value="#3366cc"
>

<datalist id="mau-goi-y">
  <option value="#3366cc"></option>
  <option value="#008866"></option>
  <option value="#cc6633"></option>
</datalist>
```

Trình duyệt có thể hiển thị một bảng màu được gợi ý, nhưng hỗ trợ và kiểu hiển thị có thể khác nhau. Nếu nghiệp vụ bắt buộc chính xác ba màu này, đừng dùng `datalist` như cơ chế duy nhất kiểm soát tập giá trị.

## 8. Giới hạn của giao diện phụ thuộc trình duyệt

`<datalist>` là một cơ chế HTML có ngữ nghĩa, nhưng popup gợi ý do **trình duyệt và nền tảng** quản lý. Đây là nguồn gốc của nhiều khác biệt.

### 8.1. Không thể dự đoán chính xác popup

Sự khác biệt có thể gồm:

- Gợi ý hiện khi người dùng focus, nhấp vào trường hay bắt đầu gõ.
- Có hoặc không có biểu tượng mũi tên để mở gợi ý.
- Cách lọc gợi ý theo văn bản đã nhập.
- Thứ tự gợi ý và sự kết hợp với lịch sử tự điền của trình duyệt.
- Việc hiển thị `label` so với `value`.
- Cách chọn gợi ý bằng phím mũi tên, Enter hoặc cảm ứng.
- Việc danh sách hiện trên thiết bị di động hay tích hợp trong bộ chọn của hệ điều hành.

Vì vậy, đừng thiết kế bài kiểm thử chỉ dựa vào một thao tác cứng như “nhấn đúng hai lần ArrowDown trên mọi trình duyệt sẽ chọn mục thứ hai”.

### 8.2. CSS tùy biến popup bị hạn chế

Bạn có thể tạo kiểu cho **input**:

```css
input[list] {
  font: inherit;
  width: min(100%, 24rem);
  padding: 0.6rem;
  border: 1px solid #777;
  border-radius: 0.3rem;
}
```

Nhưng phần **popup gợi ý gốc** không phải một danh sách HTML tùy biến hoàn toàn bằng CSS. Những bộ chọn như:

```css
datalist option {
  background: navy;
  color: white;
}
```

không bảo đảm thay đổi popup được vẽ bởi trình duyệt hoặc hệ điều hành. Đừng đưa tính năng bắt buộc vào màu nền, icon hoặc bố cục riêng của mỗi option mà bạn không thể bảo đảm hiển thị.

### 8.3. Phóng to và tương phản cao

Một số trình duyệt không phóng to cỡ chữ trong popup gợi ý cùng tỷ lệ với nội dung trang. Việc điều khiển màu sắc của popup cho chế độ tương phản cao cũng có thể rất hạn chế. Đây là các vấn đề thực tế về **khả năng tiếp cận**, không chỉ thẩm mỹ.

Nếu đối tượng người dùng cần phóng to nội dung mạnh hoặc tùy chỉnh tương phản, hãy kiểm tra sự đọc được của popup. Nếu không đạt yêu cầu, dùng một **điều khiển khác phù hợp** thay vì cố sửa bằng CSS không được hỗ trợ.

### 8.4. Trình đọc màn hình có thể không công bố gợi ý

Một số tổ hợp trình duyệt và trình đọc màn hình có thể không thông báo đầy đủ các mục trong popup gợi ý. Vì vậy:

- Không bắt người dùng **phải** chọn một gợi ý để hoàn thành biểu mẫu.
- Cung cấp nhãn và hướng dẫn rõ ràng cho input.
- Nếu nhiệm vụ thực chất là chọn một phương án bắt buộc, cân nhắc `<select>`.
- Kiểm thử với tổ hợp trình duyệt–công nghệ hỗ trợ mà sản phẩm cần hỗ trợ.
- Không giả định thêm `role="listbox"` hay `aria-expanded` thủ công sẽ sửa mọi vấn đề.

Dùng đúng HTML là nền tảng tốt, nhưng sự hỗ trợ của công nghệ hỗ trợ và user agent vẫn cần được xác minh ở môi trường thực tế.

## 9. Khả năng tiếp cận và thiết kế câu chữ

### 9.1. Có `<label>` nhìn thấy

```html
<label for="ky-nang">Kỹ năng muốn học</label>
<input
  id="ky-nang"
  name="kyNang"
  list="ky-nang-goi-y"
>
```

`<label>` mang ý nghĩa của ô nhập. `datalist` **không thay nhãn**; nó chỉ cung cấp những lựa chọn gợi ý.

### 9.2. Nói rõ có thể nhập giá trị khác

Nếu tự do nhập là một phần yêu cầu, hãy nói điều đó:

```html
<label for="cong-cu">Công cụ đang dùng</label>
<p id="goi-y-huong-dan">
  Bạn có thể chọn một gợi ý hoặc nhập tên công cụ khác.
</p>

<input
  id="cong-cu"
  name="congCu"
  list="danh-sach-cong-cu"
  aria-describedby="goi-y-huong-dan"
>

<datalist id="danh-sach-cong-cu">
  <option value="VS Code"></option>
  <option value="WebStorm"></option>
</datalist>
```

`aria-describedby` kết nối hướng dẫn với input để công nghệ hỗ trợ có thể đọc thêm ngữ cảnh. Đoạn hướng dẫn là văn bản thật, còn nhìn thấy được khi JavaScript không chạy hoặc popup không xuất hiện.

### 9.3. Đừng dựa vào placeholder hoặc biểu tượng mũi tên

Một số trình duyệt không hiển thị mũi tên gợi ý theo cách bạn mong đợi. Nếu cần người dùng hiểu có thể gõ và chọn, hãy giải thích trong văn bản hoặc trên nhãn. Không chỉ dùng một icon không có tên truy cập.

### 9.4. Bàn phím và cảm ứng

Hãy kiểm tra rằng người dùng có thể:

1. Dùng `Tab` đến ô nhập.
2. Gõ văn bản bình thường.
3. Mở và chọn gợi ý bằng các thao tác mà trình duyệt đó hỗ trợ.
4. Gõ một giá trị khác gợi ý mà không bị giao diện khóa.
5. Dùng `Tab` sang nút gửi rồi `Enter`/`Space` để kích hoạt.
6. Sử dụng biểu mẫu bằng cảm ứng nếu thiết bị có màn hình chạm.

Các bước chọn mục trong popup **có thể khác theo trình duyệt**. Quan trọng là chức năng nhập, đọc và gửi dữ liệu không bị chặn khi popup không dùng được.

## 10. Ví dụ HTML hoàn chỉnh: biểu mẫu tìm bài học

Ví dụ sau là **một trang HTML độc lập**, có thể lưu thành `datalist-demo.html` và mở trong trình duyệt. Nó dùng gợi ý tĩnh và không cần JavaScript.

Biểu mẫu gửi bằng `GET` tới **chính URL trang hiện tại** (`action=""`). Khi nhấn “Xem dữ liệu đã nhập”, trình duyệt có thể điều hướng lại trang và thêm chuỗi query vào URL; **không có chức năng tìm kiếm máy chủ** trong ví dụ này. Mục tiêu là quan sát hành vi nhập và dữ liệu gửi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành datalist trong biểu mẫu</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 44rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
    }

    label {
      display: block;
      font-weight: 600;
      margin-top: 1rem;
    }

    input, button {
      font: inherit;
    }

    input {
      box-sizing: border-box;
      width: 100%;
      max-width: 28rem;
      padding: 0.6rem;
    }

    button {
      margin-top: 1rem;
      padding: 0.6rem 1rem;
    }

    .huong-dan {
      max-width: 42rem;
    }
  </style>
</head>
<body>
  <header>
    <h1>Tìm chủ đề học HTML</h1>
    <p>
      Thử chọn gợi ý, rồi nhập một tên khác không có
      trong danh sách. Hai trường hợp đều có thể gửi.
    </p>
  </header>

  <main>
    <form action="" method="get">
      <label for="chu-de">Chủ đề cần học</label>

      <p class="huong-dan" id="chu-de-huong-dan">
        Gợi ý: Cấu trúc HTML, Liên kết, Biểu mẫu,
        Bảng dữ liệu. Bạn vẫn có thể nhập chủ đề khác.
      </p>

      <input
        id="chu-de"
        name="chuDe"
        type="search"
        list="goi-y-chu-de"
        aria-describedby="chu-de-huong-dan"
        placeholder="Ví dụ: Biểu mẫu"
        required
      >

      <datalist id="goi-y-chu-de">
        <option value="Cấu trúc HTML"></option>
        <option value="Liên kết"></option>
        <option value="Biểu mẫu"></option>
        <option value="Bảng dữ liệu"></option>
      </datalist>

      <label for="so-bai">Số bài dự kiến</label>
      <input
        id="so-bai"
        name="soBai"
        type="number"
        min="1"
        max="20"
        step="1"
        list="goi-y-so-bai"
        value="5"
      >

      <datalist id="goi-y-so-bai">
        <option value="3"></option>
        <option value="5"></option>
        <option value="10"></option>
      </datalist>

      <button type="submit">Xem dữ liệu đã nhập</button>
    </form>

    <section aria-labelledby="giai-thich">
      <h2 id="giai-thich">Cách quan sát</h2>
      <p>
        Sau khi gửi, kiểm tra thanh địa chỉ để xem
        chuDe và soBai trong query. Bản demo không
        có máy chủ tìm kiếm thật.
      </p>
    </section>
  </main>

  <footer>
    <p>
      Datalist hỗ trợ nhập liệu; nó không tự xác nhận
      một chủ đề có tồn tại trong cơ sở dữ liệu.
    </p>
  </footer>
</body>
</html>
```

### 10.1. Điều gì xảy ra nếu chọn gợi ý?

Nếu chọn `Biểu mẫu` và để số bài bằng `5`, sau khi gửi bằng `GET`, URL có thể chứa query tương đương:

```text
?chuDe=Bi%E1%BB%83u+m%E1%BA%ABu&soBai=5
```

Phần trăm và dấu cộng trong query là kết quả mã hóa form URL-encoded; nó **không** có nghĩa người dùng đã gõ các chuỗi phần trăm đó. Trình duyệt xử lý mã hóa dựa trên giá trị thực của input.

### 10.2. Điều gì xảy ra nếu nhập giá trị mới?

Nhập `Web Components` không có trong datalist. Vì input là `type="search"` với `required` và không có ràng buộc bắt chọn từ danh sách, giá trị **vẫn có thể hợp lệ**. Dữ liệu được gửi phản ánh nội dung người dùng nhập.

Nếu máy chủ tìm kiếm có thật, nó sẽ cần xử lý trường hợp không tìm thấy chủ đề, **không** thể tin rằng mọi giá trị đến từ một option.

### 10.3. Điều gì xảy ra khi không có CSS hoặc JavaScript?

- `<label>` và ô nhập vẫn xuất hiện trong cấu trúc HTML.
- Trên trình duyệt có hỗ trợ, `<datalist>` vẫn cung cấp gợi ý tĩnh.
- Nếu trình duyệt không thể hiện popup phù hợp, ô nhập vẫn dùng được để gõ giá trị.
- `required` và ràng buộc số vẫn thuộc điều khiển input trong môi trường hỗ trợ.
- Biểu mẫu vẫn có nút submit thật và gửi GET theo cơ chế trình duyệt.

Đây là **progressive enhancement**: thông tin và thao tác cơ bản không lệ thuộc script hay một popup được thiết kế riêng.

## 11. Quan sát DOM và giá trị được gửi

Từ trang ví dụ, mở DevTools → Elements và Console:

```js
const input = document.querySelector("#chu-de");
const danhSach = document.querySelector("#goi-y-chu-de");

console.log(input.getAttribute("list")); // "goi-y-chu-de"
console.log(danhSach.id);                // "goi-y-chu-de"
console.log(danhSach.options.length);    // 4
```

`danhSach.options` là một tập các phần tử option liên quan đến datalist. Đếm option trong DOM **không bảo đảm** người dùng đang nhìn thấy bốn dòng popup: trình duyệt có thể lọc gợi ý dựa trên giá trị đang gõ hoặc có cách thể hiện khác.

### 11.1. Đọc `input.value`, không đọc “mục đang chọn” như select

```js
console.log(input.value);
```

Sau khi chọn `Biểu mẫu`, kết quả mong đợi là:

```text
Biểu mẫu
```

Sau khi gõ `Web Components`, kết quả là:

```text
Web Components
```

Điểm khác với `<select>`: ứng dụng nên đọc **giá trị nhập thực tế**, không giả định có một `selectedIndex` mang ý nghĩa giống một danh sách lựa chọn bắt buộc.

### 11.2. Kiểm tra input đang trỏ tới datalist nào

Trên trình duyệt có hỗ trợ API:

```js
console.log(input.list);
// Phần tử <datalist id="goi-y-chu-de"> hoặc null
```

`input.list` khác với `input.getAttribute("list")`: biểu thức thứ nhất truy cập **phần tử nguồn gợi ý** qua DOM API, còn biểu thức thứ hai lấy **chuỗi ID** đã khai báo.

Nếu `input.list` là `null`, kiểm tra lại ID, loại input và phạm vi cây DOM. Việc API tồn tại cũng **chưa đủ** kết luận popup có hỗ trợ tiếp cận tốt trên mọi trình duyệt.

### 11.3. Kiểm tra dữ liệu biểu mẫu

Khi chưa gửi:

```js
const form = document.querySelector("form");
const duLieu = new FormData(form);

console.log(duLieu.get("chuDe"));
console.log(duLieu.get("soBai"));
```

Bạn sẽ thấy **giá trị input hiện tại** chứ không phải tất cả option trong datalist.

Một cách kiểm tra toàn bộ cặp tên–giá trị:

```js
for (const [ten, giaTri] of new FormData(form)) {
  console.log(ten, giaTri);
}
```

Đừng nhầm `<option>` bên trong `<datalist>` với các trường form được gửi. **`name` trên input** mới xác định tên dữ liệu cần gửi.

### 11.4. Kiểm tra ràng buộc nhập

Đối với ô số:

```js
const soBai = document.querySelector("#so-bai");

soBai.value = "7";
console.log(soBai.checkValidity()); // true trong ví dụ

soBai.value = "25";
console.log(soBai.checkValidity()); // false: vượt max=20
```

`7` không nằm trong datalist nhưng vẫn hợp lệ. Đây là phép kiểm chứng trực tiếp cho nguyên tắc: **gợi ý không quyết định tập dữ liệu hợp lệ**.

Lưu ý sự khác biệt giữa thay đổi giá trị bằng JavaScript trong Console và hành vi nhập thực tế của người dùng; đặc biệt với các ràng buộc độ dài, điều kiện kiểm tra có thể phụ thuộc nguồn gốc thao tác. Ví dụ sử dụng `min`/`max` nên minh họa rõ nhất cho vấn đề đang học.

## 12. Cập nhật gợi ý bằng JavaScript: tính năng bổ sung

Một ứng dụng có thể cập nhật các `<option>` theo dữ liệu mới. Nhưng bản thân `<datalist>` **không tự gọi API** và không tự tìm kiếm máy chủ. Muốn tải gợi ý từ xa, ứng dụng phải viết logic mạng và xử lý lỗi.

### 12.1. Ví dụ thay danh sách từ mảng cục bộ

HTML ban đầu có gợi ý tĩnh:

```html
<label for="ngon-ngu-lap-trinh">Ngôn ngữ</label>
<input
  id="ngon-ngu-lap-trinh"
  name="ngonNgu"
  list="ngon-ngu-goi-y"
>

<datalist id="ngon-ngu-goi-y">
  <option value="HTML"></option>
  <option value="CSS"></option>
</datalist>

<button id="tai-goi-y" type="button">
  Bổ sung gợi ý
</button>
```

JavaScript chỉ **nâng cấp danh sách**:

```js
const danhSach = document.querySelector("#ngon-ngu-goi-y");
const nut = document.querySelector("#tai-goi-y");

const giaTriMoi = [
  "HTML",
  "CSS",
  "JavaScript",
  "TypeScript"
];

nut.addEventListener("click", () => {
  const cacOption = giaTriMoi.map((giaTri) => {
    const option = document.createElement("option");
    option.value = giaTri;
    return option;
  });

  danhSach.replaceChildren(...cacOption);
});
```

Nếu JavaScript lỗi, input và **hai gợi ý tĩnh** vẫn hiện hữu; người dùng vẫn gõ được mọi giá trị hợp lệ. Ví dụ không cần API hay kết nối mạng.

**Lưu ý về UX:** Nút “Bổ sung gợi ý” ở trên là minh họa cho cách DOM cập nhật; nếu ứng dụng phải dùng trên trang thật, cần thông báo rõ rằng danh sách đã được cập nhật và kiểm thử công nghệ hỗ trợ. Đừng giả định popup sẽ tự mở hoặc tự công bố toàn bộ mục mới.

### 12.2. Đừng đưa chuỗi chưa tin cậy vào HTML thô

Khi gợi ý đến từ API hoặc dữ liệu người dùng, ưu tiên tạo `<option>` bằng DOM và gán `.value`/`.label` phù hợp thay vì ghép chuỗi HTML không kiểm soát rồi gán vào `innerHTML`. Cách tạo phần tử gốc giúp tránh một lớp lỗi chèn mã HTML tùy ý.

Máy chủ vẫn cần xác minh dữ liệu nhập, vì một người dùng có thể gõ hoặc gửi giá trị không tồn tại trong danh sách, dù các option được tải từ máy chủ.

### 12.3. Danh sách từ xa có những vấn đề khác

Nếu cập nhật gợi ý theo từng ký tự:

- Có thể phải xử lý yêu cầu mạng chậm hoặc lỗi.
- Kết quả của một truy vấn cũ có thể về sau truy vấn mới; cần tránh hiển thị dữ liệu lỗi thời.
- Danh sách quá lớn làm popup khó dùng; nên giới hạn số gợi ý và có chiến lược phân trang/tìm kiếm phù hợp.
- Không nên gửi dữ liệu nhạy cảm hoặc văn bản đang nhập tới một dịch vụ thứ ba mà không có lý do và chính sách phù hợp.
- Cần kiểm tra bàn phím, trình đọc màn hình và trạng thái đang tải; datalist không tự cung cấp tất cả những hành vi này.

Nếu yêu cầu giao diện vượt khả năng datalist, **đổi sang một mẫu điều khiển khác đã được thiết kế và kiểm thử** có thể tốt hơn việc cố biến datalist thành một bộ tìm kiếm tùy biến.

## 13. Kiểm thử giới hạn theo trình duyệt và công nghệ hỗ trợ

Bảng kiểm thử nên dựa trên **chức năng người dùng cần**, không chỉ ảnh chụp popup ở một trình duyệt.

### 13.1. Ma trận kiểm tra

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| Desktop, gõ văn bản | Có thể nhận và chọn gợi ý không? |
| Desktop, chỉ bàn phím | Có thể gõ, chọn/bỏ qua gợi ý và gửi form không? |
| Thiết bị di động | Popup hoặc bàn phím ảo có che mất ô nhập/nút gửi không? |
| Zoom lớn | Chữ của gợi ý có đọc được không? |
| Chế độ tương phản cao | Nội dung popup có phân biệt được không? |
| Trình đọc màn hình | Tên input và gợi ý có được thông báo đủ để hoàn thành tác vụ không? |
| Gõ giá trị không thuộc option | Form có nhận được giá trị khác như nghiệp vụ yêu cầu không? |
| Tắt JavaScript | Ô nhập và form gốc có còn dùng được không? |
| CSS tải lỗi | Label, hướng dẫn và điều khiển còn rõ nghĩa không? |
| Danh sách rỗng hoặc thiếu đích `id` | Input có còn gõ được, giao diện có giải thích hợp lý không? |

Không cần khẳng định cố định rằng một phiên bản trình duyệt bất kỳ **luôn** hỗ trợ hoặc không hỗ trợ toàn bộ hành vi. Mức hỗ trợ có thể thay đổi theo **phiên bản, hệ điều hành, loại input và tổ hợp công nghệ hỗ trợ**. Khi triển khai sản phẩm, hãy xác minh trên môi trường mục tiêu thay vì suy từ một trình duyệt.

### 13.2. Bài kiểm tra bàn phím cụ thể

Với trang ở mục 10:

1. Dùng `Tab` tới “Chủ đề cần học”.
2. Gõ `Bi`.
3. Quan sát cách trình duyệt hiển thị gợi ý “Biểu mẫu”.
4. Chọn nếu có thể, rồi kiểm tra giá trị trong input.
5. Xóa và nhập `Web Components`.
6. Nhấn `Tab` tới “Số bài dự kiến”; nhập `7`.
7. Gửi form bằng nút submit.
8. Kiểm tra query URL chứa cả hai giá trị đã nhập.

Nếu không có popup, **tác vụ nhập và gửi vẫn phải hoàn thành**. Đó là hành vi dự phòng quan trọng của một trường input thực.

### 13.3. Kiểm tra bằng trình đọc màn hình

Với người dùng công nghệ hỗ trợ, hãy xem:

- Input có tên từ `<label>` không?
- Hướng dẫn “Có thể chọn hoặc nhập khác” có được truyền đạt rõ không?
- Khi popup gợi ý xuất hiện, người dùng có biết các tùy chọn hay không?
- Có thể bỏ qua popup để nhập tự do không?
- Form có báo lỗi `required` hoặc `type` theo cách người dùng hiểu không?

Nếu trình đọc màn hình không công bố gợi ý nhưng **nghiệp vụ chỉ cần nhập tự do**, ô nhập vẫn có thể đáp ứng nhiệm vụ. Nếu **chọn đúng một mục là bước bắt buộc**, đây là dấu hiệu nên cân nhắc `<select>` hoặc một widget lựa chọn có hỗ trợ đã được xác minh.

## 14. Các lỗi phổ biến

| Cách làm | Vấn đề | Cách sửa |
| --- | --- | --- |
| `<input list="#goi-y">` | `list` cần chuỗi ID, không có `#`. | `list="goi-y"`. |
| `list="goi-y"` nhưng datalist có `id="goi-y-khac"` | Không tìm được nguồn gợi ý. | Đồng bộ chính xác các giá trị. |
| Không có `<input>`, chỉ có `<datalist>` | Chưa tạo điều khiển nhập. | Thêm input liên kết với datalist. |
| Input không có `<label>` | Người dùng không biết ý nghĩa trường. | Dùng `<label for>` và `id` phù hợp. |
| Dùng placeholder thay label | Placeholder biến mất khi gõ; không là nhãn đủ tin cậy. | Có label nhìn thấy. |
| Nghĩ chọn từ datalist là bắt buộc | Datalist chỉ cung cấp gợi ý. | Dùng `<select>` hoặc ràng buộc hợp lý rồi xác minh máy chủ. |
| Nghĩ `required` bắt người dùng chọn option | `required` chỉ yêu cầu có giá trị hợp lệ theo input. | Phân biệt ràng buộc với gợi ý. |
| Nghĩ `label` của option là giá trị gửi | Input nhận `value`. | Kiểm tra `input.value` và dữ liệu FormData. |
| Gắn `name` trên datalist để gửi danh sách | Datalist không là trường nhập để gửi các option. | Đặt `name` trên input. |
| Dùng `list` trên `<textarea>` hoặc `type="file"` | Không được hỗ trợ theo mô hình đó. | Chọn điều khiển và UI phù hợp. |
| Tự tạo kiểu CSS cho `datalist option` rồi kỳ vọng popup giống nhau | Popup gốc do trình duyệt/hệ điều hành kiểm soát. | Đừng dựa vào style của option cho chức năng bắt buộc. |
| Coi mũi tên và nhãn popup là luôn giống nhau | Hành vi phụ thuộc trình duyệt. | Kiểm thử theo chức năng và thiết bị. |
| Nghĩ popup có nội dung nên screen reader luôn đọc đủ | Một số tổ hợp công nghệ hỗ trợ có giới hạn. | Kiểm thử và cung cấp phương án thay thế. |
| Gắn `role="combobox"` tùy tiện | Thêm role không tự xây hành vi widget đúng. | Ưu tiên native, hoặc xây combobox đúng mẫu. |
| Danh sách chứa hàng nghìn option | Khó tìm và có thể ảnh hưởng hiệu năng/UI. | Giới hạn và thiết kế tìm kiếm phù hợp. |
| Chỉ cho nhập bằng JavaScript tùy biến | Script lỗi có thể khóa form. | Dựa trên input HTML thật và nâng cấp dần. |
| Backend tin rằng mọi giá trị phải nằm trong option | Người dùng có thể gửi dữ liệu khác bằng input hoặc HTTP trực tiếp. | Kiểm tra và chuẩn hóa ở máy chủ. |

## 15. Bài thực hành

Các tình huống dưới đây dùng dữ liệu giả định để học HTML. Không cần tra cứu bên ngoài.

### Bài 1 — Liên kết input với datalist

Viết một biểu mẫu cho trường “Công nghệ muốn học”, có các gợi ý `HTML`, `CSS`, `JavaScript`. Người dùng được nhập công nghệ khác. Yêu cầu:

- Input có `id`, `name`, `list` và label đúng.
- Datalist có `id` khớp và ba `<option value>`.
- Có nút gửi.
- Không cần JavaScript.

### Bài 2 — Tìm lỗi trong cấu trúc

Đoạn sau có ít nhất ba vấn đề:

```html
<form>
  <input id="chu-de" list="#goi-y" placeholder="Nhập chủ đề">
  <datalist id="goi-y-khac">
    <option value="HTML"></option>
    <option value="CSS"></option>
  </datalist>
  <button type="submit">Gửi</button>
</form>
```

Hãy chỉ ra các vấn đề với `list`, `id`, nhãn và tên trường rồi viết lại đúng.

### Bài 3 — Gợi ý hay lựa chọn bắt buộc?

Chọn `<datalist>` hoặc `<select>` cho mỗi tình huống và giải thích:

1. Gợi ý các tên công cụ lập trình phổ biến nhưng cho phép tên khác.
2. Chọn đúng một trong ba cấp độ: Cơ bản, Trung cấp, Nâng cao.
3. Gợi ý giờ họp nhưng cho phép người dùng nhập giờ khác hợp lệ.
4. Chọn một mã loại đơn hàng mà hệ thống chỉ cho phép `moi`, `xu-ly`, `hoan-tat`.

### Bài 4 — Đọc giá trị gửi

Cho:

```html
<label for="ma">Mã công nghệ</label>
<input id="ma" name="maCongNghe" list="ma-goi-y">

<datalist id="ma-goi-y">
  <option value="html" label="Nền tảng HTML"></option>
  <option value="css" label="Thiết kế CSS"></option>
</datalist>
```

Trả lời:

1. Nếu chọn gợi ý HTML, `input.value` là `html` hay `Nền tảng HTML`?
2. Nếu gõ `web-components`, input có thể chứa giá trị đó không?
3. Trình duyệt có bắt buộc hiển thị nhãn `Nền tảng HTML` y hệt nhau ở mọi môi trường không?
4. Tên trường được gửi là gì?

### Bài 5 — Datalist và ràng buộc số

Cho:

```html
<label for="so-luong">Số buổi</label>
<input
  id="so-luong"
  name="soLuong"
  type="number"
  min="1"
  max="12"
  step="1"
  list="goi-y-buoi"
>

<datalist id="goi-y-buoi">
  <option value="3"></option>
  <option value="6"></option>
  <option value="9"></option>
</datalist>
```

Hãy cho biết `5`, `12`, `15` có hợp lệ theo các ràng buộc của input không; giải thích vì sao giá trị không nằm trong datalist chưa chắc là sai.

### Bài 6 — Tạo gợi ý cho thanh trượt

Viết `<input type="range">` từ `0` đến `100`, `step="10"`, có `list` tham chiếu một datalist với ba mốc `0`, `50`, `100`. Ghi rõ điều gì **không được bảo đảm** về vạch và nhãn mốc trên các trình duyệt.

### Bài 7 — Kiểm tra qua Console

Giả sử input có `id="ngon-ngu"` và datalist có `id="ngon-ngu-goi-y"`. Viết JavaScript để:

1. Đọc chuỗi thuộc tính `list`.
2. Đọc phần tử được tham chiếu qua API `input.list`.
3. In ra các giá trị của `<option>` trong danh sách.
4. In giá trị thực người dùng đang nhập.
5. Giải thích vì sao danh sách option không tự là dữ liệu được gửi.

### Bài 8 — Thiết kế dự phòng

Một sản phẩm yêu cầu chọn **một danh mục cố định**, nhưng người thiết kế dùng datalist và chỉ kiểm thử trên một trình duyệt. Sau đó trình đọc màn hình không công bố gợi ý rõ và người dùng nhập một danh mục không tồn tại.

Hãy đề xuất cấu trúc HTML phù hợp hơn, cách kiểm tra phía máy chủ và một kế hoạch thử bằng bàn phím/công nghệ hỗ trợ.

---

## 16. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<form action="/dang-ky" method="post">
  <label for="cong-nghe">Công nghệ muốn học</label>
  <input
    id="cong-nghe"
    name="congNghe"
    list="goi-y-cong-nghe"
  >

  <datalist id="goi-y-cong-nghe">
    <option value="HTML"></option>
    <option value="CSS"></option>
    <option value="JavaScript"></option>
  </datalist>

  <button type="submit">Đăng ký</button>
</form>
```

Đây là form HTML gốc, không cần JS. Đường dẫn `/dang-ky` chỉ minh họa; máy chủ phải có endpoint tương ứng để đăng ký thật.

### Đáp án bài 2

Các vấn đề:

- `list="#goi-y"` sai cú pháp cho danh sách ID.
- `list` không khớp `id="goi-y-khac"`.
- Thiếu `<label>` rõ ràng.
- Input thiếu `name`, nên không gửi cặp tên–giá trị mong muốn.

Một cách sửa:

```html
<form action="/tim-kiem" method="get">
  <label for="chu-de">Chủ đề</label>
  <input id="chu-de" name="chuDe" list="goi-y">

  <datalist id="goi-y">
    <option value="HTML"></option>
    <option value="CSS"></option>
  </datalist>

  <button type="submit">Tìm</button>
</form>
```

### Đáp án bài 3

1. **Datalist**, vì cho phép gõ công cụ khác.
2. **Select**, vì chỉ có ba giá trị hợp lệ.
3. **Datalist** kết hợp input kiểu giờ nếu môi trường hỗ trợ phù hợp; nếu UI gợi ý giờ không nhất quán với yêu cầu sản phẩm, dùng cách nhập/chọn khác.
4. **Select**, vì chỉ có ba mã được phép.

### Đáp án bài 4

1. `input.value` là **`html`**.
2. Có thể nhập **`web-components`** nếu không bị ràng buộc khác từ input hoặc nghiệp vụ.
3. **Không**; cách hiển thị nhãn phụ thuộc trình duyệt.
4. Tên trường gửi là **`maCongNghe`**.

### Đáp án bài 5

- `5`: hợp lệ, dù không nằm trong gợi ý.
- `12`: hợp lệ, vì ở ngưỡng `max`.
- `15`: không hợp lệ theo ràng buộc `max="12"`.

`<datalist>` không tạo thêm giới hạn lựa chọn; `min`, `max` và `step` của input mới quyết định những ràng buộc số này.

### Đáp án bài 6

```html
<label for="muc-do">Mức độ (0–100)</label>
<input
  id="muc-do"
  name="mucDo"
  type="range"
  min="0"
  max="100"
  step="10"
  list="moc-muc-do"
>

<datalist id="moc-muc-do">
  <option value="0" label="Thấp"></option>
  <option value="50" label="Vừa"></option>
  <option value="100" label="Cao"></option>
</datalist>
```

Không bảo đảm mọi trình duyệt đều vẽ các vạch giống nhau hoặc hiển thị nhãn `Thấp`, `Vừa`, `Cao`. Những nhãn quan trọng nên có văn bản giải thích phù hợp ngoài popup/vạch đánh dấu.

### Đáp án bài 7

```js
const input = document.querySelector("#ngon-ngu");

console.log(input.getAttribute("list"));
console.log(input.list);

const ds = document.querySelector("#ngon-ngu-goi-y");
console.log([...ds.options].map((opt) => opt.value));

console.log(input.value);
```

Các option là **nguồn gợi ý**, còn `input.value` là giá trị người dùng đang nhập. Nếu input có `name`, giá trị của input mới là dữ liệu gửi của trường tương ứng.

### Đáp án bài 8

Vì danh mục là **tập cố định**, dùng `<select>` là lựa chọn rõ ràng hơn:

```html
<label for="danh-muc">Danh mục</label>
<select id="danh-muc" name="danhMuc" required>
  <option value="">-- Chọn danh mục --</option>
  <option value="moi">Mới</option>
  <option value="xu-ly">Đang xử lý</option>
  <option value="hoan-tat">Hoàn tất</option>
</select>
```

Máy chủ kiểm tra giá trị chỉ nằm trong tập `moi`, `xu-ly`, `hoan-tat` ngay cả khi form đã dùng select. Kiểm thử bằng Tab, các phím điều hướng của select, trình đọc màn hình và các thiết bị mục tiêu. Không coi một ảnh chụp popup ở duy nhất một trình duyệt là bằng chứng đủ về khả năng tiếp cận.

## 17. Checklist áp dụng trong dự án

Trước khi thêm `<datalist>`, hãy kiểm tra:

1. **Có thật sự cần nhập tự do không?** Nếu chỉ chấp nhận lựa chọn cố định, ưu tiên `<select>`.
2. **Input có nhãn rõ không?** Dùng `<label for>` với `id`; đừng chỉ dựa vào placeholder.
3. **`list` có khớp `id` của datalist không?** Không thêm `#`, không trùng ID, chú ý phạm vi cây DOM.
4. **Mỗi option có `value` rõ không?** Phân biệt giá trị thật với nhãn phụ.
5. **Input có `name` nếu cần gửi dữ liệu không?** Datalist không tự gửi danh sách option.
6. **Ràng buộc nào thực sự áp dụng?** `required`, `type`, `min`/`max`/`step` hoặc `pattern` nằm ở input; gợi ý không giới hạn giá trị.
7. **Có giải thích người dùng được nhập khác không?** Nếu đây là chủ đích nghiệp vụ, nói rõ bằng văn bản.
8. **Đã thử trên các trình duyệt/thiết bị mục tiêu chưa?** Đừng giả định popup, nhãn, thao tác phím hoặc hỗ trợ mobile giống nhau.
9. **Đã kiểm thử zoom, tương phản và trình đọc màn hình chưa?** Nếu không đạt, chọn điều khiển khác phù hợp.
10. **Dữ liệu có được máy chủ kiểm tra không?** Không tin rằng giá trị được chọn từ option là hợp lệ.
11. **Khi JS hoặc CSS lỗi thì sao?** Input HTML gốc vẫn phải nhận giá trị và form còn đường gửi phù hợp.
12. **Có quá nhiều hoặc gợi ý động không?** Đánh giá hiệu năng, độ trễ, trạng thái tải và nhu cầu dùng một widget khác.

## 18. Tài liệu đọc thêm

- [MDN – `<datalist>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/datalist): cú pháp, `option`, những ví dụ theo kiểu input và hạn chế về khả năng tiếp cận.
- [MDN – `<input>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input): các loại input và thuộc tính `list`, ràng buộc nhập liệu.
- [WHATWG HTML Living Standard – The `datalist` element](https://html.spec.whatwg.org/multipage/form-elements.html#the-datalist-element): mô hình nội dung và ngữ nghĩa chuẩn.
- [WHATWG HTML Living Standard – The `list` attribute](https://html.spec.whatwg.org/multipage/input.html#the-list-attribute): cách input tham chiếu nguồn gợi ý.

Các nguồn tham khảo mô tả tiêu chuẩn và hành vi được ghi nhận; sự khác biệt UI vẫn cần được kiểm thử trên môi trường triển khai cụ thể.

**Ghi nhớ cốt lõi:** `<datalist>` **gợi ý**, còn `<input>` **nhận và gửi giá trị**. `<datalist>` không thay `<label>`, không thay `<select>` khi cần danh mục bắt buộc, không tự xác thực dữ liệu và không bảo đảm popup giống nhau trên mọi trình duyệt. Chọn đúng điều khiển, giữ HTML gốc dễ dùng và kiểm tra khả năng tiếp cận thực tế giúp biểu mẫu vẫn hoạt động khi giao diện gợi ý hoặc tài nguyên bổ sung không sẵn sàng.
