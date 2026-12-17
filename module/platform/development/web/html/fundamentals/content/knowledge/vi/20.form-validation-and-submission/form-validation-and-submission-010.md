# Giữ lại dữ liệu đã nhập khi gửi lỗi

Một người dùng đã dành vài phút để điền biểu mẫu đăng ký học: họ tên, email, số điện thoại, buổi học, phần ghi chú và một số lựa chọn. Sau khi nhấn **Gửi**, máy chủ phát hiện khung giờ vừa hết chỗ. Nếu website trả về một biểu mẫu trống, người dùng phải điền lại tất cả chỉ để đổi một lựa chọn. Đây không chỉ là một bất tiện nhỏ: việc nhập lại gây mệt mỏi, tạo thêm lỗi và là rào cản đối với người dùng bàn phím, công nghệ hỗ trợ hoặc những người gặp khó khăn trong ghi nhớ và tập trung.

**Cách xử lý tốt:** thông báo rõ trường nào chưa hợp lệ, **giữ các dữ liệu còn dùng được**, cho người dùng sửa đúng phần cần sửa và gửi lại. Điều này cần được thiết kế từ HTML, máy chủ đến giao diện xử lý lỗi, thay vì trông chờ trình duyệt tự nhớ mọi giá trị.

Bài thuộc chương **Xác thực và gửi biểu mẫu** của học phần **WEB_HTML**. Nội dung tập trung vào HTML có ngữ nghĩa, kiểm tra dữ liệu ở trình duyệt và máy chủ, cách dựng lại `input`, `textarea`, `select` và các nhóm lựa chọn sau khi gửi lỗi; khả năng tiếp cận của thông báo lỗi; cách đối phó với mạng chậm hoặc JavaScript thất bại; và các ngoại lệ cần bảo vệ như mật khẩu hoặc tệp tải lên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **lỗi kiểm tra phía trình duyệt**, **lỗi kiểm tra nghiệp vụ phía máy chủ**, **lỗi truyền mạng** và **gửi thành công**.
2. Giải thích vì sao phải **giữ giá trị người dùng đã nhập** khi chỉ một phần biểu mẫu sai.
3. Viết HTML hiển thị lại đúng các loại giá trị: `input value`, nội dung `textarea`, `option selected`, radio/checkbox `checked`.
4. Tạo thông báo lỗi bằng văn bản, tóm tắt lỗi có liên kết đến trường cần sửa, và gắn trường với thông báo bằng `aria-describedby`, `aria-invalid` khi phù hợp.
5. Phân tích lý do không tự điền lại **mật khẩu, mã bí mật hoặc `input type="file"`**.
6. Mô tả luồng **POST → kiểm tra → trả form có lỗi** và **POST thành công → redirect → GET**.
7. Thiết kế form vẫn có đường sử dụng cơ bản khi **CSS hoặc JavaScript không chạy**.
8. Kiểm thử các tình huống sai nhiều trường, mất kết nối, Back/Refresh, dữ liệu hết hạn và gửi trùng.

## 2. “Gửi lỗi” có thể là những chuyện khác nhau

Trước khi quyết định khôi phục dữ liệu, cần xác định **lỗi xảy ra ở đâu**.

| Tình huống | Ví dụ | Điều người dùng cần |
| --- | --- | --- |
| Kiểm tra HTML ở trình duyệt | Trường `required` còn rỗng; `type="email"` nhập sai cú pháp | Biết trường nào chưa hợp lệ và sửa ngay, không mất những trường đã điền |
| Kiểm tra nghiệp vụ ở máy chủ | Email đã dùng; giờ hẹn hết chỗ; mã khóa học không tồn tại | Quay lại form có **giá trị đã nhập** và thông báo lỗi cụ thể |
| Lỗi xử lý phía máy chủ | Dịch vụ tạm thời không thể lưu yêu cầu | Biết chưa hoàn tất; tránh mất bản nháp và có đường thử lại an toàn |
| Mất mạng hoặc phản hồi không tới | Yêu cầu bị ngắt giữa chừng | Giữ nội dung đang nhập nếu có thể, kiểm tra trạng thái trước khi gửi lại hành động quan trọng |
| Thành công | Máy chủ đã nhận và tạo đăng ký | Thấy xác nhận rõ ràng, không tiếp tục nhìn form như vừa thất bại |

**Không nên gọi mọi tình huống là “Email không hợp lệ”.** Nếu máy chủ quá tải, giá trị người dùng vẫn có thể hoàn toàn đúng. Thông báo đúng nguyên nhân giúp tránh hành động sửa lại dữ liệu không cần thiết.

### 2.1. Kiểm tra ở trình duyệt thường chưa gây tải lại trang

Ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Đăng ký</button>
</form>
```

Khi người dùng nhập chuỗi không đúng cú pháp email rồi nhấn nút gửi, **kiểm tra ràng buộc HTML** (*constraint validation*) có thể ngăn việc gửi và trình duyệt thường giữ nguyên các giá trị hiện tại. Biểu mẫu chưa đi đến vòng kiểm tra của máy chủ theo lần nhấn đó.

Tuy nhiên, trình duyệt không biết email đã đăng ký hay khung giờ có còn chỗ. Sau khi dữ liệu vượt qua kiểm tra tại máy khách, yêu cầu vẫn cần được máy chủ xác thực.

### 2.2. Lỗi máy chủ mới là chỗ thường làm mất dữ liệu

Giả sử dữ liệu đã đến máy chủ nhưng email được nhập đã tồn tại. Nếu chương trình chỉ trả về một trang HTML mới với các ô trống, trình duyệt **không có lý do gì để tự chép lại toàn bộ form cũ vào form mới**.

Máy chủ cần **dựng lại biểu mẫu** bằng giá trị người dùng vừa gửi, sau khi kiểm tra và xử lý an toàn để hiển thị. Việc này không phải “tự điền ngẫu nhiên”: nó là một phần của luồng xử lý lỗi.

## 3. Ví dụ tình huống: chỉ một trường sai, không làm lại toàn bộ

Thông tin người dùng gửi:

```text
Họ tên: Nguyễn Minh An
Email: an@example.org
Buổi học: Ca sáng
Hình thức học: Trực tuyến
Nhận bản tin: Có
Ghi chú: Tôi muốn hỏi thêm về bài thực hành.
```

Máy chủ phát hiện **Ca sáng** đã hết chỗ. Trang phản hồi nên thể hiện:

```text
Không thể hoàn tất đăng ký.
• Buổi học: Ca sáng đã hết chỗ. Vui lòng chọn buổi khác.

Họ tên: [Nguyễn Minh An]
Email:   [an@example.org]
Buổi:    [Chọn buổi khác ▼]
Hình thức: (●) Trực tuyến  ( ) Trực tiếp
Bản tin: [✓] Tôi muốn nhận bản tin
Ghi chú:
[Tôi muốn hỏi thêm về bài thực hành.]

[Kiểm tra và gửi lại]
```

**Các điểm quan trọng:**

- Giá trị tên, email, hình thức học, bản tin và ghi chú **còn nguyên**.
- Buổi học cũ có thể được thông báo rõ là không còn lựa chọn hợp lệ; người dùng **chỉ cần chọn buổi mới**.
- Trang không khẳng định đăng ký thành công.
- Người dùng có thể kiểm tra, sửa các trường khác nếu muốn.
- Thông báo lỗi không chỉ là viền đỏ, mà có **văn bản cụ thể**.

Đây là một trường hợp hỗ trợ nguyên tắc tránh yêu cầu **nhập lại dữ liệu dư thừa** trong cùng quy trình. Không cần đòi người dùng gõ lại mọi trường để “xác nhận”.

## 4. Luồng xử lý chuẩn: nhận dữ liệu, kiểm tra, dựng lại form

Một cách tổ chức thường dùng là để **máy chủ làm nguồn kiểm tra và quản lý trạng thái**.

```text
Người dùng điền form HTML
           │
           ▼
     Nhấn "Đăng ký"
           │
           ▼
    Trình duyệt kiểm tra
       ràng buộc HTML
           │
      ┌────┴─────┐
      │          │
   Chưa đạt     Đạt
      │          │
      ▼          ▼
  Sửa trên    Gửi POST
  cùng trang     │
                 ▼
          Máy chủ kiểm tra
                 │
          ┌──────┴─────────┐
          │                │
       Có lỗi          Thành công
          │                │
          ▼                ▼
   Trả form có lỗi     Lưu kết quả
   + giữ giá trị           │
          │                ▼
          │          Redirect 303
          │                │
          ▼                ▼
      Người dùng        GET trang
      chỉ sửa lỗi       xác nhận
