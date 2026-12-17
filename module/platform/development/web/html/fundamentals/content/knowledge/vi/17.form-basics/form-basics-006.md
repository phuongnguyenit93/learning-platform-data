# `<fieldset>`, `<legend>` và nhóm các lựa chọn có quan hệ

Một biểu mẫu đăng ký khóa học có thể hỏi “Bạn muốn học theo hình thức nào?” rồi đưa ra ba lựa chọn “Trực tuyến”, “Trực tiếp” và “Kết hợp”. Nếu mỗi nút radio chỉ có nhãn riêng, người dùng vẫn nhìn thấy các đáp án, nhưng có thể không biết **câu hỏi chung** mà cả ba đang trả lời khi di chuyển bằng trình đọc màn hình. HTML cung cấp `<fieldset>` và `<legend>` để tạo một **nhóm điều khiển có quan hệ** và đặt tên cho nhóm đó.

Hai phần tử này thuộc kiến thức **Nền tảng biểu mẫu** trong module **WEB_HTML**. Chúng giúp tài liệu đúng ngữ nghĩa, dễ tiếp cận và hoạt động nhờ cơ chế biểu mẫu tích hợp của trình duyệt. Bài học tập trung vào cách nhóm lựa chọn, tạo nhãn, xử lý giá trị gửi đi và tránh những lỗi khiến biểu mẫu khó hiểu khi CSS, JavaScript hoặc mạng tải chậm.

Sau bài học, bạn có thể:

1. Giải thích vai trò của `<fieldset>` và `<legend>` trong một `<form>`.
2. Nhóm radio hoặc checkbox theo **một câu hỏi chung** mà không nhầm nhóm ngữ nghĩa với nhóm dữ liệu.
3. Kết hợp `<label>`, `id`, `name` và `value` để người dùng chọn và gửi dữ liệu chính xác.
4. Dùng `required` và `disabled` đúng với hành vi của từng điều khiển.
5. Tạo biểu mẫu có mô tả bổ sung, thông báo lỗi và cấu trúc thân thiện với bàn phím/công nghệ hỗ trợ.
6. Kiểm tra dữ liệu bằng `FormData` và giữ chức năng HTML cơ bản khi JavaScript không chạy.

## 1. Vì sao cần nhóm các lựa chọn?

Giả sử có ba nút radio nằm liên tiếp:

```html
<label><input type="radio" name="hinh-thuc" value="online"> Trực tuyến</label>
<label><input type="radio" name="hinh-thuc" value="offline"> Trực tiếp</label>
<label><input type="radio" name="hinh-thuc" value="hybrid"> Kết hợp</label>
```

Mỗi lựa chọn có tên riêng, và cả ba cùng `name` nên hoạt động như một nhóm radio. Nhưng mã này **chưa thể hiện rõ tên của nhóm** là “Hình thức học” bằng phần tử biểu mẫu có ngữ nghĩa.

Một cách đầy đủ hơn:

```html
<fieldset>
  <legend>Bạn muốn học theo hình thức nào?</legend>

  <label>
    <input type="radio" name="hinh-thuc" value="online">
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="hinh-thuc" value="offline">
    Trực tiếp
  </label>

  <label>
    <input type="radio" name="hinh-thuc" value="hybrid">
    Kết hợp
  </label>
</fieldset>
```

Trong ví dụ này:

- `<fieldset>` xác định **phạm vi nhóm điều khiển** có quan hệ.
- `<legend>` xác định **câu hỏi hoặc tên chung** của nhóm.
- `<label>` mô tả **từng lựa chọn cụ thể**.
- `name="hinh-thuc"` làm các nút radio thuộc cùng một nhóm chọn một, theo các quy tắc của biểu mẫu.
- `value` là giá trị của lựa chọn được gửi khi biểu mẫu được submit thành công.

Điểm cốt lõi: **`<legend>` không thay thế `<label>`**, và `<fieldset>` không thay thế các quy tắc nhóm radio dựa trên `name`.

## 2. Cú pháp và vị trí trong HTML

Cấu trúc cơ bản:

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Thông tin cần chọn</legend>

    <!-- Các điều khiển liên quan -->
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
```

`<fieldset>` là phần tử có thẻ mở và thẻ đóng, có thể chứa nhiều thành phần biểu mẫu và nội dung giải thích phù hợp. `<legend>` là **chú thích/tên của nhóm**, thường được đặt làm phần tử con đầu tiên của `<fieldset>`; đây là vị trí đúng để xác định tên nhóm bằng HTML.

Ví dụ trang hoàn chỉnh:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký lớp HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký lớp HTML cơ bản</h1>
    <p>Chọn một hình thức học phù hợp.</p>

    <form action="/dang-ky" method="post">
      <fieldset>
        <legend>Hình thức học</legend>

        <div>
          <input id="hoc-online" type="radio"
                 name="hinh-thuc" value="online" required>
          <label for="hoc-online">Trực tuyến</label>
        </div>

        <div>
          <input id="hoc-offline" type="radio"
                 name="hinh-thuc" value="offline">
          <label for="hoc-offline">Trực tiếp</label>
        </div>

        <div>
          <input id="hoc-hybrid" type="radio"
                 name="hinh-thuc" value="hybrid">
          <label for="hoc-hybrid">Kết hợp</label>
        </div>
      </fieldset>

      <button type="submit">Đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Nếu máy chủ `/dang-ky` tồn tại và xử lý POST, biểu mẫu có thể gửi bằng HTML thuần. Bản thân `<fieldset>` và `<legend>` **không yêu cầu JavaScript** để hoạt động.

## 3. Ba cấp tên gọi: form, nhóm và từng điều khiển

Trong biểu mẫu có nhiều lựa chọn, có ba lớp thông tin khác nhau:

| Cấp | Phần tử thường dùng | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| Toàn biểu mẫu | `<h1>`, `<h2>` hoặc tên khu vực có ý nghĩa | “Đăng ký lớp HTML” | Giúp biết mục tiêu chung của biểu mẫu. |
| Nhóm điều khiển | `<fieldset>` + `<legend>` | “Bạn muốn học theo hình thức nào?” | Diễn đạt câu hỏi chung. |
| Mỗi điều khiển | `<label>` | “Trực tuyến” | Diễn đạt lựa chọn hoặc trường cụ thể. |

Ví dụ:

```html
<h1>Đăng ký khóa học</h1>

