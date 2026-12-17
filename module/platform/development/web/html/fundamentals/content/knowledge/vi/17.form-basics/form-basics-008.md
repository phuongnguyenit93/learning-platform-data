# `enctype` và các định dạng gửi dữ liệu

**Chương:** Nền tảng biểu mẫu  
**Học phần:** WEB_HTML

Một biểu mẫu có thể gửi tên người học, lựa chọn khóa học, lời nhắn hoặc một tệp ảnh. Nhưng dữ liệu không tự “đi nguyên xi” từ các ô nhập đến máy chủ. Trình duyệt phải thu thập các trường cần gửi, chọn phương thức gửi và **mã hóa dữ liệu theo một định dạng** mà máy chủ có thể đọc. Thuộc tính HTML **`enctype`** giúp chọn cách mã hóa phần dữ liệu của biểu mẫu khi gửi bằng phương thức `POST`.

Ví dụ:

```html
<form
  action="/ho-so/tai-len"
  method="post"
  enctype="multipart/form-data"
>
  <label for="ten">Họ tên</label>
  <input id="ten" name="ten" required>

  <label for="anh">Ảnh hồ sơ</label>
  <input id="anh" name="anh" type="file" accept="image/*">

  <button type="submit">Gửi hồ sơ</button>
</form>
```

Trong trường hợp này, `multipart/form-data` là lựa chọn thích hợp vì biểu mẫu có **tệp tải lên**. Một biểu mẫu chỉ gửi văn bản thông thường có thể sử dụng định dạng mặc định `application/x-www-form-urlencoded`.

Bài học thuộc WEB_HTML: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích biểu mẫu thành DOM và tải/gửi tài nguyên; đồng thời thiết kế chức năng cốt lõi vẫn sử dụng được khi JavaScript hoặc tài nguyên giao diện tải chậm hay gặp lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa `action`, `method`, `enctype` và các điều khiển có `name` trong một `<form>`.
2. Phân biệt ba giá trị chuẩn của `enctype`: `application/x-www-form-urlencoded`, `multipart/form-data` và `text/plain`.
3. Chọn đúng định dạng cho biểu mẫu văn bản, tìm kiếm và tải tệp.
4. Hiểu cách mã hóa ký tự đặc biệt, cách biểu diễn các trường cùng tên và vai trò của **boundary** trong multipart.
5. Sử dụng `formenctype` để ghi đè định dạng cho một nút gửi cụ thể.
6. Phân biệt định dạng biểu mẫu HTML gốc với JSON gửi bằng JavaScript.
7. Kiểm tra yêu cầu biểu mẫu trong DevTools, bảo đảm ngữ nghĩa, khả năng tiếp cận và phương án dự phòng khi JavaScript không chạy.

## 1. Trước tiên: một lần gửi biểu mẫu gồm những quyết định gì?

Xét biểu mẫu:

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="hoTen" value="An Bình">

  <label for="khoa-hoc">Khóa học</label>
  <select id="khoa-hoc" name="khoaHoc">
    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
  </select>

  <button type="submit">Đăng ký</button>
</form>
```

Các phần tử đảm nhiệm những vai trò khác nhau:

| Thành phần | Trả lời câu hỏi |
| --- | --- |
| `<form>` | Điều khiển nào thuộc một lượt gửi dữ liệu? |
| `action="/dang-ky"` | Gửi tới **địa chỉ nào**? |
| `method="post"` | Sử dụng **phương thức gửi** nào? |
| `enctype="..."` | Khi gửi bằng `POST`, **biểu diễn phần dữ liệu gửi đi** bằng định dạng nào? |
| `name="hoTen"` | Trường này mang **tên dữ liệu** gì trong yêu cầu? |
| `value="An Bình"` | Giá trị được gửi của trường là gì? |
| `<button type="submit">` | Hành động nào yêu cầu trình duyệt bắt đầu gửi biểu mẫu? |

Nếu không khai báo `enctype`, trình duyệt mặc định dùng **`application/x-www-form-urlencoded`** khi gửi phần dữ liệu biểu mẫu bằng `POST`.

### 1.1. Mô hình từ giao diện đến yêu cầu HTTP

```text
Người dùng nhập dữ liệu vào form
                  |
                  v
       Kích hoạt nút type=submit
                  |
                  v
 Trình duyệt kiểm tra ràng buộc HTML phù hợp
                  |
                  v
     Thu thập các mục dữ liệu cần gửi
                  |
                  v
       Xác định action và method
                  |
                  v
       Với POST: chọn enctype
                  |
                  v
       Mã hóa thành request body
                  |
                  v
      Gửi yêu cầu tới máy chủ
                  |
                  v
     Máy chủ phân tích, xác minh
                  |
                  v
      Trả về phản hồi cho người dùng
```

Đây là sơ đồ khái quát cho luồng gửi biểu mẫu thông thường. Một sự kiện JavaScript như `submit` có thể can thiệp hoặc hủy gửi; các trường hợp `method="dialog"` có hành vi khác và không gửi một yêu cầu HTTP thông thường.

### 1.2. `id` khác `name`

Hai thuộc tính thường bị nhầm:

```html
<label for="email">Email</label>
<input
  id="email"
  name="diaChiEmail"
  type="email"
>
```

- `id="email"` xác định phần tử trong DOM và liên kết nhãn `<label for="email">` với điều khiển.
- `name="diaChiEmail"` là tên trường được đưa vào tập dữ liệu biểu mẫu khi gửi.

Nếu thiếu `name`, một ô nhập có thể vẫn hiển thị và nhận dữ liệu, nhưng **không trở thành trường có tên thông thường trong yêu cầu gửi**. `id` không tự thay thế `name`.

### 1.3. Những điều khiển nào được đưa vào dữ liệu gửi?

Không phải mọi phần tử trong `<form>` đều được gửi nguyên trạng. Trình duyệt xây dựng **tập các cặp tên–giá trị** từ những điều khiển hợp lệ để gửi.

Một số quy tắc thường gặp:

- Một `<input name="ten">` đang hoạt động thường đóng góp giá trị theo tên `ten`.
- Checkbox **không được chọn** thường không đóng góp cặp tên–giá trị.
- Radio được chọn đóng góp giá trị của chính radio đó, nếu có `name`.
- Điều khiển `disabled` không được đưa vào dữ liệu gửi theo cách thông thường.
- Điều khiển `readonly` có hỗ trợ trạng thái này **vẫn có thể được gửi**; `readonly` không giống `disabled`.
- Một `<select multiple>` có thể đóng góp **nhiều giá trị cùng `name`**.
- Nút submit được kích hoạt có thể đóng góp cặp `name`/`value` của chính nó.
- Với `<input type="file">`, dữ liệu tệp cần định dạng gửi phù hợp để giữ được nội dung tệp.

Các quy tắc này độc lập với việc bạn có viết CSS hay không. Trình duyệt dựa vào HTML và trạng thái điều khiển trong DOM để quyết định dữ liệu.

## 2. Ba giá trị của `enctype`

Thuộc tính `enctype` trên `<form>` chấp nhận ba kiểu mã hóa chính:

| Giá trị | Đặc điểm dữ liệu gửi | Trường hợp dùng |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Chuỗi cặp `name=value`, ký tự được mã hóa để biểu diễn trong định dạng form URL-encoded | **Mặc định** cho biểu mẫu văn bản thông thường |
| `multipart/form-data` | Nhiều phần dữ liệu, mỗi phần có metadata và nội dung riêng; phù hợp cả tệp nhị phân | **Tải tệp lên**, hoặc form cần multipart |
| `text/plain` | Nội dung dạng văn bản đơn giản, thường theo các dòng `name=value` | Chủ yếu để thử nghiệm hoặc chẩn đoán; **không nên dùng cho form sản phẩm thông thường** |

Cú pháp:

```html
<form
  action="/nhan-du-lieu"
  method="post"
  enctype="application/x-www-form-urlencoded"