```

Ở nhánh lỗi nghiệp vụ, cách đơn giản là máy chủ trả lại **biểu mẫu có lỗi cùng dữ liệu phù hợp**, có thể dùng HTTP `422 Unprocessable Content` cho một yêu cầu cú pháp hợp lệ nhưng dữ liệu không đáp ứng quy tắc. Việc chọn mã trạng thái phụ thuộc hợp đồng của ứng dụng; **mã HTTP không tự giữ dữ liệu**.

Ở nhánh thành công, mô hình **Post/Redirect/Get (PRG)** với `303 See Other` giúp chuyển trình duyệt sang trang xác nhận qua GET, giảm nguy cơ gửi lại POST khi Refresh.

### 4.1. PRG không có nghĩa phải chuyển hướng ngay cả khi form sai

Một lỗi phổ biến:

```text
POST /dang-ky
  → xác thực lỗi
  → redirect về GET /dang-ky
  → dựng lại form trống
```

Nếu muốn redirect sau lỗi, ứng dụng phải lưu **trạng thái form, lỗi và quyền truy cập** đủ an toàn để khôi phục sau redirect. Với ví dụ đơn giản, **render lại ngay sau POST lỗi** thường dễ giữ dữ liệu hơn; PRG đặc biệt hữu ích cho **thành công**.

### 4.2. Không coi dữ liệu ở trình duyệt là đáng tin cậy

Máy chủ cần kiểm tra lại:

- Các trường bắt buộc, định dạng email và giới hạn độ dài.
- Danh sách lựa chọn có còn hợp lệ và còn được phép không.
- Quan hệ giữa các trường, ví dụ loại lớp học và buổi học.
- Quyền thực hiện hành động, tình trạng tài khoản và phiên làm việc.
- Bảo vệ chống gửi giả mạo, gửi lặp hoặc thao tác nhạy cảm theo kiến trúc sản phẩm.

Giữ dữ liệu để người dùng sửa **không đồng nghĩa chấp nhận giá trị đó làm dữ liệu cuối cùng**.

## 5. Cách giữ dữ liệu của từng phần tử HTML

Mỗi loại điều khiển biểu mẫu có cách khai báo giá trị khởi tạo khác nhau. Khi máy chủ dựng lại HTML sau lỗi, phải dùng **đúng cách tương ứng**.

| Điều khiển | Cách đặt lại dữ liệu | Lưu ý |
| --- | --- | --- |
| `input type="text"`, `email`, `tel`, `url`, `search` | Thuộc tính `value` | Escape giá trị khi xuất thành thuộc tính HTML |
| `textarea` | Văn bản **giữa thẻ mở và thẻ đóng** | Không dùng `value` trong HTML để đặt nội dung ban đầu |
| `select` | `selected` trên `option` thích hợp | Đối chiếu giá trị với tập lựa chọn được phép |
| `input type="radio"` | `checked` trên lựa chọn được chọn | Một nhóm có cùng `name` thường chọn một giá trị |
| `input type="checkbox"` | `checked` trên ô đã chọn | Dữ liệu gửi thường chỉ có ô được chọn |
| `input type="hidden"` | `value` | Vẫn là dữ liệu phía client, có thể bị sửa |
| `input type="password"` | Thường **để trống** | Không tự phản chiếu bí mật vào HTML |
| `input type="file"` | **Không thể điền sẵn tệp của người dùng** | Cần cho chọn lại hoặc xử lý tệp đã tải bằng trạng thái máy chủ |

Lựa chọn khôi phục phụ thuộc **dữ liệu nào còn hợp lệ và an toàn để hiển thị**. Không nên lấy tất cả giá trị từ yêu cầu rồi nhúng mù quáng vào HTML.

### 5.1. Trường văn bản một dòng: `value`

Ví dụ sau khi gửi lỗi vì email đã được sử dụng:

```html
<label for="full-name">Họ tên</label>
<input
  id="full-name"
  name="full_name"
  type="text"
  value="Nguyễn Minh An"
  autocomplete="name"
  required>

<label for="contact-email">Email</label>
<input
  id="contact-email"
  name="email"
  type="email"
  value="an@example.org"
  autocomplete="email"
  required
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email này đã được sử dụng. Hãy nhập địa chỉ khác
  hoặc chuyển sang đăng nhập.
</p>
```

Giá trị email được **giữ lại ngay cả khi nó là trường gây lỗi**. Nhờ đó, người dùng có thể nhìn thấy, sửa một vài ký tự hoặc quyết định dùng luồng đăng nhập.

**Lưu ý:** với một giá trị sai định dạng mà trình duyệt không giữ được trong một kiểu `input` chuyên biệt, ứng dụng cần thử hành vi thực tế. Không phải mọi chuỗi tùy ý đều có thể gán vào `value` của mọi kiểu nhập. Dù vậy, nguyên tắc chung vẫn là **không xóa thông tin khác còn dùng được**.

### 5.2. `textarea`: nội dung nằm bên trong phần tử

Đúng:

```html
<label for="note">Ghi chú</label>
<textarea id="note" name="note" rows="5">Tôi muốn hỏi thêm
về bài thực hành.</textarea>
```

Sai mục đích:

```html
<!-- value không đặt nội dung ban đầu cho textarea trong HTML. -->
<textarea name="note" value="Nội dung đã nhập"></textarea>
```

Máy chủ phải **escape ký tự đặc biệt trong nội dung HTML**. Ví dụ người dùng gõ `<script>` để hỏi về mã HTML, ứng dụng phải hiển thị nó dưới dạng văn bản, không biến thành một thẻ script thật. Với trình render HTML thực tế, hãy dùng cơ chế escape mặc định của template engine trong đúng ngữ cảnh.

### 5.3. `select`: trả lại `option selected`

```html
<label for="mode">Hình thức học</label>
<select id="mode" name="mode">
  <option value="online" selected>Trực tuyến</option>
  <option value="offline">Trực tiếp</option>
</select>
```

`selected` được đặt lên **`option`**, không phải ghi `value="online"` lên `select` trong HTML rồi coi là đã chọn.

Khi dựng form ở máy chủ, hãy so sánh giá trị vừa gửi với **danh sách lựa chọn được phép**. Nếu một lựa chọn đã hết chỗ hoặc bị vô hiệu, đừng âm thầm chuyển sang lựa chọn khác rồi xem như người dùng đã đồng ý.

### 5.4. Radio: giữ lựa chọn trong nhóm

```html
<fieldset>
  <legend>Hình thức tham gia</legend>

  <label>
    <input
      type="radio"
      name="participation"
      value="online"
      checked>
    Trực tuyến
  </label>

  <label>
    <input
      type="radio"
      name="participation"
      value="offline">
    Trực tiếp
  </label>
</fieldset>
```

Các radio trong cùng nhóm sử dụng chung `name`. Khi máy chủ render lại, nên đặt `checked` đúng lựa chọn đã gửi nếu còn hợp lệ. Đừng gắn `checked` cho cả hai rồi trông chờ trình duyệt chọn theo quy tắc nào đó; điều này dễ gây khác biệt với ý định.

### 5.5. Checkbox: ghi nhớ cả việc đã chọn và chưa chọn

```html
<label>
  <input
    type="checkbox"
    name="newsletter"
    value="yes"
    checked>
  Tôi muốn nhận bản tin.
</label>
```

Với một checkbox bình thường, khi **không được chọn**, tên của nó thường **không xuất hiện** trong dữ liệu gửi. Máy chủ phải có quy tắc phân biệt trạng thái:

- `newsletter=yes` → ô được chọn.
- Không có khóa `newsletter` trong yêu cầu hợp lệ → ô không được chọn, nếu không có điều kiện đặc biệt khác.

Khi render lại, đừng tự gắn `checked` chỉ vì đây là giá trị mặc định của giao diện trước đó. **Ưu tiên lựa chọn người dùng thực sự vừa gửi**, đặc biệt với các đồng ý/đăng ký nhận thông tin.

### 5.6. Nhóm checkbox nhiều giá trị

```html
<fieldset>
  <legend>Chủ đề quan tâm</legend>

  <label>
    <input type="checkbox" name="topics" value="html" checked>
    HTML
  </label>

  <label>
    <input type="checkbox" name="topics" value="css">
    CSS
  </label>

  <label>
    <input type="checkbox" name="topics" value="accessibility" checked>
    Khả năng tiếp cận
  </label>
</fieldset>
```

Một form có thể gửi nhiều cặp cùng tên `topics`. Máy chủ cần đọc **tập hợp giá trị**, kiểm tra từng giá trị thuộc danh sách được phép và dựng lại các ô đã được chọn. Không chỉ đọc “giá trị đầu tiên” rồi bỏ mất những lựa chọn khác.

## 6. Khi một giá trị không còn hợp lệ, xử lý thế nào?

Giữ lại dữ liệu không có nghĩa phải **tiếp tục chọn một lựa chọn không dùng được**.

Ví dụ người dùng đã chọn `slot=morning`, nhưng sau khi gửi, ca sáng đã hết chỗ. Màn hình lỗi có thể:

1. Thông báo “Ca sáng đã hết chỗ” bằng chữ.
2. Hiển thị lựa chọn trước đó trong phần thông báo/tóm tắt.
3. Yêu cầu chọn một ca khác từ danh sách **còn chỗ**.
4. Giữ tên, email, ghi chú và các dữ liệu khác.
5. Kiểm tra lại tình trạng chỗ trống khi gửi lại.

```html
<h2>Chọn buổi học khác</h2>
<p id="slot-error">
  Ca sáng bạn vừa chọn đã hết chỗ.
  Các thông tin liên hệ khác vẫn được giữ nguyên.