<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Bạn muốn nhận tài liệu theo cách nào?</legend>

    <label>
      <input type="radio" name="kenh-nhan" value="email">
      Qua email
    </label>

    <label>
      <input type="radio" name="kenh-nhan" value="website">
      Trên website
    </label>
  </fieldset>

  <button type="submit">Xác nhận</button>
</form>
```

Nếu bỏ `<legend>`, người dùng nghe một lựa chọn “Qua email” riêng lẻ có thể khó biết nó thuộc câu hỏi nào. Nếu bỏ `<label>`, người dùng có thể không biết tên của từng điều khiển hoặc không thể nhấp vào chữ để chọn.

Một `<legend>` tốt thường là **câu hỏi ngắn, rõ ràng** hoặc **tên nhóm tự đủ nghĩa**. Tránh các tên như “Tùy chọn”, “Khác” nếu chúng không phân biệt được nhóm với các phần khác của biểu mẫu.

## 4. `<label>` cho từng lựa chọn: hai cách liên kết hợp lệ

Một `<label>` có thể kết hợp với input qua `for`/`id` hoặc bằng cách bao trực tiếp điều khiển.

**Cách 1: Liên kết tường minh qua `for` và `id`**

```html
<input id="ca-sang" type="radio" name="ca-hoc" value="sang">
<label for="ca-sang">Buổi sáng</label>
```

Giá trị của `for` phải khớp `id` của điều khiển. `id` là định danh duy nhất trong toàn tài liệu HTML.

**Cách 2: Bọc điều khiển trong `<label>`**

```html
<label>
  <input type="radio" name="ca-hoc" value="chieu">
  Buổi chiều
</label>
```

Cả hai đều cho phép người dùng thường có thể nhấp vào **phần chữ nhãn** để chọn radio, thay vì buộc nhấp vào vòng tròn nhỏ.

Khi dùng một nhóm lựa chọn, đừng gán cùng một `id` cho các input khác nhau:

```html
<!-- Không đúng: id bị trùng -->
<input id="ca-hoc" type="radio" name="ca-hoc" value="sang">
<input id="ca-hoc" type="radio" name="ca-hoc" value="chieu">
```

Hãy cho mỗi input một `id` riêng, nhưng giữ cùng `name` nếu chúng thuộc **cùng nhóm radio**.

## 5. Nhóm radio: `name` mới quyết định chọn một

Các input có `type="radio"` thuộc cùng nhóm khi chúng chia sẻ một `name` không rỗng, cùng form owner (nếu có) và cùng ngữ cảnh nhóm phù hợp theo quy tắc HTML. Khi người dùng chọn một radio, radio khác trong cùng nhóm được bỏ chọn.

```html
<fieldset>
  <legend>Chọn một cấp độ HTML</legend>

  <label>
    <input type="radio" name="cap-do" value="co-ban">
    Cơ bản
  </label>

  <label>
    <input type="radio" name="cap-do" value="trung-cap">
    Trung cấp
  </label>

  <label>
    <input type="radio" name="cap-do" value="nang-cao">
    Nâng cao
  </label>
</fieldset>
```

Ở ví dụ này, chỉ một giá trị `cap-do` có thể được chọn tại một thời điểm. Nhưng chú ý hai khái niệm:

- **Nhóm ngữ nghĩa**: `<fieldset>` với `<legend>`.
- **Nhóm radio có tính loại trừ**: các nút radio có cùng `name` theo quy tắc nhóm của biểu mẫu.

`<fieldset>` **không tự biến mọi radio bên trong thành một nhóm chọn một**. Ngược lại, radio dùng cùng `name` có thể xung đột dù nằm trong **hai fieldset khác nhau**.

### Sai lầm: hai câu hỏi khác nhau nhưng trùng `name`

```html
<!-- Sai ý định: hai câu hỏi dùng cùng name -->
<fieldset>
  <legend>Hình thức học</legend>
  <label><input type="radio" name="chon" value="online"> Trực tuyến</label>
  <label><input type="radio" name="chon" value="offline"> Trực tiếp</label>
</fieldset>

<fieldset>
  <legend>Thời gian học</legend>
  <label><input type="radio" name="chon" value="sang"> Sáng</label>
  <label><input type="radio" name="chon" value="toi"> Tối</label>
</fieldset>
```

Nếu cùng thuộc một biểu mẫu, hai nhóm trên có thể hoạt động như **một nhóm radio duy nhất** do `name="chon"` trùng nhau. Người dùng chọn “Sáng” có thể làm mất lựa chọn “Trực tuyến”.

Sửa bằng tên dữ liệu khác nhau:

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label><input type="radio" name="hinh-thuc" value="online"> Trực tuyến</label>
  <label><input type="radio" name="hinh-thuc" value="offline"> Trực tiếp</label>
</fieldset>

<fieldset>
  <legend>Thời gian học</legend>
  <label><input type="radio" name="thoi-gian" value="sang"> Sáng</label>
  <label><input type="radio" name="thoi-gian" value="toi"> Tối</label>
</fieldset>
```

Tên `hinh-thuc` và `thoi-gian` khác nhau để các câu hỏi độc lập. Đây là một lỗi quan trọng phải kiểm tra khi thiết kế biểu mẫu gồm nhiều nhóm lựa chọn.

## 6. `value`, `checked` và dữ liệu được gửi

Với radio, thuộc tính `value` định nghĩa **giá trị được gửi** nếu lựa chọn đó được chọn:

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label>
    <input type="radio"
           name="hinh-thuc"
           value="online"
           checked>
    Trực tuyến
  </label>
  <label>
    <input type="radio"
           name="hinh-thuc"
           value="offline">
    Trực tiếp
  </label>