>
  ...
</form>
```

hoặc:

```html
<form
  action="/nhan-du-lieu"
  method="post"
  enctype="multipart/form-data"
>
  ...
</form>
```

### 2.1. `enctype` là lựa chọn định dạng, không phải mã hóa bảo mật

Chữ “encoding” trong `enctype` nói về **cách tuần tự hóa dữ liệu biểu mẫu**, không phải mã hóa bí mật (*encryption*).

- `application/x-www-form-urlencoded` không giúp che giấu mật khẩu.
- `multipart/form-data` không tự bảo vệ nội dung tệp.
- `text/plain` không an toàn hơn chỉ vì dễ đọc.
- Khi thông tin nhạy cảm truyền qua mạng, cần **HTTPS** và bảo vệ thích hợp phía máy chủ.

Cần phân biệt `Content-Type` của yêu cầu với mức bảo vệ của kết nối. Dù dữ liệu được gửi dưới định dạng nào, máy chủ vẫn phải xác minh đầu vào và quyền của người gửi.

### 2.2. `enctype` có tác dụng chính với `POST`

Trong cơ chế gửi biểu mẫu HTML thông thường, khi dùng `method="get"`, các giá trị được biểu diễn trên **chuỗi truy vấn URL**; giá trị `enctype` không biến một biểu mẫu GET thành yêu cầu có multipart body.

Vì vậy:

```html
<form
  action="/tim-kiem"
  method="get"
  enctype="multipart/form-data"
>
  ...
</form>
```

không phải cách gửi tệp bằng multipart. Đừng coi `enctype="multipart/form-data"` là thay thế được `method="post"` khi cần tải tệp.

Khi cần truyền tệp bằng cơ chế biểu mẫu HTML thông thường, hãy dùng:

```html
<form
  action="/tai-len"
  method="post"
  enctype="multipart/form-data"
>
  ...
</form>
```

## 3. `application/x-www-form-urlencoded`: định dạng mặc định

Một form đăng ký chỉ có dữ liệu văn bản:

```html
<form action="/dang-ky" method="post">
  <label for="ten">Họ tên</label>
  <input id="ten" name="ten" value="An Bình">

  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghiChu" value="A&B">

  <button type="submit">Gửi</button>
</form>
```

Không có `enctype` nên trình duyệt dùng định dạng mặc định.

Một thân yêu cầu HTTP được mã hóa minh họa:

```text
ten=An+B%C3%ACnh&ghiChu=A%26B
```

Đây là phần **request body** của một yêu cầu `POST`, không phải văn bản mà người dùng nhìn thấy trong form.

### 3.1. Cặp `name=value` và dấu `&`

Định dạng URL-encoded thường nối các cặp dữ liệu bằng `&`:

```text
ten=An+B%C3%ACnh&ghiChu=A%26B
```

Tách theo **dấu phân cách thực sự** giữa các cặp:

```text
ten     → An Bình
ghiChu  → A&B
```

Dấu `&` bên trong nội dung người dùng nhập được mã hóa thành `%26`, tránh bị hiểu nhầm là dấu phân cách.

### 3.2. Mã hóa khoảng trắng và ký tự đặc biệt

Một số quy tắc thường gặp của thuật toán form URL-encoding:

| Dữ liệu ban đầu | Dạng biểu diễn minh họa |
| --- | --- |
| `An Bình` | `An+B%C3%ACnh` |
| `A&B` | `A%26B` |
| `a+b` | `a%2Bb` |
| `x=y` | `x%3Dy` |
| `một hai` | `m%E1%BB%99t+hai` |

Trong định dạng này, khoảng trắng thường biểu diễn bằng dấu `+`; ký tự cộng **thật** cần được mã hóa thành `%2B` để không bị nhầm với khoảng trắng. Các byte UTF-8 của ký tự tiếng Việt được biểu diễn qua phần trăm, chẳng hạn `ì` trở thành `%C3%AC`.

Không tự ghép chuỗi bằng cách lấy văn bản người dùng rồi nối `&`, `=` và `+` một cách thủ công. Khi tự xây dựng yêu cầu qua JavaScript, hãy dùng API mã hóa phù hợp.

### 3.3. Các trường có cùng tên

Một biểu mẫu có thể gửi nhiều giá trị của cùng một trường:

```html
<form action="/bo-loc" method="post">
  <fieldset>
    <legend>Chủ đề quan tâm</legend>

    <label>
      <input type="checkbox" name="chuDe" value="html" checked>
      HTML
    </label>

    <label>
      <input type="checkbox" name="chuDe" value="css" checked>
      CSS
    </label>
  </fieldset>

  <button type="submit">Lọc</button>
</form>
```

Dữ liệu có thể có dạng:

```text
chuDe=html&chuDe=css
```

Đây là **hai cặp có cùng tên**, không phải một lỗi trùng key của HTML. Máy chủ phải có cách phân tích nhiều giá trị nếu trường được thiết kế để chọn nhiều mục. Đừng giả định mọi hệ thống backend đều tự động chuyển chúng thành một mảng theo cùng quy ước.

### 3.4. Ưu điểm và giới hạn

Ưu điểm:

- Là định dạng **mặc định** của biểu mẫu HTML.
- Phù hợp cho trường văn bản, chọn một giá trị, các checkbox/radio và nhiều trường đơn giản.
- Máy chủ và framework web thường có bộ phân tích sẵn.

Giới hạn:

- Không phải định dạng thích hợp để gửi **nội dung nhị phân của tệp** từ `<input type="file">`.
- Không có cách biểu diễn cấu trúc đối tượng lồng nhau theo chuẩn JSON chỉ nhờ tên trường. Những tên như `user[name]` là **quy ước riêng** mà backend có thể hoặc không thể hiểu.
- Cần tuân thủ quy tắc mã hóa ký tự; nối chuỗi bằng tay dễ sai với dữ liệu có dấu `&`, `=`, `+`, ký tự Unicode hoặc xuống dòng.

## 4. `multipart/form-data`: định dạng cho tệp và dữ liệu hỗn hợp

Khi người dùng chọn một tệp, form thường dùng `multipart/form-data`:

```html
<form
  action="/ho-so/gui"
  method="post"
  enctype="multipart/form-data"
>
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="hoTen" required>

  <label for="anh-ho-so">Ảnh hồ sơ</label>
  <input
    id="anh-ho-so"
    name="anh"
    type="file"
    accept="image/png,image/jpeg"
  >

  <button type="submit">Gửi hồ sơ</button>