</p>

<label for="slot">Buổi học</label>
<select
  id="slot"
  name="slot"
  required
  aria-invalid="true"
  aria-describedby="slot-error">
  <option value="">-- Chọn buổi còn chỗ --</option>
  <option value="afternoon">Ca chiều</option>
  <option value="evening">Ca tối</option>
</select>
```

Ở đây, một giá trị **không còn hợp lệ** không được giữ làm lựa chọn hoàn tất; nhưng sự kiện người dùng đã chọn nó vẫn được giải thích rõ. Trình duyệt không tự biết buổi nào còn chỗ; đó là trách nhiệm của dữ liệu và quy tắc phía máy chủ.

## 7. Trình bày lỗi mà người dùng có thể hiểu và sửa

Giữ nguyên dữ liệu là một nửa nhiệm vụ. Nửa còn lại là **nói rõ vấn đề ở đâu và làm gì tiếp**.

Một biểu mẫu trả lỗi chỉ có viền đỏ, không có thông báo chữ, dễ gây khó khăn cho người bị hạn chế nhận biết màu sắc và người dùng trình đọc màn hình.

### 7.1. Lỗi cần có tên trường và mô tả bằng văn bản

Theo ý tưởng của **WCAG 2.2, tiêu chí 3.3.1 Error Identification (mức A)**, khi ứng dụng tự phát hiện lỗi nhập liệu, cần nhận diện trường có lỗi và mô tả vấn đề bằng văn bản.

Ví dụ:

- “Email: địa chỉ này đã có tài khoản. Hãy đăng nhập hoặc nhập email khác.”
- “Buổi học: ca sáng đã hết chỗ. Chọn ca chiều hoặc ca tối.”
- “Mã đăng ký: mã không tồn tại. Kiểm tra lại mã đã cung cấp.”

Chưa đủ:

- “Có lỗi xảy ra.”
- “Sai dữ liệu.”
- Chỉ đổi viền input sang màu đỏ.
- Xóa giá trị và không giải thích điều gì sai.

Khi giải pháp sửa được biết, **gợi ý cách sửa** thường hữu ích và có liên quan đến tiêu chí WCAG **3.3.3 Error Suggestion (mức AA)** trong những điều kiện áp dụng.

### 7.2. Đặt tóm tắt lỗi gần đầu nội dung form

Ví dụ phản hồi có hai lỗi:

```html
<section aria-labelledby="form-error-heading">
  <h2 id="form-error-heading" tabindex="-1">
    Chưa thể hoàn tất đăng ký
  </h2>

  <p>Hãy kiểm tra hai vấn đề sau:</p>

  <ul>
    <li>
      <a href="#email">
        Email đã có tài khoản. Hãy đăng nhập hoặc chọn email khác.
      </a>
    </li>
    <li>
      <a href="#slot">
        Buổi học đã hết chỗ. Vui lòng chọn giờ khác.
      </a>
    </li>
  </ul>
</section>
```

Các liên kết fragment `href="#email"` và `href="#slot"` dẫn đến trường tương ứng khi ID tồn tại. Nếu máy chủ trả về toàn bộ HTML mới sau POST, người dùng có thể đọc tóm tắt ngay ở đầu trang mà không cần script.

`tabindex="-1"` ở heading cho phép ứng dụng đưa focus đến tóm tắt nếu cần khi cập nhật giao diện bằng JavaScript, nhưng **không tự chuyển focus**. Với phản hồi tải lại cả trang, cần kiểm tra cách thông tin xuất hiện và đường đi bàn phím thực tế; không mặc định một heading được focus chỉ vì có `tabindex`.

### 7.3. Kết nối lỗi đến trường bằng `aria-describedby`

```html
<div class="field">
  <label for="email">Email liên hệ</label>

  <input
    id="email"
    name="email"
    type="email"
    value="an@example.org"
    required
    aria-invalid="true"
    aria-describedby="email-hint email-error">

  <p id="email-hint">
    Chúng tôi dùng email để gửi thông tin đăng ký.
  </p>

  <p id="email-error">
    Email đã được sử dụng. Hãy đăng nhập hoặc nhập địa chỉ khác.
  </p>
</div>
```

- `label` đặt **tên điều khiển**.
- `aria-invalid="true"` cho biết trường **đã được xác định có lỗi**.
- `aria-describedby` liên kết hướng dẫn và thông báo lỗi với input.
- Thông báo lỗi là **nội dung HTML nhìn thấy**, không chỉ một thông điệp trong Console.
- `value` vẫn giữ email mà người dùng đã nhập.

Khi lỗi được sửa và đã được đánh giá lại, ứng dụng nên cập nhật `aria-invalid` và nội dung mô tả tương ứng. Đừng giữ `aria-invalid="true"` trên trường đã hợp lệ.

### 7.4. Đừng đánh dấu lỗi trước khi có lỗi

Sai về trải nghiệm:

```html
<input type="email" required aria-invalid="true">
```

Nếu mới tải form lần đầu và người dùng chưa nhập gì, `aria-invalid="true"` có thể khiến công nghệ hỗ trợ công bố trường đang sai trước khi người dùng tương tác. Chỉ khai báo trạng thái lỗi thực tế theo cơ chế kiểm tra của ứng dụng.

CSS `:invalid` có thể áp dụng cho trường `required` còn trống ngay khi trang xuất hiện. Vì vậy nên cân nhắc cách hiện lỗi sau tương tác hoặc sau khi gửi, thay vì tô đỏ toàn bộ form ngay từ đầu.

## 8. Ví dụ hoàn chỉnh: HTML phản hồi sau khi máy chủ phát hiện lỗi

Giả sử người dùng gửi đăng ký nhưng **buổi học đã hết chỗ**. Máy chủ trả trang sau với các giá trị khác được giữ.

Đây là **HTML minh họa một phản hồi đã được dựng ở máy chủ**. Trong ứng dụng thật, dữ liệu hiển thị phải được xuất qua template engine với escape phù hợp; mã không có máy chủ hoặc URL ảnh/tệp đính kèm đi kèm bài học này.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm tra lại đăng ký | WEB_HTML</title>
  <meta
    name="description"
    content="Chỉnh sửa thông tin đăng ký khi buổi học không còn chỗ.">
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 50rem;
      padding: 1rem;
      margin-inline: auto;
    }

    .field {
      margin-block: 1rem;
    }

    .field > label {
      display: block;
      font-weight: 600;
      margin-block-end: 0.25rem;
    }

    .field > input,
    .field > select,
    .field > textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.625rem;
      font: inherit;
    }

    [aria-invalid="true"] {
      border: 2px solid #a40000;
    }

    :focus-visible {
      outline: 3px solid #064fc4;
      outline-offset: 3px;
    }

    .error-summary {
      border: 2px solid #a40000;
      padding: 1rem;
    }

    .error-text {
      font-weight: 600;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký buổi học</h1>

    <section class="error-summary" aria-labelledby="error-title">
      <h2 id="error-title">
        Chưa thể hoàn tất đăng ký
      </h2>

      <p>
        Buổi học bạn chọn đã hết chỗ.
        Các thông tin khác của bạn vẫn được giữ.
      </p>

      <ul>
        <li>
          <a href="#slot">
            Buổi học: vui lòng chọn một buổi còn chỗ.
          </a>
        </li>
      </ul>
    </section>

    <form action="/dang-ky" method="post">
      <div class="field">
        <label for="full-name">Họ tên</label>
        <input
          id="full-name"
          name="full_name"
          type="text"
          value="Nguyễn Minh An"
          autocomplete="name"
          required>
      </div>

      <div class="field">
        <label for="email">Email</label>
        <input
          id="email"
          name="email"
          type="email"
          value="an@example.org"
          autocomplete="email"
          required>
      </div>

      <div class="field">
        <label for="slot">Buổi học</label>
        <select
          id="slot"
          name="slot"
          required
          aria-invalid="true"
          aria-describedby="slot-error">
          <option value="">-- Chọn buổi còn chỗ --</option>
          <option value="afternoon">Ca chiều</option>
          <option value="evening">Ca tối</option>
        </select>

        <p class="error-text" id="slot-error">
          Ca sáng đã hết chỗ. Hãy chọn ca chiều hoặc ca tối.
        </p>
      </div>

      <fieldset>
        <legend>Hình thức học</legend>

        <label>
          <input type="radio" name="mode" value="online" checked>
          Trực tuyến
        </label>

        <label>
          <input type="radio" name="mode" value="offline">
          Trực tiếp
        </label>
      </fieldset>

      <div class="field">
        <label for="note">Ghi chú (không bắt buộc)</label>
        <textarea id="note" name="note" rows="4">Tôi muốn hỏi thêm
về bài thực hành.</textarea>
      </div>

      <label>
        <input type="checkbox"
               name="newsletter"
               value="yes"
               checked>
        Tôi muốn nhận bản tin.
      </label>

      <p>
        <button type="submit">Kiểm tra và gửi lại</button>
      </p>
    </form>
  </main>
</body>
</html>
```