</fieldset>
```

Trong ví dụ:

- `name="hinh-thuc"` là tên trường dữ liệu.
- `value="online"` là dữ liệu gửi cho lựa chọn “Trực tuyến”.
- `checked` đặt lựa chọn mặc định khi tài liệu được khởi tạo.
- Nếu người dùng chọn “Trực tiếp”, giá trị gửi thay thành `offline`.
- Nếu không có radio nào được chọn và không có ràng buộc bắt buộc, nhóm radio **không gửi cặp tên–giá trị** tương ứng.

Giá trị của `value` không bắt buộc giống văn bản nhãn hiển thị. Ví dụ nhãn tiếng Việt “Trực tuyến” có thể tương ứng giá trị ổn định `online` trong dữ liệu máy chủ.

**Không quên `value`.** Radio hoặc checkbox không khai báo `value` thường có giá trị gửi mặc định là `on`, có thể không đủ để máy chủ biết người dùng đã chọn phương án nào nếu cần phân biệt nhiều lựa chọn.

### Có nên đặt `checked` mặc định?

Có thể, nhưng cần cân nhắc. Nếu câu hỏi quan trọng hoặc liên quan chấp thuận điều khoản, **không nên tự chọn sẵn thay người dùng** chỉ để tăng tỷ lệ hoàn tất biểu mẫu. Với các lựa chọn mang tính tiện ích và đã có mặc định hợp lý, `checked` có thể giúp giảm thao tác.

Trong nhóm radio, chỉ nên khai báo **một** radio được chọn mặc định. Đặt nhiều `checked` trên cùng nhóm khiến kết quả cuối phụ thuộc cách trình duyệt thực hiện quy tắc nhóm, khó dự đoán ý định tác giả.

## 7. Nhóm checkbox: nhiều lựa chọn có thể cùng đúng

Checkbox thường diễn đạt “chọn tất cả mục phù hợp”, khác với radio “chọn một”.

```html
<fieldset>
  <legend>Bạn muốn nhận những loại tài liệu nào?</legend>

  <label>
    <input type="checkbox" name="tai-lieu" value="slide">
    Slide bài giảng
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="bai-tap">
    Bài tập thực hành
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="video">
    Video hướng dẫn
  </label>
</fieldset>
```

Các checkbox **không loại trừ nhau**. Người dùng có thể chọn slide và bài tập cùng lúc. `<fieldset>` và `<legend>` giúp nhận biết đây là một câu hỏi chung.

Ở đây, nhiều checkbox dùng cùng `name="tai-lieu"` để tạo nhiều giá trị cho một khóa dữ liệu. Khi cả slide và bài tập được chọn, dữ liệu biểu mẫu có thể chứa:

```text
tai-lieu=slide
tai-lieu=bai-tap
```

Máy chủ hoặc ứng dụng phải xử lý trường có thể nhận **nhiều giá trị**. Tùy hệ thống backend, một quy ước đặt tên khác như `tai-lieu[]` cũng có thể được sử dụng, nhưng dấu ngoặc vuông **không phải tính năng bắt buộc của HTML**; đó là quy ước mà một số framework/ứng dụng dùng để diễn giải mảng.

Nếu không chọn checkbox nào, các checkbox không được chọn **không gửi giá trị**. Đừng hiểu việc thiếu khóa `tai-lieu` là người dùng đã gửi một chuỗi rỗng, hoặc là một câu trả lời xác nhận rõ ràng “Không”.

### Không phải mọi checkbox cần chung `name`

Trong biểu mẫu có các câu hỏi độc lập, dùng tên riêng:

```html
<fieldset>
  <legend>Tùy chọn liên lạc</legend>

  <label>
    <input type="checkbox"
           name="nhan-email"
           value="yes">
    Nhận cập nhật qua email
  </label>

  <label>
    <input type="checkbox"
           name="nhan-sms"
           value="yes">
    Nhận cập nhật qua SMS
  </label>
</fieldset>
```

Mỗi checkbox là một trường Boolean độc lập. Việc dùng cùng `<fieldset>` không bắt chúng phải có chung tên dữ liệu.

## 8. `required` với radio và checkbox

`required` là một ràng buộc kiểm tra tích hợp của trình duyệt, nhưng **hiệu quả với radio và checkbox khác nhau**.

### Radio: yêu cầu chọn ít nhất một phương án trong nhóm

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Hình thức học (bắt buộc)</legend>

    <label>
      <input type="radio" name="hinh-thuc"
             value="online" required>
      Trực tuyến
    </label>

    <label>
      <input type="radio" name="hinh-thuc"
             value="offline">
      Trực tiếp
    </label>
  </fieldset>

  <button type="submit">Tiếp tục</button>
</form>
```

Với các radio cùng nhóm, chỉ cần có radio mang `required` để ràng buộc nhóm cần có một lựa chọn (theo quy tắc kiểm tra biểu mẫu). Để mã dễ bảo trì, nhóm bắt buộc thường nên thể hiện yêu cầu một cách **nhất quán**, chẳng hạn khai báo `required` trên mọi radio thuộc nhóm.

```html
<fieldset>
  <legend>Hình thức học (bắt buộc)</legend>

  <label><input type="radio" name="hinh-thuc" value="online" required> Trực tuyến</label>
  <label><input type="radio" name="hinh-thuc" value="offline" required> Trực tiếp</label>
</fieldset>
```

Nhãn “(bắt buộc)” giúp người dùng **biết trước ràng buộc**; thuộc tính `required` mới kích hoạt kiểm tra tích hợp.

### Checkbox: `required` áp dụng cho từng checkbox

```html
<fieldset>
  <legend>Tài liệu muốn nhận</legend>

  <label>
    <input type="checkbox" name="slide" value="yes" required>
    Nhận slide (bắt buộc)
  </label>

  <label>
    <input type="checkbox" name="video" value="yes">
    Nhận video (tùy chọn)
  </label>
</fieldset>
```