</form>
```

Định dạng multipart chia request body thành **các phần riêng biệt**. Mỗi phần có thể mang thông tin như tên trường, tên tệp và kiểu nội dung, rồi tiếp theo là dữ liệu của phần đó.

### 4.1. Một thân multipart minh họa

Giả sử người dùng nhập `An Bình` và chọn tệp `chan-dung.png`. Một yêu cầu có thể được biểu diễn đại ý:

```http
POST /ho-so/gui HTTP/1.1
Content-Type: multipart/form-data; boundary=----ViDuRanhGioi

------ViDuRanhGioi
Content-Disposition: form-data; name="hoTen"

An Bình
------ViDuRanhGioi
Content-Disposition: form-data; name="anh"; filename="chan-dung.png"
Content-Type: image/png

[dữ liệu nhị phân của tệp PNG]
------ViDuRanhGioi--
```

**Đây là sơ đồ minh họa**, không phải bản sao byte-for-byte một yêu cầu thực. Trình duyệt tự tạo chuỗi boundary, cách xuống dòng theo định dạng và các header thích hợp cho từng phần. Đoạn `[dữ liệu nhị phân của tệp PNG]` là chú giải, không phải nội dung file PNG thật.

### 4.2. `boundary` là gì?

Trong `multipart/form-data`, **boundary** là chuỗi phân cách giúp bên nhận biết đâu là điểm bắt đầu và kết thúc của từng phần.

- Header `Content-Type` có thể chứa `boundary=...`.
- Request body sử dụng các đường phân cách tương ứng.
- Mỗi phần có thể chứa metadata và nội dung khác nhau.
- Boundary kết thúc có dạng đặc biệt để đánh dấu hết các phần.

Máy chủ dựa vào thông tin này để tách các trường dữ liệu và tệp. Bạn **không cần và không nên tự đặt boundary** khi dùng form HTML thông thường.

### 4.3. Tại sao chọn multipart cho upload?

Khác với URL-encoded, multipart có thể giữ nội dung tệp thành phần riêng trong request body, đồng thời gửi các trường văn bản bình thường.

Nếu không khai báo `multipart/form-data` cho form upload, dữ liệu tệp sẽ không được gửi dưới dạng nội dung file như endpoint upload thường mong đợi. Hãy nhớ bộ ba:

```html
<form
  action="/tai-len"
  method="post"
  enctype="multipart/form-data"
>
  <input type="file" name="taiLieu">
  <button type="submit">Tải lên</button>
</form>
```

**`method="post"` + `enctype="multipart/form-data"` + `<input type="file" name="...">`** là cấu hình HTML cơ bản cho tải tệp lên.

### 4.4. `accept` chỉ là gợi ý cho giao diện chọn tệp

```html
<input
  id="tai-lieu"
  name="taiLieu"
  type="file"
  accept=".pdf,application/pdf"
>
```

`accept` giúp trình duyệt gợi ý các loại tệp mà người dùng nên chọn. Nó **không phải cơ chế bảo mật** và không bảo đảm dữ liệu đến máy chủ thực sự là PDF. Máy chủ phải xác thực:

- Người gửi có quyền tải tệp không?
- Kích thước tệp có trong giới hạn không?
- Nội dung thực của file có phù hợp loại tệp được phép không?
- Tên tệp và đường dẫn lưu có an toàn không?
- Có cần kiểm tra nội dung nguy hiểm trước khi lưu/phục vụ lại không?

Không tin hoàn toàn vào `filename`, phần mở rộng hoặc `Content-Type` do phía người gửi cung cấp.

### 4.5. Khi chọn nhiều tệp

```html
<label for="tai-lieu">Chọn tài liệu</label>
<input
  id="tai-lieu"
  name="taiLieu"
  type="file"
  multiple
  accept=".pdf"
>
```

`multiple` cho phép chọn nhiều tệp nếu giao diện trình duyệt hỗ trợ. Dữ liệu multipart có thể chứa **nhiều phần mang cùng tên trường**. Cách backend lưu hoặc đặt tên mảng phụ thuộc framework và hợp đồng API; HTML không bắt buộc thêm `[]` vào tên trường.

## 5. `text/plain`: biết để tránh dùng sai

Giá trị thứ ba là:

```html
<form action="/nhan-du-lieu" method="post" enctype="text/plain">
  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghiChu" value="A&B">

  <button type="submit">Gửi</button>
</form>
```

Dữ liệu dạng text/plain có thể nhìn giống:

```text
ghiChu=A&B
```

Trong một số biểu mẫu, từng cặp được đặt trên dòng riêng. Nhưng định dạng này **không có quy tắc phân tách và escape đáng tin cậy như URL-encoded hoặc multipart** để mọi backend có thể phân tích dữ liệu tùy ý một cách chắc chắn.

Nếu giá trị chứa dấu `=`, xuống dòng hoặc những chuỗi trông giống `name=value`, việc tự viết parser dễ trở nên mơ hồ.

**Khuyến nghị:** Hiểu `text/plain` vì nó tồn tại trong HTML, nhưng **không chọn làm định dạng mặc định cho tính năng sản phẩm**, nhất là khi cần dữ liệu nhiều trường, tệp hoặc xử lý nhất quán. Dùng URL-encoded cho form thường và multipart cho upload.

`text/plain` không đồng nghĩa với JSON, và không tự gửi tệp nhị phân theo cấu trúc upload chuẩn.

## 6. `GET` so với `POST`: định dạng nằm ở đâu?

`method` và `enctype` giải quyết hai câu hỏi khác nhau.

### 6.1. Tìm kiếm bằng GET

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" value="HTML form">

  <button type="submit">Tìm kiếm</button>
</form>
```

Trình duyệt có thể điều hướng tới URL:

```text
/tim-kiem?q=HTML+form
```

Điểm cần nhớ:

- Các cặp tên–giá trị được mã hóa vào **chuỗi truy vấn** của URL.
- Người dùng có thể đánh dấu trang hoặc chia sẻ URL tìm kiếm nếu nội dung không nhạy cảm.
- URL thường xuất hiện trong lịch sử, log máy chủ và các vị trí liên quan.
- GET phù hợp cho truy vấn/đọc thông tin, **không nên dùng để thực hiện hành động làm thay đổi dữ liệu**.

Một form GET có khai báo `enctype="multipart/form-data"` **không biến query URL thành một multipart request body**.

### 6.2. Gửi dữ liệu bằng POST