### 8.1. Điểm cần kiểm tra trong ví dụ

1. Form **không xóa** họ tên/email/ghi chú/radio/checkbox.
2. `value` của `input` giữ nội dung một dòng.
3. `textarea` chứa ghi chú ngay **giữa hai thẻ**.
4. Radio/checkbox dùng `checked` để phục hồi lựa chọn.
5. `select` không tự chọn một ca khác; người dùng cần đưa ra lựa chọn mới.
6. Tóm tắt lỗi có liên kết đến ID `slot`.
7. Trường sai có `aria-invalid` và mô tả được tham chiếu bởi `aria-describedby`.
8. Nút gửi là `button type="submit"` thật, hoạt động bằng bàn phím.
9. CSS chỉ cải thiện trình bày. Khi CSS không tải, thứ tự heading, thông báo, nhãn và form **vẫn đọc được**.
10. Không cần JavaScript để hiển thị dữ liệu từ phản hồi máy chủ hoặc gửi lại form, nếu endpoint thực sự được triển khai.

**Lưu ý về một lỗi doanh nghiệp:** dù người dùng vừa chọn ca chiều và gửi tiếp, máy chủ vẫn phải kiểm tra **ca chiều còn chỗ ở thời điểm xử lý**. Không thể coi một lựa chọn hợp lệ khi render là chắc chắn hợp lệ ở lần POST tiếp theo.

## 9. Máy chủ render lại giá trị: giữ nguyên nhưng phải escape an toàn

Dữ liệu người dùng có thể chứa dấu nháy kép, dấu `<`, dấu `&` hoặc các chuỗi giống markup. Nếu đưa thẳng vào HTML bằng cách nối chuỗi, nội dung có thể phá thuộc tính hoặc bị diễn giải thành phần tử không mong muốn.

### 9.1. Ví dụ về nguy cơ khi nối chuỗi

Không nên tạo HTML như sau:

```js
// Minh họa cách KHÔNG nên xây HTML từ đầu vào tùy ý.
const html = '<input name="name" value="' + userInput + '">';
```

Nếu `userInput` có dấu nháy hoặc markup, dữ liệu có thể làm cấu trúc HTML không còn như dự kiến. Rủi ro không chỉ là hiển thị sai mà còn có thể liên quan đến **cross-site scripting (XSS)**.

### 9.2. Dùng template engine với escape theo ngữ cảnh

Pseudocode máy chủ:

```text
received = parseFormData(request)

errors = validate(received)

if errors not empty:
    return renderTemplate(
        "register-form",
        values = safeDraft(received),
        errors = errors,
        status = 422
    )

saveRegistration(received)
return redirect("/dang-ky/thanh-cong", status = 303)
```

Trong `renderTemplate`, dữ liệu người dùng phải được **escape đúng ngữ cảnh**:

- Trong `value="..."`: escape thuộc tính HTML, nhất là dấu nháy kép và dấu `&`.
- Giữa hai thẻ `textarea`: escape nội dung văn bản HTML.
- Khi dùng để lựa chọn `selected`/`checked`: **so sánh với giá trị hợp lệ**, không đưa chuỗi người dùng vào tên thuộc tính.
- Trong URL: mã hóa và kiểm tra scheme/đích phù hợp với chức năng.
- Không chèn dữ liệu thô vào `innerHTML` ở máy khách mà không có biện pháp thích hợp.

Ở hầu hết template engine hiện đại, nên dùng **cú pháp nội suy được auto-escape** cho HTML và kiểm tra thiết lập của framework. Tránh cách “tự escape một lần cho mọi ngữ cảnh” vì HTML text, attribute, URL và JavaScript string có quy tắc riêng.

### 9.3. Giữ nguyên đầu vào không đồng nghĩa tin vào nó

Máy chủ có thể **hiển thị lại giá trị mà người dùng cố nhập** để giúp sửa lỗi, nhưng **không được dùng giá trị đó** làm khóa phân quyền hoặc lựa chọn đã được xác nhận nếu chưa kiểm tra.

Ví dụ mã buổi `slot="vip-secret"` không nằm trong danh sách được phép; ứng dụng cần báo lựa chọn không hợp lệ, không tự thêm `option` cho giá trị lạ hoặc mở quyền vào một lớp không được phép.

## 10. Dữ liệu nhạy cảm: không phải trường nào cũng nên giữ nguyên

Nguyên tắc giữ lại dữ liệu **không được áp dụng máy móc cho bí mật**.

### 10.1. Mật khẩu

Một form tạo tài khoản có thể gồm tên, email và mật khẩu. Khi email đã tồn tại:

- **Giữ** họ tên và email để người dùng xem/sửa.
- **Không render lại mật khẩu** bằng thuộc tính `value`.
- Không lưu mật khẩu dạng rõ trong session hoặc log chỉ để tái hiện form.
- Giải thích nếu mật khẩu cần nhập lại, trong khi dữ liệu khác được giữ.

```html
<label for="password">Mật khẩu</label>
<input
  id="password"
  name="password"
  type="password"
  autocomplete="new-password"
  required>

<p>
  Vì lý do bảo vệ thông tin đăng nhập, bạn cần nhập lại
  mật khẩu nếu tiếp tục tạo tài khoản.
  Họ tên và email đã được giữ nguyên.
</p>
```

**Trình duyệt có thể có trình quản lý mật khẩu hoặc chính sách khôi phục riêng**, nhưng ứng dụng không nên chủ động nhúng mật khẩu đã gửi vào HTML trả về. Cách dùng `autocomplete` phù hợp với luồng đăng ký/đăng nhập, song không biến mật khẩu thành dữ liệu an toàn để phản chiếu.

### 10.2. Mã OTP, token và dữ liệu thanh toán

Các loại thông tin như mã xác minh một lần, token phiên, mã bảo mật thẻ hoặc thông tin nhạy cảm có thời hạn không nên được tự động công bố lại trên trang lỗi.

Thiết kế nên nói rõ **chỉ trường nào cần cung cấp lại và vì sao**. Ví dụ:

> “Thông tin liên hệ vẫn được giữ. Mã xác minh trước đã hết hiệu lực; vui lòng nhập mã mới.”

Không gọi việc xóa toàn bộ form là “bảo mật” nếu chỉ một trường bí mật cần xử lý riêng.

### 10.3. Quyền riêng tư khi lưu bản nháp

Nếu hệ thống lưu nháp ở máy chủ:

- Giới hạn theo đúng người dùng/phiên/giao dịch.
- Áp dụng thời hạn và chính sách xóa phù hợp.
- Không ghi dữ liệu bí mật vào URL GET hoặc log không cần thiết.
- Không trộn nháp của hai tài khoản trong phiên chuyển đổi người dùng.
- Xem xét quyền truy cập trên máy dùng chung và trường hợp người dùng đăng xuất.

**Tối ưu việc nhập liệu và bảo vệ dữ liệu phải cùng tồn tại**; không phải chọn một trong hai.

## 11. `input type="file"` là ngoại lệ kỹ thuật quan trọng

Giả sử form yêu cầu tải tệp minh chứng. Khi máy chủ báo “Ghi chú quá dài”, người dùng có thể muốn giữ tệp vừa chọn. Nhưng trình duyệt không cho trang tùy ý **điền sẵn đường dẫn/tệp cục bộ** vào `input type="file"`, vì lý do bảo vệ quyền truy cập tệp của người dùng.

Ví dụ không hợp lệ về ý định:

```html
<!-- Không thể dùng value để bắt trình duyệt chọn lại tệp cục bộ. -->
<input type="file" name="attachment" value="C:\Users\Someone\file.pdf">
```

Ngay cả khi HTML có `value`, nó không thể khôi phục quyền chọn tệp cục bộ bằng cách đó.

### 11.1. Hai phương án thiết kế

**Phương án A: cho chọn tệp lại, chỉ khi thật cần.**

```html
<label for="attachment">Tệp minh chứng</label>
<input
  id="attachment"
  name="attachment"
  type="file"
  accept=".pdf,.png,.jpg"
  aria-describedby="attachment-help">

<p id="attachment-help">
  Nếu tệp chưa được hệ thống lưu thành công, vui lòng chọn lại.
  Các trường thông tin khác đã được giữ.
</p>
```

Đây là giải pháp đơn giản khi máy chủ **chưa giữ được tệp** hoặc tệp không hợp lệ. `accept` là gợi ý kiểu tệp trong giao diện chọn, **không phải kiểm tra an toàn đủ ở máy chủ**.