Ví dụ này **bắt buộc chọn slide**, chứ không phải chỉ cần chọn một trong hai checkbox. Nếu gắn `required` lên mọi checkbox, người dùng phải chọn **tất cả** những checkbox đó.

HTML không có một thuộc tính `required` đặt trên `<fieldset>` để nói “chọn ít nhất hai trong năm checkbox”. Với điều kiện đếm số chọn, phải thiết kế kiểm tra bổ sung khi cần và **xác thực lại phía máy chủ**, đồng thời cung cấp lỗi dễ hiểu.

### Một lưu ý quan trọng về phía máy chủ

Kiểm tra do trình duyệt cung cấp giúp người dùng phát hiện thiếu thông tin sớm, **không bảo vệ được dữ liệu đầu vào tuyệt đối**. Người dùng có thể gửi yêu cầu không qua giao diện HTML. Backend vẫn phải xác thực tên trường, giá trị hợp lệ, điều kiện bắt buộc và quy tắc kinh doanh.

## 9. `disabled` trên `<fieldset>`: tắt cả nhóm

Khi một khu vực chưa thể sử dụng, có thể thêm thuộc tính Boolean `disabled` trên `<fieldset>`:

```html
<fieldset disabled>
  <legend>Tùy chọn nâng cao (chưa khả dụng)</legend>

  <label for="mo-rong">Chọn gói mở rộng</label>
  <select id="mo-rong" name="mo-rong">
    <option value="basic">Cơ bản</option>
    <option value="pro">Nâng cao</option>
  </select>
</fieldset>
```

Theo quy tắc HTML, nhiều điều khiển biểu mẫu là hậu duệ của fieldset bị vô hiệu hóa sẽ **không còn tương tác, không tham gia kiểm tra ràng buộc và không được gửi như các điều khiển thành công** khi submit.

Điểm khác biệt:

| Trạng thái | Người dùng thường có thể nhập/chọn? | Tham gia gửi biểu mẫu? | Ghi chú |
| --- | --- | --- | --- |
| Điều khiển bình thường | Có | Có, nếu đáp ứng điều kiện gửi | Ví dụ radio được chọn hoặc input có tên. |
| Điều khiển `disabled` | Không | Không | Không phải cách để lưu giá trị bắt buộc ở phía máy chủ. |
| Điều khiển `readonly` hỗ trợ thuộc tính này | Không chỉnh sửa giá trị | Thường vẫn gửi | `readonly` không hoạt động giống nhau trên mọi loại input; radio/checkbox không hỗ trợ cách dùng này. |

**Ngoại lệ tinh tế:** Các điều khiển nằm bên trong **`<legend>` đầu tiên** của fieldset bị `disabled` không nhất thiết bị vô hiệu hóa bởi chính fieldset đó. Quy tắc này có thể dùng cho thiết kế nút bật/tắt một nhóm, nhưng cần hiểu rõ cấu trúc và kiểm tra hành vi.

Ví dụ minh họa ngoại lệ:

```html
<fieldset disabled>
  <legend>
    Tùy chọn bổ sung
    <label>
      <input type="checkbox" name="bat-tuy-chon" value="yes">
      Kích hoạt nhóm
    </label>
  </legend>

  <label>
    <input type="checkbox" name="tai-lieu-phu" value="yes">
    Nhận tài liệu bổ sung
  </label>
</fieldset>
```

Checkbox trong `<legend>` đầu tiên không bị vô hiệu hóa bởi fieldset trong ví dụ; checkbox bên dưới bị vô hiệu hóa. **Đoạn minh họa không tự bật fieldset khi nhấn checkbox**. Muốn chuyển trạng thái cần logic ứng dụng phù hợp, đồng thời giữ giao diện và dữ liệu dễ hiểu khi script không chạy.

Nếu điều kiện “không khả dụng” chỉ mang tính tạm thời, hãy giải thích bằng chữ thay vì chỉ làm mờ màu, để người dùng biết vì sao nhóm không dùng được.

## 10. Fieldset cho nhiều nhóm độc lập trong cùng biểu mẫu

Một biểu mẫu có thể có nhiều fieldset, mỗi fieldset hỏi một chủ đề riêng.

```html
<form action="/dang-ky" method="post">
  <h1>Chọn lịch học HTML</h1>

  <fieldset>
    <legend>Hình thức học (chọn một)</legend>

    <label>
      <input type="radio" name="hinh-thuc"
             value="online" required>
      Trực tuyến
    </label>

    <label>
      <input type="radio" name="hinh-thuc"
             value="offline" required>
      Trực tiếp
    </label>
  </fieldset>

  <fieldset>
    <legend>Ca học mong muốn (chọn một)</legend>

    <label>
      <input type="radio" name="ca-hoc"
             value="sang" required>
      Buổi sáng
    </label>

    <label>
      <input type="radio" name="ca-hoc"
             value="toi" required>
      Buổi tối
    </label>
  </fieldset>

  <fieldset>
    <legend>Tài liệu bổ trợ (có thể chọn nhiều)</legend>

    <label>
      <input type="checkbox" name="tai-lieu"
             value="slide">
      Slide
    </label>

    <label>
      <input type="checkbox" name="tai-lieu"
             value="bai-tap">
      Bài tập
    </label>
  </fieldset>

  <button type="submit">Gửi lựa chọn</button>
</form>
```

Mỗi `<legend>` chỉ ra điều kiện chọn “một” hoặc “nhiều” để người dùng hiểu hành vi trước khi thao tác. Hai nhóm radio dùng **tên khác nhau**; nhóm checkbox có thể gửi nhiều giá trị cùng tên.

Dữ liệu giả định người dùng chọn “Trực tuyến”, “Buổi tối”, cả hai tài liệu:

```text
hinh-thuc=online
ca-hoc=toi
tai-lieu=slide
tai-lieu=bai-tap
```

Bản thân fieldset **không tạo một trường dữ liệu có tên riêng**. Chỉ những điều khiển có `name` hợp lệ và thỏa điều kiện tham gia gửi mới góp vào dữ liệu biểu mẫu. `<legend>` là tên nhóm cho con người, không phải khóa dữ liệu submit.