```html
<form
  action="/dang-ky"
  method="post"
  enctype="application/x-www-form-urlencoded"
>
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Các giá trị thường được gửi trong **request body** dưới định dạng URL-encoded.

POST phù hợp cho những thao tác gửi dữ liệu làm thay đổi trạng thái, nhưng **POST không tự bảo mật dữ liệu**; cần HTTPS, xác thực, kiểm tra quyền, chống yêu cầu giả mạo và xác minh dữ liệu phía máy chủ.

### 6.3. Bảng quyết định theo ý định

| Tình huống | `method` | `enctype` |
| --- | --- | --- |
| Tìm kiếm bài học với từ khóa không nhạy cảm | `get` | Không cần khai báo; query được mã hóa vào URL |
| Đăng ký nhận bản tin bằng email | `post` | Mặc định `application/x-www-form-urlencoded` |
| Gửi phản hồi gồm tên và lời nhắn | `post` | Mặc định URL-encoded |
| Cập nhật hồ sơ và tải ảnh lên | `post` | `multipart/form-data` |
| Tải nhiều tài liệu PDF lên | `post` | `multipart/form-data` |
| Gửi một đối tượng JSON tới API | Thường POST qua JavaScript | **Không có `enctype="application/json"` gốc** trong HTML form |

Đừng chọn GET chỉ vì “dữ liệu nhỏ” hoặc POST chỉ vì “dữ liệu lớn”. Phương thức thể hiện **ý định HTTP của hành động**; enctype thể hiện **cách đóng gói dữ liệu biểu mẫu**.

## 7. `formenctype`: ghi đè định dạng theo nút gửi

Một `<form>` có thể có nhiều nút submit. Một nút có thể dùng thuộc tính **`formenctype`** để ghi đè `enctype` của form cho **lượt gửi do nút đó kích hoạt**.

```html
<form
  action="/tai-lieu/gui"
  method="post"
  enctype="application/x-www-form-urlencoded"
>
  <label for="ten-tai-lieu">Tên tài liệu</label>
  <input id="ten-tai-lieu" name="tenTaiLieu" required>

  <label for="tep">Tệp đính kèm</label>
  <input id="tep" name="tep" type="file">

  <button
    type="submit"
    name="thaoTac"
    value="luu-thong-tin"
  >
    Lưu thông tin
  </button>

  <button
    type="submit"
    name="thaoTac"
    value="tai-len"
    formenctype="multipart/form-data"
  >
    Gửi kèm tệp
  </button>
</form>
```

Khi dùng hai nút:

- **Lưu thông tin:** sử dụng enctype mặc định của form, ở đây là URL-encoded. Endpoint cần hiểu hành động và không mong nhận nội dung tệp nhị phân.
- **Gửi kèm tệp:** sử dụng multipart do `formenctype` ghi đè.
- Trường `thaoTac` của **nút được kích hoạt** có thể cho máy chủ biết hành động mà người dùng chọn.

Đây là ví dụ về khả năng ghi đè theo submitter; để hoạt động thực sự, backend phải được thiết kế để xử lý **cả hai định dạng** và hai hành động một cách chính xác.

### 7.1. Các điều kiện cần nhớ

- `formenctype` dùng trên điều khiển submit thích hợp như `<button type="submit">` hoặc `<input type="submit">`.
- Nó có ý nghĩa thực tế với biểu mẫu được gửi bằng POST; không làm GET có multipart body.
- `formenctype` **không thay đổi lâu dài** thuộc tính `enctype` khai báo trên `<form>`; nó ảnh hưởng lượt gửi tương ứng.
- Các thuộc tính như `formaction` và `formmethod` cũng có thể ghi đè URL hoặc phương thức cho nút submit, nhưng không nên thêm khi không có lý do.

### 7.2. Khi nào không nên dùng?

Nếu hai nút cần xử lý phức tạp khác nhau, việc trộn nhiều định dạng vào một endpoint có thể khó duy trì. Đôi khi tách thành **hai biểu mẫu có mục đích riêng** dễ đọc và dễ kiểm thử hơn.

Hãy chọn cấu trúc giúp người dùng hiểu được mình đang thực hiện thao tác gì; không nên dùng `formenctype` như mẹo để che giấu sự khác biệt nghiệp vụ.

## 8. JSON không phải giá trị `enctype` gốc của HTML form

Một API có thể nhận JSON:

```http
POST /api/dang-ky HTTP/1.1
Content-Type: application/json

{"hoTen":"An Bình","khoaHoc":"html"}
```

Nhưng không thể đơn giản viết:

```html
<!-- Sai kỳ vọng: HTML form gốc không có enctype application/json -->
<form method="post" enctype="application/json">
  ...
</form>
```

rồi mong trình duyệt tạo một JSON body đúng. Các giá trị enctype chuẩn cho form HTML **không bao gồm `application/json`**.

### 8.1. Gửi JSON cần một lớp JavaScript

Ví dụ khi API **chỉ nhận JSON**:

```html
<form id="dang-ky-json">
  <label for="ten-json">Họ tên</label>
  <input id="ten-json" name="hoTen" required>

  <label for="khoa-json">Khóa học</label>
  <select id="khoa-json" name="khoaHoc">
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </select>

  <button type="submit">Đăng ký</button>
</form>

<p id="ket-qua" role="status"></p>

<script>
  const form = document.querySelector("#dang-ky-json");
  const ketQua = document.querySelector("#ket-qua");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const duLieu = new FormData(form);
    const payload = {
      hoTen: String(duLieu.get("hoTen") ?? ""),
      khoaHoc: String(duLieu.get("khoaHoc") ?? "")
    };

    try {
      const phanHoi = await fetch("/api/dang-ky", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
      });

      ketQua.textContent = phanHoi.ok
        ? "Đã gửi thông tin."
        : "Máy chủ không chấp nhận yêu cầu.";
    } catch {
      ketQua.textContent =
        "Không thể kết nối. Hãy kiểm tra mạng và thử lại.";
    }
  });
</script>
```

Cần phân biệt hai ý:

1. **`new FormData(form)`** giúp thu thập dữ liệu theo các trường được đặt tên.
2. **`JSON.stringify(payload)`** mới tạo JSON body để gửi bằng `fetch()`.

Đây chỉ là ví dụ về cơ chế gửi JSON, không phải một chức năng đã có backend. Đường dẫn `/api/dang-ky` cần được triển khai, kiểm tra đầu vào và trả về trạng thái phù hợp.

**Giới hạn progressive enhancement:** Vì ví dụ trên dùng `preventDefault()` và không có `action`/`method` dùng được làm phương án dự phòng, nó **phụ thuộc JavaScript**. Nếu sản phẩm cần tiếp tục gửi khi JS lỗi, hãy cung cấp endpoint biểu mẫu HTML gốc hoặc thiết kế máy chủ hỗ trợ cả kiểu form và kiểu JSON. Đừng tuyên bố một form JSON dùng script là “tự hoạt động khi JavaScript bị tắt”.

### 8.2. `fetch()` với `FormData` không giống JSON

Khi có tệp và muốn gửi từ JavaScript, có thể dùng:

```js
const form = document.querySelector("#form-tai-len");
const duLieu = new FormData(form);

await fetch("/tai-len", {
  method: "POST",
  body: duLieu
});
```

Với `FormData` làm body, trình duyệt tự thiết lập encoding multipart và boundary phù hợp. **Không tự ghi header `Content-Type: multipart/form-data`** trong yêu cầu này, vì nếu thiếu boundary thì máy chủ có thể không phân tích được body.

Một cách viết dễ gây lỗi:

```js
await fetch("/tai-len", {
  method: "POST",
  headers: {
    "Content-Type": "multipart/form-data"
  },
  body: new FormData(form)
});
```

Header do người viết tự đặt ở đây không chứa boundary do browser tạo cho body. Hãy bỏ header đó khi dùng `FormData` trực tiếp.

### 8.3. Chuyển `FormData` thành URLSearchParams khi chỉ có văn bản

Nếu biểu mẫu **không có tệp**, có thể viết:

```js
const form = document.querySelector("#form-van-ban");
const params = new URLSearchParams(new FormData(form));