**Phương án B: lưu tệp tạm ở máy chủ một cách an toàn.**

Nếu tệp đã tải lên thành công nhưng một trường khác có lỗi, ứng dụng có thể:

1. Giữ tệp trong vùng lưu tạm có kiểm soát.
2. Gắn tệp với nháp/phiên/người dùng thích hợp.
3. Hiển thị tên tệp được escape và thông báo “Đã nhận tệp” nếu thực sự đã nhận.
4. Cho chọn tệp mới nếu người dùng muốn thay.
5. Dọn tệp hết hạn và không dùng một token do client cung cấp mà không xác minh quyền.

Ví dụ thông báo:

```html
<p>
  Tệp minh chứng đã được nhận và tạm lưu:
  <strong>minh-chung.pdf</strong>.
</p>
<p>
  Bạn có thể gửi lại biểu mẫu mà không cần chọn tệp này lần nữa,
  trừ khi muốn thay tệp.
</p>
```

Đây là **kết quả của logic máy chủ**, không phải tính năng tự động của `input type="file"`. Tệp phải được kiểm tra định dạng, kích thước, quyền truy cập và an toàn phù hợp trước khi lưu/sử dụng.

### 11.2. Chú ý `enctype`

Form có upload thường cần:

```html
<form action="/tai-len" method="post" enctype="multipart/form-data">
  <label for="document">Chọn tài liệu</label>
  <input id="document" name="document" type="file">
  <button type="submit">Gửi tài liệu</button>
</form>
```

Nếu biểu mẫu gửi lỗi, máy chủ phải phân biệt **tệp đã được nhận thành công** với **tệp chưa được nhận**; không cam kết người dùng không phải tải lại khi thực tế không có tệp nào được lưu.

## 12. Lỗi mạng: có giữ được nội dung trước khi yêu cầu kết thúc không?

Một sự cố mạng khác với lỗi kiểm tra dữ liệu. Khi kết nối mất, trình duyệt có thể giữ trang hiện tại hoặc điều hướng tới trang lỗi, tùy cách yêu cầu được thực hiện và môi trường. Vì vậy không nên khẳng định mọi giá trị **luôn** được giữ khi gửi thất bại.

### 12.1. Với gửi form truyền thống

```html
<form action="/dang-ky" method="post">
  <label for="name">Họ tên</label>
  <input id="name" name="name" type="text" required>

  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Khi người dùng nhấn Gửi, trình duyệt có thể điều hướng tới phản hồi máy chủ hoặc trang lỗi mạng. Một số trình duyệt có khả năng **khôi phục giá trị biểu mẫu khi Back**, nhưng hành vi đó **không được bảo đảm trong mọi trường hợp**, đặc biệt với tệp, bí mật và trạng thái phiên.

Để giảm mất dữ liệu:

- Thiết kế xử lý lỗi ở máy chủ để trả lại form với dữ liệu khi yêu cầu đã đến máy chủ.
- Với quy trình dài, cân nhắc lưu nháp có kiểm soát.
- Tránh tự xóa các trường ngay lúc người dùng nhấn Gửi.
- Khi gửi thất bại, thông báo rõ hành động đã hoàn tất hay chưa; nếu không chắc, hãy **kiểm tra trạng thái giao dịch**.

### 12.2. Với gửi form bằng `fetch()`

Một ứng dụng có JavaScript có thể gửi bằng `fetch` và ở lại trang thay vì tải lại. Khi mạng lỗi, giá trị có thể **còn trong các điều khiển hiện tại** nếu ứng dụng không tự reset/unmount chúng.

Ví dụ rút gọn để minh họa:

```html
<form id="contact-form" action="/lien-he" method="post">
  <label for="contact-name">Họ tên</label>
  <input id="contact-name" name="name" required>

  <label for="contact-email">Email</label>
  <input id="contact-email" name="email" type="email" required>

  <button type="submit">Gửi liên hệ</button>
  <p id="status-message" role="status"></p>
</form>
```

```js
const form = document.querySelector("#contact-form");
const statusMessage = document.querySelector("#status-message");

if (form && statusMessage) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    statusMessage.textContent = "Đang gửi yêu cầu.";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form)
      });

      if (!response.ok) {
        statusMessage.textContent =
          "Chưa thể hoàn tất. Dữ liệu đang nhập vẫn ở trên trang. " +
          "Hãy xem thông báo lỗi và thử lại khi phù hợp.";
        return;
      }

      statusMessage.textContent =
        "Máy chủ đã phản hồi thành công. Kiểm tra kết quả giao dịch.";
      // Chỉ điều hướng hoặc xóa form sau khi đã xử lý
      // phản hồi thành công theo hợp đồng của ứng dụng.
    } catch (error) {
      statusMessage.textContent =
        "Không nhận được phản hồi từ máy chủ. " +
        "Dữ liệu trên trang vẫn được giữ; hãy kiểm tra trạng thái " +
        "trước khi gửi lại nếu đây là thao tác quan trọng.";
    }
  });
}
```

**Đây là mã minh họa, chưa phải triển khai hoàn chỉnh.** Nó không phân tích lỗi theo trường, không có chống gửi trùng và không có xử lý xác thực phiên/CSRF. Với hệ thống thực tế, cần:

- Đọc phản hồi lỗi có cấu trúc và gắn lỗi vào trường tương ứng.
- Tách lỗi mạng, lỗi xác thực, lỗi nghiệp vụ và lỗi máy chủ.
- Kiểm soát trạng thái nút gửi để tránh nhiều lần nhấn đồng thời nhưng **không xóa giá trị người dùng**.
- Dùng token chống gửi giả mạo theo kiến trúc khi cần.
- Trả thông tin trạng thái rõ ràng và có cách thử lại an toàn.

### 12.3. Không gọi `form.reset()` trước khi biết kết quả

Một cách làm nguy hiểm:

```js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  form.reset(); // Xóa/sửa giá trị trước khi biết yêu cầu thành công.
  sendData();
});
```

Nếu yêu cầu gửi thất bại, người dùng đã mất dữ liệu trên màn hình. Hãy giữ form cho tới khi **máy chủ xác nhận đã xử lý thành công**, hoặc duy trì bản nháp được bảo vệ với mục đích rõ ràng.

Cũng cần cẩn trọng khi framework **tháo rồi tạo lại** component form khi nhận lỗi: DOM mới có thể không mang trạng thái nhập trước đó nếu ứng dụng không quản lý và phục hồi dữ liệu.

## 13. Kiểm tra bằng HTML và JavaScript: hai lớp không thay thế nhau

### 13.1. HTML Constraint Validation

Ví dụ:

```html
<label for="register-email">Email</label>
<input
  id="register-email"
  name="email"
  type="email"
  required
  maxlength="254">

<button type="submit">Gửi</button>
```

Các ràng buộc cơ bản như `required` hoặc `type="email"` thường được trình duyệt xử lý mà không cần JavaScript tùy chỉnh.

Bạn có thể kiểm tra trạng thái:

```js
const email = document.querySelector("#register-email");

if (email) {
  console.log(email.checkValidity());
  console.log(email.validity.valueMissing);
  console.log(email.validity.typeMismatch);
}
```

Dù kết quả là `true`, máy chủ vẫn phải xác minh email có được phép sử dụng, dữ liệu có thuộc đúng người dùng và các điều kiện nghiệp vụ đang còn hợp lệ.

### 13.2. Gọi API gửi đúng cách

Nếu có mã JavaScript cần kích hoạt việc gửi và vẫn muốn quy trình kiểm tra thông thường:

```js
const form = document.querySelector("form");

if (form) {
  form.requestSubmit();
}
```

`requestSubmit()` hoạt động gần với việc kích hoạt nút gửi: thực hiện kiểm tra ràng buộc phù hợp và phát sự kiện `submit` khi được phép.

Ngược lại, gọi `form.submit()` trực tiếp **không kích hoạt kiểm tra ràng buộc tương tác thông thường và không phát sự kiện `submit` như cách người dùng nhấn nút**. Nếu dùng sai, ứng dụng có thể gửi dữ liệu ngoài dự kiến.

### 13.3. Không dùng `novalidate` chỉ để “ép lỗi lên server”

`novalidate` trên form hoặc `formnovalidate` trên nút gửi làm thay đổi việc kiểm tra ràng buộc tương tác của trình duyệt. Chúng có thể phù hợp với một hệ thống kiểm tra tùy chỉnh được thiết kế đầy đủ, nhưng không phải cách chữa lỗi mất dữ liệu.

Nếu ứng dụng dùng những thuộc tính đó, **máy chủ càng phải kiểm tra toàn bộ dữ liệu**. Trang vẫn cần thông báo lỗi dễ hiểu và giữ lại dữ liệu trong phản hồi thất bại.

## 14. Gửi thành công, gửi thất bại và tránh thao tác lặp

Đối với biểu mẫu chỉ gửi ý kiến, việc gửi lại có thể ít rủi ro hơn biểu mẫu thanh toán hay tạo đơn hàng. Nhưng trong mọi trường hợp, giao diện không nên khiến người dùng **không biết yêu cầu đã được xử lý hay chưa**.

### 14.1. Hành vi đúng sau khi thành công

Ví dụ:

```text
POST /dang-ky
  → Kiểm tra dữ liệu
  → Tạo bản ghi đăng ký thành công
  → HTTP 303 See Other
     Location: /dang-ky/thanh-cong