## 11. Có nên dùng fieldset cho nhóm trường văn bản?

Có. `<fieldset>` không chỉ dành cho radio hoặc checkbox. Khi nhiều trường cùng mô tả một **phần thông tin có quan hệ**, fieldset có thể giúp người dùng hiểu cấu trúc.

Ví dụ địa chỉ liên hệ:

```html
<fieldset>
  <legend>Địa chỉ liên hệ</legend>

  <div>
    <label for="dia-chi">Đường và số nhà</label>
    <input id="dia-chi" name="dia-chi" autocomplete="street-address">
  </div>

  <div>
    <label for="thanh-pho">Tỉnh hoặc thành phố</label>
    <input id="thanh-pho" name="thanh-pho"
           autocomplete="address-level1">
  </div>

  <div>
    <label for="ma-buu-chinh">Mã bưu chính (nếu có)</label>
    <input id="ma-buu-chinh" name="ma-buu-chinh"
           autocomplete="postal-code">
  </div>
</fieldset>
```

Điều khác biệt:

- `<legend>` là tên của **cả nhóm địa chỉ**.
- Mỗi `<label>` vẫn cần thiết để đặt tên cho **trường riêng**.
- `autocomplete` gợi ý loại thông tin cho trình duyệt; không liên quan trực tiếp đến cơ chế đặt tên nhóm.

Không cần bọc **mọi input đơn lẻ** vào một fieldset riêng, vì điều đó tạo cấu trúc và thông báo không cần thiết. Chỉ nhóm khi nhiều điều khiển thực sự cần một câu hỏi hoặc mối quan hệ chung.

## 12. Mô tả bổ sung và thông báo lỗi cho nhóm

Một nhóm đôi khi cần thông tin vượt quá tên ngắn trong legend, ví dụ “Chọn tối đa hai tài liệu” hoặc “Bạn phải chọn ít nhất một hình thức học”.

Có thể đặt mô tả bằng một đoạn văn cạnh nhóm và liên kết bằng `aria-describedby` nếu cần công nghệ hỗ trợ công bố thông tin đó theo nhóm:

```html
<fieldset aria-describedby="goi-y-tai-lieu">
  <legend>Tài liệu cần nhận</legend>

  <p id="goi-y-tai-lieu">
    Có thể chọn nhiều mục. Mỗi mục đã chọn sẽ được gửi kèm đăng ký.
  </p>

  <label>
    <input type="checkbox" name="tai-lieu" value="slide">
    Slide bài giảng
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="bai-tap">
    Bài tập
  </label>
</fieldset>
```

Thông tin giải thích nằm **thực sự trong HTML** nên ai cũng có thể đọc, kể cả khi ARIA không được thiết bị hỗ trợ theo cùng một cách.

### Lỗi kiểm tra nên đặt ở đâu?

Ví dụ một nhóm radio chưa có lựa chọn:

```html
<fieldset aria-describedby="loi-hinh-thuc">
  <legend>Hình thức học (bắt buộc)</legend>

  <label>
    <input type="radio" name="hinh-thuc" value="online" required>
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="hinh-thuc" value="offline" required>
    Trực tiếp
  </label>

  <p id="loi-hinh-thuc">
    Hãy chọn một hình thức học trước khi gửi.
  </p>
</fieldset>
```

Đây là ví dụ **vị trí thông báo**. Trong sản phẩm thật, không nên hiển thị câu cảnh báo như thể người dùng đã mắc lỗi **ngay khi trang vừa mở**; có thể thay bằng lời hướng dẫn trung tính ban đầu, rồi cập nhật phần thông báo sau khi người dùng submit hoặc đã tương tác. Khi có JavaScript, nên cập nhật `aria-invalid` có kiểm soát trên điều khiển liên quan và bảo đảm thông báo được nhận biết đúng thời điểm.

HTML có sẵn kiểm tra `required` và thông báo của trình duyệt; ứng dụng không nhất thiết phải xây toàn bộ hệ thống thông báo lỗi riêng nếu nhu cầu đơn giản. Dù dùng cách nào, backend vẫn phải kiểm tra dữ liệu sau khi nhận.

**Không dùng chỉ màu đỏ** để thông báo sai. Cần văn bản cụ thể như “Hãy chọn một hình thức học”.

## 13. Khả năng tiếp cận và thao tác bàn phím

`<fieldset>` và `<legend>` có ý nghĩa đặc biệt với người dùng công nghệ hỗ trợ:

- Chúng tạo quan hệ giữa một **câu hỏi chung** và các điều khiển liên quan.
- Nhiều tổ hợp trình duyệt và trình đọc màn hình có thể thông báo tên nhóm khi người dùng di chuyển vào hoặc giữa các lựa chọn, nhưng cách thông báo cụ thể khác nhau.
- Nhãn `<label>` rõ ràng giúp người dùng nhận biết từng đáp án, và thường mở rộng vùng có thể nhấp.
- Cấu trúc HTML đúng vẫn có tác dụng khi CSS không tải, vì ngữ nghĩa nằm trong DOM.

Khi dùng bàn phím trong nhiều trình duyệt:

1. Phím **Tab** đưa tiêu điểm đến các điều khiển có thể focus.
2. Với nhóm radio, phím **mũi tên** thường chuyển lựa chọn trong cùng nhóm; cách chính xác có thể khác theo trình duyệt/hệ điều hành.
3. Phím **Space** thường chuyển trạng thái checkbox hoặc chọn radio đang được focus.
4. Nhấn **Enter** trên nút submit kích hoạt gửi biểu mẫu theo hành vi chuẩn.

Đừng dựa vào việc mọi radio đều được đi qua riêng rẽ bằng Tab; trong nhiều môi trường, một nhóm radio hoạt động như một cụm với điều khiển chọn hiện tại.

### Đừng thay ngữ nghĩa bằng `<div>` và ARIA khi không cần