await fetch("/luu", {
  method: "POST",
  body: params
});
```

Đây là cách dùng API giúp mã hóa dữ liệu theo dạng URL-encoded. Không áp dụng mù quáng cho form có `File`: chuyển `File` thành chuỗi sẽ **không gửi nội dung tệp đúng cách**. Nếu cần JSON, phải tự xác định cấu trúc đối tượng/array và kiểu dữ liệu mong muốn; `FormData` không tự tạo JSON lồng nhau.

### 8.4. So sánh các body thường gặp trong JavaScript

| Body trong `fetch()` | Dạng dữ liệu | Lưu ý |
| --- | --- | --- |
| `new FormData(form)` | Multipart phù hợp cho trường và file | Trình duyệt đặt boundary; đừng ghi Content-Type multipart thủ công |
| `new URLSearchParams(...)` | URL-encoded | Thích hợp cho cặp tên–giá trị văn bản, không gửi file bytes |
| `JSON.stringify(object)` | JSON string | Cần đặt `Content-Type: application/json`, API phải hỗ trợ JSON |
| Gửi biểu mẫu HTML nguyên bản | Theo `method` và `enctype` | Không cần JavaScript; backend phải hỗ trợ |

## 9. Ví dụ hoàn chỉnh: form gửi phản hồi có tệp

Đoạn sau là một **tài liệu HTML độc lập**. Nó có cấu trúc ngữ nghĩa, nhãn cho các điều khiển, nhóm trường, và hoạt động theo cơ chế gửi form gốc khi JavaScript không chạy. Để thật sự nhận dữ liệu, máy chủ phải triển khai endpoint `/phan-hoi/gui`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi phản hồi học HTML</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 44rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    label {
      display: block;
      margin-top: 1rem;
    }

    input, select, textarea, button {
      font: inherit;
      max-width: 100%;
    }

    textarea {
      width: 100%;
      min-height: 8rem;
    }

    fieldset {
      margin: 1rem 0;
    }

    fieldset label {
      display: inline-block;
      margin: 0.5rem 1rem 0.5rem 0;
    }

    button {
      padding: 0.6rem 1rem;
    }
  </style>
</head>
<body>
  <header>
    <h1>Gửi phản hồi về bài học</h1>
    <p>
      Bạn có thể ghi phản hồi và đính kèm ảnh minh họa.
      Những trường có dấu * là bắt buộc.
    </p>
  </header>

  <main>
    <form
      action="/phan-hoi/gui"
      method="post"
      enctype="multipart/form-data"
    >
      <label for="ho-ten">Họ tên *</label>
      <input
        id="ho-ten"
        name="hoTen"
        autocomplete="name"
        required
      >

      <label for="email">Email *</label>
      <input
        id="email"
        name="email"
        type="email"
        autocomplete="email"
        required
      >

      <label for="bai-hoc">Bài học</label>
      <select id="bai-hoc" name="baiHoc">
        <option value="form">Biểu mẫu HTML</option>
        <option value="table">Bảng dữ liệu</option>
        <option value="image">Ảnh thích ứng</option>
      </select>

      <fieldset>
        <legend>Loại phản hồi</legend>

        <label>
          <input
            type="radio"
            name="loaiPhanHoi"
            value="goi-y"
            checked
          >
          Góp ý
        </label>

        <label>
          <input
            type="radio"
            name="loaiPhanHoi"
            value="loi"
          >
          Báo lỗi
        </label>
      </fieldset>

      <label for="noi-dung">Nội dung phản hồi *</label>
      <textarea
        id="noi-dung"
        name="noiDung"
        required
      ></textarea>

      <label for="anh-dinh-kem">Ảnh đính kèm (nếu có)</label>
      <input
        id="anh-dinh-kem"
        name="anhDinhKem"
        type="file"
        accept="image/png,image/jpeg"
      >

      <p>
        Có thể gửi ảnh PNG hoặc JPEG. Máy chủ phải kiểm tra
        loại tệp và giới hạn kích thước trước khi lưu.
      </p>

      <button type="submit" name="thaoTac" value="gui">
        Gửi phản hồi
      </button>
    </form>
  </main>

  <footer>
    <p>Biểu mẫu minh họa cơ chế gửi dữ liệu HTML.</p>
  </footer>
</body>
</html>
```

### 9.1. Vì sao ví dụ dùng multipart?

Vì có `<input type="file">` nên `multipart/form-data` cho phép gửi **cả văn bản và nội dung tệp**. Nếu người dùng không chọn tệp, các trường văn bản vẫn có thể được gửi theo multipart; không cần chuyển `enctype` động cho riêng trường hợp không chọn tệp.

### 9.2. Những cặp dữ liệu dự kiến

Giả sử người dùng nhập:

- `hoTen`: `An Bình`
- `email`: `an@example.org`
- `baiHoc`: `form`
- `loaiPhanHoi`: `loi`
- `noiDung`: `Mục giải thích cần thêm ví dụ.`
- `anhDinhKem`: một tệp PNG đã chọn
- Nhấn nút có `thaoTac=gui`

Máy chủ sẽ nhận các trường theo những tên đã khai báo, cùng nội dung tệp trong một phần multipart. Chi tiết header của từng phần và boundary do trình duyệt sinh ra. Không nên giả định thứ tự các trường là hợp đồng nghiệp vụ duy nhất; backend nên truy xuất bằng tên trường và xử lý nhiều giá trị/tệp nếu có.

### 9.3. Khi JavaScript không chạy

Biểu mẫu trên **không cần JavaScript** để tạo yêu cầu POST. Trình duyệt có thể:

1. Hiển thị nhãn và điều khiển bằng HTML.
2. Cho người dùng nhập dữ liệu.
3. Kiểm tra các ràng buộc HTML cơ bản như `required` và `type="email"` trong điều kiện bình thường.
4. Mã hóa dữ liệu thành multipart khi người dùng nhấn nút submit.
5. Gửi đến endpoint `/phan-hoi/gui`.

**Điều kiện bắt buộc:** máy chủ phải có endpoint nhận POST multipart và trả về một trang kết quả có ý nghĩa. Nếu mở tệp HTML đơn lẻ nhưng không có máy chủ, hoặc endpoint không tồn tại, việc gửi sẽ thất bại; HTML không tự lưu dữ liệu.

### 9.4. Trang phản hồi cũng phải dễ hiểu

Sau khi xử lý, máy chủ nên trả trạng thái rõ ràng: thành công, dữ liệu không hợp lệ, tệp quá lớn hoặc không được phép. Nếu trả trang lỗi, trang đó nên có heading, mô tả dễ hiểu và liên kết quay lại thích hợp.

Không nên chỉ đổi màu ô hay trả về một chuỗi kỹ thuật khó hiểu. Những thông báo lỗi quan trọng cần được trình bày bằng văn bản và liên kết với trường tương ứng nếu có thể.