GET /dang-ky/thanh-cong
  → Hiển thị "Đăng ký đã hoàn tất"
  → Hiển thị mã tham chiếu không nhạy cảm nếu phù hợp
```

Trang xác nhận nên có tiêu đề, thông báo rõ và đường đi tiếp. PRG giúp Refresh sau thành công thường tải lại trang GET thay vì yêu cầu trình duyệt gửi lại POST.

### 14.2. Khi không chắc yêu cầu đã thành công

Giả sử người dùng nhấn thanh toán rồi mất mạng. Yêu cầu có thể đã đến máy chủ và được xử lý, dù trình duyệt không nhận phản hồi. Nút “Thử lại ngay” không có kiểm soát có thể tạo hành động trùng.

Ứng dụng nên có cách:

- Tra cứu trạng thái đơn/giao dịch dựa trên định danh phù hợp.
- Bảo vệ thao tác tạo mới quan trọng bằng cơ chế **idempotency** hoặc chống xử lý trùng theo thiết kế server.
- Thông báo trung thực “Chưa xác định được trạng thái”, không tự khẳng định “Chưa gửi”.
- Giữ dữ liệu người dùng ở mức an toàn cho tới khi có kết quả hoặc lối phục hồi rõ ràng.

**Giữ dữ liệu** và **chống gửi trùng** là hai vấn đề bổ trợ. Chỉ giữ input không giải quyết được việc thanh toán hai lần.

## 15. Quan hệ với khả năng tiếp cận và tránh nhập lại dư thừa

Giữ dữ liệu sau lỗi có giá trị với mọi người dùng, nhưng đặc biệt quan trọng khi việc nhập liệu tốn nhiều công sức.

### 15.1. Liên hệ các nguyên tắc WCAG

- **WCAG 2.2 SC 3.3.1 Error Identification (A):** khi phát hiện lỗi tự động, trường có lỗi phải được xác định và lỗi được mô tả bằng văn bản.
- **SC 3.3.2 Labels or Instructions (A):** trường cần có nhãn/hướng dẫn khi đòi người dùng nhập.
- **SC 3.3.3 Error Suggestion (AA):** khi biết cách sửa, nên đưa gợi ý phù hợp, trừ trường hợp ảnh hưởng đến bảo mật hoặc mục đích của nội dung.
- **SC 3.3.7 Redundant Entry (A):** trong cùng quy trình, khi thông tin đã được nhập hoặc được cung cấp cần dùng lại, nên điền sẵn hoặc cho chọn, với các ngoại lệ được xác định.

Không nên khẳng định “chỉ cần giữ `value` là trang tự động đạt WCAG”. Đánh giá còn phụ thuộc toàn bộ quy trình, thứ tự focus, khả năng hiểu thông báo và những tình huống dữ liệu khác.

### 15.2. Trả lỗi trên trang mới phải dễ nhận thấy

Một phản hồi máy chủ có thể giữ các input nhưng đặt thông báo lỗi ở cuối trang, ngoài vùng người dùng đang đọc. Khi đó người dùng thấy trang quay lại và có thể không biết có lỗi.

Một số thực hành hữu ích:

1. Đặt tóm tắt lỗi **gần đầu nội dung**.
2. Nêu số lỗi và tên trường bằng văn bản.
3. Gắn liên kết đến từng trường sai.
4. Có thông báo riêng cạnh trường hoặc nhóm lựa chọn.
5. Dùng `aria-invalid` cho trường thực sự đang lỗi và `aria-describedby` để nối thông báo.
6. Khi ứng dụng cập nhật lỗi mà **không tải lại trang**, thiết kế vùng thông báo/trạng thái và quản lý focus có chủ đích.
7. Kiểm tra bằng bàn phím, đọc màn hình và mức zoom lớn.

Không lạm dụng `role="alert"` trên toàn bộ nội dung form hoặc bật thông báo động quá thường xuyên; điều đó có thể khiến người dùng công nghệ hỗ trợ bị đọc lặp nhiều lần.

### 15.3. Khi lỗi chỉ ảnh hưởng một bước trong quy trình

Trong form nhiều bước, ví dụ chỉ bước “Chọn lịch học” sai, đừng bắt quay về bước “Thông tin liên hệ” với toàn bộ ô trống. Có thể giữ bản nháp giao dịch đã kiểm tra ở máy chủ và cho quay lại sửa từng bước.

Nhưng đừng giữ vô hạn dữ liệu nhạy cảm hoặc cho người dùng thấy bản nháp không thuộc quyền của họ. Chính sách phiên và quyền truy cập vẫn cần được thực thi.

## 16. Kiểm thử quy trình khôi phục dữ liệu

### 16.1. Ma trận tình huống

| Trường hợp | Điều cần thử | Kết quả mong đợi |
| --- | --- | --- |
| Bỏ trống trường bắt buộc | Nhấn gửi khi thiếu tên | Trình duyệt hoặc server báo thiếu; các trường còn lại không mất |
| Email sai cú pháp | Nhập giá trị không đúng kiểu email | Báo rõ định dạng; các trường khác được giữ |
| Email đã dùng | Dùng email đúng cú pháp nhưng trùng | Server báo lỗi nghiệp vụ, giữ các trường khác và giá trị email để sửa |
| Một lựa chọn hết hạn | Chọn ca vừa hết chỗ | Chọn lại ca, giữ thông tin liên hệ và ghi chú |
| Sai nhiều trường | Gửi cùng lúc hai lỗi | Có tóm tắt hoặc cách nhận diện từng lỗi; không buộc gõ lại toàn bộ |
| `textarea` nhiều dòng | Nhập văn bản có xuống dòng, dấu tiếng Việt | Phản hồi giữ nội dung và xuống dòng phù hợp |
| Radio/checkbox | Chọn một số mục, bỏ một số mục | Phản hồi phản ánh đúng trạng thái người dùng gửi |
| Tệp đính kèm | Tệp đã/chưa được upload thành công | Thông báo trung thực; chỉ cần chọn lại khi thật sự cần |
| Mật khẩu | Đăng ký lỗi trường khác | Không phản chiếu mật khẩu; giữ các dữ liệu không nhạy cảm |
| Mất mạng | Ngắt khi gửi | Có đường phục hồi hợp lý, không xóa form trước kết quả |
| Gửi lặp | Nhấn Gửi nhiều lần hoặc Refresh | Không tạo bản ghi/giao dịch quan trọng trùng |
| Tắt JavaScript | Gửi và nhận lỗi từ server | Form HTML vẫn có thể dùng khi kiến trúc hỗ trợ |
| Zoom và bàn phím | Tab qua lỗi, đi đến trường cần sửa | Dấu focus rõ; thông báo và dữ liệu dễ nhận biết |

### 16.2. Kiểm tra bằng DevTools

**Elements:**

- Giá trị đã được phục hồi có xuất hiện trong `value`, nội dung `textarea`, `selected` và `checked` không?
- Mỗi `label for` có trỏ đến `id` đúng không?
- `aria-describedby` có tham chiếu tới phần tử thông báo thật không?
- `aria-invalid="true"` có chỉ đặt lên trường đang lỗi không?

**Network:**

- Yêu cầu thực sự là `GET` hay `POST`?
- Khi lỗi kiểm tra nghiệp vụ, phản hồi là trang có lỗi hay chuyển hướng làm mất dữ liệu?
- Có phản hồi `422`/`400` hoặc mã trạng thái tương ứng theo hợp đồng ứng dụng không?
- Khi thành công, có chuyển đến trang xác nhận đúng không?
- Có thông tin nhạy cảm bị đưa vào URL hay log không?

**Console:**

- Có lỗi JavaScript khiến form không được gửi hoặc bị reset không?
- Nếu dùng `fetch`, khi phản hồi `ok=false` ứng dụng có giữ giá trị không?
- Có component bị tạo lại mất trạng thái sau khi nhận lỗi không?

### 16.3. Kiểm tra bằng bàn phím và công nghệ hỗ trợ

Quy trình thủ công:

1. Điền đầy đủ form bằng bàn phím.
2. Tạo một lỗi nghiệp vụ kiểm soát được bằng dữ liệu thử nghiệm.
3. Gửi và quan sát vị trí người dùng được đưa tới sau phản hồi.
4. Đọc tóm tắt lỗi, kích hoạt liên kết tới trường sai.
5. Sửa **chỉ** trường sai; kiểm tra các giá trị khác chưa đổi.
6. Gửi lại và xác nhận kết quả.
7. Thử trên màn hình hẹp, zoom lớn và với trình đọc màn hình nếu có.
8. Lặp lại với JavaScript tắt, nếu ứng dụng cam kết progressive enhancement.

Ghi nhận **hành vi thực tế**, không chỉ nói “DOM có thuộc tính `value` nên chắc dùng được”.

## 17. Các lỗi triển khai thường gặp

**“Máy chủ kiểm tra sai thì trả về trang form gốc là đủ.”** Chưa đủ. Nếu trang được dựng lại với trường trống, dữ liệu vừa nhập biến mất. Phải chuyển các giá trị có thể giữ và danh sách lỗi sang template phản hồi.

**“Chỉ cần JavaScript nhớ dữ liệu; server không cần trả lại giá trị.”** Rủi ro khi script lỗi, tải chậm hoặc trang tải lại. Với form truyền thống, máy chủ nên dựng lại form có dữ liệu; với ứng dụng client-side, phải có quản lý trạng thái và phục hồi phù hợp.

**“Khi có lỗi, cứ `form.reset()` để người dùng nhập sạch.”** Không. Điều này làm tăng gánh nặng và có thể khiến người dùng bỏ tác vụ.

**“Chỉ lưu lại giá trị các trường hợp lệ, xóa hết trường sai.”** Thường không cần. Giữ cả giá trị người dùng đã thử nhập ở trường lỗi **nếu an toàn và có thể biểu diễn**, để họ sửa nhanh. Với giá trị đã hết hiệu lực, giải thích riêng và cho chọn lại.

**“Dùng `value` trên `textarea` hoặc `select` để khôi phục.”** Không đúng cách khai báo HTML ban đầu. `textarea` dùng nội dung giữa thẻ; `select` dùng `selected` trên `option`.

**“Checkbox không được gửi thì mặc định cứ chọn lại như ban đầu.”** Sai với ý định người dùng bỏ chọn. Khi render lại, cần phản ánh trạng thái vừa gửi.

**“File input có thể tự điền đường dẫn lần trước.”** Không được. Trình duyệt không cho website tự gán tệp cục bộ vào file input; cần chiến lược upload tạm hoặc cho chọn lại.

**“Mật khẩu cũng là text, cứ giữ trong `value` để tiện.”** Không nên. Đừng xuất lại bí mật vào HTML hoặc lưu rõ trong bản nháp chỉ để giảm thao tác.

**“Trả `422` là trang sẽ tự khôi phục dữ liệu.”** Không. Mã trạng thái không thay cho HTML chứa dữ liệu hoặc trạng thái form được quản lý.

**“Redirect ngay sau lỗi thì trình duyệt sẽ tự nhớ form.”** Không bảo đảm. Nếu dùng redirect, cần cơ chế khôi phục có kiểm soát.

**“Có viền đỏ là người dùng hiểu lỗi.”** Không. Cần xác định trường và mô tả lỗi bằng văn bản, liên kết tới trường khi thích hợp.

**“Thành công thì có thể giữ nguyên form và để người dùng bấm lại.”** Nếu không có xác nhận rõ, có nguy cơ gửi trùng. Trang thành công nên nêu kết quả và có cơ chế chống thao tác lặp ở máy chủ khi cần.

**“Mất mạng nghĩa là máy chủ chắc chắn chưa nhận yêu cầu.”** Không chính xác. Một giao dịch có thể đã xử lý nhưng phản hồi không tới được trình duyệt.

## 18. Bài tập thực hành

### Bài 1: Khôi phục các trường một dòng

Một form nhập tên và email gửi lỗi vì email đã tồn tại. Dữ liệu gửi là:

```text
full_name = "Nguyễn Minh An"
email = "an@example.org"
```

Hãy viết HTML có `label` cho hai trường, giữ nguyên giá trị, đánh dấu lỗi ở email và đặt thông báo bằng chữ. Cho biết **trường nào cần sửa**.

### Bài 2: Phân biệt cách phục hồi giá trị

Điền vào bảng sau cách lưu dữ liệu để HTML hiển thị lại sau lỗi:

1. `input type="text"`.
2. `textarea` nhiều dòng.
3. `select` có ba lựa chọn.
4. Radio thuộc một nhóm.
5. Checkbox đã được người dùng bỏ chọn.
6. `input type="file"`.

Giải thích vì sao không thể dùng một thuộc tính `value` cho tất cả.

### Bài 3: Sửa mã làm mất dữ liệu

Mã JavaScript đang có:

```js
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  form.reset();

  try {
    await fetch(form.action, {
      method: "POST",
      body: new FormData(form)
    });
  } catch (error) {
    alert("Lỗi mạng");
  }
});
```

Hãy xác định **hai vấn đề lớn** liên quan đến dữ liệu gửi và khả năng phục hồi, sau đó mô tả cách tổ chức lại luồng.

### Bài 4: Chọn lại buổi học hết chỗ

Người dùng đã nhập họ tên, email, ghi chú và chọn ca sáng. Máy chủ báo ca sáng hết chỗ. Viết một đoạn `select` với ca chiều và ca tối, thông báo lỗi kèm ID để dùng trong `aria-describedby`. Giải thích dữ liệu nào phải giữ.

### Bài 5: Phục hồi checkbox và radio

Người dùng chọn “Trực tuyến”, không chọn “Nhận bản tin”. Viết nhóm radio và một checkbox sao cho khi form được dựng lại sau lỗi, những trạng thái ấy được thể hiện đúng.

### Bài 6: Bảo vệ dữ liệu nhạy cảm

Một form đăng ký có tên, email, mật khẩu và một tệp chứng minh. Máy chủ báo email trùng, nhưng tệp đã được tải lên tạm thành công.

Nêu dữ liệu nào nên giữ trên trang, dữ liệu nào không nên xuất lại bằng `value` và một cách để người dùng không phải chọn lại tệp khi thật sự đã lưu thành công.

### Bài 7: Chọn phản hồi HTTP hợp lý

Trình bày đường đi sau cho hai trường hợp:

- A: Máy chủ phát hiện một quy tắc nghiệp vụ không đạt.
- B: Máy chủ lưu đăng ký thành công.

Bạn sẽ trả form có lỗi hay redirect? Khi nào dùng PRG với `303`? Vì sao redirect sau lỗi mà không lưu trạng thái có thể mất dữ liệu?

### Bài 8: Đánh giá khả năng tiếp cận

Một trang trả lỗi có ba đặc điểm:

1. Chỉ có viền đỏ quanh `input`.
2. Không có tóm tắt hoặc đoạn thông báo lỗi.
3. Sau khi lỗi, tất cả trường trống.

Hãy nêu ít nhất bốn cải tiến, trong đó có **cả việc giữ dữ liệu lẫn cách thông báo lỗi**.

### Bài 9: Lỗi mạng và yêu cầu có thể đã xử lý

Người dùng nhấn “Xác nhận thanh toán”, sau đó mạng mất kết nối. Giao diện hiện “Chưa thanh toán, hãy bấm lại”. Vì sao thông báo này có thể sai? Bạn cần dữ liệu/trạng thái gì để cho thử lại an toàn? Việc giữ input giải quyết được phần nào và chưa giải quyết được điều gì?

### Bài 10: Kiểm thử toàn bộ luồng

Lập bảng kiểm thử ít nhất sáu trường hợp: sai email, lịch hết chỗ, ghi chú nhiều dòng, checkbox bỏ chọn, tệp đính kèm, tắt JavaScript. Với mỗi trường hợp, ghi kết quả mong đợi liên quan đến **giữ giá trị, thông báo lỗi và hành vi gửi lại**.

## 19. Đáp án tham khảo

### Đáp án bài 1

```html
<label for="name">Họ tên</label>
<input
  id="name"
  name="full_name"
  type="text"
  value="Nguyễn Minh An"
  required>