Không khuyến nghị khi bạn đã có HTML biểu mẫu chuẩn:

```html
<div class="nhom-lua-chon">
  <b>Hình thức học</b>
  <div>Trực tuyến</div>
  <div>Trực tiếp</div>
</div>
```

Đoạn này có thể được tô kiểu giống nhóm, nhưng không tự cung cấp radio, khả năng chọn bằng bàn phím hoặc quan hệ nhãn đúng.

Hãy ưu tiên:

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label><input type="radio" name="hinh-thuc" value="online"> Trực tuyến</label>
  <label><input type="radio" name="hinh-thuc" value="offline"> Trực tiếp</label>
</fieldset>
```

Không cần tự thêm `role="group"` hoặc `aria-labelledby` lên fieldset nếu `<legend>` đã đặt tên nhóm đúng. Chỉ bổ sung ARIA khi có nhu cầu cụ thể và sau khi kiểm tra nó không làm thay đổi tên truy cập ngoài ý muốn.

## 14. Tạo kiểu bằng CSS nhưng giữ nguyên ý nghĩa

Trình duyệt thường vẽ đường viền quanh fieldset và đặt legend trên đường viền. Bạn có thể chỉnh CSS mà không đổi HTML:

```html
<fieldset class="nhom-dang-ky">
  <legend>Thời gian học</legend>

  <div class="cac-lua-chon">
    <label><input type="radio" name="ca-hoc" value="sang"> Sáng</label>
    <label><input type="radio" name="ca-hoc" value="chieu"> Chiều</label>
    <label><input type="radio" name="ca-hoc" value="toi"> Tối</label>
  </div>
</fieldset>
```

```css
.nhom-dang-ky {
  border: 1px solid #777;
  border-radius: 0.5rem;
  padding: 1rem;
  margin-block: 1rem;
  min-width: 0;
}

.nhom-dang-ky legend {
  font-weight: 700;
  padding-inline: 0.25rem;
}

.cac-lua-chon {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
}

.cac-lua-chon label {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}
```

Nguyên tắc:

- Không ẩn `<legend>` bằng `display: none` chỉ để “đẹp hơn”: khi đó người dùng có thể mất tên nhóm.
- Nếu thiết kế đòi giấu tên nhóm khỏi thị giác nhưng giữ cho công nghệ hỗ trợ, cần kỹ thuật visually hidden phù hợp và kiểm tra thực tế; thông thường **nên giữ legend nhìn thấy được**.
- Giữ kích thước, khoảng cách và vùng focus đủ rõ; đừng xóa outline của input mà không cung cấp dấu hiệu focus tương đương.
- Có thể điều chỉnh đường viền, màu nền và khoảng cách mà không cần thay fieldset thành `<div>`.
- Khi màn hình nhỏ, cho các lựa chọn xuống dòng thay vì ép một hàng quá chật.

CSS chỉ thay cách nhìn; cấu trúc nhóm và các giá trị gửi đi vẫn do HTML quyết định.

## 15. Kiểm tra DOM, `FormData` và trạng thái của nhóm

Vì browser đã tạo DOM từ HTML, bạn có thể kiểm tra tên nhóm, trạng thái radio, checkbox và dữ liệu gửi đi bằng JavaScript.

Ví dụ:

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <fieldset id="nhom-ca-hoc">
    <legend>Ca học</legend>

    <label>
      <input type="radio" name="ca-hoc" value="sang" checked>
      Sáng
    </label>
    <label>
      <input type="radio" name="ca-hoc" value="toi">
      Tối
    </label>
  </fieldset>

  <fieldset>
    <legend>Tài liệu bổ trợ</legend>

    <label>
      <input type="checkbox" name="tai-lieu" value="slide" checked>
      Slide
    </label>
    <label>
      <input type="checkbox" name="tai-lieu" value="bai-tap" checked>
      Bài tập
    </label>
  </fieldset>

  <button type="submit">Gửi</button>
</form>
```

Trong Console:

```javascript
const form = document.querySelector("#dang-ky");
const fieldset = document.querySelector("#nhom-ca-hoc");

fieldset.querySelector("legend").textContent.trim();
// "Ca học"

const radios = fieldset.querySelectorAll('input[type="radio"]');
radios.length;
// 2

form.elements.namedItem("ca-hoc").value;
// "sang" trong ví dụ này

const data = new FormData(form);

data.get("ca-hoc");
// "sang"

data.getAll("tai-lieu");
// ["slide", "bai-tap"]
```

`FormData(form)` tạo danh sách các cặp tên–giá trị dựa trên các điều khiển thành công tại thời điểm đọc. Một fieldset với legend **không tự thêm** một cặp tên–giá trị đại diện cho nhóm.

Giả sử người dùng bỏ chọn “Bài tập” và chọn ca tối:

```javascript
const data = new FormData(form);

data.get("ca-hoc");
// "toi"

data.getAll("tai-lieu");
// ["slide"]
```

Để nhận nhiều checkbox cùng tên, dùng `getAll()`; `get()` chỉ trả về một giá trị đầu tiên của tên đó.

### Kiểm tra nhóm bị vô hiệu hóa

Nếu đặt:

```javascript
document.querySelector("#nhom-ca-hoc").disabled = true;
```

các điều khiển hậu duệ bị ảnh hưởng sẽ không tham gia FormData theo quy tắc `disabled`. Việc “không thấy `ca-hoc` trong dữ liệu gửi” lúc này không nhất thiết là lỗi `name`: có thể do fieldset đã bị tắt.

Khi xây dựng chức năng phụ thuộc JavaScript, phải khôi phục trạng thái đúng khi cần, giải thích vì sao nhóm không khả dụng và vẫn có phương án dùng được nếu script lỗi.

## 16. Nhóm lồng nhau và lựa chọn cấu trúc

Một biểu mẫu có thể có nhóm lớn “Cấu hình khóa học”, bên trong có hai nhóm nhỏ “Ca học” và “Tài liệu”. Tuy nhiên, **lồng nhiều fieldset không phải lúc nào cũng cần thiết**.