## 10. Kiểm tra dữ liệu gửi bằng DevTools

Để nhìn thấy `enctype` hoạt động, bạn có thể dùng DevTools của trình duyệt. Không cần đọc request body bằng cách suy đoán từ HTML nguồn.

### 10.1. Quy trình kiểm tra

1. Mở trang form trên một môi trường có máy chủ hoặc endpoint nhận thử nghiệm do bạn kiểm soát.
2. Mở DevTools → **Network**.
3. Nhập dữ liệu và gửi biểu mẫu.
4. Chọn yêu cầu gửi đến `action` của form.
5. Quan sát **Request Method**: GET hay POST?
6. Xem **Request Headers** và header `Content-Type`.
7. Xem phần **Payload / Form Data** (tên có thể khác tùy trình duyệt).
8. Nếu là multipart, kiểm tra phần dữ liệu tệp được gửi; không cần xuất bản hoặc chia sẻ nội dung nhạy cảm trong ảnh chụp màn hình.

### 10.2. Dự đoán `Content-Type`

| Cấu hình | Kiểu request thường thấy |
| --- | --- |
| `<form method="get">` | Query trong URL; không có multipart body |
| `<form method="post">` không `enctype` | `application/x-www-form-urlencoded` |
| `<form method="post" enctype="multipart/form-data">` | `multipart/form-data; boundary=...` |
| `<form method="post" enctype="text/plain">` | `text/plain` |

Một số chi tiết bổ sung của header, thông tin charset và cách DevTools trình bày có thể thay đổi theo trình duyệt. Hãy quan sát **phương thức, URL, Content-Type và các trường** trước khi kết luận gửi sai.

### 10.3. So sánh `FormData` trong Console

Với một form cụ thể:

```js
const form = document.querySelector("form");
const duLieu = new FormData(form);

for (const [ten, giaTri] of duLieu.entries()) {
  console.log(ten, giaTri);
}
```

Nếu `giaTri` là đối tượng `File`, Console có thể hiển thị thông tin tệp như tên và kích thước. Không in toàn bộ nội dung tệp hay dữ liệu cá nhân vào log chia sẻ công khai.

**Chú ý:** `new FormData(form)` tạo tập dữ liệu theo trạng thái form, nhưng không luôn bao gồm thông tin của một nút submit cụ thể nếu chưa chỉ định **submitter**. Trong các trình duyệt hỗ trợ tham số thứ hai, có thể dùng `new FormData(form, nutSubmit)` để bao gồm nút gửi được chọn. Đây là khác biệt cần nhớ khi so sánh dữ liệu Console với request từ một lần nhấn submit thật.

### 10.4. Đừng dùng `fetch` để “xem request” mà vô tình gửi thật

Để học cách trình duyệt đóng gói biểu mẫu, tab Network đã đủ. Không nên gửi thử tệp thật, dữ liệu cá nhân hoặc thông tin nhạy cảm đến endpoint ngoài chưa được phép. Có thể dùng endpoint kiểm thử nội bộ do dự án kiểm soát và dữ liệu giả.

## 11. Những lỗi dễ mắc

| Cách viết hoặc suy nghĩ | Vấn đề | Cách sửa |
| --- | --- | --- |
| Có `<input type="file">` nhưng bỏ `enctype` | Form mặc định URL-encoded, không gửi file bytes theo cách upload thường mong đợi | Dùng `method="post" enctype="multipart/form-data"` |
| Dùng `method="get" enctype="multipart/form-data"` để tải file | GET thông thường đặt dữ liệu trong query, không tạo multipart upload body | Dùng POST cho upload |
| Ghi `enctype="application/json"` | HTML form gốc không có định dạng mã hóa JSON chuẩn này | Dùng JS để tạo JSON hoặc thiết kế backend nhận form native |
| Nghĩ URL-encoded là “mã hóa bí mật” | Giá trị có thể giải mã dễ dàng; không bảo vệ thông tin | Dùng HTTPS và biện pháp bảo mật phía máy chủ |
| Tự nối `ten=A&B` mà không escape | Dấu `&` bị hiểu nhầm là phân cách trường | Để trình duyệt hoặc API chuẩn mã hóa |
| Quên `name` trên input | Trường không đóng góp dữ liệu có tên như mong đợi | Thêm `name`, giữ `id` để liên kết label |
| Coi `disabled` là vẫn gửi | Điều khiển disabled thường bị loại khỏi dữ liệu gửi | Thiết kế lại yêu cầu hoặc chọn trạng thái phù hợp |
| Checkbox bỏ chọn nhưng backend mặc định luôn nhận `false` | Trường thường **không xuất hiện** khi không chọn | Backend phải xử lý trường vắng mặt hoặc thiết kế hợp đồng rõ |
| Gắn `headers: {"Content-Type":"multipart/form-data"}` khi dùng `fetch` + `FormData` | Header thiếu boundary cần thiết | Để trình duyệt đặt Content-Type |
| Coi `accept=".pdf"` là xác thực file | Người gửi có thể cung cấp dữ liệu khác với gợi ý | Máy chủ kiểm tra loại thực, kích thước và quyền |
| Coi `text/plain` là cách gửi mọi loại dữ liệu dễ nhất | Parser mơ hồ, thiếu cơ chế tách/escape đáng tin cậy | Dùng URL-encoded hoặc multipart |
| Dùng `POST` nhưng không có HTTPS | Dữ liệu có thể không được bảo vệ khi truyền | Sử dụng HTTPS phù hợp với triển khai |
| Dùng `formenctype` rồi quên kiểm tra nút thực sự kích hoạt | Request có thể theo enctype khác mong đợi | Kiểm tra submitter và hành vi từng nút |
| Chỉ có nút JS `type="button"` mà không có đường gửi khác | Script lỗi thì không có cách gửi | Ưu tiên form native hoặc đường dự phòng rõ ràng |
| Tin kiểm tra `required` trên trình duyệt là đủ | Có thể gửi request trực tiếp, bỏ qua UI | Xác minh dữ liệu và quyền tại máy chủ |
| Gửi token/mật khẩu qua GET query | URL có thể xuất hiện trong lịch sử/log | Dùng POST qua HTTPS và xử lý bảo mật đúng |

## 12. Bảo mật và độ tin cậy khi nhận form

`enctype` là quyết định ở **phía gửi**. Phía nhận vẫn cần xử lý cẩn thận, đặc biệt với upload.

### 12.1. Máy chủ phải biết định dạng đang nhận

Một endpoint nhận `application/x-www-form-urlencoded` và một endpoint nhận `multipart/form-data` có thể sử dụng các bộ phân tích khác nhau. Nếu thay `enctype` nhưng backend không được cấu hình tương ứng, máy chủ có thể không tìm thấy trường hoặc tệp.

Không xem việc DevTools hiển thị `200 OK` là đủ: máy chủ có thể vẫn bỏ qua một phần dữ liệu hoặc không lưu đúng tệp. Cần kiểm tra dữ liệu đã được xử lý theo hợp đồng API.

### 12.2. Đầu vào nào cũng có thể bị thay đổi