<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  value="an@example.org"
  required
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email này đã có tài khoản. Hãy đăng nhập hoặc nhập email khác.
</p>
```

Chỉ email gây lỗi nghiệp vụ. Người dùng có thể sửa email hoặc chuyển sang đăng nhập; tên vẫn được giữ.

### Đáp án bài 2

| Điều khiển | Cách phục hồi |
| --- | --- |
| Text input | `value="..."` |
| `textarea` | Văn bản nằm giữa `<textarea>` và `</textarea>` |
| `select` | `selected` trên `option` được chọn |
| Radio | `checked` trên radio tương ứng |
| Checkbox bỏ chọn | Không có `checked` trên checkbox đó |
| File input | Không được tự điền tệp cục bộ; cho chọn lại hoặc dùng tệp tạm đã lưu an toàn |

Mỗi loại điều khiển có cơ chế HTML khác nhau, không thể chỉ gắn `value` rồi coi trạng thái đã phục hồi.

### Đáp án bài 3

Thứ nhất, `form.reset()` chạy **trước** `new FormData(form)` nên dữ liệu gửi có thể trở về giá trị mặc định, **không phải dữ liệu người dùng vừa nhập**. Thứ hai, dữ liệu trên trang đã bị xóa/trở về mặc định trước khi biết gửi có thành công không.

Hướng sửa: đọc `FormData` từ form hiện tại, giữ form nguyên trong lúc gửi, kiểm tra `response.ok` và nội dung phản hồi; chỉ xóa form khi đã xử lý thành công và theo ý định UX. Nếu lỗi, hiển thị thông báo và giữ các trường để sửa/thử lại an toàn.

### Đáp án bài 4

```html
<label for="slot">Chọn buổi học mới</label>
<select
  id="slot"
  name="slot"
  required
  aria-invalid="true"
  aria-describedby="slot-error">
  <option value="">-- Chọn buổi còn chỗ --</option>
  <option value="afternoon">Ca chiều</option>
  <option value="evening">Ca tối</option>