Ví dụ tương đối đơn giản:

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Cấu hình khóa học</legend>

    <fieldset>
      <legend>Ca học</legend>

      <label>
        <input type="radio" name="ca-hoc" value="sang">
        Sáng
      </label>
      <label>
        <input type="radio" name="ca-hoc" value="toi">
        Tối
      </label>
    </fieldset>

    <fieldset>
      <legend>Tài liệu bổ trợ</legend>

      <label>
        <input type="checkbox" name="tai-lieu" value="slide">
        Slide
      </label>
      <label>
        <input type="checkbox" name="tai-lieu" value="bai-tap">
        Bài tập
      </label>
    </fieldset>
  </fieldset>

  <button type="submit">Gửi</button>
</form>
```

Về mặt nội dung, ba legend biểu diễn những cấp nhóm rõ ràng. Nhưng các fieldset lồng nhau có thể khiến phần tên nhóm được thông báo dài hoặc lặp trong một số tổ hợp công nghệ hỗ trợ. Nếu “Cấu hình khóa học” chỉ là tiêu đề phần trên trang, đôi khi cách gọn hơn là dùng heading rồi đặt **hai fieldset độc lập**.

Hãy chọn cấu trúc có mức phân cấp **thật sự cần thiết**, tránh lồng nhiều lớp chỉ để vẽ đường viền.

## 17. Những lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao gây vấn đề | Cách sửa |
| --- | --- | --- |
| Đặt ba radio liên quan trong `<div>` nhưng không có tên nhóm. | Mối quan hệ câu hỏi–đáp án khó nhận biết với công nghệ hỗ trợ. | Dùng `<fieldset>` và `<legend>` rõ ràng. |
| Dùng `<legend>` nhưng không có `<label>` cho từng input. | Có tên nhóm nhưng thiếu tên từng lựa chọn. | Bổ sung `<label>` liên kết bằng `for`/`id` hoặc bao input. |
| Dùng cùng `name` cho radio của hai câu hỏi độc lập. | Chọn một đáp án ở câu hỏi này có thể bỏ chọn đáp án câu hỏi kia. | Đặt `name` khác nhau theo mỗi câu hỏi. |
| Cho rằng fieldset tự liên kết các radio thành nhóm chọn một. | Nhầm ngữ nghĩa nhóm với quy tắc nhóm radio. | Dùng cùng `name` cho các radio thuộc một câu hỏi. |
| Gán cùng `id` cho nhiều input. | Nhãn `for` có thể trỏ sai điều khiển; ID tài liệu không còn duy nhất. | Tạo `id` riêng cho từng input. |
| Thiếu `value` trên các radio có đáp án khác nhau. | Dữ liệu mặc định `on` không phân biệt phương án. | Ghi giá trị rõ ràng cho từng lựa chọn. |
| Gắn `required` lên mọi checkbox “chọn ít nhất một”. | Trình duyệt bắt buộc chọn tất cả checkbox có `required`. | Thiết kế kiểm tra nhóm riêng khi có điều kiện tối thiểu, xác thực lại trên server. |
| Đặt `required` trên `<fieldset>` và chờ nó làm mọi trường bắt buộc. | Không có cơ chế kiểm tra nhóm theo cách đó. | Đặt ràng buộc đúng trên các điều khiển hỗ trợ. |
| Dùng `disabled` để tạm ẩn nhóm nhưng vẫn mong giá trị được gửi. | Điều khiển bị disabled thường không được submit. | Xem lại yêu cầu; gửi dữ liệu qua trường thích hợp nếu hợp lệ và không dùng dữ liệu client làm nguồn tin cậy duy nhất. |
| Ẩn legend hoàn toàn bằng CSS. | Có thể làm mất tên nhóm khỏi cách tiếp cận của người dùng. | Giữ legend nhìn thấy hoặc dùng kỹ thuật ẩn có kiểm thử. |
| Dùng `aria-label` tùy tiện để ghi đè tên nhóm đã rõ. | Có thể làm mất thông tin hoặc gây thông báo lặp. | Ưu tiên legend HTML, chỉ bổ sung ARIA khi cần. |
| Tạo mọi lựa chọn bằng JavaScript nhưng không có HTML dự phòng. | Biểu mẫu trống khi script lỗi hoặc chưa tải. | Đưa lựa chọn quan trọng vào HTML khi có thể. |

## 18. Bài thực hành

Bạn đang thiết kế biểu mẫu chọn lớp **WEB_HTML**. Yêu cầu dữ liệu giả định:

- **Hình thức học:** chọn đúng một trong `online` (Trực tuyến) hoặc `offline` (Trực tiếp), bắt buộc.
- **Ca học:** chọn đúng một trong `sang` (Sáng) hoặc `toi` (Tối), bắt buộc.
- **Tài liệu bổ trợ:** được chọn nhiều trong `slide` (Slide) và `bai-tap` (Bài tập), không bắt buộc.
- Biểu mẫu dùng `action="/dang-ky"`, `method="post"` và nút gửi có nhãn rõ ràng.

**Bài A — Tạo biểu mẫu:** Viết một `<form>` có ba `<fieldset>` độc lập, mỗi nhóm có `<legend>` và `<label>` đúng. Bảo đảm hai nhóm radio không xung đột `name`.

**Bài B — Dự đoán dữ liệu:** Người dùng chọn Trực tuyến, Tối và cả Slide lẫn Bài tập. Hãy viết các cặp tên–giá trị được gửi.

**Bài C — Sửa lỗi nhóm radio:** Đoạn sau có vấn đề gì nếu đây là hai câu hỏi khác nhau trong cùng biểu mẫu?

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label><input type="radio" name="lua-chon" value="online"> Trực tuyến</label>
  <label><input type="radio" name="lua-chon" value="offline"> Trực tiếp</label>
</fieldset>

<fieldset>
  <legend>Ca học</legend>
  <label><input type="radio" name="lua-chon" value="sang"> Sáng</label>
  <label><input type="radio" name="lua-chon" value="toi"> Tối</label>
</fieldset>
```