Dù HTML dùng:

```html
<input type="number" name="soLuong" min="1" max="10">
```

hoặc:

```html
<input type="file" name="tep" accept=".pdf">
```

máy chủ vẫn phải kiểm tra số lượng, loại tệp, kích thước, định dạng dữ liệu và quyền truy cập. Người gửi có thể sử dụng công cụ HTTP để bỏ qua các ràng buộc ở giao diện.

### 12.3. Một số rủi ro thường gặp

- **CSRF:** yêu cầu thay đổi trạng thái cần được bảo vệ bằng cơ chế thích hợp cho hệ thống xác thực đang dùng.
- **Upload không an toàn:** kiểm tra kích thước, kiểu nội dung thực, tên tệp và vị trí lưu; không phục vụ tệp nguy hiểm như nội dung tin cậy.
- **Dữ liệu nhạy cảm:** chỉ thu thập thông tin cần thiết; bảo vệ khi truyền và khi lưu.
- **Giới hạn dung lượng:** cấu hình cả frontend lẫn backend để tránh gửi tệp quá lớn gây quá tải.
- **Thông báo lỗi:** không để lỗi phân tích multipart lộ thông tin nhạy cảm của hệ thống.
- **Kiểu dữ liệu trùng tên:** xác định backend cần một giá trị hay nhiều giá trị và xử lý rõ ràng.

Bảo mật không đến từ việc đổi `enctype` sang một chuỗi khác; nó cần chính sách và triển khai đúng ở toàn bộ luồng xử lý.

## 13. Progressive enhancement: giữ form dùng được khi JS lỗi

Form HTML gốc có lợi thế lớn: **trình duyệt biết cách gửi mà không cần JavaScript**.

Một form văn bản đơn giản:

```html
<form action="/lien-he" method="post">
  <label for="loi-nhan">Lời nhắn</label>
  <textarea id="loi-nhan" name="loiNhan" required></textarea>

  <button type="submit">Gửi lời nhắn</button>
</form>
```

Nếu endpoint `/lien-he` tồn tại, người dùng có thể nhập và gửi ngay cả khi:

- Tệp JavaScript của trang chưa tải.
- JavaScript bị vô hiệu hóa hoặc gặp lỗi.
- CSS chưa tải, miễn HTML vẫn được hiển thị.
- Một ảnh hoặc biểu tượng trang trí trên trang không tải được.

Khi muốn bổ sung thao tác hiện đại như gửi AJAX, thông báo trạng thái hoặc xem trước file, nên xây trên cơ chế này chứ không xóa đường gửi mặc định một cách tùy tiện.

### 13.1. Có thể nâng cấp mà không mất chức năng cốt lõi

Một ứng dụng có thể dùng JavaScript để chặn gửi form và xử lý bằng `fetch`, nhưng cần quyết định rõ **phương án dự phòng**.

Ví dụ chiến lược:

1. HTML chứa `action`, `method`, `enctype` và nút submit thật.
2. Máy chủ hỗ trợ nhận form native, trả về trang kết quả dễ đọc.
3. Khi JavaScript chạy, có thể bổ sung kiểm tra hoặc gửi không tải lại trang.
4. Nếu script lỗi **trước khi nâng cấp**, browser vẫn gửi theo form HTML gốc.
5. Nếu request mạng thất bại sau khi JS đã chặn mặc định, UI phải thông báo và cung cấp cách thử lại phù hợp.

**Không phải mọi form có `fetch` đều tự progressive-enhancement.** Việc chặn mặc định rồi không xử lý lỗi có thể làm chức năng tệ hơn form native.

### 13.2. `enctype` không làm thay công việc của máy chủ

Form HTML gốc đảm nhiệm **đóng gói và gửi dữ liệu**, không tự tạo cơ sở dữ liệu, không xác minh người dùng và không quyết định phản hồi đúng nghiệp vụ. Khi triển khai thật phải có route nhận dữ liệu, kiểm tra và trả kết quả.

Vì vậy, ví dụ dùng đường dẫn `/lien-he`, `/dang-ky` hoặc `/tai-len` chỉ là **hợp đồng minh họa**. Nếu không có backend, thử form có thể đưa tới trang lỗi; không nên nhầm đây là lỗi của `enctype`.

## 14. Bài thực hành

### Bài 1 — Chọn `enctype` phù hợp

Với từng trường hợp, chọn `method` và `enctype` (hoặc nêu rằng không cần khai báo `enctype`):

1. Tìm kiếm bài học theo từ khóa.
2. Đăng ký tài khoản bằng tên và email, không có file.
3. Nộp bài tập gồm phần mô tả và một file PDF.
4. Gửi hai ảnh PNG bằng `<input type="file" multiple>`.
5. Gửi đối tượng JSON tới API chỉ nhận `application/json`.
6. Gửi mẫu phản hồi nhiều dòng có dấu `&` và `=` nhưng không có file.

### Bài 2 — Đọc URL-encoded

Cho hai trường:

```text
name = "An Bình"
note = "A&B"
```

Biểu mẫu dùng tên trường `ten` và `ghiChu`, `method="post"`, mặc định URL-encoded. Hãy viết request body minh họa và giải thích vì sao cần mã hóa dấu `&`.

### Bài 3 — Sửa cấu hình upload

Đoạn sau chưa đáp ứng mục tiêu tải tệp PDF:

```html
<form action="/nop-bai" method="get">
  <label for="bai-nop">Tài liệu</label>
  <input id="bai-nop" type="file" accept=".pdf">

  <button type="submit">Nộp</button>
</form>
```

Hãy sửa để người dùng gửi file bằng form HTML gốc. Nêu ít nhất hai bước kiểm tra bắt buộc phía máy chủ.

### Bài 4 — Phân biệt `id` và `name`

Xét:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" type="email" value="an@example.org">
  <button type="submit">Gửi</button>
</form>
```

Ô nhập hiển thị email, nhưng tại sao trường email có thể không được gửi với tên mong đợi? Hãy sửa đúng.

### Bài 5 — Dữ liệu checkbox

Với form:

```html
<form action="/bo-loc" method="post">
  <label>
    <input type="checkbox" name="chuDe" value="html" checked>
    HTML
  </label>

  <label>
    <input type="checkbox" name="chuDe" value="css">
    CSS
  </label>

  <button type="submit">Lọc</button>
</form>
```

Hãy viết dữ liệu URL-encoded dự kiến khi gửi ở trạng thái trên. Điều gì thay đổi nếu người dùng chọn cả hai?

### Bài 6 — `formenctype` có tác dụng ở đâu?

Cho:

```html
<form
  action="/tai-lieu"
  method="post"
  enctype="application/x-www-form-urlencoded"
>
  <input name="tieuDe">
  <input type="file" name="tep">

  <button type="submit" name="lenh" value="luu">Lưu nháp</button>
  <button
    type="submit"
    name="lenh"
    value="upload"
    formenctype="multipart/form-data"
  >
    Gửi tệp
  </button>
</form>
```

Hãy giải thích định dạng của hai lượt gửi khi nhấn từng nút và vai trò của `lenh`.

### Bài 7 — Tìm lỗi `fetch` với file

```js
const duLieu = new FormData(document.querySelector("form"));