</select>

<p id="slot-error">
  Ca sáng đã hết chỗ. Vui lòng chọn ca chiều hoặc ca tối.
</p>
```

Giữ tên, email, ghi chú và các lựa chọn khác còn hợp lệ. Không tự xác nhận một ca khác thay người dùng.

### Đáp án bài 5

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label>
    <input type="radio" name="mode"
           value="online" checked>
    Trực tuyến
  </label>
  <label>
    <input type="radio" name="mode"
           value="offline">
    Trực tiếp
  </label>
</fieldset>

<label>
  <input type="checkbox" name="newsletter" value="yes">
  Nhận bản tin
</label>
```

Không được tự chọn lại checkbox bản tin chỉ vì mặc định ở lần hiển thị đầu nó được bật.

### Đáp án bài 6

Giữ tên và email bằng cách hiển thị lại an toàn; **không điền lại mật khẩu** trong HTML. Không gán đường dẫn cục bộ vào `input type="file"`. Nếu tệp thực sự đã tải lên và qua các bước xử lý an toàn, có thể giữ bản tạm ở máy chủ, gắn với đúng giao dịch và hiển thị tên tệp để người dùng biết vẫn còn; cho thay tệp nếu muốn. Nếu tệp chưa được lưu, thông báo cần chọn lại một cách trung thực.

### Đáp án bài 7

- **A:** kiểm tra lỗi nghiệp vụ → render lại form với giá trị và thông báo lỗi (ví dụ phản hồi `422`, nếu phù hợp hợp đồng API). Nếu redirect, phải có cơ chế lưu/truy xuất bản nháp và lỗi.
- **B:** lưu thành công → trả `303 See Other` đến trang xác nhận → trình duyệt GET trang kết quả. Đây là luồng PRG phổ biến để giảm việc POST lại khi Refresh.

Mã HTTP không tự khôi phục form; phải có dữ liệu và quá trình render đúng.

### Đáp án bài 8

Các cải tiến:

1. Giữ giá trị đã nhập ở từng điều khiển phù hợp.
2. Thêm thông báo lỗi bằng **văn bản**, xác định trường có lỗi.
3. Thêm tóm tắt lỗi gần đầu trang kèm liên kết đến trường.
4. Gắn `aria-invalid="true"` khi có lỗi thực và `aria-describedby` đến thông báo tương ứng.
5. Giữ dấu focus, kiểm tra Tab/Shift+Tab và độ tương phản.
6. Cung cấp gợi ý cách sửa nếu đã biết.
7. Không đặt lỗi lên các trường còn hợp lệ.

### Đáp án bài 9

Mất kết nối không chứng minh máy chủ chưa xử lý yêu cầu. Thanh toán có thể đã được ghi nhận nhưng phản hồi không tới. Ứng dụng cần cơ chế tra cứu trạng thái và bảo vệ chống giao dịch trùng, ví dụ idempotency key do server kiểm tra theo nghiệp vụ. Giữ dữ liệu giúp người dùng không phải điền lại, nhưng **không tự chứng minh đã thanh toán hoặc ngăn trả tiền hai lần**.

### Đáp án bài 10

Bảng kiểm thử tham khảo:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Email đã dùng | Giữ tên/email, báo email trùng và hướng dẫn sửa/đăng nhập |
| Ca học hết chỗ | Giữ tên/email/ghi chú, yêu cầu chọn ca khác, kiểm tra lại khi gửi |
| Ghi chú nhiều dòng | Giữ nguyên nội dung và xuống dòng trong `textarea` |
| Bỏ chọn bản tin | Checkbox vẫn **bỏ chọn**, không quay về mặc định |
| Tệp đã nhận thành công | Thông báo tệp tạm đã được nhận và có kiểm soát; không yêu cầu tải lại vô lý |
| Tắt JavaScript | Form HTML và phản hồi lỗi ở máy chủ vẫn có đường sử dụng, nếu kiến trúc hỗ trợ |
| Mật khẩu | Không xuất lại bí mật, giữ các trường không nhạy cảm |
| Lỗi mạng | Không tự reset form; nêu trạng thái chưa xác định và đường phục hồi phù hợp |

Khi kiểm thử, ghi rõ trình duyệt, thiết bị và phiên bản ứng dụng; không chỉ đánh dấu “đạt” dựa trên việc thấy các thuộc tính trong DOM.

## 20. Checklist trước khi xuất bản

1. **Phân loại lỗi:** trình duyệt chặn vì constraint, máy chủ từ chối, lỗi mạng hay thành công?
2. **Giữ dữ liệu:** sau lỗi, tên, email, ghi chú và lựa chọn còn hợp lệ có được phục hồi?
3. **Trường sai:** giá trị người dùng đã thử nhập có được giữ khi an toàn để sửa?
4. **Đúng HTML:** `input value`, nội dung `textarea`, `option selected` và `checked` có được dùng đúng?
5. **Tóm tắt lỗi:** có heading và văn bản mô tả các vấn đề cần sửa gần đầu form?
6. **Liên kết lỗi:** `href="#id"` có tới đúng trường gây lỗi?
7. **Nhãn:** mỗi điều khiển có `label`/`legend` rõ ràng?
8. **ARIA:** chỉ trường thực sự lỗi có `aria-invalid`; `aria-describedby` trỏ tới thông báo đúng?
9. **Không chỉ màu:** người dùng không phân biệt màu vẫn biết phải sửa gì?
10. **Không tự đổi ý người dùng:** checkbox/radio và lựa chọn hợp lệ có giữ đúng; lựa chọn hết hạn có được giải thích?
11. **Escape:** dữ liệu người dùng hiển thị trong HTML có được mã hóa an toàn theo ngữ cảnh?
12. **Không giữ bí mật:** không phản chiếu mật khẩu/token hoặc mã nhạy cảm vào HTML?
13. **Upload:** không cố điền sẵn `file input`; có chiến lược tải lại hoặc giữ tệp tạm an toàn?
14. **Máy chủ:** dữ liệu luôn được kiểm tra lại, không tin client/hidden field?
15. **Lỗi mạng:** không reset form trước kết quả, có đường thử lại/kiểm tra trạng thái?
16. **Gửi trùng:** thao tác quan trọng có cơ chế chống xử lý lặp?
17. **Thành công:** có trang xác nhận rõ, dùng PRG khi thích hợp?
18. **Progressive enhancement:** khi JavaScript/CSS lỗi, HTML cơ bản và form vẫn hữu ích?
19. **Thiết bị hỗ trợ:** đã thử bàn phím, mức zoom lớn, màn hình nhỏ và trình đọc màn hình khi có thể?
20. **Kiểm thử lại:** đã xác minh nhiều lỗi cùng lúc, một lựa chọn hết hạn, dữ liệu nhiều dòng và quay lại sửa?

## 21. Tài liệu tham khảo

- **W3C WAI — Understanding WCAG 2.2 SC 3.3.1 Error Identification:** https://www.w3.org/WAI/WCAG22/Understanding/error-identification
- **W3C — Web Content Accessibility Guidelines (WCAG) 2.2:** https://www.w3.org/TR/WCAG22/
- **MDN — Using HTML form validation and the Constraint Validation API:** https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation

Những tài liệu này cung cấp ngữ cảnh về xác định lỗi, gợi ý sửa và cơ chế kiểm tra của trình duyệt. Khi triển khai sản phẩm, vẫn cần đối chiếu quy định, chính sách dữ liệu và hành vi của các trình duyệt/công nghệ hỗ trợ được sử dụng thực tế.

**Ghi nhớ:** Khi một biểu mẫu gửi thất bại, người dùng nên **sửa vấn đề**, không phải **làm lại công việc đã hoàn thành**. Giữ các giá trị còn hợp lệ, mô tả lỗi bằng văn bản, phục hồi lựa chọn đúng theo ý định và bảo vệ các trường nhạy cảm. Kết hợp HTML ngữ nghĩa, render lại form an toàn ở máy chủ và giao diện phản hồi có thể dùng bằng bàn phím sẽ giúp quá trình gửi biểu mẫu đáng tin cậy hơn, kể cả khi mạng chậm hoặc JavaScript gặp lỗi.