**Bài D — Checkbox bắt buộc:** Một nhóm gồm ba checkbox và yêu cầu **ít nhất một** được chọn. Có thể chỉ thêm `required` lên ba checkbox không? Nếu không, hãy giải thích.

**Bài E — `disabled`:** Nếu bạn đặt `disabled` trên fieldset “Ca học” và bên trong nó không có điều khiển thuộc ngoại lệ của legend đầu, điều gì xảy ra với các radio về tương tác, kiểm tra bắt buộc và dữ liệu gửi?

**Bài F — DOM/FormData:** Với hai checkbox có cùng `name="tai-lieu"` và cả hai đều được chọn, `new FormData(form).getAll("tai-lieu")` trả về gì? Vì sao `get("tai-lieu")` không đủ để lấy toàn bộ?

### Đáp án tự đối chiếu

**Bài A:**

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Hình thức học (bắt buộc, chọn một)</legend>

    <label>
      <input type="radio" name="hinh-thuc"
             value="online" required>
      Trực tuyến
    </label>

    <label>
      <input type="radio" name="hinh-thuc"
             value="offline" required>
      Trực tiếp
    </label>
  </fieldset>

  <fieldset>
    <legend>Ca học (bắt buộc, chọn một)</legend>

    <label>
      <input type="radio" name="ca-hoc"
             value="sang" required>
      Sáng
    </label>

    <label>
      <input type="radio" name="ca-hoc"
             value="toi" required>
      Tối
    </label>
  </fieldset>

  <fieldset>
    <legend>Tài liệu bổ trợ (có thể chọn nhiều)</legend>

    <label>
      <input type="checkbox" name="tai-lieu" value="slide">
      Slide
    </label>

    <label>
      <input type="checkbox" name="tai-lieu" value="bai-tap">
      Bài tập
    </label>
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
```

**Bài B:** Nếu mọi giá trị ở A được chọn đúng như đề, dữ liệu gồm:

```text
hinh-thuc=online
ca-hoc=toi
tai-lieu=slide
tai-lieu=bai-tap
```

Trường `tai-lieu` xuất hiện hai lần vì checkbox có thể cùng được chọn.

**Bài C:** Cả hai fieldset sử dụng `name="lua-chon"` nên các radio có thể thuộc một nhóm chọn một dù đang trả lời **hai câu hỏi khác nhau**. Đổi nhóm thứ nhất thành `name="hinh-thuc"` và nhóm thứ hai thành `name="ca-hoc"`. Fieldset chỉ mô tả mối quan hệ ngữ nghĩa, không tự cách ly radio theo tên.

**Bài D:** Không. `required` trên mỗi checkbox bắt buộc **chính checkbox đó** được chọn, tức cả ba đều phải chọn. Để yêu cầu “ít nhất một”, cần kiểm tra số checkbox được chọn và cung cấp thông báo lỗi rõ ràng khi cần. Phía máy chủ cũng phải xác thực điều kiện này.

**Bài E:** Những radio bị ảnh hưởng bởi `fieldset disabled` không tương tác, không tham gia kiểm tra bắt buộc và **không được đưa vào dữ liệu gửi**. Đừng mặc định giá trị đã chọn trước đó vẫn được submit.

**Bài F:** Với hai checkbox được chọn có `value="slide"` và `value="bai-tap"`, `getAll("tai-lieu")` trả mảng `["slide", "bai-tap"]` theo thứ tự giá trị được ghi trong FormData. `get("tai-lieu")` chỉ lấy giá trị đầu tiên, không thể hiện toàn bộ nhóm nhiều lựa chọn.

## 19. Checklist trước khi xuất bản

- Những lựa chọn có đang cùng trả lời **một câu hỏi**? Nếu có, đã dùng `<fieldset>` và `<legend>` phù hợp chưa?
- `<legend>` đã nói rõ chủ đề nhóm hoặc câu hỏi, và đặt ở đầu fieldset?
- Mỗi input có `<label>` riêng, và các `for`/`id` liên kết đúng, không trùng ID?
- Mỗi nhóm radio có `name` riêng so với câu hỏi khác, nhưng các radio trong cùng câu hỏi có chung `name`?
- Mỗi phương án có `value` cụ thể và dễ diễn giải khi gửi?
- Những checkbox cùng chủ đề có được phép chọn nhiều? Backend đã xử lý được nhiều giá trị cùng tên?
- `required` được dùng đúng: nhóm radio chọn ít nhất một, checkbox áp dụng cho từng điều khiển?
- Trạng thái `checked` mặc định có phù hợp và không lựa chọn thay người dùng ở các câu hỏi nhạy cảm?
- Nếu một fieldset bị `disabled`, người dùng có được giải thích vì sao và backend có biết trường có thể không được gửi?
- Các mô tả bổ sung và lỗi đã được trình bày bằng chữ, có liên hệ với nhóm khi cần?
- Giao diện có dùng được bằng bàn phím và công nghệ hỗ trợ; tiêu điểm có dấu hiệu nhìn thấy?
- Nếu CSS hoặc JavaScript lỗi, câu hỏi, nhãn và lựa chọn quan trọng vẫn có mặt trong HTML?
- Bạn đã kiểm tra dữ liệu thực tế bằng `FormData` hoặc một môi trường submit thử nghiệm, không chỉ nhìn vào giao diện?

**Ghi nhớ:** `<fieldset>` nhóm các điều khiển có quan hệ, `<legend>` đặt **tên hoặc câu hỏi chung**, còn `<label>` đặt tên cho **từng điều khiển**. Với radio, `name` xác định nhóm chọn một; với checkbox, nhiều lựa chọn có thể cùng được chọn. `required`, `checked`, `disabled` và `value` điều khiển các hành vi khác nhau, không nên dùng thay thế cho nhau. Một biểu mẫu có cấu trúc HTML rõ ràng sẽ dễ hiểu, dễ tiếp cận và bền vững hơn khi CSS hoặc JavaScript gặp lỗi.