await fetch("/tai-len", {
  method: "POST",
  headers: {
    "Content-Type": "multipart/form-data"
  },
  body: duLieu
});
```

Vấn đề ở đâu? Viết lại đoạn yêu cầu thích hợp.

### Bài 8 — Quan sát DevTools

Một form chỉ có `name="hoTen"` và `name="ghiChu"` được gửi bằng POST mặc định. Hãy mô tả:

1. Tab nào trong DevTools thường dùng để xem request?
2. Kiểu `Content-Type` mong đợi?
3. Nếu thêm file và đổi enctype đúng, `Content-Type` sẽ thay đổi thế nào?
4. Vì sao `200 OK` chưa chứng minh backend đã lưu đúng dữ liệu?

---

## 15. Đáp án tự đối chiếu

### Đáp án bài 1

1. **GET**, không cần khai báo `enctype`; dữ liệu nằm trong query URL.
2. **POST**, mặc định `application/x-www-form-urlencoded`.
3. **POST**, `multipart/form-data`.
4. **POST**, `multipart/form-data`.
5. **POST qua JavaScript** với JSON body và `Content-Type: application/json`, hoặc sửa hợp đồng API để nhận form native; không có `enctype="application/json"` gốc.
6. **POST**, mặc định URL-encoded; ký tự đặc biệt được mã hóa theo quy tắc form.

### Đáp án bài 2

Với `ten=An Bình` và `ghiChu=A&B`, request body URL-encoded minh họa:

```text
ten=An+B%C3%ACnh&ghiChu=A%26B
```

Dấu `&` trong tên giá trị phải trở thành `%26` để không bị hiểu là dấu phân cách giữa hai cặp tên–giá trị.

### Đáp án bài 3

```html
<form
  action="/nop-bai"
  method="post"
  enctype="multipart/form-data"
>
  <label for="bai-nop">Tài liệu PDF</label>
  <input
    id="bai-nop"
    name="baiNop"
    type="file"
    accept=".pdf,application/pdf"
    required
  >

  <button type="submit">Nộp</button>
</form>
```

Điểm sửa chính: POST, multipart và `name="baiNop"`. Máy chủ phải kiểm tra **quyền nộp**, **kích thước**, **loại nội dung thực** và tên/vị trí lưu file, chứ không tin hoàn toàn vào `accept`.

### Đáp án bài 4

Vì input chỉ có `id="email"` mà thiếu `name`, nó không tạo một trường tên `email` theo mong đợi. Sửa:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  value="an@example.org"
>
```

`for` khớp `id` để liên kết nhãn; `name` dùng khi gửi dữ liệu.

### Đáp án bài 5

Khi chỉ HTML được chọn:

```text
chuDe=html
```

Khi cả HTML và CSS được chọn:

```text
chuDe=html&chuDe=css
```

Checkbox không được chọn thường không đóng góp dữ liệu, còn các checkbox cùng tên được chọn có thể tạo nhiều cặp trùng tên.

### Đáp án bài 6

Nút **Lưu nháp** dùng enctype khai báo trên form: `application/x-www-form-urlencoded`. Nút **Gửi tệp** ghi đè thành `multipart/form-data`, phù hợp với nội dung file.

`lenh=luu` hoặc `lenh=upload` giúp máy chủ phân biệt hành động từ nút submit được kích hoạt. Endpoint phải hỗ trợ cả hai kiểu body và xử lý chính xác phần file.

### Đáp án bài 7

Không nên tự đặt `Content-Type: multipart/form-data` khi body là `FormData`, vì request header cần boundary phù hợp với nội dung mà trình duyệt tạo.

Sửa:

```js
const duLieu = new FormData(document.querySelector("form"));

await fetch("/tai-len", {
  method: "POST",
  body: duLieu
});
```

Trình duyệt sẽ thiết lập Content-Type và boundary phù hợp. Nếu request dùng credential, xác thực hoặc chính sách khác, chúng vẫn phải được cấu hình theo yêu cầu hệ thống; ví dụ chỉ tập trung vào enctype.

### Đáp án bài 8

1. Dùng **Network**, chọn request gửi form rồi xem Headers/Payload.
2. Kiểu mong đợi là `application/x-www-form-urlencoded`.
3. Khi upload file với POST + `multipart/form-data`, request thường có `Content-Type: multipart/form-data; boundary=...`.
4. HTTP `200 OK` chỉ là trạng thái phản hồi; phải kiểm tra dữ liệu được backend phân tích, xác minh và ghi nhận đúng, bao gồm nội dung tệp nếu có.

## 16. Checklist triển khai thực tế

Trước khi hoàn thành một biểu mẫu HTML, hãy kiểm tra:

1. **`action` có thật không?** Máy chủ có endpoint xử lý đúng URL và phương thức?
2. **`method` có phù hợp ý định không?** GET cho truy vấn/đọc; POST cho gửi dữ liệu có thể thay đổi trạng thái, đặc biệt upload.
3. **`enctype` có đúng không?** Mặc định URL-encoded cho văn bản; multipart khi có file; không dùng text/plain tùy tiện.
4. **Các trường có `name` chưa?** `id` phục vụ quan hệ với label, không thay tên dữ liệu gửi.
5. **Form có `<label>`/`<fieldset>`/`<legend>` khi cần không?** Người dùng cần hiểu từng điều khiển.
6. **Dữ liệu lặp, checkbox bỏ chọn và `disabled` đã được xét chưa?** Backend phải nhận đúng hợp đồng trường.
7. **Tệp được kiểm tra phía máy chủ chưa?** Kích thước, loại nội dung thực, quyền, tên tệp và lưu trữ an toàn.
8. **Các nút gửi khác nhau có cần `formenctype` không?** Nếu có, backend phải hỗ trợ những định dạng tương ứng.
9. **JavaScript lỗi thì sao?** Giữ form native có `action`, `method`, `enctype` và một nút submit thật nếu chức năng cần dự phòng.
10. **Đã nhìn request trong DevTools chưa?** Kiểm tra phương thức, Content-Type, boundary, tên trường, tệp và phản hồi.
11. **Đường truyền có được bảo vệ không?** Dùng HTTPS và các cơ chế xác thực, phân quyền, bảo vệ CSRF phù hợp.
12. **Người dùng nhận kết quả dễ hiểu chưa?** Máy chủ cần trả trang/thông báo thành công hoặc lỗi rõ ràng.

**Ghi nhớ cốt lõi:** `enctype` trả lời câu hỏi **“Trình duyệt đóng gói dữ liệu biểu mẫu thành định dạng nào khi gửi bằng POST?”**. `application/x-www-form-urlencoded` là mặc định cho các trường thông thường, `multipart/form-data` dành cho trường hợp có tệp, còn `text/plain` không phù hợp cho xử lý form sản phẩm đáng tin cậy. Chọn đúng `method`, `enctype`, tên trường và cấu trúc HTML giúp máy chủ hiểu dữ liệu, người dùng thao tác dễ dàng và biểu mẫu vẫn có con đường hoạt động ngay cả khi JavaScript hoặc tài nguyên khác gặp lỗi.
